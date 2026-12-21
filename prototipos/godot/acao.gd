extends Previa
## Prévia 1: ação top-down.

const MUNDO := Vector2(2400, 1600)
const INIMIGOS := [
	["green-slime", Vector2(900, 700)], ["blue-slime", Vector2(1500, 400)],
	["goblin-scout", Vector2(1300, 1100)], ["hopper-goblin", Vector2(2000, 900)],
	["skeleton-warrior", Vector2(1800, 1300)], ["skeleton-mage", Vector2(700, 1300)],
]
const PEDRAS := [Rect2(500, 300, 140, 100), Rect2(1000, 500, 100, 140), Rect2(1250, 800, 160, 90), Rect2(1700, 450, 120, 120),
	Rect2(600, 900, 120, 120), Rect2(1550, 1050, 100, 100), Rect2(900, 1250, 180, 80), Rect2(2100, 1200, 120, 140),
	Rect2(300, 1250, 100, 100), Rect2(2050, 300, 140, 100), Rect2(1250, 250, 90, 90), Rect2(1000, 950, 80, 80)]

var heroi: HeroiAcao
var mundo: Node2D
var rotulo_classe: Label
var barra_hud: Barra
var fim: Label
var btn_recomecar: Button
var vivos := 0

func iniciar() -> void:
	var fundo := Node2D.new()
	fundo.z_index = -10
	fundo.draw.connect(func():
		fundo.draw_rect(Rect2(Vector2.ZERO, MUNDO), Color(0.2, 0.42, 0.25))
		for x in range(0, int(MUNDO.x), 100):
			for y in range(0, int(MUNDO.y), 100):
				if (x / 100 + y / 100) % 2 == 0:
					fundo.draw_rect(Rect2(x, y, 100, 100), Color(0.22, 0.46, 0.27))
		fundo.draw_rect(Rect2(Vector2.ZERO, MUNDO), Color(0.1, 0.2, 0.12), false, 6.0))
	add_child(fundo)
	mundo = Node2D.new()
	mundo.y_sort_enabled = true
	add_child(mundo)
	# bordas e pedras com colisão
	var e := 200.0
	for r in [Rect2(-e, -e, MUNDO.x + 2 * e, e), Rect2(-e, MUNDO.y, MUNDO.x + 2 * e, e), Rect2(-e, 0, e, MUNDO.y), Rect2(MUNDO.x, 0, e, MUNDO.y)]:
		_muro(r, false)
	for r in PEDRAS:
		_muro(r, true)
	heroi = HeroiAcao.new()
	heroi.position = Vector2(300, 800)
	mundo.add_child(heroi)
	heroi.morreu.connect(func(): _fim("Derrota"))
	heroi.mudou_classe.connect(func(n): rotulo_classe.text = n)
	var cam := Camera2D.new()
	cam.position_smoothing_enabled = true
	cam.position_smoothing_speed = 8.0
	cam.limit_left = 0
	cam.limit_top = 0
	cam.limit_right = int(MUNDO.x)
	cam.limit_bottom = int(MUNDO.y)
	heroi.add_child(cam)
	_hud()
	_criar_inimigos()
	var pad := Pad.new([
		{"acao": "atacar", "rot": "Atacar", "c": Vector2(-120, -130), "r": 62.0},
		{"acao": "defender", "rot": "Defender", "c": Vector2(-270, -90), "r": 46.0},
		{"acao": "dash", "rot": "Dash", "c": Vector2(-250, -210), "r": 42.0},
		{"acao": "classe_1", "rot": "1", "c": Vector2(-50, -300), "r": 26.0},
		{"acao": "classe_2", "rot": "2", "c": Vector2(-50, -360), "r": 26.0},
		{"acao": "classe_3", "rot": "3", "c": Vector2(-50, -420), "r": 26.0},
		{"acao": "classe_4", "rot": "4", "c": Vector2(-50, -480), "r": 26.0},
	])
	add_child(pad)

func _muro(r: Rect2, visual: bool) -> void:
	var sb := StaticBody2D.new()
	sb.collision_layer = 1
	sb.position = r.position + r.size * 0.5
	var cs := CollisionShape2D.new()
	var rs := RectangleShape2D.new()
	rs.size = r.size
	cs.shape = rs
	sb.add_child(cs)
	if visual:
		var base := Polygon2D.new()
		var h := r.size / 2
		base.polygon = PackedVector2Array([Vector2(-h.x, -h.y), Vector2(h.x, -h.y), Vector2(h.x, h.y), Vector2(-h.x, h.y)])
		base.color = Color(0.4, 0.4, 0.44)
		sb.add_child(base)
		var topo := Polygon2D.new()
		topo.polygon = PackedVector2Array([Vector2(-h.x + 8, -h.y + 8), Vector2(h.x - 8, -h.y + 8), Vector2(h.x - 14, h.y - 22), Vector2(-h.x + 14, h.y - 22)])
		topo.color = Color(0.55, 0.55, 0.6)
		sb.add_child(topo)
		sb.position.y -= 0  # y-sort pelo centro da pedra
	mundo.add_child(sb)

func _hud() -> void:
	rotulo_classe = Label.new()
	rotulo_classe.position = Vector2(20, 10)
	rotulo_classe.add_theme_font_size_override("font_size", 26)
	rotulo_classe.add_theme_color_override("font_outline_color", Color.BLACK)
	rotulo_classe.add_theme_constant_override("outline_size", 6)
	rotulo_classe.text = "Guerreiro"
	ui.add_child(rotulo_classe)
	barra_hud = Barra.new()
	ui.add_child(barra_hud)
	barra_hud.position = Vector2(130, 18)
	barra_hud.largura = 200
	barra_hud.altura = 16
	barra_hud.mostrar_numero = false
	barra_hud.position = Vector2(20 + 100, 50)
	fim = Label.new()
	fim.set_anchors_preset(Control.PRESET_CENTER)
	fim.position = Vector2(-120, -80)
	fim.add_theme_font_size_override("font_size", 72)
	fim.add_theme_color_override("font_outline_color", Color.BLACK)
	fim.add_theme_constant_override("outline_size", 12)
	fim.visible = false
	ui.add_child(fim)
	btn_recomecar = U.criar_botao("Recomeçar", Vector2(260, 80), Vector2.ZERO, 34)
	btn_recomecar.set_anchors_preset(Control.PRESET_CENTER)
	btn_recomecar.position = Vector2(-130, 20)
	btn_recomecar.visible = false
	btn_recomecar.pressed.connect(_reiniciar)
	ui.add_child(btn_recomecar)

func _criar_inimigos() -> void:
	vivos = 0
	for d in INIMIGOS:
		var i := InimigoAcao.new()
		i.tipo = d[0]
		i.alvo = heroi
		i.position = d[1]
		i.morreu.connect(_inimigo_morreu)
		mundo.add_child(i)
		vivos += 1

func _inimigo_morreu() -> void:
	vivos -= 1
	if vivos <= 0:
		_fim("Vitória")

func _fim(texto: String) -> void:
	fim.text = texto
	fim.visible = true
	btn_recomecar.visible = true

func _reiniciar() -> void:
	for i in get_tree().get_nodes_in_group("inimigos"):
		i.queue_free()
	# inimigos já em fade-out (fora do grupo) terminam sozinhos
	heroi.curar_total()
	fim.visible = false
	btn_recomecar.visible = false
	_criar_inimigos()

func _process(_dt: float) -> void:
	if heroi:
		barra_hud.definir(heroi.hp, heroi.hp_max)

func entrada(e: InputEvent) -> void:
	if e.is_action_pressed("reiniciar"):
		_reiniciar()
