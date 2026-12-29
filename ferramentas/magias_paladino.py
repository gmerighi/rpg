"""Artes das magias do Paladino: ícones (fundo magenta), efeitos e aura do Guardar (fundo preto: a transparência sai do brilho).
Uso: uv run --with pillow --with numpy python ferramentas/magias_paladino.py [pasta de trabalho]
A aura é animada no Blender (aura_guardar_blender.py): sem a pasta de trabalho, ela fica como está.
Lê artes/{icones,efeitos}-paladino.jpeg e artes/aura-guardar.jpeg.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

R = Path(__file__).resolve().parent.parent
ARTES, IMG = R / 'artes', R / 'jogo/img'
ICONES = ('golpe-de-luz', 'guardar', 'escudada', 'clarao')  # a ordem da folha, 2 x 2
EFEITOS = ('golpe-de-luz', 'escudada', 'clarao')  # uma linha de 4 quadros cada
QUADRO = (196, 220)
# na arte da aura (2688 x 1512): o centro do círculo e as caixas dos seis escudos
CENTRO = (1343, 1250)
ESCUDOS = [(668, 155, 938, 578), (520, 508, 760, 940), (622, 888, 884, 1310), (1740, 155, 2012, 578), (1918, 508, 2158, 940), (1798, 888, 2060, 1310)]
K, TELA, NO_QUADRO = 0.39, (672, 756), (336, 620)  # o círculo cai no mesmo ponto das outras auras (montar_auras.py)


def icones():
    folha = Image.open(ARTES / 'icones-paladino.jpeg').convert('RGB')
    w, h = folha.width // 2, folha.height // 2
    for n, nome in enumerate(ICONES):
        v = np.asarray(folha.crop((n % 2 * w, n // 2 * h, (n % 2 + 1) * w, (n // 2 + 1) * h))).astype(float)
        r, g, b = v[..., 0], v[..., 1], v[..., 2]
        magenta = np.minimum(r, b) - g  # o quanto é fundo
        alfa = np.clip((170 - magenta) / 90, 0, 1)
        sobra = np.clip(magenta, 0, None) * (alfa < 1)  # tira o rosa da franja
        cor = np.dstack([r - sobra, g, b - sobra])
        im = Image.fromarray(np.dstack([np.clip(cor, 0, 255), alfa * 255]).astype(np.uint8), 'RGBA')
        a = im.getchannel('A').filter(ImageFilter.MinFilter(3))
        im.putalpha(a)
        im = im.crop(a.point(lambda x: 255 if x > 30 else 0).getbbox())
        im.thumbnail((122, 122), Image.LANCZOS)
        tela = Image.new('RGBA', (128, 128))
        tela.paste(im, ((128 - im.width) // 2, (128 - im.height) // 2))
        tela.save(IMG / f'pecas/icone-{nome}.webp', quality=86, method=6)


def pelo_brilho(v, forca=1.0):
    """RGB sobre preto para RGBA: a transparência sai do brilho (como em montar_auras.py)."""
    m = v.max(2, keepdims=True)
    alfa = np.clip((m - 14) / 190, 0, 1) * forca
    return Image.fromarray(np.dstack([np.clip(v / np.maximum(m, 1) * np.maximum(m, 200), 0, 255), alfa * 255]).astype(np.uint8), 'RGBA')


def efeitos():
    folha = Image.open(ARTES / 'efeitos-paladino.jpeg').convert('RGB')
    w, h = folha.width // 4, folha.height // 3
    for linha, nome in enumerate(EFEITOS):
        for q in range(4):  # a célula inteira: os quatro quadros ficam alinhados entre si
            c = np.asarray(folha.crop((q * w, linha * h, (q + 1) * w, (linha + 1) * h))).astype(float)
            pelo_brilho(c).resize((w // 2, h // 2), Image.LANCZOS).save(IMG / f'efeitos/fx-{nome}-{q + 1}.webp', quality=78, method=6)


def aura(pasta):
    arte = np.asarray(Image.open(ARTES / 'aura-guardar.jpeg').convert('RGB')).astype(float)
    arte = arte * np.clip((arte.max(2, keepdims=True) - 8) / 30, 0, 1)
    arte = Image.fromarray(arte.astype(np.uint8))
    tam = (round(arte.width * K), round(arte.height * K))
    onde = (round(NO_QUADRO[0] - CENTRO[0] * K), round(NO_QUADRO[1] - CENTRO[1] * K))
    resto = arte.copy()
    pecas = []
    for x0, y0, x1, y1 in ESCUDOS:
        m = Image.new('L', arte.size)
        ImageDraw.Draw(m).rounded_rectangle((x0, y0, x1, y1), radius=110, fill=255)
        m = m.filter(ImageFilter.GaussianBlur(10))
        preto = Image.new('RGB', arte.size)
        pecas.append(Image.composite(arte, preto, m))
        resto = Image.composite(preto, resto, m)
    for nome, p in zip(['chao', *[f'escudo-{i}' for i in range(6)]], [resto, *pecas]):
        tela = Image.new('RGB', TELA)
        tela.paste(p.resize(tam, Image.LANCZOS), onde)
        tela.save(pasta / f'{nome}.png')
    centros = [((x0 + x1) / 2 * K + onde[0], (y0 + y1) / 2 * K + onde[1]) for x0, y0, x1, y1 in ESCUDOS]
    subprocess.run(['/opt/homebrew/bin/blender', '--background', '--python', str(R / 'ferramentas/aura_guardar_blender.py'), '--', str(pasta),
                    *[f'{x:.0f},{y:.0f}' for x, y in centros]], check=True, stdout=subprocess.DEVNULL, timeout=600)
    quadros = [pelo_brilho(np.asarray(Image.open(pasta / f'q-{q:02d}.png').convert('RGB')).astype(float)) for q in range(20)]
    w, h = QUADRO
    folha = Image.new('RGBA', (w * 5, h * 4))
    for i, q in enumerate(quadros):
        folha.paste(q.resize(QUADRO, Image.LANCZOS), (i % 5 * w, i // 5 * h))
    folha.save(IMG / 'efeitos/aura-guardar-quadros.webp', quality=66, method=6)
    # a parada, para até a folha chegar ou sem internet
    quadros[7].resize((373, 420), Image.LANCZOS).save(IMG / 'efeitos/aura-guardar.webp', quality=72, method=6)


if __name__ == '__main__':
    icones()
    efeitos()
    if len(sys.argv) > 1:
        pasta = Path(sys.argv[1]).resolve()
        pasta.mkdir(parents=True, exist_ok=True)
        aura(pasta)
    novos = [p for p in (IMG / 'pecas').glob('icone-*') if p.stem[6:] in ICONES]
    novos += [p for n in EFEITOS for p in (IMG / 'efeitos').glob(f'fx-{n}-*')] + list((IMG / 'efeitos').glob('aura-guardar*'))
    print(len(novos), 'imagens,', sum(p.stat().st_size for p in novos) // 1024, 'KB')
