"""Mapa de calor anônimo do site: segundos por faixa de cada parte, visitas por parte e cliques por quadrado.

Só somas por dia e tipo de tela. Nada de IP, código de visita, texto digitado ou endereço de origem.
"""
from contextlib import closing
from typing import Literal

from fastapi import HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, ValidationError, model_validator

TAMANHO = 4096  # bytes por envio, o mesmo limite do nginx
SEGUNDOS = 30  # por envio: o site manda a cada 20
ITENS = 40  # faixas com tempo por envio
CLIQUES = 30  # por envio
TETO_ENVIOS = 20000  # por dia: acima disso é abuso, e não gente lendo
DIAS = 30  # quantos dias o painel soma, no horário de Brasília
HOJE = "SELECT date('now', '-3 hours')"  # o dia de Brasília

Parte = Literal['abertura', 'forjas', 'herois', 'personagens', 'drops', 'fases', 'ceifador', 'jogo', 'novidades', 'final']
Alvo = Literal['jogar', 'video', 'design', 'comentar', 'github', 'som', 'inscrever', 'rodape']


class Tempo(BaseModel):
    p: Parte
    f: int = Field(ge=0, le=9)
    s: int = Field(ge=1, le=SEGUNDOS)


class Clique(BaseModel):
    p: Parte
    x: int = Field(ge=0, le=9)
    y: int = Field(ge=0, le=9)
    a: Alvo | None = None


class Envio(BaseModel):
    tela: Literal['celular', 'tablet', 'computador']
    vistas: list[Parte] = Field(default=[], max_length=10)
    tempo: list[Tempo] = Field(default=[], max_length=ITENS)
    cliques: list[Clique] = Field(default=[], max_length=CLIQUES)

    @model_validator(mode='after')
    def soma(self):
        if sum(t.s for t in self.tempo) > SEGUNDOS:
            raise ValueError('segundos demais num envio')
        return self


def montar_calor(app, abrir):
    """Chamar depois de partidas.montar: a soma entra em /api/painel como a chave `calor`."""

    def banco():
        con = abrir()
        con.execute('CREATE TABLE IF NOT EXISTS calor_tempo (dia TEXT, tela TEXT, parte TEXT, faixa INTEGER, segundos INTEGER NOT NULL, PRIMARY KEY (dia, tela, parte, faixa))')
        con.execute('CREATE TABLE IF NOT EXISTS calor_vistas (dia TEXT, tela TEXT, parte TEXT, visitas INTEGER NOT NULL, PRIMARY KEY (dia, tela, parte))')
        con.execute("""CREATE TABLE IF NOT EXISTS calor_cliques (dia TEXT, tela TEXT, parte TEXT, x INTEGER, y INTEGER, alvo TEXT,
            cliques INTEGER NOT NULL, PRIMARY KEY (dia, tela, parte, x, y, alvo))""")
        con.execute('CREATE TABLE IF NOT EXISTS calor_envios (dia TEXT PRIMARY KEY, envios INTEGER NOT NULL)')
        return con

    def gravar(e):
        with closing(banco()) as con, con:
            con.execute('BEGIN IMMEDIATE')
            dia = con.execute(HOJE).fetchone()[0]
            feitos = con.execute('SELECT envios FROM calor_envios WHERE dia = ?', (dia,)).fetchone()
            if feitos and feitos[0] >= TETO_ENVIOS:
                raise HTTPException(503, 'Muitos envios hoje')
            con.execute('INSERT INTO calor_envios VALUES (?, 1) ON CONFLICT (dia) DO UPDATE SET envios = envios + 1', (dia,))
            con.executemany("""INSERT INTO calor_tempo VALUES (?,?,?,?,?)
                ON CONFLICT (dia, tela, parte, faixa) DO UPDATE SET segundos = segundos + excluded.segundos""",
                            [(dia, e.tela, t.p, t.f, t.s) for t in e.tempo])
            con.executemany("""INSERT INTO calor_vistas VALUES (?,?,?,1)
                ON CONFLICT (dia, tela, parte) DO UPDATE SET visitas = visitas + 1""", [(dia, e.tela, p) for p in set(e.vistas)])
            # sem botão fica '', e não NULL: NULL não conta como repetido na chave
            con.executemany("""INSERT INTO calor_cliques VALUES (?,?,?,?,?,?,1)
                ON CONFLICT (dia, tela, parte, x, y, alvo) DO UPDATE SET cliques = cliques + 1""",
                            [(dia, e.tela, c.p, c.x, c.y, c.a or '') for c in e.cliques])

    def somas():
        consultas = {
            'tempo': (('tela', 'parte', 'faixa', 'segundos'), 'SELECT tela, parte, faixa, sum(segundos) FROM calor_tempo WHERE dia > date(?, ?) GROUP BY 1, 2, 3'),
            'vistas': (('tela', 'parte', 'visitas'), 'SELECT tela, parte, sum(visitas) FROM calor_vistas WHERE dia > date(?, ?) GROUP BY 1, 2'),
            'cliques': (('tela', 'parte', 'x', 'y', 'alvo', 'cliques'),
                        'SELECT tela, parte, x, y, alvo, sum(cliques) FROM calor_cliques WHERE dia > date(?, ?) GROUP BY 1, 2, 3, 4, 5'),
        }
        with closing(banco()) as con:
            hoje = con.execute(HOJE).fetchone()[0]
            return {chave: [dict(zip(nomes, linha)) for linha in con.execute(sql, (hoje, f'-{DIAS} days'))] for chave, (nomes, sql) in consultas.items()}

    @app.post('/api/calor', status_code=204)
    async def calor(req: Request):
        # só JSON: outro site não consegue mandar sem a consulta de permissão do navegador
        if req.headers.get('content-type', '').split(';')[0].strip() != 'application/json':
            raise HTTPException(422, 'Envio inválido')
        corpo = b''
        async for pedaco in req.stream():  # para de ler assim que passa do limite
            corpo += pedaco
            if len(corpo) > TAMANHO:
                raise HTTPException(413, 'Envio grande demais')
        try:
            envio = Envio.model_validate_json(corpo)
        except ValidationError:
            raise HTTPException(422, 'Envio inválido') from None
        await run_in_threadpool(gravar, envio)

    # o /api/painel das partidas continua igual e ganha a chave `calor`, sem mexer no arquivo que o Futebol 2D também usa
    rota = next(r for r in app.router.routes if getattr(r, 'path', '') == '/api/painel')
    app.router.routes.remove(rota)

    @app.get('/api/painel')
    def painel(r: Response):
        return {**rota.endpoint(r), 'calor': somas()}
