"""Artes da fase 2 (poses dos goblins, o retrato do Mago e os fundos da floresta) e dos esqueletos das Ruínas, com o fogo azul do Esqueleto Mago.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_goblins.py [monstro | floresta | fogo-azul ...]
Sem nomes, gera tudo.

Sai em jogo/img/inimigos/<goblin>[-<pose>].webp, jogo/img/npcs/retrato-goblin-mage.webp e jogo/img/cenarios/floresta*.webp.
Todas as poses de um goblin saem na mesma escala, com os pés embaixo e o corpo no meio da tela.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from recortar_npcs import sem_magenta

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img'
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
}
# retrato dos magos, em fração da figura parada: esquerda, topo e lado (pela largura)
BUSTOS = {'goblin-mage': (0.27, 0.07, 0.66), 'skeleton-mage': (0.25, 0.0, 0.66)}
# centro das duas órbitas do Duas Mãos em cada pose, em px da figura recortada: é onde o Guarda do Templo ganha o brilho
OLHOS = {0: ((271, 68, 11), (304, 66, 11)), 1: ((205, 101, 11), (233, 89, 11)), 2: ((155, 228, 11), (187, 229, 11)), 3: ((250, 68, 11), (283, 66, 11)), 4: ((106, 97, 10), (120, 68, 10))}
# as poses do salto vieram em outra folha, com o Saltador maior: a largura de faca a faca acerta a escala
SALTO = ('acoes-goblin-saltador.jpeg', 1, 2, 0, ['agachar', 'salto'])


def figuras(arq, linhas, colunas, linha):
    """Cada desenho inteiro, separado pela célula onde está o centro dele: arma que passa da linha não é cortada."""
    im = sem_magenta(Image.open(R / 'artes' / arq))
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


def guardar(im, k, nome, cor=pele, pintar=None):
    pronta = pintar(im) if pintar else im
    im, pronta = (i.resize((round(i.width * k), round(i.height * k)), Image.LANCZOS) for i in (im, pronta))
    m = meio(im, cor)  # pelo desenho original: recolorido, o osso já não se reconhece
    lado = max(m, im.width - m) + 2
    tela = Image.new('RGBA', (lado * 2, im.height))
    tela.paste(pronta, (lado - m, 0))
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
                guardar(f, k, f'{nome}-{pose}' if pose else nome, cor, (lambda im, olhos=OLHOS[i]: guarda(im, olhos)) if nome == 'temple-guard' else None)
        if nome == 'hopper-goblin':
            salto = list(figuras(*SALTO[:-1]))
            ks = k * figs[0].width / salto[0].width
            for pose, f in zip(SALTO[-1], salto):
                guardar(f, ks, f'{nome}-{pose}')
        if nome in BUSTOS:
            f, (x, y, lado) = figs[0], BUSTOS[nome]
            f.crop((round(x * f.width), round(y * f.height), round((x + lado) * f.width), round(y * f.height + lado * f.width))).resize((280, 280), Image.LANCZOS).save(D / f'npcs/retrato-{nome}.webp', quality=90, method=4)
    if not so or 'floresta' in so:
        floresta = Image.open(R / 'artes/batalhas/batalha-1e-floresta.jpeg').convert('RGB')
        cenario(floresta, 'floresta')
        cenario(floresta, 'floresta-2', (0, 60))  # a carroça saqueada
        cenario(floresta, 'floresta-3', (320, 40), espelhar=True)  # a barreira de estacas, do outro lado
    if not so or 'fogo-azul' in so:
        fogo_azul()
