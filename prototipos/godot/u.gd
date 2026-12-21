class_name U
extends RefCounted
## Utilitários comuns às prévias: sprites, animações, números de dano, flash branco.

const FORCAR_TOQUE := false          # true = mostra os controles de toque também no Mac
const HEROIS := ["warrior", "mage", "rogue", "dwarf"]
const ALTURA_REF := 280.0            # altura em px dos quadros de herói (escala usa isso)

static var _frames := {}
static var _tex := {}
static var _mat_flash: Shader

static func toque_ativo() -> bool:
	return FORCAR_TOQUE or OS.has_feature("mobile") or OS.has_feature("web_android") or OS.has_feature("web_ios") or OS.get_cmdline_user_args().has("--toque")

static func tex(caminho: String) -> Texture2D:
	if not _tex.has(caminho):
		_tex[caminho] = load(caminho)
	return _tex[caminho]

static func frames_heroi(classe: String) -> SpriteFrames:
	if _frames.has(classe):
		return _frames[classe]
	var sf := SpriteFrames.new()
	sf.remove_animation("default")
	var defs := {"idle": [2, 3.0, true], "walk": [3, 8.0, true], "attack": [3, 12.0, false], "defend": [2, 4.0, true]}
	for nome in defs:
		sf.add_animation(nome)
		sf.set_animation_speed(nome, defs[nome][1])
		sf.set_animation_loop(nome, defs[nome][2])
		for i in range(1, defs[nome][0] + 1):
			sf.add_frame(nome, tex("res://assets/poses/%s-%s-%d.png" % [classe, nome, i]))
	_frames[classe] = sf
	return sf

## Herói com os pés na origem do nó. altura = altura exibida em px.
static func criar_heroi(classe: String, altura := 100.0) -> AnimatedSprite2D:
	var s := AnimatedSprite2D.new()
	s.sprite_frames = frames_heroi(classe)
	var h := float(s.sprite_frames.get_frame_texture("idle", 0).get_height())
	s.centered = true
	s.offset = Vector2(0, -h * 0.5)
	s.scale = Vector2.ONE * (altura / ALTURA_REF)
	s.play("idle")
	s.material = material_flash()
	return s

## Inimigo (imagem única) com os pés na origem do nó.
static func criar_inimigo(nome: String, altura := 100.0) -> Sprite2D:
	var s := Sprite2D.new()
	s.texture = tex("res://assets/inimigos/%s.png" % nome)
	var h := float(s.texture.get_height())
	s.centered = true
	s.offset = Vector2(0, -h * 0.5)
	s.scale = Vector2.ONE * (altura / h)
	s.material = material_flash()
	return s

static func material_flash() -> ShaderMaterial:
	if _mat_flash == null:
		_mat_flash = Shader.new()
		_mat_flash.code = "shader_type canvas_item;\nuniform float flash : hint_range(0.0, 1.0) = 0.0;\nvoid fragment() {\n\tvec4 c = texture(TEXTURE, UV) * COLOR;\n\tCOLOR = vec4(mix(c.rgb, vec3(1.0), flash), c.a);\n}\n"
	var m := ShaderMaterial.new()
	m.shader = _mat_flash
	return m

## Pisca branco por `dur` segundos.
static func piscar(s: CanvasItem, dur := 0.12) -> void:
	if not is_instance_valid(s) or not (s.material is ShaderMaterial):
		return
	var m: ShaderMaterial = s.material
	m.set_shader_parameter("flash", 1.0)
	var t := s.create_tween()
	t.tween_property(m, "shader_parameter/flash", 0.0, dur)

## Número que sobe e some.
static func numero_flutuante(pai: Node, pos: Vector2, texto: String, cor := Color(1, 0.9, 0.3), tam := 26) -> void:
	var l := Label.new()
	l.text = texto
	l.add_theme_font_size_override("font_size", tam)
	l.add_theme_color_override("font_color", cor)
	l.add_theme_color_override("font_outline_color", Color.BLACK)
	l.add_theme_constant_override("outline_size", 6)
	l.position = pos - Vector2(20, 20)
	l.z_index = 100
	pai.add_child(l)
	var t := l.create_tween().set_parallel(true)
	t.tween_property(l, "position:y", l.position.y - 50, 0.7)
	t.tween_property(l, "modulate:a", 0.0, 0.7).set_delay(0.3)
	t.chain().tween_callback(l.queue_free)

## Pausa curta de impacto (ignora o time_scale que ela mesma muda).
static func hit_stop(arvore: SceneTree, dur := 0.06) -> void:
	Engine.time_scale = 0.05
	await arvore.create_timer(dur, true, false, true).timeout
	Engine.time_scale = 1.0

static func estilo_botao(b: Button, tam := 28, cor := Color(0.2, 0.25, 0.4)) -> void:
	b.add_theme_font_size_override("font_size", tam)
	for est in ["normal", "hover", "pressed", "disabled"]:
		var sb := StyleBoxFlat.new()
		sb.bg_color = cor
		if est == "hover": sb.bg_color = cor.lightened(0.15)
		if est == "pressed": sb.bg_color = cor.darkened(0.2)
		if est == "disabled": sb.bg_color = Color(0.2, 0.2, 0.22)
		sb.set_corner_radius_all(10)
		sb.set_border_width_all(2)
		sb.border_color = cor.lightened(0.4)
		b.add_theme_stylebox_override(est, sb)

static func criar_botao(texto: String, tam: Vector2, pos: Vector2, fonte := 28, cor := Color(0.2, 0.25, 0.4)) -> Button:
	var b := Button.new()
	b.text = texto
	b.custom_minimum_size = tam
	b.size = tam
	b.position = pos
	b.focus_mode = Control.FOCUS_NONE
	estilo_botao(b, fonte, cor)
	return b
