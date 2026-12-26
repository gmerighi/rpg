"""As três lanternas do Necromante, de artes/lanternas.jpeg, e a lanterna na mão dele em cada pose.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_lanternas.py
Rodar depois de ferramentas/recortar_roupas.py necromancer (dele vêm as mãos e os efeitos pintados).

Sai em jogo/img/itens/arma-necromancer-<1, 5 ou 10>.webp (mochila e loja), -mao.webp (em pé, no boneco) e
jogo/img/vestido/necromancer-punho-<1, 5 ou 10>.webp, com as 13 poses. A lanterna é recortada à parte da haste: a haste gira com a pose,
e a lanterna fica sempre pendurada no gancho.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

R = Path(__file__).resolve().parent.parent
SO = sys.argv[1:]
sys.argv = [sys.argv[0], str(R)]  # recortar.py lê a raiz daqui
sys.path.insert(0, str(Path(__file__).resolve().parent))
from recortar import chroma_magenta  # noqa: E402
from recortar_roupas import MAOS, partes  # noqa: E402
from segunda_mao_vestida import TAM, V, pes  # noqa: E402

# em px da arte: o pé e a ponta da haste, e onde a corrente prende no gancho
ARTE = {1: ((250, 1242), (767, 256), (812, 394)), 5: ((1028, 1268), (1544, 277), (1599, 388)), 10: ((1816, 1268), (2360, 240), (2384, 391))}
# em px da folha pintada vista com 2576 de largura: o pé e a ponta da haste em cada pose, e as mãos que passam por cima dela
D = 2688 / 2576 * 0.6
POSES = [((306, 438), (337, 141)), ((817, 438), (849, 141)), ((1346, 438), (1377, 141)), ((1865, 438), (1896, 141)), ((2373, 438), (2404, 141)),
         ((267, 925), (302, 626)), ((875, 719), (656, 539)), ((1208, 876), (1338, 650)), ((1647, 843), (1890, 700)), ((2172, 805), (2400, 728)),
         ((263, 1406), (297, 1109)), None, None]
PUNHOS = [[(322, 277)], [(834, 277)], [(1359, 318)], [(1878, 318)], [(2386, 312)], [(285, 762)], [(768, 632)], [(1302, 710), (1262, 765)],
          [(1838, 730), (1715, 797)], [(2362, 740), (2242, 775)], [(282, 1245)], [], []]
K, K_LANTERNA = 0.168, 0.15  # da arte para a folha: a haste com o comprimento da pintada


def artes():
    cor, alfa = chroma_magenta(np.asarray(Image.open(R / 'artes/lanternas.jpeg').convert('RGB')).astype(float))
    alfa = np.clip((alfa - 0.55) / 0.35, 0, 1)
    px = np.dstack([cor, alfa * 255]).clip(0, 255).astype('uint8')
    largura = px.shape[1] // 3
    yy, xx = np.mgrid[0:px.shape[0], 0:px.shape[1]]
    out = {}
    for i, n in enumerate((1, 5, 10)):
        todo = px.copy()
        todo[(xx < i * largura) | (xx >= (i + 1) * largura)] = 0
        g, _ = ndimage.label(todo[..., 3] > 12)
        areas = np.bincount(g.ravel())
        areas[0] = 0
        todo[areas[g] < 400] = 0
        pe, ponta, gancho = (np.array(p, float) for p in ARTE[n])
        u = (ponta - pe) / np.linalg.norm(ponta - pe)
        longe = u[0] * (yy - pe[1]) - u[1] * (xx - pe[0])  # distância à direita da haste
        lanterna = (yy > gancho[1]) & (longe > 62)
        haste = todo.copy()
        haste[lanterna] = 0
        lamp = todo.copy()
        lamp[~lanterna] = 0
        out[n] = todo, haste, lamp
    return out


def haste_em(haste, n, de, para, lado=1, k=K):
    """A haste da arte com o pé em `de` e apontada para `para`, na folha; devolve a imagem e onde fica o gancho. `lado` -1 espelha."""
    pe, ponta, gancho = (np.array(p, float) for p in ARTE[n])
    u = (ponta - pe) / np.linalg.norm(ponta - pe)
    w = np.subtract(para, de) / np.linalg.norm(np.subtract(para, de))
    m = (np.outer(w, u) + np.outer((-w[1], w[0]), (-u[1], u[0])) * lado) * k
    inv = np.linalg.inv(m * 4)
    c = pe - inv @ (np.array(de) * 4)
    im = Image.fromarray(haste).convert('RGBa').transform((TAM[0] * 4, TAM[1] * 4), Image.AFFINE, (inv[0, 0], inv[0, 1], c[0], inv[1, 0], inv[1, 1], c[1]), Image.BICUBIC)
    return im.resize(TAM, Image.LANCZOS).convert('RGBA'), np.array(de) + m @ (gancho - pe)


def pendurar(folha, lamp, n, em, k=K_LANTERNA):
    gx, gy = ARTE[n][2]
    im = Image.fromarray(lamp)
    x0, y0, x1, y1 = im.getbbox()
    peca = im.crop((x0, y0, x1, y1)).convert('RGBa').resize((round((x1 - x0) * k), round((y1 - y0) * k)), Image.LANCZOS).convert('RGBA')
    tela = Image.new('RGBA', folha.size)
    tela.paste(peca, (round(em[0] - (gx - x0) * k), round(em[1] + (y0 - gy) * k - 1)))
    folha.alpha_composite(tela)


def itens():
    for n, (todo, haste, lamp) in artes().items():
        im = Image.fromarray(todo)
        im = im.crop(im.getbbox())
        im.thumbnail((250, 250), Image.LANCZOS)
        im.save(R / f'jogo/img/itens/arma-necromancer-{n}.webp', quality=90, method=6)
        pe, gancho = (600, 800), None
        em_pe, gancho = haste_em(haste, n, pe, (600, 500), k=0.24)
        pendurar(em_pe, lamp, n, gancho, k=0.24)
        em_pe = em_pe.crop(em_pe.getbbox())
        em_pe.save(R / f'jogo/img/itens/arma-necromancer-{n}-mao.webp', quality=90, method=6)
        print('item', n, im.size, em_pe.size)


def punhos():
    rot = partes('necromancer')
    pintada = np.array(Image.open(V / 'necromancer-arma-1.webp').convert('RGBA'))
    r, g, b = (pintada[..., k].astype(int) for k in range(3))
    brilho = (b > 195) & (g > 165) & (b > r + 20)  # a chama azul dos golpes
    yy, xx = np.mgrid[0:TAM[1], 0:TAM[0]]
    for n, (_, haste, lamp) in artes().items():
        folha = Image.new('RGBA', TAM)
        for i, pose in enumerate(POSES):
            x, y = pes(i)
            cel = (abs(xx - x) < 162) & (yy > y - 281) & (yy <= y + 20)
            efeito = pintada.copy()
            efeito[~cel] = 0
            if i in (7, 8, 9):
                efeito[~brilho] = 0
                if i == 8:  # o clarão envolvia a lanterna pintada, que saiu: fecha o buraco
                    buraco = ndimage.binary_fill_holes(ndimage.binary_closing((efeito[..., 3] > 60), iterations=6)) & (efeito[..., 3] <= 60) & cel
                    efeito[buraco] = (214, 244, 255, 255)
            elif i < 11:
                efeito[:] = 0
            quadro = Image.fromarray(efeito)
            if pose:
                de, para = (np.array(p) * D for p in pose)
                h, gancho = haste_em(haste, n, de, para, lado=-1 if para[0] < de[0] else 1)
                pendurar(h, lamp, n, gancho)
                h = np.array(h)
                for p in PUNHOS[i]:
                    px, py = np.array(p) * D
                    h[(rot == MAOS) & ((xx - px) ** 2 + (yy - py) ** 2 < 10 ** 2)] = 0
                h[~cel] = 0
                quadro.alpha_composite(Image.fromarray(h))
            folha.alpha_composite(quadro)
        sai = V / f'necromancer-punho-{n}.webp'
        folha.save(sai, quality=86, method=6, alpha_quality=90)
        print(sai.name, sai.stat().st_size // 1024, 'KB')


if __name__ == '__main__':
    itens()
    punhos()
