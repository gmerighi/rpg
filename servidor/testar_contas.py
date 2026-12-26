"""Uso: uv run --with-requirements servidor/requirements.txt --with httpx python servidor/testar_contas.py

Correio falso: nenhum e-mail sai daqui."""
import asyncio
import io
import json
import logging
import os
import re
import sqlite3
import statistics
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

pasta = tempfile.mkdtemp()
os.environ['FORJA_BANCO'] = os.path.join(pasta, 'inscritos.db')
BANCO = os.environ['FORJA_CONTAS'] = os.path.join(pasta, 'contas.db')
SITE = os.environ['FORJA_SITE'] = 'https://forja.teste'
os.environ.pop('FORJA_COOKIE_INSEGURO', None)
os.environ.update(SMTP_HOST='h', SMTP_USER='u', SMTP_PASS='p', SMTP_FROM='jogo@exemplo.com')
from fastapi.testclient import TestClient  # noqa: E402

import contas  # noqa: E402
import main  # noqa: E402

caixa = []
resumo_de = contas.resumo


class Correio:  # no lugar do servidor de e-mail
    def __init__(self, *a, **k):
        pass
    __enter__ = lambda self: self
    __exit__ = lambda self, *a: None
    login = lambda self, *a: None

    def send_message(self, m, from_addr, to_addrs):
        assert to_addrs == [m['To'].addresses[0].addr_spec] and m['Bcc'] is None and m['Cc'] is None
        texto = m.get_body(('plain',)).get_content()
        link = re.search(r'conta\.html(?:#(\w+)=(\S+))?', texto)
        caixa.append((str(m['To']), link[1], link[2], texto))


main.smtplib.SMTP_SSL = Correio
saida_log = io.StringIO()
for nome in ('', 'uvicorn.error'):
    logging.getLogger(nome).addHandler(logging.StreamHandler(saida_log))
desvio = [0]
contas.relogio = lambda: time.time() + desvio[0]
passar = lambda s: desvio.__setitem__(0, desvio[0] + s)
respostas = []
SENHA, OUTRA = 'cavalo-bateria-7', 'grampo-correto-9'


def cliente():
    c = TestClient(main.app, base_url=SITE)
    c.event_hooks['response'] = [lambda r: (r.read(), respostas.append(r))]
    return c


def post(c, rota, corpo=None, origem=SITE, **k):
    cab = {'origin': origem} if origem else {}
    if 'content' in k:
        cab['content-type'] = k.pop('tipo', 'application/json')
        return c.post(f'/api/{rota}', headers=cab, **k)
    return c.post(f'/api/{rota}', json={} if corpo is None else corpo, headers=cab)


def sql(q, *a):
    with closing(sqlite3.connect(BANCO)) as con, con:
        return con.execute(q, a).fetchall()


def zerar_limites():
    for t in ('envios', 'erros', 'bloqueios'):
        sql(f'DELETE FROM {t}')


def criar(c, email, apelido, senha=SENHA, **k):
    return post(c, 'conta/criar', {'email': email, 'senha': senha, 'apelido': apelido, 'termos': '1', 'maior_de_13': True, **k})


def nova(email, apelido, senha=SENHA):
    """Conta criada, confirmada e já dentro."""
    zerar_limites()
    c = cliente()
    assert criar(c, email, apelido, senha).status_code == 200
    assert post(c, 'conta/confirmar', {'chave': caixa[-1][2], 'senha': senha}).status_code == 200
    r = post(c, 'conta/entrar', {'email': email, 'senha': senha})
    assert r.status_code == 200, r.text
    return c


def igual(a, b):
    assert (a.status_code, a.content) == (b.status_code, b.content), (a.status_code, a.text, b.status_code, b.text)


JOGO = {'versao': 5, 'xp': {'warrior': 700, 'mage': 100}, 'brasas': 2, 'apelido': '<script>alert(1)</script>', 'bolsa': [{'id': "'; DROP TABLE contas;--"}]}
ligado = dict(os.environ)

