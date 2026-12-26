"""Corta as poses de golpe dos elites das folhas artes/elites/poses-<elite>.jpeg (fundo magenta).
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_poses_elites.py [mina]
Com `mina`, só os quatro da Mina, parados inclusive. ARTES=<pasta> lê as folhas de outro lugar.

Os parados da Mina vêm numa grade 2x2 (artes/elites-mina.jpeg), feita por cima de artes/base-elites-mina.png, que é a montagem dos
parados dos monstros base: a altura de cada um na montagem vale os 250 px do base no jogo, e o lugar dele também.

Cada folha foi feita a partir das poses do monstro base, em ordem alfabética, em 3 colunas por 2 linhas de uma tela de 2400x1350,
com o meio da pose no meio da célula e os pés a 30 px do fundo dela. Por isso a pose do elite volta à escala e ao lugar da pose base.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from recortar_goblins import ALTO, ARTES, VIRADAS, figuras
from recortar_npcs import sem_magenta

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img/inimigos'
ELITES = {'slime-geada': 'green-slime', 'slime-glacial': 'blue-slime', 'goblin-tormenta': 'goblin-scout',
          'saltador-trovao': 'hopper-goblin', 'esqueleto-rubro': 'skeleton-warrior', 'guarda-sangrento': 'temple-guard'}
# na ordem da grade de elites-mina.jpeg, linha a linha
MINA = {'orc-fornalha': 'orc-warrior', 'berserker-fogo': 'orc-berserker', 'golem-incandescente': 'stone-golem', 'golem-cinzas': 'moss-golem'}
LW, LH = 2400 / 3, 1350 / 2


def virar(im, base, pose=''):
    """As folhas dos elites têm as poses do lado em que vieram as do monstro base; aqui viram junto com as dele."""
    return im.transpose(Image.FLIP_LEFT_RIGHT) if pose in VIRADAS.get(base, ()) else im


def parados():
    ref, arte = (sem_magenta(Image.open(ARTES / f)) for f in ('base-elites-mina.png', 'elites-mina.jpeg'))
    w, h = arte.width // 2, arte.height // 2
    for i, (elite, base) in enumerate(MINA.items()):
        caixa = (i % 2 * w, i // 2 * h, (i % 2 + 1) * w, (i // 2 + 1) * h)
        r, a = (im.crop(caixa) for im in (ref, arte))
        solido = lambda im: im.getchannel('A').point(lambda v: 255 if v > 24 else 0).getbbox()
        rb, ab = solido(r), solido(a)
        k = ALTO / (rb[3] - rb[1])
        b = virar(Image.open(D / f'{base}.webp').convert('RGBA'), base)  # de volta ao lado da montagem
        fig = a.crop(ab)
        fig = fig.resize((round(fig.width * k), round(fig.height * k)), Image.LANCZOS)
        esq = solido(b)[0] + (ab[0] - rb[0]) * k - b.width / 2  # do meio da tela do base até a esquerda da figura
        lado = max(b.width / 2, -esq, esq + fig.width)
        tela = Image.new('RGBA', (round(lado * 2), fig.height))
        tela.paste(fig, (round(lado + esq), 0))
        virar(tela, base).save(D / f'{elite}.webp', quality=90, method=6)
        print(elite, 'base', b.size, 'elite', tela.size)


def lugar(arq, i):
    """Onde a figura da célula `i` está na folha: a mesma conta de `figuras`, que devolve só o recorte."""
    from scipy import ndimage
    a = np.asarray(sem_magenta(Image.open(ARTES / arq)))[..., 3]
    h, w = a.shape
    g, _ = ndimage.label(ndimage.binary_dilation(a > 40, iterations=4))
    m = np.zeros_like(a, bool)
    for n, (sy, sx) in enumerate(ndimage.find_objects(g), 1):
        if int((sy.start + sy.stop) / h) * 3 + int((sx.start + sx.stop) / 2 * 3 / w) == i:
            m |= g == n
    ys, xs = np.nonzero(m & (a >= 12))
    return xs.min(), ys.min(), 2400 / w


if __name__ == '__main__':
    so_mina = sys.argv[1:] == ['mina']
    parados()
    for elite, base in (MINA if so_mina else {**ELITES, **MINA}).items():
        poses = sorted(f for f in D.glob(f'{base}-*.webp'))
        bases = [Image.open(f) for f in poses]
        k = min((LW - 60) / max(i.width for i in bases), (LH - 60) / max(i.height for i in bases))
        arq = f'elites/poses-{elite}.jpeg'
        figs = [f for linha in range(2) if linha * 3 < len(poses) for f in list(figuras(arq, 2, 3, linha))[:len(poses) - linha * 3]]
        for i, (f, b, fig) in enumerate(zip(poses, bases, figs)):
            x, y, e = lugar(arq, i)
            q = e / k  # da folha para a tela do jogo
            fig = fig.resize((round(fig.width * q), round(fig.height * q)), Image.LANCZOS)
            esq = (x * e - (i % 3 + .5) * LW) / k  # do meio da pose até a esquerda da figura
            lado = max(b.width / 2, -esq, esq + fig.width)
            tela = Image.new('RGBA', (round(lado * 2), max(b.height, fig.height)))
            tela.paste(fig, (round(lado + esq), tela.height - fig.height))
            nome = f.stem.replace(base, elite)
            virar(tela, base, f.stem.removeprefix(f'{base}-')).save(D / f'{nome}.webp', quality=90, method=6)
            print(nome, 'base', b.size, 'elite', tela.size)
