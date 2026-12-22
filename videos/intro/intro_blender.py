"""Apresentação de 45 s de "A Última Forja" (24 q/s, 1080 quadros): intro (0–15 s), 10 fases (15–37 s) e pedido de dicas (37–45 s).
Uso: blender -b --factory-startup -P intro_blender.py -- <raiz do rpg> <pasta de saída> <h|v> <quadros: 10,50 ou 0-1079>
"""
import bpy, math, random, sys
from pathlib import Path
from mathutils import Vector

a = sys.argv[sys.argv.index('--') + 1:]
RAIZ, SAIDA, FORMATO, QUADROS = Path(a[0]), Path(a[1]), a[2], a[3]
V = FORMATO == 'v'
FPS = 24
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE_NEXT'
sc.render.resolution_x, sc.render.resolution_y = (1080, 1920) if V else (1920, 1080)
sc.render.fps = FPS
sc.view_settings.view_transform = 'Standard'
sc.render.image_settings.file_format = 'PNG'
sc.eevee.taa_render_samples = 24
mundo = bpy.data.worlds.new('m'); sc.world = mundo
mundo.use_nodes = True
mundo.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)

cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d)
sc.collection.objects.link(cam); sc.camera = cam
cam_d.sensor_fit = 'VERTICAL'; cam_d.sensor_height = 24; cam_d.lens = 35  # altura visível a 10 m: 6,86
ASP = sc.render.resolution_x / sc.render.resolution_y
ALT10 = 10 * 24 / 35


def lerp(a, b, k): return a + (b - a) * k
def fase(t, a, b):
    k = min(1, max(0, (t - a) / (b - a)))
    return k * k * (3 - 2 * k)


def plano(nome, w, h, mat):
    me = bpy.data.meshes.new(nome)
    me.from_pydata([(-w/2, 0, -h/2), (w/2, 0, -h/2), (w/2, 0, h/2), (-w/2, 0, h/2)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]): uv.data[i].uv = c
    me.materials.append(mat)
    o = bpy.data.objects.new(nome, me); sc.collection.objects.link(o)
    return o


def mat_img(caminho, luz=False):
    """Imagem com transparência. `luz`: recebe a luz da cena; sem isso, brilha com a cor da arte."""
    m = bpy.data.materials.new(Path(caminho).stem); m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links; n.clear()
    tex = n.new('ShaderNodeTexImage'); tex.image = bpy.data.images.load(str(caminho), check_existing=True)
    tex.extension = 'EXTEND'
    sat = n.new('ShaderNodeHueSaturation'); sat.name = 'sat'
    mul = n.new('ShaderNodeMixRGB'); mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1; mul.name = 'tinta'
    sh = n.new('ShaderNodeBsdfDiffuse' if luz else 'ShaderNodeEmission')
    tr = n.new('ShaderNodeBsdfTransparent'); mix = n.new('ShaderNodeMixShader'); out = n.new('ShaderNodeOutputMaterial')
    alfa = n.new('ShaderNodeMath'); alfa.operation = 'MULTIPLY'; alfa.inputs[1].default_value = 1; alfa.name = 'alfa'
    l.new(tex.outputs['Color'], sat.inputs['Color']); l.new(sat.outputs[0], mul.inputs[1]); l.new(mul.outputs[0], sh.inputs[0])
    l.new(tex.outputs['Alpha'], alfa.inputs[0]); l.new(alfa.outputs[0], mix.inputs[0])
    l.new(tr.outputs[0], mix.inputs[1]); l.new(sh.outputs[0], mix.inputs[2]); l.new(mix.outputs[0], out.inputs[0])
    m.surface_render_method = 'BLENDED'
    return m


def tinta(o, cor, sat=1.0, alfa=1.0):
    n = o.data.materials[0].node_tree.nodes
    n['tinta'].inputs[2].default_value = (*cor, 1)
    n['sat'].inputs['Saturation'].default_value = sat
    n['alfa'].inputs[1].default_value = alfa


def figura(caminho, altura, luz=False):
    m = mat_img(caminho, luz)
    im = next(x for x in m.node_tree.nodes if x.type == 'TEX_IMAGE').image
    o = plano(Path(caminho).stem, altura * im.size[0] / im.size[1], altura, m)
    o['alt'] = altura
    return o


