"""Uso: uv run --with-requirements servidor/requirements.txt --with httpx python servidor/testar.py"""
import os
import sqlite3
import tempfile

os.environ['FORJA_BANCO'] = os.path.join(tempfile.mkdtemp(), 't.db')
from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402

c = TestClient(app)
manda = lambda **k: c.post('/api/inscrever', json=k).status_code
assert manda(email=' Fulano@Exemplo.com ') == 200
assert manda(email='fulano@exemplo.com') == 200  # repetido: mesma resposta
assert manda(email='robo@exemplo.com', site='x') == 200  # robô: finge que aceitou
for ruim in ('', 'a', 'a@b', 'a b@c.com', "x'); DROP TABLE inscritos;--", 'a@c.com\nBcc: b@c.com', 'a' * 250 + '@c.com'):
    assert manda(email=ruim) == 422, ruim
assert c.post('/api/inscrever', data='email=a@b.com').status_code == 422  # formulário de outro site não entra
assert c.get('/docs').status_code == 404
assert [r[0] for r in sqlite3.connect(os.environ['FORJA_BANCO']).execute('SELECT email FROM inscritos')] == ['fulano@exemplo.com']
with sqlite3.connect(os.environ['FORJA_BANCO']) as con:
    con.execute("UPDATE inscritos SET cancelado_em = datetime('now')")
assert manda(email='fulano@exemplo.com') == 200  # mesma resposta, mas continua cancelado
assert sqlite3.connect(os.environ['FORJA_BANCO']).execute('SELECT count(*) FROM inscritos WHERE cancelado_em IS NULL').fetchone()[0] == 0
print('inscrição: ok')
