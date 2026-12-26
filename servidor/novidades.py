"""Envia uma edição das novidades para quem confirmou a inscrição e não cancelou. Roda à mão, no servidor; nada aqui envia sozinho.

    python novidades.py ver edicao.json                       mostra o texto e quantos receberiam; não envia
    python novidades.py teste edicao.json fulano@exemplo.com  envia só para esse endereço, com um link de cancelar que não vale
    python novidades.py enviar edicao.json --para 37          envia; o número tem de ser o mesmo que o `ver` mostrou

edicao.json: {"edicao": "1.0.0", "assunto": "", "titulo": "", "paragrafos": [""], "botao": "Jogar"}. O botão abre o jogo.
Interrompeu? Rode o `ver` e o `enviar` de novo: quem já recebeu essa edição não recebe outra vez. Quem deu erro fica de fora, porque o e-mail pode ter
chegado mesmo assim; para tentar esses de novo, some --falhas ao `ver` e ao `enviar`. Nenhum endereço aparece na tela.

Precisa de FORJA_BANCO, SMTP_HOST, SMTP_USER, SMTP_PASS e SMTP_FROM no ambiente, e do usuário do serviço (forja), dono do banco.
"""
import argparse
import fcntl
import json
import os
import re
import sys
import time
from contextlib import closing

import main
from mensagens import novidade

PAUSA = 3  # segundos entre dois e-mails: a conta de envio tem limite por hora
SEGUIDAS = 3  # falhas seguidas que param tudo: aí o problema é a conta, e não o endereço


def ler(arquivo):
    with open(arquivo, encoding='utf-8') as f:
        e = json.load(f)
    textos = [e.get(k) for k in ('edicao', 'assunto', 'titulo', 'botao')] + (e['paragrafos'] if isinstance(e.get('paragrafos'), list) else [None])
    if set(e) != {'edicao', 'assunto', 'titulo', 'paragrafos', 'botao'} or not e['paragrafos'] or not all(isinstance(t, str) and t.strip() for t in textos):
        sys.exit('Faltam campos no texto, ou há campo a mais.')
    if any(re.search(r'[<>&\r\n]', t) for t in textos):  # o texto vai direto para o corpo em HTML e para o cabeçalho
        sys.exit('O texto não pode ter <, >, & nem quebra de linha.')
    return e


def abrir():
    con = main.abrir()
    # guarda o código da inscrição, e não o endereço. `situacao`: enviando, foi ou falhou
    con.execute("CREATE TABLE IF NOT EXISTS novidades (edicao TEXT NOT NULL, codigo TEXT NOT NULL, situacao TEXT NOT NULL, em TEXT NOT NULL DEFAULT (datetime('now')), PRIMARY KEY (edicao, codigo))")
    con.execute('CREATE TEMP VIEW ativos AS SELECT email, codigo, confirmado_em FROM inscritos WHERE confirmado_em IS NOT NULL AND cancelado_em IS NULL')
    con.commit()
    return con


def fila(con, edicao, falhas):
    """Códigos de quem ainda vai receber. `enviando` é de uma vez que caiu no meio: conta como falha."""
    return [c for c, in con.execute("""SELECT codigo FROM ativos WHERE codigo NOT IN (SELECT codigo FROM novidades WHERE edicao = ? AND (situacao = 'foi' OR NOT ?))
        ORDER BY confirmado_em, codigo""", (edicao, falhas))]


def mandar(e, falhas=False, para=None, pausa=PAUSA):
    foram = erros = seguidas = 0
    with open(main.BANCO + '.novidades', 'w') as vez, closing(abrir()) as con:
        try:
            fcntl.flock(vez, fcntl.LOCK_EX | fcntl.LOCK_NB)  # solta sozinho quando o programa acaba, mesmo se cair
        except OSError:
            sys.exit('Já há um envio em andamento. Nada foi enviado.')
        quem = fila(con, e['edicao'], falhas)
        if len(quem) != para:
            sys.exit(f'A lista tem {len(quem)}, e não {para}. Nada foi enviado.')
        for i, codigo in enumerate(quem):
            if i and pausa:
                time.sleep(pausa)  # antes de conferir: quem cancelar durante a pausa não recebe
            with con:  # marca antes de enviar: se cair no meio, a pessoa não recebe duas vezes
                con.execute('BEGIN IMMEDIATE')
                dono = con.execute('SELECT email FROM ativos WHERE codigo = ?', (codigo,)).fetchone()  # pode ter cancelado agora há pouco
                novo = dono and con.execute("""INSERT INTO novidades (edicao, codigo, situacao) VALUES (?, ?, 'enviando') ON CONFLICT (edicao, codigo)
                    DO UPDATE SET situacao = 'enviando', em = datetime('now') WHERE situacao != 'foi' AND ?""", (e['edicao'], codigo, falhas)).rowcount
            if not novo:
                continue
            foi = main.enviar(dono[0], novidade(main.SITE, codigo, e))
            with con:
                con.execute('UPDATE novidades SET situacao = ? WHERE edicao = ? AND codigo = ?', ('foi' if foi else 'falhou', e['edicao'], codigo))
            foram, erros, seguidas = foram + foi, erros + (not foi), 0 if foi else seguidas + 1
            if seguidas == SEGUIDAS:
                print(f'Parei: {SEGUIDAS} falhas seguidas.')
                break
    print(f'Enviados: {foram}. Com erro: {erros}.')
    return foram, erros


def comando(argumentos=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('acao', choices=('ver', 'teste', 'enviar'))
    p.add_argument('arquivo')
    p.add_argument('email', nargs='?')
    p.add_argument('--para', type=int)
    p.add_argument('--falhas', action='store_true')
    a = p.parse_args(argumentos)
    e = ler(a.arquivo)
    if a.acao != 'ver' and not all(os.environ.get(v) for v in ('SMTP_HOST', 'SMTP_USER', 'SMTP_PASS', 'SMTP_FROM')):
        sys.exit('Falta a conta de envio no ambiente. Nada foi enviado.')
    if a.acao == 'ver':
        with closing(abrir()) as con:
            n = len(fila(con, e['edicao'], a.falhas))
        print(f"Assunto: {e['assunto']}\n\n{novidade(main.SITE, 'exemplo', e).get_body(('plain',)).get_content()}\nReceberiam a edição {e['edicao']}: {n}")
    elif a.acao == 'teste':
        if not a.email or not main.EMAIL.fullmatch(a.email.strip().lower()):
            sys.exit('Falta o endereço do teste.')
        if not main.enviar(a.email.strip().lower(), novidade(main.SITE, 'teste', e)):
            sys.exit('Não saiu.')
        print('Teste enviado.')
    elif a.para is None:
        sys.exit('Falta --para, com o número que o `ver` mostrou.')
    elif mandar(e, a.falhas, a.para)[1]:
        sys.exit(1)


if __name__ == '__main__':
    comando()
