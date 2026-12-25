"""Tira os bichos do cercado da arte da vila: cada um vira um desenho com fundo transparente e o fundo fica só com a terra.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_bichos.py

Sai em jogo/img/bichos/<bicho>.webp e jogo/img/cenarios/vila.webp. Imprime o ponto dos pés de cada um, na arte em 1280x720
(o que vai em CIDADES.vila.bichos, em jogo/js/cidades.js).
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img'
# Cada bicho na arte do tamanho do mundo (1920x1080): o canto do quadro em que foi traçado e, em 1/16 de px a partir dele,
# o contorno do corpo e o da sombra.
ZOOM = 6  # o contorno é desenhado ampliado, para a borda sair lisa


def pares(t):
    return [tuple(map(int, p.split(','))) for p in t.split()]


BICHOS = {
    'ovelha-1': ((1710, 680), pares("""90,185 110,160 140,145 180,110 230,75 290,62 350,65 440,90 500,112 560,140 620,180 655,208 690,175 740,160 790,170 840,195
        860,210 920,212 948,245 935,272 885,280 875,300 880,360 908,440 912,470 880,505 845,518 800,505 780,520 785,545 750,600 725,625 720,700 740,780 735,800
        705,802 672,780 655,720 655,645 600,660 590,680 595,780 605,830 575,850 540,840 525,790 510,680 495,625 470,615 420,600 350,575 345,600 372,660 370,685
        335,692 305,670 285,600 268,540 240,525 210,545 205,580 215,640 225,680 195,698 165,690 143,650 135,560 115,500 118,440 105,410 80,360 78,300 90,280
        75,260 85,220"""), pares('0,580 110,540 300,560 500,640 700,720 820,740 850,790 800,840 600,890 480,900 300,860 60,760 0,700')),
    'galinha-1': ((1778, 660), pares("""95,300 110,265 150,215 190,205 250,228 300,232 360,215 395,180 420,120 450,88 480,80 510,105 520,175 495,215 480,240
        490,270 495,330 475,370 440,430 400,470 365,480 355,500 385,530 395,550 365,560 330,560 320,580 295,585 285,565 240,580 222,565 250,530 262,485 225,480
        180,460 140,420 120,370 125,340 100,325"""), pares('35,575 80,530 180,510 300,530 400,520 430,550 380,590 250,620 100,615')),
    'galinha-2': ((1806, 690), pares("""95,180 110,150 105,115 130,85 165,75 200,100 235,150 260,195 300,212 370,222 420,215 460,175 500,158 540,170 562,200
        545,235 510,265 505,320 480,380 440,430 400,465 385,480 385,540 370,560 340,560 335,580 305,580 295,550 285,545 255,560 205,560 200,540 225,520 240,465
        210,445 170,410 140,370 130,320 135,250 110,230 110,200"""), pares('60,480 110,460 250,480 380,510 390,560 300,590 180,580 80,560')),
    'galinha-3': ((1768, 724), pares("""95,180 110,130 140,95 170,90 200,110 235,170 265,205 320,215 400,208 430,170 465,110 500,92 540,105 570,150 578,190
        555,225 530,250 535,300 520,350 480,410 430,450 390,465 380,480 395,520 430,540 455,560 420,570 370,550 355,575 320,560 290,575 270,560 230,570 185,575
        175,550 235,530 275,515 270,480 240,460 190,410 150,340 135,280 110,260 120,220 95,200"""),
        pares('75,520 120,480 250,480 420,530 520,585 440,625 300,620 150,660 70,650 90,620 180,590 100,560')),
    'ovelha-2': ((1826, 706), pares("""75,450 95,425 140,432 150,400 125,385 140,360 165,320 200,300 260,245 320,195 380,175 440,160 490,150 540,110 620,90
        700,82 760,92 820,125 870,170 895,205 912,240 905,300 915,360 905,400 890,450 870,500 860,560 862,620 850,670 830,690 795,688 778,650 775,570 765,545
        760,590 740,590 720,560 680,575 640,590 600,610 560,625 548,660 545,700 535,780 520,825 485,832 460,810 465,740 475,670 455,640 430,660 400,665 395,700
        385,760 370,820 340,832 305,818 310,760 320,690 325,650 300,610 270,620 240,668 200,670 160,648 140,620 145,560 155,480 110,475 80,465"""),
        pares('75,790 120,740 250,700 350,690 600,620 760,590 860,620 880,690 830,720 700,800 500,850 300,900 180,905 90,860')),
}
TERRA = [(1652, 718), (1767, 656), (1896, 737), (1822, 788)]  # o chão do cercado, de onde vem a terra que cobre os buracos
COCHO = (1828, 664, 1910, 712)


def mascara(tam, canto, pontos, zoom=1):
    """O contorno como imagem do tamanho `tam`, ampliada `zoom` vezes."""
    m = Image.new('L', (tam[0] * zoom, tam[1] * zoom))
    ImageDraw.Draw(m).polygon([((canto[0] + x / 16) * zoom, (canto[1] + y / 16) * zoom) for x, y in pontos], fill=255)
    return m


def terra_para(a, buraco, limpa):
    """A terra que vai no buraco: pedaços limpos do cercado, primeiro o que cobre mais e tem o tom mais parecido com o da borda.
    Um só deslocamento raramente basta, porque o cercado é pequeno."""
    ys, xs = np.nonzero(buraco)
    by, bx = np.nonzero(ndimage.binary_dilation(buraco, iterations=3) & ~buraco & limpa)
    opcoes = []
    for dy in range(-80, 81, 3):
        for dx in range(-150, min(150, a.shape[1] - 1 - max(xs.max(), bx.max())), 3):  # sem sair da arte
            vale = limpa[ys + dy, xs + dx]
            ok = limpa[by + dy, bx + dx]
            if vale.any() and ok.any():
                opcoes.append((dx, dy, vale, (a[by[ok], bx[ok]] - a[by[ok] + dy, bx[ok] + dx]).std(axis=0).sum()))
    terra = a.copy()
    resta = np.ones(len(ys), bool)
    while resta.sum() > len(ys) / 50:
        servem = [o for o in opcoes if (o[2] & resta).any()]
        if not servem:
            break
        dx, dy, vale, _ = max(servem, key=lambda o: np.count_nonzero(o[2] & resta) / len(ys) - o[3] / 60)
        novo = vale & resta
        terra[ys[novo], xs[novo]] = a[ys[novo] + dy, xs[novo] + dx]
        resta &= ~novo
    corte = np.s_[ys.min() - 4:ys.max() + 5, xs.min() - 4:xs.max() + 5]
    if resta.any():  # as migalhas que sobram copiam o vizinho já coberto
        falta = np.zeros(a.shape[:2], bool)
        falta[ys[resta], xs[resta]] = True
        iy, ix = ndimage.distance_transform_edt(falta[corte], return_distances=False, return_indices=True)
        terra[corte] = terra[corte][iy, ix]
    # a mediana tira o pontilhado de onde os pedaços se misturam
    liso = ndimage.median_filter(terra[corte], size=(5, 5, 1))
    terra[corte] = np.where(buraco[corte][..., None], liso, terra[corte])
    return terra


def cobrir(a, buraco, limpa):
    """Cola a terra limpa dentro do buraco e acerta o tom pela borda, sem emenda nem borrão."""
    terra = terra_para(a, buraco, limpa)
    ys, xs = np.nonzero(buraco)
    corte = np.s_[ys.min() - 2:ys.max() + 3, xs.min() - 2:xs.max() + 3]
    dentro = buraco[corte]
    dif = a[corte] - terra[corte]
    acerto = np.where(dentro[..., None], 0, dif)
    for _ in range(2000):  # média dos vizinhos até a diferença da borda se espalhar por dentro
        media = sum(np.roll(acerto, s, e) for e in (0, 1) for s in (1, -1)) / 4
        acerto = np.where(dentro[..., None], media, dif)
    a[corte] = np.where(dentro[..., None], np.clip(terra[corte] + acerto, 0, 255), a[corte])


def tirar(vila):
    """Grava o desenho de cada bicho e devolve a vila sem eles."""
    (D / 'bichos').mkdir(exist_ok=True)
    vila = vila.convert('RGB')
    a = np.asarray(vila).astype(float)
    buracos = []
    for nome, (canto, corpo, sombra) in BICHOS.items():
        alfa = mascara(vila.size, canto, corpo, ZOOM).resize(vila.size, Image.LANCZOS)
        caixa = alfa.point(lambda v: 255 if v > 12 else 0).getbbox()  # sem a franja quase invisível da redução
        bicho = vila.crop(caixa).convert('RGBA')
        bicho.putalpha(alfa.crop(caixa))
        bicho.save(D / f'bichos/{nome}.webp', lossless=True, method=6)
        print(f'{nome}: pés em ({round((caixa[0] + caixa[2]) / 2 / 1.5)}, {round(caixa[3] / 1.5)})')
        fora = np.asarray(mascara(vila.size, canto, corpo)) | np.asarray(mascara(vila.size, canto, sombra))
        buracos.append(ndimage.binary_dilation(fora > 0, iterations=4))  # a folga leva o halo claro do traço
    # terra limpa: dentro do cercado, longe dos bichos e do cocho, sem traço escuro nem os grãos amarelos
    limpa = np.asarray(mascara(vila.size, (0, 0), [(x * 16, y * 16) for x, y in TERRA])) > 0
    limpa &= ~np.logical_or.reduce(buracos)
    limpa[COCHO[1]:COCHO[3], COCHO[0]:COCHO[2]] = False
    limpa &= (a @ (0.299, 0.587, 0.114) > 105) & (a[..., 0] - a[..., 2] < 125)
    for buraco in buracos:
        cobrir(a, buraco, limpa)
    return Image.fromarray(a.round().astype(np.uint8))


if __name__ == '__main__':
    arte = Image.open(R / 'artes/cidades/cidade-1-niveis-01-05-vila.jpeg').convert('RGB').resize((1920, 1080), Image.LANCZOS)
    tirar(arte).save(D / 'cenarios/vila.webp', quality=80, method=4)
