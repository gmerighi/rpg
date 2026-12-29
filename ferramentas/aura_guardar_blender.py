"""Anima a aura do Guardar no Blender: o círculo no chão e os seis escudos, cada um um plano que só soma luz sobre o preto.
Chamado por magias_paladino.py: blender --background --python aura_guardar_blender.py -- <pasta> <x,y de cada escudo ...>
20 quadros de 672 x 756: 4 acendendo, 12 em ciclo e 4 apagando (as fases de habilidades.js)."""
import math
import sys

import bpy

PASTA, *CENTROS = sys.argv[sys.argv.index('--') + 1:]
CENTROS = [tuple(map(float, c.split(','))) for c in CENTROS]
L, A = 672, 756
mundo = lambda x, y, fundo=0: (x / 100, fundo, (A - y) / 100)

bpy.ops.wm.read_factory_settings(use_empty=True)
cena = bpy.context.scene
cena.render.engine = 'BLENDER_EEVEE'
cena.render.resolution_x, cena.render.resolution_y = L, A
cena.view_settings.view_transform = 'Standard'
cena.world = bpy.data.worlds.new('preto')
cena.world.use_nodes = True
cena.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0, 0, 1)
camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
camera.data.type, camera.data.ortho_scale = 'ORTHO', A / 100
camera.location, camera.rotation_euler = (L / 200, -20, A / 200), (math.pi / 2, 0, 0)
cena.collection.objects.link(camera)
cena.camera = camera


def plano(nome, arquivo, pivo, fundo):
    """Um plano do tamanho da tela, com a origem no `pivo` (em px), que soma a imagem ao que está atrás."""
    px, py = pivo
    cantos = [(0, 0), (L, 0), (L, A), (0, A)]
    malha = bpy.data.meshes.new(nome)
    malha.from_pydata([((x - px) / 100, 0, (py - y) / 100) for x, y in cantos], [], [(0, 1, 2, 3)])
    uv = malha.uv_layers.new()
    for i, (x, y) in enumerate(cantos):
        uv.data[i].uv = (x / L, 1 - y / A)
    mat = bpy.data.materials.new(nome)
    mat.use_nodes, mat.surface_render_method = True, 'BLENDED'
    arvore = mat.node_tree
    arvore.nodes.clear()
    tex, luz, vazio, soma, fim = (arvore.nodes.new(t) for t in ('ShaderNodeTexImage', 'ShaderNodeEmission', 'ShaderNodeBsdfTransparent', 'ShaderNodeAddShader', 'ShaderNodeOutputMaterial'))
    tex.image, tex.extension = bpy.data.images.load(f'{PASTA}/{arquivo}.png'), 'CLIP'
    arvore.links.new(tex.outputs['Color'], luz.inputs['Color'])
    arvore.links.new(vazio.outputs[0], soma.inputs[0])
    arvore.links.new(luz.outputs[0], soma.inputs[1])
    arvore.links.new(soma.outputs[0], fim.inputs['Surface'])
    malha.materials.append(mat)
    obj = bpy.data.objects.new(nome, malha)
    obj.location = mundo(px, py, fundo)
    cena.collection.objects.link(obj)
    return obj, luz.inputs['Strength']


chao, brilho_chao = plano('chao', 'chao', (336, 620), 1)
escudos = [plano(f'escudo-{i}', f'escudo-{i}', c, 0) for i, c in enumerate(CENTROS)]
APAGA = (0.9, 0.65, 0.38, 0.14)
for q in range(20):
    t = (q - 4) / 12  # fecha o ciclo em 12 quadros
    forca = (0.35, 0.8, 1, 1)[q] if q < 4 else APAGA[q - 16] if q >= 16 else 1
    abre = (0.72, 0.9, 1.05, 1.0)[q] if q < 4 else 1
    brilho_chao.default_value = forca * (1 + 0.22 * math.sin(2 * math.pi * t))
    brilho_chao.keyframe_insert('default_value', frame=q)
    chao.scale = (abre, 1, abre)
    chao.keyframe_insert('scale', frame=q)
    for i, ((obj, luz), (x, y)) in enumerate(zip(escudos, CENTROS)):
        fase = (i % 3) / 3 + (i // 3) * 0.5
        sobe = 16 * math.sin(2 * math.pi * (t + fase))
        if q < 4:  # nascem do chão, um degrau depois do outro
            sobe -= (1 - min(1, max(0, (q + 1.5 - i % 3 * 0.5) / 3))) * 130
        if q >= 16:
            sobe += (q - 15) * 14
        obj.location = mundo(x, y - sobe)
        giro = 1 - 0.14 * (0.5 - 0.5 * math.cos(2 * math.pi * (t + fase)))  # vira um pouco, como quem flutua
        obj.scale = (giro, 1, 1)
        luz.default_value = forca * (1 + 0.18 * math.sin(2 * math.pi * (t + fase + 0.25)))
        for alvo, canal in ((obj, 'location'), (obj, 'scale'), (luz, 'default_value')):
            alvo.keyframe_insert(canal, frame=q)

for q in range(20):
    cena.frame_set(q)
    cena.render.filepath = f'{PASTA}/q-{q:02d}.png'
    bpy.ops.render.render(write_still=True)
