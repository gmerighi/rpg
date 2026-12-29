"""Jornadas da conta no Chrome, com o serviço de verdade rodando no computador (servico_conta.py) e banco temporário.

São partes do testar.py (`conta-...`). Entre o navegador e o serviço há um repassador, como o nginx: é nele, e só nele, que se simula a
falha de rede, a resposta perdida, o 503 e o 429. O jogo é servido em /jogar/ e o site na raiz, como no ar."""
import os
import signal
import http.client
import json
import shutil
import socket
import sqlite3
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from contextlib import closing
from functools import partial
from pathlib import Path

JOGO = Path(__file__).resolve().parent.parent
RAIZ = JOGO.parent
SENHA, NOVA_SENHA = 'cavalo-bateria-7', 'grampo-correto-9'
CHAVE_CONTA, CHAVE_LOCAL = 'a-ultima-forja-conta', 'a-ultima-forja-7'
PREMIO = 'Sem conexão. Seu prêmio está guardado.'
FORA = 'Sem conexão. Com a conta aberta, o jogo precisa de internet.'
OUTRO = 'Sua conta foi usada em outro aparelho. O progresso foi atualizado.'
ROTAS_DE_CONTA = ('/api/conta', '/api/jogo', '/api/salvo', '/api/ranking')


def porta_livre():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def montar(T):
    """`T`: o módulo do testar.py, de onde vêm a Tela e o servidor de arquivos."""

    abertos = []

    class Repassador(T.Mudo):
        def __init__(self, *a, mundo, **k):
            self.mundo = mundo
            super().__init__(*a, directory=str(RAIZ / 'landing'), **k)

        def translate_path(self, path):
            limpo = path.split('?')[0].split('#')[0]
            if limpo.startswith('/jogar/') or limpo.startswith('/js/'):
                self.directory = str(JOGO)
                return super().translate_path(limpo.removeprefix('/jogar'))
            self.directory = str(RAIZ / 'landing')
            return super().translate_path(path)

        def cortar(self):
            self.close_connection = True
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        def repassar(self):
            m, rota = self.mundo, self.path.split('?')[0]
            corpo = self.rfile.read(int(self.headers.get('content-length') or 0))
            m.pedidos.append((self.command, rota, corpo))
            m.cookies.append((rota, 'forja=' in (self.headers.get('cookie') or '')))
            falha = m.falha_para(rota, corpo)
            if falha == 'cair':
                return self.cortar()
            if falha in ('503', '429'):
                texto = json.dumps({'detail': 'O servidor está ocupado. Tente de novo.' if falha == '503' else 'Muitos pedidos seguidos. Espere um pouco.'}).encode()
                self.send_response(int(falha))
                self.send_header('Content-Type', 'application/json')
                self.send_header('Retry-After', '1')
                self.send_header('Content-Length', str(len(texto)))
                self.end_headers()
                return self.wfile.write(texto)
            con = http.client.HTTPConnection('127.0.0.1', m.porta, timeout=10)
            cab = {k: v for k, v in self.headers.items() if k.lower() in ('origin', 'content-type', 'cookie')}
            con.request(self.command, self.path, corpo or None, cab)
            r = con.getresponse()
            dados = r.read()
            con.close()
            if falha == 'versao':  # o servidor passa a informar outra versão dos termos
                dados = dados.replace(b'"termos":"2"', b'"termos":"7"')
            if falha == 'perder':  # o servidor gravou; a resposta não chega
                return self.cortar()
            if falha == 'prender':  # o servidor já respondeu; a resposta só segue quando o teste soltar
                m.presos += 1
                m.solta.wait(20)
                try:
                    return self.entregar(r, dados)
                except OSError:  # o jogo desistiu do pedido
                    return self.cortar()
            return self.entregar(r, dados)

        def entregar(self, r, dados):
            self.send_response(r.status)
            for k, v in r.getheaders():
                if k.lower() in ('content-type', 'set-cookie', 'retry-after', 'cache-control'):
                    self.send_header(k, v)
            self.send_header('Content-Length', str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def do_GET(self):
            return self.repassar() if self.path.startswith('/api/') else super().do_GET()

        def do_POST(self):
            return self.repassar()

    class Mundo:
        """O site, o serviço e o banco de uma parte; e os navegadores (cada `aparelho` é um celular diferente)."""

        def __init__(self, p, pasta):
            self.pasta, self.falhas, self.pedidos, self.aparelhos = pasta, [], [], []
            self.presos, self.solta = 0, threading.Event()
            self.cookies = []
            self.tmp = Path(tempfile.mkdtemp())
            self.porta = porta_livre()
            self.srv = T.Servidor(('127.0.0.1', 0), partial(Repassador, mundo=self))
            threading.Thread(target=self.srv.serve_forever, daemon=True).start()
            self.site = f'http://127.0.0.1:{self.srv.server_port}'
            self.servico = subprocess.Popen(['uv', 'run', '-q', '--with-requirements', str(RAIZ / 'servidor/requirements.txt'), 'python',
                                             str(JOGO / 'testes/servico_conta.py'), str(self.tmp), self.site, str(self.porta)],
                                            stdout=(self.tmp / 'servico.log').open('w'), stderr=subprocess.STDOUT, start_new_session=True)  # grupo próprio: matar o uv não mata o filho
            abertos.append(self)
            for _ in range(200):
                try:
                    socket.create_connection(('127.0.0.1', self.porta), timeout=0.2).close()
                    break
                except OSError:
                    time.sleep(0.05)
            else:
                raise AssertionError('o serviço não subiu')
            self.nav = p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'])

        def falhar(self, modo, rota='/api/', vezes=10**6, ato=None):
            self.falhas.append({'modo': modo, 'rota': rota, 'vezes': vezes, 'ato': ato})

        def falha_para(self, rota, corpo):
            for f in self.falhas:
                if f['vezes'] > 0 and rota.startswith(f['rota']) and (not f['ato'] or f'"ato":"{f["ato"]}"'.encode() in corpo):
                    f['vezes'] -= 1
                    return f['modo']
            return None

        def esperar_preso(self, pg, quantos=1):
            for _ in range(200):
                if self.presos >= quantos:
                    return
                pg.wait_for_timeout(25)
            raise AssertionError('nenhum pedido ficou preso')

        def sessoes(self, quantas, pg, ms=8000):
            for _ in range(ms // 100):
                if self.um('SELECT count(*) FROM sessoes') == quantas:
                    return
                pg.wait_for_timeout(100)
            raise AssertionError(f"sessões no banco: {self.um('SELECT count(*) FROM sessoes')}, esperava {quantas}")

        def status_com(self, cookie):
            """O que o servidor responde a quem ainda tem o cookie antigo."""
            r = urllib.request.Request(f'{self.site}/api/conta', headers={'Cookie': f"{cookie['name']}={cookie['value']}"})
            try:
                with urllib.request.urlopen(r, timeout=10) as resposta:
                    return resposta.status
            except urllib.error.HTTPError as e:
                return e.code

        def sql(self, q, *a):
            with closing(sqlite3.connect(self.tmp / 'contas.db', timeout=5)) as con, con:
                return con.execute(q, a).fetchall()

        def um(self, q, *a):
            return self.sql(q, *a)[0][0]

        def salvo(self):
            return json.loads(self.um('SELECT dados FROM salvos'))

        def premios(self):
            return self.um('SELECT count(*) FROM premios')

        def vencidas(self):
            return self.um("SELECT count(*) FROM atos WHERE ato = 'vencer'")

        def link(self, tipo):
            arquivo = self.tmp / 'correio.jsonl'  # o e-mail sai depois da resposta
            for _ in range(100):
                linhas = arquivo.read_text().splitlines() if arquivo.exists() else []
                achados = [json.loads(x)['link'] for x in linhas if f'#{tipo}=' in x]
                if achados:
                    return achados[-1]
                time.sleep(0.05)
            raise AssertionError(f'não saiu e-mail de {tipo}')

        def post(self, rota, corpo):
            r = urllib.request.Request(f'{self.site}/api/{rota}', json.dumps(corpo).encode(), {'Content-Type': 'application/json', 'Origin': self.site})
            with urllib.request.urlopen(r, timeout=10) as resposta:
                return json.load(resposta)

        def conta(self, apelido='Brasa', email='brasa@exemplo.com'):
            """Uma conta já confirmada, sem passar pela tela."""
            linhas = lambda: len((self.tmp / 'correio.jsonl').read_text().splitlines()) if (self.tmp / 'correio.jsonl').exists() else 0
            antes = linhas()
            self.post('conta/criar', {'email': email, 'senha': SENHA, 'apelido': apelido, 'termos': '2', 'maior_de_13': True})
            for _ in range(100):
                if linhas() > antes:
                    break
                time.sleep(0.05)
            self.post('conta/confirmar', {'chave': self.link('confirmar').split('=')[1], 'senha': SENHA})

        def aparelho(self, progresso=None, **ctx):
            a = Aparelho(self, progresso, **ctx)
            self.aparelhos.append(a)
            return a

        def fechar(self):
            erros = [e for a in self.aparelhos for e in a.erros if '/api/' not in e and 'fonts.g' not in e and 'favicon' not in e]
            faltando = [f for f in T.Mudo.faltando if f != '/favicon.ico']
            T.Mudo.faltando.clear()
            self.nav.close()
            self.srv.shutdown()
            self.servico.terminate()
            self.servico.wait(timeout=10)
            shutil.rmtree(self.tmp, ignore_errors=True)
            assert not erros and not faltando, (erros[:5], faltando[:5])

    class Aparelho(T.Tela):
        def __init__(self, mundo, progresso, **ctx):
            self.mundo, self.pasta, self.erros = mundo, mundo.pasta, []
            self.contexto = mundo.nav.new_context(**{'viewport': {'width': 1280, 'height': 720}, **ctx})
            self.url = mundo.site + '/jogar/'
            if progresso is not None:
                pg = self.contexto.new_page()
                pg.goto(self.url + 'js/falas.js')
                pg.evaluate('([k, v]) => localStorage.setItem(k, v)', [T.SALVO_ANTIGO, progresso])
                pg.close()
            self.abrir()

        def abrir(self):
            self.pg = self.contexto.new_page()
            self.pg.evaluate = T.leve(self.pg.evaluate)
            self.pg.on('pageerror', lambda e: self.erros.append(str(e)))
            self.pg.on('console', lambda m: self.erros.append(f"{m.text} {m.location.get('url', '')}") if m.type == 'error' else None)
            self.pg.goto(self.url)
            self.preparar()

        def preparar(self):
            self.pg.evaluate(T.AJUDA.replace("import('/js/", "import('/jogar/js/"))
            self.cena('Titulo')
            self.pg.wait_for_timeout(450)

        def js(self, corpo):
            """Roda no jogo aberto, com o progresso (P) e a conta (C) à mão."""
            return self.pg.evaluate(f"async () => {{ const P = await import('/jogar/js/progresso.js'), C = await import('/jogar/js/conta.js'); {corpo} }}")

        def recado(self, texto, ms=12000):
            self.pg.wait_for_function('t => document.querySelector(".conta.recado-cheio .recado")?.textContent === t', arg=texto, timeout=ms)

        def quieto(self, ms=12000):
            """Espera a conta terminar o que tinha a mandar."""
            self.pg.wait_for_function("""() => { const e = JSON.parse(localStorage.getItem('forja-conta') || '{}');
                return !document.querySelector('.conta.trava, .conta.recado-cheio') && !(e.filas?.[e.apelido]?.ops.length); }""", timeout=ms)

        def botao(self, rotulo):
            self.pg.click(f'.conta button:has-text("{rotulo}")')

        def entrar(self, email='brasa@exemplo.com', senha=SENHA):
            self.clicar(100, 50)
            self.pg.fill('.conta input[name=email]', email)
            self.pg.fill('.conta input[name=senha]', senha)
            self.pg.click('.conta button[type=submit]')

        def entrou(self, levar=None):
            if levar is not None:
                self.pg.wait_for_selector('.conta.tela button:has-text("Levar")', timeout=8000)
                self.botao('Levar' if levar else 'Começar do zero')
            self.pg.wait_for_function("() => !document.querySelector('.conta')", timeout=10000)
            self.quieto()
            self.cena('Titulo')
            self.pg.wait_for_timeout(350)

        def mapa(self):
            self.ir('Mapa')
            self.pg.wait_for_timeout(300)

        def lutar(self, qual=0):
            """Do mapa, contra um grupo solto, no automático. Para quando a luta acabar (fim) ou a tela mudar."""
            self.pg.evaluate("""async (k) => { const M = await import('/jogar/js/cenas/mapa.js'), s = cena('Mapa'), g = s.soltos[k];
                s.sair('Turnos', M.lutaDoMapa(g.i, g.grupo, g.regiao)); }""", qual)
            self.cena('Turnos')
            self.pg.evaluate('() => { acelerar(8); autoTurnos(); }')

        def resultado(self, ms=14000):
            self.cena('Resultado', ms)
            self.pg.wait_for_timeout(300)

        def meu(self):
            return json.loads(self.pg.evaluate(f"localStorage.getItem('{CHAVE_CONTA}')"))

    def forte(**k):
        return T.salvo(**{'versao': 5, 'xp': T.todos(900), 'etapa': 2, 'moedas': 500, **k})

    def com_conta(p, pasta, progresso=None, **k):
        """Mundo com a conta criada e um aparelho já dentro dela, com o progresso importado."""
        m = Mundo(p, pasta)
        m.conta()
        a = m.aparelho(progresso or forte(**k))
        a.entrar()
        a.entrou(levar=True)
        return m, a

    # ---- as jornadas ----
    def criar(p, pasta):
        """Jogador com progresso cria a conta pela tela, confirma pelo link, entra e leva o progresso; sai, e o do aparelho continua lá."""
        m = Mundo(p, pasta)
        a = m.aparelho(forte())
        antes = a.pg.evaluate(f"localStorage.getItem('{T.SALVO_ANTIGO}')")
        a.foto('conta-01-titulo-sem-conta')
        a.clicar(295, 50)
        a.pg.fill('.conta input[name=email]', 'brasa@exemplo.com')
        a.pg.fill('.conta input[name=senha]', SENHA)
        a.pg.fill('.conta input[name=apelido]', 'Brasa')
        a.pg.check('.conta input[name=idade]')
        a.pg.click('.conta button[type=submit]')
        assert a.pg.text_content('.conta .erro') == 'Aceite os termos atuais'
        a.pg.check('.conta input[name=termos]')
        a.pg.click('.conta button[type=submit]')
        a.pg.wait_for_selector('text=Enviamos um link para o seu e-mail. Abra-o para confirmar a conta.')
        link = m.link('confirmar')
        assert link.startswith(m.site + '/conta.html#confirmar='), link
        site = a.contexto.new_page()
        site.on('pageerror', lambda e: a.erros.append(str(e)))
        site.goto(link)
        site.fill('#senha', 'errada-errada')
        site.click('button[type=submit]')
        site.wait_for_selector('text=Senha não confere')
        site.fill('#senha', SENHA)
        site.click('button[type=submit]')
        disse(site, 'Conta confirmada')
        assert m.um('SELECT count(*) FROM contas') == 1
        for pagina in ('termos.html', 'privacidade.html'):
            site.goto(f'{m.site}/{pagina}')
            assert site.locator('main h2').count() > 5
        site.close()
        a.botao('Voltar')
        a.entrar()
        a.pg.wait_for_selector('text=Levar o progresso deste aparelho para a conta?')
        a.foto('conta-02-levar')
        a.entrou(levar=True)
        a.foto('conta-03-titulo-com-conta')
        s = m.salvo()
        assert s['moedas'] == 500 and s['etapa'] == 2 and s['xp']['warrior'] == 900, s
        assert m.um('SELECT importado_em FROM contas') and m.um('SELECT xp_ranking FROM contas') == 0
        assert a.meu()['moedas'] == 500
        guardado = a.pg.evaluate('JSON.stringify(localStorage)')
        assert SENHA not in guardado and 'exemplo.com' not in guardado, 'senha ou e-mail no localStorage'
        a.clicar(170, 50)
        a.pg.wait_for_selector('.conta .email')
        a.botao('Sair')
        a.pg.wait_for_function("() => !document.querySelector('.conta')")
        a.cena('Titulo')
        assert m.um('SELECT count(*) FROM sessoes') == 0
        assert a.pg.evaluate(f"localStorage.getItem('{T.SALVO_ANTIGO}')") == antes and a.pg.evaluate(f"localStorage.getItem('{CHAVE_CONTA}')") is None
        m.fechar()

    def outro_aparelho(p, pasta):
        """Luta com a conta: o prêmio é o do servidor. Sai, entra em outro aparelho e continua de onde parou."""
        m, a = com_conta(p, pasta)
        a.mapa()
        a.lutar()
        a.resultado()
        a.foto('conta-04-resultado')
        assert m.premios() == 1 and m.vencidas() == 1
        s = m.salvo()
        assert a.meu()['xp'] == s['xp'] and a.meu()['moedas'] == s['moedas'] and s['xp']['warrior'] > 900
        assert m.um('SELECT xp_ranking FROM contas') > 0
        a.js('await C.sair();')
        a.cena('Titulo')
        b = m.aparelho()
        b.entrar()
        b.entrou()
        assert b.meu()['xp'] == s['xp'] and b.meu()['moedas'] == s['moedas']
        b.clicar(640, 440)  # Continuar
        b.cena('Mapa')
        b.pg.wait_for_timeout(300)
        b.lutar()
        b.resultado()
        assert m.premios() == 2 and b.meu()['xp'] == m.salvo()['xp']
        m.fechar()

    def premio_sem_rede(p, pasta):
        """A internet cai no fim da luta: o aviso, o pedido guardado e, ao voltar, o prêmio uma vez só."""
        m, a = com_conta(p, pasta)
        a.mapa()
        m.falhar('cair', '/api/jogo/atos', ato='vencer')
        a.lutar()
        a.recado(PREMIO)
        a.foto('conta-05-premio-sem-rede')
        assert m.premios() == 0 and a.pg.evaluate("ativa('Turnos') && !ativa('Resultado')")
        m.falhas.clear()
        a.botao('Tentar de novo')
        a.resultado()
        assert m.premios() == 1 and m.vencidas() == 1 and a.meu()['xp'] == m.salvo()['xp']
        m.fechar()

    def montanha_sem_rede(p, pasta):
        """A internet cai no golpe que derruba o Golem Glacial: a etapa e a 4ª brasa sobem uma vez, quando a rede volta; Sair encerra a sessão."""
        pessoas = {**T.SEM_MISSOES['pessoas'], **T.FEITAS_MINA, **T.FEITAS_NEVE}
        m, a = com_conta(p, pasta, T.salvo(versao=5, etapa=27, brasas=3, xp=T.todos(14000), torre='aberta', mapa=None, liberados=T.GRUPO,
                                           fim4Contado=True, fim5Contado=True, fim6Contado=True, missoes={'pessoas': pessoas}))
        m.falhar('cair', '/api/jogo/atos', ato='vencer')
        a.mapa()
        a.pg.evaluate("() => cena('Mapa').sair('Vila', { n: 27 })")
        a.cena('Vila')
        a.pg.evaluate("() => { const v = cena('Vila'); v.falar = async () => {}; v.lutar(); }")  # como no jogo: o servidor abre a luta da história; a conversa tem parte própria
        a.cena('Tatico')
        a.pg.wait_for_function("() => !cena('Tatico').ocupado", timeout=12000)
        a.pg.wait_for_timeout(3300)  # a duração mínima que o servidor exige
        a.pg.evaluate("(() => { const s = cena('Tatico'); s.chefe.vida = 0; s.chefe.vivo = false; s.acabou(); })()")
        a.recado(PREMIO)
        assert m.premios() == 0 and m.salvo()['etapa'] == 27
        m.falhas.clear()
        a.botao('Tentar de novo')
        a.resultado()
        assert (m.salvo()['etapa'], m.salvo()['brasas'], m.premios(), m.vencidas()) == (28, 4, 1, 1), m.salvo()
        assert a.meu()['etapa'] == 28 and a.meu()['xp'] == m.salvo()['xp']
        cookie = a.contexto.cookies()[0]
        a.js('await C.sair();')
        m.sessoes(0, a.pg)
        assert m.status_com(cookie) == 401
        m.fechar()

    def resposta_perdida(p, pasta):
        """O servidor grava o prêmio e a resposta se perde: o mesmo pedido é repetido sozinho e não paga de novo."""
        m, a = com_conta(p, pasta)
        a.mapa()
        m.falhar('perder', '/api/jogo/atos', vezes=1, ato='vencer')
        a.lutar()
        a.resultado()
        envios = [c for _, r, c in m.pedidos if r == '/api/jogo/atos' and b'"vencer"' in c]
        assert len(envios) >= 2 and len(set(envios)) == 1, 'o reenvio tem de ser igual'
        assert m.premios() == 1 and m.vencidas() == 1 and a.meu()['xp'] == m.salvo()['xp'] and a.meu()['moedas'] == m.salvo()['moedas']
        m.fechar()

    def aba_fechada(p, pasta, modo):
        """A aba fecha com o prêmio no caminho (gravado ou não): ao reabrir, ele chega uma vez."""
        m, a = com_conta(p, pasta)
        a.mapa()
        m.falhar(modo, '/api/jogo/atos', ato='vencer')
        a.lutar()
        a.recado(PREMIO)
        assert m.premios() == (1 if modo == 'perder' else 0)
        a.pg.close()
        m.falhas.clear()
        a.abrir()
        a.quieto()
        a.pg.wait_for_timeout(300)
        assert m.premios() == 1 and m.vencidas() == 1, (m.premios(), m.vencidas())
        assert a.meu()['xp'] == m.salvo()['xp'] and 'luta' not in a.meu()
        m.fechar()

    def ocupado(p, pasta, modo):
        """503 e 429 no prêmio: espera o que o servidor pediu e repete o mesmo pedido."""
        m, a = com_conta(p, pasta)
        a.mapa()
        m.falhar(modo, '/api/jogo/atos', vezes=1 if modo == '503' else 2, ato='vencer')
        a.lutar()
        if modo == '429':
            a.recado('Muitos pedidos seguidos. Espere um pouco.')
            a.foto('conta-06-429')
        a.resultado()
        envios = [c for _, r, c in m.pedidos if r == '/api/jogo/atos' and b'"vencer"' in c]
        assert len(envios) >= 2 and len(set(envios)) == 1
        assert m.premios() == 1 and a.meu()['xp'] == m.salvo()['xp']
        m.fechar()

    def cai_fora_da_luta(p, pasta):
        """Sem rede no meio da luta, ela segue; fora dela o jogo para e avisa; ao abrir sem rede, também."""
        m, a = com_conta(p, pasta)
        a.mapa()
        m.falhar('cair')
        a.js('P.gancho.mover([P.jogo.mapa?.[0] ?? 500, 900]);')
        a.recado(FORA)
        a.foto('conta-07-fora-da-luta')
        m.falhas.clear()
        a.botao('Tentar de novo')
        a.quieto()
        assert m.salvo()['mapa'][1] == 900
        a.pg.close()
        m.falhar('cair')
        a.abrir()
        a.recado(FORA)
        m.falhas.clear()
        a.quieto()  # volta sozinho quando a rede volta
        a.cena('Titulo')
        m.fechar()

    def meio_da_luta(p, pasta):
        """A rede cai no começo da luta já aberta: nenhum aviso até o prêmio."""
        m, a = com_conta(p, pasta)
        a.mapa()
        a.pg.evaluate("""async () => { const M = await import('/jogar/js/cenas/mapa.js'), s = cena('Mapa'), g = s.soltos[0];
            s.sair('Turnos', M.lutaDoMapa(g.i, g.grupo, g.regiao)); }""")
        a.cena('Turnos')
        a.quieto()
        m.falhar('cair')
        a.js("P.furtar(1);")
        a.pg.wait_for_timeout(900)
        assert a.pg.evaluate("!document.querySelector('.conta.recado-cheio')"), 'avisou no meio da luta'
        m.falhas.clear()
        a.js("P.recuperar(1);")
        a.pg.evaluate('() => { acelerar(8); autoTurnos(); }')
        a.resultado()
        assert m.premios() == 1 and a.meu()['moedas'] == m.salvo()['moedas']
        m.fechar()

    def dois_aparelhos(p, pasta):
        """O segundo aparelho joga; o primeiro, ao agir, leva o 409, avisa e fica com o do servidor sem gravar por cima."""
        m, a = com_conta(p, pasta)
        b = m.aparelho()
        b.entrar()
        b.entrou()
        b.js('P.comprarPocao("pocao-vida");')
        b.quieto()
        assert m.salvo()['pocoes']['pocao-vida'] == 1
        a.js('P.comprarPocao("pocao-mana");')
        a.recado(OUTRO)
        a.foto('conta-08-outro-aparelho')
        s = m.salvo()
        assert s['pocoes'] == {**s['pocoes'], 'pocao-vida': 1, 'pocao-mana': 0} and s['moedas'] == b.meu()['moedas'], 'gravou por cima'
        assert a.meu()['pocoes'] == s['pocoes'] and a.meu()['moedas'] == s['moedas']
        a.botao('Continuar')
        a.cena('Titulo')
        a.quieto()
        # parado no título enquanto o outro joga: ao voltar para o jogo, também avisa
        b.js('P.comprarPocao("pocao-vida");')
        b.quieto()
        a.pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        a.recado(OUTRO)
        assert a.meu()['pocoes']['pocao-vida'] == 2
        m.fechar()

    def dois_no_premio(p, pasta):
        """O outro aparelho joga enquanto o primeiro está numa luta: o prêmio do primeiro não entra por cima."""
        m, a = com_conta(p, pasta)
        a.mapa()
        a.pg.evaluate("""async () => { const M = await import('/jogar/js/cenas/mapa.js'), s = cena('Mapa'), g = s.soltos[0];
            s.sair('Turnos', M.lutaDoMapa(g.i, g.grupo, g.regiao)); }""")
        a.cena('Turnos')
        a.quieto()
        b = m.aparelho()
        b.entrar()
        b.entrou()
        b.js('P.mudarDificuldade("padrao");')
        b.quieto()
        a.pg.evaluate('() => { acelerar(8); autoTurnos(); }')
        a.recado(OUTRO)
        assert m.premios() == 0 and m.salvo()['dificuldade'] == 'padrao'
        a.botao('Continuar')
        a.cena('Titulo')
        m.fechar()

    def sessao(p, pasta):
        """Sessão vencida com ato na fila: pede para entrar, e o que faltava sobe depois. Senha errada e esquecida."""
        m, a = com_conta(p, pasta)
        m.sql('DELETE FROM sessoes')
        a.js('P.comprarPocao("pocao-vida");')
        a.recado('Entre na sua conta')
        a.foto('conta-09-sessao')
        a.botao('Entrar')
        a.botao('Voltar')  # desistir de entrar não solta o jogo: o aviso volta
        a.recado('Entre na sua conta')
        a.botao('Entrar')
        a.pg.fill('.conta input[name=email]', 'brasa@exemplo.com')
        a.pg.fill('.conta input[name=senha]', 'errada-errada')
        a.pg.click('.conta button[type=submit]')
        a.pg.wait_for_selector('text=E-mail ou senha não conferem')
        a.botao('Esqueci a senha')
        a.pg.wait_for_selector('text=Se houver uma conta com esse e-mail, o link chega em alguns minutos.')
        for _ in range(50):
            if '#senha=' in (m.tmp / 'correio.jsonl').read_text():
                break
            time.sleep(0.05)
        site = a.contexto.new_page()
        site.goto(m.link('senha'))
        site.fill('#senha', NOVA_SENHA)
        site.click('button[type=submit]')
        disse(site, 'Senha trocada')
        site.close()
        a.botao('Voltar')
        # trocar a senha pelo link não abre sessão: o jogo continua pedindo para entrar
        assert m.um('SELECT count(*) FROM sessoes') == 0
        a.recado('Entre na sua conta')
        a.botao('Entrar')
        a.pg.fill('.conta input[name=email]', 'brasa@exemplo.com')
        a.pg.fill('.conta input[name=senha]', NOVA_SENHA)
        a.pg.click('.conta button[type=submit]')
        a.quieto()
        a.pg.wait_for_timeout(300)
        assert m.salvo()['pocoes']['pocao-vida'] == 1 and a.meu()['pocoes']['pocao-vida'] == 1, 'o que estava na fila se perdeu'
        a.js('await C.sair();')
        a.cena('Titulo')
        a.pg.wait_for_timeout(350)
        a.entrar(senha=NOVA_SENHA)
        a.entrou()
        m.fechar()

    def apagar_e_ranking(p, pasta):
        """Ranking ligado e desligado, apelido só como texto, baixar os dados e apagar a conta (senha errada antes)."""
        m, a = com_conta(p, pasta)
        a.mapa()
        a.lutar()
        a.resultado()
        a.ir('Titulo')
        a.pg.wait_for_timeout(350)
        a.clicar(170, 50)
        a.pg.wait_for_selector('.conta input[name=ranking]')
        assert not a.pg.is_checked('.conta input[name=ranking]')
        a.pg.check('.conta input[name=ranking]')
        a.pg.wait_for_function("() => !document.querySelector('.conta input[name=ranking]').disabled")
        a.pg.select_option('.conta select', 'SP')
        a.pg.wait_for_timeout(400)
        assert m.sql('SELECT ranking_ligado, uf FROM contas') == [(1, 'SP')]
        a.foto('conta-10-tela-da-conta')
        assert a.pg.evaluate("fetch(document.querySelector('.conta a[download]').href).then((r) => r.json()).then((d) => d.apelido)") == 'Brasa'
        a.botao('Voltar')
        a.clicar(420, 50)
        a.pg.wait_for_selector('.conta tr.eu')
        assert a.pg.locator('.conta tr.eu td').all_text_contents()[:3] == ['1', 'Você', 'SP']
        a.foto('conta-11-ranking')
        # um apelido com marcação, posto direto no banco, aparece como texto
        m.sql("UPDATE contas SET apelido = '<img src=x>'")
        a.botao('Voltar')
        a.clicar(420, 50)
        a.pg.wait_for_selector('.conta tbody tr')
        assert a.pg.locator('.conta img').count() == 0 and '<img src=x>' in a.pg.text_content('.conta tbody')
        m.sql("UPDATE contas SET apelido = 'Brasa'")
        a.botao('Voltar')
        a.clicar(170, 50)
        a.pg.wait_for_function("() => document.querySelector('.conta input[name=ranking]')?.checked")
        a.pg.uncheck('.conta input[name=ranking]')
        a.pg.wait_for_function("() => !document.querySelector('.conta input[name=ranking]').disabled")
        assert m.um('SELECT ranking_ligado FROM contas') == 0
        a.botao('Apagar conta')
        a.pg.wait_for_selector('text=Apagar a conta e todo o progresso? Não dá para desfazer.')
        a.pg.fill('.conta input[name=senha]', 'errada-errada')
        a.pg.click('.conta button[type=submit]')
        a.pg.wait_for_selector('text=Senha não confere')
        a.foto('conta-12-apagar')
        a.pg.fill('.conta input[name=senha]', SENHA)
        a.pg.click('.conta button[type=submit]')
        a.pg.wait_for_function("() => !document.querySelector('.conta')")
        a.cena('Titulo')
        assert m.um('SELECT count(*) FROM contas') == 0 and m.um('SELECT count(*) FROM salvos') == 0
        assert a.pg.evaluate(f"localStorage.getItem('{CHAVE_CONTA}')") is None and a.pg.evaluate(f"!!localStorage.getItem('{T.SALVO_ANTIGO}')")
        m.fechar()

    def apagada_em_outro(p, pasta):
        """A conta é apagada em outro lugar: o aparelho pede para entrar, e dá para sair e seguir sem conta."""
        m, a = com_conta(p, pasta)
        with closing(sqlite3.connect(m.tmp / 'contas.db')) as con, con:
            con.execute('PRAGMA foreign_keys = ON')
            con.execute('DELETE FROM contas')
        a.js('P.comprarPocao("pocao-vida");')
        a.recado('Entre na sua conta')
        a.botao('Sair')
        a.cena('Titulo')
        a.pg.wait_for_timeout(400)
        assert a.js('return [C.apelido(), P.gancho.conta, P.jogo.moedas];') == [None, False, 500]
        m.fechar()

    def do_zero(p, pasta):
        """Começar do zero: a importação se gasta, o jogo da conta é novo e o do aparelho fica."""
        m = Mundo(p, pasta)
        m.conta()
        a = m.aparelho(forte())
        a.entrar()
        a.entrou(levar=False)
        assert m.um('SELECT importado_em FROM contas') and m.salvo()['moedas'] == 0 and a.meu()['etapa'] == 0
        a.clicar(640, 480)  # Novo jogo
        a.cena('Intro')
        a.pg.click('canvas', position={'x': 1190, 'y': 44})  # Pular
        a.cena('Vila')
        a.quieto()
        assert m.salvo()['intro'] is True
        for cls in ('mage', 'rogue', 'dwarf'):
            a.js(f'P.liberar("{cls}");')
        a.quieto()
        assert m.salvo()['liberados'] == a.meu()['liberados'] and len(a.meu()['liberados']) == 4
        a.js('await C.sair();')
        a.cena('Titulo')
        assert a.js('return [P.jogo.moedas, P.jogo.etapa];') == [500, 2]
        m.fechar()

    def atos(p, pasta):
        """Lojas, mochila, missões, baú e banca: o que o aparelho fica é igual ao que o servidor gravou."""
        m, a = com_conta(p, pasta, forte(moedas=5000, etapa=12, brasas=3, torre="aberta"))  # todas as lojas abertas
        campos = ('moedas', 'pocoes', 'bolsa', 'veste', 'baus', 'missoes', 'vela', 'runas', 'grupo', 'ouvidas', 'mapa', 'banca', 'dificuldade', 'vida', 'mp', 'vagas')

        def confere(onde):
            a.quieto()
            s, meu = m.salvo(), a.meu()
            dif = [k for k in campos if k != 'missoes' and s.get(k) != meu.get(k)]
            if s['missoes']['ativa'] != meu['missoes']['ativa'] or s['missoes']['quadro'] != meu['missoes']['quadro']:
                dif.append('missoes')
            assert not dif, (onde, dif, {k: (s.get(k), meu.get(k)) for k in dif})

        a.mapa()
        a.pg.evaluate("() => { const s = cena('Mapa'), b = s.baus.find((x) => !x.aberto); s.abrir(b); }")
        a.pg.wait_for_function("() => cena('Mapa').camada?.length > 1", timeout=8000)
        confere('baú')
        assert len(m.salvo()['baus']) == 1 and len(m.salvo()['bolsa']) >= 1
        a.pg.evaluate("() => { const s = cena('Mapa'); s.fecharBau(); }")
        a.ir('Cidade')
        a.pg.evaluate("() => { const s = cena('Cidade'); jogo.scene.stop('Cidade'); jogo.scene.start('Loja', { quem: 'mercadora' }); }")
        a.cena('Loja')
        a.quieto()
        assert m.salvo()['banca']['itens'], 'o servidor não encheu a banca'
        confere('banca')
        a.js('P.comprarPeca(P.jogo.banca.itens[1], "vila");')
        confere('comprar peça')
        a.js('P.vender(P.jogo.bolsa.at(-1));')
        confere('vender')
        a.js('P.comprarPocao("pocao-vida"); P.comprarArma("marreta") || 0; P.acenderVela(); P.melhorar("warrior"); P.abrirEncaixe("warrior");')
        confere('compras')
        a.js('const i = P.jogo.bolsa.find((x) => P.podeEquipar(x)); if (i) P.equipar(i); P.desequipar("warrior", "peito") ; P.alternarNoGrupo("mage"); P.alternarNoGrupo("mage");')
        confere('mochila e grupo')
        a.js('const q = P.quadro("vila"); P.aceitar(q[0]); P.desistir("vila"); P.aceitar(q[1]);')
        confere('missões')
        a.js('for (let i = 0; i < 40; i++) P.passarNoMapa(1000); P.usarPocao("warrior", "pocao-vida"); P.mudarDificuldade("padrao");')
        confere('o resto')
        m.fechar()

    def telas_c(p, pasta):
        """Com a conta, pelo dedo: compra dois livros, troca a magia, melhora a roupa e veste a fivela; o servidor grava o mesmo."""
        i = lambda id: {'id': id, 'r': 'comum'}
        m, a = com_conta(p, pasta, forte(versao=6, moedas=5000, etapa=12, brasas=3, torre='aberta', xp=T.todos(6750), bolsa=[i('fivela-5')],
                                         veste={'warrior': {'arma': i('espada-aco'), 'corpo': i('warrior-corpo-5')}}))

        def abrir(cena, dados):
            a.pg.evaluate("([c, d]) => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); setTimeout(() => jogo.scene.start(c, d), 80); }", [cena, dados])
            a.cena(cena)
            a.pg.wait_for_timeout(400)

        def confere(onde):
            a.quieto()
            s, meu = m.salvo(), a.meu()
            dif = [k for k in ('moedas', 'bolsa', 'veste', 'magias') if s.get(k) != meu.get(k)]
            assert not dif, (onde, {k: (s.get(k), meu.get(k)) for k in dif})
            return s

        abrir('Loja', {'quem': 'maga'})
        a.clicar(30 + 176 + 85, 42, 300)  # aba Livros
        a.clicar(1130, 254, 300)
        a.clicar(1130, 254, 300)
        s = confere('livros')
        assert s['magias']['warrior']['livros'] == {'quebra-guarda': 0, 'redemoinho': 0} and s['moedas'] == 4250, (s['magias'], s['moedas'])
        abrir('Magias', {'cls': 'warrior', 'volta': {'de': 'Mapa'}})
        antes = a.js("return P.magiasEmUso('warrior').map((x) => x.id);")
        a.clicar(265, 320, 250)
        a.clicar(265, 484, 250)
        a.clicar(990, 628, 300)
        s = confere('troca')
        assert antes[0] not in s['magias']['warrior']['uso'], (antes, s['magias'])
        abrir('Loja', {'quem': 'aprendiz'})
        a.clicar(835 - 56, 362, 250)  # o peitoral
        a.clicar(835, 612, 300)
        s = confere('melhorar a roupa')
        assert s['veste']['warrior']['corpo']['m'] == 1 and s['moedas'] == 4220, (s['veste'], s['moedas'])
        abrir('Mochila', {'de': 'Mapa'})
        a.clicar(1173, 145, 300)  # aba Acessórios
        a.clicar(1130, 628, 300)
        s = confere('fivela')
        assert s['veste']['warrior']['fivela'] == i('fivela-5') and s['bolsa'] == [], s['veste']
        a.foto('conta-telas-c')
        m.fechar()

    def salvo_antigo(p, pasta):
        """Um salvo da primeira versão, sem os campos de hoje, entra na conta já convertido."""
        m = Mundo(p, pasta)
        m.conta()
        a = m.aparelho(json.dumps({'versao': 1, 'intro': True, 'grupo': T.GRUPO, 'xp': 120, 'etapa': 1, 'itens': [], 'armas': {}}))
        a.entrar()
        a.entrou(levar=True)
        s = m.salvo()
        assert s['versao'] == 6 and s['xp']['mage'] == 120 and s['etapa'] == 1 and a.meu()['versao'] == 6
        m.fechar()

    def chefe(p, pasta):
        """A luta tática com a conta: o servidor confere a luta e paga."""
        m, a = com_conta(p, pasta, torre='de-pe', etapa=4)
        a.pg.evaluate("() => { jogo.scene.stop('Titulo'); jogo.scene.start('Mapa', {}); }")
        a.cena('Mapa')
        a.pg.wait_for_timeout(300)
        a.pg.evaluate("() => cena('Mapa').sair('Tatico', { chefe: 'torre-arco' })")
        a.cena('Tatico')
        a.quieto()
        assert m.um('SELECT aux FROM salvos').count('"torre"')
        a.pg.wait_for_timeout(3300)  # a duração mínima que o servidor exige
        a.pg.evaluate("() => { const s = cena('Tatico'); s.chefe.vida = 0; s.chefe.vivo = false; s.acabou(); }")
        a.resultado()
        assert m.premios() == 1 and m.salvo()['torre'] == 'caida' and a.meu()['torre'] == 'caida' and a.meu()['xp'] == m.salvo()['xp']
        m.fechar()

    def defesa(p, pasta):
        """A defesa do posto com a conta: a internet cai no prêmio, e ele entra no servidor uma vez só, sem mexer na história."""
        postos = {'floresta': {'madeira': 0, 'torres': 1, 'obras': {'4': {'tipo': 'serraria', 'nivel': 1}}, 'time': [], 'lutas': 0, 'ataque': {'lugar': 4, 'elite': 'goblin-tormenta'}}}
        m, a = com_conta(p, pasta, T.salvo(versao=6, etapa=10, brasas=1, torre='aberta', fim2Contado=True, mapa=None, xp=T.todos(950), moedas=100, postos=postos))
        a.mapa()
        a.pg.evaluate("() => cena('Mapa').sair('Tatico', { defesa: 'floresta' })")
        a.cena('Tatico')
        a.quieto()
        assert '"defesa"' in m.um('SELECT aux FROM salvos')
        a.pg.wait_for_function("() => cena('Tatico').obra && !cena('Tatico').ocupado", timeout=9000)
        a.pg.wait_for_timeout(3300)  # a duração mínima que o servidor exige
        m.falhar('cair', '/api/jogo/atos', ato='vencer')
        a.pg.evaluate("() => { const s = cena('Tatico'); s.ondas = []; s.fila = []; for (const u of s.vivos(false)) u.vivo = false; s.acabou(); }")
        a.recado(PREMIO)
        assert m.vencidas() == 0 and m.salvo()['postos']['floresta']['ataque']
        m.falhas.clear()
        a.botao('Tentar de novo')
        a.resultado()
        j = m.salvo()
        assert m.vencidas() == 1 and j['postos']['floresta']['ataque'] is None and j['etapa'] == 10, (m.vencidas(), j['etapa'], j['postos'])
        assert j['moedas'] > 100 and j['xp']['mage'] > 950 and a.meu()['moedas'] == j['moedas'] and a.meu()['xp'] == j['xp']
        assert m.premios() == 0, 'o ataque trazido na importação paga, mas não conta no ranking'
        m.fechar()

    def com_postos(p, pasta, moedas=2000, torres=2, **k):
        """A conta criada a partir de um jogo que já tem um posto: a serraria no lugar 5."""
        postos = {'floresta': {'madeira': 200, 'torres': torres, 'obras': {'5': {'tipo': 'serraria', 'nivel': 1}}, 'time': [], 'lutas': 0, 'ataque': None, **k}}
        return com_conta(p, pasta, T.salvo(versao=6, etapa=10, brasas=1, torre='aberta', fim2Contado=True, mapa=[873, 720], mapaLargo=True, xp=T.todos(950), moedas=moedas, postos=postos))

    def abrir_posto(t, i=4):
        t.mapa()
        t.pg.evaluate("(i) => { const s = cena('Mapa'); s.soltos = []; s.baus = []; s.abrirPosto(s.lugares[i]); }", i)
        t.pg.wait_for_timeout(200)

    def apertar(t, rotulo, n=0):
        t.pg.wait_for_timeout(380)  # a tela do posto não aceita toque logo que muda
        b = T.achar(t, rotulo, n)
        t.clicar(b['x'], b['y'])

    def posto_ronda(p, pasta):
        """A ronda com a conta: o time derrubado cai também no servidor, entrar na briga vale com soldado de pé, e sem soldado o servidor recusa."""
        time_ = [{'tipo': 'guerreiro', 'dePe': True}, {'tipo': 'mago', 'dePe': True}]
        m, a = com_postos(p, pasta, obras={'4': {'tipo': 'quartel', 'nivel': 2}}, time=time_)
        floresta = lambda: m.salvo()['postos']['floresta']
        ENTRAR = """async (i) => { const M = await import('/jogar/js/cenas/mapa.js'), s = cena('Mapa'), g = s.soltos.find((q) => q.i === i);
            s.sair('Turnos', M.lutaDoMapa(g.i, g.grupo, g.regiao, null, true)); }"""

        def no_mapa():
            a.mapa()
            T.chegou_arte(a)
            a.pg.evaluate(T.RONDA_AJUDA.replace("import('/js/", "import('/jogar/js/"))
            a.pg.wait_for_timeout(700)

        no_mapa()
        a.pg.evaluate(ENTRAR, 9)
        a.cena('Turnos')
        a.quieto()
        assert '"feridos":true' in m.um('SELECT aux FROM salvos').replace(' ', ''), 'o servidor montou a luta com os feridos'
        r = a.pg.evaluate("import('/jogar/js/dados.js').then((d) => cena('Turnos').inimigos.map((u, i) => u.max / d.INIMIGOS[cena('Turnos').luta.inimigos[i]].vida))")
        assert all(abs(x - 0.7) < 0.02 for x in r), r
        moedas = m.salvo()['moedas']
        a.pg.evaluate('() => { acelerar(8); autoTurnos(); }')
        a.resultado()
        a.quieto()
        assert m.vencidas() == 1 and m.salvo()['moedas'] > moedas, (m.vencidas(), m.salvo()['moedas'])
        no_mapa()
        a.pg.evaluate("sorte(() => 0.999)")
        assert a.pg.evaluate("atacar(10)")
        a.pg.evaluate("andar(7100)")
        a.quieto()
        assert [s['dePe'] for s in floresta()['time']] == [False, False], floresta()['time']
        # o aparelho acha que há soldado, o servidor sabe que não
        a.js("P.jogo.postos.floresta.time[0].dePe = true;")
        a.pg.evaluate(ENTRAR, 8)
        a.pg.wait_for_selector('.conta.recado-cheio button:has-text("Continuar")', timeout=10000)
        assert not m.um("SELECT json_extract(aux, '$.luta') FROM salvos"), 'luta com feridos sem soldado de pé'
        m.fechar()

    def posto_tela(p, pasta):
        """O posto entra na conta com o progresso, constrói-se pela tela, e o que o servidor recusa volta ao que era, com o aviso."""
        m, a = com_postos(p, pasta)
        floresta = lambda: m.salvo()['postos']['floresta']
        assert floresta()['obras']['5']['tipo'] == 'serraria' and floresta()['torres'] == 2, 'o posto entrou na conta junto com o progresso'
        abrir_posto(a)
        apertar(a, 'Construir', 1)  # quartel
        a.quieto()
        assert floresta()['obras']['4']['tipo'] == 'quartel' and m.salvo()['moedas'] == 1625 and floresta()['madeira'] == 150
        m.sql("UPDATE salvos SET dados = json_set(dados, '$.moedas', 0)")  # no servidor não há mais moedas
        apertar(a, 'Soldados')
        apertar(a, 'Guerreiro')
        a.pg.wait_for_selector('.conta.recado-cheio button:has-text("Continuar")', timeout=10000)
        a.foto('posto-tela-conta-recusa')
        a.botao('Continuar')
        a.cena('Titulo')
        a.quieto()
        assert floresta()['time'] == [] and a.meu()['postos']['floresta']['time'] == [] and a.meu()['moedas'] == 0, a.meu()['moedas']
        m.fechar()

    def posto_tela_rede(p, pasta):
        """Sem internet, o ato fica na fila e sobe uma vez só; resposta perdida repete o mesmo pedido, sem pagar de novo."""
        m, a = com_postos(p, pasta, moedas=1000, obras={'4': {'tipo': 'quartel', 'nivel': 1}})
        floresta = lambda: m.salvo()['postos']['floresta']
        envios = lambda: [c for _, r, c in m.pedidos if r == '/api/jogo/atos' and b'"contratarSoldado"' in c]
        abrir_posto(a)
        apertar(a, 'Soldados')
        m.falhar('cair', '/api/jogo/atos', ato='contratarSoldado')
        apertar(a, 'Guerreiro')
        a.recado(FORA)
        a.foto('posto-tela-conta-sem-rede')
        assert floresta()['time'] == []
        m.falhas.clear()
        a.botao('Tentar de novo')
        a.quieto()
        assert [s['tipo'] for s in floresta()['time']] == ['guerreiro'] and m.salvo()['moedas'] == 800 and a.meu()['moedas'] == 800
        antes = len(envios())
        m.falhar('perder', '/api/jogo/atos', vezes=1, ato='contratarSoldado')
        apertar(a, 'Mago')
        a.quieto()
        novos = envios()[antes:]
        assert len(novos) >= 2 and len(set(novos)) == 1, 'o reenvio tem de ser igual'
        assert [s['tipo'] for s in floresta()['time']] == ['guerreiro', 'mago'] and m.salvo()['moedas'] == 500
        m.fechar()

    def posto_tela_defesa(p, pasta):
        """As casas escolhidas vão ao servidor, o outro aparelho continua com elas, e Sair encerra a sessão de cada um."""
        m, a = com_postos(p, pasta, obras={'4': {'tipo': 'serraria', 'nivel': 1}}, ataque={'lugar': 4, 'elite': 'goblin-tormenta'})
        abrir_posto(a)
        apertar(a, 'Defender')
        a.clicar(60 + 76 * 5.5, 146 + 76 * 5.5)  # a casa [5, 5]
        apertar(a, 'Defender')
        a.cena('Tatico')
        a.quieto()
        casas = [[1, 6], [5, 5]]
        assert m.salvo()['luta']['casas'] == casas, m.salvo()['luta']
        cookie = a.contexto.cookies()[0]
        a.pg.close()
        b = m.aparelho()
        b.entrar()
        b.entrou()
        b.clicar(640, 440)  # Continuar
        b.cena('Tatico')
        b.quieto()
        b.pg.wait_for_function("() => cena('Tatico').obra", timeout=9000)
        assert b.pg.evaluate("cena('Tatico').vigias.map((v) => [v.c, v.r])") == casas
        b.pg.wait_for_timeout(3300)  # a duração mínima que o servidor exige
        b.pg.evaluate("() => { const s = cena('Tatico'); s.ondas = []; s.fila = []; for (const u of s.vivos(false)) u.vivo = false; s.acabou(); }")
        b.resultado()
        assert m.salvo()['postos']['floresta']['ataque'] is None and m.salvo()['etapa'] == 10
        m.sessoes(2, b.pg)
        b.js('await C.sair();')
        m.sessoes(1, b.pg)
        assert m.status_com(cookie) == 200, 'sair num aparelho não derruba o outro'
        a.abrir()
        a.recado(OUTRO)  # o primeiro aparelho fica com o do servidor, sem a luta que já acabou
        a.botao('Continuar')
        a.quieto()
        assert a.meu()['postos']['floresta']['ataque'] == m.salvo()['postos']['floresta']['ataque'] and 'luta' not in a.meu()
        a.js('await C.sair();')
        m.sessoes(0, a.pg)
        assert m.status_com(cookie) == 401 and a.pg.evaluate(f"localStorage.getItem('{CHAVE_CONTA}')") is None
        m.fechar()

    MONTANHA = "() => { jogo.scene.getScenes(true).forEach((s) => s.scene.stop()); setTimeout(() => jogo.scene.start('Cidade', { cidade: 'montanha' }), 80); }"

    def na_infestacao(p, pasta):
        return com_conta(p, pasta, forte(etapa=19, brasas=2, torre='aberta', xp=T.todos(9950), bandos={'ruinas': [0, 1, 2]}, fim4Contado=True, mapa=None, mapaLargo=True))

    def comecos(m):
        return m.um("SELECT count(*) FROM atos WHERE ato = 'infestar'")

    def infesta(p, pasta):
        """A Infestação com a conta: começa uma vez só, mesmo com a resposta perdida; o servidor monta a luta; a rede cai no prêmio."""
        m, a = na_infestacao(p, pasta)
        m.falhar('perder', '/api/jogo/atos', vezes=1, ato='infestar')
        a.pg.evaluate(MONTANHA)
        a.cena('Cidade')
        a.quieto(20000)
        assert m.salvo()['infesta'] == 'ligada' == a.meu()['infesta'] and comecos(m) == 1
        a.mapa()
        a.pg.evaluate("""async () => { const M = await import('/jogar/js/cenas/mapa.js'), s = cena('Mapa'), g = s.cache.json.get('mapa').slimes[15];
            s.soltos = []; s.sair('Turnos', M.lutaDoMapa(15, g.grupo, 'mina')); }""")
        a.cena('Turnos')
        a.quieto()
        luta = m.salvo()['luta']['solta']
        assert luta['mais'] == 5 and luta['visita']['i'] > 0 and a.pg.evaluate("cena('Turnos').luta.inimigos") == luta['grupo'], luta
        m.falhar('cair', '/api/jogo/atos', vezes=2, ato='vencer')
        a.pg.evaluate("() => { acelerar(8); autoTurnos(); const s = cena('Turnos'); s.inimigos.forEach((u) => { u.vida = 1; }); }")
        a.resultado(20000)
        a.quieto(20000)
        assert m.premios() == 1 and m.vencidas() == 1 and 'luta' not in m.salvo() and m.salvo()['infesta'] == 'ligada'
        m.fechar()

    def infesta_outro(p, pasta):
        """O outro aparelho recebe a Infestação começada e entrar na Montanha nele não a começa de novo."""
        m, a = na_infestacao(p, pasta)
        a.pg.evaluate(MONTANHA)
        a.cena('Cidade')
        a.quieto()
        b = m.aparelho()
        b.entrar()
        b.entrou()
        assert b.meu()['infesta'] == 'ligada' == m.salvo()['infesta'] and b.meu()['xp'] == m.salvo()['xp']
        b.pg.evaluate(MONTANHA)
        b.cena('Cidade')
        b.quieto()
        assert comecos(m) == 1
        m.fechar()

    def abrir_historia(p, pasta):
        m, a = com_conta(p, pasta)
        a.ir('Vila')
        a.pg.evaluate("() => { const s = cena('Vila'); jogo.scene.stop('Vila'); jogo.scene.start('Titulo'); }")
        a.cena('Titulo')
        a.pg.evaluate("async () => { const I = await import('/jogar/js/interface.js'); I.trocarCena(cena('Titulo'), 'Turnos'); }")
        a.cena('Turnos')
        a.quieto()
        return m, a

    def historia_derrota(p, pasta):
        """A luta da história perdida e tentada de novo."""
        m, a = abrir_historia(p, pasta)
        a.pg.evaluate("() => { const s = cena('Turnos'); for (const h of s.herois) { h.vida = 0; h.vivo = false; } s.fim = false; s.encerrar(); }")
        a.pg.wait_for_timeout(700)
        a.quieto()
        assert 'luta' not in m.salvo()
        a.clicar(460, 430)  # Tentar de novo
        a.cena('Turnos')
        a.quieto()
        a.pg.wait_for_timeout(300)
        assert m.salvo()['luta'] and a.meu()['vida'] == m.salvo()['vida']
        m.fechar()

    def historia_e_retomada(p, pasta):
        """A luta da história com o jogo fechado no meio: retoma, vence e a fase avança."""
        m, a = abrir_historia(p, pasta)
        a.pg.close()
        a.abrir()
        a.quieto()
        a.clicar(640, 440)  # Continuar
        a.cena('Turnos')
        # monstros mais fracos: a luta inteira não é o assunto, e a parte tem de caber no tempo
        a.pg.evaluate("() => { for (const e of cena('Turnos').inimigos) e.vida = Math.ceil(e.vida / 4); acelerar(8); autoTurnos(); }")
        a.resultado()
        assert m.premios() == 1 and m.salvo()['etapa'] == 3 and a.meu()['etapa'] == 3
        m.fechar()

    def emboscada_e_fuga(p, pasta):
        """A emboscada é conferida pela região; fugir guarda como os heróis saíram; a retomada dela também passa."""
        m, a = com_conta(p, pasta)
        a.mapa()
        a.pg.evaluate("""async () => { const M = await import('/jogar/js/cenas/mapa.js'), s = cena('Mapa');
            const r = s.abertas.find((x) => x.terra.contains(s.passeio.x, s.passeio.y)).id; s.sair('Turnos', M.lutaDaEmboscada(['green-slime', 'green-slime'], r)); }""")
        a.cena('Turnos')
        a.quieto()
        a.pg.close()
        a.abrir()
        a.quieto()
        a.clicar(640, 440)
        a.cena('Turnos')
        a.quieto()
        a.pg.wait_for_function("() => cena('Turnos').extras.bFugir.visible")
        a.clicar(976, 50)
        a.cena('Mapa')
        a.quieto()
        assert 'luta' not in m.salvo() and a.meu()['vida'] == m.salvo()['vida']
        m.fechar()

    def sem_conta(p, pasta):
        """Sem conta: joga como antes, e nenhum pedido de conta sai do aparelho."""
        m = Mundo(p, pasta)
        a = m.aparelho(forte())
        a.clicar(640, 440)  # Continuar
        a.cena('Mapa')
        a.pg.wait_for_timeout(300)
        a.lutar()
        a.resultado()
        a.js('P.comprarPocao("pocao-vida");')
        a.pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        a.pg.wait_for_timeout(600)
        sairam = [r for _, r, _ in m.pedidos if r.startswith(ROTAS_DE_CONTA)]
        assert not sairam, sairam
        assert a.pg.evaluate(f"localStorage.getItem('{CHAVE_LOCAL}') && !localStorage.getItem('{CHAVE_CONTA}') && !localStorage.getItem('forja-conta')")
        m.fechar()

    def telas(p, pasta, largura, altura):
        """Todas as telas da conta num tamanho, e com o teclado aberto (altura que sobra)."""
        m = Mundo(p, pasta)
        m.conta('Guardiao_da_Forj')
        a = m.aparelho(forte(), viewport={'width': largura, 'height': altura}, has_touch=True, device_scale_factor=1)
        nome = f'conta-{largura}x{altura}'

        def jogo_xy(x, y):
            q = a.pg.evaluate("(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.x, r.y, r.width]; })()")
            a.clicar(q[0] + x * q[2] / 1280, q[1] + y * q[2] / 1280)

        def foto(qual):
            a.pg.wait_for_timeout(120)
            a.foto(f'{nome}-{qual}')
            largo = a.pg.evaluate("[...document.querySelectorAll('.conta')].some((c) => c.scrollWidth > c.clientWidth + 1)")
            assert not largo, f'{qual}: passou da largura'
            pequeno = a.pg.evaluate("""[...document.querySelectorAll('.conta input:not([type=checkbox]), .conta select')].filter((e) => parseFloat(getComputedStyle(e).fontSize) < 16).length""")
            assert not pequeno, f'{qual}: letra menor que 16 px'

        foto('titulo')
        jogo_xy(295, 50)
        foto('criar')
        if altura < 500:  # o que sobra com o teclado: o campo em uso e o botão têm de ser alcançáveis
            a.pg.set_viewport_size({'width': largura, 'height': 190})
            a.pg.focus('.conta input[name=apelido]')
            a.pg.wait_for_timeout(500)
            foto('criar-teclado')
            assert a.pg.evaluate("(() => { const r = document.activeElement.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; })()")
            a.pg.locator('.conta button[type=submit]').scroll_into_view_if_needed()
            assert a.pg.evaluate("(() => { const r = document.querySelector('.conta button[type=submit]').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; })()")
            a.pg.set_viewport_size({'width': largura, 'height': altura})
        a.botao('Voltar')
        jogo_xy(100, 50)
        foto('entrar')
        a.pg.fill('.conta input[name=email]', 'brasa@exemplo.com')
        a.pg.fill('.conta input[name=senha]', SENHA)
        a.pg.click('.conta button[type=submit]')
        a.pg.wait_for_selector('text=Levar o progresso deste aparelho para a conta?')
        foto('levar')
        a.entrou(levar=True)
        foto('titulo-conta')
        jogo_xy(170, 50)
        a.pg.wait_for_selector('.conta .email')
        foto('minha-conta')
        a.pg.check('.conta input[name=ranking]')
        a.botao('Apagar conta')
        foto('apagar')
        a.botao('Voltar')
        a.pg.wait_for_selector('.conta .email')
        a.botao('Voltar')
        m.sql('UPDATE contas SET xp_ranking = 1234')
        jogo_xy(420, 50)
        a.pg.wait_for_selector('.conta tbody tr')
        foto('ranking')
        a.botao('Voltar')
        m.falhar('cair')
        a.js('P.comprarPocao("pocao-vida");')
        a.recado(FORA)
        foto('sem-rede')
        m.falhas.clear()
        a.quieto()
        site = a.contexto.new_page()
        for hash_, qual in (('#confirmar=', 'site-confirmar'), ('#senha=', 'site-senha'), ('#apagar=', 'site-apagar')):
            site.goto(f'{m.site}/conta.html{hash_}{"a" * 30}')
            site.reload()
            site.wait_for_selector('form', state='visible')
            site.screenshot(path=str(m.pasta / f'{nome}-{qual}.png'))
        site.click('button[type=submit]')
        site.wait_for_selector('text=Link vencido ou já usado')
        for pagina in ('termos', 'privacidade'):
            site.goto(f'{m.site}/{pagina}.html')
            site.screenshot(path=str(m.pasta / f'{nome}-site-{pagina}.png'))
        site.close()
        m.fechar()

    # ---- resposta atrasada, duas abas e saída ----
    def local(a):
        """O salvo sem conta, byte a byte (a chave de hoje e as antigas)."""
        return a.pg.evaluate("k => JSON.stringify(k.map((c) => localStorage.getItem(c)))", [T.SALVO, T.SALVO_V5, T.SALVO_V4, T.SALVO_V3, T.SALVO_ANTIGO])

    def intacto(m, a, antes):
        m.solta.set()
        a.pg.wait_for_timeout(1500)
        assert local(a) == antes, 'a resposta atrasada gravou no jogo sem conta'

    def voo_sair(p, pasta):
        """Sair com a resposta de abrir presa, e depois com o envio preso: nada chega ao jogo sem conta."""
        m, a = com_conta(p, pasta)
        a.js('P.comprarPocao("pocao-vida");')
        a.quieto()
        antes = local(a)
        m.falhar('prender', '/api/jogo/abrir', vezes=1)
        a.pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        m.esperar_preso(a.pg)
        a.js('await C.sair();')
        intacto(m, a, antes)
        assert a.js(f"return [C.apelido(), P.gancho.conta, localStorage.getItem('{CHAVE_CONTA}')];") == [None, False, None]
        assert a.js('return P.jogo.pocoes["pocao-vida"];') == 0
        a.cena('Titulo')
        a.pg.wait_for_timeout(350)
        a.entrar()
        a.entrou()
        m.presos = 0
        m.solta.clear()
        m.falhar('prender', '/api/jogo/atos', vezes=1)
        a.js('P.comprarPocao("pocao-mana");')
        m.esperar_preso(a.pg)
        a.js('window.saindo = C.sair(); return 1;')  # espera o envio em andamento
        a.pg.wait_for_timeout(300)
        assert a.js('return C.apelido();') == 'Brasa'
        m.solta.set()
        a.js('await window.saindo;')
        intacto(m, a, antes)
        assert m.um('SELECT count(*) FROM sessoes') == 0 and m.salvo()['pocoes']['pocao-mana'] == 1
        m.fechar()

    def voo_trocar(p, pasta):
        """Entrar em outra conta com a resposta da primeira presa: ela não entra no jogo da segunda."""
        m, a = com_conta(p, pasta)
        m.conta('Cinza', 'cinza@exemplo.com')
        antes = local(a)
        m.falhar('prender', '/api/jogo/abrir', vezes=1)
        a.pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        m.esperar_preso(a.pg)
        a.js(f'await C.entrar("cinza@exemplo.com", "{SENHA}");')
        intacto(m, a, antes)
        a.pg.wait_for_selector('text=Levar o progresso deste aparelho para a conta?', timeout=8000)
        assert a.meu()['moedas'] != 500 and a.meu()['etapa'] != 2, 'o jogo da conta anterior entrou na nova'
        m.fechar()

    def voo_apagar(p, pasta):
        """Apagar a conta com a resposta de abrir presa: ela não grava no aparelho."""
        m, a = com_conta(p, pasta)
        a.js('P.comprarPocao("pocao-vida");')
        a.quieto()
        antes = local(a)
        m.falhar('prender', '/api/jogo/abrir', vezes=1)
        a.pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        m.esperar_preso(a.pg)
        a.js(f'await C.apagar("{SENHA}");')
        intacto(m, a, antes)
        assert m.um('SELECT count(*) FROM contas') == 0 and a.js('return [C.apelido(), P.jogo.pocoes["pocao-vida"]];') == [None, 0]
        m.fechar()

    def voo_do_zero(p, pasta):
        """"Começar do zero" com uma resposta presa e a conta apagada no meio: o jogo do aparelho não é trocado."""
        m = Mundo(p, pasta)
        m.conta()
        a = m.aparelho(forte())
        antes = local(a)
        a.entrar()
        a.pg.wait_for_selector('.conta.tela button:has-text("Levar")', timeout=8000)
        m.falhar('prender', '/api/jogo/abrir', vezes=1)
        a.pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        m.esperar_preso(a.pg)
        a.botao('Começar do zero')
        a.pg.wait_for_function("() => !document.querySelector('.conta.tela')")
        a.js(f'await C.apagar("{SENHA}");')
        intacto(m, a, antes)
        assert a.js(f"return localStorage.getItem('{CHAVE_CONTA}');") is None
        m.fechar()

    def pergunta_velha(p, pasta):
        """A pergunta de levar ficou aberta e outro aparelho levou o progresso: "Começar do zero" não apaga o que foi levado."""
        m = Mundo(p, pasta)
        m.conta()
        a = m.aparelho(forte())
        a.entrar()
        a.pg.wait_for_selector('.conta.tela button:has-text("Levar")', timeout=8000)
        b = m.aparelho(forte())
        b.entrar()
        b.entrou(levar=True)
        a.botao('Começar do zero')
        a.pg.wait_for_function("() => !document.querySelector('.conta')", timeout=8000)
        a.quieto()
        assert m.salvo()['moedas'] == 500 and m.salvo()['etapa'] == 2 and a.meu()['moedas'] == 500
        m.fechar()

    def fila_de(pg):
        e = json.loads(pg.evaluate("localStorage.getItem('forja-conta')"))
        return [o['ato'] for o in e['filas']['Brasa']['ops']]

    def duas_abas(a):
        """Uma segunda aba no mesmo navegador."""
        um = a.pg
        a.abrir()
        a.quieto()
        dois = a.pg
        a.pg = um
        return um, dois

    def abas_fila(p, pasta):
        """Prêmio pendente numa aba, ato na outra: os dois ficam na fila, em ordem, e a que sobra envia depois de a primeira fechar."""
        m, a = com_conta(p, pasta)
        um, dois = duas_abas(a)
        a.mapa()
        m.falhar('cair', '/api/jogo/atos', ato='vencer')
        a.lutar()
        a.recado(PREMIO)
        a.pg = dois
        a.js('P.comprarPocao("pocao-vida");')
        a.pg.wait_for_timeout(500)
        ordem = fila_de(dois)
        assert ordem[0] == 'vencer' and ordem[-1] == 'comprarPocao', ordem
        um.close()
        m.falhas.clear()
        a.quieto()
        # o prêmio pode trazer poção: o que se conta é o ato da segunda aba, uma vez
        assert m.premios() == 1 and m.um("SELECT count(*) FROM atos WHERE ato = 'comprarPocao'") == 1, (m.premios(), m.salvo()['pocoes'])
        assert m.salvo()['pocoes']['pocao-vida'] >= 1
        a.pg.wait_for_timeout(500)
        assert a.meu()['xp'] == m.salvo()['xp'] and a.js('return P.jogo.xp;') == m.salvo()['xp']
        m.fechar()

    def abas_progresso(p, pasta):
        """O que uma aba faz aparece na outra, sem aviso; e sair numa tira a outra da conta sem tocar no jogo sem conta."""
        m, a = com_conta(p, pasta)
        um, dois = duas_abas(a)
        antes = local(a)
        a.js('P.comprarPocao("pocao-vida");')
        dois.wait_for_function("async () => (await import('/jogar/js/progresso.js')).jogo.pocoes['pocao-vida'] === 1", timeout=8000)
        a.pg = dois
        a.js('P.comprarPocao("pocao-vida");')
        um.wait_for_function("async () => (await import('/jogar/js/progresso.js')).jogo.pocoes['pocao-vida'] === 2", timeout=8000)
        a.quieto()
        assert m.salvo()['pocoes']['pocao-vida'] == 2 and not a.pg.evaluate("!!document.querySelector('.conta')") and not um.evaluate("!!document.querySelector('.conta')")
        a.js('await C.sair();')
        um.wait_for_function("async () => !(await import('/jogar/js/conta.js')).apelido()", timeout=8000)
        a.pg = um
        assert a.js(f"return [P.gancho.conta, P.jogo.pocoes['pocao-vida'], localStorage.getItem('{CHAVE_CONTA}')];") == [False, 0, None]
        assert local(a) == antes, 'sair numa aba mexeu no jogo sem conta'
        m.fechar()

    def abas_outra_envia(p, pasta):
        """A aba que lutou não consegue enviar; a outra envia, e o resultado chega a quem lutou."""
        m, a = com_conta(p, pasta)
        um, dois = duas_abas(a)
        a.mapa()
        um.route('**/api/jogo/atos', lambda r: r.abort())
        a.lutar()
        a.resultado(18000)
        assert m.premios() == 1 and a.meu()['xp'] == m.salvo()['xp'] and a.meu()['moedas'] == m.salvo()['moedas']
        um.unroute('**/api/jogo/atos')
        a.erros.clear()
        m.fechar()

    def aba_parada(p, pasta):
        """Uma aba segura a trava de envio e não solta (aparelho que congelou a aba): a outra toma a trava e envia."""
        m, a = com_conta(p, pasta)
        # quem segura a trava pode ser qualquer aba; o teste segura na mesma, para caber no tempo
        a.pg.evaluate("() => { navigator.locks.request('forja-envio', () => new Promise(() => {})).catch(() => {}); return 1; }")
        a.js('P.comprarPocao("pocao-vida");')
        a.quieto(20000)
        assert m.salvo()['pocoes']['pocao-vida'] == 1
        m.fechar()

    def saida_recusada(p, pasta):
        """Sair com 503 ou 429: a conta segue aberta, com o aviso; o botão tenta de novo e aí sai."""
        m, a = com_conta(p, pasta)
        a.clicar(170, 50)
        a.pg.wait_for_selector('.conta .email')
        for modo, texto in (('503', 'O servidor está ocupado. Tente de novo.'), ('429', 'Muitos pedidos seguidos. Espere um pouco.')):
            m.falhar(modo, '/api/conta/sair', vezes=1)
            a.botao('Sair')
            a.pg.wait_for_selector(f'.conta .erro:text-is("{texto}")', timeout=8000)
            assert a.js('return C.apelido();') == 'Brasa' and m.um('SELECT count(*) FROM sessoes') == 1
        a.botao('Sair')
        a.pg.wait_for_function("() => !document.querySelector('.conta')")
        assert a.js('return C.apelido();') is None and m.um('SELECT count(*) FROM sessoes') == 0
        m.fechar()

    def saida_do_aviso(p, pasta):
        """O "Sair" do aviso de entrar também pede ao servidor, e só desliga com a resposta."""
        m, a = com_conta(p, pasta)
        cookies = a.contexto.cookies()
        m.sql('DELETE FROM sessoes')
        a.js('P.comprarPocao("pocao-vida");')
        a.recado('Entre na sua conta')
        m.falhar('503', '/api/conta/sair', vezes=1)
        a.botao('Sair')
        a.recado('O servidor está ocupado. Tente de novo.')
        assert cookies and a.js('return C.apelido();') == 'Brasa'
        a.botao('Tentar de novo')
        a.pg.wait_for_function("() => !document.querySelector('.conta')", timeout=8000)
        assert a.js('return C.apelido();') is None and not a.contexto.cookies()
        assert sum(r == '/api/conta/sair' for _, r, _ in m.pedidos) == 2
        m.fechar()

    def aparelho_cheio(p, pasta):
        """Sem espaço para guardar: "Continuar" mostra o que veio do servidor, e não o que estava guardado antes."""
        m, a = com_conta(p, pasta)
        a.pg.evaluate("() => { Storage.prototype.setItem = function () { throw new DOMException('cheio', 'QuotaExceededError'); }; }")
        a.mapa()
        a.lutar()
        a.resultado()
        a.ir('Titulo')
        a.pg.wait_for_timeout(500)
        assert m.premios() == 1 and a.js('P.continuar(); return [P.jogo.xp, P.jogo.moedas];') == [m.salvo()['xp'], m.salvo()['moedas']]
        m.fechar()

    # ---- textos aprovados: links, exclusão pelo site, trocar senha, termos novos ----
    def pagina(m, a, endereco):
        site = a.contexto.new_page()
        site.on('pageerror', lambda e: a.erros.append(str(e)))
        site.goto(endereco)
        return site

    def disse(site, texto):
        site.wait_for_selector(f'.retorno:text-is("{texto}")', timeout=8000)
        assert not site.evaluate("document.querySelector('.retorno').classList.contains('erro')")
        assert site.locator('form button, form input').evaluate_all('es => es.every((e) => e.hidden)')

    def links(p, pasta):
        """Cada link do e-mail diz que deu certo; a exclusão se pede pelo site, sem entrar; sem `#`, a página fica como era."""
        m = Mundo(p, pasta)
        a = m.aparelho()
        m.post('conta/criar', {'email': 'brasa@exemplo.com', 'senha': SENHA, 'apelido': 'Brasa', 'termos': '2', 'maior_de_13': True})
        site = pagina(m, a, m.link('confirmar'))
        site.fill('#senha', SENHA)
        site.click('button[type=submit]')
        disse(site, 'Conta confirmada')
        m.post('conta/esqueci', {'email': 'brasa@exemplo.com'})
        site.goto(m.link('senha'))
        site.reload()
        site.fill('#senha', NOVA_SENHA)
        site.click('button[type=submit]')
        disse(site, 'Senha trocada')
        site.goto(f'{m.site}/conta.html')
        site.reload()
        assert site.locator('form').is_hidden() and site.locator('h1').inner_text().lower() == 'a última forja'
        site.goto(f'{m.site}/conta.html#apagar-conta')
        assert site.locator('form h2').is_visible() and site.locator('form h2').text_content() == 'Apagar conta'
        assert site.locator('form label').text_content() == 'E-mail' and site.locator('form button').text_content() == 'Enviar link'
        assert site.get_attribute('#senha', 'type') == 'email' and site.get_attribute('#senha', 'autocomplete') == 'email'
        site.fill('#senha', 'brasa@exemplo.com')
        site.click('button[type=submit]')
        disse(site, 'Se houver uma conta com esse e-mail, o link chega em alguns minutos.')
        site.goto(m.link('apagar'))
        site.reload()
        assert site.locator('form h2').is_hidden() and site.get_attribute('#senha', 'type') == 'password'
        site.click('button[type=submit]')
        disse(site, 'Conta apagada')
        assert m.um('SELECT count(*) FROM contas') == 0
        for pg in ('index.html', 'termos.html', 'privacidade.html'):
            assert '#apagar-conta' not in (RAIZ / 'landing' / pg).read_text()
        site.close()
        m.fechar()

    def trocar_senha(p, pasta):
        """Trocar a senha pela tela da conta: a atual errada é recusada; com a certa, a conta segue aberta."""
        m, a = com_conta(p, pasta)
        a.clicar(170, 50)
        a.pg.wait_for_selector('.conta .email')
        a.botao('Trocar senha')
        assert a.pg.text_content('.conta h2') == 'Trocar senha'
        assert a.pg.locator('.conta label > span').all_inner_texts() == ['Senha atual', 'Nova senha']
        assert [a.pg.get_attribute(f'.conta input[name={n}]', 'autocomplete') for n in ('atual', 'nova')] == ['current-password', 'new-password']
        assert a.pg.locator('.conta form button').all_inner_texts() == ['Salvar', 'Voltar']
        a.pg.fill('.conta input[name=atual]', 'errada-errada')
        a.pg.fill('.conta input[name=nova]', NOVA_SENHA)
        a.botao('Salvar')
        a.pg.wait_for_selector('.conta .erro:text-is("Senha não confere")')
        a.pg.fill('.conta input[name=atual]', SENHA)
        a.botao('Salvar')
        a.pg.wait_for_selector('.conta .recado:text-is("Senha trocada")')
        assert a.pg.locator('.conta button').all_inner_texts() == ['Voltar']
        a.botao('Voltar')
        a.pg.wait_for_selector('.conta .email')
        a.botao('Sair')
        a.pg.wait_for_function("() => !document.querySelector('.conta')")
        a.cena('Titulo')
        a.pg.wait_for_timeout(350)
        a.entrar(senha=SENHA)
        a.pg.wait_for_selector('text=E-mail ou senha não conferem')
        a.pg.fill('.conta input[name=senha]', NOVA_SENHA)
        a.pg.click('.conta button[type=submit]')
        a.entrou()
        m.fechar()

    TITULO_TERMOS = '.conta h2:text-is("Os termos mudaram")'

    def velhos(m):
        m.sql("UPDATE contas SET termos_versao = '0'")

    def termos_novos(p, pasta):
        """Ao abrir e ao entrar, os termos novos seguram o jogo; "Sair" é a outra saída; vai a versão que o servidor informou."""
        m, a = com_conta(p, pasta)
        velhos(m)
        m.falhar('versao', '/api/conta', vezes=1)
        a.pg.reload()
        a.preparar()
        a.pg.wait_for_selector(TITULO_TERMOS)
        a.clicar(640, 440)  # o "Continuar" do jogo, por baixo, não recebe o toque
        a.pg.wait_for_timeout(300)
        a.cena('Titulo')
        assert a.pg.locator('.conta form button').all_inner_texts() == ['Continuar', 'Sair']
        a.botao('Continuar')
        a.pg.wait_for_selector('.conta .erro:text-is("Aceite os termos atuais")')
        a.pg.check('.conta input[name=termos]')
        a.botao('Continuar')
        a.pg.wait_for_timeout(700)
        assert json.loads([c for _, r, c in m.pedidos if r == '/api/conta/aceitar'][0]) == {'termos': '7'}
        assert a.pg.locator(TITULO_TERMOS).count() == 1 and m.um('SELECT termos_versao FROM contas') == '0'
        a.botao('Continuar')
        a.pg.wait_for_function("() => !document.querySelector('.conta')", timeout=8000)
        assert m.um('SELECT termos_versao FROM contas') == '2'
        velhos(m)
        a.pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        a.pg.wait_for_selector(TITULO_TERMOS)
        a.botao('Sair')
        a.pg.wait_for_function("() => !document.querySelector('.conta')", timeout=8000)
        assert a.js('return C.apelido();') is None and m.um('SELECT count(*) FROM sessoes') == 0
        a.cena('Titulo')
        a.pg.wait_for_timeout(350)
        a.entrar()
        a.pg.wait_for_selector(TITULO_TERMOS)
        m.fechar()

    def termos_na_luta(p, pasta):
        """Entrar no meio da luta: os termos esperam ela acabar."""
        m, a = com_conta(p, pasta)
        a.mapa()
        a.pg.evaluate("""async () => { const M = await import('/jogar/js/cenas/mapa.js'), s = cena('Mapa'), g = s.soltos[0];
            s.sair('Turnos', M.lutaDoMapa(g.i, g.grupo, g.regiao)); }""")
        a.cena('Turnos')
        a.quieto()
        velhos(m)
        a.js(f'await C.entrar("brasa@exemplo.com", "{SENHA}");')
        a.pg.wait_for_timeout(1500)
        assert a.pg.locator(TITULO_TERMOS).count() == 0, 'os termos cobriram a luta'
        a.cena('Turnos')
        a.pg.evaluate('() => { acelerar(8); autoTurnos(); }')
        a.pg.wait_for_selector(TITULO_TERMOS, timeout=14000)
        a.pg.check('.conta input[name=termos]')
        a.botao('Continuar')
        a.resultado()
        assert m.premios() == 1
        m.fechar()

    # ---- sair sem internet ----
    def guardado(a):
        return json.loads(a.pg.evaluate("localStorage.getItem('forja-conta')"))

    def premio_preso(m, a):
        """Luta vencida sem rede: o prêmio fica na fila, com o aviso na tela."""
        a.mapa()
        m.falhar('cair', '/api/')
        a.pg.evaluate("""async () => { const M = await import('/jogar/js/cenas/mapa.js'), s = cena('Mapa'), g = s.soltos[0];
            s.sair('Turnos', M.lutaDoMapa(g.i, g.grupo, g.regiao)); }""")

    def lutar_e_cair(m, a):
        a.mapa()
        m.falhar('cair', '/api/jogo/atos', ato='vencer')
        a.lutar()
        a.recado(PREMIO)

    def sem_rede_sair(m, a):
        m.falhar('cair')
        assert a.pg.locator('.conta.recado-cheio button').all_inner_texts() == ['Tentar de novo', 'Sair']
        a.botao('Sair')
        a.pg.wait_for_function("() => !document.querySelector('.conta')", timeout=8000)
        a.cena('Titulo')
        assert a.js('return [C.apelido(), P.gancho.conta];') == [None, False]
        assert guardado(a)['encerrar'] is True and m.um('SELECT count(*) FROM sessoes') == 1

    def sair_sem_rede(p, pasta):
        """Sair com o prêmio na fila e sem rede: fecha na hora, encerra a sessão quando a rede volta e paga uma vez ao entrar de novo."""
        m, a = com_conta(p, pasta)
        cookie = a.contexto.cookies()[0]
        lutar_e_cair(m, a)
        sem_rede_sair(m, a)
        assert [o['ato'] for o in guardado(a)['filas']['Brasa']['ops']][0] == 'vencer'
        m.falhas.clear()
        m.sessoes(0, a.pg)  # sozinho, na tentativa espaçada
        assert m.status_com(cookie) == 401 and m.premios() == 0
        a.pg.wait_for_timeout(350)
        a.entrar()
        a.entrou()
        assert m.premios() == 1 and m.vencidas() == 1 and a.meu()['xp'] == m.salvo()['xp']
        m.fechar()

    def sair_rede_muda(p, pasta):
        """A rede não cai nem responde: Sair não fica preso. O servidor já tinha pago o prêmio, e entrar de novo não paga outra vez."""
        m, a = com_conta(p, pasta)
        lutar_e_cair(m, a)
        m.falhas.clear()
        m.falhar('prender', '/api/jogo/atos')
        m.falhar('prender', '/api/conta/sair')
        t0 = time.monotonic()
        a.botao('Sair')
        a.pg.wait_for_function("() => !document.querySelector('.conta')", timeout=20000)
        levou = time.monotonic() - t0
        assert levou < 11, f'Sair levou {levou:.1f} s'
        assert a.js('return [C.apelido(), P.gancho.conta];') == [None, False]
        m.falhas.clear()
        m.solta.set()
        a.cena('Titulo')
        a.pg.wait_for_timeout(350)
        a.entrar()
        a.entrou()
        assert m.premios() == 1 and m.vencidas() == 1 and a.meu()['xp'] == m.salvo()['xp']
        assert not guardado(a)['filas']['Brasa']['ops'] and not guardado(a).get('encerrar')
        m.fechar()

    def sair_sem_rede_outra(p, pasta):
        """Depois de sair sem rede, outra conta entra: a pendente é encerrada antes, e nada da fila anterior vai para ela."""
        m, a = com_conta(p, pasta)
        m.conta('Cinza', 'cinza@exemplo.com')
        lutar_e_cair(m, a)
        sem_rede_sair(m, a)
        na_fila = [o['id'] for o in guardado(a)['filas']['Brasa']['ops']]
        m.falhas.clear()
        m.falhar('503', '/api/conta/sair')  # enquanto não encerra a antiga, não entra
        r = a.js(f'return await C.entrar("cinza@exemplo.com", "{SENHA}");')
        assert r['ok'] is False and a.js('return C.apelido();') is None
        assert not any(rota == '/api/conta/entrar' and b'cinza' in c for _, rota, c in m.pedidos)
        m.falhas.clear()
        del m.pedidos[:]
        a.js(f'await C.entrar("cinza@exemplo.com", "{SENHA}");')
        a.pg.wait_for_selector('text=Levar o progresso deste aparelho para a conta?', timeout=8000)
        assert m.um("SELECT count(*) FROM sessoes s JOIN contas c ON c.id = s.conta WHERE c.apelido = 'Brasa'") == 0
        assert m.premios() == 0 and not any(i.encode() in c for _, _, c in m.pedidos for i in na_fila), 'a fila vazou para a outra conta'
        assert [o['id'] for o in guardado(a)['filas']['Brasa']['ops']] == na_fila
        a.js('await C.sair();')
        a.cena('Titulo')
        a.pg.wait_for_timeout(350)
        a.entrar()
        a.entrou()
        assert m.premios() == 1 and m.vencidas() == 1
        m.fechar()

    def sair_atrasado(p, pasta):
        """Duas abas: a outra sai junto, nada usa a sessão antiga, e a resposta atrasada de sair não derruba quem entra depois."""
        m, a = com_conta(p, pasta)
        um, dois = duas_abas(a)
        a.clicar(170, 50)
        a.pg.wait_for_selector('.conta .email')
        m.falhar('cair', '/api/conta/sair')
        a.botao('Sair')
        a.pg.wait_for_function("() => !document.querySelector('.conta')", timeout=8000)
        dois.wait_for_function("async () => !(await import('/jogar/js/conta.js')).apelido()", timeout=8000)
        # com a saída pendente, o ranking não leva o cookie: não há a linha "Você"
        del m.cookies[:]
        a.pg = dois
        r = a.js("return (await C.api('ranking')).dados;")
        assert r.get('eu') is None and ('/api/ranking', False) in m.cookies and ('/api/ranking', True) not in m.cookies, (r, m.cookies)
        m.falhas.clear()
        m.falhar('prender', '/api/conta/sair', vezes=1)
        um.evaluate("window.dispatchEvent(new Event('online'))")
        m.esperar_preso(um)
        del m.pedidos[:]
        a.js(f'window.entrando = C.entrar("brasa@exemplo.com", "{SENHA}"); return 1;')
        a.pg.wait_for_timeout(1000)
        assert not any(r == '/api/conta/entrar' for _, r, _ in m.pedidos), 'entrou com um sair no ar'
        m.solta.set()
        assert a.js('return (await window.entrando).ok;')
        a.quieto()
        a.pg.wait_for_timeout(700)
        assert a.js("return (await fetch('/api/conta')).status;") == 200 and m.um('SELECT count(*) FROM sessoes') == 1
        assert a.js('return C.apelido();') == 'Brasa' and 'encerrar' not in guardado(a)
        m.fechar()

    def sair_e_reabrir(p, pasta):
        """Fechar e reabrir sem rede: dá para sair pelo aviso, a pendência fica, e ao abrir com rede a sessão é encerrada."""
        m, a = com_conta(p, pasta)
        cookie = a.contexto.cookies()[0]
        a.pg.close()
        m.falhar('cair')
        a.abrir()
        a.recado(FORA)
        sem_rede_sair(m, a)
        a.pg.close()
        a.abrir()
        a.pg.wait_for_timeout(500)
        assert a.js('return C.apelido();') is None and guardado(a)['encerrar'] is True
        a.pg.close()
        m.falhas.clear()
        a.abrir()
        m.sessoes(0, a.pg, 3000)  # ao abrir
        assert m.status_com(cookie) == 401
        a.pg.wait_for_timeout(300)
        assert 'encerrar' not in guardado(a)
        m.fechar()

    def trava_retomada(p, pasta):
        """A trava tomada é tomada de novo no meio do envio: nada de aviso de "Sem conexão"."""
        m, a = com_conta(p, pasta)
        # uma aba só, para caber no tempo: quem segura e toma a trava é o teste
        segurar = "(tomar) => { navigator.locks.request('forja-envio', { steal: tomar }, () => new Promise(() => {})).catch(() => {}); return 1; }"
        a.pg.evaluate(segurar, False)
        m.falhar('prender', '/api/jogo/atos', vezes=1)
        a.js('P.comprarPocao("pocao-vida");')
        for _ in range(100):  # o envio espera o prazo e toma a trava parada
            if m.presos:
                break
            a.pg.wait_for_timeout(200)
        assert m.presos
        a.pg.evaluate(segurar, True)
        a.pg.wait_for_timeout(800)
        assert a.pg.evaluate("document.querySelector('.conta.recado-cheio')?.textContent ?? null") is None, 'aviso falso'
        m.solta.set()
        a.quieto()
        assert m.salvo()['pocoes']['pocao-vida'] == 1
        m.fechar()

    def apagada_a_mao(p, pasta):
        """`forja-conta` apagada com o jogo aberto: sai da conta, encerra a sessão e não perde o ato."""
        m, a = com_conta(p, pasta)
        a.pg.evaluate("localStorage.removeItem('forja-conta')")
        a.js('P.comprarPocao("pocao-vida");')
        a.pg.wait_for_function("async () => !(await import('/jogar/js/conta.js')).apelido()", timeout=8000)
        m.sessoes(0, a.pg)
        assert [o['ato'] for o in guardado(a)['filas']['Brasa']['ops']] == ['comprarPocao']
        a.cena('Titulo')
        a.pg.wait_for_timeout(350)
        a.entrar()
        a.entrou()
        assert m.salvo()['pocoes']['pocao-vida'] == 1 and a.meu()['pocoes']['pocao-vida'] == 1
        m.fechar()

    def telas_novas(p, pasta, largura, altura):
        """Fotos das telas dos textos novos num tamanho."""
        m = Mundo(p, pasta)
        m.conta('Guardiao_da_Forj')
        a = m.aparelho(forte(), viewport={'width': largura, 'height': altura}, has_touch=True, device_scale_factor=1)
        nome = f'conta2-{largura}x{altura}'

        def foto(qual, pg=None):
            (pg or a.pg).wait_for_timeout(120)
            (pg or a.pg).screenshot(path=str(m.pasta / f'{nome}-{qual}.png'))
            assert not (pg or a.pg).evaluate("[...document.querySelectorAll('.conta, html')].some((c) => c.scrollWidth > c.clientWidth + 1)"), f'{qual}: passou da largura'

        def alcanca(seletor):
            a.pg.locator(seletor).last.scroll_into_view_if_needed()
            assert a.pg.locator(seletor).last.evaluate('(e) => { const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }')

        a.js(f'await C.entrar("brasa@exemplo.com", "{SENHA}");')
        a.pg.wait_for_selector('.conta.tela button:has-text("Levar")', timeout=8000)
        a.botao('Levar')
        a.pg.wait_for_function("() => !document.querySelector('.conta')", timeout=8000)
        a.quieto()
        a.pg.wait_for_timeout(350)
        q = a.pg.evaluate("(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.x, r.y, r.width]; })()")
        a.clicar(q[0] + 170 * q[2] / 1280, q[1] + 50 * q[2] / 1280)
        a.pg.wait_for_selector('.conta .email')
        foto('minha-conta')
        # o "Voltar" à vista sem rolar, com o "Trocar senha" junto
        assert a.pg.locator('.conta.tela button:has-text("Voltar")').evaluate('(e) => e.getBoundingClientRect().bottom <= innerHeight')
        a.botao('Trocar senha')
        foto('trocar-senha')
        alcanca('.conta form button')
        a.pg.fill('.conta input[name=atual]', SENHA)
        a.pg.fill('.conta input[name=nova]', NOVA_SENHA)
        a.botao('Salvar')
        a.pg.wait_for_selector('.conta .recado')
        foto('senha-trocada')
        a.botao('Voltar')
        a.pg.wait_for_selector('.conta .email')
        a.botao('Voltar')
        velhos(m)
        a.pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        a.pg.wait_for_selector(TITULO_TERMOS)
        a.botao('Continuar')
        foto('termos')
        alcanca('.conta form button')
        a.pg.check('.conta input[name=termos]')
        a.botao('Continuar')
        a.pg.wait_for_function("() => !document.querySelector('.conta')", timeout=8000)
        m.falhar('cair')
        a.js('P.comprarPocao("pocao-vida");')
        a.recado(FORA)
        foto('sem-rede-sair')
        alcanca('.conta.recado-cheio button')
        m.falhas.clear()
        a.quieto()
        site = a.contexto.new_page()
        site.goto(f'{m.site}/conta.html#apagar-conta')
        foto('site-apagar-conta', site)
        site.fill('#senha', 'brasa@exemplo.com')
        site.click('button[type=submit]')
        site.wait_for_selector('.retorno:text-is("Se houver uma conta com esse e-mail, o link chega em alguns minutos.")')
        foto('site-pedido', site)
        site.goto(m.link('apagar'))
        site.reload()
        site.click('button[type=submit]')
        site.wait_for_selector('.retorno:text-is("Conta apagada")')
        foto('site-apagada', site)
        site.close()
        m.fechar()

    CAIR = """(() => { const s = cena('Turnos'); s.proximo = () => {}; s.herois.forEach((h) => { h.vivo = false; h.vida = 0; }); s.esconder(); s.encerrar(); })()"""

    def entrar_na_luta(t, chave):
        t.mapa()
        t.pg.evaluate("(k) => { const m = cena('Mapa'), s = m.soltos.find((q) => q.i === k); m.trava = []; Object.assign(m.passeio, { x: s.x, y: s.y }); }", chave)
        t.cena('Turnos')
        t.quieto()

    def perder_para(t, chave):
        entrar_na_luta(t, chave)
        t.pg.evaluate(CAIR)
        t.pg.wait_for_timeout(900)
        t.pg.evaluate("delete cena('Turnos').proximo; 0")  # a cena é reaproveitada
        t.quieto()

    def capitao(p, pasta):
        """Com a conta: perde e o servidor cria o capitão; cai a internet no meio da revanche e o prêmio sobe uma vez só."""
        m, a = com_conta(p, pasta, xp=T.todos(6750))  # fortes: o time acorda com pouca vida e ainda vence o capitão
        perder_para(a, 0)
        assert [(c['n'], c['v']) for c in m.salvo()['capitaes']] == [(0, 1)] and a.meu()['capitaes'] == m.salvo()['capitaes'], m.salvo()['capitaes']
        entrar_na_luta(a, 0)
        assert a.pg.evaluate("cena('Turnos').luta.capitao") == {'v': 1, 'n': 0}
        m.falhar('cair', '/api/jogo/atos', ato='vencer')
        a.pg.evaluate('() => { acelerar(8); autoTurnos(); }')
        a.recado(PREMIO)
        assert m.premios() == 0 and len(m.salvo()['capitaes']) == 1
        m.falhas.clear()
        a.botao('Tentar de novo')
        a.resultado()
        assert m.premios() == 1 and m.salvo()['capitaes'] == [] and a.meu()['capitaes'] == [] and a.meu()['xp'] == m.salvo()['xp'] and a.meu()['moedas'] == m.salvo()['moedas']
        assert m.um('SELECT xp_ranking FROM contas') > 0
        m.fechar()

    def capitao_outro(p, pasta):
        """O capitão criado num aparelho aparece no outro, com a mesma força."""
        m, a = com_conta(p, pasta)
        perder_para(a, 1)
        b = m.aparelho()
        b.entrar()
        b.entrou()
        assert b.meu()['capitaes'] == m.salvo()['capitaes'] and [(c['n'], c['v']) for c in b.meu()['capitaes']] == [(1, 1)]
        entrar_na_luta(b, 1)
        assert b.pg.evaluate("cena('Turnos').luta.capitao") == {'v': 1, 'n': 1}
        m.fechar()

    def paladino(p, pasta, largura=1280, altura=720):
        """Quem leva para a conta um progresso com o Paladino o acha no outro aparelho, com a roupa dele, e a conta abre nas duas larguras."""
        veste = {'paladin': {'arma': {'id': 'espada-gasta', 'r': 'comum'}, 'corpo': {'id': 'paladin-corpo-5', 'r': 'comum'}}}
        m = Mundo(p, pasta)
        m.conta()
        tela = {'viewport': {'width': largura, 'height': altura}}
        a = m.aparelho(T.com_paladino(etapa=26, veste=veste), **tela)
        def toque(ap, x, y):  # no ponto do jogo, onde quer que o canvas esteja na tela
            box = ap.pg.locator('canvas').bounding_box()
            ap.pg.mouse.click(box['x'] + x * box['width'] / 1280, box['y'] + y * box['width'] / 1280)

        def entra(ap):
            toque(ap, 100, 50)
            ap.pg.fill('.conta input[name=email]', 'brasa@exemplo.com')
            ap.pg.fill('.conta input[name=senha]', SENHA)
            ap.pg.click('.conta button[type=submit]')

        entra(a)
        a.entrou(levar=True)
        s = m.salvo()
        assert 'paladin' in s['liberados'] and 'paladin' in s['grupo'] and s['veste']['paladin']['corpo']['id'] == 'paladin-corpo-5', s
        b = m.aparelho(**tela)
        entra(b)
        b.entrou()
        j = b.js('return P.jogo;')
        assert 'paladin' in j['grupo'] and j['veste']['paladin']['corpo']['id'] == 'paladin-corpo-5', j['grupo']
        b.ir('Grupo')
        b.pg.wait_for_timeout(700)
        toque(b, *b.pg.evaluate("(() => { const b = cena('Grupo').children.list.find((o) => o.list?.some((x) => x.text === '›')); return [b.x, b.y]; })()"))
        b.pg.wait_for_timeout(900)
        b.foto(f'pal-conta-grupo-{largura}')
        b.ir('Titulo')
        b.pg.wait_for_timeout(500)
        toque(b, 170, 50)
        b.pg.wait_for_selector('.conta .email')
        b.pg.wait_for_timeout(600)
        b.foto(f'pal-conta-{largura}')
        m.fechar()

    partes = {'conta-paladino': paladino, 'conta-paladino-844': partial(paladino, largura=844, altura=390), 'capitao-conta': capitao, 'capitao-conta-outro': capitao_outro, 'conta-criar': criar, 'conta-outro-aparelho': outro_aparelho, 'conta-premio-sem-rede': premio_sem_rede, 'conta-resposta-perdida': resposta_perdida,
              'conta-aba-fechada-gravado': partial(aba_fechada, modo='perder'), 'conta-aba-fechada-sem-gravar': partial(aba_fechada, modo='cair'),
              'conta-503': partial(ocupado, modo='503'), 'conta-429': partial(ocupado, modo='429'), 'conta-fora-da-luta': cai_fora_da_luta,
              'conta-meio-da-luta': meio_da_luta, 'conta-dois-aparelhos': dois_aparelhos, 'conta-dois-no-premio': dois_no_premio, 'conta-sessao': sessao,
              'conta-apagar-ranking': apagar_e_ranking, 'conta-apagada-em-outro': apagada_em_outro, 'conta-do-zero': do_zero, 'conta-atos': atos,
              'conta-salvo-antigo': salvo_antigo, 'posto-luta-conta': defesa, 'posto-tela-conta': posto_tela, 'posto-ronda-conta': posto_ronda, 'posto-tela-conta-rede': posto_tela_rede, 'posto-tela-conta-defesa': posto_tela_defesa, 'conta-chefe': chefe, 'conta-historia-retomada': historia_e_retomada, 'conta-emboscada-fuga': emboscada_e_fuga,
              'conta-sem-conta': sem_conta, 'conta-historia-derrota': historia_derrota,
              'conta-voo-sair': voo_sair, 'conta-voo-trocar': voo_trocar, 'conta-voo-apagar': voo_apagar, 'conta-voo-do-zero': voo_do_zero,
              'conta-pergunta-velha': pergunta_velha, 'conta-abas-fila': abas_fila, 'conta-abas-progresso': abas_progresso,
              'conta-abas-outra-envia': abas_outra_envia, 'conta-aba-parada': aba_parada, 'conta-saida-recusada': saida_recusada,
              'conta-saida-do-aviso': saida_do_aviso, 'conta-aparelho-cheio': aparelho_cheio,
              'conta-links': links, 'conta-trocar-senha': trocar_senha, 'conta-termos': termos_novos, 'conta-termos-na-luta': termos_na_luta,
              'conta-sair-sem-rede': sair_sem_rede, 'conta-sair-rede-muda': sair_rede_muda, 'conta-sair-sem-rede-outra': sair_sem_rede_outra, 'conta-sair-atrasado': sair_atrasado,
              'conta-sair-reabrir': sair_e_reabrir, 'conta-trava-retomada': trava_retomada, 'conta-apagada-a-mao': apagada_a_mao,
              'conta-telas-c': telas_c, 'conta-infesta': infesta, 'conta-montanha-sem-rede': montanha_sem_rede, 'conta-infesta-outro': infesta_outro}
    for w, h in ((667, 375), (844, 390), (1024, 768), (1280, 720)):
        partes[f'conta-telas-{w}'] = partial(telas, largura=w, altura=h)
        partes[f'conta-telas-novas-{w}'] = partial(telas_novas, largura=w, altura=h)

    def limpando(parte, p, pasta):
        try:
            return parte(p, pasta)
        finally:  # parte que falhou não deixa o serviço de pé
            while abertos:
                m = abertos.pop()
                m.solta.set()
                try:
                    os.killpg(m.servico.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):  # já morreu; no macOS, com o processo por recolher, vem o segundo
                    pass

    return {nome: partial(limpando, parte) for nome, parte in partes.items()}
