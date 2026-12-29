"""Corta as folhas de poses vestidas (artes/roupas/pronta-*.jpeg) em peças soltas, para o jogo montar o herói com o que ele equipou.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_roupas.py [classe]

`partes-<classe>.jpeg` é a mesma folha pintada em cores chapadas, uma por parte do corpo. As poses caem no mesmo pixel em todas as folhas,
então um mapa só serve para os três conjuntos. Sai em jogo/img/vestido/<classe>-<lugar>-<conjunto>.webp, com as 13 poses de folha_roupas.py.
Depois de rodar, rode ferramentas/segunda_mao_vestida.py: ela tira o escudo e a adaga pintados e refaz as folhas da segunda mão.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
SO = sys.argv[1:]
sys.argv = [sys.argv[0], str(Path(__file__).resolve().parent.parent)]  # recortar.py lê a raiz daqui
from folha_roupas import ALTO, CELULA, FOLHA, lugar  # noqa: E402
from recortar import chroma_magenta  # noqa: E402

R = Path(__file__).resolve().parent.parent
K = 0.6  # tamanho da peça em relação à folha: o corpo sai com cerca de 200 px. O mesmo de vestido.js
TAM = (round(FOLHA[0] * K), round(FOLHA[1] * K))
FUNDO, CABECA, CORPO, MAOS, PERNAS, PES, ARMA = range(7)
CORES = np.array([(0, 0, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (0, 255, 255), (255, 255, 255)], float)
NOMES = {CABECA: 'cabeca', CORPO: 'corpo', MAOS: 'maos', PERNAS: 'pernas', PES: 'pes', ARMA: 'arma'}
# conjuntos com arte de cada peça, os mesmos de itens.js; o 1 é a roupa do começo. A arma sai de uma folha só.
TODOS = {'cabeca': [1], 'corpo': [1, 5, 10], 'maos': [1, 5, 10], 'pernas': [1, 5, 10], 'pes': [1, 5, 10], 'arma': [5]}
CONJUNTOS = {
    'warrior': {**TODOS, 'cabeca': [1, 5]},
    'rogue': {**TODOS, 'cabeca': [1, 5, 10]},
    'dwarf': TODOS,
    'mage': {'cabeca': [1, 5, 10], 'corpo': [1, 5, 10], 'pes': [1], 'arma': [5]},  # o manto cobre mãos e pernas
    'priestess': {'cabeca': [1, 10], 'corpo': [1, 5, 10], 'maos': [1, 5, 10], 'pes': [1, 5, 10], 'arma': [1]},  # a túnica cobre as pernas
    'necromancer': {'cabeca': [1], 'corpo': [1, 5, 10], 'maos': [1, 10], 'pes': [1, 5, 10], 'arma': [1]},  # o casaco cobre as pernas
    # sem elmo em nenhuma roupa; a espada e o escudo pintados são só a origem (os dele são os do Guerreiro)
    'paladin': {'cabeca': [1], **{l: [1, 5, 10, 15, 25] for l in ('corpo', 'maos', 'pernas', 'pes')}, 'arma': [1]},
}
BARRA = 27  # px da barra da túnica dela até o chão
# A luz dourada dela sai salmão, porque o fundo magenta vaza no brilho. Onde há luz na folha: x0, y0, x1, y1
LUZES = {'priestess': [(1325, 590, 1480, 740), (1910, 640, 2080, 800), (2425, 690, 2600, 800), (270, 1130, 350, 1230), (870, 1180, 960, 1340), (1375, 1140, 1500, 1480)],
         # o rastro de fogo dos golpes: as pontas saem rosadas pelo mesmo motivo (vale só para a camada da arma)
         'paladin': [(1611, 600, 2148, 1010), (2148, 600, 2688, 1010)]}


def dourar(cls, cor):
    for caixa in LUZES.get(cls, []):
        x0, y0, x1, y1 = (round(v * K) for v in caixa)
        c = cor[y0:y1, x0:x1]
        r, g, b = c[..., 0].copy(), c[..., 1], c[..., 2]
        m = (r > 185) & (r - b > 15)
        c[..., 1] = np.where(m, np.maximum(g, r * 0.84), g)
        c[..., 2] = np.where(m, np.minimum(b, c[..., 1] * 0.86), b)
    return cor


def partes(cls):
    """Rótulo de cada pixel da folha; o que está fora do corpo herda o da parte mais próxima."""
    px = np.asarray(Image.open(R / f'artes/roupas/partes-{cls}.jpeg').convert('RGB').resize(TAM, Image.BOX)).astype(float)
    cru = ((px[:, :, None] - CORES) ** 2).sum(-1).argmin(-1)
    rot = np.zeros_like(cru)
    for c in NOMES:  # a borda entre duas cores vira uma terceira: só vale mancha grossa. A arma pode ser fina como a corda do arco.
        m = cru == c
        rot[m if c == ARMA else ndimage.binary_opening(m, iterations=2)] = c
    if cls == 'mage':
        rot[np.isin(rot, (MAOS, PERNAS))] = CORPO
    elif cls == 'necromancer':  # o casaco cobre as pernas
        rot[rot == PERNAS] = CORPO
    elif cls == 'priestess':
        rot[rot == PERNAS] = CORPO
        for i in range(13):  # o mapa desenhou as canelas por cima da saia: bota é só o que fica abaixo da barra
            x, y = (round(v * K) for v in lugar(i))
            cel = rot[max(0, y - 160):y - BARRA, max(0, x - 161):x + 161]
            cel[cel == PES] = CORPO
    else:  # antebraço que ficou da cor do tronco, separado dele pela manga: é das mãos
        for i in range(13):
            x, y = (round(v * K) for v in lugar(i))
            cel = np.s_[max(0, y - round(CELULA[1] * K) + 14):y + 14, max(0, x - round(CELULA[0] * K / 2)):x + round(CELULA[0] * K / 2)]
            r = rot[cel]
            g, n = ndimage.label(r == CORPO)
            if n < 2:
                continue
            areas, meios = np.bincount(g.ravel())[1:], ndimage.center_of_mass(g > 0, g, range(1, n + 1))
            tronco = int(areas.argmax()) + 1
            xs = np.nonzero((g == tronco).any(0))[0]
            mangas, q = ndimage.label(r == MAOS)
            for k in range(1, n + 1):
                (cy, cx), encosta = meios[k - 1], ndimage.binary_dilation(g == k, iterations=5)
                aba = cy > meios[tronco - 1][0] and abs(cx - xs.mean()) < np.ptp(xs) * 0.3  # ponta da túnica entre as pernas
                if k == tronco or areas[k - 1] > areas.max() * 0.2 or aba or not (encosta & (mangas > 0)).any():
                    continue
                r[g == k] = MAOS
                # a manga entre o ombro e esse antebraço é do tronco
                for j in range(1, q + 1):
                    m = mangas == j
                    if (m & encosta).any() and np.nonzero(m)[0].mean() < cy and (ndimage.binary_dilation(m, iterations=5) & (g == tronco)).any():
                        r[m] = CORPO
    perto = ndimage.distance_transform_edt(rot == FUNDO, return_distances=False, return_indices=True)
    return rot[tuple(perto)]


def mascara(cls, c, n, rot, cor):
    """O que é da peça e com que cor. No Necromante não há luva no conjunto 1 nem no 5: o antebraço é a manga do casaco, e vai no corpo;
    nas mãos do 1 fica só a pele. No do 10, a braçadeira é peça à parte, e o que é metal sai da manga do sobretudo."""
    m = rot == c
    if cls != 'necromancer' or c not in (CORPO, MAOS):
        return ndimage.binary_dilation(m, iterations=1), cor  # 1 px por cima da vizinha, para não abrir fresta
    r, g, b = (cor[..., k] for k in range(3))
    if c == MAOS:
        if n == 1:
            m = m & ndimage.binary_dilation(ndimage.binary_opening((r - g > 34) & (g < 135) & (r > 60) & m, iterations=2), iterations=2)
    else:
        braco = rot == MAOS
        m = m | braco
        if n == 10:
            metal = braco & (np.ptp(cor, axis=-1) < 45) & (cor.max(-1) > 60)
            cor = np.where(metal[..., None], np.clip(cor.mean(-1, keepdims=True) / 120, 0.3, 1.4) * (48, 58, 98), cor)
    return ndimage.binary_dilation(m, iterations=1), cor


def cortar(cls):
    rot = partes(cls)
    for n in (1, 5, 10, 15, 25):
        lugares = [c for c, nome in NOMES.items() if n in CONJUNTOS[cls].get(nome, [])]
        if not lugares:
            continue
        img = Image.open(R / f'artes/roupas/pronta-{cls}-{n}.jpeg').convert('RGB').resize(TAM, Image.LANCZOS)
        cor, alfa = chroma_magenta(np.asarray(img).astype(float))
        limpa, cor = cor.copy(), dourar(cls, cor)
        grupos, q = ndimage.label(alfa > 0.05)  # poeira do fundo
        areas = np.bincount(grupos.ravel(), minlength=q + 1)
        alfa = np.where((areas[grupos] > 40) & (grupos > 0), alfa, 0)
        for c in lugares:
            m, tom = mascara(cls, c, n, rot, limpa if cls == 'paladin' and c != ARMA else cor)
            peca = Image.fromarray(np.dstack([tom, alfa * m * 255]).clip(0, 255).astype('uint8'))
            if cls == 'mage':  # idle-2 veio com um escudo que não é do Mago: vira o idle-1, um tico mais baixo, como quem respira
                w, h = round(CELULA[0] * K), round(CELULA[1] * K)
                a = peca.crop((0, 0, w, h - 14)).resize((w, h - 17), Image.LANCZOS)
                peca.paste((0, 0, 0, 0), (w, 0, w * 2, h))
                peca.paste(a, (w, 3))
            sai = R / f'jogo/img/vestido/{cls}-{NOMES[c]}-{n}.webp'
            peca.save(sai, quality=86, method=4)
            print(sai.name, sai.stat().st_size // 1024, 'KB')


def manequim(cls, pose=2, alto=272):
    """O boneco da mochila e os ícones das roupas (jogo/img/vestir), da pose parada sem arma. Para quem não tem folha em sprites/armaduras."""
    global K, TAM, BARRA
    from vestir import H, W, juntar
    antes = K, TAM, BARRA
    K = alto / ALTO[cls]
    TAM, BARRA = (round(FOLHA[0] * K), round(FOLHA[1] * K)), round(BARRA * K / antes[0])
    rot = partes(cls)
    x, y = (round(v * K) for v in lugar(pose))
    caixa = (x - W // 2, y - H + 6, x - W // 2 + W, y + 6)
    for n in (1, 5, 10, 15, 25):
        if not any(n in ns for nome, ns in CONJUNTOS[cls].items() if nome != 'arma'):
            continue
        img = Image.open(R / f'artes/roupas/pronta-{cls}-{n}.jpeg').convert('RGB').resize(TAM, Image.LANCZOS)
        cor, alfa = chroma_magenta(np.asarray(img).astype(float))
        for c, nome in NOMES.items():
            if c == ARMA or n not in CONJUNTOS[cls].get(nome, []):
                continue
            m, tom = mascara(cls, c, n, rot, cor)
            px = np.dstack([tom, alfa * m * 255]).clip(0, 255).astype('uint8')[caixa[1]:caixa[3], caixa[0]:caixa[2]].copy()
            g, q = ndimage.label(px[..., 3] > 12)
            areas = np.bincount(g.ravel(), minlength=q + 1)
            px[(areas[g] < 60) | (g == 0)] = 0
            grosso = ndimage.binary_dilation(ndimage.binary_opening(px[..., 3] > 12, iterations=2), iterations=3)
            solta = px.copy()  # no ícone, sem os fiapos do contorno da mão vizinha
            solta[~grosso] = 0
            peca = Image.fromarray(px)
            peca.save(R / f'jogo/img/vestir/{cls}-{nome}-{n}.webp', quality=90, method=6)
            if n > 1:
                juntar(Image.fromarray(solta)).save(R / f'jogo/img/vestir/icone-{cls}-{nome}-{n}.webp', quality=90, method=6)
    K, TAM, BARRA = antes


if __name__ == '__main__':
    (R / 'jogo/img/vestido').mkdir(exist_ok=True)
    for cls in SO or CONJUNTOS:
        cortar(cls)
        if cls in ('priestess', 'necromancer', 'paladin'):
            manequim(cls, pose=3 if cls == 'paladin' else 2)  # no dele, a única pose sem a espada pintada é a walk-2
