"""Uso: uv run --with-requirements servidor/requirements.txt --with httpx python servidor/testar_atos.py [pagamento trapaca sorteio repetir baus elite niveis lista teto queda conta ranking igual mina necro paladino infesta capitao monstros regras vestir forja tenda postos campos ruinas montanha]

Sem partes, roda todas. Pede o Node no caminho. Nada sai do computador."""
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
pasta = tempfile.mkdtemp()
os.environ['FORJA_BANCO'] = os.path.join(pasta, 'inscritos.db')
BANCO = os.environ['FORJA_CONTAS'] = os.path.join(pasta, 'contas.db')
SITE = os.environ['FORJA_SITE'] = 'https://forja.teste'
os.environ.pop('FORJA_COOKIE_INSEGURO', None)
os.environ.pop('FORJA_JOGO', None)
sys.dont_write_bytecode = True
from fastapi.testclient import TestClient  # noqa: E402

import atos  # noqa: E402
import contas  # noqa: E402
import main  # noqa: E402

# relógio do teste: começa ao meio-dia de Brasília, para nenhum passo virar o dia sem querer
INICIO = datetime.now(timezone(timedelta(hours=-3))).replace(hour=12, minute=0, second=0, microsecond=0).timestamp()
hora = [INICIO]
contas.relogio = lambda: hora[0]
passar = lambda s: hora.__setitem__(0, hora[0] + s)
novo_id = iter(range(1, 10**9))


def sql(q, *a):
    with closing(sqlite3.connect(BANCO)) as con, con:
        return con.execute(q, a).fetchall()


class Jogador:
    """Uma conta já dentro, criada direto no banco (o cadastro é assunto de testar_contas.py)."""

    def __init__(self, apelido):
        with contas.banco() as con:
            self.id = con.execute('INSERT INTO contas (email, apelido, senha, termos_versao, aceite_em, maior_de_13, criada_em) VALUES (?,?,?,?,?,1,?)',
                                  (f'{apelido.lower()}@exemplo.com', apelido, 'x', '1', 1, 1)).lastrowid
            token = f'token-{apelido}'
            con.execute('INSERT INTO sessoes VALUES (?,?,?,?)', (contas.resumo(token), self.id, contas.agora(), contas.agora() + 10**8))
        self.c = TestClient(main.app, base_url=SITE)
        self.c.cookies.set('__Host-forja', token)
        self.n = 0

    def post(self, rota, corpo, **k):
        return self.c.post(f'/api/{rota}', json=corpo, headers={'origin': SITE}, **k)

    def ops(self, *lista, de=None):
        """Monta as operações a partir do próximo número, sem mandar."""
        de = self.n + 1 if de is None else de
        return [{'n': de + i, 'id': f'op-{next(novo_id):012d}', 'ato': ato, 'dados': dados} for i, (ato, dados) in enumerate(lista)]

    def manda(self, ops):
        r = self.post('jogo/atos', {'ops': ops})
        if r.status_code == 200:
            self.n = r.json()['n']
        return r

    def faz(self, *lista):
        r = self.manda(self.ops(*lista))
        assert r.status_code == 200, (lista, r.text)
        return r.json()

    def recusa(self, motivo, *lista):
        antes = self.estado()
        r = self.manda(self.ops(*lista))
        assert r.status_code == 422 and r.json().get('motivo') == motivo, (motivo, lista, r.status_code, r.text)
        assert self.estado() == antes, lista

    def estado(self):
        return (sql('SELECT revisao, n, dados, aux FROM salvos WHERE conta = ?', self.id), sql('SELECT xp_ranking FROM contas WHERE id = ?', self.id),
                sql('SELECT count(*) FROM premios WHERE conta = ?', self.id), sql('SELECT count(*) FROM atos WHERE conta = ?', self.id))

    def salvo(self):
        return json.loads(sql('SELECT dados FROM salvos WHERE conta = ?', self.id)[0][0])

    def campo(self, ref, sorteia=False):
        """Abre a luta e devolve como os heróis dela terminam."""
        ops = ([('talvezElite', {'luta': ref})] if sorteia else []) + [('fotografarLuta', {'luta': ref})]
        quem = self.faz(*ops)['resultados'][-1]['resultado']['campo']
        return [{'cls': c, 'vivo': True, 'vida': 1, 'mp': 0} for c in quem]

    def turma(self):
        self.faz(('liberar', {'cls': 'mage'}), ('liberar', {'cls': 'rogue'}), ('liberar', {'cls': 'dwarf'}))
        return self

    def historia(self, vezes=1):
        for _ in range(vezes):
            herois = self.campo({'tipo': 'historia'})
            passar(5)
            r = self.faz(('vencer', {'herois': herois}))
        return r


HIST, SOLTA = {'tipo': 'historia'}, {'tipo': 'solta', 'n': 0}


def pagamento():
    a = Jogador('Ana').turma()
    herois = a.campo(HIST)
    passar(5)
    lote = a.ops(('vencer', {'herois': herois}))
    r = a.manda(lote)
    assert r.status_code == 200 and r.json()['resumo']['etapa'] == 1 and r.json()['resumo']['xp'] == 120 and r.json()['salvo']['etapa'] == 1, r.text
    assert r.headers['cache-control'] == 'no-store'
    antes = a.estado()
    assert antes[1] == [(120,)] and antes[2] == [(1,)]
    for _ in range(3):  # lote repetido: responde o que respondeu, sem pagar de novo
        de_novo = a.manda(lote)
        assert de_novo.status_code == 200 and de_novo.json() == r.json() and a.estado() == antes
    r = a.manda([{**lote[0], 'id': 'outro-aparelho-0001'}])
    assert r.status_code == 409 and r.json()['n'] == a.n and a.estado() == antes, r.text
    r = a.manda([{**lote[0], 'ato': 'perder', 'dados': {}}])  # mesmo n e id, outro ato
    assert r.status_code == 409 and a.estado() == antes
    r = a.manda(a.ops(('mover', {'mapa': [1, 1]}), de=a.n + 2))  # n pulado
    assert r.status_code == 409 and r.json()['n'] == a.n and a.estado() == antes, r.text
    assert a.manda([*a.ops(('mover', {'mapa': [1, 1]})), *a.ops(('mover', {'mapa': [2, 2]}), de=a.n + 3)]).status_code == 422  # buraco no meio do lote
    # o que já entrou mais o que falta: só o que falta se aplica
    meio = a.ops(('mover', {'mapa': [5, 5]}))
    assert a.manda(meio).status_code == 200
    r = a.manda([lote[0], *meio, *a.ops(('mover', {'mapa': [7, 7]}))])
    assert r.status_code == 200 and len(r.json()['resultados']) == 3 and a.salvo()['mapa'] == [7, 7] and a.estado()[1] == [(120,)], r.text
    # tudo ou nada: o ato bom antes do recusado também não entra
    a.recusa('regra', ('mover', {'mapa': [9, 9]}), ('alternarNoGrupo', {'cls': 'priestess'}))
    assert a.salvo()['mapa'] == [7, 7]
    # o salvo de antes da última gravação
    antes_de = a.salvo()
    a.faz(('mover', {'mapa': [11, 11]}))
    agora, velho = a.c.get('/api/salvo').json(), a.c.get('/api/salvo?anterior=true').json()
    assert velho['salvo'] == antes_de and velho['de_revisao'] == agora['revisao'] - 1 == velho['revisao'] - 1 and agora['salvo']['mapa'] == [11, 11], (agora, velho)
    assert velho['importacao_disponivel'] is False and Jogador('Nova').c.get('/api/salvo?anterior=true').json()['salvo'] is None
    assert TestClient(main.app, base_url=SITE).get('/api/salvo?anterior=true').status_code == 401
    a.faz(('mover', {'mapa': [7, 7]}))
    # baú: abre uma vez só
    a.faz(('abrirBau', {'n': 0}))
    a.recusa('regra', ('abrirBau', {'n': 0}))
    # missão de morador: só se entrega o que está cumprido
    a.recusa('regra', ('tratar', {'quem': 'campones', 'id': 'horta', 'tipo': 'entrega'}))
    a.faz(('tratar', {'quem': 'campones', 'id': 'horta', 'tipo': 'pede'}))
    a.recusa('regra', ('tratar', {'quem': 'campones', 'id': 'horta', 'tipo': 'entrega'}))
    a.recusa('regra', ('tratar', {'quem': 'campones', 'id': 'horta', 'tipo': 'pede'}))
    # só as últimas respostas ficam guardadas
    velho, atos.GUARDADOS = atos.GUARDADOS, 3
    a.faz(*[('mover', {'mapa': [i, i]}) for i in range(5)])
    assert sql('SELECT count(*) FROM atos WHERE conta = ?', a.id) == [(3,)] and a.manda(lote).status_code == 409
    atos.GUARDADOS = velho
    print('pagamento repetido: ok')


def trapaca():
    a = Jogador('Bia')
    heroi = {'cls': 'warrior', 'vivo': True, 'vida': 1, 'mp': 0}
    a.recusa('etapa', ('fotografarLuta', {'luta': HIST}))  # sem a turma, não há luta
    a.turma()
    a.recusa('sem_luta', ('vencer', {'herois': [heroi]}))  # sem luta aberta
    herois = a.campo(HIST)
    a.recusa('rapido', ('vencer', {'herois': herois}))  # rápida demais
    passar(0.5)
    a.recusa('rapido', ('vencer', {'herois': herois}))
    passar(5)
    for errado, motivo in (({'vida': 9999}, 'campos'), ({'mp': 9999}, 'campos'), ({'vida': 0}, 'vida'), ({'xp': 10**6}, 'campos'), ({'efeitos': {'cura': 99}}, 'efeito'),
                           ({'efeitos': {'cura': 3}}, 'efeito')):  # sem a Sacerdotisa em campo não há cura
        a.recusa(motivo, ('vencer', {'herois': [{**herois[0], **errado}, *herois[1:]]}))
    a.recusa('herois', ('vencer', {'herois': herois[:2]}))
    a.recusa('herois', ('vencer', {'herois': [herois[0]] * 4}))
    # prêmio inventado não entra
    for extra in ({'xp': 99999}, {'moedas': 99999}, {'item': 'espadao'}, {'brasa': 6}, {'derrotados': ['red-slime'] * 50}, {'invocados': 5}):
        a.recusa('campos', ('vencer', {'herois': herois, **extra}))
    a.recusa('campos', ('vencer', {'herois': herois, 'feitos': {'aparos': 10**6}}))
    a.recusa('campos', ('vencer', {'herois': herois, 'feitos': {'pocoes': 1}}))
    a.recusa('feitos', ('vencer', {'herois': herois, 'feitos': {'quebrados': 3}}))
    r = a.post('jogo/atos', {'ops': [{**a.ops(('vencer', {'herois': herois}))[0], 'xp': 99999}]})
    assert r.status_code == 422 and r.json() == {'detail': 'Pedido inválido'}
    assert a.post('jogo/atos', {'ops': a.ops(('vencer', {'herois': herois})), 'moedas': 9}).status_code == 422
    a.recusa('em_luta', ('comprarPocao', {'id': 'pocao-vida'}))  # comprar com a luta aberta e voltar à foto devolveria as moedas
    a.recusa('em_luta', ('abrirBau', {'n': 0}))
    a.recusa('sem_luta', ('fotografarLuta', {'luta': SOLTA}))  # outra luta por cima
    a.recusa('monstro', ('furtar', {}))  # não há ladrão nesta luta
    a.recusa('campos', ('recuperar', {'n': 5}))
    a.faz(('vencer', {'herois': herois}))
    passar(5)
    a.recusa('sem_luta', ('vencer', {'herois': herois}))  # a mesma vitória outra vez, com outro número
    # abrir e vencer no mesmo lote
    a.recusa('rapido', ('fotografarLuta', {'luta': HIST}), ('vencer', {'herois': herois}))
    # lugar, região e monstros
    a.recusa('etapa', ('talvezElite', {'luta': {'tipo': 'solta', 'n': 7}}))  # a floresta está fechada
    a.recusa('monstro', ('talvezElite', {'luta': {'tipo': 'solta', 'n': 99}}))
    a.recusa('etapa', ('talvezElite', {'luta': {'tipo': 'emboscada', 'regiao': 'floresta', 'monstros': ['goblin-scout'] * 2}}))
    a.recusa('monstro', ('talvezElite', {'luta': {'tipo': 'emboscada', 'regiao': 'vila', 'monstros': ['orc-warrior'] * 2}}))  # monstro de outra região
    a.recusa('monstro', ('talvezElite', {'luta': {'tipo': 'emboscada', 'regiao': 'vila', 'monstros': ['green-slime'] * 4}}))  # quatro só a partir do nível 8
    a.recusa('etapa', ('fotografarLuta', {'luta': {'tipo': 'torre'}}))
    a.recusa('monstro', ('fotografarLuta', {'luta': {'tipo': 'bando', 'cidade': 'ruinas', 'n': 0}}))
    a.recusa('sem_sorteio', ('fotografarLuta', {'luta': SOLTA}))  # sem o sorteio do elite
    a.recusa('campos', ('talvezElite', {'luta': {**SOLTA, 'xp': 9999}}))
    a.recusa('campos', ('talvezElite', {'luta': {**SOLTA, 'inimigos': ['red-slime']}}))
    a.recusa('lugar', ('comprarArma', {'id': 'espada-ruinas'}))
    a.recusa('lugar', ('melhorar', {'cls': 'warrior'}))  # a forja está apagada
    a.recusa('lugar', ('abrirBanca', {'cidade': 'mina'}))
    a.recusa('lugar', ('tratar', {'quem': 'porteiro', 'id': 'chamada', 'tipo': 'pede'}))
    a.recusa('campos', ('liberar', {'cls': 'priestess'}))
    a.recusa('etapa', ('contar', {'marca': 'fim4Contado'}))
    a.recusa('sem_luta', ('perder', {}))  # perder sem luta seria cura de graça
    a.recusa('sem_luta', ('repetirLuta', {'mapa': None}))
    for nome in ('constructor', '__proto__', 'toString', 'trazer', 'vencerTudo'):
        a.recusa('ato', (nome, {}))
    a.recusa('campos', ('comprarPocao', {'id': '__proto__'}))
    # o elite é do servidor, e o recomeço da luta não sorteia outro
    r = a.faz(('talvezElite', {'luta': SOLTA}), ('fotografarLuta', {'luta': SOLTA}))
    primeiro = r['resultados'][0]['resultado']
    for _ in range(8):
        r = a.faz(('retomarLuta', {}), ('talvezElite', {'luta': SOLTA}), ('fotografarLuta', {'luta': SOLTA}))
        assert r['resultados'][1]['resultado'] == primeiro
    a.faz(('apagarLuta', {}))
    # número que não é finito: 422, nunca 500
    def bruto(rota, texto):
        return a.c.post(f'/api/{rota}', content=texto.encode(), headers={'origin': SITE, 'content-type': 'application/json'}).status_code
    for ruim in ('1e999', '-1e999', 'NaN', 'Infinity', '9' * 400):
        for ato, dados in (('passarNoMapa', '{"ms":%s}'), ('mover', '{"mapa":[%s,1]}'), ('fotografarLuta', '{"luta":{"tipo":"bando","cidade":"ruinas","n":0,"onde":[%s,1]}}')):
            corpo = '{"ops":[{"n":%d,"id":"nao-finito-01","ato":"%s","dados":%s}]}' % (a.n + 1, ato, dados % ruim)
            assert bruto('jogo/atos', corpo) == 422, (ruim, ato)
        assert bruto('salvo', '{"salvo":{"versao":5,"moedas":%s}}' % ruim) == 422, ruim
        assert bruto('ranking/entrar', '{"uf":%s}' % ruim) == 422
    # limites do pedido
    assert a.post('jogo/atos', {'ops': a.ops(*[('mover', {'mapa': None})] * 101)}).status_code == 422
    assert a.post('jogo/atos', {'ops': []}).status_code == 422
    assert a.post('jogo/atos', {'ops': a.ops(('mover', {'mapa': 'x' * 70000}))}).status_code == 413
    assert a.c.post('/api/jogo/atos', json={'ops': a.ops(('mover', {'mapa': None}))}, headers={'origin': 'https://mal.example'}).status_code == 403
    fora = TestClient(main.app, base_url=SITE)
    assert fora.post('/api/jogo/atos', json={'ops': a.ops(('mover', {'mapa': None}))}, headers={'origin': SITE}).status_code == 401
    assert fora.post('/api/jogo/abrir', json={}, headers={'origin': SITE}).status_code == 401
    # a conta de outro: não há como dizer de quem é o pedido
    b = Jogador('Caio')
    antes = a.estado()
    assert b.post('jogo/atos', {'ops': b.ops(('mover', {'mapa': None})), 'conta': a.id}).status_code == 422
    b.faz(('mover', {'mapa': [3, 3]}))
    assert a.estado() == antes and b.post('jogo/abrir', {}).json()['salvo']['liberados'] == ['warrior']
    # limite de uso por conta
    velho, atos.POR_MINUTO['atos'] = atos.POR_MINUTO['atos'], 2
    atos.usos.clear()
    b.faz(('mover', {'mapa': None}))
    b.faz(('mover', {'mapa': None}))
    r = b.manda(b.ops(('mover', {'mapa': None})))
    assert r.status_code == 429 and r.headers['retry-after']
    passar(61)
    b.faz(('mover', {'mapa': None}))
    atos.POR_MINUTO['atos'] = velho
    print('trapaça: ok')


