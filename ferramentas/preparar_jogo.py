"""Gera as artes leves do jogo em jogo/img. Uso: uv run --with pillow --with numpy --with scipy python ferramentas/preparar_jogo.py

Golpes, efeitos, projéteis e poses saem com metade do tamanho: na tela eles aparecem bem menores que o original.
Quando artes/cidades/cidade-1-niveis-01-05-vila.jpeg existir, ela vira jogo/img/cenarios/vila.webp e o recorte da forja apagada
(ver CIDADES em jogo/js/cidades.js).
"""
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from recortar_bichos import tirar as tirar_bichos

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img'
for p in ('itens', 'inimigos', 'efeitos', 'cenarios'):
    (D / p).mkdir(parents=True, exist_ok=True)
HEROIS = ('warrior', 'mage', 'rogue', 'dwarf')


def limpar_mago(im):
    """Apaga os restos azulados do fundo que o recorte deixou perto dos pés do mago."""
    px = im.load()
    for y in range(im.height * 2 // 3, im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a and g > r + 14 and b > r + 14 and abs(g - b) < 45:
                px[x, y] = (0, 0, 0, 0)
    return im


def salvar(origem, nome, fator=1.0, mago=False):
    im = Image.open(origem).convert('RGBA')
    if mago:
        im = limpar_mago(im)
    if fator != 1:
        im = im.resize((round(im.width * fator), round(im.height * fator)), Image.LANCZOS)
    im.save(D / f'{nome}.webp', quality=86, method=4)


def cenario(origem, nome):
    Image.open(origem).convert('RGB').resize((1280, 720), Image.LANCZOS).save(D / f'{nome}.webp', quality=80, method=4)


FORJA = (1350, 330, 1545, 480)  # o mesmo canto de CIDADES.vila.forja, em jogo/js/cidades.js


def vila(origem):
    """A vila no tamanho do mundo (1920x1080) e o pedaço da forja sem o fogo, para cobrir até a primeira brasa."""
    im = Image.open(origem).convert('RGB').resize((1920, 1080), Image.LANCZOS)
    im = tirar_bichos(im)  # as ovelhas e as galinhas se mexem no jogo: saem do fundo
    im.save(D / 'cenarios/vila.webp', quality=80, method=4)
    pedaco = im.crop(FORJA)
    frio = ImageEnhance.Brightness(ImageEnhance.Color(pedaco).enhance(0.45)).enhance(0.62)
    px, novo = pedaco.load(), frio.load()
    for y in range(pedaco.height):
        for x in range(pedaco.width):
            r, g, b = px[x, y]
            if r > 150 and r - b > 55:  # chama e brasa viram carvão
                c = 22 + (r + g + b) // 40
                novo[x, y] = (c + 4, c, c)
    alfa = Image.new('L', pedaco.size, 0)
    ImageDraw.Draw(alfa).ellipse((22, 18, pedaco.width - 22, pedaco.height - 18), fill=255)
    frio.putalpha(alfa.filter(ImageFilter.GaussianBlur(10)))
    frio.save(D / 'cenarios/vila-forja-apagada.webp', quality=86, method=4)


FORNO = (1880, 770, 2140, 1260)  # na arte das Ruínas (2688x1512), o forno, a luz no chão e a fumaça; o mesmo canto de CIDADES.ruinas.forja


def cidade_ruinas():
    """A cidade das Ruínas vista de cima, no tamanho do mundo, e o pedaço da forja acesa, que cobre a apagada depois da segunda brasa."""
    base = R / 'artes/cidades/cidade-2-ruinas-de-cima'
    Image.open(f'{base}.jpeg').convert('RGB').save(D / 'cenarios/cidade-ruinas.webp', quality=80, method=4)
    acesa = Image.open(f'{base}-acesa.jpeg').convert('RGB').crop(FORNO)
    alfa = Image.new('L', acesa.size, 0)
    ImageDraw.Draw(alfa).rounded_rectangle((18, 18, acesa.width - 18, acesa.height - 18), 40, fill=255)
    acesa.putalpha(alfa.filter(ImageFilter.GaussianBlur(9)))
    acesa.save(D / 'cenarios/cidade-ruinas-forja-acesa.webp', quality=86, method=4)


def cidade_nova(nome, nivel, escala, caixa, fogos, topo=None):
    """Uma das cidades abertas depois das Ruínas, no tamanho do mundo (a arte em 1280x720 vezes `escala`, como em CIDADES), e o recorte
    da forja sem o fogo, que a cobre até a brasa dela. `caixa`, `fogos` (elipses sobre os fornos) e `topo`
    (a chama da chaminé, que vira fumaça em vez de carvão) são medidos em 1280x720; o canto da caixa vezes `escala` é o `forja.em`."""
    im = Image.open(next((R / 'artes/cidades').glob(f'cidade-{nivel}-*.jpeg'))).convert('RGB')
    im = im.resize((round(1280 * escala), round(720 * escala)), Image.LANCZOS)
    im.save(D / f'cenarios/cidade-{nome}.webp', quality=80, method=4)
    x, y = caixa[0] * escala, caixa[1] * escala
    pedaco = im.crop(tuple(round(v * escala) for v in caixa))
    frio = ImageEnhance.Brightness(ImageEnhance.Color(pedaco).enhance(0.45)).enhance(0.62)
    px, novo = pedaco.load(), frio.load()
    for j in range(pedaco.height):
        for i in range(pedaco.width):
            r, g, b = px[i, j]
            no_topo = topo and topo[0] * escala <= x + i <= topo[2] * escala and topo[1] * escala <= y + j <= topo[3] * escala
            # só a chama e a brasa viram carvão: o chão clareado por elas apenas perde a cor
            if r > 150 and (r - b > 130 or (g < 120 and r - b > 55) or (no_topo and r - b > 40) or (r > 230 and g > 185 and r - b > 35)):
                c = (78 if no_topo else 22) + (r + g + b) // 40
                novo[i, j] = (c + 4, c, c)
    alfa = Image.new('L', pedaco.size, 0)
    for f in fogos + ([topo] if topo else []):
        ImageDraw.Draw(alfa).ellipse((f[0] * escala - x, f[1] * escala - y, f[2] * escala - x, f[3] * escala - y), fill=255)
    frio.putalpha(alfa.filter(ImageFilter.GaussianBlur(6)))
    frio.save(D / f'cenarios/cidade-{nome}-forja-apagada.webp', quality=86, method=4)


# nome, número da arte, escala, caixa do recorte e os fogos dentro dela
CIDADES_NOVAS = (
    ('mina', 3, 1.5, (790, 220, 900, 360), [(800, 232, 884, 348)]),
    ('montanha', 4, 2, (515, 140, 580, 320), [(518, 256, 566, 318)], (536, 150, 570, 184)),
    ('arcana', 5, 1.7, (141, 212, 306, 408), [(140, 352, 184, 402), (236, 336, 304, 404)], (158, 216, 196, 246)),
    ('vulcao', 6, 2, (435, 468, 510, 530), [(442, 472, 506, 524)]),
)


def recorte(origem, nome, x, y, espelhar, larg=800):
    """Um pedaço de `larg` x 9/16 do campo (medidas na tela de 1280x720), ampliado: outro ponto do mesmo lugar."""
    im = Image.open(origem).convert('RGB')
    k = im.width / 1280
    im = im.crop((round(x * k), round(y * k), round((x + larg) * k), round((y + larg * 9 / 16) * k))).resize((1280, 720), Image.LANCZOS)
    if espelhar:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    im.save(D / f'{nome}.webp', quality=82, method=4)


S = R / 'sprites'


def ruinas():
    """As Ruínas (fase 3) e o templo enterrado (fase 4): a arte inteira e dois recortes, o segundo espelhado. Os lugares estão em LUGARES."""
    for nome, arq, x in (('ruinas', '2-ruinas-livre', 0), ('templo', '2b-templo-livre', 160)):  # o do templo foge das covas
        f = R / f'artes/batalhas/batalha-{arq}.jpeg'
        yield cenario, f, f'cenarios/{nome}'
        yield recorte, f, f'cenarios/{nome}-2', x, 150, False, 960
        yield recorte, f, f'cenarios/{nome}-3', 320, 150, True, 960


def mina():
    """A Mina: o túnel (fase 5, `mina*`) e a forja do clã (fase 6, `mina-orcs*`), três recortes de cada arte, o terceiro espelhado.
    Os mesmos recortes estão em LUGARES, em jogo/js/dados.js. ARTES=<pasta> lê as artes de outro lugar."""
    for nome, arq, cortes in (('mina', '3b-tunel', ((190, 110, 900), (140, 40, 1000), (210, 90, 1000))),
                              ('mina-orcs', '3c-forja-do-cla', ((180, 120, 900), (140, 50, 1020), (200, 80, 980)))):
        f = Path(os.environ.get('ARTES', R / 'artes')) / f'batalhas/batalha-{arq}.jpeg'
        for i, (x, y, larg) in enumerate(cortes):
            yield recorte, f, f'cenarios/{nome}' + ('', '-2', '-3')[i], x, y, i == 2, larg


# O fundo de luta da Montanha, da Cidade Arcana e do Vulcão (CENARIOS_DE_REGIAO, em dados.js): [esquerda, topo, largura] na tela de 1280x720,
# escolhidos para os lugares fixos da luta (cenas/turnos.js), com o zoom de 1,25, caírem em chão limpo.
CENARIOS_DE_REGIAO = (('montanha', '4-niveis-16-20-montanha', (183, 40, 960)), ('arcana', '5-niveis-21-25-arcana', (140, 20, 960)),
                      ('vulcao', '6-niveis-26-30-vulcao', (195, 92, 880)))


def regioes():
    """ARTES=<pasta> lê as artes de outro lugar."""
    for nome, arq, (x, y, larg) in CENARIOS_DE_REGIAO:
        yield recorte, Path(os.environ.get('ARTES', R / 'artes')) / f'batalhas/batalha-{arq}.jpeg', f'cenarios/regiao-{nome}', x, y, False, larg


# medalhões do mapa das etapas 16 a 23: (cenário, caixa em fração da largura), como em mapa_mundi.py
MEDALHOES_MINA = (('mina', (.22, .0, .26)), ('mina-2', (.1, .1, .3)), ('mina-3', (.3, .05, .3)), ('mina', (.4, .0, .24)),
                  ('mina-orcs', (.62, .05, .28)), ('mina-orcs-2', (.5, .1, .3)), ('mina-orcs-3', (.02, .1, .3)), ('mina-orcs', (.02, .1, .28)))


def medalhoes_mina():
    """Roda depois dos cenários, de onde eles saem."""
    from mapa_mundi import medalhao
    for i, (arq, c) in enumerate(MEDALHOES_MINA, 16):
        medalhao(D / f'cenarios/{arq}.webp', f'lugar-mapa-{i}', c)


def montanha():
    """A Montanha (fase 7): três recortes da arte, os mesmos de LUGARES, em jogo/js/dados.js. ARTES=<pasta> lê as artes de outro lugar."""
    f = Path(os.environ.get('ARTES', R / 'artes')) / 'batalhas/batalha-4-niveis-16-20-montanha.jpeg'
    for i, (x, y, larg) in enumerate(((183, 40, 960), (100, 80, 940), (230, 80, 880))):
        yield recorte, f, f'cenarios/montanha' + ('', '-2', '-3')[i], x, y, i == 2, larg


# medalhões do mapa das etapas 24 a 27
MEDALHOES_MONTANHA = (('montanha', (.02, .12, .32)), ('montanha-2', (.24, .08, .32)), ('montanha-3', (.56, .14, .32)), ('montanha', (.56, .02, .32)))


def medalhoes_montanha():
    """Roda depois dos cenários, de onde eles saem."""
    from mapa_mundi import medalhao
    for i, (arq, c) in enumerate(MEDALHOES_MONTANHA, 24):
        medalhao(D / f'cenarios/{arq}.webp', f'lugar-mapa-{i}', c)


def tarefas():
    yield from mina()
    yield from montanha()
    yield from regioes()
    yield from ruinas()
    yield (cidade_ruinas,)
    for c in CIDADES_NOVAS:
        yield cidade_nova, *c
    for c in HEROIS:
        # as poses dos heróis saem de recortar_roupas.py, em peças
        yield salvar, S / f'armas/{c}-nivel-01.png', f'itens/arma-{c}-1'
        yield salvar, S / f'armas/{c}-nivel-10.png', f'itens/arma-{c}-10'
    yield salvar, S / 'armas/warrior-nivel-05.png', 'itens/arma-warrior-5'
    for n in ('green-slime', 'blue-slime', 'red-slime'):  # os da landing já estão com a borda limpa
        yield salvar, R / f'landing/img/{n}.webp', f'inimigos/{n}'
    for pasta in ('efeitos', 'projeteis'):
        for f in sorted((S / pasta).glob('*.png')):
            if not f.stem.startswith(('gelo', 'veneno')):  # nenhum inimigo da fase 1 usa
                yield salvar, f, f'efeitos/fx-{f.stem}', 0.5
    yield cenario, R / 'artes/batalhas/batalha-1-niveis-01-05-vila.jpeg', 'cenarios/batalha-1'
    yield cenario, R / 'artes/oficina.jpeg', 'cenarios/oficina'
    # os mesmos recortes estão em LUGARES, em jogo/js/dados.js
    for n, x, y, espelhar in ((2, 480, 80, False), (3, 60, 60, True), (4, 230, 180, True)):
        yield recorte, R / 'artes/batalhas/batalha-1-niveis-01-05-vila.jpeg', f'cenarios/lugar-{n}', x, y, espelhar
    for n, f in ((3, '3-niveis-11-15-mina'), (4, '4-niveis-16-20-montanha'), (6, '6-niveis-26-30-vulcao')):
        yield cenario, R / f'artes/cidades/cidade-{f}.jpeg', f'cenarios/cidade-{n}'
    arte = R / 'artes/cidades/cidade-1-niveis-01-05-vila.jpeg'
    if arte.exists():
        yield vila, arte


if __name__ == '__main__':
    with ProcessPoolExecutor(max_workers=6) as ex:
        for r in [ex.submit(*t) for t in tarefas()]:
            r.result()
    medalhoes_mina()
    medalhoes_montanha()
    prontos = list(D.rglob('*.webp'))
    print(len(prontos), 'arquivos,', sum(f.stat().st_size for f in prontos) // 1024, 'KB')
