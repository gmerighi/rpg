"""WAL, cópia cifrada, volta da cópia e avisos. Nada sai do computador: rclone para uma pasta local, chave gpg descartável e SMTP falso.

Precisa de sqlite3, gpg, rclone e openssl. Cada conferência roda sozinha; no fim, sai com erro se alguma falhou.
Uso: uv run --with-requirements servidor/requirements.txt --with httpx python servidor/testar_operacao.py
"""
import base64
import datetime as dt
import email
import email.policy
import json
import os
import shutil
import signal
import socket
import socketserver
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from contextlib import closing
from pathlib import Path

import httpx

AQUI = Path(__file__).resolve().parent
T = Path(tempfile.mkdtemp())
gnupg, so_publica = T / 'gnupg', T / 'gnupg-vps'
for p in (gnupg, so_publica, T / 'drive'):
    p.mkdir(mode=0o700)
os.environ.update(FORJA_BANCO=str(T / 'nao-usado.db'), FORJA_CONTAS=str(T / 'nao-usado-contas.db'), GNUPGHOME=str(gnupg), RCLONE_CONFIG=str(T / 'rclone.conf'))
# um remoto de verdade do rclone, como o `gdrive:`, só que apontando para uma pasta daqui
(T / 'rclone.conf').write_text(f'[drive]\ntype = alias\nremote = {T}/drive\n')

import contas  # noqa: E402
import main  # noqa: E402

SENHA = 'cavalo-bateria-7'
HOJE = dt.date.today().isoformat()
antigo, quase = ((dt.date.today() - dt.timedelta(days=d)).isoformat() for d in (45, 29))
processos, parar = [], threading.Event()


def limpar():
    """Encerra o que o teste abriu: gravadores, serviços e agentes do gpg."""
    parar.set()
    while processos:
        p = processos.pop()
        p.terminate()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()


def sql(banco, q, *a):
    with closing(sqlite3.connect(banco, timeout=10)) as con, con:
        return con.execute(q, a).fetchall()


def porta_livre():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def subir(pasta, log=None):
    porta = porta_livre()
    env = {**os.environ, 'FORJA_BANCO': f'{pasta}/inscritos.db', 'FORJA_CONTAS': f'{pasta}/contas.db',
           'FORJA_SITE': f'http://127.0.0.1:{porta}', 'FORJA_COOKIE_INSEGURO': '1'}
    p = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'main:app', '--port', str(porta), '--no-access-log', '--limit-concurrency', '100'],
                         cwd=AQUI, env=env, stdout=subprocess.DEVNULL, stderr=log or subprocess.DEVNULL)
    processos.append(p)
    c = httpx.Client(base_url=env['FORJA_SITE'], headers={'origin': env['FORJA_SITE']}, timeout=30)
    for _ in range(100):
        try:
            c.get('/api/conta')
            return p, c, porta
        except httpx.TransportError:
            time.sleep(0.1)
    raise AssertionError('o serviço não subiu')


# chave descartável: a pública vai para o "servidor", a outra fica só no GNUPGHOME do teste
def gpg(*a):
    subprocess.run(['gpg', '--batch', '--quiet', *a], check=True, capture_output=True)


publica = T / 'copia.pub.asc'


class Mundo:
    """Uma VPS de mentira: dados, cópias e a pasta no destino."""

    def __init__(self, nome, bancos=True):
        self.raiz = T / nome
        self.dados, self.copias, self.destino = self.raiz / 'dados', self.raiz / 'copias', T / 'drive' / nome
        for p in (self.dados, self.copias, self.destino):
            p.mkdir(parents=True, mode=0o700)
        self.amb = {**os.environ, 'FORJA_DADOS': str(self.dados), 'FORJA_COPIAS': str(self.copias), 'FORJA_CHAVE': str(publica),
                    'FORJA_REMOTO': f'drive:{nome}', 'GNUPGHOME': str(so_publica)}
        if bancos:
            sql(self.dados / 'inscritos.db', 'CREATE TABLE inscritos (email TEXT)')
            self.criar_contas()

    def criar_contas(self):
        for t in ('contas', 'sessoes', 'links', 'pendentes'):
            sql(self.dados / 'contas.db', f'CREATE TABLE {t} (x)')  # nosemgrep: nomes da lista fixa acima

    def copiar(self, **k):
        return subprocess.run(['bash', str(AQUI / 'backup.sh')], cwd=self.raiz, env={**self.amb, **k}, capture_output=True, text=True, timeout=60)

    def marcar_antiga(self):
        """Deixa a data de 'última conferida' velha, para ver se ela anda."""
        (self.copias / 'ultima-conferida').write_text('antes\n')

    def andou(self):
        m = self.copias / 'ultima-conferida'
        return m.exists() and m.read_text().strip() == HOJE

    def velho(self, p, dias=45):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('x')
        os.utime(p, (time.time() - dias * 86400,) * 2)


