"""Separa o Orc Berserker em três camadas (corpo e os dois antebraços com o machado) para o Blender animar.
Uso: uv run --with pillow --with numpy --with scipy python camadas.py <orc-berserker.webp> <pasta de saída>"""
import sys
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFilter

BRACO_E = [(100, 15), (178, 15), (181, 80), (193, 97), (196, 98), (200, 93), (206, 95), (211, 95), (213, 99), (214, 104), (220, 108), (222, 116),
           (224, 131), (217, 137), (212, 145), (214, 178), (190, 178), (150, 150), (100, 140)]
BRACO_D = [(446, 15), (375, 15), (372, 94), (368, 92), (363, 97), (358, 87), (355, 92), (351, 96), (347, 92), (346, 99), (341, 103), (336, 104),
           (336, 109), (332, 118), (335, 122), (336, 127), (341, 132), (347, 134), (352, 140), (345, 150), (338, 162), (340, 178), (360, 178), (395, 150), (446, 140)]
COTOVELOS = [(214, 113), (349, 108)]  # onde cada antebraço gira
VERDE, ESCURO, TRACO = (122, 146, 62), (84, 104, 44), (26, 26, 18)


def espalhar(im):
    """Leva a cor da borda para dentro do transparente: sem isso o Blender mistura preto no contorno."""
    a = np.asarray(im).astype(float)
    cor, peso = a[..., :3] * (a[..., 3:] > 8), (a[..., 3] > 8).astype(float)
    final, feito = cor.copy(), peso > 0
    for _ in range(8):
        soma, n = np.zeros_like(cor), np.zeros_like(peso)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                soma += np.roll(final * feito[..., None], (dy, dx), (0, 1)); n += np.roll(feito.astype(float), (dy, dx), (0, 1))
        novo = (~feito) & (n > 0)
        final[novo] = soma[novo] / n[novo][:, None]; feito |= novo
    return Image.fromarray(np.dstack([final, a[..., 3]]).clip(0, 255).astype('uint8'), 'RGBA')


def mascara(tam, pontos):
    k = 4
    m = Image.new('L', (tam[0] * k, tam[1] * k)); ImageDraw.Draw(m).polygon([(x * k, y * k) for x, y in pontos], fill=255)
    return np.asarray(m.resize(tam, Image.LANCZOS)).astype(float) / 255


def maior_ilha(alfa):
    """Só o desenho principal: farelos soltos ficam de fora."""
    ilhas, n = ndimage.label(alfa > 60)
    maior = 1 + np.argmax(ndimage.sum(ilhas > 0, ilhas, range(1, n + 1)))
    return ndimage.binary_dilation(ilhas == maior, iterations=1)


def main(arte, saida):
    im = Image.open(arte).convert('RGBA'); a = np.asarray(im).astype(float)
    corpo = a.copy()
    for nome, pontos in (('braco-e', BRACO_E), ('braco-d', BRACO_D)):
        m = mascara(im.size, pontos); camada = a.copy(); camada[..., 3] *= m
        camada[..., 3] *= maior_ilha(camada[..., 3])
        espalhar(Image.fromarray(camada.astype('uint8'), 'RGBA')).save(f'{saida}/{nome}.png')
        corpo[..., 3] *= 1 - ndimage.grey_dilation(m, size=(4, 4))  # tira também o contorno da pele, que sobrava em farelos
    corpo[..., 3] *= maior_ilha(corpo[..., 3])
    # o cotovelo, que a braçadeira escondia, vai atrás do corpo que sobrou
    k = 4; fundo = Image.new('RGBA', (im.width * k, im.height * k)); d = ImageDraw.Draw(fundo)
    for (x, y), lado in zip(COTOVELOS, (1, -1)):
        x += 3 * lado
        for r, cor in ((12.5, TRACO), (11, ESCURO)): d.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=cor)
        d.ellipse([(x - 9) * k, (y - 10) * k, (x + 8) * k, (y + 6) * k], fill=VERDE)
    fundo = fundo.filter(ImageFilter.GaussianBlur(2)).resize(im.size, Image.LANCZOS)
    fundo.alpha_composite(Image.fromarray(corpo.astype('uint8'), 'RGBA'))
    espalhar(fundo).save(f'{saida}/corpo.png')


main(*sys.argv[1:3])
