"""Joga a fase 1 no Chrome instalado, em partes curtas e independentes (o Chrome fecha sozinho em 30 s).

Uso: uv run --with playwright python jogo/testes/testar.py <pasta das telas> [parte ...]
A dificuldade se mede à parte: node jogo/testes/medir.mjs
Cada parte abre o próprio navegador com um progresso já montado; até 2 rodam ao mesmo tempo.
"""
import base64
import json
import re
import resource
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

import jornada_conta

JOGO = Path(__file__).resolve().parent.parent
GRUPO = ['warrior', 'mage', 'rogue', 'dwarf']
SALVO, SALVO_016, SALVO_V5, SALVO_V4, SALVO_V3, SALVO_ANTIGO = 'a-ultima-forja-7', 'a-ultima-forja-6', 'a-ultima-forja-5', 'a-ultima-forja-4', 'a-ultima-forja-3', 'a-ultima-forja'  # a 0.9.0 gravava na segunda, a 0.5.0 na terceira; até a 0.4.2, na quarta
LER_SALVO = f"localStorage.getItem('{SALVO}') ?? localStorage.getItem('{SALVO_016}') ?? localStorage.getItem('{SALVO_V5}') ?? localStorage.getItem('{SALVO_V4}') ?? localStorage.getItem('{SALVO_V3}') ?? localStorage.getItem('{SALVO_ANTIGO}')"

# Acelera o relógio de todas as cenas e oferece jogadores automáticos que usam as mesmas funções dos botões.
AJUDA = """
window.acelerar = (v) => { window.ritmo = v; };
window.ritmo = 1;
import('/js/dados.js').then((m) => { window.ataquesDe = m.ataquesDe; });
// sem elite nem emboscada ao acaso: quem testa troca o sorteio
import('/js/progresso.js').then((m) => { window.sorteio = m.sorteio; m.sorteio.elite = () => 1; m.sorteio.emboscada = () => 1; });
window.cena = (n) => jogo.scene.getScene(n);
window.ativa = (n) => jogo.scene.isActive(n);
window.pose = (u) => u.spr.texture.key.replace(/-parado-\\d+$/, ''); // o desenho na tela, sem o quadro do movimento de parado
window.naPose = (u, p) => { const k = u.spr.texture.key, mov = p === 'armar' || p === 'bater' ? 'golpe' : p; // a imagem solta, ou a folha com o trecho certo tocando
  return k === `${u.tex}-${p}` || (k === `folha-${u.tex}-${mov}` && u.spr.anims.currentAnim?.key === `folha-${u.tex}-${mov}-${p}`); };
setInterval(() => { if (!window.jogo?.scene) return;
  if (ritmo === null) return; // quem testa o 2x do próprio jogo solta o relógio
  for (const s of jogo.scene.scenes) { if (s.time) s.time.timeScale = ritmo; if (s.tweens) s.tweens.timeScale = ritmo; } }, 16);
window.autoTurnos = () => setInterval(() => { const s = cena('Turnos');
  if (!ativa('Turnos') || s.fim || !s.bs?.[0].visible) return;
  const u = s.ativo, vivos = s.vivos(false).sort((a, b) => a.vida - b.vida);
  s.bs[0].visible && s.mirar(window.ataquesDe(u.cls)[0]); s.aoEscolher?.(vivos[0]);
  s.escolherParte?.(['nucleo', 'cabeca', 'base'].find((p) => !s.alvo.fechadas.has(p)) ?? 'nucleo'); }, 20);
window.autoTatico = () => setInterval(() => { const s = cena('Tatico');
  if (!ativa('Tatico') || s.fim || s.ocupado) return;
  if (!s.sel) { const h = s.vivos(true).find((x) => !x.agiu); if (h) s.tocar(h.c, h.r); return; }
  const h = s.sel;
  const perigo = s.naMarca(h.c, h.r);
  if (s.alvos.length && !(perigo && !s.moveu)) { const a = s.alvos.sort((x, y) => x.vida - y.vida)[0]; s.tocar(a.c, a.r); return; }
  if (s.moveu) { s.tocar(h.c, h.r); return; }
  const d = (n, e) => Math.min(...[0, 1].slice(0, e.tam).flatMap((i) => [0, 1].slice(0, e.tam).map((j) => Math.abs(n.c - e.c - i) + Math.abs(n.r - e.r - j))));
  const nota = (n) => { const m = Math.min(...s.vivos(false).map((e) => d(n, e))); return (s.naMarca(n.c, n.r) ? -50 : 0) - Math.abs(m - h.alc) * 2 - n.d * .1; };
  const n = [...s.alcance.values()].reduce((a, b) => (nota(b) > nota(a) ? b : a));
  if (n.d) s.tocar(n.c, n.r); else s.gastar(h); }, 20);
0; // sem isto o Playwright chama a última função
"""


def todos(xp):
    "A experiência como fica salva: a de cada herói, aqui a mesma para os quatro; quem chega depois começa do zero."
    return {**dict.fromkeys(GRUPO, xp), 'priestess': 0, 'necromancer': 0, 'paladin': 0}


# O mesmo, com o jogo aberto.
POR_XP = "async (xp) => { const { jogo } = await import('/js/progresso.js'); for (const c in jogo.xp) jogo.xp[c] = xp; }"


ARMA_NO_BONECO, APOIO_NO_BONECO = (129, 524), (441, 524)  # as duas casas altas da mochila


class Servidor(ThreadingHTTPServer):
    request_queue_size = 128  # o padrão (5) recusa conexões quando o jogo pede quase cem artes de uma vez

    def handle_error(self, request, client_address):
        pass  # navegador que fecha no meio de um download


# A mesma política do nginx em forja.glamos.online: o que ela bloquear lá tem de falhar aqui.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
       "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


class Mudo(SimpleHTTPRequestHandler):
    faltando = []  # endereços que deram 404 (cada parte roda no próprio processo)

    derrubar = None  # endereço que cai no meio do caminho, como numa rede ruim
    lento = None  # endereço que demora 3 s

    def do_GET(self):
        if self.derrubar and self.path.startswith(self.derrubar):
            self.close_connection = True
            return self.connection.close()
        if self.lento and self.path == self.lento:
            time.sleep(3)
        super().do_GET()

    def send_error(self, code, *a, **k):
        self.faltando.append(self.path)
        super().send_error(code, *a, **k)

    def end_headers(self):
        self.send_header('Content-Security-Policy', CSP)
        super().end_headers()

    def log_message(self, *a):
        pass


# As missões dos moradores já entregues: quem não testa missão encontra cada um com a fala de sempre.
SEM_MISSOES = {'pessoas': {k: {'p': {}, 'feita': True} for k in ('horta', 'aco', 'carga', 'ronda', 'pintinho')}}


def salvo(**k):
    base = dict(missoes=SEM_MISSOES, versao=1, intro=True, grupo=GRUPO, xp=0, etapa=0, itens=[], armas={}, itemContado=True, fimContado=True, dificuldade='facil')  # fácil: os monstros com a vida e o ataque da tabela
    return json.dumps({**base, **k})


def leve(avaliar):
    """Acusa a linha que devolve o jogo inteiro ao Python: são gigabytes e uns 10 s, e o Chrome fecha perto dos 30 s. Termine a linha com `; 0`."""
    def chamar(js, *a):
        antes = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        r = avaliar(js, *a)
        assert resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - antes < 300 * 2 ** 20, f'resposta gigante em: {js[:120]}'  # no Mac, em bytes
        return r
    return chamar


class Tela:
    def __init__(self, p, pasta, progresso=None, **ctx):
        self.srv = Servidor(('127.0.0.1', 0), partial(Mudo, directory=str(JOGO)))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.nav = p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'])
        self.pg = self.nav.new_context(**{'viewport': {'width': 1280, 'height': 720}, **ctx}).new_page()
        self.pasta, self.erros = pasta, []
        self.pg.evaluate = leve(self.pg.evaluate)
        self.url = f'http://127.0.0.1:{self.srv.server_port}/'
        if progresso is not None:  # grava antes de abrir o jogo, numa página leve do mesmo endereço
            self.pg.goto(self.url + 'js/falas.js')
            self.pg.evaluate("([k, v]) => localStorage.setItem(k, v)", [SALVO if '"versao": 6' in progresso else SALVO_V5 if '"versao": 5' in progresso else SALVO_V4 if '"versao": 4' in progresso else SALVO_V3 if '"versao": 3' in progresso else SALVO_ANTIGO, progresso])
        self.pg.on('pageerror', lambda e: self.erros.append(str(e)))
        self.pg.on('console', lambda m: self.erros.append(f"{m.text} {m.location.get('url', '')}") if m.type == 'error' else None)
        # sair da página (outro endereço, recarregar) corta o que ainda vinha em segundo plano (vestido.js): isso não é falha
        cortado = lambda r: r.failure == 'net::ERR_ABORTED' and re.search(r'/img/vesti(r|do)/[\w-]+-(15|20|25|30)\.webp', r.url)
        self.pg.on('requestfailed', lambda r: cortado(r) or self.erros.append('falhou ' + r.url))
        self.pg.goto(self.url)
        self.preparar()

    def preparar(self):
        self.pg.evaluate(AJUDA)
        self.cena('Titulo')
        self.pg.wait_for_timeout(450)

    def cena(self, nome, ms=15000):
        self.pg.wait_for_function("n => window.jogo?.scene?.isActive(n) && !jogo.scene.getScene(n).saindo", arg=nome, timeout=ms)

    def ir(self, nome):
        # um respiro entre parar e abrir: na mesma volta do laço, reabrir a mesma cena a deixa sem câmera
        self.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
        self.pg.wait_for_timeout(80)
        self.pg.evaluate("n => { jogo.scene.start(n, {}); }", nome)
        self.cena(nome)

    def clicar(self, x, y, ms=120):
        self.pg.mouse.move(x, y)
        self.pg.wait_for_timeout(40)
        self.pg.mouse.down()
        self.pg.wait_for_timeout(40)
        self.pg.mouse.up()
        self.pg.wait_for_timeout(ms)

    def comando(self, qual, ms=350):
        """Toca num comando do leque de Turnos: `bs[0]`, `bPartes[1]`, `bVoltar`."""
        self.pg.wait_for_function(f"() => {{ const b = cena('Turnos').{qual}; return b.visible && b.alpha === 1; }}", timeout=5000)
        self.clicar(*self.pg.evaluate(f"[cena('Turnos').{qual}.x + 90, cena('Turnos').{qual}.y]"), ms)

    def monstro(self, i, ms=350):
        """Toca no monstro `i` de Turnos, onde a câmera o mostra."""
        self.pg.wait_for_timeout(350)
        self.clicar(*self.pg.evaluate("(i) => { const s = cena('Turnos'), v = s.cameras.main.worldView, z = s.cameras.main.zoom, u = s.inimigos[i]; return [(u.casa.x - v.x) * z, (u.casa.y - u.alt * 0.4 - v.y) * z]; }", i), ms)

    def fim_do_turno(self):
        """Toca em "Fim do turno" no Tatico; com herói sem agir, o primeiro toque só pergunta e o segundo encerra."""
        pendente = self.pg.evaluate("(() => { const s = cena('Tatico'); return s.vivos(true).some((h) => !h.agiu && !(h === s.sel && s.moveu && s.semAcao(h))); })()")
        if pendente:
            self.clicar(1140, 680, 0)
            assert self.pg.evaluate("cena('Tatico').bFim.list[1].text") == 'Encerrar mesmo assim?'
        self.clicar(1140, 680)

    def conversa(self):
        self.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
        for _ in range(20):
            if not self.pg.evaluate("jogo.scene.isActive('Dialogo')"):
                self.pg.wait_for_timeout(300)  # a vila só volta a aceitar toque depois de uma pausa curta
                return
            self.clicar(160, 690, 60)
        raise AssertionError('a conversa não terminou')

    def mutar(self):
        """Pelo botão do som: abre o painel, desliga tudo e fecha."""
        self.clicar(1230, 50)
        self.pg.wait_for_function("() => jogo.scene.isActive('Volumes')", timeout=5000)
        self.clicar(640, 240)
        self.clicar(860, 220, 200)
        self.pg.wait_for_function("() => !jogo.scene.isActive('Volumes') && !jogo.scene.getScenes(false).some((s) => jogo.scene.isPaused(s.scene.key))", timeout=5000)

    def foto(self, nome):
        self.pg.screenshot(path=str(self.pasta / f'{nome}.png'))

    def dados(self):
        return json.loads(self.pg.evaluate(LER_SALVO))

    def volumes(self):
        """Volume atual das músicas do mapa, da luta, do chefe e da forja."""
        return self.pg.evaluate("['misterio', 'luta', 'chefe', 'forja'].map((n) => { const f = jogo.sound.get('som-' + n); return f?.isPlaying ? f.volume : -1; })")

    def fechar(self):
        self.nav.close()
        self.srv.shutdown()
        # o navegador pede /favicon.ico na página leve onde o progresso é gravado; o jogo tem o ícone no index.html
        faltando = [f for f in Mudo.faltando if f != '/favicon.ico']
        erros = [e for e in self.erros if 'favicon.ico' not in e]
        Mudo.faltando.clear()
        assert not faltando and not erros, (faltando, erros[:5])


def comeco(p, pasta):
    """Título e introdução, só com cliques."""
    t = Tela(p, pasta)
    t.foto('01-titulo')
    t.clicar(640, 480)
    t.cena('Intro')
    t.pg.wait_for_timeout(700)
    t.foto('02-intro')
    assert t.volumes()[0] > 0, 'introdução sem música'
    for _ in range(6):
        t.clicar(500, 300, 200)
    t.cena('Vila')
    t.pg.wait_for_timeout(500)
    t.foto('03-vila')
    assert t.dados()['intro']
    t.fechar()


def celular(p, pasta):
    """No celular deitado: tela cheia no primeiro toque, fontes do site e a introdução inteira por toque."""
    t = Tela(p, pasta, viewport={'width': 844, 'height': 390}, has_touch=True, is_mobile=True, device_scale_factor=2)
    assert t.pg.evaluate("['Marcellus SC', 'Alegreya Sans'].every((f) => [...document.fonts].some((x) => x.family.includes(f) && x.status === 'loaded'))")

    def tocar(x, y):  # coordenadas do jogo (1280x720) para as da tela
        q = t.pg.evaluate("(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.x, r.y, r.width]; })()")
        t.pg.touchscreen.tap(q[0] + x * q[2] / 1280, q[1] + y * q[2] / 1280)
        t.pg.wait_for_timeout(260)
    t.foto('50-celular')
    tocar(640, 480)
    t.cena('Intro')
    assert t.pg.evaluate('!!document.fullscreenElement'), 'não entrou em tela cheia'
    t.pg.wait_for_timeout(600)
    for _ in range(6):
        tocar(500, 300)
    t.cena('Vila')
    t.pg.wait_for_timeout(500)
    t.foto('51-celular-vila')
    t.fechar()


def voltar(p, pasta):
    """Voltar ao jogo no iPhone: a altura vem zerada, às vezes sem novo aviso, e a tela não pode ficar cortada nem em pé nem deitada."""
    t = Tela(p, pasta, viewport={'width': 844, 'height': 390}, has_touch=True, is_mobile=True)
    lugar = "(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.top, r.bottom, r.width / r.height, r.width]; })()"
    mudar = "(h) => { Object.defineProperty(visualViewport, 'height', { value: h, configurable: true }); }"

    def inteira(alto, quando):
        r = t.pg.evaluate(lugar)
        assert r[0] >= 0 and r[1] <= alto + 1 and abs(r[2] - 16 / 9) < 0.02 and r[3] > 300, (quando, r)
    inteira(390, 'antes')
    t.pg.evaluate(mudar, 0)
    t.pg.evaluate("visualViewport.dispatchEvent(new Event('resize'))")
    t.pg.wait_for_timeout(300)
    t.foto('voltar-1-deitado')
    inteira(390, 'altura zero')
    t.pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    t.pg.wait_for_timeout(500)
    inteira(390, 'de volta')
    # tudo zerado, até a caixa do estilo.css, e nenhum aviso: a conferência de tempo em tempo acerta
    t.pg.wait_for_timeout(2600)  # passam as conferências da volta
    topo = t.pg.evaluate("""(() => { Object.defineProperty(window, 'innerHeight', { value: 0, configurable: true }); document.getElementById('jogo').style.height = '0px';
      jogo.scale.getParentBounds(); jogo.scale.refresh(); return document.querySelector('canvas').getBoundingClientRect().top; })()""")
    assert topo < -100, ('o teste não reproduziu o defeito', topo)
    t.pg.wait_for_timeout(2200)
    inteira(390, 'sem aviso')
    # em pé, ainda com a altura zerada
    t.pg.set_viewport_size({'width': 390, 'height': 844})
    t.pg.evaluate("window.dispatchEvent(new Event('orientationchange'))")
    t.pg.wait_for_timeout(1300)
    t.foto('voltar-2-em-pe')
    inteira(844, 'em pé')
    # a medida certa volta
    t.pg.set_viewport_size({'width': 844, 'height': 390})
    t.pg.evaluate(mudar, 370)
    t.pg.evaluate("visualViewport.dispatchEvent(new Event('resize'))")
    t.pg.wait_for_timeout(300)
    inteira(370, 'medida certa')
    t.fechar()


def aplicativo(p, pasta):
    """PWA: guarda tudo na primeira visita, abre com o servidor desligado e cabe na parte visível quando uma barra cobre a tela."""
    t = Tela(p, pasta, viewport={'width': 844, 'height': 390}, has_touch=True, is_mobile=True)
    app = t.pg.evaluate("fetch('manifest.json').then((r) => r.json())")
    for i in app['icons']:
        lado = t.pg.evaluate("(s) => new Promise((ok) => { const i = new Image(); i.onload = () => ok(`${i.naturalWidth}x${i.naturalHeight}`); i.onerror = () => ok('falhou'); i.src = s; })", i['src'])
        assert lado == i['sizes'], (i, lado)
    problemas = [e for e in t.pg.context.new_cdp_session(t.pg).send('Page.getInstallabilityErrors')['installabilityErrors'] if e['errorId'] != 'in-incognito']  # o teste roda anônimo
    assert not problemas, problemas
    usados = "[...new Set(performance.getEntriesByType('resource').map((r) => r.name))].length"
    t.pg.wait_for_function(f"async () => (await (await caches.open('forja-' + (await import('./js/versao.js')).VERSAO)).keys()).length >= {usados}", timeout=9000)
    # barra do navegador por cima: a parte visível fica menor que a janela
    t.pg.evaluate("Object.defineProperty(visualViewport, 'height', { value: 300, configurable: true }); visualViewport.dispatchEvent(new Event('resize'));")
    t.pg.wait_for_timeout(300)
    r = t.pg.evaluate("(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.top, r.bottom, r.width / r.height]; })()")
    assert r[0] >= 0 and r[1] <= 300 and abs(r[2] - 16 / 9) < 0.02, r
    t.srv.shutdown()
    t.srv.server_close()
    t.pg.reload()
    t.preparar()
    assert t.pg.evaluate("[...document.fonts].length") == 2, 'fontes sem internet'
    t.pg.touchscreen.tap(422, 260)
    t.cena('Intro')
    t.foto('52-sem-internet')
    t.nav.close()
    assert not Mudo.faltando, Mudo.faltando


def versoes(p, pasta):
    """Troca de versão com um arquivo que não baixa: a página nunca usa a cópia dele da versão anterior."""
    global JOGO
    with tempfile.TemporaryDirectory() as d:
        real, JOGO = JOGO, Path(d)
        for f in real.iterdir():
            if f.name != 'js':
                (JOGO / f.name).symlink_to(f)
        shutil.copytree(real / 'js', JOGO / 'js')
        combate, versao = JOGO / 'js/combate.js', JOGO / 'js/versao.js'
        novo = combate.read_text(), versao.read_text()
        combate.write_text(novo[0] + '\n// versao anterior\n')
        versao.write_text("export const VERSAO = '0.0.1';\n")
        t = Tela(p, pasta)
        guardada = lambda v: t.pg.wait_for_function("async (v) => (await (await (await caches.open('forja-estado')).match('estado'))?.json())?.completa === v", arg=v, timeout=9000)
        guardada('0.0.1')
        combate.write_text(novo[0])
        versao.write_text(novo[1])
        Mudo.derrubar = '/js/combate.js'
        # a página antiga ainda estava guardando arquivos quando a nova abriu: o fim disso não pode trazer a versão antiga de volta
        Mudo.lento = '/js/dados.js?lento'
        t.pg.evaluate("navigator.serviceWorker.ready.then((r) => r.active.postMessage({ versao: '0.0.1', lista: [location.origin + '/js/dados.js?lento'] }))")
        t.pg.wait_for_timeout(300)
        t.pg.reload()
        t.pg.wait_for_timeout(800)
        veio = t.pg.evaluate("fetch('js/combate.js').then((r) => r.text()).catch(() => 'falhou')")
        assert 'versao anterior' not in veio, 'misturou versões'
        t.pg.wait_for_timeout(3000)
        agora = t.pg.evaluate("caches.open('forja-estado').then((c) => c.match('estado')).then((r) => r.json())")
        assert agora['versao'] != '0.0.1', 'voltou para a versão anterior'
        Mudo.derrubar = None
        t.pg.reload()
        t.preparar()
        v = t.pg.evaluate("import('./js/versao.js').then((m) => m.VERSAO)")
        assert v != '0.0.1', v
        guardada(v)
        t.pg.wait_for_function("async () => !(await caches.keys()).includes('forja-0.0.1')", timeout=5000)  # a cópia anterior sai logo depois de a nova ficar completa
        t.srv.shutdown()
        t.srv.server_close()
        t.pg.reload()
        t.preparar()
        assert 'versao anterior' not in t.pg.evaluate("fetch('js/combate.js').then((r) => r.text())")
        t.nav.close()


def atualizar(p, pasta):
    """Jogo já aberto: ao voltar para ele com versão nova no servidor, recarrega no título e no mapa, e nunca na luta ou com a mesma versão."""
    global JOGO
    with tempfile.TemporaryDirectory() as d:
        real, JOGO = JOGO, Path(d)
        for f in real.iterdir():
            if f.name != 'js':
                (JOGO / f.name).symlink_to(f)
        shutil.copytree(real / 'js', JOGO / 'js')
        versao = JOGO / 'js/versao.js'
        t = Tela(p, pasta, salvo(etapa=1, xp=70))

        def voltar():
            t.pg.evaluate("window.aberta = true; document.dispatchEvent(new Event('visibilitychange')); 0")
            t.pg.wait_for_timeout(1200)
            return t.pg.evaluate("window.aberta !== true")  # recarregou?
        t.clicar(1150, 674, 900)  # botão da tela inicial, com a mesma versão: só marca o visto
        t.foto('53-versao-conferida')
        assert t.pg.evaluate("cena('Titulo').children.list.some((o) => o.type === 'Graphics' && o.visible && o.commandBuffer.length)")
        assert not voltar(), 'recarregou com a mesma versão'
        versao.write_text("export const VERSAO = '9.9.1';\n")
        t.ir('Turnos')
        assert not voltar(), 'recarregou no meio da luta'
        t.ir('Mapa')
        t.pg.evaluate("Object.assign(cena('Mapa').passeio, { x: 402, y: 1044 }); 0")
        assert voltar(), 'não atualizou no mapa'
        t.preparar()
        assert t.pg.evaluate("import('./js/versao.js').then((m) => m.VERSAO)") == '9.9.1' and t.dados()['mapa'] == [402, 1044], t.dados()['mapa']
        assert not t.pg.evaluate("caches.keys().then(async (k) => (await Promise.all(k.map(async (n) => (await (await caches.open(n)).keys()).map((r) => r.url)))).flat().some((u) => u.includes('?agora')))"), 'guardou a consulta'
        versao.write_text("export const VERSAO = '9.9.2';\n")
        assert voltar(), 'não atualizou no título'
        t.preparar()
        versao.write_text("export const VERSAO = '9.9.3';\n")
        t.pg.evaluate('window.aberta = true; 0')
        t.clicar(1150, 674, 1200)
        assert t.pg.evaluate('window.aberta !== true'), 'o botão não abriu a versão nova'
        t.preparar()
        assert t.pg.evaluate("import('./js/versao.js').then((m) => m.VERSAO)") == '9.9.3'
        t.fechar()


def companheiros(p, pasta):
    """Chama os três companheiros e entra na primeira luta, só com cliques."""
    t = Tela(p, pasta, salvo(grupo=['warrior']))
    t.clicar(640, 440)
    t.cena('Vila')
    t.pg.wait_for_timeout(400)
    t.clicar(640, 210)
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=5000)
    t.pg.wait_for_timeout(300)
    t.foto('04-dialogo')
    t.conversa()
    t.clicar(900, 370)
    t.conversa()
    t.clicar(600, 535)
    t.conversa()
    t.pg.wait_for_timeout(300)
    assert sorted(t.dados()['grupo']) == sorted(GRUPO), t.dados()
    t.foto('05-vila-grupo')
    t.clicar(1010, 190)
    t.conversa()
    t.cena('Turnos')
    t.fechar()


def sair_conversa(p, pasta):
    """Fechar a conversa não pode abri-la de novo, nem clicando em cima do personagem, nem pelo teclado."""
    for modo in ('clique', 'teclado'):
        t = Tela(p, pasta, salvo(grupo=['warrior']))
        t.ir('Vila')
        t.pg.wait_for_timeout(200)
        t.clicar(640, 210)
        t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=6000)
        t.pg.evaluate("window.aberturas = 0; cena('Dialogo').events.on('create', () => { aberturas += 1; }); 0")
        for _ in range(12):
            if modo == 'clique':
                t.clicar(640, 210, 60)
            else:
                t.pg.keyboard.press('Enter', delay=50)
                t.pg.wait_for_timeout(60)
        t.pg.wait_for_timeout(500)
        n = t.pg.evaluate("[aberturas, jogo.scene.isActive('Dialogo')]")
        assert n == [0, False], f'{modo}: a conversa reabriu {n}'
        t.fechar()


def turnos(p, pasta):
    """Botões da luta em turnos com o mouse, resultado e progresso salvo depois de recarregar."""
    t = Tela(p, pasta, salvo(etapa=1, xp=30))
    t.clicar(640, 440)
    t.cena('Mapa')
    t.ir('Turnos')
    t.pg.wait_for_function("() => jogo.scene.getScene('Turnos').bs?.[0].visible", timeout=5000)
    t.foto('06-turnos-menu')
    icones = t.pg.evaluate("jogo.scene.getScene('Turnos').bs.map((b) => b.list.at(-1).texture.key)")
    assert icones[:2] + icones[3:4] == ['luta-adaga', 'luta-perfuracao', 'luta-perfuracao'], icones
    t.comando('bs[0]')  # adaga: vai até o slime
    t.monstro(0)
    t.foto('06-turnos-partes')
    t.comando('bPartes[1]', 0)  # núcleo
    t.pg.wait_for_function("() => jogo.scene.getScene('Turnos').herois.find((u) => u.cls === 'rogue').spr.texture.key.startsWith('rogue-defend')", timeout=5000)
    t.pg.wait_for_timeout(260)
    t.foto('19-adaga')
    t.pg.wait_for_function("() => { const s = jogo.scene.getScene('Turnos'); return s.inimigos[0].vida < s.inimigos[0].max; }", timeout=3000)
    # com uma carga sobrando, o Ladino continua, e dá para testar também o arco
    t.pg.wait_for_function("() => { const s = jogo.scene.getScene('Turnos'); return s.ativo.cls === 'rogue' && s.ativo.cargas === 1 && s.bs[0].visible; }", timeout=5000)
    t.comando('bs[1]')
    t.foto('07-turnos-alvo')
    t.monstro(1)
    t.comando('bPartes[0]', 500)  # cabeça
    t.foto('08-turnos-golpe')
    assert t.volumes()[1] > 0, 'luta sem a música dela'
    t.mutar()
    assert t.pg.evaluate('jogo.sound.mute'), 'o botão de som não desligou'
    # ataque 1: nenhum herói cai por sorteio, porque quem cai não ganha a XP conferida no fim
    t.pg.evaluate("cena('Turnos').inimigos.forEach((e) => { e.vida = Math.min(e.vida, 25); e.atk = 1; }); acelerar(8); autoTurnos()")
    t.pg.wait_for_function("() => jogo.scene.isActive('Resultado') || jogo.scene.getScene('Turnos').fim", timeout=9000)
    t.cena('Resultado')
    t.pg.wait_for_timeout(500)
    t.foto('09-resultado')
    d = t.dados()
    assert (d['etapa'], d['xp']) == (2, todos(70)), d
    t.pg.reload()
    t.preparar()
    t.foto('10-titulo-continuar')
    assert t.pg.evaluate("import('/js/som.js').then((m) => m.mudo)"), 'a escolha de som não ficou salva'
    t.clicar(640, 440)
    t.cena('Mapa')
    assert t.dados()['etapa'] == 2
    assert t.pg.evaluate('jogo.sound.mute'), 'o som voltou sozinho depois de recarregar'
    t.fechar()


def chefe(p, pasta):
    """Luta tática até o fim, com fotos do movimento, da área marcada e do reforço."""
    t = Tela(p, pasta, salvo(etapa=3, xp=130, itens=['espada-aco'], armas={'warrior': 'espada-aco'}))
    t.ir('Tatico')
    t.pg.wait_for_timeout(600)
    t.clicar(240 + 64 * 2.5, 176 + 64 * 2.5)
    t.foto('11-tatico-mover')
    t.clicar(240 + 64 * 5.5, 176 + 64 * 3.5, 900)
    c, r = t.pg.evaluate("(() => { const u = jogo.scene.getScene('Tatico').todos[0]; return [u.c, u.r]; })()")
    assert (c, r) == (5, 3), (c, r)
    t.fim_do_turno()
    assert t.volumes()[2] > 0, 'chefe sem a música dele'
    t.pg.evaluate("acelerar(4)")
    t.pg.wait_for_function("() => jogo.scene.getScene('Tatico').marca && !jogo.scene.getScene('Tatico').ocupado", timeout=9000)
    t.foto('12-tatico-marca')
    t.pg.evaluate("acelerar(8); autoTatico()")
    t.pg.wait_for_function("() => { const s = jogo.scene.getScene('Tatico'); return s.reforcou && !s.ocupado || s.fim; }", timeout=9000)
    t.foto('13-tatico-reforco')
    t.pg.evaluate("(() => { const c = cena('Tatico').chefe; c.vida = Math.min(c.vida, 70); })()")  # sem isto, uma luta azarada passa do tempo do Chrome
    t.pg.wait_for_function("() => jogo.scene.getScene('Tatico').fim", timeout=9000)
    t.pg.wait_for_timeout(700)
    t.foto('14-tatico-fim')
    t.fechar()


def habilidades(p, pasta):
    """No chefe: a Chama fere o amigo que está na área, e a Martelada e a dos outros, de um alvo só, gastam MP."""
    t = Tela(p, pasta, salvo(etapa=3, xp=130))
    t.ir('Tatico')
    t.pg.wait_for_timeout(450)
    casa = lambda c, r: (240 + 64 * (c + .5), 176 + 64 * (r + .5))
    # chefe em (5,2); Guerreiro e Anão encostados nele, Mago a 3 casas
    t.pg.evaluate("""(() => { const s = cena('Tatico'), por = (u, c, r) => { u.c = c; u.r = r; const p = s.pe(u, c, r); u.spr.setPosition(p.x, p.y).setDepth(p.y); };
      por(s.chefe, 5, 2); const h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u])); por(h.warrior, 4, 3); por(h.dwarf, 5, 4); por(h.mage, 2, 2); por(h.rogue, 7, 4); window.h = h; })()""")
    vida = lambda: t.pg.evaluate("({ chefe: cena('Tatico').chefe.vida, ...Object.fromEntries(Object.entries(h).map(([k, u]) => [k, u.vida])), mp: Object.fromEntries(Object.entries(h).map(([k, u]) => [k, u.mp])) })")
    livre = lambda: t.pg.wait_for_function("() => !cena('Tatico').ocupado", timeout=6000)
    antes = vida()
    t.clicar(*casa(2, 2), 150)
    t.foto('20-hab-botao')
    t.clicar(640, 680)  # Magias
    t.clicar(120, 596)  # Chama
    t.clicar(*casa(4, 2), 150)
    t.foto('21-hab-area')
    t.clicar(510, 680, 100)
    livre()
    d = vida()
    assert d['chefe'] < antes['chefe'] and d['warrior'] < antes['warrior'], ('a chama tinha de ferir chefe e guerreiro', antes, d)
    assert d['rogue'] == antes['rogue'] and d['mage'] == antes['mage'], (antes, d)
    t.clicar(*casa(5, 4))
    t.clicar(640, 680)
    t.clicar(120, 596)  # Martelada
    t.foto('22-hab-martelada')
    t.clicar(*casa(5, 3), 100)
    livre()
    d2 = vida()
    assert d2['chefe'] < d['chefe'] and d2['warrior'] == d['warrior'] and d2['dwarf'] == d['dwarf'], (d, d2)
    t.clicar(*casa(4, 3))
    t.clicar(640, 680)
    t.clicar(120, 428)  # Golpe forte, a primeira das três
    t.clicar(*casa(5, 3), 100)
    livre()
    d3 = vida()
    assert d3['chefe'] < d2['chefe'] and d3['mp'] == {'warrior': 18, 'mage': 28, 'rogue': 28, 'dwarf': 18}, (d2, d3)  # nível 3, um uso de cada
    t.fechar()


def apoio(p, pasta):
    """No chefe: Provocar puxa o golpe e o fogo para o Guerreiro, Muralha protege os quatro por dois turnos, e a vida do chefe segue o nível."""
    t = Tela(p, pasta, salvo(etapa=3, xp=130))
    t.ir('Tatico')
    t.pg.wait_for_timeout(450)
    casa = lambda c, r: (240 + 64 * (c + .5), 176 + 64 * (r + .5))
    # chefe em (5,2), encostado no Guerreiro e no Anão; sem provocação ele bateria no Anão, que está mais fraco
    t.pg.evaluate("""(() => { const s = cena('Tatico'), por = (u, c, r) => { u.c = c; u.r = r; const p = s.pe(u, c, r); u.spr.setPosition(p.x, p.y).setDepth(p.y); };
      por(s.chefe, 5, 2); const h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u])); por(h.warrior, 4, 3); por(h.dwarf, 5, 4); por(h.mage, 0, 0); por(h.rogue, 0, 6); h.dwarf.vida = 40; window.h = h; })()""")
    vez = lambda: t.pg.wait_for_function("() => !cena('Tatico').ocupado", timeout=9000)
    t.clicar(*casa(4, 3), 150)
    t.foto('23-apoio-botoes')
    t.clicar(640, 680, 150)  # Magias
    t.clicar(120, 596, 150)  # Provocar
    t.foto('24-provocar-mira')
    t.clicar(510, 680, 700)
    vez()
    t.foto('25-provocado')
    assert t.pg.evaluate("[!!cena('Tatico').chefe.provocado, h.warrior.cargas, h.warrior.mp]") == [True, 0, 20]
    t.pg.evaluate('acelerar(3)')
    t.fim_do_turno()
    vez()
    d = t.pg.evaluate("(() => { const s = cena('Tatico'); return { g: h.warrior.vida < h.warrior.max, anao: h.dwarf.vida, marca: { tipo: s.marca.tipo, c: s.marca.c, r: s.marca.r, casas: s.marca.area.size }, prov: s.chefe.provocado }; })()")
    assert d == {'g': True, 'anao': 40, 'marca': {'tipo': 'fogo', 'c': 4, 'r': 3, 'casas': 9}, 'prov': None}, d
    t.pg.evaluate('acelerar(1)')
    t.clicar(*casa(4, 3), 150)
    t.clicar(640, 680, 150)
    t.clicar(120, 512, 150)  # Muralha
    t.foto('26-muralha-mira')
    t.clicar(510, 680, 700)
    vez()
    t.foto('27-muralha')
    turnos_de = "Object.values(h).map((u) => u.armadura?.turnos ?? 0)"
    assert t.pg.evaluate(turnos_de) == [2, 2, 2, 2]
    assert t.pg.evaluate("import('/js/dados.js').then((m) => m.danoEm(h.mage, 100))") == 60
    t.pg.evaluate("Object.values(h).forEach((u) => { u.vida = u.max = 900; }); acelerar(3)")
    for falta in (1, 0):
        t.fim_do_turno()
        vez()
        assert t.pg.evaluate(turnos_de) == [falta] * 4
    # liberação por nível e vida do chefe
    for xp, apoios, vida in ((0, [], 500), (60, ['muralha'], 500), (130, ['muralha', 'provocar'], 500), (330, ['muralha', 'provocar'], 600), (600, ['muralha', 'provocar'], 700)):
        t.pg.evaluate(POR_XP, xp)
        t.ir('Tatico')
        d = t.pg.evaluate("[cena('Tatico').todos.find((u) => u.cls === 'warrior').apoios.map((a) => a.id), cena('Tatico').chefe.max]")
        assert d == [apoios, vida], (xp, d)
    t.fechar()


def turnos_apoio(p, pasta):
    """Em turnos: Muralha e Provocar do Guerreiro, a Flecha dupla em dois alvos e a Martelada que espalha 15%."""
    t = Tela(p, pasta, salvo(versao=4, etapa=2, xp=130))
    t.ir('Turnos')
    t.pg.evaluate("""(() => { const s = window.S = cena('Turnos'); s.proximo = () => {}; window.h = Object.fromEntries(s.herois.map((u) => [u.cls, u]));
      s.todos.forEach((u) => { u.vida = u.max = 900; }); window.vez = (c) => { s.ativo = h[c]; h[c].cargas = h[c].cargasMax; s.menu(); }; })()""")
    t.pg.wait_for_timeout(900)
    n = t.pg.evaluate("S.inimigos.length")
    assert n > 1, n
    t.pg.evaluate("vez('warrior')")
    t.pg.wait_for_timeout(700)
    t.foto('60-turnos-guerreiro')
    ys = t.pg.evaluate("S.bs.filter((b) => b.visible).map((b) => b.y)")
    assert len(ys) == 4 and min(ys) > 100 and max(ys) < 690, ys
    mp = t.pg.evaluate("h.warrior.mp")
    t.comando('bs[3]')  # Magias
    t.comando('bMagias[1]', 1100)  # Muralha
    assert t.pg.evaluate("S.herois.map((u) => u.armadura?.turnos)") == [2] * 4
    assert t.pg.evaluate("import('/js/dados.js').then((m) => m.danoEm(h.mage, 100))") == 60
    t.pg.evaluate("S.inimigos.forEach((e) => { e.golpe = { id: 'chicote', alvo: h.mage }; }); vez('warrior')")
    t.comando('bs[3]')
    t.comando('bMagias[2]', 1100)  # Provocar
    assert t.pg.evaluate("S.inimigos.every((e) => e.golpe.alvo === h.warrior && e.provocado.por === h.warrior)")
    assert t.pg.evaluate("h.warrior.mp") == mp - 12
    t.foto('61-turnos-apoio')
    # a Muralha conta pelas vezes de quem a ergueu
    t.pg.evaluate("S.passarMuralha((por) => por === h.mage)")
    assert t.pg.evaluate("h.mage.armadura.turnos") == 2
    t.pg.evaluate("[1, 2].forEach(() => S.passarMuralha((por) => por === h.warrior))")
    assert t.pg.evaluate("S.herois.every((u) => !u.armadura)")
    # o monstro provocado bate em quem provocou e depois fica livre
    t.pg.evaluate("S.vezDoInimigo(S.inimigos[0])")
    t.pg.wait_for_function("() => !S.inimigos[0].provocado", timeout=6000)
    assert t.pg.evaluate("[h.warrior.vida < 900, h.mage.vida]") == [True, 900]
    t.pg.wait_for_timeout(700)
    # sem travar o sorteio: com ele fixo, dois números de dano na mesma hora ganham o mesmo nome no Phaser
    golpe = """async ([c, sos]) => { const d = await import('/js/dados.js'), s = S; s.inimigos.forEach((e, i) => { e.vivo = !sos || i === 0; e.vida = 900; e.fechadas.clear(); });
      await s.bater(h[c], [s.inimigos[0]], d.HEROIS[c].hab, 'nucleo'); return s.inimigos.map((e) => 900 - e.vida); }"""
    flecha = t.pg.evaluate(golpe, ['rogue', False])
    assert flecha[0] > 0 and sum(1 for x in flecha if x) == 2, flecha
    so = t.pg.evaluate(golpe, ['rogue', True])
    assert so[0] > 1.4 * flecha[0] and not any(so[1:]), (so, flecha)
    martelo = t.pg.evaluate(golpe, ['dwarf', False])
    assert all(0 < x < martelo[0] * 0.3 for x in martelo[1:]), martelo
    # no chefe, a segunda flecha vai para outro monstro ao alcance
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.etapa = 7; })")
    t.ir('Tatico')
    d = t.pg.evaluate("""async () => { const s = cena('Tatico'), u = s.vivos(true).find((x) => x.cls === 'rogue'); s.gastar = () => {}; s.ocupado = true; await s.chamar(); const outro = s.vivos(false).find((e) => e !== s.chefe);
      s.noAlcance = () => [s.chefe, outro]; s.sel = u; s.chefe.vida = outro.vida = 900; await s.usarHab([s.chefe]); return [900 - s.chefe.vida, 900 - outro.vida]; }""")
    assert all(x > 0 for x in d), d
    m = t.pg.evaluate("""async () => { const s = cena('Tatico'), u = s.vivos(true).find((x) => x.cls === 'dwarf'), g = s.vivos(true).find((x) => x.cls === 'warrior'), outro = s.vivos(false).find((e) => e !== s.chefe);
      u.c = s.chefe.c - 1; u.r = s.chefe.r; outro.c = u.c; outro.r = u.r + 1; g.c = u.c; g.r = u.r - 1; const antes = g.vida; s.sel = u; s.chefe.vida = outro.vida = 900;
      await s.usarHab([s.chefe]); return [900 - s.chefe.vida, 900 - outro.vida, antes - g.vida]; }""")
    assert m[0] > m[1] * 3 > 0 and m[2] == 0, m
    t.fechar()
    return f'flecha {flecha}, uma só {so}, martelada {martelo}, tático {d}'


def telas(p, pasta):
    """Ficha do grupo, troca de arma, fim da fase, derrota e registro estragado."""
    t = Tela(p, pasta, salvo(etapa=3, xp=130, itens=['espada-aco']))
    t.ir('Grupo')
    t.pg.wait_for_timeout(450)
    t.foto('15-grupo')
    # alcance do Mago e do Ladino por nível; os outros dois ficam em 1
    for xp, casas in ((0, 3), (130, 3), (330, 4), (600, 5)):
        t.pg.evaluate(POR_XP, xp)
        t.ir('Tatico')
        alc = t.pg.evaluate("Object.fromEntries(cena('Tatico').vivos(true).map((u) => [u.cls, u.alc]))")
        assert alc == {'warrior': 1, 'dwarf': 1, 'mage': casas, 'rogue': casas}, (xp, alc)
    t.ir('Vila')
    t.pg.wait_for_timeout(450)
    t.foto('16-vila-chefe')
    t.ir('Tatico')
    t.pg.evaluate("(() => { const s = jogo.scene.getScene('Tatico'); s.vivos(true).forEach((h) => { h.vivo = false; }); s.acabou(); })()")
    t.pg.wait_for_timeout(300)
    t.foto('17-derrota')
    t.clicar(820, 430, 700)  # "Continuar", ao lado de "Tentar de novo"
    t.cena('Cidade')
    for ruim in ('{estragado', '{"versao":1,"xp":-5,"etapa":99,"grupo":["x"],"armas":7}', 'null'):
        t.pg.evaluate("([ks, v]) => ks.forEach((k) => localStorage.setItem(k, v))", [[SALVO, SALVO_016, SALVO_V5, SALVO_V4, SALVO_V3, SALVO_ANTIGO], ruim])
        t.pg.reload()
        t.preparar()
    t.fechar()


def lugares(p, pasta):
    """Em cada etapa: fundo próprio, companheiros na fila e caminho livre a pé até os inimigos."""
    t = Tela(p, pasta, salvo())
    fundos = []
    for etapa in range(4):
        t.pg.evaluate("async (e) => { (await import('/js/progresso.js')).jogo.etapa = e; }", etapa)
        t.ir('Vila')
        t.pg.wait_for_timeout(450)
        x, y, f = t.pg.evaluate("(() => { const v = cena('Vila'); return [...v.lugar.saida, v.lugar.fundo]; })()")
        fundos.append(f)
        t.clicar(x, y - 55, 900)
        t.foto(f'3{etapa}-lugar')
        t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=5000)
        assert t.pg.evaluate("cena('Vila').passeio.seguindo.length") == 3
    assert len(set(fundos)) == 4, fundos
    t.fechar()


def mapa(p, pasta):
    """Mapa: anda clicando, luta com um slime solto sem avançar a história, volta ao ponto e entra num lugar."""
    t = Tela(p, pasta, salvo(etapa=1, xp=30))
    t.clicar(640, 440)
    t.cena('Mapa')
    t.pg.wait_for_timeout(500)
    t.foto('40-mapa')
    t.pg.evaluate("(() => { const m = cena('Mapa'), s = m.soltos[0]; m.passeio.destino = { get x() { return s.x; }, get y() { return s.y; } }; })()")
    t.cena('Turnos', 6000)
    assert t.dados()['mapa'], t.dados()
    t.pg.evaluate("acelerar(8); autoTurnos()")
    t.cena('Resultado', 9000)
    t.pg.evaluate("acelerar(1)")
    t.pg.wait_for_timeout(400)
    d = t.dados()
    assert (d['etapa'], d['xp']) == (1, todos(38)), d
    t.clicar(640, 640)
    t.cena('Mapa')
    t.pg.wait_for_timeout(500)
    n, dist = t.pg.evaluate("(() => { const m = cena('Mapa'); return [m.soltos.length, Math.hypot(m.passeio.x - 580, m.passeio.y - 1210)]; })()")
    assert n == 6 and dist < 200, (n, dist)
    t.foto('41-mapa-volta')
    # regiões fechadas não deixam passar
    assert t.pg.evaluate("[[566, 440], [1812, 960], [2987, 420]].some(([x, y]) => cena('Mapa').livre(x, y))") is False
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.soltos = []; const l = m.lugares[1]; m.passeio.destino = { x: l.x, y: l.y }; })()")
    t.cena('Vila', 6000)
    assert t.pg.evaluate("cena('Vila').n") == 1
    t.fechar()


def design(p, pasta):
    """Catálogo: abre as cinco páginas, equipa só o tronco (a cabeça e as pernas não mudam), tira, e abre um baú. Não mexe na cópia do jogo."""
    t = Tela(p, pasta)
    t.pg.goto(t.url + 'design.html#3')
    t.cena('Titulo')
    t.pg.wait_for_timeout(500)
    vestido = lambda: t.pg.evaluate("cena('Titulo').estado.boneco.camadas.map((i) => i.texture.key)")
    t.pg.evaluate("window.cena = (n) => jogo.scene.getScene(n); 0")
    antes = vestido()
    assert 'warrior-corpo-1' in antes, antes
    t.clicar(974, 145)  # aba Roupas: elmo, peitoral...
    t.clicar(732, 252)
    t.clicar(1130, 620, 400)
    t.foto('60-so-o-tronco')
    d = vestido()
    assert [k for k in d if k not in antes] == ['warrior-corpo-5'] and 'warrior-cabeca-1' in d, d
    t.clicar(1130, 620, 400)
    assert vestido() == antes
    for n in (1, 2, 4, 5):
        t.clicar(105 + (n - 1) * 156, 42, 500)
        t.cena('Titulo')
        t.pg.wait_for_timeout(300)
        t.foto(f'6{n}-design')
        if n == 4:
            t.clicar(490, 380, 2200)
            t.foto('66-bau-aberto')
    t.fechar()


def final(p, pasta):
    """Vitória no chefe leva ao resultado, à conversa final e à vila sem inimigos."""
    t = Tela(p, pasta, salvo(etapa=3, xp=130, fimContado=False))
    t.ir('Tatico')
    t.pg.evaluate("(() => { const s = jogo.scene.getScene('Tatico'); s.chefe.vivo = false; s.acabou(); })()")
    t.cena('Resultado')
    t.pg.wait_for_timeout(400)
    t.clicar(640, 640)
    t.cena('Vila')
    t.conversa()
    t.pg.wait_for_timeout(300)
    t.foto('18-fim')
    assert t.volumes()[3] > 0, 'fim sem a trilha da forja'
    d = t.dados()
    assert d['etapa'] == 4 and d['fimContado'], d
    t.fechar()


def salvo_antigo(p, pasta):
    """Quem jogou até a 0.2.0 mantém nível, armas e a arma escolhida, que viram itens comuns; item inventado some."""
    t = Tela(p, pasta, salvo(etapa=2, xp=130, itens=['espada-aco', 'martelo-ferro', 'x'], armas={'warrior': 'espada-aco'}))
    j = t.pg.evaluate("import('/js/progresso.js').then((m) => { m.salvar(); return m.jogo; })")
    assert (j['versao'], j['etapa'], j['xp']) == (6, 2, todos(130)), j
    assert j['veste']['warrior'] == {'arma': {'id': 'espada-aco', 'r': 'comum'}}, j
    assert j['veste']['rogue']['apoio'] == {'id': 'adaga-gasta', 'r': 'comum'}, j
    assert sorted(i['id'] for i in j['bolsa']) == ['espada-gasta', 'martelo-ferro', 'varinha-galho'], j
    assert j['abates'] == {}, j
    t.fechar()


def dificuldade(p, pasta):
    """Escolha no título: vale no jogo novo e no salvo, muda vida e ataque dos monstros, e o registro antigo fica intacto."""
    ler = f"JSON.parse(localStorage.getItem('{SALVO}'))"
    antigo = json.loads(salvo(versao=2, etapa=3, xp=130))
    del antigo['dificuldade']
    t = Tela(p, pasta, json.dumps(antigo))
    t.foto('d1-titulo-salvo')
    assert t.pg.evaluate(ler) is None
    for x, nome, k in ((640, 'padrao', 1.3), (796, 'dificil', 1.5), (484, 'facil', 1)):
        t.clicar(x, 640, 200)
        j = t.pg.evaluate(ler)
        assert (j['dificuldade'], j['xp'], j['etapa']) == (nome, todos(130), 3), j
        t.ir('Tatico')
        assert t.pg.evaluate("(() => { const c = cena('Tatico').chefe, i = cena('Tatico').vivos(false).find((e) => e !== c); return [c.max, c.atk]; })()") == t.pg.evaluate(f"import('/js/dados.js').then((m) => [Math.round(m.vidaDoChefe(3) * {k}), m.INIMIGOS['red-slime'].atk * {k}])"), nome
        t.ir('Titulo')
    assert json.loads(t.pg.evaluate("localStorage.getItem('a-ultima-forja')")) == antigo, 'mexeu no registro da versão antiga'
    t.fechar()
    t = Tela(p, pasta)
    t.foto('d2-titulo-novo')
    t.clicar(796, 600, 200)
    assert t.pg.evaluate(ler) is None, 'escolher não cria jogo salvo'
    t.clicar(640, 480, 600)
    assert t.pg.evaluate(ler)['dificuldade'] == 'dificil'
    t.ir('Turnos')
    r = t.pg.evaluate("import('/js/dados.js').then((m) => cena('Turnos').inimigos.map((e) => { const b = m.INIMIGOS[e.tex], l = m.ETAPAS[0].luta; return [e.max - Math.round(b.vida * (l.vida ?? 1) * 1.5), e.atk - b.atk * (l.atk ?? 1) * 1.5]; }))")
    assert r and all(abs(x) < 0.01 for par in r for x in par), r
    t.fechar()


def fraquezas(p, pasta):
    """Contagem de derrotados, fraqueza revelada a cada 10, bônus só no ponto certo, ponto forte e Dano Mestre."""
    t = Tela(p, pasta, salvo(versao=2, etapa=2, xp=130, abates={'green-slime': 29, 'blue-slime': 9, 'x': 5, 'red-slime': -1}))
    r = t.pg.evaluate("""import('/js/dados.js').then((m) => { const f = (n, ...a) => Math.round(m.rendimento({ 'green-slime': n, 'blue-slime': 30 }, ...a) * 1000) / 1000;
      return [f(9, 'green-slime', 'corte', 'nucleo'), f(10, 'green-slime', 'corte', 'nucleo'), f(10, 'green-slime', 'corte', 'cabeca'), f(10, 'green-slime', 'fogo', 'cabeca'),
        f(20, 'green-slime', 'fogo', 'cabeca'), f(30, 'green-slime', 'fogo', 'nucleo'), f(0, 'green-slime', 'impacto', 'base'), f(29, 'red-slime', 'corte'), f(30, 'red-slime', 'corte'), f(30, 'red-slime', 'fogo')]; })""")
    assert r == [1, 1.1, 1, 1, 1.2, 1.3, 0.7, 1, 1.05, 0.735], r
    t.ir('Turnos')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=5000)
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.mirar(ataquesDe('rogue')[1]); s.aoEscolher(s.inimigos[1]); })()")
    t.pg.wait_for_timeout(150)
    t.foto('80-fraquezas')
    t.pg.evaluate("cena('Turnos').menu(); cena('Turnos').inimigos.forEach((e) => { e.vida = 1; }); acelerar(8); autoTurnos()")
    t.cena('Resultado')
    t.pg.wait_for_timeout(500)
    t.foto('81-descobertas')
    assert t.dados()['abates'] == {'green-slime': 30, 'blue-slime': 11}, t.dados()
    t.fechar()


def mestre(p, pasta):
    """A última fraqueza da região dá o Dano Mestre, uma vez só, e ele aparece no resultado e na luta do chefe."""
    t = Tela(p, pasta, salvo(versao=2, etapa=2, xp=130))
    g = t.pg.evaluate("""import('/js/progresso.js').then((m) => { m.jogo.abates = { 'green-slime': 30, 'blue-slime': 29 }; const l = { xp: 0, solta: true, inimigos: ['blue-slime'] };
      const a = m.vencer(l), b = m.vencer(l); return [a.mestre, a.fraquezas, b.mestre, b.fraquezas]; })""")
    assert g == [1, [{'tex': 'blue-slime', 'fraco': 'corte'}], 0, []], g
    t.pg.evaluate("jogo.scene.start('Resultado', { lugar: 1, ganho: { xp: 0, herois: ['warrior', 'mage', 'rogue', 'dwarf'].map((cls) => ({ cls, vivo: true, antes: 130, depois: 130 })), item: null, pocao: 'pocao-vida', bau: null, mestre: 1, fraquezas: [{ tex: 'green-slime', fraco: 'perfuracao' }, { tex: 'blue-slime', fraco: 'corte' }] } }); 0")
    t.pg.wait_for_timeout(700)
    t.foto('82-dano-mestre')
    # com três regiões a conta dá 15.000000000000002: na tela, 15%, no resultado e no alto da luta do chefe
    t.pg.evaluate("jogo.scene.start('Resultado', { lugar: 1, ganho: { xp: 0, herois: [{ cls: 'warrior', vivo: true, antes: 130, depois: 130 }], item: null, pocao: null, bau: null, mestre: 3, fraquezas: [] } }); 0")
    t.pg.wait_for_timeout(700)
    escrito = lambda c: t.pg.evaluate("(c) => cena(c).children.list.map((o) => o.text ?? '').find((x) => x.startsWith('Dano Mestre'))", c)
    assert escrito('Resultado') == 'Dano Mestre\n+15%', escrito('Resultado')
    t.pg.evaluate("Promise.all([import('/js/progresso.js'), import('/js/dados.js')]).then(([m, d]) => { d.REGIOES.slice(0, 3).forEach((r) => r.monstros.forEach((x) => { m.jogo.abates[x] = 999; })); })")
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.etapa = 3; })")
    t.ir('Tatico')
    t.pg.wait_for_timeout(500)
    assert escrito('Tatico') == 'Dano Mestre +15%', escrito('Tatico')
    # com a Mina, a quarta, 20%
    assert t.pg.evaluate("Promise.all([import('/js/progresso.js'), import('/js/dados.js')]).then(([m, d]) => { d.REGIOES[3].monstros.forEach((x) => { m.jogo.abates[x] = 999; }); return [d.REGIOES.length, d.textoMestre(d.mestres(m.jogo.abates))]; })") == [7, '+20%']
    t.foto('83-mestre-no-chefe')
    t.fechar()


def golpes(p, pasta):
    """Cada golpe dos slimes e a resposta a ele: defesa, interrupção pelo núcleo, soltar o engolido, base que atrasa e parte que se fecha."""
    t = Tela(p, pasta, salvo(versao=2, etapa=1, xp=70))
    t.ir('Turnos')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=5000)
    t.pg.evaluate("""(() => { const s = window.S = cena('Turnos'); acelerar(3); s.proximo = () => {}; s.esconder(); window.h = Object.fromEntries(s.herois.map((u) => [u.cls, u]));
      for (const u of s.todos) u.vida = u.max = 900;
      window.sai = async (i, id, cls, defende) => { const e = s.inimigos[i], a = h[cls]; Object.assign(a, { vida: 900, acido: null, atordoado: false, defendendo: !!defende }); e.golpe = { id, alvo: a, erguido: id === 'martelo' };
        await s.executar(e, e.golpe); return { dano: 900 - a.vida, acido: !!a.acido, tonto: !!a.atordoado, defende: a.defendendo, preso: !!a.preso }; }; })()""")
    sai = lambda *a: t.pg.evaluate("(a) => sai(...a)", list(a))
    aberto, fechado = sai(0, 'acido', 'mage', False), sai(0, 'acido', 'mage', True)
    assert aberto['acido'] and not fechado['acido'] and fechado['dano'] < aberto['dano'], (aberto, fechado)
    d = sai(0, 'chicote', 'mage', True)
    assert not d['defende'] and d['dano'] >= 8, d  # derruba a defesa e entra cheio
    aberto, fechado = sai(1, 'martelo', 'warrior', False), sai(1, 'martelo', 'warrior', True)
    assert aberto['tonto'] and not fechado['tonto'] and fechado['dano'] < aberto['dano'], (aberto, fechado)
    # martelo: a primeira vez só ergue; o núcleo desfaz
    r = t.pg.evaluate("""(async () => { const e = S.inimigos[1]; e.fechadas.clear(); e.golpe = { id: 'martelo', alvo: h.mage }; const v = h.mage.vida; await S.executar(e, e.golpe);
      const ergueu = [e.golpe.erguido, !!e.arma, h.mage.vida === v]; await S.sentir(e, 'nucleo'); return [...ergueu, e.golpe, e.arma, e.fechadas.has('nucleo')]; })()""")
    assert r == [True, True, True, None, None, True], r
    # o martelo seguinte não se cancela e bate; depois dele, o núcleo volta a cancelar
    r = t.pg.evaluate("""(async () => { const e = S.inimigos[1], m = h.mage, erguer = async () => { e.fechadas.clear(); e.golpe = { id: 'martelo', alvo: m }; await S.executar(e, e.golpe); await S.sentir(e, 'nucleo'); };
      Object.assign(m, { vida: 900, defendendo: false }); await erguer(); const segue = [!!e.golpe?.erguido, !!e.arma, naPose(e, 'armar')]; await S.executar(e, e.golpe); const bateu = m.vida < 900 && m.atordoado;
      m.atordoado = false; await erguer(); return [...segue, bateu, e.golpe]; })()""")
    assert r == [True, True, True, True, None], r
    assert sai(1, 'engolir', 'rogue', False)['preso']
    r = t.pg.evaluate("""(async () => { const e = S.inimigos[1], livres = S.livres().length; e.fechadas.add('nucleo'); await S.sentir(e, 'nucleo'); const preso = !!h.rogue.preso;
      e.fechadas.clear(); await S.sentir(e, 'nucleo'); return [livres, preso, h.rogue.preso, e.dentro, Math.round(h.rogue.spr.x), h.rogue.casa.x]; })()""")
    assert r[:4] == [3, True, None, None] and r[4] == r[5], r  # núcleo fechado não solta; aberto, solta e devolve ao lugar
    r = t.pg.evaluate("""(async () => { const [a, b, c] = S.inimigos; S.fila = [a, b, c]; a.fechadas.clear(); await S.sentir(a, 'base'); const fila = S.fila.map((e) => S.inimigos.indexOf(e));
      S.fila = []; b.fechadas.clear(); await S.sentir(b, 'base'); await S.sentir(b, 'cabeca'); return [fila, b.atraso, b.tonto]; })()""")
    assert r == [[1, 2, 0], True, True], r
    # fusão: anunciada com os dois feridos, desfeita pelo núcleo de qualquer um, e completa se ninguém agir
    r = t.pg.evaluate("""(async () => { const [a, b, c] = S.inimigos; a.vida = b.vida = 300; for (const e of S.inimigos) { e.golpe = null; e.fechadas.clear(); }
      S.anunciar(a); const anunciou = a.golpe.id; await S.sentir(b, 'nucleo'); const desfez = a.golpe; S.anunciar(a); await S.executar(a, a.golpe);
      return [anunciou, desfez, a.vivo, b.vivo, b.vida, b.golpes.length, c.vivo]; })()""")
    assert r == ['fusao', None, False, True, 750, 4, True], r
    t.pg.wait_for_timeout(300)
    t.foto('84-fusao')
    # ácido queima no começo da vez; atordoado perde a vez
    r = t.pg.evaluate("""(async () => { let passou = 0; S.proximo = () => { passou += 1; }; const m = h.mage; Object.assign(m, { vida: 500, acido: { turnos: 1, dano: 5 }, atordoado: true, preso: null, defendendo: false });
      await S.vezDoHeroi(m); return [m.vida, m.acido, m.atordoado, passou]; })()""")
    assert r == [495, None, False, 1], r
    # só sobrou o engolido: o slime devolve
    r = t.pg.evaluate("""(async () => { const b = S.inimigos[1]; await sai(1, 'engolir', 'mage', false); for (const c of ['warrior', 'rogue', 'dwarf']) h[c].vivo = false;
      await S.encerrar(); return [!!h.mage.preso, !!b.dentro, S.fim]; })()""")
    assert r == [False, False, False], r
    t.fechar()


def aparar(p, pasta, janelas=False):
    """Tocar na hora do golpe anula dano e efeito e revida; tocar cedo ou não tocar, não. O anel fecha junto com o golpe.

    Em duas partes (`janelas`: o tempo de cada dificuldade), porque junto passa dos 30 s em que o Chrome se fecha."""
    t = Tela(p, pasta, salvo(versao=2, etapa=1, xp=70))
    t.ir('Turnos')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)
    t.pg.evaluate("""(() => { const s = window.S = cena('Turnos'); s.proximo = () => {}; s.esconder(); s.palco.focar(); window.h = Object.fromEntries(s.herois.map((u) => [u.cls, u]));
      for (const u of s.todos) u.vida = u.max = 900;
      window.golpe = async (i, id, cls, antes) => { const e = S.inimigos[i], a = h[cls]; Object.assign(a, { vida: 900, acido: null, atordoado: false, defendendo: false }); e.vida = 900; e.golpe = { id, alvo: a, erguido: id === 'martelo' };
        const t0 = S.time.now; let chegou = 0, valor = false, tocou = 0;
        Object.defineProperty(S, 'guarda', { configurable: true, get: () => valor, set: (v) => { if (valor && !v) chegou = S.time.now - t0; valor = v; } });
        if (antes !== null) { const olhar = () => { if (S.time.now - t0 >= CHEGA[id] - antes) { tocou = S.time.now - t0; S.input.emit('pointerdown'); S.events.off('update', olhar); } }; S.events.on('update', olhar); }
        await S.executar(e, e.golpe); return { dano: 900 - a.vida, revide: 900 - e.vida, acido: !!a.acido, tonto: !!a.atordoado, preso: !!a.preso, chegou, folga: chegou - tocou }; };
      window.CHEGA = { acido: 780, chicote: 520, martelo: 670, engolir: 830 }; })()""")
    golpe = lambda *a: t.pg.evaluate('(a) => golpe(...a)', list(a))
    for i, id, cls in () if janelas else ((0, 'acido', 'mage'), (0, 'chicote', 'rogue'), (1, 'martelo', 'dwarf'), (1, 'engolir', 'warrior')):
        r = golpe(i, id, cls, 110)
        assert r['dano'] == 0 and r['revide'] > 0 and not (r['acido'] or r['tonto'] or r['preso']), (id, r)
        print(id, 'chegou em', round(r['chegou']), 'ms')
    # o tempo para tocar encurta com a dificuldade; vale a folga medida, porque o quadro atrasa com a máquina ocupada
    for modo, janela in (('facil', 240), ('padrao', 180), ('dificil', 130)) if janelas else ():
        t.pg.evaluate("(d) => import('/js/progresso.js').then((m) => { m.jogo.dificuldade = d; })", modo)
        for antes, vale in ((janela + 30, False), (janela - 110, True)):
            for _ in range(4):
                r = golpe(0, 'acido', 'mage', antes)
                assert (r['dano'] == 0) == (r['folga'] <= janela), (modo, r)
                if (r['dano'] == 0) == vale: break
            else: raise AssertionError((modo, antes, r))
    if janelas:
        t.fechar()
        return
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.dificuldade = 'facil'; })")
    cedo = golpe(0, 'acido', 'mage', 600)
    assert cedo['dano'] > 0 and cedo['acido'] and not cedo['revide'], cedo
    nada = golpe(1, 'martelo', 'mage', None)
    assert nada['dano'] > 0 and nada['tonto'] and not nada['revide'], nada
    t.fechar()


def marcas(p, pasta):
    """No chefe, as três marcas no chão se revezam, e só fere quem ficou nelas."""
    t = Tela(p, pasta, salvo(etapa=3, xp=130))
    t.ir('Tatico')
    t.pg.wait_for_timeout(450)
    t.pg.evaluate("window.S = cena('Tatico'); S.ocupado = true; for (const u of S.todos) u.vida = u.max = 900; acelerar(2)")
    for n, tipo in enumerate(('fogo', 'punho', 'chuva', 'fogo')):
        r = t.pg.evaluate("(() => { S.marcar(); return [S.marca.tipo, S.marca.area.size, S.vivos(true).map((h) => S.naMarca(h.c, h.r))]; })()")
        assert r[0] == tipo and any(r[2]), r
        t.pg.wait_for_timeout(80)
        t.foto(f'85-marca-{n}-{tipo}')
        t.pg.evaluate("window.antes = S.vivos(true).map((h) => h.vida); window.dentro = S.vivos(true).map((h) => S.naMarca(h.c, h.r)); window.pronto = 0; S.cuspir().then(() => { window.pronto = 1; }); 0")
        t.pg.wait_for_timeout(230)
        t.foto(f'86-cai-{n}-{tipo}')
        t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
        assert t.pg.evaluate("S.vivos(true).every((h, i) => (h.vida < antes[i]) === dentro[i])"), tipo
    # os golpes de perto do chefe e do slime que chega depois
    t.pg.evaluate("window.pronto = 0; (async () => { const e = S.inimigo('green-slime', 4, 2, 1, 3); const g = S.todos.find((u) => u.cls === 'warrior'); g.vida = 900; await S.bater(e, g); window.v1 = g.vida; await S.bater(S.chefe, g); window.v2 = g.vida; window.pronto = 1; })(); 0")
    t.pg.wait_for_timeout(700)
    t.foto('87-chicote-tatico')
    t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
    assert t.pg.evaluate('v1 < 900 && v2 < v1 && !S.chefe.arma')
    t.fechar()


def mochila(p, pasta):
    """Mochila: equipa e tira por clique, arma sem Tirar, poção de vida com Usar desligado (herói cheio), páginas e a ida e volta pelo Grupo."""
    i = lambda id, r='comum': {'id': id, 'r': r}
    armas = {'warrior': 'espada-gasta', 'mage': 'cajado-galho', 'rogue': 'arco-simples', 'dwarf': 'martelo-pedra'}
    bolsa = [i('warrior-corpo-5', 'epico'), i('espada-aco', 'lendario'), i('warrior-cabeca-5'), i('mage-corpo-10', 'raro')] + [i('warrior-pes-5', 'raro')] * 20
    t = Tela(p, pasta, salvo(versao=2, etapa=1, veste={c: {'arma': i(a)} for c, a in armas.items()}, bolsa=bolsa, pocoes={'pocao-vida': 3, 'pocao-forca': 1}))
    t.ir('Mochila')
    t.pg.wait_for_timeout(450)
    botoes = lambda: t.pg.evaluate("cena('Mochila').ficha.list.filter((o) => o.rotular).length")
    camadas = lambda: t.pg.evaluate("cena('Mochila').boneco.camadas.map((i) => i.texture.key)")
    attrs = lambda: t.pg.evaluate("v => Promise.all([import('/js/dados.js'), import('/js/progresso.js')]).then(([d, p]) => d.atributos('warrior', 1, p.lerSalvo().veste.warrior).armadura)", None)
    assert t.pg.evaluate("Object.keys(cena('Mochila').boneco.casas).sort()") == ['amuleto', 'apoio', 'arma', 'cabeca', 'corpo', 'fivela', 'maos', 'pernas', 'pes']
    t.foto('70-mochila')
    t.clicar(1130, 628, 300)  # o primeiro da grade já vem na ficha
    d = t.dados()
    assert d['veste']['warrior']['corpo'] == i('warrior-corpo-5', 'epico') and i('warrior-corpo-5', 'epico') not in d['bolsa'], d
    assert attrs() == 9 and 'warrior-corpo-5' in camadas()
    t.foto('71-mochila-equipado')
    t.clicar(1130, 628)  # Tirar
    d = t.dados()
    assert 'corpo' not in d['veste']['warrior'] and d['bolsa'][0] == i('warrior-corpo-5', 'epico') and attrs() == 0, d
    t.clicar(*ARMA_NO_BONECO)
    assert botoes() == 0, 'arma vestida com botão'
    t.clicar(1010, 540)
    assert t.pg.evaluate("cena('Mochila').estado.pagina") == 1
    t.foto('72-mochila-pagina-2')
    t.clicar(1035, 145)  # aba Poções
    assert botoes() == 1 and t.pg.evaluate("cena('Mochila').ficha.list.find((o) => o.rotular).ligado") is False and t.pg.evaluate("cena('Mochila').lista().length") == 2
    t.clicar(732, 244)  # a de força não se usa fora da luta
    assert botoes() == 0
    t.foto('73-mochila-pocoes')
    t.pg.evaluate("() => { cena('Mochila').scene.start('Grupo', { de: 'Mapa' }); }")
    t.cena('Grupo')
    t.pg.wait_for_timeout(450)
    t.foto('74-grupo')
    t.clicar(485, 600)  # arma do Mago
    t.cena('Mochila')
    t.pg.wait_for_timeout(400)
    assert t.pg.evaluate("cena('Mochila').estado.cls") == 'mage'
    t.foto('75-mochila-mago')
    t.clicar(1170, 42)
    t.cena('Grupo')
    assert t.pg.evaluate("cena('Grupo').volta.de") == 'Mapa'
    t.fechar()


def baus(p, pasta):
    """Mapa: os 2 baús da vila na terra aberta, abrir um guarda o item uma vez só. Resultado: item, poção e baú juntos."""
    t = Tela(p, pasta, salvo(etapa=1, xp=30))
    t.ir('Mapa')
    lista = t.pg.evaluate("cena('Mapa').baus.map((b) => [b.n, b.tipo, b.aberto, cena('Mapa').livre(b.x, b.y)])")
    assert lista == [[n, k, False, True] for n, k in ((0, 'bau-madeira'), (2, 'bau-ferro'))], lista
    # começa ao lado do baú de ferro e anda até ele
    t.pg.evaluate("(() => { const m = cena('Mapa'), b = m.baus.find((q) => q.n === 2), e = m.passeio; m.soltos.forEach((s) => s.u.spr.setVisible(false)); m.soltos = []; e.x = b.x + 90; e.y = b.y + 30; e.lider.spr.setPosition(e.x, e.y); e.destino = { x: b.x, y: b.y }; })()")
    t.pg.wait_for_function("() => cena('Mapa').camada", timeout=4000)
    d = t.dados()
    assert d['baus'] == [2] and len(d['bolsa']) == 2 and d['bolsa'][0]['r'] != 'comum' and d['bolsa'][1]['id'] == 'varinha-galho', d
    onde = t.pg.evaluate("[cena('Mapa').passeio.x, cena('Mapa').passeio.y]")
    t.pg.wait_for_timeout(500)
    t.foto('70-bau-mapa-fechado')
    t.clicar(100, 400, 250)  # o toque no escuro não faz o grupo andar
    assert t.pg.evaluate("[cena('Mapa').passeio.x, cena('Mapa').passeio.y]") == onde
    t.clicar(640, 300, 2300)
    t.foto('71-bau-mapa-item')
    t.clicar(640, 650, 400)
    assert t.pg.evaluate("cena('Mapa').camada") is None
    t.foto('72-bau-mapa-aberto')
    t.ir('Mapa')
    t.pg.wait_for_timeout(500)
    d = t.dados()
    assert t.pg.evaluate("[cena('Mapa').baus.find((q) => q.n === 2).aberto, cena('Mapa').camada]") == [True, None] and d['baus'] == [2] and len(d['bolsa']) == 2, d
    # chegar com o dedo na tela e soltar em cima do baú grande não o abre; o toque seguinte abre
    t.pg.mouse.move(640, 300)
    t.pg.mouse.down()
    t.pg.evaluate("(() => { const m = cena('Mapa'), b = m.baus.find((q) => q.n === 0), e = m.passeio; m.soltos = []; m.segurando = false; e.x = b.x + 80; e.y = b.y + 30; e.lider.spr.setPosition(e.x, e.y); e.destino = { x: b.x, y: b.y }; })()")
    t.pg.wait_for_function("() => cena('Mapa').camada", timeout=4000)
    t.pg.mouse.up()
    t.pg.wait_for_timeout(500)
    fechado = "cena('Mapa').camada[1].list.some((o) => o.texture?.key === 'bau-madeira')"
    assert t.pg.evaluate(fechado), 'o baú abriu ao soltar o dedo'
    t.clicar(640, 300, 1600)
    assert not t.pg.evaluate(fechado), 'o baú não abriu no toque seguinte'
    # o pior caso de largura: três coisas e os nomes mais compridos
    t.pg.evaluate("""(() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop();
      setTimeout(() => jogo.scene.start('Resultado', { lugar: 1, ganho: { xp: 36, herois: ['warrior', 'mage', 'rogue', 'dwarf'].map((cls) => ({ cls, vivo: true, antes: 30, depois: 66 })),
        item: { id: 'rogue-pernas-10', r: 'epico' }, pocao: 'pocao-protecao', bau: { tipo: 'bau-forja', item: { id: 'rogue-maos-10', r: 'lendario' } } } }), 80); })()""")
    t.pg.wait_for_timeout(100)
    t.cena('Resultado')
    t.pg.wait_for_timeout(2100)
    t.foto('73-resultado-bau-fechado')
    t.clicar(860, 490, 2400)
    t.foto('74-resultado-bau-aberto')
    t.clicar(640, 640)
    t.cena('Mapa')
    # baú esquecido: o primeiro Continuar abre e mostra o item, o segundo sai
    t.pg.evaluate("""(() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop();
      setTimeout(() => jogo.scene.start('Resultado', { lugar: 1, ganho: { xp: 0, herois: [{ cls: 'warrior', vivo: true, antes: 30, depois: 30 }], bau: { tipo: 'bau-madeira', item: { id: 'espada-aco', r: 'comum' } } } }), 80); })()""")
    t.pg.wait_for_timeout(100)
    t.cena('Resultado')
    t.pg.wait_for_timeout(700)
    t.clicar(640, 640, 2400)
    assert t.pg.evaluate("[cena('Resultado')?.scene.isActive(), cena('Resultado')?.children.list.some((o) => o.text === 'Espada de aço')]") == [True, True], 'saiu sem abrir o baú'
    t.foto('74b-bau-esquecido')
    t.clicar(640, 640)
    t.cena('Mapa')
    t.fechar()


# onde cada baú fica: a posição na lista de mapa.json é o que o salvo guarda, e o tipo não muda
BAUS_TIPOS = ['bau-madeira', 'bau-madeira', 'bau-ferro', 'bau-forja', 'bau-madeira', 'bau-madeira', 'bau-ferro', 'bau-forja', 'bau-madeira', 'bau-madeira', 'bau-ferro', 'bau-forja']
BAUS_REGIOES = {'vila': [0, 2], 'floresta': [4, 7], 'ruinas': [8, 10], 'mina': [1, 6], 'montanha': [9], 'arcana': [11], 'vulcao': [3, 5]}
# onde os soldados dos Postos param (ramo eq-campos), até 75 px para cada lado: nenhum baú atrás nem na frente deles
PARADAS_DOS_SOLDADOS = [(712, 790), (566, 712), (779, 658), (575, 660), (665, 912), (765, 920), (915, 1165)]
# chão a pé, em quadros de 8 px, a partir do primeiro lugar: devolve os baús a que não se chega
SEM_CAMINHO = """(() => { const m = cena('Mapa'), P = 8, l = m.lugares[0], vistos = new Set(), fila = [[Math.round(l.x / P), Math.round(l.y / P)]];
  vistos.add(fila[0].join()); for (let i = 0; i < fila.length; i++) { const [a, b] = fila[i]; for (const [c, d] of [[a + 1, b], [a - 1, b], [a, b + 1], [a, b - 1]]) {
    if (!vistos.has(`${c},${d}`) && m.livre(c * P, d * P)) { vistos.add(`${c},${d}`); fila.push([c, d]); } } }
  return m.baus.filter((q) => !vistos.has(`${Math.round(q.x / P)},${Math.round(q.y / P)}`)).map((q) => q.n); })()"""
# o que as árvores cobrem do desenho do baú, pelos pixels dos dois; e a ordem na tela
COBERTURA = """(() => { const m = cena('Mapa'); return m.baus.map((b) => {
  const tela = document.createElement('canvas'); tela.width = tela.height = 80; const c = tela.getContext('2d'), ox = b.x - 40, oy = b.y - 50;
  const conta = () => c.getImageData(0, 0, 80, 80).data.filter((v, i) => i % 4 === 3 && v > 128).length;
  c.drawImage(b.im.texture.getSourceImage(), b.im.x - b.im.displayWidth / 2 - ox, b.im.y - b.im.displayHeight - oy, b.im.displayWidth, b.im.displayHeight);
  const todo = conta(); c.globalCompositeOperation = 'destination-out';
  for (const a of b.copas) c.drawImage(a.texture.getSourceImage(), a.frame.cutX, a.frame.cutY, a.width, a.height, a.x - ox, a.y - oy, a.width, a.height);
  return { n: b.n, coberto: 1 - conta() / todo, alt: b.im.displayHeight, atras: b.copas.every((a) => a.depth > b.im.y && b.im.depth < a.depth),
    fumaca: !!b.fumaca && b.copas.every((a) => b.fumaca.depth > a.depth), toque: b.toque && [b.toque.width, b.toque.height] }; }); })()"""


BAUS_ABERTOS = [0, 4, 8, 11]


def mapa_dos_baus(p, pasta):
    "Todas as regiões abertas, num salvo como o da 0.14.0 (versão 6, a posição na lista) com alguns baús já abertos."
    t = Tela(p, pasta, salvo(versao=6, etapa=16, xp=600, torre='caida', baus=BAUS_ABERTOS, fimContado=True, fim2Contado=True, fim3Contado=True, fim4Contado=True))
    t.ir('Mapa')
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.soltos.forEach((s) => s.u.spr.destroy()); m.soltos = []; })(); 0")
    return t


def baus_lugares(p, pasta):
    """Os 12 baús: região, distâncias, chão livre, caminho a pé, meio cobertos; o salvo da 0.14.0 mantém os abertos."""
    m = json.loads((JOGO / 'dados/mapa.json').read_text())
    dentro = lambda pts, x, y: sum((b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a for (a, b), (c, d) in zip(pts, pts[-1:] + pts)) % 2 == 1

    def ate_estrada(x, y):
        menor = 1e9
        for e in m['estradas']:
            for (ax, ay), (bx, by) in zip(e, e[1:]):
                vx, vy = bx - ax, by - ay
                k = max(0, min(1, ((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy)))
                menor = min(menor, ((x - ax - k * vx) ** 2 + (y - ay - k * vy) ** 2) ** .5)
        return menor

    coisas = m['lugares'] + [r['cidade'] for r in m['regioes'] if r.get('cidade')] + [[680, 548], [1575, 235], [2185, 228]] + [s['em'] for s in m['slimes']]
    assert [b['tipo'] for b in m['baus']] == BAUS_TIPOS and sorted(sum(BAUS_REGIOES.values(), [])) == list(range(12))
    for regiao, ns in BAUS_REGIOES.items():
        # a Floresta não tem duas vagas bem afastadas a 120 px de tudo: lá valem 90 px das coisas e 70 px da estrada
        perto, via = (90, 70) if regiao == 'floresta' else (120, 120)
        for n in ns:
            x, y = m['baus'][n]['em']
            assert [r['id'] for r in m['regioes'] if dentro(r['terra'], x, y)] == [regiao], (n, regiao)
            assert ate_estrada(x, y) > via and min((x - a) ** 2 + (y - b) ** 2 for a, b in coisas) > perto ** 2, (n, ate_estrada(x, y), min(((x - a) ** 2 + (y - b) ** 2) ** .5 for a, b in coisas))
            assert all(((x - m['baus'][o]['em'][0]) ** 2 + (y - m['baus'][o]['em'][1]) ** 2) ** .5 > 450 for o in ns if o != n), (n, regiao)
            # o desenho do baú (38 x 30, com a fumaça em cima) fora do lugar dos soldados
            assert not any(x + 19 > a - 100 and x - 19 < a + 100 and y + 9 > b - 66 and y - 45 < b + 4 for a, b in PARADAS_DOS_SOLDADOS), (n, 'soldados')
    assert sum(b['em'][0] < m['largura'] / 3 for b in m['baus']) <= 6  # não amontoa no terço esquerdo

    abertos = BAUS_ABERTOS
    t = mapa_dos_baus(p, pasta)
    vistos = t.pg.evaluate("cena('Mapa').baus.map((b) => [b.n, b.aberto, b.im.texture.key.endsWith('-aberto'), !!b.fumaca, !!b.toque, cena('Mapa').livre(b.x, b.y)])")
    assert vistos == [[n, n in abertos, n in abertos, n not in abertos, n not in abertos, True] for n in range(12)], vistos
    assert t.pg.evaluate(SEM_CAMINHO) == []
    for c in t.pg.evaluate(COBERTURA):
        assert .4 <= c['coberto'] <= .6 and abs(c['alt'] - (30 if c['n'] not in abertos else 30 * 218 / 184)) < .1 and c['atras'], c
        if c['n'] not in abertos:
            assert c['fumaca'] and c['toque'] == [120, 110], c
    # só a fumaça da madeira, a cinza, é mais densa no mapa
    assert t.pg.evaluate("cena('Mapa').baus.filter((b) => b.fumaca).every((b) => (b.fumaca.frequency === 150) === (b.tipo === 'bau-madeira'))")
    assert t.dados()['baus'] == abertos and not t.erros, (t.dados()['baus'], t.erros)
    t.fechar()


def baus_a_pe(p, pasta):
    "O último trecho a pé até cada baú fechado: chegar abre, e os que já estavam abertos continuam na lista."
    abertos, t = BAUS_ABERTOS, mapa_dos_baus(p, pasta)
    for n in (n for n in range(12) if n not in abertos):
        t.pg.evaluate("""(n) => { const m = cena('Mapa'), b = m.baus[n], e = m.passeio; const [dx, dy] = [[-70, 0], [70, 0], [0, 70], [0, -70]].find(([a, c]) => m.livre(b.x + a, b.y + c));
          Object.assign(e, { x: b.x + dx, y: b.y + dy }); e.lider.spr.setPosition(e.x, e.y); m.trava = []; e.destino = { x: b.x, y: b.y }; }""", n)
        t.pg.wait_for_function("() => cena('Mapa').camada", timeout=4000)
        t.pg.evaluate("cena('Mapa').fecharBau()")
    assert sorted(t.dados()['baus']) == list(range(12)) and t.dados()['baus'][:4] == abertos, t.dados()['baus']
    assert not t.erros, t.erros
    t.fechar()


def baus_fechados(p, pasta):
    "Só a vila aberta: os outros não aparecem, nem a árvore por cima, nem a fumaça."
    t = Tela(p, pasta, salvo(versao=6, etapa=1, xp=30))
    t.ir('Mapa')
    r = t.pg.evaluate("""(() => { const m = cena('Mapa'); return [m.baus.map((b) => b.n), m.children.list.filter((o) => o.texture?.key === 'baus-frente').map((o) => +o.frame.name.split('-')[0]),
      m.children.list.filter((o) => o.type === 'ParticleEmitter').length]; })()""")
    assert r[0] == [0, 2] and set(r[1]) == {0, 2} and r[2] == 2, r
    t.fechar()


def pocoes(p, pasta):
    """Poções nas duas lutas: cura, duração de força, proteção e rapidez, botão sem poção, vez gasta e fumaça de item raro."""
    veste = {c: {'arma': {'id': a, 'r': r}} for c, a, r in (('warrior', 'espada-aco', 'lendario'), ('mage', 'cajado-cristal', 'epico'), ('rogue', 'arco-reforcado', 'raro'), ('dwarf', 'martelo-ferro', 'comum'))}
    cheio = {'pocao-vida': 3, 'pocao-forca': 3, 'pocao-protecao': 3, 'pocao-rapidez': 3, 'pocao-mana': 0, 'elixir-grupo': 0, 'brasa-vida': 0}
    t = Tela(p, pasta, salvo(versao=2, etapa=1, xp=130, veste=veste, pocoes=cheio))
    t.ir('Turnos')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=5000)
    t.pg.evaluate("""(() => { const s = cena('Turnos'); s.inimigos.forEach((e) => { e.atk = 1; e.vida = e.max = 9999; e.golpes = ['chicote']; e.cargas = e.cargasMax = 1; s.anunciar(e); });
      window.h = Object.fromEntries(s.herois.map((u) => [u.cls, u])); h.warrior.vida = 10; window.log = []; for (const u of s.herois) u.cargas = u.cargasMax = 1; // uma ação por vez: aqui se mede a duração
      const segue = s.proximo.bind(s); s.proximo = () => { segue(); const u = s.ativo;
        log.push({ cls: u.cls, pocao: Object.keys(u.pocao ?? {}), primeiro: s.fila.length === s.todos.filter((x) => x.vivo).length - 1 }); }; })()""")
    vez = lambda cls: t.pg.wait_for_function("c => cena('Turnos').ativo.cls === c && cena('Turnos').bs[0].visible", arg=cls, timeout=7000)
    estoque = lambda: t.pg.evaluate("import('/js/progresso.js').then((m) => m.jogo.pocoes)")
    t.foto('70-turnos-botoes')
    t.comando('bs[4]')
    t.foto('71-turnos-fileira')
    t.comando('bVoltar')  # Voltar não gasta nada
    assert estoque() == cheio and t.pg.evaluate("cena('Turnos').bs[0].visible && !cena('Turnos').frascos")
    t.pg.evaluate('acelerar(3)')
    for cls, casa_x in (('rogue', 455), ('mage', 565), ('warrior', 345), ('dwarf', 675)):
        vez(cls)
        t.pg.evaluate("for (const u of [h.mage, h.rogue, h.dwarf]) u.vida = u.max")  # só o Guerreiro ferido: a poção de vida vai direto para ele
        antes = t.pg.evaluate("[h.warrior.vida, h.warrior.max]")
        t.comando('bs[4]', 150)
        t.clicar(casa_x, 665, 60)
        if cls != 'warrior':  # serve para os quatro: toca em si
            t.pg.wait_for_timeout(400)
            t.clicar(*t.pg.evaluate("(c) => { const s = cena('Turnos'), v = s.cameras.main.worldView, z = s.cameras.main.zoom, u = h[c]; return [(u.casa.x - v.x) * z, (u.casa.y - u.alt * 0.5 - v.y) * z]; }", cls), 60)
        if cls == 'warrior':
            t.pg.wait_for_function('(v) => h.warrior.vida === v', arg=antes[0] + round(antes[1] * 0.4), timeout=3000)  # o toque pode demorar com o Mac ocupado
            t.foto('72-turnos-cura')
    assert list(estoque().values()) == [2, 2, 2, 2, 0, 0, 0], estoque()
    vez('dwarf')  # rapidez: abre a rodada seguinte, mesmo sendo o mais lento
    t.foto('73-turnos-efeitos')
    forca, corte = t.pg.evaluate("Promise.all([import('/js/habilidades.js'), import('/js/dados.js')]).then(([a, d]) => [a.atkDe(h.rogue) / h.rogue.atk, d.danoEm({ ...h.mage, protecao: 0 }, 100)])")
    assert abs(forca - 1.3) < 1e-9 and corte == 70, (forca, corte)
    t.pg.evaluate("acelerar(8); window.defesa = setInterval(() => { const s = cena('Turnos'); if (s.bs[2].visible) s.defender(); }, 20); 0")
    t.pg.wait_for_function("() => log.filter((l) => l.cls === 'dwarf').length >= 5", timeout=9000)
    log = t.pg.evaluate('clearInterval(defesa), log')
    de = lambda cls: [l for l in log if l['cls'] == cls]
    # conta a partir da rodada seguinte à última poção: o que veio antes são as vezes gastas bebendo
    log = log[next(i for i, l in enumerate(log) if l['cls'] == 'dwarf') + 1:]
    for cls, qual in (('rogue', 'pocao-forca'), ('mage', 'pocao-protecao'), ('dwarf', 'pocao-rapidez')):
        assert [qual in l['pocao'] for l in de(cls)[:3]] == [True, True, False], (cls, de(cls))
    assert [l['primeiro'] for l in de('dwarf')[:3]] == [True, True, False], de('dwarf')
    # sem poção nenhuma o botão fica desligado
    t.pg.wait_for_function("() => cena('Turnos').bs[0].visible", timeout=7000)
    t.pg.evaluate("import('/js/progresso.js').then((m) => { for (const k in m.jogo.pocoes) m.jogo.pocoes[k] = 0; cena('Turnos').menu(); })")
    assert not t.pg.evaluate("cena('Turnos').bs[4].ligado")
    t.fechar()


def pocoes_chefe(p, pasta):
    """As mesmas poções na luta do chefe: a fileira segura o tabuleiro, e a rapidez vale mais duas casas."""
    t = Tela(p, pasta, salvo(versao=2, etapa=3, xp=130, pocoes={'pocao-vida': 3, 'pocao-forca': 3, 'pocao-protecao': 3, 'pocao-rapidez': 3, 'pocao-mana': 0}))
    estoque = lambda: t.pg.evaluate("import('/js/progresso.js').then((m) => m.jogo.pocoes)")
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.etapa = 3; for (const k in m.jogo.pocoes) if (k.startsWith('pocao-') && k !== 'pocao-mana') m.jogo.pocoes[k] = 3; acelerar(1); })")
    t.ir('Tatico')
    t.pg.wait_for_timeout(400)
    t.pg.evaluate("(() => { const s = cena('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u])); for (const u of s.vivos(true)) { u.vida = u.max = 9999; u.cargas = u.cargasMax = 1; } })()")
    casa = lambda c, r: (240 + 64 * (c + .5), 176 + 64 * (r + .5))
    livre = lambda: t.pg.wait_for_function("() => !cena('Tatico').ocupado", timeout=9000)
    t.clicar(*casa(2, 2), 150)
    t.foto('74-tatico-botoes')
    t.clicar(900, 680, 150)
    t.foto('75-tatico-fileira')
    t.clicar(*casa(3, 2), 150)  # com a fileira aberta o tabuleiro não responde
    assert t.pg.evaluate("[h.warrior.c, h.warrior.r, cena('Tatico').sel === h.warrior, !!cena('Tatico').frascos]") == [2, 2, True, True]
    t.clicar(865, 680, 150)
    assert t.pg.evaluate("[cena('Tatico').alcance.size > 1, cena('Tatico').frascos]") == [True, None]
    t.clicar(900, 680, 150)
    t.clicar(455, 672, 100)
    livre()
    assert t.pg.evaluate("[h.warrior.agiu, Object.keys(h.warrior.pocao), h.warrior.c]") == [True, ['pocao-forca'], 2]
    t.clicar(*casa(2, 4), 150)
    t.clicar(*casa(3, 4), 600)
    assert t.pg.evaluate("[cena('Tatico').sel === h.dwarf, cena('Tatico').moveu]") == [True, True], 'com poção, mover não encerra a vez'
    t.clicar(900, 680, 150)
    t.clicar(675, 672, 100)
    livre()
    assert t.pg.evaluate('h.dwarf.agiu') and estoque()['pocao-rapidez'] == 2
    t.foto('76-tatico-efeitos')
    estado = "(() => { const s = cena('Tatico'); return [Math.max(...[...s.alcancar(h.dwarf).values()].map((n) => n.d)), Object.keys(h.warrior.pocao).length, Object.keys(h.dwarf.pocao).length]; })()"
    t.pg.evaluate('acelerar(8)')
    for volta, esperado in enumerate(([5, 1, 1], [5, 1, 1], [3, 0, 0])):
        t.fim_do_turno()
        livre()
        assert t.pg.evaluate(estado) == esperado, (volta, t.pg.evaluate(estado))
        if volta == 0:
            t.clicar(*casa(*t.pg.evaluate('[h.dwarf.c, h.dwarf.r]')), 200)
            t.foto('77-tatico-rapidez')
            t.pg.evaluate("cena('Tatico').soltar()")
    t.pg.evaluate("import('/js/progresso.js').then((m) => { for (const k in m.jogo.pocoes) m.jogo.pocoes[k] = 0; })")
    t.clicar(*casa(*t.pg.evaluate('[h.mage.c, h.mage.r]')), 200)
    assert not t.pg.evaluate("cena('Tatico').bPocoes.ligado")
    t.fechar()

def roupa(p, pasta):
    """A luta mostra o que a mochila veste, muda ao trocar de peça, e vitória e derrota sorteiam uma das três músicas."""
    i = lambda id, r='comum': {'id': id, 'r': r}
    veste = {'warrior': {'arma': i('espada-gasta'), 'cabeca': i('warrior-cabeca-5'), 'pes': i('warrior-pes-10')}, 'mage': {'arma': i('cajado-galho'), 'cabeca': i('mage-cabeca-10'), 'corpo': i('mage-corpo-10')},
             'rogue': {'arma': i('arco-simples'), 'corpo': i('rogue-corpo-5')}, 'dwarf': {'arma': i('martelo-pedra')}}
    t = Tela(p, pasta, salvo(versao=2, etapa=1, xp=70, veste=veste, bolsa=[i('dwarf-corpo-10')]))
    t.pg.evaluate("""window.marca = (k) => { const c = jogo.textures.get(k).getSourceImage(), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let s = 0, n = 0;
      for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 128) { n += 1; s = (s * 31 + d[i] + d[i + 1] * 3 + d[i + 2] * 7) % 1e9; } return [n, s]; }; 0""")
    marca = lambda k: t.pg.evaluate('(k) => marca(k)', k)
    quadros = [f'{c}-{q}' for c in GRUPO for q in ('idle-1', 'idle-2', 'walk-1', 'walk-3', 'golpe-1', 'golpe-6', 'defend-1', 'defend-2')] + [f'retrato-{c}' for c in GRUPO]
    vazios = [q for q in quadros if marca(q)[0] < 4000]
    assert not vazios, vazios
    antes = {q: marca(q) for q in ('dwarf-idle-1', 'dwarf-golpe-4', 'retrato-dwarf', 'mage-idle-1')}
    t.ir('Turnos')
    t.pg.wait_for_timeout(500)
    t.foto('90-roupa-luta')
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.equipar(m.jogo.bolsa[0]); })")
    t.pg.wait_for_timeout(700)
    mudou = [q for q in antes if marca(q) != antes[q]]
    assert mudou == ['dwarf-idle-1', 'dwarf-golpe-4', 'retrato-dwarf'], mudou
    t.foto('91-roupa-trocada')
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.desequipar('dwarf', 'corpo'); })")
    t.pg.wait_for_timeout(700)
    assert marca('dwarf-idle-1') == antes['dwarf-idle-1']
    t.clicar(640, 30)  # o som só abre depois do primeiro toque
    for nome in ('vitoria', 'derrota'):
        ouvidas = []
        for _ in range(8):
            t.pg.evaluate("(n) => import('/js/som.js').then((m) => { window.som = m; m.musicaFinal(cena('Turnos'), n); })", nome)
            t.pg.wait_for_function('() => window.som.finalTocando()', timeout=6000)
            ouvidas.append(t.pg.evaluate('som.finalTocando()'))
        assert set(ouvidas) <= {f'final-{nome}-{k}' for k in (1, 2, 3)} and len(set(ouvidas)) > 1 and all(a != b for a, b in zip(ouvidas, ouvidas[1:])), ouvidas
    t.pg.evaluate("som.clima(cena('Turnos'), 'misterio')")
    t.pg.wait_for_timeout(1800)
    assert t.pg.evaluate('som.finalTocando()') is None and t.volumes()[0] > 0.4 and not t.pg.evaluate("jogo.sound.getAll().filter((s) => s.key.startsWith('final-')).length")
    t.fechar()

def recursos(p, pasta):
    """Vida e MP atravessam as lutas, habilidade custa MP, moedas, derrota, poção de mana e conversão do registro."""
    t = Tela(p, pasta, salvo(versao=2, etapa=1, xp=70, pocoes={'pocao-mana': 3}))
    ler = "import('/js/progresso.js').then((m) => { m.salvar(); return m.jogo; })"
    j = t.pg.evaluate(ler)
    assert (j['versao'], j['vida'], j['mp'], j['moedas'], j['xp']) == (6, {}, {}, 0, todos(70)), j
    luta = lambda: (t.pg.evaluate("delete cena('Turnos').proximo"),  # a cena é reaproveitada: tira a trava da luta anterior
                    t.ir('Turnos'), t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000),
                    t.pg.evaluate("window.S = cena('Turnos'); window.h = Object.fromEntries(S.herois.map((u) => [u.cls, u])); 0"))
    de = lambda campo: t.pg.evaluate("c => Object.fromEntries(Object.entries(h).map(([k, u]) => [k, u[c]]))", campo)
    luta()
    assert de('mp') == de('mpMax') == {'warrior': 20, 'mage': 34, 'rogue': 24, 'dwarf': 20}, de('mp')  # nível 2
    # sem MP a habilidade fica desligada; defender devolve 3, sem passar do máximo
    r = t.pg.evaluate("""(async () => { S.proximo = () => {}; S.ativo = h.mage; h.mage.mp = 9; S.listarMagias(); const sem = S.bMagias[0].ligado; h.mage.mp = 10; S.listarMagias(); const com = S.bMagias[0].ligado;
      h.mage.mp = 9; await S.defender(); const mais = h.mage.mp; h.mage.mp = 33; await S.defender(); return [sem, com, mais, h.mage.mp]; })()""")
    assert r == [False, True, 12, 34], r
    # a poção de mana devolve 40% do máximo e gasta a vez
    t.pg.evaluate("h.mage.mp = 2; S.ativo = h.mage; S.mirarPocoes(); 0")
    t.pg.wait_for_timeout(500)
    t.foto('r0-pocao-mana')
    t.pg.evaluate("S.tomar('pocao-mana')")
    assert t.pg.evaluate("h.mage.mp") == 2 + 14 and t.pg.evaluate(ler)['pocoes']['pocao-mana'] == 2
    t.pg.evaluate("Object.assign(h.warrior, { vida: 31, mp: 5 }); h.dwarf.vida = 0; h.dwarf.vivo = false; h.mage.mp = 4; h.rogue.vida = 20; S.ativo = h.rogue; S.menu(); 0")
    t.pg.wait_for_timeout(500)
    t.foto('r1-turnos')
    t.pg.evaluate("S.inimigos.forEach((e) => { e.vivo = false; e.vida = 0; }); S.esconder(); acelerar(4); S.encerrar(); 0")
    t.cena('Resultado')
    t.pg.evaluate("acelerar(1)")
    t.pg.wait_for_timeout(1800)
    t.foto('r2-resultado')
    j = t.pg.evaluate(ler)
    assert j['moedas'] == 3 + 5 + 3 and j['xp'] == {**todos(110), 'dwarf': 70}, j  # Verde, Azul e Verde; o Anão caiu e não ganha
    assert j['vida'] == {'warrior': 31, 'mage': 45, 'rogue': 20, 'dwarf': 21} and j['mp'] == {'warrior': 5, 'mage': 4, 'rogue': 24, 'dwarf': 20}, j
    luta()  # a segunda luta começa como a primeira acabou
    assert de('vida') == j['vida'] and de('mp') == j['mp'], (de('vida'), de('mp'))
    # subir de nível enche: o Anão, no mesmo nível dos outros, ganha o mesmo, e nesta os quatro sobem
    t.pg.evaluate("S.inimigos.forEach((e) => { e.vivo = false; }); S.esconder(); acelerar(4); S.encerrar(); 0")
    t.cena('Resultado')
    t.pg.evaluate("acelerar(1)")
    j = t.pg.evaluate(ler)
    assert j['xp'] == {**todos(170), 'dwarf': 130} and (j['vida'], j['mp']) == ({}, {}), j
    t.fechar()

    # mapa e mochila com as moedas; derrota acorda na vila com metade da vida e o MP de antes
    t = Tela(p, pasta, salvo(versao=3, etapa=1, xp=70, moedas=1234, vida={'warrior': 9999, 'mage': 7, 'x': 3}, mp={'mage': 6, 'rogue': -1}, mapa=[400, 1210]))
    j = t.pg.evaluate(ler)
    assert (j['moedas'], j['vida'], j['mp']) == (1234, {'warrior': 71, 'mage': 7}, {'mage': 6}), j
    t.ir('Mapa')
    t.pg.wait_for_timeout(500)
    t.foto('r3-mapa')
    t.ir('Mochila')
    t.pg.wait_for_timeout(500)
    t.foto('r4-mochila')
    luta()
    t.pg.evaluate("h.mage.mp = 0; S.herois.forEach((u) => { u.vivo = false; u.vida = 0; }); S.esconder(); S.encerrar(); 0")
    t.pg.wait_for_timeout(700)
    t.foto('r5-derrota')
    j = t.pg.evaluate(ler)
    assert j['vida'] == {'warrior': 36, 'mage': 23, 'rogue': 27, 'dwarf': 42} and j['mp'] == {'mage': 6} and j['moedas'] == 1234 and j['mapa'] is None, j
    t.clicar(820, 430, 700)  # "Continuar", ao lado de "Tentar de novo"
    t.cena('Cidade')
    assert not t.pg.evaluate("jogo.scene.isActive('Turnos')")
    t.fechar()

    # chefe: barras, custo nos botões, sem MP desligado, e as moedas dos slimes do reforço que caíram
    t = Tela(p, pasta, salvo(versao=3, etapa=3, xp=130, vida={'warrior': 40}, mp={'warrior': 5, 'mage': 12}, pocoes={'pocao-vida': 1, 'pocao-forca': 1, 'pocao-protecao': 1, 'pocao-rapidez': 1, 'pocao-mana': 1}))
    t.ir('Tatico')
    t.pg.wait_for_timeout(450)
    t.clicar(240 + 64 * 2.5, 176 + 64 * 2.5, 200)
    t.foto('r6-chefe')
    t.clicar(640, 680, 200)  # Magias
    assert t.pg.evaluate("[...cena('Tatico').bLista.filter((b) => b.visible).map((b) => b.ligado), cena('Tatico').sel.vida]") == [False, False, True, 40]
    t.clicar(120, 680, 200)  # Voltar
    t.clicar(900, 680, 200)
    t.foto('r7-chefe-pocoes')
    t.pg.evaluate("(() => { const s = cena('Tatico'); s.soltar(); s.inimigo('green-slime', 11, 1, 1, 3).vivo = false; s.inimigo('green-slime', 11, 5, 1, 3); s.chefe.vivo = false; s.acabou(); })()")
    t.cena('Resultado')
    j = t.pg.evaluate(ler)
    assert j['moedas'] == 40 + 3 and j['abates'] == {}, j  # o chefe e o Verde que caiu
    t.fechar()

    # celular deitado
    t = Tela(p, pasta, salvo(versao=3, etapa=1, xp=70, vida={'warrior': 30}, mp={'mage': 6}), viewport={'width': 844, 'height': 390}, has_touch=True, is_mobile=True, device_scale_factor=2)
    luta()
    t.pg.evaluate("S.ativo = h.mage; S.menu(); 0")
    t.pg.wait_for_timeout(600)
    t.foto('r8-celular')
    t.fechar()


# Onde um ponto do mundo aparece na tela, na cidade.
NA_TELA = "([x, y]) => { const c = cena('Cidade').cameras.main; return [x - c.worldView.x, y - c.worldView.y]; }"


def cidade(p, pasta, brasas=0, moradores=('guarda', 'campones', 'menina', 'aprendiz')):
    """A vila de dia: chega andando a cada morador e abre a conversa ou a loja certa, antes e depois da primeira brasa.
    Vai em quatro partes, porque o Chrome fecha sozinho quando uma demora."""
    lojas = {'taverneira': 'Taverna', 'mercadora': 'Mercado', 'maga': 'Tenda'}
    if True:
        t = Tela(p, pasta, salvo(versao=3, etapa=1, xp=70, brasas=brasas, mapa=[400, 1210], ouvidas=list(REVELADO)))
        t.clicar(640, 440)
        t.cena('Mapa')
        t.pg.evaluate("(() => { const m = cena('Mapa'), l = m.lugares[0]; m.soltos = []; m.passeio.destino = { x: l.x, y: l.y }; m.rumo = l; })()")
        t.cena('Cidade', 6000)
        t.pg.wait_for_timeout(600)
        t.foto(f'c{brasas}-cidade')
        assert t.pg.evaluate("!!cena('Cidade').children.list.find((o) => o.texture?.key === 'vila-forja-apagada')") is (brasas == 0)
        assert t.pg.evaluate("cena('Cidade').pontos.length") == 8
        # todos com o pé no chão e alcançáveis a pé desde o portão
        longe = t.pg.evaluate("""(() => { const s = cena('Cidade'); return s.pontos.map((p) => { const r = s.caminho(p.x, p.y), u = r.at(-1);
          return [p.quem, s.livre(p.x, p.y), u ? Math.round(Math.hypot(u.x - p.x, u.y - p.y)) : 9999]; }).filter(([, chao, d]) => !chao || d > 20); })()""")
        assert not longe, longe
        falas = t.pg.evaluate("import('/js/falas.js').then((m) => m.MORADORES)")
        for quem in moradores:
            t.pg.evaluate("acelerar(4)")
            xy = t.pg.evaluate("q => { const p = cena('Cidade').pontos.find((o) => o.quem === q); return [p.x, p.y - p.alt / 2]; }", quem)
            x, y = t.pg.evaluate(NA_TELA, xy)
            if 20 < x < 1260 and 110 < y < 700:
                t.clicar(x, y, 30)
            else:  # fora da tela: o mesmo que o toque faz
                t.pg.evaluate("q => { const s = cena('Cidade'), p = s.pontos.find((o) => o.quem === q); s.alvo = p; s.ir(p.x, p.y); }", quem)
            loja = quem in lojas or (quem == 'aprendiz' and brasas == 1)
            nome = 'Loja' if loja else 'Dialogo'
            try:
                t.pg.wait_for_function("n => jogo.scene.isActive(n)", arg=nome, timeout=12000)
            except Exception:
                raise AssertionError(('não chegou', brasas, quem, t.pg.evaluate("(() => { const s = cena('Cidade'); return [s.passeio.x, s.passeio.y, s.alvo?.quem, s.rumo.length, s.passeio.destino, s.falando]; })()")))
            t.pg.evaluate("acelerar(1)")
            fala = falas[quem]['depois' if brasas else 'antes']
            if loja:
                t.cena('Loja')
                t.pg.wait_for_timeout(500)
                assert t.pg.evaluate("cena('Loja').quem") == quem
                textos = t.pg.evaluate("cena('Loja').children.list.filter((o) => o.text).map((o) => o.text)")
                assert fala in textos and falas[quem]['nome'] in textos and lojas.get(quem, 'Ferreiro') in textos, textos
                t.foto(f'c{brasas}-loja-{quem}')
                t.clicar(1170, 42)  # Voltar: aparece junto de quem atendeu
                t.cena('Cidade')
                t.pg.wait_for_timeout(500)
                d = t.pg.evaluate("q => { const s = cena('Cidade'), p = s.pontos.find((o) => o.quem === q); return s.passeio.dist(p); }", quem)
                assert d < 95, (quem, d)
            else:
                t.pg.wait_for_timeout(1500)
                d = t.pg.evaluate("[cena('Dialogo').nome.text, cena('Dialogo').frase, cena('Dialogo').retrato.texture.key]")
                assert d == [falas[quem]['nome'], fala, f'retrato-{quem}'], d
                t.foto(f'c{brasas}-fala-{quem}')
                t.conversa()
        t.fechar()

def cidade_entradas(p, pasta):
    """Grupo, Mochila e Mapa a partir da vila de dia; o botão "Vila" da primeira etapa."""
    t = Tela(p, pasta, salvo(versao=3, etapa=1, xp=70))
    t.ir('Cidade')
    t.pg.wait_for_timeout(500)
    onde = t.pg.evaluate("[cena('Cidade').passeio.x, cena('Cidade').passeio.y]")
    for x, y, tela in ((90, 60, 'Grupo'), (250, 42, 'Mochila')):
        t.clicar(x, 50)
        t.cena(tela)
        t.pg.wait_for_timeout(400)
        t.clicar(1170, y)
        t.cena('Cidade')
        t.pg.wait_for_timeout(400)
        agora = t.pg.evaluate("[cena('Cidade').passeio.x, cena('Cidade').passeio.y]")
        assert abs(agora[0] - onde[0]) <= 1 and abs(agora[1] - onde[1]) <= 1, (tela, onde, agora)
    t.clicar(960, 50)
    t.cena('Mapa')
    t.fechar()
    # na primeira etapa a vila é a de sempre, com o botão para a de dia quando o grupo está completo
    t = Tela(p, pasta, salvo(versao=3, grupo=['warrior']))
    t.ir('Vila')
    assert not t.pg.evaluate("cena('Vila').bVila.visible")
    t.fechar()
    t = Tela(p, pasta, salvo(versao=3))
    t.ir('Vila')
    t.pg.wait_for_timeout(500)
    t.foto('c2-vila-etapa-0')
    t.clicar(400, 50)
    t.cena('Cidade')
    t.fechar()



def cidade_celular(p, pasta):
    """A vila, a conversa, as lojas, o Grupo e a Mochila no celular deitado, por toque."""
    t = Tela(p, pasta, salvo(versao=3, etapa=1, xp=70), viewport={'width': 844, 'height': 390}, has_touch=True, is_mobile=True, device_scale_factor=2)
    t.ir('Cidade')
    t.pg.wait_for_timeout(600)
    t.foto('c3-celular')
    xy = t.pg.evaluate("(() => { const p = cena('Cidade').pontos.find((o) => o.quem === 'guarda'); return [p.x, p.y - p.alt / 2]; })()")
    x, y = t.pg.evaluate(NA_TELA, xy)
    q = t.pg.evaluate("(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.x, r.y, r.width]; })()")
    t.pg.touchscreen.tap(q[0] + x * q[2] / 1280, q[1] + y * q[2] / 1280)
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
    t.pg.wait_for_timeout(1500)
    t.foto('c4-celular-fala')
    for tela, quem in (('Loja', 'taverneira'), ('Loja', 'mercadora'), ('Grupo', None), ('Mochila', None)):
        t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
        t.pg.wait_for_timeout(80)
        t.pg.evaluate("([n, quem]) => { jogo.scene.start(n, quem ? { quem } : {}); }", [tela, quem])
        t.cena(tela)
        t.pg.wait_for_timeout(500)
        t.foto(f'c5-celular-{quem or tela.lower()}')
    t.fechar()


# Adianta `n` quadros de 50 ms da vida da cidade e devolve o que saiu da regra: chão, raio, encontrão, zona e ponto que não acompanharam.
ADIANTAR = """(n) => { const s = cena('Cidade'), k = s.cfg.escala, ms = s.vida.moradores, erros = new Set(), longe = {}, passos = {};
  const d = (a, b) => Math.hypot(a.x - b.x, a.y - b.y), antes = ms.map((a) => ms.map((b) => d(a.p, b.p))), dentro = s.vida.cercado;
  for (let i = 0; i < n; i++) { s.vida.passar(50);
    ms.forEach((m, a) => { const p = m.p;
      longe[p.quem] = Math.max(longe[p.quem] ?? 0, d(p, m.casa));
      if (!s.livre(p.x, p.y)) erros.add('chao ' + p.quem);
      if (d(p, m.casa) > 70.5) erros.add('raio ' + p.quem);
      if (p.zona.x !== p.x || p.zona.y !== p.y - p.alt / 2 || p.zona.depth !== p.y || p.spr.depth !== p.y || Math.abs(p.spr.x - p.x) > 0.01 || Math.abs(p.spr.y - p.y) > 3.1) erros.add('solto ' + p.quem);
      if (p.sinal && (p.sinal.x !== p.x || p.sinal.y !== p.y - p.alt - 14)) erros.add('ponto ' + p.quem);
      ms.forEach((o, b) => { if (b > a && d(p, o.p) < Math.min(54, antes[a][b] - 1)) erros.add(`encontrao ${p.quem} ${o.p.quem}`); });
    });
    for (const b of s.vida.bichos) { passos[b.nome] = Math.max(passos[b.nome] ?? 0, d(b, b.inicio ??= { x: b.x, y: b.y }));
      if (!dentro.contains(b.x, b.y)) erros.add('cercado ' + b.nome);
      if (b.spr.depth !== b.y || b.sombra.x !== b.x) erros.add('solto ' + b.nome); }
  }
  return [[...erros], longe, passos]; }"""


def cidade_vida(p, pasta, cidade='vila'):
    """Os moradores passeiam em volta de casa (em chão livre, sem se amontoar, levando zona e ponto) e param com o grupo perto; na vila,
    os bichos se mexem dentro do cercado."""
    t = Tela(p, pasta, salvo(versao=3, etapa=1, xp=70, brasas=0 if cidade == 'vila' else 2))
    t.pg.evaluate("c => { jogo.scene.getScenes(true).forEach((s) => s.scene.stop()); setTimeout(() => jogo.scene.start('Cidade', { cidade: c }), 80); }", cidade)
    t.cena('Cidade')
    t.pg.wait_for_timeout(500)
    t.foto(f'v-{cidade}-antes')
    erros, longe, passos = t.pg.evaluate(ADIANTAR, 2400)  # 2 min de cidade
    assert not erros, erros
    assert len(longe) == (8 if cidade == 'vila' else 5) and min(longe.values()) > 12, longe
    assert (len(passos) == 5 and min(passos.values()) > 8) if cidade == 'vila' else not passos, passos
    t.pg.wait_for_timeout(400)
    t.foto(f'v-{cidade}-depois')
    if cidade == 'vila':  # o cercado de perto, em três momentos
        t.pg.evaluate("(() => { const c = cena('Cidade').cameras.main; c.stopFollow(); c.setZoom(4).centerOn(1760, 718); })()")
        for i in range(3):
            t.pg.wait_for_timeout(700)
            t.foto(f'v-cercado-{i}')
        t.pg.evaluate("(() => { const s = cena('Cidade'); s.cameras.main.setZoom(1).startFollow(s.passeio.lider.spr); })()")
    # com o grupo perto, ele para e olha para o grupo, de um lado e do outro
    for lado in (-1, 1):
        r = t.pg.evaluate("""(lado) => { const s = cena('Cidade'), m = s.vida.moradores[0], e = s.passeio;
          m.espera = 0; m.rumo = { x: m.p.x + 20, y: m.p.y };
          e.x = m.p.x + lado * 100; e.y = m.p.y; e.lider.spr.setPosition(e.x, e.y);
          const de = [m.p.x, m.p.y]; for (let i = 0; i < 300; i++) s.vida.passar(50);
          return [m.p.x - de[0], m.p.y - de[1], m.p.spr.flipX, m.p.spr.angle, m.p.spr.y - m.p.y]; }""", lado)
        assert r == [0, 0, lado < 0, 0, 0], (lado, r)
    # conversando, ninguém anda
    assert t.pg.evaluate("""(() => { const s = cena('Cidade'), de = JSON.stringify(s.vida.moradores.map((m) => [m.p.x, m.p.y]));
      s.falando = true; for (let i = 0; i < 300; i++) s.vida.passar(50); s.falando = false;
      return de === JSON.stringify(s.vida.moradores.map((m) => [m.p.x, m.p.y])); })()""")
    t.fechar()


def cidade_vida_toque(p, pasta):
    """Tocar em quem está andando para o morador e abre a conversa ou a loja dele."""
    t = Tela(p, pasta, salvo(versao=3, etapa=1, xp=70))
    t.ir('Cidade')
    for quem, abre in (('guarda', 'Dialogo'), ('mercadora', 'Loja')):
        # põe o morador a andar, com a câmera nele
        t.pg.evaluate("""q => { const s = cena('Cidade'), m = s.vida.moradores.find((o) => o.p.quem === q);
          s.cameras.main.stopFollow(); s.cameras.main.centerOn(m.p.x, m.p.y); m.espera = 0; m.rumo = null; }""", quem)
        t.pg.wait_for_function("q => { const m = cena('Cidade').vida.moradores.find((o) => o.p.quem === q); if (!m.rumo) m.espera = 0; return m.rumo && Math.hypot(m.p.x - m.casa.x, m.p.y - m.casa.y) > 6; }", arg=quem, timeout=8000)
        x, y = t.pg.evaluate(NA_TELA, t.pg.evaluate("q => { const p = cena('Cidade').pontos.find((o) => o.quem === q); return [p.x, p.y - p.alt / 2]; }", quem))
        t.clicar(x, y, 30)
        onde = "q => { const s = cena('Cidade'), m = s.vida.moradores.find((o) => o.p.quem === q); return [s.alvo?.quem ?? q, m.p.x, m.p.y]; }"
        a = t.pg.evaluate(onde, quem)
        t.pg.wait_for_timeout(300)
        assert a[0] == quem and t.pg.evaluate(onde, quem)[1:] == a[1:], (a, 'não parou')
        t.pg.wait_for_function("n => jogo.scene.isActive(n)", arg=abre, timeout=12000)
        t.pg.wait_for_timeout(900)
        t.foto(f'v-toque-{quem}')
        if abre == 'Loja':
            assert t.pg.evaluate("cena('Loja').quem") == quem
            t.clicar(1170, 42)
            t.cena('Cidade')
            t.pg.wait_for_timeout(300)
            assert t.pg.evaluate("q => { const s = cena('Cidade'); return s.passeio.dist(s.pontos.find((o) => o.quem === q)); }", quem) < 95
        else:
            assert t.pg.evaluate("cena('Dialogo').retrato.texture.key") == f'retrato-{quem}'
            t.conversa()
    t.fechar()


def lojas(p, pasta):
    """Descansar, comprar, vender e melhorar: saldo, limites e o que fica salvo."""
    i = lambda id, r='comum', **k: {'id': id, 'r': r, **k}
    armas = {'warrior': i('espada-aco', 'raro', m=2), 'mage': i('cajado-galho', m=9), 'rogue': i('arco-simples'), 'dwarf': i('martelo-pedra', m=3)}
    bolsa = [i('espada-gasta'), i('warrior-corpo-5', 'epico'), i('mage-corpo-10', 'lendario'), i('warrior-pes-5', 'raro', m=2), i('martelo-ferro', 'raro', m=1)]
    t = Tela(p, pasta, salvo(versao=3, etapa=1, xp=70, moedas=500, brasas=1, veste={c: {'arma': a} for c, a in armas.items()}, bolsa=bolsa,
                             vida={'warrior': 10}, mp={'mage': 2}, pocoes={'pocao-vida': 98}, banca={'itens': [i('x'), i('espada-aco', 'lendario')], 'resta': 99}))
    ler = "import('/js/progresso.js').then((m) => { m.salvar(); return m.jogo; })"
    prog = lambda js: t.pg.evaluate("import('/js/progresso.js').then((m) => { " + js + " })")
    j = t.pg.evaluate(ler)
    assert j['veste']['warrior']['arma'] == i('espada-aco', 'raro', m=2) and 'm' not in j['veste']['mage']['arma'] and j['veste']['dwarf']['arma']['m'] == 3, j['veste']
    assert j['bolsa'][3] == i('warrior-pes-5', 'raro', m=2) and j['bolsa'][4] == i('martelo-ferro', 'raro', m=1), j['bolsa']
    assert j['banca'] == {'itens': [], 'resta': 0} and j['brasas'] == 1, j['banca']
    assert t.pg.evaluate("import('/js/itens.js').then((m) => [m.valorDe({ id: 'espada-aco', r: 'raro', m: 2 }), m.nomeDe({ id: 'espada-aco', r: 'raro', m: 2 })])") == [8, 'Espada de aço +2']

    def loja(quem):
        t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
        t.pg.wait_for_timeout(80)
        t.pg.evaluate("q => { jogo.scene.start('Loja', { quem: q }); }", quem)
        t.cena('Loja')
        t.pg.wait_for_timeout(450)

    # botões com preço, na ordem em que aparecem: [ligado, preço]
    pagos = lambda: t.pg.evaluate("cena('Loja').conteudo.list.filter((o) => o.rotular && o.list.length > 2).map((b) => [b.ligado, +b.list[3].text])")
    loja('taverneira')
    t.foto('l1-taverna')
    assert pagos() == [[True, 20]]
    t.clicar(640, 625, 300)
    j = t.pg.evaluate(ler)
    assert (j['moedas'], j['vida'], j['mp']) == (480, {}, {}), j
    assert pagos() == [[False, 20]], 'todos cheios'
    t.clicar(640, 625, 200)
    assert t.pg.evaluate(ler)['moedas'] == 480
    prog("m.jogo.moedas = 19; m.jogo.vida = { mage: 1 };")
    loja('taverneira')
    assert pagos() == [[False, 20]], 'sem saldo'
    assert prog("return m.descansar();") is False

    prog("m.jogo.moedas = 45;")
    loja('maga')
    assert pagos() == [[True, 15], [True, 20], [True, 20], [True, 20], [True, 15]], pagos()
    t.clicar(1110, 160, 250)  # poção de vida: chega a 99
    j = t.pg.evaluate(ler)
    assert (j['moedas'], j['pocoes']['pocao-vida']) == (30, 99), j
    assert pagos()[0] == [False, 15], 'limite de 99'
    t.clicar(1110, 160, 200)
    t.clicar(1110, 272, 250)  # força
    j = t.pg.evaluate(ler)
    assert (j['moedas'], j['pocoes']['pocao-forca']) == (10, 1), j
    assert [b[0] for b in pagos()] == [False] * 5, 'sem saldo'
    assert prog("return [m.comprarPocao('pocao-mana'), m.comprarPocao('nada')];") == [False, False]
    t.foto('l2-tenda')

    prog("m.jogo.moedas = 300;")
    loja('mercadora')
    banca = t.pg.evaluate(ler)['banca']
    assert banca['resta'] == 5 and sorted(x['r'] for x in banca['itens']) == ['comum'] * 4 + ['raro'] * 2, banca
    t.foto('l3-mercado')
    assert pagos() == [[True, 40]]
    t.clicar(1110, 630, 300)  # compra a primeira
    j = t.pg.evaluate(ler)
    assert j['moedas'] == 260 and len(j['banca']['itens']) == 5 and j['bolsa'][0] == banca['itens'][0], j
    t.clicar(1003, 233, 200)  # a quinta que sobrou é rara
    assert pagos() == [[True, 120]]
    t.foto('l4-mercado-raro')
    prog("m.jogo.moedas = 119;")
    loja('mercadora')
    t.clicar(1003, 233, 200)
    assert pagos() == [[False, 120]], 'sem saldo'
    assert prog("return m.comprarPeca(m.jogo.banca.itens[4]);") is False
    # a banca renova a cada 5 vitórias, e a comprada não volta antes disso
    r = prog("""const antes = JSON.stringify(m.jogo.banca.itens), l = { xp: 0, solta: true, inimigos: [] };
      for (let k = 0; k < 4; k++) m.vencer(l); m.abrirBanca(); const quatro = [m.jogo.banca.resta, JSON.stringify(m.jogo.banca.itens) === antes];
      m.vencer(l); m.abrirBanca(); return [quatro, m.jogo.banca.resta, m.jogo.banca.itens.length];""")
    assert r == [[1, True], 5, 6], r
    prog("m.jogo.moedas = 0; m.jogo.bolsa = [{ id: 'espada-gasta', r: 'comum' }, { id: 'warrior-corpo-5', r: 'epico' }, { id: 'mage-corpo-10', r: 'lendario' }, { id: 'martelo-ferro', r: 'raro', m: 1 }];")
    loja('mercadora')
    t.clicar(623 + 6, 140, 300)  # aba Vender
    assert t.pg.evaluate("cena('Loja').estado.vendendo")
    t.foto('l5-vender')
    t.clicar(1110, 630, 200)
    assert t.pg.evaluate(ler)['moedas'] == 0 and pagos() == [], 'vendeu sem escolher'
    for esperado in (10, 110, 410, 440):
        t.clicar(555, 233, 200)  # escolhe a primeira
        t.clicar(1110, 630, 200)
        t.clicar(1110, 630, 200)  # o segundo toque não pode levar a seguinte
        assert t.pg.evaluate(ler)['moedas'] == esperado, (esperado, t.pg.evaluate(ler)['moedas'])
    j = t.pg.evaluate(ler)
    assert j['bolsa'] == [] and pagos() == [] and len(j['veste']) == 7, j
    assert prog("return m.vender(m.jogo.veste.warrior.arma);") is False, 'o vestido não se vende'
    t.foto('l6-vender-vazio')

    prog("m.jogo.moedas = 160;")
    loja('aprendiz')
    heroi = lambda i: t.clicar(610 + i * 150, 235, 200)  # os quatro retratos
    assert pagos() == [[True, 50]], pagos()
    t.foto('l7-ferreiro')
    t.clicar(835, 612, 250)
    d = t.pg.evaluate(ler)
    assert (d['moedas'], d['veste']['warrior']['arma']['m']) == (110, 3) and pagos() == [], (d['moedas'], d['veste']['warrior'], pagos())  # teto: sem preço
    heroi(1)
    for esperado, n in ((60, 1), (10, 2)):
        t.clicar(835, 612, 250)
        d = t.pg.evaluate(ler)
        assert (d['moedas'], d['veste']['mage']['arma']['m']) == (esperado, n), (d['moedas'], d['veste']['mage'])
    assert pagos() == [[False, 50]], ('sem saldo', pagos())
    heroi(3)
    assert pagos() == [], 'o martelo já está no teto'
    assert prog("return [m.melhorar('rogue'), m.melhorar('warrior')];") == [False, False]
    t.foto('l8-ferreiro-depois')
    # o registro relido é igual ao gravado, e o nome com +N aparece no Grupo e na Mochila
    antes = t.pg.evaluate(ler)
    t.pg.reload()
    t.preparar()
    assert t.dados() == antes and t.pg.evaluate(ler) == antes, (antes, t.dados())
    t.ir('Grupo')
    t.pg.wait_for_timeout(450)
    assert t.pg.evaluate("cena('Grupo').children.list.some((o) => o.text === 'Espada de aço +3')")
    t.foto('l9-grupo')
    t.ir('Mochila')
    t.pg.wait_for_timeout(300)
    t.pg.evaluate("(() => { const s = cena('Mochila'); s.estado.foco = s.boneco && Object.values(JSON.parse(localStorage.getItem('a-ultima-forja-7') ?? localStorage.getItem('a-ultima-forja-4')).veste.warrior)[0]; })()")
    t.clicar(*ARMA_NO_BONECO)
    assert t.pg.evaluate("cena('Mochila').ficha.list.some((o) => o.text === 'Espada de aço +3')")
    t.foto('l10-mochila-arma')
    t.fechar()


def pocao_fora(p, pasta):
    """Usar poção de vida e de mana pela mochila, no herói escolhido; as outras não têm botão."""
    t = Tela(p, pasta, salvo(versao=3, etapa=1, xp=70, vida={'mage': 5}, mp={'mage': 1}, pocoes={'pocao-vida': 3, 'pocao-mana': 1, 'pocao-forca': 1}))
    t.ir('Mochila')
    t.pg.wait_for_timeout(450)
    ler = "import('/js/progresso.js').then((m) => { m.salvar(); return m.jogo; })"
    ligado = lambda: t.pg.evaluate("cena('Mochila').ficha.list.find((o) => o.rotular)?.ligado ?? null")
    t.clicar(1035, 145)  # aba Poções
    assert ligado() is False, 'o Guerreiro está cheio'
    t.clicar(225, 150, 250)  # o Mago
    t.clicar(1035, 145)
    assert ligado() is True
    t.foto('p1-usar')
    t.clicar(1130, 628, 250)
    j = t.pg.evaluate(ler)
    assert (j['vida']['mage'], j['pocoes']['pocao-vida']) == (5 + 18, 2), j  # 40% de 45
    t.clicar(1130, 628, 250)
    t.clicar(1130, 628, 250)
    j = t.pg.evaluate(ler)
    assert (j['vida']['mage'], j['pocoes']['pocao-vida']) == (45, 0), j
    assert t.pg.evaluate("cena('Mochila').estado.foco") == 'pocao-forca' and ligado() is None
    t.clicar(732, 244)  # mana
    t.clicar(1130, 628, 250)
    j = t.pg.evaluate(ler)
    assert (j['mp']['mage'], j['pocoes']['pocao-mana']) == (1 + 14, 0), j  # 40% de 34
    t.foto('p2-usada')
    t.fechar()


# ---- as duas mãos (0.6.0) ----
def it(id, r='comum', **k):
    return {'id': id, 'r': r, **k}


def prog(t, js):
    return t.pg.evaluate("import('/js/progresso.js').then((m) => { " + js + " })")


def maos_salvo(p, pasta):
    "Salvos v1 e v2 da chave antiga e v3 da -3 viram v4 sem tocar nas antigas; combinação impossível vai para a bolsa; o MP do livro não se corta."
    adaga, varinha = it('adaga-gasta'), it('varinha-galho')
    casos = [(SALVO_ANTIGO, salvo(versao=1, etapa=2, xp=130, itens=['espada-aco'], armas={'warrior': 'espada-aco'}), ['espada-gasta', 'varinha-galho']),
             (SALVO_ANTIGO, salvo(versao=2, etapa=2, xp=130, veste={'mage': {'arma': it('cajado-cristal', 'raro')}}, bolsa=[it('espada-aco')]), ['espada-aco', 'varinha-galho']),
             (SALVO_V3, salvo(versao=3, etapa=2, xp=130, veste={'mage': {'arma': it('cajado-cristal', 'raro')}}, bolsa=[it('espada-aco')], vida={'mage': 7}), ['espada-aco', 'varinha-galho'])]
    t = Tela(p, pasta)
    for chave, registro, bolsa in casos:
        t.pg.evaluate("([k, v]) => { localStorage.clear(); localStorage.setItem(k, v); }", [chave, registro])
        t.pg.reload()
        t.preparar()
        j = prog(t, "m.continuar(); m.salvar(); return m.jogo;")
        assert j['versao'] == 6 and j['xp'] == todos(130) and j['veste']['rogue']['apoio'] == adaga and [i['id'] for i in j['bolsa']] == bolsa, j
        assert t.pg.evaluate("k => localStorage.getItem(k)", chave) == registro, 'mexeu no registro antigo'
        assert t.pg.evaluate("k => JSON.parse(localStorage.getItem(k)).versao", SALVO) == 6
        if 'mage' in json.loads(registro).get('veste', {}):
            assert j['veste']['mage'] == {'arma': it('cajado-cristal', 'raro')}, j
        if chave == SALVO_V3:
            assert j['vida'] == {'mage': 7}, j
    # com a bolsa cheia a varinha entra assim mesmo, e nada sai
    cheia = [it('espada-gasta')] * 300
    t.pg.evaluate("([k, v]) => { localStorage.clear(); localStorage.setItem(k, v); }", [SALVO_V3, salvo(versao=3, bolsa=cheia)])
    t.pg.reload()
    t.preparar()
    for _ in range(2):  # gravado e relido
        j = prog(t, "m.continuar(); m.salvar(); return m.jogo;")
        assert len(j['bolsa']) == 301 and j['bolsa'][-1] == varinha, len(j['bolsa'])
    # combinação impossível: o que sobra vai para a bolsa; segunda arma com ferreiro continua com o +N
    veste = {'warrior': {'arma': it('espadao'), 'apoio': it('warrior-escudo-10')}, 'mage': {'arma': it('orbe'), 'apoio': it('varinha-cristal')},
             'rogue': {'arma': it('adaga-aco'), 'apoio': it('arco-reforcado')}, 'dwarf': {'arma': it('martelo-ferro'), 'apoio': it('martelo-ferro', 'raro', m=2)}}
    t.pg.evaluate("([k, v]) => { localStorage.clear(); localStorage.setItem(k, v); }", [SALVO_V4, salvo(versao=4, veste=veste, bolsa=[])])
    t.pg.reload()
    t.preparar()
    j = prog(t, "m.continuar(); return m.jogo;")
    assert j['veste'] == {'warrior': {'arma': it('espadao')}, 'mage': {'arma': it('cajado-galho')}, 'rogue': {'arma': it('arco-simples'), 'apoio': adaga},
                          'dwarf': {'arma': it('martelo-ferro'), 'apoio': it('martelo-ferro', 'raro', m=2)}, 'priestess': {'arma': it('cetro-ferro')}, 'necromancer': {'arma': it('lanterna-mina')}, 'paladin': {'arma': it('espada-gasta')}}, j['veste']
    assert sorted(i['id'] for i in j['bolsa']) == sorted(['warrior-escudo-10', 'orbe', 'varinha-cristal', 'adaga-aco', 'arco-reforcado']), j['bolsa']
    # o MP do livro vale ao recarregar (nível 1: 30 do Mago + 10)
    registro = salvo(versao=4, grupo=GRUPO, veste={'mage': {'arma': it('varinha-galho'), 'apoio': it('livro-magia')}}, bolsa=[], mp={'mage': 37})
    t.pg.evaluate("([k, v]) => { localStorage.clear(); localStorage.setItem(k, v); }", [SALVO_V4, registro])
    t.pg.reload()
    t.preparar()
    assert prog(t, "m.continuar(); return [m.jogo.mp.mage, m.condicao('mage').mp];") == [37, 37]
    t.fechar()


def maos_equipar(p, pasta):
    "Cada combinação de mãos dos quatro heróis, sem perder nem duplicar item, também com a bolsa cheia."
    bolsa = [it(x) for x in ('espada-aco', 'espadao', 'warrior-escudo-5', 'mage-escudo-10', 'orbe', 'livro-magia', 'varinha-cristal', 'cajado-cristal',
                             'martelo-ferro', 'martelo-guerra', 'dwarf-escudo-5', 'adaga-aco', 'arco-reforcado', 'varinha-galho')]
    t = Tela(p, pasta, salvo(versao=4, veste={}, bolsa=bolsa))
    # [item, mão, deu certo, herói, arma depois, apoio depois, Ataque, Armadura, MP] no nível 1
    passos = [
        ('espada-aco', None, True, 'warrior', 'espada-aco', None, 17, 0, 16),
        ('espada-gasta', 'apoio', True, 'warrior', 'espada-aco', 'espada-gasta', 17, 0, 16),
        ('warrior-escudo-5', None, True, 'warrior', 'espada-aco', 'warrior-escudo-5', 17, 8, 16),
        ('espadao', None, True, 'warrior', 'espadao', None, 20, 0, 16),
        ('espada-aco', 'apoio', False, 'warrior', 'espadao', None, 20, 0, 16),  # segunda arma não entra com duas mãos
        ('warrior-escudo-5', None, True, 'warrior', 'espada-aco', 'warrior-escudo-5', 17, 8, 16),  # traz a melhor arma de uma mão
        ('espada-gasta', 'arma', True, 'warrior', 'espada-gasta', 'warrior-escudo-5', 12, 8, 16),
        ('espada-aco', 'apoio', True, 'warrior', 'espada-gasta', 'espada-aco', 15, 0, 16),  # metade de 5, arredondada para cima
        ('martelo-ferro', 'arma', True, 'dwarf', 'martelo-ferro', None, 15, 0, 16),
        ('martelo-pedra', 'apoio', True, 'dwarf', 'martelo-ferro', 'martelo-pedra', 15, 0, 16),
        ('martelo-guerra', None, True, 'dwarf', 'martelo-guerra', None, 17, 0, 16),
        ('dwarf-escudo-5', None, True, 'dwarf', 'martelo-ferro', 'dwarf-escudo-5', 15, 8, 16),
        ('mage-escudo-10', None, True, 'mage', 'varinha-cristal', 'mage-escudo-10', 13, 13, 30),  # entra a melhor varinha
        ('orbe', None, True, 'mage', 'varinha-cristal', 'orbe', 16, 0, 30),
        ('varinha-galho', None, True, 'mage', 'varinha-galho', 'orbe', 12, 0, 30),
        ('livro-magia', None, True, 'mage', 'varinha-galho', 'livro-magia', 9, 0, 40),
        ('cajado-cristal', None, True, 'mage', 'cajado-cristal', None, 15, 0, 30),
        ('adaga-aco', None, True, 'rogue', 'arco-simples', 'adaga-aco', 10, 0, 20),
        ('arco-reforcado', None, True, 'rogue', 'arco-reforcado', 'adaga-aco', 14, 0, 20),
    ]
    contar = "const tudo = () => [...m.jogo.bolsa, ...Object.values(m.jogo.veste).flatMap(Object.values)].map((i) => i.id).sort().join();"
    antes = prog(t, contar + "return tudo();")
    for id, mao, certo, cls, arma, apoio, atk, armadura, mp in passos:
        r = t.pg.evaluate("""async ([id, mao, cls]) => { const m = await import('/js/progresso.js'), d = await import('/js/dados.js');
            const ok = m.equipar(m.jogo.bolsa.find((i) => i.id === id), mao ?? undefined), v = m.jogo.veste[cls], a = d.atributos(cls, 1, v);
            return [ok, v.arma.id, v.apoio?.id ?? null, a.atk, a.armadura, a.mp]; }""", [id, mao, cls])
        assert r == [certo, arma, apoio, atk, armadura, mp], (id, mao, r)
        assert prog(t, contar + "return tudo();") == antes, (id, 'perdeu ou duplicou')
    assert prog(t, "return import('/js/dados.js').then((d) => { const a = d.atributos('rogue', 1, m.jogo.veste.rogue); return [a.atk, a.atkPerto]; });") == [14, 14]
    # o que não se tira: a arma principal e a adaga; o escudo, sim
    assert prog(t, "return [m.desequipar('rogue', 'apoio'), m.desequipar('rogue', 'arma'), m.desequipar('warrior', 'arma'), m.desequipar('dwarf', 'apoio')];") == [False, False, False, True]
    # sem arma de uma mão na bolsa, o apoio não entra com duas mãos
    assert prog(t, """m.jogo.veste.mage = { arma: { id: 'cajado-galho', r: 'comum' } }; m.jogo.bolsa = [{ id: 'orbe', r: 'comum' }];
        return [m.podeEquipar(m.jogo.bolsa[0]), m.equipar(m.jogo.bolsa[0]), m.jogo.veste.mage.arma.id, m.jogo.bolsa.length];""") == [False, False, 'cajado-galho', 1]
    # bolsa cheia: troca de um por um passa; a que guardaria um item a mais não, e tirar também não
    r = prog(t, """const i = (id) => ({ id, r: 'comum' }), cheia = () => Array.from({ length: 298 }, () => i('arco-simples'));
        m.jogo.veste.warrior = { arma: i('espada-aco'), apoio: i('warrior-escudo-5') }; m.jogo.bolsa = [i('espadao'), i('warrior-escudo-10'), ...cheia()];
        const duas = m.equipar(m.jogo.bolsa[0]), um = m.equipar(m.jogo.bolsa[1]), tirar = m.desequipar('warrior', 'apoio');
        return [duas, um, tirar, m.jogo.bolsa.length, m.jogo.veste.warrior.arma.id, m.jogo.veste.warrior.apoio.id, m.jogo.bolsa[1].id];""")
    assert r == [False, True, False, 300, 'espada-aco', 'warrior-escudo-10', 'warrior-escudo-5'], r
    t.fechar()


def maos_tela(p, pasta):
    "Mochila por toque: os dois botões das mãos, tirar, a arma apagada na segunda casa e o MP do livro."
    bolsa = [it('espada-gasta'), it('warrior-escudo-5'), it('espadao')]
    t = Tela(p, pasta, salvo(versao=4, veste={'warrior': {'arma': it('espada-aco')}, 'mage': {'arma': it('varinha-galho')}}, bolsa=bolsa + [it('livro-magia'), it('cajado-galho')]))
    t.ir('Mochila')
    t.pg.wait_for_timeout(450)
    botoes = lambda: t.pg.evaluate("cena('Mochila').ficha.list.filter((o) => o.rotular).map((b) => b.ligado)")
    v = lambda c='warrior': t.dados()['veste'][c]
    assert botoes() == [True, True], botoes()
    t.clicar(1188, 628, 300)  # o botão da direita: segunda mão
    assert v() == {'arma': it('espada-aco'), 'apoio': it('espada-gasta')}, v()
    t.clicar(*APOIO_NO_BONECO, 250)
    assert botoes() == [True], 'a segunda arma se tira'
    t.clicar(1130, 628, 300)
    assert v() == {'arma': it('espada-aco')} and t.dados()['bolsa'][0] == it('espada-gasta'), v()
    t.clicar(732, 244)  # o escudo
    t.clicar(1130, 628, 300)
    assert v()['apoio'] == it('warrior-escudo-5'), v()
    t.clicar(732, 244)  # o espadão, que ocupou o lugar do escudo
    assert botoes() == [True]
    t.clicar(1130, 628, 300)
    assert v() == {'arma': it('espadao')}, v()
    t.foto('m1-duas-maos')
    assert t.pg.evaluate("cena('Mochila').boneco.casas.apoio.list.find((o) => o.texture?.key.startsWith('arma-')).alpha") < 0.5
    t.clicar(*APOIO_NO_BONECO, 250)
    assert t.pg.evaluate("cena('Mochila').estado.foco.id") == 'espadao' and botoes() == [], 'a arma principal só se troca'
    t.pg.evaluate("(() => { const s = cena('Mochila'); s.estado.foco = JSON.parse(localStorage.getItem('a-ultima-forja-7') ?? localStorage.getItem('a-ultima-forja-4')).bolsa[0]; })()")
    t.clicar(225, 150, 250)  # o Mago
    t.clicar(620, 244)  # o livro
    t.clicar(1130, 628, 300)
    assert v('mage') == {'arma': it('varinha-galho'), 'apoio': it('livro-magia')}, v('mage')
    assert t.pg.evaluate("cena('Mochila').esq.list.some((o) => o.text === '40/40')"), 'MP sem o livro'
    t.foto('m2-livro')
    t.fechar()


def maos_luta(p, pasta):
    "O Ladino bate com o arco no Arco e na Flecha dupla e com a adaga na Adaga, nas duas lutas."
    veste = {'rogue': {'arma': it('arco-simples'), 'apoio': it('adaga-aco', 'lendario')}}
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=0, veste=veste))
    for cena, etapa in (('Turnos', 1), ('Tatico', 3)):
        prog(t, f"m.jogo.etapa = {etapa};")
        t.ir(cena)
        r = t.pg.evaluate("""async (nome) => { const d = await import('/js/dados.js'), h = await import('/js/habilidades.js'), s = cena(nome);
            const u = (s.herois ?? s.vivos(true)).find((x) => x.cls === 'rogue'), [adaga, arco] = d.ataquesDe('rogue');
            return [u.atk, u.atkPerto, h.atkDe(u, adaga), h.atkDe(u, arco), h.atkDe(u), h.atkDe({ ...u, pocao: { 'pocao-forca': { atk: 2 } } }, adaga)]; }""", cena)
        assert r == [10, 18, 18, 10, 10, 36], (cena, r)
        # o dano de verdade, com o sorteio fixo no meio (e sem crítico): 18 x 0,8 da adaga; 10 do arco
        t.pg.evaluate("window.sorteio = Math.random; Math.random = () => 0.5")
        for k, esperado in ((0, 14), (1, 10)):
            if cena == 'Turnos':
                dano = t.pg.evaluate("""async (k) => { const d = await import('/js/dados.js'), s = cena('Turnos'), u = s.herois.find((x) => x.cls === 'rogue'), a = s.inimigos[0];
                    a.vida = 900; await s.bater(u, [a], d.ataquesDe('rogue')[k]); return 900 - a.vida; }""", k)
            else:  # no tático a distância escolhe o golpe: encostado é a adaga
                dano = t.pg.evaluate("""async (k) => { const s = cena('Tatico'), u = s.vivos(true).find((x) => x.cls === 'rogue'), a = s.chefe;
                    s.ocupado = false; s.sel = u; a.vida = 900; u.c = a.c - (k ? 3 : 1); u.r = a.r; await s.atacar(u, a); return 900 - a.vida; }""", k)
            assert dano == esperado, (cena, k, dano)
        t.pg.evaluate("Math.random = window.sorteio")
    t.fechar()


def exclusivo(p, pasta):
    "Os escudos têm o mesmo nome e a mesma arte: na mochila, no mercado, na vitória e no baú do mapa se lê de quem são; os outros itens, não."
    escudo = it('mage-escudo-5', 'raro')
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=30, moedas=500, veste={'mage': {'arma': it('varinha-galho')}}, bolsa=[escudo], banca={'itens': [it('dwarf-escudo-10')], 'resta': 5}))
    com = t.pg.evaluate("Promise.all([import('/js/dados.js'), import('/js/itens.js')]).then(([d, i]) => Object.fromEntries(Object.keys(i.ITENS).map((k) => [k, d.exclusivoDe(k)]).filter(([, v]) => v)))")
    assert com == {f'{c}-escudo-{n}': f'Exclusivo do {nome}' for c, nome in (('warrior', 'Guerreiro'), ('mage', 'Mago'), ('dwarf', 'Anão')) for n in (5, 10, 15, 20, 25, 30)}, com
    ve = lambda cena, x: t.pg.evaluate("([c, x]) => { const tudo = (l) => l.flatMap((o) => [o, ...tudo(o.list ?? [])]); return tudo(cena(c).children.list).some((o) => o.text?.includes(x)); }", [cena, x])
    abrir = lambda nome, dados: (t.pg.evaluate("([n, d]) => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); setTimeout(() => jogo.scene.start(n, d), 80); }", [nome, dados]), t.cena(nome), t.pg.wait_for_timeout(500))
    abrir('Mochila', {'cls': 'mage'})
    assert ve('Mochila', 'Exclusivo do Mago')
    t.foto('ex-mochila')
    abrir('Loja', {'quem': 'mercadora'})
    assert ve('Loja', 'Exclusivo do Anão')
    t.foto('ex-mercado')
    abrir('Resultado', {'lugar': 1, 'ganho': {'xp': 8, 'herois': [{'cls': c, 'vivo': True, 'antes': 30, 'depois': 38} for c in GRUPO], 'moedas': 3, 'item': escudo, 'pocao': 'pocao-vida'}})
    assert ve('Resultado', 'Exclusivo do Mago')
    t.foto('ex-vitoria')
    abrir('Mapa', {})
    t.pg.evaluate("(i) => { const m = cena('Mapa'); m.soltos = []; m.camada = []; m.revelar(i); }", escudo)
    t.pg.wait_for_timeout(1500)
    assert ve('Mapa', 'Exclusivo do Mago')
    t.foto('ex-bau')
    t.fechar()


def maos_mercado(p, pasta):
    "Mercado: compara pela mesma regra do equipar; venda da segunda arma guardada."
    t = Tela(p, pasta, salvo(versao=4, moedas=500, veste={'warrior': {'arma': it('espada-aco'), 'apoio': it('warrior-escudo-5')}},
                             bolsa=[it('espada-gasta')], banca={'itens': [it('espadao'), it('warrior-escudo-10'), it('livro-magia', 'raro'), it('adaga-aco')], 'resta': 5}))
    difs = prog(t, "return m.jogo.banca.itens.map((i) => m.diferenca(i));")
    # espadão: 20 - 17; escudo ornado: 13 - 8; livro sem arma de uma mão na bolsa: não compara; adaga: 4
    assert difs == [3, 5, 0, 4], difs
    t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
    t.pg.wait_for_timeout(80)
    t.pg.evaluate("() => { jogo.scene.start('Loja', { quem: 'mercadora' }); }")
    t.cena('Loja')
    t.pg.wait_for_timeout(450)
    tem = lambda x: t.pg.evaluate("x => cena('Loja').conteudo.list.some((o) => o.text === x)", x)
    assert tem('Ataque 8') and tem('+3'), 'espadão sem comparação'
    t.foto('m3-mercado')
    t.clicar(1110, 630, 300)
    j = t.dados()
    assert j['moedas'] == 460 and j['bolsa'][0] == it('espadao'), j
    t.fechar()


def vestidos(t, *herois):
    "Espera o jogo terminar de desenhar os heróis com o que eles vestem agora, demore o que demorar."
    t.pg.evaluate("async (l) => { const v = await import('/js/vestido.js'); await Promise.all(l.map((c) => v.vestir(window.jogo, c))); }", list(herois))


def segunda_mao(p, pasta):
    "O que vai na segunda mão aparece no herói (parado, andando e no golpe) e no boneco só quando está equipado; o escudo pintado saiu."
    veste = {c: {'arma': it(a)} for c, a in (('warrior', 'espada-gasta'), ('mage', 'varinha-galho'), ('rogue', 'arco-simples'), ('dwarf', 'martelo-pedra'))}
    bolsa = [it('warrior-escudo-5'), it('dwarf-escudo-10'), it('orbe'), it('adaga-aco'), it('espadao')]
    t = Tela(p, pasta, salvo(versao=2, etapa=1, veste=veste, bolsa=bolsa))
    t.pg.evaluate("""window.marca = (k) => { const c = jogo.textures.get(k).getSourceImage(), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let s = 0;
      for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 128) s = (s * 31 + i + d[i] + d[i + 1] * 3 + d[i + 2] * 7) % 1e9; return s; }; 0""")
    herois = ('warrior', 'dwarf', 'mage', 'rogue')
    quadros = [f'{c}-{q}' for c in herois for q in ('idle-1', 'walk-1', 'walk-2', 'golpe-1', 'golpe-3', 'golpe-5', 'defend-1')]
    marcas = lambda: dict(zip(quadros, t.pg.evaluate('(l) => l.map(marca)', quadros)))
    sem = marcas()
    # sem item, a folha de arma não traz escudo: nada no lugar dele na defesa (pose 11 da folha)
    pintado = t.pg.evaluate("""async (cls) => { const im = await createImageBitmap(new Blob([jogo.cache.binary.get(`vestido-${cls}-punho-5`)], { type: 'image/webp' }));
      const c = document.createElement('canvas'); c.width = im.width; c.height = im.height; const g = c.getContext('2d'); g.drawImage(im, 0, 0);
      return g.getImageData(Math.round((1 * 537 + 268) * 0.6) + 55, Math.round((2 * 504 + 480) * 0.6) + 2 - 108, 1, 1).data[3]; }""", 'warrior')
    assert pintado == 0, 'o escudo continua pintado na folha da arma'
    ids = [i['id'] for i in bolsa[:4]]
    prog(t, f"for (const id of {json.dumps(ids)}) m.equipar(m.jogo.bolsa.find((i) => i.id === id));")
    vestidos(t, *herois)
    com = marcas()
    iguais = [q for q in quadros if com[q] == sem[q]]
    assert iguais == ['rogue-defend-1'], iguais  # na defesa o Ladino usa as duas adagas pintadas, com ou sem item
    t.ir('Mochila')
    t.pg.wait_for_timeout(400)
    maos = lambda: t.pg.evaluate("cena('Mochila').boneco.maos.map((i) => i.texture.key)")
    assert maos() == ['arma-warrior-1', 'arma-escudo-5'], maos()
    t.foto('sm-boneco-escudo')
    prog(t, "m.desequipar('warrior', 'apoio');")
    vestidos(t, 'warrior')
    volta = marcas()
    assert all(volta[q] == sem[q] for q in quadros if q.startswith('warrior')), 'o escudo ficou depois de tirado'
    prog(t, "m.equipar(m.jogo.bolsa.find((i) => i.id === 'espadao'));")
    t.ir('Mochila')
    assert maos() == ['arma-warrior-duas'], maos()
    t.fechar()


# ---- a arma equipada na mão do herói ----
ARMAS = {'warrior': ['espada-gasta', 'espada-aco', 'espada-ruinas', 'espadao'], 'mage': ['cajado-galho', 'cajado-cristal', 'cajado-jade', 'varinha-galho', 'varinha-cristal'],
         'rogue': ['arco-simples', 'arco-reforcado', 'arco-negro'], 'dwarf': ['martelo-pedra', 'martelo-ferro', 'martelo-entalhado', 'martelo-guerra'],
         'priestess': ['cetro-ferro', 'cetro-bronze', 'cetro-sol']}
MARCA = """window.marca = (k) => { const c = jogo.textures.get(k).getSourceImage(), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let s = 0, n = 0;
  for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 128) { n += 1; s = (s * 31 + i + d[i] + d[i + 1] * 3 + d[i + 2] * 7) % 1e9; } return [n, s]; }; 0"""
# na mão: põe o item no herói (sem passar pela bolsa) e espera o desenho
NA_MAO = """async ([cls, arma, apoio]) => { const { jogo: j } = await import('/js/progresso.js'), v = await import('/js/vestido.js');
  j.veste[cls].arma = { id: arma, r: 'comum' }; if (apoio) j.veste[cls].apoio = { id: apoio, r: 'comum' }; else delete j.veste[cls].apoio;
  await v.vestir(window.jogo, cls); }"""


# No golpe do Mago: o manto só ganha pano entre duas partes dele, debaixo do cajado que estava pintado, e a varinha não muda de tamanho.
MAGO_ANTES = 'a51da51'  # a versão com o manto como veio
GOLPE_MAGO = """async (antes) => {
  const ler = async (b) => { const im = await createImageBitmap(b), c = new OffscreenCanvas(im.width, im.height), d = c.getContext('2d'); d.drawImage(im, 0, 0);
    return d.getImageData(0, 0, im.width, im.height).data; };
  const folha = async (n) => ler(await (await fetch(`img/vestido/${n}.webp`)).blob()), W = 1613;
  const pes = (i) => [Math.round(((i % 5) * 537 + 268) * .6), Math.round((Math.floor(i / 5) * 504 + 480) * .6) + 2];
  const z = (i, [a, b]) => { const [x, y] = pes(i); return [x + a / 3 - 130, y + b / 3 - 250]; };
  const op = (d, x, y) => d[(Math.round(y) * W + Math.round(x)) * 4 + 3] > 128;
  const cabeca = await folha('mage-cabeca-1'), pintada = await folha('mage-arma-5'), fora = {}, varinhas = {};
  const armas = {}; for (const a of ['1', '5', '10', 'varinha-1', 'varinha-5']) armas[a] = await folha(`mage-punho-${a}`);
  for (const n of [1, 5, 10]) {
    const novo = await folha(`mage-corpo-${n}`), velho = await ler(new Blob([Uint8Array.from(atob(antes[n]), (c) => c.charCodeAt(0))], { type: 'image/webp' }));
    for (const [a, arma] of Object.entries(armas)) {
      let soma = 0;
      for (let i = 5; i <= 10; i++) { const [px, py] = pes(i);
        for (let y = Math.max(0, py - 280); y < py + 20; y++) for (let x = Math.max(0, px - 161); x < px + 161; x++) {
          if (!op(novo, x, y) || op(velho, x, y) || op(cabeca, x, y) || op(arma, x, y)) continue;
          // ponto novo: vale só debaixo do cajado pintado (folga de 3) e com manto ou capuz dos dois lados
          let sob = false; for (let j = -3; j <= 3 && !sob; j++) for (let k = -3; k <= 3; k++) if (op(pintada, x + k, y + j)) { sob = true; break; }
          let entre = false; for (let t = 0; t < 16 && !entre; t++) { const c = Math.cos(t * Math.PI / 16), s = Math.sin(t * Math.PI / 16);
            entre = [1, -1].every((l) => { for (let d = 1; d <= 20; d++) if (op(velho, x + c * d * l, y + s * d * l) || op(cabeca, x + c * d * l, y + s * d * l)) return true; return false; }); }
          if (!sob || !entre) soma += 1;
        } }
      fora[`${n}/${a}`] = soma;
    }
  }
  for (const a of ['varinha-1', 'varinha-5']) {
    const d = armas[a], cel = (i) => { const [px, py] = pes(i), v = []; for (let y = Math.max(0, py - 280); y < py + 20; y++) for (let x = Math.max(0, px - 161); x < px + 161; x++) if (op(d, x, y)) v.push([x, y, (y * W + x) * 4]); return v; };
    // parada: a maior distância entre dois pontos; no golpe: do nascer do fogo até o cabo mais distante, sem contar o fogo
    const p = cel(0).filter((_, k) => k % 3 === 0); let parada = 0; for (const u of p) for (const v of p) parada = Math.max(parada, Math.hypot(u[0] - v[0], u[1] - v[1]));
    varinhas[a] = { parada };
    for (const [i, mao, ponta] of [[7, [425, 298], [528, 130]], [8, [462, 345], [575, 266]], [9, [485, 365], [640, 302]]]) {
      const M = z(i, mao), T = z(i, ponta), l = Math.hypot(T[0] - M[0], T[1] - M[1]), u = [(T[0] - M[0]) / l, (T[1] - M[1]) / l];
      let longe = 0;
      for (const [x, y, q] of cel(i)) { const r = d[q], g = d[q + 1], b = d[q + 2];
        const tras = (T[0] - x) * u[0] + (T[1] - y) * u[1], lado = Math.abs((T[0] - x) * u[1] - (T[1] - y) * u[0]);
        if (!(r > 165 && (r - b > 55 || g > 200)) && lado < 14) longe = Math.max(longe, tras); }
      varinhas[a][i] = longe;
    }
  }
  // pedaço solto do corpo, com menos de 60 pontos: só pode o que já era solto na magia pintada
  const soltos = {}, efeito = { 7: [380, 60, 620, 285], 8: [470, 135, 730, 385], 9: [400, 230, 700, 400] };  // onde a magia foi pintada
  for (const n of [1, 5, 10]) {
    const corpo = await folha(`mage-corpo-${n}`);
    for (const [a, arma] of Object.entries(armas)) {
      let conta = 0;
      for (let i = 5; i <= 10; i++) { const [px, py] = pes(i), x0 = Math.max(0, px - 161), y0 = Math.max(0, py - 280), L = px + 161 - x0, A = py + 20 - y0;
        const cheio = new Uint8Array(L * A);
        for (let y = 0; y < A; y++) for (let x = 0; x < L; x++) cheio[y * L + x] = [corpo, arma, cabeca].some((d) => op(d, x0 + x, y0 + y)) ? 1 : 0;
        for (let q = 0; q < L * A; q++) { if (!cheio[q]) continue;
          const pilha = [q], grupo = []; cheio[q] = 0;
          while (pilha.length) { const c = pilha.pop(); grupo.push(c);
            for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) { const x = c % L + dx, y = Math.floor(c / L) + dy;
              if (x >= 0 && x < L && y >= 0 && y < A && cheio[y * L + x]) { cheio[y * L + x] = 0; pilha.push(y * L + x); } } }
          if (grupo.length >= 60) continue;
          const caixa = efeito[i] && [...z(i, efeito[i].slice(0, 2)), ...z(i, efeito[i].slice(2))];
          const magia = caixa ? grupo.filter((c) => { const x = x0 + c % L, y = y0 + Math.floor(c / L);
            return x >= Math.floor(caixa[0]) && x < Math.floor(caixa[2]) && y >= Math.floor(caixa[1]) && y < Math.floor(caixa[3]) && pintada[(y * W + x) * 4 + 3] > 20; }).length : 0;
          if (magia < grupo.length / 2) conta += 1;
        } }
      soltos[`${n}/${a}`] = conta;
    }
  }
  return { fora, varinhas, soltos };
}"""


def mago_golpe(t):
    antes = {n: base64.b64encode(subprocess.run(['git', 'show', f'{MAGO_ANTES}:jogo/img/vestido/mage-corpo-{n}.webp'], cwd=JOGO, capture_output=True, check=True).stdout).decode()
             for n in (1, 5, 10)}
    r = t.pg.evaluate(GOLPE_MAGO, antes)
    print('  pontos fora do contorno:', r['fora'])
    print('  varinhas:', {a: {k: round(v) for k, v in m.items()} for a, m in r['varinhas'].items()})
    print('  pedaços soltos:', r['soltos'])
    assert not any(r['soltos'].values()), r['soltos']
    assert not any(r['fora'].values()), r['fora']
    for a, m in r['varinhas'].items():
        for i in ('7', '8', '9'):
            assert abs(m[i] - m['parada']) / m['parada'] < .15, (a, i, m)


def armas_na_mao(p, pasta):
    "Cada arma tem o seu desenho na luta, no mapa (andando), no retrato e na pose parada; duas mãos ignora a segunda; o Ladino usa arco e adaga."
    t = Tela(p, pasta, salvo(versao=4, etapa=1, grupo=GRUPO + ['priestess']))
    mago_golpe(t)
    t.pg.evaluate(MARCA)
    parados = t.pg.evaluate("Object.fromEntries(['warrior','mage','rogue','dwarf','priestess'].map((c) => [c, jogo.anims.get(`${c}-idle`).frames[2].textureKey]))")
    ve = lambda cls: {q: t.pg.evaluate('(k) => marca(k)', k) for q, k in
                      [*((q, f'{cls}-{q}') for q in ('idle-1', 'walk-1', 'walk-2', 'walk-3', 'golpe-1', 'golpe-2', 'golpe-4')), ('retrato', f'retrato-{cls}'), ('parado', parados[cls])]}
    def por(cls, arma, apoio=None):
        t.pg.evaluate(NA_MAO, [cls, arma, apoio])
        return ve(cls)
    for cls, armas in ARMAS.items():
        vistas = {a: por(cls, a) for a in armas}
        for q in vistas[armas[0]]:
            assert all(v[q][0] > 4000 for v in vistas.values()), (cls, q, 'vazio')
            assert len({tuple(v[q]) for v in vistas.values()}) == len(armas), (cls, q, 'armas com o mesmo desenho', {a: v[q] for a, v in vistas.items()})
    for cls, duas, escudo, uma in (('warrior', 'espadao', 'warrior-escudo-5', 'espada-aco'), ('dwarf', 'martelo-guerra', 'dwarf-escudo-10', 'martelo-ferro'),
                                   ('mage', 'cajado-jade', 'orbe', 'varinha-cristal')):
        assert por(cls, duas, escudo) == por(cls, duas), (cls, 'a segunda mão apareceu com arma de duas mãos')
        com, sem = por(cls, uma, escudo), por(cls, uma)
        assert com['idle-1'] != sem['idle-1'] and com['golpe-2'] != sem['golpe-2'], (cls, 'a segunda mão sumiu')
    for arco_ in ARMAS['rogue']:
        com, sem = por('rogue', arco_, 'adaga-aco'), por('rogue', arco_)
        assert com['idle-1'] != sem['idle-1'] and com != por('rogue', arco_, 'adaga-gasta'), arco_
    # pela mochila, como quem joga: equipa, o mapa anda com a arma nova e o boneco mostra a mesma
    por('mage', 'cajado-galho')
    antes = ve('mage')
    prog(t, "m.jogo.bolsa.unshift({ id: 'cajado-jade', r: 'raro' }); m.equipar(m.jogo.bolsa[0]);")
    t.pg.wait_for_timeout(900)
    assert all(a != b for a, b in zip(antes.values(), ve('mage').values()))
    t.ir('Mochila')
    t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); setTimeout(() => jogo.scene.start('Mochila', { cls: 'mage' }), 80); }")
    t.cena('Mochila')
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate("cena('Mochila').boneco.maos.map((i) => i.texture.key)") == ['arma-mage-10']
    ordem = t.pg.evaluate("(() => { const b = cena('Mochila').boneco, c = b.maos[0].parentContainer.list; return c.indexOf(b.maos[0]) > Math.max(...b.camadas.map((i) => c.indexOf(i))); })()")
    assert ordem, 'o cajado ficou atrás do manto'
    t.foto('am-boneco')
    t.ir('Mapa')
    t.pg.wait_for_timeout(500)
    t.foto('am-mapa')
    t.ir('Turnos')
    t.pg.wait_for_timeout(600)
    t.foto('am-luta')
    t.fechar()


def armas_salvo(p, pasta, de=0):
    "Jogo salvo com qualquer arma abre com o herói desenhado, do formato de hoje e dos antigos."
    voltas = max(len(a) for a in ARMAS.values())
    saves = [dict(versao=4, etapa=1, grupo=GRUPO + ['priestess'], veste={c: {'arma': it(a[k % len(a)])} for c, a in ARMAS.items()}) for k in range(voltas)]
    saves += [dict(versao=1, etapa=1), dict(versao=2, etapa=1, veste={'warrior': {}})]  # sem arma anotada: vale a do começo
    for dados in saves[de::3]:  # cada save abre um navegador: em três partes, para nenhuma passar do limite
        t = Tela(p, pasta, salvo(**dados))
        t.pg.evaluate(MARCA)
        vazios = [c for c in ARMAS if t.pg.evaluate('(k) => marca(k)', f'{c}-idle-1')[0] < 4000]
        assert not vazios, (dados, vazios)
        t.fechar()


# ---- a floresta (etapas 4 a 7) ----
LER = "import('/js/progresso.js').then((m) => { m.salvar(); return m.jogo; })"


def na_floresta(etapa=4, **k):
    return salvo(**{'versao': 3, 'etapa': etapa, 'xp': 600, 'mapa': None, **k})


def floresta_salvo(p, pasta):
    """Registro da etapa 4: com o fim contado abre no mapa, com a seta na floresta; sem ele, conta antes o fim na vila."""
    t = Tela(p, pasta, salvo(versao=3, etapa=4, xp=210))
    j = t.pg.evaluate(LER)
    assert (j['versao'], j['etapa'], j['fim2Contado']) == (6, 4, False), j
    t.clicar(640, 440)
    t.cena('Mapa')
    t.pg.wait_for_timeout(400)
    y = t.pg.evaluate("[cena('Mapa').seta.visible, cena('Mapa').seta.x]")
    assert y == [True, 783], y
    t.fechar()
    t = Tela(p, pasta, salvo(versao=3, etapa=4, xp=210, fimContado=False))
    t.clicar(640, 440)
    t.cena('Vila')
    assert t.pg.evaluate("cena('Vila').n") == 'fim'
    t.conversa()
    t.pg.wait_for_timeout(300)
    t.foto('f0-amanhecer')
    assert t.dados()['fimContado'] and t.volumes()[3] > 0
    t.clicar(245, 50)
    t.cena('Mapa')
    t.fechar()


def floresta_mapa(p, pasta):
    """A floresta fica escura e fechada antes da etapa 4; depois abre, com quatro lugares e os goblins soltos."""
    estado = "(() => { const m = cena('Mapa'); return { livre: [[624, 700], [783, 720], [566, 555], [232, 760]].map(([x, y]) => m.livre(x, y)), baus: m.baus.map((b) => b.n), goblins: m.soltos.filter((s) => s.grupo[0].includes('goblin')).length, passa: [...Array(40)].every((_, i) => m.livre(638 - (i > 24 ? i - 24 : 0), 900 - i * 7)) }; })()"
    for etapa, nome in ((2, 'f1-mapa-fechado'), (4, 'f2-mapa-aberto')):
        t = Tela(p, pasta, salvo(versao=3, etapa=etapa, xp=130, mapa=[430, 880]))
        t.ir('Mapa')
        t.pg.wait_for_timeout(600)
        t.foto(nome)
        d = t.pg.evaluate(estado)
        aberta = etapa >= 4
        assert d['livre'] == [aberta] * 4 and d['goblins'] == (4 if aberta else 0), (etapa, d)
        assert d['baus'] == ([0, 2, 4, 7] if aberta else [0, 2]), d['baus']
        if aberta:
            assert d['passa'], 'fresta entre a vila e a floresta'
            # a pé: da vila até o primeiro lugar da floresta, pela estrada
            t.pg.evaluate("(() => { const m = cena('Mapa'); m.soltos = []; acelerar(4); m.passeio.destino = { x: 624, y: 745 }; })()")
            t.pg.wait_for_function("() => Math.hypot(cena('Mapa').passeio.x - 624, cena('Mapa').passeio.y - 745) < 8", timeout=8000)
            t.pg.evaluate("(() => { const m = cena('Mapa'); m.passeio.destino = { x: m.lugares[4].x, y: m.lugares[4].y }; })()")
            t.cena('Vila', 9000)
            assert t.pg.evaluate("cena('Vila').n") == 4
        t.fechar()
    # grupo solto de goblins: luta na floresta, sem avançar a história
    t = Tela(p, pasta, salvo(versao=3, etapa=4, xp=210, mapa=[430, 760]))
    t.ir('Mapa')
    t.pg.wait_for_timeout(500)
    t.pg.evaluate("(() => { const m = cena('Mapa'), s = m.soltos.find((q) => q.grupo[0].includes('goblin')); m.baus = []; m.passeio.destino = { get x() { return s.x; }, get y() { return s.y; } }; })()")
    t.cena('Turnos', 9000)
    assert t.pg.evaluate("[cena('Turnos').lugar, cena('Turnos').inimigos.every((e) => e.tex.includes('goblin'))]") == [4, True]
    t.fechar()


def floresta_luta(p, pasta, etapa):
    """Uma luta da história na floresta, da conversa no lugar até o resultado."""
    t = Tela(p, pasta, na_floresta(etapa))
    t.ir('Vila')
    t.pg.wait_for_timeout(500)
    t.foto(f'f3-lugar-{etapa}')
    t.pg.evaluate("acelerar(3)")
    x, y = t.pg.evaluate(f"import('/js/dados.js').then((m) => m.LUGARES[{etapa}].saida)")
    t.clicar(x, y - 55)
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
    t.pg.wait_for_timeout(900)
    t.foto(f'f3-fala-{etapa}')
    t.conversa()
    t.cena('Turnos')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)
    t.foto(f'f4-luta-{etapa}')
    t.pg.evaluate("cena('Turnos').herois.forEach((u) => { u.vida = u.max = 900; }); cena('Turnos').inimigos.forEach((e) => { e.vida = Math.min(e.vida, 60); }); acelerar(10); autoTurnos()")
    t.cena('Resultado', 14000)
    t.pg.evaluate("acelerar(1)")
    j = t.dados()
    assert j['etapa'] == etapa + 1 and j['xp'] == todos(600 + {4: 100, 5: 120, 6: 150}[etapa]) and j['moedas'] == {4: 12, 5: 20, 6: 22}[etapa], j
    t.fechar()


def preparar_goblins(p, pasta, moedas=12):
    """Luta da etapa 5 parada, com `golpe(i, id, cls)` para soltar um golpe de cada vez."""
    t = Tela(p, pasta, na_floresta(5, moedas=moedas))
    t.ir('Turnos')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)
    t.pg.evaluate("""(async () => { const s = window.S = cena('Turnos'), m = await import('/js/progresso.js'); window.P = m; s.proximo = () => {}; s.esconder(); s.palco.focar();
      window.h = Object.fromEntries(s.herois.map((u) => [u.cls, u]));
      for (const u of s.todos) u.vida = u.max = 900;
      window.golpe = async (i, id, cls, { antes = null, defende = false, erra = false } = {}) => { const e = S.inimigos[i], a = h[cls]; Object.assign(a, { vida: 900, defendendo: defende }); e.vida = 900; e.tonto = erra;
        e.golpe = { id, alvo: a, erguido: id === 'salto' }; const sorte = Math.random; if (erra) Math.random = () => 0;
        const t0 = S.time.now; let chegou = 0, valor = false;
        Object.defineProperty(S, 'guarda', { configurable: true, get: () => valor, set: (v) => { if (valor && !v) chegou = S.time.now - t0; valor = v; } });
        if (antes !== null) { const olhar = () => { if (S.time.now - t0 >= antes) { S.input.emit('pointerdown'); S.events.off('update', olhar); } }; S.events.on('update', olhar); }
        const feito = S.executar(e, e.golpe); Math.random = sorte; await feito;
        return { dano: 900 - a.vida, revide: 900 - e.vida, saco: e.saco, moedas: m.jogo.moedas, chegou: Math.round(chegou), x: Math.round(e.spr.x), casa: e.casa.x, base: e.base ?? null }; }; })()""")
    return t, lambda i, id, cls, **o: t.pg.evaluate('(a) => golpe(...a)', [i, id, cls, o])


def goblins(p, pasta):
    """Cada golpe dos goblins: aparar (o anel fecha junto), defender e errar."""
    t, golpe = preparar_goblins(p, pasta)
    t.pg.evaluate('acelerar(1)')
    CHEGA = {'facada': 615, 'roubo': 615, 'duplo': 615, 'salto': 780}
    for i, id, cls in ((0, 'facada', 'mage'), (0, 'roubo', 'rogue'), (1, 'duplo', 'dwarf'), (1, 'salto', 'warrior')):
        r = golpe(i, id, cls, antes=CHEGA[id] - 110)
        assert r['dano'] == 0 and r['revide'] > 0 and r['saco'] == 0 and r['moedas'] == 12 and r['x'] == r['casa'] and r['base'] is None, (id, r)
        assert abs(r['chegou'] - CHEGA[id]) < 70, (id, 'o anel não fecha na hora', r['chegou'])
        print(id, 'chegou em', r['chegou'], 'ms')
        t.pg.evaluate('acelerar(3)')
        cheio = golpe(i, id, cls)
        if id == 'roubo':
            assert cheio['dano'] > 0 and cheio['saco'] == 5 and cheio['moedas'] == 7, cheio
            t.pg.evaluate("S.devolverMoedas(S.inimigos[0])")
        defendido = golpe(i, id, cls, defende=True)
        assert 0 < defendido['dano'] < cheio['dano'] * 0.75 and defendido['moedas'] == 12, (id, cheio, defendido)
        errado = golpe(i, id, cls, erra=True)
        assert errado['dano'] == 0 and errado['moedas'] == 12 and errado['base'] is None, (id, errado)
        t.pg.evaluate('acelerar(1)')
    t.fechar()


def goblins_moedas(p, pasta):
    """Cancelar o salto, e o roubo: devolução pelo peito e pela queda, perda na derrota."""
    t, golpe = preparar_goblins(p, pasta)
    t.pg.evaluate('acelerar(3)')
    # salto: numa vez só agacha; as pernas cancelam, o peito não; o seguinte sai de qualquer jeito
    r = t.pg.evaluate("""(async () => { const e = S.inimigos[1], a = h.mage; a.vida = 900; const armar = async () => { e.fechadas.clear(); e.golpe = { id: 'salto', alvo: a }; await S.executar(e, e.golpe); };
      e.firme = false; await armar(); const agachou = [e.golpe.erguido, pose(e), a.vida];
      await S.sentir(e, 'nucleo'); const peito = !!e.golpe; await S.sentir(e, 'base'); const pernas = [e.golpe, pose(e), e.firme];
      await armar(); await S.sentir(e, 'base'); const segue = !!e.golpe?.erguido; await S.executar(e, e.golpe); return [agachou, peito, pernas, segue, a.vida < 900]; })()""")
    assert r == [[True, 'hopper-goblin-agachar', 900], True, [None, 'hopper-goblin', True], True, True], r
    # moedas: saem na hora e ficam salvas; o peito devolve; a queda devolve; nunca levam mais do que há
    assert golpe(0, 'roubo', 'mage')['moedas'] == 7 and t.pg.evaluate(LER)['moedas'] == 7
    outro = golpe(0, 'roubo', 'mage')
    assert (outro['saco'], outro['moedas']) == (5, 7), ('quem já carrega não leva mais', outro)
    assert t.pg.evaluate("(async () => { const e = S.inimigos[0]; e.fechadas.clear(); await S.sentir(e, 'nucleo'); return [e.saco, P.jogo.moedas]; })()") == [0, 12]
    t.pg.evaluate("P.jogo.moedas = 3")
    assert golpe(2, 'roubo', 'mage')['saco'] == 3
    assert t.pg.evaluate("(async () => { const e = S.inimigos[2]; e.vida = 0; e.vivo = false; await S.encerrar(); return [e.saco, P.jogo.moedas, S.fim]; })()") == [0, 3, False]
    assert t.pg.evaluate("(async () => { const { decidir } = await import('/js/monstros.js'); const e = S.inimigos[0], g = []; for (const moedas of [0, 50]) for (let i = 0; i < 200; i++) g.push(moedas + decidir(e, { herois: S.livres(), monstros: S.vivos(false), moedas }).id); return [...new Set(g)].sort(); })()") == ['0facada', '50facada', '50roubo']
    # derrota: as moedas levadas ficam perdidas
    assert golpe(0, 'roubo', 'mage')['moedas'] == 0
    t.pg.evaluate("(async () => { S.herois.forEach((u) => { u.vivo = false; u.vida = 0; }); await S.encerrar(); })()")
    assert t.pg.evaluate(LER)['moedas'] == 0
    t.fechar()


def goblins_fotos(p, pasta):
    """Cada golpe no auge, os avisos dos três goblins sem sair da tela, a escolha da parte e a ficha."""
    t = Tela(p, pasta, na_floresta(5, moedas=40, abates={'goblin-scout': 30, 'hopper-goblin': 10}))
    t.ir('Turnos')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)
    t.pg.evaluate("""(() => { const s = window.S = cena('Turnos'); s.proximo = () => {}; s.esconder(); s.palco.focar(); window.h = Object.fromEntries(s.herois.map((u) => [u.cls, u]));
      for (const u of s.todos) u.vida = u.max = 900; const [a, b, c] = s.inimigos; a.golpe = { id: 'roubo', alvo: h.mage }; b.golpe = { id: 'duplo', alvo: h.warrior }; c.golpe = { id: 'facada', alvo: h.dwarf }; s.ativo = h.rogue; })()""")
    t.pg.wait_for_timeout(500)
    t.foto('g0-avisos')
    cortados = "S.inimigos.map((e) => e.aviso.visible && e.aviso.x + e.aviso.width).filter((x) => x > 1280)"
    assert t.pg.evaluate(cortados) == []
    t.pg.evaluate("S.inimigos[1].golpe = { id: 'salto', alvo: h.warrior }; 0")
    t.pg.wait_for_timeout(100)
    assert t.pg.evaluate(cortados) == []
    for n, (i, id, cls, ms) in enumerate(((0, 'facada', 'mage', 600), (0, 'roubo', 'rogue', 760), (1, 'duplo', 'dwarf', 590), (1, 'salto', 'warrior', 500), (1, 'salto', 'warrior', 760))):
        t.pg.evaluate("([i, id, cls, erguido]) => { window.pronto = 0; const e = S.inimigos[i]; e.golpe = { id, alvo: h[cls], erguido }; S.executar(e, e.golpe).then(() => { pronto = 1; }); }", [i, id, cls, id == 'salto'])
        t.pg.wait_for_timeout(ms)
        t.foto(f'g{n + 1}-{id}-{ms}')
        t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
    t.pg.evaluate("(async () => { const e = S.inimigos[1]; e.golpe = { id: 'salto', alvo: h.mage }; await S.executar(e, e.golpe); })()")
    t.pg.wait_for_timeout(500)
    t.foto('g6-agachado')
    t.pg.evaluate("S.ativo = h.rogue; S.mirar(ataquesDe('rogue')[1]); S.aoEscolher(S.inimigos[0]); 0")
    t.pg.wait_for_timeout(700)
    t.foto('g7-partes-goblin')
    assert t.pg.evaluate("S.bPartes.map((b) => b.list[2].text)") == ['Cabeça', 'Peito', 'Pernas']
    t.pg.evaluate("S.esconder(); S.palco.focar(); S.ferirTeste = import('/js/combate.js').then((m) => m.ferir(S, S.inimigos[2], 9999)); 0")
    t.pg.wait_for_timeout(350)
    t.foto('g8-caido')
    t.fechar()


def mago(p, pasta):
    """Goblin Mago: as três ações, o fogo que fica, provocar e a muralha, e o golpe de quem encosta."""
    t = Tela(p, pasta, na_floresta(7, xp=600))
    t.ir('Tatico')
    t.pg.wait_for_timeout(500)
    t.foto('m0-mago')
    d = t.pg.evaluate("window.S = cena('Tatico'); [S.chefe.tex, S.chefe.max, S.chefe.alc, S.chefe.tam]")
    assert d == ['goblin-mage', 950, 4, 1], d
    t.pg.evaluate("S.ocupado = true; for (const u of S.todos) u.vida = u.max = 900; acelerar(2)")
    cai = """window.antes = S.vivos(true).map((h) => h.vida); window.dentro = S.vivos(true).map((h) => !!S.marca.area.has(h.c + ',' + h.r)); window.pronto = 0; S.cuspir().then(() => { pronto = 1; }); 0"""
    certo = "S.vivos(true).every((h, i) => (h.vida < antes[i]) === dentro[i])"
    for tipo, nome in (('bola', 'Bola de fogo'), ('parede', 'Parede de chamas'), ('chamar', 'Chamar batedores')):
        if tipo == 'chamar':
            t.pg.evaluate("window.pronto = 0; Promise.resolve(S.marcar()).then(() => { pronto = 1; }); 0")
            t.pg.wait_for_function('() => window.pronto === 1', timeout=9000)
            t.pg.wait_for_timeout(300)
            assert t.pg.evaluate("[S.batedores(), S.marca, S.nomeMarca.text]") == [2, None, nome]
            t.foto('m2-batedores')
            continue
        r = t.pg.evaluate("(() => { S.marcar(); return [S.marca.tipo, S.marca.area.size, S.vivos(true).some((h) => S.naMarca(h.c, h.r))]; })()")
        assert r[0] == tipo and r[2] and (r[1] in (7, 12) if tipo == 'parede' else 4 <= r[1] <= 9), r
        t.pg.wait_for_timeout(250)
        assert t.pg.evaluate("S.nomeMarca.text") == nome
        t.foto(f'm1-marca-{tipo}')
        t.pg.evaluate(cai)
        t.pg.wait_for_timeout(330)
        t.foto(f'm1-cai-{tipo}')
        t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
        assert t.pg.evaluate(certo), tipo
    # o fogo da parede fica dois turnos, vale para naMarca e fere quem terminar nele
    t.pg.evaluate("S.aviso = ''")
    t.pg.wait_for_timeout(200)
    t.foto('m3-fogo-que-fica')
    assert t.pg.evaluate("S.labaredas.length === S.fogo.area.size * 3 && S.labaredas.every((o) => o.anims.isPlaying)")
    r = t.pg.evaluate("""(async () => { const [c, r] = [...S.fogo.area][0].split(',').map(Number), m = S.vivos(true)[0], fora = S.vivos(true).filter((h) => !S.fogo.area.has(h.c + ',' + h.r));
      const marca = S.naMarca(c, r), vidas = []; for (let i = 0; i < 2; i++) { const antes = S.vivos(true).map((h) => [h.vida, S.fogo.area.has(h.c + ',' + h.r)]); await S.queimar(); vidas.push(S.vivos(true).every((h, k) => (h.vida < antes[k][0]) === antes[k][1])); }
      return [marca, ...vidas, S.fogo, S.naMarca(c, r)]; })()""")
    assert r == [True, True, True, None, False], r
    t.pg.wait_for_function('() => S.labaredas.length === 0', timeout=3000)
    # atravessar o fogo fere uma vez; com volta possível, o caminho desvia; parar nele não fere na hora; e dá para cair no meio
    r = t.pg.evaluate("""(async () => {
      const h = S.vivos(true)[0], sai = [], col = (rs) => new Set(rs.map((r) => '4,' + r)), outros = S.todos.filter((u) => u !== h);
      const antes = outros.map((u) => [u, u.c, u.r]); outros.forEach((u, i) => { u.c = 11; u.r = i; });
      const ir = async (area, c, r, vida = 900) => { h.c = 3; h.r = 3; h.vida = vida; h.vivo = true; h.agiu = false; S.fogo = { area, turnos: 2 }; S.sel = h; S.alcance = S.alcancar(h, 6);
        const passos = []; for (let n = S.alcance.get(c + ',' + r); n?.pai; n = n.pai) passos.push(n.c + ',' + n.r);
        const cruza = passos.slice(1).filter((k) => area.has(k)).length; await S.andar(h, S.alcance, c, r); const v = h.vida; await new Promise((ok) => setTimeout(ok, 300)); return [cruza, vida - v, h.vida === v, h.c + ',' + h.r]; };
      sai.push(await ir(col([0, 1, 2, 3, 4, 5, 6]), 5, 3), await ir(col([3]), 5, 3), await ir(col([0, 1, 2, 3, 4, 5, 6]), 4, 3), await ir(col([0, 1, 2, 3, 4, 5, 6]), 5, 3, 1));
      const caiu = !h.vivo; h.vivo = true; h.vida = 900; h.spr.setAlpha(1); antes.forEach(([u, c, r]) => { u.c = c; u.r = r; }); S.fogo = null; S.soltar(); return [sai, caiu]; })()""")
    (reto, volta, para, cai), caiu = r
    assert reto[0] == 1 and 5 <= reto[1] <= 30 and reto[2:] == [True, '5,3'], r
    assert volta[:2] == [0, 0] and volta[3] == '5,3' and para[1] == 0 and para[3] == '4,3', r
    assert caiu and cai[3] == '4,3', r
    # com dois batedores vivos, ele não chama mais: passa para o golpe seguinte
    assert t.pg.evaluate("(() => { S.marcadas = 2; S.marcar(); const r = [S.marca.tipo, S.batedores()]; S.marca = null; return r; })()") == ['bola', 2]
    # encostado, ele se afasta; provocado, o golpe vai no Guerreiro
    r = t.pg.evaluate("""(async () => { const por = (u, c, r) => { u.c = c; u.r = r; const p = S.pe(u, c, r); u.spr.setPosition(p.x, p.y).setDepth(p.y); };
      S.vivos(false).filter((e) => e !== S.chefe).forEach((e) => { e.vivo = false; e.spr.setVisible(false); });
      const h = Object.fromEntries(S.vivos(true).map((u) => [u.cls, u])); por(S.chefe, 6, 3); por(h.warrior, 5, 3); por(h.dwarf, 0, 0); por(h.mage, 0, 6); por(h.rogue, 1, 1);
      h.warrior.armadura = { corte: 0.4, turnos: 2 }; S.chefe.provocado = { por: h.warrior, turnos: 1 }; const v = h.warrior.vida; S.rodada = 0; await S.vezDosInimigos();
      const d = Math.abs(S.chefe.c - 5) + Math.abs(S.chefe.r - 3); return [d > 1 && d <= 4, h.warrior.vida < v, S.marca?.c, S.marca?.r]; })()""")
    assert r[:2] == [True, True] and r[2:] == [5, 3], r
    t.pg.wait_for_timeout(200)
    t.foto('m4-provocado')
    t.fechar()


def mago_fim(p, pasta):
    """Goblin Mago do começo ao fim, a brasa, a conversa no lugar, a forja acesa e a fala de depois."""
    t = Tela(p, pasta, na_floresta(7, xp=580, moedas=10))
    t.ir('Vila')
    t.pg.wait_for_timeout(500)
    t.foto('m5-lugar-chefe')
    t.pg.evaluate("acelerar(3)")
    x, y = t.pg.evaluate("import('/js/dados.js').then((m) => m.LUGARES[7].saida)")
    t.clicar(x, y - 55)
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
    t.pg.wait_for_timeout(900)
    t.foto('m6-fala-chefe')
    t.conversa()
    t.cena('Tatico')
    t.pg.wait_for_timeout(300)
    assert t.pg.evaluate("cena('Tatico').chefe.max") == 950
    t.pg.evaluate("cena('Tatico').vivos(true).forEach((h) => { h.vida = h.max = 900; h.atk = 90; }); acelerar(10); autoTatico()")
    t.cena('Resultado', 20000)
    t.pg.evaluate("acelerar(1)")
    t.pg.wait_for_timeout(1600)
    t.foto('m7-vitoria')
    j = t.dados()
    assert (j['etapa'], j['xp'], j['brasas'], j['fim2Contado']) == (8, todos(730), 1, False) and j['moedas'] >= 70, j
    t.clicar(640, 640)
    t.cena('Vila')
    assert t.pg.evaluate("cena('Vila').n") == 7
    t.conversa()
    t.pg.wait_for_timeout(300)
    assert t.dados()['fim2Contado']
    # o lugar é da floresta: toca a música dela, e não a da forja
    t.pg.evaluate("import('/js/som.js').then((m) => { window.som = m; })")
    t.pg.wait_for_function("() => window.som?.regiaoTocando()?.startsWith('regiao-floresta-')", timeout=8000)
    for nome in ('Grupo', 'Mochila'):  # as telas de fora continuam com fundo na etapa 8
        t.ir(nome)
    t.ir('Mapa')
    t.pg.wait_for_timeout(500)
    t.foto('m8-mapa-fim')
    assert t.pg.evaluate("[cena('Mapa').seta.visible, cena('Mapa').livre(565, 440), cena('Mapa').objetivo() === cena('Mapa').torre]") == [True, False, True]  # a torre ainda fecha a ponte, e a seta aponta para ela
    t.pg.reload()
    t.preparar()
    t.clicar(640, 440)
    t.cena('Mapa')
    t.ir('Cidade')
    t.pg.wait_for_timeout(600)
    t.foto('m9-forja-acesa')
    assert not t.pg.evaluate("cena('Cidade').children.list.some((o) => o.texture?.key === 'vila-forja-apagada')")
    # primeiro a conversa que revela a história; depois dela, a fala de sempre
    t.pg.evaluate("(() => { const s = cena('Cidade'); s.agir(s.pontos.find((q) => q.quem === 'anciao')); })()")
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=5000)
    t.pg.wait_for_function("() => cena('Dialogo').corpo.text.startsWith('Meu avô falava')", timeout=5000)
    t.conversa()
    t.pg.evaluate("(() => { const s = cena('Cidade'); s.agir(s.pontos.find((q) => q.quem === 'anciao')); })()")
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=5000)
    t.pg.wait_for_function("() => cena('Dialogo').corpo.text.startsWith('A forja acordou')", timeout=5000)
    t.foto('m10-depois')
    t.fechar()


def floresta_celular(p, pasta):
    """No celular deitado: a escolha da parte de um goblin e o Goblin Mago com a área marcada."""
    t = Tela(p, pasta, na_floresta(5), viewport={'width': 844, 'height': 390}, has_touch=True, is_mobile=True, device_scale_factor=2)
    t.ir('Turnos')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)
    t.pg.wait_for_timeout(500)
    t.foto('c0-luta')
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.mirar(ataquesDe(s.ativo.cls)[0]); s.aoEscolher(s.inimigos[1]); })()")
    t.pg.wait_for_timeout(700)
    t.foto('c1-partes')
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.etapa = 7; })")
    t.ir('Tatico')
    t.pg.wait_for_timeout(400)
    t.pg.evaluate("cena('Tatico').marcar()")
    t.pg.wait_for_timeout(500)
    t.foto('c2-mago')
    t.fechar()


# ---- cópia do progresso, seta do objetivo, item melhor, tela de início e volumes ----
def c_progresso(p, pasta):
    """O título não guarda nem traz arquivo (quem guarda é a conta), e o progresso que vem de fora passa pela conferência."""
    jogado = salvo(versao=4, etapa=2, xp=130, moedas=77, dificuldade='dificil', veste={'warrior': {'arma': it('espada-aco', 'raro', m=2)}},
                   bolsa=[it('espadao', 'epico')], pocoes={'pocao-vida': 3}, baus=[0, 2], mapa=[400, 1040])
    rotulos = "(() => { const v = []; const ver = (o) => { if (o.text) v.push(o.text); o.list?.forEach(ver); }; cena('Titulo').children.list.forEach(ver); return v; })()"
    t = Tela(p, pasta, jogado)
    t.foto('c-progresso-titulo')
    textos = t.pg.evaluate(rotulos)
    assert 'Continuar' in textos and 'Verificar versão' in textos and not any('progresso' in x for x in textos), textos
    ler = lambda texto: prog(t, f"return m.lerArquivo({json.dumps(texto)});")
    original = prog(t, "return m.lerSalvo();")
    assert ler(json.dumps(original)) == original
    for conteudo in ('{estragado', 'null', '{"versao":9,"xp":5}', '[1,2]'):
        assert ler(conteudo) is None, conteudo
    j = ler(json.dumps({**original, 'moedas': 10 ** 12, 'etapa': 99, 'xp': -3, 'bolsa': [it('espada-divina'), it('orbe', 'mitico'), it('orbe')]}))
    assert (j['moedas'], j['etapa'], j['xp'], j['bolsa']) == (999999, 0, todos(0), [it('orbe')]), j
    # aparelho sem jogo: o título também não oferece nada disso
    t.pg.evaluate("localStorage.clear()")
    t.pg.reload()
    t.preparar()
    textos = t.pg.evaluate(rotulos)
    assert 'Novo jogo' in textos and not any('progresso' in x for x in textos), textos
    t.fechar()


def c_seta(p, pasta):
    """A seta fica na borda com o lugar fora da tela; tocar leva pelas estradas, outro toque larga e monstro no caminho começa a luta."""
    abrir = lambda etapa: Tela(p, pasta, salvo(versao=4, etapa=etapa, xp=600, mapa=[270, 1150]))

    def no_mapa(t):
        t.ir('Mapa')
        t.pg.wait_for_timeout(600)
        t.pg.evaluate("(() => { const m = cena('Mapa'); m.time.removeAllEvents(); m.soltos.forEach((s) => s.u.spr.setPosition(-999, -999)); m.baus = []; })()")
    seta = "(() => { const m = cena('Mapa'), c = m.cameras.main; return [m.seta.x - c.scrollX, m.seta.y - c.scrollY, m.seta.rotation]; })()"
    onde = "[cena('Mapa').passeio.x, cena('Mapa').passeio.y]"
    t = abrir(5)
    no_mapa(t)
    x, y, giro = t.pg.evaluate(seta)
    assert 40 <= x <= 1240 and abs(y - 130) < 12 and abs(giro) > 2.5, (x, y, giro)  # no alto, apontando para cima
    t.foto('c-seta-borda')
    t.clicar(x, y)
    t.pg.wait_for_timeout(900)
    a = t.pg.evaluate(onde)
    assert t.pg.evaluate("!!cena('Mapa').rota") and a != [392, 1150], a
    t.clicar(900, 600, 300)  # outro toque: larga a rota e vai para onde tocou
    assert t.pg.evaluate("cena('Mapa').rota") is None
    t.pg.wait_for_timeout(300)
    t.clicar(*t.pg.evaluate(seta)[:2], 500)
    t.clicar(1075, 50)  # o botão do som também larga
    t.clicar(860, 220, 500)
    a = t.pg.evaluate(onde)
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate("cena('Mapa').rota") is None and t.pg.evaluate(onde) == a, 'continuou andando'
    # até o fim: passa pelos pontos da estrada e entra no lugar do objetivo
    t.pg.evaluate("window.trilha = []; setInterval(() => { if (ativa('Mapa')) trilha.push([cena('Mapa').passeio.x, cena('Mapa').passeio.y]); }, 30); acelerar(1); 0")
    t.clicar(*t.pg.evaluate(seta)[:2], 100)
    t.cena('Vila', 20000)
    assert t.pg.evaluate("cena('Vila').n") == 5
    for q in ((638, 900), (624, 760)):
        assert t.pg.evaluate("([x, y]) => trilha.some((p) => Math.hypot(p[0] - x, p[1] - y) < 25)", q), q
    t.fechar()
    # o lugar 1 fica na estrada até o 2: de passagem, não se entra nele
    t = abrir(2)
    no_mapa(t)
    x, y, giro = t.pg.evaluate(seta)
    assert abs(giro) < 0.01, giro  # na tela: sobre o lugar, apontando para baixo
    t.clicar(x, y, 100)
    t.cena('Vila', 20000)
    assert t.pg.evaluate("cena('Vila').n") == 2
    # monstro no meio do caminho
    no_mapa(t)
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.passeio.x = 392; m.passeio.y = 1150; m.passeio.lider.spr.setPosition(392, 1150); m.cameras.main.centerOn(392, 1150); m.soltos[0].u.spr.setPosition(580, 1040); m.trava = m.lugares.slice(0, 1); })()")
    t.pg.wait_for_timeout(500)
    t.clicar(*t.pg.evaluate(seta)[:2], 100)
    t.cena('Turnos', 12000)
    t.fechar()


def c_melhor(p, pasta):
    """Ponto no botão do mapa, na aba e no item; "Equipar melhor" troca pela maior peça sem mudar o jeito de usar as mãos."""
    veste = {'warrior': {'arma': it('espada-gasta'), 'apoio': it('warrior-escudo-5')}, 'mage': {'arma': it('cajado-galho')},
             'rogue': {'arma': it('arco-simples'), 'apoio': it('adaga-gasta')}, 'dwarf': {'arma': it('martelo-pedra'), 'apoio': it('martelo-pedra')}}
    bolsa = [it('espadao', 'lendario'), it('espada-aco'), it('warrior-escudo-10'), it('warrior-corpo-5'), it('warrior-corpo-10', 'epico'), it('cajado-cristal'), it('orbe'),
             it('varinha-cristal'), it('adaga-aco'), it('arco-reforcado'), it('martelo-ferro'), it('martelo-ferro', 'raro'), it('martelo-guerra', 'lendario'), it('dwarf-escudo-10')]
    t = Tela(p, pasta, salvo(versao=4, etapa=1, veste=veste, bolsa=bolsa))
    pontos = lambda cena: t.pg.evaluate("""(n) => { const conta = (o) => (o.type === 'Arc' && o.fillColor === 0xf2c46b ? 1 : 0) + (o.list ?? []).reduce((a, f) => a + conta(f), 0);
        return cena(n).children.list.reduce((a, o) => a + conta(o), 0); }""", cena)
    t.ir('Mapa')
    t.pg.wait_for_timeout(600)
    assert pontos('Mapa') == 1
    t.foto('c-melhor-mapa')
    t.ir('Mochila')
    t.pg.wait_for_timeout(450)
    marcados = lambda: t.pg.evaluate("cena('Mochila').casas.list.filter((c) => c.list?.some((o) => o.type === 'Arc')).length")
    abas_ = lambda: t.pg.evaluate("cena('Mochila').esq.list.slice(0, 4).map((c) => c.list.some((o) => o.type === 'Arc'))")
    assert abas_() == [True] * 4, abas_()
    assert marcados() == 4, marcados()  # espada de aço, escudo ornado e os dois peitorais; o espadão é de outro jeito de lutar
    t.foto('c-melhor-mochila')
    for n, x in enumerate((105, 225, 345, 465)):
        t.clicar(x, 150, 200)
        assert t.pg.evaluate("cena('Mochila').bMelhor.ligado"), n
        t.clicar(180, 42, 300)
        assert not t.pg.evaluate("cena('Mochila').bMelhor.ligado") and marcados() == 0, n
    j = t.dados()
    assert j['veste']['warrior'] == {'arma': it('espada-aco'), 'apoio': it('warrior-escudo-10'), 'corpo': it('warrior-corpo-10', 'epico')}, j['veste']['warrior']
    assert j['veste']['mage'] == {'arma': it('cajado-cristal')}, j['veste']['mage']
    assert j['veste']['rogue'] == {'arma': it('arco-reforcado'), 'apoio': it('adaga-aco')}, j['veste']['rogue']
    assert j['veste']['dwarf'] == {'arma': it('martelo-ferro', 'raro'), 'apoio': it('martelo-ferro')}, j['veste']['dwarf']
    tudo = lambda bolsa, veste: sorted(json.dumps(i, sort_keys=True) for i in bolsa + [i for v in veste.values() for i in v.values()])
    assert tudo(j['bolsa'], {k: v for k, v in j['veste'].items() if k not in ('priestess', 'necromancer', 'paladin')}) == tudo(bolsa, veste), 'perdeu ou duplicou'  # o cetro, a lanterna e a Espada gasta deles já vêm vestidos
    assert abas_() == [False] * 4
    t.foto('c-melhor-depois')
    t.ir('Mapa')
    t.pg.wait_for_timeout(500)
    assert pontos('Mapa') == 0
    t.fechar()


IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1'


def c_instalar(p, pasta):
    """O guia da tela de início só aparece no Safari do iPhone fora do app instalado."""
    tem = "cena('Titulo').children.list.some((o) => o.x === 50 && o.y === 50 && o.texture)"
    celular = dict(viewport={'width': 844, 'height': 390}, has_touch=True, is_mobile=True, device_scale_factor=2)
    for ua in (IPHONE.replace('Version/18.5', 'CriOS/140.0'), IPHONE.replace('iPhone; CPU iPhone OS', 'iPad; CPU OS'), None):
        t = Tela(p, pasta, **celular, **({'user_agent': ua} if ua else {}))
        assert not t.pg.evaluate(tem), ua
        t.fechar()
    t = Tela(p, pasta, user_agent=IPHONE, **celular)
    assert t.pg.evaluate(tem)
    t.foto('c-instalar-titulo')

    def tocar(x, y):
        q = t.pg.evaluate("(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.x, r.y, r.width]; })()")
        t.pg.touchscreen.tap(q[0] + x * q[2] / 1280, q[1] + y * q[2] / 1280)
        t.pg.wait_for_timeout(400)
    aberto = lambda: t.pg.evaluate("cena('Titulo').children.list.some((o) => o.depth === 9000)")
    tocar(50, 50)
    assert aberto()
    t.foto('c-instalar-painel')
    tocar(640, 480)  # em cima do "Novo jogo": só fecha
    assert not aberto() and t.pg.evaluate("ativa('Titulo') && !cena('Titulo').saindo")
    # app instalado
    t.pg.add_init_script("Object.defineProperty(navigator, 'standalone', { get: () => true })")
    t.pg.reload()
    t.preparar()
    assert not t.pg.evaluate(tem), 'apareceu no app instalado'
    t.fechar()


def c_volumes(p, pasta):
    """Painel do som: quem estava no mudo continua, música e efeitos em cinco níveis, fica guardado e a cena para enquanto ele está aberto."""
    t = Tela(p, pasta, salvo(etapa=1, xp=30))
    t.pg.evaluate("localStorage.setItem('a-ultima-forja-som', '0')")
    t.pg.reload()
    t.preparar()
    assert t.pg.evaluate("jogo.sound.mute"), 'o mudo antigo não valeu'

    def abrir():
        t.clicar(1230, 50, 300)
        assert t.pg.evaluate("ativa('Volumes')"), 'não abriu'

    def fechar(x=860, y=220):
        t.clicar(x, y, 300)
        assert not t.pg.evaluate("ativa('Volumes')"), 'não fechou'
    estado = lambda: t.pg.evaluate("import('/js/som.js').then((m) => [m.mudo, m.volumes.musica, m.volumes.efeitos])")
    abrir()
    assert t.pg.evaluate("jogo.scene.isPaused('Titulo')")
    t.foto('c-som-mudo')
    t.clicar(640, 240)  # liga
    assert estado() == [False, 5, 5] and not t.pg.evaluate("jogo.sound.mute"), estado()
    t.clicar(470 + 2 * 68, 350)  # música no 2
    t.clicar(470 + 4 * 68, 460)  # efeitos no 4
    assert estado() == [False, 2, 4], estado()
    t.foto('c-som')
    t.pg.wait_for_timeout(1600)
    assert abs(t.volumes()[0] - 0.2) < 0.01, t.volumes()
    fechar()
    assert t.pg.evaluate("ativa('Titulo')")
    t.pg.reload()
    t.preparar()
    assert estado() == [False, 2, 4], estado()
    abrir()
    t.clicar(538, 350)  # 1
    t.clicar(538, 350)  # e de novo: zera
    assert estado()[1] == 0, estado()
    t.pg.wait_for_timeout(1600)
    assert t.volumes()[0] == 0, t.volumes()
    fechar(150, 600)  # tocar fora fecha
    # na luta em turnos, com a câmera aproximada: o painel não se move com ela, e a vez não corre por baixo
    t.pg.evaluate("localStorage.setItem('a-ultima-forja-volumes', '{\"musica\": 99, \"efeitos\": \"x\"}')")
    t.pg.reload()
    t.preparar()
    assert estado() == [False, 5, 5], estado()
    t.ir('Turnos')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)
    t.pg.evaluate("cena('Turnos').mirar(ataquesDe(cena('Turnos').ativo.cls)[0])")
    t.pg.wait_for_timeout(500)
    abrir()
    t.foto('c-som-luta')
    agora = t.pg.evaluate("cena('Turnos').cameras.main.zoom")
    fechar()
    assert t.pg.evaluate("ativa('Turnos') && cena('Turnos').cameras.main.zoom") == agora
    t.mutar()
    assert estado()[0] and t.pg.evaluate("jogo.sound.mute")
    t.fechar()


# ---- melhorias 1, 7, 8, 10 e 14: 2x, fugir, dano previsto, luta automática e aparo no chefe ----
B_RITMO, B_AUTO, B_FUGIR = (1170, 50), (1084, 50), (976, 50)

# luta em turnos parada, com `golpe(i, id, cls, antes)`: toca `antes` ms (do relógio do jogo) depois do começo
B_PARADA = """(() => { const s = window.S = cena('Turnos'); s.proximo = () => {}; s.esconder(); s.palco.focar(); window.h = Object.fromEntries(s.herois.map((u) => [u.cls, u]));
  for (const u of s.todos) u.vida = u.max = 900;
  window.golpe = async (i, id, cls, toque = null) => { const e = S.inimigos[i], a = h[cls]; Object.assign(a, { vida: 900, acido: null, atordoado: false, defendendo: false }); e.vida = 900; e.golpe = { id, alvo: a };
    const t0 = S.time.now, escalas = () => [S.time.timeScale, S.tweens.timeScale, S.anims.globalTimeScale]; let chegou = 0, valor = false, noGolpe = null;
    Object.defineProperty(S, 'guarda', { configurable: true, get: () => valor, set: (v) => { if (valor && !v) { chegou = S.time.now - t0; noGolpe = escalas(); } valor = v; } });
    if (toque !== null) { const olhar = () => { if (S.time.now - t0 >= toque) { S.input.emit('pointerdown'); S.events.off('update', olhar); } }; S.events.on('update', olhar); }
    await S.executar(e, e.golpe);
    return { dano: 900 - a.vida, revide: 900 - e.vida, chegou, noGolpe, resto: S.time.now - t0 - chegou, depois: escalas() }; }; })()"""


def b_ritmo(p, pasta):
    """O botão 1x/2x nas duas lutas: acelera a cena, fica guardado, e o golpe do monstro corre em 1x, com a mesma janela de aparo."""
    t = Tela(p, pasta, salvo(versao=2, etapa=1, xp=70))
    abrir = lambda: (t.pg.evaluate("(() => { const s = cena('Turnos'); delete s.proximo; delete s.guarda; })()"), t.ir('Turnos'), t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000))
    escalas = lambda c='Turnos': t.pg.evaluate("(c) => { const s = cena(c); return [s.time.timeScale, s.tweens.timeScale, s.anims.globalTimeScale, s.ritmo.botao.list[1].text]; }", c)
    t.pg.evaluate('acelerar(null)')
    abrir()
    assert escalas() == [1, 1, 1, '1x'], escalas()
    t.foto('b-ritmo-1x')
    golpe = lambda toque=None: t.pg.evaluate("(v) => golpe(0, 'chicote', 'mage', v)", toque)
    medidas = {}
    for k in (1, 2):
        if k == 2:
            abrir()
            t.clicar(*B_RITMO, 300)
            assert escalas() == [2, 2, 2, '2x'], escalas()
            t.foto('b-ritmo-2x')
        t.pg.evaluate(B_PARADA)
        nada = golpe()
        assert nada['noGolpe'] == [1, 1, 1] and nada['depois'] == [k] * 3 and nada['dano'] > 0, (k, nada)
        # a mesma folga antes do golpe vale ou não vale nos dois; a folga é a medida, porque o quadro atrasa com a máquina ocupada
        for toque, vale in ((nada['chegou'] - 120, True), (nada['chegou'] - 450, False)):
            r = golpe(toque)
            assert (r['dano'] == 0) == vale and (r['revide'] > 0) == vale, (k, toque, r)
        relogio = t.pg.evaluate("new Promise((ok) => { const t0 = performance.now(); S.time.delayedCall(1200, () => ok(performance.now() - t0)); })")
        medidas[k] = (nada['chegou'], nada['resto'], relogio)
    (c1, r1, e1), (c2, r2, e2) = medidas[1], medidas[2]
    assert abs(c1 - c2) < 70, ('o golpe no ar tem de durar o mesmo', medidas)
    assert r2 < r1 * 0.7 and e2 < e1 * 0.65, ('o resto tem de ir em dobro', medidas)
    t.ir('Mapa')
    assert t.pg.evaluate("jogo.anims.globalTimeScale") == 1, 'as animações continuaram em dobro fora da luta'
    assert t.pg.evaluate("localStorage.getItem('a-ultima-forja-ritmo')") == '2'
    t.pg.reload()
    t.preparar()
    t.pg.evaluate('acelerar(null)')
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.etapa = 3; })")
    t.ir('Tatico')
    t.pg.wait_for_timeout(450)
    assert escalas('Tatico') == [2, 2, 2, '2x'], escalas('Tatico')
    t.foto('b-ritmo-chefe')
    t.clicar(*B_RITMO, 200)
    assert escalas('Tatico') == [1, 1, 1, '1x'] and t.pg.evaluate("localStorage.getItem('a-ultima-forja-ritmo')") == '1'
    t.fechar()
    return 'golpe/resto/1200 ms do relógio, em ms: ' + ', '.join(f'{k}x {[round(v) for v in m]}' for k, m in medidas.items())


def b_fugir(p, pasta):
    """Fugir de luta solta: sem XP nem item, vida, MP e poções ficam, o grupo de slimes continua e não pega de novo na hora."""
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=30, pocoes={'pocao-vida': 2}))
    t.ir('Turnos')  # luta da história: sem os botões
    assert t.pg.evaluate("!cena('Turnos').extras")
    t.ir('Mapa')
    t.pg.wait_for_timeout(300)
    encostar = "(() => { const m = cena('Mapa'), s = m.soltos[0]; m.passeio.destino = { get x() { return s.x; }, get y() { return s.y; } }; })()"
    t.pg.evaluate(encostar)
    t.cena('Turnos', 6000)
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)
    antes = t.dados()  # o mapa grava ao sair
    t.foto('b-fugir-luta')
    n = t.pg.evaluate("(() => { const s = window.S = cena('Turnos'), [g, m, l, d] = s.herois; g.vida = 33; m.vida = 21; m.mp = 5; d.vida = 0; d.vivo = false; return s.herois.map((h) => h.cls); })()")
    assert n == GRUPO, n
    # foge com o golpe de um monstro no ar: o que estava em curso não acontece
    t.pg.evaluate("(() => { const e = S.inimigos.at(-1), a = S.herois[0]; e.golpe = { id: 'chicote', alvo: a }; S.vezDoInimigo(e); })()")
    t.pg.wait_for_timeout(120)
    t.clicar(*B_FUGIR, 100)
    t.cena('Mapa')
    d = t.dados()
    assert d['vida']['warrior'] == 33 and d['vida']['mage'] == 21 and d['mp']['mage'] == 5 and d['vida']['dwarf'] > 0, d['vida']
    for campo in ('xp', 'etapa', 'moedas', 'bolsa', 'pocoes', 'abates'):
        assert campo not in antes or d[campo] == antes[campo], (campo, antes.get(campo), d[campo])
    # o grupo de slimes continua lá, e encostado não começa outra luta
    t.pg.evaluate("(() => { const m = cena('Mapa'), s = m.soltos[0]; m.rondar = () => {}; m.trava = []; s.u.spr.setPosition(m.passeio.x, m.passeio.y); window.grudar = setInterval(() => s.u.spr.setPosition(m.passeio.x, m.passeio.y), 30); })()")
    t.pg.wait_for_timeout(1500)
    assert t.pg.evaluate("jogo.scene.isActive('Mapa') && !cena('Mapa').saindo"), 'a luta recomeçou na hora'
    t.foto('b-fugir-mapa')
    t.cena('Turnos', 9000)  # passada a folga, ele volta a pegar
    assert t.pg.evaluate("cena('Turnos').herois[0].vida") == 33
    t.pg.evaluate('clearInterval(window.grudar)')
    t.fechar()


def b_previsto(p, pasta):
    """O número ao lado do golpe anunciado é o dano do sorteio do meio, com tudo o que o corta, e fica vermelho quando derruba."""
    t = Tela(p, pasta, salvo(versao=4, etapa=2, xp=130))
    t.ir('Turnos')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)
    t.pg.wait_for_timeout(500)
    t.foto('b-previsto-menu')
    t.pg.evaluate(B_PARADA)
    ver = """([id, cls, estado]) => new Promise((ok) => { const e = S.inimigos[0], a = h[cls]; Object.assign(a, { vida: 900, acido: null, atordoado: false, defendendo: false, armadura: null, preso: null, pocao: {} }, estado);
      e.golpe = { id, alvo: a }; S.ativo = h.rogue; S.time.delayedCall(80, () => ok(e.previsto?.visible ? [Number(e.previsto.text), e.previsto.style.color] : null)); })"""
    real = """async ([id, cls]) => { const e = S.inimigos[0], a = h[cls], v = a.vida, sorte = Math.random, estado = { acido: a.acido, defendendo: a.defendendo };
      e.golpe = { id, alvo: a, erguido: id === 'martelo' }; e.tonto = false;
      Math.random = () => (new Error().stack.includes('at rolar ') ? 0.5 : sorte()); // só o sorteio do dano: o Phaser dá nome às texturas com este mesmo gerador
      const feito = S.executar(e, e.golpe); await feito; Math.random = sorte; return v - a.vida; }"""
    vistos = {}
    casos = [('nada', 'acido', {}), ('defesa', 'acido', {'defendendo': True}), ('muralha', 'acido', {'armadura': {'corte': 0.4, 'turnos': 2}}),
             ('ácido', 'acido', {'acido': {'turnos': 2, 'dano': 3}}), ('poção', 'acido', {'pocao': {'pocao-protecao': {'corte': 0.3, 'turnos': 3}}}),
             ('dois acertos', 'duplo', {}), ('martelo', 'martelo', {}), ('chicote na defesa', 'chicote', {'defendendo': True}), ('chicote', 'chicote', {})]
    for nome, id, estado in casos:
        n, cor = t.pg.evaluate(ver, [id, 'warrior', estado])
        caiu = t.pg.evaluate(real, [id, 'warrior'])
        assert n == caiu and cor != '#ff5a4a', (nome, n, caiu, cor)
        vistos[nome] = n
    assert vistos['defesa'] < vistos['nada'] and vistos['muralha'] < vistos['nada'] < vistos['ácido'] and vistos['poção'] < vistos['nada'], vistos
    assert vistos['chicote na defesa'] == vistos['chicote'], vistos
    n, cor = t.pg.evaluate(ver, ['martelo', 'mage', {'vida': 3}])
    assert cor == '#ff5a4a', (n, cor)
    assert t.pg.evaluate(ver, ['acido', 'mage', {'vida': 0, 'preso': True}]) is None
    # os três com número, um em vermelho, sem sair do que a câmera mostra com o menu aberto
    t.pg.evaluate("""(() => { for (const u of S.herois) Object.assign(u, { vida: 900, vivo: true, preso: null, defendendo: false, acido: null }); h.mage.vida = 2;
      S.inimigos.forEach((e, i) => { e.golpe = { id: ['chicote', 'martelo', 'acido'][i], alvo: [h.warrior, h.mage, h.dwarf][i] }; }); S.ativo = h.rogue; S.menu(); })()""")
    t.pg.wait_for_timeout(900)
    t.foto('b-previsto-tres')
    fora = t.pg.evaluate("(() => { const v = S.cameras.main.worldView; return S.inimigos.map((e) => e.previsto.getBounds()).filter((b) => b.right > v.right || b.top < v.top).length; })()")
    assert fora == 0, fora
    t.fechar()
    return str(vistos)


# Dos golpes menores de cada monstro (`e.menores`), os que faltam, os que saem da câmera e os que caem num nome ou em outro anúncio.
MENORES_RUINS = """(quantos) => { const s = cena('Turnos'), v = s.cameras.main.worldView, caixa = (c) => { const r = c.getBounds(); return { x: r.x, y: r.y, right: r.right, bottom: r.bottom }; };
  const cx = (q, r) => Math.min(q.right, r.right) > Math.max(q.x, r.x) + 2 && Math.min(q.bottom, r.bottom) > Math.max(q.y, r.y) + 5; // 5: a folga vazia em volta da letra
  const linha = (m) => { const a = caixa(m.rosto), n = caixa(m.dano); return { x: a.x - 35, y: a.y, right: n.right, bottom: a.bottom }; };
  const out = [];
  s.inimigos.forEach((e, i) => e.menores.slice(0, quantos).forEach((m, k) => {
    if (!m.rosto.visible) return out.push([i, k, 'falta']);
    const q = linha(m); if (q.right > v.right) out.push([i, k, 'borda', q.right, v.right]);
    s.inimigos.forEach((o, j) => { for (const [n, c] of [['nome', o.rotulo], ['golpe', o.aviso], ...(o !== e ? [['retrato', o.rosto], ['dano', o.previsto]] : [])]) if (c?.visible && cx(q, caixa(c))) out.push([i, k, n, j, q, caixa(c)]);
      if (o !== e && cx(q, { x: o.casa.x - o.alt * 0.4, right: o.casa.x + o.alt * 0.4, y: o.casa.y - o.alt * 0.9, bottom: o.casa.y })) out.push([i, k, 'corpo', j, q]);
      o.menores.forEach((w, z) => { if (w !== m && w.rosto.visible && cx(q, linha(w))) out.push([i, k, 'menor', j, z, q, linha(w)]); }); });
  }));
  return out; }"""


def b_seguinte(p, pasta, grupos=(['skeleton-warrior'] * 3,)):
    """O segundo golpe da vez não cai em cima do nome do monstro nem sai da tela, com o menu aberto e fechado."""
    t = com_runas(p, pasta, etapa=16)
    ruins = []
    for grupo in grupos:
        solta(t, grupo)
        t.pg.wait_for_timeout(900)
        for menu in (True, False):
            for com_alvo in (False, True):
                t.pg.evaluate("""([menu, alvo]) => { const s = cena('Turnos'); if (!menu) s.esconder();
              s.inimigos.forEach((e) => { const osso = e.tex === 'skeleton-warrior'; e.golpe = osso && !alvo ? { id: 'escudo' } : { id: osso ? 'espadada' : 'montante', alvo: s.herois[0] }; e.depois = [{ id: osso ? 'espadada' : 'montante', alvo: s.herois[0] }]; }); }""", [menu, com_alvo])
                t.pg.wait_for_timeout(900)
                t.foto(f'b-seguinte-{grupo[0]}-{len(grupo)}-{int(menu)}{int(com_alvo)}')
                ruins += [(grupo, menu, com_alvo, x) for x in t.pg.evaluate(MENORES_RUINS, 1)]
    assert not ruins, ruins
    t.fechar()


def b_tres_digitos(p, pasta):
    """Com dano de três dígitos, o anúncio inteiro (nome, retrato e os números de todos os golpes) fica dentro do que a câmera mostra."""
    ruins = []
    for etapa in (24, 25, 26, 18, 22):  # as três da Montanha e duas da Mina
        t = Tela(p, pasta, salvo_neve(etapa))
        t.ir('Turnos')
        t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=12000)
        t.pg.evaluate("(() => { const s = cena('Turnos'); for (const h of s.herois) h.vida = h.max = 9000; })()")
        for menu in (True, False):
            # cada monstro anuncia todos os golpes que dá na vez, no mesmo herói, com o ataque alto
            t.pg.evaluate("""(menu) => { const s = cena('Turnos'); if (!menu) s.esconder();
              for (const e of s.inimigos) { e.atk = 400; const id = e.golpes.find((g) => !['fusao', 'chamar', 'grito'].includes(g)); e.golpe = { id, alvo: s.herois[0] }; e.depois = [{ id, alvo: s.herois[0] }]; } }""", menu)
            t.pg.wait_for_timeout(500)
            t.foto(f'tres-digitos-{etapa}-{int(menu)}')
            d, fora = t.pg.evaluate("""(() => { const s = cena('Turnos'), v = s.cameras.main.worldView;
              const textos = s.inimigos.flatMap((e) => [e.previsto, ...e.menores.map((m) => m.dano)]).filter((c) => c?.visible);
              return [textos.map((c) => c.text.length), s.inimigos.flatMap((e, i) => [e.aviso, e.rosto, e.previsto, ...e.menores.flatMap((m) => [m.rosto, m.dano])].filter((c) => c?.visible)
                .map((c) => [i, c.text ?? c.texture.key, Math.round(c.getBounds().right), Math.round(v.right)]).filter(([, , r, borda]) => r > borda))]; })()""")
            assert len(d) >= 2 * len(t.pg.evaluate("cena('Turnos').inimigos.map(() => 0)")) and min(d) >= 3, (etapa, menu, d)
            ruins += [(etapa, menu, x) for x in fora + t.pg.evaluate(MENORES_RUINS, 1)]
        t.fechar()
    assert not ruins, ruins


def agressivo_terceiro(p, pasta, nome='', grupos=((['skeleton-warrior'] * 3, ['espadada'] * 3), (['blue-slime'] * 3, ['martelo', 'chicote', 'chicote'])), **ctx):
    """Com três ações, os três golpes ficam anunciados, sem cair em nome nem em outro anúncio; o vermelho soma os que vêm antes."""
    t = com_runas(p, pasta, etapa=16, xp=todos(1950)) if not ctx else Tela(p, pasta, salvo(versao=5, etapa=16, xp=todos(1950), torre='aberta'), **ctx)
    ruins = []
    for grupo, golpes in grupos:
        solta(t, grupo)
        assert t.pg.evaluate("cena('Turnos').inimigos.map((u) => u.cargasMax)") == [3] * 3
        for menu in (True, False):
            t.pg.evaluate("""([menu, ids]) => { const s = cena('Turnos'); if (!menu) s.esconder(); for (const h of s.herois) h.vida = h.max = 900;
              s.inimigos.forEach((e) => { [e.golpe, ...e.depois] = ids.map((id) => ({ id, alvo: s.herois[0] })); }); }""", [menu, golpes])
            t.pg.wait_for_timeout(900)
            t.foto(f'terceiro{nome}-{grupo[0]}-{int(menu)}')
            ruins += [(grupo[0], menu, x) for x in t.pg.evaluate(MENORES_RUINS, 2)]
    assert not ruins, ruins
    # a vida que aguenta dois golpes e não três: só o terceiro fica vermelho
    cores = t.pg.evaluate("""() => new Promise((ok) => { const s = cena('Turnos'), h = s.herois[0], e = s.inimigos[0]; [e.golpe, ...e.depois] = [1, 2, 3].map(() => ({ id: e.golpes.includes('martelo') ? 'chicote' : e.golpes.includes('escudo') ? 'espadada' : e.golpes[0] === 'soco' ? 'tremor' : e.golpes[0], alvo: h }));
      s.time.delayedCall(80, () => { h.vida = Number(e.previsto.text) * 2 + 1; s.time.delayedCall(80, () => ok([e.previsto, ...e.menores.map((m) => m.dano)].map((c) => c.style.color === '#ff5a4a'))); }); })""")
    assert cores == [False, False, True], cores
    t.fechar()


def b_auto(p, pasta):
    """Auto, só na luta solta: ataca o mais fraco, guarda o MP, defende quando precisa, desliga com alguém fraco e não fica guardado."""
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=60, pocoes={'pocao-vida': 2}))
    t.ir('Mapa')
    solta = "(async () => { const d = await import('/js/dados.js'); cena('Mapa').scene.start('Turnos', { solta: d.lutaSolta(['green-slime', 'blue-slime', 'green-slime']) }); })()"
    t.pg.evaluate(solta)
    t.cena('Turnos')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)
    d = t.pg.evaluate("""(async () => { const s = cena('Turnos'), { jogarSozinho } = await import('/js/solta.js'), h = Object.fromEntries(s.herois.map((u) => [u.cls, u]));
      const [agir, defender] = [s.agir, s.defender], feito = [];
      s.agir = (u, alvos, golpe, parte) => feito.push([golpe.nome, alvos.length, s.inimigos.indexOf(alvos[0]), parte]); s.defender = () => feito.push('defender');
      s.inimigos.forEach((e, i) => { e.vida = [30, 20, 40][i]; e.golpe = null; });
      const vez = (cls, k = {}) => { const u = h[cls]; Object.assign(u, { vida: u.max, mp: u.mpMax }, k); s.ativo = u; jogarSozinho(s); };
      vez('mage'); vez('mage', { mp: Math.ceil(h.mage.mpMax * 0.6) - 1 }); vez('rogue', { mp: 0 }); vez('warrior');
      s.inimigos[1].fechadas.add('nucleo'); vez('dwarf', { mp: 0 }); s.inimigos[1].fechadas.clear();
      s.inimigos[0].golpe = { id: 'chicote', alvo: h.warrior }; vez('warrior', { vida: Math.floor(h.warrior.max * 0.34), mp: 0 }); vez('warrior', { vida: Math.ceil(h.warrior.max * 0.36), mp: 0 });
      const runico = s.runico; s.runico = (u, alvo) => feito.push(['runico', u.carga, s.inimigos.indexOf(alvo)]); // carregado, sai antes da habilidade
      h.dwarf.runico = { id: 'fogo' }; vez('dwarf', { carga: 2, mp: 0 }); vez('dwarf', { carga: 3 }); Object.assign(h.dwarf, { runico: null, carga: 0 });
      Object.assign(s, { agir, defender, runico }); for (const u of s.herois) Object.assign(u, { vida: u.max, mp: u.mpMax }); s.ativo = h.rogue; s.menu(); return feito; })()""")
    assert d == [['Chama', 3, 1, None], ['Atacar', 1, 1, 'nucleo'], ['Arco', 1, 1, 'nucleo'], ['Golpe forte', 1, 1, 'nucleo'], ['Atacar', 1, 1, 'cabeca'], 'defender', ['Atacar', 1, 1, 'nucleo'], ['Atacar', 1, 1, 'nucleo'], ['runico', 3, 1]], d
    t.pg.wait_for_timeout(700)
    t.foto('b-auto-desligado')
    # alguém abaixo de 30%: desliga sozinha, e o botão apaga
    r = t.pg.evaluate("""new Promise((ok) => { const s = cena('Turnos'), u = s.herois[1]; s.auto = true; u.vida = Math.floor(u.max * 0.29);
      s.time.delayedCall(80, () => { ok([s.auto, s.extras.bAuto.ligado]); u.vida = u.max; }); })""")
    assert r == [False, False], r
    t.pg.wait_for_timeout(200)
    # ligada com o menu aberto, joga a luta até o fim sem mais nenhum toque
    t.pg.evaluate("(() => { const s = window.S = cena('Turnos'); for (const e of s.inimigos) { e.vida = 70; e.atk = 2; } window.toques = 0; const m = s.menu.bind(s); s.menu = () => { m(); if (s.bs[0].visible) window.toques += 1; }; })()")
    t.clicar(*B_AUTO, 250)
    t.foto('b-auto-ligado')
    r = t.pg.evaluate("[S.auto, S.bs.some((b) => b.visible), S.extras.bAuto.visible, S.fim]")
    assert r[:2] == [True, False], r
    t.pg.evaluate("acelerar(10)")
    t.cena('Resultado', 20000)
    r = [t.pg.evaluate("window.toques"), t.dados()['pocoes']['pocao-vida'], t.pg.evaluate("S.toque")]
    assert r[0] == 0 and r[1] in (2, 3) and r[2] is None, r  # 3: uma poção que caiu na luta
    t.pg.evaluate("acelerar(1)")
    t.pg.evaluate("(async () => { const d = await import('/js/dados.js'); cena('Resultado').scene.start('Turnos', { solta: d.lutaSolta(['green-slime']) }); })()")
    t.cena('Turnos')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)
    assert t.pg.evaluate("cena('Turnos').auto") is False, 'a luta automática ficou guardada'
    # escolhendo a parte, a ficha ocupa o alto: Auto e Fugir saem, o 1x fica ao lado dela
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.mirar(ataquesDe(s.ativo.cls)[0]); })()")
    t.pg.wait_for_timeout(700)
    t.foto('b-auto-ficha')
    r = t.pg.evaluate("(() => { const s = cena('Turnos'); return [s.extras.bAuto.visible, s.extras.bFugir.visible, s.ritmo.botao.visible, s.ficha.list[0].getBounds().right, s.ritmo.botao.x - 28]; })()")
    assert r[:3] == [False, False, True] and r[3] - 6 <= r[4], r  # 6 px: a folga da sombra da chapa
    t.fechar()


# chefe parado; `golpe(quem, cls, toque)`: `quem` bate em `cls`, tocando `toque` ms depois do começo
B_CHEFE = """(() => { const s = window.S = cena('Tatico'); s.ocupado = true; window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u]));
  window.por = (u, c, r) => { u.c = c; u.r = r; const p = s.pe(u, c, r); u.spr.setPosition(p.x, p.y).setDepth(p.y); };
  for (const u of s.todos) u.vida = u.max = 900;
  window.golpe = async (quem, cls, toque = null) => { const e = window[quem] ?? s.chefe, a = h[cls]; a.vida = 900; e.vida = 900;
    const t0 = s.time.now; let chegou = 0, anel = 0, valor = false, noGolpe = null;
    Object.defineProperty(s, 'guarda', { configurable: true, get: () => valor, set: (v) => { if (valor && !v) { chegou = s.time.now - t0; anel = s.anelAte - t0; noGolpe = s.time.timeScale; } valor = v; } });
    if (toque !== null) { const olhar = () => { if (s.time.now - t0 >= toque) { s.input.emit('pointerdown'); s.events.off('update', olhar); } }; s.events.on('update', olhar); }
    await s.bater(e, a);
    return { dano: 900 - a.vida, revide: 900 - e.vida, chegou: Math.round(chegou), anel: Math.round(anel), noGolpe }; }; })()"""


def conferir_aparo(t, tempos, quem, cls, alcanca, nome):
    golpe = lambda toque=None: t.pg.evaluate('(a) => golpe(...a)', [quem, cls, toque])
    golpe()  # o primeiro cria os quadros das poses e sai mais lento
    nada = golpe()
    assert nada['dano'] > 0 and not nada['revide'] and nada['noGolpe'] == 1, (nome, nada)
    assert abs(nada['chegou'] - nada['anel']) < 90, (nome, 'o anel não fecha na hora', nada)
    certo = golpe(nada['chegou'] - 110)
    assert certo['dano'] == 0 and (certo['revide'] > 0) == alcanca, (nome, certo)
    cedo = golpe(nada['chegou'] - 500)
    assert cedo['dano'] > 0 and not cedo['revide'], (nome, cedo)
    tempos[nome] = nada['chegou']


def b_chefe_aparar(p, pasta):
    """No chefe, o golpe de um alvo só se apara, com revide ao alcance; as áreas marcadas não."""
    t = Tela(p, pasta, salvo(etapa=3, xp=130))
    t.pg.evaluate("localStorage.setItem('a-ultima-forja-ritmo', '2'); acelerar(null)")
    tempos = {}

    t.ir('Tatico')
    t.pg.wait_for_timeout(450)
    t.pg.evaluate(B_CHEFE)
    t.pg.evaluate("por(S.chefe, 5, 2); por(h.warrior, 4, 3); por(h.mage, 2, 2); window.slime = S.inimigo('green-slime', 4, 2, 1, 3); slime.vida = slime.max = 900")
    conferir_aparo(t, tempos, 'chefe', 'warrior', True, 'punho')
    conferir_aparo(t, tempos, 'slime', 'warrior', True, 'chicote')
    t.pg.evaluate("window.pronto = 0; golpe('chefe', 'warrior').then(() => { pronto = 1; }); 0")
    t.pg.wait_for_timeout(1100)
    t.foto('b-chefe-anel')
    t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
    # área marcada: tocar não adianta
    r = t.pg.evaluate("""(async () => { S.marcar(); const dentro = S.vivos(true).filter((u) => S.naMarca(u.c, u.r)); for (const u of dentro) u.vida = 900; const olhar = () => S.input.emit('pointerdown'); S.events.on('update', olhar);
      await S.cuspir(); S.events.off('update', olhar); return dentro.map((u) => 900 - u.vida); })()""")
    assert r and all(x > 0 for x in r), r
    assert t.pg.evaluate("S.time.timeScale") == 2
    t.fechar()
    return f'acerto em ms: {tempos}'


def b_mago_aparar(p, pasta):
    """O mesmo no Goblin Mago: a bola de fogo de perto espera o anel, a de longe não tem revide fora do alcance, e o batedor."""
    t = Tela(p, pasta, salvo(versao=3, etapa=7, xp=600))
    t.pg.evaluate("localStorage.setItem('a-ultima-forja-ritmo', '2'); acelerar(null)")
    tempos = {}
    t.ir('Tatico')
    t.pg.wait_for_timeout(450)
    t.pg.evaluate(B_CHEFE)
    t.pg.evaluate("por(S.chefe, 7, 3); por(h.warrior, 6, 3); por(h.dwarf, 2, 3); window.batedor = S.inimigo('goblin-scout', 6, 4, 1, 3); batedor.vida = batedor.max = 900")
    conferir_aparo(t, tempos, 'chefe', 'warrior', True, 'fogo de perto')
    conferir_aparo(t, tempos, 'chefe', 'dwarf', False, 'fogo de longe')
    conferir_aparo(t, tempos, 'batedor', 'warrior', True, 'facada')
    t.pg.wait_for_timeout(300)
    t.foto('b-chefe-mago')
    assert t.pg.evaluate("S.time.timeScale") == 2
    t.pg.evaluate("localStorage.removeItem('a-ultima-forja-ritmo')")
    t.fechar()
    return f'acerto em ms: {tempos}'


# ---- a defesa do Posto da Floresta (defesa.js) ----
SETE_HEROIS = [*GRUPO, 'priestess', 'necromancer', 'paladin']


def salvo_posto(torres=0, soldados=0, obra='serraria', nivel=1, **k):
    """Nível 6 (o piso da defesa), com a obra do lugar 4 atacada."""
    time = [{'tipo': t, 'dePe': True} for t in ('guerreiro', 'arqueiro', 'anao', 'mago')[:soldados]]
    obras = {'4': {'tipo': obra, 'nivel': nivel}, **({'5': {'tipo': 'quartel', 'nivel': 2}} if soldados and obra != 'quartel' else {})}  # time sem quartel não se lê
    postos = {'floresta': {'madeira': 0, 'torres': torres, 'obras': obras, 'time': time, 'lutas': 0,
                           'ataque': {'lugar': 4, 'elite': 'goblin-tormenta'}}}
    return salvo(**{'versao': 6, 'liberados': GRUPO, 'etapa': 10, 'xp': todos(950), 'brasas': 1, 'torre': 'aberta', 'fim2Contado': True, 'mapa': None,
                    'moedas': 100, 'postos': postos, **k})


def na_defesa(p, pasta, torres=0, soldados=0, casas=None, antes=None, **k):
    """A defesa aberta, com a primeira onda em campo. `S` é a cena, `h` os heróis, `por` move uma unidade. `antes`: JS antes de abrir a luta."""
    ctx = {c: k.pop(c) for c in ('viewport', 'has_touch', 'is_mobile', 'device_scale_factor') if c in k}
    t = Tela(p, pasta, salvo_posto(torres, soldados, **k), **ctx)
    if antes:
        t.pg.evaluate(antes)
    abrir_defesa(t, casas)
    return t


def abrir_defesa(t, casas=None):
    t.pg.evaluate("(() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); })()")
    t.pg.wait_for_timeout(80)
    t.pg.evaluate("(torres) => { jogo.scene.start('Tatico', { defesa: 'floresta', ...(torres && { torres }) }); }", casas)
    t.cena('Tatico')
    t.pg.wait_for_function("() => cena('Tatico').obra && !cena('Tatico').ocupado", timeout=9000)
    t.pg.wait_for_timeout(250)
    t.pg.evaluate("""(() => { const s = window.S = cena('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u]));
      window.por = (u, c, r) => { u.c = c; u.r = r; const q = s.pe(u, c, r); u.spr.setPosition(q.x, q.y).setDepth(q.y); }; })()""")


ONDA = "({ vivos: S.vivos(false).map((u) => u.tex).sort(), fila: S.fila.length, texto: S.nomeChefe.text, fim: S.fim, rodada: S.rodada })"
# derruba `n` monstros (todos, sem `n`) sem passar pelo golpe
DERRUBAR = "(n) => { for (const u of S.vivos(false).slice(0, n ?? 99)) { u.vivo = false; u.spr.setVisible(false); } }"


def vez_deles(t):
    esperar(t, "S.vezDosInimigos()", 20000)


def posto_luta_ondas(p, pasta):
    """Três ondas nas rodadas 1, 3 e 5, no máximo cinco vivos, o resto na rodada seguinte, e a vitória só sem nada por vir."""
    t = na_defesa(p, pasta)
    obra = t.pg.evaluate("[S.obra.c, S.obra.r, S.obra.tam, S.obra.max, S.obra.spr.texture.key]")
    assert obra == [0, 2, 2, 300, 'posto-serraria-1'], obra
    herois = t.pg.evaluate("S.vivos(true).map((u) => u.c)")
    assert set(herois) <= {2, 3} and len(herois) == 4, herois
    assert t.pg.evaluate("[S.chefe, S.vivos(false).every((u) => u.c >= 10), S.vigias.length]") == [None, True, 0]
    d = t.pg.evaluate(ONDA)
    assert d == {'vivos': ['goblin-scout'] * 2, 'fila': 0, 'texto': 'Onda 1 de 3', 'fim': False, 'rodada': 0}, d
    t.pg.evaluate("S.bater = async () => {}; acelerar(6); 0")  # sem golpes: só a entrada das ondas
    vez_deles(t)
    assert t.pg.evaluate(ONDA)['vivos'] == ['goblin-scout'] * 2, 'a segunda onda é só na rodada 3'
    vez_deles(t)
    d = t.pg.evaluate(ONDA)
    assert len(d['vivos']) == 5 and d['texto'] == 'Onda 2 de 3' and d['fila'] == 0, d
    vez_deles(t)
    vez_deles(t)
    d = t.pg.evaluate(ONDA)
    assert len(d['vivos']) == 5 and d['fila'] == 3 and d['texto'] == 'Onda 3 de 3' and d['rodada'] == 4, ('o teto é de cinco vivos', d)
    t.pg.evaluate(f"({DERRUBAR})(2)")
    vez_deles(t)
    d = t.pg.evaluate(ONDA)
    assert len(d['vivos']) == 5 and d['fila'] == 1, ('o que passou entra na rodada seguinte', d)
    t.pg.evaluate(f"({DERRUBAR})()")
    assert t.pg.evaluate("[S.acabou(), S.fim]") == [False, False], 'ainda há um por entrar'
    vez_deles(t)
    d = t.pg.evaluate(ONDA)
    assert d['vivos'] == ['goblin-tormenta'] and d['fila'] == 0, ('o elite é o último', d)
    t.pg.evaluate(f"({DERRUBAR})()")
    assert t.pg.evaluate("S.acabou()")
    t.cena('Resultado')
    t.fechar()


def posto_luta_forca(p, pasta):
    """Os monstros da defesa têm 30% a mais de vida e ataque só no Padrão. E abrir o mapa com a defesa em curso é perdê-la."""
    medido = {}
    for d in ('facil', 'padrao', 'dificil'):
        t = na_defesa(p, pasta, dificuldade=d)
        medido[d] = t.pg.evaluate("""Promise.all([import('/js/dados.js'), import('/js/progresso.js')]).then(([D, P]) => { const u = S.vivos(false)[0], f = P.forcaDosMonstros(), m = D.INIMIGOS[u.tex];
          const k = D.fatorNaLuta({ ...S.luta, inimigos: [u.tex] }, 0); return [u.max / (m.vida * k * f.vida), u.atk / (m.atk * k * f.atk)]; })""")
        if d == 'padrao':
            t.pg.evaluate("(() => { S.scene.start('Mapa'); })()")
            t.pg.wait_for_function("() => cena('Mapa').scene.isActive() && cena('Mapa').lugares?.length > 4", timeout=9000)
            s = t.dados()
            assert s['postos']['floresta']['ataque'] is None and s['postos']['floresta']['obras']['4']['danificada'] is True and s['vida'] and 'luta' not in s, s['postos']
        t.fechar()
    for d, certo in (('facil', 1), ('padrao', 1.3), ('dificil', 1)):
        assert all(abs(x - certo) < 0.02 for x in medido[d]), medido


def posto_luta_soldados(p, pasta):
    """Os soldados tiram monstros das duas primeiras ondas; a onda que eles esvaziam é pulada. A obra e a torre crescem com o grupo."""
    t = na_defesa(p, pasta, soldados=4)
    assert t.pg.evaluate("[S.vivos(false).length, S.ondas.map((o) => o.monstros.length)]") == [1, [2, 3]]
    t.fechar()
    t = na_defesa(p, pasta, soldados=4, antes="import('/js/postos.js').then((m) => { m.DEFESA.soldados = 1; })")
    d = t.pg.evaluate(ONDA)
    assert d['vivos'] == ['hopper-goblin'] and d['texto'] == 'Onda 2 de 3', ('a primeira onda ficou vazia: entra a segunda, já', d)
    t.pg.evaluate("S.bater = async () => {}; acelerar(6); 0")
    vez_deles(t)
    vez_deles(t)
    assert t.pg.evaluate(ONDA)['texto'] == 'Onda 3 de 3'
    t.fechar()
    # Quartel danificado não ajuda outra obra; o atacado, sim: é ele que se defende
    quebra = "import('/js/progresso.js').then((m) => { m.jogo.postos.floresta.obras[%d].danificada = true; })"
    t = na_defesa(p, pasta, soldados=4, antes=quebra % 5)
    assert t.pg.evaluate("[S.vivos(false).length, S.ondas.map((o) => o.monstros.length)]") == [2, [3, 3]]
    t.fechar()
    t = na_defesa(p, pasta, soldados=4, obra='quartel', nivel=2)
    assert t.pg.evaluate("[S.vivos(false).length, S.ondas.map((o) => o.monstros.length)]") == [1, [2, 3]]
    t.fechar()
    # nível 9 no Difícil: 300 e 14 sobem com o grupo, e a dificuldade não mexe neles
    t = na_defesa(p, pasta, torres=2, xp=todos(2600), dificuldade='dificil')
    nivel = t.pg.evaluate("S.luta.piso")
    k = (1 + .18 * (nivel - 1)) / (1 + .18 * 5)
    assert nivel > 6 and t.pg.evaluate("[S.obra.max, S.vigias[0].atk]") == [round(300 * k), round(14 * k)], (nivel, t.pg.evaluate("[S.obra.max, S.vigias[0].atk]"))
    t.fechar()


def posto_luta_alvo(p, pasta):
    """O monstro vai na obra; com herói encostado, no herói; provocado, em quem provocou. O Saltador salta e corta duas vezes."""
    t = na_defesa(p, pasta)
    t.pg.evaluate("""(() => { const u = S.vivos(false); u[1].vivo = false; u[1].spr.setVisible(false); window.M = u[0]; S.ondas = [];
      for (const x of S.vivos(true)) { x.vida = x.max = 900; } window.lugar = () => { por(h.warrior, 7, 0); por(h.mage, 7, 6); por(h.rogue, 9, 0); por(h.dwarf, 9, 6); };
      window.vidas = () => ({ obra: S.obra.vida, ...Object.fromEntries(Object.entries(h).map(([k, x]) => [k, x.vida])) }); window.cheio = () => { for (const x of [S.obra, ...S.vivos(true)]) x.vida = x.max; }; })()""")
    t.pg.evaluate("acelerar(6); lugar(); por(M, 4, 2); cheio()")
    vez_deles(t)
    d, m = t.pg.evaluate("vidas()"), t.pg.evaluate("[M.c, M.r]")
    assert d['obra'] < 300 and all(d[c] == 900 for c in GRUPO) and m[0] == 2, ('sem ninguém encostado, a obra', d, m)
    t.pg.evaluate("lugar(); por(M, 2, 2); por(h.dwarf, 3, 2); cheio()")  # encostado na obra e no Anão
    vez_deles(t)
    d = t.pg.evaluate("vidas()")
    assert d['dwarf'] < 900 and d['obra'] == 300, ('herói encostado vem antes da obra', d)
    # encostado nos dois, com o Anão mais fraco: sem a provocação seria ele
    t.pg.evaluate("lugar(); por(M, 4, 3); por(h.dwarf, 3, 3); por(h.warrior, 5, 3); M.provocado = { por: h.warrior, turnos: 3 }; cheio(); h.dwarf.vida = 500")
    vez_deles(t)
    d = t.pg.evaluate("vidas()")
    assert d['warrior'] < 900 and d['dwarf'] == 500 and d['obra'] == 300, ('quem provocou vem antes do encostado', d)
    # o Saltador: corte duplo, ou agacha numa vez e salta na outra
    t.pg.evaluate("""(async () => { lugar(); await S.entrar('hopper-goblin', 2, 2, 3); window.H = S.em(2, 2); M.vivo = false; M.spr.setVisible(false);
      window.azar = (await import('/js/sorte.js')).trocarSorte; cheio(); })()""")
    t.pg.wait_for_function("() => window.H && !H.spr.isTweening", timeout=5000)
    t.pg.evaluate("azar(() => 0.1); S.anelAte = null; 0")
    esperar(t, "S.bater(H, S.obra)")
    assert t.pg.evaluate("[S.obra.vida, H.agachado, H.base]") == [300, True, 'agachar'], 'primeiro agacha'
    esperar(t, "S.bater(H, S.obra)")
    salto = t.pg.evaluate("300 - S.obra.vida"), t.pg.evaluate("H.atk")
    assert abs(salto[0] - 2 * salto[1]) <= salto[1] * .4 and not t.pg.evaluate("H.agachado || !!H.base"), salto
    t.pg.evaluate("azar(() => 0.9); cheio()")
    t.pg.evaluate("window.golpes = 0; const f = S.obra.estrutura; S.obra.estrutura = () => { golpes += 1; f(); }; 0")
    esperar(t, "S.bater(H, S.obra)")
    assert t.pg.evaluate("golpes") == 2 and t.pg.evaluate("S.obra.vida") < 300, t.pg.evaluate("golpes")
    assert t.pg.evaluate("S.anelAte === null && !S.guarda"), 'a obra não apara'
    # na vez dos monstros, com as duas cargas: agachar toma a vez, e o salto só vem na seguinte
    t.pg.evaluate("lugar(); por(H, 2, 2); H.agachado = false; H.cargas = H.cargasMax; azar(() => 0.1); cheio()")
    vez_deles(t)
    assert t.pg.evaluate("[S.obra.vida, H.agachado]") == [300, True], ('agachou e saltou na mesma vez', t.pg.evaluate("[S.obra.vida, H.agachado]"))
    vez_deles(t)
    assert t.pg.evaluate("S.obra.vida") < 300
    t.fechar()


def posto_luta_retomar(p, pasta):
    """Fechar o jogo no meio da defesa: "Continuar" recomeça a defesa, no meio da história e depois do fim dela, e o ataque segue esperando."""
    for etapa in (10, 24):
        t = na_defesa(p, pasta, torres=1, etapa=etapa)
        antes = t.dados()
        assert antes['luta']['defesa'] == 'floresta', antes['luta']
        t.pg.reload()
        t.cena('Titulo')
        t.clicar(640, 440)  # Continuar
        t.cena('Tatico')
        t.pg.wait_for_function("() => { const s = jogo.scene.getScene('Tatico'); return s.obra && s.vivos(false).length === 2; }", timeout=9000)
        depois = t.dados()
        assert [depois['luta']['defesa'], depois['etapa'], depois['postos']['floresta']['ataque']] == ['floresta', etapa, antes['postos']['floresta']['ataque']], depois['luta']
        t.fechar()


def posto_luta_casas(p, pasta):
    """Ninguém começa logo abaixo de outro, nem os heróis nem os monstros de uma onda de cinco: a barra de vida cobriria o rosto."""
    t = na_defesa(p, pasta)
    r = t.pg.evaluate("""async () => { const { HEROIS_NA_DEFESA: H } = await import('/js/defesa.js'), { DEFESA } = await import('/js/postos.js');
      for (const u of S.vivos(false)) { u.vivo = false; u.spr.setVisible(false); } S.ondas = []; S.fila = Array(5).fill('goblin-scout'); await S.chegarOndas(2);
      const pilha = (l) => l.some(([c, r]) => l.some(([x, y]) => x === c && y === r + 1)), casas = Object.values(H).map(String);
      return [pilha([...Object.values(H), ...DEFESA.torres]), pilha(S.vivos(false).map((u) => [u.c, u.r])), S.vivos(false).length, new Set(casas).size, DEFESA.torres.some((t) => casas.includes(String(t)))]; }""")
    assert r == [False, False, 5, 7, False], r
    # a onda nova foge da casa logo abaixo ou acima de alguém; sem outra, entra assim mesmo
    entra = """async (herois) => { for (const u of S.vivos(false)) { u.vivo = false; u.spr.setVisible(false); } herois.forEach(([q, c, r]) => por(h[q], c, r));
      S.ondas = []; S.fila = ['goblin-scout']; await S.chegarOndas(2); return S.vivos(false).map((u) => [u.c, u.r]); }"""
    assert t.pg.evaluate(entra, [['warrior', 11, 2]]) == [[11, 5]]  # [11,3] e [11,1] ficam logo abaixo e acima dele
    t.pg.evaluate("for (const k of ['11,3', '10,3']) S.obst.add(k); 0")
    cercada = t.pg.evaluate(entra, [['warrior', 10, 1], ['mage', 11, 1], ['rogue', 10, 5], ['dwarf', 11, 5]])
    assert cercada == [[10, 2]], ('só restam casas encostadas em alguém', cercada)
    t.fechar()
    t = na_defesa(p, pasta, torres=2)
    assert t.pg.evaluate("S.vigias.every((v) => v.sombra.depth < v.spr.depth && v.sombra.commandBuffer.length > 40)"), 'a sombra atrás das torres'
    t.fechar()


def posto_luta_area(p, pasta):
    """A Chama não fere a obra, e nenhum golpe de herói a alcança; o amigo na área continua se queimando."""
    t = na_defesa(p, pasta)
    casa = lambda c, r: (240 + 64 * (c + .5), 176 + 64 * (r + .5))
    t.pg.evaluate("por(h.mage, 4, 2); por(h.warrior, 2, 3); por(S.vivos(false)[0], 2, 2); window.M = S.vivos(false)[0]; M.vida = M.max = 900")
    antes = t.pg.evaluate("[M.vida, h.warrior.vida]")
    t.clicar(*casa(4, 2), 150)
    t.pg.evaluate("import('/js/dados.js').then((m) => { S.mirarHab(m.HEROIS.mage.hab); S.mira.centro = [2, 2]; })")  # colado na obra: a área a cobre
    assert t.pg.evaluate("[S.obra, M, h.warrior].map((u) => S.naArea(h.mage, [2, 2]).includes(u))") == [False, True, True]
    t.pg.wait_for_timeout(150)
    t.foto('posto-luta-chama')
    t.pg.evaluate("S.confirmar(); 0")
    t.pg.wait_for_function("() => !cena('Tatico').ocupado", timeout=6000)
    d = t.pg.evaluate("[S.obra.vida, M.vida, h.warrior.vida]")
    assert d[0] == 300 and d[1] < antes[0] and d[2] < antes[1], (antes, d)
    assert t.pg.evaluate("por(h.dwarf, 2, 4), por(h.rogue, 4, 4), [h.dwarf, h.rogue, h.warrior].every((x) => !S.noAlcance(x).includes(S.obra))")
    t.clicar(*casa(2, 4), 150)
    t.clicar(*casa(1, 3), 150)  # tocar na obra não ataca
    assert t.pg.evaluate("[S.obra.vida, S.ocupado, h.dwarf.agiu]") == [300, False, False]
    t.fechar()


def posto_luta_torre(p, pasta):
    """As torres ocupam as casas marcadas, não são alvo e atiram, antes de os monstros andarem, no mais perto da obra."""
    for torres, pedidas, esperadas in ((0, [[1, 0]], []), (1, None, [[1, 0]]), (2, None, [[1, 0], [1, 6]]), (2, [[5, 1], [5, 5]], [[5, 1], [5, 5]]),
                                       (2, [[9, 9], [5, 5]], [[5, 5], [1, 0]]), (2, [[5, 5], [5, 5]], [[5, 5], [1, 0]]), (1, [[5, 5], [1, 0]], [[5, 5]]),
                                       (2, [[3, 0], [1, 5]], [[1, 0], [1, 6]])):  # casas de antes: caem nas primeiras livres
        t = na_defesa(p, pasta, torres=torres, casas=pedidas)
        d = t.pg.evaluate("S.vigias.map((v) => [v.c, v.r])")
        assert d == esperadas and t.pg.evaluate("S.vigias.every((v) => !S.cabe(h.mage, v.c, v.r) && !S.em(v.c, v.r))"), (torres, pedidas, d)
        t.fechar()
    t = na_defesa(p, pasta, torres=2)
    t.pg.evaluate("""(() => { const [a, b] = S.vivos(false); por(a, 9, 0); por(b, 4, 6); window.A = a; window.B = b; A.vida = B.vida = 900; window.fez = [];
      const flecha = S.flecha.bind(S), andar = S.andar.bind(S); S.flecha = (x, y, de) => { fez.push('flecha'); return flecha(x, y, de); }; S.andar = (...q) => { fez.push('anda'); return andar(...q); };
      S.bater = async () => {}; acelerar(4); })()""")
    vez_deles(t)
    d = t.pg.evaluate("[fez, 900 - A.vida, 900 - B.vida]")
    assert d[0] == ['flecha', 'flecha', 'anda', 'anda'] and d[1] == 0 and 2 * 14 * .8 <= d[2] <= 2 * 14 * 1.2, d
    t.foto('posto-luta-torres')
    t.fechar()


def posto_luta_grupo(p, pasta):
    """Luta o grupo escolhido, sem o Guerreiro se ele ficou fora, e as auras carregadas são as dele."""
    grupo = ['mage', 'rogue', 'dwarf', 'priestess']
    t = na_defesa(p, pasta, liberados=SETE_HEROIS, grupo=grupo, xp={c: 950 for c in SETE_HEROIS}, vagas=2)
    assert t.pg.evaluate("S.todos.filter((u) => u.heroi).map((u) => u.cls).sort()") == sorted(grupo), t.pg.evaluate("S.todos.filter((u) => u.heroi).map((u) => u.cls)")
    assert len(t.pg.evaluate("[...new Set(S.todos.filter((u) => u.heroi).map((u) => `${u.c},${u.r}`))]")) == 4
    t.pg.wait_for_function("() => cena('Tatico').textures.exists('aura-cura-quadros')", timeout=6000)
    assert not t.pg.evaluate("S.textures.exists('aura-muralha-quadros')"), 'aura de quem ficou fora'
    t.foto('posto-luta-grupo')
    t.fechar()


def posto_luta_inteira(p, pasta):
    """Do toque de entrada ao prêmio gravado, jogando: as três ondas caem, o prêmio entra uma vez e a história não anda."""
    missoes = {'pessoas': {**SEM_MISSOES['pessoas'], 'horta': {'p': {}, 'feita': False}}}
    t = Tela(p, pasta, salvo_posto(torres=1, obra='quartel', nivel=2, missoes=missoes, xp=todos(2600)))
    t.ir('Mapa')
    ler = "import('/js/progresso.js').then((m) => JSON.parse(JSON.stringify({ etapa: m.jogo.etapa, brasas: m.jogo.brasas, missoes: m.jogo.missoes, infesta: m.jogo.infesta, capitaes: m.jogo.capitaes })))"
    antes = t.pg.evaluate(ler)
    esperado = t.pg.evaluate("Promise.all([import('/js/progresso.js'), import('/js/dados.js')]).then(([p, d]) => { const l = p.lutaDaDefesa('floresta'); return [l.xp, l.premiados.reduce((n, x) => n + d.INIMIGOS[x].moedas, 20)]; })")
    t.pg.evaluate("window.ganhou = null; cena('Mapa').sair('Tatico', { defesa: 'floresta' })")
    t.cena('Tatico')
    assert t.dados()['luta']['defesa'] == 'floresta'
    t.pg.evaluate("acelerar(10); autoTatico(); 0")
    t.cena('Resultado', 24000)
    t.pg.wait_for_timeout(400)
    t.foto('posto-luta-vitoria')
    j = t.dados()
    assert j['moedas'] == 100 + esperado[1] and j['xp']['mage'] == 2600 + esperado[0], (j['moedas'], j['xp'], esperado)
    assert j['postos']['floresta']['ataque'] is None and 'danificada' not in j['postos']['floresta']['obras']['4'] and 'luta' not in j, j['postos']
    assert t.pg.evaluate(ler) == antes, (antes, t.pg.evaluate(ler))
    t.fechar()


def posto_luta_derrota(p, pasta):
    """Obra no chão com heróis de pé, ou heróis caídos com a obra em pé: derrota, a obra fica danificada e não há "Tentar de novo"."""
    textos = "cena('Tatico').children.list.filter((o) => o.visible && o.depth >= 20000).flatMap((o) => (o.list ?? [o]).map((x) => x.text).filter(Boolean))"
    for quem in ('obra', 'herois'):
        t = na_defesa(p, pasta)
        if quem == 'obra':
            t.pg.evaluate("const u = S.vivos(false); por(u[0], 2, 2); u[1].vivo = false; u[1].spr.setVisible(false); por(h.warrior, 7, 0); por(h.mage, 7, 6); por(h.rogue, 9, 0); por(h.dwarf, 9, 6); S.obra.vida = 1; acelerar(4); 0")
            t.pg.evaluate("S.vezDosInimigos(); 0")
        else:
            t.pg.evaluate("for (const u of S.vivos(true)) u.vivo = false; S.acabou(); 0")
        t.pg.wait_for_function("() => cena('Tatico').fim", timeout=9000)
        t.pg.wait_for_timeout(500)
        t.foto(f'posto-luta-derrota-{quem}')
        d = t.pg.evaluate(textos)
        assert 'Derrota' in d and 'Continuar' in d and 'Tentar de novo' not in d, d
        if quem == 'obra':
            assert t.pg.evaluate("[S.vivos(true).length, S.obra.spr.texture.key]") == [4, 'posto-serraria-danificada']
        j = t.dados()
        assert j['postos']['floresta']['obras']['4']['danificada'] is True and j['postos']['floresta']['ataque'] is None and 'luta' not in j and j['etapa'] == 10, j['postos']
        t.fechar()


def posto_luta_outras(p, pasta):
    """Depois de uma defesa na mesma sessão, a luta do Goblin Mago e a da torre abrem como antes; sem ataque, a defesa não abre."""
    t = na_defesa(p, pasta, torres=2)
    t.pg.evaluate("for (const u of S.vivos(true)) u.vivo = false; S.acabou(); 0")
    t.pg.wait_for_timeout(300)
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.etapa = 7; })")
    estado = """(() => { const s = cena('Tatico'); return { chefe: [s.chefe.tex, s.chefe.c, s.chefe.r], obra: s.obra, vigias: s.vigias.length, aliados: s.todos.filter((u) => u.aliado).length,
      herois: Object.fromEntries(s.vivos(true).map((u) => [u.cls, [u.c, u.r]])), inimigos: s.vivos(false).length, ocupado: s.ocupado }; })()"""
    for dados, chefe, herois in (({}, ['goblin-mage', 8, 3], {'warrior': [2, 2], 'dwarf': [2, 4], 'mage': [0, 3], 'rogue': [1, 5]}), ({'chefe': 'torre-arco'}, ['torre-arco', 9, 2], None)):
        t.pg.evaluate("(() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); })()")
        t.pg.wait_for_timeout(80)
        t.pg.evaluate("(d) => { jogo.scene.start('Tatico', d); }", dados)
        t.cena('Tatico')
        t.pg.wait_for_timeout(500)
        d = t.pg.evaluate(estado)
        assert (d['chefe'], d['obra'], d['vigias'], d['aliados']) == (chefe, None, 0, 0) and (herois is None or d['herois'] == herois), d
        t.pg.evaluate("window.S = cena('Tatico'); acelerar(6); 0")
        vez_deles(t)
        assert not t.pg.evaluate("S.fim")
    t.pg.evaluate("(() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); })()")
    t.pg.wait_for_timeout(80)
    t.pg.evaluate("jogo.scene.start('Tatico', { defesa: 'floresta' }); 0")  # o ataque já se gastou
    t.cena('Mapa')
    t.fechar()


def posto_luta_sem_arte(p, pasta):
    """Sem internet e sem a cópia da arte da obra, a luta abre do mesmo jeito, com outra imagem no lugar."""
    t = Tela(p, pasta, salvo_posto())
    try:
        Mudo.derrubar = '/img/postos/'
        abrir_defesa(t)
        assert t.pg.evaluate("[S.obra.spr.texture.key, S.obra.max, S.vivos(false).length]") == ['torre-nossa', 300, 2]
        assert t.erros, 'a arte não chegou a cair'
        t.erros.clear()  # as duas imagens derrubadas de propósito
    finally:
        Mudo.derrubar = None
    t.fechar()


def posto_luta_recolher(p, pasta):
    """Perto do teto de 999, o que não coube fica na serraria."""
    t = Tela(p, pasta, salvo_posto())
    d = t.pg.evaluate("""import('/js/progresso.js').then((m) => { const p = m.jogo.postos.floresta, o = p.obras[4]; p.ataque = null; p.madeira = 990; Object.assign(o, { junto: 30 });
      const um = m.recolherPosto(4), depois = [p.madeira, o.junto, m.rendePosto(4)], cheio = m.recolherPosto(4); p.madeira = 0; return [um, depois, cheio, o.junto, m.recolherPosto(4), p.madeira, o.junto]; })""")
    assert d == [9, [999, 21, 21], None, 21, 21, 21, 0], d
    t.fechar()


def posto_luta_fotos(p, pasta, larg, alt):
    """No celular deitado: a luta abre, anda-se pelo toque e tudo cabe na tela. Fotos para a revisão visual."""
    t = na_defesa(p, pasta, torres=2, viewport={'width': larg, 'height': alt}, has_touch=True, is_mobile=True, device_scale_factor=2)

    def tocar(c, r):
        x, y = casa_a(c, r)
        q = t.pg.evaluate("(() => { const b = document.querySelector('canvas').getBoundingClientRect(); return [b.x, b.y, b.width]; })()")
        t.pg.touchscreen.tap(q[0] + x * q[2] / 1280, q[1] + y * q[2] / 1280)
        t.pg.wait_for_timeout(300)
    t.foto(f'posto-luta-inicio-{larg}')
    tocar(3, 2)
    t.foto(f'posto-luta-mover-{larg}')
    tocar(4, 1)
    t.pg.wait_for_function("() => !cena('Tatico').ocupado", timeout=9000)
    assert t.pg.evaluate("[h.warrior.c, h.warrior.r]") == [4, 1]
    fora = t.pg.evaluate("[S.obra.spr, ...S.vigias.map((v) => v.spr)].map((s) => s.getBounds()).filter((b) => b.left < 0 || b.right > 1280 || b.top < 0 || b.bottom > 640 || (b.top < 82 && b.right > 440 && b.left < 840)).length")
    assert fora == 0, 'obra ou torre fora da tela ou sobre a barra do topo'
    t.pg.evaluate("for (const u of S.vivos(true)) u.vida = u.max = 900; acelerar(4); 0")
    for _ in range(3):
        vez_deles(t)
    t.pg.wait_for_timeout(500)
    t.foto(f'posto-luta-meio-{larg}')
    esperar(t, "import('/js/combate.js').then((m) => m.ferir(S, S.obra, 9999))")
    t.pg.evaluate("S.acabou(); 0")
    t.pg.wait_for_timeout(700)
    t.foto(f'posto-luta-obra-caida-{larg}')
    t.fechar()


# ---- Frente A: desfazer, confirmar o fim do turno, alcance do monstro, retomar e repetir a luta ----
def casa_a(c, r):
    return 240 + 64 * (c + .5), 176 + 64 * (r + .5)


def a_desfazer(p, pasta):
    """No chefe: o herói que andou volta para a casa de origem; quem atravessou o fogo não tem o botão."""
    t = Tela(p, pasta, salvo(etapa=3, xp=130))
    t.ir('Tatico')
    t.pg.wait_for_timeout(500)
    estado = "(() => { const s = cena('Tatico'), u = s.vivos(true)[0]; return [u.c, u.r, s.sel === u, s.moveu, u.agiu, s.bDesfazer.visible]; })()"
    livre = lambda: t.pg.wait_for_function("() => !cena('Tatico').ocupado", timeout=6000)
    t.clicar(*casa_a(2, 2))
    assert t.pg.evaluate(estado) == [2, 2, True, False, False, False], t.pg.evaluate(estado)
    casas = t.pg.evaluate("cena('Tatico').alcance.size")
    t.clicar(*casa_a(4, 2))
    livre()
    t.pg.wait_for_timeout(100)
    assert t.pg.evaluate(estado) == [4, 2, True, True, False, True], t.pg.evaluate(estado)
    t.foto('a1-desfazer')
    t.clicar(120, 600)
    assert t.pg.evaluate(estado) == [2, 2, True, False, False, False], t.pg.evaluate(estado)
    r = t.pg.evaluate("(() => { const s = cena('Tatico'), u = s.sel, p = s.pe(u, u.c, u.r); return [s.alcance.size, u.spr.x === p.x && u.spr.y === p.y, u.vida === u.max]; })()")
    assert r == [casas, True, True], r
    # com o fogo tomando uma coluna inteira, não há como desviar
    t.pg.evaluate("""(() => { const s = cena('Tatico'); s.soltar(); s.cfg = { ...s.cfg, golpes: { ...s.cfg.golpes, parede: { resto: 0.2 } } };
      s.fogo = { area: new Set([0, 1, 2, 3, 4, 5, 6].map((r) => '3,' + r)), turnos: 2 }; })()""")
    t.clicar(*casa_a(2, 2))
    t.clicar(*casa_a(4, 2))
    livre()
    t.pg.wait_for_timeout(100)
    assert t.pg.evaluate(estado) == [4, 2, True, True, False, False], t.pg.evaluate(estado)
    assert t.pg.evaluate("cena('Tatico').sel.vida < cena('Tatico').sel.max")
    t.fechar()


def a_fim(p, pasta):
    """Fim do turno com herói sem agir pergunta antes, volta ao normal em 3 s e, sem ninguém pendente, encerra direto."""
    t = Tela(p, pasta, salvo(etapa=3, xp=130))
    t.ir('Tatico')
    t.pg.wait_for_timeout(500)
    estado = "(() => { const s = cena('Tatico'); return [s.rodada, s.bFim.list[1].text]; })()"
    livre = lambda: t.pg.wait_for_function("() => !cena('Tatico').ocupado", timeout=9000)
    t.clicar(1140, 680)
    assert t.pg.evaluate(estado) == [0, 'Encerrar mesmo assim?'], t.pg.evaluate(estado)
    assert t.pg.evaluate("(() => { const b = cena('Tatico').bFim; return b.list[1].displayWidth <= 210; })()"), 'a pergunta passou do botão'
    t.foto('a4-encerrar')
    t.pg.wait_for_timeout(3200)
    assert t.pg.evaluate(estado) == [0, 'Fim do turno'], t.pg.evaluate(estado)
    t.fim_do_turno()
    t.pg.evaluate('acelerar(4)')
    livre()
    assert t.pg.evaluate(estado) == [1, 'Fim do turno'], t.pg.evaluate(estado)
    t.pg.evaluate("cena('Tatico').vivos(true).forEach((h) => { h.agiu = true; })")
    t.clicar(1140, 680)
    livre()
    assert t.pg.evaluate(estado) == [2, 'Fim do turno'], t.pg.evaluate(estado)
    t.fechar()


def a_alcance(p, pasta):
    """Tocar num monstro que não é alvo mostra até onde ele chega; outro toque limpa, e nada se gasta."""
    t = Tela(p, pasta, salvo(etapa=3, xp=130))
    t.ir('Tatico')
    t.pg.wait_for_timeout(500)
    c, r = t.pg.evaluate("[cena('Tatico').chefe.c, cena('Tatico').chefe.r]")
    nada = "(() => { const s = cena('Tatico'); return [s.rodada, s.todos.map((u) => [u.c, u.r, u.agiu, u.vida, u.mp])]; })()"
    antes = t.pg.evaluate(nada)
    t.clicar(*casa_a(c, r))
    d = t.pg.evaluate("""(() => { const s = cena('Tatico'), e = s.chefe, dentro = s.ameaca.casas.map(([c, r]) => Math.min(...[0, 1].flatMap((i) => [0, 1].map((j) => Math.abs(c - e.c - i) + Math.abs(r - e.r - j)))));
      return [s.ameaca.de === e, Math.max(...dentro), e.mov + e.alc, s.ameaca.casas.length, s.ameaca.casas.some(([c, r]) => s.obst.has(c + ',' + r))]; })()""")
    assert d[0] and d[1] <= d[2] and d[1] >= 2 and d[3] > 10 and not d[4], d
    t.foto('a9-alcance')
    t.clicar(*casa_a(c, r))
    assert t.pg.evaluate("cena('Tatico').ameaca") is None
    # com um herói escolhido, ver o alcance não o solta
    t.clicar(*casa_a(2, 2))
    t.clicar(*casa_a(c, r))
    assert t.pg.evaluate("[!!cena('Tatico').ameaca, cena('Tatico').sel?.cls]") == [True, 'warrior']
    t.clicar(*casa_a(11, 0))
    assert t.pg.evaluate("cena('Tatico').ameaca") is None
    assert t.pg.evaluate(nada) == antes
    t.fechar()


FOTO_DE_ANTES = dict(versao=4, etapa=1, xp=70, vida={'warrior': 40}, mp={'mage': 6}, pocoes={'pocao-mana': 2})
NA_LUTA = "(() => { const s = cena('Turnos'), h = Object.fromEntries(s.herois.map((u) => [u.cls, u])); return [h.warrior.vida, h.mage.mp, s.inimigos.map((e) => e.tex)]; })()"
GASTAR = "import('/js/progresso.js').then((m) => { m.gastarPocao('pocao-mana'); })"
CAIR = "(() => { const s = cena('Turnos'); s.herois.forEach((u) => { u.vivo = false; u.vida = 0; }); s.esconder(); s.encerrar(); })()"
BOTOES_DA_DERROTA = "(n) => cena(n).children.list.filter((o) => o.type === 'Container' && o.depth === 20001).map((b) => b.list[1].text).sort()"


def reabrir_em(t, cena):
    t.pg.reload()
    t.preparar()
    t.clicar(640, 440)
    t.cena(cena)
    t.pg.wait_for_timeout(300)


def a_retomar(p, pasta):
    """Fechar o jogo no meio da luta: "Continuar" devolve vida, MP e poções e recomeça a mesma luta da história.
    A solta e o chefe estão em `a-retomar-solta`: junto passa dos 30 s em que o Chrome se fecha."""
    t = Tela(p, pasta, salvo(**FOTO_DE_ANTES))
    pocoes = lambda: t.dados()['pocoes']['pocao-mana']
    t.ir('Turnos')
    antes = t.pg.evaluate(NA_LUTA)
    assert antes[:2] == [40, 6] and t.dados()['luta'] == {'solta': None, 'vida': {'warrior': 40}, 'mp': {'mage': 6}, 'pocoes': t.dados()['pocoes'], 'moedas': t.dados()['moedas'], 'vela': False}, t.dados()
    t.pg.evaluate(GASTAR)
    t.pg.wait_for_function(f"() => JSON.parse(localStorage.getItem('{SALVO}')).pocoes['pocao-mana'] === 1", timeout=3000)
    reabrir_em(t, 'Turnos')
    assert t.pg.evaluate(NA_LUTA) == antes and pocoes() == 2, (t.pg.evaluate(NA_LUTA), pocoes())
    # moeda roubada volta ao recomeçar, uma vez só; foto antiga, sem moedas, deixa as de agora
    moedas = lambda: t.dados()['moedas']
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.moedas = 12; m.fotografarLuta(null); m.furtar(5); })")
    assert moedas() == 7, moedas()
    for _ in range(2):
        reabrir_em(t, 'Turnos')
        assert moedas() == 12, moedas()
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.furtar(5); delete m.jogo.luta.moedas; m.salvar(); })")
    reabrir_em(t, 'Turnos')
    assert moedas() == 7, moedas()
    # a vitória apaga a foto
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.proximo = () => {}; s.inimigos.forEach((e) => { e.vivo = false; }); s.esconder(); acelerar(4); s.encerrar(); })()")
    t.cena('Resultado')
    assert 'luta' not in t.dados()
    t.fechar()


def a_retomar_solta(p, pasta):
    """O mesmo na luta solta e na do chefe."""
    t = Tela(p, pasta, salvo(**FOTO_DE_ANTES))
    # luta solta: encosta num slime do mapa
    t.ir('Mapa')
    t.pg.wait_for_timeout(400)
    n, grupo = t.pg.evaluate("(() => { const m = cena('Mapa'), s = m.soltos.find((q) => !m.trava.includes(q)); Object.assign(m.passeio, { x: s.x, y: s.y }); return [s.i, s.grupo]; })()")
    t.cena('Turnos')
    assert t.dados()['luta']['solta'] == {'n': n, 'grupo': grupo}, t.dados()['luta']
    reabrir_em(t, 'Turnos')
    assert t.pg.evaluate(NA_LUTA)[2] == grupo and t.pg.evaluate("!!cena('Turnos').volta.solta && !!cena('Turnos').volta.aoVencer")
    # sair da luta para o mapa (fuga) apaga a foto
    t.ir('Mapa')
    assert 'luta' not in t.dados()
    # o chefe também recomeça
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.etapa = 3; })")
    t.ir('Tatico')
    reabrir_em(t, 'Tatico')
    assert t.dados()['luta']['solta'] is None
    # foto estragada some, e o jogo abre como antes
    t.pg.evaluate(f"(() => {{ const d = JSON.parse(localStorage.getItem('{SALVO}')); d.luta = {{ solta: {{ n: 1, grupo: ['x'] }} }}; localStorage.setItem('{SALVO}', JSON.stringify(d)); }})()")
    reabrir_em(t, 'Mapa')
    t.fechar()


def a_tentar(p, pasta):
    """Derrota na luta da história: "Tentar de novo" volta com a vida e o MP de antes, sem devolver a poção gasta; na solta, não há o botão."""
    t = Tela(p, pasta, salvo(**FOTO_DE_ANTES, mapa=[400, 1210]))
    # só se cai na vez de alguém: antes do menu, a primeira vez ainda está a caminho e a luta acabaria duas vezes
    menu = lambda: t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)
    t.ir('Turnos')
    menu()
    t.clicar(640, 30)  # o som só abre depois do primeiro toque
    antes = t.pg.evaluate(NA_LUTA)
    t.pg.evaluate(GASTAR)
    t.pg.evaluate(CAIR)
    t.pg.wait_for_timeout(700)
    assert t.pg.evaluate(BOTOES_DA_DERROTA, 'Turnos') == ['Continuar', 'Tentar de novo'] and 'luta' not in t.dados()
    t.foto('a6-derrota')
    t.clicar(460, 430, 900)
    t.cena('Turnos')
    menu()
    t.pg.wait_for_timeout(1200)
    d = t.dados()
    assert t.pg.evaluate(NA_LUTA) == antes and d['pocoes']['pocao-mana'] == 1 and d['mapa'] == [580, 1210] and d['luta']['pocoes']['pocao-mana'] == 1, (t.pg.evaluate(NA_LUTA), d)
    assert t.volumes()[1] > 0 and t.pg.evaluate("import('/js/som.js').then((m) => m.finalTocando())") is None, t.volumes()
    t.foto('a6-de-novo')
    t.pg.evaluate(CAIR)
    t.pg.wait_for_timeout(700)
    t.clicar(820, 430, 700)
    t.cena('Cidade')
    # luta solta: só "Continuar"
    t.pg.evaluate("import('/js/dados.js').then((m) => { jogo.scene.getScene('Cidade').scene.start('Turnos', { solta: m.lutaSolta(['green-slime']) }); })")
    t.cena('Turnos')
    menu()
    t.pg.evaluate(CAIR)
    t.pg.wait_for_timeout(700)
    assert t.pg.evaluate(BOTOES_DA_DERROTA, 'Turnos') == ['Continuar']
    # no chefe
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.etapa = 3; })")
    t.ir('Tatico')
    t.pg.wait_for_timeout(400)
    t.pg.evaluate("(() => { const s = cena('Tatico'); s.chefe.vida = 1; s.vivos(true).forEach((h) => { h.vivo = false; }); s.acabou(); })()")
    t.pg.wait_for_timeout(500)
    t.clicar(460, 430, 900)
    t.cena('Tatico')
    assert t.pg.evaluate("(() => { const s = cena('Tatico'); return [s.fim, s.chefe.vida === s.chefe.max, s.vivos(true).length]; })()") == [False, True, 4]
    t.fechar()


# ---- as três frentes juntas ----
ESCALAS = "(c) => { const s = cena(c); return [s.time.timeScale, s.tweens.timeScale, s.anims.globalTimeScale, s.ritmo.botao.list[1].text]; }"
MENU = "() => cena('Turnos').bs?.[0].visible"


def encostar(t):
    """Encosta num slime do mapa e devolve o grupo dele."""
    t.pg.wait_for_timeout(300)
    grupo = t.pg.evaluate("(() => { const m = cena('Mapa'), s = m.soltos.find((q) => !m.trava.includes(q)); Object.assign(m.passeio, { x: s.x, y: s.y }); return s.grupo; })()")
    t.cena('Turnos')
    t.pg.wait_for_function(MENU, timeout=9000)
    return grupo


def recarregar(t, cena):
    t.pg.reload()
    t.preparar()
    t.pg.evaluate('acelerar(null)')
    t.clicar(640, 440)  # "Continuar"
    t.cena(cena)


def uni_tudo(p, pasta):
    """Luta solta com 2x, Auto e Fugir: recarregar recomeça do início em 2x e com o Auto desligado; fugir, vencer e perder apagam a foto."""
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=60, pocoes={'pocao-vida': 2}))
    t.pg.evaluate('acelerar(null)')
    t.ir('Mapa')
    grupo = encostar(t)
    estado = "(() => { const s = cena('Turnos'); return [s.inimigos.map((e) => [e.tex, e.vida]), s.herois.map((h) => [h.vida, h.mp]), s.auto]; })()"
    antes = t.pg.evaluate(estado)
    t.clicar(*B_RITMO, 200)
    t.clicar(*B_AUTO, 200)
    t.pg.wait_for_function("() => { const s = cena('Turnos'); return s.inimigos.some((e) => e.vida < e.max); }", timeout=12000)
    assert t.pg.evaluate("cena('Turnos').auto") and t.dados()['luta']['solta']['grupo'] == grupo
    t.foto('u-solta-auto-2x')
    recarregar(t, 'Turnos')
    t.pg.wait_for_function(MENU, timeout=9000)
    assert t.pg.evaluate(estado) == antes, (antes, t.pg.evaluate(estado))
    assert t.pg.evaluate(ESCALAS, 'Turnos') == [2, 2, 2, '2x'] and t.pg.evaluate("!!cena('Turnos').volta.aoFugir"), t.pg.evaluate(ESCALAS, 'Turnos')
    t.foto('u-retomada-2x')
    t.clicar(*B_AUTO, 200)
    t.clicar(*B_FUGIR, 100)
    t.cena('Mapa')
    t.pg.wait_for_timeout(500)
    assert 'luta' not in t.dados() and t.pg.evaluate("jogo.anims.globalTimeScale === 1 && !cena('Mapa').saindo"), t.dados()
    t.pg.reload()  # sem foto, "Continuar" não volta para a luta
    t.preparar()
    t.clicar(640, 440)
    t.cena('Mapa')
    nova = "(async () => { const d = await import('/js/dados.js'); cena('%s').scene.start('Turnos', { solta: d.lutaSolta(['green-slime']) }); })()"
    t.pg.evaluate(nova % 'Mapa')
    t.cena('Turnos')
    t.pg.wait_for_function(MENU, timeout=9000)
    assert t.dados()['luta']['solta']['grupo'] == ['green-slime']
    t.pg.evaluate("acelerar(8)")
    t.clicar(*B_AUTO, 100)
    t.cena('Resultado', 20000)
    assert 'luta' not in t.dados()
    t.pg.evaluate("acelerar(1)")
    t.pg.evaluate(nova % 'Resultado')
    t.cena('Turnos')
    t.pg.evaluate(CAIR)
    t.pg.wait_for_timeout(700)
    assert 'luta' not in t.dados() and t.pg.evaluate(BOTOES_DA_DERROTA, 'Turnos') == ['Continuar']
    t.fechar()


def uni_chefe(p, pasta):
    """Recarregar no meio da luta do chefe com o 2x ligado: recomeça do início, em 2x."""
    t = Tela(p, pasta, salvo(versao=4, etapa=3, xp=130, pocoes={'pocao-vida': 2}))
    t.pg.evaluate('acelerar(null)')
    t.ir('Tatico')
    t.pg.wait_for_timeout(500)
    estado = "(() => { const s = cena('Tatico'); return [s.rodada, s.todos.map((u) => [u.c, u.r, u.vida, u.mp, u.agiu])]; })()"
    antes = t.pg.evaluate(estado)
    t.clicar(*B_RITMO, 200)
    t.clicar(*casa_a(2, 2))
    t.clicar(*casa_a(4, 2), 600)
    t.pg.evaluate("(() => { const s = cena('Tatico'); s.chefe.vida -= 20; s.vivos(true)[0].vida -= 9; })()")
    assert t.pg.evaluate(estado) != antes and t.dados()['luta']['solta'] is None
    recarregar(t, 'Tatico')
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate(estado) == antes, (antes, t.pg.evaluate(estado))
    assert t.pg.evaluate(ESCALAS, 'Tatico') == [2, 2, 2, '2x'], t.pg.evaluate(ESCALAS, 'Tatico')
    t.fechar()


def uni_som(p, pasta):
    """Abrir e fechar o painel do som no meio da luta em 2x: a cena para e volta no ritmo escolhido, também com um golpe no ar."""
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=70))
    t.pg.evaluate("localStorage.setItem('a-ultima-forja-ritmo', '2'); acelerar(null)")

    def abrir(cena):
        t.clicar(1230, 50, 200)
        assert t.pg.evaluate("(c) => ativa('Volumes') && jogo.scene.isPaused(c)", cena)

    def fechar(cena):
        t.clicar(860, 220, 250)
        assert t.pg.evaluate("(c) => !ativa('Volumes') && ativa(c)", cena)
    t.ir('Turnos')
    t.pg.wait_for_function(MENU, timeout=9000)
    abrir('Turnos')
    t.foto('u-som-turnos')
    fechar('Turnos')
    assert t.pg.evaluate(ESCALAS, 'Turnos') == [2, 2, 2, '2x']
    # com o golpe de um monstro no ar: fica parado com o painel aberto, continua em 1x e só depois volta a 2x
    t.pg.evaluate(B_PARADA)
    t.pg.evaluate("(() => { window.feito = null; golpe(0, 'chicote', 'mage').then((r) => { window.feito = r; }); })()")
    t.pg.wait_for_timeout(100)
    abrir('Turnos')
    vida = t.pg.evaluate("h.mage.vida")
    t.pg.wait_for_timeout(1200)
    assert t.pg.evaluate("[window.feito, h.mage.vida, S.time.timeScale]") == [None, vida, 1]
    fechar('Turnos')
    t.pg.wait_for_function("() => window.feito", timeout=9000)
    assert t.pg.evaluate("[window.feito.noGolpe, window.feito.depois]") == [[1, 1, 1], [2, 2, 2]], t.pg.evaluate("window.feito")
    t.mutar()
    assert t.pg.evaluate("jogo.sound.mute") and t.pg.evaluate(ESCALAS, 'Turnos') == [2, 2, 2, '2x']
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.etapa = 3; })")
    t.ir('Tatico')
    t.pg.wait_for_timeout(500)
    abrir('Tatico')
    fechar('Tatico')
    assert t.pg.evaluate(ESCALAS, 'Tatico') == [2, 2, 2, '2x']
    t.fechar()


def uni_desfazer(p, pasta):
    """Quem anda e fica sem o que fazer continua escolhido, com "Desfazer"; outro herói o encerra no mesmo toque, e o fim do turno não pergunta por ele."""
    t = Tela(p, pasta, salvo(versao=4, etapa=3, xp=130, mp={'warrior': 0, 'mage': 0, 'rogue': 0, 'dwarf': 0}, pocoes={}))
    t.ir('Tatico')
    t.pg.wait_for_timeout(500)
    t.pg.evaluate("window.h = Object.fromEntries(cena('Tatico').vivos(true).map((u) => [u.cls, u])); 0")
    estado = "(() => { const s = cena('Tatico'); return [s.sel?.cls ?? null, s.moveu, h.warrior.agiu, s.bDesfazer.visible, s.rodada]; })()"
    livre = lambda: t.pg.wait_for_function("() => !cena('Tatico').ocupado", timeout=9000)

    def andar():
        t.clicar(*casa_a(2, 2))
        t.clicar(*casa_a(4, 2))
        livre()
        t.pg.wait_for_timeout(100)
    andar()
    assert t.pg.evaluate(estado) == ['warrior', True, False, True, 0], t.pg.evaluate(estado)
    t.foto('u-desfazer')
    t.clicar(120, 600)
    assert t.pg.evaluate(estado) == ['warrior', False, False, False, 0], t.pg.evaluate(estado)
    t.clicar(*casa_a(2, 2))  # solta
    andar()
    outro = t.pg.evaluate("[h.mage.c, h.mage.r]")
    t.clicar(*casa_a(*outro))
    assert t.pg.evaluate(estado) == ['mage', False, True, False, 0], t.pg.evaluate(estado)
    # só o que andou falta agir: "Fim do turno" vai direto
    t.pg.evaluate("(() => { const s = cena('Tatico'); s.soltar(); h.warrior.agiu = false; for (const u of [h.mage, h.rogue, h.dwarf]) u.agiu = true; })()")
    t.clicar(*casa_a(4, 2))
    t.clicar(*casa_a(4, 3))
    livre()
    t.pg.wait_for_timeout(100)
    assert t.pg.evaluate(estado) == ['warrior', True, False, True, 0], t.pg.evaluate(estado)
    t.pg.evaluate("acelerar(4)")
    t.clicar(1140, 680)
    livre()
    assert t.pg.evaluate(estado) == [None, False, False, False, 1], t.pg.evaluate(estado)
    # quem se queimou no caminho e não tem o que fazer encerra sozinho
    t.pg.evaluate("""(() => { const s = cena('Tatico'), u = h.warrior; s.soltar(); s.marca = null; u.c = 2; u.r = 2; const q = s.pe(u, 2, 2); u.spr.setPosition(q.x, q.y); u.vida = u.max = 900;
      for (const o of s.vivos(false)) { o.c = 11; o.r = 5; }
      s.cfg = { ...s.cfg, golpes: { ...s.cfg.golpes, parede: { resto: 0.2 } } }; s.fogo = { area: new Set([0, 1, 2, 3, 4, 5, 6].map((r) => '3,' + r)), turnos: 2 }; })()""")
    andar()
    assert t.pg.evaluate(estado) == [None, False, True, False, 1], t.pg.evaluate(estado)
    t.fechar()


def uni_mao(p, pasta):
    """Arma de uma mão com a outra vazia: o ponto avisa e "Equipar melhor" põe o melhor item de segunda mão; a de duas mãos continua."""
    veste = {'warrior': {'arma': it('espada-aco')}, 'mage': {'arma': it('varinha-cristal')}, 'rogue': {'arma': it('arco-simples'), 'apoio': it('adaga-gasta')},
             'dwarf': {'arma': it('martelo-guerra')}}
    bolsa = [it('warrior-escudo-5'), it('warrior-escudo-10'), it('orbe'), it('mage-escudo-5'), it('livro-magia', 'lendario'), it('dwarf-escudo-10', 'lendario')]
    t = Tela(p, pasta, salvo(versao=4, etapa=1, veste=veste, bolsa=bolsa))
    t.ir('Mochila')
    t.pg.wait_for_timeout(450)
    abas_ = "cena('Mochila').esq.list.slice(0, 4).map((c) => c.list.some((o) => o.type === 'Arc'))"
    assert t.pg.evaluate(abas_) == [True, True, False, False], t.pg.evaluate(abas_)
    t.foto('u-mao-antes')
    for x in (105, 225):
        t.clicar(x, 150, 200)
        t.clicar(180, 42, 300)
    j = t.dados()['veste']
    assert j['warrior'] == {'arma': it('espada-aco'), 'apoio': it('warrior-escudo-10')} and j['mage'] == {'arma': it('varinha-cristal'), 'apoio': it('mage-escudo-5')}, j
    assert j['dwarf'] == veste['dwarf'] and t.pg.evaluate(abas_) == [False] * 4, j
    t.foto('u-mao-depois')
    t.fechar()


# retângulos, na tela, do que fica no alto das duas lutas
# a chapa (botão, casa, painel) tem 6 px de sombra em volta, que não conta; o texto vale inteiro
ALTO = """(c) => { const s = cena(c), r = {}, caixa = (n, o, x, y, w, h) => { r[n] = [x - w / 2, y - h / 2, x + w / 2, y + h / 2]; };
  const chapa = (n, ct) => { if (ct?.visible) { const f = ct.list[0]; caixa(n, f, ct.x, ct.y, f.width - 12, f.height - 12); } };
  const escrito = (n, t) => { if (t?.visible && t.text) { const b = t.getBounds(); r[n] = [b.x, b.y, b.right, b.bottom]; } };
  chapa('1x', s.ritmo.botao); chapa('som', s.children.list.find((o) => o.type === 'Container' && o.x === 1230 && o.y === 50));
  chapa('fugir', s.extras?.bFugir); chapa('auto', s.extras?.bAuto);
  if (s.ficha) { const b = s.ficha.list[0].getBounds(); r.ficha = [b.x + 6, b.y + 6, b.right - 6, b.bottom - 6]; }
  escrito('chefe', s.nomeChefe); escrito('golpe', s.nomeMarca); escrito('mestre', s.children.list.find((o) => o.text?.startsWith('Dano Mestre')));
  s.children.list.filter((o) => o.type === 'Container' && o.depth === 6900).forEach((o, i) => chapa('vez' + i, o));
  return r; }"""


def cruzados(r):
    """Os pares de retângulos que se sobrepõem."""
    return [(a, b) for i, (a, p) in enumerate(r.items()) for b, q in list(r.items())[i + 1:] if min(p[2], q[2]) > max(p[0], q[0]) and min(p[3], q[3]) > max(p[1], q[1])]


def uni_alto(p, pasta):
    """Botões do alto, ordem das vezes, ficha do monstro e nome do chefe não se sobrepõem, nas duas lutas."""
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=60, abates={'green-slime': 999, 'blue-slime': 999, 'red-slime': 999}))
    t.ir('Mapa')
    encostar(t)
    r = t.pg.evaluate(ALTO, 'Turnos')
    assert {'1x', 'som', 'fugir', 'auto', 'vez0'} <= set(r) and not cruzados(r), (r, cruzados(r))
    t.foto('u-alto-turnos')
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.mirar(ataquesDe(s.ativo.cls)[0]); s.aoEscolher?.(s.vivos(false)[0]); })()")
    t.pg.wait_for_timeout(700)
    r = t.pg.evaluate(ALTO, 'Turnos')
    assert {'1x', 'som', 'ficha', 'vez0'} <= set(r) and not cruzados(r), (r, cruzados(r))
    t.foto('u-alto-ficha')
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.etapa = 3; })")
    for etapa in (3, 7):
        t.pg.evaluate("(n) => import('/js/progresso.js').then((m) => { m.jogo.etapa = n; })", etapa)
        t.ir('Tatico')
        t.pg.wait_for_timeout(500)
        t.pg.evaluate("(() => { const s = cena('Tatico'); s.aviso = Object.values(s.cfg.golpes).map((g) => g.nome ?? '').sort((a, b) => b.length - a.length)[0]; })()")
        t.pg.wait_for_timeout(150)
        r = t.pg.evaluate(ALTO, 'Tatico')
        assert {'1x', 'som', 'chefe', 'golpe', 'mestre'} <= set(r) and not cruzados(r), (etapa, r, cruzados(r))
        t.foto(f'u-alto-chefe-{etapa}')
    t.fechar()


def regiao_musica(p, pasta):
    """Na floresta toca uma das três músicas dela, sorteada; depois de duas voltas entra outra; fora de lá ela some da memória."""
    t = Tela(p, pasta, salvo(versao=3, etapa=4, xp=210, mapa=[430, 700]))
    t.ir('Mapa')
    t.pg.evaluate("import('/js/som.js').then((m) => { window.som = m; const c = cena('Mapa'); c.soltos = []; c.baus = []; })")
    t.clicar(640, 30)  # o som só abre depois do primeiro toque
    viva = "jogo.sound.getAll().filter((s) => !s.pendingRemove && s.key.startsWith('regiao-')).map((s) => [s.key, s.volume])"
    cheia = lambda: t.pg.wait_for_function(f"() => {{ const v = {viva}; return v.length === 1 && v[0][1] > 0.45; }}", timeout=15000)
    cheia()
    ouvidas = []
    for _ in range(6):
        ouvidas.append(t.pg.evaluate('som.regiaoTocando()'))
        assert t.pg.evaluate("jogo.cache.audio.getKeys().filter((k) => k.startsWith('regiao-')).length") == 1, 'só a que toca fica aberta'
        t.pg.evaluate("(() => { const s = jogo.sound.getAll().find((q) => !q.pendingRemove && q.key.startsWith('regiao-')); s.emit('looped'); s.emit('looped'); })()")
        t.pg.wait_for_function('(k) => som.regiaoTocando() && som.regiaoTocando() !== k', arg=ouvidas[-1], timeout=15000)
        cheia()
    assert set(ouvidas) == {f'regiao-floresta-{k}' for k in (1, 2, 3)} or len(set(ouvidas)) == 2, ouvidas
    assert all(a != b for a, b in zip(ouvidas, ouvidas[1:])), ouvidas
    assert max(t.volumes()) < 0.01, t.volumes()
    # de volta à terra da vila: entra a música de antes, e a da floresta sai da memória
    t.pg.evaluate("(() => { const q = cena('Mapa').passeio; q.destino = null; q.x = 624; q.y = 900; })()")
    t.pg.wait_for_function(f"() => !{viva}.length && !jogo.cache.audio.getKeys().some((k) => k.startsWith('regiao-'))", timeout=8000)
    t.pg.wait_for_timeout(1500)
    assert sum(v > 0.4 for v in t.volumes()) == 1, t.volumes()
    # entrou e saiu no mesmo instante: nada fica tocando sozinho
    t.pg.evaluate("(() => { const c = cena('Mapa'); som.clima(c, 'floresta'); som.clima(c, 'luta'); })()")
    t.pg.wait_for_timeout(2500)
    assert not t.pg.evaluate(viva) and t.volumes()[1] > 0.4, (t.pg.evaluate(viva), t.volumes())
    t.fechar()
    # as Ruínas: músicas próprias, cada uma com a sua duração, no mapa e nos lugares 8 a 15
    t = Tela(p, pasta, salvo(versao=3, etapa=8, xp=900, mapa=[390, 440], fim2Contado=True))
    t.ir('Mapa')
    t.pg.evaluate("import('/js/som.js').then((m) => { window.som = m; const c = cena('Mapa'); c.soltos = []; c.baus = []; })")
    t.clicar(640, 30)
    cheia()
    duracao = "(() => { const s = jogo.sound.getAll().find((q) => !q.pendingRemove && q.key === som.regiaoTocando()); return [s.key, s.markers.laco.duration]; })()"
    ouvidas = {}
    for _ in range(5):
        chave, d = t.pg.evaluate(duracao)
        ouvidas[chave] = d
        assert d == {'1': 68.57, '2': 54.86, '3': 54.86}[chave[-1]], (chave, d)
        t.pg.evaluate("(() => { const s = jogo.sound.getAll().find((q) => !q.pendingRemove && q.key === som.regiaoTocando()); s.emit('looped'); s.emit('looped'); })()")
        t.pg.wait_for_function('(k) => som.regiaoTocando() && som.regiaoTocando() !== k', arg=chave, timeout=15000)
        cheia()
    assert len(ouvidas) >= 2 and all(k.startswith('regiao-ruinas-') for k in ouvidas), ouvidas
    # vai e volta na divisa com a floresta antes de a música baixar: não ficam duas da floresta tocando juntas
    for nome in ('floresta', 'ruinas', 'floresta'):
        t.pg.evaluate("(n) => som.clima(cena('Mapa'), n)", nome)
        t.pg.wait_for_timeout(250)
    t.pg.evaluate("(() => { const q = cena('Mapa').passeio; q.destino = null; q.x = 624; q.y = 700; })()")
    cheia()
    assert t.pg.evaluate('som.regiaoTocando()').startswith('regiao-floresta-')
    for n in (8, 12, 15):
        t.pg.evaluate("(n) => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); setTimeout(() => jogo.scene.start('Vila', { n }), 80); }", n)
        t.cena('Vila')
        t.pg.wait_for_function("() => som.regiaoTocando()?.startsWith('regiao-ruinas-')", timeout=8000)
        cheia()
    t.fechar()


# ---- as Ruínas e o templo (etapas 8 a 15) ----
def salvo_ruinas(etapa=8, **k):
    return salvo(**{'versao': 4, 'etapa': etapa, 'xp': 900, 'mapa': None, 'brasas': 1, 'fim2Contado': True, 'fim3Contado': etapa >= 12, **k})


def continuar_no_titulo(t, cena):
    t.clicar(640, 440)
    t.cena(cena)
    t.pg.wait_for_timeout(400)


def ruinas_salvo(p, pasta):
    """Quem venceu a fase 2 segue dali: sem o fim contado, ouve no lugar 7; com ele, abre no mapa com a seta nas Ruínas."""
    for versao in (3, 4):
        t = Tela(p, pasta, salvo(versao=versao, etapa=8, xp=730, brasas=1, moedas=90, fim2Contado=True, mapa=[390, 555]))
        j = t.pg.evaluate(LER)
        assert (j['etapa'], j['xp'], j['brasas'], j['moedas'], j['fim2Contado'], j['fim3Contado'], j['fim4Contado']) == (8, todos(730), 1, 90, True, False, False), j
        continuar_no_titulo(t, 'Mapa')
        assert t.pg.evaluate("cena('Mapa').seta.visible")
        # quem parou no mapa estreito (até a 0.7.0) volta no mesmo lugar do largo, e salvar de novo não o empurra outra vez
        assert t.pg.evaluate("[cena('Mapa').passeio.x, cena('Mapa').passeio.y]") == [566, 555]
        t.pg.evaluate("import('/js/progresso.js').then((m) => m.salvar())")
        assert (t.dados()['mapa'], t.dados()['mapaLargo']) == ([566, 555], True) and prog(t, "return m.lerSalvo().mapa;") == [566, 555], t.dados()
        t.fechar()
        t = Tela(p, pasta, salvo(versao=versao, etapa=8, xp=730, brasas=1, fim2Contado=False))
        continuar_no_titulo(t, 'Vila')
        assert t.pg.evaluate("cena('Vila').n") == 7
        t.conversa()
        j = t.dados()
        assert (j['etapa'], j['xp'], j['brasas'], j['fim2Contado']) == (8, todos(730), 1, True), j
        t.clicar(245, 50)
        t.cena('Mapa')
        t.fechar()


def ruinas_mapa(p, pasta):
    """Fechadas até a etapa 8; depois, lugar, baús e esqueletos, e da floresta se chega ao lugar 8 pela seta."""
    estado = """(() => { const m = cena('Mapa'); return { livre: [[566, 440], [819, 440], [384, 175], [218, 415]].map(([x, y]) => m.livre(x, y)), baus: m.baus.map((b) => b.n),
      ossos: m.soltos.filter((s) => s.grupo[0].includes('skeleton') || s.grupo[0].includes('temple')).length, lugares: m.lugares.every((l) => m.livre(l.x, l.y) || l.i > m.jogoEtapa) }; })()"""
    for etapa in (7, 8):
        t = Tela(p, pasta, salvo_ruinas(etapa, mapa=[390, 555]))
        t.ir('Mapa')
        t.pg.wait_for_timeout(600)
        d = t.pg.evaluate(estado)
        aberta = etapa >= 8
        assert d['livre'] == [aberta] * 4 and d['ossos'] == (4 if aberta else 0), (etapa, d)
        assert d['baus'] == ([0, 2, 4, 7, 8, 10] if aberta else [0, 2, 4, 7]), d['baus']
        t.foto(f'r0-mapa-{etapa}')
        if not aberta:
            # nem mandando andar para lá se entra: o grupo para na divisa
            t.pg.evaluate("(() => { const m = cena('Mapa'); m.soltos = []; m.baus = []; acelerar(4); m.passeio.destino = { x: 819, y: 440 }; })()")
            t.pg.wait_for_timeout(1500)
            assert t.pg.evaluate("cena('Mapa').passeio.y") > 500
        else:
            # todo lugar e todo baú novo ficam em chão que se pisa, e longe um do outro (os 8 da Mina, ainda fechada aqui, se conferem em fases-seta)
            assert t.pg.evaluate("(() => { const m = cena('Mapa'), l = m.lugares.slice(8, 16); return l.every((a) => m.livre(a.x, a.y) && l.every((b) => a === b || Math.hypot(a.x - b.x, a.y - b.y) > 110)); })()")
            for n, tipo in ((8, 'bau-madeira'), (10, 'bau-ferro')):  # o 9 e o 11 ficam na Montanha e na Arcana (baus-lugares)
                assert t.pg.evaluate("(n) => cena('Mapa').baus.find((b) => b.n === n).tipo", n) == tipo
                t.pg.evaluate("(n) => { const m = cena('Mapa'); m.abrir(m.baus.find((b) => b.n === n)); m.fecharBau(); }", n)
            assert t.dados()['baus'] == [8, 10], t.dados()['baus']
            t.pg.evaluate("(() => { const m = cena('Mapa'); m.soltos = []; acelerar(4); })()")
            x, y = t.pg.evaluate("(() => { const m = cena('Mapa'), v = m.cameras.main.worldView; return [m.seta.x - v.x, m.seta.y - v.y]; })()")
            t.clicar(x, y)
            t.cena('Vila', 9000)
            assert t.pg.evaluate("cena('Vila').n") == 8
        t.fechar()


def ruinas_lugares(p, pasta, etapas):
    """Os lugares novos, quatro por fase (o Chrome não passa de meio minuto): cada um com o seu fundo, caminho a pé até os inimigos e a conversa certa. A voz do anel não tem rosto."""
    t = Tela(p, pasta, salvo_ruinas(etapas[0]))
    fundos, voz = [], False
    for etapa in etapas:
        t.pg.evaluate("async (e) => { const j = (await import('/js/progresso.js')).jogo; j.etapa = e; j.fim3Contado = e >= 12; }", etapa)
        t.ir('Vila')
        t.pg.wait_for_timeout(500)
        n, x, y, f = t.pg.evaluate("(() => { const v = cena('Vila'); return [v.n, ...v.lugar.saida, v.lugar.fundo]; })()")
        assert n == etapa, (n, etapa)
        fundos.append(f)
        t.foto(f'r1-lugar-{etapa}')
        # o começo, a saída e o caminho reto entre os dois estão no chão
        assert t.pg.evaluate("""(() => { const l = cena('Vila').lugar, q = new Phaser.Geom.Polygon(l.chao.flat()), [a, b] = [l.inicio, l.saida];
          return [...Array(51)].every((_, i) => q.contains(a[0] + (b[0] - a[0]) * i / 50, a[1] + (b[1] - a[1]) * i / 50)); })()"""), etapa
        t.pg.evaluate("acelerar(3)")
        t.clicar(x, y - 55)
        t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
        t.pg.evaluate("acelerar(1)")
        assert t.pg.evaluate("""async (e) => { const { CONVERSAS } = await import('/js/falas.js'), { ETAPAS } = await import('/js/dados.js');
          return cena('Dialogo').linhas === CONVERSAS[ETAPAS[e].conversa] && cena('Vila').passeio.seguindo.length === 3; }""", etapa), etapa
        for _ in range(40):
            quem = t.pg.evaluate("(() => { const d = cena('Dialogo'); return d.i < d.linhas.length ? d.linhas[d.i][0] : null; })()")
            if quem == 'voz' and not voz:
                voz = True
                t.clicar(160, 690, 200)
                assert t.pg.evaluate("(() => { const d = cena('Dialogo'); return [d.nome.text, d.retrato.visible, d.semRosto.visible]; })()") == ['Voz', False, True]
                t.foto('r2-voz')
                t.clicar(160, 690, 200)
                quem = t.pg.evaluate("cena('Dialogo').linhas[cena('Dialogo').i][0]")
                if quem != 'voz':
                    assert t.pg.evaluate("(() => { const d = cena('Dialogo'); return [d.retrato.visible, d.semRosto.visible]; })()") == [True, False]
            if not t.pg.evaluate("jogo.scene.isActive('Dialogo')"):
                break
            t.clicar(160, 690, 60)
        t.cena('Tatico' if etapa in (11, 15) else 'Turnos')
    nome = 'ruinas' if etapas[0] == 8 else 'templo'
    assert fundos == [nome, f'{nome}-2', f'{nome}-3', nome], fundos
    assert voz == (etapas[0] == 12), 'só o templo tem a voz do anel'
    t.fechar()


def ruinas_fins(p, pasta):
    """O fim das fases 3 e 4: contado uma vez, no lugar do chefe."""
    for etapa, lugar, marca in ((12, 11, 'fim3Contado'), (16, 15, 'fim4Contado')):
        t = Tela(p, pasta, salvo_ruinas(etapa, brasas=2 if etapa == 16 else 1, **{marca: False}))
        continuar_no_titulo(t, 'Vila')
        assert t.pg.evaluate("cena('Vila').n") == lugar
        t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=5000)
        assert t.pg.evaluate("async (e) => cena('Dialogo').linhas === (await import('/js/falas.js')).CONVERSAS[e]", 'f3-fim' if etapa == 12 else 'f4-fim')
        t.conversa()
        assert t.dados()[marca]
        t.pg.reload()
        t.preparar()
        continuar_no_titulo(t, 'Mapa')
        assert t.pg.evaluate("cena('Mapa').seta.visible")
        t.ir('Vila')  # voltando ao lugar, a conversa não se repete
        t.pg.wait_for_timeout(500)
        assert not t.pg.evaluate("jogo.scene.isActive('Dialogo')")
        for nome in ('Grupo', 'Mochila', 'Cidade'):
            t.ir(nome)
        assert t.dados()['brasas'] == (2 if etapa == 16 else 1)
        t.fechar()




def nas_ruinas(p, pasta, etapa, cena, **k):
    """O jogo aberto na etapa, já dentro da luta."""
    t = Tela(p, pasta, salvo(**{'versao': 4, 'etapa': etapa, 'xp': 1400 if etapa < 12 else 2600, 'mapa': None, **k}))
    t.ir(cena)
    if cena == 'Turnos':
        t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)
    t.pg.wait_for_timeout(500)
    return t


def ruinas_luta(p, pasta, etapa):
    """Cada luta e chefe das Ruínas até o resultado: a etapa avança, com XP e abates contados uma vez só."""
    chefe = etapa in (11, 15)
    t = nas_ruinas(p, pasta, etapa, 'Tatico' if chefe else 'Turnos')
    t.foto(f'r{etapa:02}-luta')
    xp = t.pg.evaluate("jogo && import('/js/dados.js').then((m) => (m.ETAPAS[%d].luta ?? m.ETAPAS[%d].chefe).xp)" % (etapa, etapa))
    antes = t.pg.evaluate(f"cena('{'Tatico' if chefe else 'Turnos'}').{'todos.filter((u) => !u.heroi)' if chefe else 'inimigos'}.map((u) => u.tex)")
    if chefe:
        t.pg.evaluate("cena('Tatico').vivos(true).forEach((h) => { h.vida = h.max = 9000; h.atk = 300; }); acelerar(10); autoTatico()")
    else:
        t.pg.evaluate("cena('Turnos').herois.forEach((u) => { u.vida = u.max = 9000; u.atk = 120; }); acelerar(10); autoTurnos()")
    t.cena('Resultado', 25000)
    t.pg.evaluate("acelerar(1)")
    j = t.dados()
    assert j['etapa'] == etapa + 1 and j['xp'] == todos((1400 if etapa < 12 else 2600) + xp), (etapa, j['etapa'], j['xp'], xp)
    if not chefe:  # quem levantou e caiu de novo conta uma vez
        assert j['abates'] == {m: antes.count(m) for m in set(antes)} and j['moedas'] == t.pg.evaluate("(l) => import('/js/dados.js').then((d) => l.reduce((n, m) => n + d.INIMIGOS[m].moedas, 0))", antes), j
    if etapa == 15:
        assert j['brasas'] == 2, j
    t.fechar()


# luta em turnos parada; `golpe(i, id, cls, opções)` solta um golpe de monstro e `bate(cls, i, parte)` um golpe de herói
E_PARADA = """(async () => { const s = window.S = cena('Turnos'), d = await import('/js/dados.js'); window.D = d; s.proximo = () => {}; s.esconder(); s.palco.focar();
  window.h = Object.fromEntries(s.herois.map((u) => [u.cls, u]));
  for (const u of s.todos) u.vida = u.max = 900;
  window.golpe = async (i, id, cls, { antes = null, defende = false, erguido = false } = {}) => { const e = S.inimigos[i], a = h[cls]; for (const x of S.herois) Object.assign(x, { vida: 900, defendendo: false, atordoado: false });
    a.defendendo = defende; e.vida = 900; e.tonto = false; e.golpe = id && { id, alvo: id === 'escudo' ? undefined : a, erguido }; // o escudo não mira ninguém
    const t0 = S.time.now; let chegou = 0, valor = false;
    Object.defineProperty(S, 'guarda', { configurable: true, get: () => valor, set: (v) => { if (valor && !v) chegou = S.time.now - t0; valor = v; } });
    if (antes !== null) { const olhar = () => { if (S.time.now - t0 >= antes) { S.input.emit('pointerdown'); S.events.off('update', olhar); } }; S.events.on('update', olhar); }
    await S.executar(e, e.golpe);
    return { danos: S.herois.map((x) => 900 - x.vida), dano: 900 - a.vida, revide: 900 - e.vida, chegou: Math.round(chegou), x: Math.round(e.spr.x), casa: e.casa.x, atordoado: !!a.atordoado }; };
  window.bate = async (cls, i, parte, atk = null) => { const e = S.inimigos[i], u = h[cls], v = e.vida, sorte = Math.random, meu = u.atk;
    if (atk !== null) u.atk = atk;
    await S.bater(u, [e], d.ataquesDe(cls).at(-1), parte); u.atk = meu; return v - e.vida; }; })()"""


def esqueletos_levantar(p, pasta):
    """Cai, fica no chão fora de alcance e levanta uma vez; não levanta com golpe na cabeça, de impacto, nem sendo o último."""
    t = nas_ruinas(p, pasta, 9, 'Turnos')
    t.pg.evaluate(E_PARADA)
    estado = "(i) => { const e = S.inimigos[i]; return [e.vivo, e.caido, e.golpe?.id ?? null, e.vida, pose(e), e.levanta]; }"
    derruba = "async ([cls, i, parte]) => { S.inimigos[i].vida = 1; await bate(cls, i, parte, 900); await S.encerrar(); }"
    t.pg.evaluate(derruba, ['warrior', 0, 'nucleo'])
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate(estado, 0) == [False, True, 'levantar', 0, 'skeleton-warrior-caido', False]
    t.foto('e1-caido')
    r = t.pg.evaluate("(() => [S.vivos(false).length, S.proximasVezes === undefined, [...S.porVelocidade()].includes(S.inimigos[0]), S.inimigos[0].spr.alpha, S.inimigos[0].aviso.visible && S.inimigos[0].aviso.text])()")
    assert r == [2, False, True, 1, 'Levantar'], r
    # escolhendo o alvo, o caído não entra
    r = t.pg.evaluate("(() => { S.ativo = h.rogue; S.menu(); S.mirar(ataquesDe('rogue')[1]); const n = S.vivos(false).includes(S.inimigos[0]); S.esconder(); S.palco.focar(); return n; })()")
    assert r is False
    t.pg.evaluate("S.ativo = S.inimigos[0]; S.vezDoInimigo(S.inimigos[0])")
    t.pg.wait_for_function("() => S.inimigos[0].golpe && S.inimigos[0].golpe.id !== 'levantar'", timeout=6000)
    r = t.pg.evaluate(estado, 0)
    assert r[:2] == [True, False] and r[3] == 360 and r[4] == 'folha-skeleton-warrior-parado', r  # 40% dos 900
    t.foto('e2-levantou')
    t.pg.evaluate(derruba, ['warrior', 0, 'nucleo'])
    assert t.pg.evaluate(estado, 0)[:2] == [False, False], 'levantou duas vezes'
    t.pg.wait_for_function("() => S.inimigos[0].spr.alpha === 0", timeout=4000)
    t.fechar()
    for cls, parte in (('warrior', 'cabeca'), ('dwarf', 'base')):
        t = nas_ruinas(p, pasta, 9, 'Turnos')
        t.pg.evaluate(E_PARADA)
        t.pg.evaluate(derruba, [cls, 1, parte])
        assert t.pg.evaluate(estado, 1)[:2] == [False, False], (cls, parte)
        # o último de pé: a luta acaba na hora, mesmo com um caído
        if cls == 'dwarf':
            t.pg.evaluate(derruba, ['warrior', 0, 'nucleo'])
            assert t.pg.evaluate(estado, 0)[1] is True
            t.pg.evaluate("S.inimigos[2].vida = 1; bate('warrior', 2, 'nucleo', 900).then(() => S.encerrar()); 0")
            t.pg.wait_for_function("() => S.fim && !S.inimigos.some((e) => e.caido)", timeout=6000)
            t.cena('Resultado')
        t.fechar()


def esqueletos_golpes(p, pasta):
    """Espadada, montante e varrida em dois: o anel fecha junto, e um aparo cancela tudo, para os dois."""
    t = nas_ruinas(p, pasta, 10, 'Turnos')  # Guerreiro, Guarda, Guerreiro
    t.pg.evaluate(E_PARADA)
    golpe = lambda i, id, cls, **o: t.pg.evaluate('(a) => golpe(...a)', [i, id, cls, o])
    CHEGA = t.pg.evaluate("import('/js/cenas/turnos.js').then((m) => m.CHEGA)")
    for i, id, cls in ((0, 'espadada', 'mage'), (1, 'montante', 'dwarf'), (1, 'varrida', 'rogue')):
        golpe(i, id, cls, erguido=True)  # o primeiro cria os quadros das poses e sai mais lento
        r = golpe(i, id, cls, erguido=True, antes=CHEGA[id] - 110)
        assert r['danos'] == [0] * 4 and r['revide'] > 0 and r['x'] == r['casa'], (id, r)
        assert abs(r['chegou'] - CHEGA[id]) < 90, (id, 'o anel não fecha na hora', r['chegou'])
        print(id, 'chegou em', r['chegou'], 'ms')
        cheio = golpe(i, id, cls, erguido=True)
        assert cheio['dano'] > 0 and sum(1 for x in cheio['danos'] if x) == (2 if id == 'varrida' else 1) and not cheio['atordoado'], (id, cheio)
    t.fechar()


def esqueletos_escudo(p, pasta):
    """O montante cancelado no peito, e o escudo, que as pernas derrubam."""
    t = nas_ruinas(p, pasta, 10, 'Turnos')
    t.pg.evaluate(E_PARADA)
    golpe = lambda i, id, cls, **o: t.pg.evaluate('(a) => golpe(...a)', [i, id, cls, o])
    # montante: uma vez erguendo; o peito cancela, as pernas não; o seguinte sai de qualquer jeito
    r = t.pg.evaluate("""(async () => { const e = S.inimigos[1], a = h.mage; a.vida = 900; const armar = async () => { e.fechadas.clear(); e.golpe = { id: 'montante', alvo: a }; await S.executar(e, e.golpe); };
      e.firme = false; await armar(); const ergueu = [e.golpe.erguido, pose(e), a.vida];
      await S.sentir(e, 'base'); const pernas = !!e.golpe; await S.sentir(e, 'nucleo'); const peito = [e.golpe, pose(e), e.firme];
      await armar(); await S.sentir(e, 'nucleo'); return [ergueu, pernas, peito, !!e.golpe?.erguido]; })()""")
    assert r == [[True, 'temple-guard-armar', 900], True, [None, 'temple-guard', True], True], r
    # escudo: erguido na vez dele; corta cabeça e peito; as pernas derrubam e entram inteiras; não ergue duas vezes seguidas
    golpe(0, 'escudo', 'mage')
    assert t.pg.evaluate("S.inimigos[0].escudo")
    t.pg.wait_for_timeout(200)
    t.foto('e3-escudo')
    r = t.pg.evaluate("""(async () => { const { decidir } = await import('/js/monstros.js'), e = S.inimigos[0], g = new Set(), sorte = Math.random;
      for (let i = 0; i < 200; i++) g.add(decidir(e, { herois: S.livres(), monstros: S.vivos(false) }).id);
      const um = async (parte, escudo) => { e.escudo = escudo; e.vida = 900; Math.random = () => (new Error().stack.includes('at rolar') ? 0.5 : sorte()); const d = await bate('warrior', 0, parte, 100); Math.random = sorte; return [d, e.escudo]; };
      const out = [[...g]]; for (const parte of ['nucleo', 'cabeca', 'base']) out.push(await um(parte, true), await um(parte, false)); return out; })()""")
    assert r[0] == ['espadada'], r
    for (com, ficou), (sem, _), parte in ((r[1], r[2], 'nucleo'), (r[3], r[4], 'cabeca'), (r[5], r[6], 'base')):
        if parte == 'base':
            assert com == sem and not ficou, r
        else:
            assert abs(com - sem / 2) <= 1 and ficou, (parte, r)
    # um golpe só: com um segundo já sorteado, ele poderia erguer o escudo de novo na mesma vez
    r = t.pg.evaluate("""(async () => { const e = S.inimigos[0]; Object.assign(e, { escudo: true, cargas: 1, depois: [], golpe: { id: 'espadada', alvo: h.mage } });
      const vez = S.vezDoInimigo(e), logo = e.escudo; await vez; return [logo, e.escudo]; })()""")
    assert r == [False, False], ('o escudo passou da vez dele', r)
    t.pg.wait_for_timeout(1500)
    t.fechar()


def esqueletos_fotos(p, pasta):
    """Cada golpe no auge, os avisos, a escolha da parte e a ficha."""
    for etapa, nome in ((8, 'a'), (10, 'b'), (12, 'c')):
        t = nas_ruinas(p, pasta, etapa, 'Turnos', abates={'skeleton-warrior': 30, 'temple-guard': 10})
        t.pg.evaluate(E_PARADA)
        ids = t.pg.evaluate("S.inimigos.map((e) => e.tex === 'temple-guard' ? 'montante' : 'espadada')")
        t.pg.evaluate("(ids) => { S.inimigos.forEach((e, i) => { e.golpe = { id: i === 1 && e.tex === 'temple-guard' ? 'varrida' : i === 0 && e.tex === 'skeleton-warrior' ? 'escudo' : ids[i], alvo: [h.mage, h.warrior, h.dwarf][i] }; if (e.golpe.id === 'escudo') delete e.golpe.alvo; }); S.ativo = h.rogue; }", ids)
        t.pg.wait_for_timeout(500)
        t.foto(f'e4{nome}-avisos')
        assert t.pg.evaluate("S.inimigos.map((e) => e.aviso.visible && e.aviso.x + e.aviso.width).filter((x) => x > 1280)") == []
        for i, tex in enumerate(t.pg.evaluate("S.inimigos.map((e) => e.tex)")[:2]):
            for id, ms in ((('montante', 640), ('varrida', 610)) if tex == 'temple-guard' else (('espadada', 600),)):
                t.pg.evaluate("([i, id]) => { window.pronto = 0; const e = S.inimigos[i]; e.golpe = { id, alvo: h.warrior, erguido: true }; S.executar(e, e.golpe).then(() => { pronto = 1; }); }", [i, id])
                t.pg.wait_for_timeout(ms)
                t.foto(f'e5{nome}-{id}')
                t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
        t.pg.evaluate("S.ativo = h.rogue; S.mirar(ataquesDe('rogue')[1]); S.aoEscolher(S.inimigos[1]); 0")
        t.pg.wait_for_timeout(700)
        t.foto(f'e6{nome}-partes')
        assert t.pg.evaluate("S.bPartes.map((b) => b.list[2].text)") == ['Cabeça', 'Peito', 'Pernas']
        t.fechar()


def guardiao(p, pasta):
    """Esqueleto de Duas Mãos: giro, investida com o chefe mudando de casa, a guarda que ele chama, o montante que se apara."""
    t = nas_ruinas(p, pasta, 11, 'Tatico')
    t.foto('k0-duas-maos')
    assert t.pg.evaluate("[cena('Tatico').chefe.tex, cena('Tatico').chefe.tam, cena('Tatico').chefe.max]") == ['two-handed-skeleton', 2, t.pg.evaluate("import('/js/dados.js').then((m) => m.vidaDoChefe(7, 'two-handed-skeleton'))")]
    t.pg.evaluate(B_CHEFE)
    t.pg.evaluate("por(S.chefe, 6, 2); por(h.warrior, 4, 2); por(h.mage, 1, 3); por(h.rogue, 0, 0); por(h.dwarf, 6, 5)")
    cai = "async () => { const antes = S.vivos(true).map((u) => u.vida), dentro = S.vivos(true).map((u) => S.marca.area.has(u.c + ',' + u.r)); await S.cuspir(); return [dentro, S.vivos(true).map((u, i) => u.vida < antes[i])]; }"
    r = t.pg.evaluate("(() => { S.marcadas = 0; S.marcar(); return [S.marca.tipo, S.marca.area.size, S.vivos(true).map((u) => S.naMarca(u.c, u.r))]; })()")
    assert r[0] == 'giro' and r[1] == 20 and sorted(r[2]) == [False, False, True, True], r
    t.pg.wait_for_timeout(250)
    t.foto('k1-marca-giro')
    t.pg.evaluate("window.pronto = 0; (%s)().then((x) => { window.res = x; pronto = 1; }); 0" % cai)
    t.pg.wait_for_timeout(330)
    t.foto('k2-giro')
    t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
    dentro, feriu = t.pg.evaluate('window.res')
    assert dentro == feriu, (dentro, feriu)
    # investida: a faixa até a borda; ele termina no fim dela, sem ficar em cima de ninguém
    t.pg.evaluate("por(h.warrior, 3, 2); por(h.mage, 0, 2); S.chefe.provocado = { por: h.warrior, turnos: 1 }; S.marcadas = 1; S.marcar()")
    assert t.pg.evaluate("[S.marca.tipo, S.marca.area.size, S.marca.passo]") == ['investida', 12, [-1, 0]]
    t.pg.wait_for_timeout(250)
    t.foto('k3-marca-investida')
    t.pg.evaluate("window.pronto = 0; (%s)().then((x) => { window.res = x; pronto = 1; }); 0" % cai)
    t.pg.wait_for_timeout(600)
    t.foto('k4-investida')
    t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
    dentro, feriu = t.pg.evaluate('window.res')
    assert dentro == feriu and sum(dentro) == 2, (dentro, feriu)
    assert t.pg.evaluate("[S.chefe.c, S.chefe.r, S.vivos(true).some((u) => S.em(u.c, u.r) !== u)]") == [1, 2, False], t.pg.evaluate("[S.chefe.c, S.chefe.r]")
    # caiu quem estava no fim da faixa: ele vai até a borda
    t.pg.evaluate("por(S.chefe, 6, 2); h.mage.vida = 1; S.chefe.provocado = { por: h.warrior, turnos: 1 }; S.marcadas = 1; S.marcar()")
    t.pg.evaluate("S.cuspir()")
    assert t.pg.evaluate("[S.chefe.c, h.mage.vivo]") == [0, False]
    t.pg.evaluate("S.chefe.provocado = null; por(S.chefe, 7, 2); S.marcadas = 2; S.marcar()")
    t.pg.wait_for_function("() => S.batedores() === 2", timeout=8000)
    t.pg.wait_for_timeout(800)
    t.foto('k5-guarda')
    assert t.pg.evaluate("S.vivos(false).filter((e) => e !== S.chefe).every((e) => e.tex === 'skeleton-warrior' && !e.levanta)")
    t.pg.evaluate("por(h.warrior, 6, 3); window.morto = S.vivos(false).find((e) => e !== S.chefe); S.em(morto.c, morto.r); 0")
    t.pg.evaluate("por(morto, 4, 4); por(h.rogue, 3, 4)")
    tempos = {}
    conferir_aparo(t, tempos, 'chefe', 'warrior', True, 'montante')
    conferir_aparo(t, tempos, 'morto', 'rogue', True, 'espadada')
    # esqueleto chamado não levanta
    r = t.pg.evaluate("import('/js/combate.js').then(async (m) => { await m.ferir(S, morto, 9999); return [morto.vivo, !!morto.caido]; })")
    assert r == [False, False], r
    t.pg.wait_for_function("() => morto.spr.alpha === 0", timeout=4000)
    t.fechar()
    return f'acerto em ms: {tempos}'


def mago_osso(p, pasta):
    """Esqueleto Mago: ergue os mortos, a barreira que some com eles, a cruz que deixa fogo azul e a chuva."""
    t = nas_ruinas(p, pasta, 15, 'Tatico')
    t.foto('s0-mago')
    t.pg.evaluate(B_CHEFE)
    r = t.pg.evaluate("[S.chefe.tex, S.chefe.alc, S.chefe.tam, S.chefe.barreira, S.selo.visible]")
    assert r == ['skeleton-mage', 4, 1, 0, False], r
    t.pg.evaluate("S.marcadas = 0; S.marcar()")
    t.pg.wait_for_function("() => S.batedores() === 2", timeout=8000)
    t.pg.wait_for_timeout(900)
    t.foto('s1-barreira')
    dano = "import('/js/combate.js').then(async (m) => { S.chefe.vida = 900; await m.ferir(S, S.chefe, 100); return [900 - S.chefe.vida, S.chefe.barreira, S.selo.visible]; })"
    assert t.pg.evaluate(dano) == [60, 0.4, True]
    r = t.pg.evaluate("(() => { S.marcar(); return [S.marca.tipo, S.marca.area.size, [...S.marca.area].every((k) => { const [c, r] = k.split(',').map(Number); return c === S.marca.c || r === S.marca.r; })]; })()")
    assert r == ['chamar', 0, True] or r == ['cruz', 18, True], r
    t.pg.wait_for_timeout(300)
    t.foto('s2-marca-cruz')
    t.pg.evaluate("window.antes = S.vivos(true).map((u) => u.vida); window.dentro = S.vivos(true).map((u) => S.marca.area.has(u.c + ',' + u.r)); window.pronto = 0; S.cuspir().then(() => { pronto = 1; }); 0")
    t.pg.wait_for_timeout(420)
    t.foto('s3-cruz')
    t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
    assert t.pg.evaluate("S.vivos(true).every((u, i) => (u.vida < antes[i]) === dentro[i])")
    assert t.pg.evaluate("[S.fogo.turnos, S.fogo.area.size]") == [2, 18]
    t.pg.wait_for_timeout(300)
    t.foto('s4-fogo-azul')
    assert t.pg.evaluate("S.labaredas.every((o) => o.texture.key.startsWith('fx-chama-azul') && o.anims.isPlaying)")
    r = t.pg.evaluate("(async () => { const antes = S.vivos(true).map((u) => [u.vida, S.fogo.area.has(u.c + ',' + u.r)]); await S.queimar(); return S.vivos(true).every((u, i) => (u.vida < antes[i][0]) === antes[i][1]); })()")
    assert r is True
    t.pg.evaluate("S.fogo = null; S.marcadas = 2; S.marcar()")
    assert t.pg.evaluate("S.marca.tipo") == 'chuva'
    t.pg.wait_for_timeout(300)
    t.pg.evaluate("window.pronto = 0; S.cuspir().then(() => { pronto = 1; }); 0")
    t.pg.wait_for_timeout(600)
    t.foto('s5-chuva')
    t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
    t.pg.evaluate("import('/js/combate.js').then(async (m) => { for (const e of S.vivos(false).filter((u) => u !== S.chefe)) await m.ferir(S, e, 9999); })")
    t.pg.wait_for_timeout(1200)
    assert t.pg.evaluate(dano) == [100, 0, False]
    t.foto('s6-sem-barreira')
    tempos = {}
    t.pg.evaluate("por(S.chefe, 7, 3); por(h.warrior, 6, 3)")
    conferir_aparo(t, tempos, 'chefe', 'warrior', True, 'fogo azul')
    t.fechar()
    return f'acerto em ms: {tempos}'


# As conversas que revelam a história, como foram aprovadas: (quem, frase), com o nome que aparece na tela.
_T, _M, _A, _P, _N, _C = 'Taverneira', 'Maga da tenda', 'Ancião', 'Aprendiz de ferreiro', 'Menina', 'Coveira'
_G, _L, _D = 'Guerreiro', 'Ladino', 'Anão'
REVELADO = {
    'taverneira': [(_T, 'Um homem de capuz dormiu aqui. Pagou bem e não tirou as luvas.'), (_T, 'Olha a moeda do homem de capuz. Ninguém aceita.'),
                   (_G, 'Essa moeda é de onde eu vim.'), (_T, 'E ele?'), (_G, 'Espero que não.')],
    'maga': [(_G, 'Existe caminho para outro mundo?'), (_M, 'Com uma brasa, não. Com a chama inteira, ela abre.'), (_G, 'Faltam cinco.'), (_M, 'Então não perca essa.')],
    'anciao': [(_A, 'Meu avô falava de um guardião, lá no vulcão. Cuidava da chama.'), (_G, 'E o que houve com ele?'), (_A, 'Ninguém foi ver. A chama nunca tinha falhado.')],
    'aprendiz': [(_P, 'Tem um A dentro de um círculo na sua espada.'), (_D, 'Marca do meu clã. Todo martelo de lá tem.'), (_G, 'E esta espada veio de lá?'), (_D, 'Devia ter vindo.')],
    'menina': [(_N, 'Minha avó diz que o Ceifador não tem rosto. Só capuz e luvas.'), (_L, 'E o que ele quer?'), (_N, 'Que ninguém durma tarde.')],
    'coveira1': [(_C, 'Enterrei o mesmo homem três vezes. Na quarta, cobro.'), (_C, 'Aquela vazia era de um rapaz novo. O irmão pagou e nunca mais veio.'), (_L, 'Vamos andando.')],
    'coveira2': [(_C, 'Alguém fechou a cova do rapaz. Ficou melhor que as minhas.'), (_L, 'Quanto eu devo?'), (_C, 'Nada. Volte de vez em quando.')],
}
SEGUNDA = {
    'anciao': 'Duas brasas. Meu avô não viu nem uma apagar.', 'taverneira': 'Passou um mineiro por aqui. Com pressa e sem chapéu.',
    'aprendiz': 'Duas forjas acesas. Dá para ver a fumaça da outra daqui.', 'mercadora': 'Já chega mercadoria das ruínas. Osso eu não compro.',
    'maga': 'Uma brasa puxa a outra. Repare para onde ela esquenta.', 'guarda': 'Veio gente da mina pedir abrigo. Disseram que a pedra fechou a saída.',
    'campones': 'O espantalho voltou. Não fui eu que busquei.', 'menina': 'A Pipoca chocou! O pintinho se chama Brasa.',
}
SINAIS = "cena('Cidade').pontos.filter((p) => p.sinal?.active).map((p) => p.quem).sort()"
CELULAR = dict(viewport={'width': 844, 'height': 390}, has_touch=True, is_mobile=True, device_scale_factor=2)


def salvo_conversas(etapa=8, brasas=1, **k):
    return salvo(**{'versao': 4, 'etapa': etapa, 'xp': 900, 'mapa': None, 'brasas': brasas, 'fim2Contado': True, 'fim3Contado': etapa >= 12, 'fim4Contado': etapa >= 16, **k})


def ouvir_tudo(t, foto=None, quais=range(1, 9)):
    """Passa a conversa até o fim e devolve o que apareceu, conferindo o retrato e se o texto cabe no painel."""
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=12000)
    falas = []
    x, y, larg = t.pg.evaluate("(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.x, r.y, r.width]; })()")
    while t.pg.evaluate("jogo.scene.isActive('Dialogo')"):
        assert len(falas) < 8, ('a conversa não andou', falas[-1])
        t.pg.wait_for_timeout(80)
        nome, frase, retrato, quem, pe = t.pg.evaluate("""(() => { const d = cena('Dialogo'); d.completar(); const l = d.linhas[d.i];
          return [d.nome.text, d.corpo.text, [d.retrato, d.semRosto].filter((o) => o.visible).map((o) => o.texture.key).join(), l[0], d.corpo.getBounds().bottom]; })()""")
        assert retrato == f'retrato-{quem}' and pe <= 700, (retrato, quem, pe, frase)
        falas.append((nome, frase))
        if foto and len(falas) in quais:
            t.foto(f'{foto}-{len(falas)}')
        t.clicar(x + 160 * larg / 1280, y + 690 * larg / 1280, 80)
    t.pg.wait_for_timeout(350)  # a cena só volta a aceitar toque depois de uma pausa curta
    return falas


def falar_com(t, quem):
    """Manda o grupo até o morador, como o toque nele."""
    t.pg.evaluate("q => { acelerar(4); const s = cena('Cidade'), p = s.pontos.find((o) => o.quem === q); s.alvo = p; s.ir(p.x, p.y); }", quem)


def textos_da_loja(t, quem):
    t.cena('Loja')
    t.pg.wait_for_timeout(450)
    assert t.pg.evaluate("cena('Loja').quem") == quem
    return t.pg.evaluate("cena('Loja').children.list.filter((o) => o.text).map((o) => o.text)")


def conversas_vila(p, pasta, quems, brasas=1):
    """Cada conversa toca uma vez, inteira; a loja abre em seguida; depois é a fala de sempre."""
    t = Tela(p, pasta, salvo_conversas(brasas=brasas))
    t.ir('Cidade')
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate(SINAIS) == ['anciao', 'aprendiz', 'maga', 'menina', 'taverneira']
    depois = t.pg.evaluate("import('/js/falas.js').then((m) => m.MORADORES)")
    for quem in quems:
        fala = SEGUNDA[quem] if brasas == 2 else depois[quem]['depois']
        loja = quem in ('taverneira', 'maga', 'aprendiz')
        falar_com(t, quem)
        assert ouvir_tudo(t) == REVELADO[quem], quem
        assert quem in t.dados()['ouvidas']
        if loja:
            assert fala in textos_da_loja(t, quem)
            t.clicar(1170, 42)
            t.cena('Cidade')
            t.pg.wait_for_timeout(500)
        assert quem not in t.pg.evaluate(SINAIS)
        falar_com(t, quem)  # de novo: tudo como sempre
        if loja:
            assert fala in textos_da_loja(t, quem) and not t.pg.evaluate("jogo.scene.isActive('Dialogo')")
            t.clicar(1170, 42)
            t.cena('Cidade')
            t.pg.wait_for_timeout(500)
        else:
            assert ouvir_tudo(t) == [(depois[quem]['nome'], fala)], quem
    t.fechar()


def conversas_segunda(p, pasta):
    """Com duas brasas, os oito têm fala nova, inclusive no painel das lojas; sem brasa, não há sinal."""
    t = Tela(p, pasta, salvo_conversas(brasas=2, ouvidas=list(REVELADO)))
    t.ir('Cidade')
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate(SINAIS) == []
    for quem in ('anciao', 'guarda', 'campones', 'menina'):
        t.pg.evaluate("q => { const s = cena('Cidade'); s.agir(s.pontos.find((o) => o.quem === q)); }", quem)
        assert [f for _, f in ouvir_tudo(t)] == [SEGUNDA[quem]], quem
    for quem in ('taverneira', 'mercadora', 'maga', 'aprendiz'):
        t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
        t.pg.wait_for_timeout(80)
        t.pg.evaluate("q => { jogo.scene.start('Loja', { quem: q }); }", quem)
        assert SEGUNDA[quem] in textos_da_loja(t, quem), quem
        t.foto(f'v-loja-{quem}')
    t.fechar()
    t = Tela(p, pasta, salvo_conversas(brasas=0))
    t.ir('Cidade')
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate(SINAIS) == []
    t.fechar()


def conversas_salvo(p, pasta):
    """`ouvidas` sobrevive a salvar e abrir; o salvo sem o campo abre vazio; o que não é nome de conversa fica de fora."""
    for extra, esperado in (({}, []), ({'ouvidas': 'maga'}, []), ({'ouvidas': {'maga': True}}, []), ({'ouvidas': None}, []),
                            ({'ouvidas': ['maga', 'x', 5, None, '__proto__', 'maga', 'anciao']}, ['maga', 'anciao'])):
        t = Tela(p, pasta, salvo_conversas(**extra))
        assert t.pg.evaluate(LER)['ouvidas'] == esperado, (extra, esperado)
        t.pg.reload()
        t.preparar()
        assert t.pg.evaluate(LER)['ouvidas'] == esperado
        t.fechar()
    t = Tela(p, pasta, salvo(versao=3, etapa=8, xp=730, brasas=1))
    assert t.pg.evaluate(LER)['ouvidas'] == []
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.ouvir('taverneira'); m.ouvir('taverneira'); m.ouvir('nada'); })")
    t.pg.reload()
    t.preparar()
    assert t.pg.evaluate(LER)['ouvidas'] == ['taverneira']
    t.pg.evaluate("import('/js/progresso.js').then((m) => m.comecarNovo())")
    assert t.dados()['ouvidas'] == []
    t.fechar()


def coveira_na_tela(t):
    return t.pg.evaluate("""(() => { const s = cena('Vila'), c = s.pontos.find((p) => p.spr?.texture?.key === 'coveira');
      if (!c) return null; const sinal = s.children.list.filter((o) => o.type === 'Arc' && o.active).length;
      return { x: c.x, y: c.y, alt: c.alt, sinal, chao: s.passeio.livre(c.x, c.y), seta: [Math.round(s.seta.x), s.seta.visible] }; })()""")


def conversas_coveira(p, pasta, etapa, brasas, nome):
    """A Coveira na terceira luta da fase 3: antes e depois da segunda brasa, repetindo, com o sinal só até ouvir."""
    if True:
        t = Tela(p, pasta, salvo_conversas(etapa, brasas))
        t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
        t.pg.wait_for_timeout(80)
        t.pg.evaluate("() => { jogo.scene.start('Vila', { n: 10 }); }")
        t.cena('Vila')
        t.pg.wait_for_timeout(600)
        c = coveira_na_tela(t)
        assert c['sinal'] == 1 and c['chao'] and c['x'] < 530 and 115 < c['alt'] < 135, c
        if etapa == 10:  # a seta continua nos esqueletos
            assert c['seta'] == [950, True], c
        t.foto(f'v-{nome}-lugar')
        for volta in range(2):
            t.pg.evaluate("acelerar(1)")
            t.clicar(c['x'], c['y'] - 60)
            assert ouvir_tudo(t, f'v-{nome}-fala' if not volta else None) == REVELADO[nome], nome
            assert t.pg.evaluate("cena('Vila').passeio.dist(cena('Vila').pontos.find((p) => p.opcional))") < 95
            assert coveira_na_tela(t)['sinal'] == 0 and t.dados()['ouvidas'] == [nome]
        t.fechar()


def conversas_coveira_ouvida(p, pasta):
    """Já ouvida, sem sinal; e a Coveira só mora no lugar 10."""
    t = Tela(p, pasta, salvo_conversas(10, 1, ouvidas=['coveira1']))
    t.ir('Vila')
    t.pg.wait_for_timeout(500)
    assert coveira_na_tela(t)['sinal'] == 0
    t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
    t.pg.wait_for_timeout(80)
    t.pg.evaluate("() => { jogo.scene.start('Vila', { n: 9 }); }")
    t.cena('Vila')
    assert coveira_na_tela(t) is None
    t.fechar()


def conversas_celular(p, pasta, quem):
    """No celular deitado: a vila com os sinais e a conversa de um morador."""
    t = Tela(p, pasta, salvo_conversas(10, 1), **CELULAR)
    t.ir('Cidade')
    t.pg.wait_for_timeout(600)
    t.foto(f'v-celular-vila-{quem}')
    maior = 1 + max(range(len(REVELADO[quem])), key=lambda i: len(REVELADO[quem][i][1]))
    t.pg.evaluate("q => { const s = cena('Cidade'); s.agir(s.pontos.find((o) => o.quem === q)); }", quem)
    assert ouvir_tudo(t, f'v-celular-{quem}', (maior,)) == REVELADO[quem]
    t.cena('Loja')
    t.fechar()


def conversas_celular_coveira(p, pasta):
    """No celular deitado: a Coveira no lugar dela e a conversa, por toque."""
    t = Tela(p, pasta, salvo_conversas(10, 1), **CELULAR)
    t.ir('Vila')
    t.pg.wait_for_timeout(600)
    t.foto('v-celular-coveira-lugar')
    q = t.pg.evaluate("(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.x, r.y, r.width]; })()")
    t.pg.touchscreen.tap(q[0] + 290 * q[2] / 1280, q[1] + 365 * q[2] / 1280)
    assert ouvir_tudo(t, 'v-celular-coveira', (2,)) == REVELADO['coveira1']
    t.fechar()


RUINAS_MORA = ['boticaria', 'coveira', 'estalajadeiro', 'ferreira', 'pedreiro']


def salvo_08(**k):
    return salvo(**{'versao': 4, 'etapa': 9, 'brasas': 1, 'xp': 1500, 'moedas': 500, 'mapaLargo': True, 'mapa': [566, 520], 'ouvidas': list(REVELADO), 'fim2Contado': True, 'fim3Contado': True, 'fim4Contado': True, 'bandos': {'ruinas': [0, 1, 2]}, **k})  # a cidade já livre


RUINAS_FEITAS = {'pessoas': {k: {'p': {}, 'feita': True} for k in ('ferramentas', 'sono', 'vermelho', 'derruba', 'tonico')}}


# Pontos da arte (1280x720) que não são chão: fonte, prédios, água, lava e vãos.
FORA_DO_CHAO = {
    'mina': [(650, 437), (260, 420), (450, 200), (840, 270), (1010, 450), (900, 400), (1150, 440), (680, 210), (380, 600), (640, 665), (405, 462), (403, 514)],
    'montanha': [(665, 395), (390, 330), (600, 260), (830, 230), (950, 380), (600, 500), (750, 500), (575, 330), (300, 450), (430, 590), (1150, 300)],
    'arcana': [(640, 440), (240, 330), (420, 230), (770, 240), (260, 560), (990, 540), (690, 580), (560, 620), (380, 480), (880, 500), (860, 340), (425, 350), (660, 650)],
    'vulcao': [(450, 460), (430, 260), (750, 300), (930, 380), (300, 390), (680, 560), (120, 520), (1200, 520), (400, 640), (1030, 560), (538, 530)],
}
# Onde cada cidade é desenhada por cima para a foto, só no teste.
DESENHAR_CHAO = """() => { const s = cena('Cidade'), k = s.cfg.escala, g = s.add.graphics().setDepth(9000), pt = (p) => p.map(([x, y]) => ({ x: x * k, y: y * k }));
  g.fillStyle(0x00ff00, 0.28).fillPoints(pt(s.cfg.chao), true).lineStyle(3, 0x00ff00).strokePoints(pt(s.cfg.chao), true);
  for (const b of s.cfg.buracos) g.fillStyle(0xff0000, 0.45).fillPoints(pt(b), true);
  const c = s.cameras.main; c.stopFollow(); c.removeBounds(); c.setZoom(1 / k).centerOn(640 * k, 360 * k);
  for (const o of s.children.list) if (o.scrollFactorX === 0) o.setVisible(false); return 0; }"""


def cidade_chao(p, pasta, cidade):
    """Uma cidade nova: o grupo cabe na entrada, todo morador está no chão e se chega a ele a pé, a fonte e os prédios não são chão e a forja
    está apagada."""
    t = Tela(p, pasta, salvo_08(brasas=2, etapa=16))
    t.pg.evaluate("c => { jogo.scene.getScenes(true).forEach((s) => s.scene.stop()); setTimeout(() => jogo.scene.start('Cidade', { cidade: c }), 80); }", cidade)
    t.cena('Cidade')
    t.pg.wait_for_timeout(600)
    t.foto(f'chao-{cidade}-entrada')
    assert t.pg.evaluate("c => !!cena('Cidade').children.list.find((o) => o.texture?.key === `cidade-${c}-forja-apagada`)", cidade)
    r = t.pg.evaluate("""(fora) => { const s = cena('Cidade'), k = s.cfg.escala, de = s.cfg.inicio.map((v) => v * k), e = s.passeio;
      const longe = Object.entries(s.cfg.moradores).map(([quem, [mx, my]]) => {
        const x = mx * k, y = my * k, u = s.caminho(x, y).at(-1);
        return [quem, s.livre(x, y), u ? Math.round(Math.hypot(u.x - x, u.y - y)) : 9999]; }).filter(([, chao, d]) => !chao || d > 20);
      return { longe, soltos: [e.lider, ...e.seguindo].filter((u) => !s.livre(u.spr.x, u.spr.y)).length, inicio: s.livre(...de), quantos: e.seguindo.length, amontoados: e.rastro[0].x === de[0] && e.rastro[0].y === de[1],
        dentro: fora.filter(([x, y]) => s.livre(x * k, y * k)) }; }""", FORA_DO_CHAO[cidade])
    assert r == {'longe': [], 'soltos': 0, 'inicio': True, 'quantos': 3, 'amontoados': False, 'dentro': []}, r
    t.pg.evaluate(DESENHAR_CHAO)
    t.pg.wait_for_timeout(200)
    t.foto(f'chao-{cidade}')
    t.fechar()


def ruinas_cidade(p, pasta, quem=('estalajadeiro', 'ferreira'), brasas=1):
    """A cidade das Ruínas: entra-se pelo desenho no mapa; noite e forja fria até a segunda brasa; cada morador atende e devolve à mesma cidade."""
    t = Tela(p, pasta, salvo_08(brasas=brasas, etapa=9 if brasas == 1 else 16, missoes=RUINAS_FEITAS))  # sem missão a pedir, a loja abre direto
    t.ir('Mapa')
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.soltos = []; })()")
    t.clicar(*t.pg.evaluate("(() => { const c = cena('Mapa').cameras.main.worldView; return [566 - c.x, 440 - c.y]; })()"), 30)
    t.cena('Cidade', 6000)
    t.pg.wait_for_timeout(500)
    t.foto(f'd{brasas}-ruinas')
    v = t.pg.evaluate("""(() => { const s = cena('Cidade'), tem = (k) => s.children.list.filter((o) => o.texture?.key.startsWith(k)).length;
      return { qual: s.qual, quem: s.pontos.map((p) => p.quem).sort(), acesa: tem('cidade-ruinas-forja-acesa'), mortos: tem('skeleton-warrior') + tem('temple-guard'),
        longe: s.pontos.filter((p) => { const u = s.caminho(p.x, p.y).at(-1); return !s.livre(p.x, p.y) || !u || Math.hypot(u.x - p.x, u.y - p.y) > 20; }).map((p) => p.quem),
        mortosNoChao: s.cfg.bandos.every(({ em: [x, y] }) => s.livre(x * s.cfg.escala, y * s.cfg.escala)) }; })()""")
    assert v == {'qual': 'ruinas', 'quem': RUINAS_MORA + ['priestess'] * (brasas == 2), 'acesa': int(brasas == 2), 'mortos': 0, 'longe': [], 'mortosNoChao': True}, v
    falas = t.pg.evaluate("import('/js/falas.js').then((m) => m.MORADORES)")
    for q in quem:
        fala, titulo = falas[q]['antes' if brasas == 1 else 'segunda'], {'estalajadeiro': 'Estalagem', 'boticaria': 'Tenda', 'pedreiro': 'Mercado', 'ferreira': 'Ferreira', 'coveira': 'Capela'}[q]
        falar_com(t, q)
        if q == 'ferreira' and brasas == 1:  # forja fria: só conversa
            assert ouvir_tudo(t) == [(falas[q]['nome'], fala)]
            assert t.pg.evaluate("ativa('Cidade')")
            continue
        textos = textos_da_loja(t, q)
        assert fala in textos and titulo in textos, textos
        t.pg.evaluate("acelerar(1)")
        t.clicar(1170, 42)
        t.cena('Cidade')
        assert t.pg.evaluate("q => { const s = cena('Cidade'), p = s.pontos.find((o) => o.quem === q); return [s.qual, s.passeio.dist(p) < 95]; }", q) == ['ruinas', True], q
    t.fechar()


def ruinas_cidade_fechada(p, pasta):
    """Antes da etapa 8 o desenho das Ruínas não abre; perder uma luta leva à vila, mesmo vindo das Ruínas."""
    t = Tela(p, pasta, salvo_08(etapa=7, mapa=[566, 555]))
    t.ir('Mapa')
    assert t.pg.evaluate("cena('Mapa').paradas.filter((x) => x.cidade).length") == 0
    t.fechar()
    t = Tela(p, pasta, salvo_08())
    t.pg.evaluate("jogo.scene.start('Cidade', { cidade: 'ruinas' }); 0")
    t.cena('Cidade')
    t.clicar(90, 50)
    t.cena('Grupo')
    t.pg.wait_for_timeout(300)
    t.clicar(1170, 60)
    t.cena('Cidade')
    assert t.pg.evaluate("cena('Cidade').qual") == 'ruinas'
    t.pg.wait_for_timeout(300)
    t.ir('Turnos')
    t.pg.evaluate(CAIR)
    t.pg.wait_for_timeout(700)
    t.clicar(820, 430, 700)
    t.cena('Cidade')
    assert t.pg.evaluate("cena('Cidade').qual") == 'vila'
    t.fechar()


def ruinas_vela(p, pasta):
    """A vela: paga uma vez, e contra slimes não se gasta."""
    t = Tela(p, pasta, salvo_08())
    t.pg.evaluate("jogo.scene.start('Loja', { quem: 'coveira' }); 0")
    t.cena('Loja')
    t.pg.wait_for_timeout(300)
    for _ in range(2):  # o segundo toque não cobra de novo
        t.clicar(835, 610, 250)
    assert t.dados()['vela'] is True and t.dados()['moedas'] == 470, t.dados()
    t.pg.evaluate("import('/js/dados.js').then((m) => { jogo.scene.start('Turnos', { solta: m.lutaSolta(['green-slime']) }); })")
    t.cena('Turnos')
    assert t.dados()['vela'] is True and not t.pg.evaluate("cena('Turnos').vela")
    t.fechar()


def ruinas_vela_luta(p, pasta):
    """Com a vela, esqueleto que cai não se levanta; ela se gasta na luta, e fechar o jogo no meio a devolve."""
    t = Tela(p, pasta, salvo_08(vela=True))
    t.ir('Turnos')
    v = t.pg.evaluate("(() => { const s = cena('Turnos'); return [s.vela, s.inimigos.some((e) => e.levanta), s.children.list.some((o) => o.texture?.key === 'vela')]; })()")
    assert v == [True, False, True] and t.dados()['vela'] is False, v
    t.foto('d-vela-luta')
    # cai um esqueleto com golpe de corte no peito, que sem a vela o deixaria se levantar
    t.pg.evaluate("(async () => { const s = cena('Turnos'), e = s.inimigos[0]; await s.golpearMonstro(e, 9999, 'corte', 'nucleo'); s.esconder(); await s.encerrar(); })()")
    assert t.pg.evaluate("[cena('Turnos').inimigos[0].vivo, cena('Turnos').inimigos[0].caido]") == [False, False]
    assert prog(t, "m.retomarLuta(); return m.jogo.vela;") is True
    t.fechar()


def ruinas_sem_vela(p, pasta):
    """Sem a vela, todo esqueleto ainda se levanta."""
    t = Tela(p, pasta, salvo_08())
    t.ir('Turnos')
    assert t.pg.evaluate("cena('Turnos').inimigos.every((e) => e.levanta)")
    t.fechar()


def mina_acompanha(p, pasta):
    """Os soltos da Mina acompanham a média do grupo, do 12 ao 18; a luta guardada volta com o nível em que começou, e as outras regiões não mudam."""
    t = Tela(p, pasta, salvo_infesta(19))
    r = t.pg.evaluate("""Promise.all([import('/js/progresso.js'), import('/js/dados.js'), import('/js/elites.js')]).then(([m, d, e]) => {
      const nv = (n) => { for (const c of d.CLASSES) m.jogo.xp[c] = d.XP_NIVEL[n - 1]; }, g = ['orc-warrior', 'orc-berserker'], niveis = (l) => l.inimigos.map((x, i) => d.nivelNaLuta(l, i));
      const mina = [8, 11, 12, 14, 18, 20].map((n) => { nv(n); return niveis(m.lutaDaqui(g, 'mina')); });
      nv(16);
      const fora = ['vila', 'floresta', 'ruinas', 'montanha'].map((r) => m.lutaDaqui(['skeleton-warrior'], r)).map((l) => [l.piso ?? 0, d.nivelNaLuta(l, 0)]);
      const luta = m.lutaDaqui(g, 'mina'), elite = e.lutaComElite(m.lutaDaqui(['orc-warrior'], 'mina'), () => 0), f = 1 + 0.18 * 15;
      return { mina, fora, xp: [luta.xp, elite.xp], quer: [Math.round(46 * f / 2.8) + Math.round(52 * f / 2.98), 2 * Math.round(46 * f / 2.8)] }; })""")
    assert r['mina'] == [[11, 12], [11, 12], [12, 12], [14, 14], [18, 18], [18, 18]] and r['fora'] == [[0, 6], [0, 6], [0, 6], [0, 17]] and r['xp'] == r['quer'], r
    guardar = "m.jogo.xp = Object.fromEntries(Object.keys(m.jogo.xp).map((c) => [c, %d])); m.fotografarLuta({ n: 1, grupo: ['orc-warrior'], piso: %s }); return m.lerSalvo().luta.solta.piso ?? 0;"
    assert [prog(t, guardar % (NIVEL_14, v)) for v in ('14', '18', '11', '19', '99', "'14'", '14.5')] == [14, 18, 0, 0, 0, 0, 0]
    t.fechar()


def ruinas_lojas(p, pasta):
    """As armas da Ferreira só se compram; a banca do Pedreiro é só do conjunto 10 e não se mistura com a da vila."""
    t = Tela(p, pasta, salvo_08(brasas=2, etapa=16))
    t.pg.evaluate("jogo.scene.start('Loja', { quem: 'ferreira' }); 0")
    t.cena('Loja')
    t.pg.wait_for_timeout(300)
    t.clicar(940, 236, 250)  # Comum, a do Guerreiro
    j = t.dados()
    assert j['moedas'] == 350 and j['bolsa'][0] == {'id': 'espada-ruinas', 'r': 'comum'}, j['bolsa'][:2]
    t.clicar(630, 140, 250)  # Melhorar
    t.clicar(835, 612, 250)
    assert t.dados()['moedas'] == 300 and t.dados()['veste']['warrior']['arma']['m'] == 1
    r = t.pg.evaluate("""Promise.all([import('/js/itens.js'), import('/js/progresso.js')]).then(([i, m]) => {
      const vistos = new Set(); for (let k = 0; k < 6000; k++) vistos.add(i.sortearItem().id); for (let k = 0; k < 600; k++) i.sortearBanca().forEach((x) => vistos.add(x.id));
      const ruinas = m.abrirBanca('ruinas'), vila = m.abrirBanca('vila'), n = ruinas.length;
      const so10 = Array.from({ length: 200 }, () => i.sortearBanca('ruinas')).flat().every((x) => i.ITENS[x.id].n === 10);
      return [i.ARMAS_DE_LOJA.length, i.ARMAS_DE_LOJA.some((id) => vistos.has(id)), so10, n, m.comprarPeca(vila[0], 'ruinas'), m.comprarPeca(ruinas[0], 'ruinas'), m.jogo.bancaRuinas.itens.length, m.jogo.banca.itens.length, m.comprarArma('espadao')]; })""")
    assert r == [30, False, True, 6, False, True, 5, 6, False], r  # seis armas de cada um dos níveis 10, 15, 20, 25 e 30
    t.fechar()


VENCER = """([inimigos, solta, n, feitos, dePe]) => import('/js/progresso.js').then((m) => { m.fotografarLuta(solta ? { n, grupo: inimigos } : null);
  for (const [k, v] of Object.entries(feitos)) for (let i = 0; i < v; i++) m.marcar(k);
  m.vencer({ xp: 0, solta, inimigos }, { herois: m.jogo.grupo.map((cls, i) => ({ cls, vivo: dePe || i > 0, vida: 10, max: 60, mp: 5 })) }); return JSON.parse(JSON.stringify(m.jogo.missoes)); })"""


def missoes_moradores(p, pasta):
    """Pedir, contar só o que vale e entregar: horta, aço, carga e ronda."""
    t = Tela(p, pasta, salvo_08(brasas=2, etapa=16, missoes={}))
    vencer = lambda inimigos, solta=True, n=0, de_pe=True, **f: t.pg.evaluate(VENCER, [inimigos, solta, n, f, de_pe])['pessoas']
    pede = lambda q: prog(t, f"const x = m.missaoCom('{q}'); if (x) return [x.id, x.tipo, m.tratar(x)]; return null;")
    vencer(['green-slime'])  # antes de aceitar não conta
    assert pede('mercadora') == ['carga', 'pede', None] and pede('mercadora') is None
    assert pede('guarda') == ['ronda', 'pede', None] and pede('aprendiz') == ['aco', 'pede', None] and pede('campones') == ['horta', 'pede', None]
    g, a = 'goblin-scout', 'green-slime'
    vencer([g], de_pe=False)
    vencer([g], solta=False)
    vencer([g, a])
    v = vencer([a], n=3, nucleo=3)
    assert v['carga']['p'] == {} and v['ronda']['p'] == {'bandos': [3]} and v['aco']['p'] == {'nucleo': 3} and v['horta']['p'] == {'lutas': 1}, v
    v = vencer([a], n=3, nucleo=20)  # o mesmo bando não conta de novo, e nada passa do alvo
    assert v['ronda']['p'] == {'bandos': [3]} and v['aco']['p'] == {'nucleo': 8} and v['horta']['p'] == {'lutas': 2}, v
    for n in (1, 2, 4, 5):
        v = vencer([a], n=n)
    assert v['ronda']['p'] == {'bandos': [3, 1, 2, 4]}, v
    for _ in range(3):
        vencer([g, g])
    xp, moedas = t.dados()['xp'], t.dados()['moedas']
    assert [pede(q) for q in ('mercadora', 'guarda', 'aprendiz', 'campones')] == [['carga', 'entrega', {'xp': 100, 'moedas': 80}], ['ronda', 'entrega', {'xp': 90, 'moedas': 60}],
                                                                              ['aco', 'entrega', {'xp': 70, 'moedas': 50}], ['horta', 'entrega', {'xp': 30, 'moedas': 25}]]
    j = t.dados()
    assert (j['xp'], j['moedas'] - moedas) == ({**xp, **{c: xp[c] + 290 for c in GRUPO}}, 215) and pede('mercadora') is None and prog(t, "return m.emCurso();") == [], j['missoes']
    t.fechar()


def missoes_conversa(p, pasta):
    """Na vila: sinal, conversa que revela antes da missão, o pintinho em três pessoas e o prêmio no saldo."""
    t = Tela(p, pasta, salvo_08(brasas=2, etapa=16, ouvidas=[k for k in REVELADO if k != 'menina'], missoes={'pessoas': {k: {'p': {}, 'feita': True} for k in ('horta', 'aco', 'carga', 'ronda')}}))
    t.pg.evaluate("jogo.scene.start('Cidade', { cidade: 'vila' }); 0")
    t.cena('Cidade')
    fala = lambda q: (t.pg.evaluate("q => { acelerar(4); const s = cena('Cidade'); s.agir(s.pontos.find((o) => o.quem === q)); }", q), [f for _, f in ouvir_tudo(t)])[1]
    assert t.pg.evaluate(SINAIS) == ['menina']
    assert fala('menina') == [f for _, f in REVELADO['menina']] and t.pg.evaluate(SINAIS) == ['menina']
    assert fala('menina')[1].startswith('O Brasa sumiu!') and t.pg.evaluate(SINAIS) == ['campones']
    t.foto('d-missao-em-curso')
    assert t.pg.evaluate("cena('Cidade').curso.map((o) => o.text)") == ['Cadê a Brasa? 0/2', 'Menina, Vila']
    assert fala('campones') == ['Pintinho? Passou aqui. Foi na direção do calor.'] and t.pg.evaluate(SINAIS) == ['aprendiz']
    assert fala('aprendiz')[0].startswith('Está dormindo no balde')
    t.cena('Loja')
    t.pg.evaluate("jogo.scene.stop('Loja'); jogo.scene.start('Cidade', { cidade: 'vila' }); 0")
    t.cena('Cidade')
    assert t.pg.evaluate(SINAIS) == ['menina']
    antes = t.dados()
    assert fala('menina') == ['Ele está preto!', 'Agora ele é Carvão. Até tomar banho.']
    t.pg.wait_for_function("() => !cena('Cidade').falando", timeout=5000)
    assert t.dados()['moedas'] - antes['moedas'] == 20 and t.dados()['xp'] == {**antes['xp'], **{c: antes['xp'][c] + 30 for c in GRUPO}} and t.pg.evaluate("cena('Cidade').saldo.list[1].text") == '520'
    assert t.pg.evaluate(SINAIS) == [] and t.pg.evaluate("cena('Cidade').curso.length") == 0
    t.fechar()


def missoes_comeco(p, pasta):
    """Antes de qualquer brasa, só o Camponês tem missão."""
    t = Tela(p, pasta, salvo(versao=4, missoes={}))
    t.ir('Cidade')
    assert t.pg.evaluate(SINAIS) == ['campones']
    t.fechar()


def missoes_lista(p, pasta):
    """A Lista de Missões da taverna, pelos botões: três à mostra, uma aceita, desistir zera, receber paga e troca só aquela."""
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=70, moedas=100))
    t.pg.evaluate("jogo.scene.start('Loja', { quem: 'taverneira' }); 0")
    t.cena('Loja')
    t.pg.wait_for_timeout(300)
    t.clicar(1030, 625, 250)
    j = t.dados()['missoes']
    assert j['quadro'] == ['baldes', 'chao', 'golpe'] and j['ativa'] is None, j  # as de goblin esperam a floresta
    t.clicar(1080, 218, 250)
    t.clicar(1080, 416, 250)  # com uma aceita, a segunda não entra
    assert t.dados()['missoes']['ativa'] == {'id': 'baldes', 'p': {}}
    t.foto('d-lista')
    v = t.pg.evaluate(VENCER, [['green-slime', 'blue-slime', 'green-slime'], True, 0, {}, True])
    assert v['ativa']['p'] == {'verdes': 2, 'azuis': 1}, v
    t.pg.evaluate("cena('Loja').desenhar()")
    t.clicar(1080, 218, 250)
    assert t.dados()['missoes']['ativa'] is None and t.dados()['missoes']['quadro'] == ['baldes', 'chao', 'golpe']
    t.clicar(1080, 218, 250)
    for _ in range(3):
        t.pg.evaluate(VENCER, [['green-slime', 'blue-slime', 'green-slime'], True, 0, {}, True])
    antes = t.dados()
    t.pg.evaluate("cena('Loja').desenhar()")
    t.clicar(1080, 218, 250)
    j = t.dados()
    assert j['missoes'] == {**antes['missoes'], 'quadro': ['frasco', 'chao', 'golpe'], 'ativa': None} and (j['xp'], j['moedas'] - antes['moedas']) == ({**antes['xp'], **{c: antes['xp'][c] + 25 for c in GRUPO}}, 20), j['missoes']
    t.clicar(1170, 42, 250)  # volta à taverna, não à cidade
    assert t.pg.evaluate("[ativa('Loja'), cena('Loja').lista]") == [True, False]
    r = t.pg.evaluate("""Promise.all([import('/js/missoes.js'), import('/js/progresso.js')]).then(([x, m]) => { const v = (id, o) => x.LISTA[id].conta({ inimigos: ['a', 'b', 'c'], dePe: true, feitos: {}, ...o });
      m.jogo.etapa = 5; m.jogo.missoes.quadro = []; const q = [...m.quadro()];
      return [v('chao', {}).lutas, v('chao', { dePe: false }).lutas, v('chao', { inimigos: ['a'] }).lutas, v('frasco', {}).lutas, v('frasco', { feitos: { pocoes: 1 } }).lutas, v('golpe', { feitos: { aparos: 4 } }).aparos, v('salto', { feitos: { saltos: 2 } }).saltos, q.length, m.aceitar('nada')]; })""")
    assert r == [1, 0, 0, 1, 0, 4, 2, 3, False], r
    t.fechar()


def missoes_ruinas(p, pasta):
    """As cinco dos moradores das Ruínas: cada uma conta só o que vale, e ninguém pede nada com a cidade tomada."""
    t = Tela(p, pasta, salvo_08(brasas=1, etapa=12, missoes={}, bandos={}))
    pede = lambda q: prog(t, f"const x = m.missaoCom('{q}'); if (x) return [x.id, x.tipo, m.tratar(x)]; return null;")
    vencer = lambda inimigos, solta=True, n=11, de_pe=True, **f: t.pg.evaluate(VENCER, [inimigos, solta, n, f, de_pe])['pessoas']
    todos_ = ('pedreiro', 'estalajadeiro', 'coveira', 'ferreira', 'boticaria')
    assert [pede(q) for q in todos_] == [None] * 5  # praça tomada
    prog(t, "m.jogo.bandos.ruinas = [0, 1, 2]; return 0;")
    assert [pede(q) for q in todos_] == [['ferramentas', 'pede', None], ['sono', 'pede', None], None, None, None]
    prog(t, "m.jogo.brasas = 2; return 0;")
    assert [pede(q) for q in ('coveira', 'ferreira', 'boticaria')] == [['vermelho', 'pede', None], ['derruba', 'pede', None], ['tonico', 'pede', None]]
    e, slime = 'skeleton-warrior', 'green-slime'
    vencer([slime], n=1, quebrados=0)
    v = vencer([e, e], n=11, de_pe=False, pocoes=1, quebrados=2)
    assert {k: x['p'] for k, x in v.items()} == {'ferramentas': {'bandos': [11]}, 'sono': {}, 'vermelho': {}, 'derruba': {'quebrados': 2}, 'tonico': {}}, v
    v = vencer(['temple-guard', 'esqueleto-rubro'], n=11, quebrados=9)
    assert {k: x['p'] for k, x in v.items()} == {'ferramentas': {'bandos': [11]}, 'sono': {'lutas': 1}, 'vermelho': {'elites': 1}, 'derruba': {'quebrados': 5}, 'tonico': {'lutas': 1}}, v
    vencer([e], n=12)
    vencer([e], n=13)
    assert pede('pedreiro')[:2] == ['ferramentas', 'entrega'] and pede('boticaria') is None  # falta o Pedreiro provar
    assert pede('pedreiro') == ['tonico', 'passo', None]
    antes = t.dados()
    assert [pede(q) for q in ('estalajadeiro', 'coveira', 'ferreira', 'boticaria')] == [['sono', 'entrega', {'xp': 130, 'moedas': 70}], ['vermelho', 'entrega', {'xp': 180, 'moedas': 100}],
                                                                                      ['derruba', 'entrega', {'xp': 150, 'moedas': 90}], ['tonico', 'entrega', {'xp': 120, 'moedas': 70}]]
    assert t.dados()['moedas'] - antes['moedas'] == 330 and [pede(q) for q in todos_] == [None] * 5
    # nenhum balão passa do que cabe, e a missão da Vila não aparece antes da das Ruínas para quem está lá
    longas = t.pg.evaluate("import('/js/missoes.js').then((x) => Object.values(x.MISSOES).flatMap((m) => [...m.pede, ...m.entrega, ...(m.passos ?? []).flatMap(([, f]) => f)]).map(([, f]) => f).filter((f) => f.length > 90))")
    assert longas == [], longas
    t.fechar()


def missoes_estalagem(p, pasta):
    """A lista da Estalagem: a dela, com uma aceita junto com a da taverna; a de cima não mexe na de baixo; volta igual do salvo."""
    t = Tela(p, pasta, salvo_08(brasas=1, etapa=12, moedas=100, bandos={}, missoes={'quadro': ['golpe', 'chao', 'baldes'], 'ativa': {'id': 'golpe', 'p': {'aparos': 1}}, 'pessoas': {}}))
    abrir = lambda: (t.pg.evaluate("for (const s of jogo.scene.getScenes(true)) s.scene.stop(); setTimeout(() => jogo.scene.start('Loja', { quem: 'estalajadeiro' }), 80); 0"), t.cena('Loja'), t.pg.wait_for_timeout(300))
    botoes = "cena('Loja').conteudo.list.some((o) => o.list?.some((x) => x.text === 'Lista de Missões'))"
    abrir()
    assert not t.pg.evaluate(botoes)  # cidade tomada: só o descanso
    prog(t, "m.jogo.bandos.ruinas = [0, 1, 2]; m.salvar(); return 0;")
    abrir()
    assert t.pg.evaluate(botoes)
    t.clicar(1030, 625, 250)
    m = t.dados()['missoes']
    assert m['ruinas'] == {'quadro': ['retardatarios', 'dupla', 'aparo-osso'], 'ativa': None}, m
    t.clicar(1080, 416, 250)
    t.foto('d-lista-estalagem')
    v = t.pg.evaluate(VENCER, [['skeleton-warrior', 'temple-guard'], True, 12, {'aparos': 2}, True])
    assert v['ruinas']['ativa'] == {'id': 'dupla', 'p': {'lutas': 1}} and v['ativa']['p'] == {'aparos': 3}, v
    t.pg.evaluate(VENCER, [['skeleton-warrior', 'temple-guard'], True, 12, {}, True])
    antes = t.dados()
    t.pg.evaluate("cena('Loja').desenhar()")
    t.clicar(1080, 416, 250)
    j = t.dados()
    q = j['missoes']['ruinas']
    assert j['moedas'] - antes['moedas'] == 25 and q['ativa'] is None and q['quadro'][1] in ('deitados', 'rubro', 'seco'), q
    assert j['missoes']['ativa'] == {'id': 'golpe', 'p': {'aparos': 3}} and j['missoes']['quadro'] == ['golpe', 'chao', 'baldes']
    r = t.pg.evaluate("""import('/js/missoes.js').then((x) => { const v = (id, o) => x.LISTA[id].conta({ solta: true, inimigos: ['skeleton-warrior'], elites: [], dePe: true, feitos: {}, ...o });
      return [v('rubro', { elites: ['guarda-sangrento'] }).elites, v('rubro', { elites: ['slime-geada'] }).elites, v('seco', {}).lutas, v('seco', { feitos: { pocoes: 1 } }).lutas, v('deitados', { feitos: { quebrados: 3 } }).quebrados, v('aparo-osso', { inimigos: ['green-slime'], feitos: { aparos: 3 } }).aparos, v('retardatarios', {}).guerreiros]; })""")
    assert r == [1, 0, 1, 0, 3, 0, 1], r
    t.fechar()
    # do salvo: missão de uma cidade na lista da outra não entra; com muitas em curso, a coluna fica em cinco linhas
    t = Tela(p, pasta, salvo_08(brasas=2, etapa=16, missoes={'quadro': ['baldes', 'rubro'], 'ruinas': {'quadro': ['rubro', 'baldes', 7], 'ativa': {'id': 'rubro', 'p': {'elites': 9}}},
                                                          'pessoas': {k: {'p': {}, 'feita': False} for k in ('aco', 'carga', 'ronda', 'ferramentas', 'sono', 'derruba')}}), **CELULAR)
    lida = prog(t, "return m.jogo.missoes;")
    assert lida['quadro'] == ['baldes'] and lida['ruinas'] == {'quadro': ['rubro'], 'ativa': {'id': 'rubro', 'p': {'elites': 1}}}, lida
    t.pg.evaluate("jogo.scene.start('Cidade', { cidade: 'ruinas' }); 0")
    t.cena('Cidade')
    t.pg.wait_for_timeout(500)
    linhas = t.pg.evaluate("cena('Cidade').curso.map((o) => o.text)")
    assert linhas == ['Osso vermelho 1/1', 'Estalajadeiro, Ruínas', 'Ferramentas de morto 0/3', 'Pedreiro, Ruínas', 'Térreo sem barulho 0/3', 'Estalajadeiro, Ruínas', 'Fica derrubado 0/5', 'Ferreira, Ruínas', '+3'], linhas
    t.foto('d-muitas-missoes')
    t.fechar()


def missoes_quebrados(p, pasta):
    """Na luta, o esqueleto que cai com golpe na cabeça ou de impacto conta; o que cai de outro jeito, ou o slime, não."""
    t = com_runas(p, pasta, etapa=16, brasas=2, missoes={'pessoas': {'derruba': {'p': {}, 'feita': False}}})
    solta(t, ['skeleton-warrior', 'skeleton-warrior', 'skeleton-warrior'])
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.esconder(); s.proximo = () => {}; s.inimigos.forEach((e) => { e.vida = 1; }); })()")
    r = t.pg.evaluate("""import('/js/progresso.js').then(async (m) => { const s = cena('Turnos'), [x, y, z] = s.inimigos;
      await s.golpearMonstro(x, 90, 'corte', 'nucleo'); await s.golpearMonstro(y, 90, 'corte', 'cabeca'); await s.golpearMonstro(z, 90, 'impacto');
      m.vencer({ xp: 0, solta: true, inimigos: ['skeleton-warrior'] }, { herois: s.herois }); return [x.quebrado, y.quebrado, z.quebrado, m.jogo.missoes.pessoas.derruba.p]; })""")
    assert r == [False, True, True, {'quebrados': 2}], r
    t.fechar()


def missoes_luta(p, pasta):
    """Na luta de verdade, o golpe no núcleo e o aparo só contam com a vitória."""
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=70, brasas=1, pocoes={'pocao-vida': 2}, missoes={'quadro': ['golpe', 'chao', 'baldes'], 'ativa': {'id': 'golpe', 'p': {'aparos': 1}}, 'pessoas': {'aco': {'p': {'nucleo': 2}}}}))
    lutar = "import('/js/dados.js').then((m) => { jogo.scene.start('Turnos', { solta: m.lutaSolta(['green-slime']), n: 0 }); })"
    bater = "(async () => { const s = cena('Turnos'), e = s.inimigos[0]; e.vida = e.max = 9999; await s.golpearMonstro(e, 5, 'corte', 'nucleo'); await s.golpearMonstro(e, 5, 'corte', 'cabeca'); s.mostrarAparo(s.herois[0]); })()"
    vencida = "(() => { const s = cena('Turnos'); s.inimigos.forEach((e) => { e.vivo = false; e.vida = 0; }); s.esconder(); s.encerrar(); })()"
    ver = lambda: (t.dados()['missoes']['ativa']['p'], t.dados()['missoes']['pessoas']['aco']['p'])
    t.pg.evaluate(lutar)
    t.cena('Turnos')
    t.pg.evaluate(bater)
    assert ver() == ({'aparos': 1}, {'nucleo': 2}), ver()  # no meio da luta ainda não vale
    t.pg.evaluate(vencida)
    t.cena('Resultado')
    assert ver() == ({'aparos': 2}, {'nucleo': 3}), ver()
    t.fechar()


def missoes_derrota(p, pasta):
    """Perdendo, não sobra nada, nem para a luta seguinte."""
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=70, brasas=1, pocoes={'pocao-vida': 2}, missoes={'quadro': ['golpe', 'chao', 'baldes'], 'ativa': {'id': 'golpe', 'p': {'aparos': 1}}, 'pessoas': {'aco': {'p': {'nucleo': 2}}}}))
    lutar = "import('/js/dados.js').then((m) => { jogo.scene.start('Turnos', { solta: m.lutaSolta(['green-slime']), n: 0 }); })"
    bater = "(async () => { const s = cena('Turnos'), e = s.inimigos[0]; e.vida = e.max = 9999; await s.golpearMonstro(e, 5, 'corte', 'nucleo'); await s.golpearMonstro(e, 5, 'corte', 'cabeca'); s.mostrarAparo(s.herois[0]); })()"
    vencida = "(() => { const s = cena('Turnos'); s.inimigos.forEach((e) => { e.vivo = false; e.vida = 0; }); s.esconder(); s.encerrar(); })()"
    ver = lambda: (t.dados()['missoes']['ativa']['p'], t.dados()['missoes']['pessoas']['aco']['p'])
    t.pg.evaluate(lutar)
    t.cena('Turnos')
    t.pg.evaluate(bater)
    t.pg.evaluate(CAIR)
    t.pg.wait_for_timeout(700)
    assert ver() == ({'aparos': 1}, {'nucleo': 2}), ver()
    t.pg.evaluate(lutar)  # e o que se fez na luta perdida não passa para a seguinte
    t.cena('Turnos')
    t.pg.evaluate(vencida)
    t.cena('Resultado')
    assert ver() == ({'aparos': 1}, {'nucleo': 2}), ver()
    t.fechar()


def missoes_salvo(p, pasta):
    """Jogo da 0.7.1 abre sem missões, vela nem banca nova; registro estranho é limpo em vez de quebrar."""
    t = Tela(p, pasta, salvo_08(missoes=None))
    j = prog(t, "return JSON.parse(JSON.stringify(m.jogo));")
    assert j['missoes'] == {'quadro': [], 'ativa': None, 'pessoas': {}} and j['vela'] is False and j['bancaRuinas'] == {'itens': [], 'resta': 0} and j['moedas'] == 500 and j['mapa'] == [566, 520], j
    t.fechar()
    t = Tela(p, pasta, salvo_08(vela='sim', bancaRuinas={'itens': [{'id': 'x', 'r': 'raro'}, {'id': 'mage-escudo-10', 'r': 'raro'}], 'resta': 3},
                                missoes={'quadro': ['baldes', 'baldes', 'constructor', 7, 'chao'], 'ativa': {'id': 'baldes', 'p': {'verdes': 99, 'azuis': -1, 'lixo': 4}},
                                         'pessoas': {'ronda': {'p': {'bandos': [1, 1, 'a', 500, 2]}}, 'aco': 'x', 'nada': {}, 'pintinho': {'p': {'passo': 1}, 'feita': 'sim'}}}))
    j = prog(t, "return JSON.parse(JSON.stringify(m.jogo));")
    assert j['vela'] is False and j['bancaRuinas'] == {'itens': [{'id': 'mage-escudo-10', 'r': 'raro'}], 'resta': 3}, j
    assert j['missoes'] == {'quadro': ['baldes', 'chao'], 'ativa': {'id': 'baldes', 'p': {'verdes': 4}}, 'pessoas': {'ronda': {'p': {'bandos': [1, 2]}, 'feita': False}, 'pintinho': {'p': {'passo': 1}, 'feita': False}}}, j['missoes']
    t.fechar()


def ruinas_cidade_celular(p, pasta):
    """No celular deitado: a cidade, a capela, a Ferreira e a Lista de Missões."""
    t = Tela(p, pasta, salvo_08(brasas=2, etapa=16, missoes={'pessoas': {'aco': {'p': {'nucleo': 3}}}}), **CELULAR)
    for cena, dados, nome in (('Cidade', {'cidade': 'ruinas'}, 'cidade'), ('Loja', {'quem': 'coveira'}, 'capela'), ('Loja', {'quem': 'ferreira'}, 'ferreira'), ('Loja', {'quem': 'taverneira'}, 'lista')):
        t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
        t.pg.wait_for_timeout(80)
        t.pg.evaluate("([c, d]) => { jogo.scene.start(c, d); }", [cena, dados])
        t.cena(cena)
        if nome == 'lista':
            t.pg.evaluate("cena('Loja').verLista(true)")
        t.pg.wait_for_timeout(500)
        t.foto(f'd-celular-{nome}')
    t.fechar()


# ---- cargas de ação e poção para um amigo (0.9.0) ----
TURNOS_0 = """(() => { const s = window.S = cena('Turnos'); window.h = Object.fromEntries(s.herois.map((u) => [u.cls, u])); window.passou = 0; s.proximo = () => { passou += 1; };
  s.inimigos.forEach((e) => { e.vida = e.max = 9000; }); window.vez = (c) => { passou = 0; s.ativo = h[c]; h[c].cargas = h[c].cargasMax; s.menu(); }; })()"""
CASA = lambda c, r: (240 + 64 * (c + .5), 176 + 64 * (r + .5))


def cargas(p, pasta):
    """Em turnos: duas ações por vez, Defender encerra, e no nível 10 são três."""
    t = Tela(p, pasta, salvo(versao=4, etapa=2, xp=130))
    n = t.pg.evaluate("import('/js/dados.js').then((m) => [1, 9, 10, 19, 20, 30, 60].map(m.cargasDe))")
    assert n == [2, 2, 3, 3, 4, 5, 5], n
    t.ir('Turnos')
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(800)
    estado = '[h.dwarf.cargas, passou, S.bs[0].visible]'
    t.pg.evaluate("vez('dwarf')")
    t.pg.wait_for_timeout(600)
    t.foto('90-cargas-cheias')
    for sobra in (1, 0):
        t.comando('bs[0]')
        t.monstro(0)
        t.comando(f'bPartes[{sobra}]', 60)  # a parte acertada fica fechada
        t.pg.wait_for_function("(n) => h.dwarf.cargas === n && (n ? S.bs[0].visible : passou === 1)", arg=sobra, timeout=8000)
        if sobra:
            t.pg.wait_for_timeout(500)
            t.foto('91-cargas-uma')
    assert t.pg.evaluate(estado) == [0, 1, False], t.pg.evaluate(estado)
    t.pg.evaluate("vez('dwarf'); S.defender(); 0")  # defender com as duas cargas encerra a vez
    t.pg.wait_for_function('() => passou === 1', timeout=4000)
    assert t.pg.evaluate('[h.dwarf.cargas, h.dwarf.defendendo]') == [0, True]
    t.pg.evaluate(POR_XP, 3400)
    t.ir('Turnos')
    assert t.pg.evaluate("cena('Turnos').todos.map((u) => [u.heroi, u.cargasMax, u.cargas])") == [[True, 3, 3]] * 4 + [[False, 2, 2]] * 3
    t.pg.evaluate("(() => { const s = cena('Turnos'); delete s.proximo; s.time.removeAllEvents(); s.proximo(); })()")  # a vez de verdade recarrega quem acabou de jogar
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.ativo.cargas = 0; const u = s.ativo; s.proximo(); window.recarregou = u.cargas; })()")
    assert t.pg.evaluate('recarregou') in (2, 3)
    t.fechar()


def cargas_monstro(p, pasta):
    """Em turnos, o monstro dá os dois golpes anunciados, na ordem; o pesado erguido sai primeiro, e interromper cancela tudo."""
    t = Tela(p, pasta, salvo(versao=4, etapa=2, xp=130))
    r = t.pg.evaluate("""(async () => { const m = await import('/js/monstros.js'), { INIMIGOS } = await import('/js/dados.js'), out = {};
      const herois = ['a', 'b'].map((cls) => ({ cls, vida: 50, max: 50, atk: 9 }));
      for (const tex of Object.keys(INIMIGOS).filter((k) => INIMIGOS[k].golpes)) { out[tex] = new Set(); for (let i = 0; i < 200; i++) { const e = { tex, golpes: INIMIGOS[tex].golpes, cargasMax: 3, golpe: { id: INIMIGOS[tex].golpes[0] } }, l = m.completar(e, { herois, moedas: 5 });
        if (l.length !== 2 || l.some((g) => m.PESADOS.includes(g.id) || (!['escudo', 'sombra'].includes(g.id) && !g.alvo))) throw Error(tex + JSON.stringify(l)); l.forEach((g) => out[tex].add(g.id)); } out[tex] = [...out[tex]].sort(); } return out; })()""")
    assert r['goblin-scout'] == ['facada', 'roubo'] and r['hopper-goblin'] == ['duplo'] and r['temple-guard'] == ['varrida'] and r['blue-slime'] == ['chicote'] and r['skeleton-warrior'] == ['escudo', 'espadada'], r
    # sem saber dos outros monstros nem da própria vida, nem Grito nem Musgo
    assert [r[t] for t in MINA] == [['machadada'], ['machados'], ['tremor'], ['cipo']], r
    assert [r[t] for g in NOVOS.values() for t in dict.fromkeys(g)] == [['espectral'], ['geada'], ['quebra'], ['rasgo', 'sombra'], ['labareda'], ['chama-azul']], r
    t.ir('Turnos')
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(800)
    t.pg.evaluate("""(() => { for (const u of S.herois) u.vida = u.max = 900; window.feitos = []; const ex = S.executar; S.executar = async function (u, g) { feitos.push([g.id, !!g.erguido, g.alvo?.cls]); return ex.call(S, u, g); };
      window.armar = (e, golpe, depois = []) => { feitos = []; Object.assign(e, { golpe, depois, firme: false }); e.fechadas.clear(); e.cargas = 2; }; })()""")
    t.pg.evaluate("armar(S.inimigos[1], { id: 'chicote', alvo: h.mage }, [{ id: 'acido', alvo: h.dwarf }]); S.inimigos[0].golpe = { id: 'martelo', alvo: h.mage }; S.inimigos[0].depois = []; vez('rogue')")
    t.pg.wait_for_timeout(600)
    t.foto('92-monstro-dois-golpes')
    t.pg.evaluate("S.esconder(); acelerar(3); S.ativo = S.inimigos[1]; S.vezDoInimigo(S.ativo); 0")
    t.pg.wait_for_function('() => passou === 1', timeout=8000)
    assert t.pg.evaluate('feitos') == [['chicote', False, 'mage'], ['acido', False, 'dwarf']], t.pg.evaluate('feitos')
    assert t.pg.evaluate("[!!S.inimigos[1].golpe, S.inimigos[1].depois.length + (['martelo', 'engolir', 'fusao'].includes(S.inimigos[1].golpe.id) ? 1 : 0)]") == [True, 1]
    # armado sozinho, o martelo toma a vez para erguer; na seguinte bate e dá mais um golpe
    t.pg.evaluate("armar(S.inimigos[0], { id: 'martelo', alvo: h.mage }); passou = 0; S.ativo = S.inimigos[0]; S.vezDoInimigo(S.ativo); 0")
    t.pg.wait_for_function('() => passou === 1', timeout=8000)
    assert t.pg.evaluate('[feitos.length, S.inimigos[0].golpe.id, S.inimigos[0].golpe.erguido, S.inimigos[0].depois.length]') == [1, 'martelo', True, 1]
    # o Provocar muda o alvo dos dois; o golpe no núcleo cancela os dois
    t.pg.evaluate("S.ativo = h.warrior; h.warrior.mp = 50; h.warrior.apoios.length && S.apoiar(h.warrior.apoios[1]); 0")
    t.pg.wait_for_function("() => S.inimigos[0].provocado", timeout=4000)
    assert t.pg.evaluate("[S.inimigos[0].golpe, ...S.inimigos[0].depois].every((g) => !g.alvo || g.alvo === h.warrior)")
    assert t.pg.evaluate("(async () => { const e = S.inimigos[0]; await S.sentir(e, 'nucleo'); return [e.golpe, e.depois.length]; })()") == [None, 0]
    t.fechar()


def cargas_chefe(p, pasta):
    """No tático: agir duas vezes, andar entre uma e outra, e perder a carga que sobrou no fim do turno."""
    t = Tela(p, pasta, salvo(versao=4, etapa=3, xp=130))
    t.ir('Tatico')
    t.pg.evaluate("""(() => { const s = window.S = cena('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u])); for (const u of s.todos) u.vida = u.max = 9999;
      window.por = (u, c, r) => { u.c = c; u.r = r; const p = s.pe(u, c, r); u.spr.setPosition(p.x, p.y); }; por(h.rogue, 5, 3); })()""")
    t.pg.wait_for_timeout(500)
    livre = lambda: t.pg.wait_for_function('() => !S.ocupado', timeout=9000)
    estado = '[S.sel === h.rogue, h.rogue.cargas, h.rogue.agiu, S.moveu, S.alcance.size > 1, S.bDesfazer.visible]'
    t.clicar(*CASA(5, 3), 200)
    t.foto('93-chefe-cargas')
    t.clicar(*CASA(8, 3), 200)
    livre()
    t.pg.wait_for_timeout(100)
    assert t.pg.evaluate(estado) == [True, 1, False, False, True, False], t.pg.evaluate(estado)
    t.clicar(*CASA(6, 3), 500)  # ainda pode andar
    livre()
    t.pg.wait_for_timeout(100)
    assert t.pg.evaluate(estado) == [True, 1, False, True, False, True], t.pg.evaluate(estado)
    t.foto('94-chefe-uma-carga')
    t.clicar(*CASA(8, 3), 200)
    livre()
    assert t.pg.evaluate('[S.sel, h.rogue.cargas, h.rogue.agiu, S.rodada]') == [None, 0, True, 0]
    # o ajudante bate duas vezes; o chefe, uma na vez em que marca e duas na outra
    t.pg.evaluate("""(async () => { window.golpes = []; S.bater = async (e, a) => { golpes.push(e === S.chefe ? 'chefe' : 'ajudante'); }; S.marcar = async () => { golpes.push('marca'); }; await S.entrar('green-slime', 6, 6, 3); por(h.dwarf, 7, 6); por(h.warrior, 7, 2); acelerar(6); await S.vezDosInimigos(); window.fim = 1; })(); 0""")
    t.pg.wait_for_function('() => window.fim', timeout=9000)
    assert t.pg.evaluate('golpes') == ['chefe', 'ajudante', 'ajudante', 'marca'], t.pg.evaluate('golpes')
    assert t.pg.evaluate('S.todos.every((u) => u.cargas === u.cargasMax && !u.agiu)')
    t.pg.evaluate('golpes = []; fim = 0; S.vezDosInimigos().then(() => { fim = 1; }); 0')
    t.pg.wait_for_function('() => window.fim', timeout=9000)
    assert t.pg.evaluate('golpes') == ['chefe', 'chefe', 'ajudante', 'ajudante'], t.pg.evaluate('golpes')
    t.fechar()


def curar(p, pasta):
    """Em turnos, a poção vale para quem se toca: só quem precisa, menos os caídos e os engolidos."""
    t = Tela(p, pasta, salvo(versao=4, etapa=2, xp=130, pocoes={'pocao-vida': 3, 'pocao-forca': 2, 'pocao-mana': 1}))
    t.ir('Turnos')
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(800)
    estoque = lambda: t.dados()['pocoes']
    heroi = """(c) => { const v = S.cameras.main.worldView, z = S.cameras.main.zoom, u = h[c]; return [(u.casa.x - v.x) * z, (u.casa.y - u.alt * 0.5 - v.y) * z]; }"""
    frasco = "(id) => { const c = S.frascos.casas[Object.keys(P.jogo.pocoes).filter((k) => P.jogo.pocoes[k] > 0).indexOf(id)]; return [c.x, c.y, c.alpha]; }"
    t.pg.evaluate("import('/js/progresso.js').then((m) => { window.P = m; })")
    t.pg.evaluate("vez('rogue')")
    t.comando('bs[4]')
    assert t.pg.evaluate(frasco, 'pocao-vida')[2] < 1, 'com todos cheios, a poção de vida fica apagada'
    t.clicar(*t.pg.evaluate(frasco, 'pocao-vida')[:2])
    assert t.pg.evaluate('!!S.frascos') and estoque()['pocao-vida'] == 3
    t.pg.evaluate("h.mage.vida = 5; h.dwarf.vida = 5; h.warrior.vida = 0; h.warrior.vivo = false; vez('rogue')")
    t.comando('bs[4]')
    t.clicar(*t.pg.evaluate(frasco, 'pocao-vida')[:2], 700)
    assert t.pg.evaluate('S.amigos.map((u) => u.cls)') == ['mage', 'dwarf']
    t.foto('95-curar-escolher')
    t.clicar(*t.pg.evaluate(heroi, 'rogue'))  # quem está cheio não recebe
    assert estoque()['pocao-vida'] == 3 and t.pg.evaluate('S.amigos.length') == 2
    t.comando('bVoltar')  # voltar não gasta
    assert t.pg.evaluate('[S.amigos, h.rogue.cargas]') == [None, 2]
    t.comando('bs[4]')
    t.clicar(*t.pg.evaluate(frasco, 'pocao-vida')[:2], 700)
    t.clicar(*t.pg.evaluate(heroi, 'mage'), 60)
    t.pg.wait_for_timeout(250)
    t.foto('96-curar-mago')
    t.pg.wait_for_function('() => h.rogue.cargas === 1 && S.bs[0].visible', timeout=5000)
    assert t.pg.evaluate('[h.mage.vida, h.dwarf.vida, passou]') == [5 + round(t.pg.evaluate('h.mage.max') * 0.4), 5, 0]
    assert estoque()['pocao-vida'] == 2
    # um só para receber: vai direto; o engolido não conta
    t.pg.evaluate("h.mage.preso = S.inimigos[1]; 0")
    t.comando('bs[4]')
    t.clicar(*t.pg.evaluate(frasco, 'pocao-vida')[:2], 60)
    t.pg.wait_for_function('() => passou === 1', timeout=5000)
    assert t.pg.evaluate('h.dwarf.vida') > 5 and estoque()['pocao-vida'] == 1
    # a força dada a um amigo dura duas vezes dele
    r = t.pg.evaluate("(async () => { h.mage.preso = null; S.ativo = h.rogue; h.rogue.cargas = 2; await S.tomar('pocao-forca', h.mage); const { passarPocoes } = await import('/js/habilidades.js'), tem = () => !!h.mage.pocao['pocao-forca'], v = [tem(), !!h.rogue.pocao['pocao-forca']]; passarPocoes(h.mage); v.push(tem()); passarPocoes(h.mage); v.push(tem()); return v; })()")
    assert r == [True, False, True, False], r
    t.fechar()


def curar_chefe(p, pasta):
    """No tático, a poção chega ao amigo da casa ao lado."""
    t = Tela(p, pasta, salvo(versao=4, etapa=3, xp=130, pocoes={'pocao-vida': 3}))
    t.ir('Tatico')
    t.pg.evaluate("""(() => { const s = window.S = cena('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u]));
      window.por = (u, c, r) => { u.c = c; u.r = r; const p = s.pe(u, c, r); u.spr.setPosition(p.x, p.y); }; por(h.warrior, 2, 3); por(h.mage, 1, 3); por(h.dwarf, 2, 4); por(h.rogue, 5, 6); for (const u of Object.values(h)) u.vida = 9; })()""")
    t.pg.wait_for_timeout(400)
    estoque = lambda: t.dados()['pocoes']['pocao-vida']
    t.clicar(*CASA(2, 3), 200)
    t.clicar(900, 680, 200)
    t.clicar(510, 672, 200)  # um frasco só, ao lado do Voltar
    r = t.pg.evaluate('S.mira?.amigos?.map((u) => u.cls).sort()')
    assert r == ['dwarf', 'mage', 'warrior'], r
    t.pg.wait_for_timeout(200)
    t.foto('97-curar-chefe')
    t.clicar(*CASA(5, 6), 150)  # longe: não vale
    assert estoque() == 3
    t.clicar(*CASA(1, 3), 100)
    t.pg.wait_for_function('() => !S.ocupado && h.warrior.cargas === 1', timeout=5000)
    assert t.pg.evaluate('[h.mage.vida > 9, h.warrior.vida, S.sel === h.warrior, S.mira]') == [True, 9, True, None] and estoque() == 2
    # sozinho, bebe direto
    t.pg.evaluate('S.soltar()')
    t.clicar(*CASA(5, 6), 200)
    t.clicar(900, 680, 200)
    t.clicar(510, 672, 100)
    t.pg.wait_for_function('() => !S.ocupado && h.rogue.cargas === 1', timeout=5000)
    assert t.pg.evaluate('h.rogue.vida') > 9 and estoque() == 1
    t.fechar()


# ---- experiência de cada herói (salvo versão 5) e o menu de combate em dois níveis ----
def xp_salvo(p, pasta):
    """A experiência única de antes vai para os quatro; no salvo de agora, cada número é conferido sozinho."""
    t = Tela(p, pasta, salvo(versao=4, etapa=2, xp=700, vida={'warrior': 9999}))
    j = t.pg.evaluate(LER)
    assert (j['versao'], j['xp'], j['vida']) == (6, todos(700), {'warrior': 103}), j  # nível 5
    abrir = lambda xp, **k: (t.pg.evaluate("([k, v]) => { localStorage.clear(); localStorage.setItem(k, v); }", [SALVO, salvo(versao=5, etapa=2, xp=xp, **k)]),
                             t.pg.evaluate("import('/js/progresso.js').then((m) => m.lerSalvo())"))[1]
    # a vida se confere com o nível de cada um
    j = abrir({'warrior': 600, 'mage': 0}, vida={'warrior': 9999, 'mage': 9999})
    assert (j['xp'], j['vida']) == ({**todos(0), 'warrior': 600}, {'warrior': 103, 'mage': 38}), j
    for ruim, fica in (({'warrior': -1, 'mage': 1.5, 'rogue': '9', 'dwarf': 80, 'x': 5}, {**todos(0), 'dwarf': 80}), (500, todos(0)), (None, todos(0)), ('cem', todos(0)), ([1, 2], todos(0))):
        j = abrir(ruim)
        assert j['versao'] == 6 and j['xp'] == fica, (ruim, j['xp'])
    for v4 in (-5, 'x', None):
        t.pg.evaluate("([k, v]) => { localStorage.clear(); localStorage.setItem(k, v); }", [SALVO_V4, salvo(versao=4, xp=v4)])
        assert t.pg.evaluate("import('/js/progresso.js').then((m) => m.lerSalvo().xp)") == todos(0), v4
    t.fechar()


# `quem`: [classe, de pé, vida, MP] de cada herói no fim de uma luta solta que vale `xp`.
LUTOU = """([xp, quem]) => import('/js/progresso.js').then((m) => { m.fotografarLuta({ n: 0, grupo: ['green-slime'] });
  const g = m.vencer({ xp, solta: true, inimigos: ['green-slime'] }, { herois: quem.map(([cls, vivo, vida, mp]) => ({ cls, vivo, vida, mp, max: 60 })) });
  return { ganho: g.herois.map((h) => h.depois - h.antes), xp: m.jogo.xp, vida: m.jogo.vida, mp: m.jogo.mp, maior: m.nivelDoGrupo() }; })"""


def xp_luta(p, pasta):
    """Quem está de pé ganha inteiro, quem caiu não ganha, quem está atrás ganha em dobro e só quem sobe enche; missão entregue vale para todo o grupo."""
    xp = {'warrior': 120, 'mage': 120, 'rogue': 40, 'dwarf': 125}  # Guerreiro, Mago e Anão no nível 2; o Ladino no 1
    t = Tela(p, pasta, salvo(versao=5, etapa=1, xp=xp))
    fim = [['warrior', True, 30, 5], ['mage', False, 0, 7], ['rogue', True, 11, 3], ['dwarf', True, 22, 4]]
    r = t.pg.evaluate(LUTOU, [20, fim])
    assert r['ganho'] == [20, 0, 40, 20], r  # o Mago caiu; o Ladino, atrás do maior nível, ganha o dobro
    assert r['xp'] == {'warrior': 140, 'mage': 120, 'rogue': 80, 'dwarf': 145, 'priestess': 0, 'necromancer': 0, 'paladin': 0}, r
    # o Guerreiro e o Anão passaram de 130 e o Ladino de 60: enchem; o Mago caído levanta com um quarto e o MP que tinha
    assert r['vida'] == {'mage': 15} and r['mp'] == {'mage': 7} and r['maior'] == 3, r
    r = t.pg.evaluate(LUTOU, [10, [['warrior', True, 31, 6], ['mage', True, 12, 8], ['rogue', True, 13, 2], ['dwarf', True, 14, 1]]])
    assert r['ganho'] == [10, 20, 20, 10], r  # agora o Mago e o Ladino estão um nível atrás
    assert r['xp'] == {'warrior': 150, 'mage': 140, 'rogue': 100, 'dwarf': 155, 'priestess': 0, 'necromancer': 0, 'paladin': 0}, r
    assert r['vida'] == {'warrior': 31, 'rogue': 13, 'dwarf': 14} and r['mp'] == {'warrior': 6, 'rogue': 2, 'dwarf': 1}, r  # só o Mago subiu (130)
    # os atributos e as habilidades são os do nível de cada um; a vida do chefe, a do maior nível
    t.pg.evaluate("import('/js/progresso.js').then((m) => { Object.assign(m.jogo.xp, { warrior: 60, mage: 600, rogue: 0, dwarf: 0 }); m.jogo.etapa = 3; })")
    t.ir('Tatico')
    d = t.pg.evaluate("(() => { const s = cena('Tatico'), h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u])); return [h.warrior.apoios.map((a) => a.id), h.mage.alc, h.rogue.alc, h.mage.mpMax, h.rogue.mpMax, s.chefe.max]; })()")
    assert d == [['muralha'], 5, 3, 46, 20, 700], d
    # entregar missão não é luta: inteira para cada um, sem dobro, e só enche quem subiu
    r = t.pg.evaluate("""import('/js/progresso.js').then((m) => { Object.assign(m.jogo, { vida: { warrior: 9, mage: 9 }, mp: { warrior: 1, mage: 1 }, etapa: 1 });
      Object.assign(m.jogo.xp, { warrior: 120, mage: 600, rogue: 0, dwarf: 10 }); m.jogo.missoes.pessoas.horta = { p: { lutas: 2 }, feita: false };
      m.tratar({ id: 'horta', tipo: 'entrega' }); return [m.jogo.xp, m.jogo.vida, m.jogo.mp]; })""")
    assert r == [{'warrior': 150, 'mage': 630, 'rogue': 30, 'dwarf': 40, 'priestess': 0, 'necromancer': 0, 'paladin': 0}, {'mage': 9}, {'mage': 1}], r
    t.fechar()


def xp_telas(p, pasta):
    """Resultado com uma linha por herói (o caído sem ganho, um subindo de nível) e o Grupo com o nível de cada um."""
    xp = {'warrior': 2590, 'mage': 120, 'rogue': 3400, 'dwarf': 40}
    t = Tela(p, pasta, salvo(versao=5, etapa=1, xp=xp, moedas=9))
    escudo = it('mage-escudo-5', 'raro')
    herois = [{'cls': c, 'vivo': c != 'mage', 'antes': xp[c], 'depois': xp[c] + n} for c, n in (('warrior', 40), ('mage', 0), ('rogue', 40), ('dwarf', 80))]
    t.pg.evaluate("(d) => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); setTimeout(() => jogo.scene.start('Resultado', d), 80); }",
                  {'lugar': 1, 'ganho': {'xp': 40, 'herois': herois, 'moedas': 11, 'item': escudo, 'pocao': 'pocao-vida', 'bau': {'tipo': 'bau-ferro', 'item': it('espada-aco', 'raro')},
                                         'fraquezas': [{'tex': 'green-slime', 'fraco': 'fogo'}], 'mestre': 1}})
    t.cena('Resultado')
    t.pg.wait_for_timeout(2300)
    t.foto('x1-resultado')
    ditos = "(() => { const t = (l) => l.flatMap((o) => [o, ...t(o.list ?? [])]); return t(cena('Resultado').children.list).map((o) => o.text).filter((s) => /^Nível|XP$/.test(s ?? '')); })()"
    assert t.pg.evaluate(ditos) == ['Nível 9', '+40 XP', 'Nível 2', 'Nível 10', '+40 XP', 'Nível 2', '+80 XP'], t.pg.evaluate(ditos)  # o Guerreiro e o Anão sobem
    t.ir('Grupo')
    t.pg.wait_for_timeout(500)
    t.foto('x2-grupo')
    ditos = t.pg.evaluate("cena('Grupo').children.list.map((o) => o.text).filter((s) => s?.startsWith('Nível'))")
    assert ditos == ['Nível 8    XP 2590/2600', 'Nível 2    XP 120/130', 'Nível 10    XP 3400/4350', 'Nível 1    XP 40/60'], ditos
    t.fechar()


def magias_turnos(p, pasta):
    """Em turnos: Magias abre a lista, a sem MP fica apagada, e Voltar anda um passo (alvo, lista, menu)."""
    t = Tela(p, pasta, salvo(versao=5, etapa=2, xp=todos(130)))
    t.ir('Turnos')
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(800)
    nomes = "[S.bs, S.bMagias].map((l) => l.filter((b) => b.visible).map((b) => b.list[2].text))"
    t.pg.evaluate("h.warrior.mp = 7; vez('warrior')")
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate(nomes) == [['Atacar', 'Defender', 'Magias', 'Poções'], []], t.pg.evaluate(nomes)
    t.foto('x3-turnos-menu')
    t.comando('bs[3]', 800)
    assert t.pg.evaluate(nomes) == [[], ['Golpe forte 6 MP', 'Muralha 8 MP', 'Provocar 4 MP']], t.pg.evaluate(nomes)
    assert t.pg.evaluate("[...S.bMagias.filter((b) => b.visible).map((b) => b.ligado), S.bVoltar.visible]") == [True, False, True, True]
    ys = t.pg.evaluate("[...S.bMagias.filter((b) => b.visible), S.bVoltar].map((b) => b.y)")
    assert ys == sorted(ys) and ys[0] > 100 and ys[-1] < 690, ys  # o Voltar no fim
    t.foto('x4-turnos-lista')
    t.comando('bMagias[1]')  # sem MP: não faz nada
    assert t.pg.evaluate("[h.warrior.mp, h.warrior.cargas, S.bMagias[1].visible]") == [7, 2, True]
    t.comando('bMagias[0]')  # Golpe forte: escolher o alvo
    t.monstro(0)
    assert t.pg.evaluate("[!!S.alvo, S.bPartes[0].visible]") == [True, True]
    t.comando('bVoltar', 700)
    assert t.pg.evaluate(nomes)[1][0] == 'Golpe forte 6 MP' and t.pg.evaluate("[S.alvo, S.aoEscolher, h.warrior.mp]") == [None, None, 7]
    t.comando('bVoltar', 700)
    assert t.pg.evaluate(nomes) == [['Atacar', 'Defender', 'Magias', 'Poções'], []]
    # do ataque comum, um Voltar já é o menu
    t.comando('bs[0]')
    t.comando('bVoltar', 700)
    assert t.pg.evaluate(nomes) == [['Atacar', 'Defender', 'Magias', 'Poções'], []]
    # com todas as magias sem MP, o botão Magias continua ligado; o Auto também joga com a lista aberta
    t.pg.evaluate("h.mage.mp = 0; vez('mage')")
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate("S.bs[3].ligado")
    t.comando('bs[3]', 800)
    assert t.pg.evaluate("[S.bMagias[0].ligado, S.bMagias[1].visible]") == [False, False]
    t.foto('x5-turnos-mago')
    t.pg.evaluate("vez('rogue')")
    t.pg.wait_for_timeout(600)
    t.comando('bs[3]', 800)
    assert t.pg.evaluate(nomes) == [[], ['Flecha dupla 6 MP']]
    t.pg.evaluate("S.esconder()")
    assert t.pg.evaluate(nomes) == [[], []] and not t.pg.evaluate("S.bVoltar.visible")
    t.fechar()


def magias_chefe(p, pasta):
    """No chefe: a lista em coluna à esquerda, a sem MP apagada, e Voltar passo a passo."""
    t = Tela(p, pasta, salvo(versao=5, etapa=3, xp=todos(130), mp={'warrior': 7, 'mage': 0}))
    t.ir('Tatico')
    t.pg.evaluate("""(() => { const s = window.S = cena('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u]));
      window.por = (u, c, r) => { u.c = c; u.r = r; const p = s.pe(u, c, r); u.spr.setPosition(p.x, p.y).setDepth(p.y); }; por(s.chefe, 5, 2); por(h.warrior, 4, 3); })()""")
    t.pg.wait_for_timeout(450)
    lista = "[S.bLista.filter((b) => b.visible).map((b) => [b.list[1].text, b.y, b.ligado]), S.bListaVoltar.visible, S.bMagias.visible, !!S.mira?.magias]"
    t.clicar(*CASA(4, 3), 200)
    t.foto('x6-chefe-menu')
    t.clicar(640, 680, 250)
    r = t.pg.evaluate(lista)
    assert r == [[['Golpe forte 6 MP', 428, True], ['Muralha 8 MP', 512, False], ['Provocar 4 MP', 596, True]], True, False, True], r
    t.foto('x7-chefe-lista')
    t.clicar(120, 512, 200)  # sem MP: nada
    t.clicar(*CASA(0, 1), 200)  # o tabuleiro não anda com a lista aberta
    assert t.pg.evaluate("[h.warrior.c, h.warrior.mp, !!S.mira?.magias, S.sel === h.warrior]") == [4, 7, True, True]
    t.clicar(120, 428, 200)  # Golpe forte: escolher o alvo
    assert t.pg.evaluate("[!!S.mira.magia, S.alvos.length, S.bVoltar.visible, S.bVoltar.x]") == [True, 1, True, 640]
    t.clicar(640, 680, 200)  # Voltar: para a lista
    assert t.pg.evaluate(lista)[1:] == [True, False, True]
    t.clicar(120, 596, 200)  # Provocar: confirmar
    t.clicar(770, 680, 200)  # Voltar: para a lista
    assert t.pg.evaluate(lista)[1:] == [True, False, True] and t.pg.evaluate("h.warrior.mp") == 7
    t.clicar(120, 680, 200)  # Voltar: para o herói escolhido
    assert t.pg.evaluate("[S.mira, S.sel === h.warrior, S.bMagias.visible, S.bListaVoltar.visible, S.alvos.length]") == [None, True, True, False, 1]
    t.clicar(640, 680, 200)
    t.clicar(120, 596, 200)
    t.clicar(510, 680, 100)  # Confirmar
    t.pg.wait_for_function('() => !S.ocupado && h.warrior.mp === 3', timeout=6000)
    assert t.pg.evaluate("[!!S.chefe.provocado, h.warrior.cargas]") == [True, 0]  # Provocar gasta as duas ações
    t.pg.evaluate("S.soltar()")
    t.clicar(*CASA(0, 3), 200)
    t.clicar(640, 680, 250)
    assert t.pg.evaluate(lista)[0] == [['Chama 10 MP', 596, False]]
    t.foto('x8-chefe-mago')
    t.fechar()


# ---- o grupo de 1 a 4 e os lugares extras (0.10.0) ----
QUEM = "(n) => { const s = cena(n); return (s.herois ?? s.todos.filter((u) => u.heroi)).map((u) => u.cls); }"
FILA = "(n) => { const e = cena(n).passeio; return [e.lider.cls, ...e.seguindo.map((u) => u.cls)]; }"
# Três heróis de mentira, cópias do Mago, só dentro do teste: entram na lista de classes com o jogo já aberto.
FALSOS = """async () => { const d = await import('/js/dados.js'), i = await import('/js/itens.js'), { jogo } = await import('/js/progresso.js');
  for (const c of ['falso5', 'falso6', 'falso7']) {
    d.CLASSES.push(c);
    d.HEROIS[c] = { ...d.HEROIS.mage, nome: 'Herói ' + c.at(-1) };
    i.ITENS[c + '-arma'] = { ...i.ITENS['cajado-galho'], de: c };
    const alias = (de, para) => window.jogo.textures.addImage(para, window.jogo.textures.get(de).getSourceImage());
    for (const k of window.jogo.textures.getTextureKeys()) if (k.startsWith('mage-') || k === 'retrato-mage') alias(k, k.replace('mage', c));
    for (const p of ['idle', 'walk', 'defend']) window.jogo.anims.create({ key: `${c}-${p}`, frames: window.jogo.anims.get('mage-' + p).frames.map((f) => ({ key: f.textureKey.replace('mage', c) })), frameRate: 6, repeat: -1 });
    jogo.xp[c] = 0; jogo.veste[c] = { arma: { id: c + '-arma', r: 'comum' } };
    jogo.liberados.push(c);
  } }"""


def loja_de(t, quem):
    t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
    t.pg.wait_for_timeout(80)
    t.pg.evaluate("q => { jogo.scene.start('Loja', { quem: q }); }", quem)
    t.cena('Loja')
    t.pg.wait_for_timeout(450)


def grupo_taverna(p, pasta):
    """Na taverna, o botão Grupo: tirar e pôr, nunca vazio; a cidade anda com quem ficou; o descanso cura todos."""
    t = Tela(p, pasta, salvo(versao=5, etapa=1, xp=todos(70), moedas=100, vida={'dwarf': 5}))
    loja_de(t, 'taverneira')
    t.foto('g1-taverna')
    t.clicar(805, 625, 300)
    assert t.pg.evaluate("[cena('Loja').escolhendo, cena('Loja').titulo.text]") == [True, 'Grupo']
    casa = [(545 + i * 193, 270) for i in range(4)]
    for i, esperado in ((0, GRUPO[1:]), (2, ['mage', 'dwarf']), (3, ['mage']), (1, ['mage'])):
        t.clicar(*casa[i], 250)
        assert t.dados()['grupo'] == esperado, (i, t.dados()['grupo'])
    t.foto('g2-escolher-um')
    assert t.dados()['liberados'] == GRUPO
    t.clicar(*casa[2], 250)
    assert t.dados()['grupo'] == ['mage', 'rogue']
    t.clicar(1170, 42, 300)  # Voltar: para a taverna
    assert t.pg.evaluate("cena('Loja').escolhendo") is False
    t.clicar(590, 625, 300)  # Descansar cura quem está fora
    assert (t.dados()['moedas'], t.dados()['vida']) == (80, {}), t.dados()
    t.clicar(1170, 42, 300)
    t.cena('Cidade')
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate(FILA, 'Cidade') == ['mage', 'rogue']
    t.foto('g3-cidade-dois')
    t.fechar()


def grupo_solta(p, pasta):
    """Luta solta com um herói só: só ele entra, e quem ficou fora não ganha XP nem muda de vida e MP."""
    t = Tela(p, pasta, salvo(versao=5, etapa=2, xp=todos(130), grupo=['mage'], liberados=GRUPO, vida={'dwarf': 7}, mp={'rogue': 3}))
    t.pg.evaluate("jogo.scene.getScene('Titulo').scene.start('Turnos', { solta: { inimigos: ['green-slime'], xp: 8, solta: true } }); 0")
    t.cena('Turnos')
    t.pg.wait_for_timeout(900)
    assert t.pg.evaluate(QUEM, 'Turnos') == ['mage']
    t.foto('g5-solta-um')
    t.pg.evaluate("(() => { const s = cena('Turnos'), e = s.inimigos[0]; e.vida = 0; e.vivo = false; s.esconder(); s.encerrar(); })()")
    t.cena('Resultado')
    d = t.dados()
    assert d['xp'] == {**todos(130), 'mage': 138}, d['xp']
    assert d['vida']['dwarf'] == 7 and d['mp']['rogue'] == 3 and d['grupo'] == ['mage'], d
    t.fechar()


def grupo_historia(p, pasta):
    """Sem o Guerreiro, ele entra só na luta da história, em turnos e no chefe; o grupo escolhido não muda. Derrota não mexe em quem ficou."""
    t = Tela(p, pasta, salvo(versao=5, etapa=1, xp=todos(130), grupo=['rogue', 'dwarf'], liberados=GRUPO, vida={'mage': 4}))
    t.ir('Turnos')
    t.pg.wait_for_timeout(900)
    assert t.pg.evaluate(QUEM, 'Turnos') == ['warrior', 'rogue', 'dwarf']
    t.foto('g6-historia')
    t.pg.evaluate(CAIR)
    t.pg.wait_for_timeout(1500)
    d = t.dados()
    assert d['grupo'] == ['rogue', 'dwarf'] and d['vida']['mage'] == 4 and set(d['vida']) == {'warrior', 'mage', 'rogue', 'dwarf'}, d
    t.pg.evaluate("async () => { (await import('/js/progresso.js')).jogo.etapa = 3; }")
    t.ir('Tatico')
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate(QUEM, 'Tatico') == ['warrior', 'rogue', 'dwarf']
    t.foto('g7-chefe')
    t.fechar()


def grupo_mapa(p, pasta):
    """Com um só no grupo, sem o Guerreiro: o mapa abre, a vila de dia abre e quem anda é ele."""
    t = Tela(p, pasta, salvo(versao=5, etapa=2, xp=todos(130), grupo=['dwarf'], liberados=GRUPO))
    t.clicar(640, 440)
    t.cena('Mapa')
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate(FILA, 'Mapa') == ['dwarf']
    t.foto('g8-mapa-um')
    t.pg.evaluate("(() => { const m = cena('Mapa'), l = m.lugares[0]; m.soltos = []; m.baus = []; Object.assign(m.passeio, { x: l.x, y: l.y }); m.trava = []; })()")
    t.cena('Cidade')
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate(FILA, 'Cidade') == ['dwarf']
    t.foto('g9-cidade-um')
    t.ir('Vila')
    t.pg.wait_for_timeout(400)
    assert t.pg.evaluate(FILA, 'Vila') == ['dwarf'] and t.pg.evaluate("cena('Vila').bMapa.visible && cena('Vila').pontos.length === 1")
    t.fechar()


def grupo_salvo(p, pasta):
    """Salvo da 0.9.0 abre com os quatro; valor inventado no grupo, nos liberados e nos lugares é corrigido."""
    t = Tela(p, pasta, salvo(versao=4, etapa=2, xp=130))
    ler = "(d) => import('/js/progresso.js').then((m) => { const j = m.lerArquivo(JSON.stringify(d)); return j && [j.liberados, j.grupo, j.vagas]; })"
    j = t.pg.evaluate("import('/js/progresso.js').then((m) => m.jogo)")
    assert (j['liberados'], j['grupo'], j['vagas']) == (GRUPO, GRUPO, 0), j
    base = json.loads(salvo(versao=5, xp=todos(0)))
    casos = [
        ({'grupo': ['warrior', 'mage']}, [['warrior', 'mage'], ['warrior', 'mage'], 0]),
        ({'liberados': ['x', 'mage', 'mage'], 'grupo': ['x', 'mage', 'mage', 'rogue'], 'vagas': 99}, [['warrior', 'mage'], ['mage'], 0]),
        ({'liberados': GRUPO, 'grupo': [], 'vagas': -1}, [GRUPO, ['warrior'], 0]),
        ({'liberados': 'todos', 'grupo': 'mage', 'vagas': '3'}, [['warrior'], ['warrior'], 0]),
        ({'liberados': GRUPO, 'grupo': ['dwarf'], 'vagas': 2}, [GRUPO, ['dwarf'], 2]),
    ]
    for mudou, esperado in casos:
        r = t.pg.evaluate(ler, {**base, **mudou})
        assert r == esperado, (mudou, r)
    t.fechar()


def grupo_lugares(p, pasta):
    """Com sete (três de mentira): no máximo quatro em campo, lugares na maga em ordem e com moeda, e extras só no chefe."""
    t = Tela(p, pasta, salvo(versao=5, etapa=3, xp=todos(130), moedas=2000))
    oferta = "import('/js/progresso.js').then((m) => m.proximoLugar())"
    prog = lambda js: t.pg.evaluate("import('/js/progresso.js').then((m) => { " + js + " })")
    loja_de(t, 'maga')
    assert t.pg.evaluate(oferta) is None and prog("return m.comprarLugar();") is False, 'com quatro não há o que comprar'
    t.pg.evaluate(FALSOS)
    prog("m.salvar();")
    assert prog("return [m.alternarNoGrupo('falso5'), m.jogo.grupo.length];") == [False, 4]
    loja_de(t, 'boticaria')
    vendas = "cena('Loja').conteudo.list.filter((o) => o.rotular).length - 2"  # sem as duas setas
    assert t.pg.evaluate(vendas) == 5
    t.clicar(945, 665, 250)
    assert t.pg.evaluate(vendas) == 2, 'só a maga vende lugar'
    loja_de(t, 'maga')
    t.clicar(945, 665, 250)
    assert t.pg.evaluate(vendas) == 3
    t.foto('g10-maga-lugar')
    assert t.pg.evaluate(oferta) == {'n': 5, 'preco': 600}
    t.clicar(1110, 376, 300)
    assert (t.dados()['moedas'], t.dados()['vagas']) == (1400, 1)
    assert t.pg.evaluate(oferta) == {'n': 6, 'preco': 1500}
    t.clicar(1110, 376, 300)  # sem moeda: nada
    assert (t.dados()['moedas'], t.dados()['vagas']) == (1400, 1) and prog("return m.comprarLugar();") is False
    t.fechar()


def grupo_campo(p, pasta):
    """Comprados os três, em ordem; os extras entram só contra chefe, e sem o Guerreiro ele troca com o último."""
    t = Tela(p, pasta, salvo(versao=5, etapa=3, xp=todos(130), moedas=4600))
    prog = lambda js: t.pg.evaluate("import('/js/progresso.js').then((m) => { " + js + " })")
    t.pg.evaluate(FALSOS)
    prog("m.jogo.vagas = 1; m.jogo.moedas = 4600;")
    assert prog("return [m.comprarLugar(), m.comprarLugar(), m.comprarLugar(), m.jogo.moedas, m.jogo.vagas, m.proximoLugar()];") == [True, True, False, 100, 3, None]
    # só contra chefe
    prog("m.jogo.vagas = 2;")
    assert prog("return [m.emCampo(), m.emCampo({ historia: true }), m.emCampo({ historia: true, chefe: true })];") == [GRUPO, GRUPO, GRUPO + ['falso5', 'falso6']]
    # grupo cheio sem o Guerreiro: na história ele troca com o último
    prog("m.jogo.grupo = ['mage', 'rogue', 'dwarf', 'falso5']; m.jogo.vagas = 0;")
    assert prog("return [m.emCampo({ historia: true }), m.emCampo(), m.jogo.grupo];") == [['warrior', 'mage', 'rogue', 'dwarf'], ['mage', 'rogue', 'dwarf', 'falso5'], ['mage', 'rogue', 'dwarf', 'falso5']]
    assert prog("m.jogo.vagas = 1; return m.emCampo({ historia: true, chefe: true });") == GRUPO + ['falso5']
    t.fechar()


def com_sete(p, pasta, **k):
    t = Tela(p, pasta, salvo(versao=5, etapa=3, xp=todos(130), moedas=2000, **k))
    t.pg.evaluate(FALSOS)
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.vagas = 3; m.salvar(); })")
    return t


def grupo_sete_luta(p, pasta):
    """Sete no chefe, cada um na sua casa, e as sete linhas no Resultado."""
    t = com_sete(p, pasta)
    prog = lambda js: t.pg.evaluate("import('/js/progresso.js').then((m) => { " + js + " })")
    t.ir('Tatico')
    t.pg.wait_for_timeout(600)
    assert len(t.pg.evaluate(QUEM, 'Tatico')) == 7
    assert t.pg.evaluate("new Set(cena('Tatico').todos.map((u) => u.c + ',' + u.r)).size === cena('Tatico').todos.length")
    t.foto('g11-chefe-sete')
    r = prog("""const herois = m.jogo.liberados.map((cls) => ({ cls, vivo: true, vida: 9, max: 40, mp: 1 }));
      return m.vencer({ xp: 8, solta: true, inimigos: [] }, { herois });""")
    t.pg.evaluate("g => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); jogo.scene.start('Resultado', { ganho: g, lugar: 3 }); }", r)
    t.cena('Resultado')
    t.pg.wait_for_timeout(2200)
    t.foto('g12-resultado-sete')
    t.fechar()


def grupo_sete_telas(p, pasta):
    """Taverna, escolha do grupo e ferreiro com sete."""
    t = com_sete(p, pasta)
    loja_de(t, 'taverneira')
    t.foto('g13-taverna-sete')
    t.clicar(945, 555, 300)
    assert t.pg.evaluate("cena('Loja').folha") == 1
    t.clicar(805, 625, 300)
    t.foto('g14-escolher-sete')
    loja_de(t, 'aprendiz')
    t.foto('g15-ferreiro-sete')
    t.fechar()


def grupo_sete_fichas(p, pasta):
    """Mochila com as sete casas e a tela Grupo em duas páginas."""
    t = com_sete(p, pasta)
    t.ir('Mochila')
    t.pg.wait_for_timeout(400)
    t.foto('g16-mochila-sete')
    t.ir('Grupo')
    t.pg.wait_for_timeout(400)
    t.clicar(760, 60, 600)
    assert t.pg.evaluate("cena('Grupo').volta.pagina") == 1
    t.foto('g17-ficha-pagina2')
    t.fechar()


# ---- a cidade das Ruínas tomada (0.10.0) ----
NA_PRACA = "(() => { const s = cena('Cidade'); return [s.bandos.map((b) => b.i), s.bandos.reduce((n, b) => n + b.membros.length, 0)]; })()"
# O grupo encosta no bando `i`: o bando para de andar e o grupo é posto em cima dele.
ENCOSTAR = "(i) => { const s = cena('Cidade'), b = s.bandos.find((q) => q.i === i), e = s.passeio; s.trava = []; e.x = b.x; e.y = b.y + 20; e.lider.spr.setPosition(e.x, e.y); }"
VENCER_BANDO = "(() => { const s = cena('Turnos'); s.proximo = () => {}; s.inimigos.forEach((e) => { e.vivo = false; e.vida = 0; }); s.esconder(); acelerar(4); s.encerrar(); })()"


def tomada(p, pasta, **k):
    t = Tela(p, pasta, salvo_08(**{'bandos': {}, **k}))
    na_cidade(t)
    return t


def na_cidade(t):
    t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
    t.pg.wait_for_timeout(80)
    t.pg.evaluate("jogo.scene.start('Cidade', { cidade: 'ruinas' }); 0")
    t.cena('Cidade')
    t.pg.wait_for_timeout(300)


def lutar_com(t, i):
    t.pg.evaluate(ENCOSTAR, i)
    t.cena('Turnos')
    t.pg.wait_for_timeout(300)


def bandos_vitoria(p, pasta):
    """Três bandos na praça; vencido, o bando some e o grupo volta para onde estava na cidade."""
    t = tomada(p, pasta)
    assert t.pg.evaluate(NA_PRACA) == [[0, 1, 2], 7]
    t.foto('i1-praca-tomada')
    lutar_com(t, 1)
    foto = t.dados()['luta']['solta']
    assert (foto['cidade'], foto['n'], foto['grupo']) == ('ruinas', 1, ['skeleton-warrior', 'temple-guard']), foto
    t.pg.evaluate(VENCER_BANDO)
    t.cena('Resultado')
    assert t.dados()['bandos'] == {'ruinas': [1]}
    t.pg.wait_for_timeout(500)
    t.clicar(640, 640, 300)
    t.cena('Cidade')
    assert t.pg.evaluate(NA_PRACA) == [[0, 2], 5]
    assert t.pg.evaluate("(o) => cena('Cidade').passeio.dist({ x: o[0], y: o[1] }) < 30", foto['onde'])
    t.fechar()


def bandos_fim(p, pasta):
    """O último bando deixa um baú de ferro; depois a praça fica livre, sem mortos, ainda de noite, e as lojas abrem."""
    t = tomada(p, pasta, bandos={'ruinas': [0, 1]})
    lutar_com(t, 2)
    t.pg.evaluate(VENCER_BANDO)
    t.cena('Resultado')
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate("[cena('Resultado').bau?.fechado]") == [True]
    t.foto('i2-bau')
    assert t.dados()['bandos'] == {'ruinas': [0, 1, 2]}
    na_cidade(t)
    assert t.pg.evaluate(NA_PRACA) == [[], 0]
    t.foto('i3-praca-livre')
    falar_com(t, 'boticaria')
    t.cena('Loja')
    t.fechar()


def bandos_lojas(p, pasta):
    """Cidade tomada: a loja não abre, quem a toca ouve a fala de sempre; a estalagem abre."""
    t = tomada(p, pasta, bandos={'ruinas': [0, 1]})
    t.pg.evaluate("cena('Cidade').bandos = []; 0")  # sem encontro no caminho
    falas = t.pg.evaluate("import('/js/falas.js').then((m) => m.MORADORES)")
    falar_com(t, 'boticaria')
    assert ouvir_tudo(t) == [(falas['boticaria']['nome'], falas['boticaria']['antes'])]
    assert t.pg.evaluate("ativa('Cidade')")
    falar_com(t, 'estalajadeiro')
    assert 'Estalagem' in textos_da_loja(t, 'estalajadeiro')
    t.fechar()


def bandos_fuga(p, pasta):
    """Fugir volta para a cidade; o bando continua lá e só pega de novo passados 5 s."""
    t = tomada(p, pasta)
    lutar_com(t, 0)
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)
    t.clicar(*B_FUGIR, 100)
    t.cena('Cidade')
    assert t.pg.evaluate(NA_PRACA) == [[0, 1, 2], 7] and t.dados().get('luta') is None and t.dados()['bandos'] == {}
    t.pg.evaluate(ENCOSTAR, 0)
    t.pg.wait_for_timeout(1500)
    assert t.pg.evaluate("ativa('Cidade') && !cena('Cidade').saindo"), 'a luta recomeçou na hora'
    t.cena('Turnos', 9000)
    t.fechar()


def bandos_derrota(p, pasta):
    """Perder para um bando é como as outras derrotas: acorda na vila, e o bando continua."""
    t = tomada(p, pasta)
    lutar_com(t, 0)
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=9000)  # na vez de um herói: com o golpe do monstro a caminho, não haveria em quem bater
    t.pg.evaluate(CAIR)
    t.pg.wait_for_timeout(700)
    assert t.pg.evaluate(BOTOES_DA_DERROTA, 'Turnos') == ['Continuar']
    t.clicar(640, 430, 700)
    t.cena('Cidade')
    assert t.pg.evaluate("cena('Cidade').qual") == 'vila' and t.dados()['bandos'] == {}
    t.fechar()


def bandos_retomar(p, pasta):
    """Fechar no meio da luta: "Continuar" recomeça o mesmo bando e depois volta para a cidade."""
    t = tomada(p, pasta)
    lutar_com(t, 2)
    onde = t.dados()['luta']['solta']['onde']
    t.pg.reload()
    t.preparar()
    t.clicar(640, 440)
    t.cena('Turnos')
    t.pg.wait_for_timeout(300)
    assert t.pg.evaluate("cena('Turnos').inimigos.map((e) => e.tex)") == ['skeleton-warrior', 'temple-guard', 'skeleton-warrior']
    assert t.dados()['luta']['solta']['onde'] == onde
    t.pg.evaluate(VENCER_BANDO)
    t.cena('Resultado')
    t.pg.wait_for_timeout(500)
    t.clicar(640, 640, 300)
    t.cena('Cidade')
    assert t.pg.evaluate(NA_PRACA) == [[0, 1], 4] and t.pg.evaluate("cena('Cidade').qual") == 'ruinas'
    t.fechar()


def bandos_salvo(p, pasta):
    """Salvo antigo abre com a cidade tomada; valor inventado some; com a segunda brasa ela está livre."""
    t = Tela(p, pasta, salvo(versao=4, etapa=9, xp=1500, brasas=1))
    ler = "(d) => import('/js/progresso.js').then((m) => { const j = m.lerArquivo(JSON.stringify(d)); return j && [j.bandos, j.luta?.solta ?? null]; })"
    assert t.pg.evaluate("import('/js/progresso.js').then((m) => [m.jogo.bandos, m.bandosEm('ruinas').length, m.bandosEm('vila').length])") == [{}, 3, 0]
    base = json.loads(salvo(versao=5, xp=todos(0)))
    assert t.pg.evaluate(ler, {**base, 'bandos': {'ruinas': [2, 0, 0, 9, 'x'], 'vila': [0], 'nada': [1]}}) == [{'ruinas': [0, 2]}, None]
    assert t.pg.evaluate(ler, {**base, 'bandos': 'tudo'}) == [{}, None]
    grupo = ['skeleton-warrior', 'temple-guard']
    for ruim in ({'cidade': 'vila'}, {'cidade': 'x'}, {'cidade': 'ruinas', 'n': 0}, {'cidade': 'ruinas', 'n': 7}):
        r = t.pg.evaluate(ler, {**base, 'luta': {'solta': {'n': 1, 'grupo': grupo, **ruim}}})
        assert r == [{}, None], (ruim, r)
    assert t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.brasas = 2; return m.bandosEm('ruinas').length; })") == 0
    na_cidade(t)
    assert t.pg.evaluate(NA_PRACA) == [[], 0]
    t.fechar()


# ---- Sacerdotisa e magias que duram por turnos ----
COM_ELA = ['warrior', 'priestess', 'rogue', 'dwarf']
EFEITOS = "Object.fromEntries(S.vivos(true).map((u) => [u.cls, { ...u.efeitos }]))"


def com_ela(etapa=2, nivel_xp=600, **k):
    "Salvo com a Sacerdotisa no lugar do Mago, todos no nível 5."
    return salvo(versao=5, etapa=etapa, grupo=k.pop('grupo', COM_ELA), xp=dict.fromkeys(GRUPO + ['priestess'], nivel_xp), **k)


def heroi_som(p, pasta):
    """Os sons do golpe comum: sino na Sacerdotisa, fogo e explosão no Mago, a chama da lanterna no Necromante."""
    for grupo, cls, sons in ((com_ela(), 'priestess', ['som-sino-lanca', 'som-sino-acerta']), (com_ele(), 'necromancer', ['som-lanterna', 'som-explosao']), (salvo(versao=5, etapa=2), 'mage', ['som-fogo', 'som-explosao'])):
        t = Tela(p, pasta, grupo)
        t.ir('Turnos')
        t.pg.evaluate(TURNOS_0)
        t.pg.wait_for_timeout(500)
        ouviu = t.pg.evaluate("""async (c) => { const { golpear } = await import('/js/combate.js'); const sons = [], tocar = S.sound.play.bind(S.sound);
          S.sound.play = (k, o) => { sons.push(k); return tocar(k, o); }; await golpear(S, h[c], [S.inimigos[0]], () => {}); return sons; }""", cls)
        assert ouviu == sons, (cls, ouviu)
        t.fechar()


def sacerdotisa_turnos(p, pasta):
    """Em turnos: lista só de apoio, Cura por 3 turnos, Fonte recusada nela mesma, Levantar uma vez, e Manto + Muralha."""
    t = Tela(p, pasta, com_ela())
    t.ir('Turnos')
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(800)
    t.pg.evaluate("vez('priestess')")
    t.pg.wait_for_timeout(600)
    t.comando('bs[3]', 800)
    nomes = "S.bMagias.filter((b) => b.visible).map((b) => [b.list[2].text, b.ligado])"
    assert t.pg.evaluate(nomes) == [['Cura 8 MP', True], ['Fonte 10 MP', True], ['Levantar 14 MP', False]], t.pg.evaluate(nomes)  # ninguém caído
    t.foto('y1-lista-sacerdotisa')
    assert t.pg.evaluate("S.alvosApoio(h.priestess.apoios[1]).map((u) => u.cls)") == ['warrior', 'rogue', 'dwarf']  # nunca ela
    t.comando('bMagias[1]', 800)
    assert t.pg.evaluate('S.amigos.map((u) => u.cls)') == ['warrior', 'rogue', 'dwarf']
    t.comando('bVoltar', 800)
    assert t.pg.evaluate("[S.amigos, h.priestess.mp, h.priestess.cargas, S.bMagias[0].visible]") == [None, 44, 2, True]
    # Cura: pinga na hora e mais duas vezes, no começo da vez de quem a tem
    r = t.pg.evaluate("""(async () => { const u = h.warrior; u.vida = 10; const passo = Math.round(u.max * 0.25); await S.apoiar(h.priestess.apoios[0], u);
      const v = [u.vida - 10, u.efeitos.cura]; const { pulsar } = await import('/js/habilidades.js');
      for (let i = 0; i < 3; i++) { u.vida = 10; pulsar(S, u); v.push(u.vida - 10, u.efeitos.cura ?? 0); } return [passo, v]; })()""")
    passo, v = r
    assert v == [passo, 2, passo, 1, passo, 0, 0, 0], r
    # o pingo entra sozinho na vez do herói, também com a vida cheia
    r = t.pg.evaluate("(async () => { const u = h.dwarf; u.efeitos.cura = 2; S.ativo = u; await S.vezDoHeroi(u); return [u.vida === u.max, u.efeitos.cura]; })()")
    assert r == [True, 1], r
    # Levantar: ergue com 25%, limpo, e só uma vez por luta
    r = t.pg.evaluate("""(async () => { const u = h.rogue; u.vida = 0; u.vivo = false; u.efeitos = {}; S.ativo = h.priestess; h.priestess.cargas = 2; h.priestess.mp = 44;
      const a = h.priestess.apoios[2]; const antes = S.alvosApoio(a).map((x) => x.cls); await S.apoiar(a, u);
      const v = [antes, u.vivo, u.vida === Math.round(u.max * 0.25), u.spr.alpha, h.priestess.mp];
      h.dwarf.vida = 0; h.dwarf.vivo = false; v.push(S.alvosApoio(a).length, S.podeMagia(h.priestess, { custo: 14, apoio: a })); h.dwarf.vivo = true; h.dwarf.vida = h.dwarf.max; return v; })()""")
    assert r == [['rogue'], True, True, 1, 30, 0, False], r
    # Manto e Muralha juntos: vale o corte maior, e não os dois
    r = t.pg.evaluate("""(async () => { const { danoEm } = await import('/js/dados.js'); const u = { protecao: 0, efeitos: { manto: 3 } };
      return [danoEm(u, 100), danoEm({ ...u, armadura: { corte: 0.4 } }, 100), danoEm({ efeitos: {}, armadura: { corte: 0.4 } }, 100)]; })()""")
    assert r == [75, 60, 60], r
    # Purificar tira o ácido e o atordoamento e fica por 3 vezes; a vez de quem lançou em si não conta nos que protegem
    r = t.pg.evaluate("""(async () => { const { MAGIAS } = await import('/js/dados.js'), { lancar, passarPocoes, atkDe } = await import('/js/habilidades.js');
      const u = h.warrior; u.acido = { turnos: 2, dano: 5 }; u.atordoado = true; await lancar(S, h.priestess, MAGIAS.purificar, [u]);
      const v = [u.acido, u.atordoado, u.efeitos.purificar];
      const base = atkDe(h.priestess); await lancar(S, h.priestess, MAGIAS.furia, [h.priestess, u]); v.push(atkDe(h.priestess) / base);
      for (let i = 0; i < 4; i++) { passarPocoes(h.priestess); v.push(h.priestess.efeitos.furia ?? 0); } return v; })()""")
    assert r == [None, False, 3, 1.25, 3, 2, 1, 0], r
    t.foto('y2-efeitos-turnos')
    t.fechar()


def sacerdotisa_chefe(p, pasta):
    """No chefe: Cura com o toque em qualquer amigo, o pingo a cada rodada e Levantar no caído, com a casa ocupada."""
    t = Tela(p, pasta, com_ela(etapa=3))
    t.ir('Tatico')
    t.pg.evaluate("""(() => { const s = window.S = cena('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u]));
      window.por = (u, c, r) => { u.c = c; u.r = r; const p = s.pe(u, c, r); u.spr.setPosition(p.x, p.y).setDepth(p.y); }; h.warrior.vida = 10; })()""")
    t.pg.wait_for_timeout(450)
    c, r = t.pg.evaluate('[h.priestess.c, h.priestess.r]')
    t.clicar(*CASA(c, r), 200)
    t.clicar(640, 680, 250)  # Magias
    assert t.pg.evaluate("S.bLista.filter((b) => b.visible).map((b) => b.list[1].text)") == ['Cura 8 MP', 'Fonte 10 MP', 'Levantar 14 MP']
    t.foto('y3-chefe-lista')
    t.clicar(120, 428, 250)  # Cura
    assert t.pg.evaluate('S.mira.amigos.map((u) => u.cls).sort()') == ['dwarf', 'priestess', 'rogue', 'warrior']
    t.foto('y4-chefe-mira')
    wc, wr = t.pg.evaluate('[h.warrior.c, h.warrior.r]')
    t.clicar(*CASA(wc, wr), 100)
    t.pg.wait_for_function('() => !S.ocupado && h.priestess.cargas === 1', timeout=6000)
    passo = t.pg.evaluate('Math.round(h.warrior.max * 0.25)')
    assert t.pg.evaluate('[h.warrior.vida, h.warrior.efeitos.cura, h.priestess.mp]') == [10 + passo, 2, 36]
    # a rodada seguinte pinga de novo (os monstros ficam parados para a conta fechar)
    t.pg.evaluate("S.soltar(); S.vivos(false).forEach((e) => { e.cargas = 0; e.mov = 0; }); S.marcar = () => {}; h.warrior.vida = 10; acelerar(3)")
    t.fim_do_turno()
    t.pg.wait_for_function('() => !S.ocupado && S.rodada === 1', timeout=9000)
    assert t.pg.evaluate('[h.warrior.vida, h.warrior.efeitos.cura]') == [10 + passo, 1]
    # Levantar com outro em cima da casa do caído: levanta na livre mais perto e só age na rodada seguinte
    r = t.pg.evaluate("""(async () => { const u = h.rogue; u.vida = 0; u.vivo = false; por(h.dwarf, u.c, u.r); S.sel = h.priestess; await S.usarApoio(h.priestess.apoios[2], [u]);
      return [u.vivo, u.agiu, u.c === h.dwarf.c && u.r === h.dwarf.r, S.levantou, S.alvosApoio(h.priestess.apoios[2]).length]; })()""")
    assert r == [True, True, False, True, 0], r
    t.foto('y5-chefe-levantar')
    t.fechar()


def magias_sobra(p, pasta):
    """O que sobra continua: sai da luta, anda no mapa, fica salvo, recarrega e entra na luta seguinte; derrota apaga, fuga mantém."""
    t = Tela(p, pasta, com_ela(etapa=1, moedas=5))
    t.pg.evaluate("import('/js/progresso.js').then((m) => { window.P = m; })")
    t.pg.wait_for_function('() => window.P')
    r = t.pg.evaluate("""(() => { P.fotografarLuta({ n: 0, grupo: ['green-slime'] });
      const u = (cls, vivo, efeitos) => ({ cls, vivo, vida: 10, mp: 1, max: 60, efeitos });
      P.vencer({ xp: 0, solta: true, inimigos: ['green-slime'] }, { herois: [u('warrior', true, { cura: 2, manto: 3, purificar: 2 }), u('priestess', false, { cura: 2 }), u('rogue', true, {}), u('dwarf', true, { fonte: 1 })] });
      return P.jogo.efeitos; })()""")
    assert r == {'warrior': {'cura': 2, 'manto': 3}, 'dwarf': {'fonte': 1}}, r  # o caído perde; Purificar não sai da luta
    # no mapa: um turno a cada 4 s
    r = t.pg.evaluate("""(() => { const max = 'warrior', v = [P.passarNoMapa(3999), P.condicao('warrior').vida]; v.push(P.passarNoMapa(1), P.condicao('warrior').vida, P.condicao('dwarf').mp);
      return [v, P.jogo.efeitos]; })()""")
    cheio = t.pg.evaluate("import('/js/dados.js').then((m) => m.atributos('warrior', 5, {}))")
    passo = round(cheio['vida'] * 0.25)
    assert r[0][0] is False and r[0][2] is True and r[0][3] == 10 + passo and r[0][4] > 1, r
    assert r[1] == {'warrior': {'cura': 1, 'manto': 2}}, r
    # fica salvo, e o salvo é conferido como dado de fora
    assert t.dados()['efeitos'] == r[1]
    ruim = {'warrior': {'cura': 99, 'manto': 1.5, 'furia': 2, 'purificar': 2, 'x': 1}, 'dwarf': {'fonte': -1}, 'intruso': {'cura': 1}}
    for efeitos, fica in ((ruim, {'warrior': {'furia': 2}}), ('x', {}), (None, {})):
        lido = t.pg.evaluate("(s) => P.lerArquivo(s).efeitos", com_ela(efeitos=efeitos))
        assert lido == fica, (efeitos, lido)
    # recarregar, abrir o mapa e deixar passar um turno de verdade
    t.pg.reload()
    t.preparar()
    t.pg.evaluate("import('/js/progresso.js').then((m) => { window.P = m; })")
    t.pg.wait_for_function('() => window.P')
    assert t.pg.evaluate('P.jogo.efeitos') == {'warrior': {'cura': 1, 'manto': 2}}
    t.ir('Mapa')
    t.pg.wait_for_function("() => !P.jogo.efeitos.warrior?.cura", timeout=20000)
    assert t.pg.evaluate('P.jogo.efeitos') == {'warrior': {'manto': 1}}
    # o resto entra na luta seguinte, e a fuga mantém
    t.pg.evaluate("P.jogo.efeitos = { warrior: { cura: 2, furia: 2 } }; P.jogo.vida.warrior = 10; P.salvar()")
    t.ir('Turnos')
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(600)
    r = t.pg.evaluate("(async () => { const u = h.warrior; const antes = { ...u.efeitos }; u.vida = 10; S.ativo = u; await S.vezDoHeroi(u); return [antes, u.vida, u.efeitos]; })()")
    assert r == [{'cura': 2, 'furia': 2}, 10 + passo, {'cura': 1, 'furia': 2}], r
    r = t.pg.evaluate("P.fugir(S.herois); P.jogo.efeitos")
    assert r == {'warrior': {'cura': 1, 'furia': 2}}, r
    # derrota apaga
    assert t.pg.evaluate("P.perder(); P.jogo.efeitos") == {}
    t.fechar()


def sacerdotisa_telas(p, pasta):
    """Salvo antigo abrindo sem ela; mochila e Grupo desenhando a Sacerdotisa com roupa misturada."""
    t = Tela(p, pasta, salvo(versao=4, etapa=2, xp=700))
    j = t.pg.evaluate(LER)
    assert (j['grupo'], j['xp'], j['efeitos'], j['veste']['priestess']) == (GRUPO, todos(700), {}, {'arma': it('cetro-ferro')}), j
    t.fechar()
    veste = {'priestess': {'arma': it('cetro-bronze'), 'cabeca': it('priestess-cabeca-10'), 'corpo': it('priestess-corpo-5'), 'maos': it('priestess-maos-10')}}
    t = Tela(p, pasta, com_ela(etapa=1, veste=veste, bolsa=[it('priestess-pes-5'), it('cetro-sol', 'raro'), it('priestess-corpo-10', 'epico')]))
    t.ir('Mochila')
    t.pg.wait_for_timeout(400)
    t.clicar(465, 150, 500)  # a quarta: o grupo segue a ordem de CLASSES
    assert t.pg.evaluate("cena('Mochila').estado.cls") == 'priestess'
    camadas = t.pg.evaluate("cena('Mochila').boneco.camadas.map((i) => i.texture.key)")
    assert camadas == ['priestess-pes-1', 'priestess-corpo-5', 'priestess-maos-10', 'priestess-cabeca-10'], camadas
    t.foto('y6-mochila')
    cheios = "['idle-1', 'walk-2', 'golpe-5', 'defend-2'].map((q) => { const c = jogo.textures.get('priestess-' + q).getSourceImage(), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0, b = 0; for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) if (d[(y * c.width + x) * 4 + 3] > 128) { n++; if (x < 2 || x > c.width - 3 || y < 1) b++; } return [n, b]; })"
    medidas = t.pg.evaluate(cheios)
    assert all(n > 4000 and b == 0 for n, b in medidas), medidas  # desenhada e sem corte na borda
    # a ferreira das Ruínas mostra o Cetro do sol na segunda folha (quatro armas por folha)
    t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); setTimeout(() => jogo.scene.start('Loja', { quem: 'ferreira' }), 80); }")
    t.cena('Loja')
    t.pg.wait_for_timeout(600)
    t.clicar(945, 668, 300)
    assert t.pg.evaluate("cena('Loja').conteudo.list.some((o) => o.text === 'Cetro do sol')")
    t.foto('y10-ferreira')
    t.ir('Grupo')
    t.pg.wait_for_timeout(500)
    t.foto('y7-grupo')
    t.ir('Turnos')
    t.pg.wait_for_timeout(1200)
    t.foto('y8-turnos')
    t.pg.evaluate("window.S = cena('Turnos'); const u = S.herois[3]; u.efeitos = { cura: 2, manto: 3, furia: 3, fonte: 2, purificar: 1 }; S.ativo = u; 0")
    t.pg.wait_for_timeout(300)
    t.foto('y9-icones')
    t.pg.evaluate("(async () => { const { golpear } = await import('/js/combate.js'); await golpear(S, S.herois[3], [S.inimigos[0]], async () => {}); })()")
    t.fechar()


# ---- as magias de antes da Sacerdotisa gastam duas ações ----
def acoes(p, pasta):
    """Duas ações por magia: no nível 1 ela encerra a vez; no 10 sobra uma, que ataca mas não lança de novo. Nas duas lutas e no automático."""
    estado = "(c) => { const s = cena(jogo.scene.isActive('Turnos') ? 'Turnos' : 'Tatico'); return s.todos.find((u) => u.cls === c).cargas; }"
    for nivel_xp, max_ in ((0, 2), (3400, 3)):
        t = Tela(p, pasta, salvo(versao=5, etapa=2, xp=todos(nivel_xp)))
        t.ir('Turnos')
        t.pg.evaluate(TURNOS_0)
        t.pg.wait_for_timeout(800)
        sobra = max_ - 2
        t.pg.evaluate("vez('mage')")
        t.pg.wait_for_timeout(500)
        t.comando('bs[3]', 800)
        assert t.pg.evaluate("[h.mage.cargasMax, S.bMagias[0].ligado]") == [max_, True]
        t.foto(f'z1-turnos-lista-{max_}')
        t.pg.evaluate("S.voltar(); h.mage.cargas = 1; S.listarMagias(); 0")
        t.pg.wait_for_timeout(500)
        mp = t.pg.evaluate("h.mage.mp")
        assert t.pg.evaluate("[S.bMagias[0].ligado, S.podeMagia(h.mage, { custo: 0, acoes: 2 })]") == [False, False]
        t.comando('bMagias[0]')  # apagada: não faz nada
        assert t.pg.evaluate("[h.mage.mp, h.mage.cargas]") == [mp, 1]
        t.foto(f'z2-turnos-uma-acao-{max_}')
        t.pg.evaluate("S.esconder(); h.mage.cargas = h.mage.cargasMax; (async () => { const d = await import('/js/dados.js'); await S.agir(h.mage, S.vivos(false), d.HEROIS.mage.hab); })(); 0")
        t.pg.wait_for_function("([n]) => h.mage.cargas === n && (n ? S.bs[0].visible : passou === 1)", arg=[sobra], timeout=9000)
        # Muralha também; o ataque comum segue gastando uma
        t.pg.evaluate("vez('warrior'); S.apoiar(h.warrior.apoios[0] ?? { id: 'muralha', acoes: 2, custo: 0, turnos: 1, corte: 0.4 }); 0")
        t.pg.wait_for_function("([n]) => h.warrior.cargas === n && (n ? S.bs[0].visible : passou === 1)", arg=[sobra], timeout=9000)
        t.pg.evaluate("vez('dwarf'); S.agir(h.dwarf, [S.inimigos[0]], { mult: 1, golpes: 1 }, 'nucleo'); 0")
        t.pg.wait_for_function("([n]) => h.dwarf.cargas === n && S.bs[0].visible", arg=[max_ - 1], timeout=9000)
        # o automático das lutas soltas: com uma ação, ataque comum, e a luta não trava
        r = t.pg.evaluate("""(async () => { const { jogarSozinho } = await import('/js/solta.js'), feito = [], agir = S.agir; S.agir = (u, alvos, golpe) => feito.push(golpe.nome);
          for (const c of ['mage', 'dwarf']) for (const n of [h[c].cargasMax, 1]) { S.ativo = h[c]; Object.assign(h[c], { cargas: n, mp: h[c].mpMax, vida: h[c].max }); jogarSozinho(S); }
          S.agir = agir; return feito; })()""")
        assert r == ['Chama', 'Atacar', 'Martelada', 'Atacar'], r
        t.fechar()

        t = Tela(p, pasta, salvo(versao=5, etapa=3, xp=todos(nivel_xp)))
        t.ir('Tatico')
        t.pg.evaluate("""(() => { const s = window.S = cena('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u]));
          window.por = (u, c, r) => { u.c = c; u.r = r; const p = s.pe(u, c, r); u.spr.setPosition(p.x, p.y).setDepth(p.y); }; por(s.chefe, 5, 2); por(h.warrior, 4, 3); por(h.mage, 2, 2); })()""")
        t.pg.wait_for_timeout(400)
        t.clicar(*CASA(2, 2), 200)
        t.clicar(640, 680, 250)
        t.foto(f'z3-chefe-lista-{max_}')
        t.clicar(120, 596 if max_ == 2 else 428, 250)  # Chama, a primeira da lista (no nível 10 são três)
        t.clicar(*CASA(5, 2), 150)
        t.clicar(510, 680, 100)
        t.pg.wait_for_function('([n]) => !S.ocupado && h.mage.cargas === n', arg=[sobra], timeout=9000)
        assert t.pg.evaluate('[h.mage.agiu, S.sel === h.mage, S.podeHab(h.mage)]') == [not sobra, bool(sobra), False]
        if sobra:  # a que sobra não serve para magia, e a vez segue aberta
            assert t.pg.evaluate('S.semAcao(h.mage)') == (not t.pg.evaluate('S.alvos.length'))
        t.pg.evaluate("S.soltar(); h.warrior.cargas = 1")
        t.clicar(*CASA(4, 3), 200)
        t.clicar(640, 680, 250)
        assert t.pg.evaluate("[S.bLista.filter((b) => b.visible).map((b) => b.ligado), S.podeHab(h.warrior)]") == [[False] * (3 if max_ == 3 else 1), False]
        t.foto(f'z4-chefe-uma-acao-{max_}')
        t.fechar()


# ---- Elixir do grupo e Brasa da vida (só das tendas) ----
def itens_turnos(p, pasta):
    """Em turnos: o Elixir cura os de pé e a Brasa ergue um caído, cada um gastando uma ação; com dois caídos, escolhe qual."""
    t = Tela(p, pasta, salvo(versao=5, etapa=2, xp=todos(130), pocoes={'elixir-grupo': 2, 'brasa-vida': 2}))
    t.ir('Turnos')
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(800)
    estoque = "import('/js/progresso.js').then((m) => [m.jogo.pocoes['elixir-grupo'], m.jogo.pocoes['brasa-vida']])"
    assert t.pg.evaluate("vez('dwarf'); [S.amigosPara('elixir-grupo').length, S.amigosPara('brasa-vida').length]") == [0, 0], 'ninguém ferido nem caído'
    t.pg.evaluate("h.warrior.vida = 10; h.mage.vida = 10; Object.assign(h.rogue, { vida: 0, vivo: false }); h.rogue.spr.setAlpha(0.3); vez('dwarf'); 0")
    t.pg.wait_for_timeout(500)
    t.comando('bs[4]', 300)
    t.foto('e1-turnos-fileira')
    antes = t.pg.evaluate("[h.warrior.max, h.mage.max]")
    t.clicar(455, 655, 100)
    t.pg.wait_for_function('() => h.dwarf.cargas === 1 && S.bs[0].visible', timeout=8000)
    assert t.pg.evaluate("[h.warrior.vida, h.mage.vida, h.rogue.vida, h.rogue.vivo]") == [10 + round(antes[0] * 0.35), 10 + round(antes[1] * 0.35), 0, False]
    t.comando('bs[4]', 300)
    t.clicar(565, 655, 100)  # um só caído: direto
    t.pg.wait_for_function('() => passou === 1', timeout=8000)
    assert t.pg.evaluate("[h.rogue.vivo, h.rogue.vida === Math.round(h.rogue.max * 0.5), h.dwarf.cargas]") == [True, True, 0]
    assert t.pg.evaluate(estoque) == [1, 1]
    t.pg.evaluate("for (const c of ['mage', 'rogue']) { Object.assign(h[c], { vida: 0, vivo: false }); h[c].spr.setAlpha(0.3); } vez('warrior'); S.mirarPocoes(); S.darPocao('brasa-vida'); 0")
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate("S.amigos.map((u) => u.cls)") == ['mage', 'rogue']
    t.foto('e2-turnos-escolher-caido')
    t.pg.evaluate("S.aoAmigo(h.mage); 0")
    t.pg.wait_for_function('() => h.warrior.cargas === 1 && S.bs[0].visible', timeout=8000)
    assert t.pg.evaluate("[h.mage.vivo, h.rogue.vivo]") == [True, False] and t.pg.evaluate(estoque) == [1, 0]
    t.fechar()


def itens_chefe(p, pasta):
    """No chefe: a Brasa escolhe o caído pela casa dele, e o Elixir cura os de pé; uma ação cada."""
    t = Tela(p, pasta, salvo(versao=5, etapa=3, xp=todos(130), pocoes={'elixir-grupo': 1, 'brasa-vida': 2}))
    t.ir('Tatico')
    t.pg.wait_for_timeout(400)
    t.pg.evaluate("(() => { const s = window.S = cena('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u])); for (const c of ['mage', 'rogue']) { Object.assign(h[c], { vida: 0, vivo: false }); h[c].spr.setAlpha(0.3); } h.warrior.vida = 10; })(); 0")
    casa = lambda c: CASA(*t.pg.evaluate("(c) => [h[c].c, h[c].r]", c))
    t.clicar(*casa('dwarf'), 200)
    t.clicar(900, 680, 200)  # Poções
    t.foto('e3-chefe-fileira')
    t.clicar(565, 672, 200)  # Brasa: dois caídos, escolhe
    assert t.pg.evaluate("S.mira.amigos.map((u) => u.cls)") == ['mage', 'rogue']
    t.foto('e4-chefe-escolher-caido')
    t.clicar(*casa('mage'), 100)
    t.pg.wait_for_function('() => !S.ocupado && h.dwarf.cargas === 1', timeout=9000)
    assert t.pg.evaluate("[h.mage.vivo, h.mage.vida === Math.round(h.mage.max * 0.5), h.mage.agiu, h.rogue.vivo]") == [True, True, True, False]
    antes = t.pg.evaluate("[h.warrior.max, h.mage.vida, h.mage.max]")
    t.clicar(900, 680, 200)
    t.clicar(455, 672, 100)  # Elixir
    t.pg.wait_for_function('() => !S.ocupado && h.dwarf.agiu', timeout=9000)
    assert t.pg.evaluate("[h.warrior.vida, h.mage.vida, h.rogue.vivo]") == [10 + round(antes[0] * 0.35), min(antes[2], antes[1] + round(antes[2] * 0.35)), False]
    assert t.pg.evaluate("import('/js/progresso.js').then((m) => [m.jogo.pocoes['elixir-grupo'], m.jogo.pocoes['brasa-vida']])") == [0, 1]
    t.fechar()


def itens_loja(p, pasta):
    """Nas duas tendas, na segunda folha: preço, limite de 3, sem saldo; não caem de monstro; o salvo é conferido."""
    for quem in ('maga', 'boticaria'):
        t = Tela(p, pasta, salvo_08(moedas=2000, pocoes={}))
        t.pg.evaluate("q => { jogo.scene.start('Loja', { quem: q }); }", quem)
        t.cena('Loja')
        t.pg.wait_for_timeout(500)
        t.foto(f'e5-tenda-{quem}-1')
        t.clicar(945, 665, 300)
        t.foto(f'e6-tenda-{quem}-2')
        for y in (160, 268):
            for _ in range(4):  # o quarto toque não compra
                t.clicar(1110, y, 180)
        d = t.dados()
        assert (d['moedas'], d['pocoes']['elixir-grupo'], d['pocoes']['brasa-vida']) == (2000 - 3 * 120 - 3 * 250, 3, 3), d
        assert t.pg.evaluate("cena('Loja').conteudo.list.filter((o) => o.rotular && o.list.length > 2).map((b) => [b.ligado, b.list[0].displayHeight >= 60])") == [[False, True]] * 2
        t.foto(f'e7-tenda-{quem}-cheia')
        t.fechar()
    t = Tela(p, pasta, salvo_08(moedas=100, pocoes={'elixir-grupo': 9, 'brasa-vida': -1}))
    j = t.pg.evaluate("import('/js/progresso.js').then((m) => { m.salvar(); return m.jogo.pocoes; })")
    assert (j['elixir-grupo'], j['brasa-vida']) == (3, 0), j
    assert t.pg.evaluate("import('/js/progresso.js').then((m) => [m.comprarPocao('elixir-grupo'), m.comprarPocao('brasa-vida')])") == [False, False]
    caem = t.pg.evaluate("import('/js/itens.js').then((m) => [...new Set(Array.from({ length: 4000 }, m.sortearPocao))].sort())")
    assert caem == ['pocao-forca', 'pocao-mana', 'pocao-protecao', 'pocao-rapidez', 'pocao-vida'], caem
    t.fechar()


def itens_fora(p, pasta):
    """Na mochila: o Elixir cura o grupo fora da luta; a Brasa não tem Usar; o salvo guarda."""
    t = Tela(p, pasta, salvo(versao=5, etapa=1, xp=todos(70), vida={'warrior': 5, 'mage': 10}, pocoes={'elixir-grupo': 2, 'brasa-vida': 1}))
    t.ir('Mochila')
    t.pg.wait_for_timeout(450)
    botao_ = lambda: t.pg.evaluate("cena('Mochila').ficha.list.find((o) => o.rotular)?.ligado ?? null")
    t.clicar(1035, 145, 300)  # aba Poções: o Elixir é o primeiro
    assert botao_() is True
    t.foto('e8-mochila-elixir')
    maxima = t.pg.evaluate("Promise.all([import('/js/dados.js'), import('/js/progresso.js')]).then(([d, p]) => ['warrior', 'mage'].map((c) => d.atributos(c, p.nivelDoHeroi(c), p.jogo.veste[c]).vida))")
    t.clicar(1130, 628, 300)
    j = t.dados()
    assert (j['vida']['warrior'], j['vida']['mage'], j['pocoes']['elixir-grupo']) == (5 + round(maxima[0] * 0.35), min(maxima[1], 10 + round(maxima[1] * 0.35)), 1), j
    t.clicar(732, 244, 300)  # a Brasa: só em luta
    assert botao_() is None
    t.foto('e9-mochila-brasa')
    t.ir('Mapa')
    assert t.dados()['pocoes']['brasa-vida'] == 1
    t.fechar()


# ---- a torre de arco da ponte ----
def salvo_torre(**k):
    return salvo(**{'versao': 5, 'etapa': 8, 'xp': todos(950), 'brasas': 1, 'torre': 'de-pe', 'fim2Contado': True, 'mapa': None, **k})


def na_torre(p, pasta, preparo=True, **k):
    """A luta aberta; com `preparo`, a cena fica parada (`S`, `h`, `por`) e todos com 900 de vida."""
    t = Tela(p, pasta, salvo_torre(**k))
    t.pg.evaluate("(() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); })()")
    t.pg.wait_for_timeout(80)
    t.pg.evaluate("jogo.scene.start('Tatico', { chefe: 'torre-arco' }); 0")
    t.cena('Tatico')
    t.pg.wait_for_timeout(600)
    if preparo:
        t.pg.evaluate(B_CHEFE)
        t.pg.evaluate("window.T = S.chefe; 0")
    return t


def esperar(t, js, ms=12000):
    """Roda uma promessa do jogo e espera acabar, sem segurar o evaluate."""
    t.pg.evaluate(f"window.pronto = 0; Promise.resolve({js}).then(() => {{ window.pronto = 1; }}); 0")
    t.pg.wait_for_function('() => window.pronto === 1', timeout=ms)


def torre_mapa(p, pasta):
    """De pé, fecha as Ruínas mesmo na etapa 8, a seta aponta para ela e leva à luta; caída, as Ruínas abrem."""
    estado = """(() => { const m = cena('Mapa'); return { ruinas: m.livre(566, 440), lugares: m.lugares.filter((l) => l.aberto).length, torre: !!m.torre,
      seta: m.objetivo() === m.torre ? 'torre' : 'lugar', cidade: m.paradas.some((q) => q.cidade === 'ruinas') }; })()"""
    t = Tela(p, pasta, salvo_torre(mapa=[640, 640]))
    t.ir('Mapa')
    t.pg.wait_for_timeout(600)
    t.foto('t0-mapa')
    assert t.pg.evaluate(estado) == {'ruinas': False, 'lugares': 8, 'torre': True, 'seta': 'torre', 'cidade': False}, t.pg.evaluate(estado)
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.soltos = []; m.baus = []; acelerar(4); })()")
    x, y = t.pg.evaluate("(() => { const m = cena('Mapa'), v = m.cameras.main.worldView; return [m.seta.x - v.x, m.seta.y - v.y]; })()")
    t.clicar(x, y)
    t.cena('Tatico', 9000)
    assert t.pg.evaluate("[cena('Tatico').chefe.tex, cena('Tatico').etapa]") == ['torre-arco', 7]
    t.fechar()
    t = Tela(p, pasta, salvo_torre(torre='caida', mapa=[640, 640]))
    t.ir('Mapa')
    t.pg.wait_for_timeout(600)
    t.foto('t1-mapa-caida')
    assert t.pg.evaluate(estado) == {'ruinas': True, 'lugares': 9, 'torre': False, 'seta': 'lugar', 'cidade': True}, t.pg.evaluate(estado)
    t.fechar()


def torre_flechas(p, pasta):
    """Os três golpes anunciados: a rajada em duas linhas, a chuva nas casas e os defensores ao pé da torre."""
    t = na_torre(p, pasta)
    t.foto('t2-luta')
    d = t.pg.evaluate("[T.max > 0, T.tam, T.c, T.r, S.pecas.map((u) => u.c + ',' + u.r), S.obst.size]")
    assert d[1:] == [3, 9, 2, ['4,2', '4,3', '4,4', '7,1', '7,2', '7,4', '7,5'], 24], d
    t.pg.evaluate("por(h.warrior, 2, 1); por(h.mage, 1, 3); por(h.rogue, 2, 5); por(h.dwarf, 3, 3); S.marcadas = 0; S.marcar()")
    t.pg.wait_for_function("() => S.nomeMarca.text", timeout=3000)  # o rótulo é escrito no quadro seguinte
    r = t.pg.evaluate("[S.marca.tipo, S.marca.linhas.length, S.marca.area.size, S.nomeMarca.text]")
    assert r[:2] == ['rajada', 2] and 18 <= r[2] <= 24 and r[3] == 'Rajada de flechas', r
    t.pg.wait_for_timeout(200)
    t.foto('t3-marca-rajada')
    esperar(t, 'S.cuspir()')
    assert t.pg.evaluate('S.marca') is None
    t.pg.evaluate("S.marcadas = 1; S.marcar()")
    r = t.pg.evaluate("[S.marca.tipo, S.marca.area.size, S.vivos(true).filter((u) => S.marca.area.has(u.c + ',' + u.r)).length, [...S.marca.area].every((k) => !S.obst.has(k))]")
    assert r[0] == 'chuva' and r[1] == 7 and r[2] in (3, 4) and r[3], r  # três heróis mirados; uma das casas soltas pode cair no quarto
    t.pg.wait_for_timeout(200)
    t.foto('t4-marca-chuva')
    antes = t.pg.evaluate("S.vivos(true).map((u) => [u.vida, S.marca.area.has(u.c + ',' + u.r)])")
    t.pg.evaluate("window.pronto = 0; S.cuspir().then(() => { pronto = 1; }); 0")
    t.pg.wait_for_timeout(180)
    t.foto('t5-chuva')
    t.pg.wait_for_function('() => window.pronto === 1', timeout=9000)
    depois = t.pg.evaluate("S.vivos(true).map((u) => u.vida)")
    assert [v < a for v, (a, _) in zip(depois, antes)] == [dentro for _, dentro in antes], (antes, depois)
    esperar(t, "(S.marcadas = 2, S.marcar())")
    r = t.pg.evaluate("[S.batedores(), S.vivos(false).filter((u) => u.tex === 'goblin-scout').map((u) => u.c + ',' + u.r), S.aviso]")
    assert r == [2, ['8,1', '8,5'], 'Chamar defensores'], r
    t.pg.wait_for_timeout(400)
    t.foto('t6-defensores')
    # com os dois em campo, o anúncio passa para o golpe seguinte
    t.pg.evaluate("S.marcadas = 2; S.marcar()")
    assert t.pg.evaluate("[S.batedores(), S.marca.tipo]") == [2, 'rajada']
    t.fechar()


def torre_protecao(p, pasta):
    """A flecha para na barricada, que leva parte, e no Guerreiro, que protege quem está atrás; o tiro só acha quem está à vista."""
    t = na_torre(p, pasta)
    # linha 1: barricada em [7,1]; linha 3: Guerreiro na frente do Mago (a barricada da coluna 4 fica atrás dos dois)
    t.pg.evaluate("por(h.rogue, 2, 1); por(h.mage, 5, 3); por(h.warrior, 6, 3); por(h.dwarf, 8, 3); S.marca = { tipo: 'rajada', linhas: [1, 3], area: new Set() }")
    assert t.pg.evaluate("[h.rogue, h.mage, h.warrior, h.dwarf].map((u) => S.aVista(u))") == [False, False, True, True]
    bar = "S.pecas.find((u) => u.c === 7 && u.r === 1)"
    esperar(t, 'S.cuspir()')
    r = t.pg.evaluate(f"[900 - h.rogue.vida, 900 - h.mage.vida, 900 - h.warrior.vida, 900 - h.dwarf.vida, 900 - {bar}.vida]")
    assert r[0] == 0 and r[1] == 0 and r[2] > 0 and r[3] > 0 and 0 < r[4] < r[2] * 1.2, r
    t.pg.evaluate(f"{bar}.vida = 1; S.marca = {{ tipo: 'rajada', linhas: [1, 3], area: new Set() }}")
    esperar(t, 'S.cuspir()')
    assert t.pg.evaluate("[S.em(7, 1) ?? null, S.pecas.length, h.rogue.vida]") == [None, 7, 900], 'a barricada caída protege só no golpe que a derruba'
    t.pg.wait_for_timeout(300)
    t.foto('t7-barricada-caida')
    assert t.pg.evaluate("S.aVista(h.rogue)")
    # o tiro de todo turno fere um só, e só quem está à vista
    t.pg.evaluate("por(h.rogue, 2, 2); por(h.mage, 1, 4); por(h.warrior, 6, 3); por(h.dwarf, 2, 3); for (const u of S.vivos(true)) u.vida = 900")
    esperar(t, 'S.tiroDaTorre()')
    r = t.pg.evaluate("S.vivos(true).map((u) => [u.cls, u.vida < 900])")
    assert dict(r) == {'warrior': True, 'mage': False, 'rogue': False, 'dwarf': False}, r
    t.fechar()


def torre_arqueiro(p, pasta):
    """A flecha do Ladino derruba o arqueiro (a adaga não): a torre pula o turno, e ele não cai de novo por dois."""
    t = na_torre(p, pasta)
    t.pg.evaluate("por(h.rogue, 8, 3); S.sel = h.rogue; S.ocupado = false")
    esperar(t, "S.atacar(h.rogue, T)")
    assert t.pg.evaluate("[S.caido, S.arqueiro.texture.key]") == [False, 'arqueiro-torre'], 'encostado é adaga'
    t.pg.evaluate("S.ocupado = true; por(h.rogue, 8, 1); por(h.warrior, 8, 3); h.rogue.agiu = false; h.rogue.cargas = 2; S.sel = h.rogue; 0")
    esperar(t, "S.atacar(h.rogue, T)")
    assert t.pg.evaluate("[S.caido, S.arqueiro.texture.key]") == [True, 'arqueiro-torre-caido']
    t.pg.wait_for_timeout(200)
    t.foto('t8-arqueiro-caido')
    t.pg.evaluate("S.soltar(); S.marca = null; S.rodada = 0; S.marcadas = 0; for (const u of S.vivos(true)) u.vida = 900; acelerar(3)")
    esperar(t, "S.vezDosInimigos()")
    r = t.pg.evaluate("[S.marca, S.vivos(true).every((u) => u.vida === 900), S.caido, S.firme, S.arqueiro.texture.key]")
    assert r == [None, True, False, 2, 'arqueiro-torre'], r
    for firme in (1, 0):
        t.pg.evaluate("(() => { S.ocupado = true; S.sel = h.rogue; S.adaga = false; T.estrutura(); })()")
        assert t.pg.evaluate('S.caido') is False, 'não cai de novo'
        t.pg.evaluate("S.passarTorre()")
        assert t.pg.evaluate('S.firme') == firme
    t.pg.evaluate("(() => { S.sel = h.rogue; T.estrutura(); })()")
    assert t.pg.evaluate('S.caido') is True
    t.fechar()


def torre_fogo(p, pasta):
    """O fogo do Mago deixa a torre em chamas por dois turnos, com dano em cada um."""
    t = na_torre(p, pasta)
    t.pg.evaluate("por(h.mage, 8, 1); S.sel = h.mage; S.ocupado = false")
    esperar(t, "S.atacar(h.mage, T)")
    assert t.pg.evaluate("[S.chamas, S.labareda.visible]") == [2, True]
    t.pg.wait_for_timeout(200)
    t.foto('t9-fogo')
    t.pg.evaluate("S.soltar(); S.ocupado = true; T.vida = 900")
    for chamas, vida in ((1, 855), (0, 810), (0, 810)):
        esperar(t, "S.arderTorre()")
        assert t.pg.evaluate("[S.chamas, T.vida]") == [chamas, vida], t.pg.evaluate("[S.chamas, T.vida]")
    assert t.pg.evaluate("S.labareda.visible") is False
    t.fechar()


def torre_anao(p, pasta):
    """O Anão bate dobrado na barricada e na torre; o Guerreiro, não."""
    t = na_torre(p, pasta)
    d = t.pg.evaluate("""import('/js/progresso.js').then((m) => ['torre-arco', 'barricada', 'goblin-scout'].map((x) => [m.rende(x, 'impacto') / m.rende(x, 'corte')]).flat())""")
    assert d[:2] == [2, 2] and d[2] == 1, d
    t.pg.evaluate("por(h.dwarf, 3, 2); S.sel = h.dwarf; S.ocupado = false; window.B = S.em(4, 2); Math.random = () => 0.5")
    esperar(t, "S.atacar(h.dwarf, B)")
    r = t.pg.evaluate("[900 - B.vida, h.dwarf.atk]")
    assert abs(r[0] - 2 * r[1]) <= 3, r
    t.pg.evaluate("B.vida = 400; B.estrutura()")
    assert t.pg.evaluate("B.spr.texture.key") == 'barricada-rachada'
    t.fechar()


def torre_vitoria(p, pasta):
    """Torre no chão com defensor de pé: XP, 100 moedas e o baú de ferro, sem avançar a história; volta ao mapa com as Ruínas abertas."""
    t = na_torre(p, pasta, moedas=7)
    esperar(t, "S.chamarDaTorre()")
    t.pg.evaluate("por(h.dwarf, 8, 3); S.sel = h.dwarf; S.ocupado = false; T.vida = T.max / 2; T.estrutura()")
    assert t.pg.evaluate("T.spr.texture.key") == 'torre-arco-rachada'
    t.pg.evaluate("T.vida = 1; acelerar(2); S.atacar(h.dwarf, T); 0")
    t.pg.wait_for_function("() => cena('Tatico').fim", timeout=9000)
    t.pg.wait_for_timeout(250)
    t.foto('t10-queda')
    t.cena('Resultado')
    j = t.dados()
    assert (j['etapa'], j['torre'], j['moedas'], j['xp'], 'luta' in j) == (8, 'caida', 107, todos(1170), False), j
    assert t.pg.evaluate("cena('Resultado').bau.fechado")
    t.pg.wait_for_timeout(1500)
    t.foto('t11-resultado')
    t.pg.evaluate("cena('Resultado').bau.abrir()")
    t.pg.wait_for_function("() => !cena('Resultado').bau.fechado", timeout=9000)
    t.pg.wait_for_timeout(900)
    t.clicar(640, 640)
    t.cena('Mapa')
    assert t.pg.evaluate("[cena('Mapa').torre, cena('Mapa').livre(566, 440)]") == [None, True]
    t.fechar()


def torre_nossa(p, pasta):
    """Nos restos ergue-se a nossa por 200; ela rende por dia, até três, e só paga uma vez; relógio atrasado não paga nem tira."""
    t = Tela(p, pasta, salvo_torre(torre='caida', moedas=150, mapa=[640, 640]))  # no caminho há um lugar da história, e nele não se entra
    tocar = lambda: (t.pg.evaluate("(() => { const m = cena('Mapa'); m.soltos = []; m.baus = []; acelerar(4); m.passeio.destino = { x: 680, y: 548 }; m.rumo = m.obra; })()"), t.pg.wait_for_function("() => cena('Mapa').camada", timeout=9000))
    ver = "(() => { const m = cena('Mapa'), b = m.camada.filter((o) => 'ligado' in o); return [b.map((o) => [o.list[1].text, o.ligado]), !!m.obra.sinal, m.obra.im.texture.key]; })()"
    t.ir('Mapa')
    tocar()
    assert t.pg.evaluate(ver) == [[['Reconstruir', False], ['Voltar', True]], False, 'torre-arco-caida']  # falta moeda
    t.clicar(800, 485, 300)
    assert t.pg.evaluate("cena('Mapa').camada") is None
    prog(t, "m.jogo.moedas = 500; m.salvar(); return 0;")
    tocar()
    t.pg.wait_for_timeout(200)
    t.foto('t2-reconstruir')
    t.clicar(800, 390, 300)
    j = t.dados()
    assert (j['torre'], j['moedas']) == ('nossa', 300) and t.pg.evaluate("cena('Mapa').camada") is None, j
    tocar()
    assert t.pg.evaluate(ver) == [[['Recolher', False], ['Voltar', True]], False, 'torre-nossa']  # só amanhã
    t.clicar(800, 485, 300)
    rende = lambda dias: prog(t, f"m.jogo.guarda = m.hoje() - ({dias}); return m.rendeTorre();")
    assert [rende(d) for d in (-5, 0, 1, 3, 40)] == [{'xp': x, 'moedas': m} for x, m in ((0, 0), (0, 0), (60, 30), (180, 90), (180, 90))]
    rende(2)
    t.pg.evaluate("cena('Mapa').verObra()")
    tocar()
    assert t.pg.evaluate(ver) == [[['Recolher', True], ['Voltar', True]], True, 'torre-nossa']
    t.foto('t3-recolher')
    antes = t.dados()
    t.clicar(800, 390, 300)
    j = t.dados()
    assert j['moedas'] - antes['moedas'] == 60 and all(j['xp'][c] - antes['xp'][c] == (120 if c in j['grupo'] else 0) for c in j['xp']), j['xp']
    assert prog(t, "return [m.recolherTorre(), m.erguerTorre()];") == [None, False] and not t.pg.evaluate("!!cena('Mapa').obra.sinal")
    t.foto('t4-nossa')
    lido = lambda guarda: prog(t, f"const d = JSON.parse(JSON.stringify(m.jogo)); d.guarda = {guarda}; const r = m.lerArquivo(JSON.stringify(d)); return [r.torre, m.hoje() - r.guarda];")
    assert [lido(x) for x in ('m.hoje() - 2', 'm.hoje() + 9', "'lixo'")] == [['nossa', 2], ['nossa', 0], ['nossa', 0]]
    # meia-noite do aparelho, e não a de Londres
    assert prog(t, "return m.hoje(new Date(2026, 11, 26, 0, 1)) - m.hoje(new Date(2026, 11, 25, 23, 59));") == 1
    t.fechar()


def torre_salvo(p, pasta):
    """Salvo de antes da torre nas Ruínas passa direto, com ela de pé."""
    for versao, etapa, esperado in ((4, 8, 'aberta'), (4, 7, 'de-pe'), (5, 8, 'de-pe')):
        t = Tela(p, pasta, salvo(versao=versao, etapa=etapa, xp=950 if versao == 4 else todos(950), brasas=1, fim2Contado=True))
        assert prog(t, "return m.jogo.torre;") == esperado, (versao, etapa)
        t.fechar()
    t = Tela(p, pasta, salvo(versao=4, etapa=8, xp=950, brasas=1, fim2Contado=True, mapa=[640, 640]))
    continuar_no_titulo(t, 'Mapa')
    assert t.pg.evaluate("[!!cena('Mapa').torre, cena('Mapa').livre(566, 440)]") == [True, True]
    assert prog(t, "m.jogo.torre = 'lixo'; return m.lerArquivo(JSON.stringify(m.jogo)).torre;") == 'de-pe'
    t.fechar()


def torre_retomar(p, pasta):
    """Fechar no meio e "Tentar de novo" voltam à torre."""
    t = na_torre(p, pasta, preparo=False)
    assert t.dados()['luta']['torre'] is True
    recarregar(t, 'Tatico')
    assert t.pg.evaluate("cena('Tatico').chefe.tex") == 'torre-arco'
    t.pg.evaluate("(() => { const s = cena('Tatico'); for (const u of s.vivos(true)) u.vivo = false; s.acabou(); })()")
    t.pg.wait_for_timeout(300)
    t.clicar(460, 430, 500)
    t.cena('Tatico')
    assert t.pg.evaluate("[cena('Tatico').chefe.tex, cena('Tatico').vivos(true).length]") == ['torre-arco', 4]
    t.fechar()


def torre_celular(p, pasta):
    """No celular deitado: a luta abre, anda-se pelo toque e a torre cabe na tela."""
    t = Tela(p, pasta, salvo_torre(), viewport={'width': 844, 'height': 390}, has_touch=True, is_mobile=True, device_scale_factor=2)
    t.pg.evaluate("(() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); jogo.scene.start('Tatico', { chefe: 'torre-arco' }); })()")
    t.cena('Tatico')
    t.pg.wait_for_timeout(600)

    def tocar(x, y):
        q = t.pg.evaluate("(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.x, r.y, r.width]; })()")
        t.pg.touchscreen.tap(q[0] + x * q[2] / 1280, q[1] + y * q[2] / 1280)
        t.pg.wait_for_timeout(300)
    tocar(*casa_a(2, 2))
    t.foto('t12-celular')
    tocar(*casa_a(3, 1))
    t.pg.wait_for_function("() => !cena('Tatico').ocupado", timeout=9000)
    assert t.pg.evaluate("(() => { const u = cena('Tatico').todos.find((o) => o.cls === 'warrior'); return [u.c, u.r]; })()") == [3, 1]
    assert t.pg.evaluate("(() => { const s = cena('Tatico'), b = s.chefe.spr.getBounds(), a = s.arqueiro.getBounds(); return b.right <= 1280 && a.top > 80; })()")
    t.fechar()


# ---- elites e runas ----
def com_runas(p, pasta, na_arma=(), etapa=1, **k):
    "Salvo formato 5 com o grupo na vila e, em `na_arma`, as pedras na arma dos quatro."
    armas = {'warrior': 'espada-aco', 'mage': 'cajado-cristal', 'rogue': 'arco-reforcado', 'dwarf': 'martelo-ferro'}
    veste = {c: {'arma': it(a, 'epico', **({'runas': list(na_arma)} if na_arma else {}))} for c, a in armas.items()}
    return Tela(p, pasta, salvo(**{**dict(versao=5, etapa=etapa, xp=todos(600), brasas=1, veste=veste, bolsa=[]), **k}))


def solta(t, grupo, elite=False, bando=False):
    if elite:
        t.pg.evaluate("sorteio.elite = () => 0; 0")
    t.pg.evaluate("for (const s of jogo.scene.getScenes(true)) s.scene.stop(); 0")
    t.pg.wait_for_timeout(100)
    t.pg.evaluate("""([g, bando]) => import('/js/dados.js').then((m) => { jogo.scene.start('Turnos', { solta: { ...m.lutaSolta(g), ...(bando && { bando: { cidade: 'ruinas', n: 0 } }) }, n: 0 }); })""", [grupo, bando])
    t.pg.wait_for_function("() => jogo.scene.isActive('Turnos') && cena('Turnos').bs?.[0].visible", timeout=12000)


def vez_de(t, cls):
    "Dá a vez ao herói, com o menu dele aberto e os monstros com vida de sobra."
    t.pg.evaluate("""(c) => { const s = cena('Turnos'); s.ativo = s.herois.find((h) => h.cls === c); s.ativo.cargas = s.ativo.cargasMax;
      s.inimigos.forEach((e) => { e.vida = e.max = 9999; }); s.menu(); }""", cls)


def elite_sorteio(p, pasta):
    "Só a luta solta do mapa sorteia elite; a contagem por região sobe na vitória, a da história inclusive, e zera quando ele surge."
    t = com_runas(p, pasta, elites={'0': 5, '1': 'x', '2': 99})
    assert t.pg.evaluate("import('/js/progresso.js').then((m) => m.jogo.elites)") == {'0': 5, '1': 0, '2': 5, '3': 0}
    r = t.pg.evaluate("""import('/js/progresso.js').then((m) => { sorteio.elite = () => 0.999; const l = { inimigos: ['goblin-scout'], xp: 1, solta: true };
      for (let i = 0; i < 2; i++) m.vencer(l); const solta = m.jogo.elites[1]; m.jogo.etapa = 4; m.vencer({ inimigos: ['goblin-scout'], xp: 1 });
      const historia = m.jogo.elites[1]; m.vencer({ ...l, inimigos: ['goblin-tormenta'] }); return [solta, historia, m.jogo.elites[1]]; })""")
    assert r == [2, 3, 3], r
    solta(t, ['green-slime', 'green-slime'], elite=True)
    assert t.pg.evaluate("cena('Turnos').inimigos.map((e) => e.tex)") == ['slime-geada', 'green-slime']
    d = t.dados()
    assert d['elites']['0'] == 0 and d['luta']['solta']['grupo'] == ['slime-geada', 'green-slime'], d['luta']
    t.foto('e1-elite-slime')
    t.pg.reload()  # recomeço: o mesmo elite, sem novo sorteio
    t.preparar()
    t.clicar(640, 440)
    t.pg.wait_for_function("() => jogo.scene.isActive('Turnos') && cena('Turnos').bs?.[0].visible", timeout=12000)
    assert t.pg.evaluate("cena('Turnos').inimigos.map((e) => e.tex)") == ['slime-geada', 'green-slime']
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.apagarLuta(); }); sorteio.elite = () => 0; 0")
    solta(t, ['skeleton-warrior', 'temple-guard'], bando=True)
    assert t.pg.evaluate("cena('Turnos').inimigos.map((e) => e.tex)") == ['skeleton-warrior', 'temple-guard']
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.apagarLuta(); m.jogo.etapa = 1; for (const s of jogo.scene.getScenes(true)) s.scene.stop(); setTimeout(() => jogo.scene.start('Turnos', {}), 80); }); 0")
    t.pg.wait_for_function("() => jogo.scene.isActive('Turnos') && cena('Turnos').bs?.[0].visible", timeout=12000)
    assert t.pg.evaluate("cena('Turnos').inimigos.some((e) => e.tex.includes('glacial') || e.tex.includes('geada'))") is False
    t.fechar()


def elite_luta(p, pasta):
    "O elite entra com os números dele, golpeia usando a pedra e usa as poses dele."
    t = com_runas(p, pasta, etapa=5)
    solta(t, ['goblin-scout', 'hopper-goblin'], elite=True)
    d = t.pg.evaluate("(() => { const s = cena('Turnos'), [e, o] = s.inimigos; return [e.tex, e.max, o.max, s.luta.xp]; })()")
    assert d == ['goblin-tormenta', 188, 65, 58], d
    t.pg.evaluate("(async () => { const s = cena('Turnos'), e = s.inimigos[0]; s.esconder(); e.golpe = { id: 'facada', alvo: s.herois[0] }; await s.executar(e, e.golpe); window.fim = 1; })(); 0")
    t.pg.wait_for_timeout(1100)
    t.foto('e2-elite-raio')
    t.pg.wait_for_function("() => window.fim", timeout=8000)
    assert t.pg.evaluate("cena('Turnos').herois.filter((h) => h.vida < h.max).length") == 2, 'o raio não saltou'
    # sangue cura o elite e gelo atrasa a vez do herói
    r = t.pg.evaluate("""(() => { const s = cena('Turnos'), e = s.inimigos[0], h = s.herois[0]; s.fila = [h, s.herois[1]];
      e.tex = 'slime-geada'; const acaso = Math.random; Math.random = () => acaso() * 0.19; s.runaDoElite(e, h, 40); Math.random = acaso; const gelo = s.fila.indexOf(h); e.tex = 'guarda-sangrento'; e.vida = 10; s.runaDoElite(e, h, 40); e.tex = 'goblin-tormenta'; return [gelo, e.vida]; })()""")
    assert r == [1, 16], r
    r = t.pg.evaluate("""import('/js/combate.js').then((c) => { const s = cena('Turnos'), e = s.inimigos[0]; c.posar(e, 'armar'); const pose = window.naPose(e, 'armar');
      e.vida = 1; c.ferir(s, e, 99); return [pose, e.vivo]; })""")
    assert r == [True, False], r
    t.pg.wait_for_timeout(500)
    t.foto('e3-elite-tomba')
    for grupo in (['blue-slime'], ['hopper-goblin'], ['skeleton-warrior'], ['temple-guard']):
        t.pg.evaluate("import('/js/progresso.js').then((m) => { m.apagarLuta(); }); 0")
        solta(t, grupo, elite=True)
        t.foto(f'e4-{grupo[0]}')
    t.fechar()


def elite_poses(p, pasta, grupo):
    "Cada pose do elite na escala do corpo parado, a mesma do monstro base: armando, batendo, levando dano e caído."
    t = com_runas(p, pasta)
    solta(t, grupo)
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.esconder(); s.avisos = () => {}; s.sinais.limpar(); s.inimigos.forEach((e) => { e.aviso.setVisible(false); e.rosto.setVisible(false); e.previsto?.setVisible(false); e.menores?.forEach((m) => { m.rosto.setVisible(false); m.dano.setVisible(false); }); }); })(); 0")
    medir = """([pose]) => import('/js/combate.js').then((c) => cena('Turnos').inimigos.map((e) => {
      const p = pose === 'armar' && e.tex === 'saltador-trovao' ? 'agachar' : pose === 'caido' && e.tex.startsWith('slime') ? 'dano' : pose;
      c.posar(e, p); return [window.naPose(e, p), Math.abs(e.spr.scaleY / e.esc - 1) < 0.08]; }))"""
    for pose in ('armar', 'bater', 'dano', 'caido'):
        if pose == 'caido':  # slime não tem pose de caído: achata
            t.pg.evaluate("cena('Turnos').inimigos.forEach((e) => { e.base = null; }); 0")
        r = t.pg.evaluate(medir, [pose])
        assert r == [[True, True]] * 3, (pose, r)
        t.pg.wait_for_timeout(250)
        t.foto(f'p-{grupo[0]}-{pose}')
    t.fechar()


def elite_missao(p, pasta):
    "Elite vencido conta como o monstro base em abates, fraquezas e missões, e dá moedas em triplo."
    t = com_runas(p, pasta, moedas=0, abates={'skeleton-warrior': 9}, missoes={'quadro': ['golpe', 'chao', 'baldes'], 'ativa': None, 'pessoas': {}})
    r = t.pg.evaluate("""Promise.all([import('/js/progresso.js'), import('/js/dados.js'), import('/js/missoes.js')]).then(([m, d, x]) => {
      const vistos = []; for (const def of Object.values(x.MISSOES)) { const f = def.conta; def.conta = (v) => { vistos.push(...v.inimigos); return f(v); }; }
      m.jogo.missoes.pessoas.horta = { p: {}, feita: false }; m.vencer({ inimigos: ['esqueleto-rubro'], xp: 5, solta: true });
      return [m.jogo.abates, m.jogo.moedas, [...new Set(vistos)], d.reveladas(m.jogo.abates, 'esqueleto-rubro').length, d.iconeDaParte('esqueleto-rubro', 'base')]; })""")
    assert r == [{'skeleton-warrior': 10}, 30, ['skeleton-warrior'], 1, 'base-skeleton-warrior'], r
    t.fechar()


def runa_queda(p, pasta):
    "A pedra do elite cai em 1 de cada 4, vai para a mochila com quantidade e aparece no resultado."
    t = com_runas(p, pasta)
    r = t.pg.evaluate("""import('/js/progresso.js').then((m) => { sorteio.pedra = () => 0.25; const a = m.vencer({ inimigos: ['slime-geada'], xp: 1, solta: true }).runa ?? null;
      sorteio.pedra = () => 0.24; m.vencer({ inimigos: ['slime-geada'], xp: 1, solta: true });
      const g = m.vencer({ inimigos: ['slime-geada'], xp: 1, solta: true }); window.ganho = g; return [a, g.runa, m.jogo.runas]; })""")
    assert r == [None, 'gelo', {'fogo': 0, 'raio': 0, 'gelo': 2, 'sangue': 0, 'luz': 0}], r
    t.pg.evaluate("for (const s of jogo.scene.getScenes(true)) s.scene.stop(); setTimeout(() => jogo.scene.start('Resultado', { ganho: { ...window.ganho, item: null, pocao: null, bau: null }, lugar: 0 }), 80); 0")
    t.cena('Resultado')
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate("cena('Resultado').children.list.some((o) => o.text === 'Gelo')")
    t.foto('r1-resultado')
    t.ir('Mochila')
    t.pg.wait_for_timeout(300)
    t.pg.evaluate("(() => { const s = cena('Mochila'); s.estado.foco = 'runa-gelo'; s.desenhar(); })(); 0")
    assert t.pg.evaluate("cena('Mochila').ficha.list.map((o) => o.text).filter(Boolean)") == ['Gelo', '20% de chance de atrasar o monstro']
    t.foto('r2-mochila')
    t.fechar()


def runa_encaixe(p, pasta):
    "No ferreiro: encaixar, tirar por 100 moedas e abrir encaixe por 400 e 800."
    t = com_runas(p, pasta, moedas=1500, runas={'fogo': 3, 'gelo': 1}, veste={'warrior': {'arma': it('espada-aco')}})
    t.pg.evaluate("jogo.scene.start('Loja', { quem: 'aprendiz' }); 0")
    t.cena('Loja')
    t.pg.wait_for_timeout(300)
    t.clicar(30 + 176 + 85, 42, 250)  # aba Runas
    tem = lambda x: t.pg.evaluate("x => cena('Loja').conteudo.list.some((o) => o.text === x)", x)
    assert tem('Encaixe vazio')
    t.foto('r3-vazio')
    t.clicar(1170, 652, 250)  # Encaixar
    d = t.dados()
    assert d['veste']['warrior']['arma']['runas'] == ['fogo'] and d['runas']['fogo'] == 2, d['veste']['warrior']
    assert tem('25% do dano nos outros monstros')
    t.clicar(835, 462, 250)  # Abrir o 2º (no meio)
    t.clicar(1170, 652, 250)
    t.clicar(1095, 462, 250)  # Abrir o 3º
    t.clicar(1170, 652, 250)
    d = t.dados()
    assert d['moedas'] == 300 and d['veste']['warrior']['arma'] == it('espada-aco', runas=['fogo'] * 3, abertos=2), (d['moedas'], d['veste']['warrior'])
    assert tem('Explosão') and tem('60% do dano nos outros monstros')
    t.foto('r4-tres')
    t.clicar(575, 478, 250)  # Tirar o primeiro
    d = t.dados()
    assert d['moedas'] == 200 and len(d['veste']['warrior']['arma']['runas']) == 2 and d['runas']['fogo'] == 1, d
    t.clicar(585, 652, 250)  # escolhe o Gelo
    t.clicar(1170, 652, 250)
    assert t.dados()['veste']['warrior']['arma']['runas'] == ['fogo', 'fogo', 'gelo']
    t.foto('r5-mista')
    t.pg.evaluate("for (const s of jogo.scene.getScenes(true)) s.scene.stop(); setTimeout(() => jogo.scene.start('Loja', { quem: 'ferreira' }), 80); 0")
    t.cena('Loja')
    t.pg.wait_for_timeout(300)
    t.clicar(443 + 372 + 90, 140, 250)
    assert tem('Explosão')
    t.foto('r6-ferreira')
    # com os cinco tipos guardados, o nome, o efeito e o botão do rodapé não se encostam, seja qual for a pedra escolhida
    t.pg.evaluate("import('/js/progresso.js').then((m) => { for (const k of Object.keys(m.jogo.runas)) m.jogo.runas[k] = 2; const s = cena('Loja'); s.estado.runas.runa = 'raio'; s.desenhar(); })")
    t.pg.wait_for_timeout(300)
    t.foto('r7-rodape')
    junto = t.pg.evaluate('''Promise.all([import('/js/runas.js')]).then(([m]) => { const s = cena('Loja'), ruins = [];
      for (const k of Object.keys(m.RUNAS)) { s.estado.runas.runa = k; s.desenhar();
        const c = s.conteudo.list.map((o) => [o, o.getBounds()]), nome = c.filter(([o]) => o.text === m.RUNAS[k].nome).pop()[1], ef = c.filter(([o]) => o.text === m.efeitoDaRuna(k)).pop()[1];
        const pedra = Math.max(...c.filter(([o, b]) => o.type === 'Container' && o.y === 652 && o.x < 900).map(([o]) => o.x + 37));
        if (nome.bottom > ef.y + 4 || ef.right > 1105 || ef.bottom > 696 || Math.min(nome.x, ef.x) < pedra) ruins.push([k, nome.bottom, ef.y, ef.right, ef.bottom, pedra]); }
      return ruins; })''')
    assert junto == [], junto
    t.fechar()


def runa_golpe(p, pasta):
    "No ataque comum em turnos, cada pedra faz o dela e a carga sobe; a adaga do Ladino não usa a pedra do arco."
    t = com_runas(p, pasta, na_arma=('fogo', 'raio', 'gelo'))
    solta(t, ['green-slime', 'blue-slime', 'green-slime'])
    vez_de(t, 'warrior')
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.herois.forEach((h) => { h.runico = null; }); window.acaso = Math.random; Math.random = () => window.acaso() * 0.19; s.fila = s.inimigos.slice(); s.agir(s.ativo, [s.inimigos[0]], ataquesDe('warrior')[0], 'cabeca'); })(); 0")
    t.pg.wait_for_function("() => cena('Turnos').inimigos.every((e) => e.vida < e.max)", timeout=8000)
    t.foto('r7-golpe')
    t.pg.evaluate("Math.random = window.acaso; 0")
    assert t.pg.evaluate("(() => { const s = cena('Turnos'); return s.fila.indexOf(s.inimigos[0]); })()") == 2, 'o gelo não atrasou'
    t.pg.wait_for_timeout(900)
    vez_de(t, 'rogue')
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.agir(s.ativo, [s.inimigos[0]], ataquesDe('rogue')[0], 'cabeca'); })(); 0")
    t.pg.wait_for_timeout(1800)
    assert t.pg.evaluate("cena('Turnos').inimigos.map((e) => e.vida < e.max)") == [True, False, False]
    t.fechar()


def soltar_na_tela(t, runas, cls, nome):
    "Carrega com três ataques comuns e solta o golpe rúnico pelo comando."
    t.pg.evaluate("""([r, c]) => import('/js/runas.js').then((m) => { const s = cena('Turnos'), h = s.herois.find((x) => x.cls === c);
      h.runas = r; h.runico = m.golpeRunico(r); h.carga = 3; })""", [runas, cls])
    vez_de(t, cls)
    antes = t.pg.evaluate("cena('Turnos').inimigos.map((e) => e.vida)")
    mp = t.pg.evaluate("cena('Turnos').ativo.mp")
    assert t.pg.evaluate("cena('Turnos').bRunico.list[2].text").endswith('3/3')
    t.comando('bRunico', 0)
    if nome in ('sangue', 'prisma'):
        t.monstro(1, 0)
    t.pg.wait_for_function("() => cena('Turnos').children.list.some((o) => o.texture?.key.startsWith('runico-'))", timeout=4000)
    t.pg.wait_for_timeout(120)
    t.foto(f'g-{nome}')
    t.pg.wait_for_function("(c) => { const s = cena('Turnos'), h = s.herois.find((x) => x.cls === c); return h.carga === 0 && s.bs[0].visible; }", arg=cls, timeout=9000)
    depois = t.pg.evaluate("cena('Turnos').inimigos.map((e) => e.vida)")
    assert t.pg.evaluate("(c) => cena('Turnos').herois.find((x) => x.cls === c).mp", cls) == mp
    return [a - d for a, d in zip(antes, depois)]


def runico_turnos(p, pasta, quais):
    "Os golpes rúnicos em turnos: o comando mostra a carga, acende com 3, gasta uma ação e nenhum MP."
    t = com_runas(p, pasta, na_arma=('fogo', 'fogo', 'fogo'))
    solta(t, ['green-slime', 'green-slime', 'green-slime'])
    vez_de(t, 'warrior')
    assert t.pg.evaluate("(() => { const b = cena('Turnos').bRunico; return [b.visible, b.list[2].text, b.ligado]; })()") == [True, 'Explosão 0/3', False]
    for n in (1, 2, 3):
        t.pg.evaluate("(() => { const s = cena('Turnos'); s.esconder(); s.agir(s.ativo, [s.inimigos[0]], ataquesDe('warrior')[0], 'cabeca'); })(); 0")
        t.pg.wait_for_function("(n) => cena('Turnos').herois[0].carga === n && cena('Turnos').bs[0].visible", arg=n, timeout=9000)
        vez_de(t, 'warrior')
    assert t.pg.evaluate("(() => { const b = cena('Turnos').bRunico; return [b.list[2].text, b.ligado]; })()") == ['Explosão 3/3', True]
    t.foto('g-menu')
    for runa in quais:
        pedras = ['fogo', 'raio', 'luz'] if runa == 'prisma' else [runa] * 3
        t.pg.evaluate("cena('Turnos').herois.forEach((h) => { h.vida = 20; }); 0")
        dano = soltar_na_tela(t, pedras, 'warrior', runa)
        if runa in ('sangue', 'prisma'):
            assert dano[0] == 0 and dano[1] > 0 and dano[2] == 0, (runa, dano)
        elif runa == 'raio':
            assert sum(dano) > 0, dano
        else:
            assert all(x > 0 for x in dano), (runa, dano)
        if runa == 'sangue':
            assert t.pg.evaluate("cena('Turnos').herois.every((h) => h.vida > 20)"), 'a vida não se dividiu'
        if runa == 'gelo':
            assert t.pg.evaluate("cena('Turnos').fila.slice(-3).every((u) => !u.heroi)")
    t.fechar()


def runico_tatico(p, pasta):
    "No chefe, o botão do golpe rúnico: em área sai na hora, em um só espera o toque; a carga não passa de uma luta para a outra."
    t = com_runas(p, pasta, na_arma=('gelo', 'gelo', 'gelo'), etapa=3)
    t.ir('Tatico')
    t.pg.wait_for_timeout(400)
    t.pg.evaluate("(() => { const s = cena('Tatico'), h = s.vivos(true)[0]; s.tocar(h.c, h.r); })(); 0")
    t.pg.wait_for_timeout(150)
    assert t.pg.evaluate("(() => { const b = cena('Tatico').bRunico; return [b.visible, b.list[1].text, b.ligado]; })()") == [True, 'Nevasca 0/3', False]
    t.pg.evaluate("cena('Tatico').sel.carga = 3; 0")
    t.pg.wait_for_timeout(150)
    t.foto('g-chefe-botao')
    antes = t.pg.evaluate("cena('Tatico').chefe.vida")
    t.clicar(370, 680, 250)
    t.foto('g-chefe-golpe')
    t.pg.wait_for_function("() => !cena('Tatico').ocupado", timeout=9000)
    assert t.pg.evaluate("(() => { const s = cena('Tatico'); return [s.chefe.vida, s.chefe.atrasado, s.sel.carga, s.sel.cargas]; })()")[0] < antes
    r = t.pg.evaluate("import('/js/runas.js').then((m) => { const s = cena('Tatico'), h = s.sel; h.runico = m.golpeRunico(['sangue', 'sangue', 'sangue']); h.carga = 3; s.mirarRunico(); return [s.mira.runico, s.alvos.length]; })")
    assert r == [True, 1], r
    t.pg.evaluate("(() => { const s = cena('Tatico'); s.tocar(s.chefe.c, s.chefe.r); })(); 0")
    t.pg.wait_for_function("() => !cena('Tatico').ocupado", timeout=9000)
    t.ir('Tatico')
    assert t.pg.evaluate("cena('Tatico').vivos(true).map((u) => u.carga)") == [0, 0, 0, 0]
    t.fechar()


def runa_salvo(p, pasta):
    "Pedras e encaixes passam pela conferência; salvo antigo abre sem nada disso."
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=70))
    ler = "(d) => import('/js/progresso.js').then((m) => { const j = m.lerArquivo(JSON.stringify(d)); return [j.runas, j.elites, j.veste.warrior.arma, j.bolsa]; })"
    zero = {'fogo': 0, 'raio': 0, 'gelo': 0, 'sangue': 0, 'luz': 0}
    assert t.pg.evaluate("import('/js/progresso.js').then((m) => [m.jogo.runas, m.jogo.elites])") == [zero, {'0': 0, '1': 0, '2': 0, '3': 0}]
    base = json.loads(salvo(versao=5, xp=todos(0), veste={'warrior': {'arma': it('espada-aco', runas=['fogo', 'x', 'raio'], abertos=0)}},
                            bolsa=[it('espadao', 'epico', runas=['gelo'] * 3, abertos=9), it('warrior-corpo-5', runas=['fogo'], abertos=2)]))
    r = t.pg.evaluate(ler, {**base, 'runas': {'fogo': 2, 'raio': -1, 'gelo': 500, 'agua': 3, 'luz': 'x'}})
    assert r == [{**zero, 'fogo': 2, 'raio': 1, 'gelo': 99}, {'0': 0, '1': 0, '2': 0, '3': 0}, it('espada-aco', runas=['fogo']),
                 [it('espadao', 'epico', runas=['gelo'] * 3), it('warrior-corpo-5')]], r
    t.fechar()


def runa_vender(p, pasta):
    "Vender a arma com pedra devolve as pedras à mochila."
    t = com_runas(p, pasta, moedas=0, bolsa=[it('espadao', 'epico', runas=['fogo', 'fogo', 'luz'])])
    r = t.pg.evaluate("import('/js/progresso.js').then((m) => [m.vender(m.jogo.bolsa[0]), m.jogo.runas, m.jogo.moedas, m.jogo.bolsa.length])")
    assert r == [True, {'fogo': 2, 'raio': 0, 'gelo': 0, 'sangue': 0, 'luz': 1}, 100, 0], r
    assert t.dados()['runas']['fogo'] == 2
    t.fechar()


def cova(p, pasta, cheio=False):
    """A Sacerdotisa na praça das Ruínas: só com a segunda brasa; pede, espera os dois passos, e entra na fila ou, com o grupo cheio, vai para a taverna."""
    abrir = "jogo.scene.start('Cidade', { cidade: 'ruinas' }); 0"
    NA_PRACA_ELA = "cena('Cidade').pontos.some((o) => o.quem === 'priestess')"
    t = Tela(p, pasta, salvo_08(brasas=1, etapa=12))
    t.pg.evaluate(abrir)
    t.cena('Cidade')
    assert not t.pg.evaluate(NA_PRACA_ELA)
    t.fechar()
    t = Tela(p, pasta, salvo_08(brasas=2, etapa=16, missoes={}, **({} if cheio else {'versao': 5, 'liberados': list(GRUPO), 'grupo': GRUPO[:3], 'xp': todos(1500)})))
    t.pg.evaluate(abrir)
    t.cena('Cidade')
    t.pg.wait_for_timeout(400)
    s = "const s = cena('Cidade'), o = s.pontos.find((q) => q.quem === 'priestess');"
    assert t.pg.evaluate(f"(() => {{ {s} return [s.livre(o.x, o.y), !!o.sinal]; }})()") == [True, True]
    t.pg.evaluate(f"(() => {{ {s} s.passeio.lider.spr.setPosition(o.x + 160, o.y + 40); }})()")
    t.pg.wait_for_timeout(900)
    t.foto(f'd-cova-praca-{int(cheio)}')
    fala = lambda q: (t.pg.evaluate("q => { acelerar(4); const s = cena('Cidade'); s.agir(s.pontos.find((o) => o.quem === q)); }", q), [f for _, f in ouvir_tudo(t)])[1]
    parado = lambda: t.pg.wait_for_function("() => !cena('Cidade').falando", timeout=8000)
    def loja(q):
        fala(q)
        t.cena('Loja')
        t.pg.evaluate(f"jogo.scene.stop('Loja'); {abrir}")
        t.cena('Cidade')
    assert fala('priestess')[0].startswith('Vocês que desceram')
    parado()
    assert fala('priestess')[0].startswith('Quero enterrá-lo') and len(t.dados()['missoes']['pessoas']) == 1
    parado()
    loja('coveira')
    assert fala('priestess')[0].startswith('Tinha. Me ensinou')
    parado()
    loja('boticaria')
    assert 'priestess' not in t.dados()['liberados']
    assert fala('priestess')[0].startswith('Fechei eu mesma')
    parado()
    j = t.dados()
    assert 'priestess' in j['liberados'] and ('priestess' in j['grupo']) == (not cheio) and j['missoes']['pessoas']['cova']['feita'], j['grupo']
    assert not t.pg.evaluate(NA_PRACA_ELA) and ('priestess' in t.pg.evaluate("cena('Cidade').passeio.seguindo.map((u) => u.cls)")) == (not cheio)
    t.pg.wait_for_timeout(700)
    t.foto(f'd-cova-fim-{int(cheio)}')
    t.pg.evaluate(abrir)
    t.cena('Cidade')
    assert not t.pg.evaluate(NA_PRACA_ELA)
    t.fechar()


# As missões das quatro cidades: quem pede, o título, os passos e o prêmio.
NOVAS = {'cerveja': ('capataz', ['taverneira'], 150, 90), 'subida': ('sineiro', [], 170, 90), 'fermento': ('padeiro', [], 140, 80),
         'chamada': ('porteiro', ['aprendiz', 'ferreira', 'fundidor', 'armeira', 'cuteleiro'], 120, 80)}
LOJAS_NOVAS = {'banca': ('capataz', 'sineiro', 'padeiro'), 'descanso': ('cervejeira', 'hospedeira', 'anfitria', 'cozinheira'),
               'pocoes': ('cristaleira', 'ervanaria', 'alquimista'), 'ferreiro': ('fundidor', 'armeira', 'cuteleiro')}


def pedir(t, quem):
    return prog(t, f"const x = m.missaoCom('{quem}'); if (x) return [x.id, x.tipo, m.tratar(x)]; return null;")


def missoes_cidades_conta(p, pasta):
    """Cada missão só aparece com duas brasas, conta só o que vale, anda na ordem e paga uma vez."""
    antigas = ('horta', 'aco', 'carga', 'ronda', 'pintinho', 'cova', 'ferramentas', 'sono', 'vermelho', 'derruba', 'tonico')  # já entregues: ninguém pede outra coisa no meio
    t = Tela(p, pasta, salvo_08(brasas=1, etapa=12, missoes={'pessoas': {k: {'p': {}, 'feita': True} for k in antigas}}, bandos={'ruinas': [0, 1, 2]}))
    vencer = lambda inimigos, solta=True, n=7, de_pe=True, **f: t.pg.evaluate(VENCER, [inimigos, solta, n, f, de_pe])['pessoas']
    donos = [q for q, *_ in NOVAS.values()]
    assert [pedir(t, q) for q in donos] == [None] * 4
    prog(t, "m.jogo.brasas = 2; return 0;")
    assert [pedir(t, q) for q in donos] == [[k, 'pede', None] for k in NOVAS] and [pedir(t, q) for q in donos] == [None] * 4
    g, h, a, e = 'goblin-scout', 'hopper-goblin', 'green-slime', 'skeleton-warrior'
    vencer([g], de_pe=False, n=7)  # o bando conta, a rodada não
    vencer([g, a], n=8, nucleo=2)
    vencer([e], n=11)
    v = vencer([g, h], solta=False, n=None, nucleo=4)
    assert {k: v[k]['p'] for k in NOVAS} == {'cerveja': {}, 'subida': {'bandos': [7]}, 'fermento': {'nucleo': 2}, 'chamada': {}}, v
    v = vencer([g, h], n=7, nucleo=9)  # as lutas contam antes do passo da Taverneira
    assert v['cerveja']['p'] == {'lutas': 1} and v['subida']['p'] == {'bandos': [7]} and v['fermento']['p'] == {'nucleo': 6}, v
    vencer([h], n=9)
    v = vencer([g], n=10)
    v = vencer([g], n=8)
    assert v['cerveja']['p'] == {'lutas': 2} and v['subida']['p'] == {'bandos': [7, 9, 10]}, v
    assert pedir(t, 'capataz') is None  # falta a Taverneira
    assert pedir(t, 'taverneira') == ['cerveja', 'passo', None] and pedir(t, 'taverneira') is None
    ordem = NOVAS['chamada'][1]
    for i, quem in enumerate(ordem):
        assert [pedir(t, q) for q in ordem[i + 1:]] == [None] * (4 - i) and pedir(t, 'porteiro') is None, quem
        assert pedir(t, quem) == ['chamada', 'passo', None]
    prog(t, "delete m.jogo.missoes.pessoas.aco; return 0;")
    assert pedir(t, 'aprendiz') == ['aco', 'pede', None]  # quem foi passo ainda pede a dele
    antes = t.dados()
    assert [pedir(t, q) for q in donos] == [[k, 'entrega', {'xp': x, 'moedas': m}] for k, (_, _, x, m) in NOVAS.items()]
    j = t.dados()
    assert j['moedas'] - antes['moedas'] == 340 and j['xp'] == {**antes['xp'], **{c: antes['xp'][c] + 580 for c in GRUPO}}, j['xp']
    assert [pedir(t, q) for q in donos] == [None] * 4 and t.dados()['moedas'] == j['moedas']
    t.fechar()


def missoes_cidades_textos(p, pasta):
    """Falas, textos e nomes iguais aos de cidades.md (quando o documento está na pasta); `depois` só com a forja da cidade acesa."""
    t = Tela(p, pasta, salvo_08(brasas=2, etapa=16))
    d = t.pg.evaluate("""Promise.all(['falas', 'missoes', 'cidades'].map((n) => import(`/js/${n}.js`))).then(([f, m, c]) => ({
      falas: ['mina', 'montanha', 'arcana', 'vulcao'].flatMap((k) => Object.keys(c.CIDADES[k].moradores).map((q) => [q, f.MORADORES[q].antes, f.MORADORES[q].depois,
        [0, 1, 2, 3, 4, 5, 6].map((b) => f.falaDe(q, b) === f.MORADORES[q].depois), c.CIDADES[k].forja.brasa])),
      velhas: [0, 1, 2].map((b) => [f.falaDe('anciao', b), f.falaDe('coveira', b)]),
      missoes: Object.fromEntries(['cerveja', 'subida', 'fermento', 'chamada'].map((k) => [k, m.MISSOES[k]])) }))""")
    assert len(d['falas']) == 14
    for q, antes, depois, quando, brasa in d['falas']:
        assert quando == [b >= brasa for b in range(7)], (q, quando)
    assert d['velhas'][0][0].startswith('A colheita') and d['velhas'][1][0].startswith('A forja acordou') and d['velhas'][2][0].startswith('Duas brasas') and d['velhas'][2][1].startswith('Alguém fechou')
    linhas = [f for m in d['missoes'].values() for lista in (m['pede'], m['entrega'], *[x for _, x in m.get('passos', [])]) for _, f in lista]
    assert [f for f in linhas if len(f) > 90] == []
    doc = next((c for c in (JOGO.parent / 'cidades.md', JOGO.parent.parent / 'rpg' / 'cidades.md') if c.exists() and 'quatro cidades abertas' in c.read_text()), None)
    if doc:
        texto_doc = doc.read_text().split('## As quatro cidades abertas para visita')[1]
        for q, antes, depois, *_ in d['falas']:
            assert f'| {antes} | {depois} |' in texto_doc, q
        for k, m in d['missoes'].items():
            assert f'**`{k}`, "{m["nome"]}"**' in texto_doc and f'**+{m["xp"]} XP, +{m["moedas"]} moedas.**' in texto_doc, k
        # as falas de missão, na ordem e só elas: tudo o que vem entre aspas nas linhas de Pede, Entrega e de cada passo
        citadas = [f for l in texto_doc.split('### Conta')[0].splitlines() if re.match(r'- (Pede|Entrega|Taverneira|Aprendiz|Ferreira|Fundidor|Armeira|Cuteleiro):', l) for f in re.findall(r'"([^"]+)"', l)]
        assert sorted(citadas) == sorted(linhas), set(citadas) ^ set(linhas)
    t.fechar()
    return 'conferido com o documento' if doc else 'sem o documento'


def missoes_cidades_conversa(p, pasta):
    """Na Mina e na Vila: o pedido com a fala do Anão, o passo da Taverneira e a entrega com o prêmio no saldo."""
    t = Tela(p, pasta, salvo_08(brasas=2, etapa=16, ouvidas=list(REVELADO), missoes=SEM_MISSOES))
    ir = lambda c: (t.pg.evaluate("c => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); setTimeout(() => jogo.scene.start('Cidade', { cidade: c }), 80); }", c), t.cena('Cidade'))
    fala = lambda q: (t.pg.evaluate("q => { acelerar(4); const s = cena('Cidade'); s.agir(s.pontos.find((o) => o.quem === q)); }", q), [f for _, f in ouvir_tudo(t)])[1]
    ir('mina')
    assert len(fala('capataz')) == 3
    t.cena('Loja')
    ir('vila')
    assert fala('taverneira')[0].startswith('Um barril?')
    t.cena('Loja')
    prog(t, "m.jogo.missoes.pessoas.cerveja.p.lutas = 2; m.salvar(); return 0;")
    ir('mina')
    antes = t.dados()
    assert fala('capataz')[0].startswith('Chegou inteiro')
    t.cena('Loja')
    assert t.dados()['moedas'] - antes['moedas'] == 90 and t.dados()['missoes']['pessoas']['cerveja']['feita']
    t.fechar()


def missoes_cidades_celular(p, pasta):
    """No celular deitado: a fala mais longa no balão e a coluna das missões em curso com todas as novas."""
    novas = {k: {'p': {}, 'feita': False} for k in NOVAS}
    t = Tela(p, pasta, salvo_08(brasas=2, etapa=16, missoes={'quadro': ['golpe', 'chao', 'baldes'], 'ativa': {'id': 'golpe', 'p': {}}, 'pessoas': novas}), **CELULAR)
    t.pg.evaluate("jogo.scene.start('Cidade', { cidade: 'mina' }); 0")
    t.cena('Cidade')
    t.pg.wait_for_timeout(500)
    t.foto('mc-em-curso')
    # toda missão diz quem pediu e em que cidade, inclusive as das listas e a da Sacerdotisa, que não é moradora
    donos = t.pg.evaluate("""Promise.all(['missoes', 'progresso', 'pecas'].map((n) => import(`/js/${n}.js`))).then(([m, g, p]) => {
      const s = cena('Cidade'), v = g.jogo.missoes, ver = () => g.emCurso().map((x) => { const l = p.acompanhar(s, [x]), r = l[1].text; l.forEach((o) => o.destroy()); return r; }), r = {};
      v.ativa = null;
      for (const id of Object.keys(m.MISSOES)) { v.pessoas = { [id]: { p: {}, feita: false } }; [r[id]] = ver(); }
      v.pessoas = {};
      for (const id of ['baldes', 'rubro']) { g.listaDe(m.cidadeDaLista(id)).ativa = { id, p: {} }; r[id] = ver().at(-1); }
      return r; })""")
    assert all(', ' in x for x in donos.values()), donos
    esperado = {'horta': 'Camponês, Vila', 'cova': 'Sacerdotisa, Ruínas', 'cerveja': 'Capataz, Mina', 'subida': 'Sineiro, Montanha', 'fermento': 'Padeiro, Cidade Arcana',
                'chamada': 'Porteiro, Vulcão', 'baldes': 'Taverneira, Vila', 'rubro': 'Estalajadeiro, Ruínas'}
    assert {k: donos[k] for k in esperado} == esperado, donos
    longa = t.pg.evaluate("import('/js/missoes.js').then((m) => { const f = ['cerveja', 'subida', 'fermento', 'chamada'].flatMap((k) => [...m.MISSOES[k].pede, ...m.MISSOES[k].entrega]).sort((a, b) => b[1].length - a[1].length)[0]; cena('Cidade').scene.launch('Dialogo', { chave: [f], fim: () => {} }); jogo.scene.bringToTop('Dialogo'); return f[1]; })")
    t.cena('Dialogo')
    t.pg.wait_for_timeout(2500)
    t.foto('mc-fala-longa')
    t.fechar()
    return longa


def lojas_cidades(p, pasta):
    """Cada banca vende os níveis da cidade, são independentes e voltam do salvo; descanso, poção e ferreiro."""
    t = Tela(p, pasta, salvo_08(brasas=2, etapa=16, moedas=5000, vida={'warrior': 10}))
    r = t.pg.evaluate("""Promise.all([import('/js/itens.js'), import('/js/progresso.js'), import('/js/cidades.js')]).then(([i, m, c]) => {
      const nomes = ['mina', 'montanha', 'arcana'], ate = { mina: 15, montanha: 20, arcana: 25 }, naFaixa = nomes.every((n) => Array.from({ length: 200 }, () => i.sortearBanca(n)).flat().every((x) => i.ITENS[x.id].n >= 10 && i.ITENS[x.id].n <= ate[n] && !i.ITENS[x.id].deLoja));
      const b = nomes.map((n) => m.abrirBanca(n)), tam = b.map((x) => x.length), comprou = m.comprarPeca(b[0][0], 'mina'), alheia = m.comprarPeca(b[1][0], 'arcana');
      m.jogo.bancaArcana.resta = 2; m.salvar();
      return [naFaixa, tam, comprou, alheia, [...nomes.map((n) => m.abrirBanca(n).length), m.jogo.banca.itens.length, m.jogo.bancaRuinas.itens.length],
        ['fundidor', 'armeira', 'cuteleiro'].map((q) => c.lojaAberta(q, 2)), JSON.stringify([m.jogo.bancaMina, m.jogo.bancaMontanha, m.jogo.bancaArcana]) === JSON.stringify((({ bancaMina: x, bancaMontanha: y, bancaArcana: z }) => [x, y, z])(m.lerSalvo()))]; })""")
    assert r == [True, [6, 6, 6], True, False, [5, 6, 6, 0, 0], [False] * 3, True], r
    # a vitória conta para todas, e a que zera renova ao abrir
    assert prog(t, "m.vencer({ xp: 0, solta: true, inimigos: ['green-slime'] }, { herois: [] }); m.vencer({ xp: 0, solta: true, inimigos: ['green-slime'] }, { herois: [] }); return [m.jogo.bancaMina.resta, m.jogo.bancaArcana.resta, m.abrirBanca('arcana').length, m.jogo.bancaArcana.resta];") == [3, 0, 6, 5]
    abrir = lambda q: (t.pg.evaluate("q => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); setTimeout(() => jogo.scene.start('Loja', { quem: q }), 80); }", q), t.cena('Loja'), t.pg.wait_for_timeout(300))
    abrir('cervejeira')
    assert not t.pg.evaluate("cena('Loja').conteudo.list.some((o) => o.list?.some((x) => x.text === 'Lista de Missões'))")
    antes = t.dados()['moedas']
    t.clicar(835, 625, 250)
    assert t.dados()['vida'] == {} and t.dados()['moedas'] < antes
    abrir('cristaleira')
    antes = t.dados()
    t.clicar(1110, 160, 250)
    assert sum(t.dados()['pocoes'].values()) == sum(antes['pocoes'].values()) + 1 and t.dados()['moedas'] < antes['moedas']
    for q in LOJAS_NOVAS['ferreiro']:
        t.pg.evaluate("for (const s of jogo.scene.getScenes(true)) s.scene.stop(); 0")
        t.pg.wait_for_timeout(80)
        t.pg.evaluate("q => { jogo.scene.start('Cidade', { cidade: { fundidor: 'mina', armeira: 'montanha', cuteleiro: 'arcana' }[q] }); }", q)
        t.cena('Cidade')
        t.pg.evaluate("q => { acelerar(4); const s = cena('Cidade'); s.agir(s.pontos.find((o) => o.quem === q)); }", q)
        assert len(ouvir_tudo(t)) == 1
        t.pg.wait_for_function("() => !cena('Cidade').falando && !jogo.scene.isActive('Loja')", timeout=5000)
    t.fechar()


def lojas_cidades_salvo(p, pasta):
    """Jogo de antes abre com as bancas novas vazias; banca adulterada é limpa."""
    t = Tela(p, pasta, salvo_08())
    j = prog(t, "return JSON.parse(JSON.stringify(m.jogo));")
    assert [j[k] for k in ('bancaMina', 'bancaMontanha', 'bancaArcana')] == [{'itens': [], 'resta': 0}] * 3
    t.fechar()
    t = Tela(p, pasta, salvo_08(bancaMina={'itens': [{'id': 'x', 'r': 'raro'}, {'id': 'mage-escudo-10', 'r': 'lendario'}, {'id': 'mage-escudo-10', 'r': 'raro'}], 'resta': 99},
                                bancaMontanha='oi', bancaArcana={'itens': 7, 'resta': -1},
                                missoes={'pessoas': {'subida': {'p': {'bandos': [1, 1, 'a', 500, 2, 3, 4]}}, 'chamada': {'p': {'passo': 40}, 'feita': 'sim'}, 'cerveja': 3}}))
    j = prog(t, "return JSON.parse(JSON.stringify(m.jogo));")
    assert j['bancaMina'] == {'itens': [{'id': 'mage-escudo-10', 'r': 'raro'}], 'resta': 0} and j['bancaMontanha'] == j['bancaArcana'] == {'itens': [], 'resta': 0}, j
    assert j['missoes']['pessoas'] == {'subida': {'p': {'bandos': [1, 2, 3]}, 'feita': False}, 'chamada': {'p': {'passo': 5}, 'feita': False}}, j['missoes']


# ---- as quatro cidades no mapa, abertas depois da segunda brasa ----
# nome: onde fica o desenho no mapa e onde o grupo espera, por perto
QUATRO = {'mina': ((1711, 330), (1600, 345)), 'montanha': ((2987, 420), (2860, 400)), 'arcana': ((3045, 1050), (2930, 1060)), 'vulcao': ((1812, 960), (1800, 830))}


def salvo_cidades(etapa=16, **k):
    return salvo(**{'versao': 5, 'etapa': etapa, 'brasas': 2 if etapa >= 16 else 1, 'xp': todos(3000), 'torre': 'aberta', 'mapaLargo': True, 'mapa': None,
                    'fim2Contado': True, 'fim3Contado': etapa >= 12, 'fim4Contado': etapa >= 16, **k})


def mapa_cidades_fechadas(p, pasta):
    """Na etapa 15 a Mina, a Montanha, a Cidade Arcana e o Vulcão seguem cobertos: não se entra nem se anda lá."""
    t = Tela(p, pasta, salvo_cidades(15, mapa=[1000, 400]))
    t.ir('Mapa')
    t.pg.wait_for_timeout(500)
    d = t.pg.evaluate("""(q) => { const m = cena('Mapa'); return { livre: q.map(([x, y]) => m.livre(x, y)), paradas: m.paradas.filter((o) => o.cidade).map((o) => o.cidade),
      veus: m.children.list.map((o) => o.texture?.key).filter((k) => k?.startsWith('veu-')).sort(),
      tom: ['mina', 'montanha', 'arcana', 'vulcao'].map((r) => m.children.list.find((o) => o.texture?.key === `cidade-mapa-${r}`).tintTopLeft) }; }""", [c for c, _ in QUATRO.values()])
    assert d == {'livre': [False] * 4, 'paradas': ['ruinas'], 'veus': ['veu-arcana', 'veu-mina', 'veu-montanha', 'veu-vulcao'], 'tom': [0x77748a] * 4}, d
    t.foto('m0-fechado')
    # nem mandando andar para lá se entra: o grupo para na divisa, e tocar no desenho apagado não abre nada
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.soltos = []; m.baus = []; acelerar(4); m.passeio.destino = { x: 1711, y: 330 }; })()")
    t.pg.wait_for_timeout(2000)
    assert t.pg.evaluate("[cena('Mapa').passeio.x < 1150, ativa('Cidade')]") == [True, False]
    t.fechar()


def mapa_cidades_caminho(p, pasta):
    """Na etapa 16 há caminho a pé da Vila até cada uma das quatro cidades, todo em chão livre."""
    t = Tela(p, pasta, salvo_cidades(mapa=[392, 1150]))
    t.ir('Mapa')
    d = t.pg.evaluate("""(q) => import('/js/rota.js').then(({ caminho }) => { const m = cena('Mapa'); return q.map((ate) => {
      const de = [392, 1150], pontos = [{ x: de[0], y: de[1] }, ...caminho(m.estradas, de, ate, m.livre)], fora = [];
      for (let i = 1; i < pontos.length; i++) { const a = pontos[i - 1], b = pontos[i], n = Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) / 3) || 1;
        for (let k = 0; k <= n; k++) { const x = a.x + (b.x - a.x) * k / n, y = a.y + (b.y - a.y) * k / n; if (!m.livre(x, y)) fora.push([Math.round(x), Math.round(y)]); } }
      return [pontos.length > 3, fora.slice(0, 3)]; }); })""", [list(c) for c, _ in QUATRO.values()])
    assert d == [[True, []]] * 4, d
    assert t.pg.evaluate("[cena('Mapa').objetivo().i, cena('Mapa').seta.visible]") == [16, True]  # a história segue na primeira luta da Mina
    t.fechar()


def mapa_cidades_toque(p, pasta, nome):
    """Tocar no desenho da cidade, com o grupo por perto, entra nela; o botão Mapa devolve para junto do desenho."""
    (x, y), perto = QUATRO[nome]
    t = Tela(p, pasta, salvo_cidades(mapa=list(perto)))
    t.ir('Mapa')
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.soltos = []; acelerar(2); })()")
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate("r => cena('Mapa').children.list.find((o) => o.texture?.key === `cidade-mapa-${r}`).tintTopLeft", nome) == 0xffffff
    t.foto(f'm1-{nome}')
    t.clicar(*t.pg.evaluate("([x, y]) => { const c = cena('Mapa').cameras.main.worldView; return [x - c.x, y - c.y]; }", [x, y]), 30)
    t.cena('Cidade', 6000)
    assert t.pg.evaluate("cena('Cidade').qual") == nome
    t.pg.evaluate("acelerar(1)")
    t.pg.wait_for_timeout(400)
    t.clicar(960, 50)
    t.cena('Mapa')
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate("([x, y]) => [Math.hypot(cena('Mapa').passeio.x - x, cena('Mapa').passeio.y - y) < 60, ativa('Mapa')]", [x, y]) == [True, True], nome
    t.fechar()


def mapa_cidades_salvo(p, pasta, versao):
    """Salvo de antes desta versão, já na etapa 16: abre o mapa sem erro, onde o grupo estava, com as quatro abertas."""
    t = Tela(p, pasta, salvo_cidades(versao=versao, mapa=[566, 520]))
    continuar_no_titulo(t, 'Mapa')
    assert t.pg.evaluate("[cena('Mapa').passeio.x, cena('Mapa').passeio.y, cena('Mapa').paradas.filter((o) => o.cidade).map((o) => o.cidade)]") == [566, 520, ['ruinas', *QUATRO]]
    t.fechar()


def mapa_cidades_fotos(p, pasta, linha):
    """Fotos do mapa aberto em pedaços, sem os botões: os nomes, os desenhos das cidades e as divisas."""
    t = Tela(p, pasta, salvo_cidades(mapa=[1000, 400]))
    t.ir('Mapa')
    t.pg.wait_for_timeout(900)  # o clarear da entrada
    t.pg.evaluate("""(() => { const m = cena('Mapa'); m.soltos.forEach((s) => s.u.spr.setVisible(false)); m.children.list.filter((o) => o.scrollFactorX === 0).forEach((o) => o.setVisible(false));
      m.scene.pause(); m.cameras.main.stopFollow(); m.cameras.main.setZoom(0.68); })()""")
    for col, x in enumerate((941, 1856, 2771)):
        t.pg.evaluate("([x, y]) => { cena('Mapa').cameras.main.centerOn(x, y); }", [x, (530, 910)[linha]])
        t.pg.wait_for_timeout(250)
        t.foto(f'm2-mapa-{linha}{col}')
    t.fechar()


# ---- emboscada e monstros mais agressivos ----
# Começa uma luta solta de dentro da página; `emb` é a emboscada. Para tudo antes, como em `ir`.
def emboscada(t, grupo, emb=True, regiao=None):
    t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
    t.pg.wait_for_timeout(80)
    t.pg.evaluate("async ([g, emb, regiao]) => { const d = await import('/js/dados.js'); jogo.scene.start('Turnos', { solta: { ...d.lutaSolta(g, regiao ?? undefined), ...(emb && { emboscada: true }) } }); }", [grupo, emb, regiao])
    t.cena('Turnos')


# nomes e níveis que saem da tela ou passam por cima dos de outro; 6 px são a folga em branco da letra
NOMES_RUINS = """(() => { const s = cena('Turnos'), v = s.cameras.main.worldView, r = s.todos.flatMap((u) => [u.rotulo, u.nv].filter((o) => o?.visible).map((o) => [o.text, o.getBounds(), u])), out = [];
  r.forEach(([a, p, u], i) => { if (p.x < v.x || p.right > v.right) out.push([a, 'fora']); r.slice(i + 1).forEach(([b, q, w]) => { if (w !== u && p.x < q.right && q.x < p.right && p.y + 6 < q.bottom && q.y + 6 < p.bottom) out.push([a, b]); }); });
  return out; })()"""
QUATRO_OSSOS = ['temple-guard', 'skeleton-warrior', 'temple-guard', 'skeleton-warrior']
GRITO = "cena('Turnos').children.list.filter((o) => o.type === 'Text' && o.text === 'Emboscada!').length"
# anota quem age, em vez de agir
SO_ANOTAR = """(() => { const s = window.S = cena('Turnos'); window.vezes = []; acelerar(3); const passar = (u) => { vezes.push([u.heroi ? 'h' : 'm', s.todos.indexOf(u)]); if (vezes.length === 1) window.faixa = s.proximasVezes().slice(0, 7).map((v) => (v.heroi ? 'h' : 'm'));
  if (vezes.length < 24) s.time.delayedCall(10, () => s.proximo()); }; s.vezDoHeroi = passar; s.vezDoInimigo = passar; })()"""


def emboscada_ordem(p, pasta):
    """Na primeira rodada todos os monstros agem antes de todos os heróis, e a faixa mostra; depois volta a velocidade."""
    t = Tela(p, pasta, salvo(versao=4, etapa=2, xp=130))
    for n, emb in ((4, True), (2, True), (3, False)):
        emboscada(t, ['green-slime', 'blue-slime', 'green-slime', 'blue-slime'][:n], emb)
        t.pg.evaluate(SO_ANOTAR)
        t.pg.wait_for_function('() => window.vezes.length === 24', timeout=9000)
        vezes, faixa = t.pg.evaluate('[vezes, faixa]')
        lados = [v[0] for v in vezes[:n + 4]]
        por_velocidade = t.pg.evaluate("S.porVelocidade().map((u) => S.todos.indexOf(u))")
        segunda, terceira = [v[1] for v in vezes[n + 4:2 * n + 8]], [v[1] for v in vezes[2 * n + 8:3 * n + 12]]
        assert segunda == por_velocidade and terceira == por_velocidade, (segunda, terceira, por_velocidade)
        if emb:
            assert lados == ['m'] * n + ['h'] * 4 and faixa[:n + 4] == (['m'] * n + ['h'] * 4)[:7], (lados, faixa)
            assert [v[1] for v in vezes[:n]] == [i for i in por_velocidade if i >= 4], 'entre os monstros, por velocidade'
        else:
            assert [v[1] for v in vezes[:n + 4]] == por_velocidade, (vezes[:n + 4], por_velocidade)
    t.fechar()


def emboscada_aviso(p, pasta):
    """"Emboscada!" aparece quando a luta começa e some; encostando num monstro visível não há nem aviso nem vez trocada."""
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=60))
    emboscada(t, ['green-slime', 'blue-slime', 'green-slime'])
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate(GRITO) == 1 and not t.pg.evaluate("!!cena('Turnos').ativo"), 'o primeiro golpe não espera o aviso'
    t.foto('emb-aviso')
    t.pg.wait_for_function(f'() => {GRITO} === 0', timeout=2500)
    t.ir('Mapa')
    t.pg.wait_for_timeout(300)
    t.pg.evaluate("(() => { const m = cena('Mapa'), s = m.soltos.find((q) => !m.trava.includes(q)); Object.assign(m.passeio, { x: s.x, y: s.y }); })()")
    t.cena('Turnos')
    assert t.pg.evaluate(GRITO) == 0 and t.pg.evaluate("cena('Turnos').emboscada") is False and 'emboscada' not in t.dados()['luta']['solta']
    t.fechar()


def emboscada_sorteio(p, pasta):
    """A folga de 30 s andando, a chance constante depois dela, de 2 a 4 monstros da região, e nada antes da primeira vitória."""
    t = Tela(p, pasta, salvo(versao=4, etapa=0))
    r = t.pg.evaluate("""(async () => { const P = await import('/js/progresso.js'), out = {};
      sorteio.emboscada = () => 0; sorteio.bando = () => 0;
      out.semVitoria = [P.emboscar(40000, 'vila'), P.emboscar(40000, 'vila')];
      P.jogo.abates = { 'green-slime': 1 };
      out.folga = [P.emboscar(29950, 'vila'), P.emboscar(50, 'vila')]; // até os 30 s certos, nada
      out.passou = P.emboscar(50, 'vila');
      P.fotografarLuta(null); P.apagarLuta(); // uma luta zera a folga
      P.jogo.abates = {}; P.jogo.etapa = 1;
      out.depois = [P.emboscar(30000, 'vila'), !!P.emboscar(50, 'vila')];
      const chance = 1 - Math.exp(-50 / 10000); // passada a folga, por quadro de 50 ms
      sorteio.emboscada = () => chance * 1.001; out.acima = P.emboscar(50, 'vila');
      sorteio.emboscada = () => chance * 0.999; out.abaixo = !!P.emboscar(50, 'vila');
      sorteio.emboscada = () => 0;
      const cheio = (xp) => { for (const c of Object.keys(P.jogo.xp)) P.jogo.xp[c] = xp; sorteio.bando = () => 0.999; return P.emboscar(50, 'vila').length; };
      out.cheio = [cheio(1949), cheio(1950)]; // o quarto monstro só a partir do nível 8
      for (const regiao of ['vila', 'floresta', 'ruinas', 'mina', 'montanha', 'arcana', 'vulcao']) out[regiao] = [0, 0.999].map((v) => { sorteio.bando = () => v; return P.emboscar(50, regiao); });
      let i = 0; sorteio.bando = () => [0.4, 0, 0.9, 0.1][i++]; out.misto = P.emboscar(50, 'ruinas');
      return out; })()""")
    assert r['semVitoria'] == [None, None] and r['folga'] == [None, None] and len(r['passou']) == 2, r
    assert r['cheio'] == [3, 4], r['cheio']
    assert r['depois'] == [None, True] and r['acima'] is None and r['abaixo'] is True, r
    ossos = ['skeleton-warrior', 'temple-guard']
    for regiao, especies in (('vila', ['green-slime', 'blue-slime']), ('floresta', ['goblin-scout', 'hopper-goblin']), ('mina', ['orc-warrior', 'moss-golem']), ('ruinas', ossos), *((q, list(dict.fromkeys(NOVOS[q]))) for q in NOVOS)):
        assert r[regiao] == [[especies[0]] * 2, [especies[1]] * 4], (regiao, r[regiao])
    assert r['misto'] == ['skeleton-warrior', 'temple-guard', 'skeleton-warrior'], r['misto']
    t.fechar()


# o grupo vai e volta no lugar, sem sair de perto
PASSEAR = "(() => { const m = cena('Mapa'), x0 = m.passeio.x; window.ida = 1; window.anda = setInterval(() => { if (!ativa('Mapa') || m.saindo) return; if (Math.abs(m.passeio.x - x0) > 40) ida = m.passeio.x > x0 ? -1 : 1; m.passeio.destino = { x: x0 + ida * 60, y: m.passeio.y }; }, 30); })()"
SEM_SOLTOS = "(() => { const m = cena('Mapa'); m.soltos.forEach((s) => s.u.spr.destroy()); m.soltos = []; m.baus = []; m.paradas = []; })()"
PERTO_DE_PEGAR = "import('/js/progresso.js').then((m) => { m.fotografarLuta(null); m.apagarLuta(); sorteio.emboscada = () => 1; m.emboscar(31000, 'vila'); sorteio.emboscada = () => 0; })"


def emboscada_mapa(p, pasta):
    """No mapa: só conta andando; parado, com baú aberto ou saindo para outra tela não há emboscada."""
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=60, mapa=[500, 1100]))
    t.ir('Mapa')
    t.pg.wait_for_timeout(300)
    t.pg.evaluate(SEM_SOLTOS)
    t.pg.evaluate(PERTO_DE_PEGAR)
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate("ativa('Mapa') && !cena('Mapa').saindo"), 'pegou o grupo parado'
    t.pg.evaluate("cena('Mapa').camada = []; 0")
    t.pg.evaluate(PASSEAR)
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate("ativa('Mapa') && !cena('Mapa').saindo"), 'pegou com o baú aberto'
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.camada = null; m.sair('Mochila', { de: 'Mapa' }); })()")
    t.cena('Mochila')
    assert 'luta' not in t.dados()
    t.pg.evaluate("clearInterval(window.anda); sorteio.emboscada = () => 1; 0")
    t.ir('Mapa')
    t.pg.wait_for_timeout(300)
    t.pg.evaluate(SEM_SOLTOS)
    t.pg.evaluate(PERTO_DE_PEGAR)
    t.pg.evaluate(PASSEAR)
    t.cena('Turnos', 6000)
    s = t.pg.evaluate("[cena('Turnos').inimigos.map((u) => u.tex), cena('Turnos').volta.solta.emboscada, cena('Turnos').lugar, !!cena('Turnos').extras]")
    assert len(s[0]) >= 2 and all(x.endswith('slime') or x.startswith('slime') for x in s[0]) and s[1:] == [True, 1, True], s
    foto = t.dados()['luta']['solta']
    assert foto == {'emboscada': True, 'daRegiao': 'vila', 'grupo': s[0]} and t.dados()['mapa'] and t.dados()['mapa'] != [500, 1100], (foto, t.dados()['mapa'])
    t.fechar()


def emboscada_regioes(p, pasta):
    """A região é a de onde o grupo está no mapa."""
    t = Tela(p, pasta, salvo_cidades(mapa=[1000, 400]))
    t.ir('Mapa')
    pontos = {'vila': [500, 1100], 'floresta': [600, 700], 'ruinas': [566, 300], 'mina': [1711, 330], 'montanha': [2987, 420], 'arcana': [3045, 1050], 'vulcao': [1812, 960]}
    r = t.pg.evaluate("(p) => Object.values(p).map(([x, y]) => cena('Mapa').abertas.find((q) => q.terra.contains(x, y))?.id)", pontos)
    assert r == list(pontos), r
    t.pg.evaluate("sorteio.bando = () => 0; 0")
    t.pg.evaluate(PERTO_DE_PEGAR)
    t.pg.evaluate("(() => { const m = cena('Mapa'); Object.assign(m.passeio, { x: 600, y: 700 }); m.tentarEmboscada(16); })()")
    t.cena('Turnos')
    assert t.pg.evaluate("cena('Turnos').inimigos.map((u) => u.tex)") == ['goblin-scout'] * 2
    t.fechar()


def emboscada_retomar(p, pasta):
    """Fechar o jogo no meio da emboscada volta para a mesma luta, com os mesmos quatro, e os monstros de novo na frente."""
    t = Tela(p, pasta, salvo(versao=4, etapa=2, xp=130))
    grupo = ['green-slime', 'blue-slime', 'green-slime', 'blue-slime']
    emboscada(t, grupo)
    assert t.dados()['luta']['solta'] == {'emboscada': True, 'grupo': grupo}, t.dados()['luta']
    for _ in range(2):
        t.pg.reload()
        t.preparar()
        t.clicar(640, 440)  # "Continuar"
        t.cena('Turnos')
        r = t.pg.evaluate("[cena('Turnos').inimigos.map((u) => u.tex), cena('Turnos').emboscada, !!cena('Turnos').extras]")
        assert r == [grupo, True, True] and t.pg.evaluate(GRITO) == 1 and t.dados()['luta']['solta'] == {'emboscada': True, 'grupo': grupo}, (r, t.dados()['luta'])
    t.fechar()


def emboscada_fuga(p, pasta):
    """Fugir da emboscada volta ao mapa sem foto da luta, e a folga recomeça."""
    t = Tela(p, pasta, salvo(versao=4, etapa=1, xp=60))
    t.pg.evaluate(PERTO_DE_PEGAR)
    emboscada(t, ['green-slime', 'green-slime'])
    t.pg.wait_for_function(MENU, timeout=9000)
    t.clicar(*B_FUGIR, 100)
    t.cena('Mapa')
    assert 'luta' not in t.dados()
    r = t.pg.evaluate("import('/js/progresso.js').then((m) => { sorteio.emboscada = () => 0; return [m.emboscar(29999, 'vila'), !!m.emboscar(50, 'vila')]; })")
    assert r == [None, True], r
    t.fechar()


def emboscada_vitoria(p, pasta):
    """Vitória paga como luta solta, não conta como bando do mapa (missão de bandos diferentes) e a folga recomeça."""
    t = Tela(p, pasta, salvo(versao=4, etapa=4, brasas=2, xp=600, moedas=0, missoes={'pessoas': {'ronda': {'p': {}, 'feita': False}}}))
    vencer = lambda: (t.pg.evaluate("(() => { const s = cena('Turnos'); s.proximo = () => {}; s.inimigos.forEach((e) => { e.vivo = false; }); s.esconder(); acelerar(4); s.encerrar(); })()"), t.cena('Resultado'), t.pg.evaluate('acelerar(1)'))
    t.pg.evaluate(PERTO_DE_PEGAR)
    emboscada(t, ['green-slime', 'green-slime', 'green-slime', 'blue-slime'])
    vencer()
    d = t.dados()
    assert d['missoes']['pessoas']['ronda']['p'] in ({}, {'bandos': []}) and d['moedas'] == 14 and d['abates'] == {'green-slime': 3, 'blue-slime': 1} and 'luta' not in d, d
    assert t.pg.evaluate("import('/js/progresso.js').then((m) => { sorteio.emboscada = () => 0; return m.emboscar(29999, 'vila'); })") is None
    t.ir('Mapa')  # o monstro visível conta, como sempre
    t.pg.evaluate("sorteio.emboscada = () => 1; 0")
    t.pg.wait_for_timeout(300)
    n = t.pg.evaluate("(() => { const m = cena('Mapa'), s = m.soltos.find((q) => !m.trava.includes(q) && q.grupo.every((x) => x.endsWith('slime'))); Object.assign(m.passeio, { x: s.x, y: s.y }); return s.i; })()")
    t.cena('Turnos')
    vencer()
    assert t.dados()['missoes']['pessoas']['ronda']['p'] == {'bandos': [n]}, t.dados()['missoes']['pessoas']['ronda']
    t.fechar()


def agressivo_golpes(p, pasta):
    """Quem ia erguer ou agachar bate antes com os leves; o pesado sai na vez seguinte, e dá para interromper."""
    t = Tela(p, pasta, salvo(versao=4, etapa=2, xp=130))
    emboscada(t, ['blue-slime', 'temple-guard', 'hopper-goblin'], False)
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(800)
    t.pg.evaluate("""(() => { for (const u of S.herois) u.vida = u.max = 9000; window.feitos = []; const ex = S.executar; S.executar = async function (u, g) { feitos.push([g.id, !!g.erguido]); return ex.call(S, u, g); };
      window.anunciar = (i, golpe, cargas) => { const e = S.inimigos[i], so = e.golpes; e.golpes = [golpe]; e.cargas = e.cargasMax = cargas; e.golpe = null; e.depois = []; e.firme = false;
        for (let k = 0; k < 200 && ![e.golpe, ...e.depois].some((g) => g?.id === golpe); k++) { e.golpe = null; S.anunciar(e); } e.golpes = so; return [e.golpe.id, ...e.depois.map((g) => g.id)]; };
      window.jogar = (i) => { feitos = []; passou = 0; S.esconder(); S.ativo = S.inimigos[i]; S.ativo.cargas = S.ativo.cargasMax; S.vezDoInimigo(S.ativo); }; acelerar(4); })()""")
    for i, pesado, leve in ((0, 'martelo', 'chicote'), (1, 'montante', 'varrida'), (2, 'salto', 'duplo')):
        for cargas in (2, 3):
            plano = t.pg.evaluate('([i, g, c]) => anunciar(i, g, c)', [i, pesado, cargas])
            assert plano == [leve] * (cargas - 1) + [pesado], (pesado, cargas, plano)
            t.pg.evaluate('(i) => { jogar(i); }', i)
            t.pg.wait_for_function('() => passou === 1', timeout=8000)
            r = t.pg.evaluate('(i) => { const e = S.inimigos[i]; return [feitos, e.golpe.id, !!e.golpe.erguido, e.depois.length]; }', i)
            assert r == [[[leve, False]] * (cargas - 1) + [[pesado, False]], pesado, True, cargas - 1], (pesado, cargas, r)
        # erguido, o golpe certo cancela tudo
        parte = 'base' if pesado == 'salto' else 'nucleo'
        t.pg.evaluate("([i, p]) => S.sentir(S.inimigos[i], p)", [i, parte])
        assert t.pg.evaluate('(i) => [S.inimigos[i].golpe, S.inimigos[i].depois.length, S.inimigos[i].firme]', i) == [None, 0, True], pesado
    # sem interromper, o pesado sai primeiro na vez seguinte
    t.pg.evaluate("anunciar(0, 'martelo', 2); jogar(0); 0")
    t.pg.wait_for_function('() => passou === 1', timeout=8000)
    t.pg.evaluate("jogar(0); 0")
    t.pg.wait_for_function('() => passou === 1', timeout=8000)
    assert t.pg.evaluate('feitos[0]') == ['martelo', True], t.pg.evaluate('feitos')
    # engolir e fusão seguem tomando a vez inteira
    assert t.pg.evaluate("anunciar(0, 'engolir', 3)") == ['engolir']
    t.fechar()


def agressivo_cargas(p, pasta):
    """Com a média de quem está em campo em 8 ou mais, cada monstro solto tem três cargas; em bando de quatro, na história, na tática e no chefe, nada muda."""
    xp7, xp8 = 1400, 1950  # o começo dos níveis 7 e 8
    casos = ((todos(xp7), 2), (todos(xp8), 3), ({**todos(xp8), 'warrior': xp7}, 2), ({**todos(xp8), 'warrior': xp7, 'mage': 2600}, 3))
    t = Tela(p, pasta, salvo(versao=5, etapa=2, xp=todos(xp7), torre='aberta'))
    for xp, cargas in casos:
        t.pg.evaluate("(xp) => import('/js/progresso.js').then((m) => { Object.assign(m.jogo.xp, xp); })", xp)
        emboscada(t, ['green-slime', 'blue-slime'], False)
        r = t.pg.evaluate("cena('Turnos').inimigos.map((u) => [u.cargas, u.cargasMax, 1 + u.depois.length])")
        assert all(c[:2] == [cargas, cargas] and c[2] in (1, cargas) for c in r), (xp, r)
    emboscada(t, QUATRO_OSSOS)
    assert t.pg.evaluate("cena('Turnos').inimigos.map((u) => u.cargasMax)") == [2] * 4
    t.ir('Turnos')  # a luta da história: duas cargas, e quem ergue o golpe pesado não bate antes
    r = t.pg.evaluate("""(() => { const s = cena('Turnos'), e = s.inimigos[0], v = []; e.golpes = ['martelo', 'chicote'];
      for (let k = 0; k < 200; k++) { e.golpe = null; s.anunciar(e); v.push([e.golpe.id, ...e.depois.map((g) => g.id)].join()); } return [s.inimigos.map((u) => u.cargasMax), v.filter((x) => x.includes('martelo'))]; })()""")
    assert set(r[0]) == {2} and r[1] and set(r[1]) == {'martelo'}, r
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.etapa = 3; })")
    t.ir('Tatico')
    assert t.pg.evaluate("cena('Tatico').vivos(false).every((u) => u.cargasMax === 2)"), t.pg.evaluate("cena('Tatico').vivos(false).map((u) => u.cargasMax)")
    t.fechar()


# O que os golpes anunciados de um monstro cobrem: dos outros, o corpo, o nome e os anúncios; e o que passa da borda do que a câmera mostra.
COBERTOS = """(() => { const s = cena('Turnos'), v = s.cameras.main.worldView, cx = (a, b) => Math.min(a.right, b.right) - Math.max(a.x, b.x) > 6 && Math.min(a.bottom, b.bottom) - Math.max(a.y, b.y) > 6;
  const anuncios = (e) => [e.aviso, e.rosto, e.previsto, ...(e.menores ?? []).flatMap((m) => [m.rosto, m.dano])].filter((c) => c?.visible).map((c) => c.getBounds());
  const corpo = (e) => ({ x: e.casa.x - e.alt * 0.4, right: e.casa.x + e.alt * 0.4, y: e.casa.y - e.alt * 0.9, bottom: e.casa.y });
  const out = [];
  for (const e of s.vivos(false)) for (const a of anuncios(e)) {
    if (a.right > v.right + 2 || a.bottom > v.bottom + 2) out.push(['borda', s.inimigos.indexOf(e), Math.round(a.right), Math.round(a.bottom)]);
    for (const o of s.todos) if (o !== e && (cx(a, corpo(o)) || cx(a, o.rotulo.getBounds()) || (!o.heroi && anuncios(o).some((b) => cx(a, b))))) out.push([s.inimigos.indexOf(e), s.todos.indexOf(o), Math.round(a.x), Math.round(a.y)]);
  }
  return out; })()"""


def emboscada_fotos(p, pasta, grupo=QUATRO_OSSOS, nome='ossos', regiao=None, **ctx):
    """Quatro monstros: fotos do começo, do menu, da mira e das partes, sem anúncio por cima de monstro, nome ou outro anúncio."""
    t = Tela(p, pasta, salvo(versao=4, etapa=12, xp=3400, torre='aberta'), **ctx)
    emboscada(t, grupo, regiao=regiao)
    t.pg.evaluate("for (const u of cena('Turnos').herois) u.vida = u.max = 900; 0")
    t.pg.wait_for_timeout(500)
    t.foto(f'emb-{nome}-0')
    t.pg.evaluate('acelerar(4)')
    t.pg.wait_for_function(MENU, timeout=15000)
    t.pg.evaluate('acelerar(1)')
    t.pg.wait_for_timeout(900)
    t.foto(f'emb-{nome}-1menu')
    ruins = [('menu', t.pg.evaluate(COBERTOS)), ('nomes no menu', t.pg.evaluate(NOMES_RUINS) if regiao else [])]
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.esconder(); s.ativo = null; s.herois.forEach((h) => h.spr.clearTint()); s.seta.setVisible(false); s.palco.focar(); })()")
    t.pg.wait_for_timeout(600)
    t.foto(f'emb-{nome}-2aberto')
    ruins += [('aberto', t.pg.evaluate(COBERTOS)), ('nomes', t.pg.evaluate(NOMES_RUINS) if regiao else [])]
    # o pior caso: todos com dois anúncios no mesmo herói
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.inimigos.forEach((e) => { const id = e.golpes.includes('montante') ? 'montante' : e.golpes.includes('escudo') ? 'espadada' : e.golpes.includes('martelo') ? 'martelo' : e.golpes[0]; e.golpe = { id, alvo: s.herois[0] }; e.depois = [{ id, alvo: s.herois[0] }]; }); })()")
    t.pg.wait_for_timeout(300)
    t.foto(f'emb-{nome}-3cheio')
    ruins.append(('cheio', t.pg.evaluate(COBERTOS)))
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.ativo = s.herois[0]; s.ativo.cargas = s.ativo.cargasMax; s.mirar(ataquesDe(s.ativo.cls)[0]); })()")
    t.pg.wait_for_timeout(600)
    t.foto(f'emb-{nome}-4mirar')
    for i in (0, 3):
        t.pg.evaluate("(i) => { const s = cena('Turnos'); s.aoEscolher(s.inimigos[i]); }", i)
        t.pg.wait_for_timeout(700)
        t.foto(f'emb-{nome}-5partes{i}')
    for i in range(4):  # os quatro se tocam, cada um no seu
        t.pg.evaluate("(() => { const s = cena('Turnos'); s.esconder(); s.ativo = s.herois[0]; s.mirar(ataquesDe(s.ativo.cls)[0]); })()")
        if ctx.get('has_touch'):  # no celular, o dedo: do ponto do jogo (1280x720) para o da tela
            t.pg.wait_for_timeout(400)
            t.pg.touchscreen.tap(*t.pg.evaluate("(i) => { const s = cena('Turnos'), v = s.cameras.main.worldView, z = s.cameras.main.zoom, u = s.inimigos[i], r = document.querySelector('canvas').getBoundingClientRect(); return [r.x + (u.casa.x - v.x) * z * r.width / 1280, r.y + (u.casa.y - u.alt * 0.4 - v.y) * z * r.width / 1280]; }", i))
            t.pg.wait_for_timeout(500)
        else:
            t.monstro(i, 500)
        assert t.pg.evaluate("cena('Turnos').inimigos.indexOf(cena('Turnos').alvo)") == i, i
    assert not [x for x in ruins if x[1]], ruins
    t.fechar()


MINA = ['orc-warrior', 'orc-berserker', 'stone-golem', 'moss-golem']


def preparar_mina(p, pasta, **k):
    "Os quatro da Mina em campo, a luta parada: cada golpe sai por `S.executar`, com o sorteio no meio."
    t = Tela(p, pasta, salvo(versao=4, etapa=12, xp=3400, torre='aberta', **k))
    emboscada(t, MINA, False)
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(700)
    t.pg.evaluate("""(async () => { window.D = await import('/js/dados.js'); window.M = await import('/js/monstros.js'); window.V = await import('/js/previsto.js');
      for (const u of S.herois) u.vida = u.max = 9000; [window.orc, window.fera, window.pedra, window.musgo] = S.inimigos; for (const e of S.inimigos) { e.golpe = null; e.depois = []; }
      const real = Math.random; // o dano sai sem sorteio; o resto do jogo segue com o acaso dele
      Math.random = () => (new Error().stack.includes('/js/dados.js') ? 0.5 : real());
      // um golpe, com ou sem aparo; devolve o que cada herói perdeu
      window.soltar = async (e, id, alvo, aparo = false) => { for (const h of S.herois) { h.vida = 9000; h.spr.setAlpha(1); } const x = S.executar(e, { id, alvo }); if (aparo) S.toque = 1e12; await x;
        return Object.fromEntries(S.herois.map((h) => [h.cls, 9000 - h.vida])); };
      window.sorteados = (e, monstros) => { const out = new Set(); let n = 0; const antes = Math.random; Math.random = () => (n++ % 97) / 97;
        for (let i = 0; i < 300; i++) out.add(M.decidir(e, { herois: S.herois, monstros }).id); Math.random = antes; return [...out].sort(); };
      S.esconder(); acelerar(3); })()""")
    t.pg.wait_for_function('() => !!window.sorteados', timeout=5000)
    return t


def mina_grito(p, pasta):
    """O Grito dá x1,25 aos outros por duas vezes de cada um, sem acumular; o Berserker ferido bate x1,3, e o dano previsto conta os dois."""
    t = preparar_mina(p, pasta)
    previsto = "V.danoPrevisto(fera, { id: 'machados', alvo: h.mage }, 4)"
    conta = "(k) => D.danoEm(h.mage, Math.round(fera.atk * k * 0.7)) * 2"
    assert t.pg.evaluate(previsto) == t.pg.evaluate(f'({conta})(1)')
    assert t.pg.evaluate("sorteados(orc, S.inimigos)") == ['grito', 'machadada'] and t.pg.evaluate("sorteados(orc, [orc])") == ['machadada']
    t.pg.evaluate("soltar(orc, 'grito')")
    assert t.pg.evaluate("S.inimigos.map((e) => e.grito ?? 0)") == [0, 2, 2, 2]
    t.pg.wait_for_timeout(300)
    t.foto('mina-grito')
    t.pg.evaluate("soltar(orc, 'grito')")
    assert t.pg.evaluate("[S.inimigos.map((e) => e.grito ?? 0), D.ataqueDe(fera) / fera.atk]") == [[0, 2, 2, 2], 1.25], 'o Grito acumulou'
    assert t.pg.evaluate("sorteados(orc, S.inimigos)") == ['machadada'], 'gritou com todos já gritados'
    assert t.pg.evaluate(previsto) == t.pg.evaluate(f'({conta})(1.25)')
    # fúria: com metade da vida ou menos, e só nele
    t.pg.evaluate("fera.vida = fera.max / 2 + 1; 0")
    assert t.pg.evaluate("D.ataqueDe(fera) / fera.atk") == 1.25
    t.pg.evaluate("fera.vida = fera.max / 2; pedra.vida = 1; 0")
    assert t.pg.evaluate("[D.ataqueDe(fera) / fera.atk, D.ataqueDe(pedra) / pedra.atk]") == [1.25 * 1.3, 1.25]
    esperado = t.pg.evaluate(f'({conta})(1.25 * 1.3)')
    assert t.pg.evaluate(previsto) == esperado
    r = t.pg.evaluate("soltar(fera, 'machados', h.mage)")
    assert r['mage'] == esperado and sum(r.values()) == esperado, (r, esperado)
    assert sum(t.pg.evaluate("soltar(fera, 'machados', h.mage, true)").values()) == 0, 'um aparo não anulou os dois'
    # o efeito acaba depois de duas vezes de quem o recebeu
    for resta in (1, 0):
        t.pg.evaluate("pedra.golpe = null; pedra.depois = []; S.ativo = pedra; S.vezDoInimigo(pedra)")
        assert t.pg.evaluate("[pedra.grito, musgo.grito]") == [resta, 2]
    t.fechar()


def mina_golpes(p, pasta):
    """Machadada, Tremor em dois, Cipó (fim da rodada, uma vez por rodada) e Musgo (cura três vezes, só ferido)."""
    t = preparar_mina(p, pasta)
    r = t.pg.evaluate("soltar(orc, 'machadada', h.dwarf)")
    assert r['dwarf'] == t.pg.evaluate("D.danoEm(h.dwarf, Math.round(orc.atk * 1.3))") and sum(r.values()) == r['dwarf'], r
    r = t.pg.evaluate("soltar(pedra, 'tremor', h.mage)")
    assert r['mage'] > 0 and sum(1 for x in r.values() if x) == 2, r
    assert sum(t.pg.evaluate("soltar(pedra, 'tremor', h.mage, true)").values()) == 0, 'o aparo não cancelou para os dois'
    fila = "S.fila.map((u) => u.cls)"
    t.pg.evaluate("S.fila = [h.mage, h.rogue, h.dwarf]; 0")
    assert t.pg.evaluate("soltar(musgo, 'cipo', h.mage)")['mage'] > 0 and t.pg.evaluate(fila) == ['rogue', 'dwarf', 'mage']
    t.pg.evaluate("S.fila = [h.mage, h.rogue, h.dwarf]; soltar(musgo, 'cipo', h.mage)")
    assert t.pg.evaluate(fila) == ['mage', 'rogue', 'dwarf'], 'atrasou duas vezes na rodada'
    assert t.pg.evaluate("soltar(musgo, 'cipo', h.rogue, true)")['rogue'] == 0 and t.pg.evaluate(fila) == ['mage', 'rogue', 'dwarf'] and not t.pg.evaluate("!!h.rogue.enredado")
    t.pg.evaluate("h.dwarf.defendendo = true; soltar(musgo, 'cipo', h.dwarf)")
    assert t.pg.evaluate(fila) == ['mage', 'rogue', 'dwarf'], 'defender não anulou'
    t.pg.evaluate("h.dwarf.defendendo = false; h.dwarf.spr.play('dwarf-idle'); S.fila = []; h.warrior.atraso = false; soltar(musgo, 'cipo', h.warrior)")
    assert t.pg.evaluate("h.warrior.atraso"), 'quem já agiu não ficou para o fim da próxima'
    # Musgo
    assert t.pg.evaluate("sorteados(musgo, S.inimigos)") == ['cipo']
    t.pg.evaluate("musgo.max = 1000; musgo.vida = 700; 0")
    assert t.pg.evaluate("sorteados(musgo, S.inimigos)") == ['cipo', 'musgo']
    t.pg.evaluate("musgo.vida = 500; soltar(musgo, 'musgo')")
    assert t.pg.evaluate("[musgo.musgo, musgo.vida, sorteados(musgo, S.inimigos)]") == [3, 500, ['cipo']]
    t.pg.wait_for_timeout(200)
    t.foto('mina-musgo')
    for vida in (580, 660, 740, 740):
        t.pg.evaluate("musgo.golpe = null; musgo.depois = []; S.ativo = musgo; S.vezDoInimigo(musgo)")
        assert t.pg.evaluate("musgo.vida") == vida, (vida, t.pg.evaluate("musgo.vida"))
    # sem ponto forte, a ficha mostra só as fraquezas
    t.pg.evaluate("acelerar(1); S.ativo = h.warrior; h.warrior.cargas = 2; S.mirar(ataquesDe('warrior')[0]); S.aoEscolher(orc); 0")
    t.pg.wait_for_timeout(700)
    textos = t.pg.evaluate("S.ficha.list.filter((o) => o.type === 'Text').map((o) => o.text)")
    assert textos == ['Fraquezas', '?', '?'], textos
    t.foto('mina-partes')
    t.fechar()


def mina_soco(p, pasta):
    """O Soco pesado é como o montante: bate antes com o Tremor, ergue, o golpe no peito cancela; sem isso, sai na vez seguinte."""
    t = preparar_mina(p, pasta)
    t.pg.evaluate("""(() => { window.feitos = []; const ex = S.executar; S.executar = async function (u, g) { feitos.push([g.id, !!g.erguido]); return ex.call(S, u, g); };
      pedra.cargas = pedra.cargasMax = 2; for (let k = 0; k < 200 && !pedra.depois.some((g) => g.id === 'soco'); k++) { pedra.golpe = null; S.anunciar(pedra); }
      window.jogar = () => { feitos = []; passou = 0; S.ativo = pedra; pedra.cargas = 2; S.vezDoInimigo(pedra); }; })()""")
    assert t.pg.evaluate("[pedra.golpe.id, ...pedra.depois.map((g) => g.id)]") == ['tremor', 'soco']
    t.pg.evaluate("jogar(); 0")
    t.pg.wait_for_function('() => passou === 1', timeout=8000)
    assert t.pg.evaluate("[feitos, pedra.golpe.id, pedra.golpe.erguido]") == [[['tremor', False], ['soco', False]], 'soco', True]
    t.pg.wait_for_timeout(200)
    t.foto('mina-soco-erguido')
    t.pg.evaluate("S.sentir(pedra, 'nucleo')")
    assert t.pg.evaluate("[pedra.golpe, pedra.depois.length, pedra.firme, pedra.spr.texture.key]") == [None, 0, True, 'folha-stone-golem-parado']
    # sem interromper, o soco sai primeiro, com o dobro do ataque
    t.pg.evaluate("pedra.golpe = { id: 'soco', alvo: h.dwarf, erguido: true }; pedra.depois = []; h.dwarf.vida = 9000; jogar(); 0")
    t.pg.wait_for_function('() => passou === 1', timeout=8000)
    assert t.pg.evaluate("feitos[0]") == ['soco', True]
    assert t.pg.evaluate("9000 - h.dwarf.vida >= D.danoEm(h.dwarf, Math.round(pedra.atk * 2.1))")
    t.fechar()


def mina_mapa(p, pasta):
    """Grupos soltos nas quatro regiões abertas depois da segunda brasa, cada um no chão da região; a luta na Mina não conta como slime."""
    t = Tela(p, pasta, salvo_cidades(mapa=[1500, 330], missoes={'pessoas': {k: {'p': {}, 'feita': False} for k in ('horta', 'aco', 'ronda')}}))
    t.ir('Mapa')
    t.pg.wait_for_timeout(500)
    r = t.pg.evaluate("""(() => { const m = cena('Mapa'); return m.soltos.filter((q) => q.i >= 15).map((q) => [m.abertas.find((a) => a.terra.contains(q.casa.x, q.casa.y))?.id, q.grupo]); })()""")
    assert [x[0] for x in r] == ['mina'] * 5 + ['montanha'] * 3 + ['arcana'] * 3 + ['vulcao'] * 3, r
    assert all(2 <= len(g) <= 3 and set(g) <= set(MINA if onde == 'mina' else NOVOS[onde]) for onde, g in r), r
    t.foto('mina-mapa')
    t.pg.evaluate("(() => { const m = cena('Mapa'), s = m.soltos.find((q) => q.i === 18); Object.assign(m.passeio, { x: s.x, y: s.y }); })()")
    t.cena('Turnos')
    grupo = ['orc-warrior', 'orc-berserker']
    assert t.pg.evaluate("[cena('Turnos').inimigos.map((u) => u.tex), cena('Turnos').lugar]") == [grupo, 20]  # o cenário da Mina, no primeiro lugar dos orcs
    t.pg.reload()
    t.preparar()
    t.clicar(640, 440)  # "Continuar"
    t.cena('Turnos')
    assert t.pg.evaluate("cena('Turnos').inimigos.map((u) => u.tex)") == grupo
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=12000)
    t.pg.evaluate("(async () => { const s = cena('Turnos'); s.proximo = () => {}; s.esconder(); for (const e of s.inimigos) await s.golpearMonstro(e, 1, 'corte', 'nucleo'); s.inimigos.forEach((e) => { e.vivo = false; }); acelerar(4); await s.encerrar(); })()")
    t.cena('Resultado')
    d = t.dados()
    assert d['abates'] == {'orc-warrior': 1, 'orc-berserker': 1}, d['abates']
    assert all(d['missoes']['pessoas'][k]['p'] in ({}, {'bandos': []}) for k in ('horta', 'aco', 'ronda')), d['missoes']['pessoas']
    # a Mina conta no Dano Mestre como as outras regiões
    n = t.pg.evaluate("import('/js/dados.js').then((m) => m.mestres(Object.fromEntries(Object.keys(m.INIMIGOS).map((k) => [k, 99]))))")
    assert n == 7, n
    # a emboscada lá é com os monstros de lá
    t.ir('Mapa')
    t.pg.wait_for_timeout(300)
    t.pg.evaluate("sorteio.bando = () => 0.6; 0")
    t.pg.evaluate(PERTO_DE_PEGAR)
    t.pg.evaluate("(() => { const m = cena('Mapa'); Object.assign(m.passeio, { x: 1900, y: 420 }); m.tentarEmboscada(16); })()")
    t.cena('Turnos')
    assert t.pg.evaluate("cena('Turnos').inimigos.map((u) => u.tex)") == ['stone-golem'] * 3
    t.fechar()


def mina_poses(p, pasta):
    """Uma foto de cada pose dos quatro, e uma no meio de cada golpe."""
    t = preparar_mina(p, pasta)
    t.pg.evaluate("import('/js/combate.js').then((m) => { window.C = m; }); acelerar(1); 0")
    t.pg.wait_for_function('() => !!window.C', timeout=3000)
    for pose in ('dano', 'armar', 'bater', 'caido'):
        t.pg.evaluate("(p) => { for (const e of S.inimigos) C.posar(e, p); }", pose)
        t.pg.wait_for_timeout(150)
        t.foto(f'mina-pose-{pose}')
    t.pg.evaluate("for (const e of S.inimigos) C.posar(e, null); 0")
    for quem, golpe, ms in (('orc', 'machadada', 640), ('fera', 'machados', 640), ('pedra', 'soco', 690), ('pedra', 'tremor', 680), ('musgo', 'cipo', 560)):
        t.pg.evaluate("([q, g]) => { window.vai = soltar(window[q], g, h.mage); }", [quem, golpe])
        t.pg.wait_for_timeout(ms)
        t.foto(f'mina-golpe-{golpe}')
        t.pg.evaluate('vai.then(() => 0)')
    t.fechar()


# ---- nível do monstro e do lugar ----
# no Fácil (força 1): vida arredondada, ataque sem arredondar, XP por monstro
OSSOS = ['skeleton-warrior', 'temple-guard']
EM_CAMPO = "(() => { const s = cena('Turnos'); return [s.inimigos.map((u) => u.tex), s.inimigos.map((u) => u.max), s.inimigos.map((u) => Math.round(u.atk * 100) / 100), s.luta.xp]; })()"


def nivel_do_lugar(t, i):
    """No mapa, encosta no grupo solto `i`."""
    t.ir('Mapa')
    t.pg.wait_for_timeout(300)
    t.pg.evaluate("(i) => { const m = cena('Mapa'), s = m.soltos.find((q) => q.i === i); Object.assign(m.passeio, { x: s.x, y: s.y }); }", i)
    t.cena('Turnos')


def voltar_a_luta(t):
    t.pg.wait_for_function('() => jogo.scene.getScenes(true).every((s) => !s.load.isLoading())')  # recarregar no meio corta a arte que ainda vinha
    t.pg.reload()
    t.preparar()
    t.clicar(640, 440)  # "Continuar"
    t.cena('Turnos')


def niveis_regras(p, pasta):
    """O nível de cada monstro, a XP em cada região, o lugar só sobe e o aumento a mais."""
    t = Tela(p, pasta, salvo())
    r = t.pg.evaluate("""import('/js/dados.js').then(async (m) => { await import('/js/elites.js');
      const r2 = (x) => Math.round(x * 1000) / 1000, ossos = ['skeleton-warrior', 'temple-guard'];
      return {
        niveis: Object.fromEntries(Object.entries(m.INIMIGOS).filter(([, v]) => v.nivel).map(([k, v]) => [k, v.nivel])),
        xp: ['montanha', 'arcana', 'vulcao'].map((g) => m.lutaSolta(ossos, g).xp),
        iguais: [undefined, 'vila', 'floresta', 'ruinas', 'mina', 'constructor'].map((g) => [m.lutaSolta(ossos, g), Object.keys(m.INIMIGOS).every((k) => m.fatorDoNivel(k, g) === 1)]),
        nuncaDesce: Object.keys(m.INIMIGOS).every((k) => ['montanha', 'arcana', 'vulcao'].every((g) => m.fatorDoNivel(k, g) >= 1)),
        semNivel: ['red-slime', 'torre-arco', 'barricada'].map((k) => m.fatorDoNivel(k, 'vulcao', 10)),
        mais: [r2(m.fatorDoNivel('orc-warrior', 'mina', 5)), r2(m.fatorDoNivel('skeleton-warrior', 'montanha', 10))],
      }; })""")
    ossos = {'skeleton-warrior': 6, 'temple-guard': 8, 'esqueleto-rubro': 6, 'guarda-sangrento': 8}
    elites_mina = {'orc-fornalha': 11, 'berserker-fogo': 12, 'golem-incandescente': 12, 'golem-cinzas': 11}
    assert r['niveis'] == {'green-slime': 1, 'blue-slime': 2, 'goblin-scout': 4, 'hopper-goblin': 5, 'orc-warrior': 11, 'orc-berserker': 12, 'stone-golem': 12, 'moss-golem': 11,
                           'slime-geada': 1, 'slime-glacial': 2, 'goblin-tormenta': 4, 'saltador-trovao': 5, **ossos, **elites_mina,
                           'ghost-wraith': 17, 'ice-elemental': 17, 'dark-knight': 22, 'shadow-stalker': 22, 'fire-elemental': 27, 'blue-flame-elemental': 27}, r['niveis']
    assert r['xp'] == [61 + 65, 75 + 80, 90 + 96], r['xp']
    assert all(l == {'inimigos': OSSOS, 'xp': 68, 'solta': True} and um for l, um in r['iguais']), r['iguais']
    assert r['nuncaDesce'] and r['semNivel'] == [1, 1, 1] and r['mais'] == [round(3.7 / 2.8, 3), round(5.68 / 1.9, 3)], r
    t.fechar()


ROTULOS = "cena('Turnos').inimigos.map((e) => [e.rotulo.text, e.nv?.text ?? null])"


def niveis_trio(p, pasta, **ctx):
    """Três com o nome mais comprido: tudo na tela e nenhum nome por cima de outro."""
    t = Tela(p, pasta, salvo(versao=4, etapa=16, xp=3400), **ctx)
    emboscada(t, ['skeleton-warrior'] * 3, emb=False, regiao='montanha')
    t.pg.wait_for_function(MENU, timeout=15000)
    t.pg.wait_for_timeout(900)
    t.foto('niveis-trio')
    assert not t.pg.evaluate(NOMES_RUINS), t.pg.evaluate(NOMES_RUINS)
    t.fechar()


def niveis_iguais(p, pasta):
    """Vila, floresta, Ruínas e Mina: os grupos do mapa entram com os números da tabela."""
    t = Tela(p, pasta, salvo_cidades(mapa=[1500, 330]))
    t.ir('Mapa')
    t.pg.wait_for_timeout(300)
    for i, onde in ((0, 'vila'), (7, 'floresta'), (12, 'ruinas'), (19, 'mina')):
        esperado = t.pg.evaluate("""([i, onde]) => import('/js/dados.js').then(async (d) => { const { lutaDoMapa } = await import('/js/cenas/mapa.js');
          const g = jogo.cache.json.get('mapa').slimes[i].grupo, dados = lutaDoMapa(i, g, onde);
          for (const s of jogo.scene.getScenes(true)) s.scene.stop();
          setTimeout(() => jogo.scene.start('Turnos', dados), 80);
          return [g, g.map((k) => d.INIMIGOS[k].vida), g.map((k) => d.INIMIGOS[k].atk), g.reduce((a, k) => a + d.INIMIGOS[k].xp, 0)]; })""", [i, onde])
        t.pg.wait_for_timeout(200)
        t.cena('Turnos')
        assert t.pg.evaluate(EM_CAMPO) == esperado, (onde, t.pg.evaluate(EM_CAMPO), esperado)
        assert 'regiao' not in t.dados()['luta']['solta'], t.dados()['luta']
        assert not [x for x in t.pg.evaluate(ROTULOS) if x[1]], t.pg.evaluate(ROTULOS)
    t.fechar()


def niveis_mapa(p, pasta):
    """Grupo solto da Montanha: os monstros de lá com os números da tabela, o nível e a XP, também depois de fechar o jogo e na vitória."""
    t = Tela(p, pasta, salvo_cidades(mapa=[2700, 400]))
    nivel_do_lugar(t, 20)
    grupo = ['ghost-wraith', 'ice-elemental']
    esperado = [grupo, [640, 750], [15, 14], 132]
    assert t.pg.evaluate(EM_CAMPO) == esperado, t.pg.evaluate(EM_CAMPO)
    assert t.dados()['luta']['solta'] == {'n': 20, 'grupo': grupo, 'regiao': 'montanha'}, t.dados()['luta']
    voltar_a_luta(t)
    assert t.pg.evaluate(EM_CAMPO) == esperado, t.pg.evaluate(EM_CAMPO)
    assert t.pg.evaluate(ROTULOS) == [['Espectro 640/640', 'Nv 17'], ['Elemental de Gelo 750/750', 'Nv 17']], t.pg.evaluate(ROTULOS)
    t.foto('niveis-montanha')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=12000)
    antes = t.pg.evaluate("import('/js/progresso.js').then((m) => m.jogo.xp.warrior)")
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.proximo = () => {}; s.inimigos.forEach((e) => { e.vivo = false; }); s.esconder(); acelerar(4); s.encerrar(); })()")
    t.cena('Resultado')
    d = t.dados()
    assert d['xp']['warrior'] - antes == 132 and 'luta' not in d, (antes, d['xp'])
    t.fechar()


def niveis_emboscada(p, pasta):
    """Emboscada na Cidade Arcana: nível 22, e o mesmo ao voltar; no Padrão, a força da dificuldade multiplica por cima."""
    t = Tela(p, pasta, salvo_cidades(mapa=[2700, 1000], dificuldade='padrao'))
    t.ir('Mapa')
    t.pg.wait_for_timeout(300)
    t.pg.evaluate(SEM_SOLTOS)
    t.pg.evaluate("sorteio.bando = () => 0; 0")
    t.pg.evaluate(PERTO_DE_PEGAR)
    t.pg.evaluate("(() => { const m = cena('Mapa'); Object.assign(m.passeio, { x: 3045, y: 1050 }); m.tentarEmboscada(16); })()")
    t.cena('Turnos')
    grupo = ['dark-knight'] * 2
    esperado = [grupo, [1950, 1950], [16.9, 16.9], 164]  # 1500 * 1,3 e 13 * 1,3
    assert t.pg.evaluate(EM_CAMPO) == esperado, t.pg.evaluate(EM_CAMPO)
    assert t.dados()['luta']['solta'] == {'emboscada': True, 'daRegiao': 'arcana', 'grupo': grupo, 'regiao': 'arcana'}, t.dados()['luta']
    voltar_a_luta(t)
    assert t.pg.evaluate(EM_CAMPO) == esperado and t.pg.evaluate("cena('Turnos').emboscada"), t.pg.evaluate(EM_CAMPO)
    t.fechar()


def niveis_elite(p, pasta):
    """Elite em região de nível maior que o dele (a luta guardada antes da 0.16.0): sobe junto, a XP extra também, e retomada não muda."""
    t = Tela(p, pasta, salvo_cidades(mapa=[1500, 900]))
    emboscada(t, ['esqueleto-rubro', 'temple-guard'], False, 'vulcao')
    esperado = [['esqueleto-rubro', 'temple-guard'], [732, 302], [71.75, 45.24], 90 * 2 + 96]
    assert t.pg.evaluate(EM_CAMPO) == esperado, t.pg.evaluate(EM_CAMPO)
    t.foto('niveis-elite')
    voltar_a_luta(t)
    assert t.pg.evaluate(EM_CAMPO) == esperado, t.pg.evaluate(EM_CAMPO)
    t.fechar()


def niveis_salvo(p, pasta):
    """Luta guardada antes dos níveis (sem região) abre como estava; região inventada é ignorada."""
    foto = {'solta': {'n': 20, 'grupo': OSSOS}, 'vida': {}, 'mp': {}, 'pocoes': {}, 'vela': False}
    t = Tela(p, pasta, salvo_cidades(mapa=[2700, 400], luta=foto))
    voltar_a_luta(t)
    assert t.pg.evaluate(EM_CAMPO) == [OSSOS, [98, 120], [16, 18], 68], t.pg.evaluate(EM_CAMPO)
    for regiao in ('constructor', 'x', 7, ['vulcao'], {'toString': 1, 'valueOf': 1}):
        r = t.pg.evaluate("(r) => import('/js/progresso.js').then((m) => m.lerArquivo(JSON.stringify({ ...m.jogo, luta: { ...m.jogo.luta, solta: { ...m.jogo.luta.solta, regiao: r } } })).luta.solta)", regiao)
        assert r == {'n': 20, 'grupo': OSSOS}, (regiao, r)
    t.fechar()


# Pontos em que o herói travava numa quina, recalculando o mesmo caminho a cada quadro: anda pelo update da cena, com vários tempos de quadro.
def cidade_quina(p, pasta):
    t = Tela(p, pasta, salvo(versao=3, etapa=1, xp=70, brasas=1, mapa=[400, 1210], ouvidas=list(REVELADO)))
    for cidade, casos in {'vila': [['menina', 1589.0598733667093, 712.1948823296046], ['maga', 1512.4, 951], ['guarda', 1311.5, 749.2]],
                          'ruinas': [['boticaria', 448.1, 1187.3], ['ferreira', 2205.9, 1216.4], ['coveira', 2303.1, 889.7]]}.items():
        t.pg.evaluate("c => { jogo.scene.getScenes(true).forEach((s) => s.scene.stop()); setTimeout(() => jogo.scene.start('Cidade', { cidade: c }), 80); }", cidade)
        t.pg.wait_for_function("c => ativa('Cidade') && cena('Cidade').qual === c && cena('Cidade').passeio", arg=cidade, timeout=20000)
        presos = t.pg.evaluate("""casos => { const s = cena('Cidade'), e = s.passeio, ruins = []; s.scene.pause();
          let chegou; s.vida.passar = () => {}; s.bandos = []; s.agir = () => { chegou = true; }; // o resto é o update da cena
          for (const [quem, x, y] of casos) for (const dt of [8, 16.7, 25, 33.4, 50]) {
            const [mx, my] = s.cfg.moradores[quem].map((v) => v * s.cfg.escala), [ax, ay] = quem === 'menina' ? [-60, -25] : [0, 0], b = { x: mx + ax, y: my + ay }; // ela anda até 70 px de casa
            e.parar(); e.x = x; e.y = y; e.rastro = [{ x, y }]; chegou = false; s.alvo = b; s.ir(b.x, b.y);
            let fora = !s.livre(x, y) || !s.livre(b.x, b.y) || e.dist(b) < 95;
            for (let q = 0; q < 1500 && !chegou; q++) { s.update(0, dt); fora ||= !s.livre(e.x, e.y); if (q === 60 && e.x === x && e.y === y) break; }
            if (fora || !chegou) ruins.push([quem, dt, Math.round(e.x), Math.round(e.y), fora]); }
          return ruins; }""", casos)
        assert not presos, (cidade, presos)


# ---- Mina na história: fases 5 e 6 (etapas 16 a 23), o mapa em duas partes e a 3ª brasa ----
FEITAS_MINA = {'mapa1': {'p': {}, 'feita': True}, 'mapa2': {'p': {}, 'feita': True}}


def salvo_fases(etapa, **k):
    """Salvo de hoje já na Mina, com a turma, as cidades livres e as missões antigas entregues."""
    return salvo(**{'versao': 5, 'liberados': GRUPO, 'etapa': etapa, 'xp': todos(6750), 'brasas': 2, 'torre': 'aberta', 'mapa': None, 'mapaLargo': True, 'ouvidas': list(REVELADO),
                    'bandos': {'ruinas': [0, 1, 2]}, 'moedas': 100, 'fim2Contado': True, 'fim3Contado': True, 'fim4Contado': True, 'fim5Contado': etapa >= 20,
                    'missoes': {'pessoas': {**SEM_MISSOES['pessoas'], **RUINAS_FEITAS['pessoas']}}, **k})


# vence a etapa em que se está com a config dela (os chefes entram sem abrir a luta)
VENCER_ETAPA = """async () => { const m = await import('/js/progresso.js'), { ETAPAS } = await import('/js/dados.js'), e = ETAPAS[m.jogo.etapa];
  m.vencer(e.chefe ?? e.luta, { herois: m.jogo.grupo.map((cls) => ({ cls, vivo: true, vida: 10, max: 60, mp: 5 })) }); return [m.jogo.etapa, m.jogo.brasas]; }"""
CONVERSA_DE = "async (c) => (await import('/js/falas.js')).CONVERSAS[c].map(([, f]) => f)"


def fases_salvo(p, pasta):
    """Salvo antigo parado na etapa 16 segue de lá, com a seta no lugar 16 e sem ouvir de novo o fim da fase 4; quem não o ouviu, ouve no lugar 15."""
    velho = json.loads(salvo_fases(16))
    for k in ('fim5Contado', 'fim6Contado'):
        velho.pop(k, None)
    t = Tela(p, pasta, json.dumps(velho))
    j = t.pg.evaluate(LER)
    assert (j['etapa'], j['brasas'], j['fim4Contado'], j['fim5Contado'], j['fim6Contado']) == (16, 2, True, False, False), j
    continuar_no_titulo(t, 'Mapa')
    assert t.pg.evaluate("(() => { const m = cena('Mapa'), o = m.objetivo(); return [o.i, o.aberto, m.seta.visible]; })()") == [16, True, True]
    assert not t.pg.evaluate("jogo.scene.isActive('Dialogo')")
    t.fechar()
    t = Tela(p, pasta, salvo_fases(16, fim4Contado=False))
    continuar_no_titulo(t, 'Vila')
    assert t.pg.evaluate("cena('Vila').n") == 15
    assert [f for _, f in ouvir_tudo(t)] == t.pg.evaluate(CONVERSA_DE, 'f4-fim')
    assert t.dados()['fim4Contado'] and not t.dados()['fim5Contado']
    t.fechar()


def fases_luta(p, pasta, etapa):
    """No celular: o lugar da etapa, o caminho a pé, a conversa, a luta no cenário da fase e a vitória que leva à etapa seguinte."""
    t = Tela(p, pasta, salvo_fases(etapa), **CELULAR)
    t.ir('Vila')
    t.pg.wait_for_timeout(600)
    fundo = ('mina' if etapa < 20 else 'mina-orcs') + ('', '-2', '-3', '')[etapa % 4]
    n, f, x, y = t.pg.evaluate("(() => { const v = cena('Vila'); return [v.n, v.lugar.fundo, ...v.lugar.saida]; })()")
    assert (n, f) == (etapa, fundo), (n, f)
    assert t.pg.evaluate("""(() => { const l = cena('Vila').lugar, q = new Phaser.Geom.Polygon(l.chao.flat()), [a, b] = [l.inicio, l.saida];
      return [...Array(51)].every((_, i) => q.contains(a[0] + (b[0] - a[0]) * i / 50, a[1] + (b[1] - a[1]) * i / 50)); })()""")
    t.foto(f'f-lugar-{etapa}')
    q = t.pg.evaluate("(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.x, r.y, r.width]; })()")
    t.pg.evaluate("acelerar(3)")
    t.pg.touchscreen.tap(q[0] + x * q[2] / 1280, q[1] + (y - 55) * q[2] / 1280)
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
    t.pg.evaluate("acelerar(1)")
    nome = f"f{5 if etapa < 20 else 6}-luta{etapa % 4 + 1}"
    assert [f for _, f in ouvir_tudo(t)] == t.pg.evaluate(CONVERSA_DE, nome)
    t.cena('Turnos')
    t.pg.wait_for_function("() => cena('Turnos').bs?.[0].visible", timeout=12000)
    t.pg.wait_for_timeout(500)
    quais = t.pg.evaluate("cena('Turnos').inimigos.map((e) => e.tex)")
    assert 2 <= len(quais) <= 3 and all(('golem' in q) if etapa < 20 else q.startswith('orc-') for q in quais), quais
    assert t.pg.evaluate("(k) => !!cena('Turnos').children.list.find((o) => o.texture?.key === k)", fundo)
    t.foto(f'f-luta-{etapa}')
    t.pg.evaluate(VENCER_BANDO)
    t.cena('Resultado', 12000)
    assert t.dados()['etapa'] == etapa + 1 and t.dados()['brasas'] == 2, t.dados()
    t.fechar()


def fases_chefe(p, pasta, fase):
    """A vitória sobre cada chefe: o fim da fase é contado uma vez, no lugar dele; só o Xamã dá a 3ª brasa."""
    etapa, chave, marca, brasas = (19, 'f5-fim', 'fim5Contado', 2) if fase == 5 else (23, 'f6-fim', 'fim6Contado', 3)
    t = Tela(p, pasta, salvo_fases(etapa, missoes={'pessoas': {**SEM_MISSOES['pessoas'], **FEITAS_MINA}}))
    assert t.pg.evaluate(VENCER_ETAPA) == [etapa + 1, brasas]
    continuar_no_titulo(t, 'Vila')
    assert t.pg.evaluate("cena('Vila').n") == etapa
    assert [f for _, f in ouvir_tudo(t, f'f-{chave}', (1,))] == t.pg.evaluate(CONVERSA_DE, chave)
    assert t.dados()[marca]
    t.pg.reload()
    t.preparar()
    continuar_no_titulo(t, 'Mapa')
    assert not t.pg.evaluate("jogo.scene.isActive('Dialogo')")
    assert t.pg.evaluate("[cena('Mapa').objetivo().i, cena('Mapa').seta.visible]") == [etapa + 1, True]  # depois do Xamã vem a Montanha
    t.fechar()


def fases_historia(p, pasta, fase, cai):
    """O chefe aberto pela história, no celular: a pé até ele, a conversa, a luta, e a vitória, que leva à etapa seguinte; com `cai`, a derrota e o "Tentar de novo"."""
    etapa, chefe, brasas = (19, 'iron-golem', 2) if fase == 5 else (23, 'orc-shaman', 3)
    t = Tela(p, pasta, salvo_fases(etapa, missoes={'pessoas': {**SEM_MISSOES['pessoas'], **RUINAS_FEITAS['pessoas'], **FEITAS_MINA}}), **CELULAR)
    t.ir('Vila')
    t.pg.wait_for_timeout(600)
    n, x, y = t.pg.evaluate("[cena('Vila').n, ...cena('Vila').lugar.saida]")
    assert n == etapa
    t.pg.evaluate("acelerar(3)")
    toque(t, x, y - 55)
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
    t.pg.evaluate("acelerar(1)")
    assert [f for _, f in ouvir_tudo(t)] == t.pg.evaluate(CONVERSA_DE, f'f{fase}-chefe')
    t.cena('Tatico')
    t.pg.evaluate("window.S = cena('Tatico'); 0")
    if fase == 5:
        assert [f for _, f in ouvir_tudo(t)] == t.pg.evaluate(CONVERSA_DE, 'f5-brasas')
    for vez in (1, 2) if cai else (2,):  # na primeira o grupo cai
        if fase == 5:
            t.pg.wait_for_function("() => S.escolha", timeout=9000)
            assert not t.pg.evaluate("jogo.scene.isActive('Dialogo')")
            t.pg.wait_for_timeout(300)
            toque(t, 640 - 336, 348)
            toque(t, 640, 532, 300)
        t.pg.wait_for_function("() => !S.ocupado && !S.fim", timeout=9000)
        assert t.pg.evaluate("[S.chefe.tex, S.etapa, S.vivos(true).length, S.portador?.cls ?? null]") == [chefe, etapa, 4, GRUPO[0] if fase == 5 else None]
        t.foto(f'f-historia-{fase}-{vez}')
        if vez == 1:
            t.pg.evaluate("S.vivos(true).forEach((u) => { u.vivo = false; u.vida = 0; }); S.acabou(); 0")
            t.pg.wait_for_function("() => S.children.list.some((o) => o.list?.[1]?.text === 'Tentar de novo')", timeout=9000)
            assert t.dados()['etapa'] == etapa and t.dados()['brasas'] == 2, t.dados()
            t.pg.wait_for_timeout(500)
            toque(t, 640 - 180, 430)
            t.pg.wait_for_function("() => !S.fim && S.chefe?.vivo && S.vivos(true).length === 4", timeout=9000)
    if cai:
        t.fechar()
        return
    t.pg.evaluate("S.chefe.vida = 0; S.chefe.vivo = false; S.acabou(); 0")
    t.cena('Resultado', 12000)
    d = t.dados()
    assert (d['etapa'], d['brasas']) == (etapa + 1, brasas), d
    t.pg.wait_for_timeout(1500)
    t.foto(f'f-historia-{fase}-3')
    t.fechar()


def fases_forja(p, pasta, brasas):
    """Com a 3ª brasa a forja da Mina acende, o Fundidor atende e a Vila e as Ruínas passam à fala nova; a chamada das forjas muda."""
    etapa = 24 if brasas == 3 else 23
    t = Tela(p, pasta, salvo_fases(etapa, brasas=brasas, fim6Contado=True))
    t.pg.evaluate("jogo.scene.start('Cidade', { cidade: 'mina' }); 0")
    t.cena('Cidade')
    t.pg.wait_for_timeout(600)
    apagada = t.pg.evaluate("!!cena('Cidade').children.list.find((o) => o.texture?.key === 'cidade-mina-forja-apagada')")
    loja = t.pg.evaluate("import('/js/cidades.js').then((m) => import('/js/progresso.js').then((p) => m.lojaAberta('fundidor', p.jogo.brasas)))")
    assert (apagada, loja) == (brasas < 3, brasas >= 3)
    t.foto(f'f-forja-{brasas}')
    falas = t.pg.evaluate("import('/js/falas.js').then((m) => ['aprendiz', 'guarda', 'ferreira'].map((q) => m.falaDe(q, %d)))" % brasas)
    novas = ['Chegou o primeiro carro de ferro. Varri o chão para receber. Força do hábito.', 'O povo da mina voltou para casa. Deixou uma panela e um primo.',
             'Três forjas acesas. Enfim tenho concorrente para falar mal.']
    assert (falas == novas) == (brasas == 3) and not (brasas == 2 and set(falas) & set(novas)), falas
    chamada = prog(t, """const p = m.jogo.missoes.pessoas; const ver = (q, passo) => { p.chamada = { p: { passo }, feita: false }; return m.missaoCom(q).falas.map(([, f]) => f); };
      return [ver('fundidor', 2), ver('porteiro', 5)];""")
    assert chamada == ([['Acesa. Diga que o golem voltou ao carro, e eu, ao martelo.'], ['Três acesas, três frias, contando a daqui.', 'Vou anotar na porta. Assim ele vê quando chegar.']] if brasas == 3 else
                       [['Fria. Diga que a culpa é do golem.'], ['Duas acesas, quatro frias, contando a daqui.', 'Vou anotar na porta. Assim ele vê quando chegar.']]), chamada
    t.fechar()


def falar(t, cidade, quem):
    """Abre a cidade, fala com o morador como no toque e devolve as frases."""
    t.pg.evaluate("c => { jogo.scene.getScenes(true).forEach((s) => s.scene.stop()); setTimeout(() => jogo.scene.start('Cidade', { cidade: c }), 80); }", cidade)
    t.pg.wait_for_timeout(150)
    t.cena('Cidade')
    t.pg.wait_for_timeout(300)
    t.pg.evaluate("q => { acelerar(4); const s = cena('Cidade'); s.agir(s.pontos.find((o) => o.quem === q)); }", quem)
    frases = [f for _, f in ouvir_tudo(t)]
    t.pg.wait_for_timeout(500)
    t.pg.evaluate("acelerar(1)")
    return frases


def mapa_em_curso(missao, **p):
    """As missões com essa em andamento, como a parte anterior a deixou."""
    prontas = {'mapa1': FEITAS_MINA['mapa1'], 'derruba': {'p': {}, 'feita': True}} if missao == 'mapa2' else {}
    return {'missoes': {'pessoas': {**SEM_MISSOES['pessoas'], **RUINAS_FEITAS['pessoas'], **prontas, missao: {'p': p, 'feita': False}}}}


# A primeira folha em três partes: cada uma começa com o que a anterior confere no fim.
def fases_mapa1_pede(p, pasta):
    """A primeira folha: só a partir da etapa 20."""
    t = Tela(p, pasta, salvo_fases(19))
    assert prog(t, "return [m.missaoCom('aprendiz'), m.missaoCom('ferreira')];") == [None, None]
    t.fechar()
    t = Tela(p, pasta, salvo_fases(20))
    assert prog(t, "return m.missaoCom('ferreira');") is None  # falta a primeira folha
    frases = falar(t, 'vila', 'aprendiz')
    assert frases == ['Varrendo, achei um baú do baixinho. Sem ferragem: slime comeu.', 'Deixei aí quando saí. Tinha um canudo de ferro com uma folha da mina.',
                      'Comeram com folha e tudo. O Ancião viu para onde foram.', 'Batam onde quiser, menos no núcleo. Furou o núcleo, furou a folha.'], frases
    assert t.pg.evaluate("cena('Cidade').curso.map((o) => o.text)")[0] == 'A primeira folha 0/4'
    assert t.dados()['missoes']['pessoas']['mapa1'] == {'p': {}, 'feita': False}, t.dados()['missoes']
    t.fechar()


def fases_mapa1_conta(p, pasta):
    """O Ancião conta dos bandos, e valem três diferentes de slimes, sem acerto no núcleo."""
    t = Tela(p, pasta, salvo_fases(20, **mapa_em_curso('mapa1')))
    assert falar(t, 'vila', 'anciao') == ['Três bandos puxando um canudo. Um levou. Qual, eu não sei.', 'Diga ao baixinho que gaveta existe. Slime não abre gaveta.']
    vencer = lambda inimigos, n=0, solta=True, **f: t.pg.evaluate(VENCER, [inimigos, solta, n, f, True])['pessoas']['mapa1']['p']
    assert vencer(['green-slime'], n=1, nucleo=1) == {'passo': 1, 'bandos': []}  # acertou o núcleo
    nada = {'passo': 1, 'bandos': []}
    assert vencer(['stone-golem'], n=2) == nada and vencer(['green-slime'], solta=False) == nada
    for n in (3, 3, 4):
        v = vencer(['green-slime', 'blue-slime'], n=n)
    assert v == {'passo': 1, 'bandos': [3, 4]}, v
    assert prog(t, "return m.missaoCom('aprendiz');") is None
    assert vencer(['blue-slime'], n=5) == {'passo': 1, 'bandos': [3, 4, 5]}
    t.fechar()


def fases_mapa1_entrega(p, pasta):
    """Com os três bandos, o Aprendiz recebe a folha e paga."""
    t = Tela(p, pasta, salvo_fases(20, **mapa_em_curso('mapa1', passo=1, bandos=[3, 4, 5])))
    antes = t.dados()
    assert falar(t, 'vila', 'aprendiz') == ['Está inteira. Babada, mas inteira.', 'É a porta da frente do clã. O resto está na segunda folha, que ficou lá.',
                                            'Um mineiro fugido disse que pagou um conserto nas Ruínas com papel velho.']
    j = t.dados()
    assert (j['moedas'] - antes['moedas'], j['xp']['warrior'] - antes['xp']['warrior'], j['missoes']['pessoas']['mapa1']['feita']) == (90, 150, True), j
    t.fechar()


def fases_mapa2_pede(p, pasta):
    """O túnel de serviço: a Ferreira pede depois da primeira folha."""
    t = Tela(p, pasta, salvo_fases(20, missoes={'pessoas': {**SEM_MISSOES['pessoas'], 'mapa1': FEITAS_MINA['mapa1'], 'derruba': {'p': {}, 'feita': True}}}))
    frases = falar(t, 'ruinas', 'ferreira')
    assert frases == ['Papel de mineiro? Calça a minha bigorna. A boca do túnel virou graxa.', 'Túnel do entulho. Nunca usei. Carregar entulho era serviço dos outros.',
                      'Orc amola onde acha pedra. Aparem seis golpes e me tragam o aço marcado.'], frases
    assert t.dados()['missoes']['pessoas']['mapa2'] == {'p': {}, 'feita': False}, t.dados()['missoes']
    t.fechar()


def fases_mapa2_conta(p, pasta):
    """Conta aparo só em luta com orc, a da história incluída."""
    t = Tela(p, pasta, salvo_fases(20, **mapa_em_curso('mapa2')))
    vencer = lambda inimigos, solta=True, **f: t.pg.evaluate(VENCER, [inimigos, solta, 0, f, True])['pessoas']['mapa2']['p']
    assert vencer(['stone-golem'], aparos=4) == {} and vencer(['green-slime'], aparos=4) == {}
    assert vencer(['orc-warrior', 'orc-berserker'], solta=False, aparos=2) == {'aparos': 2}
    # a vitória de cima, fora do mapa, já era a da etapa 20: esta é a da 21
    assert t.pg.evaluate(VENCER_ETAPA.replace('m.vencer(', "m.fotografarLuta(null); for (let i = 0; i < 3; i++) m.marcar('aparos'); m.vencer("))[0] == 22
    assert t.dados()['missoes']['pessoas']['mapa2']['p'] == {'aparos': 5}, t.dados()['missoes']  # a luta da história conta
    assert vencer(['orc-warrior'], aparos=9) == {'aparos': 6}
    t.fechar()


def fases_mapa2_entrega(p, pasta):
    """Com os seis aparos, a Ferreira marca o túnel na folha e paga."""
    t = Tela(p, pasta, salvo_fases(22, **mapa_em_curso('mapa2', aparos=6)))
    antes = t.dados()
    assert falar(t, 'ruinas', 'ferreira') == ['Lasca cinza, veio branco. É a pedreira de baixo, atrás dos trilhos.', 'Volto para casa e entro pela porta do lixo.',
                                              'Marquei na folha. Agora me arrumem outra coisa para calçar a bigorna.']
    j = t.dados()
    assert (j['moedas'] - antes['moedas'], j['xp']['warrior'] - antes['xp']['warrior'], j['missoes']['pessoas']['mapa2']['feita']) == (110, 200, True), j
    t.fechar()


def fases_seta(p, pasta, metade):
    """Na etapa 23 sem o mapa: a seta leva à Vila ou às Ruínas, some com a missão em curso, e o Xamã só aparece com a segunda folha entregue."""
    t = Tela(p, pasta, salvo_fases(23), **CELULAR)
    ver = """(() => { const m = cena('Mapa'), o = m.objetivo(); return { vai: o ? o.cidade ?? o.i : null, seta: m.seta.visible, marcas: m.marcas,
      xama: !!m.children.list.find((c) => c.texture?.key === 'lugar-mapa-23'), aberto: m.lugares[23].aberto }; })()"""
    feita, cumprida1 = {'p': {}, 'feita': True}, {'p': {'passo': 1, 'bandos': [1, 2, 3]}, 'feita': False}
    casos = (({}, 0, []), ({'mapa1': {'p': {'passo': 1}, 'feita': False}}, None, []), ({'mapa1': cumprida1}, 0, []),
                                                ({'mapa1': feita}, 'ruinas', ['porta']), ({'mapa1': feita, 'mapa2': {'p': {'aparos': 2}, 'feita': False}}, None, ['porta']),
                                                ({'mapa1': feita, 'mapa2': {'p': {'aparos': 6}, 'feita': False}}, 'ruinas', ['porta']), ({'mapa1': feita, 'mapa2': feita}, 23, ['porta', 'tunel']))
    assert len(casos) == 7
    for i, (pessoas, vai, marcas) in list(enumerate(casos))[:4] if metade == 1 else list(enumerate(casos))[4:]:
        prog(t, "m.jogo.missoes.pessoas = %s; return 0;" % json.dumps(pessoas))
        t.ir('Mapa')
        t.pg.wait_for_timeout(250)
        r = t.pg.evaluate(ver)
        assert r == {'vai': vai, 'seta': vai is not None, 'marcas': marcas, 'xama': vai == 23, 'aberto': vai == 23}, (i, pessoas, r)
    t.fechar()


def fases_seta_lugares(p, pasta):
    """Os lugares da Mina e da Montanha no mapa, com o mapa já inteiro."""
    t = Tela(p, pasta, salvo_fases(23, missoes={'pessoas': dict(FEITAS_MINA)}), **CELULAR)
    t.ir('Mapa')
    t.pg.wait_for_timeout(250)
    # os doze lugares da Mina e da Montanha: em chão que se pisa, longe um do outro e do alcance de quem anda solto
    assert t.pg.evaluate("""(() => { const m = cena('Mapa'), l = m.lugares.slice(16), casas = m.cache.json.get('mapa').slimes.map((s) => s.em);
      return l.length === 12 && l.every((a) => m.livre(a.x, a.y) && l.every((b) => a === b || Math.hypot(a.x - b.x, a.y - b.y) > 110)
        && casas.every(([x, y]) => ((a.x - x) / 131) ** 2 + ((a.y - y) / 106) ** 2 > 1)); })()""")
    t.pg.evaluate("(() => { const m = cena('Mapa'), c = m.cameras.main; m.soltos = []; c.stopFollow(); c.centerOn(1750, 330); })()")
    t.pg.wait_for_timeout(300)
    t.foto('f-mapa-mina')
    t.fechar()


def fases_seta_leva(p, pasta):
    """Sem o mapa não há chefe no lugar dele, e a seta, tocada, leva até a Vila."""
    t = Tela(p, pasta, salvo_fases(23), **CELULAR)
    prog(t, "m.jogo.missoes.pessoas = {}; return 0;")
    t.ir('Vila')  # sem o mapa não há chefe esperando no lugar
    assert t.pg.evaluate("[cena('Vila').n, cena('Vila').pontos.length]") == [23, 0]
    # e a seta, tocada, leva de fato até a Vila
    prog(t, "m.jogo.mapa = [1125, 370]; return 0;")
    t.ir('Mapa')
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.soltos = []; m.baus = []; acelerar(8); m.irAoObjetivo({ downTime: m.input.activePointer.downTime }); })()")
    t.cena('Cidade', 15000)
    assert t.pg.evaluate("cena('Cidade').qual") == 'vila'
    t.fechar()


# ---- os chefes da Mina: Golem de Ferro e Orc Xamã ----
SEM_FALTA = "S.children.list.every((o) => o.texture?.key !== '__MISSING')"
ANDA = "window.pronto = 0; %s.then((x) => { window.res = x; pronto = 1; }); 0"
CAI = ANDA % "(async () => { const antes = S.vivos(true).map((u) => u.vida), dentro = S.vivos(true).map((u) => S.marca.area.has(u.c + ',' + u.r)); await S.cuspir(); return [dentro, S.vivos(true).map((u, i) => u.vida < antes[i])]; })()"
TEM = "(p) => S.children.list.some((o) => o.visible && o.texture?.key.startsWith(p))"


def na_mina(p, pasta, chefe, grupo=GRUPO, **ctx):
    "O jogo com o grupo no nível 14, já na luta do chefe."
    t = Tela(p, pasta, salvo(versao=4, etapa=15, xp=9950, mapa=None, grupo=grupo), **ctx)
    abrir_chefe(t, chefe)
    return t


def abrir_chefe(t, chefe):
    t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
    t.pg.wait_for_timeout(80)
    t.pg.evaluate("(chefe) => { jogo.scene.start('Tatico', { chefe }); window.S = jogo.scene.getScene('Tatico'); }", chefe)
    t.cena('Tatico')


def toque(t, x, y, ms=200):
    "Toca no ponto `x`, `y` do jogo, onde quer que o quadro esteja no aparelho."
    r = t.pg.evaluate("(() => { const r = jogo.canvas.getBoundingClientRect(); return [r.x, r.y, r.width / 1280]; })()")
    t.pg.touchscreen.tap(r[0] + x * r[2], r[1] + y * r[2])
    t.pg.wait_for_timeout(ms)


def levar_brasas(t, i=0, n=4, foto=None):
    "Ouve a conversa e leva as brasas com o herói `i` de `n`."
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
    t.conversa()
    t.pg.wait_for_function("() => cena('Tatico').escolha", timeout=5000)
    t.pg.wait_for_timeout(200)
    t.clicar(640 - (n - 1) * 112 + i * 224, 348)
    if foto:
        t.foto(foto)
    t.clicar(640, 532, 300)
    assert t.pg.evaluate("[cena('Tatico').escolha, cena('Tatico').ocupado]") == [None, False]


def chefes_brasas(p, pasta):
    "A conversa, a tela com um retrato por herói, o portador batendo mais forte; na repetição, só a tela."
    t = na_mina(p, pasta, 'iron-golem')
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
    assert t.pg.evaluate("[cena('Dialogo').linhas.map((l) => l[0]), S.ocupado, S.escolha]") == [['mage', 'rogue'], True, None]
    t.foto('mina-brasas-1-conversa')
    t.conversa()
    t.pg.wait_for_function("() => S.escolha", timeout=5000)
    t.pg.wait_for_timeout(200)
    r = t.pg.evaluate("[S.escolha.titulo.text, S.escolha.cartas.map((c) => c.retrato.texture.key), S.escolha.levar.list[1].text, S.escolha.levar.ligado]")
    assert r == ['Quem leva as brasas?', [f'retrato-{c}' for c in GRUPO], 'Levar', False], r
    t.foto('mina-brasas-2-tela')
    t.clicar(640, 532, 300)  # sem escolher, não leva
    t.clicar(240 + 64 * 2.5, 176 + 64 * 2.5)  # nem o tabuleiro por baixo responde
    assert t.pg.evaluate("[!!S.escolha, S.sel, S.portador]") == [True, None, None]
    t.clicar(640 + 1.5 * 224, 348)
    t.foto('mina-brasas-3-escolhido')
    t.clicar(640, 532, 400)
    forca = "Promise.all([import('/js/dados.js'), import('/js/progresso.js')]).then(([d, p]) => S.vivos(true).map((u) => u.atk / d.atributos(u.cls, p.nivelDoHeroi(u.cls), p.jogo.veste[u.cls]).atk))"
    assert t.pg.evaluate("[S.portador.cls, S.escolha, S.ocupado]") == ['dwarf', None, False]
    assert [round(x, 3) for x in t.pg.evaluate(forca)] == [1, 1, 1, 1.25]
    t.pg.wait_for_timeout(300)
    t.foto('mina-brasas-4-brilho')
    assert t.pg.evaluate("S.brilho.commandBuffer.length > 0")
    abrir_chefe(t, 'iron-golem')  # o "Tentar de novo"
    t.pg.wait_for_function("() => S.escolha || jogo.scene.isActive('Dialogo')", timeout=5000)
    assert t.pg.evaluate("[jogo.scene.isActive('Dialogo'), !!S.escolha, S.portador]") == [False, True, None]
    assert t.pg.evaluate("S.reabrir") == {'chefe': 'iron-golem'}
    t.fechar()


def chefes_brasas_um(p, pasta):
    "Com um herói só: sem conversa e sem tela, ele é o portador."
    t = na_mina(p, pasta, 'iron-golem', grupo=['warrior'])
    t.pg.wait_for_function("() => S.portador", timeout=5000)
    t.pg.wait_for_timeout(400)
    r = t.pg.evaluate("Promise.all([import('/js/dados.js'), import('/js/progresso.js')]).then(([d, p]) => { const u = S.portador, a = d.atributos('warrior', p.nivelDoHeroi('warrior'), p.jogo.veste.warrior); return [u.cls, S.vivos(true).length, jogo.scene.isActive('Dialogo'), S.escolha, S.ocupado, +(u.atk / a.atk).toFixed(3)]; })")
    assert r == ['warrior', 1, False, None, False, 1.25], r
    t.fechar()


def chefes_retrato(p, pasta):
    "O Golem de Ferro fala com o retrato dele, no iPhone deitado."
    t = Tela(p, pasta, salvo(versao=4, etapa=15, mapa=None), user_agent=IPHONE, **CELULAR)
    t.ir('Vila')
    t.pg.evaluate("import('/js/interface.js').then((m) => { m.conversar(jogo.scene.getScene('Vila'), [['iron-golem', 'Mestre saiu. Guardo o lugar.']]); }); 0")
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo') && cena('Dialogo').seta?.visible", timeout=9000)
    r = t.pg.evaluate("(() => { const d = cena('Dialogo'); return [d.retrato.texture.key, d.retrato.visible, Math.round(d.retrato.displayHeight), d.nome.text]; })()")
    assert r == ['retrato-iron-golem', True, 250, 'Golem de Ferro'], r
    t.foto('mina-retrato-golem')
    t.fechar()


def chefes_brasas_novo(p, pasta):
    "Sem recarregar a página, um jogo novo e o jogo trazido de outra conta ouvem a conversa das brasas."
    t = na_mina(p, pasta, 'iron-golem')
    levar_brasas(t)
    ouve = "() => S.escolha || jogo.scene.isActive('Dialogo')"
    abrir_chefe(t, 'iron-golem')
    t.pg.wait_for_function(ouve, timeout=5000)
    assert not t.pg.evaluate("jogo.scene.isActive('Dialogo')"), 'o mesmo jogo não repete a conversa'
    for como in ("m.comecarNovo()", "m.trazer(m.lerArquivo(JSON.stringify(m.jogo)))"):
        t.ir('Titulo')
        t.pg.evaluate("(grupo) => import('/js/progresso.js').then((m) => { %s; Object.assign(m.jogo, { liberados: [...grupo], grupo: [...grupo] }); })" % como, GRUPO)
        abrir_chefe(t, 'iron-golem')
        t.pg.wait_for_function(ouve, timeout=5000)
        assert t.pg.evaluate("jogo.scene.isActive('Dialogo')"), como
        levar_brasas(t)
    assert not [k for k in t.dados() if 'ouvi' in k.lower() and k != 'ouvidas'] and t.dados()['ouvidas'] == []
    t.fechar()


def chefes_golem(p, pasta):
    "Punho de ferro, Pisão e Queda de pedras: a área anunciada é a que fere, com os desenhos do golem."
    t = na_mina(p, pasta, 'iron-golem')
    levar_brasas(t)
    t.pg.evaluate(B_CHEFE)
    assert t.pg.evaluate("[S.chefe.tex, S.chefe.tam, S.nomeChefe.text]") == ['iron-golem', 2, 'Golem de Ferro']
    t.pg.evaluate("por(S.chefe, 8, 2); por(h.warrior, 2, 2); por(h.mage, 8, 0); por(h.rogue, 0, 6); por(h.dwarf, 8, 5)")
    for i, (tipo, nome, casas, sinal) in enumerate((('punho', 'Punho de ferro', 16, 'fx-punho-ferro'), ('giro', 'Pisão', 20, None), ('chuva', 'Queda de pedras', None, 'fx-pedra'))):
        r = t.pg.evaluate("(i) => { S.marcadas = i; S.marcar(); return [S.marca.tipo, S.marca.area.size]; }", i)
        assert r[0] == tipo and (casas is None or r[1] == casas), r
        t.pg.wait_for_timeout(200)
        assert t.pg.evaluate("S.nomeMarca.text") == nome
        t.foto(f'mina-golem-{i}-marca')
        y = t.pg.evaluate("S.chefe.spr.y")
        t.pg.evaluate(CAI)
        if sinal:
            t.pg.wait_for_function(TEM, arg=sinal, timeout=4000)
        else:
            t.pg.wait_for_function("(y) => S.chefe.spr.y < y - 20", arg=y, timeout=4000)  # o pulo do pisão
        assert t.pg.evaluate(SEM_FALTA) and not t.pg.evaluate(TEM, 'fx-brasa') and not t.pg.evaluate(TEM, 'fx-punho-1')
        t.foto(f'mina-golem-{i}-golpe')
        t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
        dentro, feriu = t.pg.evaluate('window.res')
        assert dentro == feriu and any(dentro), (tipo, dentro, feriu)
    r = t.pg.evaluate("(async () => { h.mage.vida = 900; await S.bater(S.chefe, h.mage); return [900 - h.mage.vida > 0, S.chefe.spr.texture.key]; })()")
    assert r[0] and r[1].startswith(('iron-golem', 'folha-iron-golem')), r
    assert t.pg.evaluate(SEM_FALTA)
    t.fechar()


def chefes_golem_mira(p, pasta):
    "O golem persegue e bate em quem leva as brasas; Provocar vence; com o portador caído, volta ao alvo comum."
    t = na_mina(p, pasta, 'iron-golem')
    levar_brasas(t, 3)
    t.pg.evaluate(B_CHEFE)
    t.pg.evaluate("acelerar(3); window.vez = async () => { S.marca = null; S.rodada = 1; const v = Object.values(h).map((u) => u.vida); await S.vezDosInimigos(); return Object.values(h).filter((u, i) => u.vida < v[i]).map((u) => u.cls); }; 0")
    perto = "por(S.chefe, 6, 2); por(h.warrior, 5, 2); por(h.dwarf, 5, 3); por(h.mage, 0, 0); por(h.rogue, 0, 6); h.warrior.vida = 300; h.dwarf.vida = 900"
    assert t.pg.evaluate(f"(async () => {{ {perto}; return vez(); }})()") == ['dwarf'], 'com os dois ao alcance, bate no portador, e não no mais fraco'
    assert t.pg.evaluate(f"(async () => {{ {perto}; S.chefe.provocado = {{ por: h.warrior, turnos: 1 }}; return vez(); }})()") == ['warrior']
    marca = "(() => { S.marcadas = 0; S.marcar(); const m = [S.marca.c, S.marca.r]; S.marca = null; return m; })()"
    longe = "por(S.chefe, 7, 0); por(h.dwarf, 1, 5); por(h.warrior, 10, 5); por(h.mage, 0, 0); por(h.rogue, 11, 6)"
    assert t.pg.evaluate(f"(() => {{ {longe}; return {marca}; }})()") == [1, 5], 'a marca vai no portador'
    assert t.pg.evaluate(f"(() => {{ S.chefe.provocado = {{ por: h.warrior, turnos: 1 }}; const m = {marca}; S.chefe.provocado = null; return m; }})()") == [10, 5]
    d = "(u) => Math.min(...[[0, 0], [1, 0], [0, 1], [1, 1]].map(([i, j]) => Math.abs(S.chefe.c + i - u.c) + Math.abs(S.chefe.r + j - u.r)))"
    antes, depois = t.pg.evaluate(f"(async () => {{ {longe}; const d = {d}, a = d(h.dwarf); await vez(); return [a, d(h.dwarf)]; }})()")
    assert depois == antes - 3, (antes, depois)  # anda 3 casas
    antes, depois, brilho = t.pg.evaluate(f"(async () => {{ {longe}; h.dwarf.vivo = false; const d = {d}, a = d(h.warrior); await vez(); return [a, d(h.warrior), S.brilho.commandBuffer.length]; }})()")
    assert depois < antes and brilho == 0, (antes, depois, brilho)
    assert t.pg.evaluate("(async () => { por(S.chefe, 6, 2); por(h.warrior, 5, 2); por(h.mage, 5, 3); h.warrior.vida = 900; h.mage.vida = 200; return vez(); })()") == ['mage']
    t.fechar()


def chefes_xama(p, pasta):
    "Fogo verde, Chamar o clã e a Fogueira do clã: queima quem é herói e cura o orc parado nela, inclusive o Xamã."
    t = na_mina(p, pasta, 'orc-shaman')
    t.pg.evaluate(B_CHEFE)
    assert t.pg.evaluate("[S.chefe.tex, S.chefe.alc, S.chefe.tam, S.nomeChefe.text, S.portador]") == ['orc-shaman', 4, 1, 'Orc Xamã', None]
    t.pg.evaluate("por(S.chefe, 8, 3); por(h.warrior, 3, 3); por(h.mage, 0, 0); por(h.rogue, 0, 6); por(h.dwarf, 2, 2); S.chefe.provocado = { por: h.warrior, turnos: 9 }; 0")
    assert t.pg.evaluate("(() => { S.marcadas = 0; S.marcar(); return [S.marca.tipo, S.marca.area.size]; })()") == ['bola', 9]
    t.pg.wait_for_timeout(200)
    assert t.pg.evaluate("S.nomeMarca.text") == 'Fogo verde'
    t.pg.evaluate(CAI)
    t.pg.wait_for_function(TEM, arg='fx-bola-verde', timeout=4000)
    t.foto('mina-xama-1-fogo')
    assert not t.pg.evaluate(TEM, 'fx-bola-de-fogo')
    t.pg.wait_for_function(TEM, arg='fx-explosao-verde', timeout=4000)
    t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
    dentro, feriu = t.pg.evaluate('window.res')
    assert dentro == feriu == [True, False, False, True], (dentro, feriu)
    t.pg.evaluate("S.marcadas = 1; S.marcar()")
    t.pg.wait_for_function("() => S.batedores() === 2", timeout=8000)
    assert t.pg.evaluate("[S.aviso, S.vivos(false).filter((u) => u.tex === 'orc-warrior').length]") == ['Chamar o clã', 2]
    t.pg.wait_for_timeout(900)
    assert t.pg.evaluate("(() => { S.marcadas = 2; S.marcar(); return [S.marca.tipo, S.marca.area.size]; })()") == ['fogueira', 9]
    t.pg.wait_for_timeout(200)
    assert t.pg.evaluate("S.nomeMarca.text") == 'Fogueira do clã'
    t.pg.evaluate(CAI)
    t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
    dentro, feriu = t.pg.evaluate('window.res')
    assert dentro == feriu and any(dentro), (dentro, feriu)
    assert t.pg.evaluate("[S.fogo.turnos, S.fogo.area.size, S.fogo.cura]") == [2, 9, 0.06]
    t.pg.wait_for_timeout(300)
    assert t.pg.evaluate("S.labaredas.length === 27 && S.labaredas.every((o) => o.texture.key.startsWith('fx-chama-verde') && o.anims.isPlaying)")
    queima = "(async () => { const [um, outro] = S.vivos(false).filter((u) => u.tex === 'orc-warrior'); por(um, 3, 2); por(outro, 11, 6); por(S.chefe, 4, 4); for (const u of [um, outro, S.chefe]) { u.max = 1000; u.vida = 500; } for (const u of Object.values(h)) u.vida = 900; await S.queimar(); return [um.vida, outro.vida, S.chefe.vida, Object.values(h).map((u) => u.vida < 900), S.fogo?.turnos ?? 0]; })()"
    assert t.pg.evaluate(queima) == [560, 500, 560, [True, False, False, True], 1]
    t.foto('mina-xama-2-fogueira')
    assert t.pg.evaluate("(async () => { S.chefe.vida = 990; await S.queimar(); return [S.chefe.vida, S.fogo]; })()") == [1000, None]
    t.pg.wait_for_timeout(200)
    assert t.pg.evaluate("S.labaredas.length") == 0 and t.pg.evaluate(SEM_FALTA)
    t.fechar()


def chefes_aro(p, pasta, chefe):
    "O mago cai, o corpo fica com o cajado no chão, o aro queimado aparece nele e chia."
    t = na_mina(p, pasta, chefe)
    t.pg.evaluate(B_CHEFE)
    t.pg.evaluate("window.sons = []; const tocar = S.sound.play.bind(S.sound); S.sound.play = (k, c) => { sons.push(k); return tocar(k, c); }; 0")
    assert t.pg.evaluate("S.aro ?? null") is None
    t.pg.evaluate("import('/js/combate.js').then(async (m) => { await m.ferir(S, S.chefe, 99999); S.acabou(); }); 0")
    t.pg.wait_for_function("() => S.fim && S.aro", timeout=5000)
    t.pg.wait_for_timeout(1300)
    r = t.pg.evaluate("[S.aro.texture.key, S.aro.alpha, S.chefe.spr.alpha, S.chefe.spr.texture.key, sons.filter((k) => k === 'som-chiado').length]")
    assert r == ['aro', 1, 1, f'{chefe}-caido', 1], r
    t.foto(f'mina-aro-{chefe}')
    t.cena('Resultado')
    t.fechar()


def chefes_celular(p, pasta, alto, nome):
    "A escolha e as duas lutas no iPhone deitado: nada cortado e botão com área de toque."
    t = na_mina(p, pasta, 'iron-golem', user_agent=IPHONE, **{**CELULAR, 'viewport': {'width': 844, 'height': alto}})
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
    for _ in range(6):
        if not t.pg.evaluate("jogo.scene.isActive('Dialogo')"):
            break
        toque(t, 160, 690, 120)
    t.pg.wait_for_function("() => S.escolha", timeout=5000)
    t.pg.wait_for_timeout(300)
    r = t.pg.evaluate("(() => { const k = jogo.canvas.getBoundingClientRect().width / 1280, q = jogo.canvas.getBoundingClientRect(); const c = S.escolha.cartas[0].carta; return [q.x >= -1 && q.y >= -1 && q.right <= innerWidth + 1 && q.bottom <= innerHeight + 1, c.displayWidth * k, c.displayHeight * k, 84 * k]; })()")
    assert r[0] and r[1] >= 90 and r[2] >= 100 and r[3] >= 39, r
    toque(t, 640 - 3 * 112, 348)
    t.foto(f'mina-{nome}-1-escolha')
    toque(t, 640, 532 + 38, 500)  # na beirada de baixo do botão
    t.pg.wait_for_function("() => S.portador", timeout=3000)
    t.pg.evaluate("S.marcadas = 2; S.marcar()")
    t.pg.wait_for_timeout(500)
    t.foto(f'mina-{nome}-2-golem')
    abrir_chefe(t, 'orc-shaman')
    t.pg.wait_for_timeout(700)
    t.pg.evaluate("S.marcadas = 2; S.marcar(); 0")
    t.pg.evaluate("S.cuspir().then(() => { S.marcadas = 1; S.marcar(); }); 0")
    t.pg.wait_for_function("() => S.batedores() === 2", timeout=8000)
    t.pg.wait_for_timeout(900)
    t.foto(f'mina-{nome}-3-xama')
    t.fechar()


# O livro dos monstros: o que está escrito e desenhado nele (os botões entram pelo rótulo).
LIVRO = """(() => { const s = cena('Livro'), todos = (l) => l.flatMap((o) => o.list ? todos(o.list) : [o]), o = todos(s.children.list);
  return { textos: o.filter((x) => x.type === 'Text').map((x) => x.text), pagina: s.estado.pagina, foco: s.estado.foco, regioes: s.regioes,
    casas: s.casas.list.filter((c) => c.type === 'Container' && !c.rotular).map((c) => c.list.find((x) => x.type === 'Image' && !x.texture.key.startsWith('chapa'))?.texture.key ?? null)
      .filter((k, i) => i < 12) }; })()"""
# retângulo do desenho na tela e o menor lado, em pontos, das áreas de toque da cena
TOQUES = """(nome) => { const c = document.querySelector('canvas').getBoundingClientRect(), k = c.width / 1280, todos = (l) => l.flatMap((o) => [o, ...(o.list ? todos(o.list) : [])]);
  return todos(cena(nome).children.list).filter((o) => o.input?.enabled).map((o) => Math.min(o.input.hitArea.width, o.input.hitArea.height) * k); }"""
TAMANHOS = {'667': (667, 375), '844': (844, 390), '932': (932, 430), '1280': (1280, 720), 'iphone': (750, 342)}  # o último é o Safari deitado, com as barras
# tudo o que já caiu: todas as fraquezas dos slimes e dos goblins reveladas, o resto pela metade
ABATIDOS = {'green-slime': 34, 'blue-slime': 30, 'red-slime': 1, 'goblin-scout': 30, 'hopper-goblin': 31, 'skeleton-warrior': 17, 'temple-guard': 4,
            'orc-warrior': 12, 'orc-berserker': 5, 'stone-golem': 20, 'moss-golem': 1, 'goblin-mage': 1}
BASICOS = ['green-slime', 'blue-slime', 'goblin-scout', 'hopper-goblin', 'skeleton-warrior', 'temple-guard', 'orc-warrior', 'orc-berserker', 'stone-golem', 'moss-golem']


def abrir_livro(t):
    t.ir('Mochila')
    t.pg.wait_for_timeout(450)
    t.clicar(420, 42)
    t.cena('Livro')
    t.pg.wait_for_timeout(450)


def livro_vazio(p, pasta):
    """Sem nada derrotado: só o título, o botão e o Dano Mestre zerado, sem monstro, região ou legenda."""
    t = Tela(p, pasta, salvo(etapa=0))
    abrir_livro(t)
    d = t.pg.evaluate(LIVRO)
    assert sorted(d['textos']) == sorted(['Monstros', 'Voltar', 'Dano Mestre', '+0%']), d
    assert d['casas'] == [None] * 12 and d['regioes'] == [] and d['foco'] is None, d
    t.foto('li-vazio')
    t.fechar()


def livro_poucos(p, pasta):
    """Só o que já caiu aparece; o número e as fraquezas saem de `jogo.abates`, e o elite vencido soma no monstro base."""
    t = Tela(p, pasta, salvo(etapa=5, abates={'green-slime': 19, 'blue-slime': 3, 'red-slime': 1, 'goblin-scout': 25, 'orc-warrior': 12}))
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.vencer({ xp: 1, solta: true, inimigos: ['slime-geada'] }); }); 0")
    t.pg.wait_for_timeout(100)
    abrir_livro(t)
    d = t.pg.evaluate(LIVRO)
    assert d['casas'][:4] == ['green-slime', 'blue-slime', 'goblin-scout', 'orc-warrior'] and d['casas'][4:] == [None] * 8, d
    # o verde: 19 e mais o de Geada, com as duas primeiras fraquezas reveladas e a terceira por vir
    assert d['textos'].count('20') == 1 and d['textos'].count('?') == 1 and 'Slime Verde' in d['textos'] and 'Ponto forte' in d['textos'], d
    assert not any(n in d['textos'] for n in ('Slime de Geada', 'Slime Vermelho')), d
    assert d['regioes'] == [{'monstros': ['green-slime', 'blue-slime'], 'ganho': False}, {'monstros': ['goblin-scout'], 'ganho': False}, {'monstros': ['orc-warrior'], 'ganho': False}] and '+0%' in d['textos'], d
    barra = "(() => { const g = cena('Livro').ficha.list[0]; return g.commandBuffer.length; })()"
    assert t.pg.evaluate(barra) > 0
    t.foto('li-poucos')
    for i, (tex, n, fracas, proximas) in enumerate((('blue-slime', '3', 0, 3), ('goblin-scout', '25', 2, 1), ('orc-warrior', '12', 1, 1))):
        t.clicar(126 + (i + 1) * 136, 182, 200)
        d = t.pg.evaluate(LIVRO)
        icones = t.pg.evaluate("cena('Livro').ficha.list.filter((o) => o.texture?.key.startsWith('luta-')).map((o) => o.texture.key)")
        assert d['foco'] == tex and n in d['textos'] and d['textos'].count('?') == proximas, (tex, d)
        forte = 0 if tex == 'orc-warrior' else 1  # os da Mina não têm ponto forte
        assert len(icones) == fracas + forte and ('Ponto forte' in d['textos']) == bool(forte), (tex, icones, d)
    t.foto('li-mina')
    t.fechar()


def livro_todos(p, pasta):
    """Todos derrotados: os dez, sem chefe, as regiões ganhas batendo com o Dano Mestre; com mais de doze, páginas."""
    t = Tela(p, pasta, salvo(etapa=16, abates=ABATIDOS))
    abrir_livro(t)
    d = t.pg.evaluate(LIVRO)
    assert d['casas'] == BASICOS + [None] * 2 and '1/1' not in d['textos'], d
    assert [r['ganho'] for r in d['regioes']] == [True, True, False, False] and '+10%' in d['textos'], d
    for i, tex in enumerate(BASICOS):
        t.clicar(126 + (i % 4) * 136, 182 + (i // 4) * 136, 80)
        r = t.pg.evaluate("""(async () => { const dd = await import('/js/dados.js'), { jogo } = await import('/js/progresso.js'), s = cena('Livro'), m = s.estado.foco;
          return [m, String(jogo.abates[m]), dd.reveladas(jogo.abates, m).length, dd.INIMIGOS[m].fracos.length, s.ficha.list.filter((o) => o.text === '?').length, s.ficha.list.some((o) => o.text === String(jogo.abates[m]))]; })()""")
        assert r[0] == tex and r[1] == str(ABATIDOS[tex]) and r[4] == r[3] - r[2] and r[5], r
    t.foto('li-todos')
    # monstros de mentira, só para passar de uma página
    t.pg.evaluate("""(async () => { const dd = await import('/js/dados.js'), { jogo } = await import('/js/progresso.js');
      for (let i = 0; i < 4; i++) { const k = `teste-${i}`; dd.INIMIGOS[k] = { ...dd.INIMIGOS['blue-slime'], nome: k }; jogo.abates[k] = 1; jogo_tex(k); }
      function jogo_tex(k) { window.jogo.textures.addImage(k, window.jogo.textures.get('blue-slime').getSourceImage()); } })()""")
    abrir_livro(t)
    d = t.pg.evaluate(LIVRO)
    assert '1/2' in d['textos'] and d['casas'] == (BASICOS + ['teste-0', 'teste-1'])[:12], d
    t.clicar(480, 628, 200)
    d = t.pg.evaluate(LIVRO)
    assert '2/2' in d['textos'] and d['pagina'] == 1 and d['casas'] == ['teste-2', 'teste-3'] + [None] * 10 and d['foco'] == 'teste-2', d
    t.foto('li-pagina-2')
    t.clicar(180, 628, 200)
    assert t.pg.evaluate(LIVRO)['pagina'] == 0
    t.fechar()


def livro_volta(p, pasta):
    """Ir ao livro e voltar mantém o herói, a aba, a página e o item da Mochila, e o destino do Voltar dela."""
    i = lambda id, r='comum': {'id': id, 'r': r}
    t = Tela(p, pasta, salvo(versao=2, etapa=1, abates=ABATIDOS, veste={'warrior': {'arma': i('espada-gasta')}, 'mage': {'arma': i('cajado-galho')}},
                             bolsa=[i('mage-corpo-10', 'raro')] * 22))
    t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); jogo.scene.start('Mochila', { de: 'Grupo', cls: 'mage', volta: { de: 'Mapa' } }); }")
    t.cena('Mochila')
    t.pg.wait_for_timeout(450)
    t.clicar(897, 145)  # aba Roupas
    t.clicar(1010, 540)  # segunda página
    t.clicar(732, 244)  # o segundo item dela
    estado = "(() => { const s = cena('Mochila'), e = s.estado; return [e.cls, e.tipo, e.pagina, s.lista().findIndex((x) => x.chave === e.foco)]; })()"
    antes = t.pg.evaluate(estado)
    assert antes == ['mage', 'Roupas', 1, 19], antes
    for _ in range(3):
        t.clicar(420, 42)
        t.cena('Livro')
        t.pg.wait_for_timeout(450)
        t.clicar(1170, 42)
        t.cena('Mochila')
        t.pg.wait_for_timeout(450)
        assert t.pg.evaluate(estado) == antes, t.pg.evaluate(estado)
    # fechado, o livro não deixa objeto nem animação
    assert t.pg.evaluate("(() => { const s = cena('Livro'); return [s.children.length, s.tweens.getTweens().length, s.sys.updateList.length]; })()") == [0, 0, 0]
    t.foto('li-volta')
    t.clicar(1170, 42)
    t.cena('Grupo')
    assert t.pg.evaluate("cena('Grupo').volta.de") == 'Mapa'
    t.fechar()


def livro_telas(p, pasta, tam):
    """O livro e a Mochila por toque em cada tamanho: cabem na tela, o botão novo e o livro têm 44 pontos no iPhone, e os quadros por segundo."""
    w, h = TAMANHOS[tam]
    t = Tela(p, pasta, salvo(etapa=16, abates=ABATIDOS), viewport={'width': w, 'height': h}, has_touch=True, is_mobile=True, device_scale_factor=2)

    def tocar(x, y):
        q = t.pg.evaluate("(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.x, r.y, r.width]; })()")
        t.pg.touchscreen.tap(q[0] + x * q[2] / 1280, q[1] + y * q[2] / 1280)
        t.pg.wait_for_timeout(500)
    t.ir('Mochila')
    t.pg.wait_for_timeout(500)
    t.foto(f'li-{tam}-mochila')
    tocar(420, 66)  # perto da borda de baixo da área de toque, fora do desenho do botão
    t.cena('Livro')
    t.pg.wait_for_timeout(500)
    t.foto(f'li-{tam}-livro')
    tocar(126 + 136, 182 + 136 * 1)
    assert t.pg.evaluate("cena('Livro').estado.foco") == 'temple-guard'
    toques = t.pg.evaluate(TOQUES, 'Livro')
    assert len(toques) == 11 and min(toques) >= 44, toques
    fps = t.pg.evaluate("new Promise((ok) => { let n = 0, t0; const f = (t) => { t0 ??= t; if (++n > 60) ok(60000 / (t - t0)); else requestAnimationFrame(f); }; requestAnimationFrame(f); })")
    tocar(1170, 42)
    t.cena('Mochila')
    t.fechar()
    return f'toque mínimo {min(toques):.0f} pt, {fps:.0f} quadros/s'


# Mede o retrato: `dentro` é o ponto mais claro longe da borda (rosto ou olhos passariam de 90), `fio` é a fração das linhas com borda clara.
MEDE_RETRATO = """(chave) => { const im = jogo.textures.get(chave).getSourceImage(), c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
  const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data;
  const a = (x, y) => (x < 0 || y < 0 || x >= c.width || y >= c.height ? 0 : d[(y * c.width + x) * 4 + 3]), lum = (x, y) => { const i = (y * c.width + x) * 4; return 0.3 * d[i] + 0.59 * d[i + 1] + 0.11 * d[i + 2]; };
  let dentro = 0, linhas = 0, claras = 0, x0 = c.width, x1 = 0, y0 = c.height, y1 = 0;
  for (let y = 0; y < c.height; y++) { let primeiro = -1;
    for (let x = 0; x < c.width; x++) { if (a(x, y) < 200) continue;
      if (primeiro < 0) primeiro = x; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
      if (y < c.height - 8 && [[-8, 0], [8, 0], [0, -8], [0, 8]].every(([i, j]) => a(x + i, y + j) > 250)) dentro = Math.max(dentro, lum(x, y)); }
    if (primeiro >= 0) { linhas++; if ([0, 1, 2].some((k) => lum(primeiro + k, y) > 90)) claras++; } }
  return { dentro, fio: claras / linhas, larg: (x1 - x0 + 1) / c.width, alt: (y1 - y0 + 1) / c.height, lado: [c.width, c.height] }; }"""


def silhueta(p, pasta, tam='1280'):
    """A Voz na conversa de f4-chefe: capuz escuro, sem rosto, do tamanho dos outros retratos; quem tem rosto volta com o retrato."""
    w, h = TAMANHOS[tam]
    t = Tela(p, pasta, salvo(etapa=15), viewport={'width': w, 'height': h}, **({} if tam == '1280' else {'has_touch': True, 'is_mobile': True, 'device_scale_factor': 2}))
    t.pg.evaluate("() => { cena('Titulo').scene.launch('Dialogo', { chave: 'f4-chefe', fim: () => {} }); cena('Titulo').scene.bringToTop('Dialogo'); }")
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')")
    t.pg.wait_for_timeout(2000)
    d = t.pg.evaluate("(() => { const d = cena('Dialogo'), s = d.semRosto; return [d.nome.text, d.retrato.visible, s.visible, s.texture?.key, Math.round(s.displayHeight)]; })()")
    assert d == ['Voz', False, True, 'retrato-voz', 250], d
    t.foto(f'li-voz-{tam}')
    m = t.pg.evaluate(MEDE_RETRATO, 'retrato-voz')
    assert m['dentro'] < 90 and m['fio'] > 0.95 and m['larg'] > 0.75 and m['alt'] > 0.85 and m['lado'] == [280, 280], m
    # a mesma medida reprova um retrato com olhos e sem o fio
    ruim = t.pg.evaluate(MEDE_RETRATO, 'retrato-skeleton-mage')
    assert ruim['dentro'] > 150 and ruim['fio'] < 0.8, ruim
    # a frase já está inteira: um toque passa à fala do Ladino
    x, y = t.pg.evaluate("(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.x + r.width * 0.7, r.y + r.height * 0.9]; })()")
    t.clicar(x, y, 250)
    d = t.pg.evaluate("(() => { const d = cena('Dialogo'); return [d.i, d.retrato.visible, d.semRosto.visible]; })()")
    assert d == [1, True, False], d
    t.fechar()
    return f"dentro {m['dentro']:.0f}, fio {m['fio']:.2f}, {m['larg']:.2f} x {m['alt']:.2f}; com rosto: {ruim['dentro']:.0f} e {ruim['fio']:.2f}"


# ---- Mina: elites (prefixo elitesmina-), cenários de luta (cenario-) e os orcs que ficam na cidade (orcs-) ----
ELITES_MINA = {'orc-fornalha': 'orc-warrior', 'berserker-fogo': 'orc-berserker', 'golem-incandescente': 'stone-golem', 'golem-cinzas': 'moss-golem'}
NOMES_MINA = ['Orc da Fornalha', 'Berserker de Fogo', 'Golem Incandescente', 'Golem de Cinzas']
TELAS_MINA = {'667': (667, 375), '844': (844, 390), '844x340': (844, 340), '932': (932, 430), '1280': (1280, 720)}


def ctx_mina(tam):
    w, h = TELAS_MINA[tam]
    return dict(viewport={'width': w, 'height': h}, **({} if tam == '1280' else {'has_touch': True, 'is_mobile': True, 'device_scale_factor': 2}))


def elitesmina_regras(p, pasta):
    "A 4ª região nos elites e nas pedras: salvo antigo começa em zero, o adulterado não dá nada, o Fogo pega nos outros e a Mina conta no Dano Mestre."
    t = com_runas(p, pasta, elites={'0': 2, '1': 1, '2': 4})  # salvo de antes, sem a Mina
    assert prog(t, "return m.jogo.elites") == {'0': 2, '1': 1, '2': 4, '3': 0}
    r = t.pg.evaluate("""Promise.all([import('/js/elites.js'), import('/js/dados.js')]).then(([e, d]) => ({
      podres: [{ 3: 99 }, { 3: -4 }, { 3: 'x' }, { 3: 1.5 }, null].map((v) => e.conferirContagem(v)[3]),
      fichas: Object.entries(e.ELITES).slice(6).map(([id, x]) => { const b = d.INIMIGOS[x.base]; return [id, x.base, x.nome, x.regiao, x.pedra, x.vida / b.vida, x.atk / b.atk, x.xp / b.xp, x.moedas / b.moedas]; }),
      fogo: (() => { const [a, b, c, caido] = [{ n: 'a' }, { n: 'b' }, { n: 'c' }, { n: 'd', vivo: false }]; return e.runaDoGolpe('orc-fornalha', 40, a, [a, b, c, caido]).espalha.map((s) => [s.alvo.n, s.dano]); })(),
      outras: ['slime-geada', 'goblin-tormenta', 'guarda-sangrento'].map((x) => e.runaDoGolpe(x, 40, {}, [{}]).espalha.length),
      queda: [0.249, 0.25].map((v) => e.quedaDaPedra('golem-cinzas', () => v)),
      mestre: (() => { const todos = Object.fromEntries(d.REGIOES[3].monstros.map((m) => [m, 99])); return [d.mestres(todos), d.mestres({ ...todos, 'moss-golem': 0 })]; })(),
      surge: e.sortearElite({ 3: 5 }, 3, () => 0.999) }))""")
    assert r['podres'] == [5, 0, 0, 0, 0], r['podres']
    assert r['fichas'] == [[i, b, n, 3, 'fogo', 2.5, 1.5, 2, 3] for (i, b), n in zip(ELITES_MINA.items(), NOMES_MINA)], r['fichas']
    assert r['fogo'] == [['b', 10], ['c', 10]] and r['outras'] == [0, 0, 0], (r['fogo'], r['outras'])
    assert r['queda'] == ['fogo', None] and r['mestre'] == [1, 0] and r['surge'] == {'surge': True, 'contagem': {'0': 0, '1': 0, '2': 0, '3': 0}}, r
    t.fechar()


def elitesmina_luta(p, pasta):
    "Na luta solta o orc vira elite, luta no cenário dos orcs, o golpe dele queima os outros heróis e a vitória pode dar a pedra de Fogo."
    t = com_runas(p, pasta, etapa=16, brasas=2)
    t.pg.evaluate("sorteio.elite = () => 0; 0")
    solta(t, ['orc-berserker', 'stone-golem'], elite=True)
    d = t.pg.evaluate("(() => { const s = cena('Turnos'); return [s.inimigos.map((e) => e.tex), s.lugar, !!s.children.list.find((o) => o.texture?.key === 'mina-orcs')]; })()")
    assert d == [['berserker-fogo', 'stone-golem'], 20, True], d  # o nome do elite não começa com "orc-"
    t.foto('em-luta-berserker')
    t.pg.evaluate("(async () => { const s = cena('Turnos'), e = s.inimigos[0]; s.esconder(); s.herois.forEach((h) => { h.vida = h.max = 999; h.armadura = null; }); e.golpe = { id: 'machados', alvo: s.herois[0] }; await s.executar(e, e.golpe); window.fim = 1; })(); 0")
    t.pg.wait_for_function("() => window.fim", timeout=9000)
    feridos = t.pg.evaluate("cena('Turnos').herois.map((h) => h.max - h.vida)")
    assert feridos[0] > 0 and all(x > 0 for x in feridos), ('o fogo não pegou nos outros', feridos)
    g = t.pg.evaluate("""import('/js/progresso.js').then((m) => { sorteio.pedra = () => 0; const antes = m.jogo.runas.fogo;
      const r = m.vencer({ inimigos: ['golem-incandescente'], xp: 1, solta: true }); return [r.runa, m.jogo.runas.fogo - antes, m.jogo.abates['stone-golem'], m.jogo.elites[3]]; })""")
    assert g == ['fogo', 1, 1, 0], g
    t.fechar()


def elitesmina_arte(p, pasta):
    "Cada pose do elite do tamanho da do monstro base e sem sobra de magenta; a mesma medida reprova a folha crua."
    t = com_runas(p, pasta)
    medir = """(chaves) => chaves.map((k) => { const im = jogo.textures.get(k).getSourceImage(), c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
      const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data;
      let rosa = 0, y0 = c.height, y1 = 0;
      for (let i = 0; i < d.length; i += 4) { if (d[i + 3] <= 60) continue; const y = Math.floor(i / 4 / c.width); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        if (Math.min(d[i], d[i + 2]) - d[i + 1] > 40) rosa++; }
      return [y1 - y0 + 1, c.height - 1 - y1, rosa]; })"""
    for elite, base in ELITES_MINA.items():
        for pose in ('', '-armar', '-bater', '-caido', '-dano'):
            (a, pe, rosa), (b, _, _) = t.pg.evaluate(medir, [elite + pose, base + pose])
            teto = 1.09 if elite == 'berserker-fogo' else 1.04  # o moicano dele passa do base
            assert rosa == 0 and pe <= 2 and 0.96 <= a / b <= teto, (elite + pose, a, b, pe, rosa)
    ruim = t.pg.evaluate("""() => { const c = document.createElement('canvas'); c.width = c.height = 4; const g = c.getContext('2d'); g.fillStyle = '#f0f'; g.fillRect(0, 0, 4, 4);
      jogo.textures.addCanvas('ruim', c); return 0; }""") or t.pg.evaluate(medir, ['ruim'])
    assert ruim[0][2] == 16, ruim
    t.fechar()


def elitesmina_livro(p, pasta, tam):
    "O livro com as quatro regiões: cabe no painel, a Mina soma no Dano Mestre ao abrir e os elites não ganham casa."
    abates = {m: 99 for m in BASICOS}
    t = Tela(p, pasta, salvo(etapa=16, abates=abates), **ctx_mina(tam))
    t.ir('Livro')
    t.pg.wait_for_timeout(600)
    d = t.pg.evaluate("((BICHOS) => { const s = cena('Livro'), ims = s.children.list.filter((o) => o.type === 'Image' && o.y > 570 && o.y < 660 && o.x > 640 && BICHOS.includes(o.texture.key)).map((o) => o.getBounds()); "
                      "return [s.regioes.map((r) => [r.monstros.length, r.ganho]), Math.min(...ims.map((b) => b.x)), Math.max(...ims.map((b) => b.right)), Math.min(...ims.map((b) => b.y)), Math.max(...ims.map((b) => b.bottom)), "
                      "ims.some((a, i) => ims.some((b, j) => i < j && Math.min(a.right, b.right) - Math.max(a.x, b.x) > 2 && Math.min(a.bottom, b.bottom) - Math.max(a.y, b.y) > 2))]; })", BASICOS)
    assert d[0] == [[2, True], [2, True], [2, True], [4, True]] and d[1] >= 805 and d[2] <= 1232 and d[3] >= 570 and d[4] <= 655 and not d[5], d
    assert t.pg.evaluate("import('/js/cenas/livro.js').then((m) => m.vistos().length)") == 10
    t.foto(f'em-livro-{tam}')
    t.fechar()


# Onde pisa quem luta (cenas/turnos.js) e as casas do tabuleiro (CAMPO), levados ao quadro do fundo, que entra ampliado a partir de baixo.
PES_DA_MINA = """async (cru) => { const d = await import('/js/dados.js'), H = [[430, 270], [240, 350], [400, 482], [230, 575]], M = [[860, 300], [980, 420], [850, 540], [875, 300], [1105, 325], [875, 600], [1105, 605]];
  const casas = []; for (let c = 0; c < d.CAMPO.cols; c++) for (let r = 0; r < d.CAMPO.linhas; r++) casas.push([d.CAMPO.ox + d.CAMPO.casa * (c + 0.5), d.CAMPO.oy + d.CAMPO.casa * r + 54]);
  return d.LUGARES.slice(16, 24).map((l, i) => { const q = new Phaser.Geom.Polygon(l.chao.flat()), z = l.zoomLuta, fora = (x, y) => !q.contains((x - 640) / z + 640, (y - 720) / z + 720);
    const gente = [...H.flatMap(([x, y]) => [[x - 28, y], [x, y], [x + 28, y]]), ...M.flatMap(([x, y]) => [[x - 30, y], [x, y], [x + 30, y]])];
    return [i + 16, l.fundo, gente.filter((p) => fora(...p)).length, i % 4 === 3 || i % 4 === 0 ? casas.filter((p) => fora(...p)).length : 0]; }); }"""


def cenario_chao(p, pasta):
    "Nos oito lugares, ninguém pisa fora do chão limpo, na luta nem no tabuleiro dos chefes; sem o recorte, a mesma medida reprova."
    t = com_runas(p, pasta)
    r = t.pg.evaluate(PES_DA_MINA, False)
    assert [x[1] for x in r] == ['mina', 'mina-2', 'mina-3', 'mina', 'mina-orcs', 'mina-orcs-2', 'mina-orcs-3', 'mina-orcs'], r
    assert all(x[2] == 0 and x[3] == 0 for x in r), r
    ruim = t.pg.evaluate("""import('/js/dados.js').then((d) => { for (const l of d.LUGARES.slice(16, 24)) l.zoomLuta = 1; return 0; })""")
    ruim = t.pg.evaluate(PES_DA_MINA, True)
    assert all(x[2] + x[3] > 0 for x in ruim), ruim
    t.fechar()


def cenario_fotos(p, pasta, tam, lugares):
    "Uma foto de cada lugar da Mina com a luta montada: por turnos nos de luta, tabuleiro nos dos chefes."
    t = Tela(p, pasta, salvo_fases(lugares[0]), **ctx_mina(tam))
    for e in lugares:
        chefe = e in (19, 23)
        fundo = ('mina' if e < 20 else 'mina-orcs') + ('', '-2', '-3', '')[e % 4]
        t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
        t.pg.wait_for_timeout(100)
        t.pg.evaluate("([e, c]) => import('/js/progresso.js').then((m) => { m.apagarLuta(); m.jogo.etapa = e; setTimeout(() => { jogo.scene.start(c, {}); window.S = cena(c); }, 30); })", [e, 'Tatico' if chefe else 'Turnos'])
        t.cena('Tatico' if chefe else 'Turnos')
        t.pg.wait_for_timeout(500)
        if e == 19:  # a conversa e a escolha das brasas vêm antes do tabuleiro
            t.pg.evaluate("jogo.scene.getScene('Dialogo') && jogo.scene.stop('Dialogo'); 0")
        assert t.pg.evaluate("([c, k]) => !!cena(c).children.list.find((o) => o.texture?.key === k)", ['Tatico' if chefe else 'Turnos', fundo]), (e, fundo)
        if e == 23:
            t.pg.wait_for_function("() => !S.ocupado", timeout=9000)
        t.foto(f'cen-{tam}-{e}')
    t.fechar()


def orcs_cidade(p, pasta, brasas=3):
    "Só com a 3ª brasa: os dois e a tenda junto à forja, a pé se chega neles e no Fundidor, cada um diz a sua fala com o retrato, e sem loja."
    t = Tela(p, pasta, salvo_fases(24 if brasas == 3 else 23, brasas=brasas, fim6Contado=True))
    t.ir('Vila')
    t.pg.evaluate("jogo.scene.getScenes(true).forEach((s) => s.scene.stop()); setTimeout(() => jogo.scene.start('Cidade', { cidade: 'mina' }), 60); 0")
    t.cena('Cidade')
    t.pg.wait_for_timeout(400)
    d = t.pg.evaluate("(() => { const s = cena('Cidade'); return [s.pontos.map((o) => o.quem).filter((q) => ['orc-fole', 'filhote'].includes(q)), !!s.children.list.find((o) => o.texture?.key === 'tenda-orc')]; })()")
    assert d == ([['orc-fole', 'filhote'], True] if brasas == 3 else [[], False]), (brasas, d)
    if brasas < 3:
        t.fechar()
        return
    chega = t.pg.evaluate("""(() => { const s = cena('Cidade'); return ['orc-fole', 'filhote', 'fundidor', 'capataz', 'cervejeira', 'cristaleira'].map((q) => {
      const m = s.pontos.find((o) => o.quem === q), rota = s.caminho(m.x, m.y), fim = rota.at(-1) ?? s.passeio;
      return [q, Math.round(Math.hypot(fim.x - m.x, fim.y - m.y)), s.livre(m.x, m.y)]; }); })()""")
    assert all(d < 95 and livre for _, d, livre in chega), chega
    alt = t.pg.evaluate("(() => { const s = cena('Cidade'), a = (q) => s.pontos.find((o) => o.quem === q).spr.displayHeight; return [a('filhote'), a('orc-fole'), ...['warrior', 'mage', 'rogue', 'dwarf'].map((c) => s.passeio.altura(c))]; })()")
    assert alt[0] < min(alt[2:]) and alt[1] > max(alt[2:]), alt
    t.foto('orcs-praca')
    for quem, nome, fala in (('orc-fole', 'Orc do fole', 'Anão ensinou fole. Anão gritou muito. Orc aprendeu.'), ('filhote', 'Filhote', 'Tio baixinho falou: não põe mão. Filhote pôs mão.')):
        t.pg.evaluate("q => { const s = cena('Cidade'); s.agir(s.pontos.find((o) => o.quem === q)); }", quem)
        assert [f for _, f in ouvir_tudo(t, f'orcs-fala-{quem}', (1,))] == [fala]
        t.pg.wait_for_timeout(500)
        assert t.pg.evaluate("[jogo.scene.isActive('Loja'), cena('Cidade').falando]") == [False, False]
    t.fechar()


def orcs_telas(p, pasta, tam):
    "A praça com os orcs em cada tamanho, tocando no Filhote."
    t = Tela(p, pasta, salvo_fases(24, brasas=3, fim6Contado=True), **ctx_mina(tam))
    t.ir('Vila')
    t.pg.evaluate("jogo.scene.getScenes(true).forEach((s) => s.scene.stop()); setTimeout(() => jogo.scene.start('Cidade', { cidade: 'mina', n: [1020, 640] }), 60); 0")
    t.cena('Cidade')
    t.pg.wait_for_timeout(900)
    t.foto(f'orcs-{tam}-praca')
    t.pg.evaluate("(() => { acelerar(3); const s = cena('Cidade'), m = s.pontos.find((o) => o.quem === 'filhote'); s.alvo = m; s.ir(m.x, m.y); })()")
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
    t.pg.evaluate("acelerar(1); cena('Dialogo').completar(); 0")
    t.pg.wait_for_timeout(300)
    t.foto(f'orcs-{tam}-fala')
    t.fechar()


# ---- a Montanha (fase 7): etapas 24 a 27, o mapa dos três ferreiros e o Golem Glacial ----
FEITAS_NEVE = {k: {'p': {}, 'feita': True} for k in ('mapa3', 'mapa4', 'mapa5')}


def salvo_neve(etapa, mapa=True, **k):
    """Salvo parado na Montanha, com tudo o que vem antes entregue; `mapa`: com o mapa dos três ferreiros."""
    pessoas = {**SEM_MISSOES['pessoas'], **RUINAS_FEITAS['pessoas'], **FEITAS_MINA, **(FEITAS_NEVE if mapa else {})}
    return salvo_fases(etapa, **{'brasas': 3, 'xp': todos(14000), 'fim6Contado': True, 'missoes': {'pessoas': pessoas}, **k})


def montanha_salvo(p, pasta):
    """O salvo que a 0.16.0 deixou na etapa 24 abre, segue para a Montanha, e a chave antiga fica como estava."""
    antes = salvo_neve(24, versao=6)
    t = Tela(p, pasta)
    t.pg.evaluate("([k, v]) => { localStorage.clear(); localStorage.setItem(k, v); }", [SALVO_016, antes])
    t.pg.reload()
    t.preparar()
    continuar_no_titulo(t, 'Mapa')
    assert t.pg.evaluate("[cena('Mapa').objetivo().i, cena('Mapa').seta.visible]") == [24, True]
    assert t.pg.evaluate(VENCER_ETAPA) == [25, 3]
    assert t.pg.evaluate("([a, b]) => [JSON.parse(localStorage.getItem(a)).etapa, localStorage.getItem(b)]", [SALVO, SALVO_016]) == [25, antes]
    t.fechar()


def montanha_mapa(p, pasta):
    """Os quatro lugares só aparecem a partir da etapa 24; sem o mapa, o do chefe não aparece, a conversa toca uma vez e a seta leva a um ferreiro."""
    ver = """(() => { const m = cena('Mapa'), o = m.objetivo(); return { vai: o ? o.cidade ?? o.i : null, lugares: [24, 25, 26, 27].map((i) => !!m.children.list.find((c) => c.texture?.key === `lugar-mapa-${i}`)),
      guardiao: !!m.guardiao }; })()"""
    t = Tela(p, pasta, salvo_neve(23))
    t.ir('Mapa')
    t.pg.wait_for_timeout(300)
    assert t.pg.evaluate(ver)['lugares'] == [False] * 4, t.pg.evaluate(ver)
    t.fechar()
    t = Tela(p, pasta, salvo_neve(27, mapa=False), **CELULAR)
    t.ir('Mapa')
    assert [f for _, f in ouvir_tudo(t, 'neve-sem-mapa')] == t.pg.evaluate(CONVERSA_DE, 'f7-semmapa')
    t.pg.wait_for_function("() => cena('Mapa').falando === false", timeout=5000)
    assert t.dados()['semMapaContado']
    r = t.pg.evaluate(ver)
    # a seta aponta o lugar 0: com a turma completa, é por ele que se entra na cidade da Vila, onde está quem dá a primeira folha
    assert r == {'vai': 0, 'lugares': [True, True, True, False], 'guardiao': False}, r
    assert t.pg.evaluate("import('/js/progresso.js').then((m) => m.turmaCompleta())")
    t.ir('Mapa')
    t.pg.wait_for_timeout(400)
    assert not t.pg.evaluate("jogo.scene.isActive('Dialogo')"), 'a conversa toca uma vez só'
    t.foto('neve-mapa-sem-folha')
    t.fechar()
    for etapa, vai in ((24, 24), (27, 27), (28, None)):
        t = Tela(p, pasta, salvo_neve(etapa, fim7Contado=True, brasas=4 if etapa == 28 else 3), **CELULAR)
        t.ir('Mapa')
        t.pg.wait_for_timeout(400)
        r = t.pg.evaluate(ver)
        assert (r['vai'], r['lugares'], r['guardiao']) == (vai, [True] * 4, etapa == 28), (etapa, r)
        t.pg.evaluate("(() => { const c = cena('Mapa').cameras.main; c.stopFollow(); c.centerOn(2780, 260); })()")
        t.pg.wait_for_timeout(300)
        t.foto(f'neve-mapa-{etapa}')
        t.fechar()


def montanha_luta(p, pasta, etapa):
    """Uma luta comum da fase, pela história: a conversa aprovada, os retratos, o cenário e a vitória."""
    t = Tela(p, pasta, salvo_neve(etapa), **CELULAR)
    t.ir('Vila')
    t.pg.wait_for_timeout(600)
    n, x, y = t.pg.evaluate("[cena('Vila').n, ...cena('Vila').lugar.saida]")
    assert n == etapa
    t.foto(f'neve-{etapa}-chegada')
    t.pg.evaluate("acelerar(3)")
    toque(t, x, y - 55)
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
    t.pg.evaluate("acelerar(1)")
    assert [f for _, f in ouvir_tudo(t, f'neve-{etapa}-conversa')] == t.pg.evaluate(CONVERSA_DE, f'f7-luta{etapa - 23}')  # o balão com ♪ sai na foto
    t.cena('Turnos')
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate("cena('Turnos').children.list.every((o) => o.texture?.key !== '__MISSING')")
    t.foto(f'neve-{etapa}-luta')
    # a força é do medir.mjs; aqui o salvo vem sem arma nem roupa e o robô só ataca: os inimigos ficam fracos para chegar à vitória
    t.pg.evaluate("cena('Turnos').inimigos.forEach((e) => { e.vida = Math.min(e.vida, 25); e.atk = 1; }); acelerar(8); autoTurnos(); 0")
    t.cena('Resultado', 40000)
    assert t.dados()['etapa'] == etapa + 1
    t.fechar()


def montanha_chefe(p, pasta):
    """Punho, Fenda (o gelo fica duas vezes), Pisão e Queda de gelo: a área anunciada é a que fere; um Espectro só na metade da vida; sem ninguém perto, ele volta ao posto."""
    t = Tela(p, pasta, salvo_neve(27))
    abrir_chefe(t, 'glacial-golem')
    t.pg.evaluate(B_CHEFE)
    assert t.pg.evaluate("[S.chefe.tex, S.chefe.tam, S.chefe.c, S.chefe.r, !!S.fagulha]") == ['glacial-golem', 2, 8, 2, True]
    t.foto('neve-golem-inicio')
    t.pg.evaluate("por(S.chefe, 8, 2); por(h.warrior, 2, 2); por(h.mage, 8, 0); por(h.rogue, 0, 6); por(h.dwarf, 8, 5)")
    for i, (tipo, nome, sinal) in enumerate((('punho', 'Punho de gelo', 'fx-punho-gelo'), ('cruz', 'Fenda de gelo', None), ('giro', 'Pisão glacial', None), ('chuva', 'Queda de gelo', 'fx-lasca'))):
        r = t.pg.evaluate("(i) => { S.marcadas = i; S.marcar(); return [S.marca.tipo, S.marca.area.size]; }", i)
        assert r[0] == tipo and r[1] > 0, r
        t.pg.wait_for_timeout(200)
        assert t.pg.evaluate("S.nomeMarca.text") == nome
        t.foto(f'neve-golem-{i}-marca')
        t.pg.evaluate(CAI)
        if sinal:
            t.pg.wait_for_function(TEM, arg=sinal, timeout=4000)
        t.foto(f'neve-golem-{i}-golpe')
        t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
        dentro, feriu = t.pg.evaluate('window.res')
        assert dentro == feriu, (tipo, dentro, feriu)
        assert t.pg.evaluate(SEM_FALTA)
        if tipo == 'cruz':
            assert t.pg.evaluate("S.fogo.turnos") == 2
            t.pg.evaluate("S.acender(); 0")
            assert t.pg.evaluate(TEM, 'fx-geada')
            t.foto('neve-golem-gelo-no-chao')
            t.pg.evaluate("(async () => { await S.queimar(); await S.queimar(); S.acender(); })()")
            assert t.pg.evaluate("S.fogo") is None
    # ninguém a até 5 casas: ele anda de volta para o posto
    t.pg.evaluate("por(S.chefe, 6, 2); for (const u of S.vivos(true)) por(u, 0, u === h.warrior ? 1 : u === h.mage ? 3 : u === h.rogue ? 5 : 6); S.marca = null; 0")
    t.pg.evaluate(ANDA % "S.vezDosInimigos()")
    t.pg.wait_for_function('() => window.pronto === 1', timeout=15000)
    assert t.pg.evaluate("[S.chefe.c, S.chefe.r]") == [8, 2]
    t.pg.evaluate("S.chefe.vida = Math.floor(S.chefe.max / 2); 0")
    assert t.pg.evaluate("S.vaiReforcar()")
    t.pg.evaluate(ANDA % "S.reforcar()")
    t.pg.wait_for_function('() => window.pronto === 1', timeout=8000)
    assert t.pg.evaluate("S.vivos(false).filter((u) => u.tex === 'ghost-wraith').length") == 1
    t.foto('neve-golem-reforco')
    t.pg.evaluate("S.chefe.vida = 0; S.chefe.vivo = false; S.acabou(); 0")
    t.pg.wait_for_timeout(1200)
    assert t.pg.evaluate("S.fagulha.commandBuffer.length") == 0 or not t.pg.evaluate("jogo.scene.isActive('Tatico')")
    t.foto('neve-golem-caido-aro')
    t.cena('Resultado', 9000)
    t.fechar()


def montanha_fim(p, pasta, tam):
    """A vitória: a conversa do fim, a brasa que gira antes do terceiro balão, o Golem de pé e nada repetido depois."""
    t = Tela(p, pasta, salvo_neve(27), **({} if tam == 'mesa' else CELULAR))
    assert t.pg.evaluate(VENCER_ETAPA) == [28, 4]
    continuar = Tela.clicar if tam == 'mesa' else toque
    continuar(t, 640, 440)  # no celular a tela é escalada
    t.cena('Vila')
    t.pg.wait_for_timeout(400)
    assert t.pg.evaluate("[cena('Vila').n, !!cena('Vila').guardiao]") == [27, True]
    frases = t.pg.evaluate(CONVERSA_DE, 'f7-fim')
    assert [f for _, f in ouvir_tudo(t, f'neve-fim-{tam}-a')] == frases[:2]
    t.pg.wait_for_function(TEM.replace('S.children', "cena('Vila').children"), arg='fx-brasa', timeout=4000)
    t.pg.wait_for_timeout(700)
    t.foto(f'neve-fim-{tam}-brasa')
    assert [f for _, f in ouvir_tudo(t, f'neve-fim-{tam}-b')] == frases[2:]
    t.pg.wait_for_timeout(400)
    assert t.dados()['fim7Contado']
    t.foto(f'neve-fim-{tam}-guardiao')
    t.pg.reload()
    t.preparar()
    continuar(t, 640, 440)  # no celular a tela é escalada
    t.cena('Mapa')
    t.pg.wait_for_timeout(400)
    assert not t.pg.evaluate("jogo.scene.isActive('Dialogo')")
    t.fechar()


def montanha_missoes(p, pasta):
    """O mapa dos três ferreiros: cada um pede e entrega com as frases aprovadas, na ordem."""
    t = Tela(p, pasta, salvo_neve(24, mapa=False))
    texto = lambda id, parte: t.pg.evaluate("async ([i, k]) => (await import('/js/missoes.js')).MISSOES[i][k].map(([, f]) => f)", [id, parte])
    cumprir = lambda id, prog_: prog(t, "m.jogo.missoes.pessoas.%s = { p: %s, feita: false }; return 0;" % (id, json.dumps(prog_)))
    assert falar(t, 'vila', 'aprendiz') == texto('mapa3', 'pede')
    cumprir('mapa3', {'passo': 1, 'bandos': [20, 21, 22]})
    assert falar(t, 'vila', 'aprendiz') == texto('mapa3', 'entrega')
    assert falar(t, 'ruinas', 'ferreira') == texto('mapa4', 'pede')
    cumprir('mapa4', {'aparos': 8})
    assert falar(t, 'ruinas', 'ferreira') == texto('mapa4', 'entrega')
    assert falar(t, 'mina', 'fundidor') == texto('mapa5', 'pede')
    cumprir('mapa5', {'lutas': 2})
    assert falar(t, 'mina', 'fundidor') == texto('mapa5', 'entrega')
    assert all(t.dados()['missoes']['pessoas'][m]['feita'] for m in FEITAS_NEVE)
    t.fechar()


def vila_para_antes(p, pasta):
    """Tocar em qualquer inimigo, o da ponta também, leva o grupo até antes do mais próximo, sem ficar em cima; diante de morador, a parada é a de sempre."""
    longe = "(() => { const v = cena('Vila'); return v.longe(v.pontos.find((q) => q.corpos)); })()"  # até o corpo mais perto, além da folga da figura
    for etapa in (0, 1, 3, 27):
        dados = salvo_neve(etapa) if etapa == 27 else salvo(versao=6, etapa=etapa, xp=70, brasas=0)
        for i in (0, -1):  # o da esquerda e o da direita
            t = Tela(p, pasta, dados, **CELULAR)
            t.ir('Vila')
            t.pg.wait_for_timeout(600)
            x, y = t.pg.evaluate("(i) => { const c = cena('Vila').pontos.find((q) => q.corpos).corpos.at(i); return [c.x, c.y]; }", i)
            t.pg.evaluate("acelerar(3)")
            toque(t, x, y - 30)
            t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
            d = t.pg.evaluate(longe)
            assert 75 < d < 95, (etapa, i, d)
            t.foto(f'vila-para-{etapa}-{i}')
            t.fechar()
    # morador: a distância até ele continua abaixo de PERTO (95), medida do centro
    t = Tela(p, pasta, salvo(versao=6, etapa=0, grupo=['warrior'], liberados=['warrior']), **CELULAR)
    t.ir('Vila')
    t.pg.wait_for_timeout(600)
    x, y = t.pg.evaluate("(() => { const q = cena('Vila').pontos.find((q) => q.u); return [q.x, q.y]; })()")
    t.pg.evaluate("acelerar(3)")
    toque(t, x, y - 40)
    t.pg.wait_for_function("() => jogo.scene.isActive('Dialogo')", timeout=9000)
    d = t.pg.evaluate("(() => { const v = cena('Vila'); return v.passeio.dist(v.pontos.find((q) => q.u)); })()")
    assert 75 < d < 95, d
    t.fechar()


PARTES = {
    'vila-para-antes': vila_para_antes,
    'elitesmina-regras': elitesmina_regras, 'elitesmina-luta': elitesmina_luta, 'elitesmina-arte': elitesmina_arte,
    'elitesmina-poses': partial(elite_poses, grupo=['orc-fornalha', 'berserker-fogo', 'golem-incandescente']), 'elitesmina-poses-2': partial(elite_poses, grupo=['golem-cinzas', 'golem-incandescente', 'orc-fornalha']),
    **{f'elitesmina-livro-{t}': partial(elitesmina_livro, tam=t) for t in TELAS_MINA},
    'cenario-chao': cenario_chao, **{f'cenario-fotos-{t}{s}': partial(cenario_fotos, tam=t, lugares=l) for t in TELAS_MINA for s, l in (('', range(16, 20)), ('-b', range(20, 24)))},
    'orcs-cidade': orcs_cidade, 'orcs-antes': partial(orcs_cidade, brasas=2), **{f'orcs-telas-{t}': partial(orcs_telas, tam=t) for t in TELAS_MINA},
    'fases-salvo': fases_salvo, **{f'fases-luta-{e}': partial(fases_luta, etapa=e) for e in (16, 17, 18, 20, 21, 22)},
    **{f'fases-chefe-{f}': partial(fases_chefe, fase=f) for f in (5, 6)}, **{f'fases-historia-{f}{n}': partial(fases_historia, fase=f, cai=c) for f in (5, 6) for n, c in (('', False), ('-derrota', True))}, **{f'fases-forja-{b}': partial(fases_forja, brasas=b) for b in (2, 3)}, **{f'fases-mapa{n}-{q}': f for n, q, f in ((1, 'pede', fases_mapa1_pede), (1, 'conta', fases_mapa1_conta), (1, 'entrega', fases_mapa1_entrega),
                                               (2, 'pede', fases_mapa2_pede), (2, 'conta', fases_mapa2_conta), (2, 'entrega', fases_mapa2_entrega))},
    'fases-seta-1': partial(fases_seta, metade=1), 'fases-seta-2': partial(fases_seta, metade=2), 'fases-seta-lugares': fases_seta_lugares, 'fases-seta-leva': fases_seta_leva,
    'chefes-retrato': chefes_retrato, 'chefes-brasas-novo': chefes_brasas_novo,
    'chefes-brasas': chefes_brasas, 'chefes-brasas-um': chefes_brasas_um, 'chefes-golem': chefes_golem, 'chefes-golem-mira': chefes_golem_mira, 'chefes-xama': chefes_xama,
    'chefes-aro': partial(chefes_aro, chefe='goblin-mage'), 'chefes-aro-xama': partial(chefes_aro, chefe='orc-shaman'),
    'chefes-celular': partial(chefes_celular, alto=390, nome='celular'), 'chefes-celular-safari': partial(chefes_celular, alto=340, nome='safari'),
    'livro-vazio': livro_vazio, 'livro-poucos': livro_poucos, 'livro-todos': livro_todos, 'livro-volta': livro_volta,
    **{f'livro-telas-{t}': partial(livro_telas, tam=t) for t in TAMANHOS}, **{f'silhueta-{t}': partial(silhueta, tam=t) for t in TAMANHOS},
    **{f'niveis-{f.__name__[7:]}': f for f in (niveis_regras, niveis_iguais, niveis_mapa, niveis_emboscada, niveis_elite, niveis_salvo)},
    'niveis-fotos': partial(emboscada_fotos, nome='nivel', regiao='vulcao'), 'niveis-celular': partial(emboscada_fotos, nome='nivel-celular', regiao='vulcao', **CELULAR),
    'niveis-celular-trio': partial(niveis_trio, **CELULAR),
    **{f'mina-{f.__name__[5:]}': f for f in (mina_grito, mina_golpes, mina_soco, mina_mapa, mina_poses)},
    'mina-fotos': partial(emboscada_fotos, grupo=MINA, nome='mina'), 'mina-celular': partial(emboscada_fotos, grupo=MINA, nome='mina-celular', **CELULAR),
    **{f'emboscada-{f.__name__[10:]}': f for f in (emboscada_ordem, emboscada_aviso, emboscada_sorteio, emboscada_mapa, emboscada_regioes, emboscada_retomar, emboscada_fuga, emboscada_vitoria)},
    'agressivo-golpes': agressivo_golpes, 'agressivo-cargas': agressivo_cargas,
    'emboscada-fotos': emboscada_fotos, 'emboscada-fotos-2': partial(emboscada_fotos, grupo=['goblin-scout', 'hopper-goblin', 'blue-slime', 'green-slime'], nome='mistos'),
    'agressivo-terceiro': agressivo_terceiro, 'agressivo-terceiro-2': partial(agressivo_terceiro, nome='-b', grupos=((['temple-guard'] * 3, ['montante', 'varrida', 'varrida']), (['goblin-scout'] * 3, ['facada'] * 3))),
    'agressivo-terceiro-golens': partial(agressivo_terceiro, nome='-golens', grupos=((['stone-golem'] * 3, ['soco', 'tremor', 'tremor']), (['moss-golem'] * 3, ['cipo'] * 3))),
    'agressivo-terceiro-orcs': partial(agressivo_terceiro, nome='-orcs', grupos=((['orc-warrior', 'orc-berserker', 'orc-warrior'], ['machadada'] * 3), (['orc-berserker'] * 3, ['machados'] * 3))),
    'agressivo-terceiro-celular': partial(agressivo_terceiro, nome='-celular', **CELULAR),
    'emboscada-celular': partial(emboscada_fotos, nome='celular', **CELULAR),
    'emboscada-celular-2': partial(emboscada_fotos, grupo=['blue-slime'] * 4, nome='azuis', **CELULAR),  # o nome de golpe mais comprido
    'missoes-cidades-conta': missoes_cidades_conta, 'missoes-cidades-textos': missoes_cidades_textos, 'missoes-cidades-conversa': missoes_cidades_conversa, 'missoes-cidades-celular': missoes_cidades_celular,
    'lojas-cidades': lojas_cidades, 'lojas-cidades-salvo': lojas_cidades_salvo,
    'mapa-cidades-fechadas': mapa_cidades_fechadas, 'mapa-cidades-caminho': mapa_cidades_caminho,
    **{f'mapa-cidades-toque-{n}': partial(mapa_cidades_toque, nome=n) for n in QUATRO},
    **{f'mapa-cidades-salvo-{v}': partial(mapa_cidades_salvo, versao=v) for v in (4, 5)},
    'mapa-cidades-fotos': partial(mapa_cidades_fotos, linha=0), 'mapa-cidades-fotos-2': partial(mapa_cidades_fotos, linha=1),
    'cova': cova, 'cova-cheio': partial(cova, cheio=True),
    **{f'torre-{f.__name__[6:]}': f for f in (torre_mapa, torre_flechas, torre_protecao, torre_arqueiro, torre_fogo, torre_anao, torre_vitoria, torre_salvo, torre_nossa, torre_retomar, torre_celular)},
    'elite-sorteio': elite_sorteio, 'elite-luta': elite_luta, 'elite-poses': partial(elite_poses, grupo=['slime-geada', 'slime-glacial', 'goblin-tormenta']),
    'elite-poses-2': partial(elite_poses, grupo=['saltador-trovao', 'esqueleto-rubro', 'guarda-sangrento']), 'elite-missao': elite_missao, 'runa-queda': runa_queda, 'runa-encaixe': runa_encaixe,
    'runa-golpe': runa_golpe, 'runico-turnos': partial(runico_turnos, quais=('fogo', 'raio', 'gelo')), 'runico-turnos-2': partial(runico_turnos, quais=('sangue', 'luz', 'prisma')),
    'runico-tatico': runico_tatico, 'runa-salvo': runa_salvo, 'runa-vender': runa_vender,
    'bandos-vitoria': bandos_vitoria, 'bandos-fim': bandos_fim, 'bandos-lojas': bandos_lojas, 'bandos-fuga': bandos_fuga, 'bandos-derrota': bandos_derrota, 'bandos-retomar': bandos_retomar, 'bandos-salvo': bandos_salvo,
    'grupo-taverna': grupo_taverna, 'grupo-solta': grupo_solta, 'grupo-historia': grupo_historia, 'grupo-mapa': grupo_mapa, 'grupo-salvo': grupo_salvo, 'grupo-lugares': grupo_lugares, 'grupo-campo': grupo_campo,
    'grupo-sete-luta': grupo_sete_luta, 'grupo-sete-telas': grupo_sete_telas, 'grupo-sete-fichas': grupo_sete_fichas,
    'itens-turnos': itens_turnos, 'itens-chefe': itens_chefe, 'itens-loja': itens_loja, 'itens-fora': itens_fora,
    'acoes': acoes,
    'heroi-som': heroi_som, 'sacerdotisa-turnos': sacerdotisa_turnos, 'sacerdotisa-chefe': sacerdotisa_chefe, 'magias-sobra': magias_sobra, 'sacerdotisa-telas': sacerdotisa_telas,
    'xp-salvo': xp_salvo, 'xp-luta': xp_luta, 'xp-telas': xp_telas, 'magias-turnos': magias_turnos, 'magias-chefe': magias_chefe,
    'cargas': cargas, 'cargas-monstro': cargas_monstro, 'cargas-chefe': cargas_chefe, 'curar': curar, 'curar-chefe': curar_chefe,
    'ruinas-cidade': ruinas_cidade, 'ruinas-cidade-2': partial(ruinas_cidade, quem=('coveira', 'boticaria', 'pedreiro')), 'ruinas-cidade-brasa': partial(ruinas_cidade, quem=('ferreira', 'coveira'), brasas=2),
    'ruinas-cidade-fechada': ruinas_cidade_fechada, 'ruinas-cidade-celular': ruinas_cidade_celular, 'ruinas-vela': ruinas_vela, 'ruinas-vela-luta': ruinas_vela_luta, 'ruinas-sem-vela': ruinas_sem_vela, 'ruinas-lojas': ruinas_lojas, 'mina-acompanha': mina_acompanha,
    'missoes-moradores': missoes_moradores, 'missoes-conversa': missoes_conversa, 'missoes-lista': missoes_lista, 'missoes-ruinas': missoes_ruinas, 'missoes-estalagem': missoes_estalagem, 'missoes-quebrados': missoes_quebrados, 'missoes-luta': missoes_luta, 'missoes-derrota': missoes_derrota, 'missoes-comeco': missoes_comeco, 'missoes-salvo': missoes_salvo,
    **{f'conversas-{q}': partial(conversas_vila, quems=(q,)) for q in ('taverneira', 'maga', 'anciao', 'aprendiz', 'menina')},
    'conversas-brasa-2': partial(conversas_vila, quems=('maga',), brasas=2), 'conversas-segunda': conversas_segunda, 'conversas-salvo': conversas_salvo,
    'conversas-coveira': partial(conversas_coveira, etapa=10, brasas=1, nome='coveira1'), 'conversas-coveira-2': partial(conversas_coveira, etapa=16, brasas=2, nome='coveira2'),
    'conversas-coveira-ouvida': conversas_coveira_ouvida, 'conversas-celular': partial(conversas_celular, quem='taverneira'),
    'conversas-celular-maga': partial(conversas_celular, quem='maga'), 'conversas-celular-coveira': conversas_celular_coveira,
    **{f'ruinas-luta-{e}': partial(ruinas_luta, etapa=e) for e in range(8, 16)},
    'esqueletos-levantar': esqueletos_levantar, 'esqueletos-golpes': esqueletos_golpes, 'esqueletos-escudo': esqueletos_escudo, 'esqueletos-fotos': esqueletos_fotos, 'guardiao': guardiao, 'mago-osso': mago_osso,
    'regiao-musica': regiao_musica,
    'ruinas-salvo': ruinas_salvo, 'ruinas-mapa': ruinas_mapa, 'ruinas-lugares': partial(ruinas_lugares, etapas=range(8, 12)), 'templo-lugares': partial(ruinas_lugares, etapas=range(12, 16)), 'ruinas-fins': ruinas_fins,
    'uni-tudo': uni_tudo, 'uni-chefe': uni_chefe, 'uni-som': uni_som, 'uni-desfazer': uni_desfazer, 'uni-mao': uni_mao, 'uni-alto': uni_alto,
    'a-desfazer': a_desfazer, 'a-fim': a_fim, 'a-alcance': a_alcance, 'a-retomar': a_retomar, 'a-retomar-solta': a_retomar_solta, 'a-tentar': a_tentar,
    'c-progresso': c_progresso, 'c-seta': c_seta, 'c-melhor': c_melhor, 'c-instalar': c_instalar, 'c-volumes': c_volumes,
    'cidade': cidade, 'cidade-2': partial(cidade, moradores=('anciao', 'taverneira', 'maga', 'mercadora')),
    'cidade-quina': cidade_quina, 'cidade-brasa': partial(cidade, brasas=1), 'cidade-brasa-2': partial(cidade, brasas=1, moradores=('anciao', 'taverneira', 'maga', 'mercadora')),
    **{f'cidade-chao-{c}': partial(cidade_chao, cidade=c) for c in FORA_DO_CHAO},
    'cidade-vida': cidade_vida, 'cidade-vida-ruinas': partial(cidade_vida, cidade='ruinas'), 'cidade-vida-toque': cidade_vida_toque,
    'cidade-entradas': cidade_entradas, 'cidade-celular': cidade_celular, 'lojas': lojas, 'pocao-fora': pocao_fora,
    'recursos': recursos, 'roupa': roupa,
    'maos-salvo': maos_salvo, 'maos-equipar': maos_equipar, 'maos-tela': maos_tela, 'maos-luta': maos_luta, 'segunda-mao': segunda_mao, 'armas-na-mao': armas_na_mao, **{f'armas-salvo-{n + 1}': partial(armas_salvo, de=n) for n in range(3)}, 'maos-mercado': maos_mercado, 'exclusivo': exclusivo,
    'floresta-salvo': floresta_salvo, 'floresta-mapa': floresta_mapa, **{f'floresta-luta-{e - 3}': partial(floresta_luta, etapa=e) for e in (4, 5, 6)},
    'goblins': goblins, 'goblins-moedas': goblins_moedas, 'goblins-fotos': goblins_fotos, 'mago': mago, 'mago-fim': mago_fim, 'floresta-celular': floresta_celular,
    'dificuldade': dificuldade, 'fraquezas': fraquezas, 'mestre': mestre, 'golpes': golpes, 'marcas': marcas, 'aparar': aparar, 'aparar-janelas': partial(aparar, janelas=True), 'salvo-antigo': salvo_antigo, 'mochila': mochila, 'baus': baus, 'baus-lugares': baus_lugares, 'baus-a-pe': baus_a_pe, 'baus-fechados': baus_fechados, 'pocoes': pocoes, 'pocoes-chefe': pocoes_chefe,
    'b-ritmo': b_ritmo, 'b-fugir': b_fugir, 'b-previsto': b_previsto, 'b-tres-digitos': b_tres_digitos, 'b-seguinte': b_seguinte, 'b-seguinte-dois': partial(b_seguinte, grupos=(['skeleton-warrior'] * 2,)), 'b-seguinte-guardas': partial(b_seguinte, grupos=(['temple-guard'] * 2,)), 'b-auto': b_auto, 'b-chefe-aparar': b_chefe_aparar, 'b-mago-aparar': b_mago_aparar,
    'comeco': comeco, 'celular': celular, 'aplicativo': aplicativo, 'voltar': voltar, 'versoes': versoes, 'atualizar': atualizar, 'companheiros': companheiros, 'sair-conversa': sair_conversa, 'turnos': turnos, 'turnos-apoio': turnos_apoio, 'chefe': chefe, 'habilidades': habilidades, 'apoio': apoio, 'telas': telas, 'final': final, 'lugares': lugares, 'mapa': mapa, 'design': design,
}


# ---- Necromante (missão "Hora de largar", Dreno e Último favor) ----
COM_ELE = ['warrior', 'necromancer', 'rogue', 'dwarf']


def com_ele(etapa=2, nivel_xp=600, **k):
    "Salvo com o Necromante no lugar do Mago, todos no nível 5 e a 3ª brasa acesa."
    return salvo(**{'versao': 5, 'etapa': etapa, 'brasas': 3, 'ouvidas': list(REVELADO), 'grupo': COM_ELE, 'xp': dict.fromkeys(GRUPO + ['necromancer'], nivel_xp),
                    'fim2Contado': True, 'fim3Contado': True, 'fim4Contado': True, **k})


# o esqueleto em campo: quantos golpes restam, e quantos desenhos dele a cena tem
FAVOR = "[h.necromancer.favor?.resta ?? null, S.children.list.filter((o) => o.active && o.texture?.key.startsWith('skeleton-warrior') && o.isTinted).length]"


def necro_missao(p, pasta, cheio=False):
    """Na praça da Mina só com a 3ª brasa; a Coveira conta dele, depois atesta; o Capataz dá os nomes; na entrega entra no grupo ou, cheio, vai para a taverna."""
    abrir = lambda c: f"jogo.scene.start('Cidade', {{ cidade: '{c}' }}); 0"
    NA_PRACA = "cena('Cidade').pontos.some((o) => o.quem === 'necromancer')"
    base = dict(brasas=3, etapa=16, xp=3000, bandos={'ruinas': [0, 1, 2], 'mina': [0, 1, 2]}, ouvidas=[*REVELADO, 'coveira2'])
    if not cheio:
        base.update(versao=5, liberados=list(GRUPO), grupo=GRUPO[:3])
    feitas = "Promise.all([import('/js/missoes.js'), import('/js/progresso.js')]).then(([{ MISSOES }, { jogo, salvar }]) => { for (const id in MISSOES) if (id !== 'largar') jogo.missoes.pessoas[id] = { p: {}, feita: true }; salvar(); })"
    t = Tela(p, pasta, salvo_08(**base))
    t.pg.evaluate(feitas)
    parado = lambda: t.pg.wait_for_function("() => !cena('Cidade').falando", timeout=8000)

    def ir(c):
        t.pg.evaluate(f"for (const s of jogo.scene.getScenes(true)) s.scene.stop(); 0")
        t.pg.wait_for_timeout(80)
        t.pg.evaluate(abrir(c))
        t.cena('Cidade')
        t.pg.wait_for_timeout(350)

    def fala(q, loja=False):
        t.pg.evaluate("q => { acelerar(4); const s = cena('Cidade'); s.agir(s.pontos.find((o) => o.quem === q)); }", q)
        falas = [f for _, f in ouvir_tudo(t)]
        if loja:
            t.cena('Loja')
            t.pg.evaluate("jogo.scene.stop('Loja'); 0")
            ir('ruinas' if q == 'coveira' else 'mina')
        else:
            parado()
        return falas

    ir('mina')
    s = "const s = cena('Cidade'), o = s.pontos.find((q) => q.quem === 'necromancer');"
    assert t.pg.evaluate(f"(() => {{ {s} return [s.livre(o.x, o.y), !!o.sinal]; }})()") == [True, True]
    t.pg.evaluate(f"(() => {{ {s} s.passeio.lider.spr.setPosition(o.x + 150, o.y + 30); }})()")
    t.pg.wait_for_timeout(700)
    t.foto(f'necro-praca-{int(cheio)}')
    assert fala('necromancer')[0].startswith('Com licença. A forja')
    assert fala('necromancer') == ['A Coveira, nas Ruínas. Sem pressa. Eles já não têm.']
    ir('ruinas')
    assert fala('coveira', True)[0].startswith('Passou aqui um rapaz')
    assert fala('coveira', True)[0].startswith('Mandou perguntar por ele')
    ir('mina')
    assert fala('necromancer') == ['Faltam os nomes. Chamar errado é falta de educação.']
    assert fala('capataz', True)[0].startswith('Está no livro de ponto')
    antes = t.dados()
    assert 'necromancer' not in antes['liberados']
    assert fala('necromancer')[0].startswith('Li um por um')
    j = t.dados()
    assert 'necromancer' in j['liberados'] and ('necromancer' in j['grupo']) == (not cheio) and j['missoes']['pessoas']['largar']['feita'], j['grupo']
    assert j['moedas'] == antes['moedas'] + 20, (antes['moedas'], j['moedas'])
    assert not t.pg.evaluate(NA_PRACA) and ('necromancer' in t.pg.evaluate("cena('Cidade').passeio.seguindo.map((u) => u.cls)")) == (not cheio)
    t.pg.wait_for_timeout(700)
    t.foto(f'necro-fim-{int(cheio)}')
    ir('mina')
    assert not t.pg.evaluate(NA_PRACA)
    t.fechar()


def necro_coveira(p, pasta):
    """A terceira fala da Coveira só vem com a 3ª brasa e depois da segunda."""
    t = Tela(p, pasta, salvo_08(brasas=3))
    r = t.pg.evaluate("""Promise.all([import('/js/falas.js'), import('/js/progresso.js')]).then(([f, m]) => [[2, []], [3, []], [2, ['coveira2']], [3, ['coveira2']]].map(([brasas, ouvidas]) => {
      Object.assign(m.jogo, { brasas, ouvidas }); const nome = f.revelaDe('coveira', brasas, ouvidas); return [nome, m.aOuvir('coveira3')]; }))""")
    assert r == [['coveira2', False], ['coveira2', False], ['coveira2', False], ['coveira3', True]], r
    t.pg.evaluate("Promise.all([import('/js/progresso.js')]).then(([m]) => { m.jogo.brasas = 2; jogo.scene.start('Cidade', { cidade: 'mina' }); })")
    t.cena('Cidade')
    assert not t.pg.evaluate("cena('Cidade').pontos.some((o) => o.quem === 'necromancer')")  # só com a 3ª brasa
    t.fechar()


def necro_turnos(p, pasta):
    """Em turnos: Dreno devolve metade do dano; o esqueleto bate na hora do chamado (1 ação) e ao fim das duas vezes seguintes, e some; preso e Defender contam; vida do monstro e herói caído."""
    t = Tela(p, pasta, com_ele())
    t.ir('Turnos')
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(700)
    t.pg.evaluate("vez('necromancer')")
    t.pg.wait_for_timeout(500)
    r = t.pg.evaluate("""(async () => { const { HEROIS } = await import('/js/dados.js'); const u = h.necromancer, e = S.inimigos[0]; u.vida = 5; const mp = u.mp, vida = e.vida; acelerar(4);
      await S.agir(u, [e], HEROIS.necromancer.hab, null); return [mp - u.mp, vida - e.vida, u.vida - 5, u.max]; })()""")
    assert r[0] == 8 and r[1] > 0 and r[2] == min(r[3] - 5, int(r[1] * 0.5 + 0.5)), r
    t.pg.evaluate("vez('necromancer'); h.necromancer.mp = 30")
    t.pg.wait_for_timeout(300)
    t.comando('bs[3]', 800)
    lista = t.pg.evaluate("S.bMagias.filter((b) => b.visible).map((b) => [b.list[2].text, b.ligado])")
    assert lista == [['Dreno 8 MP', True], ['Último favor 12 MP', True]], lista
    SOMA = 'S.inimigos.reduce((a, e) => a + e.vida, 0)'
    antes = t.pg.evaluate(SOMA)
    t.comando('bMagias[1]', 300)
    t.pg.wait_for_function('() => h.necromancer.favor?.resta === 2 && S.bMagias !== null && h.necromancer.cargas === 1', timeout=9000)
    t.pg.wait_for_timeout(900)
    assert t.pg.evaluate(SOMA) < antes  # o primeiro golpe sai na hora
    assert t.pg.evaluate(FAVOR) == [2, 1] and t.pg.evaluate('[h.necromancer.mp, passou, S.alvosApoio(h.necromancer.apoios[0]).length]') == [18, 0, 0]
    assert t.pg.evaluate('S.vivos(true).length') == 4  # o esqueleto não conta como vivo
    t.foto('necro-turnos-esqueleto')
    # com carga sobrando não golpeia, e o fim da vez do chamado também não
    fim = "(async (c) => { const u = h.necromancer, e = S.inimigos[0], v = e.vida; S.ativo = u; u.cargas = c; await S.encerrar(); return v - e.vida; })"
    assert t.pg.evaluate(f"{fim}(1)") == 0 and t.pg.evaluate(f"{fim}(0)") == 0 and t.pg.evaluate(FAVOR)[0] == 2
    dano = t.pg.evaluate(f"{fim}(0)")
    assert dano > 0 and t.pg.evaluate(FAVOR)[0] == 1, dano
    # Defender encerra a vez: sai o terceiro golpe, e ele some
    r = t.pg.evaluate("(async () => { const e = S.inimigos[0], v = e.vida; S.ativo = h.necromancer; h.necromancer.cargas = 2; await S.defender(); return v - e.vida; })()")
    t.pg.wait_for_timeout(500)
    assert r > 0 and t.pg.evaluate(FAVOR) == [None, 0], r
    assert t.pg.evaluate('S.alvosApoio(h.necromancer.apoios[0]).length') == 1  # pode chamar de novo
    # chamado na última ação: o golpe sai na hora; preso, a vez perdida também conta
    r = t.pg.evaluate("(async () => { const e = S.inimigos[0], v = e.vida; S.ativo = h.necromancer; h.necromancer.cargas = 1; h.necromancer.mp = 30; await S.apoiar(h.necromancer.apoios[0]); return v - e.vida; })()")
    assert r > 0 and t.pg.evaluate(FAVOR)[0] == 2, r
    preso = "(async () => { const e = S.inimigos[0], v = e.vida; h.necromancer.preso = true; S.ativo = h.necromancer; await S.vezDoHeroi(h.necromancer); h.necromancer.preso = false; return v - e.vida; })()"
    r = t.pg.evaluate(preso)
    assert r > 0 and t.pg.evaluate(FAVOR)[0] == 1, r
    t.pg.evaluate(preso)
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate(FAVOR) == [None, 0]
    # o Necromante cai: o esqueleto some junto
    t.pg.evaluate("(async () => { const { ferir } = await import('/js/combate.js'); S.ativo = h.necromancer; h.necromancer.mp = 30; await S.apoiar(h.necromancer.apoios[0]); await ferir(S, h.necromancer, 9999); })()")
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate(FAVOR) == [None, 0]
    t.fechar()


def necro_fim_de_luta(p, pasta):
    """A luta acaba com o esqueleto em campo: ele some, não conta XP e não vai para o salvo; na luta seguinte e com o grupo trocado não há esqueleto."""
    t = Tela(p, pasta, com_ele(etapa=1, liberados=[*GRUPO, 'necromancer']))
    t.ir('Turnos')
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(700)
    t.pg.evaluate("(async () => { acelerar(4); S.ativo = h.necromancer; h.necromancer.cargas = 2; await S.apoiar(h.necromancer.apoios[0]); S.inimigos.forEach((e) => { e.vida = 1; }); })()")
    t.pg.wait_for_timeout(300)
    assert t.pg.evaluate(FAVOR) == [2, 1]
    t.pg.evaluate("(async () => { for (const e of S.inimigos) await S.golpearMonstro(e, 50, 'corte'); S.ativo = h.necromancer; h.necromancer.cargas = 0; await S.encerrar(); })()")
    t.pg.wait_for_timeout(700)
    assert t.pg.evaluate('S.fim') is True and t.pg.evaluate(FAVOR) == [None, 0]
    j = t.dados()
    assert 'favor' not in json.dumps(j) and set(j['xp']) == set(todos(0)) | {'necromancer'}, j['xp']
    t.ir('Grupo')
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.alternarNoGrupo('necromancer'); m.alternarNoGrupo('mage'); })")
    assert sorted(t.dados()['grupo']) == sorted(GRUPO), t.dados()['grupo']
    t.ir('Turnos')
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate("cena('Turnos').herois.every((u) => !u.favor) && !cena('Turnos').children.list.some((o) => o.isTinted && o.texture?.key.startsWith('skeleton-warrior'))")
    # o golpe do chamado derruba o último monstro: vitória, sem esqueleto
    t.pg.evaluate("import('/js/progresso.js').then((m) => { m.alternarNoGrupo('mage'); m.alternarNoGrupo('necromancer'); })")
    t.ir('Turnos')
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(700)
    t.pg.evaluate("(async () => { acelerar(4); S.inimigos.forEach((e, i) => { e.vida = i ? 0 : 1; e.vivo = !i; }); S.ativo = h.necromancer; h.necromancer.cargas = 2; await S.apoiar(h.necromancer.apoios[0]); })()")
    t.pg.wait_for_timeout(700)
    assert t.pg.evaluate('S.fim') is True and t.pg.evaluate(FAVOR) == [None, 0]
    t.fechar()


def necro_retomar(p, pasta):
    """Fechar o jogo com o esqueleto em campo e continuar: a luta recomeça sem ele, com o MP de antes, e dá para chamar de novo."""
    t = Tela(p, pasta, com_ele(etapa=1))
    t.ir('Turnos')
    t.pg.wait_for_timeout(700)
    mp = t.pg.evaluate("(() => { window.S = cena('Turnos'); window.h = Object.fromEntries(S.herois.map((u) => [u.cls, u])); return h.necromancer.mp; })()")
    assert t.dados().get('luta'), 'a luta não ficou guardada'
    t.pg.evaluate("(async () => { acelerar(4); S.proximo = () => {}; S.ativo = h.necromancer; h.necromancer.cargas = 2; await S.apoiar(h.necromancer.apoios[0]); })()")
    assert t.pg.evaluate('[h.necromancer.mp, h.necromancer.favor.resta]') == [mp - 12, 2]  # fecha no meio: um golpe dado, dois por dar
    t.pg.reload()
    t.preparar()
    t.clicar(640, 440)  # Continuar
    t.cena('Turnos')
    t.pg.wait_for_timeout(900)
    t.pg.evaluate("(() => { window.S = cena('Turnos'); window.h = Object.fromEntries(S.herois.map((u) => [u.cls, u])); })()")
    assert t.pg.evaluate(FAVOR) == [None, 0] and t.pg.evaluate('[h.necromancer.mp, S.alvosApoio(h.necromancer.apoios[0]).length]') == [mp, 1]
    t.fechar()


def necro_chefe(p, pasta):
    """No chefe: o esqueleto não ocupa casa; sem monstro até 4 casas o golpe não se gasta; perto, golpeia no chamado e ao fim das vezes; "Fim do turno" também vale; morte o dispensa."""
    t = Tela(p, pasta, com_ele(etapa=3))
    t.ir('Tatico')
    t.pg.evaluate("""(() => { const s = window.S = cena('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u])); window.e = s.vivos(false)[0];
      window.por = (u, c, r) => { u.c = c; u.r = r; const p = s.pe(u, c, r); u.spr.setPosition(p.x, p.y).setDepth(p.y); }; e.vida = e.max = 9000; s.marcar = () => {}; })()""")
    t.pg.wait_for_timeout(450)
    c, r = t.pg.evaluate('[h.necromancer.c, h.necromancer.r]')
    t.clicar(*CASA(c, r), 200)
    t.clicar(640, 680, 250)  # Magias
    lista = t.pg.evaluate("S.bLista.filter((b) => b.visible).map((b) => [b.list[1].text, b.x, b.y])")
    assert [n for n, *_ in lista] == ['Dreno 8 MP', 'Último favor 12 MP'], lista
    t.clicar(*lista[1][1:], 250)
    assert t.pg.evaluate('[S.mira.apoio.id, S.alvosApoio(S.mira.apoio).map((u) => u.cls)]') == ['favor', ['necromancer']]
    t.foto('necro-chefe-mira')
    vida = t.pg.evaluate('e.vida')  # o Slime começa a mais de 4 casas: chamar não gasta golpe
    t.clicar(*t.pg.evaluate('[S.bOk.x, S.bOk.y]'), 100)
    t.pg.wait_for_function('() => !S.ocupado && h.necromancer.favor', timeout=8000)
    assert t.pg.evaluate('[h.necromancer.favor.resta, S.vivos(true).length, h.necromancer.cargas, e.vida]') == [3, 4, 1, vida]
    t.foto('necro-chefe-chamado')
    # vez dele encerrada na própria rodada da magia: não golpeia
    r = t.pg.evaluate("(async () => { const v = e.vida; acelerar(4); await S.gastar(h.necromancer); return [v - e.vida, h.necromancer.favor.resta]; })()")
    assert r == [0, 3], r
    vez = """(async (perto) => { const u = h.necromancer; u.agiu = false; u.cargas = 2; por(u, 0, 0); por(e, perto ? 3 : 11, perto ? 0 : 6); const v = e.vida;
      await S.gastar(u); return [v - e.vida, u.favor?.resta ?? null, S.ocupado]; })"""
    assert t.pg.evaluate(f"{vez}(false)") == [0, 3, False]  # fora do alcance: não gasta
    dano, resta, ocupado = t.pg.evaluate(f"{vez}(true)")
    assert dano > 0 and resta == 2 and not ocupado, (dano, resta, ocupado)
    # quem não agiu até o "Fim do turno" também encerrou a vez
    t.pg.evaluate("por(h.necromancer, 0, 0); por(e, 3, 0); S.vivos(false).forEach((x) => { x.cargas = 0; x.mov = 0; }); S.vivos(true).forEach((u) => { u.agiu = false; }); window.v = e.vida; 0")
    t.fim_do_turno()
    t.pg.wait_for_function('() => !S.ocupado && S.rodada === 1', timeout=12000)
    assert t.pg.evaluate('[v > e.vida, h.necromancer.favor.resta]') == [True, 1]
    assert t.pg.evaluate("S.children.list.filter((o) => o.active && o.isTinted && o.texture?.key.startsWith('skeleton-warrior')).length") == 0  # surge e some
    t.foto('necro-chefe-icone')
    # chamado com o monstro ao alcance: o primeiro golpe sai na hora, e a ação que sobra continua valendo
    r = t.pg.evaluate("""(async () => { const u = h.necromancer; u.favor = null; u.mp = 30; u.agiu = false; u.cargas = 2; por(u, 0, 0); por(e, 3, 0); S.sel = u; const v = e.vida;
      await S.usarApoio(u.apoios[0], [u]); return [v > e.vida, u.favor.resta, u.cargas, u.agiu, S.ocupado]; })()""")
    assert r == [True, 2, 1, False, False], r
    r = t.pg.evaluate("(async () => { const { ferir } = await import('/js/combate.js'); await ferir(S, h.necromancer, 9999); return h.necromancer.favor; })()")
    assert r is None
    t.fechar()


VESTE_NECRO = {'necromancer': {'arma': it('lanterna-prata', 'raro'), 'cabeca': it('necromancer-cabeca-1'), 'corpo': it('necromancer-corpo-10'), 'maos': it('necromancer-maos-10'), 'pes': it('necromancer-pes-5')}}
POSES_13 = """['idle-1', 'idle-2', 'walk-1', 'walk-2', 'walk-3', 'golpe-1', 'golpe-2', 'golpe-3', 'golpe-4', 'golpe-5', 'golpe-6', 'defend-1', 'defend-2'].map((q) => { const c = jogo.textures.get('necromancer-' + q).getSourceImage(),
  d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0, b = 0; for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) if (d[(y * c.width + x) * 4 + 3] > 128) { n++; if (x < 2 || x > c.width - 3 || y < 1) b++; } return [n, b]; })"""


def necro_itens(p, pasta):
    """Itens vestidos nas 13 poses sem corte na borda, mochila, Grupo e a lanterna de prata só na loja do Fundidor."""
    t = Tela(p, pasta, com_ele(etapa=1, veste=VESTE_NECRO, moedas=900, bolsa=[it('necromancer-pes-10'), it('lanterna-bronze'), it('necromancer-corpo-5', 'epico')]))
    t.ir('Mochila')
    t.pg.wait_for_timeout(400)
    t.clicar(465, 150, 500)
    assert t.pg.evaluate("cena('Mochila').estado.cls") == 'necromancer'
    camadas = t.pg.evaluate("cena('Mochila').boneco.camadas.map((i) => i.texture.key)")
    assert camadas == ['necromancer-pes-5', 'necromancer-corpo-10', 'necromancer-maos-10', 'necromancer-cabeca-1'], camadas
    t.foto('necro-mochila')
    medidas = t.pg.evaluate(POSES_13)
    assert len(medidas) == 13 and all(n > 4000 and b == 0 for n, b in medidas), medidas
    for quem, tem in (('fundidor', True), ('ferreira', False)):
        t.pg.evaluate("(q) => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); setTimeout(() => jogo.scene.start('Loja', { quem: q }), 80); }", quem)
        t.cena('Loja')
        t.pg.wait_for_timeout(500)
        # quatro armas por folha: junta o que aparece nas duas
        textos = t.pg.evaluate("(() => { const s = cena('Loja'), v = []; const ver = (o) => { if (o.text) v.push(o.text); o.list?.forEach(ver); }; for (const f of [1, 0]) { s.folha = f; s.desenhar(); s.children.list.forEach(ver); } return v.join(' | '); })()")
        assert ('Lanterna de prata' in textos) == tem, (quem, textos)
        t.foto(f'necro-loja-{quem}')
    t.ir('Grupo')
    t.pg.wait_for_timeout(500)
    t.foto('necro-grupo')
    t.ir('Turnos')
    t.pg.wait_for_timeout(1200)
    t.foto('necro-luta')
    t.fechar()


def necro_telas(p, pasta, alto=390):
    """No celular deitado: luta em turnos com o esqueleto, chefe e mochila."""
    cel = dict(CELULAR, viewport={'width': 844, 'height': alto})
    t = Tela(p, pasta, com_ele(etapa=1, veste=VESTE_NECRO), **cel)
    t.ir('Turnos')
    t.pg.wait_for_timeout(900)
    t.pg.evaluate("(async () => { const S = cena('Turnos'), u = S.herois.find((x) => x.cls === 'necromancer'); S.proximo = () => {}; S.ativo = u; u.cargas = 2; await S.apoiar(u.apoios[0]); })()")
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate("(() => { const S = cena('Turnos'), s = S.herois.find((x) => x.cls === 'necromancer').favor.spr.getBounds(); return s.x >= 0 && s.bottom <= 720 && s.y >= 0; })()")
    t.foto(f'necro-{alto}-turnos')
    # nos dois lugares do fundo, com o menu dele aberto: inteiro no que a câmera mostra
    for n, casa in enumerate(([240, 350], [230, 575])):
        t.pg.evaluate("""([x, y]) => { const S = cena('Turnos'), u = S.herois.find((h) => h.cls === 'necromancer'); u.favor.spr.destroy(); u.casa = { ...u.casa, x, y }; u.spr.setPosition(x, y);
          u.favor.spr = S.erguerFavor(u); u.cargas = 2; S.ativo = u; S.menu(); }""", casa)
        t.pg.wait_for_timeout(800)
        fora = t.pg.evaluate("""(() => { const S = cena('Turnos'), b = S.herois.find((h) => h.cls === 'necromancer').favor.spr.getBounds(), v = S.cameras.main.worldView;
          return [b.x - v.x, v.right - b.right, b.y - v.y, v.bottom - b.bottom].map(Math.round); })()""")
        assert min(fora) >= 0, (casa, fora)
        t.foto(f'necro-{alto}-menu-{n}')
    t.ir('Mochila')
    t.pg.wait_for_timeout(600)
    t.foto(f'necro-{alto}-mochila')
    t.fechar()


def necro_salvo(p, pasta):
    """Salvo antigo abre sem ele; salvo mexido com ele antes da 3ª brasa perde o herói e a missão não se trata."""
    t = Tela(p, pasta, salvo(versao=4, etapa=2, xp=700))
    j = t.pg.evaluate(LER)
    assert (j['grupo'], j['xp']['necromancer'], j['veste']['necromancer']) == (GRUPO, 0, {'arma': it('lanterna-mina')}) and 'necromancer' not in j['liberados'], j
    t.fechar()
    t = Tela(p, pasta, com_ele(brasas=2, liberados=list(GRUPO) + ['necromancer'], missoes={'pessoas': {'largar': {'p': {'passo': 2}, 'feita': False}}}))
    j = t.pg.evaluate(LER)
    assert 'necromancer' not in j['liberados'] and 'necromancer' not in j['grupo'], j['grupo']
    assert prog(t, "return m.missaoCom('necromancer');") is None
    t.fechar()


PARTES.update({'necro-missao': necro_missao, 'necro-missao-cheio': partial(necro_missao, cheio=True), 'necro-coveira': necro_coveira, 'necro-turnos': necro_turnos,
               'necro-fim': necro_fim_de_luta, 'necro-retomar': necro_retomar, 'necro-chefe': necro_chefe, 'necro-itens': necro_itens,
               'necro-844x390': necro_telas, 'necro-844x340': partial(necro_telas, alto=340), 'necro-salvo': necro_salvo})


# ---- Paladino (missão "Troca de guarda", Guardar, roupas) ----
COM_PALADINO = ['warrior', 'mage', 'paladin', 'dwarf']


def com_paladino(etapa=2, nivel_xp=9950, **k):
    "Salvo com o Paladino no lugar do Ladino, todos no nível 15 e a 4ª brasa acesa."
    return salvo(**{'versao': 6, 'etapa': etapa, 'brasas': 4, 'ouvidas': list(REVELADO), 'liberados': GRUPO + ['paladin'], 'grupo': COM_PALADINO, 'xp': dict.fromkeys(GRUPO + ['paladin'], nivel_xp),
                    'fim2Contado': True, 'fim3Contado': True, 'fim4Contado': True, **k})


def pal_missao(p, pasta, cheio=False, larg=1280, alto=720):
    """Na praça da Montanha só com a 4ª brasa; o Sineiro, depois o Guarda na vila; entra no nível do grupo, no grupo ou, cheio, na taverna; a Hospedeira conta do pão."""
    NA_PRACA = "cena('Cidade').pontos.some((o) => o.quem === 'paladin')"
    base = dict(versao=6, brasas=4, etapa=26, xp=9950, mapaLargo=True, fim2Contado=True, fim3Contado=True, fim4Contado=True, fim5Contado=True, fim6Contado=True,
                bandos={'ruinas': [0, 1, 2], 'mina': [0, 1, 2]}, ouvidas=[*REVELADO, 'coveira2', 'coveira3', 'sineiro'],
                liberados=list(GRUPO), grupo=GRUPO if cheio else GRUPO[:3])
    base['xp'] = {c: 9950 if c == 'warrior' else 8250 for c in GRUPO}
    t = Tela(p, pasta, salvo(**base), viewport={'width': larg, 'height': alto})
    t.pg.evaluate("Promise.all([import('/js/missoes.js'), import('/js/progresso.js')]).then(([{ MISSOES }, { jogo, salvar }]) => { for (const id in MISSOES) if (id !== 'troca') jogo.missoes.pessoas[id] = { p: {}, feita: true }; salvar(); })")

    def ir(c):
        t.pg.evaluate("for (const s of jogo.scene.getScenes(true)) s.scene.stop(); 0")
        t.pg.wait_for_timeout(80)
        t.pg.evaluate(f"jogo.scene.start('Cidade', {{ cidade: '{c}' }}); 0")
        t.cena('Cidade')
        t.pg.wait_for_timeout(350)

    def fala(q, foto=None):
        t.pg.evaluate("q => { acelerar(4); const s = cena('Cidade'); s.agir(s.pontos.find((o) => o.quem === q)); }", q)
        falas = [f for _, f in ouvir_tudo(t, foto=foto and f'pal-conversa-{foto}-{larg}', quais=(1, 4))]
        t.pg.wait_for_timeout(500)
        if t.pg.evaluate("ativa('Loja')"):
            t.pg.evaluate("jogo.scene.stop('Loja'); 0")
        return falas

    ir('montanha')
    s = "const s = cena('Cidade'), o = s.pontos.find((q) => q.quem === 'paladin');"
    assert t.pg.evaluate(f"(() => {{ {s} return [s.livre(o.x, o.y), !!o.sinal]; }})()") == [True, True]
    t.pg.evaluate(f"(() => {{ {s} s.passeio.lider.spr.setPosition(o.x - 90, o.y + 10); }})()")
    t.pg.wait_for_timeout(700)
    t.foto(f'pal-praca-{int(cheio)}-{larg}')
    assert fala('paladin', None if cheio else 'pede')[0].startswith('Alto. Este é o meu posto')
    assert fala('paladin') == ['Perguntem ao sineiro se a estrada está segura. Eu espero. É o que faço.']
    ir('montanha')
    if not cheio:  # o objetivo aceito: o sinal sobre quem se deve procurar
        ir('montanha')
        t.foto(f'pal-objetivo-{larg}')
    assert fala('sineiro', None if cheio else 'passo')[0].startswith('Ele está ali há semanas')
    ir('montanha')
    assert fala('paladin') == ['Falta um guarda que aceite o turno. Guarda de verdade. Com apito, de preferência.']
    t.ir('Vila')
    t.pg.wait_for_timeout(500)
    t.pg.evaluate("Promise.all([import('/js/progresso.js')]).then(([m]) => { const f = m.missaoCom('guarda'); m.tratar(f); window.passo = [f.id, f.tipo]; })")
    t.pg.wait_for_function('() => window.passo')
    assert t.pg.evaluate('passo') == ['troca', 'passo']
    ir('montanha')
    antes = t.dados()
    assert 'paladin' not in antes['liberados'] and antes['xp']['paladin'] == 0
    assert fala('paladin', None if cheio else 'entrega')[0].startswith('Posto passado')
    j = t.dados()
    assert 'paladin' in j['liberados'] and ('paladin' in j['grupo']) == (not cheio) and j['missoes']['pessoas']['troca']['feita'], j['grupo']
    assert j['xp']['paladin'] == 9950 and j['moedas'] == antes['moedas'] + 20, (j['xp'], antes['moedas'], j['moedas'])
    ir('montanha')
    assert not t.pg.evaluate(NA_PRACA)
    assert fala('hospedeira')[0].startswith('Achei um pão')
    ir('montanha')
    t.pg.wait_for_timeout(500)
    t.foto(f'pal-fim-{int(cheio)}-{larg}')
    if not cheio:  # entrou no grupo
        t.ir('Grupo')
        t.pg.wait_for_timeout(700)
        x, y = t.pg.evaluate("(() => { const b = cena('Grupo').children.list.find((o) => o.list?.some((x) => x.text === '›')), c = jogo.canvas.getBoundingClientRect(); return [c.x + b.x * c.width / 1280, c.y + b.y * c.width / 1280]; })()")
        t.clicar(x, y, 700)
        assert t.pg.evaluate("cena('Grupo').children.list.some((o) => o.text === '2/2')")
        t.foto(f'pal-entrou-{larg}')
    t.fechar()


GUARDA_0 = """(() => { window.prox = cena('Turnos').proximo.bind(cena('Turnos')); })()"""
# um golpe de monstro em `quem`; devolve quanto cada um perdeu
GOLPE = """(async ([quem, id]) => { acelerar(4); const e = S.inimigos[0]; const antes = Object.fromEntries(S.herois.map((u) => [u.cls, u.vida]));
  e.tonto = false; e.fumaca = null; const sorte_ = Math.random; Math.random = () => 0.5; try { await S.executar(e, { id, alvo: h[quem] }); } finally { Math.random = sorte_; } return Object.fromEntries(S.herois.map((u) => [u.cls, antes[u.cls] - u.vida])); })"""


def pal_turnos(p, pasta):
    """Em turnos: Guardar passa o golpe e o que ele deixa ao Paladino pela metade, um amigo por vez, por 2 vezes dele, e acaba se ele cair."""
    t = Tela(p, pasta, com_paladino())
    t.ir('Turnos')
    t.pg.evaluate(GUARDA_0)
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(700)
    t.pg.evaluate("for (const u of S.herois) { u.vida = u.max = 900; u.protecao = 0; u.mp = u.mpMax = 99; }; S.inimigos[0].atk = 100")
    livre = t.pg.evaluate(GOLPE, ['mage', 'chicote'])
    assert livre['mage'] > 0 and livre['paladin'] == 0, livre
    t.pg.evaluate("vez('paladin')")
    t.pg.wait_for_timeout(400)
    t.comando('bs[3]', 600)
    lista = t.pg.evaluate("S.bMagias.filter((b) => b.visible).map((b) => [b.list[2].text, b.ligado])")
    assert lista == [['Golpe de luz 7 MP', True], ['Guardar 6 MP', True]], lista
    t.foto('pal-turnos-magias')
    mp = t.pg.evaluate('h.paladin.mp')
    assert t.pg.evaluate("S.alvosApoio(S.ativo.apoios[0]).map((u) => u.cls).sort()") == ['dwarf', 'mage', 'warrior']  # não guarda a si mesmo
    t.pg.evaluate("(async () => { acelerar(4); S.esconder(); await S.apoiar(S.ativo.apoios[0], h.mage); })()")
    assert t.pg.evaluate("[h.paladin.mp, h.mage.guarda.turnos, h.mage.guarda.corte]") == [mp - 6, 2, 0.5]
    g = t.pg.evaluate(GOLPE, ['mage', 'chicote'])
    assert g['mage'] == 0 and g['paladin'] == round(livre['mage'] / 2), (livre, g)
    assert t.pg.evaluate("import('/js/previsto.js').then((m) => m.danoPrevisto(S.inimigos[0], { id: 'chicote', alvo: h.mage }, 4))") == g['paladin']
    # o que o golpe deixa (ácido, atordoamento) vai junto
    t.pg.evaluate(GOLPE, ['mage', 'acido'])
    assert t.pg.evaluate("[!!h.mage.acido, !!h.paladin.acido]") == [False, True]
    t.pg.evaluate('h.paladin.acido = null')
    # quem não é o guardado apanha como sempre
    outro = t.pg.evaluate(GOLPE, ['dwarf', 'chicote'])
    assert outro['dwarf'] > 0 and outro['paladin'] == 0, outro
    # o anúncio mostra o retrato de quem leva, e a marca do guardado fica inteira na tela, mesmo com a câmera perto
    r = t.pg.evaluate("""(() => { const e = S.inimigos[0]; e.golpe = { id: 'chicote', alvo: h.mage }; e.depois = [{ id: 'acido', alvo: h.mage }]; S.ativo = h.warrior; S.fim = false; S.avisos();
      return [e.rosto.texture.key, e.menores[0].rosto.texture.key]; })()""")
    assert r == ['retrato-paladin', 'retrato-paladin'], r
    # o aviso de que vai cair soma por quem leva: um golpe nele e outro guardado, que também cai nele
    r = t.pg.evaluate("""async () => { const { danoPrevisto } = await import('/js/previsto.js'), e = S.inimigos[0], g1 = { id: 'chicote', alvo: h.paladin }, g2 = { id: 'acido', alvo: h.mage };
      e.golpe = g1; e.depois = [g2]; const d1 = danoPrevisto(e, g1, 4), d2 = danoPrevisto(e, g2, 4, [g1]), cor = (vida) => { h.paladin.vida = vida; S.avisos(); return e.menores[0].dano.style.color; };
      const r = [d1, d2, cor(d1 + d2), cor(d1 + d2 + 1)]; h.paladin.vida = 900; g1.alvo = h.mage; S.avisos(); return r; }""")
    assert r[0] > 0 and r[1] > 0 and r[2] == '#ff5a4a' and r[3] != '#ff5a4a', r
    # golpe sem alvo (grito, musgo, escudo) antes de um com alvo: o anúncio segue, e o sem alvo não soma
    r = t.pg.evaluate("""() => { const e = S.inimigos[0], antes = [e.golpe, e.depois]; e.golpe = { id: 'musgo' }; e.depois = [{ id: 'cipo', alvo: h.mage }]; S.avisos();
      const r = [e.menores[0].rosto.visible, e.menores[0].rosto.texture.key]; [e.golpe, e.depois] = antes; S.avisos(); return r; }""")
    assert r[0] and r[1].startswith('retrato-'), r
    for perto in (False, True):
        t.pg.evaluate("p => S.palco.focar(p ? { x: 170, y: 58, zoom: 1.25 } : {}, 1)", perto)
        t.pg.wait_for_timeout(300)
        r = t.pg.evaluate("""(() => { const v = S.cameras.main.worldView, m = S.children.list.filter((o) => o.visible && o.texture?.key === 'luta-guardar');
          return m.map((o) => [o.x - o.displayWidth / 2 - v.x, v.right - o.x - o.displayWidth / 2, o.x - h.mage.casa.x]); })()""")
        assert len(r) == 1 and min(r[0][:2]) >= 0 and r[0][2] > 0, (perto, r)  # inteira na tela e à direita do herói
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate("h.mage.aura?.id") == 'guardar'
    t.foto('pal-turnos-guardando')
    t.pg.evaluate("S.palco.focar({}, 1)")
    # um amigo por vez
    t.pg.evaluate("vez('paladin')")
    t.pg.evaluate("(async () => { S.esconder(); await S.apoiar(S.ativo.apoios[0], h.dwarf); })()")
    assert t.pg.evaluate("[!!h.mage.guarda, !!h.dwarf.guarda]") == [False, True]
    # duas vezes dele, contadas como a Muralha
    conta = "(() => { S.ativo = null; S.fila = [h.paladin, h.warrior]; S.fim = false; prox(); return h.dwarf.guarda?.turnos ?? null; })()"
    assert t.pg.evaluate(conta) == 1
    assert t.pg.evaluate(conta) is None
    d = t.pg.evaluate(GOLPE, ['dwarf', 'chicote'])
    assert d['dwarf'] > 0 and d['paladin'] == 0, d
    # caído não guarda, e quem volta não retoma
    t.pg.evaluate("vez('paladin')")
    t.pg.evaluate("(async () => { S.esconder(); await S.apoiar(S.ativo.apoios[0], h.mage); h.paladin.vida = 0; h.paladin.vivo = false; })()")
    c = t.pg.evaluate(GOLPE, ['mage', 'chicote'])
    assert c['mage'] > 0 and c['paladin'] == 0, c
    t.pg.evaluate("S.reerguer(h.paladin, 0.5)")
    assert t.pg.evaluate("!!h.mage.guarda") is False
    # engolir: quem vai para a boca é o Paladino
    t.pg.evaluate("vez('paladin')")
    t.pg.evaluate("(async () => { S.esconder(); await S.apoiar(S.ativo.apoios[0], h.mage); })()")
    t.pg.evaluate(GOLPE, ['mage', 'engolir'])
    assert t.pg.evaluate("[S.inimigos[0].dentro?.cls, !!h.mage.preso, !!h.paladin.preso]") == ['paladin', False, True]
    preso = t.pg.evaluate(GOLPE, ['mage', 'chicote'])  # engolido, não guarda
    assert preso['mage'] > 0, preso
    t.pg.evaluate("(async () => { await S.soltar(S.inimigos[0]); })()")
    # Golpe de luz bate a mais em esqueleto; Escudada atrasa; Clarão pega todos
    r = t.pg.evaluate("""(async () => { const { MAGIAS } = await import('/js/magias.js'), h_ = await import('/js/habilidades.js'); const e = S.inimigos[0];
      return [h_.noOsso(MAGIAS['golpe-de-luz'], { tex: 'skeleton-warrior' }), h_.noOsso(MAGIAS.clarao, { tex: 'skeleton-warrior' }), h_.noOsso(MAGIAS['golpe-de-luz'], e), MAGIAS.escudada.atrasa]; })()""")
    assert r == [1.3, 1.3, 1, True], r
    assert not [e for e in t.erros if 'favicon' not in e], t.erros
    t.fechar()


def pal_tatico(p, pasta):
    """No tabuleiro: Guardar só com o amigo a até 3 casas (ao lançar e na hora do golpe), por 2 vezes dos inimigos; a marca do chefe no chão não passa."""
    t = Tela(p, pasta, com_paladino(etapa=3))
    t.ir('Tatico')
    t.pg.evaluate("""(() => { const s = window.S = cena('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u])); window.e = s.vivos(false)[0];
      window.por = (u, c, r) => { u.c = c; u.r = r; const p = s.pe(u, c, r); u.spr.setPosition(p.x, p.y).setDepth(p.y); }; e.vida = e.max = 9000;
      for (const u of s.vivos(true)) { u.vida = u.max = 900; u.protecao = 0; u.mp = u.mpMax = 99; } })()""")
    t.pg.wait_for_timeout(450)
    t.pg.evaluate("por(h.paladin, 1, 1); por(h.mage, 4, 1); por(h.dwarf, 5, 1); por(h.warrior, 1, 5); por(e, 9, 3)")
    assert t.pg.evaluate("S.podeApoio(h.paladin, h.paladin.apoios[0])")
    t.pg.evaluate("por(h.mage, 4, 2); por(h.warrior, 1, 5)")  # o Mago a 4 casas, o Guerreiro a 4
    t.clicar(*CASA(1, 1), 250)
    assert t.pg.evaluate("S.alvosApoio(S.sel.apoios[0]).map((u) => u.cls)") == []
    assert not t.pg.evaluate("S.podeApoio(h.paladin, h.paladin.apoios[0])")
    t.pg.evaluate("por(h.mage, 4, 1)")  # 3 casas
    assert t.pg.evaluate("S.alvosApoio(S.sel.apoios[0]).map((u) => u.cls)") == ['mage']
    t.clicar(640, 680, 300)  # Magias
    nomes = t.pg.evaluate("S.bLista.filter((b) => b.visible).map((b) => [b.list[1].text, b.x, b.y])")
    assert [n for n, *_ in nomes] == ['Golpe de luz 7 MP', 'Guardar 6 MP'], nomes
    t.clicar(*nomes[1][1:], 200)
    t.pg.wait_for_function('() => !S.ocupado && !!h.mage.guarda', timeout=8000)
    assert t.pg.evaluate("[h.mage.guarda.turnos, h.paladin.mp]") == [2, 93]
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate("[h.mage.selo?.visible, h.mage.selo?.texture.key, h.mage.aura?.id]") == [True, 'luta-guardar', 'guardar']
    assert t.pg.evaluate("h.mage.selo.x > h.mage.spr.x")  # à direita, como nos turnos
    # não passa da casa dele nem desce para as barras, que podem ser do vizinho
    assert t.pg.evaluate("[h.mage.selo.x + h.mage.selo.displayWidth / 2 <= h.mage.spr.x + 32, h.mage.selo.y + h.mage.selo.displayHeight / 2 <= h.mage.spr.y + 1]") == [True, True]
    t.foto('pal-tatico-guardando')
    GOLPE_T = """(async () => { acelerar(4); const v = [h.mage.vida, h.paladin.vida]; await S.golpeDoMonstro(h.mage, 100); return [v[0] - h.mage.vida, v[1] - h.paladin.vida]; })()"""
    assert t.pg.evaluate(GOLPE_T) == [0, 50]
    t.pg.evaluate("por(h.mage, 5, 1)")  # saiu do alcance: apanha; voltou: guardado
    assert t.pg.evaluate(GOLPE_T) == [100, 0]
    t.pg.evaluate("por(h.mage, 4, 1)")
    assert t.pg.evaluate(GOLPE_T) == [0, 50]
    # o golpe de verdade do chefe (sem área) passa pelo guardião
    r = t.pg.evaluate("""(async () => { acelerar(4); por(e, 5, 1); const v = [h.mage.vida, h.paladin.vida]; await S.bater(e, h.mage); return [v[0] - h.mage.vida, v[1] - h.paladin.vida]; })()""")
    assert r[0] == 0 and r[1] > 0, r
    # a marca no chão não é guardada
    r = t.pg.evaluate("""(async () => { acelerar(4); const v = [h.mage.vida, h.paladin.vida]; S.marca = { tipo: S.cfg.marcas.find((m) => m !== 'chamar'), area: new Set(['4,1']), passo: [0, 0], c: 4, r: 1 };
      await S.cuspir(); return [v[0] - h.mage.vida, v[1] - h.paladin.vida]; })()""")
    assert r[0] > 0 and r[1] == 0, r
    assert t.pg.evaluate("(() => { S.passarEfeitos(); return h.mage.guarda?.turnos; })()") == 1
    assert t.pg.evaluate("(() => { S.passarEfeitos(); return h.mage.guarda; })()") is None
    assert t.pg.evaluate(GOLPE_T) == [100, 0]
    # Clarão: área em volta dele, aliados também
    t.pg.evaluate("(() => { h.paladin.cargas = 2; h.paladin.agiu = false; por(h.paladin, 4, 3); por(h.mage, 5, 3); por(h.warrior, 0, 0); por(h.dwarf, 11, 6); por(e, 6, 3); })()")
    r = t.pg.evaluate("""(async () => { acelerar(4); const { MAGIAS } = await import('/js/magias.js'); const m = MAGIAS.clarao; S.sel = h.paladin; S.mira = { hab: m }; const alvos = S.naArea(h.paladin, [4, 3]);
      const v = [h.mage.vida, h.warrior.vida, h.paladin.vida, e.vida]; await S.usarHab(alvos, [4, 3], m); return [alvos.map((a) => a.cls ?? a.tex).sort(), v[0] - h.mage.vida, v[1] - h.warrior.vida, v[2] - h.paladin.vida, v[3] - e.vida]; })()""")
    assert 'mage' in r[0] and r[1] > 0 and r[2] == 0 and r[3] == 0 and r[4] > 0, r
    assert not [e for e in t.erros if 'favicon' not in e], t.erros
    t.fechar()


def pal_roupas(p, pasta):
    """Veste as roupas 5, 10, 15 e 25 e as armas do Guerreiro pela mochila, e entra nas duas lutas sem arquivo faltando."""
    ids = [f'paladin-{lugar}-{n}' for n in (5, 10, 15, 25) for lugar in ('corpo', 'maos', 'pernas', 'pes')]
    bolsa = [{'id': i, 'r': 'comum'} for i in ['espada-aco', 'warrior-escudo-25', *ids]]
    t = Tela(p, pasta, com_paladino(bolsa=bolsa))
    troca = """(ids) => import('/js/progresso.js').then((m) => ids.map((id) => m.equipar(m.jogo.bolsa.find((i) => i.id === id), undefined, 'paladin')))"""
    assert t.pg.evaluate(troca, ['espada-aco', 'warrior-escudo-25']) == [True, True]
    for n in (5, 10, 15, 25):
        assert t.pg.evaluate(troca, [f'paladin-{l}-{n}' for l in ('corpo', 'maos', 'pernas', 'pes')]) == [True] * 4, n
        t.ir('Mochila')
        t.pg.evaluate("(() => { const s = cena('Mochila'); s.estado.cls = 'paladin'; s.scene.restart(s.estado); })()")
        t.pg.wait_for_timeout(1500)
        t.foto(f'pal-mochila-{n}')
        t.ir('Turnos')
        t.pg.wait_for_timeout(1200)
        t.foto(f'pal-luta-{n}')
    assert t.dados()['veste']['paladin']['corpo']['id'] == 'paladin-corpo-25'
    assert not t.erros, t.erros
    t.fechar()


def pal_telas(p, pasta, larg=844, alto=390):
    """Os sete heróis: taverna (as duas páginas), mochila e defesa do posto cabem com o Paladino. Título e ranking não listam herói."""
    todos = ['warrior', 'mage', 'rogue', 'dwarf', 'priestess', 'necromancer', 'paladin']
    t = Tela(p, pasta, com_paladino(etapa=26, liberados=todos, grupo=COM_PALADINO, xp=dict.fromkeys(todos, 9950), bandos={'ruinas': [0, 1, 2]}), viewport={'width': larg, 'height': alto})
    t.ir('Grupo')
    t.pg.wait_for_timeout(700)
    t.clicar(*t.pg.evaluate("(() => { const s = cena('Grupo'), c = jogo.scale.canvasBounds, k = c.width / 1280; const b = s.children.list.find((o) => o.list?.some((x) => x.text === '›')); return [c.x + b.x * k, c.y + b.y * k]; })()"), 900)
    t.foto(f'pal-grupo-{larg}')
    t.ir('Mochila')
    t.pg.evaluate("(() => { const s = cena('Mochila'); s.estado.cls = 'paladin'; s.scene.restart(s.estado); })()")
    t.pg.wait_for_timeout(1200)
    t.foto(f'pal-mochila-{larg}')
    assert not [e for e in t.erros if 'favicon' not in e], t.erros
    t.fechar()
    t = na_defesa(p, pasta, liberados=todos, grupo=COM_PALADINO, xp=dict.fromkeys(todos, 9950), brasas=4, viewport={'width': larg, 'height': alto})
    r = t.pg.evaluate("(() => { const h = cena('Tatico').vivos(true).filter((u) => u.heroi); return [h.map((u) => u.cls).sort(), new Set(h.map((u) => `${u.c},${u.r}`)).size]; })()")
    assert r == [sorted(COM_PALADINO), 4], r
    t.foto(f'pal-defesa-{larg}')
    assert not [e for e in t.erros if 'favicon' not in e], t.erros
    t.fechar()


def pal_salvo(p, pasta):
    """Salvo sem o Paladino (0.16.0 e fase 7) abre igual; salvo mexido não o traz antes da 4ª brasa."""
    for nome, k in (('0.16.0', dict(versao=6, etapa=23, brasas=3, liberados=list(GRUPO), grupo=GRUPO, xp={c: 9950 for c in GRUPO})),
                    ('fase7', dict(versao=6, etapa=26, brasas=4, liberados=list(GRUPO), grupo=GRUPO, xp={c: 14100 for c in GRUPO})),
                    ('mexido', dict(versao=6, etapa=23, brasas=3, liberados=GRUPO + ['paladin'], grupo=GRUPO[:3] + ['paladin'], xp={c: 9950 for c in GRUPO}))):
        t = Tela(p, pasta, salvo(**k))
        r = t.pg.evaluate("import('/js/progresso.js').then((m) => { m.continuar(); const j = m.jogo; return [j.etapa, j.brasas, j.liberados, j.grupo, j.xp.paladin, j.veste.paladin.arma.id]; })")
        assert r[0] == k['etapa'] and r[1] == k['brasas'] and r[2] == GRUPO and 'paladin' not in r[3] and r[4] == 0 and r[5] == 'espada-gasta', (nome, r)
        for tela in ('Mapa', 'Mochila'):
            t.ir(tela)
            t.pg.wait_for_timeout(500)
        assert not [e for e in t.erros if 'favicon' not in e], (nome, t.erros)
        t.fechar()
    # a vitória (item na hora e no baú) só diz "Exclusivo" do que o Paladino também usa enquanto ele não entrou
    for liberado in (False, True):
        t = Tela(p, pasta, salvo(versao=6, etapa=26, brasas=4, liberados=GRUPO + (['paladin'] if liberado else []), grupo=GRUPO, xp={c: 14100 for c in GRUPO}))
        t.pg.evaluate("import('/js/progresso.js').then((m) => { m.continuar(); })")
        t.pg.evaluate("Promise.all([import('/js/itens.js'), import('/js/dados.js')]).then(([m, d]) => { const id = Object.keys(m.ITENS).find((k) => d.exclusivoDe(k) && m.serveEm(k, 'paladin')); jogo.scene.getScenes(true).forEach((s) => s.scene.stop()); jogo.scene.start('Resultado', { lugar: 1, ganho: { herois: [{ cls: 'warrior', vivo: true, antes: 130, depois: 130 }], item: { id, r: 'comum' }, pocao: null, bau: { tipo: Object.keys(m.BAU)[0], item: { id, r: 'comum' } }, fraquezas: [] } }); })")
        t.cena('Resultado')
        t.pg.wait_for_timeout(300)
        t.pg.evaluate("cena('Resultado').bau.abrir()")
        t.pg.wait_for_timeout(2500)
        n = t.pg.evaluate("cena('Resultado').children.list.filter((o) => o.type === 'Text' && o.text.includes('Exclusivo')).length")
        assert n == (0 if liberado else 2), (liberado, n)
        assert not [e for e in t.erros if 'favicon' not in e], t.erros
        t.fechar()


def pal_loja(p, pasta, larg=1280, alto=720):
    """Espada e escudo do Guerreiro mostram os dois retratos na banca e na loja de armas só depois que o Paladino entra."""
    for entrou in (False, True):
        herois = GRUPO + (['paladin'] if entrou else [])
        t = Tela(p, pasta, com_paladino(etapa=26, liberados=herois, grupo=GRUPO, xp=dict.fromkeys(herois, 9950), moedas=5000), viewport={'width': larg, 'height': alto})
        rostos = """(() => { const l = []; const anda = (o) => { if (o.texture?.key?.startsWith('retrato-')) l.push([o.texture.key, o.getBounds().centerX > 800 && o.getBounds().centerY > 590 ? 'foco' : 'lista']); o.list?.forEach(anda); }; anda(cena('Loja').conteudo); return l; })()"""
        t.pg.evaluate("jogo.scene.getScenes(true).forEach((s) => s.scene.stop()); setTimeout(() => jogo.scene.start('Loja', { quem: 'mercadora' }), 80); 0")
        t.cena('Loja')
        t.pg.wait_for_timeout(500)
        t.pg.evaluate("(() => { const s = cena('Loja'); s.estado.foco = { id: 'warrior-escudo-5', r: 'comum' }; jogo.scene.getScene('Loja'); import('/js/progresso.js').then((m) => { m.jogo.banca.itens[0] = s.estado.foco = { id: 'warrior-escudo-5', r: 'raro' }; s.desenhar(); }); })()")
        t.pg.wait_for_timeout(500)
        foco = sorted(k for k, onde in t.pg.evaluate(rostos) if onde == 'foco')
        assert foco == (['retrato-paladin', 'retrato-warrior'] if entrou else ['retrato-warrior']), (entrou, foco)
        if entrou:
            t.foto(f'pal-loja-banca-{larg}')
            # com os dois retratos, nenhum texto passa por baixo deles, em nenhuma espada ou escudo que os dois usam
            bate = t.pg.evaluate("""Promise.all([import('/js/progresso.js'), import('/js/itens.js')]).then(([p, m]) => { const s = cena('Loja'), ruim = [];
              for (const id of Object.keys(m.ITENS).filter((k) => m.ITENS[k].de === 'warrior' && m.serveEm(k, 'paladin'))) {
                s.estado.foco = p.jogo.banca.itens[0] = { id, r: 'raro' }; s.desenhar();
                const rostos = [], textos = [];
                // o que aparece é a chapa (list[0]): a imagem é recortada no busto, e o retângulo dela inteira não se vê
                const anda = (o) => { if (o.texture?.key?.startsWith('retrato-') && o.getBounds().centerY > 590) rostos.push(o.parentContainer.list[0].getBounds()); if (o.type === 'Text' && o.text && o.getBounds().centerY > 580) textos.push(o); o.list?.forEach(anda); };
                anda(s.conteudo);
                for (const t of textos) for (const r of rostos) { const b = t.getBounds(); if (b.right > r.left && b.left < r.right && b.bottom > r.top && b.top < r.bottom) ruim.push([id, t.text, Math.round(b.right), Math.round(r.left)]); }
              }
              return ruim; })""")
            assert not bate, bate[:4]
        t.pg.evaluate("jogo.scene.getScenes(true).forEach((s) => s.scene.stop()); setTimeout(() => jogo.scene.start('Loja', { quem: 'ferreira' }), 80); 0")
        t.cena('Loja')
        t.pg.wait_for_timeout(600)
        lista = [k for k, _ in t.pg.evaluate(rostos)]
        assert 'retrato-warrior' in lista and lista.count('retrato-paladin') == (lista.count('retrato-warrior') if entrou else 0), (entrou, lista)
        if entrou:
            t.foto(f'pal-loja-armas-{larg}')
        assert not [e for e in t.erros if 'favicon' not in e], t.erros
        t.fechar()


def lutar_magia(t, modo, magia):
    """Lança `magia` do Paladino na luta já aberta em `modo`, sem esperar o fim."""
    if modo == 'Turnos':
        t.pg.evaluate("""async (id) => { const { MAGIAS } = await import('/js/magias.js'), m = MAGIAS[id]; S.ativo = h.paladin; h.paladin.cargas = h.paladin.cargasMax; h.paladin.mp = 99; S.esconder();
          window.pronto = false; (id === 'guardar' ? S.apoiar(m, h.mage) : S.agir(h.paladin, id === 'clarao' ? S.vivos(false) : [S.inimigos[0]], m)).then(() => { window.pronto = true; }); }""", magia)
    else:
        t.pg.evaluate("""async (id) => { const { MAGIAS } = await import('/js/magias.js'), m = MAGIAS[id]; const c = id === 'clarao';
          por(h.paladin, 4, 3); por(e, c ? 6 : 5, 3); por(h.mage, 2, 3); por(h.warrior, 0, 0); por(h.dwarf, 11, 6);
          S.sel = h.paladin; h.paladin.cargas = h.paladin.cargasMax; h.paladin.agiu = false; h.paladin.mp = 99; h.mage.guarda = null; window.pronto = false;
          let fim; if (id === 'guardar') fim = S.usarApoio(m, [h.mage]); else { S.mira = { hab: m }; fim = S.usarHab(c ? S.naArea(h.paladin, [4, 3], m) : [e], c ? [4, 3] : null, m); }
          fim.then(() => { window.pronto = true; }); }""", magia)


def abrir_luta(t, modo):
    t.ir(modo)
    if modo == 'Turnos':
        t.pg.evaluate(TURNOS_0)
    else:
        t.pg.evaluate("""(() => { const s = window.S = cena('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u])); window.e = s.vivos(false)[0];
          window.por = (u, c, r) => { u.c = c; u.r = r; const p = s.pe(u, c, r); u.spr.setPosition(p.x, p.y).setDepth(p.y); }; })()""")
    t.pg.wait_for_timeout(900)
    t.pg.evaluate("(() => { for (const u of S.vivos(false)) u.vida = u.max = 9000; for (const u of S.vivos(true)) { u.vida = u.max = 900; u.mp = u.mpMax = 99; } })()")


MAGIAS_PAL = ('golpe-de-luz', 'guardar', 'escudada', 'clarao')
# no meio do efeito: o quadro cheio do golpe, ou a aura do Guardar já acesa; para o relógio do jogo para a foto
NO_MEIO = """([modo, id]) => { const s = jogo.scene.getScene(modo);
  const achou = id === 'guardar' ? (modo === 'Turnos' ? s.herois : s.vivos(true)).some((u) => u.aura?.id === 'guardar' && u.aura.im.anims?.currentAnim?.key === 'aura-guardar-fica')
    : s.children.list.find((o) => o.anims?.currentAnim?.key === 'fx-' + id && o.anims.currentFrame.index >= 3);
  if (!achou) return false; window.fx = achou === true ? null : { x: achou.x, y: achou.y, w: achou.displayWidth, px: modo === 'Turnos' ? h.paladin.spr.x : null }; jogo.loop.sleep(); return true; }"""


def pal_magias(p, pasta, larg=1280, alto=720):
    """As quatro magias com ícone e efeito próprios, nos dois modos; o Clarão nasce em volta do Paladino e, no tabuleiro, cobre a área de raio 2."""
    for modo in ('Turnos', 'Tatico'):
        t = Tela(p, pasta, com_paladino(etapa=2 if modo == 'Turnos' else 3), viewport={'width': larg, 'height': alto})
        for id in MAGIAS_PAL:
            abrir_luta(t, modo)
            t.pg.evaluate("jogo.anims.globalTimeScale = 0.35; 0")
            if id == 'clarao':  # quando nasce o efeito e quando cai a primeira vida
                t.pg.evaluate("""(modo) => { const s = cena(modo), vivos = modo === 'Turnos' ? s.inimigos : s.vivos(false), antes = vivos.map((u) => u.vida); window.tempos = {};
                  const ver = () => { if (s.children.list.some((o) => o.anims?.currentAnim?.key === 'fx-clarao')) tempos.raios ??= s.time.now;
                    if (vivos.some((u, i) => u.vida < antes[i])) { tempos.dano = s.time.now; s.events.off('postupdate', ver); } };
                  s.events.on('postupdate', ver); }""", modo)
            lutar_magia(t, modo, id)
            t.pg.wait_for_function(NO_MEIO, arg=[modo, id], timeout=9000, polling=16)
            t.foto(f'pal-magia-{id}-{modo.lower()}-{larg}')
            fx = t.pg.evaluate('window.fx')
            t.pg.evaluate("jogo.loop.wake(); jogo.anims.globalTimeScale = 1; 0")
            if id == 'clarao' and modo == 'Turnos':
                assert abs(fx['x'] - fx['px']) < 2, fx  # no chão, em volta dele, sem sair do lugar
            if id == 'clarao' and modo == 'Tatico':
                assert abs(fx['w'] * 225 / 336 - 5 * 64) < 8, fx  # o anel dourado da arte (225 de 336 px) com a largura da área
            t.pg.wait_for_function('() => window.pronto', timeout=15000)
            if id == 'clarao':
                r = t.pg.evaluate('tempos')
                assert r['dano'] - r['raios'] >= 350, (modo, r)  # os raios sobem antes do número
        assert not [e for e in t.erros if 'favicon' not in e], t.erros
        t.fechar()


def pal_misturas(p, pasta):
    """Casaco (roupa 1) com a manopla de outra roupa: só o antebraço e a mão mudam; a manga continua a do casaco."""
    t = Tela(p, pasta, com_paladino(etapa=2))
    difere = t.pg.evaluate("""async () => { const { jogo: j } = await import('/js/progresso.js'), V = await import('/js/vestido.js');
      const foto = async (m) => { j.veste.paladin = { arma: { id: 'espada-gasta', r: 'comum' }, ...(m > 1 && { maos: { id: `paladin-maos-${m}`, r: 'comum' } }) };
        await V.vestir(window.jogo, 'paladin'); await new Promise((ok) => setTimeout(ok, 350));
        const im = jogo.textures.get('paladin-idle-1').getSourceImage(), c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
        const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0); return g.getImageData(0, 0, c.width, c.height); };
      const um = await foto(1), r = [];
      for (const m of [5, 10, 15, 25]) { const d = await foto(m); let topo = d.height, n = 0;
        for (let i = 0; i < d.data.length; i += 4) if ([0, 1, 2].reduce((s, k) => s + Math.abs(d.data[i + k] - um.data[i + k]), 0) > 40) { topo = Math.min(topo, Math.floor(i / 4 / d.width)); n++; }
        r.push([m, d.height - topo, n]); }
      return r; }""")
    # a manopla aparece (muitos pontos mudam) e nada muda acima de 125 px do pé: ali ficavam os blocos do cotovelo (137)
    assert all(alto <= 125 and n > 500 for _, alto, n in difere), difere
    t.fechar()


def pal_cenas(p, pasta, larg=1280, alto=720):
    """Telas para conferir: os livros nas Magias, golpe nele e queda, duas armas, os três quadros da caminhada e a luta com ele vestido."""
    veste = {'paladin': {'corpo': {'id': 'paladin-corpo-15', 'r': 'raro'}, 'maos': {'id': 'paladin-maos-15', 'r': 'raro'}, 'pernas': {'id': 'paladin-pernas-15', 'r': 'raro'}, 'pes': {'id': 'paladin-pes-15', 'r': 'raro'},
                         'arma': {'id': 'espada-aco', 'r': 'comum'}, 'apoio': {'id': 'espada-aco', 'r': 'raro'}}}
    livros = {'paladin': {'livros': {'escudada': 1, 'clarao': 1}, 'uso': ['golpe-de-luz', 'guardar'], 'minimo': 9}}
    t = Tela(p, pasta, com_paladino(veste=veste, magias=livros, etapa=26, bandos={'ruinas': [0, 1, 2], 'mina': [0, 1, 2]}), viewport={'width': larg, 'height': alto})
    assert t.pg.evaluate("import('/js/progresso.js').then((m) => { m.continuar(); return [m.jogo.veste.paladin.arma.id, m.jogo.veste.paladin.apoio?.id]; })") == ['espada-aco', 'espada-aco']
    t.ir('Mochila')
    t.pg.evaluate("(() => { const s = cena('Mochila'); s.estado.cls = 'paladin'; s.scene.restart(s.estado); })()")
    t.pg.wait_for_timeout(1500)
    t.foto(f'pal-duas-armas-{larg}')
    t.pg.evaluate("jogo.scene.getScenes(true).forEach((s) => s.scene.stop()); setTimeout(() => jogo.scene.start('Magias', { cls: 'paladin', volta: {} }), 80); 0")
    t.cena('Magias')
    t.pg.wait_for_timeout(600)
    t.pg.evaluate("(() => { const s = cena('Magias'); Object.assign(s.estado, { foco: 'clarao', sai: 'clarao' }); s.desenhar(); })()")
    t.pg.wait_for_timeout(500)
    t.foto(f'pal-magias-livros-{larg}')
    abrir_luta(t, 'Turnos')
    t.pg.wait_for_timeout(600)
    t.pg.evaluate("S.ativo = h.paladin; h.paladin.cargas = 2; S.menu(); 0")
    t.pg.wait_for_timeout(700)
    t.foto(f'pal-luta-vestido-{larg}')
    t.pg.evaluate("import('/js/combate.js').then((m) => { S.esconder(); S.palco.focar(); m.ferir(S, h.paladin, 120); }); 0")
    t.pg.wait_for_timeout(250)
    t.foto(f'pal-levando-golpe-{larg}')
    t.pg.wait_for_timeout(700)
    t.pg.evaluate("import('/js/combate.js').then((m) => m.ferir(S, h.paladin, 99999)); 0")
    t.pg.wait_for_timeout(1300)
    assert t.pg.evaluate('h.paladin.vivo') is False
    t.foto(f'pal-caido-{larg}')
    abrir_luta(t, 'Turnos')
    t.pg.evaluate("S.esconder(); S.palco.focar(); h.paladin.spr.stop(); 0")
    for n in (1, 2, 3):
        t.pg.evaluate("n => { h.paladin.spr.setTexture(`paladin-passo-${(n - 1) * 4}`); }", n)
        t.pg.wait_for_timeout(200)
        # de perto: a tela inteira deixaria o passo miúdo
        x, y, w, z = t.pg.evaluate("(() => { const v = S.cameras.main.worldView, b = h.paladin.spr.getBounds(), c = jogo.canvas.getBoundingClientRect(), k = c.width / 1280, z = S.cameras.main.zoom; return [c.x + (b.centerX - v.x) * z * k, c.y + (b.centerY - v.y) * z * k, c.width, z * k]; })()")
        t.pg.screenshot(path=str(t.pasta / f'pal-caminhada-{n}-{larg}.png'), clip={'x': x - 80 * z, 'y': y - 85 * z, 'width': 160 * z, 'height': 170 * z})
    assert not [e for e in t.erros if 'favicon' not in e], t.erros
    t.fechar()


PARTES.update({'pal-magias': pal_magias, 'pal-magias-844': partial(pal_magias, larg=844, alto=390), 'pal-cenas': pal_cenas, 'pal-cenas-844': partial(pal_cenas, larg=844, alto=390),
               'pal-missao-844': partial(pal_missao, larg=844, alto=390)})
PARTES.update({'pal-loja': pal_loja, 'pal-loja-844': partial(pal_loja, larg=844, alto=390)})
PARTES.update({'pal-missao': pal_missao, 'pal-missao-cheio': partial(pal_missao, cheio=True), 'pal-turnos': pal_turnos, 'pal-tatico': pal_tatico, 'pal-misturas': pal_misturas, 'pal-roupas': pal_roupas,
               'pal-844x390': pal_telas, 'pal-667x375': partial(pal_telas, larg=667, alto=375), 'pal-salvo': pal_salvo})




# ---- Infestação (prefixo infesta-) ----
NIVEL_13, NIVEL_14 = 8249, 8250
ABRIR_SOLTA = """async (n) => { const M = await import('/js/cenas/mapa.js'), s = cena('Mapa'), g = s.cache.json.get('mapa').slimes[n];
  const r = s.abertas.find((x) => x.terra.contains(...g.em)).id; s.sair('Turnos', M.lutaDoMapa(n, g.grupo, r)); }"""
LUTA_VISTA = """(() => { const s = cena('Turnos'); return { grupo: s.luta.inimigos, mais: s.luta.mais ?? 0, visita: s.luta.visita ?? null, xp: s.luta.xp,
  nv: s.inimigos.map((u) => u.nv?.text ?? ''), vida: s.inimigos.map((u) => u.max), atk: s.inimigos.map((u) => u.atk) }; })()"""


def salvo_infesta(etapa=19, xp=NIVEL_14, **k):
    return salvo_fases(etapa, **{'xp': todos(xp), **k})


def entrar_cidade(t, cidade):
    t.pg.evaluate("c => { jogo.scene.getScenes(true).forEach((s) => s.scene.stop()); setTimeout(() => jogo.scene.start('Cidade', { cidade: c }), 80); }", cidade)
    t.pg.wait_for_timeout(150)
    t.cena('Cidade')
    t.pg.wait_for_timeout(200)


def solta_na_tela(t, n):
    t.ir('Mapa')
    t.pg.evaluate("cena('Mapa').soltos = []")
    t.pg.evaluate(ABRIR_SOLTA, n)
    t.cena('Turnos')
    t.pg.wait_for_timeout(250)
    return t.pg.evaluate(LUTA_VISTA)


def infesta_comeco(p, pasta):
    """Começa ao entrar na cidade da Montanha com a média em 14, e não no mapa, em outra cidade, com 13 ou depois da etapa 24."""
    t = Tela(p, pasta, salvo_infesta())
    assert t.dados().get('infesta', '') == ''
    t.ir('Mapa')
    entrar_cidade(t, 'mina')
    assert prog(t, "return m.jogo.infesta;") == ''
    entrar_cidade(t, 'montanha')
    assert t.dados()['infesta'] == 'ligada'
    t.pg.reload()
    t.preparar()
    assert prog(t, "return m.jogo.infesta;") == 'ligada'  # fechar e abrir não perde
    prog(t, "m.comecarNovo(); return 0;")
    assert t.dados()['infesta'] == ''
    t.fechar()
    # 13 de média (um herói no 14 não basta); a etapa 24 sem a marca abre como passada
    for k, quer in ((dict(xp=NIVEL_13), ''), (dict(xp=NIVEL_14, etapa=24, brasas=3), 'acabada')):
        t = Tela(p, pasta, salvo_infesta(**k))
        if 'etapa' not in k:
            prog(t, "m.jogo.xp.warrior = 9950; return 0;")
        entrar_cidade(t, 'montanha')
        assert prog(t, "return m.jogo.infesta;") == quer, (k, t.dados()['infesta'])
        t.fechar()


def infesta_fim(p, pasta):
    """Cai o primeiro chefe e ela continua; cai o segundo (etapa 24) e acaba, a luta solta volta ao normal e ela não recomeça."""
    t = Tela(p, pasta, salvo_infesta(19, infesta='ligada'))
    vence = """(etapa) => import('/js/progresso.js').then(async (m) => { const { ETAPAS } = await import('/js/dados.js'); m.jogo.etapa = etapa; m.fotografarLuta(null);
      const mais = m.jogo.luta.mais ?? 0, g = m.vencer(ETAPAS[etapa].chefe, { herois: m.jogo.grupo.map((cls) => ({ cls, vivo: true, vida: 10, max: 60, mp: 5 })) });
      return [mais, g.xp, m.jogo.etapa, m.jogo.infesta]; })"""
    assert t.pg.evaluate(vence, 19) == [1, 740, 20, 'ligada']  # 700 de XP no Golem, um nível acima
    assert t.pg.evaluate(vence, 23) == [1, 949, 24, 'vencida']  # 900 no Xamã
    entrar_cidade(t, 'montanha')
    assert prog(t, "return [m.jogo.infesta, m.lutaDaqui(['stone-golem'], 'mina').mais ?? 0];") == ['vencida', 0]
    t.ir('Mapa')
    assert t.pg.evaluate("!cena('Mapa').neve")
    t.fechar()


def infesta_mistura(p, pasta):
    """Em cada grupo, um comum de outra região, no nível do lugar; +10, e +5 na Mina; o elite, o chefe e as lutas da história ficam como estão."""
    t = Tela(p, pasta, salvo_infesta(infesta='ligada'))
    r = t.pg.evaluate("""Promise.all([import('/js/progresso.js'), import('/js/dados.js'), import('/js/elites.js')]).then(([m, d, e]) => {
      const casos = [['vila', ['green-slime', 'blue-slime', 'green-slime']], ['floresta', ['goblin-scout', 'hopper-goblin']], ['ruinas', ['skeleton-warrior', 'temple-guard']],
        ['montanha', ['temple-guard', 'skeleton-warrior']], ['mina', ['stone-golem', 'moss-golem', 'stone-golem']], ['vila', ['green-slime']]];
      const erros = [], vistos = new Set();
      for (const [regiao, grupo] of casos) for (let k = 0; k < 40; k++) {
        const base = m.lutaDaqui(grupo, regiao), l = m.misturar(base), mais = regiao === 'mina' ? 5 : 10, { i, era } = l.visita, novo = l.inimigos[i];
        const lugar = Math.max(d.nivelDoLugar(regiao), regiao === 'mina' ? 14 : 0), casa = d.REGIOES.find((x) => x.monstros.includes(grupo[0])).monstros;
        const certo = l.mais === mais && era === grupo[i] && (grupo.length === 1 || i > 0) && !casa.includes(novo) && d.REGIOES.some((x) => x.monstros.includes(novo))
          && !d.INIMIGOS[novo].elite && !d.INIMIGOS[novo].chefe && l.inimigos.filter((x, n) => x !== grupo[n]).length === 1
          && l.inimigos.every((x, n) => d.nivelNaLuta(l, n) === Math.max(d.INIMIGOS[grupo[n]].nivel, lugar) + mais)
          && l.xp === l.inimigos.reduce((a, x, n) => a + Math.round(d.INIMIGOS[x].xp * d.fatorNaLuta(l, n)), 0) && m.misturar(l) === l;
        if (!certo) erros.push([regiao, grupo, l]);
        vistos.add(novo);
      }
      const comElite = e.lutaComElite(m.lutaDaqui(['skeleton-warrior', 'temple-guard'], 'ruinas'), () => 0.9), misto = m.misturar(comElite);
      return { erros: erros.slice(0, 2), vistos: vistos.size, elite: [comElite.inimigos[1], misto.inimigos[1], misto.visita.i], semEla: (m.jogo.infesta = '', m.misturar(m.lutaDaqui(['green-slime'], 'vila'))) };
    })""")
    assert not r['erros'] and r['vistos'] >= 8, (r['erros'], r['vistos'])
    assert r['elite'] == ['guarda-sangrento', 'guarda-sangrento', 0], r['elite']
    assert r['semEla'] == {'inimigos': ['green-slime'], 'solta': True, 'xp': 8}, r['semEla']
    t.fechar()


def infesta_luta(p, pasta):
    """A luta solta na tela mostra o Nv novo; guardada no meio, volta com o nível e o grupo com que começou, mesmo que a Infestação acabe."""
    t = Tela(p, pasta, salvo_infesta(infesta='ligada'), **ctx_mina('844'))
    a = solta_na_tela(t, 15)
    assert a['mais'] == 5 and a['visita']['i'] > 0 and a['visita']['era'] == 'moss-golem' and a['grupo'][a['visita']['i']] not in ('stone-golem', 'moss-golem'), a
    assert a['nv'] == ['Nv 19', 'Nv 19'], a  # média 14: os da Mina entram no 14, e a Infestação soma 5
    t.foto('infesta-luta-mina-844')
    prog(t, "m.jogo.infesta = ''; m.salvar(); return 0;")
    t.pg.reload()
    t.preparar()
    t.pg.evaluate("cena('Titulo').scene.stop(); 0")
    t.pg.evaluate("import('/js/progresso.js').then(async (m) => { const f = m.retomarLuta(), M = await import('/js/cenas/mapa.js'); jogo.scene.start('Turnos', M.lutaDoMapa(f.solta.n, f.solta.grupo, f.solta.regiao, f.solta)); })")
    t.cena('Turnos')
    t.pg.wait_for_timeout(250)
    assert t.pg.evaluate(LUTA_VISTA) == a
    t.fechar()


def infesta_continuar(p, pasta):
    """Ligar a Infestação não muda a luta que já estava em andamento: "Continuar" volta à mesma, sem o nível a mais; a seguinte já sobe."""
    t = Tela(p, pasta, salvo_infesta())
    a = solta_na_tela(t, 0)
    assert a['mais'] == 0 and a['nv'] == ['', ''][:len(a['nv'])], a
    prog(t, "m.jogo.infesta = 'ligada'; m.salvar(); return 0;")
    t.pg.reload()
    t.preparar()
    t.clicar(640, 440)  # Continuar
    t.cena('Turnos')
    t.pg.wait_for_timeout(250)
    assert t.pg.evaluate(LUTA_VISTA) == a
    prog(t, "m.apagarLuta(); return 0;")
    b = solta_na_tela(t, 0)
    assert b['mais'] == 10 and b['nv'] == ['Nv 11'] and b['vida'][0] > a['vida'][0], b
    t.fechar()


def infesta_chefe(p, pasta):
    """O Golem de Ferro e o Orc Xamã entram um nível acima, o clã chamado também; retomado, o chefe mantém o nível. No Difícil, nada a mais."""
    t = Tela(p, pasta, salvo_infesta(19))
    ver = """(() => { const s = cena('Tatico'); return [s.chefe.max, Math.round(s.chefe.atk * 100) / 100, s.nomeChefe.text]; })()"""
    def abre():
        t.ir('Tatico')
        t.pg.wait_for_timeout(200)
        return t.pg.evaluate(ver)
    sem = abre()
    prog(t, "m.apagarLuta(); m.jogo.infesta = 'ligada'; return 0;")
    com = abre()
    assert com[0] in (round(sem[0] * 3.34 / 3.16) + d for d in (-1, 0, 1)) and abs(com[1] / sem[1] - 3.34 / 3.16) < 0.01, (sem, com)
    assert sem[2] == 'Golem de Ferro' and com[2] == 'Golem de Ferro  Nv 14', (sem, com)
    t.foto('infesta-golem')
    prog(t, "m.jogo.infesta = ''; m.retomarLuta(); return 0;")
    assert abre() == com
    prog(t, "m.apagarLuta(); Object.assign(m.jogo, { infesta: 'ligada', etapa: 23 }); return 0;")
    abre()
    clan = t.pg.evaluate("(() => { const s = cena('Tatico'), u = s.inimigo('orc-warrior', 0, 0, 1, 3); return [u.max, s.chefe.alc]; })()")[0]
    assert clan == round(150 * (1 + 0.18 * 11) / (1 + 0.18 * 10)), clan
    # trocar a dificuldade no título com a luta guardada: ela recomeça com o nível da nova; os dois chefes, sem nada a mais no Difícil
    assert prog(t, "m.salvar(); m.mudarDificuldade('dificil'); const a = m.jogo.luta.mais ?? 0; m.mudarDificuldade('facil'); return [a, m.jogo.luta.mais];") == [0, 1]
    prog(t, "m.apagarLuta(); m.mudarDificuldade('dificil'); return 0;")
    for etapa, nome in ((19, 'Golem de Ferro'), (23, 'Orc Xamã')):
        prog(t, f"m.apagarLuta(); m.jogo.etapa = {etapa}; return 0;")
        assert abre()[2] == nome and prog(t, "return m.jogo.luta.mais ?? 0;") == 0, nome
    t.fechar()


def infesta_falas(p, pasta):
    """O Guarda: com ela ligada, só a fala dela; no fim, a do fim na frente da terceira; quem nunca a teve ouve a de sempre."""
    ligada = 'O vento da serra desceu. Bicho que eu nunca vi quer entrar pelo portão.'
    fim = 'O vento parou de descer. Os bichos voltaram a ter medo de mim. Alguns.'
    terceira = 'O povo da mina voltou para casa. Deixou uma panela e um primo.'
    t = Tela(p, pasta, salvo_infesta(infesta='ligada'))
    assert falar(t, 'vila', 'guarda') == [ligada]
    t.fechar()
    for marca, quer in (('vencida', [fim, terceira]), ('acabada', [terceira])):
        t = Tela(p, pasta, salvo_infesta(24, brasas=3, infesta=marca, fim5Contado=True, fim6Contado=True))
        frases = falar(t, 'vila', 'guarda')
        assert frases == quer, (marca, frases)
        t.fechar()


def infesta_neve(p, pasta, tam='844'):
    """Neve no mapa do celular enquanto dura, sem perder quadro; com "reduzir movimento" ou depois do fim, não neva."""
    t = Tela(p, pasta, salvo_infesta(), **ctx_mina(tam))
    quadros = "new Promise((ok) => { let n = 0; const t0 = performance.now(), f = () => { n++; performance.now() - t0 < 2000 ? requestAnimationFrame(f) : ok([n / 2, jogo.loop.actualFps]); }; requestAnimationFrame(f); })"
    t.ir('Mapa')
    t.pg.evaluate("cena('Mapa').soltos = []")
    t.pg.wait_for_timeout(1200)
    assert t.pg.evaluate("!cena('Mapa').neve")
    sem = t.pg.evaluate(quadros)
    prog(t, "m.jogo.infesta = 'ligada'; return 0;")
    t.ir('Mapa')
    t.pg.evaluate("cena('Mapa').soltos = []")
    t.pg.wait_for_timeout(1200)
    flocos = t.pg.evaluate("cena('Mapa').neve.getAliveParticleCount()")
    com = t.pg.evaluate(quadros)
    t.foto(f'infesta-neve-{tam}')
    assert 30 <= flocos <= 70, flocos
    assert com[0] >= sem[0] * 0.9, (sem, com)
    t.pg.emulate_media(reduced_motion='reduce')
    t.ir('Mapa')
    assert t.pg.evaluate("!cena('Mapa').neve")
    t.fechar()
    return f'{flocos} flocos, {sem[0]:.0f} quadros/s sem neve e {com[0]:.0f} com'


PARTES.update({'infesta-comeco': infesta_comeco, 'infesta-fim': infesta_fim, 'infesta-mistura': infesta_mistura, 'infesta-luta': infesta_luta,
               'infesta-continuar': infesta_continuar, 'infesta-chefe': infesta_chefe, 'infesta-falas': infesta_falas, 'infesta-neve': infesta_neve})


# ---- as magias dos livros nas lutas (prefixo livro-m-) ----
# O dano sai no meio do sorteio (só em `rolar`); `window.sorte` fixa o sorteio de errar (turnos: `executar`; tabuleiro: `erra`).
LIVRO_AJUDA = """async () => { const { jogo, rende } = await import('/js/progresso.js'), d = await import('/js/dados.js'), acaso = Math.random;
  window.sorte = null;
  Math.random = () => { const pilha = new Error().stack; if (/\\brolar\\b/.test(pilha)) return 0.5; if (sorte !== null && /\\b(executar|erra)\\b/.test(pilha)) return sorte; return acaso(); };
  window.jogo_ = jogo; window.D = d;
  window.esp = (atk, mult, e, tipo, parte = null, mais = 1) => Math.max(1, Math.round(Math.max(1, Math.round(atk * mult)) * mais * rende(e.tex, tipo, parte)));
  window.M = (cls, id) => h[cls].magias.find((x) => x.id === id);
}"""
PREPARAR = """(s) => { window.S = s; window.h = Object.fromEntries(s.todos.filter((u) => u.heroi).map((u) => [u.cls, u]));
  s.todos.forEach((u) => { u.vida = u.max = 9000; if (u.heroi) u.mp = u.mpMax = 200; }); }"""
# em turnos a vez não passa sozinha; `vez` dá as cargas ao herói
TURNOS_L = "(() => { const s = cena('Turnos'); (" + PREPARAR + """)(s); s.proximo = () => {};
  window.vez = (c) => { s.esconder(); s.ativo = h[c]; h[c].cargas = h[c].cargasMax; return h[c]; };
  window.bater = async (c, id, i = 0, parte = 'nucleo') => { const u = vez(c), m = M(c, id), v = s.inimigos.map((e) => e.vida), mp = u.mp, cargas = u.cargas;
    if (m.todos) { // pelo mesmo caminho do menu: quem escolhe os alvos é a cena
      const agir = s.agir; let feito; s.agir = (...a) => (feito = agir.apply(s, a)); s.mirar(m); s.agir = agir; await feito;
    } else await s.agir(u, [s.inimigos[i]], m, parte);
    return { dano: s.inimigos.map((e, k) => v[k] - e.vida), mp: mp - u.mp, acoes: cargas - u.cargas }; }; })()"""
# chefe em (5,2), ocupando até (6,3); `por` leva alguém a uma casa
TATICO_L = "(() => { const s = cena('Tatico'); (" + PREPARAR + """)(s);
  window.por = (u, c, r) => { u.c = c; u.r = r; const p = s.pe(u, c, r); u.spr.setPosition(p.x, p.y).setDepth(p.y); };
  por(s.chefe, 5, 2); por(h.warrior, 4, 3); por(h.dwarf, 5, 4); por(h.mage, 2, 2); por(h.rogue, 7, 4); s.chefe.cargas = s.chefe.cargasMax;
  window.vidas = () => [s.chefe.vida, h.warrior.vida, h.mage.vida, h.rogue.vida, h.dwarf.vida];
  window.usar = async (c, id, centro = null) => { const u = h[c], m = M(c, id); s.sel = u; u.agiu = false; u.cargas = u.cargasMax; const v = vidas(), mp = u.mp, cargas = u.cargas;
    s.mirarHab(m); if (!s.mira) return null; if (centro && s.mira.centros.length) s.mira.centro = centro;
    if (s.mira.area) { s.confirmar(); } else s.tocarMira(s.chefe.c, s.chefe.r, s.chefe);
    while (s.ocupado) await new Promise((ok) => setTimeout(ok, 30));
    return { dano: vidas().map((x, k) => v[k] - x), mp: mp - u.mp, acoes: cargas - u.cargas }; }; })()"""


def luta_livro(p, pasta, livros, monstros=('skeleton-warrior',) * 3, **k):
    """Abre o jogo com os livros comprados ({classe: {magia: degrau}}) e os heróis no nível 14, com cinco espaços, e começa a luta em turnos."""
    t = Tela(p, pasta, salvo(versao=5, etapa=3, xp={**todos(NIVEL_14), 'priestess': NIVEL_14}, **k))
    t.pg.evaluate(LIVRO_AJUDA)
    t.pg.evaluate("(l) => { jogo_.magias = Object.fromEntries(Object.entries(l).map(([c, v]) => [c, { livros: v, uso: Object.keys(v), minimo: 5 }])); }", livros)
    if monstros:
        t.pg.evaluate("async (g) => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); await new Promise((ok) => setTimeout(ok, 80)); jogo.scene.start('Turnos', { solta: D.lutaSolta(g) }); }", list(monstros))
        t.cena('Turnos')
        t.pg.wait_for_timeout(150)
        t.pg.evaluate(TURNOS_L)
        t.pg.evaluate('acelerar(6)')
    return t


def tabuleiro(t):
    t.pg.evaluate('acelerar(1)')
    t.ir('Tatico')
    t.pg.wait_for_timeout(300)
    t.pg.evaluate(TATICO_L)
    t.pg.evaluate('acelerar(6)')


def livro_m_menu(p, pasta):
    """A lista sai de magiasEmUso, até cinco, na ordem e com a força do livro, nas duas lutas; u.apoios sai dela; o Auto fica na do nível."""
    t = luta_livro(p, pasta, {'warrior': {'quebra-guarda': 0, 'redemoinho': 2}, 'priestess': {'luz': 0}})
    nomes = "h.warrior.magias.map((m) => m.id)"
    assert t.pg.evaluate(nomes) == ['golpe-forte', 'muralha', 'provocar', 'quebra-guarda', 'redemoinho']
    assert t.pg.evaluate("[h.warrior.apoios.map((a) => a.id), M('warrior', 'redemoinho').mult, M('warrior', 'redemoinho').tatico.mult]") == [['muralha', 'provocar'], 2.1, 2.1]
    t.pg.evaluate("h.warrior.mp = 9; vez('warrior'); S.menu()")
    t.comando('bs[3]', 700)
    assert t.pg.evaluate("S.bMagias.filter((b) => b.visible).map((b) => [b.list[2].text, b.ligado])") == [
        ['Golpe forte 6 MP', True], ['Muralha 8 MP', True], ['Provocar 4 MP', True], ['Quebra-guarda 8 MP', True], ['Redemoinho 10 MP', False]]
    t.foto('livro-m-menu-turnos')
    tabuleiro(t)
    t.pg.evaluate("S.sel = h.warrior; S.listarMagias()")
    t.pg.wait_for_timeout(200)
    assert t.pg.evaluate("S.bLista.filter((b) => b.visible).map((b) => b.list[1].text)") == ['Golpe forte 6 MP', 'Muralha 8 MP', 'Provocar 4 MP', 'Quebra-guarda 8 MP', 'Redemoinho 10 MP']
    t.foto('livro-m-menu-tatico')
    t.fechar()


def livro_m_quebra(p, pasta):
    """Quebra-guarda: derruba o escudo erguido antes do dano, que entra inteiro; no tabuleiro é só o dano. Não carrega o golpe rúnico."""
    t = luta_livro(p, pasta, {'warrior': {'quebra-guarda': 0}})
    r = t.pg.evaluate("""(async () => { const e = S.inimigos[0]; e.escudo = true; h.warrior.runico = { id: 'fogo', nome: 'Explosão', runas: ['fogo', 'fogo', 'fogo'] }; const r = await bater('warrior', 'quebra-guarda');
      return [r, esp(h.warrior.atk, 2.4, e, 'corte', 'nucleo'), e.escudo, h.warrior.carga]; })()""")
    assert r[0] == {'dano': [r[1], 0, 0], 'mp': 8, 'acoes': 2} and r[2:] == [False, 0], r
    tabuleiro(t)
    r = t.pg.evaluate("(async () => [await usar('warrior', 'quebra-guarda'), esp(h.warrior.atk, 2.4, S.chefe, 'corte')])()")
    assert r[0] == {'dano': [r[1], 0, 0, 0, 0], 'mp': 8, 'acoes': 2}, r
    t.fechar()


def livro_m_redemoinho(p, pasta):
    """Redemoinho: todos os monstros em fila; no tabuleiro, as oito casas em volta, com confirmação, ferindo o amigo e não quem lança."""
    t = luta_livro(p, pasta, {'warrior': {'redemoinho': 0}})
    r = t.pg.evaluate("(async () => [await bater('warrior', 'redemoinho'), esp(h.warrior.atk, 1.5, S.inimigos[0], 'corte')])()")
    assert r[0] == {'dano': [r[1]] * 3, 'mp': 10, 'acoes': 2}, r
    tabuleiro(t)
    t.pg.evaluate('acelerar(1)')
    t.clicar(*CASA(4, 3), 150)
    t.clicar(640, 680, 150)  # Magias
    t.clicar(120, 596, 200)  # Redemoinho, a última das quatro
    assert t.pg.evaluate("[S.mira.centro, S.mira.centros.length, S.bOk.visible, S.bOk.ligado]") == [[4, 3], 0, True, True]
    r = t.pg.evaluate("[S.naArea(S.sel, S.mira.centro).map((o) => o.cls ?? o.tex).sort(), S.alvos.length, [...S.alcance.keys()], S.ameaca?.casas ?? null, S.marca?.area ? [...S.marca.area] : null, S.sel.cls]")
    assert r == [['dwarf', 'red-slime'], 0, [], None, None, 'warrior'], r  # quem lança fica fora da área
    t.foto('livro-m-redemoinho-tabuleiro')
    t.clicar(*CASA(2, 2), 100)  # outra casa não muda o centro
    assert t.pg.evaluate("S.mira.centro") == [4, 3]
    antes = t.pg.evaluate('vidas()')
    esperado = t.pg.evaluate("[esp(h.warrior.atk, 1.5, S.chefe, 'corte'), Math.round(h.warrior.atk * 1.5)]")
    t.clicar(510, 680, 100)  # Confirmar
    t.pg.wait_for_function('() => !S.ocupado', timeout=6000)
    d = [a - b for a, b in zip(antes, t.pg.evaluate('vidas()'))]
    assert d[0] == esperado[0] and d[1:4] == [0, 0, 0] and d[4] > 0, (d, esperado)  # chefe e Anão; o Guerreiro não
    assert t.pg.evaluate('[200 - h.warrior.mp, h.warrior.cargas]') == [10, 1]
    t.fechar()


def livro_m_terremoto(p, pasta):
    """Terremoto: todos em fila; no tabuleiro, raio 2 em volta."""
    t = luta_livro(p, pasta, {'dwarf': {'terremoto': 0}})
    r = t.pg.evaluate("(async () => [await bater('dwarf', 'terremoto'), esp(h.dwarf.atk, 1.6, S.inimigos[0], 'impacto')])()")
    assert r[0] == {'dano': [r[1]] * 3, 'mp': 12, 'acoes': 2}, r
    tabuleiro(t)
    r = t.pg.evaluate("(async () => [await usar('dwarf', 'terremoto'), esp(h.dwarf.atk, 1.6, S.chefe, 'impacto')])()")
    d = r[0]['dano']
    assert d[0] == r[1] and d[1] > 0 and d[2] == 0 and d[3] > 0 and d[4] == 0, r  # Mago longe; o Anão lança
    t.fechar()


def livro_m_fogo(p, pasta):
    """Lança de fogo (um só, com o degrau do livro) e Meteoro (três ações, área na casa escolhida, fere o amigo)."""
    t = luta_livro(p, pasta, {'mage': {'lanca': 2, 'meteoro': 0}})
    r = t.pg.evaluate("(async () => [await bater('mage', 'lanca'), esp(h.mage.atk, 3.6 * 1.4, S.inimigos[0], 'fogo', 'nucleo')])()")
    assert r[0] == {'dano': [r[1], 0, 0], 'mp': 9, 'acoes': 2}, r
    r = t.pg.evaluate("(async () => [await bater('mage', 'meteoro'), esp(h.mage.atk, 2.7, S.inimigos[0], 'fogo')])()")
    assert r[0] == {'dano': [r[1]] * 3, 'mp': 16, 'acoes': 3}, r
    tabuleiro(t)
    r = t.pg.evaluate("(async () => [await usar('mage', 'meteoro', [4, 2]), esp(h.mage.atk, 4.4, S.chefe, 'fogo')])()")
    d = r[0]['dano']
    assert d[0] == r[1] and d[1] > 0 and d[2:] == [0, 0, 0] and r[0]['mp'] == 16 and r[0]['acoes'] == 3, r
    t.fechar()


def livro_m_chuva(p, pasta):
    """Chuva de flechas: todos em fila; no tabuleiro, área na casa escolhida."""
    t = luta_livro(p, pasta, {'rogue': {'chuva': 0}}, monstros=('goblin-scout',) * 3)
    r = t.pg.evaluate("(async () => [await bater('rogue', 'chuva'), esp(h.rogue.atk, 1.5, S.inimigos[0], 'perfuracao')])()")
    assert r[0] == {'dano': [r[1]] * 3, 'mp': 12, 'acoes': 2}, r
    tabuleiro(t)
    r = t.pg.evaluate("(async () => [await usar('rogue', 'chuva', [5, 3]), esp(h.rogue.atk, 1.5, S.chefe, 'perfuracao')])()")
    d = r[0]['dano']
    assert d[0] == r[1] and d[1] > 0 and d[4] > 0 and d[2] == 0 and d[3] == 0, r
    t.fechar()


def livro_m_veneno(p, pasta):
    """Flecha envenenada: 0,6x do ataque nas três vezes seguintes, sem somar ao renovar; pode matar, e o esqueleto ainda se levanta."""
    t = luta_livro(p, pasta, {'rogue': {'veneno': 0}})
    r = t.pg.evaluate("""(async () => { const e = S.inimigos[0]; e.golpe = null; S.anunciar = () => {};
      const a = await bater('rogue', 'veneno'), flecha = esp(h.rogue.atk, 1.5, e, 'perfuracao', 'nucleo'), dano = Math.round(h.rogue.atk * 0.6);
      await bater('rogue', 'veneno'); const renovado = { ...e.veneno }, icone = () => (S.update(S.time.now), !!e.icones.get('veneno'));
      const tinha = icone(), ticks = [];
      for (let i = 0; i < 4; i++) { const v = e.vida; e.golpe = null; S.ativo = e; await S.vezDoInimigo(e); ticks.push(v - e.vida); }
      return { a, flecha, dano, renovado, tinha, ticks, depois: icone() }; })()""")
    assert r['a'] == {'dano': [r['flecha'], 0, 0], 'mp': 7, 'acoes': 2} and r['renovado'] == {'dano': r['dano'], 'vezes': 3}, r
    assert r['ticks'] == [r['dano']] * 3 + [0] and r['tinha'] and not r['depois'], r
    # o veneno mata: cai, e na vez seguinte se levanta, já sem veneno
    r = t.pg.evaluate("""(async () => { const e = S.inimigos[1]; e.veneno = { dano: 50, vezes: 3 }; e.vida = 10; e.golpe = null; S.ativo = e; await S.vezDoInimigo(e);
      const caiu = [e.vivo, e.caido, e.veneno]; S.ativo = e; await S.vezDoInimigo(e); return [caiu, e.vivo, e.vida > 10]; })()""")
    assert r == [[False, True, None], True, True], r
    tabuleiro(t)
    r = t.pg.evaluate("""(async () => { const a = await usar('rogue', 'veneno'), dano = Math.round(h.rogue.atk * 0.6), ticks = [];
      h.warrior.vida = h.mage.vida = h.rogue.vida = h.dwarf.vida = 9000;
      for (let i = 0; i < 4; i++) { const v = S.chefe.vida; S.marca = S.fogo = null; await S.vezDosInimigos(); ticks.push(v - S.chefe.vida); }
      return { a, dano, ticks, flecha: esp(h.rogue.atk, 1.5, S.chefe, 'perfuracao') }; })()""")
    assert r['a']['dano'][0] == r['flecha'] and r['ticks'] == [r['dano']] * 3 + [0], r
    # no chefe, o veneno que mata encerra a luta antes de qualquer golpe
    r = t.pg.evaluate("(async () => { S.chefe.veneno = { dano: 50, vezes: 3 }; S.chefe.vida = 10; const v = vidas().slice(1); await S.vezDosInimigos(); return [S.fim, S.chefe.vivo, String(v) === String(vidas().slice(1))]; })()")
    assert r == [True, False, True], r
    t.cena('Resultado')
    t.fechar()


def livro_m_veneno_fim(p, pasta):
    """Em turnos, o veneno derruba o último monstro e a luta acaba; do herói só saem os efeitos de DURAM."""
    t = luta_livro(p, pasta, {'dwarf': {'casca': 0}}, monstros=('green-slime',))
    t.pg.evaluate("h.dwarf.efeitos = { casca: 2, furia: 2 }; const e = S.inimigos[0]; e.veneno = { dano: 50, vezes: 3 }; e.vida = 10; e.golpe = null; S.ativo = e; S.vezDoInimigo(e); 0")
    t.cena('Resultado')
    assert t.pg.evaluate("jogo_.efeitos.dwarf") == {'furia': 2}
    t.fechar()


def livro_m_sombras(p, pasta):
    """Golpe das sombras: a adaga a 3,2x, número de crítico; no tabuleiro, só em alvo encostado."""
    t = luta_livro(p, pasta, {'rogue': {'sombras': 0}}, monstros=('goblin-scout',) * 3)
    r = t.pg.evaluate("""(async () => { const e = S.inimigos[0]; h.rogue.atkPerto = h.rogue.atk + 7; const grandes = [], antes = S.add.text.bind(S.add);
      S.add.text = (...a) => { const o = antes(...a); if (parseInt(o.style.fontSize, 10) === 64) grandes.push(o.text); return o; };
      const a = await bater('rogue', 'sombras'); return [a, esp(h.rogue.atk + 7, 3.2, e, 'perfuracao', 'nucleo'), grandes]; })()""")
    assert r[0] == {'dano': [r[1], 0, 0], 'mp': 7, 'acoes': 2} and r[2] == [str(r[1])], r
    tabuleiro(t)
    r = t.pg.evaluate("""(async () => { h.rogue.atkPerto = h.rogue.atk + 7; S.sel = h.rogue; const longe = [S.podeHab(h.rogue, M('rogue', 'sombras')), await usar('rogue', 'sombras')];
      por(h.rogue, 7, 3); const a = await usar('rogue', 'sombras'); return [longe, a, esp(h.rogue.atk + 7, 3.2, S.chefe, 'perfuracao')]; })()""")
    assert r[0] == [False, None] and r[1] == {'dano': [r[2], 0, 0, 0, 0], 'mp': 7, 'acoes': 2}, r
    t.fechar()


def livro_m_marcar(p, pasta):
    """Marcar alvo: toca no monstro; ele sofre 15% a mais de qualquer herói por duas vezes dele."""
    t = luta_livro(p, pasta, {'rogue': {'marcar': 0}})
    t.pg.evaluate("vez('rogue'); S.anunciar = () => {}; S.menu()")
    t.pg.evaluate('acelerar(1)')
    t.comando('bs[3]', 700)
    t.comando('bMagias[1]', 500)
    assert t.pg.evaluate("[!!S.aoEscolher, S.bVoltar.visible]") == [True, True]
    t.comando('bVoltar', 700)  # volta para a lista
    assert t.pg.evaluate("[S.bMagias[1].visible, h.rogue.mp]") == [True, 200]
    t.comando('bMagias[1]', 500)
    t.monstro(1, 1200)
    assert t.pg.evaluate("[S.inimigos.map((e) => e.sofre?.turnos ?? 0), 200 - h.rogue.mp, h.rogue.cargasMax - h.rogue.cargas]") == [[0, 2, 0], 6, 1]
    t.pg.evaluate('acelerar(6)')
    r = t.pg.evaluate("""(async () => { const e = S.inimigos[1], dano = [], icone = []; S.update(S.time.now); icone.push(!!e.icones.get('marcar'));
      for (let i = 0; i < 3; i++) { const u = vez('warrior'), v = e.vida; await S.agir(u, [e], D.ataquesDe('warrior')[0], 'nucleo'); dano.push(v - e.vida); e.golpe = null; S.ativo = e; await S.vezDoInimigo(e); }
      S.update(S.time.now); icone.push(!!e.icones.get('marcar'));
      return [dano, esp(h.warrior.atk, 1, e, 'corte', 'nucleo'), esp(h.warrior.atk, 1, e, 'corte', 'nucleo', 1.15), icone]; })()""")
    dano, normal, marcado, icone = r
    assert dano == [marcado, marcado, normal] and marcado > normal and icone == [True, False], r
    tabuleiro(t)
    r = t.pg.evaluate("""(async () => { const e = S.inimigo('green-slime', 8, 0, 1, 3); e.vida = e.max = 9000; S.sel = h.rogue; h.rogue.cargas = 3; S.mirarApoio(M('rogue', 'marcar'));
      const pede = S.mira.um; S.tocarMira(6, 3, S.chefe); while (S.ocupado) await new Promise((ok) => setTimeout(ok, 30));
      const marcado = [S.chefe.sofre?.turnos, e.sofre ?? null, h.rogue.cargas]; const a = await usar('warrior', 'golpe-forte');
      S.passarEfeitos(); const um = S.chefe.sofre?.turnos; S.passarEfeitos();
      return [pede, marcado, a.dano[0], Math.round(esp(h.warrior.atk, 3, S.chefe, 'corte') * 1.15), um, S.chefe.sofre]; })()""")
    assert r[0] is True and r[1] == [2, None, 2] and abs(r[2] - r[3]) <= 1 and r[4:] == [1, None], r
    t.fechar()


def livro_m_fumaca(p, pasta):
    """Fumaça em turnos: cada monstro erra com 30% na próxima vez dele; com o golpe na cabeça, vale a maior chance, sem somar."""
    t = luta_livro(p, pasta, {'mage': {'fumaca': 0}}, monstros=('green-slime',) * 3)
    r = t.pg.evaluate("""(async () => { S.anunciar = () => {}; const u = vez('mage'), mp = u.mp; await S.apoiar(M('mage', 'fumaca'));
      return [S.inimigos.map((e) => e.fumaca), mp - u.mp, u.cargasMax - u.cargas, h.mage.efeitos]; })()""")
    assert r == [[{'chance': 0.3, 'turnos': 1}] * 3, 10, 1, {}], r
    t.pg.evaluate("S.update(S.time.now)")
    t.foto('livro-m-fumaca-turnos')
    assert t.pg.evaluate("S.inimigos.every((e) => !!e.icones.get('fumaca'))")
    golpe = """async ([i, sorte_, tonto]) => { const e = S.inimigos[i]; window.sorte = sorte_; e.tonto = tonto; h.warrior.vida = 9000; e.golpe = { id: 'chicote', alvo: h.warrior }; e.depois = []; e.cargas = 1;
      S.ativo = e; await S.vezDoInimigo(e); window.sorte = null; return [h.warrior.vida < 9000, e.fumaca]; }"""
    assert t.pg.evaluate(golpe, [0, 0.29, False]) == [False, None]  # errou, e a fumaça acabou
    assert t.pg.evaluate(golpe, [0, 0.29, False]) == [True, None]  # a vez seguinte acerta
    assert t.pg.evaluate(golpe, [1, 0.31, False]) == [True, None]  # fora dos 30%
    t.pg.evaluate("S.inimigos[2].fumaca = { chance: 0.3, turnos: 1 }")
    assert t.pg.evaluate(golpe, [2, 0.6, True]) == [True, None]  # somadas dariam 75%
    t.pg.evaluate("S.inimigos[2].fumaca = { chance: 0.3, turnos: 1 }")
    assert t.pg.evaluate(golpe, [2, 0.43, True]) == [False, None]  # vale a da cabeça, 45%
    t.fechar()


def livro_m_fumaca_tatico(p, pasta):
    """Fumaça no tabuleiro: o golpe comum e o anunciado do chefe erram; na vez seguinte, sem ela, acertam."""
    t = luta_livro(p, pasta, {'mage': {'fumaca': 0}}, monstros=None)
    tabuleiro(t)
    r = t.pg.evaluate("""(async () => { S.sel = h.mage; h.mage.cargas = 3; S.mirarApoio(M('mage', 'fumaca')); S.confirmar(); while (S.ocupado) await new Promise((ok) => setTimeout(ok, 30));
      const posta = { ...S.chefe.fumaca }, marca = () => { S.fogo = null; S.marca = { tipo: 'fogo', area: new Set(['4,3', '5,4']), passo: null, c: 4, r: 3 }; };
      window.sorte = 0.1; marca(); let golpes = 0; const bater = S.bater.bind(S); S.bater = (...a) => { golpes++; return bater(...a); };
      const v = String(vidas()); await S.vezDosInimigos(); const errou = String(vidas()) === v, n = golpes, sumiu = S.chefe.fumaca;
      marca(); const w = h.warrior.vida; await S.vezDosInimigos(); return [posta, errou, n > 0, sumiu, h.warrior.vida < w, S.esquiva]; })()""")
    assert r == [{'chance': 0.3, 'turnos': 1}, True, True, None, True, False], r
    t.fechar()


def livro_m_fumaca_torre(p, pasta):
    """Fumaça na ponte: pega na torre e não nas barricadas; a rajada que erra não gasta barricada, e o tiro que erra não mostra o anel de aparar."""
    t = na_torre(p, pasta)
    r = t.pg.evaluate("""(async () => { const { MAGIAS } = await import('/js/magias.js'), { lancar } = await import('/js/habilidades.js');
      await lancar(S, h.mage, MAGIAS.fumaca, S.vivos(false)); return [!!T.fumaca, S.pecas.filter((u) => u.fumaca).length]; })()""")
    assert r == [True, 0], r
    t.pg.evaluate("por(h.rogue, 2, 1); por(h.mage, 5, 3); por(h.warrior, 6, 3); por(h.dwarf, 8, 3); S.marca = { tipo: 'rajada', linhas: [1, 3], area: new Set() }; S.esquiva = true; window.vidas = () => String([...S.vivos(true), ...S.pecas].map((u) => u.vida)); window.antes = vidas(); 0")
    esperar(t, 'S.cuspir()')
    assert t.pg.evaluate('vidas() === antes')
    aneis = "(async () => { const arco = S.add.graphics; let n = 0; S.add.graphics = function (...a) { n++; return arco.apply(this, a); }; await S.tiroDaTorre(); S.add.graphics = arco; return n; })()"
    assert t.pg.evaluate(aneis) == 0 and t.pg.evaluate('vidas() === antes')
    t.pg.evaluate('S.esquiva = false')
    assert t.pg.evaluate(aneis) > 0 and t.pg.evaluate('vidas() !== antes')
    t.fechar()


def livro_m_abalo(p, pasta):
    """Abalo: fere e joga a vez do monstro para o fim, nas duas lutas."""
    t = luta_livro(p, pasta, {'dwarf': {'abalo': 0}}, monstros=('green-slime',) * 3)
    r = t.pg.evaluate("""(async () => { const [a, b, c] = S.inimigos; S.fila = [a, b, c]; const g = await bater('dwarf', 'abalo', 0, 'cabeca'); return [g, esp(h.dwarf.atk, 1.5, a, 'impacto', 'cabeca', 0.9), S.fila.map((e) => S.inimigos.indexOf(e))]; })()""")
    assert r[0] == {'dano': [r[1], 0, 0], 'mp': 8, 'acoes': 2} and r[2] == [1, 2, 0], r
    tabuleiro(t)
    r = t.pg.evaluate("""(async () => { por(h.dwarf, 4, 2); const a = await usar('dwarf', 'abalo'); return [a, esp(h.dwarf.atk, 1.5, S.chefe, 'impacto'), S.chefe.atrasado]; })()""")
    assert r[0]['dano'][0] == r[1] and r[0]['mp'] == 8 and r[2] is True, r
    t.fechar()


def livro_m_luz(p, pasta):
    """Luz: 3x, e 1,3x a mais em monstro de osso."""
    t = luta_livro(p, pasta, {'priestess': {'luz': 0}}, monstros=('skeleton-warrior', 'green-slime'), grupo=['warrior', 'mage', 'priestess', 'dwarf'])
    r = t.pg.evaluate("""(async () => { const [o, s] = S.inimigos; return [await bater('priestess', 'luz', 0), esp(h.priestess.atk, 3, o, 'impacto', 'nucleo', 1.3),
      await bater('priestess', 'luz', 1), esp(h.priestess.atk, 3, s, 'impacto', 'nucleo')]; })()""")
    assert r[0] == {'dano': [r[1], 0], 'mp': 12, 'acoes': 2} and r[2]['dano'] == [0, r[3]], r
    t.pg.evaluate('acelerar(1)')
    t.ir('Tatico')
    t.pg.wait_for_timeout(300)
    r = t.pg.evaluate("""(async () => { const s = cena('Tatico'), u = s.vivos(true).find((x) => x.cls === 'priestess'), e = s.inimigo('skeleton-warrior', u.c + 1, u.r, 1, 3);
      e.vida = e.max = 9000; u.mp = 100; s.sel = u; u.cargas = 3; await s.usarHab([e], null, u.magias.find((m) => m.id === 'luz')); return [9000 - e.vida, esp(u.atk, 3, e, 'impacto', null, 1.3), 100 - u.mp]; })()""")
    assert r[0] == r[1] and r[2] == 12, r
    t.fechar()


def livro_m_casca(p, pasta):
    """Casca de pedra: metade do dano por duas vezes dele, com a força do livro e o teto de 60%; aura da muralha, que some no fim."""
    t = luta_livro(p, pasta, {'dwarf': {'casca': 3}})
    r = t.pg.evaluate("""(async () => { const u = vez('dwarf'); u.protecao = 0; const mp = u.mp; await S.apoiar(M('dwarf', 'casca')); S.update(S.time.now);
      const dano = [D.danoEm(u, 100)], aura = [u.aura?.id, u.aura?.im.texture.key.replace('-quadros', '')], turnos = [u.efeitos.casca], gasto = [mp - u.mp, u.cargasMax - u.cargas];
      const P = await import('/js/habilidades.js'); for (let i = 0; i < 3; i++) { P.passarPocoes(u); turnos.push(u.efeitos.casca ?? 0); } dano.push(D.danoEm(u, 100)); S.update(S.time.now);
      return { dano, aura, turnos, gasto, depois: u.aura }; })()""")
    assert r == {'dano': [40, 100], 'aura': ['casca', 'aura-muralha'], 'turnos': [2, 2, 1, 0], 'gasto': [5, 1], 'depois': None}, r
    tabuleiro(t)
    r = t.pg.evaluate("""(async () => { jogo_.magias.dwarf.livros.casca = 0; const u = h.dwarf; u.protecao = 0; S.sel = u; u.cargas = 3; S.mirarApoio(M('dwarf', 'casca')); const confirma = S.mira.area; S.confirmar();
      while (S.ocupado) await new Promise((ok) => setTimeout(ok, 30)); return [confirma, D.danoEm(u, 100), u.efeitos.casca, u.cargas]; })()""")
    assert r == [True, 40, 2, 2], r
    t.fechar()


def livro_m_reforjar(p, pasta):
    """Reforjar: outro herói ataca com 1,3x por duas vezes dele; com a Fúria, vale a maior, sem somar."""
    t = luta_livro(p, pasta, {'dwarf': {'reforjar': 0}})
    r = t.pg.evaluate("""(async () => { const H = await import('/js/habilidades.js'), w = h.warrior, atk = () => H.atkDe(w) / w.atk, fora = S.alvosApoio === null;
      vez('dwarf'); const quem = S.alvosApoio(M('dwarf', 'reforjar')).map((x) => x.cls), mp = h.dwarf.mp; await S.apoiar(M('dwarf', 'reforjar'), w);
      const fatores = [atk()]; w.efeitos.furia = 3; fatores.push(atk()); delete w.efeitos.furia; const turnos = [w.efeitos.reforjar];
      const g = await bater('warrior', 'golpe-forte'), esperado = esp(w.atk * 1.3, 3, S.inimigos[0], 'corte', 'nucleo');
      for (let i = 0; i < 2; i++) { H.passarPocoes(w); turnos.push(w.efeitos.reforjar ?? 0); } fatores.push(atk()); w.efeitos.furia = 3; fatores.push(atk());
      return { quem, gasto: mp - h.dwarf.mp, fatores, turnos, dano: g.dano[0], esperado }; })()""")
    assert 'dwarf' not in r['quem'] and 'warrior' in r['quem'] and r['gasto'] == 8 and r['turnos'] == [2, 1, 0], r
    assert [round(x, 3) for x in r['fatores']] == [1.3, 1.3, 1, 1.25] and r['dano'] == r['esperado'], r
    tabuleiro(t)
    r = t.pg.evaluate("""(async () => { const u = h.dwarf; S.sel = u; u.cargas = 3; S.mirarApoio(M('dwarf', 'reforjar')); const pede = S.mira.um; S.tocarMira(4, 3, h.warrior);
      while (S.ocupado) await new Promise((ok) => setTimeout(ok, 30)); const a = await usar('warrior', 'golpe-forte');
      return [pede, h.warrior.efeitos.reforjar, a.dano[0], esp(h.warrior.atk * 1.3, 3, S.chefe, 'corte')]; })()""")
    assert r[0] is True and r[2] == r[3], r
    t.fechar()


def livro_m_forca(p, pasta):
    """Os apoios que já existiam valem com a força do livro, também os que vieram da luta anterior."""
    t = luta_livro(p, pasta, {'mage': {'furia': 2, 'manto': 5}, 'priestess': {'cura': 1}}, grupo=['warrior', 'mage', 'priestess', 'dwarf'], efeitos={'warrior': {'furia': 2}})
    r = t.pg.evaluate("""(async () => { const H = await import('/js/habilidades.js'), w = h.warrior; const herdada = H.atkDe(w) / w.atk;
      vez('mage'); await S.apoiar(M('mage', 'manto')); w.protecao = 0; const manto = D.danoEm(w, 100); delete w.efeitos.furia; vez('mage'); await S.apoiar(M('mage', 'furia'));
      vez('priestess'); w.vida = 100; await S.apoiar(M('priestess', 'cura'), w); const primeiro = w.vida - 100; H.pulsar(S, w);
      return [herdada, manto, H.atkDe(w) / w.atk, primeiro, w.vida - 100 - primeiro, Math.round(w.max * 0.3)]; })()""")
    assert [round(r[0], 3), r[1], round(r[2], 3)] == [1.35, 50, 1.35] and r[3] == r[4] == r[5], r
    t.fechar()


def livro_m_aura(p, pasta):
    """Uma aura por herói, a da última magia que ainda vale: estouro, ciclo, e some no fim. Não fica sobre o herói nem sobre o anel.
    A luta carrega só as folhas das magias que o grupo leva ou tem valendo, e as solta no fim."""
    t = luta_livro(p, pasta, {}, efeitos={'warrior': {'manto': 2}})
    folhas = "jogo.textures.getTextureKeys().filter((k) => /^aura-.*-quadros$/.test(k)).sort().join()"
    chegar = lambda: t.pg.wait_for_function(f"() => {folhas} === 'aura-furia-quadros,aura-manto-quadros,aura-muralha-quadros,aura-provocar-quadros'", timeout=9000)
    chegar()
    t.pg.evaluate("acelerar(1); S.update(S.time.now)")
    aura = "[h.warrior.aura?.id ?? null, h.warrior.aura?.im.texture.key ?? null]"
    assert t.pg.evaluate(aura) == ['manto', 'aura-manto-quadros']  # veio da luta anterior
    t.pg.evaluate("vez('warrior'); S.apoiar(M('warrior', 'muralha')); 0")
    t.pg.wait_for_timeout(1100)
    assert t.pg.evaluate(aura) == ['muralha', 'aura-muralha-quadros']
    r = t.pg.evaluate("(() => { const u = h.warrior, im = u.aura.im; return [im.depth < 1 && im.depth < u.spr.depth, im.alpha === 1 && im.anims.currentAnim.key === 'aura-muralha-fica', S.herois.filter((x) => x.aura).length]; })()")
    assert r == [True, True, 4], r
    t.pg.evaluate("S.menu()")
    t.pg.wait_for_timeout(500)
    t.foto('livro-m-aura-turnos')
    t.pg.evaluate("h.warrior.armadura = null; S.update(S.time.now)")
    assert t.pg.evaluate(aura) == ['manto', 'aura-manto-quadros']  # a anterior ainda vale
    t.pg.evaluate("h.warrior.preso = S.inimigos[0]; S.update(S.time.now)")
    assert t.pg.evaluate(aura) == [None, None]  # engolido: some, e volta quando ele sai
    t.pg.evaluate("h.warrior.preso = null; S.update(S.time.now)")
    assert t.pg.evaluate(aura) == ['manto', 'aura-manto-quadros']
    t.pg.evaluate("delete h.warrior.efeitos.manto; S.update(S.time.now)")
    assert t.pg.evaluate(aura) == [None, None]
    t.pg.evaluate("vez('warrior'); S.apoiar(M('warrior', 'provocar')); 0")
    t.pg.wait_for_timeout(900)
    assert t.pg.evaluate(aura) == ['provocar', 'aura-provocar-quadros']
    tabuleiro(t)
    chegar()
    t.pg.evaluate("acelerar(1); S.sel = h.warrior; h.warrior.cargas = 3; S.mirarApoio(M('warrior', 'muralha')); S.confirmar(); 0")
    t.pg.wait_for_timeout(1100)
    assert t.pg.evaluate(aura) == ['muralha', 'aura-muralha-quadros']
    t.foto('livro-m-aura-tabuleiro')
    t.ir('Mapa')
    assert t.pg.evaluate(folhas) == ''
    t.fechar()


def livro_m_aura_sem_rede(p, pasta):
    """Sem as folhas, a aura é a imagem parada e a luta segue; a folha que chega depois entra no lugar dela."""
    t = Tela(p, pasta, salvo(versao=5, etapa=3, xp={**todos(NIVEL_14), 'priestess': NIVEL_14}), **SEM_SW)
    t.pg.evaluate(LIVRO_AJUDA)
    t.pg.route('**/aura-*-quadros.webp*', lambda r: r.abort())
    t.pg.evaluate("async () => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); await new Promise((ok) => setTimeout(ok, 80)); jogo.scene.start('Turnos', { solta: D.lutaSolta(['green-slime', 'green-slime']) }); }")
    t.cena('Turnos')
    t.pg.wait_for_timeout(150)
    t.pg.evaluate(TURNOS_L)
    t.pg.evaluate("vez('warrior'); S.apoiar(M('warrior', 'muralha')); 0")
    t.pg.wait_for_function("() => h.warrior.aura && Math.abs(h.warrior.aura.im.alpha - 0.55) < 0.01", timeout=9000)
    assert t.pg.evaluate("h.warrior.aura.im.texture.key") == 'aura-muralha'
    t.pg.unroute('**/aura-*-quadros.webp*')
    t.pg.evaluate("import('/js/habilidades.js').then((m) => m.carregarAuras(S))")
    t.pg.wait_for_function("() => h.warrior.aura?.im.texture.key === 'aura-muralha-quadros'", timeout=9000)
    t.erros[:] = [e for e in t.erros if '-quadros.webp' not in e]  # as folhas cortadas de propósito
    # a folha que chega depois do fim da luta fica sem animações: a luta seguinte as cria
    r = t.pg.evaluate("""async () => { const { textures, anims } = jogo, k = 'aura-muralha-quadros', im = new Image(); im.src = 'img/efeitos/' + k + '.webp'; await im.decode();
      S.scene.stop(); await new Promise((ok) => setTimeout(ok, 150)); const limpo = [textures.exists(k), anims.exists('aura-muralha-fica')];
      textures.addSpriteSheet(k, im, { frameWidth: 196, frameHeight: 220 }); jogo.scene.start('Turnos', { solta: D.lutaSolta(['green-slime', 'green-slime']) }); return limpo; }""")
    assert r == [False, False], r
    t.cena('Turnos')
    t.pg.wait_for_timeout(150)
    t.pg.evaluate(TURNOS_L)
    t.pg.evaluate("vez('warrior'); S.apoiar(M('warrior', 'muralha')); 0")
    t.pg.wait_for_function("() => h.warrior.aura?.im.anims?.currentAnim?.key === 'aura-muralha-fica'", timeout=9000)
    t.fechar()


def livro_m_sons(p, pasta):
    """Cada magia toca o som dela uma vez, sem o do ataque comum; defesa, crítico, erro, lanterna e acerto da flecha têm o seu. A Fúria acende, arde em ciclo e apaga."""
    t = luta_livro(p, pasta, {'warrior': {'golpe-forte': 0}, 'rogue': {'flecha-dupla': 0, 'sombras': 0}, 'mage': {'furia': 0}})
    falta = t.pg.evaluate("""async () => { const { MAGIAS } = await import('/js/magias.js'), { tocarMagia } = await import('/js/som.js');
      window.toques = []; const antes = S.sound.play; S.sound.play = (k, o) => { toques.push([k, o?.rate ?? 1]); return true; };
      const falta = []; for (const id of Object.keys(MAGIAS)) { toques.length = 0; await new Promise((ok) => setTimeout(ok, 70)); tocarMagia(S, id); if (toques.length !== 1 || !S.cache.audio.exists(toques[0][0])) falta.push(id); }
      for (const n of ['lanterna', 'flecha-acerta', 'defesa', 'critico', 'erra', 'melhorar', 'livro', 'comprar', 'equipar']) if (!S.cache.audio.exists('som-' + n)) falta.push(n);
      return falta; }""")
    assert falta == [], falta
    ouvir = lambda f: t.pg.evaluate("async () => { await new Promise((ok) => setTimeout(ok, 90)); toques.length = 0; await " + f + "; return toques.map((x) => x[0].slice(4)); }")
    r = ouvir("bater('warrior', 'golpe-forte')")
    assert r.count('m-golpe-forte') == 1 and 'espada' not in r, r
    r = ouvir("bater('rogue', 'flecha-dupla')")
    assert r.count('m-flecha-dupla') == 1 and not {'flecha', 'flecha-acerta'} & set(r), r
    r = ouvir("bater('rogue', 'sombras')")
    assert r.count('m-sombras') == 1 and 'critico' in r and 'adaga' not in r, r  # acerto sempre crítico
    r = ouvir("S.agir(vez('rogue'), [S.inimigos[0]], D.ataquesDe('rogue').find((a) => !a.perto), 'nucleo')")
    assert 'flecha' in r and 'flecha-acerta' in r, r
    golpe = "(async (d, erro) => { const { ferir } = await import('/js/combate.js'), { desviar } = await import('/js/golpes.js'); h.warrior.defendendo = d; await (erro ? desviar(S, h.warrior) : ferir(S, h.warrior, 5)); h.warrior.defendendo = false; })"
    assert ouvir(golpe + '(true)') == ['defesa']
    assert ouvir(golpe + '(false)') == ['tapa']
    assert ouvir(golpe + '(false, true)') == ['erra']
    t.pg.evaluate("acelerar(1); toques.length = 0; window.fases = []; { const criar = S.add.sprite; S.add.sprite = function (...a) { const im = criar.apply(this, a); im.on('animationstart', (an) => fases.push(an.key)); return im; }; } vez('mage'); S.apoiar(M('mage', 'furia')); 0")
    fase = "h.warrior.aura?.im.anims?.currentAnim?.key ?? null"
    t.pg.wait_for_function(f"() => ({fase}) === 'aura-furia-fica'", timeout=9000)
    assert t.pg.evaluate("[fases[0], toques.map((x) => x[0])]") == ['aura-furia-entra', ['som-m-furia']]
    t.pg.wait_for_timeout(500)
    r = t.pg.evaluate("(() => { const im = h.warrior.aura.im; return [im.alpha, im.depth < h.warrior.spr.depth, Math.round(im.displayHeight / h.warrior.alt * 100)]; })()")
    assert r == [1, True, 145], r
    t.foto('livro-m-furia-turnos')
    t.pg.evaluate("window.im = h.warrior.aura.im; delete h.warrior.efeitos.furia; S.update(S.time.now)")
    assert t.pg.evaluate("[h.warrior.aura, im.anims.currentAnim.key]") == [None, 'aura-furia-sai']
    t.pg.wait_for_function('() => !im.active', timeout=9000)  # apaga e sai da cena
    t.fechar()


PARTES.update({f.__name__.replace('_', '-'): f for f in (livro_m_sons, livro_m_menu, livro_m_quebra, livro_m_redemoinho, livro_m_terremoto, livro_m_fogo, livro_m_chuva, livro_m_veneno,
               livro_m_veneno_fim, livro_m_sombras, livro_m_marcar, livro_m_fumaca, livro_m_fumaca_tatico, livro_m_fumaca_torre, livro_m_abalo, livro_m_luz, livro_m_casca, livro_m_reforjar, livro_m_forca, livro_m_aura, livro_m_aura_sem_rede)})


# ---- telas da onda C: livros, armas, ferreiro, mochila, magias e o que vem depois do título ----
SETE = ['warrior', 'mage', 'rogue', 'dwarf', 'priestess', 'necromancer', 'paladin']
# sem o sw.js nas partes de tela: guardar o jogo inteiro a cada uma passa dos 30 s do Chrome (quem o testa é `tc-carga`)
SEM_SW = dict(service_workers='block')
TOQUE_JOGO = 81  # 44 pt num iPhone de 844 x 390: a tela encolhe para 0,54
# Alturas e larguras das áreas de toque menores que `TOQUE_JOGO`, em px do jogo.
PEQUENOS = """(n) => { const v = []; const ver = (o) => { if (!o.visible) return; const h = o.input?.enabled && o.input.hitArea;
  if (h && (h.width * o.scaleX < %d || h.height * o.scaleY < %d)) v.push([o.texture?.key, Math.round(h.width * o.scaleX), Math.round(h.height * o.scaleY)]); o.list?.forEach(ver); };
  cena(n).children.list.forEach(ver); return v; }""" % (TOQUE_JOGO, TOQUE_JOGO)
# Textos que saem da tela, que se encostam uns nos outros ou num botão; e imagens ausentes (o quadrado verde).
TORTOS = """(n) => { const t = [], b = [], ruins = []; const ver = (o) => { if (!o.visible) return; if (o.texture?.key === '__MISSING') ruins.push('imagem ausente');
  if (o.type === 'Text') { if (o.text) t.push([o.text, o.getBounds(), o.parentContainer]); } else if (o.rotular) { const f = o.list[0]; b.push([o.list[1].text, f.getBounds(), o]); o.list.forEach(ver); } else o.list?.forEach(ver); };
  cena(n).children.list.forEach(ver);
  const m = 3, bate = (a, c) => a.x + m < c.right && c.x + m < a.right && a.y + m < c.bottom && c.y + m < a.bottom;
  t.forEach(([s, r, pai], i) => { if (r.x < 0 || r.right > 1280 || r.y < 0 || r.bottom > 720) ruins.push(['fora', s]);
    for (const [s2, r2] of t.slice(i + 1)) if (bate(r, r2)) ruins.push(['texto', s, s2]);
    for (const [s2, r2, dono] of b) if (pai !== dono && bate(r, { x: r2.x + 6, y: r2.y + 6, right: r2.right - 6, bottom: r2.bottom - 6 })) ruins.push(['botão', s, s2]); }); // a chapa tem 6 px de sombra
  return ruins; }"""


def salvo_c(**k):
    base = {'versao': 6, 'liberados': SETE, 'grupo': GRUPO, 'xp': dict.fromkeys(SETE, 6750), 'brasas': 6, 'etapa': 20, 'moedas': 20000, 'mapa': None, 'mapaLargo': True,
            'torre': 'aberta', 'ouvidas': list(REVELADO), 'bandos': {'ruinas': [0, 1, 2]}, 'fim2Contado': True, 'fim3Contado': True, 'fim4Contado': True, 'fim5Contado': True, 'fim6Contado': True}
    return salvo(**{**base, **k})


def conferir_tela(t, cena, foto=None, pequenos=()):
    t.pg.wait_for_timeout(200)
    if foto:
        t.foto(foto)
    ruins = t.pg.evaluate(TORTOS, cena)
    assert not ruins, (foto, ruins[:6])
    toque = [x for x in t.pg.evaluate(PEQUENOS, cena) if not str(x[0]).startswith(pequenos)] if pequenos else t.pg.evaluate(PEQUENOS, cena)
    assert not toque, (foto, toque[:6])


RETRATO_C = lambda i, y: (835 + (i - 3) * 700 / 6, y)  # os sete retratos, na ordem das classes


def tela_livros(p, pasta):
    """Tenda: a aba Livros, por herói; compra, preço da cidade, botão apagado sem nível ou sem moeda, e nada se encosta."""
    t = Tela(p, pasta, salvo_c(moedas=900), **SEM_SW)
    loja_de(t, 'maga')
    t.clicar(30 + 176 + 85, 42, 300)  # aba Livros
    pagos = lambda: t.pg.evaluate("cena('Loja').conteudo.list.filter((o) => o.rotular && o.list.length > 2).map((b) => [b.ligado, +b.list[3].text])")
    assert pagos() == [[True, 250], [True, 500]], pagos()
    conferir_tela(t, 'Loja', 'tc-tenda-livros')
    t.clicar(1130, 254, 300)
    d = t.dados()
    assert d['moedas'] == 650 and d['magias']['warrior']['livros'] == {'quebra-guarda': 0} and pagos() == [[True, 500]], (d['moedas'], d['magias'], pagos())
    t.clicar(*RETRATO_C(2, 148), 250)  # o Ladino: quatro livros
    assert len(pagos()) == 4
    conferir_tela(t, 'Loja', 'tc-tenda-ladino')
    prog(t, "m.jogo.moedas = 100; m.salvar(); return 0;")
    t.clicar(*RETRATO_C(1, 148), 250)
    assert [b[0] for b in pagos()] == [False] * 3, pagos()
    t.clicar(30 + 85, 42, 250)  # volta às poções
    assert t.pg.evaluate("cena('Loja').conteudo.list.some((o) => o.text === 'Poção de vida')")
    conferir_tela(t, 'Loja', 'tc-tenda-pocoes')
    t.fechar()


def tela_livros_cidades(p, pasta, cidades=('boticaria', 'cristaleira', 'ervanaria', 'alquimista')):
    """Os livros de todas as tendas e heróis: as descrições com os números do degrau cabem sem se encostar."""
    t = Tela(p, pasta, salvo_c(), **SEM_SW)
    vistos = 0
    for quem in cidades:
        loja_de(t, quem)
        for c in SETE:
            r = t.pg.evaluate("""([c, T]) => { const s = cena('Loja'); s.estado = { livros: true, cls: c }; const ruins = []; let n = 0;
              for (let f = 0; f < 3; f++) { s.folha = f; s.desenhar(); ruins.push(...eval(T)('Loja')); n += s.conteudo.list.filter((o) => o.rotular && o.list.length > 2).length; } return [ruins.slice(0, 4), n]; }""", [c, TORTOS])
            assert not r[0], (quem, c, r[0])
            vistos += r[1]
        t.foto(f'tc-livros-{quem}')
    assert vistos > 30, vistos
    t.fechar()


def tela_armas(p, pasta):
    """Armas da cidade: comum e rara com o preço de cada uma; na Mina, as duas lanternas."""
    t = Tela(p, pasta, salvo_c(moedas=5000, bolsa=[]), **SEM_SW)
    loja_de(t, 'fundidor')
    conferir_tela(t, 'Loja', 'tc-armas-1')
    t.clicar(940, 236, 300)
    t.clicar(1144, 348, 300)
    d = t.dados()
    assert d['bolsa'] == [it('cajado-runico', 'raro'), it('espada-geada')] and d['moedas'] == 5000 - 300 - 900, (d['bolsa'], d['moedas'])
    t.clicar(945, 668, 300)
    textos = t.pg.evaluate("cena('Loja').conteudo.list.filter((o) => o.text).map((o) => o.text)")
    assert 'Lanterna de prata' in textos and 'Lanterna de cristal' in textos, textos
    conferir_tela(t, 'Loja', 'tc-armas-2')
    t.fechar()


def tela_armas_cidades(p, pasta):
    """As armas das outras cidades, folha a folha."""
    t = Tela(p, pasta, salvo_c(), **SEM_SW)
    for quem in ('ferreira', 'armeira', 'cuteleiro'):
        loja_de(t, quem)
        for f in range(2):
            t.pg.evaluate("f => { const s = cena('Loja'); s.folha = f; s.desenhar(); }", f)
            conferir_tela(t, 'Loja', f'tc-armas-{quem}-{f + 1}')
    t.fechar()


def tela_ferreiro(p, pasta):
    """Melhorar qualquer peça vestida: o que muda, o preço, o teto da forja e o da raridade; amuleto e fivela ficam de fora."""
    veste = {'warrior': {'arma': it('espada-aco', 'lendario'), 'cabeca': it('warrior-cabeca-25', 'lendario', m=6), 'corpo': it('warrior-corpo-25', 'lendario', m=8), 'maos': it('warrior-maos-25'),
                         'pernas': it('warrior-pernas-25'), 'pes': it('warrior-pes-25'), 'apoio': it('warrior-escudo-30', 'epico'), 'amuleto': it('amuleto-20'), 'fivela': it('fivela-20')},
             'mage': {'arma': it('varinha-cristal'), 'apoio': it('livro-magia')}}
    t = Tela(p, pasta, salvo_c(veste=veste), **SEM_SW)
    loja_de(t, 'fundidor')
    t.clicar(443 + 186 + 90, 140, 300)  # aba Melhorar
    textos = lambda: t.pg.evaluate("cena('Loja').conteudo.list.filter((o) => o.text).map((o) => o.text)")
    pagos = lambda: t.pg.evaluate("cena('Loja').conteudo.list.filter((o) => o.rotular && o.list.length > 2).map((b) => [b.ligado, +b.list[3].text])")
    peca = lambda i, n=7: (835 + (i - (n - 1) / 2) * 112, 362)
    assert t.pg.evaluate("cena('Loja').estado.lugar") == 'arma' and 'Ataque 10 → 11' in textos(), textos()
    conferir_tela(t, 'Loja', 'tc-ferreiro-arma')
    t.clicar(*peca(1), 250)  # o peitoral: +8, um nível até o teto
    antes = [x for x in textos() if x.startswith('Vida ')]
    assert len(antes) == 1 and '→' in antes[0] and pagos() == [[True, 120]], (textos(), pagos())
    conferir_tela(t, 'Loja', 'tc-ferreiro-roupa')
    t.clicar(835, 612, 300)
    d = t.dados()
    depois = antes[0].split('→')[1].strip()
    assert d['veste']['warrior']['corpo']['m'] == 9 and d['moedas'] == 19880 and pagos() == [] and f'Vida {depois}' in textos(), (textos(), pagos())
    assert t.pg.evaluate("cena('Loja').conteudo.list.find((o) => o.rotular && o.list[1].text === 'Melhorar').ligado") is False
    conferir_tela(t, 'Loja', 'tc-ferreiro-teto')
    t.clicar(*RETRATO_C(1, 235), 250)  # o Mago: varinha e livro de magia
    t.clicar(*peca(1, 2), 250)
    assert 'MP 10 → 11' in textos(), textos()
    conferir_tela(t, 'Loja', 'tc-ferreiro-mp')
    loja_de(t, 'aprendiz')  # a forja da vila vai até +3
    assert pagos() == [[True, 50]]
    t.clicar(*peca(1), 250)
    assert pagos() == [], 'o peitoral passou do teto da vila'
    conferir_tela(t, 'Loja', 'tc-ferreiro-vila')
    t.fechar()


def tela_acessorios(p, pasta):
    """Mochila: a aba Acessórios, equipar no herói aberto, as casas do boneco e o ponto de melhor."""
    t = Tela(p, pasta, salvo_c(bolsa=[it('fivela-10'), it('amuleto-20'), it('amuleto-5'), it('fivela-5')]), **SEM_SW)
    t.ir('Mochila')
    t.pg.wait_for_timeout(300)
    t.clicar(1173, 145, 250)  # aba Acessórios
    assert t.pg.evaluate("cena('Mochila').lista().length") == 4
    conferir_tela(t, 'Mochila', 'tc-mochila-acessorios', pequenos=('nicho', 'casa', 'ch'))
    t.clicar(1130, 628, 300)  # a fivela no Guerreiro
    assert t.dados()['veste']['warrior']['fivela'] == it('fivela-10')
    t.clicar(*RETRATO_MOCHILA(1), 250)  # o Mago
    t.clicar(620, 244, 200)
    t.clicar(1130, 628, 300)  # o amuleto
    d = t.dados()
    assert d['veste']['mage']['amuleto'] == it('amuleto-20') and 'amuleto' not in d['veste']['warrior'], d['veste']
    t.clicar(285 + 76, 418 - 187, 250)  # a casa do amuleto
    assert t.pg.evaluate("cena('Mochila').estado.foco.id") == 'amuleto-20'
    t.clicar(1130, 628, 300)  # Tirar
    assert 'amuleto' not in t.dados()['veste']['mage']
    t.fechar()


RETRATO_MOCHILA = lambda i: (105 + i * 65, 150)  # sete liberados: as casas encolhem


def tela_bonecos(p, pasta, com=True, quais=(0, 1, 2)):
    """As casas novas em volta da cabeça dos sete heróis, com e sem peça: fotos, e a casa não passa por cima do desenho do herói nem da arma."""
    veste = {c: {'arma': it(a, 'lendario'), **({'amuleto': it('amuleto-20'), 'fivela': it('fivela-20', 'raro')} if com else {})}
             for c, a in zip(SETE, ('espada-celeste', 'cajado-aurora', 'arco-vazio', 'martelo-primeira-forja', 'cetro-alvorada', 'lanterna-eterna', 'espada-celeste'))}
    for c in SETE:
        if c != 'paladin':  # o Paladino não tem capacete
            veste[c]['cabeca'] = it(f'{c}-cabeca-25') if c != 'necromancer' else it('necromancer-cabeca-1')
    veste['priestess'].pop('cabeca'), veste['necromancer'].pop('cabeca')
    veste['priestess']['cabeca'] = it('priestess-cabeca-25')
    t = Tela(p, pasta, salvo_c(veste=veste, bolsa=[]), **SEM_SW)
    t.ir('Mochila')
    encostos = []
    for i, c in ((i, SETE[i]) for i in quais):
        t.clicar(*RETRATO_MOCHILA(i), 350)
        assert t.pg.evaluate("cena('Mochila').estado.cls") == c
        # pontos pintados do boneco (corpo e arma) que caem dentro das duas casas novas
        encostos.append(t.pg.evaluate("""() => { const b = cena('Mochila').boneco, pecas = [...b.camadas, ...b.maos]; let n = 0;
          for (const l of ['amuleto', 'fivela']) { const casa = b.casas[l], m = casa.getWorldTransformMatrix();
            for (let dx = -31; dx <= 31; dx += 3) for (let dy = -31; dy <= 31; dy += 3) for (const im of pecas) {
              const q = im.getWorldTransformMatrix().applyInverse(m.tx + dx, m.ty + dy), x = q.x + im.displayOriginX, y = q.y + im.displayOriginY;
              if (x >= 0 && y >= 0 && x < im.width && y < im.height && jogo.textures.getPixelAlpha(Math.floor(im.flipX ? im.width - 1 - x : x), Math.floor(y), im.texture.key) > 40) n++; } }
          return n; }"""))
        t.foto(f'tc-boneco-{c}' + ('' if com else '-vazio'))
    t.fechar()
    assert encostos == [0] * len(quais), dict(zip([SETE[i] for i in quais], encostos))


def tela_magias(p, pasta):
    """Magias pela mochila: em uso e guardadas, a descrição da tocada, trocar uma pela outra e voltar."""
    t = Tela(p, pasta, salvo_c(magias={'mage': {'livros': {'lanca': 0, 'fumaca': 1, 'meteoro': 2}, 'uso': []}}), **SEM_SW)
    t.ir('Mochila')
    t.pg.wait_for_timeout(300)
    t.clicar(*RETRATO_MOCHILA(1), 250)
    t.clicar(820, 42, 100)
    t.cena('Magias')
    t.pg.wait_for_timeout(350)
    uso = lambda: t.pg.evaluate("import('/js/progresso.js').then((m) => m.magiasEmUso('mage').map((x) => x.id))")
    antes = uso()
    ligado = lambda: t.pg.evaluate("cena('Magias').conteudo.list.find((o) => o.rotular).ligado")
    assert len(antes) == 4 and ligado() is False, antes
    conferir_tela(t, 'Magias', 'tc-magias')
    t.clicar(265, 320, 200)
    assert ligado() is False
    t.clicar(265, 484, 200)
    assert ligado() is True
    conferir_tela(t, 'Magias', 'tc-magias-escolhidas')
    entra = t.pg.evaluate("cena('Magias').estado.entra")
    t.clicar(990, 628, 300)
    agora = uso()
    assert entra in agora and antes[0] not in agora and ligado() is False, (antes, agora)
    conferir_tela(t, 'Magias', 'tc-magias-trocadas')
    t.clicar(1170, 42, 100)
    t.cena('Mochila')
    assert t.pg.evaluate("cena('Mochila').estado.cls") == 'mage'
    t.fechar()


def descricoes(p, pasta):
    """Todas as descrições de magia, inclusive as do tabuleiro, saem dos números da linha."""
    t = Tela(p, pasta, **SEM_SW)
    textos = t.pg.evaluate("""import('/js/magias.js').then((m) => Object.values(m.MAGIAS).flatMap((x) => [0, 5].flatMap((g) => [false, true].map((tatico) => m.descricaoDe(m.comDegrau(x, g), { tatico })))))""")
    assert all(x and 'undefined' not in x and 'NaN' not in x for x in textos), textos
    assert t.pg.evaluate("import('/js/magias.js').then((m) => [m.descricaoDe(m.MAGIAS.chama), m.descricaoDe(m.MAGIAS.chama, { tatico: true }), m.descricaoDe(m.comDegrau(m.MAGIAS.muralha, 1))])") == [
        '1,7x o ataque em todos os monstros', '2,8x o ataque na área, aliados também', 'O grupo recebe 48% menos dano por 2 turnos']
    t.fechar()


def tela_tamanho(p, pasta, tam='844'):
    """As telas novas num tamanho: fotos, sem nada encostado."""
    veste = {'warrior': {'arma': it('espada-aco', 'raro'), 'corpo': it('warrior-corpo-15'), 'amuleto': it('amuleto-10')}}
    t = Tela(p, pasta, salvo_c(veste=veste, bolsa=[it('fivela-10'), it('amuleto-5')], magias={'warrior': {'livros': {'quebra-guarda': 0, 'redemoinho': 0}, 'uso': []}}), **ctx_mina(tam), **SEM_SW)
    for quem, estado, nome in (('maga', {'livros': True}, 'livros'), ('fundidor', {}, 'armas'), ('aprendiz', {}, 'ferreiro')):
        loja_de(t, quem)
        if estado:  # os livros: toca na aba e escolhe o Ladino, que tem quatro na vila
            q = t.pg.evaluate("(() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.x, r.y, r.width]; })()")
            for x, y in ((30 + 176 + 85, 42), RETRATO_C(2, 148)):
                t.clicar(q[0] + x * q[2] / 1280, q[1] + y * q[2] / 1280, 300)
            assert t.pg.evaluate("cena('Loja').conteudo.list.filter((o) => o.rotular && o.list.length > 2).length") == 4
        conferir_tela(t, 'Loja', f'tc-{tam}-{nome}')
    t.ir('Mochila')
    t.pg.wait_for_timeout(350)
    t.foto(f'tc-{tam}-mochila')
    t.pg.evaluate("() => { jogo.scene.stop('Mochila'); jogo.scene.start('Magias', { cls: 'warrior', volta: { de: 'Mapa' } }); }")
    t.cena('Magias')
    t.pg.wait_for_timeout(350)
    t.pg.evaluate("() => { const s = cena('Magias'); s.estado.foco = 'golpe-forte'; s.desenhar(); }")
    conferir_tela(t, 'Magias', f'tc-{tam}-magias')
    t.fechar()


def boneco_lento(p, pasta):
    """A calça que ainda não chegou não muda o tamanho do herói na mochila. Com a bolsa cheia, a loja não vende arma."""
    versao = re.search(r"VERSAO = '([\d.]+)'", (JOGO / 'js/versao.js').read_text())[1]
    Mudo.lento = f'/img/vestir/warrior-forro-pernas-15.webp?v={versao}'
    try:
        t = Tela(p, pasta, salvo_c(), **SEM_SW)
        t.ir('Mochila')
        escala = "cena('Mochila').boneco.camadas[0].parentContainer.scaleX"
        certa = t.pg.evaluate(escala)
        prog(t, "const c = m.jogo.veste.warrior; c.pernas = { id: 'warrior-pernas-15', r: 'comum' }; m.salvar(); return 0;")
        t.ir('Mochila')
        r = t.pg.evaluate(f"[jogo.textures.exists('warrior-forro-pernas-15'), {escala}]")
        assert r == [False, certa], (r, certa)
        t.pg.wait_for_function("() => jogo.textures.exists('warrior-forro-pernas-15')", timeout=12000)
        assert t.pg.evaluate(escala) == certa and 0.3 < certa < 2, certa
        prog(t, "m.jogo.moedas = 99999; m.jogo.bolsa = Array.from({ length: 300 }, () => ({ id: 'amuleto-5', r: 'comum' })); return 0;")
        assert t.pg.evaluate("import('/js/progresso.js').then((m) => m.cabeNaBolsa())") is False
        loja_de(t, 'fundidor')
        r = t.pg.evaluate("cena('Loja').conteudo.list.filter((o) => ['Comum', 'Rara'].includes(o.list?.[1]?.text)).map((o) => o.ligado)")
        assert r and not any(r), r
        t.fechar()
    finally:
        Mudo.lento = None


def carga_depois(p, pasta):
    """Na abertura vêm as peças que se vestem; o resto chega depois do título, sem quadrado verde, e entra na cópia para abrir sem internet."""
    versao = re.search(r"VERSAO = '([\d.]+)'", (JOGO / 'js/versao.js').read_text())[1]
    lento = f'/img/vestir/icone-warrior-corpo-25.webp?v={versao}'
    Mudo.lento = lento
    try:
        t = Tela(p, pasta, salvo_c(veste={'dwarf': {'arma': it('martelo-magma'), 'corpo': it('dwarf-corpo-15')}}, bolsa=[it('mage-corpo-25')]))
        antes = t.pg.evaluate("performance.getEntriesByType('resource').length")
        tem = "(k) => jogo.textures.exists(k) || jogo.cache.binary.exists(k)"
        assert all(t.pg.evaluate(tem, k) for k in ('vestido-dwarf-corpo-15', 'vestido-dwarf-punho-20', 'dwarf-corpo-15', 'icone-mage-corpo-25', 'arma-warrior-30', 'amuleto-20'))
        assert not t.pg.evaluate(tem, 'icone-warrior-corpo-25')
        prog(t, "m.jogo.bolsa.unshift({ id: 'warrior-corpo-25', r: 'comum' }); m.salvar(); return 0;")
        t.ir('Mochila')
        assert t.pg.evaluate(TORTOS, 'Mochila').count('imagem ausente') == 0
        t.pg.wait_for_function("() => jogo.textures.exists('icone-warrior-corpo-25')", timeout=12000)
        t.pg.wait_for_function("() => { const v = []; const ver = (o) => { if (o.texture?.key === 'icone-warrior-corpo-25' && o.visible) v.push(o); o.list?.forEach(ver); }; cena('Mochila').casas.list.forEach(ver); return v.length === 1; }", timeout=3000)
        pinta = "(() => { const c = jogo.textures.get('warrior-idle-1').getSourceImage(), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let s = 0; for (let i = 0; i < d.length; i += 4) s = (s * 31 + d[i] + d[i + 1] * 3 + d[i + 3]) % 1e9; return s; })()"
        a = t.pg.evaluate(pinta)
        t.pg.evaluate("import('/js/progresso.js').then((m) => { m.equipar(m.jogo.bolsa[0]); })")
        t.pg.wait_for_function(f"a => {pinta} !== a", arg=a, timeout=8000)  # o herói na luta veste a peça
        fim = "Promise.all(['img/vestido/priestess-corpo-25.webp', 'img/vestido/rogue-punho-30.webp', 'img/vestir/priestess-corpo-25.webp'].map((u) => caches.match(new URL(u, location.href).href, { ignoreSearch: true }))).then((r) => r.every(Boolean))"
        for _ in range(60):
            if t.pg.evaluate(fim):
                break
            t.pg.wait_for_timeout(200)
        assert t.pg.evaluate(fim), 'o que veio depois não foi guardado'
        # a lista parcial de uma nova abertura não tira da cópia o que veio depois do título
        t.pg.evaluate("navigator.serviceWorker.ready.then(async ({ active }) => { const { VERSAO } = await import('/js/versao.js'); active.postMessage({ versao: VERSAO, parcial: true, lista: [location.origin + '/'] }); })")
        t.pg.wait_for_timeout(1200)
        assert t.pg.evaluate(fim), 'a lista parcial apagou o que estava guardado'
        n = t.pg.evaluate("performance.getEntriesByType('resource').length")
        t.fechar()
    finally:
        Mudo.lento = None
    return f'{antes} pedidos no título, {n} depois'


PARTES.update({'tc-livros': tela_livros, 'tc-livros-cidades': partial(tela_livros_cidades, cidades=('boticaria', 'cristaleira')), 'tc-livros-cidades-2': partial(tela_livros_cidades, cidades=('ervanaria', 'alquimista')), 'tc-armas': tela_armas, 'tc-armas-cidades': tela_armas_cidades, 'tc-descricoes': descricoes, 'tc-ferreiro': tela_ferreiro, 'tc-acessorios': tela_acessorios,
               'tc-boneco': tela_bonecos, 'tc-boneco-2': partial(tela_bonecos, quais=(3, 4, 5, 6)), 'tc-boneco-vazio': partial(tela_bonecos, com=False),
               'tc-boneco-vazio-2': partial(tela_bonecos, com=False, quais=(3, 4, 5, 6)), 'tc-magias': tela_magias, 'tc-carga': carga_depois, 'tc-boneco-lento': boneco_lento,
               **{f'tc-tam-{k}': partial(tela_tamanho, tam=k) for k in ('667', '844', '932', '1280')}})


def folha_orc(p, pasta):
    "O Orc Berserker do Synfig: parado em 3 s, os dois cortes com as poses da folha, os pés no mesmo lugar, e dano e queda com as folhas deles."
    t = com_runas(p, pasta, etapa=16, brasas=2)
    solta(t, ['orc-berserker', 'orc-warrior'])
    r = t.pg.evaluate("""(() => { const e = cena('Turnos').inimigos[0], a = e.spr.anims; return [e.spr.texture.key, a.currentAnim.frames.reduce((s, f) => s + f.duration, 0), a.currentAnim.repeat,
      cena('Turnos').inimigos[1].spr.texture.key]; })()""")
    assert r[0] == 'folha-orc-berserker-parado' and 2950 < r[1] < 3050 and r[2] == -1 and r[3] == 'folha-orc-warrior-parado', r
    volta = t.pg.evaluate("""() => new Promise((ok) => { const s = cena('Turnos').inimigos[0].spr; const zero = () => { const t0 = performance.now(); let antes = s.anims.currentFrame.index;
      const v = () => { const i = s.anims.currentFrame.index; if (i < antes) ok(performance.now() - t0); else { antes = i; requestAnimationFrame(v); } }; v(); };
      let a = s.anims.currentFrame.index; const espera = () => { const i = s.anims.currentFrame.index; if (i < a) zero(); else { a = i; requestAnimationFrame(espera); } }; espera(); })""")
    assert 2700 < volta < 3500, ('o ciclo do parado não dura 3 s', volta)
    t.foto('folha-orc-parado')
    t.pg.evaluate("""(async () => { const s = cena('Turnos'), e = s.inimigos[0]; s.esconder(); s.herois.forEach((h) => { h.vida = h.max = 999; }); window.visto = []; window.fotos = []; window.casa = [e.spr.x, e.spr.y];
      const olha = () => { const c = e.spr.texture.key + ':' + (e.spr.anims.currentAnim?.key ?? '') + ':' + e.spr.frame.name; if (visto.at(-1)?.[0] !== c) visto.push([c, Math.round(performance.now())]);
        if (!window.fim) requestAnimationFrame(olha); }; olha();
      window.tempos = []; const g = await import('/js/golpes.js'); let n = 0; const antes = performance.now();
      await g.machados(s, e, s.herois[0], async () => { n++; tempos.push(Math.round(performance.now() - antes)); }); window.golpes = n; window.fim = true; })(); 0""")
    t.pg.wait_for_function("() => tempos.length === 1", timeout=9000)
    t.foto('folha-orc-golpe')
    t.pg.wait_for_function("() => window.fim", timeout=9000)
    v = t.pg.evaluate("[visto, golpes, tempos]")
    nomes = [x[0] for x in v[0]]
    assert v[1] == 2 and sum(':folha-orc-berserker-golpe-armar:' in n for n in nomes) >= 3 and sum(':folha-orc-berserker-golpe-bater:' in n for n in nomes) >= 4, v
    assert nomes[-1].startswith('folha-orc-berserker-parado'), nomes[-1]
    assert t.pg.evaluate("(() => { const e = cena('Turnos').inimigos[0]; return Math.hypot(e.spr.x - casa[0], e.spr.y - casa[1]) < 1 && e.spr.originX === 0.5; })()"), 'não voltou para o lugar'
    t.pg.evaluate("import('/js/combate.js').then((m) => { const s = cena('Turnos'); m.ferir(s, s.inimigos[0], 1); }); 0")
    t.pg.wait_for_function("() => { const s = cena('Turnos').inimigos[0].spr; return s.texture.key === 'folha-orc-berserker-dano' && s.originY < 1; }", timeout=3000)
    t.pg.wait_for_function("() => { const s = cena('Turnos').inimigos[0].spr; return s.texture.key === 'folha-orc-berserker-parado' && s.originY < 1; }", timeout=3000)
    t.pg.evaluate("import('/js/combate.js').then((m) => { const s = cena('Turnos'); m.ferir(s, s.inimigos[0], 99999); }); 0")
    t.pg.wait_for_function("() => cena('Turnos').inimigos[0].spr.texture.key.startsWith('folha-orc-berserker-caido')", timeout=3000)
    print('tempos dos cortes', v[2])
    t.fechar()


PARTES['folha-orc'] = folha_orc


# As folhas só existem na memória durante a luta: texturas, animações e o que cada monstro está mostrando.
FOLHAS_NA_MEMORIA = """[jogo.textures.getTextureKeys().filter((k) => k.startsWith('folha-')).sort(), Object.keys(jogo.anims.anims.entries).filter((k) => k.startsWith('folha-')).length]"""


SEM_FOLHA = "import('/js/folhas.js').then(({ FOLHAS }) => { window.guardada = FOLHAS['orc-warrior']; delete FOLHAS['orc-warrior']; })"
FOLHAS_DE = "(quem) => import('/js/folhas.js').then(({ FOLHAS }) => Object.keys(FOLHAS[quem]).filter((m) => m !== 'k').map((m) => `folha-${quem}-${m}`).sort())"


def folha_luta(p, pasta):
    "A folha entra quando a luta abre, antes dos monstros, sai da memória quando ela acaba e volta na luta seguinte."
    t = Tela(p, pasta, salvo(etapa=12, xp=todos(3000)))
    assert t.pg.evaluate(FOLHAS_NA_MEMORIA) == [[], 0], 'a folha entrou antes da luta'
    t.pg.evaluate(SEM_FOLHA)
    dele = t.pg.evaluate(FOLHAS_DE, 'orc-berserker')
    for _ in range(2):
        solta(t, ['orc-berserker', 'orc-warrior'])
        folhas, anims = t.pg.evaluate(FOLHAS_NA_MEMORIA)
        assert folhas == dele and anims == 1, (folhas, anims)
        r = t.pg.evaluate("cena('Turnos').inimigos.map((e) => [e.spr.texture.key, !!e.respiro])")
        assert r[0] == ['folha-orc-berserker-parado', False] and r[1][0].startswith('orc-warrior') and r[1][1], ('só quem tem folha deixa de respirar por código', r)
        t.ir('Mapa')
        assert t.pg.evaluate(FOLHAS_NA_MEMORIA) == [[], 0], 'a folha ficou na memória depois da luta'
    t.fechar()


def folha_chamado(p, pasta):
    "Na luta do chefe, a folha de quem ele chama no meio já está lá quando a luta abre."
    t = Tela(p, pasta, salvo(etapa=12, xp=todos(3000)))
    t.pg.evaluate("""Promise.all([import('/js/folhas.js'), import('/js/dados.js'), import('/js/progresso.js')]).then(([f, d, g]) => {
      g.jogo.etapa = d.ETAPAS.findIndex((e) => e.chefe?.tex === 'two-handed-skeleton'); })""")
    t.ir('Tatico')
    assert set(t.pg.evaluate(FOLHAS_DE, 'skeleton-warrior')) <= set(t.pg.evaluate(FOLHAS_NA_MEMORIA)[0])
    t.pg.evaluate("cena('Tatico').chamar(); 0")
    t.pg.wait_for_function("() => cena('Tatico').todos.some((u) => u.spr.texture.key === 'folha-skeleton-warrior-parado')", timeout=9000)
    t.ir('Mapa')
    assert t.pg.evaluate(FOLHAS_NA_MEMORIA) == [[], 0]
    t.fechar()


def folha_sem_rede(p, pasta, demora=0):
    "Sem internet, ou com ela se arrastando, a luta abre com as imagens de antes, sem travar."
    original = Mudo.do_GET

    def devagar(self):
        if self.path.startswith('/img/folhas/'):
            time.sleep(demora)
        original(self)
    Mudo.do_GET = devagar
    try:
        t = Tela(p, pasta, salvo(etapa=12, xp=todos(3000)))
        t.pg.context.set_offline(not demora)
        t0 = time.monotonic()
        solta(t, ['orc-berserker', 'orc-warrior'])
        gasto = time.monotonic() - t0
        assert t.pg.evaluate(FOLHAS_NA_MEMORIA) == [[], 0]
        r = t.pg.evaluate("cena('Turnos').inimigos.map((e) => [pose(e), !!e.respiro, e.spr.originY])")
        assert r[0] == ['orc-berserker', True, 1], r
        assert not demora or 5 < gasto < 9, ('não respeitou o prazo de 6 s', gasto)
        t.foto(f'folha-sem-rede-{demora}')
        t.pg.context.set_offline(False)
        # a queda é o que se está provando, e pode pegar no meio as peças que o jogo baixa em segundo plano (vestido.js, `adiar`)
        t.erros[:] = [e for e in t.erros if not re.search(r'/img/(folhas|vestido|vestir)/', e)]
        t.fechar()
        return f'a luta abriu em {gasto:.1f} s'
    finally:
        Mudo.do_GET = original


def folha_queda(p, pasta):
    "Queda em duas partes: `caido`, emendado no `caido-chao`, e só então a imagem de sempre. A folha do parado faz as vezes das duas."
    original = Mudo.translate_path
    Mudo.translate_path = lambda self, path: original(self, path.replace('folhas/orc-berserker-caido-chao', 'folhas/orc-berserker-parado').replace('folhas/orc-berserker-caido', 'folhas/orc-berserker-parado'))
    try:
        t = Tela(p, pasta, salvo(etapa=12, xp=todos(3000)))
        t.pg.evaluate("import('/js/folhas.js').then(({ FOLHAS }) => { const o = FOLHAS['orc-berserker']; o.caido = o['caido-chao'] = o.parado; })")
        solta(t, ['orc-berserker', 'orc-warrior'])
        t.pg.wait_for_timeout(1500)  # logo que a luta abre o relógio dá um salto
        r = t.pg.evaluate("""() => new Promise((ok) => import('/js/combate.js').then((m) => { const s = cena('Turnos'), e = s.inimigos[0], v = [], t0 = performance.now(); s.esconder();
          m.ferir(s, e, 99999); const olha = () => { const c = e.spr.texture.key.startsWith('folha') ? e.spr.anims.currentAnim.key : e.spr.texture.key, ms = performance.now() - t0;
            if (v.at(-1)?.[0] !== c) v.push([c, ms, e.spr.alpha]); if (ms < 1600) requestAnimationFrame(olha); else ok([v, e.spr.alpha]); }; olha(); }))""")
        nomes, tempos = [x[0] for x in r[0]], [x[1] for x in r[0]]
        assert nomes == ['folha-orc-berserker-caido-caido', 'folha-orc-berserker-caido-chao-caido-chao', 'orc-berserker-caido'], r
        assert 350 < tempos[1] < 900 and 100 < tempos[2] - tempos[1] < 600 and r[0][2][2] == 1 and r[1] == 0, ('tempos da queda, ou o monstro sumiu antes da imagem', r)
        t.fechar()
    finally:
        Mudo.translate_path = original


def folha_grito(p, pasta):
    "O grito usa a folha própria quando o monstro tem, sem inchar o corpo; sem ela, a pose de armar de sempre. Os anéis saem nos dois."
    t = Tela(p, pasta, salvo(etapa=12, xp=todos(3000)))
    t.pg.evaluate(SEM_FOLHA)
    for com in (False, True):
        if com:
            t.ir('Mapa')
            t.pg.evaluate("import('/js/folhas.js').then(({ FOLHAS }) => { FOLHAS['orc-warrior'] = guardada; })")
        solta(t, ['orc-warrior', 'orc-warrior'])
        r = t.pg.evaluate("""() => new Promise((ok) => import('/js/golpes.js').then((g) => { const s = cena('Turnos'), e = s.inimigos[0]; s.esconder();
          let inchou = 0, aneis = 0, desenho; const olha = () => { inchou = Math.max(inchou, e.spr.scaleX / e.esc);
            aneis = Math.max(aneis, s.children.list.filter((o) => o.type === 'Graphics' && o.depth === 8450 && o.visible).length);
            desenho ??= e.spr.texture.key.startsWith('folha') ? e.spr.anims.currentAnim.key : e.spr.texture.key; };
          s.events.on('postupdate', olha); const feito = g.gritar(s, e); olha(); feito.then(() => { s.events.off('postupdate', olha); ok([desenho, inchou, aneis]); }); }))""")
        assert r[2] == 2, ('faltou anel', r)
        if com:
            assert r[0] == 'folha-orc-warrior-grito-grito' and r[1] < 1.01, r
        else:
            assert r[0] == 'orc-warrior-armar' and r[1] > 1.06, r
    t.fechar()


def folha_sumiu(p, pasta):
    "O monstro que some do mapa no fim de um pulo não derruba o jogo."
    t = Tela(p, pasta, salvo(etapa=1, xp=todos(60)))
    t.ir('Mapa')
    r = t.pg.evaluate("""() => new Promise((ok) => import('/js/combate.js').then((m) => { const c = cena('Mapa'), s = c.soltos.find((q) => q.u.tex === 'green-slime') ?? c.soltos[0];
      c.soltos = c.soltos.filter((q) => q !== s); s.u.respiro = null; m.pular(c, s.u, s.u.spr.x + 5, s.u.spr.y, 20, 100, true).then(() => { s.u.respiro = null; s.u.spr.destroy();
        setTimeout(() => { const f = jogo.loop.frame; setTimeout(() => ok([s.u.tex, jogo.loop.frame - f]), 500); }, 400); }); }))""")
    assert r[0] == 'green-slime' and r[1] > 5, ('o jogo parou', r)
    t.fechar()


PARTES.update({'folha-sumiu': folha_sumiu, 'folha-grito': folha_grito, 'folha-luta': folha_luta, 'folha-queda': folha_queda, 'folha-chamado': folha_chamado, 'folha-sem-rede': folha_sem_rede,
               'folha-rede-lenta': partial(folha_sem_rede, demora=8)})


# ---- capitães e Elite Superior (prefixo capitao-) ----
IMPORTAR = "Promise.all([import('/js/progresso.js'), import('/js/dados.js'), import('/js/elites.js')])"
GRUPO_3 = ['green-slime', 'green-slime']  # o grupo 1 do mapa


def com_modulos(t, corpo):
    return t.pg.evaluate(f"{IMPORTAR}.then(([P, D, E]) => {{ {corpo} }})")


def tela_capitao(p, pasta, tam=None, **k):
    return Tela(p, pasta, salvo(**{'versao': 5, 'etapa': 4, 'xp': todos(600), 'brasas': 1, 'torre': 'aberta', 'mapa': [500, 1100], 'mapaLargo': True, 'fimContado': True, **k}),
                **(ctx_mina(tam) if tam else {}))


def capitao_regras(p, pasta):
    """Quem cria, quem não cria, quanto soma, quanto paga, a pedra certa, o teto de cinco e o ponto onde esperam."""
    t = tela_capitao(p, pasta)
    r = com_modulos(t, """
      const g = ['green-slime', 'blue-slime'], out = {}, lista = () => structuredClone(P.jogo.capitaes);
      const perde = (solta, torre) => { P.fotografarLuta(solta, torre); P.perder(); };
      perde(null); perde(null, true); perde({ n: 0, grupo: ['skeleton-warrior'], cidade: 'ruinas' }); out.fora = lista();
      perde({ n: 1, grupo: g }); out.um = lista();
      out.vitorias = [2, 3, 4].map(() => { perde({ n: 1, grupo: g, capitao: { n: 1, v: P.jogo.capitaes[0].v } }); return P.jogo.capitaes[0].v; });
      P.fotografarLuta({ n: 1, grupo: g, capitao: { n: 1, v: 3 } }); P.fugir([]); out.fuga = lista();
      const base = D.lutaSolta(g), forte = P.lutaDoCapitao(P.jogo.capitaes[0], 'vila');
      out.xp = [base.xp, forte.xp, g.map((x) => Math.round(D.INIMIGOS[x].xp * 2.5)).reduce((a, b) => a + b)];
      out.elite = P.talvezElite(forte) === forte;
      const antes = P.jogo.moedas; P.fotografarLuta({ n: 1, grupo: g, capitao: forte.capitao });
      const ganho = P.vencer(forte, { herois: [] });
      out.moedas = [ganho.moedas, P.jogo.moedas - antes, g.map((x) => Math.round(D.INIMIGOS[x].moedas * 2.5)).reduce((a, b) => a + b)]; out.depois = lista(); out.runa = ganho.runa ?? null;
      // o Elite Superior solta a pedra com certeza, mesmo com o acaso contra; o elite comum, não
      P.sorteio.pedra = () => 0.99;
      perde({ n: 2, grupo: ['slime-glacial'] });
      const el = P.lutaDoCapitao(P.jogo.capitaes[0], 'vila'); P.fotografarLuta({ n: 2, grupo: el.inimigos, capitao: el.capitao });
      out.pedras = [P.vencer(el, { herois: [] }).runa ?? null, P.vencer({ inimigos: ['slime-glacial'], xp: 1, solta: true }).runa ?? null];
      // Infestação: o nível é o de uma luta de hoje, e o visitante continua o mesmo
      P.jogo.infesta = 'ligada';
      const v = P.lutaDoCapitao({ n: 3, v: 2, grupo: ['green-slime', 'skeleton-warrior'], visita: { i: 1, era: 'blue-slime' } }, 'vila');
      out.infesta = [v.mais, v.visita, v.inimigos, D.nivelNaLuta(v, 0)]; P.jogo.infesta = '';
      // emboscada: seis derrotas no mesmo lugar (a entrada da vila) deixam cinco, sem o primeiro, em pontos que não tapam nada
      for (let k = 0; k < 6; k++) { P.jogo.mapa = [392, 1150]; perde({ emboscada: true, grupo: g }); }
      out.emboscadas = lista();
      P.comecarNovo(); out.novo = lista();
      return out;""")
    assert r['fora'] == [] and r['um'] == [{'n': 1, 'grupo': ['green-slime', 'blue-slime'], 'v': 1}], r
    assert r['vitorias'] == [2, 3, 3] and r['fuga'][0]['v'] == 3, r
    assert r['xp'][1] == r['xp'][2] > r['xp'][0] and r['elite'] and r['moedas'][0] == r['moedas'][1] == r['moedas'][2] and r['depois'] == [] and r['runa'] is None, r
    assert r['pedras'] == ['gelo', None], r['pedras']
    assert r['infesta'][0] == 10 and r['infesta'][1] == {'i': 1, 'era': 'blue-slime'} and r['infesta'][2] == ['green-slime', 'skeleton-warrior'] and r['infesta'][3] == 11, r['infesta']
    lidos, m = r['emboscadas'], json.loads((JOGO / 'dados/mapa.json').read_text())
    assert [c['id'] for c in lidos] == [2, 3, 4, 5, 6] and r['novo'] == [], lidos
    coisas = m['lugares'] + [b['em'] for b in m['baus']] + [g['cidade'] for g in m['regioes'] if g.get('cidade')] + [[680, 548]] + [s['em'] for s in m['slimes']]
    for i, c in enumerate(lidos):
        outros = coisas + [o['em'] for j, o in enumerate(lidos) if j != i]
        assert all((c['em'][0] - x) ** 2 + (c['em'][1] - y) ** 2 > 120 ** 2 for x, y in outros), c
    t.fechar()


def capitao_salvo(p, pasta):
    """Salvo antigo abre sem capitão; o adulterado não quebra, não cria chefe, não passa de 3 nem dá força a mais na luta guardada."""
    t = Tela(p, pasta, salvo(versao=4, etapa=4, xp=600))
    bom = {'n': 3, 'grupo': ['green-slime'], 'v': 2}
    ruins = [{'n': 0, 'grupo': ['red-slime'], 'v': 1}, {'n': 1, 'grupo': ['orc-shaman', 'green-slime'], 'v': 1}, {'n': 2, 'grupo': ['green-slime'], 'v': 4},
             {'n': 4, 'grupo': ['green-slime'], 'v': '3'}, {'n': 5, 'grupo': [], 'v': 1}, {'n': 6, 'grupo': ['toString'], 'v': 1}, {'n': -1, 'grupo': ['green-slime'], 'v': 1},
             {'n': 7, 'grupo': ['slime-geada', 'slime-glacial'], 'v': 1}, {'id': 1, 'em': [99999, 5], 'grupo': ['green-slime'], 'v': 1},
             {'id': 2, 'em': None, 'grupo': ['green-slime'], 'v': 1}, None, 'x', 3]
    muitos = [{'id': i, 'em': [500, 1100], 'grupo': ['green-slime'], 'v': 1} for i in range(1, 5001)]
    r = t.pg.evaluate("""([ruins, bom, muitos]) => import('/js/progresso.js').then((P) => {
      const ler = (d) => P.lerArquivo(JSON.stringify({ versao: 5, etapa: 4, ...d }));
      const foto = (capitao, extra) => ler({ capitaes: [bom], luta: { solta: { n: 3, grupo: ['orc-warrior', 'orc-warrior', 'orc-warrior'], capitao, ...extra }, vida: {}, mp: {}, pocoes: {} } }).luta?.solta ?? null;
      return { antigo: P.jogo.capitaes, ruins: ler({ capitaes: [...ruins, bom, bom] }).capitaes, muitos: ler({ capitaes: muitos }).capitaes.length,
        texto: [ler({ capitaes: 'x' }).capitaes, ler({ capitaes: { length: 9 } }).capitaes], fotos: [foto({ n: 3, v: 3 }), foto({ n: 8, v: 3 }), foto(null), foto({ id: 3 })] }; })""", [ruins, bom, muitos])
    assert r['antigo'] == [] and r['ruins'] == [bom] and r['muitos'] == 5 and r['texto'] == [[], []], r
    assert r['fotos'] == [{'n': 3, 'grupo': ['green-slime'], 'capitao': {'v': 2, 'n': 3}}, None, None, None], r['fotos']
    t.fechar()


# o time cai na luta aberta, pela regra da própria cena
CAIR_CAP = "(() => { const s = cena('Turnos'); s.proximo = () => {}; s.herois.forEach((h) => { h.vivo = false; h.vida = 0; }); s.esconder(); acelerar(4); s.encerrar(); })()"
VENCER_CAP = "(() => { const s = cena('Turnos'); s.proximo = () => {}; s.inimigos.forEach((e) => { e.vivo = false; }); s.esconder(); acelerar(4); s.encerrar(); })()"
VISTA_CAP = """(() => { const s = cena('Turnos'); return { grupo: s.luta.inimigos, capitao: s.luta.capitao ?? null, emboscada: s.emboscada, vida: s.inimigos.map((u) => u.max),
  nomes: s.inimigos.map((u) => u.titulo?.text ?? u.rotulo.text), enfeites: s.inimigos.filter((u) => u.enfeite).length }; })()"""
NO_MAPA = "cena('Mapa').soltos.filter((s) => s.capitao).map((s) => [s.capitao.n ?? null, s.capitao.v, Math.round(s.x), Math.round(s.y)])"


def perder_na_tela(t):
    t.pg.evaluate(CAIR_CAP)
    t.pg.wait_for_timeout(700)
    t.pg.evaluate("acelerar(1); delete cena('Turnos').proximo; 0")  # a cena é reaproveitada: a próxima luta tem de andar
    t.clicar(640, 430)  # "Continuar"
    t.cena('Cidade')


def encostar_capitao(t, chave):
    t.pg.wait_for_timeout(300)
    t.pg.evaluate("(k) => { const m = cena('Mapa'), s = m.soltos.find((q) => q.i === k); m.trava = []; Object.assign(m.passeio, { x: s.x, y: s.y }); }", chave)
    t.cena('Turnos')
    t.pg.wait_for_timeout(250)


def capitao_jogo(p, pasta):
    """Do mapa: perde para um grupo, acha o capitão na volta (e depois de fechar), perde de novo, larga no meio, continua e vence."""
    t = tela_capitao(p, pasta)
    t.ir('Mapa')
    t.pg.wait_for_timeout(300)
    t.pg.evaluate("(() => { const m = cena('Mapa'), s = m.soltos.find((q) => q.i === 1); m.trava = []; Object.assign(m.passeio, { x: s.x, y: s.y }); })()")
    t.cena('Turnos')
    normal = t.pg.evaluate(VISTA_CAP)
    assert normal['capitao'] is None and normal['enfeites'] == 0, normal
    perder_na_tela(t)
    assert [c['v'] for c in t.dados()['capitaes']] == [1]
    t.pg.reload()  # fechar no mapa
    t.preparar()
    t.ir('Mapa')
    t.pg.wait_for_timeout(1200)
    achado = t.pg.evaluate(NO_MAPA)
    assert [a[:2] for a in achado] == [[1, 1]] and t.pg.evaluate("cena('Mapa').soltos.filter((s) => s.i === 1).length") == 1, achado
    t.foto('capitao-mapa-jogo')
    encostar_capitao(t, 1)
    um = t.pg.evaluate(VISTA_CAP)
    assert um['capitao'] == {'v': 1, 'n': 1} and um['grupo'][:2] == normal['grupo'][:2] and um['enfeites'] == len(um['grupo']), um
    assert all(abs(f - v * 1.5 ** 0.5) <= 1 for f, v in zip(um['vida'], normal['vida'])) and all(n in ('Capitão', 'Elite Superior') for n in um['nomes']), (um, normal)
    t.pg.reload()  # fechar no meio da luta
    t.preparar()
    t.clicar(640, 440)  # "Continuar" no título
    t.cena('Turnos')
    t.pg.wait_for_timeout(250)
    assert t.pg.evaluate(VISTA_CAP) == um
    perder_na_tela(t)
    assert [c['v'] for c in t.dados()['capitaes']] == [2]
    t.ir('Mapa')
    encostar_capitao(t, 1)
    dois = t.pg.evaluate(VISTA_CAP)
    assert dois['capitao'] == {'v': 2, 'n': 1} and all(abs(f - v * 2 ** 0.5) <= 1 for f, v in zip(dois['vida'], normal['vida'])), dois
    t.pg.evaluate(VENCER_CAP)
    t.cena('Resultado')
    d = t.dados()
    assert d['capitaes'] == [] and 'luta' not in d, d
    t.ir('Mapa')  # o grupo normal só volta depois dos 45 s
    assert t.pg.evaluate("cena('Mapa').soltos.filter((s) => s.i === 1).length") == 0
    t.fechar()


def capitao_emboscada(p, pasta):
    """A emboscada que vence espera no mapa; a revanche não é emboscada, fugir não muda nada, e o time que acorda na vila não fica preso."""
    t = tela_capitao(p, pasta, mapa=[392, 1150], xp=todos(6750))  # fortes: o time acorda com pouca vida
    emboscada(t, ['green-slime', 'blue-slime', 'green-slime', 'blue-slime'])
    perder_na_tela(t)
    c = t.dados()['capitaes']
    assert len(c) == 1 and c[0]['v'] == 1 and c[0]['id'] == 1 and t.dados()['mapa'] is None, c
    t.ir('Mapa')  # acorda na vila e volta: o mapa não abre já em luta
    t.pg.wait_for_timeout(1500)
    assert t.pg.evaluate("ativa('Mapa') && !cena('Mapa').saindo"), 'preso ao acordar'
    encostar_capitao(t, 'c1')
    v = t.pg.evaluate(VISTA_CAP)
    assert v['capitao'] == {'v': 1, 'id': 1} and v['emboscada'] is False and len(v['grupo']) == 4 and v['enfeites'] == 4, v
    t.pg.wait_for_function(MENU, timeout=15000)
    t.clicar(*B_FUGIR, 100)
    t.cena('Mapa')
    t.pg.wait_for_timeout(5500)  # passada a folga da fuga, parado em cima dele ainda não pega: é preciso sair de perto
    assert t.pg.evaluate("ativa('Mapa') && !cena('Mapa').saindo"), 'preso depois de fugir'
    assert t.dados()['capitaes'] == c and 'luta' not in t.dados(), t.dados()['capitaes']
    encostar_capitao(t, 'c1')
    t.pg.evaluate(VENCER_CAP)
    t.cena('Resultado')
    assert t.dados()['capitaes'] == []
    t.fechar()


ELITES_4 = ['slime-glacial', 'goblin-tormenta', 'guarda-sangrento', 'golem-incandescente']  # gelo, raio, sangue e fogo
# na luta não há coroa: só o nome, a aura e o brilho
COROAS = "cena('Turnos').children.list.filter((o) => o.texture?.key.startsWith('coroa-')).length"
# "Capitão" ou "Elite Superior" em cima de outro texto, ou fora da tela
TITULOS_RUINS = """(() => { const s = cena('Turnos'), v = s.cameras.main.worldView, out = [];
  const textos = s.todos.flatMap((u) => [u.rotulo, u.titulo, u.nv, u.aviso]).filter((o) => o?.visible);
  for (const u of s.inimigos.filter((q) => q.titulo?.visible)) {
    const a = u.titulo.getBounds();
    if (a.x < v.x || a.right > v.right) out.push([u.tex, 'fora']);
    for (const o of textos) { const b = o.getBounds(); if (o !== u.titulo && a.x < b.right - 4 && b.x + 4 < a.right && a.y < b.bottom - 6 && b.y + 6 < a.bottom) out.push([u.tex, o.text]); }
  }
  return out; })()"""
# capitães no mapa, para as fotos: os de 1, 2 e 3 vitórias nos grupos do mapa, e um Elite Superior de cada pedra
NO_MAPA_FOTOS = [{'n': 0, 'grupo': ['green-slime'], 'v': 1}, {'n': 2, 'grupo': ['blue-slime'], 'v': 2}, {'n': 3, 'grupo': ['green-slime', 'blue-slime'], 'v': 3},
                 *[{'id': i + 1, 'em': em, 'grupo': [e], 'v': 1} for i, (e, em) in enumerate(zip(ELITES_4, [[330, 1070], [480, 1190], [600, 960], [860, 1100]]))]]


def luta_capitao(t, grupo, v):
    t.pg.evaluate("() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); }")
    t.pg.wait_for_timeout(80)
    t.pg.evaluate("async ([g, v]) => { const d = await import('/js/dados.js'); jogo.scene.start('Turnos', { solta: d.lutaSolta(g, undefined, { capitao: { v, id: 99 } }) }); }", [grupo, v])
    t.cena('Turnos')
    t.pg.wait_for_function(MENU, timeout=12000)
    t.pg.wait_for_timeout(500)


def capitao_fotos(p, pasta, tam, lutas=('1', '2', '3', 'elites')):
    """As fotos: o mapa com todos e as lutas; na luta não há coroa, e o nome do capitão não passa em cima de outro."""
    t = tela_capitao(p, pasta, tam, capitaes=NO_MAPA_FOTOS, mapa=[590, 1110])
    t.ir('Mapa')
    t.pg.wait_for_timeout(1300)
    assert len(t.pg.evaluate(NO_MAPA)) == 7, t.pg.evaluate(NO_MAPA)
    t.foto(f'capitao-mapa-{tam}')
    grupos = {'1': (['green-slime', 'blue-slime', 'green-slime'], 1), '2': (['goblin-scout', 'hopper-goblin', 'goblin-scout'], 2),
              '3': (['skeleton-warrior', 'temple-guard', 'skeleton-warrior'], 3), 'elites': (ELITES_4, 3),
              'elite-3': (['golem-cinzas', 'stone-golem', 'moss-golem'], 2)}
    for nome in lutas:
        luta_capitao(t, *grupos[nome])
        t.foto(f'capitao-luta-{nome}-{tam}')
        r = [t.pg.evaluate(x) for x in (COROAS, NOMES_RUINS, TITULOS_RUINS)]
        assert r == [0, [], []], (nome, r)
    t.fechar()


QUADROS = "new Promise((ok) => { let n = 0; const t0 = performance.now(), f = () => { n++; performance.now() - t0 < 2000 ? requestAnimationFrame(f) : ok(Math.round(n / 2)); }; requestAnimationFrame(f); })"


def capitao_quadros(p, pasta):
    """Quadros por segundo no celular, com e sem aura; com "reduzir movimento" não há fagulhas e nada se mexe."""
    t = tela_capitao(p, pasta, '844', mapa=[590, 1110])
    t.ir('Mapa')
    t.pg.wait_for_timeout(800)
    sem = [t.pg.evaluate(QUADROS)]
    t.pg.evaluate("(c) => import('/js/progresso.js').then((m) => { m.jogo.capitaes = c; })", NO_MAPA_FOTOS)
    t.ir('Mapa')
    t.pg.wait_for_timeout(800)
    com = [t.pg.evaluate(QUADROS)]
    for v in (0, 3):
        luta_capitao(t, ELITES_4, v) if v else solta(t, ELITES_4)
        (com if v else sem).append(t.pg.evaluate(QUADROS))
    assert all(c >= s * 0.9 for c, s in zip(com, sem)), (sem, com)
    t.pg.emulate_media(reduced_motion='reduce')
    luta_capitao(t, ELITES_4, 3)
    PARADO = "cena('Turnos').inimigos.flatMap((u) => u.enfeite.map((o) => [o.type, Math.round(o.x), Math.round(o.y), o.alpha]))"
    a = t.pg.evaluate(PARADO)
    t.pg.wait_for_timeout(500)
    b = t.pg.evaluate(PARADO)
    assert not [x for x in a if x[0] == 'ParticleEmitter'] and [x for x in a if x[1:3]] and [x[1] for x in a] == [x[1] for x in b], (a[:6], b[:6])
    t.pg.evaluate("(() => { const s = cena('Turnos'), u = s.inimigos[0]; u.vivo = false; u.spr.setVisible(false); })()")
    t.pg.wait_for_timeout(200)
    assert not t.pg.evaluate("cena('Turnos').inimigos[0].enfeite.some((o) => o.visible)"), 'o enfeite ficou sem o monstro'
    t.fechar()
    return f'mapa {sem[0]} -> {com[0]}, luta de quatro {sem[1]} -> {com[1]} quadros/s (sem -> com)'


PARTES.update({'capitao-regras': capitao_regras, 'capitao-salvo': capitao_salvo, 'capitao-jogo': capitao_jogo, 'capitao-emboscada': capitao_emboscada,
               'capitao-fotos-1280': partial(capitao_fotos, tam='1280'), 'capitao-fotos-844': partial(capitao_fotos, tam='844'),
               'capitao-fotos-340': partial(capitao_fotos, tam='844x340', lutas=('elites', 'elite-3')), 'capitao-quadros': capitao_quadros})


PARTES.update({**{f'posto-luta-{f.__name__[11:].replace("_", "-")}': f for f in (posto_luta_ondas, posto_luta_forca, posto_luta_soldados, posto_luta_alvo, posto_luta_area, posto_luta_torre,
                                                               posto_luta_grupo, posto_luta_inteira, posto_luta_derrota, posto_luta_outras, posto_luta_recolher, posto_luta_sem_arte, posto_luta_retomar, posto_luta_casas)},
               'posto-luta-fotos-844': partial(posto_luta_fotos, larg=844, alt=390), 'posto-luta-fotos-667': partial(posto_luta_fotos, larg=667, alt=375)})


# ---- postos: a tela e o mapa ----
NO_LUGAR = {4: (783, 720), 5: (435, 670), 6: (783, 590), 7: (566, 555)}  # mapa.json


def salvo_tela(obras=None, madeira=0, torres=0, time=(), ataque=None, moedas=1000, junto_de=4, **k):
    """Etapa 10: os quatro lugares da floresta vencidos, o grupo ao lado do lugar `junto_de`."""
    x, y = NO_LUGAR[junto_de]
    postos = {'floresta': {'madeira': madeira, 'torres': torres, 'obras': {str(i): o for i, o in (obras or {}).items()}, 'time': list(time), 'lutas': 0,
                           'ataque': ataque and {'lugar': ataque, 'elite': 'goblin-tormenta'}}}
    return salvo(**{'versao': 6, 'liberados': GRUPO, 'etapa': 10, 'xp': todos(950), 'brasas': 1, 'torre': 'aberta', 'fim2Contado': True, 'mapa': [x + 90, y], 'mapaLargo': True,
                    'moedas': moedas, **({'postos': postos} if obras else {}), **k})


def obra(tipo, **k):
    return {'tipo': tipo, 'nivel': 1, **k}


def no_mapa_limpo(t):
    """O mapa sem grupos soltos nem baús, com a arte dos postos já na tela."""
    t.ir('Mapa')
    t.pg.wait_for_timeout(500)
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.soltos.forEach((s) => s.u.spr.setVisible(false)); m.soltos = []; m.baus = []; })()")


def chegou_arte(t):
    t.pg.wait_for_function("() => ['posto-serraria-1', 'posto-mirante-danificada', 'soldado-mago', 'recurso-madeira'].every((k) => jogo.textures.exists(k)) && !cena('Mapa').arteNova", timeout=9000)
    t.pg.wait_for_timeout(200)


def na_tela(p, pasta, progresso, arte=True, **ctx):
    t = Tela(p, pasta, progresso, **{'viewport': {'width': 844, 'height': 390}, 'has_touch': True, 'is_mobile': True, 'device_scale_factor': 2, **ctx})
    no_mapa_limpo(t)
    if arte:
        chegou_arte(t)
    return t


def dedo(t, x, y, ms=420):
    """Um toque no ponto (x, y) da tela do jogo."""
    bx, by, bw = t.pg.evaluate("(() => { const b = document.querySelector('canvas').getBoundingClientRect(); return [b.x, b.y, b.width]; })()")
    t.pg.touchscreen.tap(bx + x * bw / 1280, by + y * bw / 1280)
    t.pg.wait_for_timeout(ms)


def no_lugar(t, i, abre=True):
    """Toca no lugar `i` do mapa; com `abre`, espera a tela do posto."""
    x, y = t.pg.evaluate("(i) => { const m = cena('Mapa'), v = m.cameras.main.worldView, p = m.lugares[i]; return [p.x - v.x, p.y - v.y]; }", i)
    dedo(t, x, y)
    if abre:
        t.pg.wait_for_function("() => !!cena('Mapa').posto && !!cena('Mapa').camada", timeout=6000)
        t.pg.wait_for_timeout(420)  # a tela não aceita toque logo que muda


# Os botões da tela do posto, na ordem: os textos, onde está, se está ligado e a área de toque.
BOTOES = """(() => { const textos = (o) => (o.type === 'Text' ? [o.text] : (o.list ?? []).flatMap(textos));
  return (cena('Mapa').camada ?? []).filter((o) => o.ligar).map((b) => ({ t: textos(b).filter(Boolean), x: b.x, y: b.y, ligado: b.ligado,
    w: b.list[0].input.hitArea.width, h: b.list[0].input.hitArea.height })); })()"""
ESCRITO = """(() => { const textos = (o) => (o.type === 'Text' ? [o.text] : (o.list ?? []).flatMap(textos));
  return (cena('Mapa').camada ?? []).flatMap(textos).filter(Boolean); })()"""


def botoes(t):
    return t.pg.evaluate(BOTOES)


def achar(t, rotulo, n=0):
    lista = [b for b in botoes(t) if any(x == rotulo or x.startswith(rotulo + ' ') for x in b['t'])]
    assert len(lista) > n, (rotulo, n, [b['t'] for b in botoes(t)])
    return lista[n]


def apertar(t, rotulo, n=0):
    b = achar(t, rotulo, n)
    dedo(t, b['x'], b['y'])


def rotulos(t):
    return [b['t'][0] for b in botoes(t)]


def floresta_de(t):
    return t.dados()['postos']['floresta']


def fechada(t):
    assert t.pg.evaluate("[!!cena('Mapa').posto, !!cena('Mapa').camada]") == [False, False], 'a tela do posto abriu'


def passar_por(t, i):
    """O grupo atravessa o lugar andando, sem ter tocado nele."""
    x, y = NO_LUGAR[i]
    t.pg.evaluate("([x, y]) => { const m = cena('Mapa'); m.trava = []; m.rumo = null; acelerar(3); m.passeio.destino = { x: x - 90, y }; }", [x, y])
    t.pg.wait_for_function("(x) => cena('Mapa').passeio.x < x - 60 || !!cena('Mapa').camada || !ativa('Mapa')", arg=x, timeout=8000)
    t.pg.evaluate("acelerar(1)")
    t.pg.wait_for_timeout(200)


def posto_tela_construir(p, pasta):
    """Lugar vazio: passar andando não abre; o toque abre, só dá para construir o que o dinheiro e a madeira pagam, e fechada a tela não reabre."""
    t = na_tela(p, pasta, salvo_tela())
    passar_por(t, 4)
    fechada(t)
    assert t.pg.evaluate("[ativa('Mapa'), cena('Mapa').lugares[4].soToque, cena('Mapa').lugares[4].marcas.length]") == [True, True, 1]
    no_lugar(t, 4)
    assert [(b['t'][0], b['ligado']) for b in botoes(t)] == [('Voltar', True), ('Construir', True), ('Construir', False), ('Construir', False), ('Construir', False)], botoes(t)
    assert t.pg.evaluate(ESCRITO).count('Posto') == 1
    t.foto('posto-tela-vazio')
    apertar(t, 'Construir', 1)  # o apagado não faz nada
    assert 'postos' not in t.dados() and t.dados()['moedas'] == 1000
    apertar(t, 'Construir')
    d = t.dados()
    assert d['moedas'] == 625 and d['postos']['floresta']['obras']['4']['tipo'] == 'serraria', d
    assert 'Serraria' in t.pg.evaluate(ESCRITO) and t.pg.evaluate("[cena('Mapa').lugares[4].soToque, cena('Mapa').lugares[4].im.visible]") == [False, False]
    apertar(t, 'Voltar')
    t.pg.wait_for_timeout(900)
    fechada(t)
    no_lugar(t, 4)  # outro toque abre
    apertar(t, 'Voltar')
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.passeio.lider.spr.x = 783; m.passeio.lider.spr.y = 720; })()")
    t.pg.wait_for_timeout(600)
    fechada(t)  # parado em cima, depois de fechar
    t.fechar()
    t = na_tela(p, pasta, salvo_tela({4: obra('serraria')}))
    passar_por(t, 4)
    assert t.pg.evaluate("!!cena('Mapa').posto"), 'o lugar com obra abre encostando'
    t.fechar()


def posto_tela_passar(p, pasta):
    """Fora da Floresta também: o lugar vencido só abre com toque; a Vila, a Coveira, o de agora e o do fim de fase por contar abrem ao encostar."""
    ABREM = "cena('Mapa').lugares.filter((q) => q.i < 13 && !q.soToque).map((q) => q.i)"
    t = na_tela(p, pasta, salvo_tela(etapa=12))
    abrem = t.pg.evaluate(ABREM)
    assert abrem == [0, 10, 11, 12], ('o fim da fase 3 ainda se conta no 11', abrem)
    t.fechar()
    for i, toca, abre in ((8, False, False), (8, True, False), (10, False, True)):  # o 2 é posto dos Campos, e o 8, das Ruínas
        x, y = json.loads((JOGO / 'dados/mapa.json').read_text(encoding='utf-8'))['lugares'][i]
        t = na_tela(p, pasta, salvo_tela(etapa=12, fim3Contado=True, mapa=[x, y + 70]))
        assert t.pg.evaluate(ABREM) == [0, 10, 12]
        t.pg.evaluate("([i, toca]) => { const m = cena('Mapa'), l = m.lugares[i]; m.trava = []; m.rumo = toca ? l : null; m.passeio.destino = { x: l.x, y: l.y }; }", [i, toca])
        t.pg.wait_for_function("(i) => ativa('Vila') || !!cena('Mapa').posto || cena('Mapa').passeio.dist(cena('Mapa').lugares[i]) < 25", arg=i, timeout=8000)
        t.pg.wait_for_timeout(500)
        assert t.pg.evaluate("ativa('Vila')") == abre, (i, toca)
        assert t.pg.evaluate("!!cena('Mapa').posto") == (i == 8 and toca), 'o toque no posto abre a tela dele'
        t.fechar()


def posto_tela_duplo(p, pasta):
    """Toque duplo: o segundo toque não compra o que apareceu debaixo do dedo, nem o mesmo outra vez. E casas adulteradas não derrubam o salvo."""
    casos = ((salvo_tela({5: obra('serraria')}, madeira=500, moedas=3000), None, 'Construir', 2, lambda f: f['obras']['4']['tipo'] == 'acampamento' and f['torres'] == 0),
             (salvo_tela({4: obra('mirante', danificada=True)}, madeira=500, moedas=3000), None, 'Consertar', 0, lambda f: f['obras']['4']['nivel'] == 1 and not f['obras']['4'].get('danificada')),
             (salvo_tela({4: obra('mirante', nivel=2)}, madeira=500, moedas=3000), None, 'Torre de arco', 0, lambda f: f['torres'] == 1),
             (salvo_tela({4: obra('quartel')}, madeira=500, moedas=3000), 'Soldados', 'Guerreiro', 0, lambda f: len(f['time']) == 1))
    for progresso, antes, rotulo, n, certo in casos:
        t = na_tela(p, pasta, progresso)
        no_lugar(t, 4)
        t.pg.wait_for_timeout(400)
        if antes:
            apertar(t, antes)
        b = achar(t, rotulo, n)
        dedo(t, b['x'], b['y'], 120)
        dedo(t, b['x'], b['y'], 400)
        assert certo(floresta_de(t)), (rotulo, floresta_de(t))
        t.fechar()
    t = Tela(p, pasta, salvo_tela({4: obra('serraria')}, torres=1, ataque=4))
    r = t.pg.evaluate("""import('/js/progresso.js').then((m) => { const base = JSON.parse(JSON.stringify(m.jogo));
      return [[{ toString: 1, valueOf: 1 }], 'x', [[1, 5], [1, 5]]].map((casas) => !!m.lerArquivo(JSON.stringify({ ...base, luta: { defesa: 'floresta', casas, vida: {}, mp: {}, pocoes: {} } }))); })""")
    assert r == [True, True, True], r
    t.fechar()


def posto_tela_melhorar(p, pasta):
    """Melhorar, erguer as duas torres e trocar de obra, cada um com o seu preço."""
    t = na_tela(p, pasta, salvo_tela({4: obra('serraria'), 5: obra('quartel')}, madeira=300, moedas=3000))
    no_lugar(t, 4)
    assert rotulos(t) == ['Voltar', 'Recolher', 'Melhorar', 'Trocar', 'Torre de arco 0/2'], rotulos(t)
    t.foto('posto-tela-serraria')
    apertar(t, 'Melhorar')
    assert [floresta_de(t)['obras']['4']['nivel'], floresta_de(t)['madeira'], t.dados()['moedas']] == [2, 225, 2500]
    assert 'Melhorar' not in rotulos(t)
    apertar(t, 'Torre de arco')
    apertar(t, 'Torre de arco')
    assert [floresta_de(t)['torres'], floresta_de(t)['madeira'], t.dados()['moedas']] == [2, 175, 2200]
    assert not achar(t, 'Torre de arco')['ligado'] and 'Torre de arco 2/2' in rotulos(t)
    apertar(t, 'Trocar')
    assert t.pg.evaluate(ESCRITO).count('Trocar') == 5
    ligados = [b['ligado'] for b in botoes(t)[1:]]
    assert ligados == [False, False, True, True], ('a serraria e o quartel a região já tem', ligados)
    t.foto('posto-tela-trocar')
    apertar(t, 'Voltar')
    assert 'Serraria' in t.pg.evaluate(ESCRITO)
    apertar(t, 'Trocar')
    apertar(t, 'Trocar', 3)  # mirante: 300 e 40
    assert [floresta_de(t)['obras']['4'], floresta_de(t)['madeira'], t.dados()['moedas']] == [{'tipo': 'mirante', 'nivel': 1}, 135, 1900]
    t.foto('posto-tela-mirante')
    t.fechar()


def posto_tela_recolher(p, pasta):
    """Recolher a madeira uma vez só, e descansar no acampamento pronto."""
    t = na_tela(p, pasta, salvo_tela({4: obra('serraria', junto=20), 5: obra('acampamento', lutas=5)}, vida={'warrior': 3}))
    assert t.pg.evaluate("[4, 5].map((i) => cena('Mapa').lugares[i].marcas.some((o) => o.type === 'Arc'))") == [True, True], 'o ponto do que está pronto'
    no_lugar(t, 4)
    assert achar(t, 'Recolher')['ligado']
    apertar(t, 'Recolher')
    assert floresta_de(t)['madeira'] == 20 and not achar(t, 'Recolher')['ligado']
    apertar(t, 'Recolher')
    assert floresta_de(t)['madeira'] == 20
    apertar(t, 'Voltar')
    assert t.pg.evaluate("cena('Mapa').lugares[4].marcas.some((o) => o.type === 'Arc')") is False
    no_mapa_limpo(t)
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.passeio.lider.spr.setPosition(525, 670); })()")
    t.pg.wait_for_timeout(600)
    no_lugar(t, 5)
    assert rotulos(t) == ['Voltar', 'Descansar', 'Melhorar', 'Trocar', 'Torre de arco 0/2'] and achar(t, 'Descansar')['ligado']
    t.foto('posto-tela-acampamento')
    apertar(t, 'Descansar')
    assert t.dados()['vida'] == {} and floresta_de(t)['obras']['5']['lutas'] == 0 and not achar(t, 'Descansar')['ligado']
    t.fechar()


def posto_tela_soldados(p, pasta):
    """Contratar até encher as vagas, ver o caído e chamá-lo de volta."""
    t = na_tela(p, pasta, salvo_tela({4: obra('quartel')}, moedas=1000))
    no_lugar(t, 4)
    assert rotulos(t) == ['Voltar', 'Soldados', 'Melhorar', 'Trocar', 'Torre de arco 0/2']
    t.foto('posto-tela-quartel')
    apertar(t, 'Soldados')
    apertar(t, 'Guerreiro')
    apertar(t, 'Mago')
    assert floresta_de(t)['time'] == [{'tipo': 'guerreiro', 'dePe': True}, {'tipo': 'mago', 'dePe': True}] and t.dados()['moedas'] == 500
    assert not any(b['ligado'] for b in botoes(t)[1:]) and '2/2' in t.pg.evaluate(ESCRITO), 'sem vaga'
    apertar(t, 'Anão')
    assert len(floresta_de(t)['time']) == 2
    t.foto('posto-tela-soldados')
    t.fechar()
    time = [{'tipo': 'guerreiro', 'dePe': False, 'lutas': 0}, {'tipo': 'arqueiro', 'dePe': True}, {'tipo': 'anao', 'dePe': False, 'lutas': 2}]
    t = na_tela(p, pasta, salvo_tela({4: obra('quartel', nivel=2)}, time=time, moedas=40))
    no_lugar(t, 4)
    apertar(t, 'Soldados')
    assert rotulos(t).count('Chamar de volta') == 2
    t.foto('posto-tela-caidos')
    apertar(t, 'Chamar de volta', 1)
    assert [s['dePe'] for s in floresta_de(t)['time']] == [False, True, True] and t.dados()['moedas'] == 15
    assert rotulos(t).count('Chamar de volta') == 1 and not achar(t, 'Chamar de volta')['ligado'], 'faltam moedas'
    apertar(t, 'Chamar de volta')
    assert t.dados()['moedas'] == 15
    apertar(t, 'Voltar')
    assert rotulos(t)[1] == 'Soldados'
    t.fechar()


def posto_tela_consertar(p, pasta):
    """Danificada: só consertar e recolher; consertada, voltam os botões."""
    t = na_tela(p, pasta, salvo_tela({4: obra('serraria', danificada=True, junto=10)}, madeira=30, moedas=500))
    assert t.pg.evaluate("cena('Mapa').lugares[4].marcas.some((o) => o.texture?.key === 'posto-serraria-danificada')")
    no_lugar(t, 4)
    assert rotulos(t) == ['Voltar', 'Consertar', 'Recolher'], rotulos(t)
    t.foto('posto-tela-danificada')
    apertar(t, 'Consertar')
    assert 'danificada' not in floresta_de(t)['obras']['4'] and [floresta_de(t)['madeira'], t.dados()['moedas']] == [5, 450]
    assert rotulos(t) == ['Voltar', 'Recolher', 'Melhorar', 'Trocar', 'Torre de arco 0/2']
    t.fechar()


def posto_tela_preco(p, pasta):
    """Sem moedas, tudo o que custa fica apagado e não faz nada."""
    for progresso, abrir in ((salvo_tela(moedas=0), None), (salvo_tela({4: obra('serraria', danificada=True)}, moedas=0), None),
                             (salvo_tela({4: obra('serraria')}, moedas=0), 'Trocar'), (salvo_tela({4: obra('quartel')}, moedas=0), 'Soldados')):
        t = na_tela(p, pasta, progresso)
        no_lugar(t, 4)
        if abrir:
            apertar(t, abrir)
        antes = t.dados()
        for b in botoes(t):
            if b['t'][0] not in ('Voltar', 'Trocar', 'Soldados'):
                assert not b['ligado'], (b['t'], 'sem moedas')
                dedo(t, b['x'], b['y'])
        assert t.dados() == antes
        t.fechar()


def posto_tela_defender(p, pasta):
    """Atacada: o lugar pisca, a tela só deixa defender e recolher; sem torre abre a luta, com torre escolhem-se as casas, que ficam ao continuar."""
    t = na_tela(p, pasta, salvo_tela({4: obra('serraria', junto=10)}, ataque=4))
    assert t.pg.evaluate("cena('Mapa').lugares[4].marcas.map((o) => o.type)") == ['Image', 'Triangle']
    no_lugar(t, 4)
    assert rotulos(t) == ['Voltar', 'Defender', 'Recolher'], rotulos(t)
    t.foto('posto-tela-atacada')
    apertar(t, 'Defender')
    t.cena('Tatico')
    t.pg.wait_for_function("() => cena('Tatico').obra && !cena('Tatico').ocupado", timeout=9000)
    assert t.pg.evaluate("cena('Tatico').vigias.length") == 0 and 'casas' not in t.dados()['luta']
    t.fechar()
    for torres, marcadas, toque, fica in ((2, [[1, 0], [1, 6]], (5, 5), [[1, 6], [5, 5]]), (1, [[1, 0]], (5, 1), [[5, 1]])):
        t = na_tela(p, pasta, salvo_tela({4: obra('serraria')}, torres=torres, ataque=4))
        no_lugar(t, 4)
        apertar(t, 'Defender')
        casas = "cena('Mapa').posto.casas"
        assert t.pg.evaluate(casas) == marcadas
        if torres == 2:
            t.foto('posto-tela-casas')
        casa = lambda c, r: (60 + 76 * (c + .5), 146 + 76 * (r + .5))
        dedo(t, *casa(*marcadas[0]))  # tocar na marcada não muda
        assert t.pg.evaluate(casas) == marcadas
        dedo(t, *casa(*toque))
        assert t.pg.evaluate(casas) == fica, t.pg.evaluate(casas)
        apertar(t, 'Defender')
        t.cena('Tatico')
        t.pg.wait_for_function("() => cena('Tatico').obra && !cena('Tatico').ocupado", timeout=9000)
        vigias = "cena('Tatico').vigias.map((v) => [v.c, v.r])"
        assert t.pg.evaluate(vigias) == fica and t.dados()['luta']['casas'] == fica, (t.pg.evaluate(vigias), t.dados()['luta'])
        t.pg.reload()
        t.preparar()
        t.clicar(422, 390 * 440 / 720)  # Continuar
        t.cena('Tatico')
        t.pg.wait_for_function("() => cena('Tatico').obra && !cena('Tatico').ocupado", timeout=9000)
        assert t.pg.evaluate(vigias) == fica, ('as casas de antes', t.pg.evaluate(vigias))
        t.fechar()
    # o que vier adulterado na foto não passa
    t = Tela(p, pasta, salvo_tela({4: obra('serraria')}, torres=1, ataque=4, luta={'defesa': 'floresta', 'casas': [[9, 9], [3, 0], [5, 5], [1, 0], '__proto__'], 'vida': {}, 'mp': {}, 'pocoes': {}}))
    assert t.pg.evaluate("import('/js/progresso.js').then((m) => m.jogo.luta.casas)") == [[5, 5]]
    t.fechar()


def posto_tela_lugar7(p, pasta):
    """O lugar 7 só vira posto depois de contado o fim da fase; e não se confunde com a cidade das Ruínas, logo acima."""
    t = na_tela(p, pasta, salvo_tela(etapa=8, fim2Contado=False, junto_de=7), arte=False)
    assert t.pg.evaluate("cena('Mapa').postos.map((q) => q.i)") == [4, 5, 6, 1, 2, 3]  # Floresta e, com o Vermelho vencido, os Campos
    no_lugar(t, 7, abre=False)
    t.cena('Vila', 9000)
    assert t.pg.evaluate("cena('Vila').n") == 7
    t.fechar()
    for larg, alt in ((844, 390), (667, 375)):
        t = na_tela(p, pasta, salvo_tela(etapa=8, junto_de=7), viewport={'width': larg, 'height': alt})
        no_lugar(t, 7)
        apertar(t, 'Voltar')
        # a borda de cima do lugar ainda é dele; a de baixo da cidade, dela
        x, y = t.pg.evaluate("(() => { const v = cena('Mapa').cameras.main.worldView; return [566 - v.x, 555 - v.y]; })()")
        dedo(t, x, y - 40)
        t.pg.wait_for_function("() => !!cena('Mapa').posto", timeout=6000)
        apertar(t, 'Voltar')
        dedo(t, x, y - 70)
        t.cena('Cidade', 9000)
        t.fechar()


def posto_tela_mapa(p, pasta):
    """Cada obra no seu lugar com o seu sinal; o vazio com a marca no chão; e quem não venceu a floresta vê o mapa de antes."""
    obras = {4: obra('serraria', junto=20), 5: obra('quartel', nivel=2), 6: obra('acampamento', danificada=True), 7: obra('mirante')}
    for larg, alt in ((844, 390), (667, 375)):
        for nome, progresso in (('obras', salvo_tela(obras, ataque=7, mapa=[610, 700])), ('vazios', salvo_tela({4: obra('mirante', nivel=2)}, mapa=[610, 700]))):
            t = na_tela(p, pasta, progresso, viewport={'width': larg, 'height': alt})
            t.pg.wait_for_timeout(300)
            t.foto(f'posto-tela-mapa-{nome}-{larg}')
            t.fechar()
    t = na_tela(p, pasta, salvo_tela(obras, ataque=7))
    tem = t.pg.evaluate("cena('Mapa').postos.map((q) => [q.i, q.marcas.map((o) => o.texture?.key.startsWith('posto') ? o.texture.key : o.type).join(), q.im.visible])")
    assert tem == [[4, 'posto-serraria-1,Arc', False], [5, 'posto-quartel-2', False], [6, 'posto-acampamento-danificada', False], [7, 'posto-mirante-1,Triangle', False],
                   [1, 'Graphics', True], [2, 'Graphics', True], [3, 'Graphics', True]], tem  # os Campos, ainda vazios
    t.fechar()
    t = Tela(p, pasta, salvo_tela(etapa=3, junto_de=4))
    no_mapa_limpo(t)
    t.pg.wait_for_timeout(600)
    assert t.pg.evaluate("[cena('Mapa').postos.length, jogo.textures.exists('posto-serraria-1'), performance.getEntriesByType('resource').some((r) => /img\\/(postos|soldados)/.test(r.name))]") == [0, False, False]
    t.fechar()


def posto_tela_arte(p, pasta):
    """Arte atrasada ou que não vem: o lugar continua desenhado, a tela abre e os atos valem; chegando, entra no lugar."""
    atrasada = f'/img/postos/serraria-1.webp?v={re.search(r"VERSAO = '([\d.]+)'", (JOGO / 'js/versao.js').read_text())[1]}'
    t = Tela(p, pasta, salvo_tela({4: obra('serraria')}))
    try:
        Mudo.lento = atrasada
        no_mapa_limpo(t)
        assert t.pg.evaluate("[cena('Mapa').lugares[4].im.visible, jogo.textures.exists('posto-serraria-1')]") == [True, False]
        t.pg.wait_for_function("() => jogo.textures.exists('posto-serraria-1') && !cena('Mapa').lugares[4].im.visible", timeout=9000)
    finally:
        Mudo.lento = None
    t.fechar()
    t = Tela(p, pasta, salvo_tela({4: obra('quartel')}))
    try:
        Mudo.derrubar = '/img/postos/'
        t.pg.route(re.compile(r'/img/(soldados|itens/recurso)'), lambda r: r.abort())
        no_mapa_limpo(t)
        t.pg.wait_for_timeout(600)
        assert t.pg.evaluate("[cena('Mapa').lugares[4].im.visible, jogo.textures.exists('posto-quartel-1')]") == [True, False]
        t.pg.evaluate("(() => { const m = cena('Mapa'); m.abrirPosto(m.lugares[4]); })()")
        t.pg.wait_for_timeout(420)
        t.clicar(*t.pg.evaluate("(() => { const b = cena('Mapa').camada.filter((o) => o.ligar)[1]; return [b.x, b.y]; })()"))
        t.pg.wait_for_timeout(420)
        t.clicar(190, 562)
        assert floresta_de(t)['time'] == [{'tipo': 'guerreiro', 'dePe': True}]
        t.foto('posto-tela-sem-arte')
        assert t.erros
    finally:
        Mudo.derrubar = None
    t.pg.unroute(re.compile(r'/img/(soldados|itens/recurso)'))
    t.erros.clear()  # as derrubadas de propósito
    no_mapa_limpo(t)
    chegou_arte(t)
    assert t.pg.evaluate("cena('Mapa').lugares[4].im.visible") is False
    t.fechar()


def posto_tela_toque(p, pasta, larg, alt):
    """Nas duas telas de celular deitado: todo alvo tem 44 px ou mais, um não cobre o outro, e nada passa da borda. Fotos de cada estado."""
    time = [{'tipo': 'guerreiro', 'dePe': False, 'lutas': 0}, {'tipo': 'arqueiro', 'dePe': True}, {'tipo': 'anao', 'dePe': True}]
    estados = (('vazio', salvo_tela(madeira=80), ()), ('serraria', salvo_tela({4: obra('serraria', junto=30)}, madeira=80, torres=1), ()),
               ('trocar', salvo_tela({4: obra('serraria'), 5: obra('quartel')}, madeira=80), ('Trocar',)),
               ('quartel', salvo_tela({4: obra('quartel', nivel=2)}, madeira=999, moedas=999999), ()),
               ('soldados', salvo_tela({4: obra('quartel', nivel=2)}, time=time), ('Soldados',)), ('soldados-2', salvo_tela({4: obra('quartel')}), ('Soldados',)),
               ('acampamento', salvo_tela({4: obra('acampamento', nivel=2)}), ()), ('mirante', salvo_tela({4: obra('mirante')}, moedas=9000, madeira=200), ()),
               ('atacada', salvo_tela({4: obra('mirante', junto=0)}, ataque=4), ()), ('danificada', salvo_tela({4: obra('serraria', danificada=True, junto=10)}), ()),
               ('casas', salvo_tela({4: obra('quartel')}, torres=2, ataque=4), ('Defender',)))
    escala = min(larg / 1280, alt / 720)
    for nome, progresso, toques in estados:
        t = na_tela(p, pasta, progresso, viewport={'width': larg, 'height': alt})
        no_lugar(t, 4)
        for rotulo in toques:
            apertar(t, rotulo)
        alvos = [(b['x'], b['y'], b['w'], b['h'], b['t']) for b in botoes(t)]
        alvos += [(x, y, w, h, 'casa') for x, y, w, h in t.pg.evaluate("cena('Mapa').camada.filter((o) => o.type === 'Zone').map((z) => [z.x, z.y, z.width, z.height])")]
        for i, (x, y, w, h, t_) in enumerate(alvos):
            assert min(w, h) * escala >= 44, (nome, larg, t_, w * escala, h * escala)
            assert x - w / 2 >= 0 and x + w / 2 <= 1280 and y - h / 2 >= 0 and y + h / 2 <= 720, (nome, t_, x, y, w, h)
            for x2, y2, w2, h2, t2 in alvos[i + 1:]:
                assert abs(x - x2) * 2 >= w + w2 - 1 or abs(y - y2) * 2 >= h + h2 - 1, (nome, 'alvos sobrepostos', t_, t2)
        # nenhum texto da tela passa da borda do painel
        fora = t.pg.evaluate("""(() => { const r = []; const ver = (o) => { if (o.type === 'Text' && o.text) { const b = o.getBounds(); if (b.left < 40 || b.right > 1240 || b.top < 30 || b.bottom > 690) r.push(o.text); } (o.list ?? []).forEach(ver); };
          cena('Mapa').camada.forEach(ver); return r; })()""")
        assert not fora, (nome, fora)
        t.foto(f'posto-tela-{larg}-{nome}')
        t.fechar()


PARTES.update({**{f'posto-tela-{f.__name__[11:]}': f for f in (posto_tela_construir, posto_tela_melhorar, posto_tela_recolher, posto_tela_soldados, posto_tela_consertar,
                                                             posto_tela_preco, posto_tela_defender, posto_tela_lugar7, posto_tela_mapa, posto_tela_passar, posto_tela_duplo, posto_tela_arte)},
               'posto-tela-toque-844': partial(posto_tela_toque, larg=844, alt=390), 'posto-tela-toque-667': partial(posto_tela_toque, larg=667, alt=375)})


def emendas(p, pasta):
    "O que a arte não tem e o jogo completa: o ombro do Anão na defesa sem escudo e a coxa do Ladino ao andar, na cor do pano e não na do couro."
    t = Tela(p, pasta, salvo(etapa=3))
    t.pg.evaluate("""async () => { const { jogo: j } = await import('/js/progresso.js'), { ITENS } = await import('/js/itens.js'), { vestir } = await import('/js/vestido.js');
      for (const [c, arma, apoio] of [['dwarf', 'martelo-entalhado'], ['rogue', 'arco-negro', 'adaga-aco']]) {
        j.veste[c] = { arma: { id: arma, r: 'comum' }, ...(apoio && { apoio: { id: apoio, r: 'comum' } }) };
        for (const l of ['cabeca', 'corpo', 'maos', 'pernas', 'pes']) if (ITENS[`${c}-${l}-10`]) j.veste[c][l] = { id: `${c}-${l}-10`, r: 'comum' };
        await vestir(window.jogo, c);
      } }""")
    cor = lambda quadro, x, y: t.pg.evaluate("""([k, x, y]) => { const c = jogo.textures.get(k).getSourceImage();
      return [...c.getContext('2d').getImageData(c.width / 2 + x, c.height + y, 1, 1).data]; }""", [quadro, x, y])
    for quadro, x, y in (('dwarf-defend-1', 33, -127), ('dwarf-defend-2', 23, -126)):
        assert cor(quadro, x, y)[3] > 240, (quadro, 'sem a ombreira')
    for quadro, x, y in (('rogue-passo-2', -2, -56), ('rogue-passo-2', -2, -62), ('rogue-passo-3', -2, -56), ('rogue-passo-3', -2, -62)):
        r, _, b, a = cor(quadro, x, y)
        assert a > 240 and r - b < 14, (quadro, 'a coxa ficou da cor do couro', r, b)
    t.fechar()


def andar_passo(p, pasta):
    """O andar de 12 quadros dos sete heróis: o quadro segue a distância andada, parar volta ao parado e trocar de roupa refaz os quadros."""
    t = Tela(p, pasta, salvo(etapa=3))
    t.ir('Vila')
    seis = ('warrior', 'mage', 'rogue', 'dwarf', 'priestess', 'necromancer', 'paladin')
    quantos = t.pg.evaluate("(cs) => cs.map((c) => jogo.anims.get(c + '-walk').frames.length)", list(seis))
    assert quantos == [12] * 7, quantos
    for i, cls in enumerate(seis):
        x = 300 + 90 * i
        r = t.pg.evaluate("""async ([cls, x]) => {
          const { criarHeroi } = await import('/js/combate.js'), { ciclo, PASSOS } = await import('/js/passo.js');
          const s = cena('Vila'), u = criarHeroi(s, cls, x, 500, 125), spr = u.spr;
          const um = () => new Promise((ok) => s.events.once('postupdate', () => setTimeout(ok, 0)));
          const quadro = () => { const q = spr.texture.key.split('-passo-')[1]; return q.startsWith('vira') ? q : Number(q); };
          const passo = ciclo(cls) / PASSOS * Math.abs(spr.scaleX); // px de tela por quadro
          spr.play(cls + '-walk'); await um(); await um();
          const vistos = [quadro()];
          await new Promise((ok) => setTimeout(ok, 300));
          const parado_no_lugar = quadro();
          for (let i = 0; i < 12; i++) { spr.x += passo; await um(); vistos.push(quadro()); }
          spr.x += passo * 3; await um();
          const salto = quadro();
          spr.play(cls + '-idle'); await um();
          const parando = spr.texture.key;
          await new Promise((ok) => setTimeout(ok, 500));
          const depois = spr.texture.key;
          spr.destroy();
          return { vistos, parado_no_lugar, salto, parando, depois };
        }""", [cls, x])
        v = r['vistos']
        assert r['parado_no_lugar'] == v[0], (cls, 'o quadro andou sem o herói sair do lugar', r)
        # o trote: sai do parado em três quadros de passagem, e o ciclo segue deles
        assert v[:3] == ['vira-1', 'vira-2', 'vira-3'] and r['parando'] == f'{cls}-passo-vira-3', (cls, r)
        assert v[3:] == [(2 + i) % 12 for i in range(3, 13)], (cls, v)
        assert r['salto'] == (2 + 15) % 12, (cls, r)
        assert r['depois'].startswith(f'{cls}-idle-1-parado-'), (cls, r['depois'])
    # andando pela vila de verdade, o líder passa pelos quadros e volta a parar
    t.pg.evaluate("(() => { const q = cena('Vila').passeio; q.destino = { x: q.x + 150, y: q.y }; })()")
    t.pg.wait_for_function("() => cena('Vila').passeio.lider.spr.texture.key.startsWith('warrior-passo-')", timeout=4000)
    t.foto('andar-passo-vila')
    t.pg.wait_for_function("() => !cena('Vila').passeio.andando && cena('Vila').passeio.lider.spr.texture.key.startsWith('warrior-idle-1-parado-')", timeout=8000)
    # no mapa o herói é pequeno: o ciclo tem um mínimo em px de tela, para a cadência não passar de 2,5 por segundo
    t.ir('Mapa')
    q = t.pg.evaluate("""async () => {
      const { criarHeroi } = await import('/js/combate.js'), { CICLO_NO_MAPA, PASSOS } = await import('/js/passo.js');
      const s = cena('Mapa'), u = criarHeroi(s, 'priestess', 300, 300, 66), spr = u.spr;
      const um = () => new Promise((ok) => s.events.once('postupdate', () => setTimeout(ok, 0)));
      const quadro = () => Number(spr.texture.key.split('-passo-')[1]);
      spr.play('priestess-walk'); await um(); await um();
      for (let i = 0; i < 3; i++) { spr.x += CICLO_NO_MAPA / PASSOS; await um(); } // os três quadros de passagem
      const v = [quadro()];
      for (let i = 0; i < 4; i++) { spr.x += CICLO_NO_MAPA / PASSOS; await um(); v.push(quadro()); }
      spr.destroy();
      return { v, ciclo: CICLO_NO_MAPA, vel: s.passeio.vel * 1000 };
    }""")
    assert q['v'] == [(q['v'][0] + i) % 12 for i in range(5)], q
    assert q['vel'] * 1.15 / q['ciclo'] <= 2.5, q
    FOTOS = "(c) => [0, 3, 6, 9].map((i) => jogo.textures.get(c + '-passo-' + i).getSourceImage().toDataURL())"
    for cls in seis:
        veste = {'corpo': f'{cls}-corpo-5'}
        antes = t.pg.evaluate(FOTOS, cls)
        assert len(set(antes)) == 4, (cls, 'quadros repetidos')
        t.pg.evaluate("""async ([cls, veste]) => { const { jogo: j } = await import('/js/progresso.js'), V = await import('/js/vestido.js');
          for (const [l, id] of Object.entries(veste)) j.veste[cls][l] = { id, r: 'comum' }; await V.vestir(window.jogo, cls); }""", [cls, veste])
        assert all(a != d for a, d in zip(antes, t.pg.evaluate(FOTOS, cls))), (cls, 'a roupa nova não refez os quadros')
    t.fechar()


def andar_golpe(p, pasta):
    """Andar e, sem pausa, golpear, defender, apanhar ou cair, como nos turnos: o desfazer do trote não passa por cima da pose nova."""
    falhas = []
    # em duas janelas: numa só, a bateria passa dos 30 s e o Chrome fecha a página
    for herois in (('warrior', 'paladin', 'dwarf', 'rogue'), ('mage', 'priestess', 'necromancer')):
        t = Tela(p, pasta, salvo(etapa=3))
        t.ir('Vila')
        casos = [(c, 'golpe') for c in herois] + [('rogue', 'adaga')] * ('rogue' in herois) + [(c, a) for c in herois for a in ('defesa', 'dano', 'queda')]
        for cls, acao in casos:
            r = t.pg.evaluate("""async ([cls, acao]) => {
              const { criarHeroi, golpear, adagar, ferir } = await import('/js/combate.js');
              const s = cena('Vila'), h = criarHeroi(s, cls, 500, 500, 125), spr = h.spr;
              const u = Object.assign(h, { vivo: true, vida: 100, max: 100, heroi: true });
              const alvo = { spr: { x: 700, y: 500 }, alt: 100, tex: 'slime' }, vistos = [];
              const um = () => new Promise((ok) => s.events.once('postupdate', () => setTimeout(ok, 0)));
              const ver = () => vistos.push(spr.texture.key);
              spr.play(cls + '-walk'); await um(); await um();
              await new Promise((ok) => s.tweens.add({ targets: spr, x: 640, duration: 420, ease: 'Sine.easeInOut', onComplete: ok }));
              spr.play(cls + '-idle'); // daqui em diante é o que turnos.js faz logo depois de caminhar
              let fim;
              if (acao === 'golpe') fim = golpear(s, u, [alvo], async () => {}, { dx: 30, dy: 0 });
              else if (acao === 'adaga') fim = adagar(s, u, alvo, async () => {}, { dx: 30, dy: 0 });
              else if (acao === 'defesa') spr.play(cls + '-defend');
              else if (acao === 'dano') { await um(); fim = ferir(s, u, 1); }
              else fim = ferir(s, u, 1e6);
              s.events.on('postupdate', ver);
              if (acao === 'golpe' || acao === 'adaga') {
                let acabou = false; fim.then(() => { acabou = true; s.events.off('postupdate', ver); });
                while (!acabou) await um();
              } else await new Promise((ok) => setTimeout(ok, 450));
              s.events.off('postupdate', ver);
              const no_fim = spr.texture.key;
              spr.destroy();
              return { vistos, no_fim };
            }""", [cls, acao])
            v = r['vistos']
            # o último quadro do golpe já pode ser o parado, quando a pose acaba
            while v and '-idle-' in v[-1] and acao in ('golpe', 'adaga'):
                v = v[:-1]
            if acao == 'golpe':
                ruins = [k for k in v if not k.startswith(f'{cls}-golpe-')]
            elif acao == 'adaga':
                ruins = [k for k in v if not k.startswith('rogue-defend-')]
            elif acao == 'defesa':
                ruins = [k for k in v if not k.startswith(f'{cls}-defend')]
            elif acao == 'queda':
                ruins = [k for k in v if '-passo-' in k]
            else:  # quem só apanha termina o trote e volta a respirar
                ruins = [r['no_fim']] if '-idle-' not in r['no_fim'] else []
            if ruins or not v:
                falhas.append((cls, acao, ruins[:4], len(ruins)))
        t.fechar()
    assert not falhas, falhas


# ---- postos: a ronda dos soldados no mapa (ronda.js) ----
TIME_DE_PE = [{'tipo': t, 'dePe': True} for t in ('guerreiro', 'arqueiro', 'anao', 'mago')]
# Para os saltos dos slimes (a briga espera o pulo acabar) e oferece: o relógio adiantado, a ronda sem esperar quadro e o ataque a um grupo.
RONDA_AJUDA = """async () => {
  const real = Date.now; window.adiante = 0; Date.now = () => real() + window.adiante;
  const m = cena('Mapa'); m.soltos.forEach((s) => { s.fora = true; });
  window.sorte = (await import('/js/sorte.js')).trocarSorte;
  window.andar = (ms) => { for (let k = 0; k < ms / 50; k++) cena('Mapa').andarEsquadrao(50); };
  m.procurarBriga = () => {}; // só briga quem o teste mandar
  m.largarBriga(); // com a máquina lenta, uma já podia ter começado, com o sorteio de verdade
  window.atacar = (i) => { const m = cena('Mapa'), t = m.tropas.floresta, s = m.soltos.find((q) => q.i === i); s.fora = true; t.x = s.x - 85; t.y = s.y; t.ignora = null;
    for (const q of t.soldados) Object.assign(q, { x: t.x, y: t.y }); t.alvo = null; t.rota = []; delete m.procurarBriga; m.andarEsquadrao(50); m.procurarBriga = () => {}; return t.briga?.s === s; };
}"""
BRIGA = "(() => { const b = cena('Mapa').tropas?.floresta?.briga; return b ? [b.dados.n, Math.round(b.dados.t), b.dados.venceu] : null; })()"
NO_CHAO = "cena('Mapa').soltos.filter((s) => s.regiao === 'floresta').map((s) => s.i).sort((a, b) => a - b)"


def ronda_salvo(obras=None, time=TIME_DE_PE, **k):
    """Os quatro heróis no lugar 5, longe dos grupos da Floresta que o esquadrão vê do Quartel (lugar 4)."""
    return salvo_tela(obras or {4: obra('quartel', nivel=2)}, time=time, **{'junto_de': 5, **k})


def na_ronda(p, pasta, progresso=None, **ctx):
    t = Tela(p, pasta, progresso or ronda_salvo(), **ctx)
    t.ir('Mapa')
    chegou_arte(t)
    t.pg.evaluate(RONDA_AJUDA)
    t.pg.wait_for_timeout(700)
    return t


def posto_ronda_chance(p, pasta):
    """Forças iguais, vantagem, desvantagem, os limites de 10% e 95% e o golpe que é fraqueza."""
    t = Tela(p, pasta)
    r = t.pg.evaluate("""import('/js/postos.js').then((m) => { const c = (s, g) => Math.round(m.chanceDaRonda(s, g) * 1000) / 1000, nada = [];
      return [c(['guerreiro', 'anao'], [nada, nada]), c(['guerreiro', 'anao', 'mago'], [nada, nada]), c(['guerreiro'], [nada, nada]), c(['guerreiro'], [nada, nada, nada]),
        c(['guerreiro'], [nada, nada, nada, nada, nada]), c(['guerreiro', 'anao', 'mago', 'arqueiro'], [nada]), c(['guerreiro'], [['corte'], nada]), c(['mago'], [['corte'], nada]),
        m.brigaDaRonda(['mago'], [nada], () => 0.79), m.brigaDaRonda(['mago'], [nada], () => 0.81), [1, 4, 5].map(m.limiteDaRonda)]; })""")
    assert r == [0.8, 0.95, 0.55, 0.3, 0.1, 0.95, 0.675, 0.55, True, False, [0, 2, 2]], r
    t.fechar()


def posto_ronda_anda(p, pasta):
    """O esquadrão começa no Quartel, passa de obra em obra pelo chão livre, sem um cobrir o outro, do tamanho dos heróis; com uma obra, ronda em volta."""
    for obras, quantas in (({4: obra('quartel', nivel=2), 5: obra('serraria'), 6: obra('mirante'), 7: obra('acampamento')}, 3), ({6: obra('quartel', nivel=2)}, 1)):
        t = na_ronda(p, pasta, ronda_salvo(obras))
        # as vagas na briga, com cada grupo e dos dois lados: no chão, separadas e fora da parede das obras
        b = t.pg.evaluate("""() => { const m = cena('Mapa'); return m.soltos.filter((s) => s.regiao === 'floresta').flatMap((s) => [1, -1].map((lado) => { const v = m.vagasNaBriga(s, lado, 4);
          return { n: s.i, lado, junto: Math.min(...v.flatMap((a, i) => v.slice(i + 1).map((c) => Math.hypot(a.x - c.x, a.y - c.y)))), parede: v.filter((a) => m.obraNaFrente(a.x, a.y)).length, fora: v.filter((a) => !m.livre(a.x, a.y)).length }; })); }""")
        assert b and all(v['parede'] == 0 for v in b), b
        assert all(v['junto'] >= 26 and v['fora'] == 0 for v in b), b
        r = t.pg.evaluate("""async (n) => { const P = await import('/js/progresso.js'), m = cena('Mapa'); m.soltos = []; let tr = m.tropas.floresta; const casa = m.lugares[n === 1 ? 6 : 4];
          const q = m.peDaObra(casa);
          m.tirarEsquadrao(); m.verEsquadrao(); tr = m.tropas.floresta; // o mapa recém-aberto
          const inicio = Math.hypot(m.tropas.floresta.x - q.x, m.tropas.floresta.y - q.y), visitadas = new Set(); let fora = 0, junto = 1e9, longe = 0, atras = 0;
          const naParede = (x, y) => [4, 5, 6, 7].filter((i) => i in m.lugares && P.postoDe('floresta').obras[i]).some((i) => Math.abs(x - m.lugares[i].x) < 56 && y > m.lugares[i].y - 58 && y < m.lugares[i].y + 44);
          for (let k = 0; k < 6000; k++) { m.andarEsquadrao(50);
            if (!m.livre(tr.x, tr.y)) fora++;
            for (const i of [4, 5, 6, 7]) { const q = m.peDaObra(m.lugares[i]); if (Math.hypot(tr.x - q.x, tr.y - q.y) < 8) visitadas.add(i); }
            longe = Math.max(longe, Math.hypot(tr.x - casa.x, tr.y - casa.y));
            if (tr.espera > 0 && tr.espera < 500) atras += tr.soldados.filter((a) => naParede(a.x, a.y)).length;
            if (tr.espera > 0 && tr.espera < 500) tr.soldados.forEach((a, i) => tr.soldados.slice(i + 1).forEach((b) => { junto = Math.min(junto, Math.hypot(a.x - b.x, a.y - b.y)); })); }
          return { inicio, visitadas: visitadas.size, fora, junto, longe, atras, n: tr.soldados.length, escalas: new Set(tr.soldados.map((s) => s.im.scaleY)).size, alt: tr.soldados[0].im.scaleY * 244 }; }""", quantas)
        assert r['n'] == 4 and r['inicio'] < 1 and r['fora'] == 0 and r['escalas'] == 1 and r['alt'] == 66, r
        if quantas > 1:
            assert r['visitadas'] >= 3, r
        else:
            assert 80 < r['longe'] < 200, r  # a estrada mais perto do lugar 6 passa a 188
        assert r['junto'] >= 24, ('soldados um sobre o outro', r)
        assert r['atras'] == 0, ('soldado em pé na parede de uma obra', r)
        t.fechar()


def posto_ronda_vitoria(p, pasta):
    """Venceu: o grupo some por 3 minutos, no mapa aberto e no reaberto, e volta; sem prêmio, sem contar para missão e sem gravar nada."""
    t = na_ronda(p, pasta)
    antes = t.dados()
    t.pg.evaluate("sorte(() => 0)")
    r = t.pg.evaluate(f"(() => {{ atacar(9); const dura = cena('Mapa').tropas?.floresta.briga.dados.dura; andar(4800); return [dura, {BRIGA}, {NO_CHAO}]; }})()")  # tudo num quadro só
    assert 5000 <= r[0] <= 7000 and r[1][0] == 9 and 9 in r[2], ('a briga dura de 5 a 7 s', r)
    t.pg.evaluate("andar(3000)")
    assert t.pg.evaluate(BRIGA) is None and t.pg.evaluate(NO_CHAO) == [7, 8, 10] and t.dados() == antes, (t.pg.evaluate(NO_CHAO), t.dados())
    no_mapa(t)
    assert t.pg.evaluate(NO_CHAO) == [7, 8, 10], 'reaberto o mapa, ainda fora'
    t.pg.evaluate("window.adiante = 170000; andar(100)")
    assert t.pg.evaluate(NO_CHAO) == [7, 8, 10]
    t.pg.evaluate("window.adiante = 181000; andar(100)")
    assert t.pg.evaluate(NO_CHAO) == [7, 8, 9, 10], 'passados os 3 minutos'
    t.pg.wait_for_timeout(900)  # o que voltou pula como os outros
    t.fechar()


def no_mapa(t):
    """Reabre o mapa sem perder o relógio do teste, com os grupos parados de novo."""
    t.ir('Mapa')
    chegou_arte(t)
    t.pg.evaluate("cena('Mapa').soltos.forEach((s) => { s.fora = true; })")
    t.pg.wait_for_timeout(700)


def posto_ronda_limite(p, pasta):
    """Nunca mais da metade dos grupos da Floresta fora: com dois, o terceiro fica em paz e é contornado. Capitão também não se ataca."""
    t = na_ronda(p, pasta)
    t.pg.evaluate("sorte(() => 0)")
    for i in (9, 10):
        assert t.pg.evaluate("(i) => atacar(i)", i)
        t.pg.evaluate("andar(7500)")
    assert t.pg.evaluate(NO_CHAO) == [7, 8] and t.pg.evaluate("cena('Mapa').limites.floresta") == 2
    assert not t.pg.evaluate("atacar(8)"), 'o terceiro'
    r = t.pg.evaluate("""(() => { const m = cena('Mapa'), tr = m.tropas.floresta, s = m.soltos.find((q) => q.i === 8); tr.alvo = null; tr.x = s.x + 160; tr.y = s.y; tr.rota = [{ x: s.x - 160, y: s.y }]; tr.espera = 0;
      let perto = 1e9; for (let k = 0; k < 120 && tr.rota.length; k++) { m.andarEsquadrao(50); perto = Math.min(perto, Math.hypot(tr.x - s.x, tr.y - s.y)); } return [Math.round(perto), !!tr.briga]; })()""")
    assert r[0] > 80 and not r[1], ('passa longe', r)
    t.pg.evaluate("window.adiante = 181000; andar(100)")
    t.pg.evaluate("cena('Mapa').soltos.forEach((s) => { s.fora = true; })")
    assert t.pg.evaluate("atacar(8)"), 'com os dois de volta, ataca'
    t.fechar()
    t = na_ronda(p, pasta, ronda_salvo(capitaes=[{'n': 9, 'grupo': ['hopper-goblin', 'goblin-scout'], 'v': 1}]))
    assert not t.pg.evaluate("atacar(9)"), 'capitão'
    assert not t.pg.evaluate("atacar(2)"), 'o slime da Vila, fora da Floresta'
    t.fechar()


def posto_ronda_derrota(p, pasta):
    """Perdeu: o time cai à vista e volta ao Quartel, o grupo fica, e a tela "Soldados" mostra "Chamar de volta"; chamado, ele ronda de novo."""
    t = na_ronda(p, pasta, viewport={'width': 844, 'height': 390}, has_touch=True, is_mobile=True)
    t.pg.evaluate("sorte(() => 0.999)")
    assert t.pg.evaluate("atacar(9)")
    t.pg.evaluate("andar(7100)")
    assert t.pg.evaluate("cena('Mapa').tropas?.floresta.soldados.map((s) => s.im.frame.name)") == [7, 7, 7, 7]
    assert [s['dePe'] for s in floresta_de(t)['time']] == [False] * 4 and 9 in t.pg.evaluate(NO_CHAO)
    t.pg.evaluate("andar(2500)")
    assert t.pg.evaluate("cena('Mapa').tropas?.floresta") is None
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.abrirPosto(m.lugares[4]); })()")
    t.pg.wait_for_timeout(420)
    apertar(t, 'Soldados')
    assert rotulos(t).count('Chamar de volta') == 4, rotulos(t)
    apertar(t, 'Chamar de volta')
    assert t.pg.evaluate("cena('Mapa').tropas?.floresta.soldados.map((s) => s.tipo)") == ['guerreiro']
    t.fechar()


def posto_ronda_sem(p, pasta):
    """Quartel atacado ou danificado, time caído ou sem Quartel: ninguém ronda. E o mapa de quem não tem Quartel é o de antes."""
    caidos = [{'tipo': 'guerreiro', 'dePe': False, 'lutas': 0}]
    for progresso in (ronda_salvo(ataque=4), ronda_salvo({4: obra('quartel', danificada=True)}), ronda_salvo(time=caidos), ronda_salvo({4: obra('serraria')}, time=[])):
        t = Tela(p, pasta, progresso)
        t.ir('Mapa')
        chegou_arte(t)
        t.pg.wait_for_timeout(300)
        assert t.pg.evaluate("[!!cena('Mapa').tropas?.floresta, cena('Mapa').children.list.filter((o) => o.texture?.key.startsWith('soldado')).length]") == [False, 0], progresso
        t.fechar()


def posto_ronda_entrar(p, pasta):
    """Tocar na briga leva o herói até ela: os monstros com 70% da vida e o mesmo prêmio; "Continuar" mantém, e fugindo os soldados deixam o grupo."""
    t = na_ronda(p, pasta, ronda_salvo(mapa=[960, 800]), viewport={'width': 844, 'height': 390}, has_touch=True, is_mobile=True)
    t.pg.evaluate("sorte(() => 0.5)")
    assert t.pg.evaluate("atacar(9)")
    t.pg.evaluate("cena('Mapa').tropas.floresta.briga.dados.dura = 60000")
    t.pg.wait_for_timeout(300)
    x, y = t.pg.evaluate("(() => { const m = cena('Mapa'), v = m.cameras.main.worldView, b = m.tropas.floresta.briga; return [b.x - 40 - v.x, b.y - 30 - v.y]; })()")
    dedo(t, x, y, 0)
    t.cena('Turnos')
    t.pg.wait_for_timeout(500)
    VIDA = "cena('Turnos').inimigos.map((u) => u.max)"
    feridos = t.pg.evaluate(VIDA)
    cheios = t.pg.evaluate("""import('/js/dados.js').then((m) => cena('Turnos').luta.inimigos.map((tipo) => m.INIMIGOS[tipo].vida))""")
    assert all(abs(f - c * 0.7) <= 1 for f, c in zip(feridos, cheios)), (feridos, cheios)
    xp = t.pg.evaluate("import('/js/dados.js').then((m) => [cena('Turnos').luta.xp, m.lutaSolta(cena('Turnos').luta.inimigos, 'floresta').xp])")
    assert xp[0] == xp[1] and t.dados()['luta']['solta']['feridos'] is True, (xp, t.dados()['luta'])
    t.foto('posto-ronda-feridos')
    t.pg.reload()
    t.preparar()
    t.clicar(422, 390 * 440 / 720)  # Continuar
    t.cena('Turnos')
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate(VIDA) == feridos, 'os mesmos feridos'
    t.pg.evaluate("sorteio.elite = () => 1")
    t.clicar(*t.pg.evaluate("(() => { const b = cena('Turnos').extras.bFugir, k = 390 / 720, f = (844 - 1280 * k) / 2; return [f + b.x * k, b.y * k]; })()"))
    t.cena('Mapa')
    chegou_arte(t)
    t.pg.evaluate(RONDA_AJUDA)
    t.pg.evaluate("(() => { const m = cena('Mapa'), tr = m.tropas.floresta, s = m.soltos.find((q) => q.i === 9); tr.x = s.x - 85; tr.y = s.y; tr.espera = 9000; delete m.procurarBriga; andar(500); })()")
    assert t.pg.evaluate(BRIGA) is None, 'do grupo de que se fugiu, por um tempo, não se chega'
    t.fechar()
    # a marca só passa com soldado de pé e o Quartel valendo
    foto = {'solta': {'n': 9, 'grupo': ['hopper-goblin', 'goblin-scout'], 'feridos': True}, 'vida': {}, 'mp': {}, 'pocoes': {}}
    LIDA = "import('/js/progresso.js').then((m) => m.jogo.luta.solta.feridos ?? false)"
    for progresso, fica in ((ronda_salvo(luta=foto), True), (ronda_salvo(time=[], luta=foto), False), (ronda_salvo(ataque=4, luta=foto), False),
                            (ronda_salvo({4: obra('quartel', danificada=True)}, luta=foto), False)):
        t = Tela(p, pasta, progresso)
        assert t.pg.evaluate(LIDA) == fica, (fica, progresso)
        t.fechar()


def posto_ronda_pausa(p, pasta):
    """Com a tela do posto aberta, a ronda e a briga param; sair do mapa e voltar retoma a mesma briga, com o mesmo resultado."""
    t = na_ronda(p, pasta)
    t.pg.evaluate("sorte(() => 0.999)")
    assert t.pg.evaluate("atacar(9)")
    t.pg.evaluate("cena('Mapa').tropas.floresta.briga.dados.dura = 60000")
    t.pg.wait_for_timeout(600)
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.abrirPosto(m.lugares[4]); })()")
    antes = t.pg.evaluate(BRIGA)
    t.pg.evaluate("acelerar(10)")
    t.pg.wait_for_timeout(1500)
    assert t.pg.evaluate(BRIGA) == antes, (antes, t.pg.evaluate(BRIGA))
    t.pg.evaluate("acelerar(1)")
    t.pg.evaluate("cena('Mapa').fecharPosto()")
    t.pg.wait_for_timeout(500)
    meio = t.pg.evaluate(BRIGA)
    assert meio[1] > antes[1], 'fechada, continua'
    t.pg.evaluate("sorte(() => 0)")  # o resultado já estava decidido
    t.pg.evaluate("cena('Mapa').sair('Mochila', { de: 'Mapa' })")
    t.cena('Mochila')
    t.pg.wait_for_timeout(1200)
    t.ir('Mapa')
    chegou_arte(t)
    volta = t.pg.evaluate(BRIGA)
    assert volta and volta[0] == 9 and volta[2] is False and volta[1] >= meio[1], ('a mesma briga, de onde estava', meio, volta)
    t.fechar()


def posto_ronda_arte(p, pasta):
    """Sem a folha dos soldados, ninguém aparece nem ronda, e o mapa segue; chegando, entram."""
    t = Tela(p, pasta, ronda_salvo())
    try:
        Mudo.derrubar = '/img/soldados/'
        t.ir('Mapa')
        t.pg.wait_for_timeout(1500)
        assert t.pg.evaluate("[!!cena('Mapa').tropas?.floresta, cena('Mapa').soltos.length > 3, ativa('Mapa')]") == [False, True, True]
        assert t.erros
    finally:
        Mudo.derrubar = None
    t.erros.clear()  # as derrubadas de propósito
    t.ir('Mapa')
    chegou_arte(t)
    assert t.pg.evaluate("cena('Mapa').tropas?.floresta.soldados.length") == 4
    t.fechar()


def posto_ronda_fotos(p, pasta, larg, alt, vence):
    """Fotos: o esquadrão andando, a briga e o fim dela."""
    t = na_ronda(p, pasta, ronda_salvo({4: obra('quartel', nivel=2), 5: obra('serraria'), 6: obra('mirante'), 7: obra('acampamento')}),
                 viewport={'width': larg, 'height': alt}, device_scale_factor=2)
    t.pg.evaluate("(() => { const c = cena('Mapa').cameras.main; c.stopFollow(); c.centerOn(870, 720); })()")
    if vence:
        t.pg.evaluate("(() => { const m = cena('Mapa'), tr = m.tropas.floresta; tr.espera = 0; tr.rota = [{ x: 900, y: 790 }]; })()")
        t.pg.wait_for_timeout(1500)
        t.foto(f'posto-ronda-andando-{larg}')
    t.pg.evaluate("(v) => { sorte(() => (v ? 0 : 0.999)); atacar(9); cena('Mapa').tropas.floresta.briga.dados.dura = 60000; }", vence)
    t.pg.wait_for_timeout(1100)
    t.foto(f'posto-ronda-briga-{larg}')
    t.pg.evaluate("(() => { const b = cena('Mapa').tropas?.floresta.briga; b.dados.dura = b.dados.t + 30; })()")
    t.pg.wait_for_timeout(650)
    assert t.pg.evaluate("(() => { const m = cena('Mapa'); return [m.soltos.some((s) => s.i === 9), (m.tropas.floresta?.queda ?? 0) > 0]; })()") == [not vence, not vence]
    t.foto(f"posto-ronda-{'vitoria' if vence else 'derrota'}-{larg}")
    t.fechar()


PARTES.update({**{f'posto-ronda-{f.__name__[12:]}': f for f in (posto_ronda_chance, posto_ronda_anda, posto_ronda_vitoria, posto_ronda_limite, posto_ronda_derrota,
                                                              posto_ronda_sem, posto_ronda_entrar, posto_ronda_pausa, posto_ronda_arte)},
               **{f"posto-ronda-{'vitoria' if v else 'derrota'}-fotos-{w}": partial(posto_ronda_fotos, larg=w, alt=h, vence=v) for w, h in ((844, 390), (667, 375)) for v in (True, False)}})


# ---- postos dos Campos da Vila (região `vila`, lugares 1 a 3) ----
NO_LUGAR.update({1: (638, 980), 2: (899, 890), 3: (957, 1240)})  # mapa.json
RECOLHIVEL = 1  # dias atrás em que a Fazenda começou a juntar


def salvo_campos(obras=None, comida=0, torres=0, time=(), ataque=None, moedas=1000, floresta=None, etapa=4, junto_de=1, elite='slime-geada', lutas=0, grande=None, **k):
    """Nível 3 (o piso da defesa dos Campos), com o Slime Vermelho vencido e o grupo ao lado do lugar `junto_de`."""
    x, y = NO_LUGAR[junto_de]
    postos = {'floresta': floresta} if floresta else {}
    if obras:
        postos['vila'] = {'comida': comida, 'torres': torres, 'obras': {str(i): o for i, o in obras.items()}, 'time': list(time), 'lutas': lutas,
                          'ataque': ataque and {'lugar': ataque, 'elite': elite, **({} if grande is None else {'grande': grande})}}
    return salvo(**{'versao': 6, 'liberados': GRUPO, 'etapa': etapa, 'xp': todos(130), 'brasas': 1, 'mapa': [x + 90, y], 'mapaLargo': True,
                    'moedas': moedas, **({'postos': postos} if postos else {}), **k})


def posto_da_floresta(obras, madeira=0, time=(), lutas=0, ataque=None, torres=0):
    return {'madeira': madeira, 'torres': torres, 'obras': {str(i): o for i, o in obras.items()}, 'time': list(time), 'lutas': lutas,
            'ataque': ataque and {'lugar': ataque, 'elite': 'goblin-tormenta'}}


def arte_dos_campos(t):
    t.pg.wait_for_function("() => ['posto-fazenda-1', 'posto-fazenda-danificada', 'posto-mirante-1', 'soldado-mago', 'recurso-comida', 'recurso-madeira']"
                           ".every((k) => jogo.textures.exists(k)) && !cena('Mapa').arteNova", timeout=9000)
    t.pg.wait_for_timeout(200)


def nos_campos(p, pasta, progresso, **ctx):
    t = na_tela(p, pasta, progresso, arte=False, **ctx)
    arte_dos_campos(t)
    return t


def vila_de(t):
    return t.dados()['postos']['vila']


def campos_abre(p, pasta):
    """Antes da etapa 4 os lugares 1 a 3 são os de sempre; dali em diante viram postos, e a arte só é pedida então."""
    for etapa in (3, 4):
        t = na_tela(p, pasta, salvo_campos(etapa=etapa), arte=False)
        t.pg.wait_for_timeout(600)
        assert t.pg.evaluate("cena('Mapa').postos.map((q) => q.i)") == ([] if etapa == 3 else [1, 2, 3])
        if etapa == 3:
            assert not t.pg.evaluate("performance.getEntriesByType('resource').some((r) => /img\\/(postos|soldados)/.test(r.name))")
            no_lugar(t, 1, abre=False)
            t.cena('Vila')
        else:
            arte_dos_campos(t)
            assert not t.pg.evaluate("jogo.textures.exists('posto-serraria-1')"), 'sem posto na Floresta, a arte dela não vem'
            for i in (1, 2, 3):
                no_lugar(t, i)
                assert 'Posto' in t.pg.evaluate(ESCRITO) and t.pg.evaluate("cena('Mapa').posto.regiao") == 'vila'
                apertar(t, 'Voltar')
                fechada(t)
        t.fechar()


def campos_obras(p, pasta):
    """As quatro obras, pelo toque, com os preços dos Campos; em comida só se paga com comida."""
    t = nos_campos(p, pasta, salvo_campos())
    no_lugar(t, 1)
    escrito = t.pg.evaluate(ESCRITO)
    assert [n for n in ('Fazenda', 'Quartel', 'Acampamento', 'Mirante') if n in escrito] == ['Fazenda', 'Quartel', 'Acampamento', 'Mirante'] and 'Serraria' not in escrito, escrito
    assert [b['ligado'] for b in botoes(t) if b['t'][0] == 'Construir'] == [True, False, False, False], 'sem comida, só a Fazenda'
    assert {'190', '115', '150', '25', '20'} <= set(escrito), escrito
    t.foto('campos-vazio')
    apertar(t, 'Construir', 0)
    d = t.dados()
    assert d['moedas'] == 810 and d['postos']['vila']['obras']['1'] == {'tipo': 'fazenda', 'nivel': 1, 'desde': d['postos']['vila']['obras']['1']['desde'], 'junto': 0}, d['postos']
    assert set(d['postos']) == {'vila'} and vila_de(t)['comida'] == 0, d['postos']
    t.fechar()
    t = nos_campos(p, pasta, salvo_campos({1: obra('fazenda', desde=1, junto=0)}, comida=100))
    for lugar, tipo, n, custo in ((2, 'quartel', 1, (190, 25)), (3, 'acampamento', 2, (115, 20))):
        antes = (t.dados()['moedas'], vila_de(t)['comida'])
        no_lugar(t, lugar)
        apertar(t, 'Construir', n)
        assert vila_de(t)['obras'][str(lugar)]['tipo'] == tipo and (antes[0] - t.dados()['moedas'], antes[1] - vila_de(t)['comida']) == custo, (tipo, t.dados())
        apertar(t, 'Voltar')
    # o quarto não tem lugar: entra trocando
    antes = (t.dados()['moedas'], vila_de(t)['comida'])
    no_lugar(t, 3)
    apertar(t, 'Trocar')
    apertar(t, 'Trocar', 3)
    assert vila_de(t)['obras']['3'] == {'tipo': 'mirante', 'nivel': 1} and (antes[0] - t.dados()['moedas'], antes[1] - vila_de(t)['comida']) == (150, 20), vila_de(t)
    apertar(t, 'Voltar')
    t.pg.wait_for_timeout(300)
    t.foto('campos-mapa-obras')
    assert t.pg.evaluate("import('/js/progresso.js').then((m) => { m.sorteio.emboscada = () => 0.0001; return true; })")
    assert t.pg.evaluate("cena('Mapa').postos.map((q) => q.marcas.some((o) => o.texture?.key.startsWith('posto-')))") == [True, True, True]
    t.fechar()


def campos_fazenda(p, pasta):
    """Recolher a comida dos dias, melhorar (o ritmo sobe), a torre (até duas) e o que a troca da Fazenda deixa."""
    t = nos_campos(p, pasta, salvo_campos({1: obra('fazenda', desde=1, junto=0)}, moedas=2000))
    no_lugar(t, 1)
    assert t.pg.evaluate(ESCRITO).count('10/dia') == 1
    apertar(t, 'Recolher')
    assert vila_de(t)['comida'] == 30 and not achar(t, 'Recolher')['ligado'], vila_de(t)  # três dias, o teto
    assert not achar(t, 'Melhorar')['ligado'], 'pede 40 de comida'
    apertar(t, 'Torre de arco')
    assert vila_de(t)['torres'] == 1 and vila_de(t)['comida'] == 15 and t.dados()['moedas'] == 1925, vila_de(t)
    apertar(t, 'Torre de arco')
    assert vila_de(t)['torres'] == 2 and vila_de(t)['comida'] == 0 and not achar(t, 'Torre de arco')['ligado']
    t.fechar()
    t = nos_campos(p, pasta, salvo_campos({1: obra('fazenda', desde=1, junto=0)}, comida=40, moedas=2000))
    no_lugar(t, 1)
    t.foto('campos-fazenda')
    apertar(t, 'Melhorar')
    d = vila_de(t)
    assert d['obras']['1']['nivel'] == 2 and d['obras']['1']['junto'] == 30 and d['comida'] == 0 and t.dados()['moedas'] == 1750, d
    assert '15/dia' in t.pg.evaluate(ESCRITO)
    apertar(t, 'Recolher')
    assert vila_de(t)['comida'] == 30
    t.fechar()
    # trocar a Fazenda: o que estava por recolher fica guardado
    t = nos_campos(p, pasta, salvo_campos({1: obra('fazenda', desde=1, junto=0)}, comida=20))
    no_lugar(t, 1)
    apertar(t, 'Trocar')
    apertar(t, 'Trocar', 3)
    assert vila_de(t)['obras']['1']['tipo'] == 'mirante' and vila_de(t)['comida'] == 20 - 20 + 30, vila_de(t)
    t.fechar()


CAIDOS = [{'tipo': 'guerreiro', 'dePe': False, 'lutas': 0}, {'tipo': 'mago', 'dePe': False, 'lutas': 0}]


def campos_soldados(p, pasta):
    """Contratar pelo preço dos Campos; chamar de volta com comida havendo 10, senão com moedas, nos Campos e na Floresta."""
    t = nos_campos(p, pasta, salvo_campos({1: obra('quartel', nivel=2)}, moedas=500))
    no_lugar(t, 1)
    apertar(t, 'Soldados')
    for n in range(4):
        dedo(t, 190 + n * 300, 562)
    assert [s['tipo'] for s in vila_de(t)['time']] == ['guerreiro', 'arqueiro', 'anao', 'mago'] and t.dados()['moedas'] == 0, t.dados()
    t.foto('campos-quartel')
    t.fechar()
    floresta = posto_da_floresta({4: obra('quartel', nivel=2)}, madeira=7, time=CAIDOS)
    # com 15 de comida nos Campos: o primeiro sai por comida, o segundo já não tem 10 e sai por moedas
    for onde, lugar in (('floresta', 4), ('vila', 1)):
        fz = posto_da_floresta({4: obra('serraria')}) if onde == 'vila' else floresta
        obras = {1: obra('quartel', nivel=2)} if onde == 'vila' else {1: obra('fazenda', desde=10**5, junto=0)}
        t = nos_campos(p, pasta, salvo_campos(obras, comida=15, time=CAIDOS if onde == 'vila' else (), floresta=fz, etapa=10, fim2Contado=True, torre='aberta',
                                              moedas=100, junto_de=lugar))
        no_lugar(t, lugar)
        apertar(t, 'Soldados')
        b = achar(t, 'Chamar de volta')
        assert '10' in b['t'] and '25' not in b['t'], b
        t.foto(f'campos-chamar-comida-{onde}')
        apertar(t, 'Chamar de volta')
        d = t.dados()
        assert d['moedas'] == 100 and d['postos']['vila']['comida'] == 5 and [s['dePe'] for s in d['postos'][onde]['time']] == [True, False], d['postos']
        assert d['postos']['floresta']['madeira'] == (7 if onde == 'floresta' else 0), 'a madeira não paga'
        b = achar(t, 'Chamar de volta')
        assert '25' in b['t'] and '10' not in b['t'], b
        apertar(t, 'Chamar de volta')
        d = t.dados()
        assert d['moedas'] == 75 and d['postos']['vila']['comida'] == 5 and all(s['dePe'] for s in d['postos'][onde]['time']), d['postos']
        t.fechar()


def na_defesa_dos_campos(p, pasta, torres=1, soldados=0, **k):
    """Toca na obra atacada, em "Defender" e, havendo torre, em "Defender" nas casas."""
    time = [{'tipo': s, 'dePe': True} for s in ('guerreiro', 'arqueiro', 'anao', 'mago')[:soldados]]
    obras = {1: obra('fazenda', desde=10**5, junto=0), **({2: obra('quartel', nivel=2)} if soldados else {})}
    ctx = {c: k.pop(c) for c in ('viewport', 'device_scale_factor') if c in k}
    t = nos_campos(p, pasta, salvo_campos(obras, torres=torres, time=time, ataque=1, **k), **ctx)
    no_lugar(t, 1)
    apertar(t, 'Defender')
    if torres:
        apertar(t, 'Defender')
    t.cena('Tatico')
    t.pg.wait_for_function("() => cena('Tatico').obra && !cena('Tatico').ocupado", timeout=9000)
    t.pg.wait_for_timeout(250)
    t.pg.evaluate("""(() => { const s = window.S = cena('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u]));
      window.por = (u, c, r) => { u.c = c; u.r = r; const q = s.pe(u, c, r); u.spr.setPosition(q.x, q.y).setDepth(q.y); }; })()""")
    return t


def campos_defesa_vitoria(p, pasta):
    """Ondas de slimes no campo do Slime Vermelho, o elite por último, obra de 300 e torre de 14 no nível 3; vencer paga e solta o ataque."""
    t = na_defesa_dos_campos(p, pasta, elite='slime-glacial')
    numeros = t.pg.evaluate("import('/js/postos.js').then((m) => m.POSTOS.vila.defesa)")
    d = t.pg.evaluate(ONDA)
    assert d['vivos'] == ['green-slime'] * 2 and d['texto'] == 'Onda 1 de 3', d
    assert t.pg.evaluate("[S.luta.piso, S.etapa, S.obra.max, S.vigias[0].atk, S.obra.spr.texture.key]") == [3, 3, numeros['obra'], numeros['torre'], 'posto-fazenda-1']
    assert t.pg.evaluate("S.ondas.map((o) => o.monstros)") == [['blue-slime', 'blue-slime', 'green-slime'], ['green-slime', 'blue-slime', 'slime-glacial']]
    assert t.dados()['luta']['defesa'] == 'vila'
    premio = t.pg.evaluate("Promise.all([import('/js/progresso.js'), import('/js/dados.js')]).then(([p, d]) => { const l = p.lutaDaDefesa('vila'); return [l.xp, l.premiados.reduce((n, x) => n + d.INIMIGOS[x].moedas, 10)]; })")
    for _ in range(2):
        t.pg.evaluate(f"({DERRUBAR})(); S.rodada += 0")
        t.pg.evaluate("S.bater = async () => {}; acelerar(6); 0")
        vez_deles(t)
        vez_deles(t)
    assert 'slime-glacial' in t.pg.evaluate("S.vivos(false).map((u) => u.tex)")
    t.pg.evaluate(f"({DERRUBAR})(); S.acabou(); 0")
    t.cena('Resultado')
    t.pg.wait_for_timeout(500)
    t.foto('campos-defesa-vitoria')
    j = t.dados()
    assert j['moedas'] == 1000 + premio[1] and j['xp']['mage'] == 130 + premio[0] and j['etapa'] == 4, (j['moedas'], j['xp'], premio)
    assert vila_de(t)['ataque'] is None and 'danificada' not in vila_de(t)['obras']['1'] and 'luta' not in j, j['postos']
    t.fechar()


def campos_defesa_derrota(p, pasta):
    """Perdida: a Fazenda fica danificada, com a arte dela, e o conserto pede 25 moedas e 15 de comida."""
    t = na_defesa_dos_campos(p, pasta, torres=0, comida=14)
    t.pg.evaluate("for (const u of S.vivos(true)) u.vivo = false; S.acabou(); 0")
    t.pg.wait_for_function("() => cena('Tatico').fim", timeout=9000)
    t.pg.wait_for_timeout(600)
    j = t.dados()
    assert vila_de(t)['obras']['1']['danificada'] is True and vila_de(t)['ataque'] is None and 'luta' not in j and j['etapa'] == 4, j['postos']
    nos = "import('/js/progresso.js').then((m) => { m.jogo.postos.vila.comida = %d; })"
    t.ir('Mapa')
    arte_dos_campos(t)
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.soltos.forEach((s) => s.u.spr.setVisible(false)); m.soltos = []; m.abrirPosto(m.lugares[1]); })()")
    t.pg.wait_for_timeout(420)
    b = achar(t, 'Consertar')
    assert not b['ligado'] and {'25', '15'} <= set(b['t']), b
    t.pg.evaluate(nos % 15)
    t.pg.evaluate("cena('Mapa').desenharPosto()")
    antes = t.dados()['moedas']
    apertar(t, 'Consertar')
    assert 'danificada' not in vila_de(t)['obras']['1'] and vila_de(t)['comida'] == 0 and t.dados()['moedas'] == antes - 25, vila_de(t)
    t.fechar()


def campos_defesa_golpes(p, pasta):
    """No tabuleiro: o Verde e a Geada chicoteiam; o Azul e o Glacial erguem o martelo numa vez e batem na outra, na obra ou no herói; cada um do seu tamanho."""
    t = na_defesa_dos_campos(p, pasta, torres=0, soldados=0)
    t.pg.evaluate("S.ondas = []; for (const x of S.vivos(true)) { x.vida = x.max = 900; } S.obra.vida = S.obra.max = 9000; 0")
    t.pg.evaluate("(async () => { for (const u of S.vivos(false)) { u.vivo = false; u.spr.setVisible(false); } let r = 0; for (const tex of ['green-slime', 'blue-slime', 'slime-geada', 'slime-glacial']) { await S.entrar(tex, 9, r, 3); r += 2; } window.M = S.vivos(false); })()")
    t.pg.wait_for_function("() => window.M && M.every((u) => !u.spr.isTweening)", timeout=8000)
    alt = t.pg.evaluate("M.map((u) => Math.round(u.alt))")
    assert alt == [58, 64, 66, 84], alt
    azul = "(async () => { por(h.warrior, 7, 0); por(h.mage, 7, 6); por(h.rogue, 9, 0); por(h.dwarf, 9, 6); for (const [i, u] of M.entries()) { if (i !== %d) { u.vivo = false; } } const u = M[%d]; u.vivo = true; u.spr.setVisible(true); por(u, 2, 2); S.obra.vida = 9000; })()"
    t.pg.evaluate("acelerar(4); 0")
    for i, ergue in ((0, False), (1, True), (2, False), (3, True)):
        t.pg.evaluate(f"(() => {{ M.forEach((u) => {{ u.vivo = false; u.spr.setVisible(false); }}); const u = M[{i}]; u.vivo = true; u.spr.setVisible(true).setAlpha(1); por(u, 2, 2); u.cargas = 1; S.obra.vida = 9000; }})()")
        esperar(t, f"S.bater(M[{i}], S.obra)", 15000)
        if ergue:
            assert t.pg.evaluate(f"[!!M[{i}].arma, S.obra.vida, naPose(M[{i}], 'armar') || M[{i}].base === 'armar']") == [True, 9000, True], i
            t.foto(f'campos-martelo-{i}')
            esperar(t, f"S.bater(M[{i}], S.obra)", 15000)
        assert t.pg.evaluate(f"[!!M[{i}].arma, S.obra.vida < 9000]") == [False, True], (i, t.pg.evaluate("S.obra.vida"))
    t.fechar()


def campos_defesa_soldados(p, pasta):
    """Cada dois soldados de pé tiram um monstro das duas primeiras ondas."""
    t = na_defesa_dos_campos(p, pasta, torres=0, soldados=4)
    assert t.pg.evaluate("[S.vivos(false).length, S.ondas.map((o) => o.monstros.length)]") == [1, [2, 3]]
    t.fechar()


def vencer_na_tela(t, vezes, regiao='vila'):
    """Vitórias em luta solta, pelas funções da cena de luta."""
    return t.pg.evaluate("""async (n) => { const P = await import('/js/progresso.js'); for (let k = 0; k < n; k++) { P.fotografarLuta({ n: 1, grupo: ['green-slime'] });
      P.vencer({ xp: 0, solta: true, inimigos: ['green-slime'] }, { herois: [] }); }
      return Object.fromEntries(Object.entries(P.jogo.postos).map(([r, p]) => [r, { lutas: p.lutas, ataque: p.ataque, comida: p.comida, madeira: p.madeira }])); }""", vezes)


def campos_um_ataque(p, pasta):
    """Um ataque só no mapa todo: a contagem é uma, vale a maior, o ataque cai numa região só e com ele aberto nada conta; de um salvo com dois, fica um."""
    floresta = posto_da_floresta({4: obra('serraria')}, lutas=6)
    for azar, alvo in ((0.0, 'floresta'), (0.99, 'vila')):
        t = Tela(p, pasta, salvo_campos({1: obra('fazenda', desde=10**5, junto=0)}, lutas=2, floresta=floresta, etapa=10, fim2Contado=True))
        d = vencer_na_tela(t, 1)
        assert [d[r]['lutas'] for r in ('floresta', 'vila')] == [7, 7] and not d['vila']['ataque'] and not d['floresta']['ataque'], d
        assert d['vila']['comida'] == 2 and d['floresta']['madeira'] == 2, d
        t.pg.evaluate("async (a) => (await import('/js/sorte.js')).trocarSorte(() => a)", azar)
        d = vencer_na_tela(t, 1)
        outra = 'vila' if alvo == 'floresta' else 'floresta'
        assert d[alvo]['ataque'] and d[outra]['ataque'] is None and d['vila']['lutas'] == d['floresta']['lutas'] == 0, (alvo, d)
        assert d[alvo]['ataque']['elite'] in (('goblin-tormenta', 'saltador-trovao') if alvo == 'floresta' else ('slime-geada', 'slime-glacial')), d
        d2 = vencer_na_tela(t, 9)
        assert d2[outra]['ataque'] is None and d2['vila']['lutas'] == d2['floresta']['lutas'] == 0 and d2[alvo]['ataque'] == d[alvo]['ataque'], d2
        t.fechar()
    t = Tela(p, pasta, salvo_campos({1: obra('fazenda', desde=1, junto=0)}, ataque=1, floresta=posto_da_floresta({4: obra('serraria')}, ataque=4), etapa=10, fim2Contado=True))
    d = t.pg.evaluate("import('/js/progresso.js').then((m) => [m.jogo.postos.floresta.ataque?.lugar ?? null, m.jogo.postos.vila.ataque])")
    assert d == [4, None], d
    t.fechar()


def campos_emboscada(p, pasta):
    """Nos Campos a emboscada vem como antes; o Mirante de lá corta pela metade, e no nível 2 acaba; a torre e o Mirante não valem na outra região."""
    for obras, certo in (({1: obra('fazenda', desde=1, junto=0)}, 1), ({1: obra('mirante')}, 0.5), ({1: obra('mirante', nivel=2)}, 0)):
        t = Tela(p, pasta, salvo_campos(obras))
        r = t.pg.evaluate("""async () => { const P = await import('/js/progresso.js'), D = await import('/js/dados.js');
          const chance = (regiao) => { let lo = 0, hi = 1; for (let k = 0; k < 24; k++) { const m = (lo + hi) / 2; P.sorteio.emboscada = () => m;
            P.emboscar(D.EMBOSCADA.folga + 1, regiao); const g = P.emboscar(1000, regiao); if (g) lo = m; else hi = m; } return lo / (1 - Math.exp(-1000 / D.EMBOSCADA.media)); };
          return [chance('vila'), chance('floresta')]; }""")
        assert abs(r[0] - certo) < 0.01 and abs(r[1] - 1) < 0.01, (obras, r)
        t.fechar()


def campos_ronda(p, pasta):
    """Um esquadrão por região com Quartel, cada um nos grupos da sua; a derrota de um não derruba o outro."""
    floresta = posto_da_floresta({4: obra('quartel', nivel=2)}, time=TIME_DE_PE)
    t = nos_campos(p, pasta, salvo_campos({2: obra('quartel', nivel=2)}, time=TIME_DE_PE, floresta=floresta, etapa=10, fim2Contado=True, torre='aberta', junto_de=1))
    t.ir('Mapa')  # o mapa com os grupos soltos, que a abertura limpa tira
    arte_dos_campos(t)
    t.pg.evaluate(RONDA_AJUDA)
    t.pg.wait_for_timeout(500)
    assert t.pg.evaluate("Object.keys(cena('Mapa').tropas).sort()") == ['floresta', 'vila']
    assert t.pg.evaluate("[cena('Mapa').limites.vila, cena('Mapa').limites.floresta]") == [3, 2]
    r = t.pg.evaluate("""(() => { const m = cena('Mapa'); m.soltos.forEach((s) => { s.fora = true; }); const casa = (i) => m.lugares[i];
      const longe = { floresta: 0, vila: 0 }; m.procurarBriga = () => {}; // só a volta em torno da obra, a partir do ponto de parada
      for (const [r, i] of [['floresta', 4], ['vila', 2]]) Object.assign(m.tropas[r], m.peDaObra(casa(i)), { rota: [], alvo: null, espera: 0 });
      for (let k = 0; k < 600; k++) { m.andarEsquadrao(50);
        for (const [r, i] of [['floresta', 4], ['vila', 2]]) { const tr = m.tropas[r]; longe[r] = Math.max(longe[r], Math.hypot(tr.x - casa(i).x, tr.y - casa(i).y)); } }
      return longe; })()""")
    assert 50 < r['vila'] < 200 and 50 < r['floresta'] < 200, r
    # cada um só briga com grupo da região dele
    r = t.pg.evaluate("""(() => { const m = cena('Mapa'); delete m.procurarBriga; const out = {};
      for (const [r, n] of [['vila', 9], ['vila', 4], ['floresta', 4], ['floresta', 9]]) { const tr = m.tropas[r], s = m.soltos.find((q) => q.i === n);
        tr.x = s.x - 85; tr.y = s.y; tr.alvo = null; tr.ignora = null; tr.rota = []; tr.espera = 0; tr.briga && m.fimDaBriga(tr); s.brigando = false;
        const soZinho = m.soltos; m.soltos = [s]; m.procurarBriga(tr); m.soltos = soZinho; out[`${r}-${n}`] = tr.briga?.s === s; if (tr.briga) m.fimDaBriga(tr); }
      return out; })()""")
    assert r == {'vila-9': False, 'vila-4': True, 'floresta-4': False, 'floresta-9': True}, r
    t.pg.evaluate("""(async () => { const m = cena('Mapa'), S = await import('/js/sorte.js'); S.trocarSorte(() => 0.999); m.largarBriga(); m.procurarBriga = () => {};
      const tr = m.tropas.vila, s = m.soltos.find((q) => q.i === 4); tr.x = s.x - 85; tr.y = s.y; m.comecarBriga(tr, s); for (let k = 0; k < 150; k++) m.andarEsquadrao(50); })()""")
    t.pg.wait_for_timeout(300)
    d = t.dados()['postos']
    assert [s['dePe'] for s in d['vila']['time']] == [False] * 4 and all(s['dePe'] for s in d['floresta']['time']), d
    t.pg.evaluate("for (let k = 0; k < 60; k++) cena('Mapa').andarEsquadrao(50); 0")
    assert t.pg.evaluate("Object.keys(cena('Mapa').tropas)") == ['floresta']
    t.fechar()


def campos_salvo_antigo(p, pasta):
    """O salvo com posto da Floresta abre igual, sem ganhar região vazia; dali o jogador abre os Campos."""
    floresta = posto_da_floresta({4: obra('serraria', desde=10**5, junto=0), 5: obra('quartel', nivel=2)}, madeira=123, time=CAIDOS, lutas=5, torres=1)
    t = nos_campos(p, pasta, salvo_campos(floresta=floresta, etapa=10, fim2Contado=True, torre='aberta'))
    lido = t.pg.evaluate("import('/js/progresso.js').then((m) => JSON.parse(JSON.stringify(m.jogo.postos)))")
    assert set(lido) == {'floresta'} and lido['floresta']['madeira'] == 123 and lido['floresta']['lutas'] == 5 and lido['floresta']['torres'] == 1, lido
    assert lido['floresta']['time'] == CAIDOS and set(lido['floresta']['obras']) == {'4', '5'}, lido
    assert list(t.dados()['postos']) == ['floresta']
    no_lugar(t, 1)
    apertar(t, 'Construir', 0)
    d = t.dados()['postos']
    assert set(d) == {'floresta', 'vila'} and d['floresta']['madeira'] == 123, d
    t.fechar()


def campos_sem_arte(p, pasta):
    """Sem as artes da Fazenda e do recurso, o mapa e as telas seguem, com o desenho do lugar e a palavra no lugar do ícone; e a defesa abre."""
    try:
        Mudo.derrubar = ('/img/postos/', '/img/itens/recurso-')
        t = na_tela(p, pasta, salvo_campos({1: obra('fazenda', desde=1, junto=0)}, comida=50, torres=0), arte=False)
        t.pg.wait_for_timeout(1500)
        assert t.pg.evaluate("[cena('Mapa').lugares[1].im.visible, jogo.textures.exists('posto-fazenda-1')]") == [True, False]
        no_lugar(t, 1)
        assert 'Comida' in t.pg.evaluate(ESCRITO) and 'Fazenda' in t.pg.evaluate(ESCRITO)
        apertar(t, 'Recolher')
        assert vila_de(t)['comida'] == 80
        t.foto('campos-sem-arte')
        t.pg.evaluate("import('/js/progresso.js').then((m) => { m.jogo.postos.vila.ataque = { lugar: 1, elite: 'slime-geada' }; })")
        t.pg.wait_for_timeout(100)
        t.pg.evaluate("cena('Mapa').desenharPosto()")
        apertar(t, 'Defender')
        t.cena('Tatico')
        t.pg.wait_for_function("() => cena('Tatico').obra && !cena('Tatico').ocupado", timeout=9000)
        assert t.pg.evaluate("cena('Tatico').obra.spr.texture.key") == 'torre-nossa'
        assert t.erros
        t.erros.clear()  # as derrubadas de propósito
        Mudo.faltando.clear()
        t.fechar()
    finally:
        Mudo.derrubar = None


def campos_fotos(p, pasta, larg, alt):
    """Fotos para conferir: mapa com as obras, tela vazia, Fazenda, Quartel, defesa no começo e no meio."""
    tam = {'viewport': {'width': larg, 'height': alt}, 'device_scale_factor': 2}
    cheio = {1: obra('fazenda', nivel=2, desde=1, junto=0), 2: obra('quartel', nivel=2), 3: obra('mirante')}
    t = nos_campos(p, pasta, salvo_campos(cheio, comida=120, time=TIME_DE_PE[:2], mapa=[560, 1120]), **tam)
    t.pg.evaluate("(() => { const c = cena('Mapa').cameras.main; c.stopFollow(); c.centerOn(780, 1050); })()")
    t.pg.wait_for_timeout(500)
    t.foto(f'campos-mapa-{larg}')
    for lugar, nome in ((1, 'fazenda'), (2, 'quartel')):
        t.pg.evaluate("(i) => { const m = cena('Mapa'); m.abrirPosto(m.lugares[i]); }", lugar)
        t.pg.wait_for_timeout(500)
        t.foto(f'campos-{nome}-{larg}')
        if nome == 'quartel':
            apertar(t, 'Soldados')
            t.foto(f'campos-soldados-{larg}')
            apertar(t, 'Voltar')
        t.pg.evaluate("cena('Mapa').fecharPosto()")
    t.fechar()
    t = nos_campos(p, pasta, salvo_campos(), **tam)
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.abrirPosto(m.lugares[1]); })()")
    t.pg.wait_for_timeout(500)
    t.foto(f'campos-vazio-{larg}')
    t.fechar()
    t = na_defesa_dos_campos(p, pasta, torres=2, elite='slime-glacial', **tam)
    t.foto(f'campos-defesa-inicio-{larg}')
    t.pg.evaluate("S.ondas.length && (S.fila.push(...S.ondas.shift().monstros), 0); acelerar(3); 0")
    t.pg.evaluate("autoTatico(); 0")
    t.pg.wait_for_function("() => cena('Tatico').rodada >= 2 && !cena('Tatico').ocupado", timeout=14000)
    t.foto(f'campos-defesa-meio-{larg}')
    t.fechar()


PARTES.update({**{f.__name__.replace('_', '-'): f for f in (campos_abre, campos_obras, campos_fazenda, campos_soldados, campos_defesa_vitoria, campos_defesa_derrota,
                                                             campos_defesa_golpes, campos_defesa_soldados, campos_um_ataque, campos_emboscada, campos_ronda,
                                                             campos_salvo_antigo, campos_sem_arte)},
               'campos-fotos-844': partial(campos_fotos, larg=844, alt=390), 'campos-fotos-667': partial(campos_fotos, larg=667, alt=375)})


# ---- o ataque grande dos Campos, a comida na tela da Floresta e o chão do mapa ----
def quem(*tipos, caidos=0):
    return [{'tipo': x, 'dePe': i >= caidos, **({'lutas': 0} if i < caidos else {})} for i, x in enumerate(tipos)]


def salvo_grande(soldados=4, grande=True, torres=0, **k):
    """A Fazenda atacada no lugar 1, o Quartel no 2 com `soldados` de pé. `grande`: a marca do ataque (None: salvo de antes dela)."""
    return salvo_campos({1: obra('fazenda', desde=10**5, junto=0), 2: obra('quartel', nivel=2)}, torres=torres,
                        time=quem(*('guerreiro', 'arqueiro', 'anao', 'mago')[:soldados]), ataque=1, grande=grande, **k)


def abrir_grande(p, pasta, torres=0, soldados=4, grande=True, **ctx):
    t = nos_campos(p, pasta, salvo_grande(soldados, grande, torres), **ctx)
    no_lugar(t, 1)
    apertar(t, 'Defender')
    if torres:
        apertar(t, 'Defender')
    na_cena_da_defesa(t)
    return t


def na_cena_da_defesa(t):
    t.cena('Tatico')
    t.pg.wait_for_function("() => jogo.scene.getScene('Tatico').obra && !jogo.scene.getScene('Tatico').ocupado", timeout=12000)
    t.pg.wait_for_timeout(250)
    t.pg.evaluate("""(() => { const s = window.S = jogo.scene.getScene('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u]));
      window.por = (u, c, r) => { u.c = c; u.r = r; const q = s.pe(u, c, r); u.spr.setPosition(q.x, q.y).setDepth(q.y); }; })()""")


DE_PE = "import('/js/progresso.js').then((m) => m.jogo.postos.vila.time.map((s) => s.dePe))"


def campos_ataque_grande_sorteio(p, pasta):
    """O sorteio sai com o ataque: 1 em 4, só com 2 ou mais soldados de pé e o Quartel valendo; a Floresta não tem."""
    fz, q = obra('fazenda', desde=10**5, junto=0), obra('quartel', nivel=2)
    casos = [({1: fz, 2: q}, quem('mago', 'anao'), 0.249, True), ({1: fz, 2: q}, quem('mago', 'anao'), 0.25, False), ({1: fz, 2: q}, (), 0.0, False),
             ({1: fz, 2: q}, quem('mago'), 0.0, False), ({1: fz, 2: q}, quem('mago', 'anao', caidos=1), 0.0, False),
             ({1: fz, 2: q}, quem('mago', 'anao', caidos=2), 0.0, False), ({1: fz, 2: obra('quartel', danificada=True)}, quem('mago', 'anao'), 0.0, False), ({1: fz}, (), 0.0, False)]
    for obras, time, azar, grande in casos:
        t = Tela(p, pasta, salvo_campos(obras, time=time, lutas=7))
        t.pg.evaluate("async (a) => (await import('/js/sorte.js')).trocarSorte(() => a)", azar)
        a = vencer_na_tela(t, 1)['vila']['ataque']
        assert a and a.get('grande', False) is grande and ('grande' in a) is grande, (obras, time, azar, a)
        t.fechar()
    floresta = posto_da_floresta({4: obra('serraria'), 5: obra('quartel', nivel=2)}, time=quem('mago', 'anao'), lutas=7)
    t = Tela(p, pasta, salvo_campos(floresta=floresta, etapa=10, fim2Contado=True))
    t.pg.evaluate("async () => (await import('/js/sorte.js')).trocarSorte(() => 0)")
    a = vencer_na_tela(t, 1)['floresta']['ataque']
    assert a and 'grande' not in a, a
    t.fechar()


def campos_ataque_grande_soldados(p, pasta, soldados):
    """Todos numa onda só, já sem os que os soldados tiraram, todos no campo de uma vez, cada um na sua casa; e os soldados seguem de pé até o fim."""
    certo = {2: 7, 4: 6}[soldados]
    t = abrir_grande(p, pasta, torres=2, soldados=soldados)
    d = t.pg.evaluate(ONDA)
    assert d['texto'] == 'Onda 1 de 1' and len(d['vivos']) == certo and d['fila'] == 0 and 'slime-geada' in d['vivos'], (soldados, d)
    r = t.pg.evaluate("""(() => { const m = S.vivos(false), casas = m.map((u) => `${u.c},${u.r}`), outros = [...S.vivos(true).map((u) => `${u.c},${u.r}`), ...S.vigias.map((v) => `${v.c},${v.r}`)];
      const sobre = m.filter((u) => m.some((o) => o.c === u.c && o.r === u.r + 1)).length;
      return [new Set(casas).size, casas.filter((c) => outros.includes(c)).length, m.filter((u) => u.c < 9).length, sobre, S.luta.premiados.length, S.ondas.length]; })()""")
    assert r == [certo, 0, 0, 0, 8, 0], r
    assert t.pg.evaluate(DE_PE) == [True] * soldados
    if soldados == 4:
        t.foto('campos-grande-defesa')
    t.fechar()


def campos_ataque_grande_pouco(p, pasta):
    """Marcado grande, mas com um soldado só de pé na hora: vem o ataque comum, em três ondas, e o soldado não cai no fim."""
    t = abrir_grande(p, pasta, soldados=1)
    d = t.pg.evaluate(ONDA)
    assert d['texto'] == 'Onda 1 de 3' and t.pg.evaluate("[S.luta.grande ?? null, S.luta.inimigos.length]") == [None, 8], d
    t.pg.evaluate(f"S.ondas = []; S.fila = []; ({DERRUBAR})(); S.acabou(); 0")
    t.cena('Resultado')
    v = t.dados()['postos']['vila']
    assert v['ataque'] is None and v['time'] == [{'tipo': 'guerreiro', 'dePe': True}], v
    t.fechar()


def campos_ataque_grande_fim(p, pasta, como):
    """Vencido, perdido ou largado, os soldados caem uma vez só; o prêmio da vitória é o da lista inteira e a própria luta não conta para a volta."""
    t = abrir_grande(p, pasta)
    premio = t.pg.evaluate("import('/js/dados.js').then((d) => S.luta.premiados.reduce((n, x) => n + d.INIMIGOS[x].moedas, 10))")
    if como == 'vencer':
        t.pg.evaluate(f"({DERRUBAR})(); S.acabou(); 0")
        t.cena('Resultado')
        t.pg.wait_for_timeout(400)
        assert t.dados()['moedas'] == 1000 + premio, (t.dados()['moedas'], premio)
    elif como == 'perder':
        t.pg.evaluate("for (const u of S.vivos(true)) u.vivo = false; S.acabou(); 0")
        t.pg.wait_for_function("() => cena('Tatico').fim", timeout=9000)
        t.pg.wait_for_timeout(500)
    else:
        t.ir('Mapa')  # no mapa não há luta em curso: sair da defesa sem acabar é largá-la
        t.pg.wait_for_timeout(400)
    j = t.dados()
    v = j['postos']['vila']
    assert v['time'] == [{'tipo': x, 'dePe': False, 'lutas': 0} for x in ('guerreiro', 'arqueiro', 'anao', 'mago')], v['time']
    assert v['ataque'] is None and bool(v['obras']['1'].get('danificada')) is (como != 'vencer') and 'luta' not in j, v
    # cinco lutas depois, voltam
    d = t.pg.evaluate("""async () => { const P = await import('/js/progresso.js'), out = []; for (let k = 0; k < 5; k++) { P.fotografarLuta({ n: 1, grupo: ['green-slime'] });
      P.vencer({ xp: 0, solta: true, inimigos: ['green-slime'] }, { herois: [] }); out.push(P.jogo.postos.vila.time.filter((s) => s.dePe).length); } return out; }""")
    assert d == [0, 0, 0, 0, 4], d
    t.fechar()


def campos_ataque_grande_retomar(p, pasta):
    """Fechar o jogo no meio: "Continuar" recomeça o ataque grande, igual, com os soldados de pé. Caídos (na ronda) ou sem Quartel antes da luta, vem o comum."""
    t = abrir_grande(p, pasta)
    t.pg.reload()
    t.cena('Titulo')
    t.pg.wait_for_timeout(500)
    dedo(t, 640, 440)  # Continuar
    na_cena_da_defesa(t)
    d = t.pg.evaluate(ONDA)
    assert d['texto'] == 'Onda 1 de 1' and len(d['vivos']) == 6 and t.pg.evaluate(DE_PE) == [True] * 4, d
    assert t.dados()['postos']['vila']['ataque']['grande'] is True
    t.fechar()
    caem = "m.jogo.postos.vila.time.slice({}).forEach((s) => {{ s.dePe = false; s.lutas = 0; }})"
    for mudar, certo in (("m.cairSoldados('vila')", [None, 3, 8]), ("m.jogo.postos.vila.obras[2].danificada = true", [None, 3, 8]),
                         (caem.format(1), [None, 3, 8]), (caem.format(2), [True, 1, 7])):
        t = Tela(p, pasta, salvo_grande())
        d = t.pg.evaluate(f"import('/js/progresso.js').then((m) => {{ {mudar}; const l = m.lutaDaDefesa('vila'); return [l.grande ?? null, l.ondas.length, l.inimigos.length]; }})")
        assert d == certo, (mudar, d)
        t.fechar()


def campos_ataque_grande_salvo_antigo(p, pasta):
    """Ataque sem a marca é o normal, em três ondas; marca que não é `true` some; e na Floresta ela é ignorada."""
    for marca in (None, False, 1, 'sim'):
        t = Tela(p, pasta, salvo_grande(grande=marca))
        d = t.pg.evaluate("import('/js/progresso.js').then((m) => [m.jogo.postos.vila.ataque, m.lutaDaDefesa('vila').ondas.length])")
        assert d == [{'lugar': 1, 'elite': 'slime-geada'}, 3], (marca, d)
        t.fechar()
    for soldados, ondas in ((0, 3), (1, 3), (2, 1)):  # salvo já marcado grande: vale quem está de pé
        t = Tela(p, pasta, salvo_grande(soldados))
        d = t.pg.evaluate("import('/js/progresso.js').then((m) => [m.jogo.postos.vila.ataque.grande, m.lutaDaDefesa('vila').ondas.length])")
        assert d == [True, ondas], (soldados, d)
        t.fechar()
    floresta = posto_da_floresta({4: obra('serraria'), 5: obra('quartel', nivel=2)}, time=quem('mago', 'anao'), ataque=4)
    floresta['ataque']['grande'] = True
    t = Tela(p, pasta, salvo_campos(floresta=floresta, etapa=10, fim2Contado=True))
    d = t.pg.evaluate("import('/js/progresso.js').then((m) => [m.jogo.postos.floresta.ataque, m.lutaDaDefesa('floresta').ondas.length, m.lutaDaDefesa('floresta').grande ?? null])")
    assert d == [{'lugar': 4, 'elite': 'goblin-tormenta'}, 3, None], d
    t.fechar()


def campos_comida_floresta(p, pasta):
    """Havendo posto nos Campos, a tela do posto da Floresta mostra também a comida, só ícone e número; sem ele, é a de sempre."""
    serraria = posto_da_floresta({4: obra('serraria', desde=10**5, junto=0), 5: obra('quartel', nivel=2)}, madeira=999, time=CAIDOS)
    saldo = "(() => { const c = cena('Mapa').camada.find((o) => o.list && o.y === 84 && o.x > 800); return [c.list.map((o) => o.type === 'Text' ? o.text : o.texture.key), c.x + c.list.at(-1).x + c.list.at(-1).displayWidth / 2]; })()"
    for obras, comida in ((None, 0), ({1: obra('fazenda', desde=10**5, junto=0)}, 999)):
        for larg, alt in ((844, 390), (667, 375)):
            t = nos_campos(p, pasta, salvo_campos(obras, comida=comida, floresta=serraria, etapa=10, fim2Contado=True, torre='aberta', moedas=999999, junto_de=4),
                           viewport={'width': larg, 'height': alt}, device_scale_factor=2)
            no_lugar(t, 4)
            pecas, borda = t.pg.evaluate(saldo)
            certo = ['recurso-madeira', '999'] + (['recurso-comida', '999'] if obras else []) + ['icone-moeda', '999999']
            assert pecas == certo and borda <= 1225, (pecas, borda)
            assert 'Comida' not in t.pg.evaluate(ESCRITO)
            if obras:
                t.foto(f'campos-floresta-comida-{larg}')
                apertar(t, 'Voltar')
                t.pg.evaluate("(() => { const m = cena('Mapa'); m.abrirPosto(m.lugares[5]); })()")
                t.pg.wait_for_timeout(400)
                apertar(t, 'Soldados')
                t.foto(f'campos-floresta-soldados-{larg}')
            t.fechar()


def campos_parada(p, pasta):
    """O esquadrão para a menos de uma largura de soldado (40) da estrada nos três lugares, sem ninguém na frente da obra; com uma obra só, a volta é pela estrada."""
    mapa = json.loads((JOGO / 'dados/mapa.json').read_text(encoding='utf-8'))
    trechos = [(a, b) for linha in mapa['estradas'] for a, b in zip(linha, linha[1:])]

    def da_estrada(q):
        def um(a, b):
            dx, dy = b[0] - a[0], b[1] - a[1]
            k = max(0, min(1, ((q['x'] - a[0]) * dx + (q['y'] - a[1]) * dy) / (dx * dx + dy * dy)))
            return ((q['x'] - a[0] - k * dx) ** 2 + (q['y'] - a[1] - k * dy) ** 2) ** 0.5
        return min(um(a, b) for a, b in trechos)

    for lugar in (1, 2, 3):
        t = nos_campos(p, pasta, salvo_campos({lugar: obra('quartel', nivel=2)}, time=TIME_DE_PE, junto_de=lugar))
        t.ir('Mapa')
        arte_dos_campos(t)
        t.pg.wait_for_function("() => !!cena('Mapa').tropas?.vila", timeout=9000)
        parada, voltas, fila = t.pg.evaluate("""(i) => { const m = cena('Mapa'), tr = m.tropas.vila, p = m.lugares[i]; m.procurarBriga = () => {};
          const parada = m.peDaObra(p), voltas = [];
          for (let k = 0; k < 60; k++) { tr.rota = []; tr.x = parada.x; tr.y = parada.y; m.proximaObra(tr); voltas.push(tr.rota.at(-1)); }
          Object.assign(tr, parada);
          return [parada, voltas, tr.soldados.map((s) => { const q = m.pontoNaFila(tr, s); return [!m.obraNaFrente(q.x, q.y), Math.round(Math.abs(q.y - parada.y))]; })]; }""", lugar)
        assert da_estrada(parada) < 40, (lugar, parada, da_estrada(parada))
        assert all(livre and dy <= 6 for livre, dy in fila), (lugar, fila)
        assert all(v and da_estrada(v) < 40 for v in voltas) and len({(v['x'], v['y']) for v in voltas}) > 1, (lugar, voltas[:5])
        t.fechar()


# as clareiras da Floresta, olhadas no desenho: [x0, y0, x1, y1] onde nenhum pé fica sobre copa
CLAREIRAS = {4: (632, 770, 880, 860), 5: (490, 690, 650, 740), 6: (706, 645, 816, 695), 7: (495, 650, 652, 690)}


def floresta_parada(p, pasta, lugar, larg=844, alt=390):
    """Na Floresta a fila inteira para numa clareira, sem ninguém na frente da obra; com uma obra só, a volta fica na estrada dela, dentro da região."""
    time = [{'tipo': k, 'dePe': True, 'lutas': 0} for k in ('guerreiro', 'arqueiro', 'anao', 'mago')]
    x0, y0, x1, y1 = CLAREIRAS[lugar]
    so = {'floresta': posto_da_floresta({lugar: obra('quartel', nivel=2)}, time=time)}
    t = na_tela(p, pasta, salvo(versao=6, liberados=GRUPO, etapa=8, xp=todos(600), brasas=1, mapa=[560, 1120], mapaLargo=True, moedas=100, fim2Contado=True, postos=so), arte=False,
                viewport={'width': larg, 'height': alt}, device_scale_factor=2)
    t.pg.wait_for_function("() => !!cena('Mapa').tropas?.floresta", timeout=9000)
    fila, voltas, limpa = t.pg.evaluate("""(i) => { const m = cena('Mapa'), tr = m.tropas.floresta, p = m.lugares[i]; m.procurarBriga = () => {}; m.largarBriga();
      const parada = m.peDaObra(p), voltas = [], terra = m.abertas.find((a) => a.id === 'floresta').terra;
      for (let k = 0; k < 60; k++) { tr.rota = []; Object.assign(tr, parada); m.proximaObra(tr); voltas.push(tr.rota.at(-1) ?? parada); }
      Object.assign(tr, parada, { rota: [], espera: 1e9, obra: i });
      const fila = tr.soldados.map((s) => { const q = m.pontoNaFila(tr, s); return [Math.round(q.x), Math.round(q.y)]; });
      m.soltos.forEach((s) => s.u.spr.setVisible(false)); for (let k = 0; k < 400; k++) m.andarEsquadrao(50);
      const c = m.cameras.main; c.stopFollow(); c.centerOn(660, 650);
      return [fila, voltas.map((v) => [v.x, v.y, terra.contains(v.x, v.y)]), fila.every(([x, y]) => !m.obraNaFrente(x, y))]; }""", lugar)
    assert all(x0 <= a <= x1 and y0 <= b <= y1 for a, b in fila) and limpa, (lugar, fila)
    assert all(dentro for *_, dentro in voltas) and len({(a, b) for a, b, _ in voltas}) > 1, (lugar, voltas[:5])
    t.pg.wait_for_timeout(400)
    t.foto(f'floresta-parada-{lugar}-{larg}')
    t.fechar()


def campos_fotos_mapa(p, pasta, larg, alt):
    """O mapa dos Campos com as três obras, o grupo de heróis ao lado, os soldados parados em cada uma; a Fazenda danificada; a defesa com o Slime de Geada."""
    tam = {'viewport': {'width': larg, 'height': alt}, 'device_scale_factor': 2}
    cheio = {1: obra('fazenda', nivel=2, desde=10**5, junto=0), 2: obra('quartel', nivel=2), 3: obra('mirante')}
    olhar = "(() => { const c = cena('Mapa').cameras.main; c.stopFollow(); c.centerOn(780, 1050); })()"
    t = nos_campos(p, pasta, salvo_campos(cheio, time=TIME_DE_PE, mapa=[560, 1120]), **tam)
    t.ir('Mapa')
    arte_dos_campos(t)
    t.pg.wait_for_function("() => !!cena('Mapa').tropas?.vila", timeout=9000)
    t.pg.evaluate(olhar)
    for lugar in (1, 2, 3):
        t.pg.evaluate("""(i) => { const m = cena('Mapa'), tr = m.tropas.vila; m.procurarBriga = () => {}; m.largarBriga(); m.soltos.forEach((s) => s.u.spr.setVisible(false));
          Object.assign(tr, m.peDaObra(m.lugares[i]), { rota: [], espera: 1e9, obra: i }); for (let k = 0; k < 400; k++) m.andarEsquadrao(50); }""", lugar)
        t.pg.wait_for_timeout(400)
        t.foto(f'campos-mapa-ronda{lugar}-{larg}')
    t.fechar()
    ruim = {1: obra('fazenda', desde=10**5, junto=0, danificada=True), 2: obra('quartel', nivel=2), 3: obra('mirante')}
    t = nos_campos(p, pasta, salvo_campos(ruim, comida=20, mapa=[560, 1120]), **tam)
    t.pg.evaluate(olhar)
    t.pg.wait_for_timeout(500)
    t.foto(f'campos-danificada-mapa-{larg}')
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.abrirPosto(m.lugares[1]); })()")
    t.pg.wait_for_timeout(500)
    t.foto(f'campos-danificada-tela-{larg}')
    t.fechar()
    # o ataque grande no começo e no meio; o Slime de Geada é o elite dele
    t = abrir_grande(p, pasta, torres=2, **tam)
    t.foto(f'campos-grande-inicio-{larg}')
    t.pg.evaluate("acelerar(3); autoTatico(); 0")
    t.pg.wait_for_function("() => cena('Tatico').rodada >= 2 && !cena('Tatico').ocupado", timeout=20000)
    t.foto(f'campos-grande-meio-{larg}')
    t.fechar()
    t = abrir_grande(p, pasta, torres=2, **tam)  # de novo, parado: o Geada sozinho no meio do campo
    t.pg.evaluate("for (const u of S.vivos(false)) if (u.tex !== 'slime-geada') { u.vivo = false; u.spr.setVisible(false); } por(S.vivos(false)[0], 6, 3); 0")
    t.pg.wait_for_timeout(500)
    t.foto(f'campos-geada-{larg}')
    t.fechar()


PARTES.update({'campos-ataque-grande-sorteio': campos_ataque_grande_sorteio,
               **{f'campos-ataque-grande-{n}': partial(campos_ataque_grande_soldados, soldados=n) for n in (2, 4)},
               'campos-ataque-grande-pouco': campos_ataque_grande_pouco,
               **{f'campos-ataque-grande-{c}': partial(campos_ataque_grande_fim, como=c) for c in ('vencer', 'perder', 'largar')},
               'campos-ataque-grande-retomar': campos_ataque_grande_retomar, 'campos-ataque-grande-salvo-antigo': campos_ataque_grande_salvo_antigo,
               'campos-comida-floresta': campos_comida_floresta, 'campos-parada': campos_parada, **{f'floresta-parada-{n}': partial(floresta_parada, lugar=n) for n in CLAREIRAS},
               'campos-fotos-mapa-844': partial(campos_fotos_mapa, larg=844, alt=390), 'campos-fotos-mapa-667': partial(campos_fotos_mapa, larg=667, alt=375)})


# ---- a torre do jogador na defesa ----
SETE_NA_DEFESA = ['warrior', 'mage', 'rogue', 'dwarf', 'priestess', 'necromancer', 'paladin']
# o que a torre pintada cobre na tela do jogo: a barra do topo, a obra e o corpo de cada herói que ela desenha por cima
TORRE_NA_TELA = """(() => { const s = S, caixa = (o, l = 1) => { const w = o.displayWidth * l, h = o.displayHeight; return [o.x - w / 2, o.y - h, o.x + w / 2, o.y]; };
  const cruza = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
  return s.vigias.map((v) => { const t = caixa(v.spr, 0.92), herois = s.vivos(true).filter((u) => cruza(t, [u.spr.x - 26, u.spr.y - u.alt, u.spr.x + 26, u.spr.y + 14]));
    return { alt: Math.round(v.spr.displayHeight), barra: cruza(t, [440, 56, 840, 82]), obra: cruza(t, caixa(s.obra.spr)), cobre: herois.filter((u) => u.spr.depth <= v.spr.depth).map((u) => u.cls),
      encostados: herois.length, sombra: v.sombra.depth < v.spr.depth, fundo: v.spr.depth > s.marcas.depth }; }); })()"""


# na defesa entram quatro; a Sacerdotisa e o Necromante nascem ao lado das duas casas de sempre
COM_OS_DOIS, OS_OUTROS = ['warrior', 'dwarf', 'priestess', 'necromancer'], ['warrior', 'mage', 'rogue', 'dwarf']


def com_grupo(s, grupo):
    "O salvo com os sete liberados e `grupo` escolhido."
    d = json.loads(s)
    d.update(grupo=grupo, liberados=SETE_NA_DEFESA, xp=dict.fromkeys(SETE_NA_DEFESA, 950), brasas=3, ouvidas=list(REVELADO))  # o Necromante pede a 3ª brasa
    return json.dumps(d)


def abrir_torre(p, pasta, onde, torres, casas=None, soldados=0, grande=None, grupo=COM_OS_DOIS, **ctx):
    if onde == 'vila':
        time = [{'tipo': x, 'dePe': True} for x in ('guerreiro', 'arqueiro')[:soldados]]
        obras = {1: obra('fazenda', desde=10**5, junto=0), **({2: obra('quartel', nivel=2)} if soldados else {})}
        s = salvo_campos(obras, torres=torres, time=time, ataque=1, grande=grande)
    else:
        s = salvo_tela({4: obra('serraria')}, torres=torres, ataque=4)
    t = Tela(p, pasta, com_grupo(s, grupo), **ctx)
    t.pg.wait_for_timeout(300)
    t.pg.evaluate("(() => { for (const s of jogo.scene.getScenes(true)) s.scene.stop(); })()")
    t.pg.wait_for_timeout(80)
    t.pg.evaluate("([defesa, torres]) => { jogo.scene.start('Tatico', { defesa, ...(torres && { torres }) }); }", [onde, casas])
    na_cena_da_defesa(t)
    return t


def campos_defesa_torre(p, pasta):
    """Nas duas regiões, nas quatro casas: a torre é bem maior que o herói, não cobre herói, obra nem a barra do topo."""
    for onde in ('vila', 'floresta'):
        for casas, grupo in [(c, g) for c in ([[1, 0], [1, 6]], [[5, 1], [5, 5]]) for g in (COM_OS_DOIS, OS_OUTROS)]:
            t = abrir_torre(p, pasta, onde, 2, casas, grupo=grupo)
            assert sorted(t.pg.evaluate("S.vivos(true).map((u) => u.cls)")) == sorted(grupo) and t.pg.evaluate("S.vigias.map((v) => [v.c, v.r])") == casas
            r = t.pg.evaluate(TORRE_NA_TELA)
            maior = t.pg.evaluate("Math.max(...S.vivos(true).map((u) => u.alt))")
            for v in r:
                assert 155 <= v['alt'] <= 180 and v['alt'] > 1.5 * maior and not v['barra'] and not v['obra'] and v['cobre'] == [] and v['sombra'] and v['fundo'], (onde, casas, v, maior)
            t.fechar()


def defesa_torre_fotos(p, pasta, larg, alt):
    tam = {'viewport': {'width': larg, 'height': alt}, 'device_scale_factor': 2}
    for onde, nome in (('vila', 'campos'), ('floresta', 'floresta')):
        for torres, casas in ((1, None), (2, None), (2, [[5, 1], [5, 5]])):
            t = abrir_torre(p, pasta, onde, torres, casas, **tam)
            t.foto(f"defesa-torre-{nome}-{torres}{'-frente' if casas else ''}-{larg}")
            t.fechar()
    t = abrir_torre(p, pasta, 'vila', 2, soldados=2, grande=True, **tam)
    assert t.pg.evaluate("S.vivos(false).length") == 7  # o máximo: com menos de 2 soldados não há ataque grande
    t.foto(f'defesa-torre-grande-7-{larg}')
    t.fechar()


PARTES.update({'campos-defesa-torre': campos_defesa_torre,
               'defesa-torre-fotos-844': partial(defesa_torre_fotos, larg=844, alt=390), 'defesa-torre-fotos-667': partial(defesa_torre_fotos, larg=667, alt=375)})


# O medidor troca o desenho por vazio: se um dublê esquecer o que o golpe guarda, um monstro da defesa nunca bate e a medição mente.
def medidor_monstros_batem(p, pasta):
    for caso in ('Campos t', 'Grande t', 'Posto t', 'Ruinas t'):
        r = subprocess.run(['node', 'testes/medir.mjs', '40', caso, 'padrao'], cwd=JOGO, capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stderr[-600:]
        assert r.stdout.count('vitórias') >= 27, r.stdout[-600:]


PARTES['medidor-monstros-batem'] = medidor_monstros_batem


# ---- os seis monstros da Montanha, da Cidade Arcana e do Vulcão ----
NOVOS = {'montanha': ['ghost-wraith', 'ice-elemental', 'ghost-wraith'], 'arcana': ['dark-knight', 'shadow-stalker', 'dark-knight'], 'vulcao': ['fire-elemental', 'blue-flame-elemental', 'fire-elemental']}


def preparar_novos(p, pasta, regiao, **k):
    "Os três de uma região em campo, a luta parada, como em `preparar_mina`: `soltar(monstro, golpe, alvo)` devolve o que cada herói perdeu."
    t = Tela(p, pasta, salvo(versao=4, etapa=12, xp=3400, torre='aberta', **k))
    emboscada(t, NOVOS[regiao], False, regiao)
    t.pg.evaluate(TURNOS_0)
    t.pg.wait_for_timeout(700)
    t.pg.evaluate("""(async () => { window.D = await import('/js/dados.js'); window.M = await import('/js/monstros.js'); window.V = await import('/js/previsto.js');
      for (const u of S.herois) u.vida = u.max = 9000; [window.a, window.b] = S.inimigos; for (const e of S.inimigos) { e.golpe = null; e.depois = []; }
      const real = Math.random; // o dano sai sem sorteio
      Math.random = () => (new Error().stack.includes('/js/dados.js') ? 0.5 : real());
      window.soltar = async (e, id, alvo, aparo = false, mais = {}) => { for (const h of S.herois) { h.vida = 9000; h.spr.setAlpha(1); } const x = S.executar(e, { id, alvo, ...mais }); if (aparo) S.toque = 1e12; await x;
        return Object.fromEntries(S.herois.map((h) => [h.cls, 9000 - h.vida])); };
      window.sorteados = (e, monstros) => { const out = new Set(); let n = 0; const antes = Math.random; Math.random = () => (n++ % 97) / 97;
        for (let i = 0; i < 300; i++) out.add(M.decidir(e, { herois: S.herois, monstros }).id); Math.random = antes; return [...out].sort(); };
      window.bate = (e, k, h) => D.danoEm(h, Math.round(D.ataqueDe(e) * k));
      S.esconder(); acelerar(3); })()""")
    t.pg.wait_for_function('() => !!window.sorteados', timeout=5000)
    return t


def pesado_cancelado(t, quem, golpe):
    "O golpe erguido só ergue na primeira vez; o golpe no peito cancela."
    assert sum(t.pg.evaluate(f"soltar({quem}, '{golpe}', h.mage)").values()) == 0, 'bateu sem erguer'
    t.pg.evaluate(f"{quem}.golpe = {{ id: '{golpe}', alvo: h.mage, erguido: true }}; {quem}.firme = false; {quem}.fechadas.clear(); 0")
    t.pg.evaluate(f"S.sentir({quem}, 'nucleo')")
    assert t.pg.evaluate(f"[{quem}.golpe, {quem}.firme]") == [None, True]
    t.pg.evaluate(f"{quem}.fechadas.clear(); {quem}.firme = false; 0")


def novos_montanha(p, pasta):
    """Garra, Sugar alma (MP, aparo, defesa, uma vez por rodada), Garras de gelo e Congelar (atordoa, defesa, Purificar, aparo, peito)."""
    t = preparar_novos(p, pasta, 'montanha')
    r = t.pg.evaluate("soltar(a, 'espectral', h.dwarf)")
    assert r['dwarf'] == t.pg.evaluate("bate(a, 1.2, h.dwarf)") and sum(r.values()) == r['dwarf'], r
    # Sugar alma: sem ninguém com MP não sai; com MP, vai em quem tem mais
    t.pg.evaluate("for (const u of S.herois) u.mp = 0; 0")
    assert t.pg.evaluate("sorteados(a, S.inimigos)") == ['espectral']
    t.pg.evaluate("h.mage.mp = 20; h.rogue.mp = 5; 0")
    assert t.pg.evaluate("sorteados(a, S.inimigos)") == ['espectral', 'sugar']
    assert t.pg.evaluate("""(() => { const r = Math.random; Math.random = () => 0; const l = M.completar(Object.assign(a, { golpe: { id: 'sugar', alvo: h.mage }, cargasMax: 3 }), { herois: S.herois, monstros: S.inimigos });
      Math.random = r; a.golpe = null; return l.map((g) => g.id); })()""") == ['espectral', 'espectral'], 'sugou duas vezes na mesma vez'
    r = t.pg.evaluate("soltar(a, 'sugar', h.mage)")
    assert r['mage'] == t.pg.evaluate("bate(a, 0.7, h.mage)") and t.pg.evaluate("h.mage.mp") == 12, (r, t.pg.evaluate("h.mage.mp"))
    t.pg.evaluate("h.mage.mp = 3; soltar(a, 'sugar', h.mage)")
    assert t.pg.evaluate("h.mage.mp") == 0, 'o MP passou de zero'
    t.pg.evaluate("h.mage.mp = 20; soltar(a, 'sugar', h.mage, true)")
    assert t.pg.evaluate("h.mage.mp") == 20, 'o aparo não salvou o MP'
    t.pg.evaluate("h.mage.defendendo = true; soltar(a, 'sugar', h.mage)")
    assert t.pg.evaluate("h.mage.mp") == 20, 'defender não salvou o MP'
    t.pg.evaluate("h.mage.defendendo = false; h.mage.spr.play('mage-idle'); 0")
    r = t.pg.evaluate("soltar(b, 'geada', h.dwarf)")
    assert r['dwarf'] == t.pg.evaluate("bate(b, 1.2, h.dwarf)"), r
    # Congelar
    assert t.pg.evaluate("sorteados(b, S.inimigos)") == ['congelar', 'geada'] and t.pg.evaluate("M.tomaVez({ id: 'congelar' }) && M.prepara({ id: 'congelar' })")
    pesado_cancelado(t, 'b', 'congelar')
    erguido = "soltar(b, 'congelar', h.mage, {aparo}, {{ erguido: true }})"
    r = t.pg.evaluate(erguido.format(aparo='false'))
    assert r['mage'] == t.pg.evaluate("bate(b, 1.9, h.mage)") and t.pg.evaluate("h.mage.atordoado"), r
    t.pg.evaluate("h.mage.atordoado = false; h.mage.efeitos.purificar = true; 0")
    t.pg.evaluate(erguido.format(aparo='false'))
    assert not t.pg.evaluate("h.mage.atordoado"), 'Purificar não impediu'
    t.pg.evaluate("h.mage.efeitos.purificar = false; h.mage.defendendo = true; 0")
    t.pg.evaluate(erguido.format(aparo='false'))
    assert not t.pg.evaluate("h.mage.atordoado"), 'defender não impediu'
    t.pg.evaluate("h.mage.defendendo = false; h.mage.spr.play('mage-idle'); 0")
    assert sum(t.pg.evaluate(erguido.format(aparo='true')).values()) == 0 and not t.pg.evaluate("h.mage.atordoado")
    t.fechar()


def novos_arcana(p, pasta):
    """Quebra-escudo (derruba a defesa, procura quem defende), Montante, Rasgo duplo (um aparo anula os dois) e Sumir na sombra."""
    t = preparar_novos(p, pasta, 'arcana')
    assert t.pg.evaluate("sorteados(a, S.inimigos)") == ['montante', 'quebra']
    t.pg.evaluate("h.dwarf.defendendo = true; 0")
    alvos = t.pg.evaluate("""(() => { const out = {}; for (let i = 0; i < 300; i++) { const g = M.decidir(a, { herois: S.herois, monstros: S.inimigos }); if (g.id === 'quebra') out[g.alvo.cls] = (out[g.alvo.cls] ?? 0) + 1; } return out; })()""")
    assert alvos['dwarf'] > 0.5 * sum(alvos.values()), alvos
    cheio = t.pg.evaluate("h.dwarf.defendendo = false; bate(a, 1.2, h.dwarf)")
    r = t.pg.evaluate("h.dwarf.defendendo = true; soltar(a, 'quebra', h.dwarf)")
    assert r['dwarf'] == cheio and not t.pg.evaluate("h.dwarf.defendendo"), (r, cheio)
    r = t.pg.evaluate("h.dwarf.defendendo = true; soltar(a, 'quebra', h.dwarf, true)")
    assert r['dwarf'] == 0 and t.pg.evaluate("h.dwarf.defendendo"), 'o aparo não salvou a defesa'
    t.pg.evaluate("h.dwarf.defendendo = false; h.dwarf.spr.play('dwarf-idle'); 0")
    pesado_cancelado(t, 'a', 'montante')
    r = t.pg.evaluate("soltar(b, 'rasgo', h.mage)")
    assert r['mage'] == 2 * t.pg.evaluate("bate(b, 0.7, h.mage)") and sum(r.values()) == r['mage'], r
    assert t.pg.evaluate("V.danoPrevisto(b, { id: 'rasgo', alvo: h.mage }, 4)") == r['mage']
    assert sum(t.pg.evaluate("soltar(b, 'rasgo', h.mage, true)").values()) == 0, 'um aparo não anulou os dois'
    # Sumir na sombra
    assert t.pg.evaluate("sorteados(b, S.inimigos)") == ['rasgo', 'sombra']
    t.pg.evaluate("soltar(b, 'sombra')")
    assert t.pg.evaluate("b.sombra") and t.pg.evaluate("sorteados(b, S.inimigos)") == ['rasgo']
    t.pg.wait_for_timeout(400)
    t.foto('novos-sombra')
    perde = "([tipo, parte]) => {{ b.vida = 9000; b.fechadas.clear(); b.sombra = {s}; S.golpearMonstro(b, 100, tipo, parte); return [9000 - b.vida, b.sombra]; }}"
    for tipo, parte, esperado in (('corte', 'nucleo', [50, True]), ('corte', 'base', [50, True]), ('corte', 'cabeca', [100, False]), ('fogo', 'nucleo', [100, False]), ('corte', None, [100, True])):
        r = t.pg.evaluate(perde.format(s='true'), [tipo, parte])
        assert r == esperado, (tipo, parte, r)
    t.pg.evaluate("b.vida = 9000; b.sombra = true; b.golpe = null; b.depois = []; S.ativo = b; S.vezDoInimigo(b); 0")
    t.pg.wait_for_function('() => !b.sombra', timeout=8000)
    t.fechar()


def novos_vulcao(p, pasta):
    """Labareda em dois, Explosão (ergue, todos, um aparo ou o peito cancelam), Chama azul (fura a armadura) e Avivar."""
    t = preparar_novos(p, pasta, 'vulcao')
    r = t.pg.evaluate("soltar(a, 'labareda', h.mage)")
    assert r['mage'] == t.pg.evaluate("bate(a, 0.75, h.mage)") and sum(1 for x in r.values() if x) == 2, r
    assert sum(t.pg.evaluate("soltar(a, 'labareda', h.mage, true)").values()) == 0, 'o aparo não cancelou para os dois'
    assert t.pg.evaluate("sorteados(a, S.inimigos)") == ['explosao', 'labareda']
    pesado_cancelado(t, 'a', 'explosao')
    r = t.pg.evaluate("soltar(a, 'explosao', h.mage, false, { erguido: true })")
    esperado = t.pg.evaluate("Object.fromEntries(S.herois.map((u) => [u.cls, bate(a, 1.3, u)]))")
    assert r == esperado and all(r.values()), (r, esperado)
    assert sum(t.pg.evaluate("soltar(a, 'explosao', h.mage, true, { erguido: true })").values()) == 0, 'o aparo não cancelou para todos'
    # Chama azul: a armadura não vale, a defesa vale
    normal, fura = t.pg.evaluate("h.mage.protecao = 0.3; [bate(b, 0.9, h.mage), D.danoEm(h.mage, Math.round(b.atk * 0.9), { furaArmadura: true })]")
    assert fura > normal, (normal, fura)
    assert t.pg.evaluate("soltar(b, 'chama-azul', h.mage)")['mage'] == fura
    assert t.pg.evaluate("V.danoPrevisto(b, { id: 'chama-azul', alvo: h.mage }, 4)") == fura
    meio = t.pg.evaluate("h.mage.defendendo = true; D.danoEm(h.mage, Math.round(b.atk * 0.9), { furaArmadura: true })")
    assert t.pg.evaluate("soltar(b, 'chama-azul', h.mage)")['mage'] == meio
    t.pg.evaluate("h.mage.defendendo = false; h.mage.spr.play('mage-idle'); h.mage.protecao = 0; 0")
    # Avivar: o Grito, em azul
    assert t.pg.evaluate("sorteados(b, S.inimigos)") == ['avivar', 'chama-azul'] and t.pg.evaluate("sorteados(b, [b])") == ['chama-azul']
    t.pg.evaluate("soltar(b, 'avivar')")
    assert t.pg.evaluate("S.inimigos.map((e) => [e.grito ?? 0, e.gritoDe])") == [[2, 'avivar'], [0, None], [2, 'avivar']]
    assert t.pg.evaluate("D.ataqueDe(a) / a.atk") == 1.25 and t.pg.evaluate("sorteados(b, S.inimigos)") == ['chama-azul']
    t.pg.wait_for_timeout(300)
    t.foto('novos-avivar')
    t.fechar()


def novos_cenario(p, pasta, regiao):
    """Cada região nova com o seu fundo na luta e no resultado, os nomes livres; a arena entra pela região, e não pelo lugar do monstro."""
    t = Tela(p, pasta, salvo_cidades(mapa=[2700, 400]))
    fundos = "(n) => cena(n).children.list.filter((o) => o.type === 'Image' && o.texture.key.startsWith('regiao-')).map((o) => o.texture.key)"
    emboscada(t, NOVOS[regiao], False, regiao)
    t.pg.evaluate('acelerar(3)')
    t.pg.wait_for_function(MENU, timeout=15000)
    t.pg.evaluate('acelerar(1)')
    t.pg.wait_for_timeout(900)
    assert t.pg.evaluate(fundos, 'Turnos') == [f'regiao-{regiao}'], (regiao, t.pg.evaluate(fundos, 'Turnos'))
    assert not t.pg.evaluate(NOMES_RUINS), t.pg.evaluate(NOMES_RUINS)
    t.foto(f'novos-{regiao}')
    t.pg.evaluate("(() => { const s = cena('Turnos'); s.proximo = () => {}; s.inimigos.forEach((e) => { e.vivo = false; }); s.esconder(); acelerar(4); s.encerrar(); })()")
    t.cena('Resultado')
    assert t.pg.evaluate(fundos, 'Resultado') == [f'regiao-{regiao}'], t.pg.evaluate(fundos, 'Resultado')
    t.fechar()


def novos_emboscada(p, pasta):
    """Emboscada de quatro na Cidade Arcana: tudo na tela, sem nome por cima de outro."""
    t = Tela(p, pasta, salvo_cidades(mapa=[2700, 1000]))
    emboscada(t, ['dark-knight', 'shadow-stalker', 'dark-knight', 'shadow-stalker'], True, 'arcana')
    t.pg.evaluate('acelerar(3)')
    t.pg.wait_for_function(MENU, timeout=15000)
    t.pg.evaluate('acelerar(1)')
    t.pg.wait_for_timeout(900)
    t.foto('novos-emboscada')
    assert not t.pg.evaluate(NOMES_RUINS), t.pg.evaluate(NOMES_RUINS)
    t.fechar()


def novos_sons(p, pasta):
    """Os dezoito sons carregam; o ataque, o dano e a queda de cada um são os dele, e não os de sempre."""
    t = preparar_novos(p, pasta, 'vulcao')
    nomes = [f'{n}-{q}' for n in ('espectro', 'gelo', 'cavaleiro', 'espreitador', 'fogo', 'azul') for q in ('ataque', 'dano', 'queda')]
    assert t.pg.evaluate("(l) => l.filter((n) => !cena('Turnos').cache.audio.exists(`som-${n}`))", nomes) == []
    t.pg.evaluate("(() => { window.tocados = []; const som = S.sound, antes = som.play.bind(som); som.play = (k, c) => { tocados.push(k); return antes(k, c); }; })()")
    t.pg.evaluate("soltar(b, 'chama-azul', h.mage)")
    t.pg.wait_for_timeout(100)
    t.pg.evaluate("b.vida = 9000; S.golpearMonstro(b, 10, 'corte'); 0")
    t.pg.wait_for_timeout(150)
    t.pg.evaluate("b.vida = 1; S.golpearMonstro(b, 10, 'corte'); 0")
    t.pg.wait_for_timeout(150)
    tocados = t.pg.evaluate("tocados")
    assert {'som-azul-ataque', 'som-azul-dano', 'som-azul-queda'} <= set(tocados) and 'som-tapa' in tocados and 'som-espada' not in tocados, tocados
    t.fechar()


def novos_livro(p, pasta):
    """Com as sete regiões, o Dano Mestre chega a 35% e as colunas cabem no quadro, sem sair da tela."""
    abates = {**ABATIDOS, **{m: 40 for g in NOVOS.values() for m in g}}
    t = Tela(p, pasta, salvo(etapa=16, abates=abates))
    abrir_livro(t)
    d = t.pg.evaluate(LIVRO)
    assert [r['monstros'] for r in d['regioes']][4:] == [['ghost-wraith', 'ice-elemental'], ['dark-knight', 'shadow-stalker'], ['fire-elemental', 'blue-flame-elemental']], d['regioes']
    fora = t.pg.evaluate("""(() => { const s = cena('Livro'), todos = (l) => l.flatMap((o) => o.list ? todos(o.list) : [o]);
      return todos(s.children.list).filter((o) => (o.type === 'Image' || o.type === 'Text') && o.visible).map((o) => [o.texture?.key ?? o.text, o.getBounds()]).filter(([, b]) => b.x < 0 || b.right > 1280 || b.y < 0 || b.bottom > 720).map(([n]) => n); })()""")
    assert not fora, fora
    t.foto('novos-livro')
    t.fechar()


PARTES.update({f'novos-{f.__name__.split("_")[1]}': f for f in (novos_montanha, novos_arcana, novos_vulcao, novos_emboscada, novos_sons, novos_livro)})
PARTES.update({f'novos-cenario-{r}': partial(novos_cenario, regiao=r) for r in NOVOS})


# Quatro dos novos, com os nomes mais compridos: a mesma conferência das emboscadas (nada por cima de monstro, nome ou outro anúncio).
PARTES.update({f'novos-quatro-{r}': partial(emboscada_fotos, grupo=[*NOVOS[r][:2], *NOVOS[r][:2]], nome=r, regiao=r) for r in NOVOS})


def novos_folhas(p, pasta, regiao):
    """As folhas em cada golpe dos dois: o impacto no quadro certo, a vez acaba no parado (ou de braço erguido), sem imagem antiga; a queda some."""
    t = preparar_novos(p, pasta, regiao)
    t.pg.evaluate("""import('/js/folhas.js').then((f) => { window.F = f; window.poses = [];
      // a cada golpe, o que o monstro mostra: a animação em cada quadro da tela, e o quadro na hora em que o herói perde vida
      window.seguir = (e) => { poses = []; const anota = () => { const k = e.spr.texture.key.startsWith('folha-') ? e.spr.anims.currentAnim?.key.replace(`folha-${e.tex}-`, '') : `solta:${e.spr.texture.key}`;
        if (poses.at(-1) !== k) poses.push(k); }; S.events.on('postupdate', anota); window.parar = () => S.events.off('postupdate', anota); }; })""")
    t.pg.wait_for_function('() => !!window.seguir', timeout=3000)
    assert t.pg.evaluate("S.inimigos.every((e) => F.temFolha(e.spr, e.tex, 'golpe') && e.spr.texture.key === `folha-${e.tex}-parado`)")
    t.pg.evaluate('acelerar(1)')
    golpes = {'montanha': [('a', 'espectral'), ('a', 'sugar'), ('b', 'geada'), ('b', 'congelar')], 'arcana': [('a', 'quebra'), ('a', 'montante'), ('b', 'rasgo'), ('b', 'sombra')],
              'vulcao': [('a', 'labareda'), ('a', 'explosao'), ('b', 'chama-azul'), ('b', 'avivar')]}[regiao]
    for quem, golpe in golpes:
        pesado = golpe in ('congelar', 'montante', 'explosao')
        if pesado:  # ergue numa vez, e o braço fica no alto
            t.pg.evaluate(f"seguir({quem}); soltar({quem}, '{golpe}', h.mage).then(() => 0)")
            t.pg.wait_for_timeout(300)
            r = t.pg.evaluate(f"parar(); [poses, {quem}.spr.anims.currentAnim.key, naPose({quem}, 'armar'), {quem}.spr.anims.getProgress()]")
            assert r[1].endswith('golpe-armar') and r[2] and r[3] == 1 and r[0][-1] == 'golpe-armar', (golpe, r)
        t.pg.evaluate(f"""(() => {{ const e = {quem}; seguir(e); window.batidas = []; window.voltou = false;
          const olha = () => {{ voltou ||= !!e.spr.anims.currentAnim?.key.endsWith('golpe-armar') && e.spr.anims.getProgress() < 1; if (S.herois.some((u) => u.vida < 9000) && !batidas.length) batidas.push([e.spr.anims.currentAnim?.key.split('-golpe-')[1], e.spr.anims.getProgress()]); }};
          S.events.on('postupdate', olha); window.vai = soltar(e, '{golpe}', h.mage, false, {{ erguido: {str(pesado).lower()} }}).then(() => S.events.off('postupdate', olha)); }})()""")
        t.pg.evaluate('vai.then(() => 0)')
        t.pg.wait_for_timeout(450)
        r = t.pg.evaluate(f"parar(); [poses, batidas, {quem}.spr.texture.key, {quem}.spr.alpha, {quem}.spr.anims.isPlaying, Math.round({quem}.spr.x - {quem}.casa.x), {quem}.tex]")
        vistas, batidas, textura, alfa, tocando, fora, tex = r
        assert not [v for v in vistas if v.startswith('solta:')], (golpe, vistas)
        assert textura == f'folha-{tex}-parado' and alfa == 1 and tocando and abs(fora) < 2, (golpe, r)
        if golpe in ('sombra', 'avivar'):
            assert 'golpe-armar' in vistas and not batidas, (golpe, r)
        else:  # o dano sai com o gesto de bater já quase no fim
            assert batidas and batidas[0][0] == 'bater' and batidas[0][1] >= 0.5, (golpe, batidas)
        if golpe == 'rasgo':
            assert vistas.count('golpe-bater') == 2 and vistas.count('golpe-armar') == 2, vistas
        if pesado:
            assert not t.pg.evaluate('voltou'), (golpe, 'o braço voltou ao começo do gesto')
    # o dano com o braço erguido volta para ele, e a queda some até o fim
    t.pg.evaluate("for (const u of [a, b]) { u.vida = 9000; u.base = null; } seguir(a); S.golpearMonstro(a, 10, 'corte'); 0")
    t.pg.wait_for_timeout(600)
    r = t.pg.evaluate('parar(); poses')
    assert 'dano-dano' in r and r[-1] == 'parado-parado', r
    for quem in ('a', 'b'):
        t.pg.evaluate(f"seguir({quem}); {quem}.vida = 1; S.golpearMonstro({quem}, 99, 'corte'); 0")
        t.pg.wait_for_timeout(1600)
        r = t.pg.evaluate(f"parar(); [poses, {quem}.spr.alpha, {quem}.spr.texture.key, {quem}.tex]")
        assert [v for v in r[0] if v.startswith('caido')] == ['caido-caido', 'caido-chao-caido-chao'] and r[1] == 0 and r[2] == f'{r[3]}-caido', (quem, r)
    t.fechar()


PARTES.update({f'novos-folhas-{r}': partial(novos_folhas, regiao=r) for r in NOVOS})


# na tela: o que está anunciado (textos, retratos e ícones), e onde ficam os botões do alto
ANUNCIADO = """(() => { const s = cena('Turnos'), v = s.cameras.main.worldView, z = s.cameras.main.zoom, tela = (b) => ({ x: (b.x - v.x) * z, y: (b.y - v.y) * z, right: (b.right - v.x) * z, bottom: (b.bottom - v.y) * z });
  const doMonstro = s.inimigos.flatMap((e) => [e.aviso, e.rosto, e.previsto, ...(e.menores ?? []).flatMap((m) => [m.rosto, m.dano])].filter((o) => o?.visible));
  const icones = s.children.list.filter((o) => o.visible && o.depth === 5001 && o.texture?.key.startsWith('luta-'));
  return { itens: [...doMonstro, ...icones].map((o) => [o.text ?? o.texture.key, tela(o.getBounds())]),
    selos: icones.filter((o) => o.texture.key.startsWith('luta-selo-')).map((o) => [o.texture.key, tela(o.getBounds())]),
    nomes: s.inimigos.map((e) => [e.rotulo.text, tela(e.rotulo.getBounds())]), barras: s.inimigos.map((e) => ['barra', tela({ x: e.casa.x - 55, y: e.casa.y + 8, right: e.casa.x + 55, bottom: e.casa.y + 18 })]) }; })()"""
# os golpes mais compridos, cada um num herói: dois de cada com quatro em campo (são as cargas deles)
ARMAR = """(g) => { const s = cena('Turnos'), h = s.herois; s.inimigos.forEach((e, i) => { const ids = g[e.tex]; e.golpe = { id: ids[0], alvo: h[0] }; e.depois = [{ id: ids[1], alvo: h[1] }]; }); }"""
COMPRIDOS = {'ghost-wraith': ['espectral', 'sugar'], 'ice-elemental': ['geada', 'geada'], 'dark-knight': ['montante', 'quebra'], 'shadow-stalker': ['rasgo', 'rasgo'],
             'fire-elemental': ['labareda', 'labareda'], 'blue-flame-elemental': ['chama-azul', 'chama-azul']}


def cruzam(a, b):
    return min(a['right'], b['right']) - max(a['x'], b['x']) > 4 and min(a['bottom'], b['bottom']) - max(a['y'], b['y']) > 4


def novos_telas(p, pasta, regiao, larg=1280, alt=720):
    """Emboscada de quatro no menu: nenhum anúncio sob os botões do alto; o Montante do Cavaleiro com o ícone dele; o selo de estado sem tocar no vizinho."""
    t = Tela(p, pasta, salvo(versao=4, etapa=12, xp=3400, torre='aberta'), viewport={'width': larg, 'height': alt})
    grupo = [*NOVOS[regiao][:2], *NOVOS[regiao][:2]]
    emboscada(t, grupo, True, regiao)
    t.pg.evaluate('acelerar(4)')
    t.pg.wait_for_function(MENU, timeout=15000)
    t.pg.evaluate('acelerar(1)')
    t.pg.evaluate(ARMAR, COMPRIDOS)
    estados = {'arcana': 's.inimigos[1].sombra = s.inimigos[3].sombra = true', 'vulcao': "for (const e of s.inimigos) Object.assign(e, { grito: 2, gritoDe: 'avivar' })"}
    if regiao in estados:
        t.pg.evaluate(f"(() => {{ const s = cena('Turnos'); {estados[regiao]}; }})()")
    t.pg.wait_for_timeout(700)
    t.foto(f'novos-quatro-{regiao}' + ('' if larg == 1280 else f'-{larg}x{alt}'))
    d = t.pg.evaluate(ANUNCIADO)
    botoes = {'x': 920, 'y': 0, 'right': 1280, 'bottom': 80}
    assert not [n for n, b in d['itens'] if cruzam(b, botoes)], [(n, b) for n, b in d['itens'] if cruzam(b, botoes)]
    chaves = {n for n, _ in d['itens']}
    if regiao == 'arcana':
        assert 'luta-montante-dark-knight' in chaves and 'luta-montante' not in chaves and len(d['selos']) == 2, chaves
    if regiao == 'vulcao':
        assert len(d['selos']) == 4, d['selos']
    for n, b in d['selos']:  # o selo não passa por cima de nome, barra nem anúncio
        assert not [m for m, c in [*d['nomes'], *d['barras'], *d['itens']] if m != n and cruzam(b, c)], (n, b, [(m, c) for m, c in [*d['nomes'], *d['barras'], *d['itens']] if m != n and cruzam(b, c)])
    t.fechar()


def novos_selos(p, pasta, regiao):
    """Com três em campo, o selo de estado fica junto da barra do dono, sem tocar em nome, barra ou anúncio; o Grito dos orcs não mudou."""
    t = preparar_novos(p, pasta, regiao)
    t.pg.evaluate("(() => { S.ativo = null; delete S.proximo; S.proximo = () => {}; })()")
    t.pg.evaluate("for (const e of S.inimigos) Object.assign(e, { golpe: { id: e.golpes[0], alvo: h.mage }, depois: [] }); 0")
    if regiao == 'arcana':
        t.pg.evaluate("b.sombra = true; 0")
    else:
        t.pg.evaluate("for (const e of S.inimigos) Object.assign(e, { grito: 2, gritoDe: 'avivar' }); 0")
    t.pg.wait_for_timeout(600)
    t.foto(f'novos-selo-{regiao}')
    d = t.pg.evaluate(ANUNCIADO)
    assert len(d['selos']) == (1 if regiao == 'arcana' else 3), d['selos']
    assert not [n for n, b in d['itens'] if cruzam(b, {'x': 920, 'y': 0, 'right': 1280, 'bottom': 80})], d['itens']
    for n, b in d['selos']:
        tocam = [(m, c) for m, c in [*d['nomes'], *d['barras'], *d['itens']] if m != n and cruzam(b, c)]
        assert not tocam, (n, b, tocam)
    t.fechar()


PARTES.update({f'novos-telas-{r}': partial(novos_telas, regiao=r) for r in NOVOS})
PARTES.update({f'novos-telas-baixa-{r}': partial(novos_telas, regiao=r, larg=844, alt=340) for r in NOVOS})
PARTES.update({f'novos-selos-{r}': partial(novos_selos, regiao=r) for r in ('arcana', 'vulcao')})


# As jornadas da conta, com o serviço de verdade (jornada_conta.py).
PARTES['andar-passo'] = andar_passo
PARTES['andar-golpe'] = andar_golpe
PARTES['heroi-emendas'] = emendas
# ---- postos das Ruínas (região `ruinas`, lugares 8, 9 e 11 a 15) ----
NO_LUGAR.update({8: (819, 440), 9: (972, 320), 11: (587, 250), 12: (384, 175), 13: (232, 275), 14: (218, 415), 15: (380, 340)})  # mapa.json
FINS_CONTADOS = {'fim2Contado': True, 'fim3Contado': True, 'fim4Contado': True}


def salvo_pedra(obras=None, pedra=0, torres=0, time=(), ataque=None, moedas=5000, floresta=None, vila=None, etapa=16, junto_de=8, elite='esqueleto-rubro', lutas=0, **k):
    """Nível 8 (o piso da defesa das Ruínas), com as fases 3 e 4 vencidas e contadas, o grupo ao lado do lugar `junto_de`."""
    x, y = NO_LUGAR[junto_de]
    postos = {**({'floresta': floresta} if floresta else {}), **({'vila': vila} if vila else {})}
    if obras:
        postos['ruinas'] = {'pedra': pedra, 'torres': torres, 'obras': {str(i): o for i, o in obras.items()}, 'time': list(time), 'lutas': lutas,
                            'ataque': ataque and {'lugar': ataque, 'elite': elite}}
    return salvo(**{'versao': 6, 'liberados': GRUPO, 'etapa': etapa, 'xp': todos(1950), 'brasas': 2, 'torre': 'aberta', 'mapa': [x + 90, y], 'mapaLargo': True,
                    'moedas': moedas, **FINS_CONTADOS, **({'postos': postos} if postos else {}), **k})


def na_pedra(p, pasta, progresso, icones=True, **ctx):
    t = na_tela(p, pasta, progresso, arte=False, **ctx)
    if icones:
        t.pg.wait_for_function("() => ['recurso-pedra', 'posto-quartel-1', 'soldado-mago'].every((k) => jogo.textures.exists(k)) && !cena('Mapa').arteNova", timeout=9000)
        t.pg.wait_for_timeout(200)
    return t


def ruinas_de(t):
    return t.dados()['postos']['ruinas']


def ruinas_posto_abre(p, pasta):
    """Fechado antes da etapa 12; o 11 e o 15 só depois da conversa de fim de fase; o 10 (Coveira) nunca é posto."""
    for etapa, fins, certo in ((11, {'fim3Contado': False, 'fim4Contado': False}, []), (12, {'fim3Contado': False, 'fim4Contado': False}, [8, 9]),
                               (12, {'fim4Contado': False}, [8, 9, 11]), (16, {'fim4Contado': False}, [8, 9, 11, 12, 13, 14]), (16, {}, [8, 9, 11, 12, 13, 14, 15])):
        t = na_pedra(p, pasta, salvo_pedra(etapa=etapa, **fins), icones=False)
        t.pg.wait_for_timeout(600)
        assert t.pg.evaluate("cena('Mapa').postos.map((q) => q.i).filter((i) => i >= 8)") == certo, (etapa, fins)
        if certo:
            no_lugar(t, 8)
            assert 'Posto' in t.pg.evaluate(ESCRITO) and 'Pedreira' in t.pg.evaluate(ESCRITO)
            apertar(t, 'Voltar')
            fechada(t)
        t.fechar()


def ruinas_posto_obras(p, pasta):
    """As quatro obras, pelo toque, com os preços das Ruínas; a Pedreira aparece no mapa com a arte dela."""
    t = na_pedra(p, pasta, salvo_pedra())
    no_lugar(t, 8)
    escrito = t.pg.evaluate(ESCRITO)
    assert [n for n in ('Pedreira', 'Quartel', 'Acampamento', 'Mirante') if n in escrito] == ['Pedreira', 'Quartel', 'Acampamento', 'Mirante'], escrito
    assert [b['ligado'] for b in botoes(t) if b['t'][0] == 'Construir'] == [True, False, False, False], 'sem pedra, só a Pedreira'
    assert {'560', '340', '450', '50', '40'} <= set(escrito), escrito
    t.foto('ruinas-vazio')
    apertar(t, 'Construir', 0)
    assert t.dados()['moedas'] == 5000 - 560 and ruinas_de(t)['obras']['8']['tipo'] == 'pedreira', t.dados()
    t.foto('ruinas-pedreira')
    t.pg.wait_for_function("() => jogo.textures.exists('posto-pedreira-1') && !cena('Mapa').lugares[8].im.visible", timeout=9000)
    t.fechar()
    t = na_pedra(p, pasta, salvo_pedra({8: obra('pedreira', desde=10**5, junto=0)}, pedra=200))
    for lugar, tipo, n, custo in ((9, 'quartel', 1, (560, 50)), (11, 'acampamento', 2, (340, 40))):
        antes = (t.dados()['moedas'], ruinas_de(t)['pedra'])
        no_lugar(t, lugar)
        apertar(t, 'Construir', n)
        assert ruinas_de(t)['obras'][str(lugar)]['tipo'] == tipo and (antes[0] - t.dados()['moedas'], antes[1] - ruinas_de(t)['pedra']) == custo, (tipo, t.dados())
        apertar(t, 'Voltar')
    antes = (t.dados()['moedas'], ruinas_de(t)['pedra'])
    no_lugar(t, 11)
    apertar(t, 'Trocar')
    apertar(t, 'Trocar', 3)
    assert ruinas_de(t)['obras']['11'] == {'tipo': 'mirante', 'nivel': 1} and (antes[0] - t.dados()['moedas'], antes[1] - ruinas_de(t)['pedra']) == (450, 40), ruinas_de(t)
    t.fechar()


def ruinas_posto_pedreira(p, pasta):
    """Recolher a pedra, melhorar (o ritmo sobe), a torre (até duas)."""
    t = na_pedra(p, pasta, salvo_pedra({8: obra('pedreira', desde=1, junto=0)}, pedra=100))
    no_lugar(t, 8)
    assert t.pg.evaluate(ESCRITO).count('10/dia') == 1
    apertar(t, 'Recolher')
    assert ruinas_de(t)['pedra'] == 130
    apertar(t, 'Melhorar')
    assert ruinas_de(t)['obras']['8']['nivel'] == 2 and ruinas_de(t)['pedra'] == 55 and t.dados()['moedas'] == 4250, ruinas_de(t)
    assert '15/dia' in t.pg.evaluate(ESCRITO)
    apertar(t, 'Torre de arco')
    apertar(t, 'Torre de arco')
    assert ruinas_de(t)['torres'] == 2 and ruinas_de(t)['pedra'] == 5 and t.dados()['moedas'] == 3800 and not achar(t, 'Torre de arco')['ligado']
    t.fechar()


def ruinas_posto_soldados(p, pasta):
    """Contratar pelo preço das Ruínas."""
    t = na_pedra(p, pasta, salvo_pedra({9: obra('quartel', nivel=2)}, moedas=1500, junto_de=9))
    no_lugar(t, 9)
    apertar(t, 'Soldados')
    for n in range(4):
        dedo(t, 190 + n * 300, 562)
    assert [s['tipo'] for s in ruinas_de(t)['time']] == ['guerreiro', 'arqueiro', 'anao', 'mago'] and t.dados()['moedas'] == 0, t.dados()
    t.foto('ruinas-quartel')
    t.fechar()


def ruinas_conserto(p, pasta, regiao):
    """Havendo 25 de pedra, o conserto mostra e gasta pedra nas outras regiões; sem ela, o preço de lá. Nas Ruínas, o da tabela."""
    lugar, tipo, preco = {'floresta': (4, 'serraria', (50, 25)), 'vila': (1, 'fazenda', (25, 15)), 'ruinas': (8, 'pedreira', (75, 25))}[regiao]
    recurso = {'floresta': 'madeira', 'vila': 'comida', 'ruinas': 'pedra'}[regiao]
    quebrada = {lugar: obra(tipo, desde=10**5, junto=0, danificada=True)}
    for pedra in (25, 24):
        outra = {'floresta': lambda: {'floresta': posto_da_floresta(quebrada, madeira=100)},
                 'vila': lambda: {'vila': {'comida': 100, 'torres': 0, 'obras': {str(lugar): quebrada[lugar]}, 'time': [], 'lutas': 0, 'ataque': None}},
                 'ruinas': dict}[regiao]()
        obras = quebrada if regiao == 'ruinas' else {8: obra('mirante')}
        t = na_pedra(p, pasta, salvo_pedra(obras, pedra=pedra, moedas=500, junto_de=lugar, **outra), icones=False)
        t.pg.wait_for_function("() => jogo.textures.exists('recurso-pedra') && !cena('Mapa').arteNova", timeout=9000)
        no_lugar(t, lugar)
        com_pedra = regiao != 'ruinas' and pedra >= 25
        b = achar(t, 'Consertar')
        assert b['t'][1:] == (['25'] if com_pedra else [str(x) for x in preco]) and b['ligado'] == (regiao != 'ruinas' or pedra >= 25), (pedra, b)
        t.foto(f'ruinas-conserto-{regiao}-{pedra}')
        if b['ligado']:
            apertar(t, 'Consertar')
            d = t.dados()
            gasto = (500 - d['moedas'], 100 - d['postos'][regiao][recurso] if regiao != 'ruinas' else pedra - d['postos'][regiao]['pedra'])
            assert gasto == ((0, 0) if com_pedra else preco) and d['postos']['ruinas']['pedra'] == (0 if com_pedra or regiao == 'ruinas' else pedra), d['postos']
            assert 'danificada' not in d['postos'][regiao]['obras'][str(lugar)]
        t.fechar()


def na_defesa_das_ruinas(p, pasta, torres=1, soldados=0, **k):
    """Toca na obra atacada, em "Defender" e, havendo torre, em "Defender" nas casas."""
    time = [{'tipo': s, 'dePe': True} for s in ('guerreiro', 'arqueiro', 'anao', 'mago')[:soldados]]
    obras = {8: obra('pedreira', desde=10**5, junto=0), **({9: obra('quartel', nivel=2)} if soldados else {})}
    ctx = {c: k.pop(c) for c in ('viewport', 'device_scale_factor') if c in k}
    t = na_pedra(p, pasta, salvo_pedra(obras, torres=torres, time=time, ataque=8, **k), icones=False, **ctx)
    no_lugar(t, 8)
    apertar(t, 'Defender')
    if torres:
        apertar(t, 'Defender')
    t.cena('Tatico')
    t.pg.wait_for_function("() => cena('Tatico').obra && !cena('Tatico').ocupado", timeout=9000)
    t.pg.wait_for_timeout(250)
    t.pg.evaluate("""(() => { const s = window.S = cena('Tatico'); window.h = Object.fromEntries(s.vivos(true).map((u) => [u.cls, u]));
      window.por = (u, c, r) => { u.c = c; u.r = r; const q = s.pe(u, c, r); u.spr.setPosition(q.x, q.y).setDepth(q.y); }; })()""")
    return t


def ruinas_defesa_vitoria(p, pasta):
    """Ondas de esqueletos e guardas, o elite por último; o esqueleto que cai não se levanta; vencer paga e solta o ataque."""
    t = na_defesa_das_ruinas(p, pasta, elite='guarda-sangrento')
    d = t.pg.evaluate(ONDA)
    assert d['vivos'] == ['skeleton-warrior'] * 2 and d['texto'] == 'Onda 1 de 3', d
    assert t.pg.evaluate("[S.luta.piso, S.obra.max, S.vigias[0].atk, S.obra.spr.texture.key]") == [8, 300, 14, 'posto-pedreira-1']
    assert t.pg.evaluate("S.ondas.map((o) => o.monstros)") == [['temple-guard', 'skeleton-warrior', 'skeleton-warrior'], ['skeleton-warrior', 'temple-guard', 'guarda-sangrento']]
    t.foto('ruinas-defesa-inicio')
    for _ in range(2):
        t.pg.evaluate(f"({DERRUBAR})(); S.bater = async () => {{}}; acelerar(6); 0")
        vez_deles(t)
        vez_deles(t)
    t.foto('ruinas-defesa-meio')
    t.pg.evaluate(f"({DERRUBAR})(); S.acabou(); 0")
    t.cena('Resultado')
    j = t.dados()
    assert j['moedas'] > 5000 and ruinas_de(t)['ataque'] is None and 'danificada' not in ruinas_de(t)['obras']['8'] and 'luta' not in j, j['postos']
    t.fechar()


def ruinas_defesa_derrota(p, pasta):
    """Perdida: a Pedreira fica danificada."""
    t = na_defesa_das_ruinas(p, pasta, torres=0)
    t.pg.evaluate("for (const u of S.vivos(true)) u.vivo = false; S.acabou(); 0")
    t.pg.wait_for_function("() => cena('Tatico').fim", timeout=9000)
    t.pg.wait_for_timeout(600)
    assert ruinas_de(t)['ataque'] is None and ruinas_de(t)['obras']['8']['danificada'] is True, t.dados()['postos']
    t.fechar()


def ruinas_defesa_golpes(p, pasta):
    """O Guarda bate no tabuleiro com a Varrida (dois heróis) e o Montante (ergue, depois bate); o Esqueleto, com a Espadada."""
    t = na_defesa_das_ruinas(p, pasta, torres=0)
    t.pg.evaluate("""(async () => { S.ondas = []; for (const u of S.vivos(false)) { u.vivo = false; u.spr.setVisible(false); } for (const x of S.vivos(true)) x.vida = x.max = 900;
      await S.entrar('temple-guard', 6, 3, 3); window.G = S.em(6, 3); window.azar = (await import('/js/sorte.js')).trocarSorte;
      por(h.warrior, 5, 3); por(h.dwarf, 7, 3); por(h.mage, 2, 0); por(h.rogue, 2, 6); acelerar(6); })()""")
    t.pg.wait_for_function("() => window.G && !G.spr.isTweening", timeout=5000)
    t.pg.evaluate("azar(() => 0.9); 0")
    esperar(t, "S.bater(G, h.warrior)")
    assert t.pg.evaluate("[h.warrior.vida < 900, h.dwarf.vida < 900]") == [True, True], 'a varrida pega os dois'
    t.pg.evaluate("azar(() => 0.1); h.warrior.vida = h.dwarf.vida = 900; 0")
    esperar(t, "S.bater(G, h.warrior)")
    assert t.pg.evaluate("[h.warrior.vida, G.base]") == [900, 'armar'], 'primeiro ergue'
    esperar(t, "S.bater(G, h.warrior)")
    assert t.pg.evaluate("h.warrior.vida < 900 && h.dwarf.vida === 900 && !G.arma")
    esperar(t, "S.bater(G, S.obra)")
    t.foto('ruinas-defesa-guarda')
    t.fechar()


def ruinas_sem_arte(p, pasta):
    """Sem o arquivo da Pedreira (sem internet e sem cópia), fica o desenho do lugar no mapa e na tela, e a defesa abre com a torre no lugar da obra."""
    try:
        Mudo.derrubar = '/img/postos/pedreira'
        t = na_tela(p, pasta, salvo_pedra({8: obra('pedreira', desde=10**5, junto=0)}, ataque=8), arte=False)
        t.pg.wait_for_timeout(1500)
        assert t.pg.evaluate("[jogo.textures.exists('posto-pedreira-1'), cena('Mapa').lugares[8].im.visible]") == [False, True]
        no_lugar(t, 8)
        assert 'Pedreira' in t.pg.evaluate(ESCRITO)
        t.foto('ruinas-sem-arte-tela')
        apertar(t, 'Defender')
        t.cena('Tatico')
        t.pg.wait_for_function("() => cena('Tatico').obra && !cena('Tatico').ocupado", timeout=9000)
        assert t.pg.evaluate("[cena('Tatico').obra.spr.texture.key, cena('Tatico').obra.max]") == ['torre-nossa', 300]
        t.foto('ruinas-sem-arte-defesa')
        assert t.erros, 'a arte não chegou a faltar'
        t.erros.clear()  # as imagens derrubadas de propósito
    finally:
        Mudo.derrubar = None
    t.fechar()


def ruinas_um_ataque(p, pasta):
    """Três regiões com obra: a contagem é uma, o ataque cai numa só."""
    for azar, alvo in ((0.0, 'floresta'), (0.99, 'ruinas')):
        t = Tela(p, pasta, salvo_pedra({8: obra('pedreira', desde=10**5, junto=0)}, lutas=2, floresta=posto_da_floresta({4: obra('serraria')}, lutas=7),
                                       vila={'comida': 0, 'torres': 0, 'obras': {'1': obra('fazenda', desde=10**5, junto=0)}, 'time': [], 'lutas': 1, 'ataque': None}))
        t.pg.evaluate("async (a) => (await import('/js/sorte.js')).trocarSorte(() => a)", azar)
        d = vencer_na_tela(t, 1)
        assert [r for r in ('floresta', 'vila', 'ruinas') if d[r]['ataque']] == [alvo] and all(d[r]['lutas'] == 0 for r in d), (alvo, d)
        t.fechar()


def ruinas_ronda(p, pasta):
    """O esquadrão das Ruínas para em cada obra sem ficar atrás de nenhuma, e sai a rondar pela estrada."""
    t = na_pedra(p, pasta, salvo_pedra({9: obra('quartel', nivel=2), 8: obra('mirante')}, time=TIME_DE_PE, junto_de=9))
    t.ir('Mapa')
    t.pg.wait_for_function("() => !!cena('Mapa').tropas?.ruinas", timeout=9000)
    for lugar in (8, 9, 11, 12, 13, 14, 15):
        atras = t.pg.evaluate("""(i) => { const m = cena('Mapa'), tr = m.tropas.ruinas; m.procurarBriga = () => {}; m.largarBriga();
          Object.assign(tr, m.peDaObra(m.lugares[i]), { rota: [], espera: 1e9, obra: i }); for (let k = 0; k < 400; k++) m.andarEsquadrao(50);
          return tr.soldados.filter((s) => !m.livre(s.x, s.y) || Math.abs(s.x - m.lugares[i].x) < 58 && s.y > m.lugares[i].y - 60 && s.y < m.lugares[i].y + 44).length; }""", lugar)
        assert atras == 0, (lugar, atras)
        t.pg.evaluate("(i) => { const c = cena('Mapa').cameras.main, l = cena('Mapa').lugares[i]; c.stopFollow(); c.centerOn(l.x, l.y); cena('Mapa').soltos.forEach((s) => s.u.spr.setVisible(false)); }", lugar)
        t.pg.wait_for_timeout(300)
        t.foto(f'ruinas-mapa-ronda{lugar}')
    t.fechar()


def ruinas_salvo_antigo(p, pasta):
    """O salvo da 0.16.0, com Floresta e Campos e sem Ruínas, abre igual."""
    vila = {'comida': 33, 'torres': 1, 'obras': {'1': obra('fazenda', desde=10**5, junto=0)}, 'time': [], 'lutas': 3, 'ataque': None}
    t = Tela(p, pasta, salvo_pedra(floresta=posto_da_floresta({4: obra('serraria', desde=10**5, junto=0)}, madeira=120), vila=vila))
    d = t.pg.evaluate("import('/js/progresso.js').then((m) => m.jogo.postos)")
    assert set(d) == {'floresta', 'vila'} and d['floresta']['madeira'] == 120 and d['vila']['comida'] == 33 and d['vila']['lutas'] == 3, d
    t.fechar()


def ruinas_fotos(p, pasta, larg, alt):
    """Mapa com as obras e os soldados parados, tela vazia, Pedreira nos três estados, Quartel, conserto com pedra na Floresta e a defesa no começo e no meio."""
    tam = {'viewport': {'width': larg, 'height': alt}, 'device_scale_factor': 2}
    cheio = {8: obra('pedreira', desde=10**5, junto=0), 9: obra('quartel', nivel=2), 11: obra('acampamento', lutas=0), 12: obra('mirante')}
    t = na_pedra(p, pasta, salvo_pedra(cheio, time=TIME_DE_PE, junto_de=13), **tam)
    t.pg.evaluate("(() => { const c = cena('Mapa').cameras.main; c.stopFollow(); c.centerOn(640, 360); })()")
    t.pg.wait_for_timeout(500)
    t.foto(f'ruinas-mapa-{larg}')
    for lugar, nome in ((8, 'pedreira'), (9, 'quartel'), (13, 'sem-obra-livre')):
        t.pg.evaluate("(i) => { const m = cena('Mapa'); m.abrirPosto(m.lugares[i]); }", lugar)
        t.pg.wait_for_timeout(500)
        t.foto(f'ruinas-{nome}-{larg}')
        t.pg.evaluate("cena('Mapa').fecharPosto()")
    t.pg.evaluate("(() => { const m = cena('Mapa'); m.abrirPosto(m.lugares[9]); })()")
    t.pg.wait_for_timeout(500)
    apertar(t, 'Soldados')
    t.foto(f'ruinas-soldados-{larg}')
    t.fechar()
    # os soldados parados em cada um dos sete lugares: duas arrumações, porque é uma obra de cada tipo por região
    outro = {13: obra('pedreira', desde=10**5, junto=0), 14: obra('quartel', nivel=2), 15: obra('mirante'), 8: obra('acampamento', lutas=0)}
    for obras, lugares, junto in ((cheio, (8, 9, 11, 12), 14), (outro, (13, 14, 15), 9)):
        t = na_pedra(p, pasta, salvo_pedra(obras, time=TIME_DE_PE, junto_de=junto), **tam)
        t.ir('Mapa')
        t.pg.wait_for_function("() => !!cena('Mapa').tropas?.ruinas", timeout=9000)
        for lugar in lugares:
            t.pg.evaluate("""(i) => { const m = cena('Mapa'), tr = m.tropas.ruinas; m.procurarBriga = () => {}; m.largarBriga();
              m.soltos.forEach((s) => s.u.spr.setVisible(false));
              Object.assign(tr, m.peDaObra(m.lugares[i]), { rota: [], espera: 1e9, obra: i }); for (let k = 0; k < 400; k++) m.andarEsquadrao(50);
              const c = m.cameras.main; c.stopFollow(); c.centerOn(m.lugares[i].x, m.lugares[i].y); }""", lugar)
            t.pg.wait_for_timeout(350)
            t.foto(f'ruinas-parada{lugar}-{larg}')
        t.fechar()
    # a tela sem nenhuma obra, e a Pedreira nos três estados (na tela e no mapa)
    for nome, obras in (('vazio', None), ('pedreira-nivel1', {8: obra('pedreira', desde=10**5, junto=0)}),
                        ('pedreira-nivel2', {8: obra('pedreira', nivel=2, desde=10**5, junto=0)}),
                        ('pedreira-danificada', {8: obra('pedreira', desde=10**5, junto=0, danificada=True)})):
        t = na_pedra(p, pasta, salvo_pedra(obras, pedra=200, junto_de=13), icones=bool(obras), **tam)
        if obras:
            t.pg.wait_for_function("() => jogo.textures.exists('posto-pedreira-1') && !cena('Mapa').lugares[8].im.visible", timeout=9000)
            t.pg.evaluate("(() => { const c = cena('Mapa').cameras.main; c.stopFollow(); c.centerOn(640, 360); })()")
            t.pg.wait_for_timeout(400)
            t.foto(f'ruinas-mapa-{nome}-{larg}')
        t.pg.evaluate("(() => { const m = cena('Mapa'); m.abrirPosto(m.lugares[8]); })()")
        t.pg.wait_for_timeout(500)
        t.foto(f'ruinas-{nome}-{larg}')
        t.fechar()
    quebrada = posto_da_floresta({4: obra('serraria', desde=10**5, junto=0, danificada=True)}, madeira=100)
    t = na_pedra(p, pasta, salvo_pedra({8: obra('mirante')}, pedra=25, junto_de=4, floresta=quebrada), **tam)
    no_lugar(t, 4)
    t.foto(f'ruinas-conserto-floresta-{larg}')
    t.fechar()
    t = na_defesa_das_ruinas(p, pasta, torres=2, **tam)
    t.foto(f'ruinas-defesa-inicio-{larg}')
    t.pg.evaluate("acelerar(3); autoTatico(); 0")
    t.pg.wait_for_function("() => cena('Tatico').rodada >= 3 && !cena('Tatico').ocupado", timeout=20000)
    t.foto(f'ruinas-defesa-meio-{larg}')
    t.fechar()


PARTES.update({**{f'ruinas-posto-{f.__name__[13:]}': f for f in (ruinas_posto_abre, ruinas_posto_obras, ruinas_posto_pedreira, ruinas_posto_soldados)},
               **{f'ruinas-conserto-{r}': partial(ruinas_conserto, regiao=r) for r in ('floresta', 'vila', 'ruinas')},
               **{f'ruinas-defesa-{f.__name__[14:]}': f for f in (ruinas_defesa_vitoria, ruinas_defesa_derrota, ruinas_defesa_golpes)},
               'ruinas-um-ataque': ruinas_um_ataque, 'ruinas-sem-arte': ruinas_sem_arte, 'ruinas-ronda': ruinas_ronda, 'ruinas-salvo-antigo': ruinas_salvo_antigo,
               'ruinas-fotos-844': partial(ruinas_fotos, larg=844, alt=390), 'ruinas-fotos-667': partial(ruinas_fotos, larg=667, alt=375)})


PARTES.update({'montanha-salvo': montanha_salvo, 'montanha-mapa': montanha_mapa, **{f'montanha-luta-{e}': partial(montanha_luta, etapa=e) for e in (24, 25, 26)},
               'montanha-chefe': montanha_chefe, **{f'montanha-fim-{t}': partial(montanha_fim, tam=t) for t in ('mesa', 'celular')}, 'montanha-missoes': montanha_missoes})


def folha_slime_vermelho(p, pasta):
    """O primeiro chefe usa a folha em cada golpe, sem cair na imagem solta, e aparece do tamanho da arte de sempre."""
    t = Tela(p, pasta, salvo(etapa=3, xp=130))
    t.ir('Tatico')
    t.pg.wait_for_timeout(900)
    t.pg.evaluate("""(() => { const s = window.S = cena('Tatico'), e = window.c = s.chefe; s.vivos(true).forEach((h) => { h.vida = h.max = 9000; }); window.poses = [];
      window.seguir = () => { poses = []; };
      s.events.on('postupdate', () => { if (!e.spr.active) return; const k = e.spr.texture.key.startsWith('folha-') ? e.spr.anims.currentAnim?.key.replace('folha-red-slime-', '') : `solta:${e.spr.texture.key}`;
        if (poses.at(-1) !== k) poses.push(k); }); })(); 0""")
    r = t.pg.evaluate("[c.spr.texture.key, c.spr.height / jogo.textures.get('red-slime').getSourceImage().height]")
    assert r[0] == 'folha-red-slime-parado' and 0.8 < r[1] < 1.2, ('o chefe mudou de tamanho', r)
    golpes = [(tipo, f"S.marca = {{ tipo: '{tipo}', area: new Set([`${{h.c}},${{h.r}}`]), passo: [-1, 0], c: h.c, r: h.r }}; return S.cuspir();", quer) for tipo, quer in
              (('fogo', ['encher-encher', 'cuspir-cuspir']), ('punho', ['golpe-armar', 'cuspir-cuspir']), ('chuva', ['bracos-bracos']))]
    golpes.append(('martelo', 'return S.bater(c, h);', ['golpe-armar', 'cuspir-cuspir']))
    for nome, js, quer in golpes:
        t.pg.evaluate(f"(() => {{ const h = S.vivos(true)[0]; seguir(); window.pronto = false; (() => {{ {js} }})().then(() => {{ window.pronto = true; }}); }})(); 0")
        t.pg.wait_for_function('() => window.pronto', timeout=12000)
        t.pg.wait_for_timeout(500)
        v = t.pg.evaluate('poses')
        assert all(q in v for q in quer) and 'golpe-bater' not in v and not [x for x in v if x.startswith('solta:')] and v[-1] == 'parado-parado', (nome, v)
    t.pg.evaluate("seguir(); import('/js/combate.js').then((m) => m.ferir(S, c, 1)); 0")
    t.pg.wait_for_timeout(900)
    v = t.pg.evaluate('poses')
    assert 'dano-dano' in v and v[-1] == 'parado-parado' and not [x for x in v if x.startswith('solta:')], ('dano', v)
    t.pg.evaluate("seguir(); import('/js/combate.js').then((m) => m.ferir(S, c, 999999)); 0")
    t.pg.wait_for_timeout(1200)
    v = t.pg.evaluate('poses')
    assert 'caido-caido' in v and not [x for x in v if x.startswith('solta:')], ('queda', v)
    t.fechar()


PARTES['folha-slime-vermelho'] = folha_slime_vermelho


def folha_golem(p, pasta, quem):
    """O golem usa a folha no Cipó, no Musgo, no dano e na queda, sem cair na imagem solta, e aparece do tamanho da arte de sempre."""
    t = Tela(p, pasta, salvo(etapa=12, xp=todos(3000)))
    solta(t, [quem])
    t.pg.evaluate("""(quem) => { const s = window.S = cena('Turnos'), e = window.c = s.inimigos[0]; s.vivos(true).forEach((h) => { h.vida = h.max = 9000; }); window.poses = [];
      window.seguir = () => { poses = []; };
      s.events.on('postupdate', () => { if (!e.spr.active) return; const k = e.spr.texture.key.startsWith('folha-') ? e.spr.anims.currentAnim?.key.replace(`folha-${quem}-`, '') : `solta:${e.spr.texture.key}`;
        if (poses.at(-1) !== k) poses.push(k); }); }""", quem)
    r = t.pg.evaluate("(q) => [c.spr.texture.key, c.spr.height / jogo.textures.get(q).getSourceImage().height]", quem)
    assert r[0] == f'folha-{quem}-parado' and 0.8 < r[1] < 1.2, ('mudou de tamanho', r)
    for golpe, quer in (('cipo', ['golpe-armar', 'golpe-bater']), ('musgo', ['golpe-armar'])):
        t.pg.evaluate(f"(() => {{ seguir(); window.pronto = false; S.executar(c, {{ id: '{golpe}', alvo: S.vivos(true)[0] }}).then(() => {{ window.pronto = true; }}); }})(); 0")
        t.pg.wait_for_function('() => window.pronto', timeout=12000)
        t.pg.wait_for_timeout(500)
        v = t.pg.evaluate('poses')
        assert all(q in v for q in quer) and not [x for x in v if x.startswith('solta:')] and v[-1] == 'parado-parado', (golpe, v)
    t.pg.evaluate("seguir(); import('/js/combate.js').then((m) => m.ferir(S, c, 1)); 0")
    t.pg.wait_for_timeout(900)
    v = t.pg.evaluate('poses')
    assert 'dano-dano' in v and v[-1] == 'parado-parado' and not [x for x in v if x.startswith('solta:')], ('dano', v)
    t.pg.evaluate("seguir(); import('/js/combate.js').then((m) => m.ferir(S, c, 999999)); 0")
    t.pg.wait_for_timeout(1200)
    v = t.pg.evaluate('poses')
    assert v[:2] == ['caido-caido', 'caido-chao-caido-chao'] and v[2:] in ([], [f'solta:{quem}-caido']), ('queda', v)  # no fim fica a imagem do caído
    t.fechar()


def raiz_cipo(p, pasta):
    """O Cipó dos dois golens usa as raízes pintadas de cada um, acerta em 520 ms e não deixa nada na cena: nem acertando, nem defendido, nem aparado, nem com o herói caindo. Defendido ou aparado, o laço não aparece; e nada sai da tela."""
    t = Tela(p, pasta, salvo(etapa=12, xp=todos(3000)))
    for golem, cor in (('moss-golem', 'musgo'), ('golem-cinzas', 'cinzas')):
        if golem == 'golem-cinzas':
            t.pg.evaluate("delete S.proximo; delete S.guarda; 0")  # a cena é reaproveitada: sem isto a vez não anda
        solta(t, [golem])
        t.pg.evaluate("""(() => { const s = window.S = cena('Turnos'), e = window.c = s.inimigos[0]; s.proximo = () => {}; s.esconder(); window.h = s.vivos(true)[0];
          window.raizes = () => S.children.list.filter((o) => o.texture?.key?.startsWith('fx-raiz-') || o.type === 'Graphics' && o.depth === h.spr.depth + 0.7);
          window.golpe = async (caso) => { h.vida = h.max = 9000; h.vivo = true; h.spr.setAlpha(1); h.defendendo = caso === 'defesa'; if (caso === 'queda') h.vida = 1;
            const t0 = S.time.now, usadas = new Set(); let chegou = 0, valor = false, laco = false; const fora = new Set();
            Object.defineProperty(S, 'guarda', { configurable: true, get: () => valor, set: (v) => { if (valor && !v) chegou = S.time.now - t0; valor = v; } });
            const { medirCorpo } = await import('/js/golpes.js'), corpo = medirCorpo(h.spr), pes = h.spr.x + corpo.pes; const larguras = {}; let centro = 0;
            const olhar = () => { for (const o of raizes()) if (o.visible && o.texture) { usadas.add(o.texture.key); if (o.texture.key.endsWith('-laco')) { laco = true; const l = (o.scaleX * o.width * (o.texture.key.includes('musgo') ? 0.93 : 0.99) / corpo.largo).toFixed(2); larguras[l] = (larguras[l] ?? 0) + 1; }
              if (o.texture.key.endsWith('-chao')) centro = Math.max(centro, Math.abs(o.x - pes));
              const b = o.getBounds(), v = S.cameras.main.worldView; if (b.left < v.x || b.right > v.right) fora.add(o.texture.key); } };
            S.events.on('postupdate', olhar);
            const estado = () => [h.spr.x, h.spr.y, h.spr.scaleX, h.spr.scaleY].map((v) => Math.round(v * 1000)), antes = estado(), agora = S.time.now;
            let revide = 0; S.bater = (...a) => { revide = Math.round(S.time.now - agora); return Object.getPrototypeOf(S).bater.apply(S, a); };
            const x = S.executar(c, { id: 'cipo', alvo: h }); if (caso === 'aparo') S.toque = 1e15; await x; delete S.bater;
            const durou = caso === 'aparo' ? revide : Math.round(S.time.now - agora); // aparado, conta até o revide começar
            await new Promise((ok) => { const fim = () => { if (!raizes().length) { S.events.off('postupdate', fim); ok(); } }; S.events.on('postupdate', fim); }); // as raízes descem sozinhas
            S.events.off('postupdate', olhar);
            const voltou = caso === 'queda' || estado().every((v, i) => Math.abs(v - antes[i]) <= 1);
            return { durou, voltou, chegou: Math.round(chegou), usadas: [...usadas].sort(), laco, justo: Object.entries(larguras).reduce((n, [l, q]) => n + (l >= 1.05 && l <= 1.15 ? q : 0), 0), menor: Math.min(9, ...Object.keys(larguras).map(Number)), centro, corpo: corpo.largo / corpo.alto, fora: [...fora], sobra: raizes().length, dano: 9000 - h.vida }; }; })(); 0""")
        for caso in ('acerto', 'defesa', 'aparo', 'queda'):
            if caso == 'aparo':
                t.pg.evaluate("window.h = S.vivos(true).at(-1); 0")  # outro herói: o revide não mexe em quem já levou
            r = t.pg.evaluate('(c) => golpe(c)', caso)
            pecas = ('borda', 'chao', 'grossa', 'media') + (('laco',) if caso in ('acerto', 'queda') else ())
            assert r['usadas'] == sorted(f'fx-raiz-{cor}-{q}' for q in pecas), (golem, caso, r)
            assert abs(r['chegou'] - 520) < 90, (golem, caso, 'o acerto saiu da hora', r)
            assert 0.3 <= r['corpo'] <= 0.62 and r['centro'] < 4, (golem, caso, 'a fenda saiu do meio dos pés', r)  # 4: o tremor de antes da batida
            assert not r['laco'] or r['justo'] >= 5 and r['menor'] >= 0.98,  (golem, caso, 'o laço não encostou no corpo', r)  # fica parado a 5% de cada lado do tronco, e o repique não entra no corpo
            # sem esperar as raízes: o Cipó antigo levava 1,1 s (1,48 s no de Cinzas, com a runa do elite) e o novo pode passar 150 ms disso; aparado, o revide sai no acerto
            assert r['voltou'] and 0 < r['durou'] < (700 if caso == 'aparo' else 1630 if cor == 'cinzas' else 1250), (golem, caso, 'o herói ficou torto ou o golpe segurou a luta', r)
            assert r['sobra'] == 0 and r['laco'] == (caso in ('acerto', 'queda')) and not r['fora'], (golem, caso, r)
    # outro Cipó no mesmo herói e o herói saindo do lugar, com as raízes ainda descendo
    r = t.pg.evaluate("""(async () => { const no = (p) => S.children.list.filter((o) => o.texture?.key?.startsWith('fx-raiz-') && o.texture.key.endsWith(p)), espera = (ms) => new Promise((ok) => S.time.delayedCall(ms, ok));
      h.vida = 9000; h.vivo = true; h.defendendo = false; await S.executar(c, { id: 'cipo', alvo: h }); const x = S.executar(c, { id: 'cipo', alvo: h }); const duas = no('-grossa').length; await x;
      const x0 = h.spr.x; h.spr.x = x0 + 60; await espera(250); const laco = no('-laco').filter((o) => o.visible).length; h.spr.x = x0; await espera(1200); return [duas, laco, no('').length]; })()""")
    assert r == [1, 0, 0], ('raízes repetidas, laço no ar ou sobra', r)
    # a luta acaba no meio do golpe e depois dele, com as raízes descendo: a cena parada não guarda nada
    for ms in (450, 1150):
        t.pg.evaluate("h.vida = 9000; h.vivo = true; S.executar(c, { id: 'cipo', alvo: h }); 0")
        t.pg.wait_for_timeout(ms)
        t.pg.evaluate("S.scene.stop(); 0")
        t.pg.wait_for_timeout(200)
        assert t.pg.evaluate("[S.children.list.filter((o) => o.texture?.key?.startsWith('fx-raiz-')).length, S.events.listenerCount('postupdate') > 9]") == [0, False], ms
        t.pg.evaluate("delete S.proximo; delete S.guarda; 0")
        solta(t, ['moss-golem'])
        t.pg.evaluate("window.c = S.inimigos[0]; window.h = S.vivos(true)[0]; S.proximo = () => {}; S.esconder(); 0")
    t.fechar()


PARTES['raiz-cipo'] = raiz_cipo
PARTES['folha-golem-musgo'] = partial(folha_golem, quem='moss-golem')
PARTES['folha-golem-cinzas'] = partial(folha_golem, quem='golem-cinzas')
def folha_golem_ferro(p, pasta):
    """O Golem de Ferro usa a folha no Punho, no Pisão, na Queda de pedras, no soco, no dano e na queda, sem cair na imagem solta, e aparece do tamanho da arte."""
    t = na_mina(p, pasta, 'iron-golem')
    levar_brasas(t)
    t.pg.evaluate(B_CHEFE)
    t.pg.evaluate("""(() => { const e = window.c = S.chefe; window.poses = []; window.seguir = () => { poses = []; }; por(c, 8, 2); por(h.warrior, 2, 2); por(h.mage, 6, 2); por(h.rogue, 0, 6); por(h.dwarf, 8, 5);
      S.events.on('postupdate', () => { if (!e.spr.active) return; const k = e.spr.texture.key.startsWith('folha-') ? e.spr.anims.currentAnim?.key.replace('folha-iron-golem-', '') : `solta:${e.spr.texture.key}`;
        if (poses.at(-1) !== k) poses.push(k); }); })(); 0""")
    r = t.pg.evaluate("[c.spr.texture.key, c.spr.height / jogo.textures.get('iron-golem').getSourceImage().height]")
    assert r[0] == 'folha-iron-golem-parado' and 0.8 < r[1] < 1.2, ('o chefe mudou de tamanho', r)
    golpes = [(tipo, f'S.marcadas = {i}; S.marcar(); await new Promise((ok) => S.time.delayedCall(300, ok)); await S.cuspir();', quer, fim) for i, (tipo, quer, fim) in
              enumerate((('punho', ['golpe-armar', 'golpe-bater'], 'golpe-armar'), ('giro', ['golpe-armar', 'golpe-bater'], 'parado-parado'), ('chuva', ['golpe-armar'], 'parado-parado')))]
    golpes.append(('soco', 'c.base = null; await S.bater(c, h.mage);', ['golpe-armar', 'golpe-bater'], 'parado-parado'))  # no Punho ele fica de braço erguido, como antes
    for nome, js, quer, fim in golpes:
        t.pg.evaluate(f"(() => {{ seguir(); window.pronto = false; (async () => {{ {js} }})().then(() => {{ window.pronto = true; }}); }})(); 0")
        t.pg.wait_for_function('() => window.pronto', timeout=12000)
        t.pg.wait_for_timeout(500)
        v = t.pg.evaluate('poses')
        assert all(q in v for q in quer) and not [x for x in v if x.startswith('solta:')] and v[-1] == fim, (nome, v)
    t.pg.evaluate("c.base = null; seguir(); import('/js/combate.js').then((m) => m.ferir(S, c, 1)); 0")
    t.pg.wait_for_timeout(900)
    v = t.pg.evaluate('poses')
    assert 'dano-dano' in v and v[-1] == 'parado-parado' and not [x for x in v if x.startswith('solta:')], ('dano', v)
    t.pg.evaluate("seguir(); import('/js/combate.js').then((m) => m.ferir(S, c, 999999)); 0")
    t.pg.wait_for_timeout(1200)
    v = t.pg.evaluate('poses')
    assert v[:2] == ['caido-caido', 'caido-chao-caido-chao'] and v[2:] in ([], ['solta:iron-golem-caido']), ('queda', v)
    t.fechar()


PARTES['folha-golem-ferro'] = folha_golem_ferro
PARTES.update(jornada_conta.montar(sys.modules[__name__]))


def rodar(nome, pasta):
    global JOGO
    t0, real = time.monotonic(), JOGO
    try:
        with sync_playwright() as p:
            return nome, True, PARTES[nome](p, pasta) or f'{time.monotonic() - t0:.0f} s'
    except Exception as e:  # o relatório mostra a parte que falhou e segue com as outras
        return nome, False, f'{type(e).__name__} {e}'[:700]
    finally:
        JOGO = real  # `versoes` e `atualizar` trocam a pasta, e o mesmo processo roda as partes seguintes


if __name__ == '__main__':
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    nomes = sys.argv[2:] or list(PARTES)
    with ProcessPoolExecutor(max_workers=2) as ex:
        res = list(ex.map(rodar, nomes, [pasta] * len(nomes)))
    for n, ok, msg in res:
        print('OK   ' if ok else 'FALHA', n, '-', msg)
    sys.exit(not all(r[1] for r in res))
