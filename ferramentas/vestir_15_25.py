"""Boneco da mochila e ícones das roupas 15 e 25, em jogo/img/vestir, pelo mesmo método dos níveis de baixo.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/vestir_15_25.py   (depois de recortar_roupas_15_25.py)
     [--artes <raiz com artes/ e sprites/>] [--saida <raiz de gravação>] [--previas <pasta>]

Guerreiro, Mago, Ladino e Anão saem de sprites/armaduras (como ferramentas/vestir.py); Sacerdotisa e Necromante, da pose parada
(como `manequim` em recortar_roupas.py). Com --previas, monta também previa-icones.jpg e previa-bonecos.jpg.
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

import recortar_roupas_15_25 as base  # já põe ferramentas/ no caminho
import vestir as v  # noqa: E402

rr = base.rr
VELHO = v.D  # o jogo/img/vestir que já está no jogo
D = VELHO  # onde grava; --saida troca
# o que vira item (sem bota de Mago, sem peça de cabeça no Necromante nem na Sacerdotisa 15)
ITENS = {
    'warrior': {n: ['cabeca', 'corpo', 'maos', 'pernas', 'pes'] for n in (15, 25)},
    'mage': {n: ['cabeca', 'corpo'] for n in (15, 25)},
    'rogue': {n: ['cabeca', 'corpo', 'maos', 'pernas', 'pes'] for n in (15, 25)},
    'dwarf': {n: ['cabeca', 'corpo', 'maos', 'pernas', 'pes'] for n in (15, 25)},
    'priestess': {15: ['corpo', 'maos', 'pes'], 25: ['cabeca', 'corpo', 'maos', 'pes']},
    'necromancer': {n: ['corpo', 'maos', 'pes'] for n in (15, 25)},
}
# costuras em px do arquivo de sprites/armaduras, como em vestir.py
CORTES = {
    ('warrior', 15): dict(cabeca=[(60, 0), (114, 0), (114, 42), (108, 52), (106, 66), (100, 76), (88, 72), (74, 62), (68, 52), (62, 40)],
                          maos=[[(0, 118), (14, 118), (38, 134), (36, 155), (38, 170), (38, 190), (0, 190)], [(120, 140), (130, 130), (142, 118), (155, 122), (159, 135), (159, 190), (134, 190), (132, 165), (126, 152)]],
                          cintura=[(30, 180), (45, 188), (76, 186), (78, 215), (90, 222), (100, 214), (108, 188), (125, 186), (140, 180)],
                          joelho=[(36, 222), (48, 232), (66, 222), (80, 224), (92, 222), (102, 214), (115, 228), (128, 220)]),
    ('warrior', 25): dict(escala=.98, cabeca=[(48, 0), (116, 0), (115, 45), (108, 62), (104, 78), (96, 80), (82, 76), (72, 66), (60, 56), (50, 42)],
                          maos=[[(0, 118), (12, 116), (30, 130), (38, 150), (36, 165), (40, 185), (40, 205), (0, 205)], [(118, 140), (132, 135), (142, 124), (152, 122), (159, 135), (159, 200), (134, 200), (132, 175), (124, 155)]],
                          cintura=[(30, 196), (42, 200), (56, 188), (72, 178), (80, 180), (82, 218), (94, 228), (102, 218), (108, 186), (130, 200), (145, 195)],
                          joelho=[(30, 232), (45, 240), (70, 232), (85, 232), (95, 230), (108, 228), (122, 235), (135, 228)]),
    ('dwarf', 15): dict(cabeca=[(64, 0), (132, 0), (130, 45), (128, 65), (122, 76), (112, 84), (98, 86), (84, 78), (72, 68), (66, 50)],
                        maos=[[(0, 122), (16, 118), (44, 132), (44, 150), (40, 162), (46, 175), (46, 195), (0, 195)], [(140, 140), (150, 130), (168, 118), (180, 125), (183, 190), (158, 192), (154, 170), (146, 155)]],
                        cintura=[(30, 182), (46, 188), (88, 186), (92, 198), (110, 208), (124, 196), (130, 188), (150, 186), (170, 180)],
                        joelho=[(40, 214), (60, 224), (82, 214), (92, 212), (108, 212), (122, 214), (140, 222), (156, 212)]),
    ('dwarf', 25): dict(escala=.95, cabeca=[(72, 0), (148, 0), (146, 40), (142, 62), (138, 76), (120, 84), (100, 80), (86, 66), (80, 50), (72, 30)],
                        maos=[[(0, 120), (16, 118), (50, 132), (52, 150), (44, 165), (54, 178), (50, 195), (0, 195)], [(154, 134), (174, 128), (184, 118), (196, 125), (202, 190), (168, 192), (165, 170), (158, 150)]],
                        cintura=[(40, 184), (70, 190), (98, 188), (102, 205), (120, 214), (136, 204), (140, 188), (165, 186), (185, 180)],
                        joelho=[(40, 216), (66, 224), (90, 212), (100, 212), (118, 214), (140, 222), (155, 214), (170, 218)]),
    ('mage', 15): dict(cabeca=[(60, 0), (132, 0), (136, 60), (128, 72), (112, 80), (100, 82), (84, 74), (70, 66), (60, 56)],
                       cintura=[(30, 250), (45, 260), (75, 264), (100, 266), (122, 258), (140, 254), (172, 250)]),
    ('mage', 25): dict(cabeca=[(50, 0), (120, 0), (122, 60), (112, 72), (100, 76), (86, 74), (72, 68), (56, 62), (48, 52)],
                       cintura=[(20, 245), (35, 256), (65, 260), (90, 264), (112, 260), (130, 254), (150, 245)]),
    ('rogue', 15): dict(cabeca=[(26, 0), (112, 0), (112, 40), (104, 66), (96, 74), (80, 80), (66, 74), (50, 62), (34, 48), (26, 22)],
                        maos=[[(0, 118), (18, 116), (30, 130), (30, 150), (34, 165), (30, 190), (0, 190)], [(98, 132), (110, 124), (120, 119), (129, 130), (129, 180), (112, 182), (108, 165), (102, 150)]],
                        cintura=[(20, 190), (35, 180), (55, 172), (68, 184), (78, 196), (90, 182), (105, 186), (115, 176)],
                        joelho=[(15, 222), (35, 226), (55, 218), (75, 218), (95, 222), (115, 218)]),
    ('rogue', 25): dict(casaco=True, cabeca=[(40, 0), (118, 0), (116, 62), (108, 72), (98, 74), (82, 84), (66, 74), (52, 68), (42, 56)],
                        maos=[[(0, 118), (14, 118), (36, 135), (34, 155), (38, 165), (40, 190), (0, 190)], [(116, 135), (128, 132), (138, 118), (147, 130), (147, 188), (124, 188), (120, 165), (114, 150)]],
                        cintura=[(0, 182), (50, 180), (70, 175), (90, 176), (110, 180), (147, 185)],
                        joelho=[(0, 232), (40, 225), (55, 218), (70, 222), (90, 218), (105, 215), (120, 222), (147, 232)]),
}


def medidas(px):
    """Linha do chão e meio dos pés."""
    ys, xs = np.nonzero(px[..., 3] > 128)
    f = xs[ys > ys.max() - 25]
    return ys.max(), (f.min() + f.max()) / 2


def pecas(cls, n):
    """vestir.pecas, com o encaixe no corpo do nível 1 calculado pelos pés, a escala das artes maiores e o casaco do Ladino."""
    c = CORTES[cls, n]
    px = np.array(Image.open(base.ARTES / f'sprites/armaduras/{cls}-nivel-{n:02d}.png').convert('RGBA'))
    if cls != 'mage':  # o fundo azul só fica nos vãos entre o braço e o tronco; fora deles, `limpar` furava a armadura azul
        limpo = v.limpar(px.copy())
        meio_dos_pes = medidas(px)[1]
        vao = np.zeros(px.shape[:2], bool)
        vao[110:186] = True
        vao[:, int(meio_dos_pes) - 30:int(meio_dos_pes) + 30] = False
        px = np.where(vao[..., None], limpo, px)
    f = px.shape[:2]
    cabeca, baixo = v.dentro(f, c['cabeca']), v.abaixo(f, c['cintura'])
    maos = np.zeros(f, bool)
    for p in c.get('maos', []):
        maos |= v.dentro(f, p)
    pe = v.abaixo(f, c['joelho']) if 'joelho' in c else baixo
    masc = dict(cabeca=cabeca, maos=maos & ~cabeca, corpo=~baixo & ~maos & ~ndimage.binary_erosion(cabeca, iterations=2), pernas=baixo & ~pe & ~maos, pes=pe & ~maos)
    if c.get('casaco'):  # a aba vermelha e dourada desce por cima das pernas e das botas: é do tronco
        r, g, b = (px[..., i].astype(int) for i in range(3))
        alto = np.arange(f[0])[:, None] < 222
        aba = (((r > 55) & (r - g > 25) & alto) | ((r > 140) & (r - b > 60))) & baixo & (px[..., 3] > 0)
        aba |= ndimage.binary_dilation(aba, iterations=2) & baixo & (px[..., :3].max(-1) < 60) & alto
        masc['corpo'] = masc['corpo'] | aba
        masc['pernas'], masc['pes'] = masc['pernas'] & ~aba, masc['pes'] & ~aba
    um = np.asarray(Image.open(base.ARTES / f'sprites/armaduras/{cls}-nivel-01.png').convert('RGBA'))
    k = c.get('escala', 1)
    (chao1, meio1), (chao, meio) = medidas(um), medidas(px)
    onde = (v.X0 + round(meio1 - meio * k), v.Y0 + round(chao1 - chao * k))
    out = {}
    for lugar, m in masc.items():
        q = px.copy()
        q[~m] = 0
        g, num = ndimage.label(q[..., 3] > 0)
        for i, t in enumerate(ndimage.sum(q[..., 3] > 0, g, range(1, num + 1)), 1):
            if t < 30:
                q[g == i] = 0
        im = Image.fromarray(q)
        if k != 1:
            im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        folha = Image.new('RGBA', (v.W, v.H))
        folha.paste(im, onde)
        out[lugar] = folha
    return out


def capuz_15():
    """A arte grande do Ladino 15 veio sem capuz (rosto de elfa): a cabeça sai da pose parada, no tamanho da do 10."""
    p = base.peca('rogue', 'cabeca', 15)  # a recém-recortada ou, sem ela, a do jogo
    x, y = base.pes_js(2)
    p = p.crop((x - 80, y - 240, x + 80, y))
    p = p.crop(p.getbbox())
    alvo = Image.open(VELHO / 'rogue-cabeca-10.webp').convert('RGBA').getbbox()
    k = (alvo[3] - alvo[1]) / p.height
    p = p.resize((round(p.width * k), round(p.height * k)), Image.LANCZOS)
    folha = Image.new('RGBA', (v.W, v.H))
    folha.paste(p, ((alvo[0] + alvo[2] - p.width) // 2, alvo[3] - p.height))
    return folha


def sem_fiapo(im):
    """O mesmo que `manequim` faz no ícone: fora os fios de contorno da peça vizinha."""
    px = np.array(im)
    grosso = ndimage.binary_dilation(ndimage.binary_opening(px[..., 3] > 12, iterations=2), iterations=3)
    px[~grosso] = 0
    g, q = ndimage.label(px[..., 3] > 12)
    px[(np.bincount(g.ravel(), minlength=q + 1)[g] < 60) & (g > 0)] = 0
    return Image.fromarray(px)


def calca_do_10(nova):
    """O casaco 25 do Ladino esconde a calça: a do boneco é a do 10 na cor dela, como nas peças da luta."""
    velha = np.array(Image.open(VELHO / 'rogue-pernas-10.webp').convert('RGBA')).astype(float)
    n = np.array(nova).astype(float)
    pano = (n[..., 3] > 240) & (np.ptp(n[..., :3], axis=-1) < 25) & (n[..., :3].max(-1) > 40) & (n[..., :3].max(-1) < 110)
    tom = np.median(n[..., :3][pano], axis=0)
    luz = velha[..., :3].mean(-1)
    luz = luz / np.median(luz[velha[..., 3] > 240])
    velha[..., :3] = np.clip(tom * np.clip(luz, 0.4, 1.6)[..., None], 0, 255)
    return Image.fromarray(velha.astype('uint8'))


def bota_do_10(nova):
    """Entre as botas do Ladino 25 vem o forro do casaco: a bota do boneco é a do 10 na cor dela, e a sobra vai para o tronco."""
    velha = np.array(Image.open(VELHO / 'rogue-pes-10.webp').convert('RGBA')).astype(float)
    n = np.array(nova)
    baixo = (n[..., 3] > 240) & (np.arange(n.shape[0])[:, None] > v.H - 30) & (n[..., :3].max(-1) > 50)
    tom = np.median(n[..., :3][baixo], axis=0)
    luz = velha[..., :3].mean(-1)
    luz = luz / np.median(luz[velha[..., 3] > 240])
    velha[..., :3] = np.clip(tom * np.clip(luz, 0.4, 1.6)[..., None], 0, 255)
    sobra = n.copy()
    sobra[velha[..., 3] > 128] = 0
    return Image.fromarray(velha.astype('uint8')), Image.fromarray(sobra)


def guardar(cls, nome, n, im, icone=None):
    im.save(D / f'{cls}-{nome}-{n}.webp', quality=90, method=6)
    v.juntar(icone or im).save(D / f'icone-{cls}-{nome}-{n}.webp', quality=90, method=6)


def das_armaduras():
    for cls, n in CORTES:
        p = pecas(cls, n)
        if (cls, n) == ('rogue', 15):
            p['cabeca'] = capuz_15()
        limpo = {}
        if (cls, n) == ('rogue', 25):
            limpo['corpo'] = p['corpo']
            p['pernas'] = calca_do_10(p['pernas'])
            p['pes'], sobra = bota_do_10(p['pes'])
            p['corpo'] = Image.alpha_composite(sobra, p['corpo'])
        for nome in ITENS[cls][n]:
            guardar(cls, nome, n, p[nome], sem_fiapo(limpo.get(nome, p[nome])))
        if 'pernas' in ITENS[cls][n]:  # o mesmo forro de vestir.tudo
            fundo = Image.new('RGBA', (v.W, v.H))
            for dy in (-10, -5, 9, 9, 4):
                fundo = Image.alpha_composite(fundo, v.mover(v.miolo(p['pernas']), dy))
            fundo.save(D / f'{cls}-forro-pernas-{n}.webp', quality=90, method=6)


def da_pose(cls, pose=2, alto=272):
    """recortar_roupas.manequim, para 15 e 25, gravando aqui."""
    antes = rr.K, rr.TAM, rr.BARRA
    rr.K = alto / rr.ALTO[cls]
    rr.TAM, rr.BARRA = (round(rr.FOLHA[0] * rr.K), round(rr.FOLHA[1] * rr.K)), round(rr.BARRA * rr.K / antes[0])
    rot = rr.partes(cls)
    x, y = (round(a * rr.K) for a in rr.lugar(pose))
    caixa = (x - v.W // 2, y - v.H + 6, x - v.W // 2 + v.W, y + 6)
    for n in (15, 25):
        img = Image.open(base.ARTES / f'artes/roupas/pronta-{cls}-{n}.jpeg').convert('RGB').resize(rr.TAM, Image.LANCZOS)
        cor, alfa = base.chroma_magenta(np.asarray(img).astype(float))
        for nome in ITENS[cls][n]:
            m, tom = rr.mascara(cls, base.NUM[nome], 10 if cls == 'necromancer' else n, rot, cor)
            px = np.dstack([tom, alfa * m * 255]).clip(0, 255).astype('uint8')[caixa[1]:caixa[3], caixa[0]:caixa[2]].copy()
            g, q = ndimage.label(px[..., 3] > 12)
            px[(np.bincount(g.ravel(), minlength=q + 1)[g] < 60) | (g == 0)] = 0
            grosso = ndimage.binary_dilation(ndimage.binary_opening(px[..., 3] > 12, iterations=2), iterations=3)
            solta = px.copy()
            solta[~grosso] = 0
            guardar(cls, nome, n, Image.fromarray(px), Image.fromarray(solta))
    rr.K, rr.TAM, rr.BARRA = antes


# ---- prévias ----
def abrir(nome):
    for p in (D, VELHO):
        if (p / f'{nome}.webp').exists():
            return Image.open(p / f'{nome}.webp').convert('RGBA')


def previa_icones():
    lugares = ['cabeca', 'corpo', 'maos', 'pernas', 'pes']
    C, cols = 110, (5, 10, 15, 25)
    o = Image.new('RGB', (60 + len(lugares) * (len(cols) * C + 16), len(ITENS) * (C + 22)), (48, 44, 58))
    d = ImageDraw.Draw(o)
    for j, cls in enumerate(ITENS):
        top = j * (C + 22)
        d.text((2, top + 4), cls[:9], fill=(255, 255, 255))
        for i, lugar in enumerate(lugares):
            x0 = 60 + i * (len(cols) * C + 16)
            for k, n in enumerate(cols):
                d.text((x0 + k * C + 4, top + 4), f'{lugar} {n}', fill=(190, 190, 200))
                d.rectangle([x0 + k * C + 1, top + 18, x0 + k * C + C - 2, top + 18 + C - 2], outline=(110, 100, 120))
                im = abrir(f'icone-{cls}-{lugar}-{n}')
                if im:
                    s = min(96 / im.width, 92 / im.height)  # como na casa da mochila: cabe na moldura
                    im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
                    o.paste(im, (x0 + k * C + (C - im.width) // 2, top + 18 + (C - im.height) // 2), im)
    o.save(base.PREVIAS / 'previa-icones.jpg', quality=90)


def previa_bonecos():
    """A montagem de pecas.js: forro-pernas, forro-corpo, pes, pernas, corpo, maos, cabeca. Sem a arma."""
    mist = [('10', {}), ('15', {}), ('25', {}), ('mistura A', dict(cabeca=25, corpo=1, maos=15, pernas=25, pes=15)),
            ('mistura B', dict(cabeca=1, corpo=25, maos=5, pernas=10, pes=25)), ('mistura C', dict(cabeca=15, corpo=15, maos=1, pernas=1, pes=1))]
    o = Image.new('RGB', (len(mist) * v.W, len(ITENS) * v.H), (48, 44, 58))
    d = ImageDraw.Draw(o)
    for j, cls in enumerate(ITENS):
        for i, (rotulo, usa) in enumerate(mist):
            f = Image.new('RGBA', (v.W, v.H))
            for camada in v.ORDEM:
                lugar = camada.removeprefix('forro-')
                n = 1 if camada == 'forro-corpo' else (usa.get(lugar, 1) if usa else int(rotulo))
                im = abrir(f'{cls}-{camada}-{n}') or (abrir(f'{cls}-{camada}-1') if not camada.startswith('forro') else None)
                if im:
                    f.alpha_composite(im)
            o.paste(f, (i * v.W, j * v.H), f)
            d.text((i * v.W + 4, j * v.H + 2), f'{cls[:6]} {rotulo}', fill=(255, 255, 255))
    o.save(base.PREVIAS / 'previa-bonecos.jpg', quality=90)


if __name__ == '__main__':
    a = base.argumentos(__doc__).parse_args()
    base.configurar(a.artes, a.saida, a.previas)
    D = a.saida.resolve() / 'jogo/img/vestir'
    D.mkdir(parents=True, exist_ok=True)
    das_armaduras()
    for cls in ('priestess', 'necromancer'):
        da_pose(cls)
    if base.PREVIAS:
        previa_icones()
        previa_bonecos()
    feitos = [D / f'{p}{cls}-{nome}-{n}.webp' for cls in ITENS for n in ITENS[cls] for nome in ITENS[cls][n] for p in ('', 'icone-')]
    feitos += D.glob('*-forro-pernas-[12]5.webp')
    print(len(feitos), 'arquivos,', sum(f.stat().st_size for f in feitos) // 1024, 'KB')
