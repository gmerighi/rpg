"""Trilha e efeitos da apresentação (46,6 s), sintetizados aqui. Uso: python trilha.py saida.wav"""
import sys, wave
import numpy as np
SR = 44100; E = 1.625; D = 45 + E; X = np.zeros((int((D + 4) * SR), 2)); rng = np.random.default_rng(3)   # E: título mais longo, para a narração
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
T = lambda d: np.arange(int(d * SR)) / SR
def soma(s, t, v, pan=0.):
    i = int(t * SR); s = s[:len(X) - i]
    X[i:i+len(s), 0] += s * v * np.sqrt((1 - pan) / 2); X[i:i+len(s), 1] += s * v * np.sqrt((1 + pan) / 2)
def cordas(m, d, at=.5):
    t = T(d + .8); s = sum(np.sin(2*np.pi*hz(m)*k*(1+dt)*t + k*dt*900) / k**1.7 for k in range(1, 9) for dt in (-.004, 0, .003))
    return s * np.minimum(1, t / at) * np.clip((d + .8 - t) / .8, 0, 1)
def boom(d=2.2, f0=95, f1=36):
    t = T(d); return np.sin(2*np.pi*(f1*t + (f0-f1)*(1-np.exp(-t*14))/14)) * np.exp(-t*2.3) + .25*rng.standard_normal(len(t))*np.exp(-t*38)
def ruido(d, k0, k1, pico=.5):
    t = T(d); n = np.fft.rfft(rng.standard_normal(len(t))); f = np.fft.rfftfreq(len(t), 1/SR)
    n[(f < k0) | (f > k1)] = 0; s = np.fft.irfft(n, len(t)); s /= np.abs(s).max(); u = t / d
    return s * np.where(u < pico, (u / pico) ** 2, np.exp(-(u - pico) * 7))
def metal(d=1.6):
    t = T(d); return sum(np.sin(2*np.pi*f*t) * np.exp(-t*q) for f, q in ((1870, 5), (2790, 6), (4130, 8), (5370, 10))) / 4
def taiko(v=1): 
    t = T(.6); return v * np.sin(2*np.pi*(58*t + 30*(1-np.exp(-t*30))/30)) * np.exp(-t*7)
# intro
soma(cordas(38, 3), 0, .10); soma(cordas(45, 3), 0, .05)
soma(ruido(.55, 700, 9000, .75), .82, .55, .2); soma(metal(), 1.25, .22); soma(boom(), 1.27, .9)
for i in range(5):
    t0 = 3 + i * .8; soma(taiko(), t0, .5); soma(ruido(.7, 200, 2500, .1), t0 + .3, .22, (-1) ** i * .4)
    for m in (38 - i, 45 - i, 50 - i): soma(cordas(m, .75, .1), t0, .06)
for ac, t0, d in (((38, 50, 57, 62), 7, 2.5), ((34, 46, 58, 65), 9.5, 2.5)):
    for m in ac: soma(cordas(m, d, .9), t0, .055)
for t0 in (7.5, 8.2, 8.9, 9.6): soma(taiko(), t0, .6); soma(metal(.7), t0, .035)
soma(ruido(1.2, 300, 7000, .95), 10.8, .3); soma(boom(3), 12, 1.0); soma(metal(2.4), 12, .16)
for m in (38, 45, 50, 57, 62, 66): soma(cordas(m, 2.8 + E, .05), 12, .06)
# fases: 10 blocos de 2,2 s, quatro tempos cada
AC = [(38, 57, 62, 65), (34, 58, 62, 65), (41, 57, 60, 65), (36, 55, 60, 64)]
b = .55
for i in range(10):
    t0 = 15 + E + i * 2.2; bx, *ac = AC[i % 4]
    if i == 9: bx, ac = 33, (57, 61, 64)
    soma(ruido(.5, 500, 8000, .5), t0 - .15, .16, .3); soma(boom(1.2), t0 + .3, .5)
    for m in ac: soma(cordas(m, 2.1, .12), t0, .045)
    for q in range(8): soma(cordas(bx + (12 if q % 2 else 0), .2, .01), t0 + q * b / 2, .075)
    for q, v in ((0, .7), (1, .35), (1.5, .35), (2, .6), (3, .4), (3.5, .4)): soma(taiko(), t0 + q * b, v)
# final
for ac, t0, d in (((38, 50, 57, 62, 66), 37 + E, 4), ((43, 50, 59, 62, 67), 41 + E, 1.9), ((38, 50, 57, 62, 66), 43 + E, 1.6)):
    for m in ac: soma(cordas(m, d, .6), t0, .05)
soma(boom(2.5), 37 + E, .6); soma(metal(1.2), 39.2 + E, .06)
for d, g in ((.13, .2), (.23, .14), (.37, .1)):
    n = int(d * SR); y = np.zeros_like(X); y[n:] = X[:-n, ::-1]; X = X + g * y
X = X[:int(D * SR)]; X[-int(1.5 * SR):] *= np.linspace(1, 0, int(1.5 * SR))[:, None]
X = np.tanh(X / np.percentile(np.abs(X), 99.9) * 1.0) * .8
with wave.open(sys.argv[1], 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((X * 32767).astype('<i2').tobytes())