def mat_brilho(aditivo=True):
    """Mancha redonda e macia; a cor e a força vêm da cor do objeto."""
    m = bpy.data.materials.new('brilho'); m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links; n.clear()
    co = n.new('ShaderNodeTexCoord'); mp = n.new('ShaderNodeVectorMath'); mp.operation = 'DISTANCE'; mp.inputs[1].default_value = (.5, .5, 0)
    r = n.new('ShaderNodeMapRange'); r.interpolation_type = 'SMOOTHERSTEP'
    for i, v in zip((1, 2, 3, 4), (0, .5, 1, 0)): r.inputs[i].default_value = v
    p2 = n.new('ShaderNodeMath'); p2.operation = 'POWER'; p2.inputs[1].default_value = 1.8; l.new(r.outputs[0], p2.inputs[0])
    oi = n.new('ShaderNodeObjectInfo'); f = n.new('ShaderNodeMath'); f.operation = 'MULTIPLY'
    l.new(co.outputs['UV'], mp.inputs[0]); l.new(mp.outputs['Value'], r.inputs[0])
    l.new(p2.outputs[0], f.inputs[0]); l.new(oi.outputs['Alpha'], f.inputs[1])
    em = n.new('ShaderNodeEmission'); tr = n.new('ShaderNodeBsdfTransparent'); out = n.new('ShaderNodeOutputMaterial')
    l.new(oi.outputs['Color'], em.inputs[0])
    if aditivo:
        s = n.new('ShaderNodeAddShader'); l.new(f.outputs[0], em.inputs[1]); l.new(tr.outputs[0], s.inputs[0]); l.new(em.outputs[0], s.inputs[1])
    else:
        s = n.new('ShaderNodeMixShader'); l.new(f.outputs[0], s.inputs[0]); l.new(tr.outputs[0], s.inputs[1]); l.new(em.outputs[0], s.inputs[2])
    l.new(s.outputs[0], out.inputs[0]); m.surface_render_method = 'BLENDED'
    return m


LUZ, FUMACA = mat_brilho(), mat_brilho(False)
pool = {'luz': [], 'fumaca': []}
uso = {'luz': 0, 'fumaca': 0}


def mancha(x, y, z, w, h=None, cor=(1, .5, .1), forca=1.0, giro=0.0, tipo='luz'):
    i = uso[tipo]; uso[tipo] += 1
    if i >= len(pool[tipo]): pool[tipo].append(plano(f'{tipo}{i}', 1, 1, LUZ if tipo == 'luz' else FUMACA))
    o = pool[tipo][i]
    o.location = (x, y, z); o.scale = (w, 1, h or w); o.rotation_euler = (0, giro, 0)
    o.color = (*cor, forca); o.hide_render = False


def fogo(t, x, y, z, tam, forca=1.0, n=70, semente=1):
    """Chama feita de manchas que sobem, afinam e esfriam."""
    for i in range(n):
        r = random.Random(semente * 1000 + i)
        dur = r.uniform(.45, .95); k = ((t + r.random() * 9) / dur) % 1
        lado = r.uniform(-1, 1) * (1 - k) ** .8
        px = x + tam * (.27 * lado + .07 * math.sin(t * 7 + i + k * 5) * k)
        pz = z + tam * (k ** .9) * r.uniform(.75, 1.25)
        s = tam * .5 * (1 - k) ** .7 * min(1, k * 8 + .35)
        cor = (1, lerp(.55, .08, k), lerp(.14, .01, k))
        mancha(px, y - i * .001, pz, s * .8, s * 1.35, cor, .36 * forca * (1 - k * .5))
    mancha(x, y + .05, z + tam * .45, tam * 3.4, None, (1, .28, .05), .30 * forca * (1 + .1 * math.sin(t * 17)))
    mancha(x, y - .1, z + tam * .22, tam * .5, tam * .8, (1, .8, .45), .55 * forca)


