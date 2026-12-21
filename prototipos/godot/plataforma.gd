extends Previa
## Prévia 4: plataforma.

const LARGURA := 3600.0
const SOLIDAS := [Rect2(0, 640, 900, 300), Rect2(1050, 640, 850, 300), Rect2(2350, 640, 1250, 300),
	Rect2(380, 520, 200, 24), Rect2(1250, 500, 220, 24), Rect2(1520, 390, 200, 24), Rect2(2650, 520, 240, 24), Rect2(3150, 500, 200, 24)]
const MAO_UNICA := [Rect2(700, 440, 220, 16), Rect2(2050, 450, 240, 16)]
const PATRULHAS := [["green-slime", 560.0, 840.0], ["goblin-scout", 1150.0, 1800.0], ["green-slime", 1270.0, 1450.0],
	["green-slime", 2480.0, 2900.0], ["goblin-scout", 2950.0, 3400.0]]

var heroi: HeroiPlat
var barra_hud: Barra
var fim: Label
var btn_recomecar: Button

func iniciar() -> void:
	var fundo := Node2D.new()
	fundo.z_index = -20
	fundo.draw.connect(func():
		fundo.draw_rect(Rect2(-200, -600, LARGURA + 400, 1700), Color(0.45, 0.68, 0.9))
		fundo.draw_rect(Rect2(-200, 300, LARGURA + 400, 800), Color(0.5, 0.72, 0.93))
		for i in 14:
			var x := 150.0 + i * 270.0
			fundo.draw_circle(Vector2(x, 130 + (i % 3) * 50), 46, Color(1, 1, 1, 0.7))
			fundo.draw_circle(Vector2(x + 40, 140 + (i % 3) * 50), 36, Color(1, 1, 1, 0.7))
		for i in 10:
			var x2 := i * 420.0
			fundo.draw_colored_polygon(PackedVector2Array([Vector2(x2, 640), Vector2(x2 + 210, 420), Vector2(x2 + 420, 640)]), Color(0.35, 0.55, 0.5)))
	add_child(fundo)
	for r in SOLIDAS:
		_bloco(r, false)
	for r in MAO_UNICA:
		_bloco(r, true)
	var m := PlataformaMovel.new()
	m.position = Vector2(2125, 600)
	m.amplitude = 125.0
	var cs := CollisionShape2D.new()
	var rs := RectangleShape2D.new()
	rs.size = Vector2(160, 24)
	cs.shape = rs
	m.add_child(cs)
	var pv := Polygon2D.new()
	pv.polygon = PackedVector2Array([Vector2(-80, -12), Vector2(80, -12), Vector2(80, 12), Vector2(-80, 12)])
	pv.color = Color(0.75, 0.55, 0.25)
	m.add_child(pv)
	m.collision_layer = 1
	add_child(m)
	for p in PATRULHAS:
		var e := InimigoPlat.new()
		e.tipo = p[0]
		e.x_min = p[1]
		e.x_max = p[2]
		e.position = Vector2((p[1] + p[2]) * 0.5, 636)
		if p[1] == 1270.0:
			e.position.y = 496
		add_child(e)
	var bandeira := Node2D.new()
	bandeira.position = Vector2(3500, 640)
	bandeira.draw.connect(func():
		bandeira.draw_rect(Rect2(-3, -160, 6, 160), Color(0.9, 0.9, 0.9))
		bandeira.draw_colored_polygon(PackedVector2Array([Vector2(3, -160), Vector2(60, -140), Vector2(3, -120)]), Color(0.95, 0.8, 0.2)))
	add_child(bandeira)
	heroi = HeroiPlat.new()
	heroi.position = Vector2(120, 636)
	add_child(heroi)
	heroi.morreu.connect(func(): _fim("Derrota"))
	heroi.mudou_hp.connect(func(h, m2): barra_hud.definir(h, m2))
	var cam := Camera2D.new()
	cam.position_smoothing_enabled = true
	cam.position_smoothing_speed = 9.0
	cam.limit_left = 0
	cam.limit_right = int(LARGURA)
	cam.limit_top = -60
	cam.limit_bottom = 780
	heroi.add_child(cam)
	_hud()
	add_child(Pad.new([
		{"acao": "plat_pular", "rot": "Pular", "c": Vector2(-120, -130), "r": 62.0},
		{"acao": "plat_atacar", "rot": "Atacar", "c": Vector2(-275, -90), "r": 50.0},
	]))

func _bloco(r: Rect2, mao_unica: bool) -> void:
	var sb := StaticBody2D.new()
	sb.collision_layer = 1
	sb.position = r.position + r.size * 0.5
	var cs := CollisionShape2D.new()
	var rs := RectangleShape2D.new()
	rs.size = r.size
	cs.shape = rs
	cs.one_way_collision = mao_unica
	sb.add_child(cs)
	var h := r.size * 0.5
	var terra := Polygon2D.new()
	terra.polygon = PackedVector2Array([Vector2(-h.x, -h.y), Vector2(h.x, -h.y), Vector2(h.x, h.y), Vector2(-h.x, h.y)])
	terra.color = Color(0.55, 0.38, 0.22) if not mao_unica else Color(0.85, 0.7, 0.4)
	sb.add_child(terra)
	if not mao_unica:
		var grama := Polygon2D.new()
		grama.polygon = PackedVector2Array([Vector2(-h.x, -h.y), Vector2(h.x, -h.y), Vector2(h.x, -h.y + 12), Vector2(-h.x, -h.y + 12)])
		grama.color = Color(0.3, 0.7, 0.3)
		sb.add_child(grama)
	add_child(sb)

func _hud() -> void:
	barra_hud = Barra.new()
	barra_hud.largura = 200
	barra_hud.altura = 18
	barra_hud.mostrar_numero = true
	barra_hud.position = Vector2(120, 22)
	barra_hud.definir(5, 5)
	ui.add_child(barra_hud)
	fim = Label.new()
	fim.set_anchors_preset(Control.PRESET_CENTER)
	fim.position = Vector2(-130, -110)
	fim.add_theme_font_size_override("font_size", 80)
	fim.add_theme_color_override("font_outline_color", Color.BLACK)
	fim.add_theme_constant_override("outline_size", 12)
	fim.visible = false
	ui.add_child(fim)
	btn_recomecar = U.criar_botao("Recomeçar", Vector2(300, 90), Vector2.ZERO, 36)
	btn_recomecar.set_anchors_preset(Control.PRESET_CENTER)
	btn_recomecar.position = Vector2(-150, 10)
	btn_recomecar.visible = false
	btn_recomecar.pressed.connect(func(): get_tree().reload_current_scene())
	ui.add_child(btn_recomecar)

func _fim(texto: String) -> void:
	fim.text = texto
	fim.visible = true
	btn_recomecar.visible = true

func _process(_dt: float) -> void:
	if heroi and not heroi.fim and heroi.vivo and heroi.global_position.x > 3490.0:
		heroi.fim = true
		_fim("Vitória")

func entrada(e: InputEvent) -> void:
	if e.is_action_pressed("reiniciar"):
		get_tree().reload_current_scene()
