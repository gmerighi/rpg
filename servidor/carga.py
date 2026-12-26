"""Carga no computador, com banco temporário: tempo de resposta, erros e memória (Python mais o Node filho). Nunca contra o servidor no ar.

Uso: uv run --with-requirements servidor/requirements.txt --with httpx python servidor/carga.py [clientes] [segundos] [pausa]
`pausa` é o intervalo de cada cliente entre pedidos (0 = esforço máximo). Rota que ainda não existe aparece como "não existe" e fica de fora.
"""
import json
import os
import random
import secrets
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing
from pathlib import Path

import httpx

AQUI = Path(__file__).resolve().parent
CLIENTES, SEGUNDOS, PAUSA = (float(x) for x in (sys.argv[1:] + ['100', '30', '0'][len(sys.argv) - 1:]))
CLIENTES = int(CLIENTES)
CONTAS = max(1000, CLIENTES)

pasta = tempfile.mkdtemp()
with socket.socket() as s:
    s.bind(('127.0.0.1', 0))
    porta = s.getsockname()[1]
SITE = f'http://127.0.0.1:{porta}'
os.environ.update(FORJA_BANCO=f'{pasta}/inscritos.db', FORJA_CONTAS=f'{pasta}/contas.db', FORJA_SITE=SITE, FORJA_COOKIE_INSEGURO='1')
import contas  # noqa: E402

SALVO = {'versao': 5, 'x': 'a' * 6000}  # 6 KB, como no estudo de 25/12/2026
with closing(contas.abrir()) as con, con:
    for i in range(1, CONTAS + 1):
        con.execute('INSERT INTO contas (id, email, apelido, senha, termos_versao, aceite_em, maior_de_13, criada_em, importado_em) VALUES (?,?,?,?,?,?,1,?,?)', (i, f'c{i}@exemplo.com', f'carga{i}', 'x', contas.TERMOS, 0, 0, 0))
        con.execute('INSERT INTO salvos (conta, revisao, gravado_em, dados, xp, nivel, brasas) VALUES (?,1,0,?,0,1,0)', (i, json.dumps(SALVO)))
        con.execute('INSERT INTO sessoes VALUES (?,?,?,?)', (contas.resumo(f'carga-{i}'), i, 2**40, 2**40))


def lote(n):
    """Três atos seguidos a partir do número `n`, como a fila do aparelho manda."""
    return {'ops': [{'n': n + i, 'id': secrets.token_hex(16), 'ato': 'mover', 'dados': {'mapa': None}} for i in range(3)]}


# nome: (peso na mistura, pedido). Pesos: premissa não conferida (quase tudo atos; abrir e ranking, raros).
ROTAS = {
    'atos': (60, lambda c, n: c.post('/api/jogo/atos', json=lote(n))),
    'abrir': (3, lambda c, n: c.post('/api/jogo/abrir', json={})),
    'ranking': (5, lambda c, n: c.get('/api/ranking')),
    'ranking/entrar': (1, lambda c, n: c.post('/api/ranking/entrar', json={})),
    'ranking/sair': (1, lambda c, n: c.post('/api/ranking/sair', json={})),
    'conta': (3, lambda c, n: c.get('/api/conta')),
    'salvo': (3, lambda c, n: c.get('/api/salvo')),
    'partida': (24, lambda c, n: c.post('/api/partida', json={'id': secrets.token_hex(16), 'visita': secrets.token_hex(16), 'modo': 'luta-1'})),
}


def cliente(i):
    return httpx.Client(base_url=SITE, headers={'origin': SITE, 'cookie': f'forja=carga-{i}'}, timeout=30)


def memoria(pid):
    """MB do serviço e dos filhos dele."""
    pids = [str(pid), *subprocess.run(['pgrep', '-P', str(pid)], capture_output=True, text=True).stdout.split()]
    r = subprocess.run(['ps', '-o', 'rss=', '-p', ','.join(pids)], capture_output=True, text=True).stdout
    return sum(int(x) for x in r.split()) // 1024


log = open(f'{pasta}/servico.log', 'w')
servico = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'main:app', '--port', str(porta), '--no-access-log', '--limit-concurrency', '100'],
                           cwd=AQUI, stdout=log, stderr=log)
try:
    with cliente(1) as c:
        for _ in range(100):
            try:
                c.get('/api/conta')
                break
            except httpx.TransportError:
                time.sleep(0.1)
        faltam = [nome for nome, (_, f) in ROTAS.items() if f(c, 1).status_code in (404, 405)]
    for nome in faltam:
        del ROTAS[nome]
        print(f'{nome}: não existe neste código')
    parado, pico = memoria(servico.pid), [0]
    medidas = []  # (rota, segundos, status)
    fim = time.time() + SEGUNDOS

    def jogar(i):
        with cliente(i) as c:
            n = 1
            time.sleep(random.random() * PAUSA)
            while time.time() < fim:
                nome = random.choices(list(ROTAS), [p for p, _ in ROTAS.values()])[0]
                t = time.perf_counter()
                try:
                    r = ROTAS[nome][1](c, n)
                    medidas.append((nome, time.perf_counter() - t, r.status_code))
                    if nome == 'atos' and r.status_code in (200, 409):  # 409: o número já foi (a sondagem usou o primeiro)
                        n = r.json()['n'] + 1
                except httpx.TransportError as e:
                    medidas.append((nome, time.perf_counter() - t, type(e).__name__))
                time.sleep(PAUSA)

    fios = [threading.Thread(target=jogar, args=(i,)) for i in range(1, CLIENTES + 1)]
    for f in fios:
        f.start()
    while any(f.is_alive() for f in fios):
        pico[0] = max(pico[0], memoria(servico.pid))
        time.sleep(0.2)
finally:
    servico.terminate()
    servico.wait()

print(f'{CLIENTES} clientes, {SEGUNDOS:.0f} s, pausa {PAUSA} s: {len(medidas) / SEGUNDOS:.0f} pedidos/s; memória {parado} MB parado, {pico[0]} MB no pico')
for nome in ROTAS:
    linhas = [(s, st) for n, s, st in medidas if n == nome]
    if not linhas:
        continue
    t = sorted(s for s, _ in linhas)
    ruins = {}
    for _, st in linhas:
        if not isinstance(st, int) or st >= 400:
            ruins[st] = ruins.get(st, 0) + 1
    print(f'  {nome:15} {len(t):6}  mediana {statistics.median(t) * 1000:6.1f} ms  p99 {t[int(len(t) * .99)] * 1000:7.1f} ms  erros {ruins or 0}')
erros = Path(f'{pasta}/servico.log').read_text()
print(f'no log do serviço: {erros.count("Exception in ASGI application")} erros 500, {erros.count("database is locked")} "database is locked"')
aceitos = [1 for n, _, st in medidas if n == 'atos' and st == 200]
if 'atos' in ROTAS and not aceitos:
    print('ATENÇÃO: nenhum lote de atos foi aceito. Acerte lote() antes de usar estes números.')
    sys.exit(1)
