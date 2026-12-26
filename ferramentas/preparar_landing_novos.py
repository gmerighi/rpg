"""Sacerdotisa e Necromante na landing: folha de quadros, figura parada e armas (WebP), a partir das folhas de artes/roupas.
Uso: ARTES=<pasta artes> uv run --with pillow --with numpy --with scipy python ferramentas/preparar_landing_novos.py [pasta das armas do Necromante]"""
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

R = Path(__file__).resolve().parent.parent; D = R / 'landing/img'; ARTES = Path(os.environ.get('ARTES', R / 'artes'))
ITENS = [Path(p) for p in sys.argv[1:]] + [R / 'jogo/img/itens']
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.argv = [sys.argv[0], str(R)]  # recortar.py lê a raiz daqui
from recortar import chroma_magenta  # noqa: E402
from recortar_roupas import LUZES  # noqa: E402

CORPO, CEL = 400, (760, 560)   # os mesmos de preparar_landing_herois.py
# lugar de cada pose na folha (537x504 por célula, pés em 268,480), na ordem de vestido.js: parado, andar 1 a 3, golpes 1 a 6, defesa 1 e 2
QUADROS = [0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
ALTURA = {'priestess': 322, 'necromancer': 322}  # do pé ao alto da cabeça na folha, em px


def dourar(h, cor):   # a luz da Sacerdotisa sai salmão no magenta; o mesmo conserto de recortar_roupas.py, na folha inteira
    for x0, y0, x1, y1 in LUZES.get(h, []):
        c = cor[y0:y1, x0:x1]; r, g, b = c[..., 0].copy(), c[..., 1], c[..., 2]; m = (r > 185) & (r - b > 15)
        c[..., 1] = np.where(m, np.maximum(g, r * .84), g); c[..., 2] = np.where(m, np.minimum(b, c[..., 1] * .86), b)
    return cor


for h, alt in ALTURA.items():
    cor, alfa = chroma_magenta(np.asarray(Image.open(ARTES / f'roupas/pronta-{h}-10.jpeg').convert('RGB')).astype(float))
    grupos, q = ndimage.label(alfa > .05); areas = np.bincount(grupos.ravel(), minlength=q + 1); alfa[areas[grupos] < 300] = 0   # poeira do fundo
    im = Image.fromarray(np.dstack([dourar(h, cor), alfa * 255]).clip(0, 255).astype('uint8'))
    k = CORPO / alt; folha = Image.new('RGBA', (CEL[0] * len(QUADROS), CEL[1]))
    for n, i in enumerate(QUADROS):
        x, y = (i % 5) * 537 + 268, (i // 5) * 504 + 480; meia, cima = round(CEL[0] / 2 / k), round((CEL[1] - 14) / k)
        x0, y0, x1, y1 = x - meia, y - cima, x + meia, y + round(14 / k)
        cel = Image.new('RGBA', (x1 - x0, y1 - y0)); lim = ((i % 5) * 537, (i // 5) * 504 - 40, (i % 5 + 1) * 537, (i // 5 + 1) * 504 - 12)
        caixa = (max(x0, lim[0], 0), max(y0, lim[1], 0), min(x1, lim[2]), min(y1, lim[3]))
        cel.paste(im.crop(caixa), (caixa[0] - x0, caixa[1] - y0)); folha.paste(cel.resize(CEL, Image.LANCZOS), (n * CEL[0], 0))
    folha.save(D / f'quadros-{h}.webp', quality=80, method=5)
    # a figura parada no mesmo quadro de mage.webp: corpo de mesma altura e pés no mesmo lugar
    q = np.asarray(Image.open(D / 'mage.webp').convert('RGBA'))[..., 3] > 120; ys = np.nonzero(q.any(1))[0]; xs = np.nonzero(q[ys[-1] - 40:].any(0))[0]
    k = (ys[-1] - ys[0]) / CORPO; p = folha.crop((0, 0, *CEL)); p = p.resize((round(CEL[0] * k), round(CEL[1] * k)), Image.LANCZOS)
    parado = Image.new('RGBA', q.shape[::-1]); parado.paste(p, (round((xs[0] + xs[-1]) / 2 - p.width / 2), round(ys[-1] - (CEL[1] - 14) * k))); parado.save(D / f'{h}.webp', quality=84, method=5)
    for nivel in (1, 5, 10):
        arma = next(p / f'arma-{h}-{nivel}.webp' for p in ITENS if (p / f'arma-{h}-{nivel}.webp').exists())
        Image.open(arma).save(D / f'arma-{h}-nivel-{nivel:02d}.webp', quality=88, method=5)
    print(h, (D / f'quadros-{h}.webp').stat().st_size // 1024, 'KB')