# caminho feliz: criar, só entra quem confirmou, cookie, salvo
a = cliente()
r = criar(a, ' Ana@Exemplo.com ', 'Ana_1')
assert r.json() == {'ok': True} and r.headers['cache-control'] == 'no-store'
assert caixa[-1][:2] == ('ana@exemplo.com', 'confirmar') and sql('SELECT count(*) FROM contas') == [(0,)]
chave = caixa[-1][2]
igual(post(a, 'conta/entrar', {'email': 'ana@exemplo.com', 'senha': SENHA}), post(a, 'conta/entrar', {'email': 'nao@exemplo.com', 'senha': SENHA}))
assert chave not in str(sql('SELECT * FROM pendentes')) and SENHA not in str(sql('SELECT * FROM pendentes'))
# sem a senha do cadastro o link não abre a conta: serve para quem recebe um cadastro feito por outra pessoa
assert post(a, 'conta/confirmar', {'chave': chave}).status_code == 422
assert post(a, 'conta/confirmar', {'chave': chave, 'senha': OUTRA}).status_code == 403 and sql('SELECT count(*) FROM contas') == [(0,)]
certo = {'chave': chave, 'senha': SENHA}
assert post(a, 'conta/confirmar', certo).json() == {'ok': True} and post(a, 'conta/confirmar', certo).status_code == 410
r = post(a, 'conta/entrar', {'email': 'ANA@exemplo.com', 'senha': SENHA})
DONA = {'apelido': 'Ana_1', 'email': 'ana@exemplo.com', 'termos': '1', 'aceitar_termos': False}
assert r.json() == DONA
biscoito = r.headers['set-cookie']
assert biscoito.startswith('__Host-forja=') and all(x in biscoito.lower() for x in ('httponly', 'secure', 'samesite=strict', 'path=/', 'max-age=7776000'))
assert 'domain' not in biscoito.lower()
token_a = a.cookies['__Host-forja']
assert token_a not in str(sql('SELECT * FROM sessoes')) and sql('SELECT senha FROM contas')[0][0].startswith('$argon2id$v=19$m=19456,t=2,p=1$')
assert sql('SELECT termos_versao, aceite_em > 0 FROM contas') == [('1', 1)]
assert a.get('/api/conta').json() == DONA and a.get('/api/conta').headers['cache-control'] == 'no-store'
assert a.get('/api/salvo').json() == {'revisao': 0, 'de_revisao': 0, 'gravado_em': None, 'salvo': None, 'importacao_disponivel': True}
r = post(a, 'salvo', {'revisao': 0, 'salvo': JOGO, 'importar': True})
assert r.status_code == 200 and r.json()['revisao'] == 1 and r.json()['resumo'] == {'xp': 800, 'nivel': 5, 'brasas': 2}, r.text
guardado = a.get('/api/salvo').json()['salvo']
assert a.get('/api/salvo').headers['content-type'] == 'application/json'
assert guardado['xp']['warrior'] == 700 and guardado['brasas'] == 2 and guardado['bolsa'] == [] and 'apelido' not in guardado
for extra in ({}, {'revisao': 1}, {'forcar': True}, {'importar': True}):
    assert post(a, 'salvo', {'salvo': {**JOGO, 'brasas': 3}, **extra}).status_code == 403
assert a.get('/api/salvo').json()['salvo'] == guardado
print('criar, confirmar, entrar e salvar: ok')

# uma conta não lê, grava nem apaga a de outra
b = nova('bia@exemplo.com', 'Bia')
assert b.get('/api/salvo').json()['salvo'] is None and b.get('/api/conta').json()['apelido'] == 'Bia'
assert post(b, 'salvo', {'revisao': 0, 'salvo': {'versao': 5}, 'conta': 1, 'id': 1}).status_code == 200
assert a.get('/api/salvo').json()['salvo']['brasas'] == 2
assert post(b, 'conta/apagar', {'senha': SENHA + 'x', 'id': 1}).status_code == 403

# cookie ausente, adulterado, vencido e revogado
assert cliente().get('/api/conta').status_code == 401 and cliente().get('/api/salvo').status_code == 401
for ruim in (token_a[:-1] + ('A' if token_a[-1] != 'A' else 'B'), "' OR 1=1 --", 'x' * 500):
    assert cliente().get('/api/salvo', headers={'cookie': f'__Host-forja={ruim}'}).status_code == 401
    assert post(cliente(), 'salvo', {'revisao': 0, 'salvo': JOGO}).status_code == 401
