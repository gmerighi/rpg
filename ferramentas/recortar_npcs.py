"""Recorta os moradores da vila (grade 2x4 em fundo magenta) e o busto de cada um, para a conversa.
Uso: uv run --with pillow --with numpy python ferramentas/recortar_npcs.py

Sai em jogo/img/npcs/<quem>.webp e retrato-<quem>.webp. Todos saem na mesma escala, então um fica do tamanho certo perto do outro.
A Coveira vem à parte (artes/npc-coveira.jpeg, uma figura só) e sai com a mesma altura em pixels dos moradores.
Os das Ruínas vêm numa fileira só (artes/npcs-ruinas.jpeg), e a vela da Coveira, em artes/item-vela.jpeg, sai em jogo/img/itens.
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
ALTURA_COVEIRA = 286  # a da Taverneira tem 280
BUSTO_COVEIRA = (0.49, 0.025, 0.48)  # centro x em fração da largura; topo e lado em fração da altura

# os das Ruínas: centro x do rosto, topo e lado do busto, em fração da largura e da altura da folha
RUINAS = {'estalajadeiro': (0.142, 0.06, 0.30), 'boticaria': (0.377, 0.085, 0.30), 'pedreiro': (0.636, 0.06, 0.32), 'ferreira': (0.873, 0.045, 0.30)}
ALTURA_RUINAS = 292  # a folha inteira na mesma escala: a do mais alto


def sem_magenta(im):
    """Alfa pelo quanto o pixel é magenta. Nenhum morador usa roxo, então o que sobrar de rosa (o brilho do frasco) sai todo."""
    px = np.asarray(im.convert('RGB')).astype(float)
    excesso = np.clip(np.minimum(px[..., 0], px[..., 2]) - px[..., 1], 0, None)
    alfa = np.clip((110 - excesso) / (110 - 20), 0, 1)
    px[..., 0] -= excesso
    px[..., 2] -= excesso
    return Image.fromarray(np.dstack([px.clip(0, 255), alfa * 255]).astype(np.uint8), 'RGBA')


def cortado(im):
    return im.crop(im.getchannel('A').point(lambda a: 255 if a > 24 else 0).getbbox())


def guardar(im, nome, fator):
    im.resize((round(im.width * fator), round(im.height * fator)), Image.LANCZOS).save(SAIDA / f'{nome}.webp', quality=90, method=4)


if __name__ == '__main__':
    SAIDA.mkdir(parents=True, exist_ok=True)
    folha = sem_magenta(Image.open(R / 'artes/npcs-vila.jpeg'))
    w, h = folha.width // 4, folha.height // 2
    for i, quem in enumerate(QUEM):
        celula = folha.crop((i % 4 * w, i // 4 * h, (i % 4 + 1) * w, (i // 4 + 1) * h))
        guardar(cortado(celula), quem, 0.45)
        cx, topo, lado = BUSTOS[quem]
        meio, l = cx * w, lado * w
        guardar(celula.crop((round(meio - l / 2), round(topo * h), round(meio + l / 2), round(topo * h + l))), f'retrato-{quem}', 280 / l)
    arte = sem_magenta(Image.open(R / 'artes/npc-coveira.jpeg'))
    corpo = cortado(arte)
    guardar(corpo, 'coveira', ALTURA_COVEIRA / corpo.height)
    cx, topo, lado = BUSTO_COVEIRA
    meio, l = cx * arte.width, lado * arte.height
    guardar(arte.crop((round(meio - l / 2), round(topo * arte.height), round(meio + l / 2), round(topo * arte.height + l))), 'retrato-coveira', 280 / l)
    folha = sem_magenta(Image.open(R / 'artes/npcs-ruinas.jpeg'))
    w = folha.width // 4
    corpos = {q: cortado(folha.crop((i * w, 0, (i + 1) * w, folha.height))) for i, q in enumerate(RUINAS)}
    fator = ALTURA_RUINAS / max(c.height for c in corpos.values())
    for quem, (cx, topo, lado) in RUINAS.items():
        guardar(corpos[quem], quem, fator)
        meio, l = cx * folha.width, lado * folha.height
        guardar(folha.crop((round(meio - l / 2), round(topo * folha.height), round(meio + l / 2), round(topo * folha.height + l))), f'retrato-{quem}', 280 / l)
    vela = cortado(sem_magenta(Image.open(R / 'artes/item-vela.jpeg')))
    vela.resize((round(vela.width * 256 / vela.height), 256), Image.LANCZOS).save(R / 'jogo/img/itens/vela.webp', quality=90, method=4)
