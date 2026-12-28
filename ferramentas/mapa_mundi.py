"""Mapa-múndi do jogo e medalhões das cidades. Uso: uv run --with pillow --with numpy --with scipy python ferramentas/mapa_mundi.py

Se artes/mapa-mundi.jpeg existir, ela é a base; senão o mapa é desenhado aqui, provisório, a partir de jogo/dados/mapa.json.
Nos dois casos a névoa cobre as regiões com "aberta": false. Abriu uma região nova? Mude o JSON e rode de novo.
Região com "etapa" abre com a história (a floresta, as Ruínas e, no fim, as outras quatro): o mapa sai já sem a névoa dela, e a névoa tirada vira
veu-<id>.webp, no retângulo "veu" [x0, y0, x1, y1], que o jogo põe por cima até a história chegar lá. A que não tem "nome"
(a floresta) sai de dentro de outra e não entra no desenho; a de onde saiu guarda em "desenho" o contorno antigo.
Estradas e lugares novos entram no fim das listas do JSON e são desenhados sem mexer no sorteio do resto do mapa.
Os baús ficam meio escondidos: as árvores e pedras que passam na frente de cada um são recortadas do próprio mapa para mapa/baus-frente.webp,
e o "frente" deles no JSON diz onde vão. Mudou só o lugar de um baú: `... mapa_mundi.py baus` refaz os recortes sem tocar no mapa.
"""
import io
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from scipy.ndimage import distance_transform_edt, gaussian_filter, zoom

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
    faixa = im.copy()  # a estrada antiga, lisa, só marca onde não se planta grama: trocar a marca mudaria o sorteio do resto
    for e in ESTRADAS: estrada(ImageDraw.Draw(faixa), e, 9)
    caminho = (np.asarray(faixa)[..., 0] > 180) & (np.asarray(faixa)[..., 2] < 140)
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
    im.paste(terra_batida(im, [(e, 9) for e in ESTRADAS] + [(e, 4) for e in NOVAS]))
    for e in NOVAS:
        for (x0, y0), (x1, y1) in zip(e, e[1:]):
            for k in np.linspace(0, 1, 40):
                x, y = int(x0 + (x1 - x0) * k), int(y0 + (y1 - y0) * k); nova[max(0, y - 14):y + 84, max(0, x - 34):x + 34] = True
    for x, y in M['lugares'][8:]: nova[max(0, y - 30):y + 90, max(0, x - 50):x + 50] = True
    lixo = Image.new('RGB', (W, H))  # o enfeite que ali não cabe é desenhado fora, para o sorteio seguir igual
    dens = {'vila': .2, 'ruinas': .42, 'mina': .4, 'montanha': .5, 'arcana': .4, 'vulcao': .4}
    for y, x, k in sorted(pes):
        if rng.random() < dens[k]: enfeite(*((lixo, ImageDraw.Draw(lixo)) if nova[y, x] else (im, d)), x, y, k)
    cx, cy = next(r['cidade'] for r in BASE if r['id'] == 'vulcao')
    relevo(im, cx, cy, 'vulcao', 520)
    return im


def tracado(e, liso):
    t = np.linspace(0, len(e) - 1, 160)
    p = np.stack([gaussian_filter(np.interp(t, range(len(e)), [q[i] for q in e]), liso, mode='nearest') for i in (0, 1)], 1)
    return [tuple(q) for q in p + np.sin(np.linspace(0, 14, 160))[:, None] * 5]


def estrada(d, e, liso):
    p = tracado(e, liso)
    for larg, cor in ((26, (92, 70, 48)), (19, (206, 174, 120))):
        d.line(p, fill=cor, width=larg, joint='curve')
        for x, y in p: d.ellipse((x - larg / 2, y - larg / 2, x + larg / 2, y + larg / 2), fill=cor)


