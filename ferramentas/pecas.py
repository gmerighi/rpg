"""Desenha poções, baús, ícones e lugares de equipar da interface. Uso: uv run --with pillow --with numpy --with playwright python ferramentas/pecas.py [nome ...]
Com nomes (ex.: pocao-mana), desenha só esses e não mexe nas outras imagens.

Os nichos (`nicho-LxA`) e as silhuetas entalhadas (`gravado-<lugar>`) do boneco da mochila saem no dobro do tamanho de tela.
Sai em jogo/img/pecas. Traço escuro e grosso, luz de cima à esquerda, como nas armas. Arte do Gemini com o mesmo nome entra no lugar.
"""
import base64
import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parent.parent
D = R / 'jogo/img/pecas'
T = 'stroke="#140b0e" stroke-width="9" stroke-linejoin="round" stroke-linecap="round"'
OURO = '<linearGradient id="ouro" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe9b0"/><stop offset=".5" stop-color="#f2c46b"/><stop offset="1" stop-color="#a86a24"/></linearGradient>'


def grad(i, *cores, x2=0, y2=1):
    return f'<linearGradient id="{i}" x1="0" y1="0" x2="{x2}" y2="{y2}">' + ''.join(f'<stop offset="{k / (len(cores) - 1):.2f}" stop-color="{c}"/>' for k, c in enumerate(cores)) + '</linearGradient>'


M = 'stroke="#140b0e" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"'  # traço dos detalhes, mais fino que o do contorno
METAL = '<linearGradient id="metal" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#8a5220"/><stop offset=".22" stop-color="#ffedb8"/><stop offset=".5" stop-color="#e0a548"/><stop offset=".8" stop-color="#9a5f22"/><stop offset="1" stop-color="#5f3412"/></linearGradient>'


def pocao(corpo, boca, nivel, cores, armacao, tampa, emblema, medalha=(128, 176)):
    """corpo: contorno do vidro; boca: (y, meia largura) do gargalo; nivel: altura do líquido; cores: do claro ao escuro;
    armacao: (ouro na frente do vidro, pé); tampa: cristal, com a base em y=50; emblema: desenho de 48 px em volta de 0,0."""
    claro, vivo, meio, escuro = cores
    y, m = boca
    mx, my = medalha
    faiscas = ''.join(f'<circle cx="{a}" cy="{b}" r="{r}" fill="{c}" opacity="{o}"/>' for a, b, r, c, o in (
        (84, 206, 4, claro, .9), (174, 204, 5, claro, .8), (164, 146, 4, '#fff', .8), (92, 150, 3.5, '#fff', .75), (182, 176, 3, '#fff', .7), (112, 222, 3, '#fff', .6)))
    return f"""<defs>{OURO}{METAL}{grad('cristal', '#fff', claro, vivo, escuro)}<clipPath id="v"><path d="{corpo}"/></clipPath>
<radialGradient id="liq" gradientUnits="userSpaceOnUse" cx="128" cy="196" r="104"><stop offset="0" stop-color="{claro}"/><stop offset=".38" stop-color="{vivo}"/><stop offset=".72" stop-color="{meio}"/><stop offset="1" stop-color="{escuro}"/></radialGradient>
<radialGradient id="esmalte" cx=".4" cy=".3" r=".8"><stop offset="0" stop-color="{meio}"/><stop offset="1" stop-color="{escuro}"/></radialGradient>
<linearGradient id="vidro" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#dcecf5"/><stop offset=".45" stop-color="#6c8595"/><stop offset="1" stop-color="#2b3844"/></linearGradient></defs>
{tampa}{armacao[1]}
<path d="{corpo}" fill="url(#vidro)" {T}/>
<g clip-path="url(#v)"><rect y="0" width="256" height="{nivel}" fill="#1c1a24" opacity=".5"/>
<rect y="{nivel}" width="256" height="256" fill="url(#liq)"/><ellipse cx="128" cy="{nivel}" rx="92" ry="9" fill="{claro}"/><ellipse cx="128" cy="{nivel + 3}" rx="92" ry="7" fill="{vivo}"/>
<path d="M52 212 C84 176 78 160 116 152 S176 142 206 {nivel + 6} M66 232 C120 226 176 222 200 168" fill="none" stroke="{claro}" stroke-opacity=".5" stroke-width="7" stroke-linecap="round"/>{faiscas}
<path d="{corpo}" fill="none" stroke="#e6f4fb" stroke-opacity=".38" stroke-width="24"/><path d="{corpo}" fill="none" stroke="{escuro}" stroke-opacity=".5" stroke-width="13" transform="translate(-3 -4)"/></g>
<path d="{corpo}" fill="none" {T}/>{armacao[0]}
<path d="M{128 - m} {y} H{128 + m} V{y + 34} H{128 - m} Z" fill="url(#vidro)" {M}/><path d="M{128 - m + 9} {y + 6} V{y + 26}" stroke="#fff" stroke-opacity=".8" stroke-width="5" stroke-linecap="round"/>
<rect x="{128 - m - 8}" y="{y - 6}" width="{2 * m + 16}" height="13" rx="6" fill="url(#metal)" {M}/>
<rect x="{128 - m - 10}" y="{y + 27}" width="{2 * m + 20}" height="17" rx="7" fill="url(#metal)" {M}/>
<circle cx="{mx}" cy="{my}" r="40" fill="url(#metal)" {M}/><circle cx="{mx}" cy="{my}" r="31" fill="url(#esmalte)" stroke="#5f3412" stroke-width="3"/>
<path d="M{mx - 30} {my - 19} A35 35 0 0 1 {mx - 5} {my - 35}" fill="none" stroke="#fff8dc" stroke-width="4" stroke-linecap="round"/><g transform="translate({mx} {my}) scale(1.12)">{emblema}</g>"""