def fagulhas(t, n, larg, alt, y0, y1, z0, cor=(1, .4, .08), forca=1.0, semente=5, vel=1.0, xc=0):
    for i in range(n):
        r = random.Random(semente * 777 + i)
        dur = r.uniform(2, 4.5) / vel; k = (t / dur + r.random()) % 1
        x = xc + (r.random() - .5) * larg + .35 * math.sin(t * r.uniform(1, 3) + i)
        s = r.uniform(.03, .085) * (1 - .5 * k)
        mancha(x, lerp(y0, y1, r.random()), z0 + k * alt, s, s * 1.6, cor, forca * 2.2 * math.sin(math.pi * k) * (.7 + .3 * math.sin(t * 13 + i)))


# ---------- elementos ----------
S, A = RAIZ / 'sprites', RAIZ / 'artes/cidades'
CIDADES = [next(A.glob(f'cidade-{i}-*')) for i in range(2, 7)]
forja = figura(CIDADES[4], 13)
ceif = figura(S / 'inimigos/death-reaper.png', 4.7)
cid = [figura(c, 6.9) for c in CIDADES]
# posição da fornalha em cada arte (fração da largura, fração da altura a partir de baixo)
FORNALHA = [(.875, .455), (.635, .605), (.435, .62), (.205, .555), (.385, .315)]
HER = ['warrior', 'mage', 'rogue', 'dwarf']
CORPO = {'warrior': 492, 'mage': 559, 'rogue': 512, 'dwarf': 453}
ALT = {'warrior': 2.5, 'mage': 2.5, 'rogue': 2.4, 'dwarf': 2.0}
herois, sombras = {}, {}
for c in HER:
    arq = S / f'golpes/{c}-golpe-1.png'
    h = ALT[c] * bpy.data.images.load(str(arq), check_existing=True).size[1] / CORPO[c]
    herois[c] = figura(arq, h, True)
    m = figura(arq, h, True); m.data = m.data.copy(); m.data.materials[0] = m.data.materials[0].copy(); sombras[c] = m

ld = bpy.data.lights.new('brasa', 'POINT'); ld.color = (1, .42, .12); ld.shadow_soft_size = .3
lum = bpy.data.objects.new('brasa', ld); sc.collection.objects.link(lum)
ld2 = bpy.data.lights.new('noite', 'AREA'); ld2.color = (.25, .4, 1); ld2.size = 8
noite = bpy.data.objects.new('noite', ld2); sc.collection.objects.link(noite)

fonte = bpy.data.fonts.load('/System/Library/Fonts/Supplemental/Copperplate.ttc')
mt = bpy.data.materials.new('metal'); mt.use_nodes = True
bs = mt.node_tree.nodes['Principled BSDF']
bs.inputs['Base Color'].default_value = (.95, .62, .25, 1); bs.inputs['Metallic'].default_value = 1; bs.inputs['Roughness'].default_value = .3


def letras(txt, tam):
    cu = bpy.data.curves.new(txt, 'FONT'); cu.body = txt; cu.font = fonte; cu.size = tam
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = .09; cu.bevel_depth = .018; cu.bevel_resolution = 3
    cu.materials.append(mt)
    o = bpy.data.objects.new(txt, cu); o.rotation_euler = (math.pi / 2, 0, 0); sc.collection.objects.link(o)
    return o


def plana(txt, tam, cor, alinha='LEFT'):
    """Texto liso, com sombra escura atrás, para ler sobre a arte."""
    par = []
    for k, c in ((0, cor), (1, (0, 0, 0))):
        cu = bpy.data.curves.new(txt, 'FONT'); cu.body = txt; cu.font = fonte; cu.size = tam; cu.align_x = alinha
        cu.offset = .012 if k else 0; cu.space_line = .95
        m = bpy.data.materials.new('t'); m.use_nodes = True; n = m.node_tree.nodes; n.clear()
        e = n.new('ShaderNodeEmission'); e.inputs[0].default_value = (*c, 1); s_ = n.new('ShaderNodeOutputMaterial'); m.node_tree.links.new(e.outputs[0], s_.inputs[0])
        cu.materials.append(m); o = bpy.data.objects.new(txt, cu); o.rotation_euler = (math.pi / 2, 0, 0); sc.collection.objects.link(o); par.append(o)
    return par