def nomes(p):
    return sorted(str(x.relative_to(p)) for x in p.rglob('*') if x.is_file())


def abre(cifrado, destino):
    gpg('--yes', '--output', str(destino), '--decrypt', str(cifrado))


def teste_wal():
    """Banco antigo, sem WAL, com gente dentro; a primeira troca com o banco ocupado não dá erro."""
    banco = T / 'wal.db'
    main.BANCO = str(banco)
    sql(banco, 'CREATE TABLE inscritos (email TEXT PRIMARY KEY, codigo TEXT NOT NULL, criado_em TEXT, cancelado_em TEXT)')
    ocupado = sqlite3.connect(banco, check_same_thread=False)
    ocupado.execute('BEGIN')
    ocupado.execute('SELECT count(*) FROM inscritos').fetchone()
    threading.Timer(1, ocupado.close).start()
    with closing(main.abrir()):
        pass
    time.sleep(1.2)
    with closing(main.abrir()) as con:
        assert con.execute('PRAGMA journal_mode').fetchone() == ('wal',)


def teste_copia_e_volta():
    """Cópia com o serviço gravando, poda dos nomes exatos, inscritos que ficam sem a liberação, e a volta a partir do destino."""
    m = Mundo('volta', bancos=False)
    main.BANCO, contas.BANCO = str(m.dados / 'inscritos.db'), str(m.dados / 'contas.db')
    with closing(main.abrir()) as con, con:
        for i in range(500):
            con.execute('INSERT INTO inscritos (email, codigo) VALUES (?, ?)', (f'i{i}@exemplo.com', 'c'))
    with closing(contas.abrir()) as con, con:  # 1.000 contas com salvo de 6 KB
        hash_senha = contas.HASHER.hash(SENHA)
        for i in range(1000):
            con.execute('INSERT INTO contas (id, email, apelido, senha, termos_versao, aceite_em, maior_de_13, criada_em, importado_em) VALUES (?,?,?,?,?,?,1,?,?)', (i + 1, f'j{i}@exemplo.com', f'jogador{i}', hash_senha, contas.TERMOS, 0, 0, 0))
            con.execute('INSERT INTO salvos (conta, revisao, gravado_em, dados, xp, nivel, brasas) VALUES (?,1,0,?,0,1,0)',
                        (i + 1, json.dumps({'versao': 1, 'x': 'a' * 6000, 'eu': i})))
            con.execute('INSERT INTO sessoes VALUES (?,?,0,?)', (contas.resumo(f'token-{i}'), i + 1, 2**40))
    servico, c, _ = subir(m.dados)
    parar.clear()
    gravadas, ruins = [0], []

    def gravar_sem_parar(n):
        i = 0
        while not parar.is_set():
            conta, vez = n + 4 * (i % 200), i // 200 + 1  # contas em rodízio: cada uma tem o seu limite de pedidos por minuto
            i += 1
            r = c.post('/api/partida', json={'id': f'{n:02x}{i:030x}', 'visita': f'{n:032x}', 'modo': 'luta-1'})
            r2 = c.post('/api/jogo/atos', json={'ops': [{'n': vez, 'id': f'{i:012d}', 'ato': 'mover', 'dados': {'mapa': None}}]}, headers={'cookie': f'forja=token-{conta}'})
            ruins.extend((x.status_code, x.url.path) for x in (r, r2) if x.status_code >= 400)
            gravadas[0] += 2

    fios = [threading.Thread(target=gravar_sem_parar, args=(n,), daemon=True) for n in range(4)]
    try:
        for f in fios:
            f.start()
        if os.environ.get('FORJA_TESTE_FALHAR'):  # usado por teste_falha_nao_trava
            print('PID', servico.pid, flush=True)
            raise AssertionError('falha de propósito')

        some_local, some_longe = [f'contas_{antigo}.db.gz'], [f'contas_{antigo}.db.gz.gpg']
        fica_local = [f'inscritos_{antigo}.db.gz', f'contas_{antigo}.db', f'contas_{antigo}.db.gz.bak', 'contas_manual.db.gz',
                      f'meu_contas_{antigo}.db.gz', f'guardar/contas_{antigo}.db.gz']
        fica_longe = [f'inscritos_{antigo}.db.gz.gpg', f'inscritos_{antigo}.db.gz', f'contas_{antigo}.db.gz', f'contas_{antigo}.db.gz.gpg.bak',
                      'leia.txt', f'guardar/contas_{antigo}.db.gz.gpg', f'contas_{quase}.db.gz.gpg']
        for n in some_local + fica_local:
            m.velho(m.copias / n)
        m.velho(m.copias / f'contas_{quase}.db.gz', 29)
        for n in some_longe + fica_longe:
            m.velho(m.destino / n)

        # envio estragado, falta de chave e falta de destino: erro, sem andar a data e sem apagar nada
        falsos = m.raiz / 'falsos'
        falsos.mkdir()
        (falsos / 'rclone').write_text(f'#!/bin/sh\n"{shutil.which("rclone")}" "$@" || exit 1\n'
                                       f'[ "$1" = copyto ] && printf x >> "{T}/drive/${{4#drive:}}"\nexit 0\n')
        (falsos / 'rclone').chmod(0o700)
        antes_longe = set(nomes(m.destino))
        for defeito in (dict(PATH=f'{falsos}:{os.environ["PATH"]}'), dict(FORJA_CHAVE=str(T / 'nao-existe')), dict(FORJA_REMOTO='')):
            r = m.copiar(**defeito)
            assert r.returncode == 1 and 'FALHOU' in r.stdout, r.stdout + r.stderr
            assert not m.andou()
            assert set(some_local + fica_local) <= set(nomes(m.copias)) and antes_longe <= set(nomes(m.destino))

        for p in m.copias.glob(f'*_{HOJE}.db.gz'):  # refaz as de hoje, para copiar com o serviço gravando
            p.unlink()
        antes_partidas, antes_gravadas, t0 = sql(m.dados / 'inscritos.db', 'SELECT count(*) FROM partidas')[0][0], gravadas[0], time.time()
        r = m.copiar()
        levou, durante = time.time() - t0, gravadas[0] - antes_gravadas
        assert r.returncode == 0 and m.andou(), r.stdout + r.stderr
        assert durante > 0
    finally:
        parar.set()
        for f in fios:
            f.join(35)
    servico.terminate()
    servico.wait()
    assert not ruins, ruins[:10]
    assert not set(some_local) & set(nomes(m.copias)) and set(fica_local) | {f'contas_{quase}.db.gz'} <= set(nomes(m.copias))
    assert not set(some_longe) & set(nomes(m.destino))
    assert set(fica_longe) | {f'contas_{HOJE}.db.gz.gpg', f'inscritos_{HOJE}.db.gz.gpg'} <= set(nomes(m.destino))
    assert not list(m.copias.glob('.tmp.*'))
    print(f'   copiado e conferido em {levou:.1f} s, com {durante} gravações no meio')

    # a volta: baixa, decifra com a chave que a VPS não tem, restaura, confere e sobe o serviço em cima
    volta = m.raiz / 'restaurado'
    volta.mkdir()
    for banco, segredo in (('contas', b'jogador1'), ('inscritos', b'i1@exemplo')):
        baixada = volta / f'{banco}.gpg'
        subprocess.run(['rclone', 'copyto', f'drive:volta/{banco}_{HOJE}.db.gz.gpg', str(baixada)], check=True)
        assert segredo not in baixada.read_bytes()
        assert subprocess.run(['gpg', '--batch', '--decrypt', str(baixada)], env=m.amb, capture_output=True).returncode != 0  # só com a pública não abre
        abre(baixada, volta / f'{banco}.db.gz')
        subprocess.run(['gunzip', str(volta / f'{banco}.db.gz')], check=True)
        assert sql(volta / f'{banco}.db', 'PRAGMA integrity_check') == [('ok',)] and sql(volta / f'{banco}.db', 'PRAGMA foreign_key_check') == []
    for banco, tabela in (('contas.db', 'contas'), ('contas.db', 'salvos'), ('inscritos.db', 'inscritos')):
        q = f'SELECT count(*) FROM {tabela}'  # nosemgrep: nome de tabela da lista fixa acima
        assert sql(volta / banco, q) == sql(m.dados / banco, q), tabela
    assert sql(volta / 'contas.db', 'SELECT count(*) FROM sessoes') == [(0,)]
    assert antes_partidas <= sql(volta / 'inscritos.db', 'SELECT count(*) FROM partidas')[0][0] <= sql(m.dados / 'inscritos.db', 'SELECT count(*) FROM partidas')[0][0]
    servico, c, _ = subir(volta)
    assert c.post('/api/conta/entrar', json={'email': 'j7@exemplo.com', 'senha': SENHA}).status_code == 200
    assert c.get('/api/salvo').status_code == 200 and c.post('/api/partida', json={'id': 'f' * 32, 'visita': 'e' * 32, 'modo': 'luta-1'}).status_code == 204
    servico.terminate()
    servico.wait()
    assert sql(volta / 'inscritos.db', 'PRAGMA journal_mode') == [('wal',)] and sql(volta / 'contas.db', 'PRAGMA journal_mode') == [('wal',)]


