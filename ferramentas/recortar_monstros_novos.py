"""Recorta os seis monstros da Montanha, da Cidade Arcana e do Vulcão (folhas 3x5 em fundo magenta, uma linha por monstro).
Uso: ARTES=<pasta das folhas> uv run --with pillow --with numpy --with scipy python ferramentas/recortar_monstros_novos.py [monstro ...]

Sai em jogo/img/inimigos/<monstro>[-<pose>].webp, todas as poses na escala da parada, com os pés embaixo e o corpo no meio da tela.
Dois deles têm roxo no corpo, por isso o fundo não sai com o `sem_magenta` dos outros: dentro da figura só é fundo o magenta quase puro.
"""
import os
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img/inimigos'
ARTES = Path(os.environ.get('ARTES', R / 'artes'))
ALTO = 250  # altura da figura parada, em px, como nos outros monstros
POSES = ['', 'dano', 'armar', 'bater', 'caido']
# folha, linha e a cor que não pode passar do verde na borda e no que é transparente ('r', 'b', as duas, ou 'escuro' no corpo todo): é o rosa do fundo
FOLHAS = {
    'ghost-wraith': ('acoes-inimigos-espectros.jpeg', 0, 'r'),
    'ice-elemental': ('acoes-inimigos-gelo.jpeg', 0, 'r'),
    'dark-knight': ('acoes-inimigos-cavaleiros.jpeg', 0, 'rb'),
    'shadow-stalker': ('acoes-inimigos-espectros.jpeg', 2, 'escuro'),
    'fire-elemental': ('acoes-inimigos-fogo.jpeg', 0, 'b'),
    'blue-flame-elemental': ('acoes-inimigos-fogo.jpeg', 2, 'r'),
    'glacial-golem': ('acoes-inimigos-gelo.jpeg', 2, 'r'),  # o chefe da Montanha
}
# Todo monstro olha para a esquerda, onde ficam os heróis; estas poses vieram olhando para a direita.
VIRADAS = {'dark-knight': ('', 'dano'), **{m: ('dano',) for m in ('ice-elemental', 'shadow-stalker', 'fire-elemental', 'blue-flame-elemental', 'glacial-golem')}}
ROXO = np.array([122, 66, 226.])  # os símbolos do peito do Cavaleiro, que vieram no magenta do fundo
SOMBRA = {('fire-elemental', 'caido'), ('blue-flame-elemental', 'caido')}  # a sombra do chão veio pintada por cima do magenta


def figuras(folha, linha):
    """Cada desenho da linha, separado pela célula onde está o centro dele, sem o fundo misturado."""
    px = np.asarray(Image.open(ARTES / folha).convert('RGB')).astype(float)
    h, w = px.shape[:2]
    rosa = np.minimum(px[..., 0], px[..., 2]) - px[..., 1]  # 255 no fundo, perto de 0 na figura
    g, n = ndimage.label(ndimage.binary_dilation(rosa < 170, iterations=4))
    dono = np.full(n + 1, -1)
    for i, (sy, sx) in enumerate(ndimage.find_objects(g), 1):
        dono[i] = int((sy.start + sy.stop) / 2 * 3 / h) * 5 + int((sx.start + sx.stop) / 2 * 5 / w)
    for c in range(linha * 5, linha * 5 + 5):
        m = dono[g] == c
        ys, xs = np.nonzero(m)
        corte = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        yield px[corte], rosa[corte], m[corte]


def limpar(px, rosa, meu, tinta, sombra):
    fundo = (rosa > 215) | ~meu
    # símbolo do peito: magenta cercado de armadura, pequeno e longe da borda; os vãos entre braço e corpo são maiores
    if tinta == 'rb':
        g, n = ndimage.label(ndimage.binary_dilation(rosa > 110, iterations=2))
        for i, s in enumerate(ndimage.find_objects(g), 1):
            alto, larg = s[0].stop - s[0].start, s[1].stop - s[1].start
            area = (g[s] == i) & (rosa[s] > 60)
            if max(alto, larg) < 46 and area.sum() > 60 and px[s][area][:, 1].mean() < 110 and not (~meu[s]).any():
                claro = (px[s] @ np.array([.3, .59, .11]) / 105)[..., None].clip(0.35, 1.25)
                px[s] = np.where(area[..., None], ROXO * claro, px[s])
                rosa[s] = np.where(area, 0, rosa[s])
                fundo[s] &= ~area
    perto = ndimage.distance_transform_edt(~fundo)
    dentro = perto > 5
    alfa = 1 - (rosa / 250).clip(0, 1)
    alfa = np.where(dentro & (rosa < 120), 1, alfa)
    alfa[fundo] = 0
    alfa[alfa < 0.07] = 0
    a = alfa[..., None].clip(0.05, 1)
    cor = ((px - (1 - a) * np.array([255, 0, 255.])) / a).clip(0, 255)
    solta = ~dentro | (alfa < 0.97)  # borda e fumaça: sem o rosa do fundo
    r, v, b = cor[..., 0], cor[..., 1], cor[..., 2]
    if tinta == 'r':
        suja = rosa > 18  # vapor e rastro que pegaram o fundo voltam ao azul-claro da arte
        cor[..., 0] = np.where(solta | suja, np.minimum(r, v), r)
        cor[..., 1] = np.where(suja, np.maximum(v, b * .8), v)
    elif tinta == 'b':
        cor[..., 2] = np.where(solta | (rosa > 18), np.minimum(b, v), b)
    elif tinta == 'escuro':
        roxa = (rosa > 0) & ~(dentro & (r > 150) & (r > b * 1.5))  # os olhos e a boca acesos ficam vermelhos
        cor[..., 0] = np.where(roxa, np.minimum(r, v + 14), r)
        cor[..., 2] = np.where(roxa, np.minimum(b, v + 30), b)
    else:  # o roxo da arte puxa para o azul: na borda, o vermelho fica abaixo dele
        cor[..., 0] = np.where(solta, np.minimum(r, v + 26), r)
        cor[..., 2] = np.where(solta, np.minimum(b, np.maximum(v + 44, 0)), b)
        # o que ainda é rosa (símbolos e rasgos da capa) vai para o violeta dos olhos
        r, b = cor[..., 0], cor[..., 2]
        cor[..., 0] = np.where((np.minimum(r, b) - v > 22) & (r > v + (b - v) * .55), v + (b - v) * .5, r)
    if sombra:  # sai o que é escuro, rosado e meio transparente no chão
        baixo = np.zeros_like(alfa, bool)
        baixo[int(len(alfa) * .45):] = True
        alfa[baixo & (rosa > 45) & (px[..., 1] < 70)] = 0
        alfa[rosa > 62] = 0  # e a fumaça, que ficou rosa
    # migalhas soltas de poucos pontos
    g, n = ndimage.label(alfa > 0.15)
    if n:
        tam = ndimage.sum(alfa > 0.15, g, range(n + 1))
        alfa[(tam[g] < 26) & (g > 0)] = 0
        alfa[(alfa > 0) & (ndimage.binary_dilation(alfa > 0.15, iterations=2) == 0)] = 0
    return Image.fromarray(np.dstack([cor, alfa * 255]).round().astype(np.uint8), 'RGBA')