def por(par, x, y, z, esc=1):
    for k, o in enumerate(par): o.location = (x + k * .03, y + k * .02, z - k * .03); o.scale = (esc,) * 3; o.hide_render = False


# título, cidade (índice em CIDADES), centro do enquadramento, chefe, inimigos
FASES = [('A noite\nsem fogo', 0, (-.36, -.12), 'red-slime', ['green-slime', 'blue-slime']),
         ('A estrada\nda floresta', 0, (.32, -.3), 'goblin-mage', ['goblin-scout', 'hopper-goblin']),
         ('Os mortos\nacordam', 0, (-.05, .1), 'two-handed-skeleton', ['skeleton-warrior']),
         ('O templo\nenterrado', 0, (-.12, .3), 'skeleton-mage', ['skeleton-warrior', 'two-handed-skeleton']),
         ('Os guardiões\nde pedra', 1, (-.1, .25), 'iron-golem', ['stone-golem', 'moss-golem']),
         ('O exército\nna mina', 1, (.25, -.1), 'orc-shaman', ['orc-warrior', 'orc-berserker']),
         ('O inverno\nsem fim', 2, (.1, .2), 'glacier-golem', ['ghost-wraith', 'ice-elemental']),
         ('A cidade que\nse rendeu', 3, (.15, .25), 'dark-paladin', ['dark-knight']),
         ('O caminho\nde lava', 4, (-.2, .3), 'magma-elemental', ['fire-elemental', 'blue-flame-elemental']),
         ('A última\nforja', 4, (0, .1), 'death-reaper', [])]
DF = 2.2
# zoom, cor e saturação do fundo quando a mesma arte serve a mais de uma fase
AR = {0: (2.3, (.17, .24, .5), .6), 1: (2.3, (.8, .6, .38), .9), 2: (1.42, (.5, .47, .52), .7), 3: (2.2, (.3, .42, .4), .6),
      5: (2.1, (.55, .4, .36), .8), 8: (1.9, (.6, .48, .46), .9)}
OURO, CREME, LARANJA = (.93, .69, .25), (.93, .87, .74), (1, .33, .07)
AQUI = Path(__file__).resolve().parent / 'assets'   # recortes refeitos
inim = {e: figura(AQUI / f'{e}.png' if (AQUI / f'{e}.png').exists() else S / f'inimigos/{e}.png', 1) for e in dict.fromkeys(x for f in FASES for x in [f[3], *f[4]])}
nomes = [(plana(f'Fase {i + 1}', .42 if not V else .34, LARANJA), plana(f[0], .82 if not V else .5, OURO)) for i, f in enumerate(FASES)]
pergunta = plana('Que dica você\ndá pro jogo?', .8 if not V else .5, OURO, 'CENTER')
comenta = plana('Comenta aqui', .46 if not V else .36, LARANJA, 'CENTER')
# ficha de números (medidos nos registros das sessões em 21/12/2026): texto, tamanho, cor, x, z, entrada
FICHA = [('Feito com', .34, LARANJA, 0, 2.35, 0), ('Claude Opus 5.5 e 5.6', .66, OURO, 0, 1.6, .1), ('e Sonnet 5.5', .42, CREME, 0, 1.0, .25),
         ('4 horas', .62, OURO, -3.6, -.55, .7), ('de trabalho', .34, LARANJA, -3.6, -1.1, .7),
         ('2 sessões', .62, OURO, 0, -.55, 1.1), ('com a IA', .34, LARANJA, 0, -1.1, 1.1),
         ('72 milhões', .62, OURO, 3.6, -.55, 1.5), ('de tokens', .34, LARANJA, 3.6, -1.1, 1.5),
         ('sem contar as imagens', .30, CREME, 0, -2.4, 2.0)] if not V else \
        [('Feito com', .26, LARANJA, 0, 2.55, 0), ('Claude Opus', .46, OURO, 0, 2.05, .1), ('5.5 e 5.6', .46, OURO, 0, 1.55, .1), ('e Sonnet 5.5', .28, CREME, 0, 1.15, .25),
         ('4 horas', .5, OURO, 0, .35, .7), ('de trabalho', .26, LARANJA, 0, 0, .7),
         ('2 sessões', .5, OURO, 0, -.6, 1.1), ('com a IA', .26, LARANJA, 0, -.95, 1.1),
         ('72 milhões', .5, OURO, 0, -1.5, 1.5), ('de tokens', .26, LARANJA, 0, -1.85, 1.5),
         ('sem contar as imagens', .2, CREME, 0, -2.35, 2.0)]
