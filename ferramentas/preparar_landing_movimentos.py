"""Folha de movimentos de cada herói na landing (WebP), tirada do próprio jogo: mudou o andar ou a arte, rode de novo.
Em cima: parado, golpes 1 a 6 e defesa 1 e 2. Embaixo: os 12 quadros do andar. Faz também a figura parada da fila do fim da página.
Uso: uv run --with playwright --with pillow python ferramentas/preparar_landing_movimentos.py [heróis]"""
import base64
import io
import sys
import tempfile
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'jogo/testes'))
import testar  # noqa: E402

CEL, K, PE = (570, 420), 1.5, 8   # tamanho do quadro, ampliação da arte do jogo e folga abaixo dos pés
FIGURA, KF = (568, 544), 2.5
POSES = ['idle-1', *(f'golpe-{i}' for i in range(1, 7)), 'defend-1', 'defend-2']
ARMA = {'warrior': 'espada-ruinas', 'mage': 'cajado-jade', 'rogue': 'arco-negro', 'dwarf': 'martelo-entalhado', 'priestess': 'cetro-sol', 'necromancer': 'lanterna-prata'}
JS = """async ([cls, arma, poses]) => {
  const { jogo: j } = await import('/js/progresso.js'), { ITENS } = await import('/js/itens.js'), { vestir } = await import('/js/vestido.js');
  j.veste[cls] = { arma: { id: arma, r: 'comum' } };
  if (cls === 'rogue') j.veste[cls].apoio = { id: 'adaga-aco', r: 'comum' }; // ele nunca fica sem adaga
  for (const l of ['cabeca', 'corpo', 'maos', 'pernas', 'pes']) if (ITENS[`${cls}-${l}-10`]) j.veste[cls][l] = { id: `${cls}-${l}-10`, r: 'comum' };
  await vestir(window.jogo, cls);
  const foto = (k) => window.jogo.textures.get(k).getSourceImage().toDataURL();
  return [poses.map((p) => foto(`${cls}-${p}`)), window.jogo.anims.get(`${cls}-walk`).frames.map((f) => foto(f.textureKey))];
}"""


def abrir(url, k):
    im = Image.open(io.BytesIO(base64.b64decode(url.split(',')[1]))).convert('RGBA')
    return im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)


with sync_playwright() as p:
    for h in sys.argv[1:] or ARMA:   # um navegador por herói: com o Mac carregado, o Chrome de teste fecha perto dos 30 s
        t = testar.Tela(p, Path(tempfile.mkdtemp()), testar.salvo(etapa=3)); linhas = t.pg.evaluate(JS, [h, ARMA[h], POSES]); t.fechar()
        im = abrir(linhas[0][0], KF); fig = Image.new('RGBA', FIGURA); fig.alpha_composite(im, ((FIGURA[0] - im.width) // 2, FIGURA[1] - im.height))
        fig.save(R / f'landing/img/figura-{h}.webp', quality=86, method=5)
        if len(linhas[1]) != 12:
            print(h, 'ainda sem o andar de 12 quadros: folha não refeita'); continue
        folha = Image.new('RGBA', (CEL[0] * 12, CEL[1] * 2))
        for y, linha in enumerate(linhas):
            for x, u in enumerate(linha):
                im = abrir(u, K)
                folha.alpha_composite(im, (x * CEL[0] + (CEL[0] - im.width) // 2, (y + 1) * CEL[1] - PE - im.height))
        d = R / f'landing/img/movimentos-{h}.webp'
        folha.save(d, quality=84, method=5); print(h, d.stat().st_size // 1024, 'KB')
