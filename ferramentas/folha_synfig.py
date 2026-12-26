"""Junta os quadros do Synfig nas folhas que o jogo usa e escreve jogo/js/folhas.js.
Uso: uv run --with pillow python ferramentas/folha_synfig.py <monstro> <pasta dos quadros>
Os quadros têm 640x420, com o meio da arte em x=281 e os pés em y=398 (prototipos/animacao/synfig.py)."""
import glob, json, os, re, sys
from PIL import Image

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEIO, PES = 281, 398
# quais quadros cada movimento usa: mais perto um do outro onde o gesto é rápido
USA = {'orc-berserker': {'parado': [0, 3, 6, 8, 10, 11, 12, 14, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 30, 32, 34], 'fim': 36, 'taxa': 12, 'armar': [2, 5, 7, 9], 'bater': [10, 11, 12, 13]}}


def folha(nome, ims, col):
    caixas = [i.getbbox() for i in ims]; lado = max(max(MEIO - b[0], b[2] - MEIO) for b in caixas) + 2
    alto, baixo = min(b[1] for b in caixas) - 2, max(max(b[3] for b in caixas) + 2, PES)
    w, h = lado * 2, baixo - alto; o = Image.new('RGBA', (w * col, h * -(-len(ims) // col)))
    for i, im in enumerate(ims): o.paste(im.crop((MEIO - lado, alto, MEIO + lado, baixo)), (i % col * w, i // col * h))
    arq = f'{RAIZ}/jogo/img/folhas/{nome}.webp'; o.save(arq, quality=72, method=6, alpha_quality=80); print(nome, o.size, os.path.getsize(arq) // 1024, 'KB')
    return {'w': w, 'h': h, 'pes': round((PES - alto) / h, 4)}


def main(quem, pasta):
    u = USA[quem]; abrir = lambda acao, qs: [Image.open(f'{pasta}/{acao}-{q:04d}.png').convert('RGBA') for q in qs]
    parado = folha(f'{quem}-parado', abrir('parado', u['parado']), 6) | {'ms': [round((b - a) * 1000 / u['taxa']) for a, b in zip(u['parado'], u['parado'][1:] + [u['fim']])]}
    golpe = folha(f'{quem}-golpe', abrir('golpe', u['armar'] + u['bater']), 4) | {'armar': len(u['armar']), 'bater': len(u['bater'])}
    arq = f'{RAIZ}/jogo/js/folhas.js'; s = open(arq, encoding='utf8').read(); linha = f"  '{quem}': {json.dumps({'parado': parado, 'golpe': golpe})},\n"
    s = re.sub(rf"  '{quem}': .*\n", '', s).replace('export const FOLHAS = {\n', 'export const FOLHAS = {\n' + linha); open(arq, 'w', encoding='utf8').write(s)


main(*sys.argv[1:3])