ficha = [plana(q[0], q[1], q[2], 'CENTER') for q in FICHA]
TEXTOS = [o for a_, b_ in nomes for o in a_ + b_] + pergunta + comenta + [o for p_ in ficha for o in p_]
titulo = [letras('A Última', .74), letras('Forja', 1.12)] if V else [letras('A Última Forja', 1.5)]
l3 = bpy.data.lights.new('titulo', 'AREA'); l3.size = 3; l3.color = (1, .75, .5)
lt = bpy.data.objects.new('titulo', l3); sc.collection.objects.link(lt)
FIXOS = [forja, ceif, *cid, *herois.values(), *sombras.values(), *titulo, lum, noite, lt, *inim.values(), *TEXTOS]


def ver(*os):
    for o in os: o.hide_render = False


def camera(x, y, z, alvo=None, tremor=0, t=0):
    cam.location = (x + tremor * math.sin(t * 91), y, z + tremor * math.cos(t * 77))
    d = Vector(alvo or (x, 0, z)) - Vector((x, y, z)); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


# ---------- as quatro cenas ----------
def cena_foice(t):
    ver(forja, ceif)
    G = 1.25                                  # instante do corte
    pos = fase(t, G - .22, G + .12)
    flash = max(0, 1 - abs(t - G - .03) / .16)
    apag = fase(t, G + .15, 2.5)
    forja.location = (0, 6, -.4); b = lerp(.34, .07, apag) + flash * .5
    tinta(forja, (b * 1.1, b * .75, b * .8), lerp(1, .4, apag))
    cx = -.75 if V else -1.5
    ceif.location = (cx + .55 * pos, 1.2, .35 + .05 * math.sin(t * 3))
    ceif.scale = (-1, 1, 1)                   # a foice fica do lado da chama
    ceif.rotation_euler = (0, lerp(-.30, .24, pos) - .08 * fase(t, .2, G - .25), 0)
    c = lerp(.95, .45, apag) + flash
    tinta(ceif, (c, c * .85, c * .95))
    fx = .95 if V else 1.7
    viva = 1 - fase(t, G + .02, G + .3)
    if viva > .02: fogo(t, fx, .2, -2.3, 2.3 * (.75 + .25 * viva), viva)
    if t > G - .08:                           # rastro da foice
        k = (t - G + .08) / .2; som = max(0, 1 - max(0, t - G - .12) / .5)
        for i in range(90):
            u = i / 89
            if u > k: break
            ang = lerp(2.5, -.75, u); r = 2.35
            g = math.sin(math.pi * u) ** .7
            mancha(fx - .5 + r * math.cos(ang), -.1 - i * .001, -1.4 + r * .8 * math.sin(ang), .42 * g + .05, .16 * g + .03, (.62, .22, 1), 1.0 * som, -ang + math.pi / 2)
            mancha(fx - .5 + r * math.cos(ang), -.25 - i * .001, -1.4 + r * .8 * math.sin(ang), .3 * g + .03, .05 * g + .01, (1, .85, 1), 1.0 * som, -ang + math.pi / 2)
    if t > G:                                 # as seis brasas se espalham
        k = (t - G) / 1.75; e = 1 - (1 - min(1, k)) ** 2.2
        for i in range(6):
            ang = math.radians(20 + i * 28); d = e * (4.6 if not V else 3.6)
            for j in range(24):
                ee = max(0, e - j * .008); dd = ee * (4.6 if not V else 3.6)
                x, z = fx + dd * math.cos(ang) * (.6 if V else 1.05), -1.6 + dd * math.sin(ang) * 1.05
                s = (.5 if j == 0 else .3 * (1 - j / 25))
                mancha(x, -.6 - e * 2 + j * .01, z, s, None, (1, .42, .08), (1.3 if j == 0 else .55) * (1 - j / 25))
            mancha(fx + e * (3.6 if V else 4.6) * math.cos(ang) * (.6 if V else 1.05), -.55 - e * 2, -1.6 + e * (3.6 if V else 4.6) * math.sin(ang) * 1.05, 1.6, None, (1, .25, .04), .45)
    fagulhas(t, 60, 8, 7, -2, 3, -3.4, forca=1 - .6 * apag)
    camera(.15 * math.sin(t), lerp(-10.4, -9.2, fase(t, 0, 3)), 0, tremor=.05 * flash + .02 * max(0, 1 - abs(t - G - .2) * 3), t=t)


