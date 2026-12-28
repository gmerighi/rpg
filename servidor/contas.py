"""Contas do jogo (e-mail, senha e apelido público) e o progresso salvo de cada uma, que só o dono lê e grava.

Banco próprio, separado do dos inscritos: ter conta não inscreve ninguém nas novidades. Guarda e-mail, apelido e o aceite dos termos;
nunca nome, idade nem IP, porque crianças jogam. O e-mail só aparece para o próprio dono, e nada disso vai para o log.
"""
import hashlib
import json
import math
import logging
import os
import re
import secrets
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from fastapi import BackgroundTasks, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from mensagens import conta_apagar, conta_confirmar, conta_ja_existe, conta_senha

BANCO = os.environ.get('FORJA_CONTAS', '/var/lib/forja/contas.db')
SITE = os.environ.get('FORJA_SITE', 'https://forja.glamos.online').rstrip('/')
# cookie sem Secure só para o teste local, e nunca com o site em https
INSEGURO = os.environ.get('FORJA_COOKIE_INSEGURO') == '1' and not SITE.startswith('https:')
COOKIE = 'forja' if INSEGURO else '__Host-forja'

# argon2id, uma das combinações da OWASP (19 MiB, 2 voltas): dois ao mesmo tempo cabem no MemoryMax do serviço
HASHER = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
CALCULOS = 2  # ao mesmo tempo
FILA = 16  # pedidos com senha em andamento ou esperando; acima disso, 503

TERMOS = '2'  # versão vigente dos termos e da política de privacidade; mudou o texto, muda aqui e a conta aceita de novo
DIA = 86400
SESSAO = 90 * DIA
SESSOES = 10  # por conta
PENDENTE = 2 * DIA  # cadastro sem confirmar: validade do link e do apelido segurado
LINK = 3600  # trocar a senha e apagar a conta
ERROS, JANELA, BLOQUEIO = 10, 900, 900
POR_ENDERECO = 3  # e-mails de cada tipo por dia para o mesmo endereço
TETO = {'criar': 100, 'senha': 60, 'apagar': 40}  # e-mails por dia: uma cota não gasta a da outra
CORPO = 4096

APELIDO = re.compile(r'[A-Za-z][A-Za-z0-9_-]{2,15}')
RESERVADOS = ('admin', 'administrador', 'forja', 'aultimaforja', 'suporte', 'moderador', 'moderacao', 'mod', 'root', 'sistema', 'staff', 'equipe',
              'oficial', 'glam', 'glamos', 'ajuda', 'servidor', 'anonimo', 'null', 'undefined')
RESERVADOS_DENTRO = ('admin', 'suporte', 'moderador')  # recusados também no meio do apelido
# os primeiros valem em qualquer parte; os outros só como palavra inteira, porque aparecem dentro de palavras comuns (computador, unicórnio)
PALAVROES_DENTRO = ('caralho', 'buceta', 'boceta', 'piroca', 'punheta', 'arrombad', 'merda', 'foder', 'fodase', 'fodido', 'cuzao', 'cuzinho',
                    'xoxota', 'vagabund', 'porra', 'viado', 'filhodaputa', 'putaria', 'escroto', 'babaca', 'otario')
PALAVROES = ('cu', 'puta', 'puto', 'pau', 'rola', 'pinto', 'corno', 'bosta', 'foda', 'fdp', 'pqp', 'vsf', 'tnc', 'vtnc', 'xereca', 'bicha')
COMUNS = frozenset(('12345678', '123456789', '1234567890', '123123123', '11111111', '00000000', '12341234', '87654321', '11223344', 'password',
                    'password1', 'senha123', 'senha1234', 'senhasenha', 'mudar123', 'qwerty123', 'qwertyuiop', 'asdfghjkl', '1q2w3e4r',
                    'abcd1234', 'abc12345', 'minecraft', 'roblox123', 'iloveyou', 'brasil123', 'flamengo', 'corinthians', 'forja123', 'aultimaforja'))

log = logging.getLogger('uvicorn.error')
relogio = time.time  # o teste troca, para não esperar
vagas = threading.BoundedSemaphore(FILA)
# só estas duas linhas de execução calculam senhas: limita o processador e a memória que o alocador retém
calculadora = ThreadPoolExecutor(CALCULOS, thread_name_prefix='senha')
FALSO = HASHER.hash(secrets.token_urlsafe(32))  # quem não existe é conferido contra este, para demorar o mesmo


