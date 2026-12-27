"""Escreve o arquivo .sif do Orc Berserker para o Synfig, com os mesmos ossos e movimentos do Blender e o rastro dos machados em vetor.
Uso: python3 synfig.py <pasta das camadas> <parado|golpe> <saida.sif>"""
import math
import os
import sys
from movimentos import GOLPE, OSSOS, PARADO

CAMADAS, ACAO, SAIDA = sys.argv[1:]
LARG, ALT = 446, 250
QUADROS, CHAVES = {'parado': PARADO, 'golpe': GOLPE}[ACAO]
TAXA = {'parado': 12, 'golpe': 16}[ACAO]
# pedaços de osso: nome -> (osso que o move, começo, fim, raio no começo, raio no fim)
CORPO = {'pe-e': ('raiz', (230, 248), (232, 200), 40, 44), 'pe-d': ('raiz', (332, 248), (322, 200), 40, 46), 'quadril': ('quadril', (274, 172), (274, 142), 74, 58),
         'peito': ('peito', (274, 130), (278, 82), 48, 60), 'cabeca': ('cabeca', (264, 52), (262, 24), 34, 36), 'ombro-e': ('ombro-e', (236, 62), (220, 112), 50, 24),
         'ombro-d': ('ombro-d', (316, 58), (344, 104), 48, 26), 'pano': ('pano', (275, 165), (275, 208), 14, 14)}
BRACO_E = {'ante-e': ('ante-e', (216, 112), (206, 118), 30, 28), 'machado-e': ('mao-e', (186, 122), (143, 45), 34, 70), 'cabo-e': ('mao-e', (190, 132), (205, 168), 26, 20)}
BRACO_D = {'ante-d': ('ante-d', (347, 108), (355, 116), 30, 28), 'machado-d': ('mao-d', (370, 122), (405, 45), 34, 70), 'cabo-d': ('mao-d', (366, 132), (348, 168), 26, 20)}


def valor(lista, q, c):
    """Curva suave entre as chaves, sem passar do ponto nos extremos."""
    v = [(k[0], (k[c + 1] if len(k) > c + 1 else 1.0)) for k in lista]
    if q <= v[0][0]: return v[0][1]
    if q >= v[-1][0]: return v[-1][1]
    i = next(n for n in range(len(v) - 1) if v[n][0] <= q <= v[n + 1][0])
    def inclina(n):
        if n in (0, len(v) - 1) or (v[n][1] - v[n - 1][1]) * (v[n + 1][1] - v[n][1]) <= 0: return 0
        return (v[n + 1][1] - v[n - 1][1]) / (v[n + 1][0] - v[n - 1][0])
    (a, x), (b, y) = v[i], v[i + 1]; d = b - a; t = (q - a) / d
    return (2 * t ** 3 - 3 * t * t + 1) * x + (t ** 3 - 2 * t * t + t) * d * inclina(i) + (3 * t * t - 2 * t ** 3) * y + (t ** 3 - t * t) * d * inclina(i + 1)


def levar(osso, ponto, q):
    """Onde um ponto da arte vai parar no quadro q, seguindo o osso e os pais dele."""
    x, y = ponto
    while osso:
        pai, (px, py) = OSSOS[osso]
        if osso in CHAVES:
            g, dx, dy, ex, ey = (valor(CHAVES[osso], q, c) for c in range(5))
            a, u, w = math.radians(g), (x - px) * ex, (y - py) * ey
            x, y = px + dx + u * math.cos(a) - w * math.sin(a), py - dy + u * math.sin(a) + w * math.cos(a)
        osso = pai
    return x, y


vet = lambda p: f'<vector><x>{p[0] / 100:.5f}</x><y>{(ALT - p[1]) / 100:.5f}</y></vector>'
real = lambda v: f'<real value="{v:.5f}"/>'
guid = lambda n: f'{n:032X}'
anima = lambda tipo, itens, modo='linear': f'<animated type="{tipo}">' + ''.join(f'<waypoint time="{q}f" before="{modo}" after="{modo}">{v}</waypoint>' for q, v in itens) + '</animated>'


def osso(n, nome, origem, angulo, estica, r0, r1, tam):
    return (f'<bone type="bone_object" guid="{guid(n)}"><name><string>{nome}</string></name><parent><bone_valuenode type="bone_object" guid="{guid(0xD0000)}"/></parent>'
            f'<origin>{origem}</origin><angle>{angulo}</angle><scalelx>{estica}</scalelx><width>{real(r0 / 100)}</width><scalex>{real(1)}</scalex>'
            f'<tipwidth>{real(r1 / 100)}</tipwidth><bone_depth>{real(0)}</bone_depth><length>{real(tam / 100)}</length></bone>')


