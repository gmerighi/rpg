"""Converte as artes para a landing (WebP). Uso: uv run --with pillow python ferramentas/preparar_landing.py"""
from pathlib import Path
from PIL import Image

R = Path(__file__).resolve().parent.parent; D = R / 'landing/img'; D.mkdir(parents=True, exist_ok=True)
for f in [*sorted((R / 'artes/cidades').glob('*.jpeg')), *sorted((R / 'artes/batalhas').glob('*.jpeg'))]:
    im = Image.open(f).convert('RGB'); n = '-'.join(f.stem.split('-')[:2])
    im.resize((1920, 1080), Image.LANCZOS).save(D / f'{n}.webp', quality=74, method=6)
CHEFES = 'red-slime goblin-mage two-handed-skeleton iron-golem orc-shaman glacier-golem dark-paladin magma-elemental death-reaper skeleton-mage'.split()
MENORES = 'green-slime blue-slime goblin-scout hopper-goblin skeleton-warrior stone-golem moss-golem orc-warrior orc-berserker ghost-wraith ice-elemental dark-knight fire-elemental blue-flame-elemental'.split()
arqs = [(R / f'sprites/inimigos/{n}.png', n, 2) for n in CHEFES] + [(R / f'sprites/inimigos/{n}.png', n, 1) for n in MENORES]
arqs += [(R / f'sprites/poses/{h}-idle-1.png', h, 2) for h in ('warrior', 'mage', 'rogue', 'dwarf')]
for f, n, k in arqs:
    refeito = R / f'videos/intro/assets/{f.name}'
    im = Image.open(refeito if refeito.exists() else f).convert('RGBA')
    if n in ('death-reaper', 'red-slime', 'mage'):   # restos azulados do fundo que o recorte deixou
        px = im.load()
        for y in range(im.height * 2 // 3 if n == 'mage' else 0, im.height):
            for x in range(im.width):
                r, g, b, a = px[x, y]
                if a and g > r + 14 and b > r + 14 and abs(g - b) < 45: px[x, y] = (0, 0, 0, 0)
    if k > 1: im = im.resize((im.width * k, im.height * k), Image.LANCZOS)
    im.save(D / f'{n}.webp', quality=82, method=6)
    print(n, im.size)
