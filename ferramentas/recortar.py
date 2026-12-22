"""Recorta os sprites das folhas do Gemini e remove o fundo quadriculado.

Uso: uv run --with pillow --with numpy --with scipy python -I ferramentas/recortar.py <pasta do rpg>

Fundo: a partir da borda de cada célula, inunda os pixels parecidos com o fundo;
o contorno escuro dos desenhos segura a inundação. O resto vira sprite.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

RAIZ = Path(sys.argv[1])
ARTES = RAIZ / "artes"
SAIDA = RAIZ / "sprites"

CLASSES = ["warrior", "mage", "rogue", "dwarf"]
NIVEIS = [1, 5, 10, 15, 20, 25, 30]
X_NIVEIS = [311, 644, 976, 1306, 1638, 1970, 2301, 2635]  # bordas das colunas de nível

FOLHAS = {
    "armaduras": dict(arquivo="armaduras-progressao-nivel-1-a-30.jpeg",
                      ys=[216, 530, 847, 1163, 1461], xs=X_NIVEIS),
    "armas": dict(arquivo="armas-progressao-nivel-1-a-30.jpeg",
                  ys=[264, 564, 864, 1163, 1461], xs=X_NIVEIS),
}
POSES = dict(arquivo="personagens-poses-animacao.jpeg",
             ys=[216, 530, 847, 1163, 1461],
             grupos=[("idle", 269, 762, 2), ("walk", 762, 1389, 3),
                     ("attack", 1389, 2106, 3), ("defend", 2106, 2607, 2)])

MARGEM = 7        # pula a linha da grade
TOL = 34          # distância de cor aceita como fundo
TOL_ILHA = 12     # ilha isolada só sai se for praticamente a cor do fundo


def mascara_sprite(cel, tol_ilha=None, tol=None):
    """True onde é desenho. cel: array HxWx3 float."""
    borda = np.concatenate([cel[:4].reshape(-1, 3), cel[-4:].reshape(-1, 3),
                            cel[:, :4].reshape(-1, 3), cel[:, -4:].reshape(-1, 3)])
    # o fundo tem vários tons (quadro, linha fina, transição): usa os quantis da borda como amostras
    lum = borda.mean(1)
    amostras = [borda[(lum >= np.quantile(lum, a)) & (lum <= np.quantile(lum, b))].mean(0)
                for a, b in zip(np.linspace(0, 1, 9)[:-1], np.linspace(0, 1, 9)[1:])]
    dist = np.min([np.linalg.norm(cel - c, axis=2) for c in amostras], axis=0)
    parecido = dist < (tol or TOL)
    rotulos, _ = ndimage.label(parecido)
    nas_bordas = np.unique(np.concatenate([rotulos[0], rotulos[-1], rotulos[:, 0], rotulos[:, -1]]))
    fundo = np.isin(rotulos, nas_bordas[nas_bordas > 0])
    # ilhas de fundo cercadas por brilho/efeito não são alcançadas pela inundação:
    # remove as grandes que são quase idênticas ao fundo
    ilhas, n = ndimage.label((dist < (tol_ilha or TOL_ILHA)) & ~fundo)
    if n:
        areas = ndimage.sum(np.ones_like(ilhas), ilhas, range(1, n + 1))
        grandes = [i + 1 for i, a in enumerate(areas) if a >= 600]
        fundo |= np.isin(ilhas, grandes)
    return ndimage.binary_opening(~fundo, iterations=1)


def componentes(mask, minimo_rel=0.03):
    rot, n = ndimage.label(mask)
    if n == 0:
        return rot, []
    areas = ndimage.sum(mask, rot, range(1, n + 1))
    corte = areas.max() * minimo_rel
    return rot, [i + 1 for i, a in enumerate(areas) if a >= corte]


def png(img, mask, caixa=None):
    a = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    rgba = Image.fromarray(img.astype(np.uint8)).convert("RGBA")
    rgba.putalpha(a)
    return rgba.crop(caixa or rgba.getbbox())


def recortar_folha(nome, cfg, catalogo):
    img = np.asarray(Image.open(ARTES / cfg["arquivo"]).convert("RGB")).astype(float)
    pasta = SAIDA / nome
    pasta.mkdir(parents=True, exist_ok=True)
    for r, classe in enumerate(CLASSES):
        y0, y1 = cfg["ys"][r] + MARGEM, cfg["ys"][r + 1] - MARGEM
        for c, nivel in enumerate(NIVEIS):
            x0, x1 = cfg["xs"][c] + MARGEM, cfg["xs"][c + 1] - MARGEM
            cel = img[y0:y1, x0:x1]
            # o vão entre o arco e a corda é fundo fechado: limpa com folga só nos arcos
            mask = mascara_sprite(cel, TOL if (nome, classe) == ("armas", "rogue") else None)
            rot, keep = componentes(mask, 0.04 if nome == "armas" else 0.02)
            if nome == "armas":
                # o nome escrito fica no canto inferior direito: descarta o que cabe todo ali
                h, w = mask.shape
                caixas = ndimage.find_objects(rot)
                keep = [i for i in keep
                        if not (caixas[i - 1][0].start > .62 * h and caixas[i - 1][1].start > .28 * w)]
            mask = np.isin(rot, keep)
            arq = f"{classe}-nivel-{nivel:02d}.png"
            png(cel, mask).save(pasta / arq)
            catalogo[nome].append(dict(classe=classe, nivel=nivel, arquivo=f"sprites/{nome}/{arq}"))


def recortar_poses(catalogo):
    img = np.asarray(Image.open(ARTES / POSES["arquivo"]).convert("RGB")).astype(float)
    pasta = SAIDA / "poses"
    pasta.mkdir(parents=True, exist_ok=True)
    for r, classe in enumerate(CLASSES):
        y0, y1 = POSES["ys"][r] + MARGEM, POSES["ys"][r + 1] - MARGEM
        quadros_classe = {}
        for pose, gx0, gx1, n in POSES["grupos"]:
            x0, x1 = gx0 + MARGEM, gx1 - MARGEM
            cel = img[y0:y1, x0:x1]
            mask = mascara_sprite(cel)
            rot, keep = componentes(mask, 0.01)
            largura = (x1 - x0) / n
            # cada componente vai para o quadro onde está o seu centro
            centros = ndimage.center_of_mass(mask, rot, keep)
            quadros = []
            for k in range(n):
                ids = [i for i, (cy, cx) in zip(keep, centros) if int(cx // largura) == k]
                quadros.append(np.isin(rot, ids))
            quadros_classe[pose] = (cel, quadros)
        # mesma tela para todos os quadros da classe, alinhados pelos pés (base) e centro
        caixas = []
        for cel, qs in quadros_classe.values():
            for q in qs:
                ys, xs = np.nonzero(q)
                caixas.append((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
        W = max(b[2] - b[0] for b in caixas) + 8
        H = max(b[3] - b[1] for b in caixas) + 8
        for pose, (cel, qs) in quadros_classe.items():
            lista = []
            for k, q in enumerate(qs):
                sp = png(cel, q)
                tela = Image.new("RGBA", (W, H))
                tela.paste(sp, ((W - sp.width) // 2, H - 4 - sp.height), sp)
                arq = f"{classe}-{pose}-{k + 1}.png"
                tela.save(pasta / arq)
                lista.append(f"sprites/poses/{arq}")
            catalogo["poses"].append(dict(classe=classe, pose=pose, quadros=lista))


INIMIGOS = {
    "inimigos-nivel-01-10.jpeg": (1, [["green-slime", "blue-slime", "red-slime"],
                                     ["goblin-scout", "goblin-mage", "hopper-goblin"],
                                     ["skeleton-warrior", "two-handed-skeleton", "skeleton-mage"]]),
    "inimigos-nivel-11-20.jpeg": (11, [["orc-warrior", "orc-berserker", "orc-shaman"],
                                      ["stone-golem", "moss-golem", "iron-golem"],
                                      ["ghost-wraith", "banshee", "shadow-stalker"]]),
    "inimigos-nivel-21-30.jpeg": (21, [["dark-knight", "dark-paladin", "death-reaper"],
                                      ["fire-elemental", "magma-elemental", "blue-flame-elemental"],
                                      ["ice-elemental", "frost-mage-elemental", "glacier-golem"]]),
}
X_INIMIGOS = [402, 1148, 1892, 2635]
Y_INIMIGOS = [141, 581, 1023, 1461]


def recortar_inimigos(catalogo):
    pasta = SAIDA / "inimigos"
    pasta.mkdir(parents=True, exist_ok=True)
    for arquivo, (nivel, linhas) in INIMIGOS.items():
        img = np.asarray(Image.open(ARTES / arquivo).convert("RGB")).astype(float)
        for r, nomes in enumerate(linhas):
            y0, y1 = Y_INIMIGOS[r] + MARGEM, Y_INIMIGOS[r + 1] - MARGEM
            for c, nome in enumerate(nomes):
                x0, x1 = X_INIMIGOS[c] + MARGEM, X_INIMIGOS[c + 1] - MARGEM
                cel = img[y0:y1, x0:x1]
                # o Shadow Stalker é roxo-escuro translúcido, quase da cor do fundo
                mask = (mascara_sprite(cel, tol_ilha=16, tol=14) if nome == "shadow-stalker" else mascara_sprite(cel))
                rot, keep = componentes(mask, 0.01)
                # o nome escrito fica na faixa de baixo da célula
                h = mask.shape[0]
                caixas = ndimage.find_objects(rot)
                keep = [i for i in keep if caixas[i - 1][0].start < .80 * h]
                arq = f"{nome}.png"
                png(cel, np.isin(rot, keep)).save(pasta / arq)
                catalogo["inimigos"].append(dict(nome=nome, faixa=nivel, arquivo=f"sprites/inimigos/{arq}"))


# Folhas de golpe geradas com fundo magenta (#FF00FF): uma linha de N quadros por classe.
GOLPES = {"warrior": ("golpe-warrior.jpeg", 6), "mage": ("golpe-mage.jpeg", 6),
          "rogue": ("golpe-rogue.jpeg", 6), "dwarf": ("golpe-dwarf.jpeg", 6)}


def chroma_magenta(img):
    """Alfa suave pelo quanto o pixel é magenta, e tira o rosa que vazou no brilho."""
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    magenta = np.minimum(r, b) - g                      # alto no fundo, baixo no desenho
    alfa = np.clip((200 - magenta) / (200 - 90), 0, 1)  # >=200 fundo, <=90 desenho
    # despill: na borda semitransparente, o excesso de R e B sobre o G é o fundo vazado
    excesso = np.clip(magenta, 0, None) * (1 - alfa) ** 0.5
    limpo = img.copy()
    limpo[..., 0] = np.clip(r - excesso, 0, 255)
    limpo[..., 2] = np.clip(b - excesso, 0, 255)
    # o vazamento também aparece nos 8 px de contorno ainda opacos (brilho do Gemini)
    borda = ndimage.binary_dilation(alfa < 0.98, iterations=8)
    excesso_borda = np.clip(magenta, 0, None)
    limpo[..., 0] = np.where(borda, np.clip(r - np.maximum(excesso, excesso_borda), 0, 255), r)
    limpo[..., 2] = np.where(borda, np.clip(b - np.maximum(excesso, excesso_borda), 0, 255), b)
    # o brilho do Gemini tinge de roxo o desenho inteiro (barra do manto, botas):
    # onde R e B passam do G, o excesso é reflexo do fundo. Nenhum golpe tem roxo próprio.
    resto = np.clip(np.minimum(limpo[..., 0], limpo[..., 2]) - limpo[..., 1], 0, None)
    limpo[..., 0] -= resto
    limpo[..., 2] -= resto
    return limpo, alfa


def quadros_em_linha(alfa, n):
    """Separa uma linha de N quadros sobre magenta. Devolve (alfa, x0, y0, x1, y1, âncora_x) por quadro."""
    solido = alfa > 0.5
    rot, keep = componentes(solido, 0.002)
    # pedaço PEQUENO que encosta no topo da faixa vem da linha de cima (numa folha com várias
    # linhas); um corpo grande encostando no topo é só um machado erguido, e fica
    areas = ndimage.sum(solido, rot, keep)
    maior = max(areas)
    keep = [i for i, a in zip(keep, areas)
            if ndimage.find_objects(rot)[i - 1][0].start > 0 or a > 0.15 * maior]
    areas = ndimage.sum(solido, rot, keep)
    # os N maiores pedaços são os corpos; o resto (rastro, faísca) vai para o corpo mais perto
    corpos = [keep[i] for i in np.argsort(areas)[::-1][:n]]
    caixa = {i: ndimage.find_objects(rot)[i - 1][1] for i in keep}  # faixa horizontal
    corpos.sort(key=lambda i: caixa[i].start)
    grupos = {c: [c] for c in corpos}

    def vao(c, i):  # distância horizontal entre as caixas (0 se encostam)
        return max(caixa[c].start - caixa[i].stop, caixa[i].start - caixa[c].stop, 0)

    for i in keep:
        if i not in grupos:
            grupos[min(corpos, key=lambda c: vao(c, i))].append(i)
    quadros = []
    for c in corpos:
        m = ndimage.binary_dilation(np.isin(rot, grupos[c]), iterations=3)
        a = np.where(m, alfa, 0)
        ys, xs = np.nonzero(a > 0.05)
        pes = ys.max()
        # âncora horizontal pelos pés (faixa de baixo), para o quadro não "andar"
        faixa = xs[ys > pes - 0.05 * (pes - ys.min())]
        quadros.append((a, xs.min(), ys.min(), xs.max() + 1, pes + 1, int(faixa.mean())))
    return quadros


def salvar_alinhado(cor, quadros, pasta, prefixo):
    """Grava os quadros numa tela comum, alinhados pelos pés. Devolve os caminhos."""
    esq = max(q[5] - q[1] for q in quadros) + 6
    dir_ = max(q[3] - q[5] for q in quadros) + 6
    alto = max(q[4] - q[2] for q in quadros) + 6
    lista = []
    for k, (a, x0, y0, x1, y1, ax) in enumerate(quadros):
        rgba = np.dstack([cor, a * 255]).astype(np.uint8)
        sp = Image.fromarray(rgba, "RGBA").crop((x0, y0, x1, y1))
        tela = Image.new("RGBA", (esq + dir_, alto))
        tela.paste(sp, (esq - (ax - x0), alto - 3 - (y1 - y0)), sp)
        arq = f"{prefixo}-{k + 1}.png"
        tela.save(pasta / arq)
        lista.append(f"sprites/{pasta.name}/{arq}")
    return lista


def abrir_magenta(arquivo):
    img = np.asarray(Image.open(ARTES / arquivo).convert("RGB")).astype(float)
    return chroma_magenta(img)


def recortar_golpes(catalogo):
    pasta = SAIDA / "golpes"
    pasta.mkdir(parents=True, exist_ok=True)
    for classe, (arquivo, n) in GOLPES.items():
        if not (ARTES / arquivo).exists():
            continue
        cor, alfa = abrir_magenta(arquivo)
        lista = salvar_alinhado(cor, quadros_em_linha(alfa, n), pasta, f"{classe}-golpe")
        catalogo["golpes"].append(dict(classe=classe, quadros=lista))


# Inimigos em ação (fundo magenta): uma linha por inimigo, 5 quadros
# (parado, dano, preparo, golpe, derrotado).
# As folhas dos níveis 11-30 seguem artes/prompts-gemini.md; a que ainda não existe é ignorada.
ACOES_INIMIGOS = {
    "acoes-inimigos-nivel-01-10.jpeg": ["goblin-scout", "orc-warrior", "skeleton-warrior"],
    "acoes-inimigos-slimes.jpeg": ["green-slime", "blue-slime", "red-slime"],
    "acoes-inimigos-orcs.jpeg": ["orc-berserker", "orc-shaman"],
    "acoes-inimigos-golens.jpeg": ["stone-golem", "moss-golem", "iron-golem"],
    "acoes-inimigos-espectros.jpeg": ["ghost-wraith", "banshee", "shadow-stalker"],
    "acoes-inimigos-cavaleiros.jpeg": ["dark-knight", "dark-paladin", "death-reaper"],
    "acoes-inimigos-fogo.jpeg": ["fire-elemental", "magma-elemental", "blue-flame-elemental"],
    "acoes-inimigos-gelo.jpeg": ["ice-elemental", "frost-mage-elemental", "glacier-golem"],
}
ACOES = ["parado", "dano", "preparo", "golpe", "derrotado"]


def recortar_acoes_inimigos(catalogo):
    pasta = SAIDA / "inimigos-acoes"
    pasta.mkdir(parents=True, exist_ok=True)
    for arquivo, nomes in ACOES_INIMIGOS.items():
        if not (ARTES / arquivo).exists():
            continue
        cor, alfa = abrir_magenta(arquivo)
        h = alfa.shape[0]
        for r, nome in enumerate(nomes):
            y0, y1 = r * h // len(nomes), (r + 1) * h // len(nomes)
            quadros = quadros_em_linha(alfa[y0:y1], len(ACOES))
            lista = salvar_alinhado(cor[y0:y1], quadros, pasta, nome)
            catalogo["inimigos_acoes"].append(dict(nome=nome, acoes=ACOES, quadros=lista))


# Efeitos de impacto (fundo magenta): grade de linhas x 5 quadros, cada efeito centrado na célula.
EFEITOS = {"efeitos-impacto.jpeg": ["corte", "explosao-fogo", "faisca-flecha", "impacto-chao"]}


# Projéteis em voo (fundo magenta), todos indo para a direita: grade de linhas x 4 quadros.
PROJETEIS = {"projeteis.jpeg": ["flecha", "bola-de-fogo", "gelo", "veneno"]}


def recortar_efeitos(catalogo, config=EFEITOS, n=5, chave="efeitos"):
    pasta = SAIDA / chave
    pasta.mkdir(parents=True, exist_ok=True)
    for arquivo, nomes in config.items():
        if not (ARTES / arquivo).exists():
            continue
        cor, alfa = abrir_magenta(arquivo)
        h, w = alfa.shape
        for r, nome in enumerate(nomes):
            y0, y1 = r * h // len(nomes), (r + 1) * h // len(nomes)
            celulas = [(y0, y1, c * w // n, (c + 1) * w // n) for c in range(n)]
            # mesma caixa para todos os quadros da linha, para o efeito não pular
            caixas = []
            for a0, a1, b0, b1 in celulas:
                ys, xs = np.nonzero(alfa[a0:a1, b0:b1] > 0.05)
                if len(ys):
                    caixas.append((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
            bx0 = min(c[0] for c in caixas); by0 = min(c[1] for c in caixas)
            bx1 = max(c[2] for c in caixas); by1 = max(c[3] for c in caixas)
            lista = []
            for k, (a0, a1, b0, b1) in enumerate(celulas):
                rgba = np.dstack([cor[a0:a1, b0:b1], alfa[a0:a1, b0:b1] * 255]).astype(np.uint8)
                arq = f"{nome}-{k + 1}.png"
                Image.fromarray(rgba, "RGBA").crop((bx0, by0, bx1, by1)).save(pasta / arq)
                lista.append(f"sprites/{chave}/{arq}")
            catalogo[chave].append(dict(nome=nome, quadros=lista))


if __name__ == "__main__":
    catalogo = {"armaduras": [], "armas": [], "poses": [], "inimigos": [], "golpes": [],
                "inimigos_acoes": [], "efeitos": [], "projeteis": []}
    recortar_golpes(catalogo)
    recortar_acoes_inimigos(catalogo)
    recortar_efeitos(catalogo)
    recortar_efeitos(catalogo, PROJETEIS, 4, "projeteis")
    recortar_inimigos(catalogo)
    for nome, cfg in FOLHAS.items():
        recortar_folha(nome, cfg, catalogo)
    recortar_poses(catalogo)
    (SAIDA / "catalogo.json").write_text(json.dumps(catalogo, indent=1))
    print("ok:", {k: len(v) for k, v in catalogo.items()})