ossos, numero = [f'<bone_root type="bone_object" guid="{guid(0xD0000)}"/>'], 0xD0001


def camada(nome, pedacos):
    global numero
    pares = []
    for chave, (move, a, b, r0, r1) in pedacos.items():
        def medida(p, f): return math.degrees(math.atan2(p[1] - f[1], f[0] - p[0])), math.dist(p, f)
        ang, tam = medida(a, b); antes = ang; pos, giro, est = [], [], []
        for q in range(QUADROS + 1):
            p, f = levar(move, a, q), levar(move, b, q); g, t = medida(p, f)
            g += 360 * round((antes - g) / 360); antes = g
            pos.append((q, vet(p))); giro.append((q, f'<angle value="{g:.4f}"/>')); est.append((q, real(t / tam)))
        ossos.append(osso(numero, f'{chave} repouso', vet(a), f'<angle value="{ang:.4f}"/>', real(1), r0, r1, tam))
        ossos.append(osso(numero + 1, chave, anima('vector', pos), anima('angle', giro), anima('real', est), r0, r1, tam))
        pares.append(f'<entry><composite type="pair_bone_object_bone_object"><first><bone type="bone_object" guid="{guid(numero)}"/></first><second><bone type="bone_object" guid="{guid(numero + 1)}"/></second></composite></entry>')
        numero += 2
    return (f'<layer type="group" active="true" version="0.3" desc="{nome}"><param name="canvas"><canvas>'
            f'<layer type="import" active="true" version="0.1"><param name="tl">{vet((0, 0))}</param><param name="br">{vet((LARG, ALT))}</param><param name="filename"><string>{os.path.abspath(CAMADAS)}/{nome}.png</string></param></layer>'
            f'<layer type="skeleton_deformation" active="true" version="0.2"><param name="bones"><static_list type="pair_bone_object_bone_object">{"".join(pares)}</static_list></param>'
            f'<param name="point1">{vet((0, 0))}</param><param name="point2">{vet((LARG, ALT))}</param><param name="x_subdivisions"><integer value="90"/></param><param name="y_subdivisions"><integer value="50"/></param></layer>'
            '</canvas></param></layer>')


def rastro(osso_, fora, dentro, quadros):
    """O risco que a lâmina deixa: uma lua crescente por quadro, do começo do gesto até onde a lâmina está."""
    saida = ''
    for q, forca, cauda in quadros:
        ts = [q - cauda * (1 - i / 14) for i in range(15)]
        largo = [i / 14 for i in range(15)]
        borda = [levar(osso_, fora, t) for t in ts]
        meio = [levar(osso_, tuple(f + (d - f) * l for f, d in zip(fora, dentro)), t) for t, l in zip(ts, largo)]
        pontos = ''.join(f'<entry>{vet(p)}</entry>' for p in borda + meio[::-1])
        amo = anima('real', [(0, real(0)), (q, real(forca)), (q + 1, real(0))], 'constant')
        saida += (f'<layer type="polygon" active="true" version="0.1" desc="rastro"><param name="amount">{amo}</param><param name="color"><color><r>0.80</r><g>0.90</g><b>1.0</b><a>1.0</a></color></param>'
                  f'<param name="antialias"><bool value="true"/></param><param name="feather">{real(0.05)}</param><param name="vector_list"><dynamic_list type="vector">{pontos}</dynamic_list></param></layer>')
    return saida


partes = camada('corpo', CORPO)
if ACAO == 'golpe':
    q = [(10, 0.8, 1.2), (11, 0.9, 1.9), (12, 0.5, 1.8), (13, 0.22, 1.6)]
    partes += rastro('mao-e', (107, 65), (140, 112), q) + rastro('mao-d', (440, 65), (404, 112), q)
partes += camada('braco-e', BRACO_E) + camada('braco-d', BRACO_D)
open(SAIDA, 'w').write(f'<?xml version="1.0" encoding="UTF-8"?>\n<canvas version="1.2" width="640" height="420" xres="2834.645669" yres="2834.645669" view-box="-0.58 3.98 5.82 -0.22" antialias="1" fps="{TAXA}" '
                       f'begin-time="0f" end-time="{QUADROS - 1}f" bgcolor="0 0 0 0"><name>orc-{ACAO}</name><bones>{"".join(ossos)}</bones>{partes}</canvas>\n')
