"""Recorta as roupas 15 e 25 de cada herói, a partir de artes/roupas, e monta as prévias.
Uso: uv run --with pillow --with numpy --with scipy python ferramentas/recortar_roupas_15_25.py [classe ...]
     [--artes <raiz com artes/>] [--saida <raiz de gravação>] [--previas <pasta>]

Sai em jogo/img/vestido/<classe>-<parte>-<15 ou 25>.webp. As peças 1, 5 e 10 que já estão no jogo servem de molde e só são lidas.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

R = Path(__file__).resolve().parent.parent
V = R / 'jogo/img/vestido'  # as peças que já estão no jogo
ARTES, SAIDA, PREVIAS = R, V, None  # `configurar` troca
sys.path.insert(0, str(Path(__file__).resolve().parent))
_argv, sys.argv = sys.argv, [sys.argv[0], str(R)]  # recortar.py lê a raiz daqui
import recortar_roupas as rr  # noqa: E402
from recortar import chroma_magenta  # noqa: E402
from folha_roupas import lugar  # noqa: E402

sys.argv = _argv
NIVEIS = (15, 25)
# as mesmas partes que cada herói tem hoje em jogo/img/vestido
PARTES = {
    'warrior': ['cabeca', 'corpo', 'maos', 'pernas', 'pes'],
    'dwarf': ['cabeca', 'corpo', 'maos', 'pernas', 'pes'],
    'rogue': ['cabeca', 'corpo', 'maos', 'pernas', 'pes'],
    'mage': ['cabeca', 'corpo', 'pes'],
    'priestess': ['cabeca', 'corpo', 'maos', 'pes'],
    'necromancer': ['cabeca', 'corpo', 'maos', 'pes'],
}
NUM = {nome: c for c, nome in rr.NOMES.items()}
K = rr.K
W, H = round(537 * K), round(504 * K)


def celula(i):
    x, y = (round(v * K) for v in lugar(i))
    return np.s_[max(0, y - H + 14):y + 14, max(0, x - W // 2):x + W // 2], y


def configurar(artes, saida, previas):
    global ARTES, SAIDA, PREVIAS
    ARTES, SAIDA, PREVIAS = artes.resolve(), saida.resolve() / 'jogo/img/vestido', previas
    rr.R = ARTES  # só leitura: partes-*.jpeg e pronta-*.jpeg
    SAIDA.mkdir(parents=True, exist_ok=True)
    if PREVIAS:
        PREVIAS.mkdir(parents=True, exist_ok=True)


def soltos(m, minimo):
    """Pedaços de `m` menores que `minimo` px."""
    g, _ = ndimage.label(m, structure=np.ones((3, 3)))
    areas = np.bincount(g.ravel())
    return (g > 0) & (areas[g] < minimo)


def ajustar(cls, n, rot, cor, alfa):
    rot = rot.copy()
    forte = alfa > 0.05
    # ponta de ombreira, asa ou gola que caiu na peça vizinha: pedaço solto vira do tronco
    for nome, minimo in (('cabeca', 260), ('maos', 25), ('pernas', 40), ('pes', 40)):
        rot[soltos((rot == NUM[nome]) & forte, minimo)] = rr.CORPO
    if cls == 'rogue':  # o desenho atual do recorte joga o braço que puxa o arco no tronco: vale a divisa das peças que já estão no jogo
        luva = ndimage.binary_erosion(antigo('rogue', 'maos', (5,)), iterations=1)
        for i in (2, 7, 8, 9):
            cel, _ = celula(i)
            zona = rot[cel]
            zona[luva[cel] & (zona == rr.CORPO)] = rr.MAOS
    if cls == 'rogue' and n == 25:  # o casaco comprido: o vermelho e o dourado fora das botas são do tronco, a calça fica nas pernas
        r, g, b = (cor[..., k] for k in range(3))
        botas = ndimage.binary_dilation(antigo('rogue', 'pes', (5, 10)), iterations=1)
        for i in range(13):  # as joelheiras das botas atuais não contam: ali passa o casaco
            cel, y = celula(i)
            botas[cel][:max(0, y - 46 - cel[0].start)] = False
        baixo = np.isin(rot, (rr.PERNAS, rr.PES))
        aba = (((r > 45) & (r - g > 18) & ~botas) | ((r > 150) & (r - b > 80))) & baixo & (alfa > 0.05)
        contorno = ndimage.binary_dilation(aba, iterations=2) & baixo & (cor.max(-1) < 70) & ~botas
        rot[aba | contorno] = rr.CORPO
    if cls in ('mage', 'necromancer'):  # barra da roupa longa que caiu no pé: a bota tem a forma das botas atuais
        forma = antigo(cls, 'pes', (1,) if cls == 'mage' else (1, 5, 10))
        rot[(rot == rr.PES) & ~ndimage.binary_dilation(forma, iterations=1 if cls == 'mage' else 2)] = rr.CORPO
    if cls == 'mage':  # barra azul ou roxa por cima do cano da bota: é da roupa
        azul = (cor[..., 2] - cor[..., 0] > 15) & (cor.max(-1) > 55)
        for i in range(13):
            cel, y = celula(i)
            zona = rot[cel]
            alto = np.arange(zona.shape[0])[:, None] + cel[0].start < y - 19
            zona[(zona == rr.PES) & azul[cel] & alto] = rr.CORPO
    if cls in ('warrior', 'dwarf'):  # fiapo de ombreira preso no elmo
        m = (rot == rr.CABECA) & forte
        fica = ndimage.binary_dilation(ndimage.binary_opening(m, iterations=1), iterations=2)
        rot[m & ~fica] = rr.CORPO
    if cls == 'dwarf':  # ponta de ombreira ao lado do elmo: abaixo dele, nada passa da largura do elmo
        for i in range(13):
            cel, _ = celula(i)
            zona = rot[cel]
            ys, xs = np.nonzero((zona == rr.CABECA) & forte[cel])
            alto = ys < ys.min() + 32
            col = np.arange(zona.shape[1])
            fora = (col < xs[alto].min() - 3) | (col > xs[alto].max() + 3)
            zona[(zona == rr.CABECA) & fora[None, :]] = rr.CORPO
    return rot


def antigo(cls, nome, niveis):
    """Onde as peças que já estão no jogo têm desenho."""
    return np.logical_or.reduce([np.asarray(Image.open(V / f'{cls}-{nome}-{n}.webp').convert('RGBA'))[..., 3] > 128 for n in niveis])


# Onde a adaga vem pintada por cima da roupa (as mesmas caixas de segunda_mao_vestida.py, px a partir dos pés)
ADAGA = {0: (-70, -100, -2, -56), 1: (-84, -98, -20, -56), 3: (-50, -100, 16, -58)}


def tapar_adaga(rot, cor, alfa):
    """Sem item na segunda mão, o lugar da adaga pintada ficava furado: preenche com a cor vizinha, só dentro da silhueta."""
    px = np.asarray(Image.open(ARTES / 'artes/roupas/partes-rogue.jpeg').convert('RGB').resize(rr.TAM, Image.BOX))
    arma = ndimage.binary_dilation(px.min(-1) > 190, iterations=2)
    corpo = (alfa > 0.5) & ~arma
    dentro = ndimage.binary_closing(corpo, iterations=8)
    furo = np.zeros_like(arma)
    for i, (x0, y0, x1, y1) in ADAGA.items():
        x, y = pes_js(i)
        furo[y + y0:y + y1, x + x0:x + x1] = True
    furo &= arma & dentro
    perto = ndimage.distance_transform_edt(~corpo, return_distances=False, return_indices=True)
    cor, alfa, rot = cor.copy(), alfa.copy(), rot.copy()
    cor[furo], rot[furo], alfa[furo] = cor[tuple(perto)][furo], rot[tuple(perto)][furo], 1
    return rot, cor, alfa


def ponta_do_casaco(rot, cor, alfa):
    r, g, b = (cor[..., k] for k in range(3))
    perto = ndimage.binary_dilation(rot == rr.PES, iterations=1) & (alfa > 0.05)  # o mesmo 1 px da peça
    ouro = (r > 115) & (r - g > 30) & (r - b > 45) & perto
    return ndimage.binary_dilation(ouro, iterations=2) & perto & (((r - g > 25) & (r > 60)) | (cor.max(-1) < 60))


def calca_limpa(cor, rot, alfa):
    """A calça do 25 é a do 10, inteira, na cor da calça nova (o casaco a escondia). Nenhum pixel do casaco entra."""
    velha = np.asarray(Image.open(V / 'rogue-pernas-10.webp').convert('RGBA')).astype(float)
    joelho = np.array(Image.open(V / 'rogue-pes-10.webp').convert('RGBA')).astype(float)
    for i in range(13):  # das botas do 10 só a joelheira, que fica acima do cano da bota nova
        cel, y = celula(i)
        joelho[cel][max(0, y - 40 - cel[0].start):, :, 3] = 0
    velha = np.where((velha[..., 3] > joelho[..., 3])[..., None], velha, joelho)
    pano = (alfa > 0.9) & (rot == rr.PERNAS) & (np.ptp(cor, axis=-1) < 25) & (cor.max(-1) > 45) & (cor.max(-1) < 110)
    tom = np.median(cor[pano], axis=0)
    luz = velha[..., :3].mean(-1)
    luz = luz / np.median(luz[velha[..., 3] > 240])
    tinta = np.clip(tom * np.clip(luz, 0.4, 1.3)[..., None], 0, 255)
    a = velha[..., 3]
    cheio = a > 128
    falha = ndimage.binary_closing(cheio, iterations=4) & ~cheio  # os dentes que a adaga deixou na calça do 10
    perto = ndimage.distance_transform_edt(~cheio, return_distances=False, return_indices=True)
    tinta[falha], a = tinta[tuple(perto)][falha], np.where(falha, 255, a)
    return Image.fromarray(np.dstack([tinta, a]).astype('uint8'))


def botas_limpas(nova, calca):
    """Do cano para baixo, só o que cabe nas botas atuais; na altura do joelho, a mesma calça limpa."""
    forma = ndimage.binary_dilation(antigo('rogue', 'pes', (5, 10)), iterations=1)
    bota, joelho = nova.copy(), np.array(calca)
    for i in range(13):
        cel, y = celula(i)
        corte = max(0, y - 46 - cel[0].start)
        bota[cel][:corte, :, 3] = 0
        joelho[cel][y - 30 - cel[0].start:, :, 3] = 0
    bota[~forma, 3] = 0
    r, g, b = (bota[..., k].astype(int) for k in range(3))
    velha = np.array(Image.open(V / 'rogue-pes-10.webp').convert('RGBA')).astype(float)
    couro = (bota[..., 3] > 240) & (bota[..., :3].max(-1) > 40) & (r - b < 40)
    tom = np.median(bota[..., :3][couro], axis=0)
    luz = velha[..., :3].mean(-1)
    luz = luz / np.median(luz[velha[..., 3] > 240])
    velha[..., :3] = np.clip(tom * np.clip(luz, 0.4, 1.3)[..., None], 0, 255)
    for i in range(13):  # embaixo, a bota do 10 inteira na cor desta: é o que aparece onde o casaco passava por cima
        cel, y = celula(i)
        velha[cel][:max(0, y - 46 - cel[0].start), :, 3] = 0
    bota[soltos(bota[..., 3] > 12, 40), 3] = 0
    joelho[~antigo('rogue', 'pes', (10,)), 3] = 0
    base = Image.alpha_composite(Image.fromarray(joelho), Image.fromarray(velha.astype('uint8')))
    return Image.alpha_composite(base, Image.fromarray(bota))


def sobra_do_casaco(rot, cor, alfa):
    """Barra, forro e contorno do casaco que ficaram com o rótulo de perna ou de pé: vão para o tronco."""
    r, g, b = (cor[..., k] for k in range(3))
    botas = ndimage.binary_dilation(antigo('rogue', 'pes', (5, 10)), iterations=1)
    for i in range(13):
        cel, y = celula(i)
        botas[cel][:max(0, y - 46 - cel[0].start)] = False
    zona = ndimage.binary_dilation(np.isin(rot, (rr.PERNAS, rr.PES)), iterations=1) & (alfa > 0.05) & ~botas
    pano = zona & (r > 45) & (r - g > 15)
    return pano | (ndimage.binary_dilation(pano, iterations=2) & zona & (cor.max(-1) < 70))


def cano_escondido(nova):
    velha = np.asarray(Image.open(V / 'mage-pes-1.webp').convert('RGBA')).astype(float)
    cor = np.median(nova[..., :3][(nova[..., 3] > 240) & (nova[..., :3].max(-1) > 40)], axis=0)
    luz = velha[..., :3].mean(-1)
    luz = luz / np.median(luz[velha[..., 3] > 240])
    return Image.fromarray(np.dstack([np.clip(cor * np.clip(luz, 0.4, 1.3)[..., None], 0, 255), velha[..., 3]]).astype('uint8'))


def recortar(cls):
    base = rr.partes(cls)
    for n in NIVEIS:
        img = Image.open(ARTES / f'artes/roupas/pronta-{cls}-{n}.jpeg').convert('RGB').resize(rr.TAM, Image.LANCZOS)
        cor, alfa = chroma_magenta(np.asarray(img).astype(float))
        cor = rr.dourar(cls, cor)
        alfa = np.where((alfa > 0.05) & ~soltos(alfa > 0.05, 41), alfa, 0)  # poeira do fundo
        rot = ajustar(cls, n, base, cor, alfa)
        if cls == 'rogue':
            rot, cor, alfa = tapar_adaga(rot, cor, alfa)
        for nome in PARTES[cls]:
            c = NUM[nome]
            if cls == 'necromancer' and c in (rr.CORPO, rr.MAOS):
                m, tom = rr.mascara(cls, c, 10, rot, cor)  # como no 10: o antebraço vai no corpo e a braçadeira é peça à parte
            else:
                m, tom = ndimage.binary_dilation(rot == c, iterations=1), cor
            tinta = tom
            if cls == 'rogue' and n == 25 and nome in ('corpo', 'pes'):  # a ponta do casaco cai por cima da bota
                aba = ponta_do_casaco(rot, cor, alfa)
                if nome == 'corpo':
                    m = m | aba | sobra_do_casaco(rot, cor, alfa)
                else:  # o que é casaco sai da bota: botas_limpas completa por baixo
                    m = m & ~aba
            a = alfa * m
            # depois do 1 px: o que ficou solto e miúdo não é da peça
            a[soltos(a > 0.05, 120 if nome == 'cabeca' else 40 if nome in ('pernas', 'pes') else 12)] = 0
            peca = Image.fromarray(np.dstack([tinta, a * 255]).clip(0, 255).astype('uint8'))
            if cls == 'mage':  # o mesmo remendo do idle-2 das peças atuais, para as misturas baterem
                w, h = round(537 * K), round(504 * K)
                p = peca.crop((0, 0, w, h - 14)).resize((w, h - 17), Image.LANCZOS)
                peca.paste((0, 0, 0, 0), (w, 0, w * 2, h))
                peca.paste(p, (w, 3))
            if cls == 'rogue' and n == 25 and nome == 'pernas':
                peca = calca_limpa(cor, rot, alfa)
            if cls == 'rogue' and n == 25 and nome == 'pes':
                peca = botas_limpas(np.asarray(peca), calca_limpa(cor, rot, alfa))
            if cls == 'mage' and nome == 'pes':  # o cano que a barra escondia: a bota atual por baixo, na cor da nova
                peca = Image.alpha_composite(cano_escondido(np.asarray(peca)), peca)
            peca.save(SAIDA / f'{cls}-{nome}-{n}.webp', quality=86, method=4)


# ---- prévia: a mesma montagem de jogo/js/vestido.js ----
ORDEM = ['pernas', 'pes', 'corpo', 'cabeca', 'maos']
BRACO = {
    'warrior': ([(19, -151), (34, -150), (49, -124), (67, -94), (64, -72), (46, -72), (38, -92), (27, -108), (19, -126)],
                {0: (-5, 0, True), 1: (-6, 0, True), 11: (-3, 9, False), 12: (-5, 10, False)}),
    'dwarf': ([(31, -137), (46, -135), (58, -116), (70, -100), (80, -72), (73, -52), (54, -53), (44, -80), (35, -94), (29, -115)],
              {0: (-11, 1, True), 1: (-8, 0, True), 3: (-4, -1, True), 4: (-6, 2, True), 11: (-6, 13, False), 12: (-12, 14, False)}),
}
APOIO = {'warrior': 'warrior-apoio-escudo-10', 'dwarf': 'dwarf-apoio-escudo-10', 'rogue': 'rogue-apoio-adaga-5', 'mage': 'mage-apoio-orbe'}
PUNHO = {'warrior': '1', 'dwarf': '1', 'rogue': '1', 'mage': '1', 'priestess': '1', 'necromancer': '1'}


def pes_js(i):
    return round(((i % 5) * 537 + 268) * K), round((i // 5 * 504 + 480) * K + 2)


def emprestar(folha, cls):
    if cls not in BRACO:
        return
    forma, poses = BRACO[cls]
    orig = folha.copy()
    x0, y0 = pes_js(2)
    for i, (dx, dy, apagar) in poses.items():
        x, y = pes_js(i)
        clip = Image.new('L', folha.size)
        ImageDraw.Draw(clip).polygon([(x + dx + a, y + dy + b) for a, b in forma], fill=255)
        mov = Image.new('RGBA', folha.size)
        mov.paste(orig, (x + dx - x0, y + dy - y0))
        atual = Image.new('RGBA', folha.size) if apagar else folha
        novo = Image.alpha_composite(atual, mov) if apagar else Image.alpha_composite(mov, atual)
        folha.paste(novo, (0, 0), clip)


def peca(cls, nome, n):
    for p in (SAIDA, V):
        f = p / f'{cls}-{nome}-{n}.webp'
        if f.exists():
            return Image.open(f).convert('RGBA')
    return None


def vestir(cls, niveis, apoio):
    folha = Image.new('RGBA', rr.TAM)
    for nome in ORDEM:
        if nome not in PARTES[cls]:
            continue
        im = peca(cls, nome, niveis[nome]) or peca(cls, nome, 1)
        folha.alpha_composite(im)
    emprestar(folha, cls)
    if apoio and cls in APOIO:
        folha.alpha_composite(Image.open(V / f'{APOIO[cls]}.webp').convert('RGBA'))
    folha.alpha_composite(Image.open(V / f'{cls}-punho-{PUNHO[cls]}.webp').convert('RGBA'))
    return folha


def casos(cls):
    tudo = lambda n: {p: n for p in PARTES[cls]}
    def mist(cab, cor, mao, per, pe):
        return dict(cabeca=cab, corpo=cor, maos=mao, pernas=per, pes=pe)
    return [('15', tudo(15), False), ('25', tudo(25), False), ('10', tudo(10), False),
            ('cab15 + 1', mist(15, 1, 1, 1, 1), True), ('corpo25, cab1, resto 5', mist(1, 25, 5, 5, 5), False),
            ('cab25 corpo10 m/p/pes 15', mist(25, 10, 15, 15, 15), True), ('corpo15 cab5, resto 25', mist(5, 15, 25, 25, 25), False),
            ('corpo1, m/p/pes 25', mist(1, 1, 25, 25, 25), False)]


def previa(cls, poses=(0, 3, 6, 8, 9, 12), nome='previa', escala=1.0, linhas=None):
    cw, ch = 270, 300
    lista = [c for i, c in enumerate(casos(cls)) if linhas is None or i in linhas]
    o = Image.new('RGB', (cw * len(poses), ch * len(lista)), (70, 95, 75))
    d = ImageDraw.Draw(o)
    for j, (rotulo, niveis, apoio) in enumerate(lista):
        f = vestir(cls, niveis, apoio)
        for i, p in enumerate(poses):
            x, y = pes_js(p)
            c = f.crop((x - cw // 2, y - ch + 8, x + cw // 2, y + 8))
            o.paste(c, (i * cw, j * ch), c)
        d.text((4, j * ch + 4), rotulo, fill=(255, 255, 255))
    if escala != 1:
        o = o.resize((round(o.width * escala), round(o.height * escala)), Image.LANCZOS)
    o.save(PREVIAS / f'{nome}-{cls}.jpg', quality=90)


def farrapos(cls, menor=60):
    """Componentes de poucos pixels que só aparecem como sujeira nas misturas. Sai o que outra peça do conjunto já cobre
    ou o que flutua solto; o que fecha buraco no conjunto completo fica."""
    for n in (15, 25):
        arq = {p: SAIDA / f'{cls}-{p}-{n}.webp' for p in PARTES[cls]}
        a = {p: np.array(Image.open(f).convert('RGBA')) for p, f in arq.items()}
        for p in ('corpo', 'maos', 'pernas'):
            if p not in a:
                continue
            tem = a[p][..., 3] > 40
            outras = np.zeros(tem.shape, bool)
            for q in a:
                if q != p:
                    outras |= a[q][..., 3] > 128
            g, _ = ndimage.label(tem, structure=np.ones((3, 3)))
            fora = 0
            for i, caixa in enumerate(ndimage.find_objects(g), 1):
                caixa = tuple(slice(max(0, s.start - 3), s.stop + 3) for s in caixa)
                m = g[caixa] == i
                if m.sum() >= menor:
                    continue
                anel = ndimage.binary_dilation(m, iterations=2) & ~m
                if outras[caixa][m].mean() >= .8 or (outras | tem)[caixa][anel].mean() < .3:
                    a[p][caixa][ndimage.binary_dilation(m) & ((g[caixa] == i) | (g[caixa] == 0))] = 0
                    fora += 1
            if fora:
                Image.fromarray(a[p]).save(arq[p], quality=86, method=4)
                print(cls, p, n, 'farrapos fora:', fora)


def argumentos(descricao):
    a = argparse.ArgumentParser(description=descricao.split('\n')[0])
    a.add_argument('--artes', type=Path, default=R, help='raiz que tem artes/ e sprites/')
    a.add_argument('--saida', type=Path, default=R, help='raiz onde gravar jogo/img')
    a.add_argument('--previas', type=Path, help='pasta das prévias; sem ela, não são montadas')
    return a


if __name__ == '__main__':
    a = argumentos(__doc__)
    a.add_argument('classes', nargs='*', metavar='classe', help=', '.join(PARTES))
    a = a.parse_args()
    configurar(a.artes, a.saida, a.previas)
    for cls in a.classes or PARTES:
        recortar(cls)
        if cls in ('rogue', 'necromancer'):
            farrapos(cls)
        if PREVIAS:
            previa(cls)
        print(cls, 'ok')