def queda():
    a = Jogador('Duda').turma()
    # dois pedidos iguais ao mesmo tempo: os dois recebem a mesma resposta, e paga-se uma vez
    for _ in range(4):
        herois = a.campo(HIST)
        passar(5)
        lote, de = a.ops(('vencer', {'herois': herois})), sql('SELECT xp_ranking FROM contas WHERE id = ?', a.id)[0][0]
        with ThreadPoolExecutor(2) as p:
            r = list(p.map(lambda _: a.post('jogo/atos', {'ops': lote}), range(2)))
        assert [x.status_code for x in r] == [200, 200] and r[0].json()['resultados'] == r[1].json()['resultados'], [x.text for x in r]
        a.n = lote[-1]['n']
        ganho = sql('SELECT xp FROM premios WHERE conta = ? AND n = ?', a.id, a.n)
        assert len(ganho) == 1 and sql('SELECT xp_ranking FROM contas WHERE id = ?', a.id)[0][0] == de + ganho[0][0]
    # o mesmo número de dois aparelhos: um entra, o outro recebe 409
    um, dois = a.ops(('abrirBau', {'n': 0})), a.ops(('abrirBau', {'n': 2}))
    with ThreadPoolExecutor(2) as p:
        r = list(p.map(lambda o: a.post('jogo/atos', {'ops': o}).status_code, (um, dois)))
    assert sorted(r) == [200, 409] and len(a.salvo()['baus']) == 1, r
    a.n = um[-1]['n']
    # o processo morre: o pedido seguinte sobe outro, sem perder nem repetir
    herois = a.campo(HIST)
    passar(5)
    atos.motor.processo.kill()
    lote = a.ops(('vencer', {'herois': herois}))
    xp = a.salvo()['xp']['warrior']
    assert a.manda(lote).status_code == 200 and a.salvo()['xp']['warrior'] > xp
    depois = a.estado()
    atos.motor.processo.kill()
    assert a.manda(lote).status_code == 200 and a.estado() == depois  # repetido não precisa nem do Node
    # morre no meio do pedido, ou não responde: 503, nada gravado, e o mesmo pedido entra depois
    herois = a.campo(HIST)
    passar(5)
    lote, antes, certo = a.ops(('vencer', {'herois': herois})), a.estado(), atos.COMANDO
    for ruim in ('process.stdin.once("data", () => process.exit(1))', 'process.stdin.resume()', 'process.stdin.once("data", () => console.log("lixo"))'):
        atos.motor.desligar()
        atos.COMANDO, t = [atos.NODE, '-e', ruim], time.time()
        r = a.manda(lote)
        assert r.status_code == 503 and r.headers['retry-after'] and time.time() - t < 8 and a.estado() == antes, (ruim, r.text)
    atos.motor.desligar()
    atos.COMANDO = certo
    assert a.manda(lote).status_code == 200 and a.estado()[2][0][0] == antes[2][0][0] + 1
    # o filho parado (não lê nem responde), com um pedido maior que o cano: 503 no prazo, e os outros voltam a ser atendidos
    z, outro = Jogador('Zeca'), Jogador('Yara')
    outro.faz(('mover', {'mapa': None}))
    os.kill(atos.motor.processo.pid, signal.SIGSTOP)
    preso = atos.motor.processo
    t, solto = time.time(), []
    fio = threading.Thread(target=lambda: solto.append(z.post('salvo', {'salvo': {'versao': 5, 'x': 'y' * 200000}})), daemon=True)
    fio.start()
    fio.join(10)
    travou = fio.is_alive()
    if travou:
        preso.kill()
        fio.join(10)
    assert not travou and solto[0].status_code == 503 and solto[0].headers['retry-after'] and time.time() - t < 8, (travou, solto)
    assert preso.poll() is not None and outro.faz(('mover', {'mapa': [2, 2]}))
    print('corridas e queda do Node: ok')


def conta():
    # progresso adulterado na importação: entra só o que o próprio jogo aceita
    a = Jogador('Eva')
    sujo = {'versao': 5, 'xp': {'warrior': 10**30, 'mage': -5, 'x': 9}, 'moedas': 10**12, 'brasas': 99, 'etapa': 999, 'vagas': 50, 'admin': True,
            'bolsa': [{'id': 'espada-do-mal', 'r': 'lendario'}, {'id': 'espadao', 'r': 'divino'}, {'id': 'espadao', 'r': 'raro', 'atk': 999, 'm': 99}],
            'veste': {'warrior': {'arma': {'id': 'cajado-cristal', 'r': 'comum'}}}, 'pocoes': {'brasa-vida': 500}, 'runas': {'fogo': 500, 'caos': 3},
            'vida': {'warrior': 10**9}, 'liberados': ['mage', 'deus'], 'grupo': ['deus'],
            'luta': {'solta': None, 'moedas': 999999, 'vida': {}, 'mp': {}, 'pocoes': {'brasa-vida': 500}}}  # a foto é do aparelho: passa pelos mesmos tetos
    assert a.post('jogo/abrir', {}).json() == {'salvo': None, 'n': 0, 'resumo': None, 'importacao_disponivel': True, 'ranking': {'ligado': False, 'uf': None}}
    r = a.post('salvo', {'salvo': sujo})
    assert r.status_code == 200, r.text
    d = a.salvo()
    assert d['xp']['warrior'] == 10**7 and d['xp']['mage'] == 0 and 'x' not in d['xp'] and 'admin' not in d and 'luta' not in d
    assert d['brasas'] == 0 and d['etapa'] == 0 and d['vagas'] == 0 and d['moedas'] == 999999 and d['liberados'] == ['warrior', 'mage']
    assert d['pocoes']['brasa-vida'] == 3 and d['runas']['fogo'] == 99, (d['pocoes'], d['runas'])
    assert d['bolsa'] == [{'id': 'espadao', 'r': 'raro'}, {'id': 'cajado-cristal', 'r': 'comum'}], d['bolsa']
    assert [(i['id'], i.get('m')) for i in d['bolsa']] == [('espadao', None), ('cajado-cristal', None)] and d['pocoes']['brasa-vida'] == 3 and d['runas']['fogo'] == 99
    assert sql('SELECT xp_ranking FROM contas WHERE id = ?', a.id) == [(0,)] and sql('SELECT count(*) FROM premios WHERE conta = ?', a.id) == [(0,)]
    assert a.post('salvo', {'salvo': {'versao': 5}}).status_code == 403 and a.post('jogo/abrir', {}).json()['importacao_disponivel'] is False
    b = Jogador('Fred')
    with ThreadPoolExecutor(2) as p:
        r = list(p.map(lambda _: b.post('salvo', {'salvo': {'versao': 5, 'moedas': 10}}).status_code, range(2)))
    assert sorted(r) == [200, 403] and sql('SELECT revisao FROM salvos WHERE conta = ?', b.id) == [(1,)], r
    # jogo de versão antiga continua abrindo
    c = Jogador('Gil')
    assert c.post('salvo', {'salvo': {'versao': 2, 'xp': 200, 'armas': {}}}).status_code == 200 and c.salvo()['versao'] == 6 and c.salvo()['xp']['warrior'] == 200

    # a torre rende pelo dia do servidor
    t = Jogador('Hugo')
    assert t.post('salvo', {'salvo': {'versao': 5, 'etapa': 8, 'torre': 'caida', 'moedas': 500, 'liberados': ['warrior', 'mage', 'rogue', 'dwarf'],
                                        'grupo': ['warrior', 'mage', 'rogue', 'dwarf']}}).status_code == 200
    t.faz(('erguerTorre', {}))
    t.recusa('regra', ('recolherTorre', {}))
    passar(86400)
    assert t.faz(('recolherTorre', {}))['resultados'][0]['resultado'] == {'xp': 60, 'moedas': 30}
    t.recusa('regra', ('recolherTorre', {}))
    passar(30 * 86400)
    assert t.faz(('recolherTorre', {}))['resultados'][0]['resultado']['xp'] == 180  # junta no máximo três dias
    assert sql('SELECT xp_ranking FROM contas WHERE id = ?', t.id) == [(4 * 60 + 4 * 180,)], (sql('SELECT xp_ranking FROM contas WHERE id = ?', t.id), t.salvo()['xp'])

    # banco como o de antes: migra, não perde nada e roda duas vezes
    antigo = os.path.join(pasta, 'antigo.db')
    with closing(sqlite3.connect(antigo)) as con, con:
        con.executescript("""
            CREATE TABLE contas (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE, apelido TEXT NOT NULL UNIQUE COLLATE NOCASE,
                senha TEXT NOT NULL, termos_versao TEXT NOT NULL, aceite_em INTEGER NOT NULL, maior_de_13 INTEGER NOT NULL CHECK (maior_de_13 = 1),
                criada_em INTEGER NOT NULL, importado_em INTEGER);
            CREATE TABLE salvos (conta INTEGER PRIMARY KEY REFERENCES contas ON DELETE CASCADE, revisao INTEGER NOT NULL, gravado_em INTEGER NOT NULL,
                dados TEXT NOT NULL, xp INTEGER NOT NULL, nivel INTEGER NOT NULL, brasas INTEGER NOT NULL,
                antes_dados TEXT, antes_revisao INTEGER, antes_gravado_em INTEGER);
            INSERT INTO contas VALUES (7, 'velha@exemplo.com', 'Velha', 'x', '1', 1, 1, 1, 100);
            INSERT INTO salvos VALUES (7, 3, 100, '{"versao":5,"moedas":50,"estranho":1}', 0, 1, 0, NULL, NULL, NULL);""")
    certo, contas.BANCO = contas.BANCO, antigo
    for _ in range(2):
        contas.abrir().close()
    with ThreadPoolExecutor(8) as p:
        list(p.map(lambda _: contas.abrir().close(), range(16)))
    with contas.banco(gravar=False) as con:
        assert con.execute('SELECT email, importado_em, xp_ranking, ranking_ligado, uf FROM contas').fetchall() == [('velha@exemplo.com', 100, 0, 0, None)]
        assert con.execute('SELECT revisao, n, aux, heroi, dados FROM salvos').fetchone()[:4] == (3, 0, None, None)
        assert con.execute('PRAGMA integrity_check').fetchone() == ('ok',)
    r = atos.aplicar(7, [atos.Operacao(n=1, id='migrada-000001', ato='mover', dados={'mapa': [1, 2]})])
    assert r['n'] == 1 and r['resumo']['moedas'] == 50, r
    contas.BANCO = certo
    print('importação, torre e migração: ok')

    # toda função de progresso.js tem ato ou está na lista das que só leem
    saida = subprocess.run([atos.NODE, '--input-type=module', '-e', """const r = await import(process.argv[1]), P = await import(process.argv[2]);
        console.log(JSON.stringify({ atos: Object.keys(r.ATOS), leem: r.SO_LEITURA, funcoes: Object.keys(P).filter((k) => typeof P[k] === 'function') }));""",
                            (AQUI / 'regras.mjs').as_uri(), (AQUI.parent / 'jogo/js/progresso.js').as_uri()], capture_output=True, text=True, check=True, timeout=30)
    x = json.loads(saida.stdout)
    sobra = set(x['funcoes']) - set(x['atos']) - set(x['leem'])
    assert not sobra, f'função de progresso.js sem ato: {sorted(sobra)}'
    assert not set(x['leem']) - set(x['funcoes']) and not set(x['atos']) & set(x['leem'])
    assert set(x['atos']) - set(x['funcoes']) == {'mover', 'contar'}, set(x['atos']) - set(x['funcoes'])  # o que as cenas mudam sem função
    # o que as cenas mudam direto em `jogo` é só o que virou ato
    import re
    direto = set()
    for f in (AQUI.parent / 'jogo/js').rglob('*.js'):
        if f.name != 'progresso.js':
            direto |= set(re.findall(r'\b(?:jogo|salvo)(\.\w+|\[\w+\])\s*(?:=(?!=)|\+=|-=|\+\+|--)', f.read_text()))
    assert direto <= {'.mapa', '.intro', '[marca]'}, direto
    print('lista de atos: ok')

    # a cópia que vai para o servidor: os arquivos da lista e um package.json, no Node sem a detecção de módulo (como o 20 da VPS)
    lista = json.loads(subprocess.run([atos.NODE, '--input-type=module', '-e', 'console.log(JSON.stringify((await import(process.argv[1])).ARQUIVOS))',
                                       (AQUI / 'regras.mjs').as_uri()], capture_output=True, text=True, check=True, timeout=30).stdout)
    copia = Path(pasta) / 'copia'
    for nome in lista:
        (copia / nome).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(AQUI.parent / 'jogo' / nome, copia / nome)
    shutil.copy(AQUI / 'regras.mjs', Path(pasta) / 'regras.mjs')
    pedido = json.dumps({'agora': INICIO, 'ops': [{'ato': 'liberar', 'dados': {'cls': 'mage'}}]}) + '\n'

    def roda(pasta_jogo):
        ambiente = {'PATH': os.environ['PATH'], 'FORJA_JOGO': str(pasta_jogo), 'NODE_OPTIONS': '--max-old-space-size=128'}
        return subprocess.run([atos.NODE, '--no-experimental-detect-module', str(Path(pasta) / 'regras.mjs')], input=pedido, capture_output=True,
                              text=True, env=ambiente, timeout=30)
    assert roda(copia).returncode != 0  # sem o package.json o Node 20 não carrega
    (copia / 'package.json').write_text('{"type": "module"}\n')
    r = roda(copia)
    assert r.returncode == 0 and json.loads(r.stdout)['salvo']['liberados'] == ['warrior', 'mage'], r.stderr
    r = roda(Path(pasta) / 'nao-existe')
    assert r.returncode == 1 and 'FORJA_JOGO' in r.stderr and 'js/progresso.js' in r.stderr, r.stderr
    print('cópia do servidor: ok')


def ranking():
    pedir = lambda j: j.c.get('/api/ranking').json()
    ninguem = TestClient(main.app, base_url=SITE)
    a, b, c = Jogador('Iara').turma(), Jogador('Joao').turma(), Jogador('Kika')
    assert c.post('salvo', {'salvo': {'versao': 5, 'xp': {'warrior': 50000}, 'brasas': 6}}).status_code == 200
    a.historia()
    passar(10)
    b.historia()
    assert ninguem.get('/api/ranking').json() == {'ranking': [], 'eu': None}  # começa desligado
    assert pedir(a)['eu'] == {'ligado': False, 'uf': None, 'xp': 120, 'posicao': None}
    for ruim in ({'uf': 'XX'}, {'uf': '<b>'}, {'uf': 5}):
        assert a.post('ranking/entrar', ruim).status_code == 422
    assert ninguem.post('/api/ranking/entrar', json={}, headers={'origin': SITE}).status_code == 401
    assert a.post('ranking/entrar', {'uf': 'SP'}).status_code == 200 and b.post('ranking/entrar', {}).status_code == 200 and c.post('ranking/entrar', {}).status_code == 200
    r = ninguem.get('/api/ranking')
    assert r.headers['cache-control'] == 'no-store'
    assert r.json()['ranking'] == [{'posicao': 1, 'apelido': 'Iara', 'uf': 'SP', 'heroi': 'warrior', 'nivel': 1, 'brasas': 0, 'xp': 120},
                                   {'posicao': 2, 'apelido': 'Joao', 'uf': None, 'heroi': 'warrior', 'nivel': 1, 'brasas': 0, 'xp': 120}], r.text
    assert 'exemplo.com' not in r.text and '"id"' not in r.text and 'conta' not in r.text  # empate: quem chegou antes; o importado não soma
    assert pedir(b)['eu']['posicao'] == 2 and pedir(c)['eu'] == {'ligado': True, 'uf': None, 'xp': 0, 'posicao': None}
    b.historia()
    assert [x['apelido'] for x in pedir(a)['ranking']] == ['Joao', 'Iara'] and pedir(a)['eu']['posicao'] == 2
    antes = pedir(b)['eu']['xp']
    b.faz(('comecarNovo', {}))
    assert b.salvo()['xp']['warrior'] == 0 and pedir(b)['eu']['xp'] == antes  # a coluna não desce
    b.turma().historia()
    assert pedir(b)['eu']['xp'] > antes
    premios = sql('SELECT em, xp FROM premios WHERE conta = ? ORDER BY n', b.id)
    assert len(premios) == 3 and all(em >= int(INICIO) and xp > 0 for em, xp in premios) and sum(x for _, x in premios) == pedir(b)['eu']['xp']
    d = b.c.get('/api/conta/dados').json()
    assert d['ranking']['xp'] == pedir(b)['eu']['xp'] and len(d['premios']) == 3 and d['atos']
    assert a.post('ranking/sair', {}).status_code == 200
    assert [x['apelido'] for x in pedir(a)['ranking']] == ['Joao'] and pedir(a)['eu'] == {'ligado': False, 'uf': None, 'xp': 120, 'posicao': None}
    with contas.banco() as con:
        con.execute('DELETE FROM contas WHERE id = ?', (b.id,))
    assert [sql(f'SELECT count(*) FROM {t} WHERE conta = ?', b.id)[0][0] for t in ('salvos', 'atos', 'premios')] == [0, 0, 0] and pedir(a)['ranking'] == []

    # missão e torre que vieram prontas do aparelho rendem no jogo, e não no ranking; o que se faz depois da conta conta
    f = Jogador('Lula')
    turma = ['warrior', 'mage', 'rogue', 'dwarf']
    forjado = {'versao': 5, 'liberados': turma, 'grupo': turma, 'etapa': 16, 'torre': 'nossa', 'guarda': 1,
               'missoes': {'quadro': ['chao'], 'ativa': {'id': 'chao', 'p': {'lutas': 2}}, 'pessoas': {'horta': {'p': {'lutas': 2}, 'feita': False}}}}
    assert f.post('salvo', {'salvo': forjado}).status_code == 200
    pontos, xp = lambda: pedir(f)['eu']['xp'], lambda: sum(f.salvo()['xp'].values())
    for ato in (('tratar', {'quem': 'campones', 'id': 'horta', 'tipo': 'entrega'}), ('receber', {'cidade': 'vila'}), ('recolherTorre', {})):
        antes = xp()
        f.faz(ato)
        assert xp() > antes and pontos() == 0, (ato, pontos())
    passar(86400)
    f.faz(('recolherTorre', {}))
    assert pontos() > 0
    print('ranking: ok')


