"""Mapa de calor no navegador: rola a página, clica e confere o que o site mandou. O endereço do site aponta para este computador.

Uso: uv run --with-requirements servidor/requirements.txt --with playwright python servidor/testar_calor.py
"""
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

from calor import TAMANHO, Envio

LANDING = Path(__file__).resolve().parent.parent / 'landing'
recebidos = []


class Site(SimpleHTTPRequestHandler):
    def do_POST(self):
        corpo = self.rfile.read(int(self.headers['Content-Length']))
        recebidos.append((self.path, corpo, {k.lower(): v for k, v in self.headers.items()}))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *a):
        pass


def sessao(p, host, fazer, **contexto):
    recebidos.clear()
    nav = p.chromium.launch(channel='chrome', args=[f'--host-resolver-rules=MAP forja.glamos.online 127.0.0.1, MAP fonts.googleapis.com 0.0.0.0'])
    try:
        pagina = nav.new_context(viewport={'width': 1280, 'height': 720}, **contexto).new_page()
        fazer(pagina, f'http://{host}:{porta}/')
    finally:
        nav.close()
    for caminho, corpo, _ in recebidos:
        assert caminho == '/api/calor' and len(corpo) <= TAMANHO
        Envio.model_validate_json(corpo)
    return [json.loads(c) for _, c, _ in recebidos]


def rolar_e_clicar(pg, url):
    pg.goto(url)
    pg.wait_for_timeout(2300)
    pg.evaluate("scrollTo(0, document.querySelector('#fases').offsetTop + document.querySelector('#fases').offsetHeight * .55 - innerHeight / 2)")
    pg.wait_for_timeout(2300)
    # o link não navega, para a página continuar aberta
    pg.evaluate("document.querySelector('footer a').addEventListener('click', (e) => e.preventDefault())")
    pg.locator('footer a').first.click()
    pg.wait_for_timeout(17500)  # passa dos 20 s: sai o primeiro envio
    assert len(recebidos) == 1, len(recebidos)
    pg.evaluate('scrollTo(0, 0)')
    pg.wait_for_timeout(1500)
    pg.locator('.capa a[href="design/"]').click()
    pg.wait_for_url('**/design/')
    pg.wait_for_timeout(600)


def parado(pg, url):
    pg.clock.install()
    pg.goto(url)
    pg.clock.run_for(65000)


servidor = ThreadingHTTPServer(('127.0.0.1', 0), partial(Site, directory=str(LANDING)))
porta = servidor.server_address[1]
threading.Thread(target=servidor.serve_forever, daemon=True).start()

with sync_playwright() as p:
    envios = sessao(p, 'forja.glamos.online', rolar_e_clicar)
    cabecalhos = [h for *_, h in recebidos]
    assert len(envios) == 2, envios
    primeiro, segundo = envios
    print(json.dumps(envios, ensure_ascii=False))
    assert not any('cookie' in h or 'referer' in h for h in cabecalhos)
    assert all(set(e) == {'tela', 'vistas', 'tempo', 'cliques'} and e['tela'] == 'computador' for e in envios)
    assert {'abertura', 'fases', 'final'} <= set(primeiro['vistas'] + segundo['vistas'])
    assert not set(primeiro['vistas']) & set(segundo['vistas'])  # a marca de visita vai uma vez só
    assert any(t['p'] == 'fases' and t['f'] in (4, 5, 6) for t in primeiro['tempo']), primeiro['tempo']
    assert 18 <= sum(t['s'] for t in primeiro['tempo']) <= 20 and sum(t['s'] for t in segundo['tempo']) <= 6  # só o que é novo
    assert [(c['p'], c['a']) for c in primeiro['cliques']] == [('final', 'rodape')] and primeiro['cliques'][0]['y'] >= 7  # abaixo dos links ainda vem a linha da empresa
    assert [(c['p'], c['a']) for c in segundo['cliques']] == [('abertura', 'design')]
    print('rolagem e cliques ok')

    envios = sessao(p, 'forja.glamos.online', parado, reduced_motion='reduce')
    total = sum(t['s'] for e in envios for t in e['tempo'])
    assert 29 <= total <= 31, total
    print('parado há 30 s para de contar: ok', total)

    assert sessao(p, '127.0.0.1', parado, reduced_motion='reduce') == []
    print('fora do endereço do site não manda nada: ok')
servidor.shutdown()