def teste_1_banco_sumido():
    """Sem o banco, a data não anda; só antes da primeira conta é normal."""
    m = Mundo('nunca-teve-conta')
    (m.dados / 'contas.db').unlink()
    r = m.copiar()
    assert r.returncode == 0 and m.andou(), r.stdout + r.stderr

    m = Mundo('sumiu')
    assert m.copiar().returncode == 0
    (m.dados / 'contas.db').rename(m.raiz / 'contas.fora')
    m.marcar_antiga()
    r = m.copiar()  # no mesmo dia, com a cópia de hoje já feita
    assert r.returncode == 1 and not m.andou(), 'banco sumido passou: ' + r.stdout
    for p in m.copias.glob(f'*_{HOJE}.db.gz'):
        p.rename(m.copias / p.name.replace(HOJE, quase))
    r = m.copiar()  # no dia seguinte, só com cópias antigas
    assert r.returncode == 1 and not m.andou(), r.stdout
    r = m.copiar(FORJA_DADOS=str(m.raiz))  # FORJA_DADOS apontando para a pasta errada
    assert r.returncode == 1 and not m.andou(), r.stdout

    m = Mundo('pasta-errada', bancos=False)
    r = m.copiar(FORJA_DADOS=str(m.raiz / 'nao-existe'))
    assert r.returncode == 1 and not m.andou(), 'pasta de dados inexistente passou: ' + r.stdout

    m = Mundo('nunca-copiou')  # o serviço criou o banco, mas a cópia nunca saiu boa
    (m.dados / 'contas.db').write_text('estragado' * 100)
    assert m.copiar().returncode == 1
    (m.dados / 'contas.db').rename(m.raiz / 'contas.fora')
    r = m.copiar()
    assert r.returncode == 1 and not m.andou(), r.stdout


