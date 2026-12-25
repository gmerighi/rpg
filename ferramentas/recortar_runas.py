"""Corta os seis elites, as cinco pedras e os seis efeitos dos golpes rúnicos das folhas de fundo magenta.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_runas.py

Sai em jogo/img/inimigos/<elite>.webp, jogo/img/itens/runa-<pedra>.webp e jogo/img/efeitos/runico-<golpe>.webp.
As poses de golpe dos elites, com os sufixos do monstro base (ex.: slime-geada-armar.webp), saem de recortar_poses_elites.py.
"""
from pathlib import Path

from PIL import Image

from recortar_npcs import cortado, sem_magenta

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img'
# na ordem da folha, linha a linha: o elite e o monstro base, que dá o tamanho
ELITES = [('slime-geada', 'green-slime'), ('goblin-tormenta', 'goblin-scout'), ('esqueleto-rubro', 'skeleton-warrior'),
          ('slime-glacial', 'blue-slime'), ('saltador-trovao', 'hopper-goblin'), ('guarda-sangrento', 'temple-guard')]
PEDRAS = ['fogo', 'raio', 'gelo', 'sangue', 'luz']
GOLPES = ['fogo', 'raio', 'gelo', 'sangue', 'luz', 'prisma']


def celulas(folha, colunas, linhas):
    im = sem_magenta(Image.open(R / 'artes' / folha))
    w, h = im.width // colunas, im.height // linhas
    return [cortado(im.crop((c * w, l * h, (c + 1) * w, (l + 1) * h))) for l in range(linhas) for c in range(colunas)]


def guardar(im, caminho):
    im.save(caminho, quality=90, method=6)
    print(caminho.name, im.size)


for (elite, base), im in zip(ELITES, celulas('elites.jpeg', 3, 2)):
    bw, bh = Image.open(D / f'inimigos/{base}.webp').size
    # o slime acompanha a largura do corpo (os cristais passam do alto); os outros, a altura do monstro base
    fator = bw / im.width if 'slime' in base else bh / im.height
    guardar(im.resize((round(im.width * fator), round(im.height * fator)), Image.LANCZOS), D / f'inimigos/{elite}.webp')
    if 'slime' in base:
        print('  altura na tela em relação ao base:', round((im.height / im.width) / (bh / bw), 2))
for pedra, im in zip(PEDRAS, celulas('runas.jpeg', 5, 1)):
    im.thumbnail((200, 200), Image.LANCZOS)
    guardar(im, D / f'itens/runa-{pedra}.webp')
for golpe, im in zip(GOLPES, celulas('golpes-runicos.jpeg', 3, 2)):
    im.thumbnail((420, 420), Image.LANCZOS)
    guardar(im, D / f'efeitos/runico-{golpe}.webp')
