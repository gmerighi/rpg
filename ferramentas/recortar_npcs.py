"""Recorta os moradores da vila (grade 2x4 em fundo magenta) e o busto de cada um, para a conversa.
Uso: uv run --with pillow --with numpy python ferramentas/recortar_npcs.py

Sai em jogo/img/npcs/<quem>.webp e retrato-<quem>.webp. Todos saem na mesma escala, então um fica do tamanho certo perto do outro.
"""
from pathlib import Path

import numpy as np
from PIL import Image

R = Path(__file__).resolve().parent.parent
SAIDA = R / 'jogo/img/npcs'
QUEM = ('anciao', 'taverneira', 'aprendiz', 'mercadora', 'maga', 'guarda', 'campones', 'menina')
# onde está o rosto em cada célula: (centro x, topo do busto, lado), em fração da largura e da altura da célula
BUSTOS = {
    'anciao': (0.52, 0.11, 0.52), 'taverneira': (0.47, 0.11, 0.50), 'aprendiz': (0.42, 0.08, 0.50), 'mercadora': (0.40, 0.09, 0.55),
    'maga': (0.52, 0.08, 0.52), 'guarda': (0.42, 0.04, 0.52), 'campones': (0.39, 0.04, 0.52), 'menina': (0.36, 0.12, 0.50),
}


def sem_magenta(im):
    """Alfa pelo quanto o pixel é magenta. Nenhum morador usa roxo, então o que sobrar de rosa (o brilho do frasco) sai todo."""
    px = np.asarray(im.convert('RGB')).astype(float)
    excesso = np.clip(np.minimum(px[..., 0], px[..., 2]) - px[..., 1], 0, None)
    alfa = np.clip((110 - excesso) / (110 - 20), 0, 1)
    px[..., 0] -= excesso
    px[..., 2] -= excesso
    return Image.fromarray(np.dstack([px.clip(0, 255), alfa * 255]).astype(np.uint8), 'RGBA')


def guardar(im, nome, fator):
    im.resize((round(im.width * fator), round(im.height * fator)), Image.LANCZOS).save(SAIDA / f'{nome}.webp', quality=90, method=4)


if __name__ == '__main__':
    SAIDA.mkdir(parents=True, exist_ok=True)
    folha = sem_magenta(Image.open(R / 'artes/npcs-vila.jpeg'))
    w, h = folha.width // 4, folha.height // 2
    for i, quem in enumerate(QUEM):
        celula = folha.crop((i % 4 * w, i // 4 * h, (i % 4 + 1) * w, (i // 4 + 1) * h))
        guardar(celula.crop(celula.getchannel('A').point(lambda a: 255 if a > 24 else 0).getbbox()), quem, 0.45)
        cx, topo, lado = BUSTOS[quem]
        meio, l = cx * w, lado * w
        guardar(celula.crop((round(meio - l / 2), round(topo * h), round(meio + l / 2), round(topo * h + l))), f'retrato-{quem}', 280 / l)
