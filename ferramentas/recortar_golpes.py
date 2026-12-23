"""Recorta as folhas de golpes dos slimes e dos efeitos deles. Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_golpes.py

Sai em jogo/img/inimigos/<slime>-<pose>.webp e jogo/img/efeitos/fx-<efeito>-<n>.webp.
Todas as poses de um slime têm a mesma tela, com os pés no meio de baixo, e o corpo parado com a mesma altura da arte que o jogo já usava.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

SO = sys.argv[1] if len(sys.argv) > 1 else ''  # parte do nome de uma folha, para refazer só ela
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = [sys.argv[0], str(Path(__file__).resolve().parent.parent)]  # recortar.py lê a raiz daqui
from recortar import chroma_magenta  # noqa: E402

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img'
SLIMES = {
    'green-slime': ('golpes-slime-verde.jpeg', ['parado', 'dano', 'encher', 'cuspir', 'armar', 'bater']),
    'blue-slime': ('golpes-slime-azul.jpeg', ['parado', 'dano', 'armar', 'bater', 'boca', 'cheio']),
    'red-slime': ('golpes-slime-vermelho.jpeg', ['parado', 'dano', 'encher', 'cuspir', 'armar', 'bracos']),
}
EFEITOS = {'efeitos-acido.jpeg': ['cuspe', 'acido'], 'efeitos-gosma-magma-brasa.jpeg': ['gosma-azul', 'punho', 'brasa'], 'efeitos-chicote-fusao.jpeg': ['chicote-verde', 'chicote-azul', 'fusao']}
ALTO_EFEITO = {'cuspe': 90, 'acido': 200, 'gosma-azul': 200, 'punho': 170, 'brasa': 200, 'chicote-verde': 170, 'chicote-azul': 170, 'fusao': 220}


def folha(arq):
    cor, alfa = chroma_magenta(np.asarray(Image.open(R / 'artes' / arq).convert('RGB').resize((1344, 756), Image.BOX)).astype(float))
    return np.dstack([cor, alfa * 255]).clip(0, 255).astype('uint8')


def grade(px, linhas, colunas):
    """Cada pedaço vai inteiro para a célula do seu centro: um braço erguido pode passar da linha sem ser cortado."""
    h, w = px.shape[:2]
    grupos, n = ndimage.label(px[..., 3] > 60)
    dono, areas = np.full(n + 1, -1), np.bincount(grupos.ravel(), minlength=n + 1)
    for i, (sy, sx) in enumerate(ndimage.find_objects(grupos), 1):
        if areas[i] > 8:
            dono[i] = int((sy.start + sy.stop) / 2 * linhas / h) * colunas + int((sx.start + sx.stop) / 2 * colunas / w)
    celula = dono[grupos]
    for c in range(linhas * colunas):
        m = celula == c
        ys, xs = np.nonzero(m)
        y0, y1, x0, x1 = max(0, ys.min() - 3), ys.max() + 4, max(0, xs.min() - 3), xs.max() + 4
        q = np.zeros_like(px)
        q[y0:y1, x0:x1] = px[y0:y1, x0:x1]
        q[y0:y1, x0:x1][~ndimage.binary_dilation(m[y0:y1, x0:x1], iterations=2)] = 0
        yield Image.fromarray(q)


def slimes(so):
    for nome, (arq, poses) in SLIMES.items():
        if so not in arq:
            continue
        ims = [i.crop(i.getbbox()) for i in grade(folha(arq), 2, 3)]
        alvo = Image.open(R / f'landing/img/{nome}.webp').height
        k = alvo / ims[0].height
        ims = [i.resize((round(i.width * k), round(i.height * k)), Image.LANCZOS) for i in ims]
        for p, im in zip(poses, ims):
            # o meio do corpo, e não o da figura: braço, martelo e gotas não contam
            a = np.array(im)[..., 3] > 128
            base = np.nonzero(a[int(im.height * 0.9):].any(axis=0))[0]
            if (nome, p) == ('blue-slime', 'bater'):  # o corpo está à direita do martelo
                base = base[base > im.width * 0.42]
            meio = (base.min() + base.max()) // 2
            lado = max(meio, im.width - meio) + 2
            tela = Image.new('RGBA', (lado * 2, im.height))
            tela.paste(im, (lado - meio, 0))
            tela.save(D / f'inimigos/{nome}-{p}.webp', quality=88, method=4)
            print(nome, p, tela.size)


def efeitos(so):
    for arq, nomes in EFEITOS.items():
        if so not in arq:
            continue
        celulas = list(grade(folha(arq), len(nomes), 4))
        for i, nome in enumerate(nomes):
            ims = celulas[i * 4:i * 4 + 4]
            h, w = ims[0].height / len(nomes), ims[0].width / 4
            # cada figura já veio separada; a folga para baixo deixa passar a que encosta na linha seguinte, e a de cima tira gota da linha anterior
            cima = 0.1 if nome == 'punho' else 0
            ims = [im.crop((round(c * w), round((i + cima) * h), round((c + 1) * w), round((i + 1.1) * h))) for c, im in enumerate(ims)]
            cx = [im.getbbox() for im in ims]
            y0, y1, meio = min(b[1] for b in cx), max(b[3] for b in cx), max(b[2] - b[0] for b in cx) // 2 + 4
            k = ALTO_EFEITO[nome] / (y1 - y0)
            for n, (im, b) in enumerate(zip(ims, cx), 1):
                m = (b[0] + b[2]) // 2
                im = im.crop((m - meio, y0, m + meio, y1))
                im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS).save(D / f'efeitos/fx-{nome}-{n}.webp', quality=88, method=4)
            print(nome, im.size, k)


if __name__ == '__main__':
    slimes(SO)
    efeitos(SO)
