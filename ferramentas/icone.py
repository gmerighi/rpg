"""Ícones do aplicativo: a chama do jogo ardendo sobre a bigorna. Uso: uv run --with pillow --with playwright python ferramentas/icone.py

Sai em jogo/icones: 192 e 512 (cantos redondos), 512 recortável (Android), 180 (iPhone) e 48 (aba do navegador).
O do iPhone vai também para landing/apple-touch-icon.png: sem ele na raiz do site, o iOS cria um ícone preto com uma letra.
"""
import base64
import io
import random
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/icones'
N = 1024


def chama():
    im = Image.open(R / 'sprites/projeteis/bola-de-fogo-2.png').convert('RGBA').rotate(-90, expand=True, resample=Image.BICUBIC)
    b = io.BytesIO()
    im.resize((im.width * 2, im.height * 2), Image.LANCZOS).save(b, 'PNG')
    return base64.b64encode(b.getvalue()).decode()


def fagulhas():
    sorte = random.Random(8)
    out = ''
    for _ in range(26):
        x, y, r = sorte.uniform(150, 874), sorte.uniform(110, 620), sorte.uniform(2.5, 8)
        if abs(x - 512) > 190:
            out += f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.1f}" fill="{sorte.choice(["#ffd27a", "#ff9a3c", "#ff6a1f"])}" opacity="{sorte.uniform(.45, .95):.2f}"/>'
    return out


def desenho(raio, escala):
    """raio: canto arredondado; escala: tamanho do desenho em volta do centro (menor no recortável)."""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{N}" height="{N}" viewBox="0 0 {N} {N}">
<defs>
  <radialGradient id="fundo" cx=".5" cy=".56" r=".72"><stop offset="0" stop-color="#8c2f10"/><stop offset=".38" stop-color="#4a1710"/><stop offset=".75" stop-color="#1d0d12"/><stop offset="1" stop-color="#0a0708"/></radialGradient>
  <radialGradient id="luz"><stop offset="0" stop-color="#ffd27a" stop-opacity=".95"/><stop offset=".35" stop-color="#ff7a2a" stop-opacity=".55"/><stop offset="1" stop-color="#ff5a10" stop-opacity="0"/></radialGradient>
  <linearGradient id="aco" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8b8492"/><stop offset=".3" stop-color="#565060"/><stop offset="1" stop-color="#25212c"/></linearGradient>
  <linearGradient id="face" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#c98a4e"/><stop offset=".48" stop-color="#ffe9b0"/><stop offset="1" stop-color="#b8743f"/></linearGradient>
  <linearGradient id="ouro" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe3a0"/><stop offset=".5" stop-color="#f2c46b"/><stop offset="1" stop-color="#a86a24"/></linearGradient>
  <clipPath id="canto"><rect width="{N}" height="{N}" rx="{raio}"/></clipPath>
</defs>
<g clip-path="url(#canto)">
  <rect width="{N}" height="{N}" fill="url(#fundo)"/>
  <g transform="translate(512 512) scale({escala}) translate(-487 -500)">
    <circle cx="512" cy="500" r="470" fill="url(#luz)" opacity=".75"/>
    {fagulhas()}
    <g stroke="#140b0e" stroke-width="16" stroke-linejoin="round">
      <path d="M352 690 L820 690 L820 752 C760 758 706 772 672 800 L672 822 C684 850 720 866 764 874 L764 930 L300 930 L300 874 C344 866 380 850 392 822 L392 806 C300 800 198 764 142 690 Z" fill="url(#aco)"/>
      <path d="M142 690 C220 688 290 682 352 662 L820 662 L820 704 L352 704 C290 712 210 712 142 690 Z" fill="url(#face)"/>
      <path d="M284 896 H780 V944 H284 Z" fill="url(#ouro)"/>
      <path d="M532 736 L574 784 L532 832 L490 784 Z" fill="#ff7a2a"/>
    </g>
    <path d="M532 754 L558 784 L532 790 L506 784 Z" fill="#ffe3a0"/>
    <path d="M392 822 C380 850 344 866 300 874 L300 890 L764 890 L764 874" fill="none" stroke="#ffb066" stroke-opacity=".25" stroke-width="5"/>
    <ellipse cx="512" cy="690" rx="260" ry="46" fill="url(#luz)"/>
    <image href="data:image/png;base64,{chama()}" x="282" y="32" width="460" height="694" preserveAspectRatio="none"/>
  </g>
  <rect x="9" y="9" width="{N - 18}" height="{N - 18}" rx="{max(0, raio - 9)}" fill="none" stroke="url(#ouro)" stroke-width="{18 if raio else 0}"/>
</g></svg>'''


if __name__ == '__main__':
    D.mkdir(exist_ok=True)
    saida = {}
    with sync_playwright() as p:
        b = p.chromium.launch(channel='chrome')
        pg = b.new_page(viewport={'width': N, 'height': N})
        for nome, raio, escala in (('redondo', 220, 1), ('recortavel', 0, .82), ('cheio', 0, 1)):
            pg.set_content(f'<style>body{{margin:0}}svg{{display:block}}</style>{desenho(raio, escala)}')
            saida[nome] = Image.open(io.BytesIO(pg.screenshot(omit_background=True))).convert('RGBA')
        b.close()
    for nome, origem, lado in (('icone-512', 'redondo', 512), ('icone-192', 'redondo', 192), ('icone-48', 'redondo', 48), ('recortavel-512', 'recortavel', 512), ('iphone-180', 'cheio', 180)):
        im = saida[origem].resize((lado, lado), Image.LANCZOS)
        if origem != 'redondo':
            im = im.convert('RGB')
        im.save(D / f'{nome}.png', optimize=True)
        if nome == 'iphone-180':
            im.save(R / 'landing/apple-touch-icon.png', optimize=True)
        print(nome, (D / f'{nome}.png').stat().st_size // 1024, 'KB')