def agora():
    return int(relogio())


def resumo(texto):
    return hashlib.sha256(texto.encode('utf-8', 'surrogatepass')).hexdigest()


def abrir():
    con = sqlite3.connect(BANCO, timeout=5)
    con.executescript("""
        PRAGMA journal_mode = WAL;
        PRAGMA foreign_keys = ON;
        PRAGMA secure_delete = ON;
        CREATE TABLE IF NOT EXISTS contas (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE, apelido TEXT NOT NULL UNIQUE COLLATE NOCASE,
            senha TEXT NOT NULL, termos_versao TEXT NOT NULL, aceite_em INTEGER NOT NULL, maior_de_13 INTEGER NOT NULL CHECK (maior_de_13 = 1), criada_em INTEGER NOT NULL,
            importado_em INTEGER);
        CREATE TABLE IF NOT EXISTS pendentes (chave TEXT PRIMARY KEY, email TEXT NOT NULL, apelido TEXT NOT NULL COLLATE NOCASE, senha TEXT NOT NULL,
            termos_versao TEXT NOT NULL, aceite_em INTEGER NOT NULL, vence_em INTEGER NOT NULL);
        CREATE INDEX IF NOT EXISTS pendentes_apelido ON pendentes (apelido);
        CREATE TABLE IF NOT EXISTS links (chave TEXT PRIMARY KEY, conta INTEGER REFERENCES contas ON DELETE CASCADE, tipo TEXT NOT NULL, vence_em INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS sessoes (chave TEXT PRIMARY KEY, conta INTEGER NOT NULL REFERENCES contas ON DELETE CASCADE,
            usada_em INTEGER NOT NULL, vence_em INTEGER NOT NULL);
        CREATE INDEX IF NOT EXISTS sessoes_conta ON sessoes (conta);
        CREATE TABLE IF NOT EXISTS salvos (conta INTEGER PRIMARY KEY REFERENCES contas ON DELETE CASCADE, revisao INTEGER NOT NULL, gravado_em INTEGER NOT NULL,
            dados TEXT NOT NULL, xp INTEGER NOT NULL, nivel INTEGER NOT NULL, brasas INTEGER NOT NULL,
            antes_dados TEXT, antes_revisao INTEGER, antes_gravado_em INTEGER);
        CREATE TABLE IF NOT EXISTS envios (quem TEXT NOT NULL, tipo TEXT NOT NULL, em INTEGER NOT NULL, saiu INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS erros (quem TEXT NOT NULL, em INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS bloqueios (quem TEXT PRIMARY KEY, ate INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS atos (conta INTEGER NOT NULL REFERENCES contas ON DELETE CASCADE, n INTEGER NOT NULL, id TEXT NOT NULL,
            ato TEXT NOT NULL, resultado TEXT NOT NULL, em INTEGER NOT NULL, PRIMARY KEY (conta, n));
        CREATE TABLE IF NOT EXISTS premios (conta INTEGER NOT NULL REFERENCES contas ON DELETE CASCADE, n INTEGER NOT NULL, em INTEGER NOT NULL,
            xp INTEGER NOT NULL, PRIMARY KEY (conta, n));
    """)
    migrar(con)
    return con


# colunas que entraram depois: (tabela, coluna, tipo). `n` é a última operação aceita; `aux`, o que as regras guardam fora do jogo salvo
NOVAS = (('contas', 'xp_ranking', 'INTEGER NOT NULL DEFAULT 0'), ('contas', 'ranking_em', 'REAL'), ('contas', 'ranking_ligado', 'INTEGER NOT NULL DEFAULT 0'),
         ('contas', 'uf', 'TEXT'), ('salvos', 'n', 'INTEGER NOT NULL DEFAULT 0'), ('salvos', 'aux', 'TEXT'), ('salvos', 'heroi', 'TEXT'),
         ('contas', 'semente', 'TEXT'), ('contas', 'vitorias_saldo', 'REAL'), ('contas', 'vitorias_em', 'REAL'))


