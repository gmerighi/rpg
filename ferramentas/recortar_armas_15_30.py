"""Armas 15 a 30 de Guerreiro, Mago, Ladino e Anão: ícone e peça na mão.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_armas_15_30.py
     [--artes <raiz com artes/>] [--saida <raiz de gravação>]

Recorta de novo a folha original (artes/) pelo contorno escuro de cada arma (contornos_armas.py): o halo e a grade ficam do lado de fora.
Sai em jogo/img/itens e jogo/img/vestido. As camadas do herói são lidas do jogo.
"""
import argparse
import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from contornos_armas import CORDA, FORMA  # noqa: E402

args = argparse.ArgumentParser(description=__doc__.split('\n')[0])
args.add_argument('--artes', type=Path, default=R, help='raiz que tem artes/')
args.add_argument('--saida', type=Path, default=R, help='raiz onde gravar jogo/img')
args = args.parse_args()
ARTES, OUT = args.artes.resolve(), args.saida.resolve()
ITENS, VEST = OUT / 'jogo/img/itens', OUT / 'jogo/img/vestido'
CLASSES, NIVEIS = ('warrior', 'mage', 'rogue', 'dwarf'), (15, 20, 25, 30)
XS = (1306, 1638, 1970, 2301, 2635)
YS = (264, 564, 864, 1163, 1461)
FOLHA = Image.open(ARTES / 'artes/armas-progressao-nivel-1-a-30.jpeg').convert('RGB')


def celula(cls, n):
    """A célula da folha ampliada 4x, a medida em que os contornos foram traçados."""
    r, c = CLASSES.index(cls), NIVEIS.index(n)
    cel = FOLHA.crop((XS[c] + 7, YS[r] + 7, XS[c + 1] - 7, YS[r + 1] - 7))
    return cel.resize((cel.width * 4, cel.height * 4), Image.BICUBIC)


def recortar(cls, n):
    """Só o que está dentro do contorno escuro: halo, grade, faísca e nome ficam de fora."""
    if (cls, n) in NOVA:
        return recortar_nova(NOVA[cls, n])
    cel = celula(cls, n)
    m = Image.new('L', cel.size)
    d = ImageDraw.Draw(m)
    for forma in FORMA[cls, n]:
        # '-' fura um vão, '!' devolve o que o vão levou junto
        d.polygon(forma[1], fill={'-': 0, '!': 255}[forma[0]]) if isinstance(forma[0], str) else d.polygon(forma, fill=255)
    if (cls, n) in CORDA:
        d.line(CORDA[cls, n], fill=255, width=13)
    m = m.filter(ImageFilter.GaussianBlur(1.6))
    im = cel.convert('RGBA')
    im.putalpha(m)
    caixa = m.point(lambda a: 255 if a > 24 else 0).getbbox()
    return im.crop(caixa), caixa


def recortar_nova(nome):
    """Arte solta em fundo magenta: corte por cor, só perto do fundo forte, para não comer o violeta do cristal."""
    from scipy import ndimage
    from recortar_segunda_mao import sem_magenta
    arte = Image.open(ARTES / f'artes/{nome}.jpeg').convert('RGB')
    rgb, px = np.asarray(arte), np.array(sem_magenta(arte))
    excesso = np.minimum(rgb[..., 0], rgb[..., 2]).astype(int) - rgb[..., 1]
    longe = ~ndimage.binary_dilation(excesso >= 170, iterations=8)
    px[longe, :3], px[longe, 3] = rgb[longe], 255
    im = Image.fromarray(px, 'RGBA')
    caixa = im.getchannel('A').point(lambda a: 255 if a > 24 else 0).getbbox()
    return im.crop(caixa), caixa


NOVA = {('mage', 25): 'arma-mage-25'}  # artes refeitas, que já vêm em fundo magenta