def cena_cidades(t):
    d = .8; i = min(4, int(t / d)); k = t / d - i
    o = cid[i]; ver(o); o.location = (0, 0, 0)
    fx, fy = FORNALHA[i]; W, H = 6.9 * 16 / 9, 6.9
    apag = fase(k, .28, .62)
    b = lerp(1.0, .16, apag) * (1 - .25 * (k < .45) * abs(math.sin(k * 40)) * (k > .22))
    tinta(o, (b * lerp(1, .55, apag), b * lerp(1, .75, apag), b * lerp(1, 1.35, apag)), lerp(1.05, .35, apag))
    zx, zz = (fx - .5) * W, (fy - .5) * H
    zoom = lerp(-7.2, -6.2, k) if not V else lerp(-8.6, -7.6, k)
    lx = W / 2 - (-zoom) * .3429 * ASP - .05; lz = H / 2 - (-zoom) * .3429 - .05
    cx = max(-lx, min(lx, zx * .75)); cz = max(-max(lz, 0), min(max(lz, 0), zz * .75))
    viva = 1 - fase(k, .3, .5)
    mancha(zx, -.05, zz, 2.4, None, (1, .4, .08), .75 * viva)
    mancha(zx, -.06, zz, .6, None, (1, .75, .35), .9 * viva)
    if k > .4:
        for j in range(9):
            q = (k - .4) * 1.3 - j * .05
            if q > 0: mancha(zx + .1 * math.sin(j * 2 + q * 6), -.1 - j * .01, zz + q * 1.5 + j * .06, .3 + q * 1.1, None, (.10, .11, .15), .4 * (1 - q), tipo='fumaca')
    fagulhas(t, 26, 6, 5, -2, -.5, cz - 2.4, forca=viva, xc=cx)
    camera(cx, zoom, cz)


def cena_herois(t, todos=False):
    ver(*herois.values(), *sombras.values(), lum, noite, cid[0])
    cid[0].location = (0, 4.5, .3); cid[0].scale = (1.75,) * 3; tinta(cid[0], (.035, .045, .085), .5)
    if todos: t += 5
    pos = {'warrior': (-1.15, 0), 'mage': (-3.35, .7), 'rogue': (3.3, .7), 'dwarf': (1.25, 0)} if not V else \
          {'warrior': (-.95, -.3), 'mage': (-.98, 1.6), 'rogue': (1.05, 1.6), 'dwarf': (.95, -.3)}
    ordem = {'warrior': .5, 'dwarf': 1.2, 'mage': 1.9, 'rogue': 2.6}
    chao = -1.9
    puls = 1 + .1 * math.sin(t * 9) + .06 * math.sin(t * 23)
    for c in HER:
        x, y = pos[c]; h = herois[c]; k = fase(t, ordem[c], ordem[c] + .55)
        sobe = 1.55 if V and y > 1 else 0
        z = chao + sobe + h['alt'] / 2
        h.location = (x + (1 - k) * (.5 if x > 0 else -.5), y, z + .015 * math.sin(t * 2.4 + x))
        vira = c in ('dwarf', 'rogue'); h.scale = (-1 if vira else 1, 1, 1)
        m = sombras[c]; m.location = (h.location.x, y, chao + sobe - h['alt'] / 2 + .05); m.scale = (h.scale.x, 1, -1)
        tinta(h, (k * 1.0,) * 3); tinta(m, (k * .16,) * 3, 1, .5 * k if not sobe else 0)
        h.data.materials[0].node_tree.nodes['alfa'].inputs[1].default_value = min(1, k * 1.5)
    bz = lerp(.55, .75, fase(t, 0, 4)) - (1.3 if not V else .1)
    forca = fase(t, 0, .6) * puls * lerp(1, 1.5, fase(t, 3.3, 4.6))
    lum.location = (0, -1.7, bz + .3); ld.energy = 330 * forca * (1.25 if V else 1)
    noite.location = (0, -5, 6); noite.rotation_euler = (math.radians(35), 0, 0); ld2.energy = 90
    fogo(t, 0, -.9, bz - .35, .8, forca * .9, 40, 3)
    mancha(0, 2.8, .2, 11 if not V else 7, 7.5, (.9, .22, .05), .22 * forca)
    mancha(0, 2.7, chao - .1, 9 if not V else 5, 1.1, (1, .3, .06), .25 * forca)
    fagulhas(t, 80, 9 if not V else 5, 6.5, -4, 2, -3.2, forca=fase(t, 0, 1.2))
    if todos: return
    camera(lerp(-.35, .35, t / 5), lerp(-8.2, -7.2, fase(t, 0, 5)) - (1.6 if V else 0), lerp(-.5, -.35, t / 5) if not V else .1, (0, 0, -.55 if not V else .1))


