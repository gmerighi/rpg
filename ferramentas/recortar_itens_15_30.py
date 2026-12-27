"""Ícones e peças de mão dos itens 15 a 30: escudos, amuletos, fivelas, cetros e lanternas.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_itens_15_30.py
     [--artes <raiz com artes/>] [--saida <raiz de gravação>]

Sai em jogo/img/itens e jogo/img/vestido. As camadas do herói e as poses são lidas do jogo.
"""
import argparse
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

R = Path(__file__).resolve().parent.parent
args = argparse.ArgumentParser(description=__doc__.split('\n')[0])
args.add_argument('--artes', type=Path, default=R, help='raiz que tem artes/')
args.add_argument('--saida', type=Path, default=R, help='raiz onde gravar jogo/img')
args = args.parse_args()
ARTES, OUT = args.artes.resolve(), args.saida.resolve()
ITENS, VEST = OUT / 'jogo/img/itens', OUT / 'jogo/img/vestido'
ITENS.mkdir(parents=True, exist_ok=True)
VEST.mkdir(parents=True, exist_ok=True)
sys.argv = [sys.argv[0], str(R)]  # recortar.py lê a raiz daqui
sys.path.insert(0, str(Path(__file__).resolve().parent))
import arma_vestida as av  # noqa: E402
import recortar_roupas  # noqa: E402
import recortar_lanternas as rl  # noqa: E402
import segunda_mao_vestida as smh  # noqa: E402
from recortar import chroma_magenta  # noqa: E402
from recortar_segunda_mao import guardar, sem_magenta  # noqa: E402

NIVEIS = (15, 20, 25, 30)


def separar(px, quantos, linhas=1):
    """Os `quantos` maiores desenhos, em ordem de linha e da esquerda para a direita (pelo contorno: cetro passa da coluna)."""
    g, n = ndimage.label(px[..., 3] > 24, np.ones((3, 3)))
    areas = np.bincount(g.ravel())
    areas[0] = 0
    maiores = np.argsort(areas)[::-1][:quantos]
    assert areas[maiores].min() > 20000, 'desenhos grudados ou faltando'
    print('  maior sobra fora dos itens:', int(np.sort(areas)[::-1][quantos]) if n > quantos else 0, 'px')
    meios = ndimage.center_of_mass(g > 0, g, maiores)
    ordem = sorted(range(quantos), key=lambda i: (int(meios[i][0] // (px.shape[0] / linhas)), meios[i][1]))
    out = []
    for i in ordem:
        so = px.copy()
        so[~ndimage.binary_dilation(g == maiores[i], iterations=2)] = 0
        out.append(so)
    return out


def abrir_arte(nome):
    return Image.open(ARTES / f'artes/{nome}.jpeg').convert('RGB')


def com_clarao(nome):
    """O mesmo corte de recortar_cetros.py e recortar_lanternas.py."""
    cor, alfa = chroma_magenta(np.asarray(abrir_arte(nome)).astype(float))
    alfa = np.clip((alfa - 0.55) / 0.35, 0, 1)
    return np.dstack([cor, alfa * 255]).clip(0, 255).astype('uint8')


print('escudos')
for n, so in zip(NIVEIS, separar(np.array(sem_magenta(abrir_arte('escudos-15-a-30'))), 4)):
    guardar(Image.fromarray(so), ITENS / f'arma-escudo-{n}.webp')

print('amuletos e fivelas')
NOMES = ('amuleto-5', 'amuleto-10', 'amuleto-20', 'fivela-5', 'fivela-10', 'fivela-20')
for nome, so in zip(NOMES, separar(np.array(sem_magenta(abrir_arte('amuletos-fivelas'))), 6, 2)):
    guardar(Image.fromarray(so), ITENS / f'{nome}.webp')

# ---- cetros: ícone e, com os pontos da arte (pé, ponta, colo) levados para o ícone, a peça na mão ----
print('cetros')
PONTOS = {15: ((235, 1273), (797, 245), (626, 543)), 20: ((757, 1273), (1324, 245), (1132, 584)),
          25: ((1294, 1273), (1869, 232), (1659, 616)), 30: ((1821, 1273), (2396, 232), (2191, 616))}
for n, so in zip(NIVEIS, separar(com_clarao('cetros-15-a-30'), 4)):
    im = Image.fromarray(so)
    x0, y0, x1, y1 = im.getbbox()
    im = im.crop((x0, y0, x1, y1))
    k = 250 / max(im.size)
    im.thumbnail((250, 250), Image.LANCZOS)
    im.save(ITENS / f'arma-priestess-{n}.webp', quality=90, method=6)
    p, t, colo = (((x - x0) * k, (y - y0) * k) for x, y in PONTOS[n])
    av.ITENS['priestess'][str(n)] = dict(arte=f'priestess-{n}', p=p, t=t, colo=colo, k=.34)

# ---- lanternas ----
print('lanternas')
rl.ARTE = {15: ((238, 1268), (767, 259), (812, 388)), 20: ((743, 1275), (1268, 280), (1311, 391)),
           25: ((1281, 1275), (1807, 280), (1847, 391)), 30: ((1821, 1278), (2360, 232), (2390, 394))}
PARTES = {}
for n, todo in zip(NIVEIS, separar(com_clarao('lanternas-15-a-30'), 4)):
    pe, ponta, gancho = (np.array(p, float) for p in rl.ARTE[n])
    u = (ponta - pe) / np.linalg.norm(ponta - pe)
    yy, xx = np.mgrid[0:todo.shape[0], 0:todo.shape[1]]
    lanterna = (yy > gancho[1]) & (u[0] * (yy - pe[1]) - u[1] * (xx - pe[0]) > 62)
    haste, lamp = todo.copy(), todo.copy()
    haste[lanterna] = 0
    lamp[~lanterna] = 0
    PARTES[n] = todo, haste, lamp
rl.artes = lambda: PARTES
tmp = Path(tempfile.mkdtemp())
shutil.copy(R / 'jogo/img/vestido/necromancer-arma-1.webp', tmp)
rl.R, rl.V = OUT, tmp
recortar_roupas.R = ARTES  # o mapa de partes do Necromante
rl.itens()
rl.punhos()
for n in NIVEIS:
    shutil.move(tmp / f'necromancer-punho-{n}.webp', VEST / f'necromancer-punho-{n}.webp')
shutil.rmtree(tmp)

# ---- mão: cetros e escudos ----
av.R = smh.R = OUT
origem, maos = smh.abrir('priestess', 'arma', 1), av.maos_de('priestess')
for n in NIVEIS:
    av.folha_de('priestess', str(n), origem, maos).save(VEST / f'priestess-punho-{n}.webp', quality=86, method=6, alpha_quality=90)
    print('priestess-punho', n)
for cls in ('warrior', 'dwarf', 'mage'):
    corpo, m = smh.camadas(cls)
    for n in NIVEIS:
        smh.folha_de(cls, f'escudo-{n}', corpo, m).save(VEST / f'{cls}-apoio-escudo-{n}.webp', quality=82, method=6, alpha_quality=90)
        print(cls, 'escudo', n)