com = lambda t: cliente().get('/api/conta', headers={'cookie': f'__Host-forja={t}'}).status_code
assert com(token_a) == 200
passar(2 * 86400)
r = a.get('/api/conta')
assert r.status_code == 200 and '__Host-forja=' in r.headers['set-cookie']  # usar renova
passar(89 * 86400)
assert com(token_a) == 200
passar(91 * 86400)
assert com(token_a) == 401
assert post(a, 'conta/entrar', {'email': 'ana@exemplo.com', 'senha': SENHA}).status_code == 200
token_a = a.cookies['__Host-forja']
assert post(a, 'conta/sair').status_code == 200 and com(token_a) == 401 and not a.cookies.get('__Host-forja')
donos = []
for _ in range(11):
    zerar_limites()
    c = cliente()
    assert post(c, 'conta/entrar', {'email': 'ana@exemplo.com', 'senha': SENHA}).status_code == 200
    donos.append(c.cookies['__Host-forja'])
assert com(donos[0]) == 401 and com(donos[1]) == 200 and sql('SELECT count(*) FROM sessoes WHERE conta = 1') == [(10,)]
a = c
print('cookies e sessões: ok')

# origem e tipo de conteúdo; nada muda
for rota in ('conta/criar', 'conta/confirmar', 'conta/entrar', 'conta/sair', 'conta/esqueci', 'conta/nova-senha', 'conta/senha', 'conta/apagar',
             'conta/pedir-exclusao', 'conta/confirmar-exclusao', 'conta/aceitar', 'salvo'):
    for origem in (None, 'https://mal.example', SITE + '.mal.example', 'null'):
        assert post(a, rota, origem=origem).status_code == 403, rota
    assert post(a, rota, content=b'{}', tipo='text/plain').status_code == 415, rota
assert a.get('/api/conta').status_code == 200
print('origem e tipo: ok')

# e-mail que existe e que não existe: mesma resposta, mesmo tempo
def medir(rota, existe, falta, extra):
    tempos = {existe: [], falta: []}
    for _ in range(12):
        par = []
        for email in (existe, falta):
            zerar_limites()
            c = cliente()
            t = time.perf_counter()
            par.append(post(c, rota, {'email': email, **extra(email)}))
            tempos[email].append(time.perf_counter() - t)
        igual(*par)
    um, outro = (statistics.median(v) for v in tempos.values())
    assert abs(um - outro) < max(um, outro) * .35 + .004, (rota, um, outro)
    return par[0]


zerar_limites()
sql('DELETE FROM pendentes')
assert medir('conta/entrar', 'ana@exemplo.com', 'ninguem@exemplo.com', lambda e: {'senha': OUTRA}).status_code == 401
n = [0]


def pedido(e):
    n[0] += 1
    sql('DELETE FROM pendentes')
    return {'senha': SENHA, 'apelido': f'novo{n[0]}', 'termos': '1', 'maior_de_13': True}


assert medir('conta/criar', 'ana@exemplo.com', 'livre@exemplo.com', pedido).json() == {'ok': True}
assert caixa[-2][0] == 'ana@exemplo.com' and caixa[-2][1] is None and 'já tem uma' in caixa[-2][3] and caixa[-1][1] == 'confirmar'
for rota in ('conta/esqueci', 'conta/pedir-exclusao'):
    antes_n = len(caixa)
    assert medir(rota, 'ana@exemplo.com', 'ninguem@exemplo.com', lambda e: {}).json() == {'ok': True}
    assert [m[0] for m in caixa[antes_n:]] == ['ana@exemplo.com'] * 12  # quem não tem conta não recebe nada
# o apelido fica segurado exista ou não a conta, e o mesmo endereço pode pedir de novo
zerar_limites()
sql('DELETE FROM pendentes')
for email, apelido in (('ana@exemplo.com', 'Segura1'), ('livre@exemplo.com', 'Segura2')):
    assert criar(cliente(), email, apelido).status_code == 200
    assert criar(cliente(), email, apelido).status_code == 200
    assert criar(cliente(), 'terceiro@exemplo.com', apelido.upper()).status_code == 409