# pontos da arte para o encaixe na mão (os mesmos papéis de ITENS em arma_vestida.py), na medida dos contornos
PONTOS = {
    ('warrior', 15): dict(p=(130, 1085), t=(1121, 71)), ('warrior', 20): dict(p=(130, 1085), t=(1121, 71)),
    ('warrior', 25): dict(p=(130, 1070), t=(1127, 72)), ('warrior', 30): dict(p=(135, 1090), t=(1118, 72)),
    ('dwarf', 15): dict(p=(225, 1020), colo=(665, 560), t=(805, 415)), ('dwarf', 20): dict(p=(215, 1020), colo=(675, 550), t=(810, 408)),
    ('dwarf', 25): dict(p=(215, 1010), colo=(665, 540), t=(800, 400)), ('dwarf', 30): dict(p=(200, 1045), colo=(660, 555), t=(800, 415)),
    ('mage', 15): dict(p=(170, 1060), colo=(690, 520), t=(1070, 135)), ('mage', 20): dict(p=(135, 1090), colo=(690, 515), t=(1070, 140)),
    ('mage', 25): dict(p=(740, 1365), colo=(1378, 700), t=(1866, 188)), ('mage', 30): dict(p=(135, 1090), colo=(690, 525), t=(1075, 120)),
    ('rogue', 15): dict(a=(1075, 105), b=(140, 1100), g=(690, 672), meio=(915, 385)),
    ('rogue', 20): dict(a=(1095, 105), b=(135, 1095), g=(690, 665), meio=(930, 370)),
    ('rogue', 25): dict(a=(1158, 105), b=(190, 1088), g=(572, 520), meio=(850, 305)),
    ('rogue', 30): dict(a=(1140, 108), b=(190, 1085), g=(565, 515), meio=(850, 305)),
}
ESCALA = {'dwarf': .40, 'mage': .34}  # da arte para a folha, na cabeça da arma


def icones():
    """Grava os ícones e devolve os pontos já na medida de cada um."""
    ITENS.mkdir(parents=True, exist_ok=True)
    pontos = {}
    for cls in CLASSES:
        for n in NIVEIS:
            im, (x0, y0, _, _) = recortar(cls, n)
            k = 250 / max(im.size)
            im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS).save(ITENS / f'arma-{cls}-{n}.webp', quality=90, method=6)
            vai = lambda p: ((p[0] - x0) * k, (p[1] - y0) * k)
            it = {nome: vai(p) for nome, p in PONTOS[cls, n].items()}
            if cls in ESCALA:
                it['k'] = ESCALA[cls]
            if (cls, n) in CORDA:
                it['corda'] = tuple(vai(p) for p in CORDA[cls, n])
            pontos[cls, n] = dict(arte=f'{cls}-{n}', **it)
    return pontos


def limpar_toco(folha, ref):
    """Pose 9 do Ladino: sobra acima da flecha um toco do arco pintado.
    É o que sai igual na folha do arco 10 montada sem limpeza (`ref`) e nesta: onde o arco novo passa por cima, a cor muda e fica."""
    from scipy import ndimage
    im = np.array(Image.open(folha).convert('RGBA'))
    x, y = round((4 * 537 + 268) * .6), round((504 + 480) * .6) + 2  # pés da pose 9
    j = np.s_[y - 185 + 29:y - 185 + 42, x + 5 + 32:x + 5 + 50]
    igual = (np.abs(im[j].astype(int) - ref[j]).max(axis=-1) < 40) & (ref[j][..., 3] > 0)
    igual = ndimage.binary_dilation(ndimage.binary_opening(igual), iterations=1)
    im[j][igual] = 0
    Image.fromarray(im).save(folha, quality=86, method=6, alpha_quality=90)


def maos(pontos):
    """As 13 poses com cada arma, pelo mesmo código de ferramentas/arma_vestida.py."""
    sys.argv = [sys.argv[0], str(R)]  # recortar.py lê a raiz daqui
    import arma_vestida as av
    VEST.mkdir(parents=True, exist_ok=True)
    # a referência do toco: o arco 10 montado agora, com a mesma compressão das folhas (a do jogo já está sem o toco)
    b = io.BytesIO()
    av.folha_de('rogue', '10', av.abrir('rogue', 'arma', av.PINTADA['rogue']), av.maos_de('rogue')).save(b, 'WEBP', quality=86, method=6, alpha_quality=90)
    ref = np.asarray(Image.open(b).convert('RGBA')).astype(int)
    av.R, av.V = OUT, VEST  # arte e saída na pasta de preparo; as camadas do herói continuam lidas do jogo
    for (cls, n), it in pontos.items():
        av.ITENS[cls][str(n)] = it
        origem = av.abrir(cls, 'arma', av.PINTADA[cls])
        sai = VEST / f'{cls}-punho-{n}.webp'
        av.folha_de(cls, str(n), origem, av.maos_de(cls)).save(sai, quality=86, method=6, alpha_quality=90)
        if cls == 'mage':
            av.limpar_golpe(str(n))
        if cls == 'rogue':
            limpar_toco(sai, ref)
        print(sai.name, sai.stat().st_size // 1024, 'KB')


if __name__ == '__main__':
    maos(icones())
