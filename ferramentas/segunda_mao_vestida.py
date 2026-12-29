"""A segunda mão do herói na luta e no mapa. Uso: uv run --with pillow --with numpy --with scipy python ferramentas/segunda_mao_vestida.py
Rodar de novo depois de ferramentas/recortar_roupas.py.

1. Apaga das folhas de arma o escudo do Guerreiro e do Anão, a adaga do Ladino e o arco repetido, que vinham pintados com ou sem item.
   A defesa do Ladino fica como veio, com as duas adagas pintadas.
2. Gera jogo/img/vestido/<classe>-apoio-<item>.webp, com as 13 poses, a partir da arte do item e da posição da mão em cada pose.
Medidas em px da folha, contadas a partir dos pés da pose (x para a direita, y para baixo).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

R = Path(__file__).resolve().parent.parent
V = R / 'jogo/img/vestido'
TAM = (1613, 907)
PINTADA = {'paladin': 1}  # a folha de arma pintada de cada um; os outros, a do conjunto 5


def pes(i):
    return round(((i % 5) * 537 + 268) * .6), round(((i // 5) * 504 + 480) * .6) + 2


def no_pe(i, pontos):
    x, y = pes(i)
    return [(x + a, y + b) for a, b in pontos]


# O que sai da folha de arma: classe -> pose -> polígonos
ESCUDO_W = [(10, -155), (75, -155), (75, -100), (40, -60), (35, -60), (10, -72)]
caixa = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
APAGAR = {
    'warrior': {0: [ESCUDO_W], 1: [ESCUDO_W], 11: [[(15, -175), (88, -175), (88, -55), (40, -55), (15, -80)]],
                12: [[(18, -119), (45, -139), (62, -152), (72, -156), (85, -156), (85, -50), (18, -50)]]},
    'dwarf': {**{i: [caixa(15, -150, 92, -40)] for i in (0, 1, 2, 4)}, 3: [[(15, -150), (92, -150), (92, -40), (33, -40), (33, -90), (15, -94)]],
              11: [caixa(14, -158, 94, -40)], 12: [caixa(16, -158, 94, -40)]},
    'rogue': {0: [caixa(-70, -100, -2, -56)], 1: [caixa(-84, -98, -20, -56)], 2: [[(-92, -100), (-36, -106), (0, -119), (22, -130), (31, -120), (6, -100), (-10, -66), (-92, -66)]],
              3: [caixa(-50, -100, 16, -58)], 4: [caixa(-84, -100, -18, -64), caixa(36, -126, 84, -82)], 5: [caixa(-82, -100, -10, -52)],
              6: [caixa(-92, -102, -38, -58)]},
}

# O Paladino foi desenhado sobre o boneco do Guerreiro: as 13 poses caem no mesmo lugar, e valem as mesmas medidas.
APAGAR['paladin'] = APAGAR['warrior']

# Onde o Ladino tem corpo por trás da adaga apagada: o que sumir aqui dentro é pintado de volta.
TRONCO = {
    0: [(-42, -102), (2, -102), (2, -58), (-40, -58), (-46, -76)],
    1: [(-36, -100), (-18, -100), (-18, -62), (-36, -62)],
    2: [(-30, -125), (22, -125), (22, -70), (-30, -70)],
    3: [(-28, -102), (14, -102), (14, -58), (-24, -58), (-32, -76)],
    4: [(-36, -100), (-18, -100), (-18, -64), (-36, -64)],
    5: [(-56, -100), (-12, -100), (-12, -56), (-50, -56), (-60, -76)],
}

# Braço livre emprestado da pose 2 (walk-1) para as poses em que o braço só existia atrás do escudo. O mesmo de vestido.js (BRACO).
BRACO = {
    'warrior': ([(19, -151), (34, -150), (49, -124), (67, -94), (64, -72), (46, -72), (38, -92), (27, -108), (19, -126)],
                {0: (-5, 0, True), 1: (-6, 0, True), 11: (-3, 9, False), 12: (-5, 10, False)}),
    'dwarf': ([(31, -137), (46, -135), (58, -116), (70, -100), (80, -72), (73, -52), (54, -53), (44, -80), (35, -94), (29, -115)],
              {0: (-11, 1, True), 1: (-8, 0, True), 3: (-4, -1, True), 4: (-6, 2, True), 11: (-6, 13, False), 12: (-12, 14, False)}),
}

BRACO['paladin'] = BRACO['warrior']

# Onde a peça fica em cada pose: (x, y) da mão, inclinação da ponta da arma em graus (0 = direita, 90 = para cima), o escudo (x, y do meio)
# e "atras": as duas mãos estão ocupadas, a peça vai às costas e só aparece o que passa do corpo.
def mao(x, y, a=-35, esc=None, atras=False, costas=None):
    return dict(x=x, y=y, a=a, esc=esc or (x - 3, y - 16), atras=atras, costas=costas)


def costas(x, y, gx, gy, a=122):
    """Nas costas: escudo centrado em (x, y); arma com o punho em (gx, gy)."""
    return mao(gx, gy, a, esc=(x, y), atras=True)


POSES = {
    'warrior': [mao(41, -88, -64), mao(40, -88, -64), mao(46, -88, -64), mao(51, -88, -66), mao(49, -89, -62),
                costas(-42, -116, -20, -92), costas(-46, -108, -28, -90, 150), costas(-48, -110, -30, -92, 150), costas(-42, -118, -18, -92), costas(-42, -118, -18, -92), costas(-40, -116, -16, -90),
                mao(43, -79, -60, esc=(48, -110)), mao(41, -78, -60, esc=(52, -106))],
    'dwarf': [mao(50, -71, -74), mao(53, -72, -74), mao(61, -73, -76), mao(56, -73, -74), mao(55, -70, -74),
              costas(-54, -104, -30, -74), costas(-48, -86, -30, -64, 160), costas(-50, -98, -30, -66, 155), costas(-54, -108, -30, -76), costas(-74, -108, -52, -84), costas(-52, -104, -28, -72),
              mao(55, -60, -74, esc=(58, -104)), mao(49, -59, -74, esc=(58, -102))],
    'mage': [mao(-43, -75), mao(-43, -75), mao(-26, -78), mao(-12, -84), mao(-19, -84),
             mao(-66, -77), mao(-71, -78), costas(-66, -100, -68, -90), costas(-58, -106, -68, -94), costas(-58, -106, -68, -94), mao(-67, -79),
             mao(-27, -114, esc=(-31, -106)), mao(-24, -118, esc=(-29, -108))],
    'rogue': [mao(-49, -89, -28), mao(-37, -89, -152), mao(-23, -80, -30), mao(-31, -89, -30), mao(-34, -90, -155),
              mao(-60, -86, -30), mao(-48, -90, -108), mao(-38, -88, -112), mao(-38, -88, -112), mao(-38, -88, -112), mao(-63, -80, -30),
              None, None],  # na defesa valem as duas adagas pintadas
}
# Nos golpes as duas mãos estão na arma: o escudo fica preso no antebraço que a segura junto, e não nas costas.
# pose -> (meio do escudo, inclinação em graus). Só o escudo: orbe, livro e a segunda arma continuam nas costas.
NO_BRACO = {
    'warrior': {5: (30, -108, -18), 6: (-42, -125, 30), 7: (-40, -120, 30), 8: (36, -108, -18), 9: (31, -108, -18), 10: (15, -104, -8)},
    'dwarf': {5: (38, -100, -15), 6: (0, -108, 25), 7: (44, -168, -20), 8: (46, -96, -20), 9: (-10, -86, 15), 10: (42, -96, -15)},
    'mage': {7: (8, -134, -25), 8: (14, -124, -25), 9: (20, -122, -20)},
}
NO_GOLPE = {'warrior': 62, 'dwarf': 66, 'mage': 54}
POSES['paladin'] = POSES['warrior']
NO_BRACO['paladin'], NO_GOLPE['paladin'] = NO_BRACO['warrior'], NO_GOLPE['warrior']
# tamanho do maior lado, em px da folha: escudo de cada um; arma na outra mão; orbe e livro
ESCUDO = {'warrior': (78, 92), 'dwarf': (82, 96), 'mage': (68, 72)}  # parado, defendendo
COMPRIDO = {'warrior': 88, 'dwarf': 76, 'adaga': 66, 'orbe': 34, 'livro': 42}
PUNHO = {'warrior': (.17, .83), 'dwarf': (.27, .73), 'adaga': (.2, .8)}  # onde a mão segura, na arte do item (de 0 a 1)
ITENS = {
    'warrior': ['escudo-5', 'escudo-10', 'warrior-1', 'warrior-5', 'warrior-10'],
    'dwarf': ['escudo-5', 'escudo-10', 'dwarf-1', 'dwarf-5', 'dwarf-10'],
    'mage': ['escudo-5', 'escudo-10', 'orbe', 'livro'],
    'rogue': ['adaga-1', 'adaga-5'],
}
ESCUDO['paladin'] = ESCUDO['warrior']
# os escudos e as espadas dele são os do Guerreiro
ITENS['paladin'] = [*(f'escudo-{n}' for n in (5, 10, 15, 20, 25, 30)), *(f'warrior-{n}' for n in (1, 5, 10, 15, 20, 25, 30))]


def abrir(cls, lugar, n):
    f = V / f'{cls}-{lugar}-{n}.webp'
    return Image.open(f).convert('RGBA') if f.exists() else Image.new('RGBA', TAM)


def poligono(pontos):
    m = Image.new('L', TAM)
    ImageDraw.Draw(m).polygon(pontos, fill=255)
    return np.array(m) > 0


def limpar_adaga():
    """A adaga do Ladino cobria a perna (e um pedaço dela caiu nas folhas de roupa): sai e o vão é pintado com a roupa em volta.
    A defesa fica como veio. Grava sem perda, para o que não é adaga continuar igual, pixel a pixel."""
    area = np.zeros(TAM[::-1], bool)
    for i, formas in APAGAR['rogue'].items():
        for f in formas:
            area |= poligono(no_pe(i, f))
    arma = np.array(abrir('rogue', 'arma', 5))
    tudo = {(l, n): np.array(abrir('rogue', l, n)) for l in ('pernas', 'pes', 'corpo', 'maos') for n in (1, 5, 10)}

    tronco = np.zeros(TAM[::-1], bool)
    for i, forma in TRONCO.items():
        tronco |= poligono(no_pe(i, forma))

    def metal(px):
        rgb = px[..., :3].astype(int)
        return (px[..., 3] > 40) & (rgb.min(-1) > 125) & (np.ptp(rgb, axis=-1) < 30)

    sai = (arma[..., 3] > 40) & area
    for px in tudo.values():
        sai |= metal(px) & area
    if sai.sum() < 400:  # já limpa
        return
    sai = ndimage.binary_dilation(sai, iterations=2) & area  # leva o contorno junto
    arma[sai] = 0
    Image.fromarray(arma).save(V / 'rogue-arma-5.webp', lossless=True, method=6)
    for n in (1, 5, 10):
        px = {l: tudo[l, n].copy() for l in ('pernas', 'pes', 'corpo', 'maos')}
        for v in px.values():
            v[sai] = 0
        solido = np.logical_or.reduce([v[..., 3] > 128 for v in px.values()])
        vao = tronco & sai & ~solido  # o vão que fica por dentro do herói
        longe = {l: ndimage.distance_transform_edt(~(px[l][..., 3] > 128)) for l in ('pernas', 'corpo')}  # as mãos não emprestam cor
        dono = np.stack(list(longe.values())).argmin(0)
        for l, v in px.items():
            miolo = ndimage.binary_erosion(v[..., 3] > 200, iterations=2)  # sem o contorno escuro
            m = vao & (dono == list(longe).index(l)) if l in longe else np.zeros_like(vao)
            if m.any():
                perto = ndimage.distance_transform_edt(~miolo, return_distances=False, return_indices=True)
                cheio = v[tuple(perto)]
                liso = np.dstack([ndimage.median_filter(cheio[..., c], 5) for c in range(3)])
                v[m, :3] = liso[m]
                v[m, 3] = 255
            if m.any() or (sai & (tudo[l, n][..., 3] > 40)).sum() > 20:  # só a folha que a adaga tocava
                Image.fromarray(v).save(V / f'rogue-{l}-{n}.webp', lossless=True, method=6)


def limpar_armas():
    limpar_adaga()
    for cls, poses in APAGAR.items():
        if cls == 'rogue':
            continue
        pintada = PINTADA.get(cls, 5)
        px = np.array(abrir(cls, 'arma', pintada))
        m = np.zeros(px.shape[:2], bool)
        for i, formas in poses.items():
            for f in formas:
                m |= poligono(no_pe(i, f))
        if (px[..., 3][m] > 40).sum() > 40:  # já limpa: não regrava, para não perder qualidade à toa
            px[m] = 0
            Image.fromarray(px).save(V / f'{cls}-arma-{pintada}.webp', quality=86, method=6)


def com_braco(cls, im):
    """O braço emprestado, como vestido.js faz na hora de montar."""
    if cls not in BRACO:
        return im
    forma, poses = BRACO[cls]
    out = im.copy()
    for i, (dx, dy, limpa) in poses.items():
        de = poligono(no_pe(2, forma))
        px = np.array(im)
        px[~de] = 0
        (x0, y0), (x1, y1) = pes(2), pes(i)
        braco = Image.new('RGBA', TAM)
        braco.paste(Image.fromarray(px), (x1 + dx - x0, y1 + dy - y0))
        if limpa:
            o = np.array(out)
            o[poligono(no_pe(i, [(a + dx, b + dy) for a, b in forma]))] = 0
            out = Image.alpha_composite(Image.fromarray(o), braco)
        else:
            out = Image.alpha_composite(braco, out)
    return out


def camadas(cls):
    """Silhueta do herói (todas as roupas e a arma) e os pixels das mãos."""
    corpo, maos = Image.new('RGBA', TAM), Image.new('RGBA', TAM)
    for n in (10, 5, 1):
        for lugar in ('pernas', 'pes', 'corpo', 'cabeca', 'maos'):
            corpo = Image.alpha_composite(corpo, abrir(cls, lugar, n))
        maos = Image.alpha_composite(maos, abrir(cls, 'maos', n))
    if not any((V / f'{cls}-maos-{n}.webp').exists() for n in (1, 5, 10)):  # o Mago: as mãos estão no corpo
        maos = corpo
    corpo = Image.alpha_composite(com_braco(cls, corpo), abrir(cls, 'arma', PINTADA.get(cls, 5)))
    return np.array(corpo)[..., 3] > 110, np.array(com_braco(cls, maos))[..., 3] > 110


def por(folha, arte, onde, lado, ponto=(.5, .5), giro=0):
    """Cola a arte com o maior lado em `lado` px, girada em `giro` graus, com o `ponto` dela em `onde`."""
    k = lado * 4 / max(arte.size)  # 4x maior e reduzido no fim, para a borda não serrilhar
    g = arte.resize((round(arte.width * k), round(arte.height * k)), Image.LANCZOS)
    r = int(max(g.size) * 1.5)
    quadro = Image.new('RGBA', (r * 2, r * 2))
    quadro.paste(g, (round(r - ponto[0] * g.width), round(r - ponto[1] * g.height)))
    quadro = quadro.rotate(giro, Image.BICUBIC).resize((r // 2, r // 2), Image.LANCZOS)
    folha.alpha_composite(quadro, (round(onde[0] - r / 4), round(onde[1] - r / 4)))


def folha_de(cls, item, corpo, maos):
    arte = Image.open(R / f'jogo/img/itens/arma-{item}.webp').convert('RGBA')
    tipo = item.split('-')[0]
    out = Image.new('RGBA', TAM)
    yy, xx = np.mgrid[0:TAM[1], 0:TAM[0]]
    for i, p in enumerate(POSES[cls]):
        if p is None:
            continue
        cel = Image.new('RGBA', TAM)
        x, y = pes(i)
        mx, my = x + p['x'], y + p['y']
        braco = NO_BRACO.get(cls, {}).get(i) if tipo == 'escudo' else None
        if braco:
            por(cel, arte, (x + braco[0], y + braco[1]), NO_GOLPE[cls], giro=braco[2])
        elif tipo == 'escudo':
            ex, ey = p['esc']
            por(cel, arte, (x + ex, y + ey), ESCUDO[cls][i > 10], giro=-4)
        elif tipo == 'orbe':
            por(cel, arte, (mx - 2, my - 6), COMPRIDO[tipo])
        elif tipo == 'livro':
            por(cel, arte, (mx - 3, my + 2), COMPRIDO[tipo], giro=8)
        else:
            por(cel, arte, (mx, my), COMPRIDO[tipo], PUNHO[tipo], p['a'] - 45)
        px = np.array(cel)
        if braco:  # os dedos que seguram a arma passam na frente
            from arma_vestida import MAOS, z  # os pontos das mãos em cada pose
            for h in MAOS[cls][i]:
                hx, hy = z(i, h)
                px[maos & ((xx - hx) ** 2 + (yy - hy) ** 2 < 11 ** 2)] = 0
        elif p['atras']:
            px[corpo] = 0
        elif tipo not in ('escudo', 'orbe'):  # os dedos passam por cima do cabo
            px[maos & ((xx - mx) ** 2 + (yy - my) ** 2 < 10 ** 2)] = 0
        out = Image.alpha_composite(out, Image.fromarray(px))
    px = np.array(out)
    grupos, n = ndimage.label(px[..., 3] > 20)  # farelos que sobram do recorte atrás do corpo
    areas = np.bincount(grupos.ravel(), minlength=n + 1)
    px[(grupos > 0) & (areas[grupos] < 25)] = 0
    px[px[..., 3] < 8] = 0
    return Image.fromarray(px)


if __name__ == '__main__':
    limpar_armas()
    total = 0
    so = sys.argv[1:]
    for cls, itens in ITENS.items():
        if so and cls not in so:
            continue
        corpo, maos = camadas(cls)
        for item in itens:
            sai = V / f'{cls}-apoio-{item}.webp'
            folha_de(cls, item, corpo, maos).save(sai, quality=82, method=6, alpha_quality=90)
            total += sai.stat().st_size
            print(sai.name, sai.stat().st_size // 1024, 'KB')
    print('total', total // 1024, 'KB')
