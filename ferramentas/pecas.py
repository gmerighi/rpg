"""Desenha poções, baús, ícones e lugares de equipar da interface. Uso: uv run --with pillow --with playwright python ferramentas/pecas.py

Sai em jogo/img/pecas. Traço escuro e grosso, luz de cima à esquerda, como nas armas. Arte do Gemini com o mesmo nome entra no lugar.
"""
import base64
import io
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img/pecas'
T = 'stroke="#140b0e" stroke-width="9" stroke-linejoin="round" stroke-linecap="round"'
OURO = '<linearGradient id="ouro" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe9b0"/><stop offset=".5" stop-color="#f2c46b"/><stop offset="1" stop-color="#a86a24"/></linearGradient>'


def grad(i, *cores, x2=0, y2=1):
    return f'<linearGradient id="{i}" x1="0" y1="0" x2="{x2}" y2="{y2}">' + ''.join(f'<stop offset="{k / (len(cores) - 1):.2f}" stop-color="{c}"/>' for k, c in enumerate(cores)) + '</linearGradient>'


def pocao(corpo, pescoco, nivel, claro, meio, escuro, emblema):
    """corpo: contorno do vidro; pescoco: (x, y, largura, altura); nivel: altura do líquido."""
    x, y, w, h = pescoco
    return f'''<defs>{OURO}{grad('liq', claro, meio, escuro)}{grad('rolha', '#c99360', '#7a4a26')}<clipPath id="v"><path d="{corpo}"/></clipPath>
<radialGradient id="luz" cx=".4" cy=".35" r=".7"><stop offset="0" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient></defs>
<path d="M{x + 5} {y - 26} H{x + w - 5} L{x + w - 9} {y + 8} H{x + 9} Z" fill="url(#rolha)" {T}/>
<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#8fa6b5" {T}/>
<path d="{corpo}" fill="#40505e" {T}/>
<g clip-path="url(#v)"><path d="M0 {nivel} Q64 {nivel - 12} 128 {nivel} T256 {nivel} V256 H0 Z" fill="url(#liq)"/><path d="M0 {nivel} Q64 {nivel - 12} 128 {nivel} T256 {nivel}" fill="none" stroke="#fff" stroke-opacity=".55" stroke-width="5"/>
<rect width="256" height="256" fill="url(#luz)"/><circle cx="160" cy="{nivel + 28}" r="6" fill="#fff" opacity=".5"/><circle cx="145" cy="{nivel + 46}" r="4" fill="#fff" opacity=".4"/></g>
<path d="{corpo}" fill="none" {T}/>
<rect x="{x - 7}" y="{y + h - 14}" width="{w + 14}" height="17" rx="5" fill="url(#ouro)" {T}/>{emblema}'''


E = 'fill="#fff4dc" stroke="#140b0e" stroke-width="6" stroke-linejoin="round"'
CORACAO = f'<path d="M128 208 C92 184 88 160 104 151 C116 145 126 153 128 162 C130 153 140 145 152 151 C168 160 164 184 128 208 Z" {E}/>'
PUNHAL = f'<path d="M128 122 L139 140 V176 H154 V188 H136 V208 H120 V188 H102 V176 H117 V140 Z" {E}/>'
ESCUDO = f'<path d="M100 144 Q128 146 128 136 Q128 146 156 144 V170 Q154 196 128 208 Q102 196 100 170 Z" {E}/>'
RAIO = f'<path d="M138 118 L108 168 H126 L118 208 L150 154 H131 Z" {E}/>'
POCOES = {
    'pocao-vida': pocao('M108 82 V98 C66 110 46 140 46 170 C46 212 82 238 128 238 C174 238 210 212 210 170 C210 140 190 110 148 98 V82 Z', (106, 48, 44, 44), 134, '#ff8f7e', '#d92b3a', '#6e0d22', CORACAO),
    'pocao-forca': pocao('M108 82 V104 L48 216 Q42 238 64 238 H192 Q214 238 208 216 L148 104 V82 Z', (106, 48, 44, 44), 142, '#ffd27a', '#f2701c', '#7d2408', PUNHAL),
    'pocao-protecao': pocao('M106 82 V96 H74 Q54 96 54 116 V208 Q54 238 84 238 H172 Q202 238 202 208 V116 Q202 96 182 96 H150 V82 Z', (104, 48, 48, 44), 124, '#9fdcff', '#2f7fd6', '#12306e', ESCUDO),
    'pocao-rapidez': pocao('M110 76 V92 C84 104 78 122 78 142 V206 C78 228 98 240 128 240 C158 240 178 228 178 206 V142 C178 122 172 104 146 92 V76 Z', (108, 42, 40, 44), 118, '#c9f58a', '#4fae3a', '#154a22', RAIO),
}


