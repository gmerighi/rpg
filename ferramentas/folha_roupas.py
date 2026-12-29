"""Monta a folha de poses de cada herói para o Gemini repintar com outra roupa. Uso: uv run --with pillow python ferramentas/folha_roupas.py

Sai em artes/roupas/base-<classe>.png: 13 poses em 3 linhas de 5, todas com o corpo da mesma altura e os pés na mesma linha,
em posições fixas (CELULA). Como o lugar de cada pose é conhecido, a folha repintada se recorta sem procurar nada.
"""
from pathlib import Path

from PIL import Image

R = Path(__file__).resolve().parent.parent
FOLHA, COLUNAS, CELULA = (2688, 1512), 5, (537, 504)
QUADROS = ['idle-1', 'idle-2', 'walk-1', 'walk-2', 'walk-3', *(f'golpe-{i}' for i in range(1, 7)), 'defend-1', 'defend-2']
# altura do corpo em px nos arquivos de sprites/, a mesma usada em combate.js
CORPO = {'warrior': (265, 492), 'mage': (266, 559), 'rogue': (255, 512), 'dwarf': (225, 453)}
ALTO = {'warrior': 330, 'mage': 330, 'rogue': 330, 'dwarf': 310, 'priestess': 330, 'necromancer': 330, 'paladin': 330}


def lugar(i):
    """Ponto dos pés da pose i na folha."""
    return (i % COLUNAS) * CELULA[0] + CELULA[0] // 2, (i // COLUNAS) * CELULA[1] + CELULA[1] - 24


def base(cls):
    folha = Image.new('RGB', FOLHA, (255, 0, 255))
    for i, q in enumerate(QUADROS):
        golpe = q.startswith('golpe')
        im = Image.open(R / f"sprites/{'golpes' if golpe else 'poses'}/{cls}-{q}.png").convert('RGBA')
        k = ALTO[cls] / CORPO[cls][golpe]
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        x, y = lugar(i)
        folha.paste(im, (x - im.width // 2, y - im.height), im)
    return folha


if __name__ == '__main__':
    for cls in CORPO:
        base(cls).save(R / f'artes/roupas/base-{cls}.png')
