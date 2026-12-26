"""Artes da fase 2 (poses dos goblins, o retrato do Mago e os fundos da floresta), dos esqueletos das Ruínas, com o fogo azul do Esqueleto Mago,
e dos monstros e chefes da Mina, com o fogo verde do Xamã, as pedras e o punho do Golem de Ferro e o aro queimado.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_goblins.py [monstro | floresta | fogo-azul | fogo-verde | ferro ...]
Sem nomes, gera tudo. ARTES=<pasta> lê as folhas de outro lugar (as novas ainda não estão no git).

Sai em jogo/img/inimigos/<goblin>[-<pose>].webp, jogo/img/npcs/retrato-goblin-mage.webp e jogo/img/cenarios/floresta*.webp.
Todas as poses de um goblin saem na mesma escala, com os pés embaixo e o corpo no meio da tela.
"""
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

from recortar_npcs import sem_magenta

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img'
ARTES = Path(os.environ.get('ARTES', R / 'artes'))
ALTO = 250  # altura do corpo parado, em px
# folha, linhas, colunas, linha usada e pose de cada coluna; None fica de fora
FOLHAS = {
    'goblin-scout': ('acoes-inimigos-nivel-01-10.jpeg', 3, 5, 0, ['', 'dano', 'armar', 'bater', 'caido']),
    'hopper-goblin': ('acoes-inimigos-goblins.jpeg', 2, 5, 0, ['', 'dano', None, 'bater', 'caido']),
    'goblin-mage': ('acoes-inimigos-goblins.jpeg', 2, 5, 1, ['', 'dano', 'erguer', 'atirar', 'caido']),
    'skeleton-warrior': ('acoes-inimigos-nivel-01-10.jpeg', 3, 5, 2, ['', 'dano', 'armar', 'bater', 'caido']),
    'two-handed-skeleton': ('acoes-inimigos-esqueletos.jpeg', 2, 5, 0, ['', 'dano', 'armar', 'bater', 'caido']),
    'temple-guard': ('acoes-inimigos-esqueletos.jpeg', 2, 5, 0, ['', 'dano', 'armar', 'bater', 'caido']),  # o Duas Mãos recolorido
    'skeleton-mage': ('acoes-inimigos-esqueletos.jpeg', 2, 5, 1, ['', 'dano', 'erguer', 'atirar', 'caido']),
    # os da Mina: a escala sai da altura do corpo parado, e a arma passa dele
    'orc-warrior': ('acoes-inimigos-nivel-01-10.jpeg', 3, 5, 1, ['', 'dano', 'armar', 'bater', 'caido']),
    'orc-berserker': ('acoes-orc-berserker.jpeg', 1, 5, 0, ['', 'dano', 'armar', 'bater', 'caido']),
    'stone-golem': ('acoes-inimigos-golens.jpeg', 3, 5, 0, ['', 'dano', 'armar', 'bater', 'caido']),
    'moss-golem': ('acoes-inimigos-golens.jpeg', 3, 5, 1, ['', 'dano', 'armar', 'bater', 'caido']),
    # os chefes da Mina (a linha 1 da folha dos orcs saiu errada: não é usada)
    'iron-golem': ('acoes-inimigos-golens.jpeg', 3, 5, 2, ['', 'dano', 'armar', 'bater', 'caido']),
    'orc-shaman': ('acoes-inimigos-orcs.jpeg', 2, 5, 1, ['', 'dano', 'erguer', 'atirar', 'caido']),
}
# Todo monstro olha para a esquerda, onde ficam os heróis. Estas poses vieram olhando para a direita na folha e saem espelhadas.
VIRADAS = {'orc-warrior': ('', 'dano', 'armar')}
# retrato dos magos e dos chefes da Mina, em fração da figura parada: esquerda, topo e lado (pela largura)
BUSTOS = {'goblin-mage': (0.27, 0.07, 0.66), 'skeleton-mage': (0.25, 0.0, 0.66), 'orc-shaman': (0.3, 0.12, 0.64),
          'iron-golem': (0.07, 0.0, 0.72)}  # o do golem sai da imagem pronta, que já tem o A no peito
# centro das duas órbitas do Duas Mãos em cada pose, em px da figura recortada: é onde o Guarda do Templo ganha o brilho
OLHOS = {0: ((271, 68, 11), (304, 66, 11)), 1: ((205, 101, 11), (233, 89, 11)), 2: ((155, 228, 11), (187, 229, 11)), 3: ((250, 68, 11), (283, 66, 11)), 4: ((106, 97, 10), (120, 68, 10))}
# as poses do salto vieram em outra folha, com o Saltador maior: a largura de faca a faca acerta a escala
SALTO = ('acoes-goblin-saltador.jpeg', 1, 2, 0, ['agachar', 'salto'])