E = 'fill="#fff3cf" stroke="#140b0e" stroke-width="4" stroke-linejoin="round"'
CORACAO = f'<path d="M0 21 C-22 7 -25 -8 -14 -15 C-7 -19 -1 -14 0 -8 C1 -14 7 -19 14 -15 C25 -8 22 7 0 21 Z" {E}/>'
PUNHAL = f'<path d="M0 -25 L7 -14 V6 H15 V13 H5 V24 H-5 V13 H-15 V6 H-7 V-14 Z" {E}/>'
ESCUDO = f'<path d="M-18 -16 Q-6 -15 0 -21 Q6 -15 18 -16 V0 Q16 15 0 23 Q-16 15 -18 0 Z" {E}/><path d="M0 -14 V15" stroke="#8a4f1c" stroke-width="4"/>'
RAIO = f'<path d="M7 -25 L-14 4 H-2 L-7 25 L15 -6 H3 Z" {E}/>'
ESTRELA = f'<path d="M0 -25 L6 -6 L25 0 L6 6 L0 25 L-6 6 L-25 0 L-6 -6 Z" {E}/>'
_c = 'M0 12 C-13 4 -15 -5 -8 -9 C-4 -11 -1 -8 0 -5 C1 -8 4 -11 8 -9 C15 -5 13 4 0 12 Z'
CORACOES = f'<path d="{_c}" transform="translate(-12 8)" {E}/><path d="{_c}" transform="translate(12 8)" {E}/><path d="{_c}" transform="translate(0 -11)" {E}/>'
CHAMA = f'<path d="M2 -27 C6 -14 20 -8 17 8 Q14 23 0 23 Q-14 23 -17 8 C-17 -2 -9 -4 -9 -14 C-3 -12 1 -18 2 -27 Z" {E}/><path d="M0 -3 V15 M-7 4 H7" stroke="#8a4f1c" stroke-width="5" stroke-linecap="round"/>'
C = f'fill="url(#cristal)" {T}'
G = f'fill="url(#metal)" {M}'
FIO = 'fill="none" stroke-linecap="round" stroke-linejoin="round"'
arame = lambda d: f'<path d="{d}" {FIO} stroke="#140b0e" stroke-width="16"/><path d="{d}" {FIO} stroke="#d79a40" stroke-width="8"/><path d="{d}" {FIO} stroke="#ffedb8" stroke-width="2.5" transform="translate(-1.5 -1.5)"/>'  # filete de ouro, com contorno e luz
POCOES = {
    'pocao-vida': pocao('M106 80 V96 C62 108 42 138 42 168 C42 210 80 236 128 236 C176 236 214 210 214 168 C214 138 194 108 150 96 V80 Z', (54, 20), 130, ('#ffc2a8', '#ff4a4a', '#c4142c', '#4a0618'),
        (arame('M94 104 C64 118 50 142 54 168 C58 190 74 200 92 192') + arame('M162 104 C192 118 206 142 202 168 C198 190 182 200 164 192'), f'<path d="M84 228 H172 L186 248 H70 Z" {G}/>'),
        f'<path d="M128 52 C92 34 94 6 112 6 C122 6 127 13 128 19 C129 13 134 6 144 6 C162 6 164 34 128 52 Z" {C}/><path d="M108 16 Q104 24 112 32" {FIO} stroke="#fff" stroke-width="4"/>', CORACAO),
    'pocao-forca': pocao('M106 80 V104 L42 212 Q36 236 62 236 H194 Q220 236 214 212 L150 104 V80 Z', (54, 20), 138, ('#fff0a0', '#ffa62e', '#e2560f', '#5c1804'),
        (f'<path d="M34 238 L42 200 L62 214 L78 238 Z M222 238 L214 200 L194 214 L178 238 Z" {G}/>' + arame('M98 118 L64 176') + arame('M158 118 L192 176'), f'<path d="M50 230 H206 L212 248 H44 Z" {G}/>'),
        f'<path d="M128 4 C132 18 152 22 150 38 Q148 52 128 52 Q108 52 106 38 C106 28 114 26 114 16 C122 18 126 14 128 4 Z" {C}/><path d="M128 26 Q138 36 128 46 Q118 38 128 26 Z" fill="#fff6c8"/>', PUNHAL, (128, 184)),
    'pocao-protecao': pocao('M104 80 V94 H72 Q50 94 50 116 V206 Q50 236 82 236 H174 Q206 236 206 206 V116 Q206 94 184 94 H152 V80 Z', (52, 22), 120, ('#d6f4ff', '#58b4ff', '#1f63c4', '#0b2154'),
        (f'<path d="M44 122 V104 Q46 88 64 88 H86 L78 104 Q62 106 60 122 Z M212 122 V104 Q210 88 192 88 H170 L178 104 Q194 106 196 122 Z M44 204 V224 Q48 242 68 242 H90 L80 226 Q62 224 60 204 Z M212 204 V224 Q208 242 188 242 H166 L176 226 Q194 224 196 204 Z" {G}/>' + arame('M56 176 H90') + arame('M166 176 H200'), ''),
        f'<path d="M100 50 L92 18 L112 30 L128 6 L144 30 L164 18 L156 50 Z" {C}/><circle cx="128" cy="38" r="6" fill="#fff"/>', ESCUDO),
    'pocao-rapidez': pocao('M108 76 V92 C82 104 74 122 74 144 V204 C74 228 96 238 128 238 C160 238 182 228 182 204 V144 C182 122 174 104 148 92 V76 Z', (50, 18), 116, ('#f4ffb0', '#8ee23c', '#2f9a2c', '#0b3a1a'),
        (f'<path d="M80 132 Q48 128 22 96 Q26 124 42 138 Q32 138 24 134 Q32 156 52 162 Q44 164 38 162 Q52 182 82 178 Z M176 132 Q208 128 234 96 Q230 124 214 138 Q224 138 232 134 Q224 156 204 162 Q212 164 218 162 Q204 182 174 178 Z" {G}/>', f'<path d="M92 230 H164 L176 249 H80 Z" {G}/>'),
        f'<path d="M128 2 L146 28 L138 50 H118 L110 28 Z" {C}/><path d="M128 8 V48 M112 28 H144" stroke="#fff" stroke-opacity=".7" stroke-width="3"/>', RAIO, (128, 180)),
    'elixir-grupo': pocao('M104 80 V96 H70 L36 132 V196 L70 236 H186 L220 196 V132 L186 96 H152 V80 Z', (52, 24), 122, ('#d8fff2', '#3fe3c2', '#138f86', '#053a3f'),
        (f'<path d="M28 134 L62 98 H86 L52 138 V152 H28 Z M228 134 L194 98 H170 L204 138 V152 H228 Z M28 194 V178 H52 V192 L84 232 H62 Z M228 194 V178 H204 V192 L172 232 H194 Z" {G}/>', f'<path d="M66 230 H190 L198 249 H58 Z" {G}/>'),
        f'<path d="M128 4 L146 24 L138 50 H118 L110 24 Z M92 20 L108 32 L112 50 H98 Z M164 20 L148 32 L144 50 H158 Z" {C}/><path d="M128 14 V42" stroke="#fff" stroke-opacity=".8" stroke-width="4" stroke-linecap="round"/>', CORACOES, (128, 168)),
    'brasa-vida': pocao('M108 78 V96 C96 118 52 140 52 184 C52 216 84 238 128 238 C172 238 204 216 204 184 C204 140 160 118 148 96 V78 Z', (52, 20), 128, ('#fffdf0', '#ffe08a', '#f08a24', '#6b1a08'),
        (arame('M98 116 C74 136 62 156 62 182') + arame('M158 116 C182 136 194 156 194 182') + f'<path d="M50 196 Q34 178 30 152 Q46 162 58 178 Z M206 196 Q222 178 226 152 Q210 162 198 178 Z" {G}/>', f'<path d="M82 228 H174 L190 249 H66 Z" {G}/>'),
        f'<path d="M128 0 C134 16 160 20 156 38 Q152 52 128 52 Q104 52 100 38 C98 26 112 24 112 10 C120 14 126 10 128 0 Z" {C}/><path d="M128 22 C131 30 142 32 140 41 Q138 48 128 48 Q118 48 116 41 C116 34 126 32 128 22 Z" fill="#fff"/>', CHAMA, (128, 184)),
    'pocao-mana': pocao('M106 80 V98 L54 136 Q40 148 42 166 Q44 184 60 198 L104 232 Q128 246 152 232 L196 198 Q212 184 214 166 Q216 148 202 136 L150 98 V80 Z', (54, 20), 126, ('#f0dcff', '#a77bff', '#5a35d6', '#1a0d54'),
        (arame('M98 110 L62 140 Q50 152 54 168') + arame('M158 110 L194 140 Q206 152 202 168') + f'<path d="M94 222 L128 206 L162 222 L150 240 Q128 252 106 240 Z" {G}/>', ''),
        f'<path d="M142 2 A26 26 0 1 0 154 42 A19 19 0 0 1 142 2 Z" {C}/><path d="M158 6 L161 14 L169 17 L161 20 L158 28 L155 20 L147 17 L155 14 Z" fill="#fff" stroke="#140b0e" stroke-width="2"/>', ESTRELA, (128, 166)),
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
    # avisos e botões da luta
    'roubo': f'<defs>{grad("couro", "#d29a5c", "#8f5a2c", "#4f2c14")}</defs><path d="M96 82 C44 108 26 150 32 190 Q38 234 92 236 H164 Q218 234 224 190 C230 150 212 108 160 82 Z" fill="url(#couro)" {T}/><path d="M92 74 L70 32 Q92 42 104 28 Q116 42 128 28 Q140 42 152 28 Q164 42 186 32 L164 74 Z" fill="url(#couro)" {T}/><path d="M84 74 H172 V90 H84 Z" {O}/><path d="M58 150 Q66 122 88 108" fill="none" stroke="#ffe0b0" stroke-opacity=".6" stroke-width="8" stroke-linecap="round"/><circle cx="128" cy="166" r="42" {O}/><circle cx="128" cy="166" r="28" fill="none" stroke="#8a5a26" stroke-width="5"/><path d="M108 152 H148 V160 Q138 162 136 170 V176 H142 V184 H114 V176 H120 V170 Q118 162 108 160 Z" fill="#8a4f1c"/>',
    'atordoado': f'<ellipse cx="128" cy="150" rx="102" ry="46" fill="none" stroke="#140b0e" stroke-width="22"/><ellipse cx="128" cy="150" rx="102" ry="46" fill="none" stroke="#fff0b8" stroke-width="8"/>' + ''.join(f'<path transform="translate({x} {y}) scale({k}) rotate({r})" d="M0 -40 L11 -14 L39 -11 L18 7 L25 35 L0 20 L-25 35 L-18 7 L-39 -11 L-11 -14 Z" {O}/>' for x, y, k, r in ((128, 78, 1.35, 0), (52, 166, 1.1, -14), (204, 166, 1.1, 14))),
    'alvo': f'<defs>{grad("rubro", "#ffb09c", "#e8493c", "#8a1a1e")}</defs><path d="M20 98 H132 V44 L240 128 L132 212 V158 H20 L48 128 Z" fill="url(#rubro)" {T}/><path d="M42 110 H144 V74 L192 112" fill="none" stroke="#fff" stroke-opacity=".6" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>',
    'voltar': f'<path d="M114 36 L20 122 L114 208 V158 C168 154 206 172 234 220 C236 142 192 88 114 86 Z" {O}/><path d="M102 64 L42 120 M124 98 C158 100 184 114 200 138" fill="none" stroke="#fffbe8" stroke-opacity=".75" stroke-width="7" stroke-linecap="round"/>',
    'defender': f'<defs>{grad("aco", "#f2f6fa", "#9fb0bf", "#4b5a69")}{grad("campo", "#5fb0ff", "#2563b8", "#0f2c66")}</defs><path d="M30 50 Q90 52 128 20 Q166 52 226 50 V122 Q220 196 128 240 Q36 196 30 122 Z" fill="url(#aco)" {T}/><path d="M56 74 Q98 74 128 52 Q158 74 200 74 V122 Q194 178 128 210 Q62 178 56 122 Z" fill="url(#campo)" stroke="#140b0e" stroke-width="5"/><path d="M128 78 L142 116 L180 128 L142 140 L128 182 L114 140 L76 128 L114 116 Z" {O}/><path d="M46 68 Q86 68 114 48" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round"/>',
    'muralha': f'<defs>{grad("pedra", "#e3dcd2", "#a59a8f", "#5c534d")}{grad("campo2", "#7fd0ff", "#2f7fd0", "#123a7a")}</defs><path d="M20 232 V74 H62 V98 H98 V74 H158 V98 H194 V74 H236 V232 Z" fill="url(#pedra)" {T}/><path d="M20 140 H236 M20 186 H236 M62 98 V140 M194 98 V140 M40 140 V186 M216 140 V186 M66 186 V232 M190 186 V232" fill="none" stroke="#140b0e" stroke-width="6"/><path d="M72 104 Q106 104 128 84 Q150 104 184 104 V154 Q180 204 128 234 Q76 204 72 154 Z" fill="url(#campo2)" {T}/><path d="M90 122 Q112 120 128 108" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round"/><path d="M128 126 L138 154 L166 164 L138 174 L128 204 L118 174 L90 164 L118 154 Z" {O}/>',
    'provocar': f'<defs>{grad("grito", "#ffb09c", "#e8493c", "#8a1a1e")}</defs><path d="M128 14 L154 52 L196 32 L198 80 L242 92 L212 128 L242 164 L198 176 L196 224 L154 204 L128 242 L102 204 L60 224 L58 176 L14 164 L44 128 L14 92 L58 80 L60 32 L102 52 Z" fill="url(#grito)" {T}/><path d="M106 68 H150 L142 150 H114 Z" {O}/><circle cx="128" cy="180" r="18" {O}/>',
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


# As casas do boneco, em px de tela (as mesmas de `NICHOS`, em jogo/js/pecas.js), e o lado da silhueta entalhada em cada uma.
NICHOS = {'cabeca': (63, 63, 39), 'corpo': (71, 88, 44), 'pernas': (71, 88, 44), 'maos': (71, 71, 44), 'pes': (71, 71, 44), 'arma': (88, 204, 60), 'apoio': (88, 204, 60), 'amuleto': (63, 63, 39), 'fivela': (63, 63, 39)}
# Casas sem desenho em `LUGARES`: a silhueta sai da arte do item.
DA_ARTE = {'amuleto': 'amuleto-5', 'fivela': 'fivela-5'}
ENGROSSA = {'amuleto': 5}  # o cordão do amuleto some na casa: engorda o traço (px no dobro do tamanho)


def nicho(w, h):
    """Nicho de pedra: borda chanfrada, fundo afundado, sombra no alto e um rebite em cada canto."""
    W, H = w * 2, h * 2
    im = Image.new('RGBA', (W, H))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W - 1, H - 1], fill=(8, 5, 6, 255))
    d.rectangle([3, 3, W - 4, H - 4], fill=(92, 72, 50, 255))
    d.polygon([(3, 3), (W - 4, 3), (W - 12, 11), (11, 11), (11, H - 12), (3, H - 4)], fill=(150, 120, 78, 255))
    y, x = np.mgrid[0:H - 24, 0:W - 24]
    g = 26 + 16 * (y / (H - 24)) - 10 * np.exp(-x / 18) - 12 * np.exp(-y / 18)
    r = np.random.default_rng(3).normal(0, 1.6, g.shape)
    fundo = np.dstack([g + r + 6, g * 0.82 + r, g * 0.8 + r, np.full(g.shape, 255)]).clip(0, 255).astype(np.uint8)
    im.paste(Image.fromarray(fundo, 'RGBA'), (12, 12))
    d = ImageDraw.Draw(im)
    for px, py in ((8, 8), (W - 9, 8), (8, H - 9), (W - 9, H - 9)):
        d.ellipse([px - 5, py - 5, px + 5, py + 5], fill=(214, 172, 96), outline=(40, 24, 14))
    return im