def pe(im):
    """A linha dos pés e o meio do corpo: o que é cheio, sem fumaça nem rastro claro."""
    p = np.asarray(im).astype(float)
    ys, xs = np.nonzero((p[..., 3] > 200) & (p[..., :3].min(-1) < 170))
    return int(np.median(xs))


def recortar(nome):
    folha, linha, tinta = FOLHAS[nome]
    ims = [limpar(*f, tinta, (nome, p) in SOMBRA) for p, f in zip(POSES, figuras(folha, linha))]
    ims = [i.crop(i.getchannel('A').point(lambda v: 255 if v > 20 else 0).getbbox()) for i in ims]
    k = ALTO / ims[0].height
    for pose, im in zip(POSES, ims):
        if pose in VIRADAS.get(nome, ()):
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        # reduz com a cor pesada pela opacidade, para o fundo não voltar na borda
        im = im.convert('RGBa').resize((round(im.width * k), round(im.height * k)), Image.LANCZOS).convert('RGBA')
        m = pe(im)
        lado = max(m, im.width - m) + 2
        tela = Image.new('RGBA', (lado * 2, im.height))
        tela.paste(im, (lado - m, 0))
        tela.save(D / f'{nome}{"-" + pose if pose else ""}.webp', quality=90, method=6)
        print(nome, pose or 'parado', tela.size)


# Retratos da conversa, em fração da figura parada: esquerda, topo e lado (pela largura).
BUSTOS = {'glacial-golem': (0.14, 0.0, 0.66), 'ghost-wraith': (0.2, 0.0, 0.62)}
# O gelo do chefe da Montanha sai do que o jogo já tem: a pedra que cai e o punho de ferro em tons de gelo, e o chão com os cristais
# do Elemental de Gelo caído.
GELO = ((0, (20, 35, 70)), (110, (110, 175, 215)), (255, (240, 252, 255)))


def retrato(nome):
    f = Image.open(D / f'{nome}.webp').convert('RGBA')
    x, y, lado = BUSTOS[nome]
    caixa = (round(x * f.width), round(y * f.height), round((x + lado) * f.width), round(y * f.height + lado * f.width))
    f.crop(caixa).resize((280, 280), Image.LANCZOS).save(R / f'jogo/img/npcs/retrato-{nome}.webp', quality=90, method=4)


def gelar(im, brilho=1.0):
    px = np.asarray(im.convert('RGBA')).astype(float)
    luz = px[..., :3] @ np.array([.3, .59, .11])
    cor = np.dstack([np.interp(luz, [p for p, _ in GELO], [c[i] for _, c in GELO]) for i in range(3)])
    return Image.fromarray(np.dstack([(cor * brilho).clip(0, 255), px[..., 3]]).round().astype(np.uint8), 'RGBA')


def gelo():
    E = R / 'jogo/img/efeitos'
    cristais = Image.open(D / 'ice-elemental-caido.webp').convert('RGBA')
    cristais = cristais.crop(cristais.getchannel('A').getbbox())
    cristais = cristais.resize((116, round(cristais.height * 116 / cristais.width)), Image.LANCZOS)
    for i, brilho in enumerate((1.0, 1.06, 1.12, 1.06), 1):
        gelar(Image.open(E / f'fx-pedra-{i}.webp')).save(E / f'fx-lasca-{i}.webp', quality=90, method=6)
        gelar(Image.open(E / f'fx-punho-ferro-{i}.webp')).save(E / f'fx-punho-gelo-{i}.webp', quality=90, method=6)
        tela = Image.new('RGBA', (120, 184))
        tela.paste(gelar(cristais, brilho), (2, 184 - cristais.height))
        tela.save(E / f'fx-geada-{i}.webp', quality=90, method=6)


if __name__ == '__main__':
    with Pool(3) as todos:
        todos.map(recortar, sys.argv[1:] or FOLHAS)
    for nome in BUSTOS:
        retrato(nome)
    gelo()
