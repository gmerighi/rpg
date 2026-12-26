"""Sons dos golpes dos monstros, feitos por síntese. Uso: uv run --with numpy python ferramentas/sons_monstros.py [nome ...] (precisa do ffmpeg).
Sem nomes, grava todos."""
import subprocess
import sys
from pathlib import Path

import numpy as np

TAXA, SAIDA = 44100, Path(__file__).resolve().parent.parent / 'jogo/som'
sorte = np.random.default_rng(7)


def tempo(s):
    return np.arange(int(TAXA * s)) / TAXA


def tom(freq):
    return np.sin(2 * np.pi * np.cumsum(freq) / TAXA)


def chiado(t, corte):  # ruído filtrado: `corte` de 0 (abafado) a 1 (aberto), podendo mudar no tempo
    r, y, v = sorte.standard_normal(len(t)), np.zeros(len(t)), 0.0
    c = np.broadcast_to(corte, len(t))
    for i in range(len(t)):
        v += c[i] * (r[i] - v)
        y[i] = v
    return y / np.abs(y).max()


def bolhas(t, n, de, ate):
    y = np.zeros(len(t))
    for _ in range(n):
        i, d = sorte.integers(0, int(len(t) * 0.8)), int(TAXA * 0.05)
        u = np.arange(min(d, len(t) - i)) / TAXA
        f = sorte.uniform(de, ate)
        y[i:i + len(u)] += tom(f * (1 + 9 * u)) * np.exp(-u * 60)
    return y


t = tempo(0.5)
cuspe = tom(420 * np.exp(-t * 7) + 90) * np.exp(-t * 14) + 0.55 * chiado(t, 0.5) * np.exp(-((t - 0.16) / 0.13) ** 2) + 0.3 * bolhas(t, 9, 500, 1100)
t = tempo(0.42)
chicote = 0.7 * chiado(t, np.clip(0.05 + t * 2.6, 0, 0.7)) * np.clip(t / 0.17, 0, 1) ** 2 * (t < 0.18) + chiado(t, 0.8) * np.exp(-np.clip(t - 0.18, 0, 9) * 55) * (t >= 0.18) + 0.6 * tom(160 + 0 * t) * np.exp(-np.clip(t - 0.18, 0, 9) * 26) * (t >= 0.18)
t = tempo(0.75)
marreta = 1.2 * tom(48 + 95 * np.exp(-t * 24)) * np.exp(-t * 8) + 0.6 * chiado(t, 0.18) * np.exp(-t * 20) + 0.3 * bolhas(t, 10, 220, 600) * np.exp(-t * 3)
t = tempo(0.7)
engolir = tom(260 - 190 * np.clip(t / 0.3, 0, 1)) * np.exp(-((t - 0.17) / 0.12) ** 2) + 0.8 * tom(95 + 130 * np.clip((t - 0.36) / 0.16, 0, 1)) * np.exp(-((t - 0.45) / 0.09) ** 2) + 0.35 * bolhas(t, 12, 180, 420)

# o aro que esquenta o cajado: metal quente na água (vem por último, para não mudar o acaso dos de cima)
t = tempo(1.1)
chiar = np.diff(sorte.standard_normal(len(t)), prepend=0.0)  # só o agudo
chiado = chiar / np.abs(chiar).max() * np.clip(t / 0.02, 0, 1) * np.exp(-t * 3.2) * (0.8 + 0.2 * np.sin(2 * np.pi * 23 * t)) + 0.35 * bolhas(t, 26, 900, 2600) * np.exp(-t * 4)

for nome, y in dict(cuspe=cuspe, chicote=chicote, marreta=marreta, engolir=engolir, chiado=chiado).items():
    if sys.argv[1:] and nome not in sys.argv[1:]:
        continue
    n = int(TAXA * 0.02)
    y[-n:] *= np.linspace(1, 0, n)
    pcm = (y / np.abs(y).max() * 0.8 * 32767).astype('<i2').tobytes()
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 's16le', '-ar', str(TAXA), '-ac', '1', '-i', '-', '-b:a', '96k', str(SAIDA / f'{nome}.mp3')], input=pcm, check=True)
