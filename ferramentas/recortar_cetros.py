"""Corta os três cetros da Sacerdotisa de artes/cetros.jpeg. Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_cetros.py
Sai em jogo/img/itens/arma-priestess-<1, 5 ou 10>.webp, do tamanho das outras armas."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

R = Path(__file__).resolve().parent.parent
sys.argv = [sys.argv[0], str(R)]  # recortar.py lê a raiz daqui
sys.path.insert(0, str(Path(__file__).resolve().parent))
from recortar import chroma_magenta  # noqa: E402

cor, alfa = chroma_magenta(np.asarray(Image.open(R / 'artes/cetros.jpeg').convert('RGB')).astype(float))
alfa = np.clip((alfa - 0.55) / 0.35, 0, 1)  # tira o clarão em volta do cetro dourado, que ficaria rosado
largura = alfa.shape[1] // 3
for i, n in enumerate((1, 5, 10)):
    fatia = slice(i * largura, (i + 1) * largura)
    a = alfa[:, fatia]
    g, _ = ndimage.label(a > 0.3)
    maior = ndimage.binary_dilation(g == np.bincount(g.ravel())[1:].argmax() + 1, iterations=2)
    im = Image.fromarray(np.dstack([cor[:, fatia], a * maior * 255]).clip(0, 255).astype('uint8'))
    im = im.crop(im.getbbox())
    im.thumbnail((250, 250), Image.LANCZOS)
    im.save(R / f'jogo/img/itens/arma-priestess-{n}.webp', quality=90, method=6)
    print(n, im.size)
