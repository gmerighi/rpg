"""Voz grave e sombria, com o tempo intacto. Uso: python voz_sombria.py entrada.wav saida.wav (mono, 48 kHz)"""
import sys, wave
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve, resample_poly
import librosa
SR = 48000; w = wave.open(sys.argv[1]); x = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768; x = x.reshape(-1, w.getnchannels()).mean(1)
rng = np.random.default_rng(1)
tom = lambda s: librosa.effects.pitch_shift(x, sr=SR, n_steps=s, n_fft=2048, hop_length=256)
f = lambda y, tipo, c: sosfilt(butter(2, c, tipo, fs=SR, output='sos'), y)
a = tom(-4.3)
b = f(tom(-9), 'lp', 1400)                                   # camada muito grave, por baixo
seco = .95 * a + .36 * b + .60 * f(a, 'lp', 240) + .18 * f(a, 'hp', 2800)
n = int(2.4 * SR); t = np.arange(n) / SR
def sala():
    ir = f(f(rng.standard_normal(n), 'lp', 2600), 'hp', 180) * np.exp(-t * 2.6); ir[:int(.045 * SR)] = 0
    return ir / np.sqrt(np.sum(ir ** 2))
forca = np.interp(np.arange(len(x)) / SR, (0, 42.9, 43.5), (1, 1, .5))   # no pedido de dicas o eco cai pela metade
out = np.stack([seco + .30 * fftconvolve(seco * forca, sala())[:len(x)] for _ in 'lr'], 1)
out *= .85 / np.abs(out).max()
o = wave.open(sys.argv[2], 'wb'); o.setnchannels(2); o.setsampwidth(2); o.setframerate(SR); o.writeframes((out * 32767).astype('<i2').tobytes()); o.close()