def figuras(arq, linhas, colunas, linha):
    """Cada desenho inteiro, separado pela célula onde está o centro dele: arma que passa da linha não é cortada."""
    im = sem_magenta(Image.open(ARTES / arq))
    px = np.asarray(im)
    h, w = px.shape[:2]
    grupos, n = ndimage.label(ndimage.binary_dilation(px[..., 3] > 40, iterations=4))
    dono = np.full(n + 1, -1)
    for i, (sy, sx) in enumerate(ndimage.find_objects(grupos), 1):
        dono[i] = int((sy.start + sy.stop) / 2 * linhas / h) * colunas + int((sx.start + sx.stop) / 2 * colunas / w)
    for c in range(linha * colunas, (linha + 1) * colunas):
        q = px.copy()
        q[dono[grupos] != c] = 0
        q[q[..., 3] < 12] = 0
        fig = Image.fromarray(q)
        yield fig.crop(fig.getbbox())


def pele(p):
    return (p[..., 3] > 200) & (p[..., 1] > p[..., 0] + 12) & (p[..., 1] > p[..., 2] + 30)


def osso(p):
    r, g, b = p[..., 0], p[..., 1], p[..., 2]
    return (p[..., 3] > 200) & (r > 165) & (r >= g) & (g > b + 12) & (r - b > 35) & (r - b < 120)


def pedra(p):
    """O corpo dos golens: a pedra, sem o clarão do soco, que é muito mais claro."""
    return (p[..., 3] > 200) & (p[..., :3].max(-1) < 170)


def meio(im, cor=pele):
    """Centro do corpo: a mediana da pele verde (ou do osso), para arma e chama não puxarem o desenho para o lado."""
    return int(np.median(np.nonzero(cor(np.asarray(im).astype(int)))[1]))


def guarda(im, olhos):
    """O Guarda do Templo: o osso azulado e frio, o metal escurecido, brilho azul nas órbitas e o corte azul."""
    p = np.asarray(im).astype(float)
    cor, alfa = p[..., :3], p[..., 3]
    r, g, b = cor[..., 0], cor[..., 1], cor[..., 2]
    claro = cor @ np.array([0.3, 0.59, 0.11])
    frio = claro[..., None] * np.array([0.64, 0.82, 1.02]) + np.array([0, 4, 14])  # tudo esfria um pouco
    osso_m = (r >= g) & (g > b + 8) & (claro > 90)
    saida = np.where(osso_m[..., None], frio, cor * np.array([0.78, 0.86, 1.02]))
    corte = (b > 190) & (b > r + 12) & (claro > 150)  # o rastro do golpe, claro e puxado para o roxo
    saida = np.where(corte[..., None], np.stack([r * 0.45, g * 0.95, np.full_like(b, 255)], -1), saida)
    yy, xx = np.mgrid[0:p.shape[0], 0:p.shape[1]]
    for x, y, raio in olhos:
        d = np.hypot(xx - x, yy - y) / raio
        luz = np.clip(1.5 - d, 0, 1)[..., None] * (alfa[..., None] > 0)
        miolo = np.clip(1 - d * 1.8, 0, 1)[..., None]
        saida = saida * (1 - luz) + np.array([60, 170, 255]) * luz
        saida = saida * (1 - miolo) + np.array([225, 250, 255]) * miolo
    return Image.fromarray(np.dstack([saida, alfa]).clip(0, 255).astype(np.uint8), 'RGBA')


# o centro do peito do Golem de Ferro em cada pose, em px da imagem pronta; na caída (4) o peito não aparece
PEITO = {0: (115, 94), 1: (155, 96), 2: (119, 123), 3: (170, 112)}


