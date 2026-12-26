"""O serviço de verdade para os testes de jornada da conta, com banco temporário. Só o correio é falso: o link vai para um arquivo.

Uso (quem chama é o jornada_conta.py): python servico_conta.py <pasta temporária> <origem do site> <porta>"""
import json
import os
import re
import smtplib
import sys
from pathlib import Path

pasta, site, porta = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
os.environ.update(FORJA_BANCO=str(pasta / 'inscritos.db'), FORJA_CONTAS=str(pasta / 'contas.db'), FORJA_SITE=site, FORJA_COOKIE_INSEGURO='1',
                  SMTP_HOST='h', SMTP_USER='u', SMTP_PASS='p', SMTP_FROM='jogo@exemplo.com')
os.environ.pop('FORJA_JOGO', None)
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'servidor'))


class Correio:  # no lugar do servidor de e-mail: nada sai do computador
    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return None

    def login(self, *a):
        pass

    def send_message(self, m, from_addr, to_addrs):
        link = re.search(r'https?://\S+', m.get_body(('plain',)).get_content())[0]
        with open(pasta / 'correio.jsonl', 'a') as f:
            f.write(json.dumps({'para': to_addrs[0], 'link': link}) + '\n')


smtplib.SMTP_SSL = Correio
import uvicorn  # noqa: E402

import main  # noqa: E402

uvicorn.run(main.app, host='127.0.0.1', port=porta, log_level='warning', access_log=False)
