"""Folhas de quadros dos heróis e armas da landing (WebP). Uso: uv run --with pillow --with numpy python ferramentas/preparar_landing_herois.py"""
import json
from pathlib import Path
import numpy as np
from PIL import Image

R = Path(__file__).resolve().parent.parent; S = R / 'sprites'; D = R / 'landing/img'
CORPO, CEL = 400, (760, 560)   # altura do corpo parado e tamanho de cada quadro
REF = {'warrior': 6, 'mage': 1, 'rogue': 1, 'dwarf': 1}   # golpe em que a pose é igual à de parado
# só quadros em que o herói segura as mesmas armas, para nada piscar no meio do movimento
QUADROS = {h: ['idle-1', *w, *(f'golpe-{i}' for i in range(1, 7)), 'defend-1', 'defend-2'] for h, w in
           {'warrior': ['walk-1', 'walk-3'], 'mage': ['walk-1', 'walk-2', 'walk-3'], 'rogue': ['walk-2', 'idle-1'], 'dwarf': ['walk-2', 'walk-3']}.items()}


def abrir(h, q):
    im = Image.open(S / ('golpes' if q.startswith('golpe') else 'poses') / f'{h}-{q}.png').convert('RGBA')
    if h == 'mage' and q[:4] == 'idle':   # restos azulados do fundo ao lado do manto
        a = np.array(im); r, g, b = (a[..., i].astype(int) for i in range(3)); m = (g > r + 14) & (b > r + 14) & (abs(g - b) < 45); m[:a.shape[0] * 2 // 3] = False
        a[m] = 0; im = Image.fromarray(a)
    return im


def medir(im):   # altura do corpo, centro dos pés e chão
    a = np.asarray(im)[..., 3] > 120; ys = np.nonzero(a.any(1))[0]; xs = np.nonzero(a[ys[-1] - len(ys) // 12:ys[-1]].any(0))[0]
    return ys[-1] - ys[0], (xs[0] + xs[-1]) / 2, ys[-1]


for h, qs in QUADROS.items():
    folha = Image.new('RGBA', (CEL[0] * len(qs), CEL[1])); med = {'p': medir(abrir(h, 'idle-1')), 'g': medir(abrir(h, f'golpe-{REF[h]}'))}
    for i, q in enumerate(qs):
        im = abrir(h, q); alt, px, py = med['g' if q.startswith('golpe') else 'p']; k = CORPO / alt
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        cel = Image.new('RGBA', CEL); cel.paste(im, (round(CEL[0] / 2 - px * k), round(CEL[1] - 14 - py * k))); folha.paste(cel, (i * CEL[0], 0))
    folha.save(D / f'quadros-{h}.webp', quality=80, method=5); print(h, len(qs), (D / f'quadros-{h}.webp').stat().st_size // 1024, 'KB')
for f in sorted((S / 'armas').glob('*.png')):
    a = np.array(Image.open(f).convert('RGBA')).astype(float); a[..., 3] = np.clip((a[..., 3] - 70) / 185, 0, 1) * 255   # apaga o quadriculado quase transparente em volta do brilho
    if f.stem == 'rogue-nivel-30':   # quadriculado do fundo que o recorte deixou dentro do arco
        r, g, b = a[..., 0], a[..., 1], a[..., 2]; a[(g > r + 8) & (b > r + 8) & (abs(g - b) < 40) & (g < 150)] = 0
    im = Image.fromarray(a.astype('uint8')); im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS); im.save(D / f'arma-{f.stem}.webp', quality=80, method=5)
