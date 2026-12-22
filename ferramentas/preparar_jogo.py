"""Gera as artes leves do jogo em jogo/img. Uso: uv run --with pillow python ferramentas/preparar_jogo.py

Golpes, efeitos, projéteis e poses saem com metade do tamanho: na tela eles aparecem bem menores que o original.
Quando artes/cidades/cidade-1-niveis-01-05-vila.jpeg existir, ela vira jogo/img/cenarios/vila.webp (ver LUGARES em jogo/js/dados.js).
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from PIL import Image

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img'
for p in ('herois', 'itens', 'inimigos', 'efeitos', 'cenarios'):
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


def recorte(origem, nome, x, y, espelhar):
    """Um pedaço de 800x450 do campo (medidas na tela de 1280x720), ampliado: outro ponto da mesma estrada."""
    im = Image.open(origem).convert('RGB')
    k = im.width / 1280
    im = im.crop((round(x * k), round(y * k), round((x + 800) * k), round((y + 450) * k))).resize((1280, 720), Image.LANCZOS)
    if espelhar:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    im.save(D / f'{nome}.webp', quality=82, method=4)


S = R / 'sprites'


def tarefas():
    for c in HEROIS:
        mago = c == 'mage'
        yield salvar, S / f'poses/{c}-idle-1.png', f'herois/retrato-{c}', 1.0, mago
        for f in sorted((S / 'poses').glob(f'{c}-*.png')):
            if '-attack-' not in f.stem:  # o jogo ataca com os quadros de golpe
                yield salvar, f, f'herois/{f.stem}', 0.5, mago
        for f in sorted((S / 'golpes').glob(f'{c}-golpe-*.png')):
            yield salvar, f, f'herois/{f.stem}', 0.5
        yield salvar, S / f'armas/{c}-nivel-01.png', f'itens/arma-{c}-1'
    yield salvar, S / 'armas/warrior-nivel-05.png', 'itens/arma-warrior-5'
    for n in ('green-slime', 'blue-slime', 'red-slime'):  # os da landing já estão com a borda limpa
        yield salvar, R / f'landing/img/{n}.webp', f'inimigos/{n}'
    for pasta in ('efeitos', 'projeteis'):
        for f in sorted((S / pasta).glob('*.png')):
            if not f.stem.startswith(('gelo', 'veneno')):  # nenhum inimigo da fase 1 usa
                yield salvar, f, f'efeitos/fx-{f.stem}', 0.5
    yield cenario, R / 'artes/batalhas/batalha-1-niveis-01-05-vila.jpeg', 'cenarios/batalha-1'
    # os mesmos recortes estão em LUGARES, em jogo/js/dados.js
    for n, x, y, espelhar in ((2, 480, 80, False), (3, 60, 60, True), (4, 230, 180, True)):
        yield recorte, R / 'artes/batalhas/batalha-1-niveis-01-05-vila.jpeg', f'cenarios/lugar-{n}', x, y, espelhar
    for n, f in ((3, '3-niveis-11-15-mina'), (4, '4-niveis-16-20-montanha'), (6, '6-niveis-26-30-vulcao')):
        yield cenario, R / f'artes/cidades/cidade-{f}.jpeg', f'cenarios/cidade-{n}'
    vila = R / 'artes/cidades/cidade-1-niveis-01-05-vila.jpeg'
    if vila.exists():
        yield cenario, vila, 'cenarios/vila'


if __name__ == '__main__':
    with ProcessPoolExecutor(max_workers=6) as ex:
        for r in [ex.submit(*t) for t in tarefas()]:
            r.result()
    prontos = list(D.rglob('*.webp'))
    print(len(prontos), 'arquivos,', sum(f.stat().st_size for f in prontos) // 1024, 'KB')