def cena_titulo(t):
    ver(*titulo, lt)
    quente = 1 - fase(t, .1, 1.5)
    bs.inputs['Emission Color'].default_value = (1, lerp(.16, .6, quente), lerp(.02, .25, quente), 1)
    bs.inputs['Emission Strength'].default_value = lerp(.5, 2.6, quente)
    e = 1 + .16 * (1 - fase(t, 0, .35)) + .02 * t
    if V: titulo[0].location = (0, 0, .72); titulo[1].location = (0, 0, -.28)
    else: titulo[0].location = (0, 0, .1)
    for o in titulo: o.scale = (e,) * 3
    lt.location = (lerp(-4, 4, t / 3), -5, 3.4)
    lt.rotation_euler = (Vector((0, 0, 0)) - lt.location).to_track_quat('-Z', 'Y').to_euler(); l3.energy = 1500
    mancha(0, 2, -.2, 13 if not V else 7, 6, (1, .22, .03), .25 + .25 * quente)
    for i in range(5): fogo(t + i, (i - 2) * (2.1 if not V else 1.0), 1.4, -4.1, 1.9, .4, 22, 20 + i)
    fagulhas(t, 120, 12 if not V else 6, 8, -4, 2, -3.8, forca=1.1, vel=1.5)
    camera(0, lerp(-10, -9.4, t / 3), 0)


def cena_fases(t):
    i = min(9, int(t / DF)); k = t / DF - i; s = k * DF
    tit, ci, (fx, fz), chefe, menores = FASES[i]
    o = cid[ci]; ver(o); o.location = (0, 3, 0)
    b = .5 + .5 * max(0, 1 - s / .18); tinta(o, (b, b * .92, b * .95), .8)
    ent = 1 - (1 - min(1, s / .38)) ** 3
    bx, bz, ba = (2.05, -.25, 4.3) if not V else (0, -.2, 3.3)
    c = inim[chefe]; ver(c); im = c.dimensions
    esc = ba * (.86 if chefe == 'red-slime' else 1); esc = min(esc, (4.6 if not V else 3.3) / (im.x / c.scale.x))
    c.scale = (esc,) * 3; c.location = (bx + (1 - ent) * 3.2, 0, bz + .05 * math.sin(s * 4))
    f = 1 + 1.6 * max(0, 1 - abs(s - .3) / .12); tinta(c, (f,) * 3)
    mancha(c.location.x, .6, bz, esc * 1.6, None, (1, .32, .07), .55)
    mancha(c.location.x, .1, bz - esc / 2, esc * 1.05, esc * .16, (0, 0, 0), .8, tipo='fumaca')
    for j, e in enumerate(menores):
        q = 1 - (1 - min(1, max(0, s - .3 - j * .12) / .3)) ** 3
        m = inim[e]; ver(m); h = 1.45 if not V else 1.05; m.scale = (h,) * 3; tinta(m, (1, 1, 1))
        x = (-3.7 + j * 1.65) if not V else (-.75 + j * 1.5 if len(menores) > 1 else 0)
        z = -2.0 if not V else -2.3
        m.location = (x, -.3, z - (1 - q) * 2.5)
    g = 1 - (1 - min(1, s / .3)) ** 3
    x, z = (-4.9, 1.75) if not V else (-1.55, 2.5)
    por(nomes[i][0], x - (1 - g) * 3, -.5, z); por(nomes[i][1], x - (1 - g) * 4, -.5, z - (.8 if not V else .55))
    fagulhas(t, 45, 11 if not V else 6, 7, -3, 1, -3.6, forca=.9)
    zoom, cor, sat = AR.get(i, (1.42, (.55, .5, .52), .8)); zoom += .05 * s
    d = 12.8 * 24 / 35; lx, lz = max(0, (6.9 * 16 / 9 * zoom - d * ASP) / 2 - .05), max(0, (6.9 * zoom - d) / 2 - .05)
    o.scale = (zoom,) * 3
    o.location = (max(-lx, min(lx, -fx * 6.9 * 16 / 9 * zoom)), 3, max(-lz, min(lz, -fz * 6.9 * zoom)))
    tinta(o, [c_ * (1 + .8 * max(0, 1 - s / .18)) for c_ in cor], sat)
    camera(0, -9.8 + .12 * s, 0, tremor=.05 * max(0, 1 - abs(s - .32) / .12), t=t)