def teste_4_destino_tem_de_ser_remoto():
    m = Mundo('destino')
    for ruim in ('Forja-copias', f'{m.raiz}/pasta', 'naoexiste:pasta', f':local:{m.raiz}/outra', 'driv:destino'):
        r = m.copiar(FORJA_REMOTO=ruim)
        assert r.returncode == 1 and not m.andou(), f'{ruim!r} passou: {r.stdout}'
    assert sorted(p.name for p in m.raiz.iterdir()) == ['copias', 'dados'], 'gravou numa pasta local'
    r = m.copiar()
    assert r.returncode == 0 and m.andou(), r.stdout + r.stderr


def teste_5_confere_sempre_o_destino():
    m = Mundo('confere')
    assert m.copiar().returncode == 0
    cifrada = m.destino / f'contas_{HOJE}.db.gz.gpg'

    def confere(estrago):
        estrago()
        r = m.copiar()
        assert r.returncode == 0 and cifrada.exists(), r.stdout + r.stderr
        abre(cifrada, m.raiz / 'aberta.gz')
        assert (m.raiz / 'aberta.gz').read_bytes() == (m.copias / f'contas_{HOJE}.db.gz').read_bytes(), 'o destino não é a cópia de hoje: ' + r.stdout

    antes = cifrada.stat().st_mtime_ns
    confere(lambda: None)
    assert cifrada.stat().st_mtime_ns == antes, 'reenviou sem precisar'
    confere(cifrada.unlink)  # apaga o arquivo que o próprio teste criou
    confere(lambda: cifrada.write_bytes(b'outra coisa'))

    def refaz_a_copia():
        sql(m.dados / 'contas.db', 'INSERT INTO contas VALUES (1)')
        (m.copias / f'contas_{HOJE}.db.gz').unlink()

    confere(refaz_a_copia)


def teste_6_um_banco_nao_segura_o_outro():
    for ruim, bom in (('inscritos', 'contas'), ('contas', 'inscritos')):
        m = Mundo(f'sozinho-{bom}')
        (m.dados / f'{ruim}.db').write_text('estragado' * 100)
        m.velho(m.copias / f'contas_{antigo}.db.gz')
        m.velho(m.destino / f'contas_{antigo}.db.gz.gpg')
        m.velho(m.destino / f'inscritos_{antigo}.db.gz.gpg')
        r = m.copiar()
        assert r.returncode == 1 and not m.andou(), r.stdout
        assert f'{bom}_{HOJE}.db.gz.gpg' in nomes(m.destino), f'{ruim} segurou {bom}: {r.stdout}'
        # a poda das contas depende só da cópia das contas
        assert (f'contas_{antigo}.db.gz.gpg' in nomes(m.destino)) == (ruim == 'contas'), r.stdout
        assert (f'contas_{antigo}.db.gz' in nomes(m.copias)) == (ruim == 'contas')
        assert f'inscritos_{antigo}.db.gz.gpg' in nomes(m.destino)


