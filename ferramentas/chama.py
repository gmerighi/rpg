"""Chama que fica no chão do tático (parede do Goblin Mago), feita da bola de fogo pintada: em pé, com a base achatada.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/chama.py"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

D = Path(__file__).resolve().parent.parent / 'jogo/img/efeitos'
L, A = 120, 184  # tamanho de cada quadro
for i in range(1, 5):
    a = np.asarray(Image.open(D / f'fx-bola-de-fogo-{i}.webp').convert('RGBA').rotate(-90, expand=True)).astype(float)
    a[..., :3] *= a[..., 3:] / 255  # cor já pesada pela transparência: a borda não fica escura
    h, w = a.shape[:2]
    y, x = np.mgrid[0:A, 0:L].astype(float)
    t = y / (A - 1)
    abre = .8 + .35 * np.clip((t - .55) / .45, 0, 1) ** 1.5
    sx = (x - L / 2) / abre * (w / L) + w / 2
    sy = np.where(t < .7, t / .7 * .62, .62 + (t - .7) / .3 * .33) * (h - 1)
    o = np.stack([map_coordinates(a[..., k], [sy, sx], order=1) for k in range(4)], -1)
    cor = np.where(o[..., 3:] > 1, o[..., :3] * 255 / np.maximum(o[..., 3:], 1), 0).clip(0, 255)
    alfa = o[..., 3] * np.clip((1 - t) / .1, 0, 1) ** .8
    Image.fromarray(np.dstack([cor, alfa]).astype('uint8')).save(D / f'fx-chama-{i}.webp', quality=88, method=6)