def bau(corpo, faixa, aberto, brilho, brasa=False):
    a, b, c = corpo
    d = f'''<defs>{OURO}{grad('corpo', a, b, c)}{grad('faixa', *faixa)}<radialGradient id="luz"><stop offset="0" stop-color="{brilho}"/><stop offset="1" stop-color="{brilho}" stop-opacity="0"/></radialGradient></defs>'''
    veios = '<path d="M34 176 H222 M34 204 H222" stroke="#140b0e" stroke-opacity=".45" stroke-width="5"/>'
    if brasa:
        veios = '<path d="M84 164 L96 182 L88 200 L104 222 M172 162 L160 178 L172 196 L160 222" fill="none" stroke="#ff7a2a" stroke-width="7" stroke-linejoin="round"/><path d="M84 164 L96 182 L88 200 L104 222 M172 162 L160 178 L172 196 L160 222" fill="none" stroke="#ffe3a0" stroke-width="2.5"/>'
    base = f'''<path d="M26 146 H230 V222 Q230 232 220 232 H36 Q26 232 26 222 Z" fill="url(#corpo)" {T}/>{veios}
<path d="M46 146 H74 V232 H46 Z M182 146 H210 V232 H182 Z" fill="url(#faixa)" {T}/>
<g fill="#fff4dc" opacity=".8"><circle cx="60" cy="164" r="4"/><circle cx="60" cy="214" r="4"/><circle cx="196" cy="164" r="4"/><circle cx="196" cy="214" r="4"/></g>'''
    if not aberto:
        return f'''{d}{base}<path d="M22 146 V112 Q22 58 76 58 H180 Q234 58 234 112 V146 Z" fill="url(#corpo)" {T}/>
<path d="M44 146 V108 Q46 74 74 60 L88 58 Q74 78 74 108 V146 Z M212 146 V108 Q210 74 182 60 L168 58 Q182 78 182 108 V146 Z" fill="url(#faixa)" {T}/>
<path d="M86 74 H170" stroke="#fff" stroke-opacity=".35" stroke-width="6" stroke-linecap="round"/>
<path d="M18 134 H238 V154 H18 Z" fill="url(#faixa)" {T}/>
<path d="M104 126 H152 V170 L128 188 L104 170 Z" fill="url(#ouro)" {T}/><circle cx="128" cy="147" r="7" fill="#140b0e"/><path d="M128 147 V166" stroke="#140b0e" stroke-width="7" stroke-linecap="round"/>'''
    moedas = ''.join(f'<ellipse cx="{x}" cy="{y}" rx="19" ry="12" fill="url(#ouro)" stroke="#140b0e" stroke-width="6"/>' for x, y in ((62, 132), (194, 132), (92, 122), (164, 122), (128, 114), (76, 142), (180, 142), (110, 138), (146, 138)))
    return f'''{d}<path d="M28 126 L40 40 Q42 24 60 24 H196 Q214 24 216 40 L228 126 Z" fill="url(#corpo)" {T}/>
<path d="M44 124 L56 46 Q58 40 66 40 H190 Q198 40 200 46 L212 124 Z" fill="#1d0f12" {T}/>
<ellipse cx="128" cy="112" rx="108" ry="84" fill="url(#luz)"/>{moedas}{base}
<path d="M18 142 H238 V160 H18 Z" fill="url(#faixa)" {T}/><path d="M110 150 H146 V176 L128 188 L110 176 Z" fill="url(#ouro)" {T}/>'''