def teste_9_poda_dos_inscritos():
    """Só com a liberação do dono, só os nomes exatos com mais de 30 dias, e só com a cópia de hoje dos inscritos boa."""
    m = Mundo('poda-inscritos')
    sql(m.dados / 'inscritos.db', "INSERT INTO inscritos VALUES ('a@exemplo.com')")
    saem = [m.copias / f'inscritos_{antigo}.db.gz', m.destino / f'inscritos_{antigo}.db.gz.gpg']
    ficam = [m.copias / 'inscritos_manual.db.gz', m.copias / f'inscritos_{antigo}.db', m.copias / f'guardar/inscritos_{antigo}.db.gz',
             m.destino / f'inscritos_{antigo}.db.gz', m.destino / f'inscritos_{quase}.db.gz.gpg']
    for p in saem + ficam:
        m.velho(p)
    m.velho(m.copias / f'inscritos_{quase}.db.gz', 29)
    ficam.append(m.copias / f'inscritos_{quase}.db.gz')
    assert m.copiar().returncode == 0 and all(p.exists() for p in saem + ficam)  # sem a liberação, nada sai

    (m.copias / 'poda-inscritos-liberada').touch()
    guardada = (m.copias / 'linhas-inscritos').read_text()
    (m.copias / 'linhas-inscritos').write_text('50\n')  # contagem suspeita segura a poda
    assert m.copiar().returncode == 1 and all(p.exists() for p in saem + ficam)
    (m.copias / 'linhas-inscritos').write_text(guardada)
    r = m.copiar(FORJA_REMOTO='')  # sem envio conferido, também
    assert r.returncode == 1 and all(p.exists() for p in saem + ficam)
    r = m.copiar()
    assert r.returncode == 0 and not any(p.exists() for p in saem) and all(p.exists() for p in ficam), r.stdout + r.stderr


def teste_8_contagem_suspeita():
    """Banco recriado vazio ou com menos da metade: copia e envia, mas é falha, a data não anda e nada é podado até o dono aceitar."""
    m = Mundo('contagem', bancos=False)
    banco, hoje = m.dados / 'contas.db', m.copias / f'contas_{HOJE}.db.gz'
    no_destino = m.destino / f'contas_{HOJE}.db.gz.gpg'
    contado = lambda q='contas': int((m.copias / f'linhas-{q}').read_text())
    velhas = [m.copias / f'contas_{antigo}.db.gz', m.destino / f'contas_{antigo}.db.gz.gpg']

    def linhas(n, q='contas'):
        caminho = m.dados / f'{q}.db'
        sql(caminho, f'DELETE FROM {q}')  # nosemgrep: nome de tabela fixo no teste
        sql(caminho, f'WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) INSERT INTO {q} (email) SELECT i FROM n LIMIT ?', n)  # nosemgrep

    def amanha():
        """As cópias de hoje viram as de outro dia, como se a data tivesse virado."""
        for p in [*m.copias.glob(f'*_{HOJE}.db.gz'), *m.destino.glob(f'*_{HOJE}.db.gz.gpg')]:
            p.replace(p.parent / p.name.replace(HOJE, quase))
        for p in m.copias.glob('enviada-*'):
            p.unlink()
        m.marcar_antiga()

    def abrir_contas():
        contas.BANCO = str(banco)
        with closing(contas.abrir()):
            pass

    def por_contas(n):
        sql(banco, 'DELETE FROM contas')
        for i in range(n):
            sql(banco, 'INSERT INTO contas (id, email, apelido, senha, termos_versao, aceite_em, maior_de_13, criada_em, importado_em) VALUES (NULL,?,?,?,?,0,1,0,0)', f'{i}@exemplo.com', f'c{i}', 'x', '1')

    def suspeita(antes):
        r = m.copiar()
        assert r.returncode == 1 and 'SUSPEITA' in r.stdout and not m.andou(), r.stdout + r.stderr
        assert contado() == antes and all(p.exists() for p in velhas), r.stdout
        assert hoje.exists() and no_destino.exists(), r.stdout

    def boa(agora):
        r = m.copiar()
        assert r.returncode == 0 and m.andou() and contado() == agora, r.stdout + r.stderr

    sql(m.dados / 'inscritos.db', 'CREATE TABLE inscritos (email TEXT)')
    linhas(30, 'inscritos')
    abrir_contas()
    por_contas(30)
    boa(30)
    for p in velhas:
        m.velho(p)
    bom_de_hoje = no_destino.read_bytes()

    banco.rename(m.raiz / 'contas.fora')  # some e o serviço recria vazio, no mesmo dia
    abrir_contas()
    hoje.rename(m.raiz / 'copia-boa.gz')
    r = m.copiar()
    assert r.returncode == 1 and no_destino.read_bytes() == bom_de_hoje, 'a ruim gravou por cima da boa: ' + r.stdout
    assert all(p.exists() for p in velhas)

    amanha()
    suspeita(30)
    suspeita(30)  # repetir no mesmo dia não muda nada
    assert (m.copias / f'contas_{quase}.db.gz').exists()

    por_contas(14)  # menos da metade
    amanha()
    suspeita(30)
    por_contas(28)  # o banco voltou no mesmo dia: a boa toma o lugar da suspeita, e aí sim a poda roda
    boa(28)
    abre(no_destino, m.raiz / 'aberta.gz')
    assert (m.raiz / 'aberta.gz').read_bytes() == hoje.read_bytes()
    assert not any(p.exists() for p in velhas)

    for p in velhas:
        m.velho(p)
    por_contas(14)  # exatamente a metade ainda é queda aceita
    amanha()
    boa(14)
    for p in velhas:
        m.velho(p)
    por_contas(3)  # com menos de 20 antes, só zerar é suspeito
    amanha()
    boa(3)
    for p in velhas:
        m.velho(p)
    por_contas(0)
    amanha()
    suspeita(3)

    m.velho(m.destino / f'inscritos_{antigo}.db.gz.gpg')
    (m.copias / 'linhas-contas').write_text('0\n')  # o dono aceita a queda
    boa(0)
    assert not any(p.exists() for p in velhas), 'a poda não voltou'
    assert (m.destino / f'inscritos_{antigo}.db.gz.gpg').exists()

    linhas(0, 'inscritos')  # vale para os inscritos também
    amanha()
    r = m.copiar()
    assert r.returncode == 1 and 'inscritos: SUSPEITA' in r.stdout and contado('inscritos') == 30 and not m.andou(), r.stdout


