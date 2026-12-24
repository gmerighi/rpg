"""Armas da segunda mão e de duas mãos (0.6.0): recorta a folha do Gemini (grade 2x5 em fundo magenta).
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_segunda_mao.py [--folha <arquivo>] [--saida <pasta>]
     uv run --with pillow --with numpy --with scipy python ferramentas/recortar_segunda_mao.py --provisorias [--saida <pasta>]

Sai em jogo/img/itens/arma-<nome>.webp, com o maior lado no tamanho das outras armas. A ordem é a de artes/prompts-gemini.md.
`--provisorias` desenha imagens simples com os mesmos nomes, só para o jogo funcionar até a folha chegar. NÃO publicar com elas.
Ele não sobrescreve arquivo que já existe.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import center_of_mass, label

R = Path(__file__).resolve().parent.parent
NOMES = ('escudo-5', 'escudo-10', 'adaga-1', 'adaga-5', 'warrior-duas',
         'varinha-1', 'varinha-5', 'orbe', 'livro', 'dwarf-duas')
LADO = 250  # maior lado, em px


def sem_magenta(im):
    """Só o magenta forte sai: o livro é roxo, e o corte de recortar_npcs.py o deixaria transparente."""
    px = np.asarray(im.convert('RGB')).astype(float)
    excesso = np.clip(np.minimum(px[..., 0], px[..., 2]) - px[..., 1], 0, None)
    alfa = np.clip((170 - excesso) / (170 - 90), 0, 1)
    # o rosa que sobra na beirada, junto do fundo, é tirado da cor
    cheio = Image.fromarray((alfa >= 1).astype(np.uint8) * 255).filter(ImageFilter.MinFilter(5))
    sobra = np.where(np.asarray(cheio) == 0, excesso, 0)
    px[..., 0] -= sobra
    px[..., 2] -= sobra
    return Image.fromarray(np.dstack([px.clip(0, 255), alfa * 255]).astype(np.uint8), 'RGBA')


def guardar(im, destino):
    im = im.crop(im.getchannel('A').point(lambda a: 255 if a > 24 else 0).getbbox())
    k = LADO / max(im.size)
    im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS).save(destino, quality=90, method=4)
    print(destino.name)


def recortar(folha, saida):
    """Separa pelo contorno, e não pela grade: no Gemini, cabo comprido passa para a célula vizinha."""
    im = sem_magenta(Image.open(folha))
    px = np.asarray(im)
    grupos, n = label(px[..., 3] > 24, np.ones((3, 3)))
    tamanho = np.bincount(grupos.ravel())
    dono = {}  # célula -> grupos cujo centro cai nela; sujeira de poucos pontos fica de fora
    for g, (y, x) in enumerate(center_of_mass(grupos > 0, grupos, range(1, n + 1)), 1):
        if tamanho[g] >= 60:
            dono.setdefault(int(y // (im.height / 2)) * 5 + int(x // (im.width / 5)), []).append(g)
    for i, nome in enumerate(NOMES):
        if i not in dono:
            raise SystemExit(f'célula vazia: {nome}')
        so = px.copy()
        so[..., 3] *= np.isin(grupos, dono[i])
        guardar(Image.fromarray(so, 'RGBA'), saida / f'arma-{nome}.webp')


# ---- provisórias: formas lisas com contorno escuro; as de haste saem na diagonal, como a arte das armas ----
ESCURO, ACO, COURO, MADEIRA, OURO, AZUL, ROXO, PEDRA = (20, 11, 14), (190, 200, 212), (112, 70, 40), (138, 88, 48), (226, 172, 74), (80, 160, 240), (112, 70, 160), (130, 122, 120)


def haste(d, *partes):
    """Cada parte: (início, fim, meia largura, cor), ao longo da diagonal de uma tela de 500 (0 = cabo, 1 = ponta)."""
    ponto = lambda t: np.array([60 + 380 * t, 440 - 380 * t])
    lado = np.array([1, 1]) / np.sqrt(2)
    for a, b, meia, cor in partes:
        q = [ponto(a) + lado * meia, ponto(b) + lado * meia, ponto(b) - lado * meia, ponto(a) - lado * meia]
        d.polygon([tuple(p) for p in q], fill=cor, outline=ESCURO, width=9)


def escudo(d, grande):
    m = 1.15 if grande else 1
    forma = [(250 + x * m, 240 + y * m) for x, y in ((-150, -170), (0, -140), (150, -170), (145, 20), (90, 120), (0, 190), (-90, 120), (-145, 20))]
    d.polygon(forma, fill=ACO if grande else MADEIRA, outline=OURO if grande else ACO, width=28)
    d.line(forma + forma[:1], fill=ESCURO, width=9)
    d.ellipse([195, 185, 305, 295], fill=(240, 130, 40) if grande else ACO, outline=ESCURO, width=9)


def desenhar(nome, d):
    if nome.startswith('escudo'):
        escudo(d, nome == 'escudo-10')
    elif nome.startswith('adaga'):
        haste(d, (0.18, 0.4, 20, COURO), (0.4, 0.46, 62, OURO if nome == 'adaga-5' else PEDRA), (0.46, 0.84, 30, ACO if nome == 'adaga-5' else PEDRA))
    elif nome == 'warrior-duas':
        haste(d, (0, 0.24, 17, COURO), (0.24, 0.29, 86, OURO), (0.29, 1, 36, ACO))
    elif nome.startswith('varinha'):
        haste(d, (0.14, 0.76, 14, MADEIRA), (0.76, 0.88, 30, AZUL if nome == 'varinha-5' else MADEIRA))
    elif nome == 'dwarf-duas':
        haste(d, (0, 0.8, 18, COURO), (0.66, 0.96, 96, PEDRA))
    elif nome == 'orbe':
        d.ellipse([110, 70, 390, 350], fill=AZUL, outline=ESCURO, width=9)
        d.ellipse([160, 115, 230, 185], fill=(210, 240, 255))
        d.polygon([(130, 310), (250, 380), (370, 310), (330, 440), (170, 440)], fill=ACO, outline=ESCURO, width=9)
    elif nome == 'livro':
        d.rounded_rectangle([115, 60, 385, 440], 24, fill=ROXO, outline=ESCURO, width=9)
        d.line([(160, 60), (160, 440)], fill=ESCURO, width=9)
        d.polygon([(275, 185), (293, 232), (340, 250), (293, 268), (275, 315), (257, 268), (210, 250), (257, 232)], fill=OURO, outline=ESCURO, width=6)


def provisorias(saida):
    for nome in NOMES:
        destino = saida / f'arma-{nome}.webp'
        if destino.exists():
            print('já existe:', destino.name)
            continue
        im = Image.new('RGBA', (500, 500))
        desenhar(nome, ImageDraw.Draw(im))
        guardar(im, destino)


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    args.add_argument('--folha', type=Path, default=R / 'artes/armas-segunda-mao.jpeg')
    args.add_argument('--saida', type=Path, default=R / 'jogo/img/itens')
    args.add_argument('--provisorias', action='store_true')
    a = args.parse_args()
    a.saida.mkdir(parents=True, exist_ok=True)
    if a.provisorias:
        provisorias(a.saida)
    else:
        recortar(a.folha, a.saida)
