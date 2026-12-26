"""Ranking geral: só a experiência ganha jogando com a conta, e só de quem escolheu aparecer. A resposta não leva e-mail nem número de conta."""
from typing import Literal

from fastapi import HTTPException, Request, Response

from atos import POR_MINUTO, limitar
from contas import Corpo, Vazio, banco, dono, rota_post

UF = Literal['AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS', 'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO',
             'RR', 'SC', 'SP', 'SE', 'TO']
PRIMEIROS = 100
POR_MINUTO['ranking'] = 20


class Entrada(Corpo):
    uf: UF | None = None


def listar(conta=None):
    """Os primeiros e, com a sessão aberta, onde está quem olha. Empate: quem chegou antes àquela experiência."""
    with banco(gravar=False) as con:
        con.execute('BEGIN')
        linhas = con.execute("""SELECT c.apelido, c.uf, s.heroi, s.nivel, s.brasas, c.xp_ranking FROM contas c JOIN salvos s ON s.conta = c.id
            WHERE c.ranking_ligado = 1 AND c.xp_ranking > 0 ORDER BY c.xp_ranking DESC, c.ranking_em, c.id LIMIT ?""", (PRIMEIROS,)).fetchall()
        eu = None
        if conta is not None:
            ligado, uf, xp, em = con.execute('SELECT ranking_ligado, uf, xp_ranking, ranking_em FROM contas WHERE id = ?', (conta,)).fetchone()
            posicao = None
            if ligado and xp > 0:
                posicao = 1 + con.execute("""SELECT count(*) FROM contas WHERE ranking_ligado = 1
                    AND (xp_ranking > ? OR (xp_ranking = ? AND (ranking_em < ? OR (ranking_em = ? AND id < ?))))""", (xp, xp, em, em, conta)).fetchone()[0]
            eu = {'ligado': bool(ligado), 'uf': uf, 'xp': xp, 'posicao': posicao}
    nomes = ('apelido', 'uf', 'heroi', 'nivel', 'brasas', 'xp')
    return {'ranking': [{'posicao': i, **dict(zip(nomes, linha))} for i, linha in enumerate(linhas, 1)], 'eu': eu}


def montar_ranking(app):
    post = rota_post(app)

    @app.get('/api/ranking')
    def ranking(req: Request, resposta: Response):
        try:
            eu = dono(req, resposta)['id']
        except HTTPException:  # sem sessão, só a lista
            eu = None
        return listar(eu)

    @post('/api/ranking/entrar', Entrada, logado=True)
    def entrar(p, eu, **_):
        limitar(eu['id'], 'ranking')
        with banco() as con:
            con.execute('UPDATE contas SET ranking_ligado = 1, uf = ? WHERE id = ?', (p.uf, eu['id']))
        return {'ok': True}

    @post('/api/ranking/sair', Vazio, logado=True)
    def sair(p, eu, **_):
        limitar(eu['id'], 'ranking')
        with banco() as con:
            con.execute('UPDATE contas SET ranking_ligado = 0, uf = NULL WHERE id = ?', (eu['id'],))
        return {'ok': True}
