extends Previa
## Prévia 2: combate por turnos.

signal decidido(acao: String, alvo)

const HEROIS := [
	{"c": "warrior", "nome": "Guerreiro", "hp": 120, "atk": 22, "vel": 9},
	{"c": "mage", "nome": "Mago", "hp": 80, "atk": 24, "vel": 10},
	{"c": "rogue", "nome": "Ladino", "hp": 90, "atk": 18, "vel": 14},
	{"c": "dwarf", "nome": "Anão", "hp": 110, "atk": 20, "vel": 7},
]
const INIMIGOS := [
	{"c": "orc-warrior", "nome": "Orc", "hp": 160, "atk": 20, "vel": 8, "alt": 150},
	{"c": "goblin-mage", "nome": "Goblin Mago", "hp": 80, "atk": 16, "vel": 11, "alt": 120},
	{"c": "skeleton-mage", "nome": "Esqueleto Mago", "hp": 90, "atk": 18, "vel": 9, "alt": 135},
]

var unidades: Node2D
var herois: Array = []
var inimigos: Array = []
var painel: Control
var botoes := {}
var modo := ""
var alvo_btns := []
var marcadores := []
var fim_label: Label
var btn_recomecar: Button
var terminou := false

func iniciar() -> void:
	var fundo := Node2D.new()
	fundo.z_index = -10
	fundo.draw.connect(func():
		fundo.draw_rect(Rect2(0, 0, 1280, 720), Color(0.35, 0.5, 0.75))
		fundo.draw_rect(Rect2(0, 120, 1280, 600), Color(0.28, 0.45, 0.3))
		fundo.draw_rect(Rect2(0, 120, 1280, 6), Color(0.15, 0.28, 0.18))
		fundo.draw_circle(Vector2(1050, 70), 36, Color(1, 0.95, 0.6)))
	add_child(fundo)
	unidades = Node2D.new()
	unidades.y_sort_enabled = true
	add_child(unidades)
	for i in HEROIS.size():
		var d: Dictionary = HEROIS[i]
		var u := _criar(d, true, Vector2(240 + (i % 2) * 70, 250 + i * 105), U.criar_heroi(d["c"], 115), 115.0)
		herois.append(u)
	for i in INIMIGOS.size():
		var d: Dictionary = INIMIGOS[i]
		var u := _criar(d, false, Vector2(1010 - (i % 2) * 70, 270 + i * 165), U.criar_inimigo(d["c"], d["alt"]), float(d["alt"]))
		inimigos.append(u)
	_menu_acoes()
	_alvos()
	fim_label = Label.new()
	fim_label.set_anchors_preset(Control.PRESET_CENTER)
	fim_label.position = Vector2(-130, -110)
	fim_label.add_theme_font_size_override("font_size", 80)
	fim_label.add_theme_color_override("font_outline_color", Color.BLACK)
	fim_label.add_theme_constant_override("outline_size", 12)
	fim_label.visible = false
	ui.add_child(fim_label)
	btn_recomecar = U.criar_botao("Recomeçar", Vector2(300, 90), Vector2.ZERO, 36)
	btn_recomecar.set_anchors_preset(Control.PRESET_CENTER)
	btn_recomecar.position = Vector2(-150, 10)
	btn_recomecar.visible = false
	btn_recomecar.pressed.connect(func(): get_tree().reload_current_scene())
	ui.add_child(btn_recomecar)
	_loop()

func _criar(d: Dictionary, heroi: bool, pos: Vector2, spr: Node2D, alt: float) -> Dictionary:
	var no := Node2D.new()
	no.position = pos
	no.draw.connect(func():
		no.draw_set_transform(Vector2.ZERO, 0, Vector2(1, 0.35))
		no.draw_circle(Vector2.ZERO, alt * 0.35, Color(0, 0, 0, 0.3)))
	var corpo := Node2D.new()
	no.add_child(corpo)
	corpo.add_child(spr)
	var barra := Barra.new()
	barra.position = Vector2(0, 10)
	barra.largura = 84
	barra.altura = 8
	barra.mostrar_numero = true
	barra.definir(d["hp"], d["hp"])
	no.add_child(barra)
	var nome := Label.new()
	nome.text = d["nome"]
	nome.add_theme_font_size_override("font_size", 16)
	nome.add_theme_color_override("font_outline_color", Color.BLACK)
	nome.add_theme_constant_override("outline_size", 4)
	nome.position = Vector2(-60, -alt - 28)
	nome.size = Vector2(120, 20)
	nome.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	no.add_child(nome)
	unidades.add_child(no)
	return {"nome": d["nome"], "heroi": heroi, "no": no, "corpo": corpo, "spr": spr, "barra": barra, "classe": d["c"],
		"hp": float(d["hp"]), "hp_max": float(d["hp"]), "atk": float(d["atk"]), "vel": d["vel"], "vivo": true,
		"def": false, "cd": 0, "stun": false, "alt": alt, "base": pos}

