"""A arma equipada na mão do herói, na luta e no mapa.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/arma_vestida.py
Rodar depois de ferramentas/recortar_roupas.py e de ferramentas/segunda_mao_vestida.py.

Gera jogo/img/vestido/<classe>-punho-<arma>.webp, com as 13 poses. A folha pintada (<classe>-arma-5, a da Sacerdotisa é a 1) é só a origem
e não é alterada: dela vêm a posição da arma em cada pose, os efeitos (corte, fogo, barreira), a aljava e a flecha. A arma pintada continua
sendo a do item 5 (1 na Sacerdotisa); as outras são a arte do item posta no mesmo lugar. Nos passos em que a folha pintada vinha sem arma,
a arma entra aqui. Coordenadas das poses: px de uma ampliação de 3x, contada de (-130, -250) a partir dos pés (z() converte).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from segunda_mao_vestida import R, V, TAM, abrir, com_braco, pes  # noqa: E402

PINTADA = {'warrior': 5, 'mage': 5, 'rogue': 5, 'dwarf': 5, 'priestess': 1, 'paladin': 1}


def z(i, p):
    x, y = pes(i)
    return np.array((x + p[0] / 3 - 130, y + p[1] / 3 - 250), float)


# ---- onde a arma está em cada pose: (punho ou pé da haste, ponta ou meio da cabeça). None: sem arma nesta pose.
ESPADA = [((213, 455), (592, 647)), ((210, 455), (593, 646)), ((223, 457), (595, 655)), ((270, 459), (642, 657)), ((225, 455), (598, 663)),
          ((350, 518), (682, 188)), ((110, 340), (405, 28)), ((140, 375), (406, 36)), ((445, 520), (748, 196)), ((375, 525), (743, 249)),
          ((255, 458), (675, 670)), ((195, 452), (573, 650)), ((262, 487), (603, 260))]
MARTELO = [((170, 515), (345, 580)), ((175, 515), (360, 580)), ((200, 512), (375, 580)), ((215, 518), (420, 582)), ((185, 520), (368, 585)),
           ((205, 560), (630, 428)), ((365, 495), (140, 290)), ((565, 208), (205, 90)), ((400, 498), (660, 590)), ((250, 510), (470, 610)),
           ((220, 570), (615, 430)), ((140, 528), (325, 520)), ((160, 552), (345, 455))]
HASTE = [((482, 708), (537, 150)), ((482, 708), (537, 155)), ((505, 728), (563, 170)), ((500, 715), (557, 158)), ((492, 710), (549, 152)),
         ((408, 710), (468, 152)), ((585, 322), (200, 2)), ((245, 612), (528, 130)), ((120, 550), (575, 266)), ((143, 475), (640, 302)),
         ((400, 710), (462, 155)), None, None]
ARMAS = {'warrior': ESPADA, 'dwarf': MARTELO, 'mage': HASTE,
         'priestess': [*HASTE[:7], ((278, 565), (528, 130)), *HASTE[8:]]}  # só o pé do cetro no golpe-3 cai em outro lugar

# as mãos que ficam por cima do cabo, em cada pose
MAOS = {
    'warrior': [[(265, 490)], [(265, 490)], [(275, 490)], [(322, 490)], [(285, 490)], [(428, 450)], [(175, 262), (150, 305)],
                [(195, 300), (185, 335)], [(497, 462)], [(432, 475)], [(310, 482), (375, 498)], [(250, 480)], [(300, 455)]],
    'dwarf': [[(235, 540)], [(240, 540)], [(265, 538)], [(295, 540)], [(255, 542)], [(280, 530), (535, 450)], [(230, 375), (310, 440)],
              [(325, 135), (490, 180)], [(505, 520), (560, 540)], [(295, 530), (340, 560)], [(295, 535), (525, 460)], [(210, 520)], [(220, 510)]],
    'mage': [[(515, 398)], [(515, 398)], [(538, 505)], [(530, 488)], [(522, 478)], [(440, 398)], [(385, 165)], [(425, 298), (355, 410)],
             [(462, 345), (240, 465)], [(485, 365), (262, 428)], [(436, 398)], [], []],
}
MAOS['priestess'] = MAOS['mage']
# o Paladino usa as espadas do Guerreiro, nas mesmas poses
ARMAS['paladin'], MAOS['paladin'] = ESPADA, MAOS['warrior']

# arco: (mão, ponta de cima, ponta de baixo ou None quando só o braço de cima aparece, caminho do arco pintado)
MEIO = lambda g, a: (g, a, None, [g, *((g[0] + (a[0] - g[0]) * x, g[1] + (a[1] - g[1]) * y) for x, y in ((.31, .1), (.58, .3), (.72, .56), (.81, .86))), a])
TESO = lambda dx, dy: ((545 + dx, 340 + dy), (445 + dx, 118 + dy), (455 + dx, 562 + dy),
                       [(a + dx, b + dy) for a, b in ((446, 112), (468, 170), (520, 232), (545, 300), (545, 340), (540, 390), (510, 470), (462, 528), (456, 566))])
ARCO = [MEIO((462, 480), (585, 338)), MEIO((492, 480), (620, 333)), MEIO((510, 478), (645, 340)), MEIO((515, 482), (635, 340)),
        MEIO((510, 484), (630, 342)), MEIO((442, 485), (562, 345)), MEIO((440, 495), (575, 353)),
        TESO(0, 0), TESO(3, 5), TESO(-10, 1), MEIO((455, 492), (565, 353)), None, None]
# o que vem da folha pintada por cima da arma nova: pose -> (x0, y0, x1, y1, cor)
quente = lambda r, g, b: (r > 165) & ((r - b > 55) | (g > 200))
claro = lambda r, g, b: (r > 180) & (g > 140) & (r >= b)
poeira = lambda r, g, b: (r > 165) & (r >= g) & (r - b > 8)
flecha = lambda r, g, b: r >= 0
FRENTE = {
    'mage': {7: (380, 60, 620, 285, quente), 8: (470, 135, 730, 385, quente), 9: (400, 230, 700, 400, quente)},
    'priestess': {7: (380, 60, 620, 285, claro), 8: (470, 135, 730, 385, claro), 9: (400, 230, 700, 400, claro)},
    'dwarf': {9: (290, 660, 600, 750, poeira)},
    'rogue': {7: (300, 312, 640, 336, flecha), 8: (303, 310, 640, 336, flecha), 9: (293, 290, 700, 355, flecha)},
}
# folha pintada que fica por baixo da arma nova, fora do lugar da arma antiga: corte, barreira, aljava, corda e flecha
FICA = {'warrior': {8, 9}, 'dwarf': {8, 9}, 'mage': {7, 8, 9, 11, 12}, 'priestess': {7, 8, 9, 11, 12}, 'rogue': set(range(13)),
        'paladin': {8, 9}}

# ---- as artes: pontos na arte do item (px). `k`: escala da arte; sem ela, a arma estica inteira entre os dois pontos da pose.
# `colo`: onde a haste vira cabeça; a cabeça mantém a proporção e só o cabo estica. `longa`: quanto a de duas mãos passa da ponta.
# `teto`: a cabeça não passa do alto do quadro que o jogo copia; o cabo encurta o que for preciso, e ela desce inteira.
ITENS = {
    'warrior': {'1': dict(arte='warrior-1', p=(15, 234), t=(235, 3)), '10': dict(arte='warrior-10', p=(14, 240), t=(246, 3)),
                'duas': dict(arte='warrior-duas', p=(10, 239), t=(198, 2), longa=1.2, largo=1.2)},
    'dwarf': {'1': dict(arte='dwarf-1', p=(14, 214), t=(159, 70), colo=(122, 107), k=.40),
              '10': dict(arte='dwarf-10', p=(13, 223), t=(160, 88), colo=(125, 120), k=.40),
              'duas': dict(arte='dwarf-duas', p=(15, 229), t=(150, 66), colo=(116, 106), k=.45, longa=1.1)},
    'mage': {'1': dict(arte='mage-1', p=(13, 237), t=(205, 25), colo=(150, 100), k=.42, teto=True),
             '10': dict(arte='mage-10', p=(15, 232), t=(230, 9), colo=(135, 108), k=.36),
             'varinha-1': dict(arte='varinha-1', p=(8, 239), t=(177, 9), k=.33, curta=True),
             'varinha-5': dict(arte='varinha-5', p=(7, 242), t=(201, 2), k=.31, curta=True)},
    'rogue': {'1': dict(arte='rogue-1', a=(231, 9), b=(10, 242), g=(66, 104), meio=(148, 36), corda=((34, 218), (210, 38))),
              '10': dict(arte='rogue-10', a=(236, 9), b=(8, 246), g=(140, 156), meio=(192, 96), corda=((30, 202), (199, 33)))},
    'priestess': {'5': dict(arte='priestess-5', p=(10, 241), t=(137, 3), colo=(84, 102), k=.34),
                  '10': dict(arte='priestess-10', p=(9, 241), t=(138, 3), colo=(85, 102), k=.34)},
}


# nenhuma espada dele é a pintada: todas saem da arte do item, a do 5 também
ITENS['paladin'] = {**ITENS['warrior'], '5': dict(arte='warrior-5', p=(18, 236), t=(239, 3))}


def espadas_altas():
    """Os pontos das espadas 15 a 30, como recortar_armas_15_30.py os mede, para o Paladino."""
    antes, sys.argv = sys.argv, sys.argv[:1]
    import recortar_armas_15_30 as altas
    sys.argv = antes
    for n in altas.NIVEIS:
        im, (x0, y0, _, _) = altas.recortar('warrior', n)
        k = 250 / max(im.size)
        ITENS['paladin'][str(n)] = dict(arte=f'warrior-{n}', **{q: ((p[0] - x0) * k, (p[1] - y0) * k) for q, p in altas.PONTOS['warrior', n].items()})


def lado(o, v, p):
    """De que lado da reta (o, direção v) está o ponto p."""
    d = np.subtract(p, o)
    return np.sign(v[0] * d[1] - v[1] * d[0]) or 1


def mapear(arte, o, a, destino, b, ka, kp, espelho=1):
    """Leva a arte para a folha: o ponto `o` dela cai em `destino` e o eixo o->a fica na direção `b`; `ka` escala ao longo do eixo,
    `kp` de lado. 4x maior e reduzido no fim, para a borda não serrilhar."""
    u = np.subtract(a, o) / np.linalg.norm(np.subtract(a, o))
    w = np.array(b) / np.linalg.norm(b)
    m = np.outer(w, u) * ka + np.outer((-w[1], w[0]), (-u[1], u[0])) * kp * espelho  # arte -> folha
    inv = np.linalg.inv(m * 4)
    c = np.array(o) - inv @ (np.array(destino) * 4)
    g = arte.convert('RGBa').transform((TAM[0] * 4, TAM[1] * 4), Image.AFFINE, (inv[0, 0], inv[0, 1], c[0], inv[1, 0], inv[1, 1], c[1]), Image.BICUBIC)
    return g.resize(TAM, Image.LANCZOS).convert('RGBA')


def metade(arte, o, v, antes):
    """Só os pixels de um lado do ponto `o` no eixo `v`: antes dele, ou dele em diante (com 1 px de sobra, para não abrir fresta)."""
    px = np.array(arte)
    yy, xx = np.mgrid[0:arte.height, 0:arte.width]
    s = ((xx - o[0]) * v[0] + (yy - o[1]) * v[1]) / np.linalg.norm(v)
    px[(s > 1) if antes else (s < -1)] = 0
    return Image.fromarray(px)


def reta(arte, it, i, pose):
    """Espada, martelo e haste."""
    if it.get('teto') and i != 7:  # na 7 a madeira fica dentro do fogo pintado: mais curta, ela apareceria entre as chamas
        P, T = z(i, pose[0]), z(i, pose[1])
        u, sem = (T - P) / np.linalg.norm(T - P), {k: v for k, v in it.items() if k != 'teto'}
        alto, desce = pes(i)[1] - 201, 0  # a primeira linha do quadro, com 1 px de folga
        while True:
            fim = reta(arte, sem, i, (pose[0], tuple(np.array(pose[1]) - u * desce * 3)))
            caixa = fim.getchannel('A').point(lambda v: 255 if v > 24 else 0).getbbox()
            if not caixa or caixa[1] >= alto or u[1] > -.7:  # deitado (golpes), quem manda é a pose
                return fim
            desce += 1
    P, T = z(i, pose[0]), z(i, pose[1])
    p, t = np.array(it['p'], float), np.array(it['t'], float)
    v = T - P
    if it.get('curta'):  # varinha: do mesmo tamanho em toda pose; no golpe a ponta fica onde nasce o fogo
        u, n = v / np.linalg.norm(v), np.linalg.norm(t - p) * it['k']
        mao = z(i, MAOS['mage'][i][0])
        if i in (7, 8, 9):
            u = (T - mao) / np.linalg.norm(T - mao)
        return mapear(arte, p, t, T - u * n if i in (7, 8, 9) else mao - u * n * .24, u, it['k'], it['k'] * 1.15)
    longa = it.get('longa', 1)
    if longa > 1:  # não passa do quadro que o jogo copia (o topo e os lados da célula)
        x, y = pes(i)
        for _ in range(40):
            q = P + v * longa
            if q[1] > y - 243 and abs(q[0] - x) < 126 and q[1] < y - 4:
                break
            longa -= .01
    T = P + v * max(longa, 1)
    v = T - P
    ka = np.linalg.norm(v) / np.linalg.norm(t - p)
    if 'colo' not in it:
        return mapear(arte, p, t, P, v, ka, ka * it.get('largo', 1))
    k, c, e = it['k'], np.array(it['colo'], float), t - p
    if it['arte'].startswith('dwarf') and i in (8, 9):  # no golpe a cabeça cresce um tico e tapa o vão deixado no rastro
        k *= 1.22
    u = v / np.linalg.norm(v)
    topo = np.dot(t - c, e) / np.linalg.norm(e) * k  # do colo ao ponto t, já na escala da cabeça
    cabo = max(np.linalg.norm(v) - topo, 12)
    kc = cabo / (np.dot(c - p, e) / np.linalg.norm(e))
    fim = mapear(metade(arte, c, e, False), t, t + e, T, u, k, k)
    fim.alpha_composite(mapear(metade(arte, c, e, True), p, t, P, u, kc, k))
    return fim


def arco(arte, it, i, pose):
    mao, cima, baixo, _ = pose
    A, G = z(i, cima), z(i, mao)
    a, b, g = (np.array(it[n], float) for n in 'abg')
    # a arte sem a corda (a corda e a flecha vêm da folha pintada)
    px = np.array(arte)
    yy, xx = np.mgrid[0:arte.height, 0:arte.width]
    c0, c1 = (np.array(p, float) for p in it['corda'])
    f = c1 - c0
    s, d = ((xx - c0[0]) * f[0] + (yy - c0[1]) * f[1]) / (f @ f), np.abs((xx - c0[0]) * f[1] - (yy - c0[1]) * f[0]) / np.linalg.norm(f)
    px[(d < 6) & (s > .03) & (s < .97)] = 0
    e = a - b
    n = np.linalg.norm(e)
    sem = Image.fromarray(px)
    if baixo is None:  # só o braço de cima, como na folha pintada
        M = G + (A - G) * .5 + np.array((-(A - G)[1], (A - G)[0])) * .2  # a barriga fica para fora e para baixo
        sem = metade(sem, g, a - g, False)
        ka = np.linalg.norm(A - G) / np.linalg.norm(a - g)
        return mapear(sem, g, a, G, A - G, ka, ka, lado(g, a - g, it['meio']) * lado(G, A - G, M))
    B = z(i, baixo)
    ka = np.linalg.norm(A - B) / n
    return mapear(sem, b, a, B, A - B, ka, ka * 1.15, lado(b, e, g) * lado(B, A - B, G))


def poli(pontos, larg):
    m = Image.new('L', TAM)
    d = ImageDraw.Draw(m)
    d.line([tuple(p) for p in pontos], fill=255, width=round(larg), joint='curve')
    for p in (pontos[0], pontos[-1]):
        d.ellipse((*(p - larg / 2), *(p + larg / 2)), fill=255)
    return np.array(m) > 0


def lugar_antigo(cls, i):
    """Onde está a arma pintada nesta pose."""
    if cls == 'rogue':
        return poli([z(i, p) for p in ARCO[i][3]], 15) if ARCO[i] else np.zeros(TAM[::-1], bool)
    if not ARMAS[cls][i]:
        return np.zeros(TAM[::-1], bool)
    P, T = (z(i, p) for p in ARMAS[cls][i])
    u = (T - P) / np.linalg.norm(T - P)
    if cls in ('warrior', 'paladin'):  # lâmina e, no primeiro terço, a guarda
        n = np.array((-u[1], u[0]))
        return poli([P - u * 6, T + u * 6], 22) | poli([P + u * 38 + n * 20, P + u * 38 - n * 20], 26)
    if cls == 'dwarf':
        return poli([P - u * 8, T], 16) | poli([T - (-u[1] * 26, u[0] * 26), T + (-u[1] * 26, u[0] * 26)], 36)
    return poli([P - u * 8, T + u * 14], 14) | poli([T - u * 22, T + u * 14], 34)


def celula(i):
    x, y = pes(i)
    m = np.zeros(TAM[::-1], bool)
    m[max(0, y - 280):y + 20, max(0, x - 161):x + 161] = True
    return m


def maos_de(cls):
    """Os pixels que ficam por cima do cabo: a camada das mãos ou, no Mago, a pele do manto."""
    soma = Image.new('RGBA', TAM)
    for n in (10, 5, 1):
        soma.alpha_composite(abrir(cls, 'maos', n))
    if cls == 'mage':
        px = np.array(abrir(cls, 'corpo', 1)).astype(int)
        r, b, a = px[..., 0], px[..., 2], px[..., 3]
        return ndimage.binary_dilation((a > 110) & (r > 150) & (r - b > 55), iterations=2) & (a > 110)
    return np.array(com_braco(cls, soma))[..., 3] > 110


def tapar_manto():
    """O manto do Mago veio com a fresta do cajado pintado (poses 7 a 9): com arma mais fina ou curta ela aparece. Só se pinta o ponto da
    fresta que tem pano dos dois lados, de través ao cabo: nada sai do contorno do Mago. A cor vai de uma borda à outra."""
    # só onde o cajado pintado cobria (folga de 3): o resto já era fundo antes
    sob = ndimage.binary_dilation(np.array(abrir('mage', 'arma', PINTADA['mage']))[..., 3] > 128, structure=np.ones((7, 7)))
    for n in (1, 5, 10):
        px = np.array(abrir('mage', 'corpo', n))
        cab = np.array(abrir('mage', 'cabeca', n))[..., 3] > 128
        # o farelo que já vinha solto na folha (o pé do cajado, ao lado da manga) sai antes, e nada se pinta em volta dele
        farelo = np.zeros(TAM[::-1], bool)
        for i in range(5, 11):
            farelo |= soltos((px[..., 3] > 128) | cab, i) & ~cab
        farelo = ndimage.binary_dilation(farelo, iterations=2) & ~ndimage.binary_dilation(((px[..., 3] > 128) & ~farelo) | cab)
        px[farelo] = 0
        longe = ~ndimage.binary_dilation(farelo, iterations=6)
        ja = px.copy()
        tem = px[..., 3] > 200
        rgb = px[..., :3].astype(int)
        pele = (rgb[..., 0] > 150) & (rgb[..., 0] - rgb[..., 2] > 55)
        feitos = 0
        for i in (7, 8, 9):
            P, T = (z(i, p) for p in ARMAS['mage'][i])
            u = (T - P) / np.linalg.norm(T - P)
            v = np.array((-u[1], u[0]))
            faixa = poli([P, T], 22)
            # a fresta e a borda dela (traço escuro e franja clara), que sozinhos desenham o cajado que saiu
            alvo = faixa & sob & longe & ~cab & ~(pele & tem) & ndimage.binary_dilation(poli([P, T], 14) & ~tem & ~cab, iterations=3)
            pano = tem & (rgb.max(-1) >= 80) & ~pele & ~alvo
            for y, x in zip(*np.nonzero(alvo)):
                lados = []
                for s in (1, -1):
                    ponto = lambda d: (round(y + v[1] * s * d), round(x + v[0] * s * d))
                    borda = next((d for d in range(1, 19) if pano[ponto(d)] or cab[ponto(d)]), None)
                    if borda is None:
                        break
                    # o capuz é outra camada: fecha o lado, mas não dá a cor
                    cor = None if cab[ponto(borda)] else ja[ponto(borda + 2 if pano[ponto(borda + 2)] else borda)][:3].astype(float)
                    lados.append((borda, cor))
                if len(lados) == 2 and lados[0][0] + lados[1][0] <= 20 and any(c is not None for _, c in lados):  # mais largo que a fresta é vão do desenho
                    (a, ca), (b, cb) = lados
                    px[y, x, :3] = np.round(cb if ca is None else ca if cb is None else (ca * b + cb * a) / (a + b))
                    px[y, x, 3] = 255
                    feitos += 1
        novo = (px[..., 3] != ja[..., 3]) | (px[..., :3] != ja[..., :3]).any(-1)
        # fiapo do preenchimento não fica: era ele que prendia ao manto os farelos da borda do cajado
        fiapo = novo & ~ndimage.binary_opening((px[..., 3] > 128) | cab, structure=np.ones((5, 5)))
        px[fiapo] = ja[fiapo]
        novo &= ~fiapo
        # cada ponto amostrou o seu: alisa o granulado
        liso = np.dstack([ndimage.median_filter(np.where(px[..., 3] > 200, px[..., c], 0), 5) for c in range(3)])
        dentro = novo & ndimage.binary_erosion(px[..., 3] > 200, iterations=2)
        px[dentro, :3] = liso[dentro]
        beira = novo & ndimage.binary_dilation(~((px[..., 3] > 128) | cab))  # a borda nova ganha o traço do desenho, senão parece recorte
        px[beira, :3] = (48, 32, 26)
        outras = cab | (np.array(abrir('mage', 'maos', 1))[..., 3] > 128)
        for i in range(5, 11):  # farelos da borda do cajado, soltos do corpo: saem
            px[ndimage.binary_dilation(soltos((px[..., 3] > 128) | outras, i)) & ~outras & ~((px[..., 3] > 128) & ~soltos((px[..., 3] > 128) | outras, i))] = 0
        if feitos > 100:  # menos que isso é rodada repetida: a folha não é regravada
            Image.fromarray(px).save(V / f'mage-corpo-{n}.webp', quality=92, method=6)


def soltos(solido, i, menor=60):
    """Os pedaços com menos de `menor` pontos, desligados do resto, no quadro `i`."""
    so = solido & celula(i)
    grupos, _ = ndimage.label(so, structure=np.ones((3, 3)))
    return so & (np.bincount(grupos.ravel())[grupos] < menor)


def limpar_golpe(nome):
    """Na folha da arma do Mago, apaga o que sobra solto nos golpes com qualquer dos três trajes. O que já era solto na magia pintada fica."""
    f = V / f'mage-punho-{nome}.webp'
    magia = np.zeros(TAM[::-1], bool)
    for i, f4 in FRENTE['mage'].items():
        x0, y0 = z(i, f4[:2]).astype(int)
        x1, y1 = z(i, f4[2:4]).astype(int)
        magia[y0:y1, x0:x1] = True
    magia &= np.array(abrir('mage', 'arma', PINTADA['mage']))[..., 3] > 20
    for _ in range(3):  # gravar mexe um tico na borda: confere de novo no arquivo
        px = np.array(Image.open(f).convert('RGBA'))
        sai = np.zeros(TAM[::-1], bool)
        for n in (1, 5, 10):
            todo = px[..., 3] > 128
            for lugar, m in (('corpo', n), ('cabeca', 1), ('maos', 1)):
                todo |= np.array(abrir('mage', lugar, m))[..., 3] > 128
            for i in range(5, 11):
                grupos, k = ndimage.label(soltos(todo, i), structure=np.ones((3, 3)))
                for j in range(1, k + 1):
                    if magia[grupos == j].mean() < .5:
                        sai |= grupos == j
        sai &= px[..., 3] > 0
        if not sai.any():
            return
        px[ndimage.binary_dilation(sai) & ((px[..., 3] <= 128) | sai)] = 0
        Image.fromarray(px).save(f, quality=86, method=6, alpha_quality=90)


def furar(px, cls, i, maos):
    yy, xx = np.mgrid[0:TAM[1], 0:TAM[0]]
    pontos = [ARCO[i][0]] if cls == 'rogue' else MAOS[cls][i]
    for p in pontos:
        x, y = z(i, p)
        px[maos & ((xx - x) ** 2 + (yy - y) ** 2 < (12 if cls == 'dwarf' else 10) ** 2)] = 0


def pintada_no_passo(cls, i, origem):
    """A arma pintada num passo em que a folha veio sem ela: a mesma arma de outra pose, levada para a mão deste passo."""
    if cls == 'warrior' and i == 3:
        de, desloc = 2, np.subtract(MAOS[cls][3][0], MAOS[cls][2][0])
    elif cls in ('mage', 'priestess') and i in (2, 3, 4):
        de, desloc = 0, None
    elif cls == 'rogue' and i in (3, 4):
        de, desloc = 0, np.subtract(ARCO[i][0], ARCO[0][0])
    else:
        return None
    so = np.array(origem)
    if cls == 'rogue':  # o arco e a corda, sem a aljava
        so[~(lugar_antigo(cls, de) | poli([z(de, (440, 405)), z(de, (570, 345))], 5))] = 0
    else:
        so[~(celula(de) & lugar_antigo(cls, de))] = 0
    if desloc is None:  # o vão dos dedos viria junto para o meio do cabo: enche com o cabo de logo abaixo
        P, T = (z(de, p) for p in ARMAS[cls][de])
        u = (T - P) / np.linalg.norm(T - P)
        mx, my = z(de, MAOS[cls][de][0])
        yy, xx = np.mgrid[0:TAM[1], 0:TAM[0]]
        ys, xs = np.nonzero(poli([P, T], 14) & ((xx - mx) ** 2 + (yy - my) ** 2 < 15 ** 2))
        dx, dy = np.round(u * 30).astype(int)
        so[ys, xs] = so[ys - dy, xs - dx]
    so = Image.fromarray(so)
    if desloc is None:  # o cajado gira e encurta um tico para o pé não passar do chão
        P, T = (z(de, p) for p in ARMAS[cls][de])
        Q, U = (z(i, p) for p in ARMAS[cls][i])
        k = np.linalg.norm(U - Q) / np.linalg.norm(T - P)
        return mapear(so, P, T, Q, U - Q, k, 1)
    x, y = (z(i, (390, 750)) + desloc / 3) - z(de, (390, 750))
    cel = Image.new('RGBA', TAM)
    cel.paste(so, (round(x), round(y)))
    return cel


def folha_de(cls, nome, origem, maos):
    orig = np.array(origem)
    it = ITENS[cls].get(nome)
    arte = Image.open(R / f"jogo/img/itens/arma-{it['arte']}.webp").convert('RGBA') if it else None
    r, g, b = (orig[..., n].astype(int) for n in range(3))
    out = np.zeros_like(orig)
    for i in range(13):
        pose = (ARCO if cls == 'rogue' else ARMAS[cls])[i]
        cel_i = celula(i)
        if it is None:  # a arma pintada: a folha como está, mais os passos que faltavam
            base = orig.copy()
            base[~cel_i] = 0
            nova = pintada_no_passo(cls, i, origem)
            if nova:
                px = np.array(nova)
                furar(px, cls, i, maos)
                base = np.array(Image.alpha_composite(Image.fromarray(base), Image.fromarray(px)))
        else:
            base = orig.copy()
            base[~cel_i] = 0
            if i not in FICA[cls]:
                base[:] = 0
            elif not (cls in ('mage', 'priestess') and i > 10):
                base[lugar_antigo(cls, i)] = 0
            if pose:
                nova = np.array((arco if cls == 'rogue' else reta)(arte, it, i, pose))
                furar(nova, cls, i, maos)
                nova[~cel_i] = 0
                base = np.array(Image.alpha_composite(Image.fromarray(base), Image.fromarray(nova)))
            f = FRENTE.get(cls, {}).get(i)
            if f:
                x0, y0 = z(i, f[:2]).astype(int)
                x1, y1 = z(i, f[2:4]).astype(int)
                m = np.zeros(TAM[::-1], bool)
                m[y0:y1, x0:x1] = True
                m &= f[4](r, g, b) & (orig[..., 3] > 0)
                topo = np.where(m[..., None], orig, 0).astype('uint8')
                base = np.array(Image.alpha_composite(Image.fromarray(base), Image.fromarray(topo)))
        out = np.where(cel_i[..., None] & (base[..., 3:] > 0), base, out)
    if it:  # farelos do recorte
        grupos, n = ndimage.label(out[..., 3] > 20)
        areas = np.bincount(grupos.ravel(), minlength=n + 1)
        out[(grupos > 0) & (areas[grupos] < 25)] = 0
    out[out[..., 3] < 8] = 0
    return Image.fromarray(out)


if __name__ == '__main__':
    so = sys.argv[1:]
    if not so or 'mage' in so:
        tapar_manto()
    espadas_altas()
    total = 0
    for cls, itens in ITENS.items():
        if so and cls not in so:
            continue
        origem, maos = abrir(cls, 'arma', PINTADA[cls]), maos_de(cls)
        for nome in (str(PINTADA[cls]), *itens):
            sai = V / f'{cls}-punho-{nome}.webp'
            # rogue-punho-10 sai com um toco do arco pintado na pose 9; no jogo ele já foi tirado (limpar_toco, em recortar_armas_15_30.py)
            folha_de(cls, nome, origem, maos).save(sai, quality=86, method=6, alpha_quality=90)
            if cls == 'mage':
                limpar_golpe(nome)
            total += sai.stat().st_size
            print(sai.name, sai.stat().st_size // 1024, 'KB')
    print('total', total // 1024, 'KB')
