"""Uso: uv run --with-requirements servidor/requirements.txt --with httpx python servidor/testar.py"""
import os
import re
import smtplib
import sqlite3
import tempfile
from contextlib import closing

BANCO = os.environ['FORJA_BANCO'] = os.path.join(tempfile.mkdtemp(), 't.db')
with closing(sqlite3.connect(BANCO)) as con, con:  # começa no formato antigo do banco, com alguém dentro
    con.execute("CREATE TABLE inscritos (email TEXT PRIMARY KEY, codigo TEXT NOT NULL, criado_em TEXT NOT NULL DEFAULT (datetime('now')), cancelado_em TEXT)")
    con.execute("INSERT INTO inscritos (email, codigo) VALUES ('antigo@exemplo.com', 'c')")
from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

caixa, boas, recados, fora = [], [], [], False


class Correio:  # no lugar do servidor de e-mail
    def __init__(self, *a, **k):
        if fora:
            raise smtplib.SMTPServerDisconnected
    __enter__ = lambda self: self
    __exit__ = lambda self, *a: None
    login = lambda self, *a: None

    def send_message(self, m, from_addr, to_addrs):
        assert to_addrs == [m['To'].addresses[0].addr_spec]
        texto = m.get_body(('plain',)).get_content()
        if m['Subject'].startswith('Mensagem do site'):
            assert b'\r\n\r\n' in m.as_bytes(policy=m.policy.clone(linesep='\r\n'))
            recados.append((m['To'], m['Reply-To'], texto))
            return
        confirma, cancela = re.search(r'#confirmar=(\S+)', texto), re.search(r'#cancelar=(\S+)', texto)
        (caixa if confirma else boas).append((m['To'], (confirma or cancela)[1]))


main.smtplib.SMTP_SSL = Correio
c = TestClient(main.app)


def sql(q, *a):
    with closing(sqlite3.connect(BANCO)) as con, con:
        return con.execute(q, a).fetchall()


manda = lambda **k: c.post('/api/inscrever', json=k).status_code
chave = lambda rota, k: c.post(f'/api/{rota}', json={'chave': k}).status_code
lista = lambda: [r[0] for r in sql('SELECT email FROM inscritos WHERE confirmado_em IS NOT NULL AND cancelado_em IS NULL')]
passou = lambda t: sql("UPDATE inscritos SET pedido_em = datetime('now', ?)", t)

assert manda(email='a@exemplo.com') == 503  # sem conta de envio não promete e-mail
os.environ.update(SMTP_HOST='h', SMTP_USER='u', SMTP_PASS='p', SMTP_FROM='jogo@exemplo.com')
for ruim in ('', 'a', 'a@b', 'a b@c.com', "x'); DROP TABLE inscritos;--", 'a@c.com\nBcc: b@c.com', 'a' * 250 + '@c.com', '=?utf-8?q?vitima=40x.com?=@c.com', 'a..b@c.com', '.a@c.com'):
    assert manda(email=ruim) == 422, ruim
assert manda(email='robo@exemplo.com', site='x') == 200 and not caixa
assert c.post('/api/inscrever', data='email=a@b.com').status_code == 422 and c.get('/docs').status_code == 404

# inscrever, repetir, confirmar uma vez só
assert manda(email=' Fulano@Exemplo.com ') == 200 and manda(email='fulano@exemplo.com') == 200
assert [m[0] for m in caixa] == ['fulano@exemplo.com'] and lista() == []
t = caixa[0][1]
assert t not in str(sql('SELECT * FROM inscritos'))
assert chave('confirmar', 'x' * 43) == 410 and chave('confirmar', t) == 200 and lista() == ['fulano@exemplo.com'] and chave('confirmar', t) == 410
passou('-3 days')
assert manda(email='fulano@exemplo.com') == 200 and len(caixa) == 1  # já confirmado: nada muda, nada é enviado

# cancelar; pedido de outra pessoa não reativa, só o link reativa; link vencido não vale
assert [m[0] for m in boas] == ['fulano@exemplo.com']  # boas-vindas uma vez, só depois de confirmar
cod = boas[0][1]  # o link de cancelar que chegou no e-mail
assert chave('cancelar', 'y' * 32) == 410 and chave('cancelar', cod) == 200 and chave('cancelar', cod) == 200 and lista() == []
assert manda(email='fulano@exemplo.com') == 200 and lista() == [] and len(caixa) == 2
passou('-3 days')
assert chave('confirmar', caixa[1][1]) == 410 and lista() == []
assert manda(email='fulano@exemplo.com') == 200 and chave('confirmar', caixa[2][1]) == 200 and lista() == ['fulano@exemplo.com']

