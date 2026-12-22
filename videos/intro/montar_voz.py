"""Corta as pausas da gravação e põe cada frase na sua cena. Uso: python montar_voz.py <pasta com voz-limpa.wav>"""
import sys, wave, numpy as np
W = sys.argv[1]; SR = 48000; F = 16.625; G = 4.5; D = 46.625 + G
w = wave.open(W + '/voz-limpa.wav'); x = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768
P = [(6.0, 8.3, .25, 'O Ceifador partiu'), (8.25, 10.15, 0, 'a última chama do mundo.'),
     (10.15, 12.8, 4.0, 'E as forjas se apagaram,'), (12.7, 14.5, 0, 'cidade por cidade.'),
     (14.5, 17.5, 7.7, 'Só quatro ainda têm fogo.'), (17.5, 20.2, 9.7, 'E vão atrás de cada brasa.'),
     (20.2, 22.3, 12.35, 'A Última Forja:'), (22.3, 24.6, 13.8, 'o RPG que estou criando com IA.'),
     (24.55, 26.55, 15.95, 'São dez fases.'), (26.55, 28.2, F + .75, 'Slimes na vila.'), (28.2, 29.8, F + 2.55, 'Goblins na entrada.'),
     (29.8, 32.8, F + 4.35, 'E os mortos acordando nas ruínas.'), (32.8, 34.95, F + 6.8, 'Um templo enterrado.'), (34.95, 36.65, F + 9.05, 'Golens de pedra.'),
     (36.6, 40.3, F + 11.0, 'E um exército de orcs dentro da mina.'), (40.3, 42.45, F + 13.55, 'Um inverno sem fim.'), (42.45, 44.45, F + 15.7, 'Uma cidade que se rendeu.'),
     (44.45, 46.2, F + 17.9, 'Um caminho de lava.'), (46.15, 48.3, F + 20.0, 'E, no final, ele.'),
     (48.3, 50.65, F + G + 22.5, 'Agora eu quero a sua ajuda.'), (50.65, 52.6, F + G + 24.9, 'Que dica você dá pro jogo?'), (52.55, 53.9, F + G + 27.2, 'Comenta aí.')]
n = 480; e = np.array([np.sqrt(np.mean(x[i:i+n] ** 2)) for i in range(0, len(x) - n, n)]); db = 20 * np.log10(e + 1e-9); db = np.convolve(db, np.ones(5) / 5, 'same')
piso = np.percentile(db, 15); lim = piso + 8; print('ruído', round(piso, 1), 'limiar', round(lim, 1))
y = np.zeros(int(D * SR), np.float32); fim = 0; srt = []
t2 = lambda t: f'{int(t//3600):02}:{int(t//60)%60:02}:{int(t)%60:02},{int(t%1*1000):03}'
for a, b, alvo, txt in P:
    q = np.where(db[int(a*100):int(b*100)] > lim)[0]
    i, f = max(0, a) + q[0] / 100 - .12, a + (q[-1] + 1) / 100 + .20
    s = x[int(i*SR):int(f*SR)].copy(); m = int(.02 * SR); s[:m] *= np.linspace(0, 1, m); s[-m:] *= np.linspace(1, 0, m)
    t = max(alvo, fim + .04); k = int(t * SR); s = s[:len(y) - k]; y[k:k+len(s)] += s; fim = t + len(s) / SR
    srt.append((t, fim, txt)); print(f'{t:5.2f}-{fim:5.2f} (alvo {alvo:5.2f}) corte {i:.2f}-{f:.2f} {txt}')
o = wave.open(W + '/voz-montada.wav', 'wb'); o.setnchannels(1); o.setsampwidth(2); o.setframerate(SR); o.writeframes((np.clip(y, -1, 1) * 32767).astype('<i2').tobytes()); o.close()
open(W + '/apresentacao.srt', 'w').write('\n'.join(f'{i}\n{t2(a)} --> {t2(b)}\n{c}\n' for i, (a, b, c) in enumerate(srt, 1)))
