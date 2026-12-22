"""Inscrição por e-mail nas novidades do jogo. Guarda só o e-mail, a data e um código para cancelar depois; nada de IP."""
import os
import re
import secrets
import sqlite3
from contextlib import closing

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

BANCO = os.environ.get('FORJA_BANCO', '/var/lib/forja/inscritos.db')
EMAIL = re.compile(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


def abrir():
    con = sqlite3.connect(BANCO, timeout=5)
    con.execute("CREATE TABLE IF NOT EXISTS inscritos (email TEXT PRIMARY KEY, codigo TEXT NOT NULL, criado_em TEXT NOT NULL DEFAULT (datetime('now')), cancelado_em TEXT)")
    return con


class Pedido(BaseModel):
    email: str = Field(max_length=254)
    site: str = Field(default='', max_length=200)  # campo escondido: só robô preenche


@app.post('/api/inscrever')
def inscrever(p: Pedido):
    email = p.email.strip().lower()
    if not EMAIL.fullmatch(email):
        raise HTTPException(422, 'E-mail inválido')
    if not p.site:
        with closing(abrir()) as con, con:
            # quem cancelou não volta por aqui: qualquer um pode digitar o e-mail de outra pessoa. Antes do primeiro envio, falta confirmar por e-mail
            con.execute('INSERT INTO inscritos (email, codigo) VALUES (?, ?) ON CONFLICT (email) DO NOTHING', (email, secrets.token_urlsafe(24)))
    return {'ok': True}  # a mesma resposta para quem já estava na lista: não revela quem é inscrito