def migrar(con):
    def faltam():
        # nome de tabela não vira parâmetro: os dois são fixos, escritos aqui
        tem = {t: {c[1] for c in con.execute(f'PRAGMA table_info({t})')} for t in ('contas', 'salvos')}  # nosemgrep: python.sqlalchemy.security.sqlalchemy-execute-raw-query.sqlalchemy-execute-raw-query
        return [x for x in NOVAS if x[1] not in tem[x[0]]]

    if not faltam():
        return
    with con:
        con.execute('BEGIN IMMEDIATE')  # dois pedidos ao mesmo tempo não acrescentam a mesma coluna
        for tabela, coluna, tipo in faltam():
            # seguro: tabela, coluna e tipo saem só da lista fixa NOVAS, acima; ALTER TABLE não aceita parâmetro
            con.execute(f'ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}')  # nosemgrep: python.sqlalchemy.security.sqlalchemy-execute-raw-query.sqlalchemy-execute-raw-query
        con.execute('CREATE INDEX IF NOT EXISTS contas_ranking ON contas (xp_ranking DESC, ranking_em) WHERE ranking_ligado = 1')


@contextmanager
def banco(gravar=True):
    """Uma transação. Com `gravar`, ninguém grava no meio: contar e registrar valem como uma coisa só."""
    with closing(abrir()) as con, con:
        if gravar:
            con.execute('BEGIN IMMEDIATE')
        yield con


@contextmanager
def vaga():
    """Entra na fila dos cálculos de senha, ou 503. Devolve a função que calcula."""
    if not vagas.acquire(blocking=False):
        raise HTTPException(503, 'Muitos pedidos agora. Tente de novo.', headers={'Retry-After': '2'})
    try:
        yield lambda f, *a: calculadora.submit(f, *a).result()
    finally:
        vagas.release()


def confere(guardada, senha):
    try:
        return HASHER.verify(guardada, senha)
    except (Argon2Error, InvalidHashError):
        return False


def texto_valido(s):
    try:
        s.encode()
    except UnicodeError:  # metade de um par substituto: o erro, se subisse, levaria um pedaço do texto para o log
        raise HTTPException(422, 'Pedido inválido') from None
    return s


def senha_nova(senha, *dela):
    """`dela`: e-mail e apelido, que não servem de senha."""
    texto_valido(senha)
    if not 8 <= len(senha) <= 128:
        raise HTTPException(422, 'A senha precisa ter de 8 a 128 caracteres')
    s = senha.casefold()
    proibidas = {x.casefold() for d in dela for x in (d, d.split('@')[0])}
    if s in COMUNS or s in proibidas or len(set(s)) == 1:
        raise HTTPException(422, 'Senha fácil demais')


def formas(palavra):
    """A palavra em minúsculas e com as trocas comuns de número por letra (o 1 vale i ou l)."""
    p = palavra.lower()
    saida = set()
    for base in (p, p.strip('0123456789')):  # com e sem os números das pontas
        saida.add(base)
        for um in 'il':
            saida.add(base.translate(str.maketrans('01345789', f'o{um}eastbg')))
    return saida


def apelido_permitido(apelido):
    if not APELIDO.fullmatch(apelido):
        return False
    partes = [p for p in re.split('[_-]', apelido) if p]
    for f in formas(''.join(partes)):
        if f in RESERVADOS or f in PALAVROES or any(x in f for x in RESERVADOS_DENTRO + PALAVROES_DENTRO):
            return False
    return not any(f in PALAVROES for p in partes for f in formas(p))


def segurar(chave_quem):
    """Conta a tentativa de senha antes de conferir, para pedidos simultâneos não furarem o limite. Depois de acertar, `soltar`."""
    t = agora()
    with banco() as con:
        con.execute('DELETE FROM erros WHERE em <= ?', (t - JANELA,))
        con.execute('DELETE FROM bloqueios WHERE ate <= ?', (t,))
        preso = con.execute('SELECT ate FROM bloqueios WHERE quem = ?', (chave_quem,)).fetchone()
        if preso:
            raise HTTPException(429, 'Muitas tentativas. Espere alguns minutos.', headers={'Retry-After': str(preso[0] - t)})
        con.execute('INSERT INTO erros VALUES (?, ?)', (chave_quem, t))
        if con.execute('SELECT count(*) FROM erros WHERE quem = ?', (chave_quem,)).fetchone()[0] >= ERROS:
            con.execute('INSERT INTO bloqueios VALUES (?, ?)', (chave_quem, t + BLOQUEIO))
            con.execute('DELETE FROM erros WHERE quem = ?', (chave_quem,))