def teste_7_falha_nao_trava():
    """Este mesmo arquivo, mandado falhar no meio das gravações, tem de sair sozinho e não deixar serviço aberto."""
    r = subprocess.run([sys.executable, str(Path(__file__).resolve())], env={**os.environ, 'FORJA_TESTE_FALHAR': '1'}, capture_output=True, text=True, timeout=45)
    assert r.returncode == 1 and 'falha de propósito' in r.stdout + r.stderr, r.stdout + r.stderr
    pid = int(next(x for x in r.stdout.splitlines() if x.startswith('PID ')).split()[1])
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return
    raise AssertionError(f'o serviço {pid} ficou aberto')


# avisos: SMTP falso (TLS com certificado de teste) e systemctl, journalctl e df trocados
caixa = []


class Correio(socketserver.StreamRequestHandler):
    def setup(self):
        self.request = self.server.tls.wrap_socket(self.request, server_side=True)
        super().setup()

    def handle(self):
        def diz(t):
            self.wfile.write((t + '\r\n').encode())
        diz('220 teste')
        while linha := self.rfile.readline().decode():
            cmd = linha.split()[0].upper() if linha.split() else ''
            if cmd == 'EHLO':
                diz('250-teste\r\n250 AUTH PLAIN')
            elif cmd == 'AUTH':
                assert base64.b64decode(linha.split()[2]) == b'\0u\0p'
                diz('235 ok')
            elif cmd == 'DATA':
                diz('354 manda')
                corpo = b''
                while (parte := self.rfile.readline()) != b'.\r\n':
                    corpo += parte
                caixa.append(email.message_from_bytes(corpo, policy=email.policy.default))
                diz('250 ok')
            elif cmd == 'QUIT':
                diz('221 tchau')
                return
            else:
                diz('250 ok')


SAUDAVEL = 'NRestarts=0\nMemoryCurrent=104857600\nMemoryMax=367001600\n'
DISCO, MEMORIA, COPIA = 'disco quase cheio', 'memória perto do limite', 'cópia do banco atrasada ou não conferida'
FORA, ERRO = 'serviço fora do ar', 'erros repetidos'


