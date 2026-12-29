"""Recorta as raízes do Cipó (golens de Musgo e de Cinzas). Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_raizes.py [folha]

A folha tem 2 linhas (Musgo, Cinzas) e 4 colunas: garra grossa, garra média, laço e chão rasgado. Sai em jogo/img/efeitos/fx-raiz-<golem>-<peça>.webp.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw
from scipy import ndimage

R = Path(__file__).resolve().parent.parent
FOLHA = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / 'artes/raizes-golens.jpeg'
sys.path.insert(0, str(R / 'ferramentas'))
sys.argv = [sys.argv[0], str(R)]  # recortar.py lê a raiz daqui
from recortar import chroma_magenta  # noqa: E402

COLUNAS = [0, 700, 1232, 1910, 2688]  # onde uma peça acaba e a outra começa
PECAS = ['grossa', 'media', 'laco', 'chao']
# Do laço fica só o anel: daqui para baixo é o emaranhado que cobria as pernas do herói (frações da largura e da altura da peça inteira).
ANEL = [(0, 0), (1, 0), (1, 0.66), (0.8, 0.63), (0.66, 0.65), (0.56, 0.7), (0.46, 0.715), (0.38, 0.67), (0.3, 0.64), (0.2, 0.62), (0, 0.66)]
LARGURA = {'grossa': 220, 'media': 170, 'laco': 280, 'chao': 340}  # perto do dobro do tamanho em jogo, para o zoom e a tela do celular

cor, alfa = chroma_magenta(np.asarray(Image.open(FOLHA).convert('RGB')).astype(float))
px = np.dstack([cor, alfa * 255]).clip(0, 255).astype('uint8')
for linha, golem in enumerate(['musgo', 'cinzas']):
    for i, peca in enumerate(PECAS):
        q = px[linha * 756:(linha + 1) * 756, COLUNAS[i]:COLUNAS[i + 1]].copy()
        grupos, n = ndimage.label(q[..., 3] > 60)
        areas = np.bincount(grupos.ravel(), minlength=n + 1)
        fora = (areas[grupos] < 150) & (grupos > 0)  # ciscos da compressão
        q[fora | ~ndimage.binary_dilation((grupos > 0) & ~fora, iterations=2)] = 0
        im = Image.fromarray(q)
        im = im.crop(im.getbbox())
        larg = LARGURA[peca]
        im = im.resize((larg, round(im.height * larg / im.width)), Image.LANCZOS)
        if peca == 'laco':
            dentro = Image.new('L', im.size, 0)
            ImageDraw.Draw(dentro).polygon([(x * im.width, y * im.height) for x, y in ANEL], fill=255)
            im.putalpha(ImageChops.multiply(im.getchannel('A'), dentro))
            im = im.crop(im.getbbox())
            trama = Image.new('RGBA', (im.width, im.height + 10))  # uma segunda volta um pouco abaixo engrossa os ramos, que o jogo achata
            trama.alpha_composite(im, (0, 10))
            trama.alpha_composite(im)
            im = trama
        saida = R / f'jogo/img/efeitos/fx-raiz-{golem}-{peca}.webp'
        im.save(saida, quality=80, method=6, alpha_quality=90)
        print(saida.name, im.size, saida.stat().st_size)
