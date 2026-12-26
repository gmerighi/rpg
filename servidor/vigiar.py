"""Avisos por e-mail para o dono do serviço. Roda a cada 5 minutos (forja-vigia.timer), como root, só com a biblioteca padrão.

No máximo um e-mail por assunto a cada 6 horas: o horário é gravado antes de enviar, em disco ou, se não der, em /run (memória).
Sem conseguir gravar em nenhum dos dois, não envia, porque repetiria a cada 5 minutos. O aviso leva só números e texto fixo: nada do log e nada de jogador.
Do .env: FORJA_AVISO_PARA (quem recebe), SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, SMTP_FROM.
"""
import http.client
import json
import os
import smtplib
import ssl
import subprocess
import sys
import time
from email.message import EmailMessage

DADOS = os.environ.get('FORJA_DADOS', '/var/lib/forja')
COPIAS = os.environ.get('FORJA_COPIAS', '/root/backups-forja')
ESTADOS = [os.path.join(os.environ.get(v, padrao), 'estado.json')
           for v, padrao in (('FORJA_VIGIA', '/var/lib/forja-vigia'), ('FORJA_VIGIA_RESERVA', '/run/forja-vigia'))]
PORTA = int(os.environ.get('FORJA_PORTA', '8131'))
UNIDADE = 'forja'
ESPERA = 6 * 3600  # entre dois e-mails do mesmo assunto
DISCO = 85  # % ocupado
MEMORIA = 85  # % do MemoryMax
ERROS = 3  # respostas 500 nos últimos 10 minutos
COPIA = 26 * 3600  # a cópia é diária; duas horas de folga
ASSUNTOS = {'fora': 'serviço fora do ar', 'disco': 'disco quase cheio', 'erro': 'erros repetidos',
            'copia': 'cópia do banco atrasada ou não conferida', 'memoria': 'memória perto do limite'}


def saida(*comando):
    return subprocess.run(comando, capture_output=True, text=True, timeout=30, check=True).stdout


def unidade():
    linhas = saida('systemctl', 'show', UNIDADE, '-p', 'NRestarts', '-p', 'MemoryCurrent', '-p', 'MemoryMax').splitlines()
    return {k: int(v) for k, _, v in (x.partition('=') for x in linhas) if v.isdigit()}  # "infinity" e "[not set]" ficam de fora


def responde():
    for vez in range(3):
        con = http.client.HTTPConnection('127.0.0.1', PORTA, timeout=10)
        try:
            con.request('GET', '/api/conta')  # sem cookie não grava nada; 401 ou 404 quer dizer que está de pé
            if con.getresponse().status < 500:
                return True
        except (OSError, http.client.HTTPException):
            pass
        finally:
            con.close()
        if vez < 2:
            time.sleep(2)
    return False


def fora(estado):
    if not responde():
        return 'O serviço não respondeu em 3 tentativas.'
    agora = unidade().get('NRestarts', 0)
    antes, estado['reinicios'] = estado.get('reinicios', agora), agora
    if agora > antes:
        return f'O serviço caiu e voltou sozinho {agora - antes} vez(es) desde a última conferência.'


def disco(estado):
    for pasta in (DADOS, COPIAS):
        usado = int(saida('df', '-P', pasta).splitlines()[-1].split()[-2].rstrip('%'))
        if usado > DISCO:
            return f'Disco com {usado}% ocupado (aviso acima de {DISCO}%).'


def erro(estado):
    # com --no-access-log, cada resposta 500 deixa esta linha do uvicorn no journal
    n = saida('journalctl', '-u', UNIDADE, '--since', '-10 min', '-o', 'cat', '--no-pager').count('Exception in ASGI application')
    if n >= ERROS:
        return f'{n} erros 500 nos últimos 10 minutos.'


def copia(estado):
    try:
        idade = time.time() - os.stat(os.path.join(COPIAS, 'ultima-conferida')).st_mtime
    except FileNotFoundError:
        return 'Nenhuma cópia conferida até agora.'
    if idade > COPIA:
        return f'A última cópia conferida tem {int(idade // 3600)} horas.'


def memoria(estado):
    u = unidade()
    if u.get('MemoryMax') and u.get('MemoryCurrent', 0) * 100 > u['MemoryMax'] * MEMORIA:
        return f'O serviço usa {u["MemoryCurrent"] >> 20} MB de um limite de {u["MemoryMax"] >> 20} MB.'


def mandar(assunto, texto):
    m = EmailMessage()
    m['Subject'] = f'Forja: {ASSUNTOS[assunto]}'
    m['From'] = os.environ['SMTP_FROM']
    m['To'] = os.environ['FORJA_AVISO_PARA']
    m['Auto-Submitted'] = 'auto-generated'
    m.set_content(texto + '\n')
    with smtplib.SMTP_SSL(os.environ['SMTP_HOST'], int(os.environ.get('SMTP_PORT', '465')), timeout=20, context=ssl.create_default_context()) as s:
        s.login(os.environ['SMTP_USER'], os.environ['SMTP_PASS'])
        s.send_message(m, from_addr=os.environ['SMTP_USER'])


def ler():
    """Junta os dois lugares. O que não der para ler ou não fizer sentido vale como vazio."""
    agora, enviados, reinicios, quando = time.time(), {}, None, -1
    for caminho in ESTADOS:
        try:
            with open(caminho) as f:
                e = json.load(f)
            for assunto, t in e['enviados'].items():
                if type(t) in (int, float) and t <= agora + 60:  # horário no futuro calaria o assunto
                    enviados[assunto] = max(t, enviados.get(assunto, 0))
            if type(e.get('reinicios')) is int and e.get('em', 0) > quando:
                reinicios, quando = e['reinicios'], e.get('em', 0)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
            continue
    return {'enviados': enviados} if reinicios is None else {'enviados': enviados, 'reinicios': reinicios}


def gravar(estado):
    """No primeiro lugar que aceitar. Devolve se gravou."""
    estado['em'] = time.time()
    for caminho in ESTADOS:
        try:
            os.makedirs(os.path.dirname(caminho), mode=0o700, exist_ok=True)
            with open(caminho + '.novo', 'w') as f:
                json.dump(estado, f)
            os.replace(caminho + '.novo', caminho)
            return True
        except OSError:
            continue
    return False


def main():
    estado, falhou = ler(), 0
    enviados = estado['enviados']
    for assunto, conferir in (('fora', fora), ('disco', disco), ('erro', erro), ('copia', copia), ('memoria', memoria)):
        reinicios = estado.get('reinicios')
        try:
            texto = conferir(estado)
        except (OSError, subprocess.SubprocessError, ValueError, IndexError) as e:  # conferência que não roda também avisa
            texto = f'Não foi possível conferir: {type(e).__name__}.'
        antes = enviados.get(assunto, 0)
        if not texto or time.time() - antes < ESPERA:
            continue
        enviados[assunto] = time.time()
        if not gravar(estado):
            print(f'aviso "{assunto}" NÃO enviado: não há onde gravar que foi enviado')
            enviados[assunto], falhou = antes, 1
            continue
        try:
            mandar(assunto, texto)
        except (OSError, KeyError, smtplib.SMTPException) as e:
            print(f'aviso "{assunto}" NÃO enviado: {type(e).__name__}')
            enviados[assunto], falhou = antes, 1  # tenta de novo na próxima
            if assunto == 'fora' and reinicios is not None:
                estado['reinicios'] = reinicios
            continue
        print(f'aviso "{assunto}" enviado')
    if not gravar(estado):
        print('estado NÃO gravado')
        falhou = 1
    return falhou


if __name__ == '__main__':
    sys.exit(main())