# falha no envio libera nova tentativa; banco antigo continua valendo; teto do dia
fora = True
assert manda(email='antigo@exemplo.com') == 200 and len(caixa) == 3
fora = False
assert manda(email='antigo@exemplo.com') == 200 and caixa[3][0] == 'antigo@exemplo.com'
passou('-3 days')
sql("UPDATE inscritos SET cancelado_em = datetime('now') WHERE email = 'fulano@exemplo.com'")
n = len(caixa)
assert manda(email='fulano@exemplo.com') == 200 and len(caixa) == n  # três no dia: o quarto não sai
fora = True
for _ in range(5):
    passou('-3 days')
    assert manda(email="d'arc+jogo@exemplo.com") == 200
assert sql("SELECT count(*) FROM envios WHERE email LIKE 'd%'") == [(3,)]  # tentativa que falha também conta
fora = False
n = len(caixa)
for v in ('ana.b@gmail.com', 'anab+1@gmail.com', 'a.nab@googlemail.com', 'an.ab+2@gmail.com', 'anab@gmail.com'):
    assert manda(email=v) == 200
assert [m[0] for m in caixa[n:]] == ['ana.b@gmail.com', 'anab+1@gmail.com', 'a.nab@googlemail.com']  # a mesma caixa: três no dia
main.TETO = 1
assert manda(email='outro@exemplo.com') == 503
print('inscrição: ok')

# recado do site: chega ao dono, sem guardar texto nem endereço
fala = lambda **k: c.post('/api/mensagem', json=k).status_code
assert fala(mensagem='oi') == 503 and not recados  # teto do dia
main.TETO = 200
assert fala(mensagem='Olá, <b>Guilherme</b>!\n\nQue tal um dragão? 🐉', email=' Ana@Exemplo.com ') == 200 and fala(mensagem='x' * 1000) == 200
assert recados[0][0] == main.DONO and recados[0][1] == 'ana@exemplo.com' and '<b>Guilherme</b>!\n\nQue tal um dragão? 🐉' in recados[0][2] and recados[1][1] is None
for ruim in (dict(mensagem=''), dict(mensagem=' \n '), dict(mensagem='x' * 1001), dict(), dict(mensagem='oi', email='a@b'), dict(mensagem='oi', email='a@c.com\nBcc: b@c.com')):
    assert fala(**ruim) == 422, ruim
assert fala(mensagem='robô', site='x') == 200 and len(recados) == 2
assert c.post('/api/mensagem', data='mensagem=oi').status_code == 422
fora = True
assert fala(mensagem='oi') == 503 and len(recados) == 2  # não saiu: quem escreveu fica sabendo
fora = False
assert 'dragão' not in str(sql('SELECT * FROM envios')) and 'ana@' not in str(sql('SELECT * FROM envios')) and sql("SELECT count(*) FROM envios WHERE email = 'recado'") == [(3,)]
main.RECADOS = 3
assert fala(mensagem='oi') == 503
print('recado: ok')

# partidas: a luta conta, o tempo no mapa entra só no tempo de jogo
joga = lambda **k: c.post('/api/partida', json={'id': 'a' * 32, 'visita': 'c' * 32, 'modo': 'luta-1', **k}).status_code
assert joga(modo='1x1') == 422 and joga(id='x') == 422 and joga() == 204 and joga(fim='vitoria') == 204
assert joga(id='b' * 32, modo='explorar') == 204
r = c.get('/api/painel').json()
assert r['agora'] == 1 and r['total']['partidas'] == 1 and r['total']['terminadas'] == 1 and [m['modo'] for m in r['modos']] == ['luta-1']
print('partidas ok')

# números da página inicial: só os dois totais, iguais aos do painel, e guardados por um minuto
from fastapi import FastAPI  # noqa: E402

import partidas  # noqa: E402

r = c.get('/api/numeros')
total = c.get('/api/painel').json()['total']
assert r.status_code == 200 and r.json() == {'partidas': total['partidas'], 'segundos': total['segundos']}
assert r.headers['cache-control'] == 'public, max-age=60' and c.post('/api/numeros').status_code == 405
arq = os.path.join(tempfile.mkdtemp(), 'n.db')


def novo_site():  # outro app no mesmo banco, sem nada guardado
    outro = FastAPI()
    partidas.montar(outro, lambda: sqlite3.connect(arq), modos=('luta-1',), fora=('explorar',))
    return TestClient(outro)


n = novo_site()
assert n.get('/api/numeros').json() == {'partidas': 0, 'segundos': 0}
for letra, modo in (('1', 'luta-1'), ('2', 'luta-1'), ('3', 'explorar')):
    assert n.post('/api/partida', json={'id': letra * 32, 'visita': '4' * 32, 'modo': modo}).status_code == 204