def terra_batida(im, estradas):
    """As estradas em terra batida: largura que varia, dois sulcos de carroça, pedrinhas e a grama entrando pela borda.
    Todas de uma vez, para os cruzamentos se juntarem. O sorteio é próprio e não mexe no do resto do mapa."""
    sorte = np.random.default_rng(7)
    w, h = im.size
    def mancha(esc):
        r = zoom(sorte.standard_normal((h // esc + 3, w // esc + 3)), esc, order=1)[:h, :w]
        r = gaussian_filter(r, esc / 2.5)
        return r / r.std()
    linhas = [tracado(*e) for e in estradas]
    eixo = Image.new('1', (w, h))
    for p in linhas: ImageDraw.Draw(eixo).line(p, fill=1, width=1)
    dist = distance_transform_edt(~np.asarray(eixo))
    meia = 14.5 + np.clip(mancha(38), -2, 2) * 1.6 + np.clip(mancha(7), -2, 2) * 1.3  # meia largura em cada ponto
    alfa = np.clip((meia - dist) / 3.2 + .5, 0, 1)
    base = np.asarray(im, float)
    chao = np.stack([gaussian_filter(base[..., i], 14) for i in range(3)], -1)

    miolo = np.clip(1 - dist / meia, 0, 1)
    cor = np.array([146, 112, 74.]) + np.array([52, 47, 38.]) * np.clip(miolo * 2.2, 0, 1)[..., None]  # borda úmida, centro seco
    cor = cor * .86 + chao * .14  # puxa a cor da região
    sulco = np.exp(-((dist - 6.2) / 1.9) ** 2) * np.clip(.62 + mancha(30) * .3, .15, 1)
    cor -= sulco[..., None] * np.array([46, 42, 34.])
    crista = np.exp(-((dist - 9.2) / 1.3) ** 2) * .5 + np.exp(-(dist / 2.2) ** 2) * .45  # a terra empurrada pelas rodas
    cor += crista[..., None] * np.array([18, 17, 13.])
    cor += (mancha(16) * 5 + mancha(4) * 4 + gaussian_filter(sorte.standard_normal((h, w)), .7) * 9)[..., None]
    # a estrada é mais funda que o chão: sombra na borda de cima, luz na de baixo
    funda = gaussian_filter(alfa, 1.6)
    cor -= np.clip(funda - np.roll(funda, (3, 3), (0, 1)), 0, 1)[..., None] * -14 + np.clip(np.roll(funda, (-3, -3), (0, 1)) - funda, 0, 1)[..., None] * 62
    # em volta, a grama pisada
    pisado = np.exp(-(np.clip(dist - meia, 0, None) / 7) ** 2) * np.clip(.3 + mancha(12) * .16, 0, .6)
    base = base * (1 - pisado[..., None]) + np.array([142, 126, 78.]) * pisado[..., None]
    fim = Image.fromarray(np.clip(base * (1 - alfa[..., None]) + cor * alfa[..., None], 0, 255).astype('uint8'))

    d = ImageDraw.Draw(fim)
    for p in linhas:
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            passo = np.hypot(x1 - x0, y1 - y0)
            if passo < .01: continue
            nx, ny = -(y1 - y0) / passo, (x1 - x0) / passo
            for _ in range(sorte.poisson(passo * .3)):
                k, lado = sorte.random(), sorte.choice((-1, 1))
                x, y = x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
                tufo = sorte.random() < .88
                f = lado * (sorte.uniform(12, 18) if tufo else sorte.choice((sorte.uniform(0, 3), sorte.uniform(9, 17))))
                x, y = x + nx * f, y + ny * f
                xi, yi = int(x), int(y)
                if not (4 < xi < w - 4 and 8 < yi < h - 4) or (tufo and dist[yi, xi] < 10): continue
                if tufo:  # na cor do chão dali, mais clara ou mais escura
                    luz = sorte.choice((.74, .86, 1.1)); tom = tuple(int(min(255, v * luz)) for v in chao[yi, xi])
                    for dx in (-3, 0, 3): d.line((x + dx * .5, y + 2, x + dx * 1.2, y - sorte.uniform(2, 5)), fill=tom, width=2)
                else:
                    r = sorte.uniform(1.2, 2.2) if abs(f) < 9 else sorte.uniform(1.6, 3.6)
                    v = int(sorte.integers(126, 158))
                    d.ellipse((x - r * 1.3, y - r * .6, x + r * 1.5, y + r * 1.2), fill=(92, 72, 50))
                    d.ellipse((x - r * 1.25, y - r, x + r * 1.25, y + r * .8), fill=(v, v - 6, v - 20))
                    if r > 1.9: d.ellipse((x - r * .8, y - r * .8, x + r * .2, y - r * .1), fill=(v + 32, v + 28, v + 14))
    return fim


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
    i = int(rng.integers(len(ARVORES[k])))
    a = ARVORES[k][i]
    alt = int((92 if k != 'montanha' else 76) * s); a = a.resize((round(a.width * alt / a.height), alt), Image.LANCZOS)
    virada = rng.random() < .5
    if virada: a = a.transpose(Image.FLIP_LEFT_RIGHT)
    sombra = Image.new('L', (a.width * 2, a.width)); ImageDraw.Draw(sombra).ellipse((a.width * .45, a.width * .32, a.width * 1.65, a.width * .68), fill=105)
    im.paste((24, 34, 26), (x - a.width, y - a.width // 2 - 1), sombra.filter(ImageFilter.GaussianBlur(3)))
    im.paste(a, (x - a.width // 2, y - alt + 3), a)
    anotar('pinheiro' if i in PINHEIROS[k] else 'carvalho', a, x - a.width // 2, y - alt + 3, y + 3, virada)


ARVORES = {}
PINHEIROS = {'vila': (4, 5), 'ruinas': (2, 3, 4), 'montanha': (0, 1)}  # quais de arvores() são pinheiro
PECAS = []  # o que foi plantado, na ordem da pintura: nome, x e y do canto, o alfa inteiro, o limpo e o pé
# Na frente de um baú vai só a árvore ou a pedra: estes desenhos trazem pedaço do fundo da arte ou chão junto, e o contorno
# (frações da largura e da altura) deixa isso de fora. Carvalho e cristais já vêm limpos; os outros não servem para esconder baú.
LIMPO = {
    'pinheiro': '466,4 502,70 562,140 632,188 552,192 609,238 712,288 649,296 680,320 605,315 685,370 786,410 712,415 756,435 694,432 783,475 875,522 '
                '792,532 815,550 756,545 836,595 930,632 872,638 854,660 890,680 970,700 916,718 836,735 783,732 819,760 916,798 854,820 783,850 '
                '712,895 667,885 623,875 569,860 566,895 569,995 502,998 413,978 416,860 356,855 267,870 231,885 107,888 98,875 151,855 27,860 '
                '89,842 0,840 0,818 71,802 142,775 187,750 151,745 107,735 53,730 71,715 0,710 9,685 89,670 178,640 98,635 160,615 249,570 '
                '125,577 142,560 44,548 116,530 213,490 258,440 196,432 196,410 125,410 178,390 258,355 294,325 240,320 267,295 210,288 285,260 '
                '329,210 285,188 347,160 400,110 445,40',
    'mina-4': '98,680 135,577 185,531 200,448 232,387 245,319 290,303 328,311 385,159 430,144 460,58 520,3 580,83 615,106 660,243 690,341 750,346 '
              '785,425 815,539 855,569 880,630 908,713 865,736 820,751 810,797 845,812 855,850 800,860 770,850 730,865 770,895 792,941 760,959 '
              '720,949 720,908 690,898 660,903 610,888 570,888 530,895 490,873 450,883 410,883 370,850 360,918 310,923 292,880 270,865 230,850 '
              '188,835 200,782 170,774 150,759 130,721',
    'mina-2': '75,671 110,542 135,516 165,361 200,330 232,318 250,224 280,172 305,69 370,3 425,52 440,95 480,107 515,224 540,275 575,310 615,275 670,176 740,241 780,392 830,413 850,534 880,577 920,688 885,723 870,771 800,775 760,809 740,757 670,757 660,809 630,818 590,912 550,912 510,878 470,835 430,809 400,792 370,775 310,775 280,809 230,843 170,818 148,792 160,723 120,714 90,706',
    'mina-3': '92,632 120,523 165,469 185,352 240,307 280,298 315,253 335,148 390,112 435,99 460,58 560,9 645,58 670,162 695,181 715,253 770,262 810,289 840,442 870,469 920,641 870,668 860,704 830,695 830,740 835,785 800,794 835,875 800,899 745,888 735,848 670,857 630,866 610,830 570,827 530,812 500,794 470,839 430,830 390,821 350,857 310,866 270,848 225,830 230,767 185,755 170,704 140,677',
    'lava-1': '0,702 60,589 100,582 150,383 200,324 250,329 275,376 360,149 420,125 465,142 530,28 600,3 655,35 710,263 745,312 760,348 795,298 '
              '845,319 910,518 940,536 998,695 960,738 870,773 840,809 820,844 845,901 810,937 750,951 690,937 620,937 590,958 560,951 535,986 '
              '470,998 405,951 400,915 350,920 310,912 270,930 200,944 110,905 107,880 160,809 130,773 65,766 10,710',
}


def anotar(nome, a, x, y, pe, virada=False):
    inteiro = a.getchannel('A')
    limpo = None
    if nome in ('carvalho', 'cristal-1', 'cristal-2', 'cristal-3', 'montanha-1', 'montanha-2', 'montanha-3', 'montanha-4'): limpo = inteiro
    elif nome in LIMPO:
        m = Image.new('L', (a.width * 4, a.height * 4))
        ImageDraw.Draw(m).polygon([tuple(int(v) * k / 1000 for v, k in zip(p.split(','), m.size)) for p in LIMPO[nome].split()], fill=255)
        m = m.resize(a.size, Image.LANCZOS)
        limpo = ImageChops.multiply(inteiro, m.transpose(Image.FLIP_LEFT_RIGHT) if virada else m)
    PECAS.append((nome, x, y, inteiro, limpo, pe))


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
    c = rng.random()
    if k == 'vila' or (k == 'ruinas' and c < .85) or (k == 'montanha' and c >= .5): plantar(im, x, y, k, s)
    elif k == 'ruinas': return  # eram colunas soltas entre as árvores: ele mandou tirar em 25/12/2026
    elif k in ('montanha', 'vulcao') and c * 797 % 1 < .32: return  # peça larga: com todas, o chão some
    elif k == 'mina': relevo(im, x, y, f'mina-{1 + int(c * 4)}', 92 * s)
    elif k == 'montanha': relevo(im, x, y, f'montanha-{1 + int(c * 8)}', 124 * s)
    elif k == 'arcana': relevo(im, x, y, f'cristal-{1 + int(c * 3)}', 58 * s)
    elif k == 'vulcao' and c < .7: relevo(im, x, y, f'lava-{1 + int(c / .7 * 3)}', 84 * s)
    elif k == 'vulcao': relevo(im, x, y, 'poca', 72 * s)


def relevo(im, x, y, nome, larg):
    """Uma peça pintada (recortar_relevo.py) com a base em (x, y). A variante sai do sorteio que já existia, para o resto do mapa não mudar."""
    if nome not in RELEVO: RELEVO[nome] = Image.open(R / f'sprites/mapa/{nome}.png').convert('RGBA')
    a = RELEVO[nome]; a = a.resize((round(larg), round(a.height * larg / a.width)), Image.LANCZOS)
    sombra = Image.new('L', (a.width * 2, a.width)); ImageDraw.Draw(sombra).ellipse((a.width * .5, a.width * .36, a.width * 1.56, a.width * .62), fill=95)
    im.paste((30, 26, 28), (round(x - a.width), round(y - a.width / 2 - a.height * .08)), sombra.filter(ImageFilter.GaussianBlur(3)))
    im.paste(a, (round(x - a.width / 2), round(y - a.height + 5)), a)
    anotar(nome, a, round(x - a.width / 2), round(y - a.height + 5), round(y + 5))


RELEVO = {}


def nevoa(im, veus=True):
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
        if not veus: return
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


def alfa_limpo(i):
    """O alfa limpo da peça `i`, menos o chão e o fundo de quem foi pintado depois por cima dela."""
    _, px, py, _, limpo, _ = PECAS[i]
    a = limpo.copy()
    for _, x, y, inteiro, outro, _ in PECAS[i + 1:]:
        if outro is None or outro is inteiro or x >= px + a.width or px >= x + inteiro.width or y >= py + a.height or py >= y + inteiro.height: continue
        sobra = ImageChops.subtract(inteiro, outro)
        a.paste(0, (x - px, y - py), sobra.point(lambda v: 255 * (v > 96)))
    return a


def frente_dos_baus(novo):
    """Recorta de mapa.webp o que passa na frente de cada baú (pé abaixo do dele) e anota em mapa.json. `novo`: o mapa recém-desenhado,
    para deixar de fora a peça que o mapa.webp não tem."""
    mapa = Image.open(D / 'mapa/mapa.webp').convert('RGB')
    como_salvo = io.BytesIO(); novo.save(como_salvo, 'webp', quality=84, method=4); novo = Image.open(como_salvo).convert('RGB')
    igual = np.abs(np.asarray(mapa, int) - np.asarray(novo, int)).max(-1) <= 24
    bau = Image.open(D / 'pecas/bau-madeira.webp').convert('RGBA')
    bau = bau.resize((round(bau.width * 30 / bau.height), 30), Image.LANCZOS).getchannel('A').point(lambda v: 255 * (v > 128))  # 30 px: cenas/mapa.js
    recortes, frentes = [], []
    cheio = np.asarray(bau, bool)
    for b in M['baus']:
        x, y = b['em']; bx, by = x - bau.width // 2, y + 9 - bau.height
        frentes.append([])
        for i, (nome, px, py, inteiro, limpo, pe) in sorted(enumerate(PECAS), key=lambda p: p[1][5]):
            if pe <= y + 12 or px < 0 or py < 0 or px + inteiro.width > W or py + inteiro.height > H: continue
            caixa = Image.new('L', bau.size); caixa.paste(inteiro, (px - bx, py - by))
            if not ((np.asarray(caixa) > 128) & cheio).any(): continue
            solido = np.asarray(inteiro) > 128
            if (~igual[py:py + inteiro.height, px:px + inteiro.width])[solido].mean() > .02: continue  # o mapa.webp não tem essa peça
            assert limpo is not None, f'{nome} na frente do baú em {b["em"]} não tem contorno limpo: mude o lugar'
            a = alfa_limpo(i)
            corte = mapa.crop((px, py, px + a.width, py + a.height)).convert('RGBA'); corte.putalpha(a)
            frentes[-1].append([sum(c.width + 2 for c in recortes), 0, a.width, a.height, px, py, pe])
            recortes.append(corte)
    folha = Image.new('RGBA', (sum(c.width + 2 for c in recortes), max(c.height for c in recortes)))
    for c, onde in zip(recortes, (q for f in frentes for q in f)): folha.paste(c, (onde[0], 0))
    folha.save(D / 'mapa/baus-frente.webp', quality=92, method=6)
    arq, it = R / 'jogo/dados/mapa.json', iter(frentes)
    texto, n = re.subn(r'"frente": \[(\[[^\]]*\](,\[[^\]]*\])*)?\]', lambda m: '"frente": ' + json.dumps(next(it), separators=(',', ':')), arq.read_text())
    assert n == len(frentes), 'todo baú precisa do "frente" em mapa.json, mesmo vazio'
    arq.write_text(texto)


if __name__ == '__main__' and sys.argv[1:] == ['baus']:
    frente_dos_baus(nevoa(desenhar(), veus=False))

elif __name__ == '__main__':
    arte = R / 'artes/mapa-mundi.jpeg'
    base = Image.open(arte).convert('RGB').resize((W, H), Image.LANCZOS) if arte.exists() else desenhar()
    rascunho = R / 'artes/mapa-mundi-rascunho.jpeg'
    if not arte.exists() and not rascunho.exists():
        base.save(rascunho, quality=90)  # para anexar no prompt do Gemini
    final = nevoa(base)
    final.save(D / 'mapa/mapa.webp', quality=84, method=4)
    if not arte.exists(): frente_dos_baus(final)  # com a arte do Gemini não há árvores recortáveis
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
