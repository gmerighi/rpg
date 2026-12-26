"""Uso: uv run --with-requirements servidor/requirements.txt --with httpx python servidor/testar_novidades.py"""
import contextlib
import io
import json
import os
import smtplib
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

D = Path(tempfile.mkdtemp())
os.environ.update(FORJA_BANCO=str(D / 't.db'), FORJA_CONTAS=str(D / 'c.db'), SMTP_HOST='h', SMTP_USER='u', SMTP_PASS='p', SMTP_FROM='jogo@exemplo.com')
import main  # noqa: E402
import novidades  # noqa: E402

correio, ruins, ao_enviar = [], set(), None


class Correio:  # no lugar do servidor de e-mail
    def __init__(self, *a, **k): pass
    __enter__ = lambda self: self
    __exit__ = lambda self, *a: None
    login = lambda self, *a: None

    def send_message(self, m, from_addr, to_addrs):
        if ao_enviar:
            ao_enviar(to_addrs[0])
        if to_addrs[0] in ruins:
            raise smtplib.SMTPServerDisconnected
        correio.append((to_addrs[0], m))


main.smtplib.SMTP_SSL = Correio
novidades.PAUSA = 0
novidades.mandar.__defaults__ = (False, None, 0)
E1 = {'edicao': '1.0.0', 'assunto': 'Assunto', 'titulo': 'Título', 'paragrafos': ['Um.', 'Dois.'], 'botao': 'Jogar'}


def sql(q, *a):
    with closing(sqlite3.connect(os.environ['FORJA_BANCO'])) as con, con:
        return con.execute(q, a).fetchall()


def roda(*argumentos, **troca):
    (D / 'e.json').write_text(json.dumps({**E1, **troca}), encoding='utf-8')
    saida, codigo = io.StringIO(), 0
    with contextlib.redirect_stdout(saida):
        try:
            novidades.comando([argumentos[0], str(D / 'e.json'), *argumentos[1:]])
        except SystemExit as x:
            codigo = x.code
    return codigo, saida.getvalue()


def foram():
    r = [quem for quem, _ in correio]
    correio.clear()
    return r


with closing(main.abrir()) as con, con:
    for nome, conf, canc in (('a', 1, 0), ('b', 1, 0), ('c', 1, 0), ('d', 1, 0), ('nunca', 0, 0), ('saiu', 1, 1)):
        con.execute('INSERT INTO inscritos (email, codigo, confirmado_em, cancelado_em) VALUES (?, ?, ?, ?)', (f'{nome}@x.com', f'cod-{nome}', '2026-01-01' if conf else None, '2026-01-02' if canc else None))

# ver não envia e conta só quem confirmou e não cancelou
codigo, texto = roda('ver')
assert codigo == 0 and texto.rstrip().endswith('edição 1.0.0: 4') and '@' not in texto and not correio
# número errado, sem número ou texto estragado: nada sai
assert 'Nada foi enviado' in roda('enviar', '--para', '6')[0] and 'Falta --para' in roda('enviar')[0]
for ruim in ({'titulo': ''}, {'paragrafos': []}, {'paragrafos': 'x'}, {'assunto': 'a\nBcc: v@x.com'}, {'paragrafos': ['<b>']}, {'extra': 'x'}):
    assert isinstance(roda('enviar', '--para', '4', **ruim)[0], str), ruim
assert not correio
# teste: um endereço só, sem mexer na lista
assert isinstance(roda('teste')[0], str) and isinstance(roda('teste', 'a@x.com\nBcc: b@x.com')[0], str) and roda('teste', 'eu@x.com')[0] == 0
assert foram() == ['eu@x.com'] and not sql('SELECT * FROM novidades')


# quem cancela no meio do envio não recebe; quem dá erro não derruba os outros
def cancela(quem):
    if quem == 'a@x.com':
        sql("UPDATE inscritos SET cancelado_em = datetime('now') WHERE email = 'b@x.com'")


ao_enviar, ruins = cancela, {'c@x.com'}
codigo, texto = roda('enviar', '--para', '4')
assert codigo == 1 and 'Enviados: 2. Com erro: 1.' in texto and '@' not in texto, texto
assert [(q, m['List-Unsubscribe'], m['Subject']) for q, m in correio] == [(f'{n}@x.com', f'<{main.SITE}/novidades.html#cancelar=cod-{n}>', 'Assunto') for n in 'ad']
assert foram() == ['a@x.com', 'd@x.com']
ao_enviar, ruins = None, set()
# de novo: ninguém recebe duas vezes; o que falhou só com --falhas
assert roda('ver')[1].rstrip().endswith(': 0') and roda('enviar', '--para', '0')[0] == 0 and not correio
assert roda('ver', '--falhas')[1].rstrip().endswith(': 1') and roda('enviar', '--para', '1', '--falhas')[0] == 0 and foram() == ['c@x.com']
assert roda('ver', '--falhas')[1].rstrip().endswith(': 0')
# caiu entre marcar e enviar: não repete sozinho
sql("UPDATE novidades SET situacao = 'enviando' WHERE codigo = 'cod-d'")
assert roda('ver')[1].rstrip().endswith(': 0') and roda('ver', '--falhas')[1].rstrip().endswith(': 1')
# outra edição vai para todos os ativos; três falhas seguidas param
sql('UPDATE inscritos SET cancelado_em = NULL')
ruins = {f'{n}@x.com' for n in ('a', 'b', 'c')}
codigo, texto = roda('enviar', '--para', '5', edicao='1.1.0')
assert codigo == 1 and 'Parei' in texto and not correio, texto
assert roda('ver', edicao='1.1.0')[1].rstrip().endswith(': 2') and roda('ver', '--falhas', edicao='1.1.0')[1].rstrip().endswith(': 5')
# quem cancela durante a pausa entre dois e-mails não recebe
ruins, dorme = set(), novidades.time.sleep
novidades.time.sleep = lambda s: sql("UPDATE inscritos SET cancelado_em = datetime('now') WHERE codigo = 'cod-b'")
novidades.mandar.__defaults__ = (False, None, 1)
assert roda('enviar', '--para', '5', edicao='1.2.0')[0] == 0 and foram() == ['a@x.com', 'c@x.com', 'd@x.com', 'saiu@x.com']
assert not sql("SELECT 1 FROM novidades WHERE edicao = '1.2.0' AND codigo = 'cod-b'")
novidades.time.sleep, novidades.mandar.__defaults__ = dorme, (False, None, 0)
# dois envios ao mesmo tempo, até com --falhas: o segundo não começa
juntos = []


def outro(quem):
    global ao_enviar
    ao_enviar = None
    juntos.append(roda('enviar', '--para', '4', '--falhas', edicao='1.3.0')[0])


ao_enviar = outro
assert roda('enviar', '--para', '4', edicao='1.3.0')[0] == 0 and 'em andamento' in juntos[0] and foram() == ['a@x.com', 'c@x.com', 'd@x.com', 'saiu@x.com']
# sem a conta de envio nada começa, e ninguém fica marcado
de = os.environ.pop('SMTP_FROM')
assert 'conta de envio' in roda('enviar', '--para', '4', edicao='1.4.0')[0] and 'conta de envio' in roda('teste', 'eu@x.com')[0] and roda('ver', edicao='1.4.0')[0] == 0
os.environ['SMTP_FROM'] = de
assert not correio and not sql("SELECT 1 FROM novidades WHERE edicao = '1.4.0'")
# nenhum endereço na tabela nova
assert '@' not in str(sql('SELECT * FROM novidades'))
print('novidades: ok')