MATERIAIS = {
    'bau-madeira': (('#b87a45', '#8a5228', '#5a3015'), ('#8d8894', '#4b4652'), '#ffd27a'),
    'bau-ferro': (('#8f97a6', '#5b6272', '#343846'), ('#ffe3a0', '#a86a24'), '#a8d8ff'),
    'bau-forja': (('#4a343c', '#2c1b22', '#160c10'), ('#ffb45a', '#8f3210'), '#ff9a3c'),
}
O = f'fill="url(#ouro)" {T}'
ICONES = {
    'mochila': f'<path d="M92 70 V48 Q92 26 128 26 Q164 26 164 48 V70" fill="none" stroke="#140b0e" stroke-width="30"/><path d="M92 70 V48 Q92 26 128 26 Q164 26 164 48 V70" fill="none" stroke="#f2c46b" stroke-width="13"/><path d="M50 116 Q50 62 104 62 H152 Q206 62 206 116 V214 Q206 232 188 232 H68 Q50 232 50 214 Z" {O}/><path d="M50 128 H206 M84 232 V168 H172 V232 M112 128 V150 H144 V128" fill="none" {T}/>',
    'grupo': f'<circle cx="72" cy="92" r="30" {O}/><path d="M20 210 Q20 134 72 134 Q124 134 124 210 Z" {O}/><circle cx="184" cy="92" r="30" {O}/><path d="M132 210 Q132 134 184 134 Q236 134 236 210 Z" {O}/><circle cx="128" cy="78" r="38" {O}/><path d="M60 230 Q60 128 128 128 Q196 128 196 230 Z" {O}/>',
    'mapa': f'<path d="M24 62 L92 34 L164 62 L232 34 V194 L164 222 L92 194 L24 222 Z" {O}/><path d="M92 34 V194 M164 62 V222" fill="none" {T}/><path d="M50 172 L74 150 M112 142 L136 154 M186 128 L210 104 M210 128 L186 104" fill="none" stroke="#8f1f1a" stroke-width="13" stroke-linecap="round"/>',
    'inicio': f'<path d="M128 28 L236 122 H204 V226 H52 V122 H20 Z" {O}/><path d="M104 226 V160 Q104 146 128 146 Q152 146 152 160 V226 Z" fill="#3a2226" {T}/>',
    'moeda': f'<circle cx="128" cy="128" r="100" {O}/><circle cx="128" cy="128" r="74" fill="none" stroke="#8a5a26" stroke-width="8"/><path d="M70 104 H186 V122 Q164 124 156 138 V152 H170 V172 H86 V152 H100 V138 Q88 124 70 122 Z" fill="#8a4f1c"/>',
    'chave': f'<g transform="rotate(-45 128 128)"><path fill-rule="evenodd" d="M70 78 A50 50 0 1 0 116 146 H176 V174 H198 V146 H214 V166 H238 V112 H116 A50 50 0 0 0 70 78 Z M70 106 A22 22 0 1 1 69.9 106 Z" {O}/></g>',
}