def gravado(lugar, lado):
    """Silhueta entalhada na pedra, a partir de `lugar-<nome>.webp` ou da arte do item (`DA_ARTE`): luz embaixo, sombra em cima."""
    arte = D.parent / 'itens' / f'{DA_ARTE[lugar]}.webp' if lugar in DA_ARTE else D / f'lugar-{lugar}.webp'
    a = Image.open(arte).convert('RGBA').getchannel('A')
    a = a.crop(a.getbbox())
    a.thumbnail((lado * 2, lado * 2), Image.LANCZOS)
    t = Image.new('L', (a.width + 20, a.height + 20))
    t.paste(a, (10, 10))
    if lugar in ENGROSSA:
        t = t.filter(ImageFilter.MaxFilter(ENGROSSA[lugar]))
    v = np.asarray(t.filter(ImageFilter.GaussianBlur(1))).astype(float) / 255
    sombra, luz = np.roll(v, (3, 2), (0, 1)), np.roll(v, (-3, -2), (0, 1))
    borda = np.clip(sombra - v, 0, 1)
    base = np.zeros(v.shape + (4,))
    base[..., :3] = np.array([62, 47, 42]) * v[..., None] + np.array([128, 101, 76]) * borda[..., None] - 40 * np.clip(v - luz, 0, 1)[..., None]
    base[..., 3] = np.clip(np.maximum(v, borda * 0.8), 0, 1) * 235
    return Image.fromarray(base.clip(0, 255).astype(np.uint8), 'RGBA')