def cena_dicas(t):
    cena_herois(t, True)
    g = 1 - (1 - min(1, max(0, t - .3) / .4)) ** 3
    q = 1 - (1 - min(1, max(0, t - 2.2) / .4)) ** 3
    zt = 2.35 if not V else 3.0
    por(pergunta, 0, -1, zt + (1 - g) * 3); por(comenta, 0, -1, (zt - 1.35 if not V else zt - 1.0), max(.001, q) * (1 + .04 * math.sin(t * 5)))
    camera(lerp(-.2, .2, t / 8), -9.6 - (1.2 if V else 0), .55 if not V else .6, (0, 0, .4 if not V else .6))


def cena_ficha(t):
    ver(forja); forja.location = (0, 6, -.4); tinta(forja, (.10, .075, .10), .5)
    mancha(0, 3, -.3, 13 if not V else 7, 7, (1, .22, .03), .22)
    for q, par in zip(FICHA, ficha):
        k = 1 - (1 - min(1, max(0, t - q[5]) / .3)) ** 3
        if k > 0: por(par, q[3], -.5, q[4], .7 + .3 * k)
    for i in range(5): fogo(t + i, (i - 2) * (2.1 if not V else 1.0), 1.4, -4.4, 1.9, .35, 22, 20 + i)
    fagulhas(t, 80, 12 if not V else 6, 8, -4, 2, -3.8)
    camera(0, lerp(-10, -9.6, t / 4.5), 0)


def montar(f):
    t = f / FPS
    for o in FIXOS: o.hide_render = True
    for p in pool.values():
        for o in p: o.hide_render = True
    for o in cid: o.scale = (1, 1, 1)
    uso.update(luz=0, fumaca=0)
    if f >= 2000: cena_ficha((f - 2000) / FPS)
    elif f >= 1080: cena_titulo(3 + (f - 1080) / FPS)   # quadros extras: título por mais tempo, para a narração
    elif t < 3: cena_foice(t)
    elif t < 7: cena_cidades(t - 3)
    elif t < 12: cena_herois(t - 7)
    elif t < 15: cena_titulo(t - 12)
    elif t < 37: cena_fases(t - 15)
    else: cena_dicas(t - 37)


if '-' in QUADROS: i, j = map(int, QUADROS.split('-')); lista = range(i, j + 1)
else: lista = [int(x) for x in QUADROS.split(',')]
SAIDA.mkdir(parents=True, exist_ok=True)
for f in lista:
    arq = SAIDA / f'{FORMATO}-{f:04d}.png'
    if arq.exists() and '-' in QUADROS: continue
    montar(f); sc.render.filepath = str(arq); bpy.ops.render.render(write_still=True)