ja = [m for m in caixa if m[0] == 'ana@exemplo.com'][-1]
assert ja[2] is None
passar(2 * 86400 + 5)
assert criar(cliente(), 'terceiro@exemplo.com', 'segura2').status_code == 200  # 48 h: o apelido é solto
print('mesma resposta e mesmo tempo: ok')

# entrada ruim: injeção, cabeçalho, apelidos, senhas, termos; nada disso volta na resposta
zerar_limites()
sql('DELETE FROM pendentes')
n_antes, c = len(caixa), cliente()
for email in ("x'); DROP TABLE contas;--", 'a@c.com\nBcc: b@c.com', 'a@c.com\r\nSubject: x', 'a@c.com,b@c.com', '=?utf-8?q?vitima=40x.com?=@c.com', '<b>@c.com', 'a' * 250 + '@c.com'):
    assert criar(c, email, 'Zeca').status_code == 422, email
    assert post(c, 'conta/esqueci', {'email': email}).status_code == 422, email
    assert post(c, 'conta/entrar', {'email': email, 'senha': SENHA}).status_code in (401, 422, 429), email
for apelido in ('ab', 'a' * 17, '1abc', 'josé', 'a b c', 'Zeca\nBcc: b@c.com', '<img src=x>', "x' OR '1", 'Admin', 'adm1n', 'ADM1N_2', 'F0rja', 'sup0rte1',
                'm0derad0r', 'porra', 'P0RR4', 'car4lho', 'c4r4lh0', 'm3rda99', 'xx_puta', 'cu_de', 'p-u-t-a', 'bu_ce_ta', 'Forja'):
    assert criar(c, 'zeca@exemplo.com', apelido).status_code == 422, apelido
for apelido in ('Lucas', 'Marcus', 'computador', 'Unicornio', 'Paulo', 'Rolando', 'Viajante7'):
    assert contas.apelido_permitido(apelido), apelido
for senha in ('curta12', 'x' * 129, '12345678', 'SENHA123', 'aaaaaaaaaa', 'zeca@exemplo.com', 'Zeca_da_Silva'):
    r = criar(c, 'zeca@exemplo.com', 'Zeca_da_Silva', senha)
    assert r.status_code == 422 and senha not in r.text, senha
for extra in ({'termos': None}, {'termos': 1}, {'email': None}, {'senha': ['segredo-em-lista']}):
    r = post(c, 'conta/criar', {'email': 'zeca@exemplo.com', 'senha': SENHA, 'apelido': 'Zeca', 'termos': '1', 'maior_de_13': True, **extra})
    assert r.status_code == 422 and r.json() == {'detail': 'Pedido inválido'}, r.text
assert post(c, 'conta/criar', {'email': 'zeca@exemplo.com', 'senha': SENHA, 'apelido': 'Zeca'}).status_code == 422  # sem aceite
for cru in (b'', b'{', b'[]', b'null', b'\xff', b'{"email":"a@b.com","senha":"segredo\\ud800"}', b'[' * 3000, b'{"chave":NaN}'):
    for rota in ('conta/entrar', 'conta/criar', 'conta/confirmar'):
        r = post(c, rota, content=cru)
        assert r.status_code == 422 and 'segredo' not in r.text, (rota, cru[:30], r.text)
assert len(caixa) == n_antes and sql('SELECT count(*) FROM pendentes') == [(0,)] and sql('SELECT count(*) FROM contas') == [(2,)]
print('entradas ruins: ok')

# corpo grande (recusado sem ler tudo), aninhado e salvo fora do formato
zerar_limites()
assert post(c, 'conta/entrar', content=b' ' * 5000).status_code == 413
assert post(a, 'salvo', {'revisao': 2, 'salvo': {'versao': 5, 'x': 'y' * 263000}}).status_code == 413
assert post(a, 'salvo', {'revisao': 2, 'salvo': {'versao': 5, 'x': 'é' * 131100}}).status_code in (413,)


async def aos_pedacos():
    pedidos, saida = [], []

    async def receber():
        pedidos.append(1)
        return {'type': 'http.request', 'body': b' ' * 1024, 'more_body': len(pedidos) < 1000}

    async def mandar(m):
        saida.append(m)

    cab = [(b'host', b'forja.teste'), (b'origin', SITE.encode()), (b'content-type', b'application/json')]
    await main.app({'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1', 'method': 'POST', 'scheme': 'https', 'path': '/api/conta/entrar',
                    'raw_path': b'/api/conta/entrar', 'query_string': b'', 'headers': cab, 'client': None, 'server': None, 'root_path': ''}, receber, mandar)
    assert saida[0]['status'] == 413 and len(pedidos) <= 6, (saida[0], len(pedidos))


