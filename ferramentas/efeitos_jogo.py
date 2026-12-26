"""Efeitos sonoros do jogo, sintetizados aqui (nada de banco de sons). Uso: uv run --with numpy python ferramentas/efeitos_jogo.py
Copia também as três camadas da trilha da landing para jogo/som. Precisa do ffmpeg."""
import shutil
import subprocess
from pathlib import Path

import numpy as np

SR = 44100
R = Path(__file__).resolve().parent.parent
D = R / 'jogo/som'
D.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(7)


def T(d): return np.arange(int(d * SR)) / SR
def nota(m): return 440 * 2 ** ((m - 69) / 12)
def varre(f0, f1, d, k=1.0):
    """Seno que desliza de f0 a f1."""
    u = (T(d) / d) ** k
    return np.sin(2 * np.pi * np.cumsum(f0 + (f1 - f0) * u) / SR)
def ruido(d, lo, hi):
    n = int(d * SR)
    Z = np.fft.rfft(rng.standard_normal(n)); f = np.fft.rfftfreq(n, 1 / SR)
    Z *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    s = np.fft.irfft(Z, n)
    return s / np.abs(s).max()
def cai(d, q, a=.004, fim=.02): t = T(d); return np.minimum(1, t / a) * np.exp(-t * q) * np.clip((d - t) / fim, 0, 1)
def onda(d, pico): t = T(d) / d; return np.where(t < pico, t / pico, (1 - t) / (1 - pico)) ** 2
def sino(m, d, q=5): return sum(a * np.sin(2 * np.pi * nota(m) * r * T(d)) for r, a in ((1, 1), (2, .35), (3.01, .15))) * cai(d, q)
def bronze(m, d, q):
    """Sino de igreja: parciais desafinados, e os agudos morrem antes."""
    return sum(a * np.sin(2 * np.pi * nota(m) * r * T(d)) * np.exp(-T(d) * q * r * .5)
               for r, a in ((.5, .5), (1, 1), (1.19, .55), (1.5, .4), (2, .6), (2.74, .3), (4.07, .18))) * np.clip((d - T(d)) / .05, 0, 1) * np.minimum(1, T(d) / .003)
def junta(d, *partes):
    X = np.zeros(int(d * SR))
    for t0, s, v in partes:
        i = int(t0 * SR); s = s[:len(X) - i]; X[i:i + len(s)] += s * v
    return X


metal = sum(np.sin(2 * np.pi * f * T(.4)) for f in (2130, 3370, 4710, 5930)) / 4 * cai(.4, 13)
SONS = {
    'espada': junta(.45, (0, ruido(.16, 900, 6000) * onda(.16, .6), .8), (.07, metal, .35)),
    'martelo': junta(.5, (0, varre(130, 38, .4, .4) * cai(.4, 9), 1), (0, ruido(.12, 200, 1800) * cai(.12, 30), .7)),
    'flecha': junta(.3, (0, varre(420, 150, .1) * cai(.1, 35), .5), (.02, ruido(.24, 1800, 7000) * onda(.24, .2), .6)),
    'fogo': junta(.5, (0, ruido(.5, 150, 1500) * onda(.5, .25), 1), (0, varre(110, 230, .4) * onda(.4, .4), .3)),
    'explosao': junta(.8, (0, ruido(.8, 40, 1300) * cai(.8, 6), 1), (0, varre(95, 30, .6, .5) * cai(.6, 6), .9)),
    'pulo': junta(.25, (0, varre(150, 430, .22, 1.4) * onda(.22, .3), .8), (0, ruido(.08, 300, 1500) * cai(.08, 40), .25)),
    'gosma': junta(.25, (0, varre(330, 110, .16, .5) * cai(.16, 16), .8), (0, ruido(.18, 250, 1700) * cai(.18, 22), .7)),
    'tapa': junta(.25, (0, varre(180, 60, .2, .5) * cai(.2, 16), 1), (0, ruido(.1, 400, 2600) * cai(.1, 32), .6)),
    'poca': junta(.65, (0, varre(300, 55, .5, .6) * (1 + .5 * np.sin(2 * np.pi * 17 * T(.5))) * cai(.5, 5), .6), (0, ruido(.6, 200, 1200) * cai(.6, 8), .6)),
    'nivel': junta(1.5, *[(i * .1, sino(m, 1.0, 4), .5) for i, m in enumerate((62, 66, 69, 74, 78))]),
    'item': junta(1.0, (0, sino(81, .7, 6), .5), (.12, sino(86, .8, 5), .5)),
    'derrota': junta(1.8, *[(i * .28, sino(m, 1.1, 3), .5) for i, m in enumerate((62, 60, 56, 50))]),
    'toque': junta(.07, (0, varre(900, 620, .06) * cai(.06, 60), .6)),
    'adaga': junta(.22, (0, ruido(.09, 2200, 9000) * onda(.09, .5), .8), (.03, metal[:int(.19 * SR)] * cai(.19, 22), .3)),
}
# Golpe da Sacerdotisa, escolhido em 26/12/2026: sorteio próprio, para sair igual ao aprovado
rng = np.random.default_rng(11)
SONS['sino-lanca'] = junta(.55, (0, ruido(.4, 500, 3500) * onda(.4, .7), .35), (.05, bronze(62, .5, 5), .55))
SONS['sino-acerta'] = junta(.9, (0, bronze(50, .9, 3.2), .8), (0, varre(140, 45, .3, .5) * cai(.3, 12, fim=.03), .8), (0, ruido(.25, 700, 5000) * cai(.25, 18, fim=.03), .4))
for nome in ('sino-lanca', 'sino-acerta'):
    SONS[nome] *= np.clip((len(SONS[nome]) / SR - T(len(SONS[nome]) / SR)) / .03, 0, 1)
for nome, s in SONS.items():
    s = (s / np.abs(s).max() * .8 * 32767).astype('<i2').tobytes()
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 's16le', '-ar', str(SR), '-ac', '1', '-i', '-', '-b:a', '96k', str(D / f'{nome}.mp3')], input=s, check=True)
for n in ('misterio', 'tensao', 'forja'):
    shutil.copy(R / f'landing/som/{n}.mp3', D)
print(len(SONS), 'efeitos e 3 trilhas,', sum(f.stat().st_size for f in D.iterdir()) // 1024, 'KB')
