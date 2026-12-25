"""Corta a torre de arco, o arqueiro, a barricada, as flechas e o fogo das folhas de fundo magenta, e o cenário da ponte.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_torre.py

Os três estados da torre e os da barricada saem na mesma escala e na mesma tela, com a base embaixo: trocar o desenho não mexe no lugar.
"""
from pathlib import Path

import numpy as np
from PIL import Image

from recortar_goblins import figuras, pele
from recortar_npcs import cortado

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img'
ATAQUES = 'torre-ataques.jpeg'


def guardar(im, nome):
    im.save(D / f'{nome}.webp', quality=90, method=6)
    print(nome, im.size)


def na_tela(figs, nomes, alto, centro=lambda f: f.width / 2):
    """Todas na escala em que a mais alta mede `alto`, com a base embaixo e o centro do corpo no meio da tela."""
    k = alto / max(f.height for f in figs)
    lado = max(max(centro(f), f.width - centro(f)) for f in figs) * k + 2
    for f, nome in zip(figs, nomes):
        m, tela = centro(f) * k, Image.new('RGBA', (round(lado * 2), alto))
        g = f.resize((round(f.width * k), round(f.height * k)), Image.LANCZOS)
        tela.paste(g, (round(lado - m), alto - g.height))
        guardar(tela, nome)


def efeito(coluna, linha):
    """Rastro, poeira e fogo são meio transparentes: aqui o magenta sai na conta certa, sem tingir de rosa nem escurecer."""
    im = Image.open(R / 'artes' / ATAQUES).convert('RGB')
    w, h = im.width // 4, im.height // 3
    px = np.asarray(im.crop((coluna * w, linha * h, (coluna + 1) * w, (linha + 1) * h))).astype(float)
    sobra = np.clip(np.minimum(px[..., 0], px[..., 2]) - px[..., 1], 0, 255) / 255
    a = np.clip((1 - sobra - 0.08) / 0.92, 0, 1)
    cor = np.where(a[..., None] > 0.02, (px - (1 - a[..., None]) * np.array([255, 0, 255])) / np.maximum(a[..., None], 0.02), 0)
    r, g, b = cor[..., 0], cor[..., 1], cor[..., 2]
    fraco = a < 0.7
    g = np.where(fraco, np.minimum(g, r * 0.95), g)  # sem auréola verde na borda
    rosa = (r > g * 1.08) & (b > g * 0.78)  # nada aqui é rosa: a poeira e o rastro voltam para o bege
    g = np.where(rosa, np.maximum(g, r * 0.83), g)
    b = np.where(rosa | fraco, np.minimum(b, g * 0.82), b)
    cor = np.dstack([r, g, b])
    return cortado(Image.fromarray(np.dstack([cor.clip(0, 255), a * 255]).astype(np.uint8), 'RGBA'))


def corpo(f):
    return float(np.median(np.nonzero(pele(np.asarray(f).astype(int)))[1]))


if __name__ == '__main__':
    na_tela(list(figuras('torre-arco.jpeg', 1, 3, 0)), [f'inimigos/torre-arco{s}' for s in ('', '-rachada', '-caida')], 576)
    parado, puxando, _, caido = figuras(ATAQUES, 3, 4, 0)
    na_tela([parado, puxando], ['inimigos/arqueiro-torre', 'inimigos/arqueiro-torre-atirar'], 176, corpo)
    k = 176 / puxando.height  # caído, na mesma escala, numa tela da mesma altura
    tela, g = Image.new('RGBA', (round(caido.width * k) + 4, 176)), caido.resize((round(caido.width * k), round(caido.height * k)), Image.LANCZOS)
    tela.paste(g, (2, 176 - g.height))
    guardar(tela, 'inimigos/arqueiro-torre-caido')
    inteira, rachada, caida, _ = figuras(ATAQUES, 3, 4, 1)
    na_tela([inteira, rachada, caida], [f'inimigos/barricada{s}' for s in ('', '-rachada', '-caida')], 160)
    fogo = efeito(3, 1)
    fogo.thumbnail((400, 400), Image.LANCZOS)
    guardar(fogo, 'efeitos/torre-fogo')
    flecha, chuva, chao = efeito(0, 2), efeito(2, 2), efeito(3, 2)
    for f, nome, lado in ((flecha.transpose(Image.FLIP_LEFT_RIGHT), 'flecha-torre', 260), (chuva, 'chuva-flechas', 260), (chao, 'flechas-chao', 220)):
        f.thumbnail((lado, lado), Image.LANCZOS)
        guardar(f, f'efeitos/{nome}')
    # o piso da ponte cobre as linhas 1 a 5 do campo (y de 240 a 560 no jogo): na arte, vai de 35,5% a 65,5% da altura
    ponte = Image.open(R / 'artes/ponte.jpeg').convert('RGB')
    k = (560 - 240) / 720 / 0.30
    w, h = ponte.width / k, ponte.height / k
    x, y = (ponte.width - w) / 2, 0.355 * ponte.height - 240 / 720 * h
    ponte.crop((round(x), round(y), round(x + w), round(y + h))).resize((1280, 720), Image.LANCZOS).save(D / 'cenarios/ponte.webp', quality=84, method=6)