# Silhueta gravada no lugar vazio do boneco: uma cor só, sem contorno.
V = 'fill="#6d5a45"'
F = 'fill="none" stroke="#1a1115" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"'
LUGARES = {
    'cabeca': f'<path d="M48 136 Q48 34 128 34 Q208 34 208 136 V204 Q180 226 152 226 V156 H104 V226 Q76 226 48 204 Z" {V}/><path d="M128 34 V116 M66 136 H190" {F}/>',
    'corpo': f'<path d="M84 36 Q128 66 172 36 L232 64 L216 128 L190 120 V220 H66 V120 L40 128 L24 64 Z" {V}/><path d="M66 172 H190 M128 74 V160" {F}/>',
    'maos': f'<path d="M84 232 V160 L46 124 Q38 100 62 102 L88 122 V50 Q88 34 102 34 Q116 34 116 50 V44 Q116 28 131 28 Q146 28 146 44 V52 Q146 38 160 38 Q174 38 174 54 V72 Q176 60 188 62 Q200 64 200 78 V150 Q200 176 184 188 V232 Z" {V}/><path d="M84 200 H184 M116 56 V108 M146 58 V108 M174 78 V112" {F}/>',
    'pernas': f'<path d="M62 28 H194 L212 228 H146 L128 112 L110 228 H44 Z" {V}/><path d="M60 58 H196 M128 58 V104" {F}/>',
    'pes': f'<path d="M78 28 H160 V148 Q222 158 226 200 V226 H78 Z" {V}/><path d="M78 66 H160 M78 200 H226" {F}/>',
    'arma': f'<path d="M218 38 L206 92 L116 182 L134 200 L118 216 L92 190 L60 222 L34 196 L66 164 L40 138 L56 122 L74 140 L164 50 Z" {V}/><path d="M184 72 L108 148" {F}/>',
    'apoio': f'<path d="M36 52 Q92 56 128 28 Q164 56 220 52 V124 Q216 196 128 232 Q40 196 36 124 Z" {V}/><path d="M128 60 V198 M66 116 H190" {F}/>',
    'amuleto': f'<path d="M50 28 Q56 128 128 142 Q200 128 206 28" fill="none" stroke="#6d5a45" stroke-width="15" stroke-linecap="round"/><path d="M128 126 L174 176 L128 234 L82 176 Z" {V}/><path d="M128 156 L148 178 L128 204 L108 178 Z" {F}/>',
    'anel': f'<circle cx="128" cy="160" r="62" fill="none" stroke="#6d5a45" stroke-width="24"/><path d="M96 28 H160 L184 60 L128 108 L72 60 Z" {V}/><path d="M84 60 H172" {F}/>',
}


def svg(miolo):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">{miolo}</svg>'



if __name__ == '__main__':
    D.mkdir(exist_ok=True)
    tudo = dict(POCOES)
    for nome, (corpo, faixa, brilho) in MATERIAIS.items():
        tudo[nome] = bau(corpo, faixa, False, brilho, nome == 'bau-forja')
        tudo[f'{nome}-aberto'] = bau(corpo, faixa, True, brilho, nome == 'bau-forja')
    tudo |= {f'icone-{n}': f'<defs>{OURO}</defs>{m}' for n, m in ICONES.items()}
    tudo |= {f'lugar-{n}': m for n, m in LUGARES.items()}
    # tudo numa página e numa foto só: o Chrome desta máquina fecha sozinho em 30 s
    col = 6
    url = lambda m: 'data:image/svg+xml;base64,' + base64.b64encode(svg(m).encode()).decode()
    html = '<style>body{margin:0;display:grid;grid-template-columns:repeat(6,256px)}img{display:block}</style>' + ''.join(f'<img src="{url(m)}">' for m in tudo.values())
    with sync_playwright() as p:
        b = p.chromium.launch(channel='chrome')
        pg = b.new_page(viewport={'width': 256 * col, 'height': 256 * -(-len(tudo) // col)})
        pg.set_content(html)
        folha = Image.open(io.BytesIO(pg.screenshot(omit_background=True)))
        b.close()
    for k, nome in enumerate(tudo):
        im = folha.crop((k % col * 256, k // col * 256, k % col * 256 + 256, k // col * 256 + 256))
        im.crop(im.getbbox()).save(D / f'{nome}.webp', quality=90, method=6)
    print(len(tudo), 'peças,', sum(f.stat().st_size for f in D.glob('*.webp')) // 1024, 'KB')
