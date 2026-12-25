"""Corta as montanhas, as rochas de lava, os cristais e o vulcão do mapa-múndi da folha artes/relevo-mapa.jpeg (fundo verde, 4x4).
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_relevo.py

Sai em sprites/mapa/<peça>-<n>.png, no tamanho que o mapa_mundi.py usa.
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

R = Path(__file__).resolve().parent.parent
PECAS = [f'mina-{i}' for i in range(1, 5)] + [f'montanha-{i}' for i in range(1, 5)] + ['lava-1', 'lava-2', 'lava-3', 'poca', 'cristal-1', 'cristal-2', 'cristal-3', 'vulcao']


def sem_verde(im):
    px = np.asarray(im.convert('RGB')).astype(float)
    sobra = np.clip(px[..., 1] - np.maximum(px[..., 0], px[..., 2]), 0, None)
    alfa = np.clip((120 - sobra) / 100, 0, 1)
    px[..., 1] -= sobra
    return np.dstack([px, alfa * 255]).clip(0, 255).astype(np.uint8)


if __name__ == '__main__':
    px = sem_verde(Image.open(R / 'artes/relevo-mapa.jpeg'))
    h, w = px.shape[:2]
    grupos, n = ndimage.label(ndimage.binary_dilation(px[..., 3] > 60, iterations=3))
    dono = np.full(n + 1, -1)
    for i, (sy, sx) in enumerate(ndimage.find_objects(grupos), 1):
        dono[i] = int((sy.start + sy.stop) / 2 * 4 / h) * 4 + int((sx.start + sx.stop) / 2 * 4 / w)
    for i, nome in enumerate(PECAS):
        q = px.copy()
        q[(dono[grupos] != i) | (q[..., 3] < 16)] = 0
        im = Image.fromarray(q)
        im = im.crop(im.getbbox())
        im.thumbnail((620, 620) if nome == 'vulcao' else (220, 220), Image.LANCZOS)
        im.save(R / f'sprites/mapa/{nome}.png', optimize=True)
        print(nome, im.size)