asyncio.run(aos_pedacos())
fundo = b'{"revisao":2,"salvo":{"versao":5,"x":' + b'[' * 100000 + b']' * 100000 + b'}}'
assert post(a, 'salvo', content=fundo).status_code == 422
assert post(a, 'salvo', content=b'{"revisao":2,"salvo":{"versao":5,"x":' + b'[' * 40 + b']' * 40 + b'}}').status_code == 422
for ruim in (b'1e999', b'NaN', b'"\\ud800"', b'9' * 5000):
    assert post(a, 'salvo', content=b'{"revisao":2,"salvo":{"versao":5,"x":' + ruim + b'}}').status_code == 422, ruim[:10]
for salvo in ([], 'x', {}, {'versao': '5'}, {'versao': True}):
    assert post(a, 'salvo', {'revisao': 2, 'salvo': salvo}).status_code == 422
assert a.get('/api/salvo').json()['revisao'] == 1
z = nova('zed@exemplo.com', 'Zed')
assert post(z, 'salvo', {'salvo': {'versao': 99}}).status_code == 422  # formato que o jogo não abre não gasta a importação
assert post(z, 'salvo', {'salvo': {'versao': 5, 'xp': 'muito', 'brasas': 99}}).json()['resumo'] == {'xp': 0, 'nivel': 1, 'brasas': 0}
print('tamanhos e formatos: ok')

# duas criações do mesmo apelido e duas gravações com a mesma revisão, ao mesmo tempo
for i in range(5):
    zerar_limites()
    sql('DELETE FROM pendentes')
    with ThreadPoolExecutor(2) as p:
        r = list(p.map(lambda e: criar(cliente(), e, f'Gemeo{i}').status_code, ('g1@exemplo.com', 'g2@exemplo.com')))
    assert sorted(r) == [200, 409], r
    par = nova(f'corrida{i}@exemplo.com', f'Corrida{i}')
    outro = cliente()
    outro.cookies = par.cookies
    with ThreadPoolExecutor(2) as p:
        r = list(p.map(lambda c: post(c, 'salvo', {'salvo': JOGO}).status_code, (par, outro)))
    assert sorted(r) == [200, 403], r
print('corridas: ok')

# bloqueio por erros, igual para quem não existe, e liberação após 15 minutos
zerar_limites()
assert post(b, 'conta/entrar', {'email': 'bia@exemplo.com', 'senha': SENHA}).status_code == 200  # a sessão antiga venceu com o relógio adiantado
zerar_limites()
entra = lambda e, s: post(cliente(), 'conta/entrar', {'email': e, 'senha': s})
for email in ('bia@exemplo.com', 'ninguem@exemplo.com'):
    assert [entra(email, OUTRA).status_code for _ in range(10)] == [401] * 10
igual(entra('bia@exemplo.com', SENHA), entra('ninguem@exemplo.com', SENHA))
r = entra(' BIA@exemplo.com', SENHA)
assert r.status_code == 429 and 0 < int(r.headers['retry-after']) <= 900
assert b.get('/api/salvo').status_code == 200 and post(b, 'salvo', {'salvo': JOGO}).status_code == 403  # quem está dentro segue: a rota responde, e já foi usada
assert entra('ana@exemplo.com', SENHA).status_code == 200
passar(890)
assert entra('bia@exemplo.com', SENHA).status_code == 429
passar(20)
assert entra('bia@exemplo.com', SENHA).status_code == 200
with ThreadPoolExecutor(16) as p:
    r = list(p.map(lambda _: entra('bia@exemplo.com', OUTRA).status_code, range(16)))
assert r.count(401) == 10 and r.count(429) == 6, r  # juntos não furam o limite
assert [post(b, 'conta/apagar', {'senha': OUTRA}).status_code for _ in range(11)] == [403] * 10 + [429]
print('bloqueio: ok')

