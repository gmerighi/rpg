"""Artes da fase 2: poses dos goblins, o retrato do Mago e os fundos da floresta.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_goblins.py

Sai em jogo/img/inimigos/<goblin>[-<pose>].webp, jogo/img/npcs/retrato-goblin-mage.webp e jogo/img/cenarios/floresta*.webp.
Todas as poses de um goblin saem na mesma escala, com os pés embaixo e o corpo no meio da tela.
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from recortar_npcs import sem_magenta

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img'
ALTO = 250  # altura do corpo parado, em px
# folha, linhas, colunas, linha usada e pose de cada coluna; None fica de fora
FOLHAS = {
    'goblin-scout': ('acoes-inimigos-nivel-01-10.jpeg', 3, 5, 0, ['', 'dano', 'armar', 'bater', 'caido']),
    'hopper-goblin': ('acoes-inimigos-goblins.jpeg', 2, 5, 0, ['', 'dano', None, 'bater', 'caido']),
    'goblin-mage': ('acoes-inimigos-goblins.jpeg', 2, 5, 1, ['', 'dano', 'erguer', 'atirar', 'caido']),
}
# as poses do salto vieram em outra folha, com o Saltador maior: a largura de faca a faca acerta a escala
SALTO = ('acoes-goblin-saltador.jpeg', 1, 2, 0, ['agachar', 'salto'])
BUSTO = (0.27, 0.07, 0.66)  # retrato do Mago, em fração da figura parada: esquerda, topo e lado (pela largura)


def figuras(arq, linhas, colunas, linha):
    """Cada desenho inteiro, separado pela célula onde está o centro dele: arma que passa da linha não é cortada."""
    im = sem_magenta(Image.open(R / 'artes' / arq))
    px = np.asarray(im)
    h, w = px.shape[:2]
    grupos, n = ndimage.label(ndimage.binary_dilation(px[..., 3] > 40, iterations=4))
    dono = np.full(n + 1, -1)
    for i, (sy, sx) in enumerate(ndimage.find_objects(grupos), 1):
        dono[i] = int((sy.start + sy.stop) / 2 * linhas / h) * colunas + int((sx.start + sx.stop) / 2 * colunas / w)
    for c in range(linha * colunas, (linha + 1) * colunas):
        q = px.copy()
        q[dono[grupos] != c] = 0
        q[q[..., 3] < 12] = 0
        fig = Image.fromarray(q)
        yield fig.crop(fig.getbbox())


def meio(im):
    """Centro do corpo: a mediana da pele verde, para arma e chama não puxarem o desenho para o lado."""
    p = np.asarray(im).astype(int)
    verde = (p[..., 3] > 200) & (p[..., 1] > p[..., 0] + 12) & (p[..., 1] > p[..., 2] + 30)
    return int(np.median(np.nonzero(verde)[1]))


def guardar(im, k, nome):
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    m = meio(im)
    lado = max(m, im.width - m) + 2
    tela = Image.new('RGBA', (lado * 2, im.height))
    tela.paste(im, (lado - m, 0))
    tela.save(D / f'inimigos/{nome}.webp', quality=88, method=4)
    print(nome, tela.size)


def cenario(im, nome, caixa=None, espelhar=False):
    if caixa:
        k = im.width / 1280
        x, y = caixa
        im = im.crop((round(x * k), round(y * k), round((x + 960) * k), round((y + 540) * k)))
    im = im.resize((1280, 720), Image.LANCZOS)
    if espelhar:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    im.save(D / f'cenarios/{nome}.webp', quality=82, method=4)


if __name__ == '__main__':
    for nome, (*folha, poses) in FOLHAS.items():
        figs = list(figuras(*folha))
        k = ALTO / figs[0].height
        for pose, f in zip(poses, figs):
            if pose is not None:
                guardar(f, k, f'{nome}-{pose}' if pose else nome)
        if nome == 'hopper-goblin':
            salto = list(figuras(*SALTO[:-1]))
            ks = k * figs[0].width / salto[0].width
            for pose, f in zip(SALTO[-1], salto):
                guardar(f, ks, f'{nome}-{pose}')
        if nome == 'goblin-mage':
            f, (x, y, lado) = figs[0], BUSTO
            f.crop((round(x * f.width), round(y * f.height), round((x + lado) * f.width), round(y * f.height + lado * f.width))).resize((280, 280), Image.LANCZOS).save(D / 'npcs/retrato-goblin-mage.webp', quality=90, method=4)
    floresta = Image.open(R / 'artes/batalhas/batalha-1e-floresta.jpeg').convert('RGB')
    cenario(floresta, 'floresta')
    cenario(floresta, 'floresta-2', (0, 60))  # a carroça saqueada
    cenario(floresta, 'floresta-3', (320, 40), espelhar=True)  # a barreira de estacas, do outro lado
