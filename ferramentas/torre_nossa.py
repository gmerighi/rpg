"""A torre da ponte depois de reconstruída pelo grupo: a dos goblins com os panos azuis e um escudo no lugar da caveira.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/torre_nossa.py
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

I = Path(__file__).resolve().parent.parent / 'jogo/img'

if __name__ == '__main__':
    px = np.asarray(Image.open(I / 'inimigos/torre-arco.webp').convert('RGBA')).astype(float)
    r, g, b, a = (px[..., i] for i in range(4))
    pano = (r > g * 1.75) & (r > b * 1.5) & (r > 70) & (a > 40)  # o vermelho dos trapos; a madeira tem mais verde
    pano = ndimage.binary_opening(pano, iterations=1)
    pano = ndimage.binary_dilation(pano, iterations=2) & (r > g * 1.4) & (r > b * 1.25)
    luz = r[pano] / 255
    px[pano, 0], px[pano, 1], px[pano, 2] = luz * 62, luz * 118, luz * 235
    # a caveira: o que é claro e pouco colorido na metade de cima, da maior mancha
    claro = (np.minimum(np.minimum(r, g), b) > 120) & (a > 200)
    claro[int(len(claro) * .7):] = False
    rot, n = ndimage.label(ndimage.binary_dilation(claro, iterations=4))
    sy, sx = ndimage.find_objects(rot)[int(np.argmax(ndimage.sum(claro, rot, range(1, n + 1))))]
    im = Image.fromarray(px.clip(0, 255).astype('uint8'))
    e = Image.open(I / 'itens/arma-escudo-5.webp').convert('RGBA')
    e = e.crop(e.getbbox())
    alt = round((sy.stop - sy.start) * 1.12)
    e = e.resize((round(e.width * alt / e.height), alt), Image.LANCZOS)
    im.alpha_composite(e, (round((sx.start + sx.stop - e.width) / 2), round((sy.start + sy.stop - e.height) / 2)))
    im.save(I / 'mapa/torre-nossa.webp', quality=88)
    print(im.size, 'caveira em', sx, sy)