# trocar a senha pelo link, mesmo com o login segurado; links de outro tipo, vencidos e usados
zerar_limites()
passar(901)
dona = cliente()  # já estava dentro, para se ver o que a troca faz com a sessão deste navegador
assert post(dona, 'conta/entrar', {'email': 'bia@exemplo.com', 'senha': SENHA}).status_code == 200
for _ in range(10):
    entra('bia@exemplo.com', OUTRA)
assert entra('bia@exemplo.com', SENHA).status_code == 429
link = lambda rota, email: (post(cliente(), f'conta/{rota}', {'email': email}), caixa[-1][2])[1]
usa = lambda rota, chave, **k: post(cliente(), f'conta/{rota}', {'chave': chave, **k}).status_code
k_senha, k_apagar = link('esqueci', 'bia@exemplo.com'), link('pedir-exclusao', 'bia@exemplo.com')
assert caixa[-2][1] == 'senha' and caixa[-1][1] == 'apagar' and k_senha not in str(sql('SELECT * FROM links'))
assert usa('nova-senha', k_apagar, senha=OUTRA) == 410 and usa('confirmar-exclusao', k_senha) == 410 and usa('confirmar', k_senha, senha=SENHA) == 410
assert usa('nova-senha', k_senha, senha='bia@exemplo.com') == 422  # senha recusada não gasta o link
r = post(dona, 'conta/nova-senha', {'chave': k_senha, 'senha': OUTRA})
assert r.status_code == 200 and usa('nova-senha', k_senha, senha=SENHA) == 410
# não abre sessão: tira o cookie, derruba todas e solta o limite, e a dona entra com a senha nova
assert 'Max-Age=0' in r.headers['set-cookie'] and not dona.cookies and dona.get('/api/conta').status_code == 401
assert entra('bia@exemplo.com', OUTRA).status_code == 200
assert b.get('/api/conta').status_code == 401  # todas as sessões caíram
assert entra('bia@exemplo.com', SENHA).status_code == 401 and entra('bia@exemplo.com', OUTRA).status_code == 200
zerar_limites()
k_senha, k_apagar = link('esqueci', 'bia@exemplo.com'), link('pedir-exclusao', 'bia@exemplo.com')
passar(3601)
assert usa('nova-senha', k_senha, senha=SENHA) == 410 and usa('confirmar-exclusao', k_apagar) == 410
criar(cliente(), 'tarde@exemplo.com', 'Tarde')
k = caixa[-1][2]
assert [usa('confirmar', k, senha=OUTRA) for _ in range(11)] == [403] * 10 + [429]
passar(2 * 86400 + 1)
assert usa('confirmar', k, senha=SENHA) == 410
print('links: ok')

# trocar a senha estando dentro derruba as outras sessões
zerar_limites()
um, dois = cliente(), cliente()
for x in (um, dois):
    assert post(x, 'conta/entrar', {'email': 'ana@exemplo.com', 'senha': SENHA}).status_code == 200
assert post(um, 'conta/senha', {'atual': OUTRA, 'nova': OUTRA}).status_code == 403
assert post(um, 'conta/senha', {'atual': SENHA, 'nova': 'ana@exemplo.com'}).status_code == 422
assert post(um, 'conta/senha', {'atual': SENHA, 'nova': OUTRA}).status_code == 200
assert um.get('/api/conta').status_code == 200 and dois.get('/api/conta').status_code == 401
assert entra('ana@exemplo.com', SENHA).status_code == 401 and entra('ana@exemplo.com', OUTRA).status_code == 200

# hash com parâmetros antigos é refeito no login
antigo = contas.PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1).hash(OUTRA)
sql("UPDATE contas SET senha = ? WHERE email = 'ana@exemplo.com'", antigo)
assert entra('ana@exemplo.com', OUTRA).status_code == 200
assert '$m=19456,t=2,p=1$' in sql("SELECT senha FROM contas WHERE email = 'ana@exemplo.com'")[0][0]

# fila cheia
for _ in range(contas.FILA):
    assert contas.vagas.acquire(blocking=False)
r = entra('ana@exemplo.com', OUTRA)
assert r.status_code == 503 and r.headers['retry-after'] and r.headers['cache-control'] == 'no-store'
for _ in range(contas.FILA):
    contas.vagas.release()
print('senha, hash e fila: ok')