class Vigia:
    def __init__(self, nome):
        self.raiz = T / nome
        for p in ('dados', 'copias', 'estado', 'reserva', 'falsos'):
            (self.raiz / p).mkdir(parents=True, mode=0o700)
        cert, chave_tls = T / 'cert.pem', T / 'key.pem'
        if not cert.exists():
            subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1', '-subj', '/CN=127.0.0.1',
                            '-addext', 'subjectAltName=IP:127.0.0.1', '-keyout', str(chave_tls), '-out', str(cert)], check=True, capture_output=True)
        self.smtp = socketserver.ThreadingTCPServer(('127.0.0.1', 0), Correio)
        self.smtp.daemon_threads = True
        self.smtp.tls = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        self.smtp.tls.load_cert_chain(cert, chave_tls)
        threading.Thread(target=self.smtp.serve_forever, daemon=True).start()
        self.diario, self.unidade, self.cheio = (self.raiz / n for n in ('journal.log', 'unidade', 'disco'))
        self.diario.write_text('')
        self.unidade.write_text(SAUDAVEL)
        self.cheio.write_text('40')
        for n, corpo in (('systemctl', f'cat "{self.unidade}"'), ('journalctl', f'cat "{self.diario}"'),
                         ('df', f'printf "Filesystem 1024-blocks Used Available Capacity Mounted on\\n/dev/x 100 40 60 %s%% /\\n" "$(cat "{self.cheio}")"')):
            (self.raiz / 'falsos' / n).write_text(f'#!/bin/sh\n{corpo}\n')
            (self.raiz / 'falsos' / n).chmod(0o700)
        self.marca = self.raiz / 'copias' / 'ultima-conferida'
        self.marca.write_text(HOJE)
        self.estado = self.raiz / 'estado' / 'estado.json'
        self.log = (self.raiz / 'servico.log').open('w')
        _, self.cliente, self.porta = subir(self.raiz / 'dados', self.log)
        self.cliente.get('/api/salvo', headers={'cookie': 'forja=x'})  # cria o banco das contas
        self.amb = {**os.environ, 'PATH': f'{self.raiz}/falsos:{os.environ["PATH"]}', 'FORJA_DADOS': str(self.raiz / 'dados'),
                    'FORJA_COPIAS': str(self.raiz / 'copias'), 'FORJA_VIGIA': str(self.raiz / 'estado'), 'FORJA_VIGIA_RESERVA': str(self.raiz / 'reserva'),
                    'FORJA_PORTA': str(self.porta), 'SSL_CERT_FILE': str(T / 'cert.pem'), 'SMTP_HOST': '127.0.0.1', 'SMTP_PORT': str(self.smtp.server_address[1]),
                    'SMTP_USER': 'u', 'SMTP_PASS': 'p', 'SMTP_FROM': 'jogo@exemplo.com', 'FORJA_AVISO_PARA': 'dono@exemplo.com'}

    def rodar(self, **k):
        """Uma conferência do vigia. Devolve (código, assuntos dos e-mails que chegaram)."""
        n = len(caixa)
        r = subprocess.run([sys.executable, str(AQUI / 'vigiar.py')], env={**self.amb, **k}, capture_output=True, text=True, timeout=60)
        assert all(m['To'] == 'dono@exemplo.com' for m in caixa[n:])
        self.saida = r.stdout + r.stderr
        return r.returncode, [m['Subject'].removeprefix('Forja: ') for m in caixa[n:]]

    def vigiar(self, esperado, codigo=0, **k):
        veio = self.rodar(**k)
        assert veio == (codigo, esperado), (veio, self.saida)

    def envelhecer(self, assunto, segundos):
        e = json.loads(self.estado.read_text())
        e['enviados'][assunto] = time.time() - segundos
        self.estado.write_text(json.dumps(e))

    def ciclo(self, assunto, titulo, causar, curar):
        """Dispara uma vez, não repete antes das 6 horas, repete depois e para quando a causa some."""
        causar()
        self.vigiar([titulo])
        self.vigiar([])
        self.envelhecer(assunto, 6 * 3600 - 120)
        self.vigiar([])
        self.envelhecer(assunto, 6 * 3600 + 1)
        self.vigiar([titulo])
        curar()
        self.envelhecer(assunto, 6 * 3600 + 1)
        self.vigiar([])