# ---------- interface ----------
func _menu_acoes() -> void:
	painel = Control.new()
	ui.add_child(painel)
	var x := 200.0
	for par in [["Atacar", "atacar"], ["Defender", "defender"], ["Habilidade", "hab"]]:
		var b := U.criar_botao(par[0], Vector2(230, 84), Vector2(x, 628), 32)
		b.pressed.connect(_clicou_acao.bind(par[1]))
		painel.add_child(b)
		botoes[par[1]] = b
		x += 255
	painel.visible = false

func _alvos() -> void:
	for u in inimigos:
		var b := Button.new()
		b.flat = true
		b.focus_mode = Control.FOCUS_NONE
		var w: float = u["alt"] * 0.9
		b.position = u["no"].position + Vector2(-w * 0.5, -u["alt"])
		b.size = Vector2(w, u["alt"] + 20)
		b.mouse_filter = Control.MOUSE_FILTER_IGNORE
		b.pressed.connect(_clicou_alvo.bind(u))
		ui.add_child(b)
		u["btn"] = b

func _clicou_acao(a: String) -> void:
	if a == "defender" or (a == "hab" and ator["classe"] == "mage"):
		_fechar_alvos()
		decidido.emit(a, null)
	else:
		modo = a
		_abrir_alvos()

func _clicou_alvo(u: Dictionary) -> void:
	if modo == "" or not u["vivo"]:
		return
	var a := modo
	_fechar_alvos()
	decidido.emit(a, u)

func _abrir_alvos() -> void:
	_fechar_marcadores()
	for u in inimigos:
		if u["vivo"]:
			u["btn"].mouse_filter = Control.MOUSE_FILTER_STOP
			var m := _seta(Color(1, 0.3, 0.3))
			m.position = Vector2(0, -u["alt"] - 34)
			u["no"].add_child(m)
			marcadores.append(m)

func _fechar_alvos() -> void:
	modo = ""
	for u in inimigos:
		u["btn"].mouse_filter = Control.MOUSE_FILTER_IGNORE
	_fechar_marcadores()

func _fechar_marcadores() -> void:
	for m in marcadores:
		if is_instance_valid(m): m.queue_free()
	marcadores.clear()

func _seta(cor: Color) -> Polygon2D:
	var p := Polygon2D.new()
	p.polygon = PackedVector2Array([Vector2(-14, -12), Vector2(14, -12), Vector2(0, 12)])
	p.color = cor
	p.z_index = 50
	var t := p.create_tween().set_loops()
	t.tween_property(p, "position:y", p.position.y + 8, 0.3).as_relative()
	t.tween_property(p, "position:y", -8, 0.3).as_relative()
	return p

# ---------- laço de turnos ----------
var ator: Dictionary

func _vivos(lista: Array) -> Array:
	return lista.filter(func(u): return u["vivo"])

func _checar_fim() -> bool:
	var texto := ""
	if _vivos(inimigos).is_empty(): texto = "Vitória"
	elif _vivos(herois).is_empty(): texto = "Derrota"
	if texto == "":
		return false
	terminou = true
	painel.visible = false
	fim_label.text = texto
	fim_label.visible = true
	btn_recomecar.visible = true
	return true

func _loop() -> void:
	while not terminou:
		var ordem: Array = _vivos(herois) + _vivos(inimigos)
		ordem.sort_custom(func(a, b): return a["vel"] > b["vel"])
		for u in ordem:
			if not is_inside_tree(): return
			if not u["vivo"]: continue
			if _checar_fim(): return
			ator = u
			if u["def"]:
				u["def"] = false
				u["spr"].play("idle")
			var seta := _seta(Color(1, 0.9, 0.2))
			seta.position = Vector2(0, -u["alt"] - 34)
			u["no"].add_child(seta)
			if u["stun"]:
				u["stun"] = false
				await get_tree().create_timer(0.5).timeout
			elif u["heroi"]:
				await _turno_heroi(u)
			else:
				await _turno_inimigo(u)
			seta.queue_free()
			await get_tree().create_timer(0.25).timeout
		if _checar_fim(): return

func _turno_heroi(u: Dictionary) -> void:
	if u["cd"] > 0: u["cd"] -= 1
	botoes["hab"].disabled = u["cd"] > 0
	painel.visible = true
	var r = await decidido
	painel.visible = false
	var acao: String = r[0]
	var alvo = r[1]
	if acao == "defender":
		u["def"] = true
		u["spr"].play("defend")
	elif acao == "atacar":
		await _investida(u, alvo, u["atk"] * randf_range(0.9, 1.1), 1)
	else:
		u["cd"] = 3
		match u["classe"]:
			"warrior": await _investida(u, alvo, u["atk"] * 2.0, 1)
			"rogue": await _investida(u, alvo, u["atk"] * 0.85, 2)
			"dwarf":
				await _investida(u, alvo, u["atk"] * 1.8, 1)
				alvo["stun"] = true
			"mage": await _chama(u)

