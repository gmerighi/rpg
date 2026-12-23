"""Corta as folhas de poses vestidas (artes/roupas/pronta-*.jpeg) em peças soltas, para o jogo montar o herói com o que ele equipou.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_roupas.py [classe]

`partes-<classe>.jpeg` é a mesma folha pintada em cores chapadas, uma por parte do corpo. As poses caem no mesmo pixel em todas as folhas,
então um mapa só serve para os três conjuntos. Sai em jogo/img/vestido/<classe>-<lugar>-<conjunto>.webp, com as 13 poses de folha_roupas.py.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
SO = sys.argv[1:]
sys.argv = [sys.argv[0], str(Path(__file__).resolve().parent.parent)]  # recortar.py lê a raiz daqui
from folha_roupas import CELULA, FOLHA, lugar  # noqa: E402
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
}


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


def cortar(cls):
    rot = partes(cls)
    for n in (1, 5, 10):
        lugares = [c for c, nome in NOMES.items() if n in CONJUNTOS[cls].get(nome, [])]
        img = Image.open(R / f'artes/roupas/pronta-{cls}-{n}.jpeg').convert('RGB').resize(TAM, Image.LANCZOS)
        cor, alfa = chroma_magenta(np.asarray(img).astype(float))
        grupos, q = ndimage.label(alfa > 0.05)  # poeira do fundo
        areas = np.bincount(grupos.ravel(), minlength=q + 1)
        alfa = np.where((areas[grupos] > 40) & (grupos > 0), alfa, 0)
        for c in lugares:
            m = ndimage.binary_dilation(rot == c, iterations=1)  # 1 px por cima da vizinha, para não abrir fresta
            peca = Image.fromarray(np.dstack([cor, alfa * m * 255]).clip(0, 255).astype('uint8'))
            if cls == 'mage':  # idle-2 veio com um escudo que não é do Mago: vira o idle-1, um tico mais baixo, como quem respira
                w, h = round(CELULA[0] * K), round(CELULA[1] * K)
                a = peca.crop((0, 0, w, h - 14)).resize((w, h - 17), Image.LANCZOS)
                peca.paste((0, 0, 0, 0), (w, 0, w * 2, h))
                peca.paste(a, (w, 3))
            sai = R / f'jogo/img/vestido/{cls}-{NOMES[c]}-{n}.webp'
            peca.save(sai, quality=86, method=4)
            print(sai.name, sai.stat().st_size // 1024, 'KB')


if __name__ == '__main__':
    (R / 'jogo/img/vestido').mkdir(exist_ok=True)
    for cls in SO or CONJUNTOS:
        cortar(cls)