with closing(sqlite3.connect(arq)) as con, con:
    con.execute('UPDATE partidas SET segundos = 100')
assert n.get('/api/numeros').json() == {'partidas': 0, 'segundos': 0}  # ainda o guardado
assert novo_site().get('/api/numeros').json() == {'partidas': 2, 'segundos': 300}  # 'explorar' conta no tempo, não nas partidas
print('números ok')

# aparelho: um por visita, lista fechada, e o modelo que chega depois completa sem apagar
AP = dict(sistema='Android', versao='15', modelo='', navegador='Chrome')
novo = dict(id='e' * 32, visita='f' * 32, modo='luta-1')
manda_ap = lambda a, **k: c.post('/api/partida', json={**novo, 'aparelho': a, **k}).status_code
for ruim in (dict(sistema='<b>'), dict(modelo='<img>'), dict(modelo='x' * 41), dict(versao='abc'), dict(navegador='x')):
    assert manda_ap({**AP, **ruim}) == 422, ruim
vistos = lambda: [(a['sistema'], a['modelo'], a['visitas'], a['partidas']) for a in c.get('/api/painel').json()['aparelhos'] if a['sistema']]
assert vistos() == [] and manda_ap(AP) == 204 and vistos() == [('Android', '', 1, 1)]
assert manda_ap({**AP, 'modelo': 'SM-A546E'}) == 204 and manda_ap(AP) == 204 and vistos() == [('Android', 'SM-A546E', 1, 1)]
assert manda_ap({**AP, 'sistema': 'iPhone'}, visita='0' * 32) == 204 and len(vistos()) == 1  # partida de outra visita não grava aparelho
assert c.get('/api/painel').json()['aparelhos'][-1]['sistema'] in ('', 'Android')
print('aparelhos ok')

# mapa de calor: soma certa, corpo inválido, tetos e a chave nova no painel
import calor  # noqa: E402

antes = c.get('/api/painel').json()
assert antes['calor'] == {'tempo': [], 'vistas': [], 'cliques': []} and {'agora', 'hoje', 'total', 'dias', 'modos', 'aparelhos'} <= set(antes)
ENVIO = dict(tela='celular', vistas=['abertura', 'abertura'], tempo=[dict(p='abertura', f=1, s=12), dict(p='jogo', f=0, s=3)],
             cliques=[dict(p='abertura', x=2, y=2, a='design'), dict(p='final', x=9, y=9)])
calor_manda = lambda e, **k: c.post('/api/calor', json=e, **k).status_code
assert calor_manda(ENVIO) == 204 and calor_manda(ENVIO) == 204
um = dict(p='abertura', f=0, s=1)
for ruim in (dict(tela='tv'), dict(vistas=['outra']), dict(vistas=['jogo'] * 11), dict(tempo=[{**um, 'f': 10}]), dict(tempo=[{**um, 's': 0}]),
             dict(tempo=[{**um, 's': 20}] * 2), dict(tempo=[um] * 41), dict(cliques=[dict(p='jogo', x=10, y=0)]),
             dict(cliques=[dict(p='jogo', x=0, y=0, a='<b>')]), dict(cliques=[dict(p='jogo', x=0, y=0)] * 31)):
    assert calor_manda({**ENVIO, **ruim}) == 422, ruim
assert c.post('/api/calor', content=b'{', headers={'content-type': 'application/json'}).status_code == 422
assert c.post('/api/calor', content=b'{"tela":"celular"}', headers={'content-type': 'text/plain'}).status_code == 422
assert c.post('/api/calor', content=b' ' * 5000, headers={'content-type': 'application/json'}).status_code == 413
soma = c.get('/api/painel').json()['calor']
assert sorted((t['parte'], t['faixa'], t['segundos']) for t in soma['tempo']) == [('abertura', 1, 24), ('jogo', 0, 6)]
assert soma['vistas'] == [{'tela': 'celular', 'parte': 'abertura', 'visitas': 2}]
assert sorted((x['parte'], x['alvo'], x['cliques']) for x in soma['cliques']) == [('abertura', 'design', 2), ('final', '', 2)]
sql("INSERT INTO calor_vistas VALUES (date('now', '-40 days'), 'tablet', 'jogo', 9)")
assert c.get('/api/painel').json()['calor'] == soma  # mais de 30 dias fica fora
calor.TETO_ENVIOS = 2
assert calor_manda(ENVIO) == 503 and c.get('/api/painel').json()['calor'] == soma
print('calor ok')