func _turno_inimigo(u: Dictionary) -> void:
	var alvos := _vivos(herois)
	if alvos.is_empty(): return
	var alvo: Dictionary = alvos.pick_random()
	await _investida(u, alvo, u["atk"] * randf_range(0.85, 1.15), 1)

func _chama(u: Dictionary) -> void:
	u["spr"].play("attack")
	await get_tree().create_timer(0.3).timeout
	for e in _vivos(inimigos):
		var orb := Polygon2D.new()
		var pts := PackedVector2Array()
		for i in 16: pts.append(Vector2.RIGHT.rotated(TAU * i / 16.0) * 16)
		orb.polygon = pts
		orb.color = Color(0.5, 0.8, 1)
		orb.position = u["no"].position + Vector2(40, -70)
		orb.z_index = 60
		unidades.add_child(orb)
		var t := orb.create_tween()
		t.tween_property(orb, "position", e["no"].position + Vector2(0, -e["alt"] * 0.5), 0.3)
		t.tween_callback(orb.queue_free)
	await get_tree().create_timer(0.35).timeout
	for e in _vivos(inimigos):
		_dano(e, u["atk"] * 0.9 * randf_range(0.9, 1.1))
	await get_tree().create_timer(0.4).timeout
	u["spr"].play("idle")

func _investida(u: Dictionary, alvo: Dictionary, valor: float, golpes: int) -> void:
	var no: Node2D = u["no"]
	var spr = u["spr"]
	var origem: Vector2 = no.position
	var destino: Vector2 = alvo["no"].position + Vector2(-95.0 if u["heroi"] else 95.0, 0)
	_flip(u, destino.x < origem.x)
	_andar(u, true)
	var t := create_tween()
	t.tween_property(no, "position", destino, 0.4).set_trans(Tween.TRANS_SINE)
	await t.finished
	_andar(u, false)
	for i in golpes:
		if not alvo["vivo"]: break
		if u["heroi"]:
			spr.play("attack")
			await get_tree().create_timer(0.16).timeout
		else:
			var tq := create_tween()
			tq.tween_property(u["corpo"], "position:x", -22.0, 0.07)
			tq.tween_property(u["corpo"], "position:x", 0.0, 0.1)
			await get_tree().create_timer(0.08).timeout
		_dano(alvo, valor)
		await get_tree().create_timer(0.3).timeout
	if u["heroi"]:
		spr.play("idle")
	_flip(u, destino.x > origem.x)
	_andar(u, true)
	var t2 := create_tween()
	t2.tween_property(no, "position", origem, 0.35).set_trans(Tween.TRANS_SINE)
	await t2.finished
	_andar(u, false)
	_flip(u, false)

func _flip(u: Dictionary, para_esquerda: bool) -> void:
	# heróis olham para a direita; inimigos, para a esquerda
	if u["heroi"]:
		u["spr"].flip_h = para_esquerda
	else:
		u["spr"].flip_h = not para_esquerda

func _andar(u: Dictionary, ligar: bool) -> void:
	if u["heroi"]:
		u["spr"].play("walk" if ligar else "idle")
	else:
		var spr: Sprite2D = u["spr"]
		if ligar:
			var t := spr.create_tween().set_loops(4)
			t.tween_property(spr, "position:y", -16.0, 0.05)
			t.tween_property(spr, "position:y", 0.0, 0.05)
		else:
			spr.position.y = 0.0

func _dano(u: Dictionary, valor: float) -> void:
	if u["def"]:
		valor *= 0.5
	var v := int(maxf(1.0, round(valor)))
	u["hp"] = maxf(0.0, u["hp"] - v)
	u["barra"].definir(u["hp"])
	U.numero_flutuante(unidades, u["no"].position + Vector2(0, -u["alt"] - 10), str(v), Color(1, 0.9, 0.3), 34)
	U.piscar(u["spr"], 0.15)
	var corpo: Node2D = u["corpo"]
	var t := corpo.create_tween()
	for i in 4:
		t.tween_property(corpo, "position:x", 8.0 * (1 if i % 2 == 0 else -1), 0.04)
	t.tween_property(corpo, "position:x", 0.0, 0.04)
	if u["hp"] <= 0.0:
		u["vivo"] = false
		u["barra"].visible = false
		var tw: Tween = u["no"].create_tween()
		tw.tween_property(u["no"], "modulate:a", 0.0, 0.5)
		if u.has("btn"):
			u["btn"].visible = false
