"""Trilha de mistério da apresentação (51,1 s), sintetizada aqui. Uso: python trilha_misterio.py saida.wav"""
import sys, wave
import numpy as np
SR = 44100; F = 16.625; G = 4.5; D = 46.625 + G; X = np.zeros((int((D + 5) * SR), 2)); rng = np.random.default_rng(13)   # G: ficha de números
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
T = lambda d: np.arange(int(d * SR)) / SR
def soma(s, t, v, pan=0.):
    i = int(t * SR); s = s[:len(X) - i]
    X[i:i+len(s), 0] += s * v * np.sqrt((1 - pan) / 2); X[i:i+len(s), 1] += s * v * np.sqrt((1 + pan) / 2)
def env(t, d, a, r): return np.minimum(1, t / a) * np.clip((d - t) / r, 0, 1)
def coro(m, d, a=1.2):
    t = T(d + 1.5); v = 1 + .006 * np.sin(2*np.pi*4.6*t + m)
    s = 0
    for dt in (-.006, .001, .005):
        fase = 2*np.pi*np.cumsum(hz(m) * (1 + dt) * v) / SR
        for k in range(1, 14):
            fr = hz(m) * k; g = np.exp(-((fr - 420) / 190) ** 2) + .5 * np.exp(-((fr - 800) / 160) ** 2) + .1 / k   # vogal "u/o"
            s = s + g * np.sin(k * fase + dt * 700 * k)
    return s * env(t, d + 1.5, a, 1.5)
def grave(m, d): t = T(d); return (np.sin(2*np.pi*hz(m)*t) + .5*np.sin(2*np.pi*hz(m)*1.006*t) + .25*np.sin(4*np.pi*hz(m)*t)) * env(t, d, 1.5, 2) * (1 + .25*np.sin(2*np.pi*.23*t))
def sino(m, d=3.5):
    t = T(d); return sum(a * np.sin(2*np.pi*hz(m)*r*t) * np.exp(-t*q) for r, a, q in ((1, 1, 1.4), (2.76, .5, 2.6), (5.4, .25, 5), (.5, .3, 1.0))) * np.minimum(1, t / .003)
def filtro(n, k0, k1): f = np.fft.rfftfreq(len(n), 1/SR); Z = np.fft.rfft(n); Z[(f < k0) | (f > k1)] = 0; s = np.fft.irfft(Z, len(n)); return s / np.abs(s).max()
def vento(d, c): t = T(d); return filtro(rng.standard_normal(len(t)), c * .7, c * 1.4) * (.5 + .5*np.sin(2*np.pi*t/d*2 - 1.5)) * env(t, d, 1, 1.5)
def boom(d=3): t = T(d); return np.sin(2*np.pi*(33*t + 50*(1-np.exp(-t*12))/12)) * np.exp(-t*1.7)
def coracao(): t = T(.35); return np.sin(2*np.pi*(46*t + 22*(1-np.exp(-t*35))/35)) * np.exp(-t*14)
def reverso(d): t = T(d); return filtro(rng.standard_normal(len(t)), 250, 3500) * (t / d) ** 4
soma(grave(26, D), 0, .16); soma(grave(33, D - 4), 2, .06)
for t0, c, p in ((0, 500, -.5), (9, 380, .5), (18, 620, -.4), (27, 420, .5), (36, 520, 0), (42, 440, .3)): soma(vento(11, c), t0, .06, p)
# coro: ré menor, si bemol, sol menor e o trítono (lá bemol) que não resolve
for t0, d, ac in ((0, 3, (50, 53)), (3, 4, (50, 56)), (7, 5, (46, 53, 58)), (12, 4.6, (50, 57, 62)), (F, 4.4, (50, 53, 57)), (F + 4.4, 4.4, (49, 53, 56)),
                  (F + 8.8, 4.4, (46, 53, 58)), (F + 13.2, 4.4, (50, 56, 62)), (F + 17.6, 4.4, (49, 52, 58)), (F + 22, G, (46, 53, 56)), (F + 22 + G, 8, (50, 53, 57))):
    for j, m in enumerate(ac): soma(coro(m, d), t0, .028, (-.4, .4, 0)[j])
# caixinha de música distante
for i, m in enumerate((74, 77, 76, 73, 74, 69, 68, 69)):
    soma(sino(m), .6 + i * 1.9, .05, (-1) ** i * .5)
for i in range(10): soma(sino((74, 77, 80, 76, 73, 74, 81, 80, 76, 73)[i]), F + i * 2.2 + 1.1, .045, (-1) ** i * .5)
for i, m in enumerate((74, 69, 65, 62)): soma(sino(m, 4), F + 22.4 + G + i * 1.8, .05, (-1) ** i * .4)
# impactos nas viradas de cena
soma(reverso(1.1), .15, .14); soma(boom(), 1.27, .55); soma(sino(50, 4), 1.27, .10)
for i in range(5): soma(boom(1.3), 3.3 + i * .8, .22)
soma(reverso(1.6), 10.4, .16); soma(boom(4), 12, .6); soma(sino(38, 5), 12, .16)
for i in range(10): soma(boom(1.8), F + .3 + i * 2.2, .3); soma(reverso(.6), F - .3 + i * 2.2, .06, (-1) ** i * .3)
for t0 in np.arange(7.2, 11.8, 1.15): soma(coracao(), t0, .4); soma(coracao(), t0 + .27, .26)
for t0 in np.arange(F + .9, F + 22, 1.1): soma(coracao(), t0, .3); soma(coracao(), t0 + .26, .2)
for t0 in (F + 22, F + 22.7, F + 23.1, F + 23.5): soma(boom(1.6), t0, .3); soma(sino(62, 2), t0, .05)
# sala grande
n = int(3.2 * SR); t = np.arange(n) / SR; Y = np.zeros_like(X); N = len(X) + n
for c in (0, 1):
    ir = filtro(rng.standard_normal(n), 120, 4200) * np.exp(-t * 1.9); ir /= np.sqrt(np.sum(ir ** 2))
    Y[:, c] = np.fft.irfft(np.fft.rfft(X[:, c], N) * np.fft.rfft(ir, N), N)[:len(X)]
X = (X + .55 * Y)[:int(D * SR)]; X[-int(2 * SR):] *= np.linspace(1, 0, int(2 * SR))[:, None]
X = np.tanh(X / np.percentile(np.abs(X), 99.8)) * .8
with wave.open(sys.argv[1], 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((X * 32767).astype('<i2').tobytes())
