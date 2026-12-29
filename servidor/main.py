"""Inscrição por e-mail nas novidades do jogo: só entra na lista quem confirma pelo link recebido. Não guarda IP.

Lista para envio: confirmado_em preenchido e cancelado_em vazio. O link de cancelar de cada pessoa é {SITE}/novidades.html#cancelar=<codigo>.
"""
import hashlib
import logging
import os
import re
import secrets
import smtplib
import sqlite3
import ssl
from contextlib import closing

from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel, Field

from atos import montar_atos
from calor import montar_calor
from contas import montar_contas
from mensagens import boas_vindas, confirmacao, recado
from partidas import montar
from ranking import montar_ranking

BANCO = os.environ.get('FORJA_BANCO', '/var/lib/forja/inscritos.db')
SITE = os.environ.get('FORJA_SITE', 'https://forja.glamos.online')
# sem = nem ?: "=?utf-8?q?...?=" seria decodificado no cabeçalho e viraria outro destinatário
EMAIL = re.compile(r"(?=[^@]{1,64}@)[a-z0-9_%+'-]+(?:\.[a-z0-9_%+'-]+)*@(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
VALE = '-48 hours'  # validade do link
ESPERA = '-1 hour'  # intervalo entre dois pedidos para o mesmo endereço
POR_PESSOA = 3  # e-mails de confirmação por dia para o mesmo endereço
TETO = 200  # por dia no total, para ninguém usar o serviço para encher caixas alheias

RECADOS = 40  # mensagens do site por dia, dentro do mesmo teto
DONO = os.environ.get('AVISO_EMAIL') or 'gmerighi@glamos.com.br'  # o contato que já está nos termos

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
log = logging.getLogger('uvicorn.error')


def abrir():
    con = sqlite3.connect(BANCO, timeout=5)
    # WAL: quem lê não trava quem grava. Fica gravado no arquivo; a primeira troca pede o banco livre e, se não estiver, fica para o próximo pedido
    try:
        con.execute('PRAGMA journal_mode = WAL')
    except sqlite3.OperationalError:
        pass
    con.execute("CREATE TABLE IF NOT EXISTS inscritos (email TEXT PRIMARY KEY, codigo TEXT NOT NULL, criado_em TEXT NOT NULL DEFAULT (datetime('now')), cancelado_em TEXT)")
    tem = {c[1] for c in con.execute('PRAGMA table_info(inscritos)')}
    # banco criado antes da confirmação por e-mail
    if 'confirmado_em' not in tem:
        con.execute('ALTER TABLE inscritos ADD COLUMN confirmado_em TEXT')
    if 'pedido' not in tem:
        con.execute('ALTER TABLE inscritos ADD COLUMN pedido TEXT')
    if 'pedido_em' not in tem:
        con.execute('ALTER TABLE inscritos ADD COLUMN pedido_em TEXT')
    con.execute("CREATE TABLE IF NOT EXISTS envios (email TEXT NOT NULL, em TEXT NOT NULL DEFAULT (datetime('now')))")  # toda tentativa conta, mesmo a que falhou
    return con


def caixa_de(email):
    """A caixa que recebe de fato: nome+1@ e nome+2@ são a mesma, e o Gmail ignora os pontos. Só para contar; o envio usa o endereço digitado."""
    nome, dominio = email.split('@')
    nome = nome.split('+')[0] or nome
    if dominio in ('gmail.com', 'googlemail.com'):
        nome, dominio = nome.replace('.', ''), 'gmail.com'
    return f'{nome}@{dominio}'


def resumo(token):
    return hashlib.sha256(token.encode()).hexdigest()  # o banco guarda só o resumo: quem ler o arquivo não confirma por ninguém


def enviar(email, m):
    """Devolve se saiu. O endereço não vai para o log."""
    m['From'] = os.environ['SMTP_FROM']
    m['To'] = email
    try:
        with smtplib.SMTP_SSL(os.environ['SMTP_HOST'], int(os.environ.get('SMTP_PORT', '465')), timeout=20, context=ssl.create_default_context()) as s:
            s.login(os.environ['SMTP_USER'], os.environ['SMTP_PASS'])
            s.send_message(m, from_addr=os.environ['SMTP_USER'], to_addrs=[email])  # o destino é o endereço conferido, e não o que o cabeçalho disser
        return True
    except (OSError, smtplib.SMTPException) as e:
        log.error('e-mail não enviado: %s', type(e).__name__)
        return False


def pedir_confirmacao(email, token):
    if not enviar(email, confirmacao(SITE, token)):
        with closing(abrir()) as con, con:
            con.execute('UPDATE inscritos SET pedido = NULL, pedido_em = NULL WHERE pedido = ?', (resumo(token),))  # pode tentar de novo já


class Pedido(BaseModel):
    email: str = Field(max_length=254)
    site: str = Field(default='', max_length=200)  # campo escondido: só robô preenche


class Recado(BaseModel):
    mensagem: str = Field(max_length=1000)
    email: str = Field(default='', max_length=254)
    site: str = Field(default='', max_length=200)  # campo escondido: só robô preenche


class Chave(BaseModel):
    chave: str = Field(min_length=20, max_length=100)


@app.post('/api/inscrever')
def inscrever(p: Pedido, depois: BackgroundTasks):
    email = p.email.strip().lower()
    if not EMAIL.fullmatch(email):
        raise HTTPException(422, 'E-mail inválido')
    if p.site:
        return {'ok': True}
    if not all(os.environ.get(v) for v in ('SMTP_HOST', 'SMTP_USER', 'SMTP_PASS', 'SMTP_FROM')):
        raise HTTPException(503, 'Envio não configurado')
    token = secrets.token_urlsafe(32)
    with closing(abrir()) as con, con:
        con.execute('BEGIN IMMEDIATE')  # contar e registrar numa vez só: pedidos simultâneos não furam o limite
        total, dele = con.execute("SELECT count(*), coalesce(sum(email = ?), 0) FROM envios WHERE em > datetime('now', '-1 day')", (caixa_de(email),)).fetchone()
        if total >= TETO:
            raise HTTPException(503, 'Muitos pedidos hoje')
        con.execute('INSERT INTO inscritos (email, codigo) VALUES (?, ?) ON CONFLICT (email) DO NOTHING', (email, secrets.token_urlsafe(24)))
        # um pedido novo não muda a situação de ninguém: quem confirma ou volta é a própria pessoa, pelo link
        novo = dele < POR_PESSOA and con.execute("""UPDATE inscritos SET pedido = ?, pedido_em = datetime('now') WHERE email = ?
            AND (confirmado_em IS NULL OR cancelado_em IS NOT NULL) AND (pedido_em IS NULL OR pedido_em < datetime('now', ?))""", (resumo(token), email, ESPERA)).rowcount
        if novo:
            con.execute('INSERT INTO envios (email) VALUES (?)', (caixa_de(email),))
    if novo:
        depois.add_task(pedir_confirmacao, email, token)
    return {'ok': True}  # a mesma resposta em todos os casos: não revela quem é inscrito


@app.post('/api/confirmar')
def confirmar(c: Chave, depois: BackgroundTasks):
    with closing(abrir()) as con, con:
        quem = con.execute("SELECT email, codigo FROM inscritos WHERE pedido = ? AND pedido_em > datetime('now', ?)", (resumo(c.chave), VALE)).fetchone()
        # o UPDATE confere de novo: dois toques ao mesmo tempo não mandam dois e-mails
        if not quem or not con.execute("UPDATE inscritos SET confirmado_em = datetime('now'), cancelado_em = NULL, pedido = NULL WHERE pedido = ?", (resumo(c.chave),)).rowcount:
            raise HTTPException(410, 'Link vencido ou já usado')
    depois.add_task(enviar, quem[0], boas_vindas(SITE, quem[1]))
    return {'ok': True}


@app.post('/api/cancelar')
def cancelar(c: Chave):
    with closing(abrir()) as con, con:
        if not con.execute("UPDATE inscritos SET cancelado_em = coalesce(cancelado_em, datetime('now')), pedido = NULL WHERE codigo = ?", (c.chave,)).rowcount:
            raise HTTPException(410, 'Link inválido')
    return {'ok': True}


@app.post('/api/mensagem')
def mensagem(r: Recado):
    """Vai direto para o e-mail do dono do jogo. O texto e o endereço não são guardados; o banco conta só que houve um envio."""
    texto, email = r.mensagem.replace('\x00', '').strip(), r.email.strip().lower()
    if not texto or (email and not EMAIL.fullmatch(email)):
        raise HTTPException(422, 'Mensagem ou e-mail inválido')
    if r.site:
        return {'ok': True}
    if not all(os.environ.get(v) for v in ('SMTP_HOST', 'SMTP_USER', 'SMTP_PASS', 'SMTP_FROM')):
        raise HTTPException(503, 'Envio não configurado')
    with closing(abrir()) as con, con:
        con.execute('BEGIN IMMEDIATE')
        total, recados = con.execute("SELECT count(*), coalesce(sum(email = 'recado'), 0) FROM envios WHERE em > datetime('now', '-1 day')").fetchone()
        if total >= TETO or recados >= RECADOS:
            raise HTTPException(503, 'Muitas mensagens hoje')
        con.execute("INSERT INTO envios (email) VALUES ('recado')")
    if not enviar(DONO, recado(texto, email)):  # espera o envio: quem escreveu precisa saber se foi
        raise HTTPException(503, 'Mensagem não enviada')
    return {'ok': True}


montar(app, abrir, modos=(*(f'luta-{n}' for n in (1, 2, 3, 5, 6, 7, 9, 10, 11, 13, 14, 15, 17, 18, 19, 21, 22, 23, 25, 26, 27)), 'chefe', 'chefe-2', 'chefe-3', 'chefe-4', 'chefe-5', 'chefe-6', 'chefe-7', 'chefe-torre', 'defesa', 'mapa'), fora=('explorar',))
montar_calor(app, abrir)
montar_contas(app, enviar, caixa_de, EMAIL)
montar_atos(app)
montar_ranking(app)
