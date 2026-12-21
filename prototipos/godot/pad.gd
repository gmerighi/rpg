class_name Pad
extends CanvasLayer
## Controles de toque: joystick virtual à esquerda e botões de ação à direita.
## Injeta InputEventAction, então o jogo continua lendo só o Input Map.

var botoes: Array = []      # {acao, rot, c (Vector2 de offset a partir do canto inf. dir.), r, dedo}
var stick_dedo := -1
var stick_vec := Vector2.ZERO
var stick_centro := Vector2(150, -150)   # offset a partir do canto inferior esquerdo
var stick_raio := 90.0
var ctl: Control
var _ativas := {}

func _init(lista_botoes: Array = []) -> void:
	layer = 15
	botoes = lista_botoes
	for b in botoes:
		b["dedo"] = -1

func _ready() -> void:
	visible = U.toque_ativo()
	ctl = Control.new()
	ctl.set_anchors_preset(Control.PRESET_FULL_RECT)
	ctl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ctl.draw.connect(_desenhar)
	add_child(ctl)

func _tam() -> Vector2:
	return get_viewport().get_visible_rect().size

func _centro_stick() -> Vector2:
	return Vector2(stick_centro.x, _tam().y + stick_centro.y)

func _centro_botao(b: Dictionary) -> Vector2:
	return _tam() + b["c"]

func _desenhar() -> void:
	var cs := _centro_stick()
	ctl.draw_circle(cs, stick_raio, Color(1, 1, 1, 0.12))
	ctl.draw_arc(cs, stick_raio, 0, TAU, 48, Color(1, 1, 1, 0.4), 3.0)
	ctl.draw_circle(cs + stick_vec * stick_raio * 0.7, 38, Color(1, 1, 1, 0.45))
	var fonte := ThemeDB.fallback_font
	for b in botoes:
		var c := _centro_botao(b)
		var ativo: bool = b["dedo"] != -1
		ctl.draw_circle(c, b["r"], Color(1, 1, 1, 0.35 if ativo else 0.16))
		ctl.draw_arc(c, b["r"], 0, TAU, 40, Color(1, 1, 1, 0.5), 3.0)
		var tam: int = 22 if b["r"] > 55 else (16 if b["r"] > 30 else 18)
		ctl.draw_string(fonte, c + Vector2(-b["r"], tam * 0.35), b["rot"], HORIZONTAL_ALIGNMENT_CENTER, b["r"] * 2, tam, Color.WHITE)

func _acao(nome: String, pressionada: bool, forca := 1.0) -> void:
	var tem: bool = _ativas.get(nome, false)
	if pressionada == tem and forca == 1.0:
		return
	var ev := InputEventAction.new()
	ev.action = nome
	ev.pressed = pressionada
	ev.strength = forca if pressionada else 0.0
	Input.parse_input_event(ev)
	_ativas[nome] = pressionada

func _atualizar_stick(pos: Vector2) -> void:
	var d := (pos - _centro_stick())
	stick_vec = d.limit_length(stick_raio) / stick_raio
	var dz := 0.25
	_acao("mover_esq", stick_vec.x < -dz, -stick_vec.x if stick_vec.x < -dz else 1.0)
	_acao("mover_dir", stick_vec.x > dz, stick_vec.x if stick_vec.x > dz else 1.0)
	_acao("mover_cima", stick_vec.y < -dz, -stick_vec.y if stick_vec.y < -dz else 1.0)
	_acao("mover_baixo", stick_vec.y > dz, stick_vec.y if stick_vec.y > dz else 1.0)
	ctl.queue_redraw()

func _soltar_stick() -> void:
	stick_dedo = -1
	stick_vec = Vector2.ZERO
	for a in ["mover_esq", "mover_dir", "mover_cima", "mover_baixo"]:
		_acao(a, false)
	ctl.queue_redraw()

func _input(e: InputEvent) -> void:
	if not visible:
		return
	if e is InputEventScreenTouch:
		if e.pressed:
			if stick_dedo == -1 and e.position.distance_to(_centro_stick()) < stick_raio * 1.7:
				stick_dedo = e.index
				_atualizar_stick(e.position)
				return
			for b in botoes:
				if b["dedo"] == -1 and e.position.distance_to(_centro_botao(b)) < b["r"] * 1.25:
					b["dedo"] = e.index
					_acao(b["acao"], true)
					ctl.queue_redraw()
					return
		else:
			if e.index == stick_dedo:
				_soltar_stick()
			for b in botoes:
				if b["dedo"] == e.index:
					b["dedo"] = -1
					_acao(b["acao"], false)
					ctl.queue_redraw()
	elif e is InputEventScreenDrag and e.index == stick_dedo:
		_atualizar_stick(e.position)

func _exit_tree() -> void:
	for a in _ativas:
		if _ativas[a]:
			Input.action_release(a)