def soltar(con, chave_quem):
    con.execute('DELETE FROM erros WHERE quem = ?', (chave_quem,))
    con.execute('DELETE FROM bloqueios WHERE quem = ?', (chave_quem,))


def contar_envio(con, quem, tipo, sai=True):
    """Conta o pedido de e-mail e devolve se cabe mais um deste tipo para o endereço. `sai`: se há conta para receber; só o que sai gasta o teto do dia."""
    t = agora()
    con.execute('DELETE FROM envios WHERE em <= ?', (t - DIA,))
    total, dele = con.execute('SELECT coalesce(sum(saiu), 0), coalesce(sum(quem = ?), 0) FROM envios WHERE tipo = ?', (quem, tipo)).fetchone()
    if total >= TETO[tipo]:
        if tipo == 'criar':  # sai e-mail para todo endereço: recusar não diz quem tem conta
            raise HTTPException(503, 'Muitos pedidos hoje')
        log.error('teto de e-mails do dia: %s', tipo)
        return False
    if dele >= POR_ENDERECO:
        return False
    con.execute('INSERT INTO envios VALUES (?, ?, ?, ?)', (quem, tipo, t, sai))
    return True


def por_cookie(resposta, token):
    resposta.set_cookie(COOKIE, token, max_age=SESSAO, path='/', secure=not INSEGURO, httponly=True, samesite='strict')


def tirar_cookie(resposta):
    resposta.delete_cookie(COOKIE, path='/', secure=not INSEGURO, httponly=True, samesite='strict')


def dono(req, resposta):
    """A conta do cookie, ou 401. Usar a sessão renova a validade (uma vez por dia)."""
    token = req.cookies.get(COOKIE, '')
    linha = None
    if 0 < len(token) <= 100:
        with banco(gravar=False) as con:
            t = agora()
            linha = con.execute("""SELECT c.id, c.email, c.apelido, c.senha, c.termos_versao, s.usada_em FROM sessoes s JOIN contas c ON c.id = s.conta
                WHERE s.chave = ? AND s.vence_em > ?""", (resumo(token), t)).fetchone()
            if linha and linha[5] <= t - DIA:
                con.execute('UPDATE sessoes SET usada_em = ?, vence_em = ? WHERE chave = ?', (t, t + SESSAO, resumo(token)))
                por_cookie(resposta, token)
    if not linha:
        raise HTTPException(401, 'Entre na sua conta')
    return dict(zip(('id', 'email', 'apelido', 'senha', 'termos'), linha))


def publico(eu):
    """O que o dono vê da conta."""
    return {'apelido': eu['apelido'], 'email': eu['email'], 'termos': TERMOS, 'aceitar_termos': eu['termos'] != TERMOS}


def conferir_termos(versao):
    if versao != TERMOS:
        raise HTTPException(422, 'Aceite os termos atuais')


