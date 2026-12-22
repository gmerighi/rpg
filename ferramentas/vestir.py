"""Corta as armaduras de corpo inteiro em peças que se vestem por camadas. Uso: uv run --with pillow --with numpy --with scipy python ferramentas/vestir.py

Sai em jogo/img/vestir, todas do mesmo tamanho e já alinhadas ao corpo do nível 1, que é a roupa de baixo: basta empilhar.
Medidas em pixels do arquivo em sprites/armaduras. Cada nível diz onde ficam as costuras:
  cabeca: contorno; maos: contornos da esquerda e da direita; cintura: linha entre tronco e pernas; joelho: linha entre pernas e pés;
  move: quanto cada peça anda para cair no lugar do nível 1.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img/vestir'
W, H, X0, Y0 = 190, 290, 20, 6  # folha comum; (X0, Y0) é onde entra o canto do nível 1
LUGARES = ('cabeca', 'corpo', 'maos', 'pernas', 'pes')

CORTES = {
    'warrior': {
        1: dict(cabeca=[(48, 0), (106, 0), (104, 50), (96, 62), (90, 72), (84, 76), (72, 70), (62, 64), (58, 58), (48, 52)],
                maos=[[(0, 130), (32, 131), (34, 150), (31, 160), (32, 180), (30, 190), (0, 190)], [(109, 132), (133, 126), (142, 130), (142, 190), (121, 190), (121, 168), (119, 158), (112, 142)]],
                cintura=[(31, 182), (47, 187), (77, 190), (93, 190), (118, 180)], joelho=[(0, 222), (60, 221), (80, 224), (116, 220)]),
        5: dict(cabeca=[(54, 0), (110, 0), (108, 40), (104, 60), (95, 70), (88, 69), (62, 59), (58, 56)],
                maos=[[(0, 110), (12, 110), (21, 119), (33, 126), (34, 160), (36, 168), (36, 188), (0, 188)], [(118, 131), (128, 126), (131, 112), (138, 109), (152, 125), (152, 186), (127, 186), (126, 162), (119, 140)]],
                cintura=[(38, 179), (68, 184), (108, 184), (124, 178)], joelho=[(34, 214), (49, 229), (66, 214), (80, 214), (92, 212), (113, 229), (121, 212)], move=dict(todos=(-6, -1))),
        10: dict(cabeca=[(54, 0), (112, 0), (110, 45), (104, 62), (97, 70), (82, 67), (70, 58), (64, 50), (56, 46)],
                 maos=[[(0, 112), (10, 110), (20, 116), (32, 128), (36, 150), (38, 165), (38, 190), (0, 190)], [(118, 133), (130, 126), (134, 112), (142, 110), (156, 128), (156, 188), (130, 188), (129, 162), (121, 145)]],
                 cintura=[(40, 178), (63, 185), (76, 184), (77, 212), (84, 214), (90, 221), (96, 218), (107, 212), (108, 184), (126, 181)],
                 joelho=[(36, 214), (48, 231), (64, 216), (80, 222), (92, 218), (102, 212), (115, 227), (125, 212)], move=dict(todos=(-6, -2)), forro=5),
    },
    'dwarf': {
        1: dict(cabeca=[(40, 0), (115, 0), (114, 45), (117, 62), (116, 80), (108, 94), (97, 105), (88, 98), (72, 84), (60, 74), (58, 58), (46, 60), (40, 45)],
                maos=[[(0, 124), (36, 128), (37, 145), (37, 180), (0, 180)], [(129, 124), (153, 119), (159, 122), (159, 176), (134, 176), (132, 155), (130, 142)]],
                cintura=[(38, 172), (75, 177), (95, 174), (115, 173), (133, 168)], joelho=[(32, 197), (50, 202), (68, 203), (90, 203), (110, 201), (128, 196)]),
        5: dict(cabeca=[(40, 0), (122, 0), (120, 45), (125, 58), (125, 78), (116, 90), (102, 102), (90, 96), (72, 88), (65, 76), (62, 58), (56, 56), (44, 56), (40, 45)],
                maos=[[(0, 120), (38, 121), (38, 150), (39, 165), (37, 180), (0, 180)], [(133, 124), (160, 118), (167, 122), (167, 176), (143, 176), (138, 160), (134, 145)]],
                cintura=[(0, 182), (35, 186), (80, 193), (95, 197), (107, 197), (139, 185), (167, 182)], joelho=[(38, 200), (73, 200), (90, 201), (128, 197)],
                move=dict(todos=(-5, 0), pernas=(-5, -5), pes=(-5, -7)), calca=(62, 58, 60)),
        10: dict(cabeca=[(46, 0), (126, 0), (126, 45), (131, 58), (131, 82), (122, 96), (108, 111), (98, 102), (82, 92), (74, 80), (70, 60), (62, 52), (50, 52)],
                 maos=[[(0, 114), (22, 114), (42, 124), (43, 150), (44, 168), (42, 186), (0, 186)], [(136, 134), (150, 128), (156, 114), (164, 112), (177, 122), (177, 182), (150, 182), (146, 162), (139, 148)]],
                 cintura=[(42, 192), (83, 200), (107, 203), (125, 200), (146, 190)], joelho=[(43, 206), (58, 215), (78, 206), (110, 204), (122, 203), (135, 212), (146, 200)],
                 move=dict(todos=(-8, -3), pernas=(-7, -9), pes=(-7, -11)), calca=(62, 54, 50)),
    },
    'mage': {  # as mãos vão nuas nos três, e o manto cobre as pernas
        1: dict(cabeca=[(38, 0), (105, 0), (106, 40), (110, 60), (98, 72), (84, 83), (70, 78), (55, 70), (40, 62), (36, 52)],
                cintura=[(18, 240), (28, 246), (45, 250), (60, 248), (62, 252), (90, 252), (100, 248), (112, 246), (125, 240)]),
        5: dict(cabeca=[(42, 0), (110, 0), (110, 40), (115, 60), (104, 72), (92, 81), (80, 80), (62, 70), (44, 60), (40, 52)],
                cintura=[(20, 239), (45, 249), (74, 257), (77, 245), (96, 245), (101, 257), (131, 240)], move=dict(todos=(-4, 0)), azul=True),
        10: dict(cabeca=[(46, 0), (110, 0), (110, 40), (116, 60), (106, 70), (98, 74), (88, 74), (80, 74), (62, 68), (46, 58), (42, 50)],
                 cintura=[(18, 238), (45, 250), (68, 257), (72, 254), (94, 254), (95, 242), (110, 240), (112, 255), (134, 240)], move=dict(todos=(-6, 0)), azul=True),
    },
    'rogue': {
        1: dict(cabeca=[(40, 0), (104, 0), (104, 40), (107, 58), (98, 70), (84, 77), (68, 72), (50, 66), (38, 60), (35, 52)],
                maos=[[(0, 131), (28, 133), (30, 150), (31, 165), (30, 190), (0, 190)], [(110, 134), (130, 126), (140, 130), (140, 186), (117, 186), (115, 165), (112, 150)]],
                cintura=[(33, 175), (47, 177), (60, 183), (68, 184), (75, 198), (84, 188), (90, 184), (104, 186), (113, 178)], joelho=[(23, 224), (38, 230), (53, 223), (83, 224), (100, 230), (114, 223)]),
        5: dict(cabeca=[(44, 0), (108, 0), (108, 40), (112, 58), (104, 70), (92, 77), (76, 72), (58, 64), (44, 60), (41, 52)],
                maos=[[(0, 129), (31, 131), (33, 150), (35, 168), (34, 188), (0, 188)], [(115, 132), (134, 123), (145, 128), (145, 182), (123, 182), (121, 160), (118, 146)]],
                cintura=[(35, 178), (80, 187), (83, 172), (88, 172), (97, 186), (120, 176)], joelho=[(27, 211), (45, 214), (62, 216), (85, 216), (117, 211)], move=dict(todos=(-4, 0), pes=(-4, -2)), desce=16),
        10: dict(cabeca=[(44, 0), (110, 0), (110, 40), (112, 60), (104, 70), (92, 76), (76, 72), (58, 64), (44, 60), (41, 52)],
                 maos=[[(0, 121), (18, 122), (31, 132), (33, 150), (35, 168), (35, 188), (0, 188)], [(112, 133), (127, 127), (129, 119), (137, 118), (145, 130), (145, 180), (123, 180), (121, 160), (114, 145)]],
                 cintura=[(37, 176), (76, 182), (79, 167), (90, 167), (100, 181), (119, 173)], joelho=[(27, 219), (58, 221), (85, 222), (116, 218)], move=dict(todos=(-4, 0), pes=(-4, -4))),
    },
}


def limpar(px):
    """Tira o resto do fundo azul-petróleo que sobrou nos vãos: mancha lisa, bem mais azul que vermelha."""
    r, g, b, a = (px[..., i].astype(int) for i in range(4))
    azul = (a > 0) & (b - r > 22) & (g - r > 10) & (b - g > 4) & (b < 135) & (r < 85) & (b > 50)
    grupos, n = ndimage.label(ndimage.binary_opening(azul))
    for k in range(1, n + 1):
        m = grupos == k
        if m.sum() > 14 and px[m][:, :3].std(axis=0).max() < 16:  # pano e metal têm sombra, o fundo não
            px[ndimage.binary_dilation(m, iterations=2) & (b > r + 8) & (g > r)] = 0
    return px


def dentro(forma, pontos):
    m = Image.new('1', (forma[1], forma[0]))
    ImageDraw.Draw(m).polygon(pontos, fill=1)
    return np.array(m)


def abaixo(forma, linha):
    xs, ys = zip(*linha)
    # a linha pode subir e descer quase na vertical (a faixa do Guerreiro): por isso polígono, e não interpolação
    return dentro(forma, [(0, ys[0]), *linha, (forma[1], ys[-1]), (forma[1], forma[0]), (0, forma[0])])


def pecas(cls, n):
    c = CORTES[cls][n]
    px = np.array(Image.open(R / f'sprites/armaduras/{cls}-nivel-{n:02d}.png').convert('RGBA'))
    if not c.get('azul'):  # o manto azul tem a cor do fundo
        px = limpar(px)
    f = px.shape[:2]
    cabeca, baixo = dentro(f, c['cabeca']), abaixo(f, c['cintura'])
    maos = np.zeros(f, bool)
    for p in c.get('maos', []):
        maos |= dentro(f, p)
    pe = abaixo(f, c['joelho']) if 'joelho' in c else baixo
    masc = dict(cabeca=cabeca, maos=maos & ~cabeca, corpo=~baixo & ~maos & ~ndimage.binary_erosion(cabeca, iterations=2), pernas=baixo & ~pe & ~maos, pes=pe & ~maos)
    out, move = {}, c.get('move', {})
    for lugar, m in masc.items():
        q = px.copy()
        q[~m] = 0
        # solta os farelos que o corte deixa longe da peça
        g, k = ndimage.label(q[..., 3] > 0)
        for i, t in enumerate(ndimage.sum(q[..., 3] > 0, g, range(1, k + 1)), 1):
            if t < 30:
                q[g == i] = 0
        dx, dy = move.get(lugar, move.get('todos', (0, 0)))
        folha = Image.new('RGBA', (W, H))
        folha.paste(Image.fromarray(q), (X0 + dx, Y0 + dy))
        out[lugar] = folha
    return out


def mover(im, dy):
    f = Image.new('RGBA', im.size)
    f.paste(im, (0, dy))
    return f


def miolo(im, k=3):
    """A peça sem o contorno escuro, para servir de forro sem riscar a emenda."""
    t = np.array(im)
    t[~ndimage.binary_erosion(t[..., 3] > 0, iterations=k)] = 0
    return Image.fromarray(t)


def tingir(im, cor):
    t = np.array(im).astype(float)
    luz = t[..., :3].mean(axis=2, keepdims=True) / 75
    t[..., :3] = np.clip(luz * np.array(cor), 0, 255)
    return Image.fromarray(t.astype('uint8'))


def tudo(cls):
    """Peças por (lugar, nível), mais os forros que ficam por baixo das emendas."""
    p = {(l, n): im for n in CORTES[cls] for l, im in pecas(cls, n).items()}
    for n, c in CORTES[cls].items():
        if 'calca' in c:  # a saia quase esconde a perna: usa o desenho da calça do nível 1 na cor desta
            p['pernas', n] = Image.alpha_composite(tingir(p['pernas', 1], c['calca']), p['pernas', n])
        if 'forro' in c:  # a faixa ou a saia cobria parte da coxa: completa com a do outro nível
            p['pernas', n] = Image.alpha_composite(p['pernas', c['forro']], p['pernas', n])
        fundo = Image.new('RGBA', (W, H))  # coxa e canela continuam um pouco para cima e para baixo da emenda
        for dy in (-10, -5, c.get('desce', 9), 9, 4) if 'joelho' in c else (-4,):
            fundo = Image.alpha_composite(fundo, mover(miolo(p['pernas' if 'joelho' in c else 'pes', n]), dy))
        p['forro-pernas', n] = fundo
    # peito e braços do nível 1, um pouco mais finos: aparecem no cotovelo e na gola quando as peças são de conjuntos diferentes
    b = Image.alpha_composite(p['corpo', 1], p['maos', 1])
    b = np.array(miolo(Image.alpha_composite(b, p['cabeca', 1])))
    b[:Y0 + 50] = 0
    b[Y0 + 150:] = 0
    b = Image.fromarray(b)
    p['forro-corpo', 1] = b
    return p


def juntar(im, vao=8):
    """Recorta a margem e aproxima os dois lados do par (luvas, botas), para o ícone não ficar miúdo."""
    a = np.array(im.crop(im.getbbox()))
    vazias = ~(a[..., 3] > 0).any(axis=0)
    ficam, seguidas = [], 0
    for x, v in enumerate(vazias):
        seguidas = seguidas + 1 if v else 0
        if seguidas <= vao:
            ficam.append(x)
    return Image.fromarray(a[:, ficam])


ORDEM = ('forro-pernas', 'forro-corpo', 'pes', 'pernas', 'corpo', 'maos', 'cabeca')


def montar(p, usa):
    f = Image.new('RGBA', (W, H))
    for l in ORDEM:
        n = 1 if l == 'forro-corpo' else usa.get(l.removeprefix('forro-'), 1)
        if (l, n) in p:
            f = Image.alpha_composite(f, p[l, n])
    return f


if __name__ == '__main__':
    D.mkdir(exist_ok=True)
    for cls in CORTES:
        for (l, n), im in tudo(cls).items():
            if not im.getbbox() or (cls == 'mage' and l in ('pes', 'forro-pernas') and n > 1):  # as botas do Mago são as mesmas nos três
                continue
            im.save(D / f'{cls}-{l}-{n}.webp', quality=90, method=6)
            if n > 1 and l in LUGARES:  # a mesma peça, sem margem, é o ícone na mochila
                juntar(im).save(D / f'icone-{cls}-{l}-{n}.webp', quality=90, method=6)
    print(len(list(D.glob('*.webp'))), 'peças,', sum(f.stat().st_size for f in D.glob('*.webp')) // 1024, 'KB')
