"""Junta os quadros do Synfig (ou do Blender) nas folhas que o jogo usa, uma por movimento, e escreve as medidas em jogo/js/folhas.js.
Uso: uv run --with pillow python ferramentas/folha_synfig.py <pasta saida/monstro> [outras pastas]
A pasta traz medidas.json e quadros/<movimento>/0000.png (prototipos/animacao/elenco/LEIA.md); o nome dela é o do monstro."""
import io, json, math, os, re, sys
from PIL import Image

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOVIMENTOS = ['parado', 'golpe', 'dano', 'caido', 'caido-chao', 'grito', 'cuspir', 'encher', 'boca', 'cheio', 'bracos', 'erguer', 'atirar', 'agachar', 'salto']
KB, MB = 350, 20  # por monstro: tamanho baixado e memória de vídeo (quatro diferentes numa luta somam até 80 MB)
KB_DE = {'slime-glacial': 480}  # os cristais e a joia borram abaixo da qualidade 64; a memória fica a mesma
ARTE_NA_FOLHA = {'red-slime': 0.5}  # quadros desenhados na metade da arte solta (que é o dobro da dos outros slimes): o jogo amplia
LADO = 4096  # a maior textura que o iPhone aceita com folga


def recortar(pasta, mov, m):
    "Os quadros de `usa`, cortados numa caixa só, com o meio da arte no meio e os pés dentro."
    usa = m.get('usa') or list(range(m['quadros']))
    nomes = [f'{pasta}/quadros/{mov}/{q:04d}.png' for q in usa]
    faltam = [n for n in nomes if not os.path.exists(n)]
    if faltam:
        sys.exit(f'{mov}: faltam {len(faltam)} quadros, o primeiro é {faltam[0]} (o movimento terminou de renderizar?)')
    ims = [Image.open(n).convert('RGBA') for n in nomes]
    caixas = [i.getchannel('A').point(lambda v: 255 if v > 4 else 0).getbbox() for i in ims]
    caixas = [c for c in caixas if c]
    meio, pes = m['meio'], m['pes']
    lado = math.ceil(max(max(meio - c[0], c[2] - meio) for c in caixas)) + 2
    alto, baixo = min(c[1] for c in caixas) - 2, math.ceil(max(max(c[3] for c in caixas) + 2, pes))
    x = round(meio - lado)
    ims = [i.crop((x, alto, x + 2 * lado, baixo)) for i in ims]
    dados = {'pes': round((pes - alto) / (baixo - alto), 4)}
    if mov == 'golpe':
        partes = m.get('partes') or {}
        if set(partes) != {'armar', 'bater'} or sum(partes.values()) != len(usa):
            sys.exit(f'golpe: `partes` precisa dividir os {len(usa)} quadros de `usa` em armar e bater, e veio {partes}')
        dados |= partes
    else:
        dados['ms'] = [round((b - a) * 1000 / m['taxa']) for a, b in zip(usa, usa[1:] + [m['quadros']])]
    return ims, dados


def montar(ims, k, qualidade):
    w, h = (max(1, round(d * k)) for d in ims[0].size)
    col = max(1, min(len(ims), LADO // w, math.ceil(math.sqrt(len(ims) * h / w))))
    lin = math.ceil(len(ims) / col)
    if h * lin > LADO:
        col = math.ceil(len(ims) / (LADO // h)); lin = math.ceil(len(ims) / col)
    o = Image.new('RGBA', (w * col, h * lin))
    for i, im in enumerate(ims):
        o.paste(im if k == 1 else im.resize((w, h), Image.LANCZOS), (i % col * w, i // col * h))
    b = io.BytesIO(); o.save(b, 'webp', quality=qualidade, method=6, alpha_quality=min(80, qualidade + 10))
    return b.getvalue(), o.width * o.height * 4, w, h


def main(pasta):
    quem = os.path.basename(os.path.normpath(pasta))
    if not re.fullmatch(r'[a-z-]+', quem) or not os.path.exists(f'{RAIZ}/jogo/img/inimigos/{quem}.webp'):
        sys.exit(f'{quem}: não é um monstro do jogo (o nome da pasta tem de ser o dele)')
    medidas = json.load(open(f'{pasta}/medidas.json'))
    fora = [m for m in medidas if m not in MOVIMENTOS]
    if fora:
        print(f'{quem}: o jogo não tem os movimentos {fora}; ficaram de fora')
    movs = {m: recortar(pasta, m, medidas[m]) for m in MOVIMENTOS if m in medidas}
    if not movs:
        sys.exit(f'{quem}: nenhum movimento do jogo em medidas.json')
    # a qualidade cede até 56 e o tamanho até 0,75, que no iPhone ainda sobra; abaixo disso, o contorno suja: só em último caso
    tentativas = [(k, q) for k in (1, 0.85, 0.75) for q in (72, 64, 56)] + [(k, q) for k in (0.75, 0.65, 0.55, 0.5) for q in (48, 40)]
    for k, q in tentativas:
        folhas = {m: montar(ims, k, q) for m, (ims, _) in movs.items()}
        peso, memoria = sum(len(f[0]) for f in folhas.values()), sum(f[1] for f in folhas.values())
        if peso <= KB_DE.get(quem, KB) * 1024 and memoria <= MB * 2 ** 20:
            break
    else:
        sys.exit(f'{quem}: não cabe em {KB_DE.get(quem, KB)} KB e {MB} MB nem reduzido à metade ({peso // 1024} KB, {memoria / 2 ** 20:.1f} MB); use menos quadros')
    entrada = {'k': round(k * ARTE_NA_FOLHA.get(quem, 1), 4)}
    for m, (bytes_, mem, w, h) in folhas.items():
        open(f'{RAIZ}/jogo/img/folhas/{quem}-{m}.webp', 'wb').write(bytes_)
        entrada[m] = {'w': w, 'h': h, **movs[m][1]}
        print(f'  {m}: {len(movs[m][0])} quadros de {w}x{h}, {len(bytes_) // 1024} KB, {mem / 2 ** 20:.1f} MB')
    print(f'{quem}: {peso // 1024} KB, {memoria / 2 ** 20:.1f} MB de vídeo, escala {k}, qualidade {q}')
    sobra = [f'{quem}-{m}.webp' for m in MOVIMENTOS if m not in movs and os.path.exists(f'{RAIZ}/jogo/img/folhas/{quem}-{m}.webp')]
    if sobra:
        print(f'{quem}: folhas antigas sem uso em jogo/img/folhas: {sobra}')
    arq = f'{RAIZ}/jogo/js/folhas.js'
    s = open(arq, encoding='utf8').read()
    s = re.sub(rf"  '{quem}': .*\n", '', s).replace('export const FOLHAS = {\n', f"export const FOLHAS = {{\n  '{quem}': {json.dumps(entrada)},\n")
    open(arq, 'w', encoding='utf8').write(s)


if len(sys.argv) < 2:
    sys.exit(__doc__)
for p in sys.argv[1:]:
    main(p)