# limites de e-mail: três por endereço, teto do dia, contas novas por dia
zerar_limites()
n_antes = len(caixa)
for e in ('ana@exemplo.com', 'ana@exemplo.com', 'ana@exemplo.com', 'ana@exemplo.com'):
    assert post(cliente(), 'conta/esqueci', {'email': e}).json() == {'ok': True}
assert len(caixa) == n_antes + 3
for v in ('v.a@gmail.com', 'va+1@gmail.com', 'va@googlemail.com', 'v.a+2@gmail.com'):
    assert criar(cliente(), v, 'Varias' + str(len(v))).status_code == 200
assert len(caixa) == n_antes + 6
teto = dict(contas.TETO)
contas.TETO['criar'] = 3
assert criar(cliente(), 'mais@exemplo.com', 'Mais').status_code == 503
# a cota de criar e a de senha do endereço acabaram; a de apagar não
assert post(cliente(), 'conta/pedir-exclusao', {'email': 'ana@exemplo.com'}).status_code == 200 and len(caixa) == n_antes + 7
# pedidos para quem não tem conta não gastam o teto de senha
contas.TETO['senha'] = 4
for n in range(10):
    assert post(cliente(), 'conta/esqueci', {'email': f'n{n}@exemplo.com'}).json() == {'ok': True}
assert len(caixa) == n_antes + 7
assert post(cliente(), 'conta/esqueci', {'email': 'bia@exemplo.com'}).json() == {'ok': True} and len(caixa) == n_antes + 8
# no teto, a resposta não diz quem tem conta, e nada sai
igual(post(cliente(), 'conta/esqueci', {'email': 'bia@exemplo.com'}), post(cliente(), 'conta/esqueci', {'email': 'ninguem@exemplo.com'}))
assert len(caixa) == n_antes + 8
contas.TETO.update(teto)
del os.environ['SMTP_PASS']
assert criar(cliente(), 'mais@exemplo.com', 'Mais').status_code == 503 and post(cliente(), 'conta/esqueci', {'email': 'ana@exemplo.com'}).status_code == 503
os.environ['SMTP_PASS'] = ligado['SMTP_PASS']
assert sqlite3.connect(os.environ['FORJA_BANCO']).execute("SELECT count(*) FROM sqlite_master WHERE name = 'inscritos'").fetchone() == (0,)
print('limites de e-mail: ok')

# jogar sem conta segue como antes
anonimo = cliente()
assert anonimo.post('/api/partida', json={'id': 'a' * 32, 'visita': 'c' * 32, 'modo': 'luta-1'}).status_code == 204 and 'set-cookie' not in respostas[-1].headers

# mais de 13 anos e aceite: sem eles nada é criado; termos novos pedem aceite outra vez
zerar_limites()
sql('DELETE FROM pendentes')
n_antes, c = len(caixa), cliente()
base = {'email': 'novo@exemplo.com', 'senha': SENHA, 'apelido': 'Novato'}
for extra in ({'termos': '1'}, {'termos': '1', 'maior_de_13': False}, {'termos': '1', 'maior_de_13': 'true'}, {'termos': '1', 'maior_de_13': 1},
              {'maior_de_13': True}, {'termos': '0', 'maior_de_13': True}):
    assert post(c, 'conta/criar', {**base, **extra}).status_code == 422, extra
assert len(caixa) == n_antes and sql('SELECT count(*) FROM pendentes') == [(0,)] and sql('SELECT count(*) FROM envios') == [(0,)]
j = nova('leo@exemplo.com', 'Leo')
contas.TERMOS = '2'
assert j.get('/api/conta').json()['aceitar_termos'] is True and j.get('/api/conta').json()['termos'] == '2'
assert post(j, 'conta/aceitar', {'termos': '1'}).status_code == 422 and post(cliente(), 'conta/aceitar', {'termos': '2'}).status_code == 401
assert post(j, 'conta/aceitar', {'termos': '2'}).status_code == 200 and j.get('/api/conta').json()['aceitar_termos'] is False
assert sql("SELECT termos_versao, maior_de_13 FROM contas WHERE apelido = 'Leo'") == [('2', 1)]
contas.TERMOS = '1'
print('13 anos e termos: ok')

