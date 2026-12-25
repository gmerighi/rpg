"""Corta as poses de golpe dos elites das folhas artes/elites/poses-<elite>.jpeg (fundo magenta).
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_poses_elites.py

Cada folha foi feita a partir das poses do monstro base, em ordem alfabética, em 3 colunas por 2 linhas de uma tela de 2400x1350,
com o meio da pose no meio da célula e os pés a 30 px do fundo dela. Por isso a pose do elite volta à escala e ao lugar da pose base.
"""
from pathlib import Path

import numpy as np
from PIL import Image

from recortar_goblins import figuras

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img/inimigos'
ELITES = {'slime-geada': 'green-slime', 'slime-glacial': 'blue-slime', 'goblin-tormenta': 'goblin-scout',
          'saltador-trovao': 'hopper-goblin', 'esqueleto-rubro': 'skeleton-warrior', 'guarda-sangrento': 'temple-guard'}
LW, LH = 2400 / 3, 1350 / 2


def lugar(arq, i):
    """Onde a figura da célula `i` está na folha: a mesma conta de `figuras`, que devolve só o recorte."""
    from recortar_npcs import sem_magenta
    from scipy import ndimage
    a = np.asarray(sem_magenta(Image.open(R / 'artes' / arq)))[..., 3]
    h, w = a.shape
    g, _ = ndimage.label(ndimage.binary_dilation(a > 40, iterations=4))
    m = np.zeros_like(a, bool)
    for n, (sy, sx) in enumerate(ndimage.find_objects(g), 1):
        if int((sy.start + sy.stop) / h) * 3 + int((sx.start + sx.stop) / 2 * 3 / w) == i:
            m |= g == n
    ys, xs = np.nonzero(m & (a >= 12))
    return xs.min(), ys.min(), 2400 / w


if __name__ == '__main__':
    for elite, base in ELITES.items():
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
            tela.save(D / f'{nome}.webp', quality=90, method=6)
            print(nome, 'base', b.size, 'elite', tela.size)