class SemGuardar:
    """`Cache-Control: no-store` em tudo o que for de conta, inclusive nos erros, sem tocar nas outras rotas."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or not scope['path'].startswith(('/api/conta', '/api/salvo', '/api/jogo', '/api/ranking')):
            return await self.app(scope, receive, send)

        async def enviar_sem_guardar(m):
            if m['type'] == 'http.response.start':
                m['headers'] = [*m.get('headers', []), (b'cache-control', b'no-store')]
            await send(m)

        await self.app(scope, receive, enviar_sem_guardar)


class Corpo(BaseModel):
    model_config = ConfigDict(strict=True, hide_input_in_errors=True)


class Vazio(Corpo):
    pass


class Criar(Corpo):
    email: str = Field(max_length=254)
    senha: str = Field(max_length=200)
    apelido: str = Field(max_length=40)
    termos: str = Field(max_length=20)
    maior_de_13: bool


class Aceitar(Corpo):
    termos: str = Field(max_length=20)


class Entrar(Corpo):
    email: str = Field(max_length=254)
    senha: str = Field(min_length=1, max_length=128)


class Email(Corpo):
    email: str = Field(max_length=254)


class Chave(Corpo):
    chave: str = Field(min_length=20, max_length=100)


class NovaSenha(Chave):
    senha: str = Field(max_length=200)


class Confirmar(Chave):
    senha: str = Field(min_length=1, max_length=128)


class Senha(Corpo):
    atual: str = Field(min_length=1, max_length=128)
    nova: str = Field(max_length=200)


class Apagar(Corpo):
    senha: str = Field(min_length=1, max_length=128)


def finito(texto):
    """`1e999` (ou um inteiro que o Node leria como infinito) não é número: o pedido é recusado."""
    numero = float(texto)
    if not math.isfinite(numero):
        raise ValueError
    return numero


def rota_post(app):
    def post(caminho, modelo, limite=CORPO, logado=False):
        """POST em JSON, só da própria origem, lido até o limite. O que veio nunca volta numa mensagem de erro."""
        def registrar(fazer):
            async def rota(req: Request, resposta: Response, depois: BackgroundTasks):
                if req.headers.get('origin') != SITE:
                    raise HTTPException(403, 'Origem não aceita')
                if req.headers.get('content-type', '').split(';')[0].strip().lower() != 'application/json':
                    raise HTTPException(415, 'Envie JSON')
                eu = await run_in_threadpool(dono, req, resposta) if logado else None  # antes de ler um corpo grande
                corpo = bytearray()
                async for pedaco in req.stream():  # para de ler assim que passa do limite
                    corpo += pedaco
                    if len(corpo) > limite:
                        raise HTTPException(413, 'Envio grande demais')

                def executar():
                    try:
                        pedido = modelo.model_validate(json.loads(bytes(corpo), parse_constant=lambda _: 1 / 0, parse_float=finito,
                                                                  parse_int=lambda t: finito(t) and int(t) if len(t) > 300 else int(t)))
                    except (ValueError, RecursionError, ZeroDivisionError, ValidationError):
                        raise HTTPException(422, 'Pedido inválido') from None
                    return fazer(pedido, req=req, resposta=resposta, depois=depois, eu=eu)

                return await run_in_threadpool(executar)

            app.add_api_route(caminho, rota, methods=['POST'])
            return fazer
        return registrar

    return post


def montar_contas(app, enviar, caixa_de, email_valido):
    """`enviar`, `caixa_de` e a regra de e-mail vêm do main.py, para não criar ciclo de importação."""

    def endereco(texto):
        email = texto.strip().lower()
        if not email_valido.fullmatch(email):
            raise HTTPException(422, 'E-mail inválido')
        return email

    def envio_ligado():
        if not all(os.environ.get(v) for v in ('SMTP_HOST', 'SMTP_USER', 'SMTP_PASS', 'SMTP_FROM')):
            raise HTTPException(503, 'Envio não configurado')

    def nova_sessao(con, conta, req, resposta):
        t, token = agora(), secrets.token_urlsafe(32)
        con.execute('DELETE FROM sessoes WHERE chave = ? OR vence_em <= ?', (resumo(req.cookies.get(COOKIE, '')), t))
        con.execute('INSERT INTO sessoes VALUES (?,?,?,?)', (resumo(token), conta, t, t + SESSAO))
        con.execute('DELETE FROM sessoes WHERE conta = ? AND rowid NOT IN (SELECT rowid FROM sessoes WHERE conta = ? ORDER BY rowid DESC LIMIT ?)',
                    (conta, conta, SESSOES))
        por_cookie(resposta, token)

    post = rota_post(app)
    app.add_middleware(SemGuardar)

    @post('/api/conta/criar', Criar)
    def criar(p, depois, **_):
        conferir_termos(p.termos)
        if not p.maior_de_13:
            raise HTTPException(422, 'A conta é só para quem tem 13 anos ou mais')
        envio_ligado()
        email, apelido = endereco(p.email), p.apelido
        if not apelido_permitido(apelido):
            raise HTTPException(422, 'Apelido não aceito')
        senha_nova(p.senha, email, apelido)
        token = secrets.token_urlsafe(32)
        with vaga() as calcular:
            guardada = calcular(HASHER.hash, p.senha)  # calculada exista ou não a conta
        with banco() as con:
            t = agora()
            con.execute('DELETE FROM pendentes WHERE vence_em <= ?', (t,))
            # o cadastro pendente do próprio endereço não impede pedir o link de novo
            if con.execute('SELECT 1 FROM contas WHERE apelido = ? UNION ALL SELECT 1 FROM pendentes WHERE apelido = ? AND email <> ?',
                           (apelido, apelido, email)).fetchone():
                raise HTTPException(409, 'Esse apelido já está em uso')
            manda = contar_envio(con, resumo(caixa_de(email)), 'criar')
            tem = con.execute('SELECT 1 FROM contas WHERE email = ?', (email,)).fetchone()
            if manda:
                # grava também quando a conta já existe: o apelido fica segurado do mesmo jeito, e isso não revela quem tem conta
                con.execute('INSERT INTO pendentes VALUES (?,?,?,?,?,?,?)', (resumo(token), email, apelido, guardada, p.termos, t, t + PENDENTE))
        if manda:
            depois.add_task(enviar, email, conta_ja_existe(SITE) if tem else conta_confirmar(SITE, token))
        return {'ok': True}

    @post('/api/conta/confirmar', Confirmar)
    def confirmar(p, **_):
        """Pede a senha do cadastro: quem usou o e-mail de outra pessoa não ganha uma conta quando ela toca no link."""
        def pendente(con):
            quem = con.execute('SELECT email, apelido, senha, termos_versao, aceite_em FROM pendentes WHERE chave = ? AND vence_em > ?',
                               (resumo(p.chave), agora())).fetchone()
            if not quem or con.execute('SELECT 1 FROM contas WHERE email = ? OR apelido = ?', quem[:2]).fetchone():
                raise HTTPException(410, 'Link vencido ou já usado')
            return quem

        texto_valido(p.senha)
        with banco(gravar=False) as con:
            guardada = pendente(con)[2]
        limite = 'confirmar:' + resumo(p.chave)
        with vaga() as calcular:
            segurar(limite)
            if not calcular(confere, guardada, p.senha):
                raise HTTPException(403, 'Senha não confere')
        with banco() as con:
            quem = pendente(con)  # confere de novo: dois usos ao mesmo tempo não passam
            soltar(con, limite)
            # pendente só existe com a declaração de mais de 13 anos
            con.execute('INSERT INTO contas (email, apelido, senha, termos_versao, aceite_em, maior_de_13, criada_em) VALUES (?,?,?,?,?,1,?)', (*quem, agora()))
            con.execute('DELETE FROM pendentes WHERE email = ?', (quem[0],))
        return {'ok': True}

    @post('/api/conta/entrar', Entrar)
    def entrar(p, req, resposta, **_):
        email = texto_valido(p.email).strip().lower()
        texto_valido(p.senha)
        quem = 'senha:' + resumo(email)
        with vaga() as calcular:
            segurar(quem)
            with banco(gravar=False) as con:
                conta = con.execute('SELECT id, apelido, senha, termos_versao FROM contas WHERE email = ?', (email,)).fetchone()
            if not calcular(confere, conta[2] if conta else FALSO, p.senha) or not conta:
                raise HTTPException(401, 'E-mail ou senha não conferem')
            nova = calcular(HASHER.hash, p.senha) if HASHER.check_needs_rehash(conta[2]) else conta[2]
        with banco() as con:
            # a senha pode ter sido trocada enquanto se conferia a antiga
            if not con.execute('UPDATE contas SET senha = ? WHERE id = ? AND senha = ?', (nova, conta[0], conta[2])).rowcount:
                raise HTTPException(401, 'E-mail ou senha não conferem')
            soltar(con, quem)
            nova_sessao(con, conta[0], req, resposta)
        return publico({'apelido': conta[1], 'email': email, 'termos': conta[3]})

    @post('/api/conta/sair', Vazio)
    def sair(p, req, resposta, **_):
        with banco() as con:
            con.execute('DELETE FROM sessoes WHERE chave = ?', (resumo(req.cookies.get(COOKIE, '')),))
        tirar_cookie(resposta)
        return {'ok': True}

    def pedir_link(email, tipo, mensagem, depois):
        envio_ligado()
        email, token = endereco(email), secrets.token_urlsafe(32)
        with banco() as con:
            con.execute('DELETE FROM links WHERE vence_em <= ?', (agora(),))
            conta = con.execute('SELECT id FROM contas WHERE email = ?', (email,)).fetchone()
            manda = contar_envio(con, resumo(caixa_de(email)), tipo, bool(conta))
            if manda:  # sem conta grava um link de ninguém, que não vale: o trabalho é o mesmo
                con.execute('INSERT INTO links VALUES (?,?,?,?)', (resumo(token), conta[0] if conta else None, tipo, agora() + LINK))
        if manda and conta:
            depois.add_task(enviar, email, mensagem(SITE, token))
        return {'ok': True}

    @post('/api/conta/esqueci', Email)
    def esqueci(p, depois, **_):
        return pedir_link(p.email, 'senha', conta_senha, depois)

    @post('/api/conta/pedir-exclusao', Email)
    def pedir_exclusao(p, depois, **_):
        return pedir_link(p.email, 'apagar', conta_apagar, depois)

    def do_link(con, chave, tipo):
        conta = con.execute("""SELECT c.id, c.email, c.apelido FROM links l JOIN contas c ON c.id = l.conta
            WHERE l.chave = ? AND l.tipo = ? AND l.vence_em > ?""", (resumo(chave), tipo, agora())).fetchone()
        if not conta:
            raise HTTPException(410, 'Link vencido ou já usado')
        return conta

    @post('/api/conta/nova-senha', NovaSenha)
    def nova_senha(p, resposta, **_):
        """Troca a senha e não entra: encerra todas as sessões. Solta o limite de tentativas, para o dono do e-mail passar mesmo com o
        login segurado pelos erros de outra pessoa."""
        with banco(gravar=False) as con:
            _, email, apelido = do_link(con, p.chave, 'senha')
        senha_nova(p.senha, email, apelido)  # recusada, o link continua valendo
        with vaga() as calcular:
            guardada = calcular(HASHER.hash, p.senha)
        with banco() as con:
            conta = do_link(con, p.chave, 'senha')[0]  # confere de novo: dois usos ao mesmo tempo não passam
            con.execute('UPDATE contas SET senha = ? WHERE id = ?', (guardada, conta))
            con.execute("DELETE FROM links WHERE conta = ? AND tipo = 'senha'", (conta,))
            con.execute('DELETE FROM sessoes WHERE conta = ?', (conta,))
            soltar(con, 'senha:' + resumo(email))
            soltar(con, f'dentro:{conta}')
        tirar_cookie(resposta)
        return {'ok': True}

    def conferir_dentro(eu, senha, calcular):
        """A senha atual de quem já está dentro, com um limite separado do de entrar."""
        segurar(f'dentro:{eu["id"]}')
        if not calcular(confere, eu['senha'], texto_valido(senha)):
            raise HTTPException(403, 'Senha não confere')

    @post('/api/conta/senha', Senha, logado=True)
    def trocar_senha(p, req, eu, **_):
        senha_nova(p.nova, eu['email'], eu['apelido'])
        with vaga() as calcular:
            conferir_dentro(eu, p.atual, calcular)
            guardada = calcular(HASHER.hash, p.nova)
        with banco() as con:
            if not con.execute('UPDATE contas SET senha = ? WHERE id = ? AND senha = ?', (guardada, eu['id'], eu['senha'])).rowcount:
                raise HTTPException(403, 'Senha não confere')
            con.execute('DELETE FROM sessoes WHERE conta = ? AND chave <> ?', (eu['id'], resumo(req.cookies.get(COOKIE, ''))))
            con.execute("DELETE FROM links WHERE conta = ? AND tipo = 'senha'", (eu['id'],))
            soltar(con, f'dentro:{eu["id"]}')
        return {'ok': True}

    def apagar_conta(con, conta, email):
        con.execute('DELETE FROM contas WHERE id = ?', (conta,))  # leva sessões, links e o salvo junto (ON DELETE CASCADE)
        con.execute('DELETE FROM pendentes WHERE email = ?', (email,))
        soltar(con, 'senha:' + resumo(email))
        soltar(con, f'dentro:{conta}')

    def esvaziar_diario():
        with closing(abrir()) as con:
            con.execute('PRAGMA wal_checkpoint(TRUNCATE)')  # o apagado não fica no arquivo -wal

    @post('/api/conta/apagar', Apagar, logado=True)
    def apagar(p, resposta, eu, **_):
        with vaga() as calcular:
            conferir_dentro(eu, p.senha, calcular)
        with banco() as con:
            apagar_conta(con, eu['id'], eu['email'])
        esvaziar_diario()
        tirar_cookie(resposta)
        return {'ok': True}

    @post('/api/conta/confirmar-exclusao', Chave)
    def confirmar_exclusao(p, resposta, **_):
        with banco() as con:
            conta, email, _ = do_link(con, p.chave, 'apagar')
            apagar_conta(con, conta, email)
        esvaziar_diario()
        tirar_cookie(resposta)
        return {'ok': True}

    @app.get('/api/conta')
    def quem_sou(req: Request, resposta: Response):
        return publico(dono(req, resposta))

    @post('/api/conta/aceitar', Aceitar, logado=True)
    def aceitar(p, eu, **_):
        conferir_termos(p.termos)
        with banco() as con:
            con.execute('UPDATE contas SET termos_versao = ?, aceite_em = ? WHERE id = ? AND termos_versao <> ?', (TERMOS, agora(), eu['id'], TERMOS))
        return {'ok': True}

    @app.get('/api/conta/dados')
    def meus_dados(req: Request, resposta: Response):
        """Direito de acesso (LGPD): tudo o que há do dono, menos o hash da senha e os das sessões."""
        eu = dono(req, resposta)
        with banco(gravar=False) as con:
            con.execute('BEGIN')  # as três consultas veem o mesmo momento
            conta = con.execute('SELECT email, apelido, criada_em, termos_versao, aceite_em, maior_de_13, importado_em FROM contas WHERE id = ?',
                                (eu['id'],)).fetchone()
            ranking = con.execute('SELECT ranking_ligado, uf, xp_ranking, ranking_em FROM contas WHERE id = ?', (eu['id'],)).fetchone()
            premios = con.execute('SELECT n, em, xp FROM premios WHERE conta = ? ORDER BY n', (eu['id'],)).fetchall()
            feitos = con.execute('SELECT n, ato, em FROM atos WHERE conta = ? ORDER BY n', (eu['id'],)).fetchall()
            salvo = con.execute("""SELECT revisao, gravado_em, dados, antes_revisao, antes_gravado_em, antes_dados, xp, nivel, brasas
                FROM salvos WHERE conta = ?""", (eu['id'],)).fetchone()
            sessoes = con.execute('SELECT usada_em, vence_em FROM sessoes WHERE conta = ? ORDER BY rowid', (eu['id'],)).fetchall()
        if not conta:
            raise HTTPException(401, 'Entre na sua conta')
        um = lambda r, em, dados: {'revisao': r, 'gravado_em': em, 'salvo': json.loads(dados)} if dados else None
        return {**dict(zip(('email', 'apelido', 'criada_em', 'termos_versao', 'aceite_em', 'maior_de_13', 'importado_em'), conta)),
                'maior_de_13': bool(conta[5]),
                'ranking': dict(zip(('ligado', 'uf', 'xp', 'chegou_em'), ranking)),
                'premios': [dict(zip(('n', 'em', 'xp'), x)) for x in premios],
                'atos': [dict(zip(('n', 'ato', 'em'), x)) for x in feitos],
                'sessoes': [dict(zip(('usada_em', 'vence_em'), s)) for s in sessoes],
                'salvo': um(*salvo[:3]) if salvo else None,
                'salvo_anterior': um(*salvo[3:6]) if salvo else None,
                'resumo': dict(zip(('xp', 'nivel', 'brasas'), salvo[6:])) if salvo else None}

    @app.get('/api/salvo')
    def ler_salvo(req: Request, resposta: Response, anterior: bool = False):
        eu = dono(req, resposta)
        with banco(gravar=False) as con:
            linha = con.execute("""SELECT revisao, gravado_em, dados, antes_revisao, antes_gravado_em, antes_dados FROM salvos WHERE conta = ?""",
                                (eu['id'],)).fetchone()
            disponivel = bool(con.execute('SELECT 1 FROM contas WHERE id = ? AND importado_em IS NULL', (eu['id'],)).fetchone())
        revisao, em, dados = (linha[3:] if anterior else linha[:3]) if linha else (0, None, None)
        return {'revisao': linha[0] if linha else 0, 'de_revisao': revisao, 'gravado_em': em, 'salvo': json.loads(dados) if dados else None,
                'importacao_disponivel': disponivel}