def svg(miolo):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">{miolo}</svg>'



def desenhar_casas(casas):
    """Depois das peças: a silhueta sai de `lugar-*.webp`."""
    for nome, (f, *a) in casas.items():
        f(*a).save(D / f'{nome}.webp', quality=92, method=6)
    print(len(casas), 'casas')


if __name__ == '__main__':
    D.mkdir(exist_ok=True)
    tudo = dict(POCOES)
    for nome, (corpo, faixa, brilho) in MATERIAIS.items():
        tudo[nome] = bau(corpo, faixa, False, brilho, nome == 'bau-forja')
        tudo[f'{nome}-aberto'] = bau(corpo, faixa, True, brilho, nome == 'bau-forja')
    tudo |= {f'icone-{n}': f'<defs>{OURO}</defs>{m}' for n, m in ICONES.items()}
    tudo |= {f'lugar-{n}': m for n, m in LUGARES.items()}
    casas = {f'nicho-{w}x{h}': (nicho, w, h) for w, h, _ in NICHOS.values()} | {f'gravado-{n}': (gravado, n, lado) for n, (_, _, lado) in NICHOS.items()}
    if sys.argv[1:]:
        casas = {n: f for n, f in casas.items() if n in sys.argv[1:]}
        tudo = {n: tudo[n] for n in sys.argv[1:] if n not in casas}
    if not tudo:  # só casas: não precisa do navegador
        desenhar_casas(casas)
        sys.exit()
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
    desenhar_casas(casas)
    print(len(tudo), 'peças,', sum(f.stat().st_size for f in D.glob('*.webp')) // 1024, 'KB')