def teste_avisos():
    v = Vigia('avisos')
    v.vigiar([])
    v.ciclo('disco', DISCO, lambda: v.cheio.write_text('86'), lambda: v.cheio.write_text('85'))
    v.ciclo('memoria', MEMORIA, lambda: v.unidade.write_text(SAUDAVEL.replace('104857600', '314572800')), lambda: v.unidade.write_text(SAUDAVEL))
    v.ciclo('copia', COPIA, lambda: os.utime(v.marca, (time.time() - 27 * 3600,) * 2), lambda: os.utime(v.marca))
    # erro 500 de verdade: o banco das contas vira uma pasta, e o serviço estoura
    banco = v.raiz / 'dados' / 'contas.db'
    banco.rename(v.raiz / 'contas.guardado')
    banco.mkdir()
    assert [httpx.get(f'http://127.0.0.1:{v.porta}/api/salvo', headers={'cookie': 'forja=x'}).status_code for _ in range(3)] == [500] * 3
    for _ in range(50):  # o log sai um instante depois da resposta
        log = (v.raiz / 'servico.log').read_text()
        if log.count('Exception in ASGI application') >= 3:
            break
        time.sleep(0.1)
    v.ciclo('erro', ERRO, lambda: v.diario.write_text(log), lambda: v.diario.write_text(''))
    # serviço fora: porta sem ninguém
    bom = v.amb['FORJA_PORTA']
    v.ciclo('fora', FORA, lambda: v.amb.update(FORJA_PORTA=str(porta_livre())), lambda: v.amb.update(FORJA_PORTA=bom))
    # caiu e voltou sozinho entre duas conferências; se o e-mail não sair, avisa na próxima
    v.envelhecer('fora', 7 * 3600)
    v.unidade.write_text(SAUDAVEL.replace('NRestarts=0', 'NRestarts=1'))
    v.vigiar([], codigo=1, SMTP_PORT=str(porta_livre()))
    v.vigiar([FORA])
    # e-mail que não saiu não conta como enviado
    v.envelhecer('disco', 7 * 3600)
    v.cheio.write_text('90')
    v.vigiar([], codigo=1, SMTP_PORT=str(porta_livre()))
    v.vigiar([DISCO])
    assert not any(x in str(m) for m in caixa for x in ('jogador', 'exemplo.com/', 'j7@', 'Traceback'))


def teste_2_estado_que_nao_grava():
    v = Vigia('nao-grava')
    v.cheio.write_text('90')
    v.marca.unlink()
    estado, reserva = v.raiz / 'estado', v.raiz / 'reserva'
    try:
        estado.chmod(0o500)  # disco cheio ou só leitura: o segundo lugar, em memória, segura as 6 horas
        chegaram = [x for _ in range(3) for x in v.rodar()[1]]
        assert sorted(chegaram) == sorted([DISCO, COPIA]), f'{len(chegaram)} e-mails em 3 execuções: {chegaram}'
        estado.chmod(0o700)
        v.vigiar([])  # o disco voltou: o que está na memória continua valendo
        (reserva / 'estado.json').unlink()
        v.estado.unlink()
        estado.chmod(0o500)
        reserva.chmod(0o500)
        chegaram = [x for _ in range(3) for x in v.rodar()[1]]
        assert len(chegaram) <= 1, f'sem onde gravar, saíram {len(chegaram)} e-mails: {chegaram}'
    finally:
        estado.chmod(0o700)
        reserva.chmod(0o700)
    unidade = (AQUI / 'forja-vigia.service').read_text()
    assert 'RuntimeDirectory=forja-vigia' in unidade and 'RuntimeDirectoryPreserve=yes' in unidade


def teste_3_estado_ilegivel():
    v = Vigia('ilegivel')
    v.cheio.write_text('90')
    futuro = json.dumps({'enviados': {'disco': time.time() + 10**8}})
    for lixo in ('[]', '{"enviados": []}', '{"enviados": {"disco": "x"}}', 'lixo{', b'\xff\xfe', futuro):
        v.estado.write_bytes(lixo if isinstance(lixo, bytes) else lixo.encode())
        codigo, veio = v.rodar()
        assert (codigo, veio) == (0, [DISCO]), (lixo, codigo, veio, v.saida[-600:])
    v.estado.unlink()
    v.estado.mkdir()  # nem dá para abrir
    assert v.rodar()[1] == [DISCO], v.saida[-600:]


def tudo():
    gpg('--passphrase', '', '--quick-gen-key', 'teste@exemplo.invalid', 'future-default', 'default', 'never')
    gpg('--armor', '--output', str(publica), '--export', 'teste@exemplo.invalid')
    if os.environ.get('FORJA_TESTE_FALHAR'):
        teste_copia_e_volta()
    falhas = []
    for nome, f in [(n, f) for n, f in globals().items() if n.startswith('teste_')]:
        try:
            f()
            print(f'{nome}: ok', flush=True)
        except Exception as e:
            falhas.append(nome)
            onde = [x for x in traceback.extract_tb(e.__traceback__) if x.filename == __file__][-1]
            print(f'{nome}: FALHOU na linha {onde.lineno}: {type(e).__name__}: {str(e).strip()[:220]}', flush=True)
        finally:
            limpar()
    return 1 if falhas else 0


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(1))  # quem encerrar o teste por fora também passa pelo finally
    try:
        codigo = tudo()
    finally:
        limpar()
        for casa in (gnupg, so_publica):
            subprocess.run(['gpgconf', '--homedir', str(casa), '--kill', 'all'], check=False)
    sys.exit(codigo)
