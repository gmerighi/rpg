"""Trilha da landing: três camadas de 48 s em laço, no mesmo compasso. Uso: uv run --with numpy python ferramentas/trilha_landing.py pasta_wav
Os instrumentos são os da trilha de mistério do vídeo; aqui tudo dá a volta no laço, inclusive o eco."""
import sys, wave
from pathlib import Path
fonte = (Path(__file__).resolve().parent.parent / 'videos/intro/trilha_misterio.py').read_text()
exec(compile(fonte.split('soma(grave(26, D), 0')[0], 'trilha_misterio.py', 'exec'))   # nosemgrep: arquivo fixo do próprio projeto, sem dado de fora
C, SOBRA = 48, .25; N = C * SR


def nova(): global X; X = np.zeros((N, 2))
def soma(s, t, v, pan=0.):
    i = (int(t * SR) + np.arange(len(s))) % N
    np.add.at(X[:, 0], i, s * v * np.sqrt((1 - pan) / 2)); np.add.at(X[:, 1], i, s * v * np.sqrt((1 + pan) / 2))


def gravar(nome, alvo):
    n = int(3.2 * SR); t = np.arange(n) / SR; Y = np.zeros_like(X)
    for c in (0, 1):
        ir = filtro(rng.standard_normal(n), 120, 4200) * np.exp(-t * 1.9); ir /= np.sqrt(np.sum(ir ** 2))
        Y[:, c] = np.fft.irfft(np.fft.rfft(X[:, c]) * np.fft.rfft(ir, N), N)
    Z = X + .55 * Y; Z = np.tanh(Z * alvo / np.sqrt(np.mean(Z ** 2)))
    k = int(SOBRA * SR); Z = np.concatenate([Z[-k:], Z, Z[:k]])   # sobra dos dois lados: o corte do MP3 não chega ao laço
    with wave.open(f'{sys.argv[1]}/{nome}.wav', 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((Z * 32767).astype('<i2').tobytes())


def acordes(lista, v):
    for i, ac in enumerate(lista):
        for j, m in enumerate(ac): soma(coro(m, 8, 2.2), i * 8, v, (-.4, .4, 0)[j % 3])


nova()   # mistério
for t0 in range(0, C, 12): soma(grave(26, 15), t0, .15); soma(grave(33, 14), t0 + 5, .05)
for i, (c, p) in enumerate(((500, -.5), (380, .5), (620, -.4), (440, .4))): soma(vento(14, c), i * 12, .05, p)
acordes([(50, 53, 57), (46, 53, 58), (43, 50, 58), (45, 52, 57), (50, 53, 57), (50, 56, 62)], .024)
for i, m in enumerate((74, 77, 76, 73, 74, 69, 70, 69, 67, 70, 74, 69, 73, 76, 74, 77, 81, 74, 80, 77, 76, 73)): soma(sino(m), 1 + i * 2, .04, (-1) ** i * .5)
gravar('misterio', .10)

nova()   # tensão
for t0 in range(C): soma(coracao(), t0, .4); soma(coracao(), t0 + .27, .26)
for t0 in range(0, C, 4): soma(boom(2.6), t0, .5); soma(reverso(1), t0 + 3, .06, (-1) ** (t0 // 4) * .4)
for t0 in range(2, C, 4): soma(boom(1.2), t0, .22); soma(boom(1.2), t0 + .5, .16)
acordes([(38, 45, 50), (38, 46, 50), (43, 46, 50), (45, 49, 52), (38, 45, 53), (38, 44, 50)], .022)
for i in range(6): soma(sino((38, 38, 43, 45, 38, 44)[i], 5), i * 8, .10)
gravar('tensao', .10)

nova()   # a forja reacende
for i, m in enumerate((29, 24, 26, 34, 29, 24)): soma(grave(m, 11), i * 8 - .5, .12)
acordes([(53, 57, 60), (52, 55, 60), (50, 57, 65), (53, 58, 62), (53, 60, 69), (52, 58, 60)], .03)
for i, ac in enumerate(((65, 69, 72, 77), (64, 67, 72, 76), (62, 69, 74, 77), (65, 70, 74, 77), (69, 72, 77, 81), (67, 70, 72, 76))):
    for j in range(8): soma(sino((*ac, *ac[::-1])[j]), i * 8 + j, .04, (-1) ** j * .4)
gravar('forja', .10)
