# Gera o bloco [input] do project.godot (rode uma vez; o resultado já está commitado no project.godot)
K = dict(esq=4194319, dir=4194321, cima=4194320, baixo=4194322, esc=4194305, space=32, shift=4194325,
         A=65, D=68, W=87, S=83, J=74, K=75, L=76, R=82, n1=49, n2=50, n3=51, n4=52)
ACOES = {
 "mover_esq": ["esq","A"], "mover_dir": ["dir","D"], "mover_cima": ["cima","W"], "mover_baixo": ["baixo","S"],
 "atacar": ["J","space"], "defender": ["K"], "dash": ["L","shift"],
 "classe_1": ["n1"], "classe_2": ["n2"], "classe_3": ["n3"], "classe_4": ["n4"],
 "reiniciar": ["R"], "menu": ["esc"],
 "plat_pular": ["space","W","cima"], "plat_atacar": ["J","L"],
}
def ev(k):
    return ('Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,'
            '"alt_pressed":false,"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"pressed":false,'
            f'"keycode":0,"physical_keycode":{K[k]},"key_label":0,"unicode":0,"location":0,"echo":false,"script":null)')
out = ["config_version=5","","[application]","","config/name=\"RPG Prévias Godot\"",
 "run/main_scene=\"res://menu.tscn\"","config/features=PackedStringArray(\"4.7\", \"GL Compatibility\")","",
 "[display]","","window/size/viewport_width=1280","window/size/viewport_height=720",
 "window/stretch/mode=\"canvas_items\"","window/stretch/aspect=\"expand\"","",
 "[input_devices]","","pointing/emulate_touch_from_mouse=true","",
 "[rendering]","","renderer/rendering_method=\"gl_compatibility\"","renderer/rendering_method.mobile=\"gl_compatibility\"",
 "textures/canvas_textures/default_texture_filter=2","environment/defaults/default_clear_color=Color(0.08, 0.09, 0.12, 1)","",
 "[layer_names]","","2d_physics/layer_1=\"mundo\"","2d_physics/layer_2=\"jogador\"","2d_physics/layer_3=\"inimigo\"","",
 "[input]",""]
for a, ks in ACOES.items():
    out.append(a + '={\n"deadzone": 0.2,\n"events": [' + ", ".join(ev(k) for k in ks) + ']\n}')
open("project.godot","w").write("\n".join(out)+"\n")