def igual():
    """Os mesmos atos, direto no progresso.js e pelo servidor, com a mesma semente."""
    atos.motor.desligar()
    certo, semente = atos.COMANDO, 184  # semente em que os 2.000 atos passam por todos os tipos
    atos.COMANDO = [atos.NODE, str(AQUI / 'testar_atos.mjs'), 'servidor', str(semente)]
    hora[0] = INICIO
    atos.usos.clear()
    r = subprocess.run([atos.NODE, str(AQUI / 'testar_atos.mjs'), 'direto', str(semente), '2000', str(INICIO)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-2000:]
    direto = json.loads(r.stdout)
    feitos = [o['ato'] for o in direto['ops'] if o['ato'] != '_dia']
    faltaram = set(atos_conhecidos()) - set(feitos)
    a = Jogador('Lia')
    lote = []

    def manda():
        if not lote:
            return
        passar(7)
        r = a.manda(a.ops(*lote))
        assert r.status_code == 200, (r.text, lote, a.n)
        lote.clear()

    for o in direto['ops']:
        if o['ato'] == '_dia':
            manda()
            passar(86400)
            continue
        if o['ato'] in ('vencer', 'perder') or len(lote) == 30:  # o jogo só luta depois de o servidor confirmar a luta
            manda()
        anterior = lote[-1][0] if lote else None
        if anterior in atos.SORTEIAM and not (anterior == 'talvezElite' and o['ato'] == 'fotografarLuta'):
            manda()  # ato com sorteio fecha o lote
        lote.append((o['ato'], o['dados']))
        if len(lote) > 1 and lote[-2][0] == 'talvezElite':
            manda()
    manda()
    servidor = a.salvo()
    for d in (servidor, direto['salvo']):  # carregar o salvo põe os bandos vencidos e as conversas ouvidas em ordem: é o mesmo conjunto
        d['bandos'] = {c: sorted(v) for c, v in d['bandos'].items()}
        d['ouvidas'] = sorted(d['ouvidas'])
    diferentes = [k for k in set(servidor) | set(direto['salvo']) if servidor.get(k) != direto['salvo'].get(k)]
    assert not diferentes, {k: (direto['salvo'].get(k), servidor.get(k)) for k in diferentes}
    assert a.n == len(feitos) >= 1000 and not faltaram, (a.n, faltaram)
    atos.motor.desligar()
    atos.COMANDO = certo
    print(f'igual ao jogo: ok ({len(feitos)} atos de {len(set(feitos))} tipos, {feitos.count("vencer")} vitórias, etapa {servidor["etapa"]})')


def atos_conhecidos():
    r = subprocess.run([atos.NODE, '--input-type=module', '-e', 'console.log(JSON.stringify(Object.keys((await import(process.argv[1])).ATOS)))',
                        (AQUI / 'regras.mjs').as_uri()], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(r.stdout)


def sorteio():
    """Nada do que foi sorteado se desfaz, nem se vê sem pagar."""
    a = Jogador('Nina').turma()
    luta = {'luta': SOLTA}
    # ato com sorteio só no fim do lote: o palpite depois dele não desfaz nada, porque o lote nem chega a sortear
    certo, chamadas = atos.motor.chamar, []
    atos.motor.chamar = lambda p: chamadas.append(p) or certo(p)
    for lote in ([('abrirBau', {'n': 0}), ('equipar', {'i': 0, 'id': 'espadao', 'r': 'raro'})], [('abrirBau', {'n': 0}), ('mover', {'mapa': None})],
                 [('abrirBau', {'n': 0}), ('abrirBau', {'n': 2})], [('talvezElite', luta), ('mover', {'mapa': None})],
                 [('talvezElite', luta), ('fotografarLuta', {'luta': HIST})], [('talvezElite', luta), ('fotografarLuta', luta), ('apagarLuta', {})],
                 [('vencer', {'herois': []}), ('mover', {'mapa': None})], [('abrirBanca', {'cidade': 'vila'}), ('mover', {'mapa': None})],
                 [('receber', {'cidade': 'vila'}), ('mover', {'mapa': None})]):
        a.recusa('ordem', *lote)
    atos.motor.chamar = certo
    assert not chamadas and not a.salvo()['baus']

    print('ato com sorteio no fim do lote: ok')


def repetir():
    """A gravação falha (ou o processo cai) depois de sortear: repetir dá o mesmo resultado."""
    a = Jogador('Otto').turma()
    certo, gravar, visto = atos.motor.chamar, atos.gravar, []

    def guardar(pedido):
        visto.append(certo(pedido))
        return visto[-1]

    def falha(*_):
        raise atos.HTTPException(503, atos.OCUPADO)

    atos.motor.chamar, atos.gravar = guardar, falha
    lotes = [a.ops(('abrirBau', {'n': 0}))]
    assert a.manda(lotes[0]).status_code == 503 and not a.salvo()['baus']
    primeiro = visto[-1]['resultados'][0]['resultado']
    atos.motor.desligar()
    atos.gravar = gravar
    r = a.manda(lotes[0])
    assert r.status_code == 200 and r.json()['resultados'][0]['resultado'] == primeiro == visto[-1]['resultados'][0]['resultado'], (primeiro, r.text)
    atos.motor.chamar = certo
    for n in range(1, 8):  # e o mesmo vale para outros sorteios
        lote = a.ops(('abrirBau', {'n': n}))
        atos.motor.chamar, atos.gravar = guardar, falha
        assert a.manda(lote).status_code in (503, 422)
        atos.motor.chamar, atos.gravar = certo, gravar
        r = a.manda(lote)
        if r.status_code == 200:
            assert r.json()['resultados'][0]['resultado'] == visto[-1]['resultados'][0]['resultado']
    assert len(sql('SELECT semente FROM contas WHERE id = ?', a.id)[0][0]) == 64
    assert 'semente' not in a.c.get('/api/conta/dados').text and sql('SELECT semente FROM contas WHERE id = ?', a.id)[0][0] not in a.c.get('/api/conta/dados').text

    print('repetir depois de falha: ok')


def baus():
    """Os 12 baús do mapa. Os que mudaram de região na 0.15.0 ainda abrem pela região antiga: o jogo 0.14.0 os pede dali, e uma recusa derruba a fila dele."""
    antes = {'vila': (0, 1, 2, 3), 'floresta': (4, 5, 6, 7), 'ruinas': (8, 9, 10, 11)}
    for nome, etapa, abrem in (('Bauvila', 1, antes['vila']), ('Baufloresta', 4, antes['vila'] + antes['floresta']), ('Bauruinas', 8, range(12)), ('Bautudo', 24, range(12))):
        j = com_tudo(nome, brasas=0 if etapa < 8 else 1, nivel_xp=100, etapa=etapa, torre='aberta' if etapa >= 8 else None, bandos={})
        for n in set(range(12)) - set(abrem):
            j.recusa('lugar', ('abrirBau', {'n': n}))
        for n in abrem:
            j.faz(('mover', {'mapa': None}), ('abrirBau', {'n': n}))
        assert sorted(j.salvo()['baus']) == sorted(abrem), (nome, j.salvo()['baus'])
        j.recusa('regra', ('abrirBau', {'n': 0}))
    print('baús: ok')


def elite():
    """Um sorteio por região, que não se troca sem vencer."""
    a = Jogador('Nilo').turma()

    def pede(ref):
        return a.faz(('talvezElite', {'luta': ref}))['resultados'][0]['resultado']

    primeira, contagem = pede(SOLTA), a.salvo()['elites']
    for _ in range(40):
        assert pede(SOLTA) == primeira
    outra = {'tipo': 'solta', 'n': 4}
    for _ in range(10):  # trocar de luta não descarta o que saiu
        assert ('elite' in pede(outra)) == ('elite' in primeira)
        assert ('elite' in pede(SOLTA)) == ('elite' in primeira)
    livre = 0  # quem vence o time vira capitão: depois de perder, a volta seguinte usa outro grupo da região
    for largar in ('apagarLuta', 'fugir', 'perder') * 4:
        herois = a.campo({'tipo': 'solta', 'n': livre}, sorteia=True)
        passar(5 if largar == 'perder' else 0)  # a derrota pede o mesmo tempo mínimo da vitória
        a.faz((largar, {'herois': herois} if largar == 'fugir' else {}))
        livre += largar == 'perder'
        if largar == 'perder' and 'elite' in primeira:  # o elite que venceu virou capitão: o sorteio dele se gastou, e a região sorteia de novo
            assert not json.loads(sql('SELECT aux FROM salvos WHERE conta = ?', a.id)[0][0])['sorteios']
            primeira, contagem = pede({'tipo': 'solta', 'n': livre}), a.salvo()['elites']
        assert ('elite' in pede({'tipo': 'solta', 'n': livre})) == ('elite' in primeira), largar
    assert a.salvo()['elites'] == contagem
    herois = a.campo({'tipo': 'solta', 'n': livre}, sorteia=True)
    passar(5)
    a.faz(('vencer', {'herois': herois}))
    assert not json.loads(sql('SELECT aux FROM salvos WHERE conta = ?', a.id)[0][0])['sorteios']  # vencida a luta, a próxima sorteia

    # o que se fez numa luta recomeçada não se soma
    a.faz(('comecarNovo', {}))
    p = Jogador('Pia')
    assert p.post('salvo', {'salvo': {'versao': 5, 'liberados': ['warrior', 'mage', 'rogue', 'dwarf'], 'pocoes': {'pocao-vida': 1}}}).status_code == 200
    p.campo(HIST)
    p.faz(*[('gastarPocao', {'id': 'pocao-vida'}), ('retomarLuta', {})] * 20)
    assert json.loads(sql('SELECT aux FROM salvos WHERE conta = ?', p.id)[0][0])['memoria']['feitos'] == {}

    print('elite: ok')


def niveis():
    """Na Montanha, a XP e a luta guardada levam o nível do lugar; nas Ruínas, nada muda."""
    a = Jogador('Nara')
    turma = ['warrior', 'mage', 'rogue', 'dwarf']
    assert a.post('salvo', {'salvo': {'versao': 5, 'liberados': turma, 'grupo': turma, 'etapa': 16, 'brasas': 2, 'torre': 'aberta', 'xp': {c: 3400 for c in turma}}}).status_code == 200
    for n, regiao, xp in ((12, None, 68), (20, 'montanha', 132)):  # nas Ruínas um esqueleto e um guarda; na Montanha, o Espectro e o Gelo
        ref = {'tipo': 'solta', 'n': n, 'novos': True}
        herois = a.campo(ref, sorteia=True)
        solta = a.salvo()['luta']['solta']
        assert solta.get('regiao') == regiao and len(solta['grupo']) == 2, solta
        com_elite = any(t not in ('skeleton-warrior', 'temple-guard', 'ghost-wraith', 'ice-elemental') for t in solta['grupo'])
        passar(5)
        r = a.faz(('vencer', {'herois': herois}))['resultados'][0]['resultado']
        assert r['xp'] == xp if not com_elite else r['xp'] > xp, (n, r['xp'], solta)

    print('nível do lugar: ok')


def lista():
    """A lista dos atos com sorteio está completa: cada ato roda contando as chamadas ao sorteio."""
    # a semente e a quantidade são as que passam por todos os atos; com a história mais comprida ou um herói a mais, as antigas deixam atos de fora
    r = subprocess.run([atos.NODE, str(AQUI / 'testar_atos.mjs'), 'direto', '184', '2000', str(INICIO)], capture_output=True, text=True, check=True, timeout=60)
    r = subprocess.run([atos.NODE, str(AQUI / 'testar_atos.mjs'), 'medir', '184', str(INICIO)], input=json.dumps(json.loads(r.stdout)['ops']),
                       capture_output=True, text=True, check=True, timeout=60)
    medido = json.loads(r.stdout)
    assert set(medido['aceitos']) == set(atos_conhecidos()), set(atos_conhecidos()) - set(medido['aceitos'])
    assert set(medido['sorteiam']) == atos.SORTEIAM, (medido['sorteiam'], atos.SORTEIAM)
    print('lista dos atos com sorteio: ok')


def teto():
    a = Jogador('Rui').turma()

    def abrir():
        return a.campo(SOLTA, sorteia=True)

    ganhas, inicio = 0, hora[0]
    atos.usos.clear()
    while True:
        herois = abrir()
        passar(0.75)
        lote = a.ops(('vencer', {'herois': herois}))
        antes = a.estado()
        r = a.manda(lote)
        if r.status_code != 200:
            break
        ganhas += 1
        atos.usos.clear()  # aqui se mede o teto de vitórias, não o de pedidos
        assert ganhas < 100
    cabem = 60 + (hora[0] - inicio) / 6
    assert r.status_code == 429 and int(r.headers['retry-after']) >= 1 and 60 <= ganhas <= cabem, (ganhas, cabem, r.status_code, r.text)
    assert a.estado() == antes and a.salvo()['luta']  # a luta segue aberta
    atos.motor.desligar()
    assert a.manda(lote).status_code == 429  # está no banco, não na memória
    passar(int(r.headers['retry-after']))
    assert a.manda(lote).status_code == 200  # o mesmo pedido entra
    passar(3600)  # parado, a reserva volta até 60, e não passa disso
    herois = abrir()
    passar(1)
    a.faz(('vencer', {'herois': herois}))
    assert sql('SELECT vitorias_saldo FROM contas WHERE id = ?', a.id)[0][0] == 59
    print(f'teto de vitórias: ok ({ganhas} seguidas)')


def mina():
    """A Mina no servidor: o mapa em duas partes só se pede na ordem, o Orc Xamã não se enfrenta sem ele, e a 3ª brasa vem só do Xamã."""
    a = Jogador('Mina')
    turma = ['warrior', 'mage', 'rogue', 'dwarf']
    base = {'versao': 5, 'liberados': turma, 'grupo': turma, 'brasas': 2, 'torre': 'aberta', 'bandos': {'ruinas': [0, 1, 2]}, 'fim4Contado': True,
            'xp': {c: 9950 for c in turma}}
    feita = {'p': {}, 'feita': True}
    antigas = {k: feita for k in ('horta', 'aco', 'carga', 'ronda', 'pintinho', 'derruba')}
    assert a.post('salvo', {'salvo': {**base, 'etapa': 19, 'missoes': {'pessoas': antigas}}}).status_code == 200
    pede = lambda q, i: ('tratar', {'quem': q, 'id': i, 'tipo': 'pede'})
    a.recusa('regra', pede('aprendiz', 'mapa1'))  # antes da etapa 20
    a.recusa('etapa', ('contar', {'marca': 'fim5Contado'}))
    herois = a.campo(HIST)  # o Golem de Ferro não pede mapa
    passar(5)
    a.faz(('vencer', {'herois': herois}))
    assert a.salvo()['etapa'] == 20 and a.salvo()['brasas'] == 2
    a.faz(('contar', {'marca': 'fim5Contado'}))
    a.recusa('regra', pede('ferreira', 'mapa2'))  # falta a primeira folha
    a.faz(pede('aprendiz', 'mapa1'))
    a.recusa('regra', ('tratar', {'quem': 'aprendiz', 'id': 'mapa1', 'tipo': 'entrega'}))

    b = Jogador('Xama')
    sem = {**base, 'etapa': 23, 'fim5Contado': True}
    assert b.post('salvo', {'salvo': {**sem, 'missoes': {'pessoas': {**antigas, 'mapa1': feita}}}}).status_code == 200
    b.recusa('etapa', ('fotografarLuta', {'luta': HIST}))
    b.recusa('etapa', ('contar', {'marca': 'fim6Contado'}))
    b.faz(pede('ferreira', 'mapa2'))
    b.recusa('etapa', ('fotografarLuta', {'luta': HIST}))  # pedida não basta: falta entregar

    c = Jogador('Brasa')
    assert c.post('salvo', {'salvo': {**sem, 'missoes': {'pessoas': {**antigas, 'mapa1': feita, 'mapa2': feita}}}}).status_code == 200
    herois = c.campo(HIST)
    passar(5)
    c.faz(('vencer', {'herois': herois}))
    assert (c.salvo()['etapa'], c.salvo()['brasas']) == (24, 3), c.salvo()
    c.faz(('contar', {'marca': 'fim6Contado'}))
    print('Mina: ok')


def necro():
    """O Necromante no servidor: antes da 3ª brasa não entra (nem por salvo mexido); com ela, a missão anda na ordem, paga uma vez e a lanterna de prata se compra."""
    turma = ['warrior', 'mage', 'rogue', 'dwarf']
    feitas = {k: {'p': {}, 'feita': True} for k in ('horta', 'aco', 'carga', 'ronda', 'pintinho', 'cova', 'ferramentas', 'sono', 'vermelho', 'derruba', 'tonico', 'cerveja', 'subida', 'fermento', 'chamada')}
    base = {'versao': 5, 'liberados': turma, 'grupo': turma, 'etapa': 24, 'torre': 'aberta', 'bandos': {'ruinas': [0, 1, 2], 'mina': [0, 1, 2]}, 'moedas': 900,
            'fim4Contado': True, 'fim5Contado': True, 'fim6Contado': True, 'xp': {c: 9950 for c in turma}}
    trata = lambda q, tipo: ('tratar', {'quem': q, 'id': 'largar', 'tipo': tipo})

    a = Jogador('Cedo')
    mexido = {**base, 'brasas': 2, 'liberados': turma + ['necromancer'], 'grupo': turma[:3] + ['necromancer'], 'missoes': {'pessoas': {**feitas, 'largar': {'p': {'passo': 2}, 'feita': False}}}}
    assert a.post('salvo', {'salvo': mexido}).status_code == 200
    assert 'necromancer' not in a.salvo()['liberados'] and 'necromancer' not in a.salvo()['grupo'], a.salvo()['liberados']
    a.recusa('regra', ('alternarNoGrupo', {'cls': 'necromancer'}))
    a.recusa('regra', trata('necromancer', 'entrega'))
    a.recusa('regra', ('ouvir', {'nome': 'coveira3'}))

    b = Jogador('Brasa3')
    assert b.post('salvo', {'salvo': {**base, 'brasas': 3, 'missoes': {'pessoas': feitas}}}).status_code == 200
    b.recusa('regra', ('ouvir', {'nome': 'coveira3'}))  # falta a segunda
    b.faz(('ouvir', {'nome': 'coveira2'}))
    b.faz(('ouvir', {'nome': 'coveira3'}))
    b.recusa('regra', trata('necromancer', 'entrega'))
    b.faz(trata('necromancer', 'pede'))
    b.recusa('regra', trata('capataz', 'passo'))  # primeiro a Coveira
    b.faz(trata('coveira', 'passo'))
    b.faz(trata('capataz', 'passo'))
    moedas = b.salvo()['moedas']
    b.faz(trata('necromancer', 'entrega'))
    j = b.salvo()
    assert 'necromancer' in j['liberados'] and 'necromancer' not in j['grupo'] and j['moedas'] == moedas + 20, (j['liberados'], j['grupo'], j['moedas'])
    b.recusa('regra', trata('necromancer', 'entrega'))  # a outra aba não recebe de novo
    b.faz(('alternarNoGrupo', {'cls': 'mage'}), ('alternarNoGrupo', {'cls': 'necromancer'}))
    assert sorted(b.salvo()['grupo']) == sorted(['warrior', 'necromancer', 'rogue', 'dwarf'])
    compra = ('comprarArma', {'id': 'lanterna-prata'})
    b.faz(compra)
    assert b.salvo()['moedas'] < moedas + 20
    print('Necromante: ok')


def paladino():
    """O Paladino no servidor: antes da 4ª brasa não entra (nem por salvo mexido); entra no nível do grupo, veste o dele e as armas do Guerreiro, e nada mais."""
    turma = ['warrior', 'mage', 'rogue', 'dwarf']
    feitas = {k: {'p': {}, 'feita': True} for k in ('horta', 'aco', 'carga', 'ronda', 'pintinho', 'cova', 'largar')}
    xp = {'warrior': 9950, 'mage': 8250, 'rogue': 8250, 'dwarf': 8250}
    base = {'versao': 6, 'liberados': turma, 'grupo': turma, 'etapa': 26, 'torre': 'aberta', 'bandos': {'ruinas': [0, 1, 2], 'mina': [0, 1, 2]}, 'moedas': 900,
            'fim4Contado': True, 'fim5Contado': True, 'fim6Contado': True, 'xp': xp,
            'bolsa': [{'id': i, 'r': 'comum'} for i in ('espada-aco', 'warrior-escudo-5', 'warrior-corpo-5', 'paladin-corpo-5', 'martelo-ferro')]}
    trata = lambda q, tipo: ('tratar', {'quem': q, 'id': 'troca', 'tipo': tipo})
    veste = lambda j, item, **k: ('equipar', {'i': [x['id'] for x in j.salvo()['bolsa']].index(item), 'id': item, 'r': 'comum', **k})

    a = Jogador('PalCedo')  # salvo mexido com três brasas: não entra, não troca magia, não veste
    mexido = {**base, 'brasas': 3, 'liberados': turma + ['paladin'], 'grupo': turma[:3] + ['paladin'], 'missoes': {'pessoas': {**feitas, 'troca': {'p': {'passo': 2}, 'feita': False}}}}
    assert a.post('salvo', {'salvo': mexido}).status_code == 200
    assert 'paladin' not in a.salvo()['liberados'] and 'paladin' not in a.salvo()['grupo'], a.salvo()['liberados']
    a.recusa('regra', ('alternarNoGrupo', {'cls': 'paladin'}))
    a.recusa('regra', trata('paladin', 'entrega'))
    a.recusa('regra', ('ouvir', {'nome': 'hospedeira'}))
    a.recusa('regra', ('trocarMagia', {'cls': 'paladin', 'sai': 'golpe-de-luz', 'entra': 'guardar'}))
    a.recusa('regra', ('comprarLivro', {'id': 'escudada', 'cidade': 'montanha'}))
    a.recusa('regra', veste(a, 'paladin-corpo-5'))
    a.recusa('heroi', veste(a, 'espada-aco', cls='paladin'))

    b = Jogador('Brasa4')
    assert b.post('salvo', {'salvo': {**base, 'brasas': 4, 'missoes': {'pessoas': feitas}}}).status_code == 200
    assert b.salvo()['xp']['paladin'] == 0 and b.salvo()['veste']['paladin']['arma']['id'] == 'espada-gasta'
    b.recusa('regra', ('ouvir', {'nome': 'hospedeira'}))  # o pão é do Paladino, que ainda não veio
    b.recusa('regra', trata('paladin', 'entrega'))
    b.faz(trata('paladin', 'pede'))
    b.recusa('regra', trata('guarda', 'passo'))  # primeiro o Sineiro
    b.faz(trata('sineiro', 'passo'))
    b.faz(trata('guarda', 'passo'))
    moedas, antes, pontos = b.salvo()['moedas'], b.salvo()['xp'], lambda: sql('SELECT xp_ranking FROM contas WHERE id = ?', b.id)[0][0]
    de = pontos()
    b.faz(trata('paladin', 'entrega'))
    j = b.salvo()
    ganho = sum(j['xp'][c] - antes[c] for c in turma)
    assert pontos() - de == ganho > 0, (pontos() - de, ganho)  # o nível com que ele chega não foi ganho jogando: fica fora do ranking
    assert 'paladin' in j['liberados'] and 'paladin' not in j['grupo'] and j['moedas'] == moedas + 20, (j['liberados'], j['grupo'], j['moedas'])
    assert j['xp']['paladin'] == 9950, j['xp']  # o nível do grupo é o do mais alto: 15
    b.recusa('regra', trata('paladin', 'entrega'))  # a outra aba não recebe de novo
    b.faz(('ouvir', {'nome': 'hospedeira'}))
    b.faz(('alternarNoGrupo', {'cls': 'mage'}), ('alternarNoGrupo', {'cls': 'paladin'}))
    b.faz(('comprarLivro', {'id': 'clarao', 'cidade': 'vila'}))
    assert b.salvo()['magias']['paladin']['livros'] == {'clarao': 0}
    b.recusa('campos', veste(b, 'warrior-corpo-5', cls='paladin'))  # roupa do Guerreiro não serve
    b.recusa('campos', veste(b, 'martelo-ferro', cls='paladin'))
    b.recusa('campos', veste(b, 'espada-aco', cls='mage'))
    b.faz(veste(b, 'espada-aco', cls='paladin'))
    b.faz(veste(b, 'warrior-escudo-5', cls='paladin'))
    b.faz(veste(b, 'paladin-corpo-5'))
    d = b.salvo()['veste']
    assert (d['paladin']['arma']['id'], d['paladin']['apoio']['id'], d['paladin']['corpo']['id'], d['warrior']['arma']['id']) == ('espada-aco', 'warrior-escudo-5', 'paladin-corpo-5', 'espada-gasta'), d
    print('Paladino: ok')


def infesta():
    """A Infestação no servidor: começa e acaba pelas regras do jogo, a luta leva o nível e o visitante; e o elite da Mina paga a pedra de Fogo."""
    turma = ['warrior', 'mage', 'rogue', 'dwarf']
    antigas = {k: {'p': {}, 'feita': True} for k in ('horta', 'aco', 'carga', 'ronda', 'pintinho', 'derruba', 'mapa1', 'mapa2')}
    base = {'versao': 5, 'liberados': turma, 'grupo': turma, 'etapa': 19, 'brasas': 2, 'torre': 'aberta', 'bandos': {'ruinas': [0, 1, 2]}, 'fim4Contado': True,
            'missoes': {'pessoas': antigas}, 'xp': {c: 9950 for c in turma}}
    comuns_mina = {'orc-warrior', 'orc-berserker', 'stone-golem', 'moss-golem'}

    def entra(nome, **k):
        j = Jogador(nome)
        assert j.post('salvo', {'salvo': {**base, **k}}).status_code == 200
        return j

    def aberta(j, n):
        herois = j.campo({'tipo': 'solta', 'n': n, 'novos': True}, sorteia=True)
        return herois, j.salvo()['luta']['solta']

    def vence(j, herois):
        passar(5)
        return j.faz(('vencer', {'herois': herois}))['resultados'][0]['resultado']

    entra('Treze', xp={c: 8249 for c in turma}).recusa('regra', ('infestar', {}))  # a média do grupo ainda é 13
    entra('Passou', etapa=24, brasas=3).recusa('regra', ('infestar', {}))
    assert entra('Velho', etapa=24, brasas=3).salvo()['infesta'] == 'acabada'
    assert entra('Mexido', etapa=0, brasas=0, infesta='ligada').salvo()['infesta'] == ''

    a = entra('Neve')
    assert a.salvo()['infesta'] == ''
    a.faz(('infestar', {}))
    assert a.salvo()['infesta'] == 'ligada'
    a.recusa('regra', ('infestar', {}))  # a outra aba não começa de novo

    m = entra('Acompanha')  # sem a Infestação: na Mina o monstro acompanha a média do grupo (15); na Montanha, não
    assert [aberta(m, n)[1].get('piso', 0) for n in (15,)] == [15]
    m.faz(('retomarLuta', {}))
    assert aberta(m, 15)[1]['piso'] == 15
    m.faz(('apagarLuta', {}))
    assert 'piso' not in aberta(m, 20)[1]

    for n, mais, casa in ((15, 5, comuns_mina), (20, 10, {'ghost-wraith', 'ice-elemental'})):  # na Mina, +5; na Montanha, +10
        herois, solta = aberta(a, n)
        i, era = solta['visita']['i'], solta['visita']['era']
        # o primeiro só dá lugar ao visitante quando todos os outros são elites (de fora da `casa`)
        assert i > 0 or all(t not in casa for t in solta['grupo'][1:]), solta
        assert solta['mais'] == mais and era in casa and solta['grupo'][i] not in casa, solta
        a.recusa('em_luta', ('infestar', {}))
        a.faz(('retomarLuta', {}))
        assert aberta(a, n)[1] == solta  # recomeçar não troca o visitante nem o nível
        a.faz(('apagarLuta', {}))

    # o elite da Mina e a pedra de Fogo: com 5 vitórias na região ele é certo; a semente fixa repete o sorteio
    for k in range(60):
        e = entra(f'Fogo{k}', elites={'3': 5}, infesta='ligada')
        sql('UPDATE contas SET semente = ? WHERE id = ?', f'{k:064d}', e.id)
        herois, solta = aberta(e, 15)
        elites = [t for t in solta['grupo'] if t in ('golem-incandescente', 'golem-cinzas')]
        assert len(elites) == 1 and solta['grupo'].index(elites[0]) != solta['visita']['i'], solta
        ganho = vence(e, herois)
        if ganho.get('runa'):
            break
    assert ganho['runa'] == 'fogo' and e.salvo()['runas']['fogo'] == 1 and e.salvo()['elites']['3'] == 0, (ganho, e.salvo()['elites'])

    g = entra('Ferro', infesta='ligada')  # o chefe da Mina: +1 guardado na luta, e a XP junto (700 x 3,34/3,16)
    herois = g.campo(HIST)
    assert g.salvo()['luta']['mais'] == 1
    g.faz(('retomarLuta', {}))
    g.campo(HIST)
    assert g.salvo()['luta']['mais'] == 1
    assert vence(g, herois)['xp'] == 740 and g.salvo()['infesta'] == 'ligada'  # caiu o primeiro: continua

    d = entra('Duro', infesta='ligada', dificuldade='dificil')  # no Difícil o chefe não sobe, nem a XP
    herois = d.campo(HIST)
    assert 'mais' not in d.salvo()['luta']
    d.faz(('mudarDificuldade', {'dificuldade': 'padrao'}))  # a luta guardada acompanha a troca
    assert d.salvo()['luta']['mais'] == 1
    d.faz(('mudarDificuldade', {'dificuldade': 'dificil'}))
    assert 'mais' not in d.salvo()['luta']
    assert vence(d, herois)['xp'] == 700 and d.salvo()['infesta'] == 'ligada'

    x = entra('Fim', etapa=23, infesta='ligada', fim5Contado=True)
    vence(x, x.campo(HIST))
    assert (x.salvo()['etapa'], x.salvo()['infesta']) == (24, 'vencida'), x.salvo()['infesta']
    x.recusa('regra', ('infestar', {}))
    herois, solta = aberta(x, 15)
    assert 'mais' not in solta and 'visita' not in solta, solta

    sem = entra('Semela', etapa=23, fim5Contado=True)  # nunca teve: ao passar, fica 'acabada'
    herois = sem.campo(HIST)
    assert 'mais' not in sem.salvo()['luta']
    vence(sem, herois)
    assert sem.salvo()['infesta'] == 'acabada'
    print('Infestação: ok')


def montanha():
    """A Montanha (fase 7): as etapas 24 a 27, o mapa dos três ferreiros, o Golem Glacial e a 4ª brasa; e o jogo antigo, ainda aberto, não mexe nela."""
    turma = ['warrior', 'mage', 'rogue', 'dwarf']
    antigas = {k: {'p': {}, 'feita': True} for k in ('horta', 'aco', 'carga', 'ronda', 'pintinho', 'derruba', 'mapa1', 'mapa2')}
    # o jogo salvo como a 0.16.0 o deixa: versão 6, na etapa 24, sem nada da Montanha
    base = {'versao': 6, 'liberados': turma, 'grupo': turma, 'etapa': 24, 'brasas': 3, 'torre': 'aberta', 'bandos': {'ruinas': [0, 1, 2]}, 'moedas': 900,
            'fim4Contado': True, 'fim5Contado': True, 'fim6Contado': True, 'missoes': {'pessoas': antigas}, 'xp': {c: 14000 for c in turma}}

    def entra(nome, **k):
        j = Jogador(nome)
        assert j.post('salvo', {'salvo': {**base, **k}}).status_code == 200
        sql('UPDATE contas SET semente = ? WHERE id = ?', '7' * 64, j.id)  # o elite e o prêmio se repetem
        return j

    def luta(etapa):
        return {'tipo': 'historia', 'etapa': etapa}

    def vence(j, ref, invocados=None):
        herois = j.campo(ref, sorteia=ref['tipo'] == 'solta')
        passar(5)
        return j.faz(('vencer', {'herois': herois, **({'invocados': invocados} if invocados is not None else {})}))['resultados'][0]['resultado']

    trata = lambda q, i, tipo: ('tratar', {'quem': q, 'id': i, 'tipo': tipo})

    a = entra('Neve24')
    assert a.salvo()['etapa'] == 24 and a.salvo()['fim7Contado'] is False and a.salvo()['semMapaContado'] is False, a.salvo()
    # a 0.16.0 aberta não diz a etapa: não abre a luta da Montanha, nem com a etapa errada
    for ref in (HIST, luta(23), luta(25)):
        a.recusa('etapa', ('fotografarLuta', {'luta': ref}))
    a.recusa('etapa', ('contar', {'marca': 'fim7Contado'}))
    a.recusa('etapa', ('contar', {'marca': 'semMapaContado'}))
    for etapa, xp in ((24, 700), (25, 760), (26, 820)):
        antes = a.salvo()['xp']['warrior']
        assert vence(a, luta(etapa))['xp'] == xp and a.salvo()['etapa'] == etapa + 1 and a.salvo()['xp']['warrior'] == antes + xp
    # sem o mapa, o chefe não se enfrenta
    a.recusa('etapa', ('fotografarLuta', {'luta': luta(27)}))
    a.faz(('contar', {'marca': 'semMapaContado'}))
    # da 25 em diante o antigo lê como começo de jogo: nem um Novo jogo dele apaga, nem a primeira luta dele anda
    a.recusa('etapa', ('comecarNovo', {}))
    a.recusa('etapa', ('comecarNovo', {'etapa': 0}))
    assert a.salvo()['etapa'] == 27
    # o mapa, na ordem: cada parte pede a anterior
    a.recusa('regra', trata('ferreira', 'mapa4', 'pede'))
    a.recusa('regra', trata('fundidor', 'mapa5', 'pede'))
    a.faz(trata('aprendiz', 'mapa3', 'pede'))
    a.faz(trata('sineiro', 'mapa3', 'passo'))
    a.recusa('regra', trata('aprendiz', 'mapa3', 'entrega'))  # faltam os três bandos
    for n in (20, 21, 22):
        vence(a, {'tipo': 'solta', 'n': n, 'novos': True})
    assert sorted(a.salvo()['missoes']['pessoas']['mapa3']['p']['bandos']) == [20, 21, 22], a.salvo()['missoes']['pessoas']['mapa3']
    moedas = a.salvo()['moedas']
    a.faz(trata('aprendiz', 'mapa3', 'entrega'))
    assert a.salvo()['moedas'] == moedas + 130
    a.recusa('regra', trata('aprendiz', 'mapa3', 'entrega'))  # a outra aba não recebe de novo
    a.faz(trata('ferreira', 'mapa4', 'pede'))
    a.recusa('regra', trata('ferreira', 'mapa4', 'entrega'))
    herois = a.campo({'tipo': 'solta', 'n': 22, 'novos': True}, sorteia=True)
    passar(5)
    a.faz(('vencer', {'herois': herois, 'feitos': {'aparos': 8}}))
    a.faz(trata('ferreira', 'mapa4', 'entrega'))
    a.faz(trata('fundidor', 'mapa5', 'pede'))
    a.recusa('etapa', ('fotografarLuta', {'luta': luta(27)}))  # pedida não basta
    for n in (20, 21):
        vence(a, {'tipo': 'solta', 'n': n, 'novos': True})
    a.faz(trata('fundidor', 'mapa5', 'entrega'))
    a.recusa('regra', ('ouvir', {'nome': 'sineiro'}))  # o Sineiro só reconhece a cantiga com a 4ª brasa

    # o Golem Glacial: a luta é aberta com rede, vencida sem ela, e a fila sobe depois, uma vez só
    herois = a.campo(luta(27))
    assert a.salvo()['luta']
    passar(3600)
    lote = a.ops(('vencer', {'herois': herois, 'invocados': 1}), ('contar', {'marca': 'fim7Contado'}))
    xp, moedas = a.salvo()['xp']['warrior'], a.salvo()['moedas']
    r = a.manda(lote[:1])
    assert r.status_code == 200 and r.json()['resultados'][0]['resultado']['xp'] == 1100, r.text
    j = a.salvo()
    assert (j['etapa'], j['brasas'], j['xp']['warrior']) == (28, 4, xp + 1100) and j['moedas'] >= moedas + 200, (j['etapa'], j['brasas'], j['moedas'] - moedas)
    a.manda(lote)
    depois = a.estado()
    for _ in range(3):  # a resposta se perdeu: o aparelho manda de novo
        assert a.manda(lote).status_code == 200 and a.estado() == depois
    assert a.salvo()['fim7Contado'] is True and a.salvo()['etapa'] == 28
    a.faz(('ouvir', {'nome': 'sineiro'}))
    a.recusa('etapa', ('fotografarLuta', {'luta': luta(28)}))  # acabou o que há para contar

    # o segundo aparelho, atrasado, com a fila da mesma etapa: não paga de novo
    b = entra('Dois', etapa=25)
    herois = b.campo(luta(25))
    passar(5)
    um = b.ops(('vencer', {'herois': herois}))
    outro = [{**um[0], 'id': 'outro-aparelho-mont1'}]
    assert b.manda(um).status_code == 200
    antes = b.estado()
    assert b.manda(outro).status_code == 409 and b.estado() == antes and b.salvo()['etapa'] == 26

    # a luta aberta pelo jogo novo não é retomada nem vencida pelo antigo
    c = entra('Meio', etapa=26)
    c.campo(luta(26))
    c.recusa('etapa', ('retomarLuta', {}))
    c.faz(('retomarLuta', {'etapa': 26}))
    c.faz(('apagarLuta', {}))
    c.faz(('comecarNovo', {'etapa': 26}))
    assert c.salvo()['etapa'] == 0

    # na 24 o antigo ainda lê certo: o Novo jogo dele vale, e a fila que ele tinha das fases antigas também
    d = entra('Antigo24')
    d.faz(('comecarNovo', {}))
    assert d.salvo()['etapa'] == 0
    e = entra('Antigo23', etapa=23, brasas=2)
    assert vence(e, HIST)['xp'] == 900 and (e.salvo()['etapa'], e.salvo()['brasas']) == (24, 3)

    # sair encerra a sessão no servidor: o que estava na fila não entra
    f = entra('Saiu', etapa=24)
    herois = f.campo(luta(24))
    passar(5)
    lote, antes = f.ops(('vencer', {'herois': herois})), f.estado()
    cookie = f.c.cookies.get('__Host-forja')
    assert f.post('conta/sair', {}).status_code in (200, 204)
    f.c.cookies.set('__Host-forja', cookie)  # o cookie guardado não serve mais
    assert f.manda(lote).status_code in (401, 403) and f.estado() == antes
    print('Montanha: ok')


SETE = ['warrior', 'mage', 'rogue', 'dwarf', 'priestess', 'necromancer', 'paladin']


def com_tudo(nome, brasas=6, nivel_xp=2600, **k):
    "Uma conta com os sete heróis no nível 9, as cidades abertas e livres."
    j = Jogador(nome)
    salvo = {'versao': 6, 'liberados': SETE, 'grupo': SETE[:4], 'etapa': 24, 'brasas': brasas, 'torre': 'aberta', 'bandos': {'ruinas': [0, 1, 2]}, 'moedas': 5000,
             'xp': {c: nivel_xp for c in SETE}, **k}
    assert j.post('salvo', {'salvo': salvo}).status_code == 200
    return j


def monstros():
    """A virada da 0.16.0: o jogo novo marca o pedido e luta com os monstros novos; o antigo ainda aberto continua com os esqueletos de antes."""
    turma = ['warrior', 'mage', 'rogue', 'dwarf']
    base = {'versao': 5, 'liberados': turma, 'grupo': turma, 'etapa': 16, 'brasas': 2, 'torre': 'aberta', 'xp': {c: 9950 for c in turma}}

    def entra(nome):
        j = Jogador(nome)
        assert j.post('salvo', {'salvo': base}).status_code == 200
        return j

    def vence(j, ref):
        herois = j.campo(ref, sorteia=True)
        solta, luta = j.salvo()['luta']['solta'], json.loads(sql('SELECT aux FROM salvos WHERE conta = ?', j.id)[0][0])['luta']['luta']
        assert solta['grupo'] == luta['inimigos'], (solta, luta)
        passar(5)
        return luta['inimigos'], j.faz(('vencer', {'herois': herois}))['resultados'][0]['resultado']['xp']

    ossos = ['skeleton-warrior', 'temple-guard']
    velho, novo = entra('Antigo'), entra('Novato')
    assert vence(velho, {'tipo': 'solta', 'n': 20}) == (ossos, 126)
    assert vence(novo, {'tipo': 'solta', 'n': 20, 'novos': True}) == (['ghost-wraith', 'ice-elemental'], 132)
    for n, especies in ((23, {'shadow-stalker', 'dark-knight'}), (26, {'fire-elemental', 'blue-flame-elemental'})):
        assert set(vence(novo, {'tipo': 'solta', 'n': n, 'novos': True})[0]) == especies
    # a emboscada: cada jogo com os monstros que conhece
    for regiao, par in (('montanha', ['ghost-wraith', 'ice-elemental']), ('arcana', ['dark-knight', 'shadow-stalker']), ('vulcao', ['fire-elemental', 'blue-flame-elemental'])):
        ref = {'tipo': 'emboscada', 'regiao': regiao, 'monstros': par}
        velho.recusa('monstro', ('talvezElite', {'luta': ref}))
        assert vence(novo, {**ref, 'novos': True})[0] == par
        novo.recusa('monstro', ('talvezElite', {'luta': {**ref, 'monstros': ossos, 'novos': True}}))
        assert [t.replace('esqueleto-rubro', ossos[0]).replace('guarda-sangrento', ossos[1]) for t in vence(velho, {**ref, 'monstros': ossos})[0]] == ossos  # o elite dos Ossos ainda aparece
    # retomar a luta aberta não troca os monstros; o jogo antigo (outra aba) não recebe a luta que não sabe desenhar
    ref = {'tipo': 'solta', 'n': 21, 'novos': True}
    novo.campo(ref, sorteia=True)
    novo.faz(('retomarLuta', {}))
    novo.campo(ref, sorteia=True)
    assert novo.salvo()['luta']['solta']['grupo'] == ['ice-elemental'] * 2
    novo.faz(('retomarLuta', {}))
    novo.recusa('sem_luta', ('talvezElite', {'luta': {'tipo': 'solta', 'n': 21}}))
    novo.faz(('apagarLuta', {}))
    # quem começou antes da virada termina com o que começou, seja qual for o jogo
    velho.campo({'tipo': 'solta', 'n': 21}, sorteia=True)
    velho.faz(('retomarLuta', {}))
    velho.campo({'tipo': 'solta', 'n': 21, 'novos': True}, sorteia=True)
    assert set(velho.salvo()['luta']['solta']['grupo']) <= {'temple-guard', 'guarda-sangrento'}, velho.salvo()['luta']
    print('monstros novos: ok')


def regras():
    """Itens, forja, livros e jogo salvo, direto no jogo."""
    for caso in ('salvo', 'teto', 'sorteio', 'banca', 'acessorio', 'melhor', 'forja', 'livros', 'postos'):
        r = subprocess.run([atos.NODE, str(AQUI / 'testar_atos.mjs'), 'regras', caso], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, (caso, r.stderr[-2000:])
    print('regras de itens, forja, livros e salvo: ok')


def vestir():
    """Amuleto e fivela nos sete heróis, pelo servidor."""
    a = com_tudo('Vera', bolsa=[{'id': 'amuleto-5', 'r': 'comum'}] * 7 + [{'id': 'fivela-20', 'r': 'raro'}, {'id': 'espadao', 'r': 'raro'}])
    amuleto = {'i': 0, 'id': 'amuleto-5', 'r': 'comum'}
    a.recusa('heroi', ('equipar', amuleto))  # sem dizer quem
    for ruim in ('deus', 'constructor', '', None, 1, ['mage']):
        a.recusa('campos', ('equipar', {**amuleto, 'cls': ruim}))
    a.recusa('campos', ('equipar', {'i': 8, 'id': 'espadao', 'r': 'raro', 'cls': 'mage'}))  # o item com dono não muda de dono
    a.recusa('regra', ('equipar', {**amuleto, 'cls': 'mage', 'mao': 'apoio'}))
    for cls in SETE:
        a.faz(('equipar', {**amuleto, 'cls': cls}))
    d = a.salvo()
    assert all(d['veste'][c]['amuleto']['id'] == 'amuleto-5' for c in SETE) and 'amuleto' not in str(d['bolsa']), d['veste']
    a.recusa('item', ('equipar', {**amuleto, 'cls': 'mage'}))  # o pedido repetido não acha mais o item
    a.faz(('desequipar', {'cls': 'mage', 'lugar': 'amuleto'}))
    a.recusa('regra', ('desequipar', {'cls': 'mage', 'lugar': 'amuleto'}))
    # herói que não entrou não veste
    c = com_tudo('Vania', liberados=SETE[:4], grupo=SETE[:4], bolsa=[{'id': 'fivela-20', 'r': 'raro'}])
    c.recusa('heroi', ('equipar', {'i': 0, 'id': 'fivela-20', 'r': 'raro', 'cls': 'priestess'}))
    print('amuleto e fivela: ok')


def forja():
    """Melhoria até +9 e arma rara: tetos, preços, lugar e cidade conferidos no servidor."""
    veste = {'warrior': {'arma': {'id': 'espada-aco', 'r': 'lendario'}, 'corpo': {'id': 'warrior-corpo-5', 'r': 'comum'}, 'fivela': {'id': 'fivela-5', 'r': 'comum'}}}
    a = com_tudo('Fabio', veste=veste)
    sobe = lambda lugar, cidade, cls='warrior': ('melhorar', {'cls': cls, 'lugar': lugar, 'cidade': cidade})
    for ruim in ({'lugar': 'anel'}, {'lugar': '__proto__'}, {'cidade': 'lua'}, {'cidade': None}, {'lugar': 9}, {'nivel': 9}, {'preco': 0}):
        a.recusa('campos', ('melhorar', {'cls': 'warrior', **ruim}))
    for ruim in ('1e999', 'NaN'):
        corpo = '{"ops":[{"n":%d,"id":"nao-finito-02","ato":"melhorar","dados":{"cls":"warrior","cidade":%s}}]}' % (a.n + 1, ruim)
        assert a.c.post('/api/jogo/atos', content=corpo, headers={'origin': SITE, 'content-type': 'application/json'}).status_code == 422
    a.recusa('lugar', sobe('arma', 'vulcao'))  # não há forja
    for lugar in ('amuleto', 'fivela', 'apoio', 'cabeca'):
        a.recusa('regra', sobe(lugar, 'mina'))
    a.faz(('melhorar', {'cls': 'warrior'}), sobe('arma', 'vila'), sobe('arma', 'vila'))  # o jogo de antes manda só o herói
    a.recusa('regra', sobe('arma', 'vila'))
    a.faz(*[sobe('arma', 'ruinas')] * 3)
    a.recusa('regra', sobe('arma', 'ruinas'))
    a.faz(*[sobe('arma', 'mina')] * 3)
    a.recusa('regra', sobe('arma', 'montanha'))  # lendário para no +9
    a.faz(*[sobe('corpo', 'mina')] * 3)
    a.recusa('regra', sobe('corpo', 'mina'))  # comum para no +3
    d = a.salvo()
    assert d['moedas'] == 5000 - 1050 - 90 and d['veste']['warrior']['arma']['m'] == 9 and d['veste']['warrior']['corpo']['m'] == 3, d['moedas']
    # a cidade da forja tem de estar aberta: fornalha apagada e cidade tomada
    b = com_tudo('Fria', brasas=2, veste=veste)
    for cidade in ('mina', 'montanha', 'arcana'):
        b.recusa('lugar', sobe('arma', cidade))
    c = com_tudo('Cercada', brasas=1, veste=veste, bandos={})
    c.recusa('lugar', sobe('arma', 'ruinas'))
    s = com_tudo('Sem', liberados=SETE[:4], grupo=SETE[:4])
    s.recusa('heroi', sobe('arma', 'mina', 'priestess'))
    # dois pedidos ao mesmo tempo, com dinheiro para um: paga uma vez
    p = com_tudo('Pouco', veste=veste, moedas=50)
    lote = p.ops(sobe('arma', 'mina'))
    with ThreadPoolExecutor(2) as ex:
        r = list(ex.map(lambda _: p.post('jogo/atos', {'ops': lote}).status_code, range(2)))
    assert r == [200, 200] and p.salvo()['moedas'] == 0 and p.salvo()['veste']['warrior']['arma']['m'] == 1, (r, p.salvo()['moedas'])
    p.n = lote[-1]['n']
    p.recusa('regra', sobe('arma', 'mina'))
    # arma de loja: comum ou rara, na cidade dela
    q = com_tudo('Quica', brasas=4, moedas=2250)
    for ruim in ('epico', 'lendario', 'RARO', None, 3):
        q.recusa('campos', ('comprarArma', {'id': 'espada-sol', 'r': ruim}))
    q.recusa('lugar', ('comprarArma', {'id': 'lamina-osso'}))  # a forja da Arcana está apagada
    q.recusa('lugar', ('comprarArma', {'id': 'espada-celeste'}))  # o Vulcão não tem loja de armas
    q.recusa('regra', ('comprarArma', {'id': 'espadao'}))  # não é de loja
    q.faz(('comprarArma', {'id': 'espada-sol', 'r': 'raro'}))
    q.faz(('comprarArma', {'id': 'espada-geada'}))
    assert q.salvo()['moedas'] == 150 and [(x['id'], x['r']) for x in q.salvo()['bolsa']][:2] == [('espada-geada', 'comum'), ('espada-sol', 'raro')], q.salvo()['bolsa']
    q.recusa('regra', ('comprarArma', {'id': 'espada-geada'}))  # sem moedas
    f = com_tudo('Fecha', brasas=2)
    f.recusa('lugar', ('comprarArma', {'id': 'espada-geada'}))  # a Ferreira está aberta, mas quem vende é o Fundidor
    print('forja e arma rara: ok')


def tenda():
    """Livros e espaços de magia pelo servidor."""
    a = com_tudo('Tina', brasas=2, moedas=400)
    livro = lambda i, cidade='vila': ('comprarLivro', {'id': i, 'cidade': cidade})
    for ruim in ({'id': 'nada'}, {'id': '__proto__'}, {'cidade': 'lua'}, {'degrau': 5}, {'preco': 0}):
        a.recusa('campos', ('comprarLivro', {'id': 'lanca', 'cidade': 'vila', **ruim}))
    a.recusa('lugar', livro('lanca', 'vulcao'))  # não há Tenda
    a.recusa('regra', livro('meteoro'))  # nível 10
    a.recusa('regra', livro('chama'))  # a da vila já veio com o nível
    a.faz(livro('lanca'))
    a.recusa('regra', livro('lanca'))  # repetido
    assert a.salvo()['moedas'] == 280 and a.salvo()['magias']['mage']['livros'] == {'lanca': 0}, a.salvo()['magias']
    # dois aparelhos pedem o mesmo livro com o mesmo número: um paga, o outro é avisado
    um, dois = a.ops(livro('lanca', 'ruinas')), a.ops(livro('lanca', 'mina'))
    with ThreadPoolExecutor(2) as ex:
        r = list(ex.map(lambda o: a.post('jogo/atos', {'ops': o}).status_code, (um, dois)))
    assert sorted(r) == [200, 409] and a.salvo()['moedas'] in (280 - 144, 280 - 168), (r, a.salvo()['moedas'])
    a.n += 1
    troca = lambda cls, sai, entra: ('trocarMagia', {'cls': cls, 'sai': sai, 'entra': entra})
    for ruim in ({'sai': 'nada'}, {'entra': None}, {'cls': 'deus'}, {'espacos': 9}):
        a.recusa('campos', ('trocarMagia', {'cls': 'mage', 'sai': 'chama', 'entra': 'lanca', **ruim}))
    a.recusa('regra', troca('mage', 'chama', 'meteoro'))
    assert a.salvo()['magias']['mage']['uso'] == ['chama', 'manto', 'furia']  # comprada com os espaços cheios, ficou fora
    a.faz(troca('mage', 'furia', 'lanca'))
    a.recusa('regra', troca('mage', 'furia', 'lanca'))
    a.faz(troca('mage', 'lanca', 'furia'))
    a.campo(SOLTA, sorteia=True)
    a.recusa('em_luta', troca('mage', 'lanca', 'furia'))
    a.recusa('em_luta', livro('quebra-guarda'))
    s = com_tudo('Sem2', liberados=SETE[:4], grupo=SETE[:4])
    s.recusa('regra', livro('luz'))  # a Sacerdotisa não entrou
    s.recusa('regra', troca('priestess', 'cura', 'fonte'))
    x = com_tudo('Longe', brasas=1, bandos={})
    x.recusa('lugar', livro('lanca', 'ruinas'))  # cidade tomada
    print('livros: ok')


def capitao():
    """Quem vence o time vira capitão pelas regras do jogo: o aparelho só diz contra qual quer lutar, e nada dele muda a força ou o prêmio."""
    turma = ['warrior', 'mage', 'rogue', 'dwarf']
    base = {'versao': 5, 'liberados': turma, 'grupo': turma, 'etapa': 4, 'brasas': 1, 'torre': 'aberta', 'xp': {c: 600 for c in turma}, 'fimContado': True,
            'missoes': {'pessoas': {k: {'p': {}, 'feita': True} for k in ('horta', 'aco', 'carga', 'ronda', 'pintinho')}}}

    def entra(nome, **k):
        j = Jogador(nome)
        assert j.post('salvo', {'salvo': {**base, **k}}).status_code == 200
        return j

    def abre(j, ref):
        return j.campo(ref, sorteia=ref['tipo'] in ('solta', 'emboscada')), j.salvo()['luta']['solta']

    def perde(j, ref):
        _, foto = abre(j, ref)
        passar(5)
        j.faz(('perder', {}))
        return foto

    def vence(j, herois):
        passar(5)
        ranking = lambda: sql('SELECT xp_ranking FROM contas WHERE id = ?', j.id)[0][0]
        antes = ranking()
        r = j.faz(('vencer', {'herois': herois}))['resultados'][0]
        return r['resultado'], ranking() - antes

    a = entra('Capa')
    caiu = [600, 1100]
    antes = a.salvo()
    for extra in ({'v': 3}, {'capitao': {'v': 3, 'n': 0}}, {'forca': 3}, {'monstros': ['green-slime']}):
        a.recusa('campos', ('fotografarLuta', {'luta': {'tipo': 'capitao', 'n': 0, **extra}}))
    a.recusa('campos', ('fotografarLuta', {'luta': {'tipo': 'capitao'}}))
    a.recusa('campos', ('fotografarLuta', {'luta': {'tipo': 'capitao', 'n': 0, 'id': 1}}))
    a.recusa('monstro', ('fotografarLuta', {'luta': {'tipo': 'capitao', 'n': 0}}))  # ninguém venceu ainda
    a.recusa('monstro', ('fotografarLuta', {'luta': {'tipo': 'capitao', 'id': 1}}))
    assert a.salvo() == antes

    primeira = perde(a, {'tipo': 'solta', 'n': 3})
    assert a.salvo()['capitaes'] == [{'n': 3, 'grupo': primeira['grupo'], 'v': 1}], a.salvo()['capitaes']
    a.recusa('monstro', ('talvezElite', {'luta': {'tipo': 'solta', 'n': 3}}))
    for v in (2, 3, 3):
        forte = a.salvo()['capitaes'][0]['v']
        assert perde(a, {'tipo': 'capitao', 'n': 3})['capitao'] == {'v': forte, 'n': 3}
        assert a.salvo()['capitaes'][0]['v'] == v, (v, a.salvo()['capitaes'])

    herois, foto = abre(a, {'tipo': 'capitao', 'n': 3})
    assert foto == {'n': 3, 'grupo': primeira['grupo'], 'capitao': {'v': 3, 'n': 3}}, foto
    a.faz(('retomarLuta', {}))
    assert abre(a, {'tipo': 'capitao', 'n': 3})[1] == foto  # interrompida, volta igual
    a.faz(('fugir', {'herois': herois}))
    assert a.salvo()['capitaes'][0]['v'] == 3  # fuga não conta

    a.faz(('mover', {'mapa': caiu}))
    herois, _ = abre(a, {'tipo': 'emboscada', 'regiao': 'vila', 'monstros': ['green-slime', 'blue-slime']})
    passar(5)
    a.faz(('perder', {}))
    novo = a.salvo()['capitaes'][-1]
    assert novo['id'] == 1 and novo['v'] == 1 and novo['em'] != caiu and novo['regiao'] == 'vila', novo  # ali havia um grupo a menos de 120 px
    assert a.salvo()['mapa'] is None
    herois, foto = abre(a, {'tipo': 'capitao', 'id': 1})
    assert foto == {'grupo': novo['grupo'], 'capitao': {'v': 1, 'id': 1}}, foto
    moedas = a.salvo()['moedas']
    ganho, no_ranking = vence(a, herois)
    tabela = json.loads(subprocess.run([atos.NODE, '--input-type=module', '-e',
                                        "const d=await import(process.argv[1]); await import(process.argv[2]); console.log(JSON.stringify(Object.fromEntries(Object.entries(d.INIMIGOS).map(([k,m])=>[k,[m.xp,m.moedas]]))))",
                                        (AQUI.parent / 'jogo/js/dados.js').as_uri(), (AQUI.parent / 'jogo/js/elites.js').as_uri()], capture_output=True, text=True, check=True, timeout=30).stdout)
    esperado = lambda grupo, f: (sum(int(tabela[t][0] * f + 0.5) for t in grupo), sum(int(tabela[t][1] * f + 0.5) for t in grupo))
    assert (ganho['xp'], ganho['moedas']) == esperado(novo['grupo'], 1.5) and a.salvo()['moedas'] == moedas + ganho['moedas'], (ganho, esperado(novo['grupo'], 1.5))
    assert no_ranking > 0 and [c.get('n') for c in a.salvo()['capitaes']] == [3], a.salvo()['capitaes']
    a.recusa('monstro', ('fotografarLuta', {'luta': {'tipo': 'capitao', 'id': 1}}))  # vencido, sumiu

    # bando, história e torre não criam
    b = entra('Bandido', etapa=8, brasas=1, bandos={})
    perde(b, {'tipo': 'bando', 'cidade': 'ruinas', 'n': 0})
    perde(b, HIST)
    perde(entra('Torreiro', torre='de-pe'), {'tipo': 'torre'})
    assert b.salvo()['capitaes'] == []

    # o elite que vence: o sorteio se gasta (um só Elite Superior por sorteio), e vencido ele solta a pedra sempre
    for k in range(40):
        e = entra(f'Elite{k}', elites={'0': 5})
        sql('UPDATE contas SET semente = ? WHERE id = ?', f'{k:064d}', e.id)
        foto = perde(e, {'tipo': 'solta', 'n': 3})
        assert any(t.startswith('slime-') for t in foto['grupo']), foto
        assert not json.loads(sql('SELECT aux FROM salvos WHERE conta = ?', e.id)[0][0]).get('sorteios'), 'o sorteio do elite ficou guardado'
        herois, _ = abre(e, {'tipo': 'capitao', 'n': 3})
        ganho, _ = vence(e, herois)
        assert ganho['runa'] == 'gelo' and e.salvo()['runas']['gelo'] == 1 and e.salvo()['capitaes'] == [], ganho
        if k == 7:
            break

    # o que veio do aparelho: o adulterado some ou é contido, e o que entra rende no jogo, mas não no ranking
    podre = [{'n': 0, 'grupo': ['red-slime'], 'v': 1}, {'n': 1, 'grupo': ['green-slime'], 'v': 9}, {'n': 2, 'grupo': ['green-slime'], 'v': 0.5},
             {'id': 5, 'em': [-10, 10], 'grupo': ['green-slime'], 'v': 1}, {'id': 6, 'em': [500, 1100], 'grupo': ['green-slime'] * 9, 'v': 1},
             {'n': 4, 'grupo': ['slime-geada', 'slime-glacial'], 'v': 3}, None, 7, 'x'] + [{'id': 100 + i, 'em': [500, 1100], 'grupo': ['green-slime'], 'v': 1} for i in range(3000)]
    s = entra('Sujo', capitaes=podre[:200] + [{'n': 3, 'grupo': ['slime-geada'], 'v': 3}])
    lidos = s.salvo()['capitaes']
    assert len(lidos) == 5 and all(c.get('n') is None for c in lidos), lidos  # só os cinco últimos de emboscada; o da posição 201 fica de fora
    t = entra('Trazido', capitaes=[{'n': 3, 'grupo': ['blue-slime'], 'v': 3}])
    herois, _ = abre(t, {'tipo': 'capitao', 'n': 3})
    ganho, no_ranking = vence(t, herois)
    assert ganho['xp'] == esperado(['blue-slime'], 2.5)[0] and no_ranking == 0, (ganho, no_ranking)
    perde(t, {'tipo': 'solta', 'n': 3})  # o que o servidor cria depois conta
    herois, _ = abre(t, {'tipo': 'capitao', 'n': 3})
    assert vence(t, herois)[1] > 0

    # derrota relâmpago: perder fortalece o capitão, então custa o mesmo tempo mínimo da vitória
    r = entra('Relampago')
    for ref in ({'tipo': 'solta', 'n': 3}, {'tipo': 'emboscada', 'regiao': 'vila', 'monstros': ['green-slime', 'blue-slime']}, {'tipo': 'capitao', 'n': 3}):
        passar(5)
        abre(r, ref)
        r.recusa('rapido', ('perder', {}))
        passar(0.5)
        r.recusa('rapido', ('perder', {}))
        passar(0.6)
        r.faz(('perder', {}))
    # e vencer o capitão pede o tempo vezes a força dele: com duas vitórias, 0,7 x 2
    passar(5)
    herois, foto = abre(r, {'tipo': 'capitao', 'n': 3})
    assert foto['capitao']['v'] == 2, foto
    passar(1.2)
    r.recusa('rapido', ('vencer', {'herois': herois}))
    passar(0.3)
    r.faz(('vencer', {'herois': herois}))

    # o ponto de onde o time caiu vem do aparelho: no mar, a espera é junto do começo do mapa, e não na primeira praia achada
    m = entra('Marujo')
    passar(5)
    m.faz(('mover', {'mapa': [3712, 0]}))
    perde(m, {'tipo': 'emboscada', 'regiao': 'vila', 'monstros': ['green-slime', 'blue-slime']})
    em = m.salvo()['capitaes'][-1]['em']
    assert (em[0] - 392) ** 2 + (em[1] - 1150) ** 2 < 300 ** 2, em

    # a região da emboscada fica com o capitão: caindo na vila uma luta da Mina, a revanche continua com o nível da Mina
    g = entra('Regiao', etapa=16, xp={c: 6750 for c in turma})
    passar(5)
    g.faz(('mover', {'mapa': [600, 1100]}))
    antes_de = perde(g, {'tipo': 'emboscada', 'regiao': 'mina', 'monstros': ['orc-warrior', 'stone-golem']})
    assert antes_de['piso'] >= 12 and g.salvo()['capitaes'][-1]['regiao'] == 'mina', (antes_de, g.salvo()['capitaes'])
    _, foto = abre(g, {'tipo': 'capitao', 'id': 1})
    assert foto.get('piso') == antes_de['piso'], foto
    ruim = entra('Regiao2', capitaes=[{'id': 1, 'em': [600, 1100], 'grupo': ['green-slime'], 'v': 1, 'regiao': 'marte'},
                                      {'id': 2, 'em': [700, 1100], 'grupo': ['green-slime'], 'v': 1, 'regiao': 'mina'}])
    assert [c.get('regiao') for c in ruim.salvo()['capitaes']] == [None, 'mina'], ruim.salvo()['capitaes']
    print('capitão: ok')


def obra(tipo, **k):
    return {'tipo': tipo, 'nivel': 1, **k}


def floresta(obras, **k):
    return {'floresta': {'madeira': 0, 'torres': 0, 'obras': obras, 'time': [], 'lutas': 0, 'ataque': None, **k}}


def postos():
    """Obras, madeira, soldados, ataque e defesa: o aparelho diz o que fez; preço, vaga, dia e prêmio são do servidor."""
    erguer = lambda lugar, tipo: ('erguerPosto', {'lugar': lugar, 'tipo': tipo})
    em = lambda ato, lugar: (ato, {'lugar': lugar})
    aqui = lambda ato, **k: (ato, {'regiao': 'floresta', **k})
    do = lambda j: j.salvo()['postos']['floresta']
    moedas = lambda j: j.salvo()['moedas']
    atos.usos.clear()

    def vence(j, ref={'tipo': 'solta', 'n': 0}, espera=5):
        atos.usos.clear()
        herois = j.campo(ref, sorteia=ref['tipo'] == 'solta')
        passar(espera)
        return j.faz(('vencer', {'herois': herois}))['resultados'][0]['resultado']

    DEF = {'tipo': 'defesa', 'regiao': 'floresta'}
    a = com_tudo('Posta', moedas=5000)
    # preço, lugar, obra e campo inventados não entram
    for extra in ({'preco': 0}, {'moedas': -999}, {'madeira': 0}, {'nivel': 2}, {'desde': 1}):
        a.recusa('campos', ('erguerPosto', {'lugar': 4, 'tipo': 'serraria', **extra}))
    for lugar in (0, 10, 16, -1, 4.5, '4', '__proto__', None, [4], 10**30):  # o 0 é a Vila; 10 é a Coveira; 16 é da Mina
        a.recusa('campos', erguer(lugar, 'serraria'))
    for tipo in ('torre', '__proto__', 'constructor', None, 1):
        a.recusa('campos', erguer(4, tipo))
    for ruim in ('1e999', 'NaN', '-1e999'):
        corpo = '{"ops":[{"n":%d,"id":"nao-finito-09","ato":"erguerPosto","dados":{"lugar":%s,"tipo":"serraria"}}]}' % (a.n + 1, ruim)
        assert a.c.post('/api/jogo/atos', content=corpo, headers={'origin': SITE, 'content-type': 'application/json'}).status_code == 422
    for sem_posto in (em('melhorarPosto', 4), em('recolherPosto', 4), em('consertarPosto', 4), em('descansarNoPosto', 4), aqui('erguerTorreDoPosto'),
                      aqui('contratarSoldado', tipo='mago'), aqui('cairSoldados'), aqui('chamarSoldado', n=0)):
        a.recusa('regra', sem_posto)
    a.recusa('etapa', ('fotografarLuta', {'luta': DEF}))  # sem posto não há ataque
    for ruim in ({'regiao': 'mina'}, {'regiao': '__proto__'}, {'ondas': []}, {'xp': 9}):
        a.recusa('campos', ('fotografarLuta', {'luta': {**DEF, **ruim}}))
    a.recusa('regra', erguer(4, 'quartel'))  # sem madeira: a serraria vem primeiro
    a.faz(erguer(4, 'serraria'))
    assert moedas(a) == 5000 - 375 and do(a)['madeira'] == 0
    a.recusa('regra', erguer(5, 'serraria'))  # segunda obra igual
    # madeira por dia, até três, recolhida uma vez só
    a.recusa('regra', em('recolherPosto', 4))
    passar(86400)
    lote = a.ops(em('recolherPosto', 4))
    r = a.manda(lote)
    assert r.json()['resultados'][0]['resultado'] == 10 and do(a)['madeira'] == 10, r.text
    assert a.manda(lote).status_code == 200 and do(a)['madeira'] == 10  # o mesmo pedido
    a.recusa('regra', em('recolherPosto', 4))  # outro pedido no mesmo dia
    passar(86400 * 10)
    a.faz(em('recolherPosto', 4))
    assert do(a)['madeira'] == 40
    vence(a)  # mais 2 por luta, na hora
    assert do(a)['madeira'] == 42 and do(a)['lutas'] == 1

    # o que cada obra deixa fazer, até o limite
    # perto do teto de 999, o que não coube fica na serraria
    q = com_tudo('Cheia', postos=floresta({'4': obra('serraria', junto=30)}, madeira=990))
    assert q.faz(em('recolherPosto', 4))['resultados'][0]['resultado'] == 9
    assert do(q)['madeira'] == 999 and do(q)['obras']['4']['junto'] == 21, do(q)
    q.recusa('regra', em('recolherPosto', 4))
    b = com_tudo('Obreira', moedas=20000, vida={'warrior': 1}, postos=floresta({'4': obra('serraria')}, madeira=999))
    b.faz(erguer(5, 'quartel'), erguer(6, 'acampamento'), erguer(7, 'mirante'))
    assert moedas(b) == 20000 - 375 - 225 - 300 and do(b)['madeira'] == 999 - 50 - 40 - 40
    b.faz(aqui('erguerTorreDoPosto'), aqui('erguerTorreDoPosto'))
    b.recusa('regra', aqui('erguerTorreDoPosto'))  # a terceira
    for ruim in ({'tipo': 'dragao'}, {'tipo': 'mago', 'preco': 0}, {'tipo': '__proto__'}):
        b.recusa('campos', aqui('contratarSoldado', **ruim))
    antes = moedas(b)
    b.faz(aqui('contratarSoldado', tipo='mago'), aqui('contratarSoldado', tipo='mago'))
    assert moedas(b) == antes - 600
    b.recusa('regra', aqui('contratarSoldado', tipo='guerreiro'))  # vaga a mais
    b.faz(em('melhorarPosto', 5))
    assert moedas(b) == antes - 600 - 625 and do(b)['madeira'] == 869 - 50 - 150
    b.recusa('regra', em('melhorarPosto', 5))  # não há nível 3
    b.faz(aqui('contratarSoldado', tipo='guerreiro'), aqui('contratarSoldado', tipo='anao'))
    b.recusa('regra', aqui('contratarSoldado', tipo='arqueiro'))  # a quinta
    # cair e voltar
    b.recusa('regra', aqui('chamarSoldado', n=0))  # está de pé: não se paga
    for n in (-1, 4, '0', '__proto__', 0.5):
        b.recusa('campos', aqui('chamarSoldado', n=n))
    b.faz(aqui('cairSoldados'))
    b.recusa('regra', aqui('cairSoldados'))  # repetir não zera a volta
    antes = moedas(b)
    b.faz(aqui('chamarSoldado', n=0))
    assert moedas(b) == antes - 25 and [s['dePe'] for s in do(b)['time']] == [True, False, False, False]
    b.recusa('regra', aqui('chamarSoldado', n=0))
    b.recusa('regra', em('descansarNoPosto', 6))  # faltam as lutas
    for k in range(5):
        assert [s['dePe'] for s in do(b)['time']].count(False) == 3, k
        vence(b)
    assert all(s['dePe'] for s in do(b)['time']) and do(b)['obras']['6']['lutas'] == 5
    b.faz(em('descansarNoPosto', 6))
    assert b.salvo()['vida'] == {} and b.salvo()['mp'] == {} and do(b)['obras']['6']['lutas'] == 0
    b.recusa('regra', em('descansarNoPosto', 6))
    b.recusa('regra', em('descansarNoPosto', 4))  # não é acampamento
    # trocar: paga o nível 1 da nova; o Quartel leva o time e a Serraria deixa a madeira
    b.recusa('regra', ('trocarPosto', {'lugar': 4, 'tipo': 'quartel'}))  # já há um
    b.recusa('regra', ('trocarPosto', {'lugar': 4, 'tipo': 'serraria'}))  # a mesma
    c = com_tudo('Troca', moedas=2000, postos=floresta({'4': obra('serraria'), '5': obra('quartel', nivel=2)}, madeira=200, time=[{'tipo': 'mago', 'dePe': True}]))
    c.recusa('regra', erguer(4, 'mirante'))  # lugar ocupado, com moedas e madeira para a obra
    c.faz(('trocarPosto', {'lugar': 5, 'tipo': 'mirante'}))
    assert moedas(c) == 1700 and do(c)['time'] == [] and do(c)['obras']['5'] == {'tipo': 'mirante', 'nivel': 1} and do(c)['madeira'] == 160
    passar(86400 * 2)
    c.faz(('trocarPosto', {'lugar': 4, 'tipo': 'acampamento'}))
    assert do(c)['madeira'] == 160 + 20 - 40 and moedas(c) == 1475, do(c)

    # o ataque: a cada 8 lutas vencidas, só depois da primeira obra, numa obra sorteada
    d = com_tudo('Defesa', etapa=10, brasas=1, fim2Contado=True, moedas=1000,
                 missoes={'pessoas': {'horta': {'p': {}, 'feita': False}}})
    vence(d)
    assert 'postos' not in d.salvo()
    d.faz(erguer(4, 'serraria'))
    for k in range(7):
        vence(d)
        assert do(d)['ataque'] is None and do(d)['lutas'] == k + 1
    vence(d)
    atacado = do(d)
    assert atacado['ataque']['lugar'] == 4 and atacado['ataque']['elite'] in ('goblin-tormenta', 'saltador-trovao') and atacado['lutas'] == 0, atacado
    assert atacado['madeira'] == 16 and atacado['obras']['4']['junto'] == 0, atacado
    vence(d)  # esperando: a contagem não anda e o benefício para
    assert do(d)['lutas'] == 0 and do(d)['madeira'] == 16 and do(d)['ataque'] == atacado['ataque']
    passar(86400 * 3)
    d.recusa('regra', em('recolherPosto', 4))  # não juntou nada parada
    d.recusa('regra', ('trocarPosto', {'lugar': 4, 'tipo': 'mirante'}))
    d.recusa('regra', em('melhorarPosto', 4))
    d.recusa('regra', em('consertarPosto', 4))  # atacada, mas não danificada

    # perdida: danificada, sem tentar de novo
    d.campo(DEF)
    d.faz(('perder', {}))
    assert do(d)['ataque'] is None and do(d)['lutas'] == 0 and do(d)['obras']['4']['danificada'] is True
    d.recusa('sem_luta', ('repetirLuta', {'mapa': None}))
    d.recusa('etapa', ('fotografarLuta', {'luta': DEF}))
    vence(d)
    assert do(d)['madeira'] == 16 and do(d)['lutas'] == 1  # danificada não rende
    d.recusa('regra', ('melhorarPosto', {'lugar': 4}))
    d.recusa('regra', em('consertarPosto', 4))  # 16 de madeira não bastam
    # o conserto pede 25 de madeira: com 16 não entra
    sem = com_tudo('Quebrada', moedas=500, postos=floresta({'4': obra('serraria', danificada=True)}, madeira=24))
    sem.recusa('regra', em('consertarPosto', 4))
    ok = com_tudo('Remendo', moedas=500, postos=floresta({'4': obra('serraria', danificada=True)}, madeira=25))
    ok.faz(em('consertarPosto', 4))
    assert moedas(ok) == 450 and do(ok)['madeira'] == 0 and 'danificada' not in do(ok)['obras']['4']
    ok.recusa('regra', em('consertarPosto', 4))

    # largada no meio: é derrota, e não volta para tentar outra vez
    larga = com_tudo('Larga', etapa=10, brasas=1, fim2Contado=True, postos=floresta({'4': obra('serraria')}, ataque={'lugar': 4, 'elite': 'saltador-trovao'}))
    larga.campo(DEF)
    larga.faz(('apagarLuta', {}))
    assert do(larga)['ataque'] is None and do(larga)['obras']['4']['danificada'] is True and larga.salvo()['vida'], do(larga)
    larga.recusa('etapa', ('fotografarLuta', {'luta': DEF}))

    # vencida: prêmio da tabela, a história parada, o dano de antes consertado, e não conta para o próximo ataque
    v = com_tudo('Vence', etapa=10, brasas=1, fim2Contado=True, moedas=1000, missoes={'pessoas': {'horta': {'p': {}, 'feita': False}}},
                 capitaes=[{'n': 3, 'grupo': ['green-slime'], 'v': 1}],
                 postos=floresta({'4': obra('serraria'), '5': obra('acampamento', danificada=True), '6': obra('quartel', nivel=2)},
                                 lutas=0, ataque={'lugar': 4, 'elite': 'saltador-trovao'}, time=[{'tipo': 'mago', 'dePe': False, 'lutas': 4}]))
    v.recusa('campos', ('talvezElite', {'luta': DEF}))  # a defesa não sorteia elite: ele é do ataque
    herois = v.campo(DEF)
    assert len(herois) == 4
    v.recusa('rapido', ('vencer', {'herois': herois}))
    v.recusa('em_luta', erguer(7, 'mirante'))
    v.recusa('em_luta', em('consertarPosto', 5))
    v.recusa('sem_luta', ('fotografarLuta', {'luta': SOLTA}))
    passar(5)
    for extra in ({'xp': 10**6}, {'moedas': 10**6}, {'item': 'espadao'}, {'derrotados': ['red-slime'] * 50}, {'ondas': 9}, {'invocados': 3}):
        v.recusa('campos', ('vencer', {'herois': herois, **extra}))
    v.recusa('regra', ('fugir', {'herois': herois}))
    historia = lambda: {k: v.salvo()[k] for k in ('etapa', 'brasas', 'infesta', 'missoes', 'capitaes')}
    antes, antes_moedas, antes_elites = historia(), moedas(v), v.salvo()['elites']
    lote = v.ops(('vencer', {'herois': herois}))
    r = v.manda(lote)
    ganho = r.json()['resultados'][0]['resultado']
    esperado = (203, 92)  # nível 9: 75% da XP dos oito monstros; moedas deles mais 20
    assert (ganho['xp'], ganho['moedas']) == esperado and moedas(v) == antes_moedas + esperado[1], ganho
    assert historia() == antes and v.salvo()['elites'] == antes_elites
    p = do(v)
    assert p['ataque'] is None and p['lutas'] == 0 and 'danificada' not in p['obras']['5'] and p['obras']['5']['lutas'] == 1, p
    estado = v.estado()
    assert v.manda(lote).status_code == 200 and v.estado() == estado  # o mesmo pedido não paga de novo
    v.recusa('sem_luta', ('vencer', {'herois': herois}))
    v.recusa('etapa', ('fotografarLuta', {'luta': DEF}))  # não há outro ataque

    # as casas das torres: só as marcadas, sem repetir; ficam na foto e voltam ao retomar, mesmo sem o aparelho repeti-las
    atacado = floresta({'4': obra('serraria')}, torres=2, ataque={'lugar': 4, 'elite': 'goblin-tormenta'})
    w = com_tudo('Casas', etapa=10, fim2Contado=True, postos=atacado)
    for ruim in ([[9, 9]], [[5, 5], [5, 5]], [[5, 5], [1, 0], [1, 6]], [[1, 5, 0]], ['1,5'], [[1.5, 5]], '__proto__', 7, {'0': [5, 5]}):
        w.recusa('campos', ('fotografarLuta', {'luta': {**DEF, 'torres': ruim}}))
    w.campo({**DEF, 'torres': [[5, 5], [1, 0]]})
    assert w.salvo()['luta']['casas'] == [[5, 5], [1, 0]], w.salvo()['luta']
    w.faz(('retomarLuta', {}), ('fotografarLuta', {'luta': DEF}))
    assert w.salvo()['luta']['casas'] == [[5, 5], [1, 0]], w.salvo()['luta']
    u = com_tudo('Umatorre', etapa=10, fim2Contado=True, postos=floresta({'4': obra('serraria')}, torres=1, ataque={'lugar': 4, 'elite': 'goblin-tormenta'}))
    u.campo({**DEF, 'torres': [[5, 5], [1, 0]]})
    assert u.salvo()['luta']['casas'] == [[5, 5]], 'não mais casas que torres'

    # o ato com as casas de antes das torres grandes (na fila do aparelho) passa, e a luta fica sem escolha: caem nas primeiras livres
    v = com_tudo('Casasantigas', etapa=10, fim2Contado=True, postos=atacado)
    v.campo({**DEF, 'torres': [[3, 0], [1, 5]]})
    assert 'casas' not in v.salvo()['luta'], v.salvo()['luta']
    # lugar não vencido na história, e o último da floresta só depois da conversa
    n = com_tudo('Antes', etapa=5, brasas=0, moedas=3000)
    n.recusa('regra', erguer(5, 'serraria'))
    n.faz(erguer(4, 'serraria'))
    z = com_tudo('Zero', etapa=4, brasas=0, moedas=3000)
    z.recusa('regra', erguer(4, 'serraria'))
    s = com_tudo('Sete', etapa=8, brasas=1, moedas=3000)
    s.recusa('regra', erguer(7, 'serraria'))
    s.faz(('contar', {'marca': 'fim2Contado'}), erguer(7, 'serraria'))

    # dois aparelhos ao mesmo tempo, com dinheiro para uma obra: uma só
    p = com_tudo('Justo', moedas=375)
    um, dois = p.ops(erguer(4, 'serraria')), p.ops(erguer(5, 'serraria'))
    with ThreadPoolExecutor(2) as ex:
        r = list(ex.map(lambda o: p.post('jogo/atos', {'ops': o}).status_code, (um, dois)))
    assert sorted(r) == [200, 409] and moedas(p) == 0 and len(do(p)['obras']) == 1, (r, p.salvo())

    # salvo adulterado: cada campo é limpo, e nada disso derruba o servidor
    podre = {'__proto__': {'obras': {'4': obra('serraria')}}, 'ruinas': floresta({'4': obra('mirante')})['floresta'], 'floresta': {
        'madeira': 10**30, 'torres': -3, 'lutas': -1, 'ataque': {'lugar': 99, 'elite': 'red-slime'},
        'obras': {'__proto__': obra('mirante'), '3': obra('mirante'), '4': obra('constructor'), '5': obra('serraria', nivel=99, junto=-5, desde=10**30),
                  '6': obra('serraria'), '7': obra('quartel', nivel='2')},
        'time': [{'tipo': 'mago', 'dePe': False, 'lutas': 10**9}, {'tipo': '__proto__'}, None, 7] + [{'tipo': 'anao'}] * 3000}}
    j = com_tudo('Podre', postos=podre)
    lido = j.salvo()['postos']
    assert set(lido) == {'floresta'}, lido
    f = lido['floresta']
    assert (f['madeira'], f['torres'], f['lutas'], f['ataque'], set(f['obras'])) == (999, 0, 0, None, {'5', '7'}), f
    assert f['obras']['5']['nivel'] == 1 and f['obras']['5']['junto'] == 0 and f['obras']['5']['desde'] < 10**6 and f['obras']['7']['nivel'] == 1, f
    assert f['time'] == [{'tipo': 'mago', 'dePe': False, 'lutas': 4}], f['time']  # o corte é nas 2 vagas, antes do filtro
    for k, ruim in enumerate(('x', [], None, 7, {'floresta': []}, {'floresta': {'obras': 'x'}}, {'floresta': {'obras': [obra('mirante')] * 500}},
                              {'floresta': {'obras': {'5': obra('quartel')}, 'time': 7}}, {'floresta': {'obras': {'5': obra('quartel')}, 'time': 'mago'}})):
        lido = com_tudo(f'Lixo{k}', postos=ruim).salvo().get('postos')
        assert lido is None or all(int(x) in (4, 5, 6, 7) for x in lido['floresta']['obras']), lido
    q = Jogador('Infinito')
    texto = '{"salvo":{"versao":6,"etapa":24,"postos":{"floresta":{"madeira":1e999,"torres":1e999,"obras":{"4":{"tipo":"serraria","junto":1e999}}}}}}}'
    assert q.c.post('/api/salvo', content=texto, headers={'origin': SITE, 'content-type': 'application/json'}).status_code == 422

    # o ataque que veio pronto do aparelho rende no jogo, mas não no ranking; o seguinte, criado aqui, conta
    ranking = lambda j: sql('SELECT xp_ranking FROM contas WHERE id = ?', j.id)[0][0]
    t = com_tudo('Trouxe', postos=floresta({'4': obra('serraria')}, ataque={'lugar': 4, 'elite': 'goblin-tormenta'}))
    assert vence(t, DEF)['xp'] == 200 and ranking(t) == 0
    for _ in range(8):
        vence(t)
    base = ranking(t)
    vence(t, DEF)
    assert ranking(t) > base > 0
    # "monstros feridos" (a briga dos soldados no mapa): só na Floresta, com soldado de pé e o Quartel valendo; o prêmio é o mesmo
    goblins = {'tipo': 'solta', 'n': 9, 'feridos': True}
    de_pe, caido = [{'tipo': 'mago', 'dePe': True}], [{'tipo': 'mago', 'dePe': False, 'lutas': 0}]
    quartel = lambda time=de_pe, ataque=None, **k: floresta({'4': obra('quartel', **k), '5': obra('serraria')}, time=time, ataque=ataque)
    for k, ruim in enumerate((None, quartel(time=caido), quartel(time=[]), quartel(danificada=True), quartel(ataque={'lugar': 4, 'elite': 'goblin-tormenta'}),
                              floresta({'5': obra('serraria')}))):
        x = com_tudo(f'Semsoldado{k}', etapa=10, fim2Contado=True, **({'postos': ruim} if ruim else {}))
        x.recusa('etapa', ('talvezElite', {'luta': goblins}))
    f = com_tudo('Feridos', etapa=10, fim2Contado=True, postos=quartel())
    for errado in (False, 1, 'sim', None):
        f.recusa('campos', ('talvezElite', {'luta': {**goblins, 'feridos': errado}}))
    f.recusa('etapa', ('talvezElite', {'luta': {**goblins, 'n': 0}}))  # fora da Floresta
    g = com_tudo('Inteiros', etapa=10, fim2Contado=True)
    sql('UPDATE contas SET semente = ? WHERE id IN (?, ?)', 'mesmo-sorteio', f.id, g.id)  # o elite é sorteado: sem isto o XP das duas não se compara
    montada = f.faz(('talvezElite', {'luta': goblins}), ('fotografarLuta', {'luta': goblins}))['resultados'][0]['resultado']
    assert montada['feridos'] is True and montada['vida'] == 0.7 and f.salvo()['luta']['solta']['feridos'] is True, (montada, f.salvo()['luta'])
    herois = [{'cls': c, 'vivo': True, 'vida': 1, 'mp': 0} for c in ('warrior', 'mage', 'rogue', 'dwarf')]
    passar(0.2)
    f.recusa('rapido', ('vencer', {'herois': herois}))  # o tempo mínimo é o de sempre
    passar(5)
    ferido = f.faz(('vencer', {'herois': herois}))['resultados'][0]['resultado']
    assert vence(g, {'tipo': 'solta', 'n': 9})['xp'] == ferido['xp'], ferido
    print('postos: ok')


def vila(obras, **k):
    return {'vila': {'comida': 0, 'torres': 0, 'obras': obras, 'time': [], 'lutas': 0, 'ataque': None, **k}}


def campos():
    """Os Campos da Vila pelo servidor: lugar, obra, preço em comida, o que se paga sem ter, um ataque no mapa todo e a defesa."""
    erguer = lambda lugar, tipo: ('erguerPosto', {'lugar': lugar, 'tipo': tipo})
    em = lambda ato, lugar: (ato, {'lugar': lugar})
    aqui = lambda ato, regiao='vila', **k: (ato, {'regiao': regiao, **k})
    do = lambda j, r='vila': j.salvo()['postos'][r]
    moedas = lambda j: j.salvo()['moedas']
    DEF = {'tipo': 'defesa', 'regiao': 'vila'}

    def vence(j, ref={'tipo': 'solta', 'n': 0}, espera=5):
        atos.usos.clear()
        herois = j.campo(ref, sorteia=ref['tipo'] == 'solta')
        passar(espera)
        return j.faz(('vencer', {'herois': herois}))['resultados'][0]['resultado']

    atos.usos.clear()
    # antes da etapa 4 não há posto; dali em diante, lugares 1 a 3
    cedo = com_tudo('VilaCedo', etapa=3, brasas=0, moedas=3000)
    for lugar in (1, 2, 3):
        cedo.recusa('regra', erguer(lugar, 'fazenda'))
    a = com_tudo('VilaCampos', etapa=4, brasas=1, moedas=5000)
    a.recusa('regra', erguer(1, 'serraria'))  # a Serraria é da Floresta
    a.recusa('regra', erguer(4, 'fazenda'))
    for tipo in ('quartel', 'acampamento', 'mirante'):
        a.recusa('regra', erguer(2, tipo))  # pede comida, e não há
    for extra in ({'comida': 999}, {'preco': 0}, {'moedas': -1}):
        a.recusa('campos', ('erguerPosto', {'lugar': 1, 'tipo': 'fazenda', **extra}))
    a.faz(erguer(1, 'fazenda'))
    assert moedas(a) == 5000 - 190 and do(a)['comida'] == 0 and set(a.salvo()['postos']) == {'vila'}
    passar(86400 * 10)
    a.faz(em('recolherPosto', 1))
    assert do(a)['comida'] == 30
    a.recusa('regra', em('melhorarPosto', 1))  # 40 de comida: há 30
    a.faz(aqui('erguerTorreDoPosto'))
    assert do(a)['comida'] == 15 and moedas(a) == 5000 - 190 - 75
    a.recusa('regra', erguer(2, 'quartel'))  # 25 de comida: há 15
    vence(a)
    assert do(a)['comida'] == 17 and do(a)['lutas'] == 1

    b = com_tudo('VilaCheios', etapa=4, brasas=1, moedas=5000, postos=vila({'1': obra('fazenda')}, comida=300))
    b.faz(erguer(2, 'quartel'), erguer(3, 'acampamento'), ('trocarPosto', {'lugar': 3, 'tipo': 'mirante'}))
    assert moedas(b) == 5000 - 190 - 115 - 150 and do(b)['comida'] == 300 - 25 - 20 - 20, do(b)
    b.faz(em('melhorarPosto', 2), em('melhorarPosto', 3), em('melhorarPosto', 1))
    assert moedas(b) == 5000 - 455 - 315 - 250 - 250 and do(b)['comida'] == 235 - 75 - 65 - 40, do(b)
    antes = moedas(b)
    b.faz(*[aqui('contratarSoldado', tipo=t) for t in ('guerreiro', 'arqueiro', 'anao', 'mago')])
    assert moedas(b) == antes - 500
    # chamar de volta: comida havendo 10; senão moedas. O aparelho não escolhe
    for extra in ({'comida': 0}, {'preco': {'moedas': 0}}):
        b.recusa('campos', ('chamarSoldado', {'regiao': 'vila', 'n': 0, **extra}))
    b.faz(aqui('cairSoldados'))
    antes, comida = moedas(b), do(b)['comida']
    b.faz(aqui('chamarSoldado', n=0))
    assert moedas(b) == antes and do(b)['comida'] == comida - 10
    caidos = [{'tipo': 'mago', 'dePe': False, 'lutas': 0}] * 2
    floresta_q = floresta({'4': obra('quartel', nivel=2)}, time=caidos)
    for nome, tem, gasta in (('Comida', 19, (10, 0)), ('Pouca', 9, (0, 25))):
        c = com_tudo(f'Vila{nome}', etapa=10, fim2Contado=True, moedas=100, postos={**floresta_q, **vila({'1': obra('fazenda')}, comida=tem)})
        c.faz(aqui('chamarSoldado', 'floresta', n=0))
        assert (tem - do(c)['comida'], 100 - moedas(c)) == gasta, c.salvo()['postos']
    semnada = com_tudo('VilaSemnada', etapa=10, fim2Contado=True, moedas=24, postos={**floresta_q, **vila({'1': obra('fazenda')}, comida=9)})
    semnada.recusa('regra', aqui('chamarSoldado', 'floresta', n=0))
    # dois aparelhos com comida para um soldado só: um paga com comida e o outro é recusado pela ordem, sem gastar duas vezes
    p = com_tudo('VilaDois', etapa=10, fim2Contado=True, moedas=0, postos={**floresta_q, **vila({'1': obra('fazenda')}, comida=10)})
    um, outro = p.ops(aqui('chamarSoldado', 'floresta', n=0)), p.ops(aqui('chamarSoldado', 'floresta', n=1))
    with ThreadPoolExecutor(2) as ex:
        r = list(ex.map(lambda o: p.post('jogo/atos', {'ops': o}).status_code, (um, outro)))
    assert sorted(r) == [200, 409] and do(p)['comida'] == 0 and [s['dePe'] for s in do(p, 'floresta')['time']].count(True) == 1, (r, p.salvo())
    # conserto: 25 moedas e 15 de comida
    q = com_tudo('VilaQuebra', etapa=4, brasas=1, moedas=500, postos=vila({'1': obra('fazenda', danificada=True)}, comida=14))
    q.recusa('regra', em('consertarPosto', 1))
    q = com_tudo('VilaConserta', etapa=4, brasas=1, moedas=500, postos=vila({'1': obra('fazenda', danificada=True)}, comida=15))
    q.faz(em('consertarPosto', 1))
    assert moedas(q) == 475 and do(q)['comida'] == 0 and 'danificada' not in do(q)['obras']['1']

    # um ataque só no mapa todo
    u = com_tudo('VilaUmataque', etapa=10, fim2Contado=True, postos={**floresta({'4': obra('serraria')}, lutas=6), **vila({'1': obra('fazenda')}, lutas=1)})
    vence(u)
    assert do(u)['lutas'] == do(u, 'floresta')['lutas'] == 7
    vence(u)
    atacadas = [r for r in ('floresta', 'vila') if do(u, r)['ataque']]
    assert len(atacadas) == 1 and do(u)['lutas'] == do(u, 'floresta')['lutas'] == 0, u.salvo()['postos']
    # com o ataque de pé a contagem não anda: nenhuma outra luta sorteia um segundo
    ataque = do(u, atacadas[0])['ataque']
    vence(u)
    assert do(u)['lutas'] == do(u, 'floresta')['lutas'] == 0 and do(u, atacadas[0])['ataque'] == ataque, u.salvo()['postos']
    dois = com_tudo('VilaDoisataques', etapa=10, fim2Contado=True, postos={**floresta({'4': obra('serraria')}, ataque={'lugar': 4, 'elite': 'goblin-tormenta'}),
                                                                      **vila({'1': obra('fazenda')}, ataque={'lugar': 1, 'elite': 'slime-geada'})})
    assert do(dois, 'floresta')['ataque'] and do(dois)['ataque'] is None, dois.salvo()['postos']
    dois.recusa('etapa', ('fotografarLuta', {'luta': DEF}))

    # defesa: a lista e o prêmio são do servidor
    ataque = {'lugar': 1, 'elite': 'slime-glacial'}
    v = com_tudo('VilaDefende', etapa=4, brasas=1, moedas=100, nivel_xp=130, postos=vila({'1': obra('fazenda')}, ataque=ataque))
    herois = v.campo(DEF)
    passar(5)
    for extra in ({'xp': 10**6}, {'moedas': 10**6}, {'derrotados': ['red-slime']}):
        v.recusa('campos', ('vencer', {'herois': herois, **extra}))
    ganho = v.faz(('vencer', {'herois': herois}))['resultados'][0]['resultado']
    assert ganho['moedas'] == 4 * 3 + 3 * 5 + 15 + 10, ganho  # quatro Verdes, três Azuis, o Glacial e os 10 da defesa
    assert moedas(v) == 100 + ganho['moedas'] and do(v)['ataque'] is None and 'danificada' not in do(v)['obras']['1'], v.salvo()['postos']
    w = com_tudo('VilaPerde', etapa=4, brasas=1, postos=vila({'1': obra('fazenda')}, ataque=ataque))
    w.campo(DEF)
    w.faz(('perder', {}))
    assert do(w)['ataque'] is None and do(w)['obras']['1']['danificada'] is True
    w.recusa('etapa', ('fotografarLuta', {'luta': DEF}))

    # a briga dos soldados vale nos Campos, só com soldado de pé lá
    slimes = {'tipo': 'solta', 'n': 0, 'feridos': True}
    x = com_tudo('VilaSoferida', etapa=10, fim2Contado=True, postos={**floresta({'4': obra('quartel')}, time=[{'tipo': 'mago', 'dePe': True}]), **vila({'1': obra('fazenda')})})
    x.recusa('etapa', ('talvezElite', {'luta': slimes}))
    y = com_tudo('VilaFerida', etapa=10, fim2Contado=True, postos=vila({'1': obra('quartel')}, time=[{'tipo': 'mago', 'dePe': True}]))
    y.recusa('etapa', ('talvezElite', {'luta': {**slimes, 'n': 9}}))  # na Floresta não há soldado
    montada = y.faz(('talvezElite', {'luta': slimes}), ('fotografarLuta', {'luta': slimes}))['resultados'][0]['resultado']
    assert montada['feridos'] is True and montada['vida'] == 0.7, montada

    # salvo adulterado: a obra de outra região, o elite de outra e o excesso somem
    z = com_tudo('VilaSujo', etapa=10, fim2Contado=True, postos={'vila': {'comida': 10**30, 'madeira': 500, 'torres': 9, 'lutas': 99, 'time': 7,
                                                                        'obras': {'1': obra('serraria'), '2': obra('fazenda', nivel=9, junto=10**9), '4': obra('mirante')},
                                                                        'ataque': {'lugar': 2, 'elite': 'goblin-tormenta'}}})
    lido = z.salvo()['postos']['vila']
    assert (lido['comida'], lido['torres'], lido['lutas'], lido['ataque'], list(lido['obras'])) == (999, 2, 7, None, ['2']) and 'madeira' not in lido, lido
    # o ataque grande: o servidor sorteia com o ataque, só com 2 ou mais soldados de pé e o Quartel valendo; o aparelho não diz nada
    def atacado(nome, time, **extra):
        x = com_tudo(f'Vila{nome}', etapa=4, brasas=1, postos=vila({'1': obra('quartel')}, time=time, lutas=7, **extra))
        vence(x)
        return x, do(x)['ataque']

    um, caido = {'tipo': 'mago', 'dePe': True}, {'tipo': 'mago', 'dePe': False, 'lutas': 0}
    de_pe = [um, um]
    marcas = []
    grande = normal = None
    for k in range(40):
        x, a = atacado(f'G{k}', de_pe)
        marcas.append(a.get('grande'))
        grande, normal = (x, normal) if a.get('grande') else (grande, x)
        if grande and normal and k >= 7:
            break
    assert set(marcas) == {None, True}, marcas
    for quantos, time in enumerate(([caido, caido], [um, caido])):
        assert not any('grande' in atacado(f'S{quantos}{k}', time)[1] for k in range(25)), f'com {quantos} de pé, nunca'
    assert moedas(grande) >= 0
    for extra in ({'grande': False}, {'inimigos': []}):
        grande.recusa('campos', ('fotografarLuta', {'luta': {**DEF, **extra}}))
    # vencido, perdido ou largado: os soldados caem uma vez só; no ataque normal, ficam
    def marcado(nome, grande=True, time=[um] * 4):
        return com_tudo(f'Vila{nome}', etapa=4, brasas=1, nivel_xp=130, moedas=100,
                        postos=vila({'1': obra('fazenda'), '2': obra('quartel', nivel=2)}, time=time,
                                    ataque={'lugar': 1, 'elite': 'slime-geada', **({'grande': True} if grande else {})}))

    no_chao = [{'tipo': 'mago', 'dePe': False, 'lutas': 0}] * 4
    for nome, marca in (('GVence', True), ('NVence', False)):
        v = marcado(nome, marca)
        herois = v.campo(DEF)
        passar(5)
        ganho = v.faz(('vencer', {'herois': herois}))['resultados'][0]['resultado']
        assert moedas(v) == 100 + ganho['moedas'] and do(v)['ataque'] is None, v.salvo()['postos']
        assert do(v)['time'] == (no_chao if marca else [{'tipo': 'mago', 'dePe': True}] * 4), (marca, do(v)['time'])
        v.recusa('etapa', ('fotografarLuta', {'luta': DEF}))  # o segundo aparelho não luta o mesmo ataque
    for nome, ato in (('GPerde', 'perder'), ('GLarga', 'apagarLuta')):
        v = marcado(nome)
        v.campo(DEF)
        v.faz((ato, {}))
        assert do(v)['time'] == no_chao and do(v)['ataque'] is None and do(v)['obras']['1']['danificada'] is True, (ato, v.salvo()['postos'])
    # marcado grande (salvo antigo, ou queda entre o sorteio e a luta) com menos de 2 de pé: é o ataque comum, e ninguém cai no fim
    for nome, ato in (('UmVence', 'vencer'), ('UmPerde', 'perder'), ('UmLarga', 'apagarLuta')):
        v = marcado(nome, time=[um, caido])
        herois = v.campo(DEF)
        passar(5)
        v.faz((ato, {'herois': herois} if ato == 'vencer' else {}))
        assert do(v)['ataque'] is None and do(v)['time'][0] == um, (ato, v.salvo()['postos'])
    v = marcado('GAntes')
    v.faz(aqui('cairSoldados'))
    assert do(v)['ataque']['grande'] is True and not any(s['dePe'] for s in do(v)['time'])  # a marca fica; quem decide é a hora da luta
    herois = v.campo(DEF)
    passar(5)
    v.faz(('vencer', {'herois': herois}))
    assert do(v)['ataque'] is None
    # a marca só vale onde há ataque grande, e só `true`
    z = com_tudo('Vilamarca', etapa=10, fim2Contado=True, postos={**floresta({'4': obra('serraria')}, ataque={'lugar': 4, 'elite': 'goblin-tormenta', 'grande': True}),
                                                                  **vila({'1': obra('fazenda')}, ataque={'lugar': 1, 'elite': 'slime-geada', 'grande': 'sim'})})
    assert do(z, 'floresta')['ataque'] == {'lugar': 4, 'elite': 'goblin-tormenta'} and do(z)['ataque'] is None, z.salvo()['postos']
    print('campos: ok')


def ruinas():
    """As Ruínas pelo servidor: lugar e etapa, a Pedreira, os preços em pedra, o conserto com pedra nas três regiões, um ataque só e a defesa."""
    erguer = lambda lugar, tipo: ('erguerPosto', {'lugar': lugar, 'tipo': tipo})
    em = lambda ato, lugar: (ato, {'lugar': lugar})
    aqui = lambda ato, regiao='ruinas', **k: (ato, {'regiao': regiao, **k})
    do = lambda j, r='ruinas': j.salvo()['postos'][r]
    moedas = lambda j: j.salvo()['moedas']
    das = lambda obras, **k: {'ruinas': {'pedra': 0, 'torres': 0, 'obras': obras, 'time': [], 'lutas': 0, 'ataque': None, **k}}
    DEF = {'tipo': 'defesa', 'regiao': 'ruinas'}
    FINS = {'fim2Contado': True, 'fim3Contado': True, 'fim4Contado': True}

    def vence(j, ref={'tipo': 'solta', 'n': 0}, espera=5):
        atos.usos.clear()
        herois = j.campo(ref, sorteia=ref['tipo'] == 'solta')
        passar(espera)
        return j.faz(('vencer', {'herois': herois}))['resultados'][0]['resultado']

    atos.usos.clear()
    cedo = com_tudo('RuCedo', etapa=11, brasas=1, moedas=9000, **FINS)
    cedo.recusa('regra', erguer(8, 'pedreira'))
    # etapa 12: o 8 e o 9 livres; o 11 só depois da conversa de fim de fase; o 10 nunca; o 12 ainda não vencido
    a = com_tudo('RuNova', etapa=12, brasas=1, moedas=9000, fim2Contado=True)
    a.recusa('regra', erguer(11, 'pedreira'))
    a.recusa('campos', erguer(10, 'pedreira'))
    a.recusa('regra', erguer(12, 'pedreira'))
    a.recusa('regra', erguer(8, 'serraria'))
    a.recusa('regra', erguer(4, 'pedreira'))
    for tipo in ('quartel', 'acampamento', 'mirante'):
        a.recusa('regra', erguer(9, tipo))  # pede pedra, e não há
    a.recusa('regra', aqui('erguerTorreDoPosto'))
    a.faz(erguer(8, 'pedreira'))
    assert moedas(a) == 9000 - 560 and do(a)['pedra'] == 0 and set(a.salvo()['postos']) == {'ruinas'}
    a.recusa('regra', erguer(9, 'pedreira'))  # uma de cada
    passar(86400 * 10)
    a.faz(em('recolherPosto', 8))
    assert do(a)['pedra'] == 30
    a.recusa('regra', em('recolherPosto', 8))
    vence(a)
    assert do(a)['pedra'] == 32
    depois = com_tudo('RuDepois', etapa=16, brasas=1, moedas=20000, postos=das({'8': obra('pedreira', desde=1, junto=0)}, pedra=999), **FINS)
    depois.faz(erguer(9, 'quartel'), erguer(11, 'acampamento'), erguer(15, 'mirante'))
    assert moedas(depois) == 20000 - 560 - 340 - 450 and do(depois)['pedra'] == 999 - 50 - 40 - 40, do(depois)
    antes = moedas(depois), do(depois)['pedra']
    depois.faz(em('melhorarPosto', 8), em('melhorarPosto', 9), em('melhorarPosto', 11), em('melhorarPosto', 15), aqui('erguerTorreDoPosto'), aqui('erguerTorreDoPosto'))
    assert (antes[0] - moedas(depois), antes[1] - do(depois)['pedra']) == (750 + 940 + 600 + 750 + 2 * 225, 75 + 150 + 100 + 125 + 2 * 25), do(depois)
    antes = moedas(depois)
    depois.faz(*[aqui('contratarSoldado', tipo=t) for t in ('guerreiro', 'arqueiro', 'anao', 'mago')])
    assert antes - moedas(depois) == 300 + 375 + 375 + 450

    # conserto: nas outras regiões, 25 de pedra no lugar do preço de lá; sem isso, o de sempre. Nas Ruínas, o da tabela
    quebrada = lambda tipo: obra(tipo, danificada=True)
    casos = (('floresta', 4, lambda **k: floresta({'4': quebrada('serraria')}, **k), 'madeira', (50, 25)),
             ('vila', 1, lambda **k: vila({'1': quebrada('fazenda')}, **k), 'comida', (25, 15)))
    for regiao, lugar, monta, recurso, (custo, quanto) in casos:
        for pedra, paga in ((25, (0, 0, 25)), (24, (custo, quanto, 0))):
            j = com_tudo(f'Ru{regiao}{pedra}', etapa=16, moedas=500, postos={**monta(**{recurso: 100}), **das({'8': obra('pedreira', desde=10**5, junto=0)}, pedra=pedra)}, **FINS)
            j.faz(em('consertarPosto', lugar))
            assert (500 - moedas(j), 100 - do(j, regiao)[recurso], pedra - do(j)['pedra']) == paga, (regiao, pedra, j.salvo()['postos'])
    for nome, dinheiro, pedra, ok in (('Tem', 75, 25, True), ('SemPedra', 75, 24, False), ('SemMoeda', 74, 25, False)):
        j = com_tudo(f'Ru{nome}', etapa=16, moedas=dinheiro, postos=das({'8': quebrada('pedreira')}, pedra=pedra), **FINS)
        if ok:
            j.faz(em('consertarPosto', 8))
            assert moedas(j) == 0 and do(j)['pedra'] == 0 and 'danificada' not in do(j)['obras']['8']
        else:
            j.recusa('regra', em('consertarPosto', 8))
    # dois aparelhos com pedra para um conserto só: o outro paga o preço de lá ou é recusado, e a pedra não fica negativa
    d = com_tudo('RuDois', etapa=16, moedas=0, postos={**floresta({'4': quebrada('serraria')}), **vila({'1': quebrada('fazenda')}), **das({'8': obra('mirante')}, pedra=25)}, **FINS)
    um, outro = d.ops(em('consertarPosto', 4)), d.ops(em('consertarPosto', 1))
    with ThreadPoolExecutor(2) as ex:
        r = list(ex.map(lambda o: d.post('jogo/atos', {'ops': o}).status_code, (um, outro)))
    assert sorted(r) == [200, 409] and do(d)['pedra'] == 0, (r, d.salvo())

    # um ataque só no mapa todo, com três regiões
    tres = lambda lutas, **k: {**floresta({'4': obra('serraria')}, lutas=lutas), **vila({'1': obra('fazenda')}, lutas=lutas), **das({'8': obra('pedreira', desde=10**5, junto=0)}, lutas=lutas, **k)}
    u = com_tudo('RuTres', etapa=16, postos=tres(7), **FINS)
    vence(u)
    atacadas = [r for r in ('floresta', 'vila', 'ruinas') if do(u, r)['ataque']]
    assert len(atacadas) == 1 and all(do(u, r)['lutas'] == 0 for r in ('floresta', 'vila', 'ruinas')), u.salvo()['postos']
    ataque = do(u, atacadas[0])['ataque']
    for _ in range(8):
        vence(u)
    assert [r for r in ('floresta', 'vila', 'ruinas') if do(u, r)['ataque']] == atacadas and do(u, atacadas[0])['ataque'] == ataque

    # defesa vencida e perdida
    for elite in ('esqueleto-rubro', 'guarda-sangrento'):
        v = com_tudo(f'Ru{elite[:5]}', etapa=16, moedas=100, postos=das({'8': obra('pedreira', desde=10**5, junto=0)}, ataque={'lugar': 8, 'elite': elite}), **FINS)
        herois = v.campo(DEF)
        passar(5)
        for extra in ({'xp': 10**6}, {'moedas': 10**6}):
            v.recusa('campos', ('vencer', {'herois': herois, **extra}))
        ganho = v.faz(('vencer', {'herois': herois}))['resultados'][0]['resultado']
        assert ganho['moedas'] > 5 * 10 + 2 * 13 + 30 and moedas(v) == 100 + ganho['moedas'] and do(v)['ataque'] is None, (ganho, v.salvo()['postos'])
        v.recusa('etapa', ('fotografarLuta', {'luta': DEF}))
    w = com_tudo('RuPerde', etapa=16, postos=das({'8': obra('pedreira', desde=10**5, junto=0)}, ataque={'lugar': 8, 'elite': 'esqueleto-rubro'}), **FINS)
    w.campo(DEF)
    w.faz(('perder', {}))
    assert do(w)['ataque'] is None and do(w)['obras']['8']['danificada'] is True

    # o salvo da 0.16.0 (Floresta e Campos, sem Ruínas) entra igual
    velho = {**floresta({'4': obra('serraria')}, madeira=120), **vila({'1': obra('fazenda', desde=10**5)}, comida=33, lutas=3)}
    v = com_tudo('Ru0160', etapa=16, postos=velho, **FINS)
    lido = v.salvo()['postos']
    assert set(lido) == {'floresta', 'vila'} and lido['floresta']['madeira'] == 120 and lido['vila']['comida'] == 33 and lido['vila']['lutas'] == 3, lido
    # salvo adulterado: o lugar da Coveira, o de outra região e a obra de outra somem
    z = com_tudo('RuSujo', etapa=16, postos={'ruinas': {'pedra': 10**30, 'torres': 9, 'lutas': 99, 'time': 7, 'ataque': {'lugar': 10, 'elite': 'esqueleto-rubro'},
                                                        'obras': {'4': obra('pedreira'), '8': obra('serraria'), '10': obra('pedreira'), '9': obra('mirante')}}}, **FINS)
    lido = z.salvo()['postos']['ruinas']
    assert (lido['pedra'], lido['torres'], list(lido['obras']), lido['ataque']) == (999, 2, ['9'], None), lido
    print('ruinas: ok')


PARTES = {f.__name__: f for f in (postos, campos, ruinas, regras, vestir, forja, tenda, pagamento, trapaca, sorteio, repetir, baus, elite, niveis, lista, teto, queda, conta, ranking, igual, mina, necro, paladino, infesta, capitao, monstros, montanha)}
for nome in sys.argv[1:] or PARTES:
    PARTES[nome]()
atos.motor.desligar()
