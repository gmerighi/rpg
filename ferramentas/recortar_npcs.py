"""Recorta os moradores da vila (grade 2x4 em fundo magenta) e o busto de cada um, para a conversa.
Uso: uv run --with pillow --with numpy python ferramentas/recortar_npcs.py

Sai em jogo/img/npcs/<quem>.webp e retrato-<quem>.webp. Todos saem na mesma escala, então um fica do tamanho certo perto do outro.
A Coveira vem à parte (artes/npc-coveira.jpeg, uma figura só) e sai com a mesma altura em pixels dos moradores.
Os das Ruínas vêm numa fileira só (artes/npcs-ruinas.jpeg), e a vela da Coveira, em artes/item-vela.jpeg, sai em jogo/img/itens.
Mina, Montanha, Cidade Arcana e Vulcão também: artes/npcs-<cidade>.jpeg.
`orcs [folha]` recorta só o Orc do fole, o Filhote e a tenda deles.
"""
import sys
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
# as outras cidades, na mesma medida; os da Mina são anões, então saem mais baixos
FILEIRAS = {
    'mina': (236, {'capataz': (0.139, 0.10, 0.36), 'cervejeira': (0.382, 0.105, 0.33), 'cristaleira': (0.62, 0.21, 0.32), 'fundidor': (0.881, 0.11, 0.34)}),
    'montanha': (292, {'sineiro': (0.154, 0.06, 0.30), 'hospedeira': (0.377, 0.09, 0.30), 'ervanaria': (0.642, 0.14, 0.30), 'armeira': (0.873, 0.055, 0.30)}),
    'arcana': (292, {'padeiro': (0.134, 0.075, 0.32), 'anfitria': (0.382, 0.07, 0.30), 'alquimista': (0.637, 0.075, 0.30), 'cuteleiro': (0.88, 0.055, 0.30)}),
    'vulcao': (292, {'porteiro': (0.377, 0.045, 0.30), 'cozinheira': (0.649, 0.145, 0.30)}),
}


# os orcs que ficam na Mina (artes/npcs-orcs.jpeg): o do fole, o filhote e a tenda, na mesma folha
ALTURA_ORC = 310  # o do fole passa dos moradores; o filhote sai na mesma escala, menor que os heróis
ORCS = {'orc-fole': (0.182, 0.115, 0.26), 'filhote': (0.493, 0.495, 0.22)}


def sem_rosa(im, de=0.7):
    """A sombra do chão da tenda veio pintada por cima do magenta e sobra rosada. Terra tem menos azul que verde: nas linhas de baixo,
    o quente com azul demais volta a ser marrom."""
    px = np.asarray(im).astype(float)
    baixo = px[int(im.height * de):]
    r, g, b = baixo[..., 0], baixo[..., 1], baixo[..., 2]
    rosa = (r - g > 18) & (b > g * 0.82)
    baixo[..., 2] = np.where(rosa, g * 0.72, b)
    baixo[..., 0] = np.where(rosa, np.minimum(r, g * 1.4), r)
    return Image.fromarray(px.astype(np.uint8), 'RGBA')


def orcs(arte):
    folha = sem_magenta(Image.open(arte))
    corpos = figuras(folha)
    assert len(corpos) == 3, len(corpos)
    fator = ALTURA_ORC / corpos[0].height
    for corpo, (quem, (cx, topo, lado)) in zip(corpos, ORCS.items()):
        guardar(corpo, quem, fator)
        meio, l = cx * folha.width, lado * folha.height
        guardar(folha.crop((round(meio - l / 2), round(topo * folha.height), round(meio + l / 2), round(topo * folha.height + l))), f'retrato-{quem}', 280 / l)
    guardar(sem_rosa(corpos[2]), 'tenda-orc', 300 / corpos[2].height)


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


def figuras(folha):
    """Uma figura por vez, da esquerda para a direita, separadas pelas colunas vazias: a caneca e a panela passam do meio da célula."""
    cheias = (np.asarray(folha.getchannel('A')) > 60).sum(axis=0) > 2
    bordas = np.flatnonzero(np.diff(np.concatenate([[0], cheias.astype(int), [0]])))
    return [cortado(folha.crop((a, 0, b, folha.height))) for a, b in zip(bordas[::2], bordas[1::2]) if b - a > folha.width * 0.05]


if __name__ == '__main__':
    SAIDA.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:2] == ['orcs']:  # só eles; o segundo argumento é a folha, quando ela não está na cópia
        orcs(Path(sys.argv[2]) if sys.argv[2:] else R / 'artes/npcs-orcs.jpeg')
        sys.exit()
    orcs(R / 'artes/npcs-orcs.jpeg')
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
    for cidade, (altura, gente) in FILEIRAS.items():
        folha = sem_magenta(Image.open(R / f'artes/npcs-{cidade}.jpeg'))
        corpos = figuras(folha)
        assert len(corpos) == len(gente), (cidade, len(corpos))
        fator = altura / max(c.height for c in corpos)
        for corpo, (quem, (cx, topo, lado)) in zip(corpos, gente.items()):
            guardar(corpo, quem, fator)
            meio, l = cx * folha.width, lado * folha.height
            guardar(folha.crop((round(meio - l / 2), round(topo * folha.height), round(meio + l / 2), round(topo * folha.height + l))), f'retrato-{quem}', 280 / l)
    vela = cortado(sem_magenta(Image.open(R / 'artes/item-vela.jpeg')))
    vela.resize((round(vela.width * 256 / vela.height), 256), Image.LANCZOS).save(R / 'jogo/img/itens/vela.webp', quality=90, method=4)