# importação do aparelho: uma vez só, nem com forçar, nem depois de um jogo novo
assert j.get('/api/salvo').json()['importacao_disponivel'] is True
assert post(j, 'salvo', {'revisao': 0, 'salvo': JOGO, 'importar': True}).status_code == 200
assert j.get('/api/salvo').json()['importacao_disponivel'] is False
for extra in ({}, {'forcar': True}):
    r = post(j, 'salvo', {'revisao': 1, 'salvo': {'versao': 5, 'brasas': 6}, 'importar': True, **extra})
    assert r.status_code == 403, r.text
r = post(j, 'jogo/atos', {'ops': [{'n': 1, 'id': 'a' * 16, 'ato': 'comecarNovo', 'dados': {}}]})  # jogo novo: é um ato
assert r.status_code == 200, r.text
assert j.get('/api/salvo').json()['revisao'] == 2 and j.get('/api/salvo').json()['salvo']['brasas'] == 0
m = nova('mel@exemplo.com', 'Mel')
assert post(m, 'jogo/atos', {'ops': [{'n': 1, 'id': 'b' * 16, 'ato': 'comecarNovo', 'dados': {}}]}).status_code == 200  # começou a jogar: a importação está gasta
assert m.get('/api/salvo').json()['importacao_disponivel'] is False
assert post(m, 'salvo', {'revisao': 1, 'salvo': JOGO, 'importar': True}).status_code == 403
print('importação: ok')

# direito de acesso: só o dono, com tudo e sem hash nem token
assert cliente().get('/api/conta/dados').status_code == 401
r = j.get('/api/conta/dados')
d = r.json()
assert r.headers['cache-control'] == 'no-store' and d['email'] == 'leo@exemplo.com' and d['apelido'] == 'Leo' and d['maior_de_13'] is True
assert d['termos_versao'] == '2' and d['aceite_em'] and d['criada_em'] and d['importado_em'] and len(d['sessoes']) == 1
assert d['salvo']['salvo']['brasas'] == 0 and d['salvo_anterior']['salvo']['brasas'] == 2 and [x['ato'] for x in d['atos']] == ['comecarNovo']
assert d['ranking'] == {'ligado': 0, 'uf': None, 'xp': 0, 'chegou_em': None} and d['premios'] == []
assert not any(x in r.text for x in ('argon2', 'senha', 'chave', j.cookies['__Host-forja'], resumo_de(j.cookies['__Host-forja']), 'mel@exemplo.com'))
print('meus dados: ok')

# apagar, pelos dois caminhos, leva tudo
zerar_limites()
tem = lambda i: [sql(f'SELECT count(*) FROM {t} WHERE {col} = ?', i)[0][0] for t, col in (('contas', 'id'), ('sessoes', 'conta'), ('salvos', 'conta'), ('links', 'conta'))]
assert all(tem(1)[:3])
assert post(um, 'conta/apagar', {'senha': OUTRA}).status_code == 200 and tem(1) == [0, 0, 0, 0] and um.get('/api/conta').status_code == 401
assert entra('ana@exemplo.com', OUTRA).status_code == 401
assert all(tem(2)[:1]) and tem(2)[2] == 1
k = link('pedir-exclusao', 'bia@exemplo.com')
assert usa('confirmar-exclusao', k) == 200 and usa('confirmar-exclusao', k) == 410 and tem(2) == [0, 0, 0, 0]
assert sql("SELECT count(*) FROM pendentes WHERE email IN ('ana@exemplo.com', 'bia@exemplo.com')") == [(0,)]
resto = b''.join(open(os.path.join(pasta, f), 'rb').read() for f in os.listdir(pasta) if f.startswith('contas.db'))
assert b'ana@exemplo.com' not in resto and b'bia@exemplo.com' not in resto
print('apagar: ok')

# nem senha nem token em resposta nenhuma, e nada de dado no log
for r in respostas:
    assert not any(s in r.text for s in (SENHA, OUTRA, '$argon2', token_a)), r.text
    if r.request.url.path.startswith('/api/conta') and '@' in r.text:
        assert r.request.url.path in ('/api/conta', '/api/conta/entrar', '/api/conta/dados') and r.status_code == 200
assert not any(s in saida_log.getvalue() for s in (SENHA, OUTRA, '@exemplo.com', token_a))
print('respostas e log: ok')