def marca_do_cla(tela, centro, r=27, lado=4):
    """O A num círculo, gravado no ferro: sulco escuro, com a beirada de cobre acendendo embaixo (o mesmo A da espada)."""
    n = (r + 8) * 2
    g = Image.new('RGBA', (n * lado, n * lado))
    d, c = ImageDraw.Draw(g), n * lado / 2

    def traco(dx, cor, w):
        o, a, w = c + dx * lado, r * lado, w * lado
        d.ellipse([o - a, o - a, o + a, o + a], outline=cor, width=w)
        pontas = [(o - a * 0.46, o + a * 0.56), (o, o - a * 0.64), (o + a * 0.46, o + a * 0.56)]
        d.line(pontas, fill=cor, width=w, joint='curve')
        d.line([(o - a * 0.27, o + a * 0.16), (o + a * 0.27, o + a * 0.16)], fill=cor, width=w)
        for x, y in (pontas[0], pontas[2]):
            d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=cor)

    d.ellipse([c - r * lado, c - r * lado, c + r * lado, c + r * lado], fill=(30, 22, 20, 150))
    traco(1.6, (255, 196, 118, 255), 6)
    traco(0, (24, 14, 12, 255), 6)
    traco(-0.2, (255, 150, 60, 255), 2)
    tela.alpha_composite(g.resize((n, n), Image.LANCZOS), (centro[0] - n // 2, centro[1] - n // 2))


def guardar(im, k, nome, cor=pele, pintar=None, selo=None, virar=False):
    if virar:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    pronta = pintar(im) if pintar else im
    im, pronta = (i.resize((round(i.width * k), round(i.height * k)), Image.LANCZOS) for i in (im, pronta))
    m = meio(im, cor)  # pelo desenho original: recolorido, o osso já não se reconhece
    lado = max(m, im.width - m) + 2
    tela = Image.new('RGBA', (lado * 2, im.height))
    tela.paste(pronta, (lado - m, 0))
    if selo:
        marca_do_cla(tela, selo)
    tela.save(D / f'inimigos/{nome}.webp', quality=88, method=4)
    print(nome, tela.size)


def cenario(im, nome, caixa=None, espelhar=False):
    if caixa:
        k = im.width / 1280
        x, y = caixa
        im = im.crop((round(x * k), round(y * k), round((x + 960) * k), round((y + 540) * k)))
    im = im.resize((1280, 720), Image.LANCZOS)
    if espelhar:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    im.save(D / f'cenarios/{nome}.webp', quality=82, method=4)


def fogo_verde():
    """O fogo do Orc Xamã: a bola, o estouro e a chama do chão, com o vermelho e o verde trocados."""
    for nome, verde, n in (('bola-de-fogo', 'bola-verde', 4), ('explosao-fogo', 'explosao-verde', 5), ('chama', 'chama-verde', 4)):
        for i in range(1, n + 1):
            p = np.asarray(Image.open(D / f'efeitos/fx-{nome}-{i}.webp').convert('RGBA'))
            Image.fromarray(p[..., [1, 0, 2, 3]].copy()).save(D / f'efeitos/fx-{verde}-{i}.webp', quality=90, method=4)


def pedra_solta(d, x, y, r, giro, lado):
    """Um bloco de pedra de sete cantos, com contorno escuro, face clara em cima e um veio."""
    raios = (1.0, 0.82, 1.05, 0.9, 1.0, 0.78, 0.95)
    p = [((x + r * q * np.cos(giro + i * 0.898)) * lado, (y + r * q * np.sin(giro + i * 0.898)) * lado) for i, q in enumerate(raios)]
    d.polygon(p, fill=(118, 108, 98, 255))
    d.polygon([(px * 0.6 + (x - r * 0.18) * lado * 0.4, py * 0.6 + (y - r * 0.25) * lado * 0.4) for px, py in p], fill=(160, 150, 136, 255))
    d.line([*p, p[0]], fill=(38, 30, 28, 255), width=max(2, round(r * 0.13)) * lado, joint='curve')
    d.line([p[1], (x * lado, (y + r * 0.1) * lado), p[4]], fill=(70, 60, 54, 255), width=2 * lado)


def ferro():
    """As pedras da Queda de pedras (caindo, batendo e no chão, como a brasa) e o Punho de ferro, que é o de magma sem o fogo."""
    lado, (w, h) = 3, (220, 200)
    for i in range(1, 5):
        g = Image.new('RGBA', (w * lado, h * lado))
        d = ImageDraw.Draw(g)
        if i < 3:  # caindo, girando, com o risco no ar
            for x, y0, y1 in ((88, 30, 92), (110, 12, 80), (133, 36, 96)):
                d.line([(x * lado, y0 * lado), (x * lado, y1 * lado)], fill=(205, 196, 180, 120), width=5 * lado)
            pedra_solta(d, 110, 132, 40, 0.3 if i == 1 else 0.75, lado)
        else:
            for x, y, r in ((70, 170, 26), (112, 178, 34), (156, 172, 22)):  # a poeira
                d.ellipse([(x - r) * lado, (y - r * 0.6) * lado, (x + r) * lado, (y + r * 0.6) * lado], fill=(190, 172, 146, 150 if i == 3 else 90))
            for x, y, r in ((60, 130, 13), (158, 122, 15), (112, 100, 9), (182, 160, 9), (38, 166, 8)) if i == 3 else ((58, 172, 11), (170, 176, 10)):
                pedra_solta(d, x, y, r, x / 30, lado)
            pedra_solta(d, 112, 160, 30, 1.1, lado)
        g.resize((w, h), Image.LANCZOS).save(D / f'efeitos/fx-pedra-{i}.webp', quality=90, method=4)
        p = np.asarray(Image.open(D / f'efeitos/fx-punho-{i}.webp').convert('RGBA')).astype(float)
        claro = p[..., :3] @ np.array([0.3, 0.59, 0.11])
        aco = claro[..., None] * np.array([0.86, 0.9, 0.98]) + 6
        quente = np.clip((claro - 120) / 90, 0, 1)[..., None]  # as frestas continuam acesas, como o visor dele
        cor = aco * (1 - quente * 0.55) + p[..., :3] * quente * 0.55
        Image.fromarray(np.dstack([cor, p[..., 3]]).clip(0, 255).astype(np.uint8), 'RGBA').save(D / f'efeitos/fx-punho-ferro-{i}.webp', quality=90, method=4)


def aro():
    """O aro queimado que fica no cajado caído dos dois magos: anel chamuscado, ainda em brasa por dentro, com um fio de vapor."""
    lado, n = 4, 72
    g = Image.new('RGBA', (n * lado, n * lado))
    d = ImageDraw.Draw(g)

    def anel(folga, cor, w):
        d.ellipse([(12 - folga) * lado, (30 - folga) * lado, (60 + folga) * lado, (64 + folga) * lado], outline=cor, width=w * lado)

    anel(3, (20, 12, 10, 170), 6)
    anel(0, (34, 20, 16, 255), 10)
    anel(-3, (255, 122, 40, 255), 3)
    anel(-4, (255, 226, 150, 255), 1)
    brilho = g.filter(ImageFilter.GaussianBlur(3 * lado))
    brilho.alpha_composite(g)
    d = ImageDraw.Draw(brilho)
    for x, amp in ((28, 3), (43, -3)):
        d.line([((x + amp * np.sin(t / 3.2)) * lado, (30 - t) * lado) for t in range(0, 27)], fill=(225, 225, 232, 190), width=3 * lado, joint='curve')
    brilho.resize((n, n), Image.LANCZOS).save(D / 'efeitos/aro.webp', quality=92, method=4)


def fogo_azul():
    """A bola de fogo, o estouro, a chama do chão e a brasa da chuva, com o vermelho e o azul trocados."""
    for nome, azul, n in (('bola-de-fogo', 'bola-azul', 4), ('explosao-fogo', 'explosao-azul', 5), ('chama', 'chama-azul', 4), ('brasa', 'brasa-azul', 4)):
        for i in range(1, n + 1):
            p = np.asarray(Image.open(D / f'efeitos/fx-{nome}-{i}.webp').convert('RGBA'))
            Image.fromarray(p[..., [2, 1, 0, 3]].copy()).save(D / f'efeitos/fx-{azul}-{i}.webp', quality=90, method=4)


if __name__ == '__main__':
    so = sys.argv[1:]
    for nome, (*folha, poses) in FOLHAS.items():
        if so and nome not in so:
            continue
        figs = list(figuras(*folha))
        k = ALTO / figs[0].height
        cor = osso if 'skeleton' in nome or nome == 'temple-guard' else pedra if 'golem' in nome else pele
        for i, (pose, f) in enumerate(zip(poses, figs)):
            if pose is not None:
                guardar(f, k, f'{nome}-{pose}' if pose else nome, cor, (lambda im, olhos=OLHOS[i]: guarda(im, olhos)) if nome == 'temple-guard' else None,
                        PEITO.get(i) if nome == 'iron-golem' else None, pose in VIRADAS.get(nome, ()))
        if nome == 'hopper-goblin':
            salto = list(figuras(*SALTO[:-1]))
            ks = k * figs[0].width / salto[0].width
            for pose, f in zip(SALTO[-1], salto):
                guardar(f, ks, f'{nome}-{pose}')
        if nome in BUSTOS:
            f, (x, y, lado) = Image.open(D / f'inimigos/{nome}.webp').convert('RGBA') if nome == 'iron-golem' else figs[0], BUSTOS[nome]
            f.crop((round(x * f.width), round(y * f.height), round((x + lado) * f.width), round(y * f.height + lado * f.width))).resize((280, 280), Image.LANCZOS).save(D / f'npcs/retrato-{nome}.webp', quality=90, method=4)
    if not so or 'floresta' in so:
        floresta = Image.open(ARTES / 'batalhas/batalha-1e-floresta.jpeg').convert('RGB')
        cenario(floresta, 'floresta')
        cenario(floresta, 'floresta-2', (0, 60))  # a carroça saqueada
        cenario(floresta, 'floresta-3', (320, 40), espelhar=True)  # a barreira de estacas, do outro lado
    if not so or 'fogo-azul' in so:
        fogo_azul()
    if not so or 'fogo-verde' in so:
        fogo_verde()
    if not so or 'ferro' in so:
        ferro()
        aro()
