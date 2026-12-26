"""Retrato da Voz: capuz e ombros escuros, sem rosto e sem olhos, com contorno fino.
Uso: uv run --with pillow python ferramentas/silhueta_voz.py
Sai em jogo/img/npcs/retrato-voz.webp, no tamanho dos outros retratos (280 x 280).
"""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

SAIDA = Path(__file__).resolve().parent.parent / 'jogo/img/npcs/retrato-voz.webp'
LADO, K = 280, 4  # desenha maior e reduz, para a borda sair lisa
CORPO, CAPUZ, DOBRA, VAO, FIO = (36, 29, 43), (46, 37, 54), (66, 54, 72), (9, 7, 11), (178, 142, 82)


def curva(inicio, *trechos):
    "Contorno em curvas de Bézier: cada trecho é (controle 1, controle 2, fim)."
    pontos, a = [], inicio
    for b, c, d in trechos:
        for i in range(41):
            t = i / 40
            pontos.append(tuple(K * ((1 - t) ** 3 * a[j] + 3 * (1 - t) ** 2 * t * b[j] + 3 * (1 - t) * t * t * c[j] + t ** 3 * d[j]) for j in (0, 1)))
        a = d
    return pontos


def mascara(pontos):
    m = Image.new('L', (LADO * K, LADO * K))
    ImageDraw.Draw(m).polygon(pontos, fill=255)
    return m


# um contorno só, do ombro ao bico do capuz, para não sobrar emenda; a borda de baixo corta o busto como nos outros retratos
FORA = curva((14, 290), ((22, 238), (34, 204), (66, 190)), ((80, 184), (86, 172), (82, 154)), ((68, 108), (80, 58), (118, 34)),
             ((136, 22), (156, 16), (178, 20)), ((170, 26), (170, 32), (178, 38)), ((208, 62), (214, 108), (198, 154)),
             ((194, 172), (200, 184), (214, 190)), ((246, 204), (260, 238), (266, 290)))
VAO_DO_CAPUZ = curva((142, 58), ((168, 64), (186, 98), (182, 134)), ((178, 164), (158, 190), (140, 204)),
                     ((122, 190), (102, 164), (98, 134)), ((94, 98), (114, 64), (142, 58)))
# a aba do capuz em volta do vão e as dobras do manto: só um tom acima, para não competir com o contorno
ABA = curva((140, 222), ((112, 204), (86, 170), (84, 132)), ((82, 86), (108, 46), (144, 44)), ((178, 48), (200, 90), (196, 132)),
            ((192, 172), (166, 204), (140, 222)))
DOBRAS = [curva((140, 222), ((136, 244), (138, 262), (134, 290))), curva((82, 192), ((94, 214), (118, 214), (140, 222))),
          curva((198, 192), ((186, 214), (162, 214), (140, 222))), curva((66, 214), ((60, 236), (62, 262), (56, 290))),
          curva((214, 214), ((222, 236), (220, 262), (228, 290)))]

total = mascara(FORA)
im = Image.new('RGBA', total.size)
im.paste((*CORPO, 255), (0, 0), total)
im.paste((*CAPUZ, 255), (0, 0), mascara(ABA))
traco = ImageDraw.Draw(im)
for dobra in DOBRAS:
    traco.line(dobra, fill=(*DOBRA, 255), width=3 * K, joint='curve')
traco.line(ABA, fill=(*DOBRA, 255), width=3 * K, joint='curve')
im.paste((*VAO, 255), (0, 0), mascara(VAO_DO_CAPUZ).filter(ImageFilter.GaussianBlur(K)))
# o contorno: a faixa de dentro da borda
im.paste((*FIO, 255), (0, 0), ImageChops.subtract(total, total.filter(ImageFilter.MinFilter(5 * K + 1))))
im.resize((LADO, LADO), Image.LANCZOS).save(SAIDA, 'WEBP', lossless=True)
print(SAIDA, SAIDA.stat().st_size, 'bytes')
