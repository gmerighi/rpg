"""Muda a versão no jogo e no site de uma vez. Uso: python3 ferramentas/versao.py 0.2.0

Antes, escreva a seção da versão no CHANGELOG.md. Depois do commit: git tag -a v0.2.0 -m "Versão 0.2.0" e git push origin main v0.2.0
"""
import re
import sys
from pathlib import Path

R = Path(__file__).resolve().parent.parent
LUGARES = {'jogo/js/versao.js': r"(VERSAO = ')[^']+(')", 'landing/index.html': r'(<span class="versao">)[^<]+(</span>)'}

nova = sys.argv[1] if len(sys.argv) == 2 else ''
if not re.fullmatch(r'\d+\.\d+\.\d+', nova):
    sys.exit(__doc__)
if f'## {nova} ' not in (R / 'CHANGELOG.md').read_text():
    sys.exit(f'Falta a seção "## {nova} (data)" no CHANGELOG.md')
textos = {}
for arq, padrao in LUGARES.items():
    textos[arq], n = re.subn(padrao, rf'\g<1>{nova}\g<2>', (R / arq).read_text())
    if n != 1:
        sys.exit(f'{arq}: esperava 1 lugar com a versão, achei {n}')
for arq, t in textos.items():
    (R / arq).write_text(t)
print('versão', nova)
