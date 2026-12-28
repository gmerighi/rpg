"""Ícones da luta tirados da arte do jogo: a parte do corpo acesa em cada monstro, os tipos de dano e os golpes anunciados.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/icones_luta.py [começo do nome do ícone ...]
Sem nomes, gera tudo.

Sai em jogo/img/icones: <parte>-<monstro>.webp (cabeca, nucleo, base) e <tipo>.webp (corte, impacto, perfuracao, fogo) e <golpe>.webp, todos quadrados; adaga.webp é a do botão do Ladino.
Os que não têm arte (roubo, atordoado, alvo, defender, voltar) saem de pecas.py.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
from scipy import ndimage

from recortar_goblins import VIRADAS

R = Path(__file__).resolve().parent.parent
SAIDA = R / 'jogo/img/icones'
LADO = 128
TIPOS = {  # arte e giro, em graus
    'corte': ('sprites/armas/warrior-nivel-10.png', 0), 'impacto': ('sprites/armas/dwarf-nivel-10.png', 0),
    'perfuracao': ('sprites/projeteis/flecha-1.png', 45), 'fogo': ('sprites/projeteis/bola-de-fogo-1.png', -90),
}
# por monstro, onde a cabeça acaba e onde a base começa, em fração da altura; `miolo`: centro e raios do núcleo do slime, em fração da figura;
# `perto`: o quadro de cada parte (centro x, centro y e lado, em fração da altura): nos goblins o corpo inteiro ficaria miúdo
MONSTROS = {
    'green-slime': dict(cabeca=0.42, base=0.72, miolo=(0.5, 0.6, 0.2, 0.25)), 'blue-slime': dict(cabeca=0.42, base=0.72, miolo=(0.5, 0.6, 0.2, 0.25)),
    'goblin-scout': dict(cabeca=0.43, base=0.68, perto={'cabeca': (0, 0.25, 0.72), 'nucleo': (0.05, 0.54, 0.5), 'base': (0.04, 0.8, 0.52)}), 'hopper-goblin': dict(cabeca=0.41, base=0.63, perto={'cabeca': (-0.04, 0.24, 0.72), 'nucleo': (0.05, 0.51, 0.5), 'base': (0.08, 0.79, 0.54)}),
    'skeleton-warrior': dict(cabeca=0.37, base=0.64, perto={'cabeca': (0, 0.2, 0.6), 'nucleo': (0, 0.49, 0.5), 'base': (0, 0.8, 0.52)}), 'temple-guard': dict(cabeca=0.33, base=0.63, perto={'cabeca': (0.02, 0.18, 0.54), 'nucleo': (0.02, 0.45, 0.5), 'base': (0.02, 0.79, 0.56)}),
    'orc-warrior': dict(cabeca=0.33, base=0.66, perto={'cabeca': (-0.04, 0.2, 0.56), 'nucleo': (-0.08, 0.48, 0.54), 'base': (-0.08, 0.8, 0.58)}),
    'orc-berserker': dict(cabeca=0.33, base=0.66, perto={'cabeca': (0.07, 0.19, 0.54), 'nucleo': (0.07, 0.48, 0.54), 'base': (0.08, 0.81, 0.58)}),
    'stone-golem': dict(cabeca=0.3, base=0.66, perto={'cabeca': (-0.1, 0.2, 0.56), 'nucleo': (-0.02, 0.45, 0.6), 'base': (0, 0.79, 0.6)}),
    'moss-golem': dict(cabeca=0.33, base=0.66, perto={'cabeca': (-0.08, 0.22, 0.56), 'nucleo': (-0.02, 0.47, 0.6), 'base': (0, 0.8, 0.6)}),
    'ghost-wraith': dict(cabeca=0.36, base=0.62, perto={'cabeca': (-0.04, 0.2, 0.56), 'nucleo': (0, 0.47, 0.5), 'base': (0.08, 0.75, 0.56)}),
    'ice-elemental': dict(cabeca=0.42, base=0.67, perto={'cabeca': (-0.08, 0.3, 0.52), 'nucleo': (0, 0.52, 0.5), 'base': (-0.04, 0.8, 0.52)}),
    'dark-knight': dict(cabeca=0.33, base=0.63, perto={'cabeca': (-0.02, 0.2, 0.54), 'nucleo': (0, 0.44, 0.48), 'base': (-0.02, 0.77, 0.56)}),
    'shadow-stalker': dict(cabeca=0.38, base=0.62, perto={'cabeca': (-0.1, 0.27, 0.52), 'nucleo': (0, 0.48, 0.5), 'base': (0, 0.77, 0.56)}),
    'fire-elemental': dict(cabeca=0.38, base=0.66, perto={'cabeca': (-0.06, 0.26, 0.54), 'nucleo': (-0.02, 0.49, 0.5), 'base': (0, 0.79, 0.52)}),
    'blue-flame-elemental': dict(cabeca=0.4, base=0.68, perto={'cabeca': (-0.08, 0.3, 0.54), 'nucleo': (-0.02, 0.52, 0.5), 'base': (0, 0.8, 0.52)}),
}
GOLPES = {  # arte e recorte (esquerda, alto, direita, baixo), em fração da figura
    'martelo': ('inimigos/blue-slime-armar', (0.24, 0, 1, 0.56)), 'engolir': ('inimigos/blue-slime-boca', (0, 0, 1, 1)),
    'acido': ('efeitos/fx-acido-2', (0, 0, 1, 1)), 'chicote': ('efeitos/fx-chicote-verde-3', (0, 0, 1, 1)), 'chicote-azul': ('efeitos/fx-chicote-azul-3', (0, 0, 1, 1)), 'fusao': ('efeitos/fx-fusao-2', (0, 0, 1, 1)),
    'salto': ('inimigos/hopper-goblin-salto', (0, 0, 1, 1)),
    'espadada': ('inimigos/skeleton-warrior-bater', (0, 0, 0.46, 0.72)), 'escudo': ('inimigos/skeleton-warrior', (0.66, 0.33, 0.96, 0.73)),
    'montante': ('inimigos/temple-guard-armar', (0, 0, 1, 0.5)), 'varrida': ('inimigos/temple-guard-bater', (0, 0, 0.62, 1)),
    'machadada': ('inimigos/orc-warrior-armar', (0, 0, 1, 0.55)), 'grito': ('inimigos/orc-warrior-dano', (0.28, 0, 0.66, 0.42)),
    'machados': ('inimigos/orc-berserker-armar', (0, 0, 1, 0.5)), 'soco': ('inimigos/stone-golem-armar', (0, 0, 1, 0.55)),
    'tremor': ('inimigos/stone-golem-bater', (0, 0.3, 0.62, 1)), 'cipo': ('inimigos/moss-golem-armar', (0.4, 0, 1, 0.6)),
    'musgo': ('inimigos/moss-golem', (0.18, 0, 0.82, 0.46)),
    'espectral': ('inimigos/ghost-wraith-bater', (0, 0, 0.55, 0.8)), 'sugar': ('inimigos/ghost-wraith-armar', (0.12, 0.3, 0.78, 0.78)),
    'geada': ('inimigos/ice-elemental-bater', (0, 0, 0.3, 1)), 'congelar': ('inimigos/ice-elemental-armar', (0.2, 0, 1, 0.58)),
    'quebra': ('inimigos/dark-knight-bater', (0, 0, 0.45, 0.85)), 'rasgo': ('inimigos/shadow-stalker-bater', (0, 0.05, 0.48, 0.85)),
    'sombra': ('inimigos/shadow-stalker', (0.14, 0.05, 0.7, 0.48)), 'labareda': ('inimigos/fire-elemental-bater', (0, 0, 0.3, 1)),
    'explosao': ('inimigos/fire-elemental-armar', (0, 0, 1, 0.6)), 'chama-azul': ('inimigos/blue-flame-elemental-bater', (0, 0, 0.3, 1)),
    'avivar': ('inimigos/blue-flame-elemental-armar', (0.1, 0, 1, 0.55)),
    'montante-dark-knight': ('inimigos/dark-knight-armar', (0, 0, 0.88, 0.56)),
    'levantar': ('inimigos/skeleton-warrior', (0.3, 0, 0.72, 0.4)), 'faca': ('inimigos/goblin-scout', (0, 0.18, 0.3, 0.61)),
}
OURO = np.array([255, 205, 96])


def do_lado_da_folha(im, nome):
    """As medidas dos ícones são da pose como veio na folha: a que o jogo usa espelhada volta ao lado dela."""
    virada = any(nome == (f'{m}-{p}' if p else m) for m, poses in VIRADAS.items() for p in poses)
    return im.transpose(Image.FLIP_LEFT_RIGHT) if virada else im


def quadro(im):
    im = im.crop(im.getbbox())
    k = (LADO - 6) / max(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    tela = Image.new('RGBA', (LADO, LADO))
    tela.paste(im, ((LADO - im.width) // 2, (LADO - im.height) // 2))
    return tela


def suave(v, borda=0.02):
    return np.clip(v / borda + 0.5, 0, 1)


def acender(im, parte, cabeca, base, miolo=None, perto=None):
    """O monstro inteiro apagado, com a parte em cor viva e um fio dourado em volta dela."""
    if perto:
        cx, cy, lado = (n * im.height for n in perto[parte])
        x, y = im.width / 2 + cx - lado / 2, cy - lado / 2
        k = (LADO - 6) / lado
        fig = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        x0, y0, x1, y1 = 3 - x * k, 3 - y * k, 3 - x * k + fig.width, 3 - y * k + fig.height
        im = Image.new('RGBA', (LADO, LADO))
        im.paste(fig, (round(x0), round(y0)))
    else:
        im = quadro(im)
        x0, y0, x1, y1 = im.getbbox()
    p = np.asarray(im).astype(float)
    cor, alfa = p[..., :3], p[..., 3] / 255
    yy, xx = np.mgrid[0:LADO, 0:LADO]
    v, u = (yy - y0) / (y1 - y0), (xx - x0) / (x1 - x0)
    if parte == 'cabeca':
        m = suave(cabeca - v)
    elif parte == 'base':
        m = suave(v - base)
    elif miolo:
        cx, cy, rx, ry = miolo
        m = suave(1 - np.hypot((u - cx) / rx, (v - cy) / ry), 0.25)
    else:
        m = suave(v - cabeca) * suave(base - v)
    m = m * alfa
    cinza = cor.mean(-1, keepdims=True)
    apagado = cinza * np.array([0.50, 0.45, 0.56]) + 20
    vivo = np.clip(cor * (1.45 if perto else 1.12) + 14, 0, 255)
    if perto:
        apagado = cinza * np.array([0.26, 0.22, 0.30]) + 10
    if miolo and parte == 'nucleo':  # o núcleo não aparece no desenho do slime: vira uma brasa no meio dele
        cx, cy, rx, ry = miolo
        d = np.clip(1 - np.hypot((u - cx) / rx, (v - cy) / ry), 0, 1)[..., None]
        q = np.clip(d * 1.5, 0, 1)
        vivo = np.array([226, 74, 14]) * (1 - q) + np.array([255, 190, 60]) * q
        vivo += (np.array([255, 252, 225]) - vivo) * np.clip(d * 2.2 - 1, 0, 1) ** 0.8  # do laranja da borda ao branco do centro
        vivo = np.clip(vivo, 0, 255)
    fim = apagado * (1 - m[..., None]) + vivo * m[..., None]
    marca = Image.fromarray((m * 255).astype(np.uint8))
    fio = np.asarray(marca.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(1))).astype(float) / 255
    fio = np.clip(fio - m, 0, 1)[..., None]
    if (parte != 'nucleo' or not miolo) and not perto:
        fio = fio * (1 - alfa[..., None])  # só no contorno de fora: no corte entre as partes, a troca de cor já separa
    halo = np.asarray(marca.filter(ImageFilter.GaussianBlur(7))).astype(float)[..., None] / 255 * 0.55
    # fora da figura fica o fio e o brilho; dentro, só o fio
    a = np.maximum(alfa[..., None], np.maximum(fio, halo * (1 - alfa[..., None])))
    dentro = fim * (1 - fio) + OURO * fio
    rgb = dentro * alfa[..., None] + OURO * (1 - alfa[..., None])
    if perto:  # o corpo que segue para fora do quadro some aos poucos
        d = np.hypot(xx - LADO / 2, yy - LADO / 2) / (LADO / 2)
        a = a * np.maximum(np.clip((1.02 - d) / 0.22, 0, 1), np.clip(m * 1.0, 0, 1) * np.clip((1.12 - d) / 0.1, 0, 1))[..., None]
    return Image.fromarray(np.dstack([rgb, a * 255]).clip(0, 255).astype(np.uint8), 'RGBA')


def sem_mao(im):
    """Tira da faca a mão verde do goblin e os restos soltos dela."""
    p = np.asarray(im).copy()
    r, g, b = (p[..., k].astype(int) for k in range(3))
    p[..., 3][(g > r + 4) & (g > b + 14)] = 0
    partes, n = ndimage.label(ndimage.binary_opening(p[..., 3] > 90, iterations=2))
    maior = partes == 1 + np.argmax(ndimage.sum(partes > 0, partes, range(1, n + 1)))
    p[..., 3][~ndimage.binary_dilation(maior, iterations=3)] = 0
    return Image.fromarray(p, 'RGBA')


def sem_corte(im, faixa=0.16):
    """Some aos poucos com o que o recorte deixou reto embaixo e à esquerda."""
    p = np.asarray(im).astype(float)
    h, w = p.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    p[..., 3] *= np.clip((h - 1 - yy) / (faixa * h), 0, 1) * np.clip(xx / (faixa * w), 0, 1)
    return Image.fromarray(p.astype(np.uint8), 'RGBA')


def garra(im):
    """Só a garra com o rastro: o contorno do corte segue o punho, e o rosto fica de fora sem borda reta."""
    mascara = Image.new('L', im.size)
    pontos = [(0, 0), (1, 0), (0.66, 0.26), (0.58, 0.5), (0.95, 0.68), (0.8, 0.86), (0.7, 1), (0, 1)]
    ImageDraw.Draw(mascara).polygon([(x * im.width, y * im.height) for x, y in pontos], fill=255)
    p = im.copy()
    p.putalpha(Image.composite(im.getchannel('A'), Image.new('L', im.size), mascara.filter(ImageFilter.GaussianBlur(2))))
    return p


def selo(im, fundo):
    """O estado do monstro num selo redondo com aro, para não parecer um pedaço solto dele."""
    k = 4  # desenhado maior e reduzido, para o aro sair liso
    tela = Image.new('RGBA', (LADO * k, LADO * k))
    d = ImageDraw.Draw(tela)
    d.ellipse((0, 0, LADO * k - 1, LADO * k - 1), fill=(12, 7, 9, 255))
    d.ellipse((3 * k, 3 * k, (LADO - 3) * k, (LADO - 3) * k), fill=(*map(int, OURO), 255))
    d.ellipse((12 * k, 12 * k, (LADO - 12) * k, (LADO - 12) * k), fill=(*fundo, 255))
    tela = tela.resize((LADO, LADO), Image.LANCZOS)
    dentro = im.resize((96, 96), Image.LANCZOS)
    tela.alpha_composite(dentro, ((LADO - 96) // 2, (LADO - 96) // 2))
    return tela


def contorno(im):
    """Traço escuro em volta, para a arma não sumir no fundo da ficha."""
    a = im.getchannel('A').point(lambda v: 255 if v > 90 else 0).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(0.8))
    fundo = Image.new('RGBA', im.size, (12, 7, 9, 255))
    fundo.putalpha(a)
    return Image.alpha_composite(fundo, im)


def redondo(im):
    """Só o que está dentro da elipse do recorte: o escudo sai sem as costelas em volta."""
    mascara = Image.new('L', im.size)
    ImageDraw.Draw(mascara).ellipse((0, 0, im.width - 1, im.height - 1), fill=255)
    p = im.copy()
    p.putalpha(Image.composite(im.getchannel('A'), Image.new('L', im.size), mascara))
    return p


def seta_de_subir(im):
    """A caveira com uma seta para cima ao lado: o esqueleto caído vai se levantar."""
    tela = Image.new('RGBA', (LADO, LADO))
    cabeca = quadro(im).resize((96, 96), Image.LANCZOS)
    tela.alpha_composite(cabeca, (0, LADO - 96))
    d = ImageDraw.Draw(tela)
    d.polygon([(100, 6), (125, 42), (111, 42), (111, 82), (89, 82), (89, 42), (75, 42)], fill=(255, 205, 96, 255), outline=(12, 7, 9, 255), width=4)
    return tela


def barreira():
    """Um escudo de luz azul, o da barreira do Esqueleto Mago."""
    tela = Image.new('RGBA', (LADO, LADO))
    pontos = [(64, 6), (112, 24), (106, 80), (64, 122), (22, 80), (16, 24)]
    halo = Image.new('RGBA', (LADO, LADO))
    ImageDraw.Draw(halo).polygon(pontos, fill=(70, 170, 255, 255))
    tela.alpha_composite(halo.filter(ImageFilter.GaussianBlur(5)))
    for k, cor in ((1.0, (12, 7, 9, 255)), (0.9, (159, 216, 255, 255)), (0.72, (36, 112, 214, 255)), (0.4, (120, 196, 255, 255)), (0.2, (235, 250, 255, 255))):
        ImageDraw.Draw(tela).polygon([(64 + (x - 64) * k, 62 + (y - 62) * k) for x, y in pontos], fill=cor)
    return tela


def adagas():
    """As duas adagas do Ladino, cruzadas: a espada de aço em pé, com a lâmina encurtada."""
    im = Image.open(R / 'sprites/armas/warrior-nivel-05.png').convert('RGBA').rotate(45, Image.BICUBIC, expand=True)
    im = im.crop(im.getbbox())
    guarda = round(im.height * 0.66)  # daqui para cima é só lâmina
    lamina = im.crop((0, 0, im.width, guarda)).resize((im.width, round(guarda * 0.6)), Image.LANCZOS)
    curta = Image.new('RGBA', (im.width, lamina.height + im.height - guarda))
    curta.paste(lamina, (0, 0))
    curta.paste(im.crop((0, guarda, im.width, im.height)), (0, lamina.height))
    uma = contorno(quadro(curta.rotate(-38, Image.BICUBIC, expand=True)))
    return Image.alpha_composite(uma.transpose(Image.FLIP_LEFT_RIGHT), uma)


if __name__ == '__main__':
    SAIDA.mkdir(parents=True, exist_ok=True)
    so = sys.argv[1:]
    quer = lambda nome: not so or any(nome.startswith(q) for q in so)

    def salvar(im, nome):
        if quer(nome):
            im.save(SAIDA / f'{nome}.webp', quality=90, method=4)
    for tipo, (arq, giro) in TIPOS.items():
        im = Image.open(R / arq).convert('RGBA')
        salvar(contorno(quadro(im.rotate(giro, Image.BICUBIC, expand=True))), tipo)
    salvar(adagas(), 'adaga')
    recortes = {}
    for golpe, (arq, (a, b, c, d)) in GOLPES.items():
        im = do_lado_da_folha(Image.open(R / f'jogo/img/{arq}.webp').convert('RGBA'), Path(arq).name)
        im = im.crop(im.getbbox())
        im = im.crop((round(a * im.width), round(b * im.height), round(c * im.width), round(d * im.height)))
        recortes[golpe] = quadro({'faca': sem_mao, 'martelo': sem_corte, 'escudo': redondo, 'grito': redondo, 'musgo': redondo, 'sombra': redondo, 'sugar': redondo, 'espectral': redondo, 'geada': garra, 'quebra': redondo, 'rasgo': redondo, 'congelar': redondo, 'labareda': garra, 'explosao': redondo, 'chama-azul': garra, 'avivar': redondo, 'montante-dark-knight': redondo}.get(golpe, lambda i: i)(im))
    recortes['montante-dark-knight'] = ImageEnhance.Brightness(recortes['montante-dark-knight']).enhance(1.5)  # a armadura some no chão da luta
    faca = recortes.pop('faca')
    recortes['facada'] = faca
    recortes['duplo'] = Image.alpha_composite(contorno(faca), contorno(faca.transpose(Image.FLIP_LEFT_RIGHT)))
    for golpe, im in recortes.items():
        salvar(contorno(seta_de_subir(im) if golpe == 'levantar' else im), golpe)
    for golpe, fundo in (('sombra', (150, 105, 205)), ('avivar', (24, 62, 112))):  # o mesmo desenho do golpe, agora como estado
        salvar(selo(contorno(recortes[golpe]), fundo), f'selo-{golpe}')
    salvar(barreira(), 'barreira')
    for nome, cfg in MONSTROS.items():
        im = do_lado_da_folha(Image.open(R / f'jogo/img/inimigos/{nome}.webp').convert('RGBA'), nome)
        for parte in ('cabeca', 'nucleo', 'base'):
            salvar(acender(im, parte, **cfg), f'{parte}-{nome}')
