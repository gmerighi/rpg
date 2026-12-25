"""Mapa-múndi do jogo e medalhões das cidades. Uso: uv run --with pillow --with numpy --with scipy python ferramentas/mapa_mundi.py

Se artes/mapa-mundi.jpeg existir, ela é a base; senão o mapa é desenhado aqui, provisório, a partir de jogo/dados/mapa.json.
Nos dois casos a névoa cobre as regiões com "aberta": false. Abriu uma região nova? Mude o JSON e rode de novo.
Região com "etapa" abre com a história (a floresta, depois as Ruínas): o mapa sai já sem a névoa dela, e a névoa tirada vira
veu-<id>.webp, no retângulo "veu" [x0, y0, x1, y1], que o jogo põe por cima até a história chegar lá. A que não tem "nome"
(a floresta) sai de dentro de outra e não entra no desenho; a de onde saiu guarda em "desenho" o contorno antigo.
Estradas e lugares novos entram no fim das listas do JSON e são desenhados sem mexer no sorteio do resto do mapa.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter, zoom

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img'
M = json.loads((R / 'jogo/dados/mapa.json').read_text())
W, H = M['largura'], M['altura']
rng = np.random.default_rng(21)
BASE = [{**r, 'terra': r.get('desenho', r['terra'])} for r in M['regioes'] if 'nome' in r]  # o que se desenha
LUGARES = M['lugares'][:4]  # os da floresta vieram depois e não abrem clareira
ESTRADAS, NOVAS = M['estradas'][:8], M['estradas'][8:]  # as novas (das Ruínas) vão por cima, sem mudar o sorteio do resto
TINTA = (38, 28, 24)
COR = {'vila': (126, 168, 74), 'ruinas': (120, 132, 82), 'mina': (178, 140, 92), 'montanha': (222, 230, 238), 'arcana': (124, 104, 158), 'vulcao': (92, 62, 58)}


def ruido(esc):
    r = zoom(rng.standard_normal((H // esc + 3, W // esc + 3)), esc, order=1)[:H, :W]
    r = gaussian_filter(r, esc / 2.5)
    return r / np.abs(r).max()


def mascara(pontos, folga=0):
    im = Image.new('L', (W, H))
    ImageDraw.Draw(im).polygon([tuple(p) for p in pontos], fill=255)
    a = np.asarray(im, float) / 255
    dx, dy = ruido(60) * 26, ruido(60) * 26  # borda irregular, sem fugir do contorno por onde se anda
    y, x = np.mgrid[0:H, 0:W]
    a = a[np.clip(y + dy, 0, H - 1).astype(int), np.clip(x + dx, 0, W - 1).astype(int)]
    return gaussian_filter(a, 9 + folga)


def desenhar():
    mar = np.array([58, 112, 150.]) + ruido(90)[..., None] * 16
    ms = {r['id']: mascara(r['terra']) for r in BASE}
    terra = np.clip(sum(ms.values()) * 1.6, 0, 1)
    img = mar + gaussian_filter(terra, 22)[..., None] * np.array([46, 44, 26.])  # água rasa perto da costa
    peso = np.stack([ms[k] for k in COR]) + 1e-6
    chao = np.tensordot(np.array(list(COR.values()), float).T, peso / peso.sum(0), axes=1).transpose(1, 2, 0)
    chao += (ruido(40) * 20 + ruido(12) * 9)[..., None]
    a = (terra > .5)[..., None]
    img = np.where(a, chao, img)
    im = Image.fromarray(np.clip(img, 0, 255).astype('uint8'))
    borda = Image.fromarray(((terra > .5) * 255).astype('uint8')).filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(5))
    im.paste(TINTA, mask=borda)
    d = ImageDraw.Draw(im)
    for e in ESTRADAS: estrada(d, e, 9)
    caminho = (np.asarray(im)[..., 0] > 180) & (np.asarray(im)[..., 2] < 140)  # não planta grama na estrada
    trilha = np.zeros((H, W), bool)
    for e in ESTRADAS:
        for (x0, y0), (x1, y1) in zip(e, e[1:]):
            for k in np.linspace(0, 1, 40):
                x, y = int(x0 + (x1 - x0) * k), int(y0 + (y1 - y0) * k); trilha[max(0, y - 34):y + 112, max(0, x - 52):x + 52] = True
    for x, y in [r['cidade'] for r in BASE] + LUGARES: trilha[max(0, y - 90):y + 130, max(0, x - 110):x + 110] = True
    dono = np.array(list(COR))[peso.argmax(0)]
    pes = []
    for y in range(60, H - 30, 34):
        for x in range(50, W - 40, 46):
            x1, y1 = int(x + rng.integers(-18, 19)), int(y + rng.integers(-12, 13))
            if terra[y1, x1] > .85 and not trilha[y1, x1]: pes.append((y1, x1, dono[y1, x1]))
    grama(im, (terra > .9) & (dono == 'vila') & ~caminho)
    nova = np.zeros((H, W), bool)  # onde não se planta, por causa das estradas e dos lugares novos
    for e in NOVAS:
        estrada(d, e, 4)
        for (x0, y0), (x1, y1) in zip(e, e[1:]):
            for k in np.linspace(0, 1, 40):
                x, y = int(x0 + (x1 - x0) * k), int(y0 + (y1 - y0) * k); nova[max(0, y - 14):y + 84, max(0, x - 34):x + 34] = True
    for x, y in M['lugares'][8:]: nova[max(0, y - 30):y + 90, max(0, x - 50):x + 50] = True
    lixo = Image.new('RGB', (W, H))  # o enfeite que ali não cabe é desenhado fora, para o sorteio seguir igual
    dens = {'vila': .2, 'ruinas': .42, 'mina': .4, 'montanha': .5, 'arcana': .4, 'vulcao': .4}
    for y, x, k in sorted(pes):
        if rng.random() < dens[k]: enfeite(*((lixo, ImageDraw.Draw(lixo)) if nova[y, x] else (im, d)), x, y, k)
    cx, cy = next(r['cidade'] for r in BASE if r['id'] == 'vulcao')
    vulcao(d, cx, cy - 60)
    return im


def estrada(d, e, liso):
    t = np.linspace(0, len(e) - 1, 160)
    p = np.stack([gaussian_filter(np.interp(t, range(len(e)), [q[i] for q in e]), liso, mode='nearest') for i in (0, 1)], 1)
    p = [tuple(q) for q in p + np.sin(np.linspace(0, 14, 160))[:, None] * 5]
    for larg, cor in ((26, (92, 70, 48)), (19, (206, 174, 120))):
        d.line(p, fill=cor, width=larg, joint='curve')
        for x, y in p: d.ellipse((x - larg / 2, y - larg / 2, x + larg / 2, y + larg / 2), fill=cor)


def arvores():
    """Carvalho e pinheiro recortados da arte da batalha 1, com variações de cor e, para a montanha, de neve."""
    def tom(a, r, g, b):
        c = a.convert('RGB'); c = Image.merge('RGB', [canal.point(lambda v, f=f: min(255, int(v * f))) for canal, f in zip(c.split(), (r, g, b))])
        c.putalpha(a.getchannel('A')); return c

    def nevada(a):
        # a neve pousa onde a luz bate e mais no alto de cada camada de galhos
        n = np.asarray(a, float).copy(); luz = n[..., :3].mean(-1); verde = n[..., 1] > n[..., 0] * 1.02
        k = np.clip((luz - 52) / 45, 0, 1) * verde * .9
        n[..., :3] = n[..., :3] * (1 - k[..., None]) + np.array([232, 241, 250.]) * k[..., None]
        return Image.fromarray(n.astype('uint8'))
    c, p = (Image.open(R / f'sprites/mapa/{n}.png').convert('RGBA') for n in ('carvalho', 'pinheiro'))
    return {'vila': [c, c, tom(c, 1.12, 1.06, .9), tom(c, .92, 1, .95), p, tom(p, 1.12, 1.1, .95)],
            'ruinas': [tom(c, .72, .84, .8), tom(c, .82, .86, .74), tom(p, .8, .9, .9), p, tom(p, .9, .95, .85)], 'montanha': [nevada(p), nevada(tom(p, .9, 1, 1.1))]}


def plantar(im, x, y, k, s):
    """Uma árvore com a base em (x, y) e a sombra dela no chão."""
    if not ARVORES: ARVORES.update(arvores())
    a = ARVORES[k][rng.integers(len(ARVORES[k]))]
    alt = int((92 if k != 'montanha' else 76) * s); a = a.resize((round(a.width * alt / a.height), alt), Image.LANCZOS)
    if rng.random() < .5: a = a.transpose(Image.FLIP_LEFT_RIGHT)
    sombra = Image.new('L', (a.width * 2, a.width)); ImageDraw.Draw(sombra).ellipse((a.width * .45, a.width * .32, a.width * 1.65, a.width * .68), fill=105)
    im.paste((24, 34, 26), (x - a.width, y - a.width // 2 - 1), sombra.filter(ImageFilter.GaussianBlur(3)))
    im.paste(a, (x - a.width // 2, y - alt + 3), a)


ARVORES = {}


def grama(im, livre):
    """Tufos e flores miúdas no vale, para o chão não ficar liso."""
    d = ImageDraw.Draw(im)
    for _ in range(5200 * W // 2560):
        x, y = int(rng.integers(20, W - 20)), int(rng.integers(20, H - 20))
        if not livre[y, x]: continue
        if rng.random() < .05:
            cor = [(250, 240, 214), (246, 214, 96), (232, 150, 160)][rng.integers(3)]
            for dx, dy in ((0, 0), (6, 3), (2, 7)): d.ellipse((x + dx - 1.6, y + dy - 1.6, x + dx + 1.6, y + dy + 1.6), fill=cor)
            continue
        cor = [(96, 138, 52), (150, 186, 84), (110, 152, 60)][rng.integers(3)]
        for dx in (-3, 0, 3): d.line((x + dx * .5, y, x + dx * 1.4, y - rng.uniform(5, 9)), fill=cor, width=2)


def enfeite(im, d, x, y, k):
    s = rng.uniform(.8, 1.25)
    def tri(w, h, cor, dy=0): d.polygon([(x - w * s, y - dy * s), (x, y - (h + dy) * s), (x + w * s, y - dy * s)], fill=cor, outline=TINTA, width=2)
    c = rng.random()
    if k == 'vila' or (k == 'ruinas' and c < .85) or (k == 'montanha' and c >= .5): plantar(im, x, y, k, s)
    elif k == 'ruinas': d.rectangle((x - 5 * s, y - 34 * s, x + 5 * s, y), fill=(168, 164, 148), outline=TINTA, width=2); d.rectangle((x - 9 * s, y - 6 * s, x + 9 * s, y), fill=(150, 146, 130), outline=TINTA, width=2)
    elif k == 'mina': tri(30, 44, (146, 112, 78)); d.polygon([(x, y - 44 * s), (x + 30 * s, y), (x + 4 * s, y)], fill=(116, 86, 62))
    elif k == 'montanha':
        tri(34, 62, (138, 152, 170)); d.polygon([(x, y - 62 * s), (x - 15 * s, y - 34 * s), (x - 4 * s, y - 40 * s), (x + 5 * s, y - 32 * s), (x + 15 * s, y - 34 * s)], fill=(248, 250, 252), outline=TINTA)
    elif k == 'arcana': d.polygon([(x, y - 42 * s), (x + 9 * s, y - 26 * s), (x + 6 * s, y), (x - 6 * s, y), (x - 9 * s, y - 26 * s)], fill=(174, 128, 232) if c < .6 else (112, 176, 226), outline=TINTA, width=2)
    elif k == 'vulcao' and c < .7: tri(26, 38, (70, 50, 50))
    elif k == 'vulcao': d.ellipse((x - 20 * s, y - 8 * s, x + 20 * s, y + 6 * s), fill=(242, 112, 34), outline=(60, 24, 20), width=3)


def vulcao(d, x, y):
    d.polygon([(x - 250, y + 60), (x - 70, y - 210), (x + 70, y - 210), (x + 250, y + 60)], fill=(78, 54, 54), outline=TINTA, width=5)
    d.polygon([(x + 70, y - 210), (x + 250, y + 60), (x + 60, y + 60), (x + 20, y - 190)], fill=(60, 42, 44))
    d.ellipse((x - 72, y - 232, x + 72, y - 186), fill=(255, 158, 48), outline=TINTA, width=5)
    for dx, y2 in ((-40, 30), (5, 58), (48, -20)):
        p = [(x + dx * .7 + np.sin(t * 5 + dx) * 9 + dx * t, y - 200 + (y2 + 200) * t) for t in np.linspace(0, 1, 30)]
        d.line(p, fill=(200, 60, 24), width=17, joint='curve'); d.line(p, fill=(255, 172, 60), width=8, joint='curve')


def nevoa(im):
    f = np.zeros((H, W))
    fechada = lambda r: not r['aberta'] or 'etapa' in r
    for r in BASE:
        if fechada(r): f = np.maximum(f, mascara(r['terra'], 14))
    for r in BASE:
        if not fechada(r): f *= 1 - mascara(r['terra'], 6)
    f = np.clip(f * 1.3, 0, 1) * (.62 + ruido(120) * .16)
    a = np.asarray(im, float)
    cobrir = lambda f, a: Image.fromarray(np.clip(a * (1 - f[..., None]) + np.array([34, 32, 52.]) * f[..., None], 0, 255).astype('uint8'))
    antes = cobrir(f, a)
    def guardar(veu, alfa, r):
        veu = veu.convert('RGBA')
        veu.putalpha(Image.fromarray((np.clip(alfa, 0, 1) * 255).astype('uint8')))
        veu.crop(r['veu']).save(D / f'mapa/veu-{r["id"]}.webp', quality=86, method=4)
    # na ordem em que abrem, e depois do ruído da névoa, para ele sair igual ao de antes
    for r in sorted((r for r in M['regioes'] if 'etapa' in r), key=lambda r: r['etapa']):
        m = mascara(r['terra'], 6)
        if 'nome' in r:  # região que já era desenhada: o véu é o mapa como estava, só onde abrir muda alguma coisa
            aberto = f * (1 - np.clip(m * 2.4, 0, 1))
            guardar(cobrir(f, a), (f - aberto) * 25, r)
            f = aberto
            continue
        guardar(antes, m * 8, r)  # cobre tudo o que clareia abaixo
        # aberta, fica clara até a borda por onde se anda, e o chão ganha o verde do vale; estrada, água e pedra não mudam
        f = f * (1 - np.clip(m * 2.4, 0, 1))
        verde = a[..., 1] / np.maximum(a[..., 0], 1)  # o do vale já passa de 1,3: ali e nas árvores não mexe
        chao = np.clip((verde - 1) / .06, 0, 1) * np.clip((1.3 - verde) / .15, 0, 1) * (a[..., 1] > a[..., 2]) * np.clip(m * 1.6, 0, 1)
        a = a * (1 + chao[..., None] * (np.array(COR['vila']) / np.array(COR['ruinas']) - 1))
    return cobrir(f, a)


def medalhao(origem, nome, caixa, apagada=False):
    """Recorte redondo de uma arte, com aro dourado. `caixa`: x, y e lado, em fração da largura da arte."""
    im = Image.open(origem).convert('RGB'); x, y, l = (int(v * im.width) for v in caixa)
    n = 4 * 150; im = im.crop((x, y, x + l, y + l)).resize((n, n), Image.LANCZOS)
    if apagada: im = Image.blend(im, Image.new('RGB', im.size, (30, 28, 44)), .45)
    m = Image.new('L', (n, n)); ImageDraw.Draw(m).ellipse((8, 8, n - 8, n - 8), fill=255)
    s = Image.new('RGBA', (n, n)); s.paste(im, mask=m)
    d = ImageDraw.Draw(s); d.ellipse((8, 8, n - 8, n - 8), outline=TINTA, width=44); d.ellipse((16, 16, n - 16, n - 16), outline=(126, 116, 112) if apagada else (242, 196, 107), width=26)
    s.resize((150, 150), Image.LANCZOS).save(D / f'mapa/{nome}.webp', quality=88)


if __name__ == '__main__':
    arte = R / 'artes/mapa-mundi.jpeg'
    base = Image.open(arte).convert('RGB').resize((W, H), Image.LANCZOS) if arte.exists() else desenhar()
    rascunho = R / 'artes/mapa-mundi-rascunho.jpeg'
    if not arte.exists() and not rascunho.exists():
        base.save(rascunho, quality=90)  # para anexar no prompt do Gemini
    nevoa(base).save(D / 'mapa/mapa.webp', quality=84, method=4)
    B = R / 'artes/batalhas/batalha-1-niveis-01-05-vila.jpeg'
    for i, c in enumerate(((.055, 0, .13), (.64, .06, .22), (.1, .02, .22), (.36, .17, .26))): medalhao(B, f'lugar-mapa-{i}', c)
    for r, f, c in (('ruinas', '2-niveis-06-10-ruinas', (.35, .06, .32)), ('mina', '3-niveis-11-15-mina', (.35, .06, .32)), ('montanha', '4-niveis-16-20-montanha', (.52, .02, .32)),
                    ('arcana', '5-niveis-21-25-arcana', (.35, .04, .32)), ('vulcao', '6-niveis-26-30-vulcao', (.13, .01, .32))):
        medalhao(R / f'artes/cidades/cidade-{f}.jpeg', f'cidade-mapa-{r}', c, apagada=not next(x for x in M['regioes'] if x['id'] == r)['aberta'])
    for i, (arq, c) in enumerate((('floresta', (.22, .05, .24)), ('floresta-2', (.74, .03, .24)), ('floresta-3', (.13, .05, .28)), ('floresta', (.38, .0, .24))), 4):
        medalhao(D / f'cenarios/{arq}.webp', f'lugar-mapa-{i}', c)
    for i, (arq, c) in enumerate((('ruinas', (.2, .0, .3)), ('ruinas-2', (.42, .24, .3)), ('ruinas-3', (.0, .05, .3)), ('ruinas', (.6, .08, .28)),
                                  ('templo', (.24, .03, .24)), ('templo-2', (.6, .03, .3)), ('templo-3', (.04, .02, .3)), ('templo', (.2, .0, .3))), 8):
        medalhao(D / f'cenarios/{arq}.webp', f'lugar-mapa-{i}', c)
    for c in ('mage', 'rogue', 'dwarf'):  # armas que podem cair dos slimes
        Image.open(R / f'sprites/armas/{c}-nivel-05.png').convert('RGBA').save(D / f'itens/arma-{c}-5.webp', quality=86)
    print('mapa', (D / 'mapa/mapa.webp').stat().st_size // 1024, 'KB')
