extends Previa
## Prévia 3: tático em grade 12x8.

const COLS := 12
const LINHAS := 8
const CEL := 80
const ORIGEM := Vector2(160, 40)
const MOV := 4
const OBSTACULOS := [Vector2i(4, 2), Vector2i(4, 3), Vector2i(5, 3), Vector2i(6, 5), Vector2i(6, 6), Vector2i(7, 1), Vector2i(7, 2), Vector2i(8, 5), Vector2i(3, 6), Vector2i(5, 0), Vector2i(2, 4), Vector2i(9, 3)]
const HEROIS := [
	{"c": "warrior", "nome": "Guerreiro", "hp": 100, "atk": 26, "rango": 1, "cel": Vector2i(0, 1)},
	{"c": "mage", "nome": "Mago", "hp": 70, "atk": 22, "rango": 3, "cel": Vector2i(1, 3)},
	{"c": "rogue", "nome": "Ladino", "hp": 75, "atk": 18, "rango": 3, "cel": Vector2i(0, 5)},
	{"c": "dwarf", "nome": "Anão", "hp": 115, "atk": 24, "rango": 1, "cel": Vector2i(1, 6)},
]
const INIMIGOS := [
	{"c": "green-slime", "nome": "Slime", "hp": 40, "atk": 10, "rango": 1, "alt": 70, "cel": Vector2i(11, 1)},
	{"c": "goblin-scout", "nome": "Goblin", "hp": 45, "atk": 12, "rango": 1, "alt": 90, "cel": Vector2i(10, 3)},
	{"c": "skeleton-warrior", "nome": "Esqueleto", "hp": 70, "atk": 16, "rango": 1, "alt": 100, "cel": Vector2i(11, 4)},
	{"c": "goblin-mage", "nome": "Goblin Mago", "hp": 35, "atk": 12, "rango": 2, "alt": 90, "cel": Vector2i(10, 6)},
	{"c": "orc-warrior", "nome": "Orc", "hp": 95, "atk": 20, "rango": 1, "alt": 105, "cel": Vector2i(11, 7)},
]

var grade: Node2D
var unidades: Node2D
var todos: Array = []
var sel: Variant = null              # unidade selecionada
var alcance := {}           # célula -> {"d": passos, "de": célula anterior}
var alvos: Array = []       # inimigos atacáveis agora
var ocupado := false        # animação em curso
var terminou := false
var btn_fim: Button
var fim_label: Label
var btn_recomecar: Button
var hover := Vector2i(-1, -1)

func iniciar() -> void:
	grade = Node2D.new()
	grade.z_index = -10
	grade.draw.connect(_desenhar)
	add_child(grade)
	unidades = Node2D.new()
	unidades.y_sort_enabled = true
	add_child(unidades)
	for d in HEROIS:
		_criar(d, true)
	for d in INIMIGOS:
		_criar(d, false)
	btn_fim = U.criar_botao("Fim de turno", Vector2(150, 90), Vector2(1122, 590), 20)
	btn_fim.pressed.connect(_fim_de_turno)
	btn_fim.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	btn_fim.position = Vector2(-158, -110)
	ui.add_child(btn_fim)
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

# ---------- helpers de grade ----------
func _centro(c: Vector2i) -> Vector2:
	return ORIGEM + Vector2(c.x + 0.5, c.y + 0.5) * CEL

func _pes(c: Vector2i) -> Vector2:
	return _centro(c) + Vector2(0, 30)

func _dentro(c: Vector2i) -> bool:
	return c.x >= 0 and c.y >= 0 and c.x < COLS and c.y < LINHAS

func _unidade_em(c: Vector2i) -> Variant:
	for u in todos:
		if u["vivo"] and u["cel"] == c:
			return u
	return null

func _livre(c: Vector2i) -> bool:
	return _dentro(c) and not OBSTACULOS.has(c) and _unidade_em(c) == null

func _dist(a: Vector2i, b: Vector2i) -> int:
	return absi(a.x - b.x) + absi(a.y - b.y)

func _criar(d: Dictionary, heroi: bool) -> void:
	var no := Node2D.new()
	no.position = _pes(d["cel"])
	var spr: Node2D = U.criar_heroi(d["c"], 96) if heroi else U.criar_inimigo(d["c"], d["alt"])
	var corpo := Node2D.new()
	corpo.add_child(spr)
	no.add_child(corpo)
	no.draw.connect(func():
		no.draw_set_transform(Vector2.ZERO, 0, Vector2(1, 0.35))
		no.draw_circle(Vector2.ZERO, 26, Color(0, 0, 0, 0.3)))
	var barra := Barra.new()
	barra.position = Vector2(0, 2)
	barra.largura = 60
	barra.altura = 7
	barra.mostrar_numero = true
	barra.definir(d["hp"], d["hp"])
	no.add_child(barra)
	unidades.add_child(no)
	todos.append({"heroi": heroi, "no": no, "corpo": corpo, "spr": spr, "barra": barra, "nome": d["nome"], "cel": d["cel"],
		"hp": float(d["hp"]), "atk": float(d["atk"]), "rango": d["rango"], "vivo": true, "moveu": false, "agiu": false,
		"alt": 96.0 if heroi else float(d["alt"])})

func _herois() -> Array:
	return todos.filter(func(u): return u["vivo"] and u["heroi"])

func _inimigos() -> Array:
	return todos.filter(func(u): return u["vivo"] and not u["heroi"])

## BFS limitada a MOV passos. Bloqueia obstáculos e unidades (menos a própria).
func _bfs(u: Dictionary) -> Dictionary:
	var res := {u["cel"]: {"d": 0, "de": u["cel"]}}
	var fila: Array = [u["cel"]]
	while not fila.is_empty():
		var c: Vector2i = fila.pop_front()
		if res[c]["d"] >= MOV:
			continue
		for dir in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var n: Vector2i = c + dir
			if res.has(n) or not _livre(n):
				continue
			res[n] = {"d": res[c]["d"] + 1, "de": c}
			fila.append(n)
	return res

func _caminho(res: Dictionary, destino: Vector2i) -> Array:
	var p: Array = []
	var c := destino
	while res[c]["d"] > 0:
		p.push_front(c)
		c = res[c]["de"]
	return p

func _atacaveis(u: Dictionary, de: Vector2i) -> Array:
	var lista: Array = []
	for o in todos:
		if o["vivo"] and o["heroi"] != u["heroi"]:
			var d := _dist(de, o["cel"])
			if d >= 1 and d <= u["rango"]:
				lista.append(o)
	return lista

# ---------- desenho ----------
func _desenhar() -> void:
	grade.draw_rect(Rect2(0, 0, 1280, 720), Color(0.12, 0.13, 0.18))
	for x in COLS:
		for y in LINHAS:
			var r := Rect2(ORIGEM + Vector2(x, y) * CEL, Vector2(CEL, CEL))
			grade.draw_rect(r, Color(0.3, 0.45, 0.3) if (x + y) % 2 == 0 else Color(0.27, 0.41, 0.27))
			var c := Vector2i(x, y)
			if OBSTACULOS.has(c):
				grade.draw_rect(r.grow(-6), Color(0.45, 0.45, 0.5))
				grade.draw_rect(Rect2(r.position + Vector2(10, 10), r.size - Vector2(20, 30)), Color(0.6, 0.6, 0.66))
			if alcance.has(c) and alcance[c]["d"] > 0:
				grade.draw_rect(r.grow(-2), Color(0.3, 0.6, 1.0, 0.45))
			if hover == c and alcance.has(c) and alcance[c]["d"] > 0:
				grade.draw_rect(r.grow(-2), Color(1, 1, 1, 0.25))
	for o in alvos:
		var r := Rect2(ORIGEM + Vector2(o["cel"]) * CEL, Vector2(CEL, CEL))
		grade.draw_rect(r.grow(-2), Color(1, 0.2, 0.2, 0.45))
	if sel != null:
		var r := Rect2(ORIGEM + Vector2(sel["cel"]) * CEL, Vector2(CEL, CEL))
		grade.draw_rect(r.grow(-2), Color(1, 0.9, 0.2), false, 4.0)
	grade.draw_rect(Rect2(ORIGEM, Vector2(COLS, LINHAS) * CEL), Color(0, 0, 0, 0.6), false, 3.0)

# ---------- entrada ----------
func entrada(e: InputEvent) -> void:
	if e is InputEventMouseMotion:
		var h := Vector2i(((e.position - ORIGEM) / CEL).floor())
		if h != hover:
			hover = h
			grade.queue_redraw()
	elif e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
		if ocupado or terminou:
			return
		var c := Vector2i(((e.position - ORIGEM) / CEL).floor())
		if _dentro(c):
			_clicou(c)

func _clicou(c: Vector2i) -> void:
	var u: Variant = _unidade_em(c)
	if sel != null:
		# atacar alvo destacado
		if u != null and alvos.has(u):
			_atacar_e_encerrar(sel, u)
			return
		if u == sel:
			if sel["moveu"]:
				_encerrar(sel)
			else:
				_selecionar(null)
			return
		if not sel["moveu"] and alcance.has(c) and alcance[c]["d"] > 0:
			_mover_selecionado(c)
			return
	if u != null and u["heroi"] and not u["agiu"] and (sel == null or not sel["moveu"]):
		_selecionar(u)
	elif sel != null and not sel["moveu"]:
		_selecionar(null)

func _selecionar(u) -> void:
	sel = u
	alcance = {}
	alvos = []
	if u != null:
		alcance = _bfs(u) if not u["moveu"] else {}
		alvos = _atacaveis(u, u["cel"])
	grade.queue_redraw()

func _encerrar(u: Dictionary) -> void:
	u["agiu"] = true
	u["spr"].modulate = Color(0.55, 0.55, 0.55)
	_selecionar(null)

func _mover_selecionado(c: Vector2i) -> void:
	var u: Dictionary = sel
	var caminho := _caminho(alcance, c)
	alcance = {}
	alvos = []
	grade.queue_redraw()
	ocupado = true
	await _andar(u, caminho)
	u["moveu"] = true
	ocupado = false
	if terminou or not is_inside_tree():
		return
	alvos = _atacaveis(u, u["cel"])
	if alvos.is_empty():
		_encerrar(u)
	else:
		grade.queue_redraw()

func _andar(u: Dictionary, caminho: Array) -> void:
	var spr = u["spr"]
	if u["heroi"]:
		spr.play("walk")
	for c in caminho:
		var antes: Vector2i = u["cel"]
		_virar(u, c.x - antes.x)
		u["cel"] = c
		var t := create_tween().set_parallel(true)
		t.tween_property(u["no"], "position", _pes(c), 0.16)
		if not u["heroi"]:
			var h := create_tween()
			h.tween_property(spr, "position:y", -12.0, 0.08)
			h.tween_property(spr, "position:y", 0.0, 0.08)
		await t.finished
	if u["heroi"]:
		spr.play("idle")

func _virar(u: Dictionary, dx: int) -> void:
	if dx == 0: return
	# heróis olham para a direita; inimigos, para a esquerda
	u["spr"].flip_h = (dx < 0) if u["heroi"] else (dx > 0)

func _atacar_e_encerrar(a: Dictionary, alvo: Dictionary) -> void:
	alvos = []
	alcance = {}
	grade.queue_redraw()
	ocupado = true
	await _atacar(a, alvo)
	ocupado = false
	if not is_inside_tree(): return
	if a["vivo"] and a["heroi"]:
		_encerrar(a)
	_checar_fim()

func _atacar(a: Dictionary, alvo: Dictionary) -> void:
	_virar(a, alvo["cel"].x - a["cel"].x)
	if a["heroi"]:
		a["spr"].play("attack")
		await get_tree().create_timer(0.2).timeout
	else:
		var dx: float = signf(float(alvo["cel"].x - a["cel"].x)) * 16.0
		var tq := create_tween()
		tq.tween_property(a["corpo"], "position:x", dx, 0.08)
		tq.tween_property(a["corpo"], "position:x", 0.0, 0.1)
		await get_tree().create_timer(0.1).timeout
	if a["rango"] > 1:
		var p := Polygon2D.new()
		var pts := PackedVector2Array()
		for i in 12: pts.append(Vector2.RIGHT.rotated(TAU * i / 12.0) * 9)
		p.polygon = pts
		p.color = Color(0.5, 0.85, 1.0) if a["heroi"] else Color(0.8, 1.0, 0.4)
		p.position = a["no"].position + Vector2(0, -50)
		p.z_index = 80
		add_child(p)
		var t := p.create_tween()
		t.tween_property(p, "position", alvo["no"].position + Vector2(0, -40), 0.2)
		t.tween_callback(p.queue_free)
		await t.finished
	_dano(alvo, a["atk"] * randf_range(0.9, 1.1))
	await get_tree().create_timer(0.3).timeout
	if a["heroi"] and a["vivo"]:
		a["spr"].play("idle")

func _dano(u: Dictionary, valor: float) -> void:
	var v := int(maxf(1.0, round(valor)))
	u["hp"] = maxf(0.0, u["hp"] - v)
	u["barra"].definir(u["hp"])
	U.numero_flutuante(unidades, u["no"].position + Vector2(0, -u["alt"] - 6), str(v), Color(1, 0.9, 0.3), 30)
	U.piscar(u["spr"], 0.15)
	var t: Tween = u["corpo"].create_tween()
	for i in 4:
		t.tween_property(u["corpo"], "position:x", 7.0 * (1 if i % 2 == 0 else -1), 0.04)
	t.tween_property(u["corpo"], "position:x", 0.0, 0.04)
	if u["hp"] <= 0.0:
		u["vivo"] = false
		u["barra"].visible = false
		var tw: Tween = u["no"].create_tween()
		tw.tween_property(u["no"], "modulate:a", 0.0, 0.5)

func _checar_fim() -> bool:
	var texto := ""
	if _inimigos().is_empty(): texto = "Vitória"
	elif _herois().is_empty(): texto = "Derrota"
	if texto == "":
		return false
	terminou = true
	btn_fim.disabled = true
	fim_label.text = texto
	fim_label.visible = true
	btn_recomecar.visible = true
	return true

# ---------- turno inimigo ----------
func _fim_de_turno() -> void:
	if ocupado or terminou:
		return
	_selecionar(null)
	ocupado = true
	btn_fim.disabled = true
	for u in _inimigos():
		if not u["vivo"] or terminou: continue
		await _turno_ia(u)
		if not is_inside_tree(): return
		if _checar_fim():
			ocupado = false
			return
	for h in _herois():
		h["moveu"] = false
		h["agiu"] = false
		h["spr"].modulate = Color.WHITE
	ocupado = false
	btn_fim.disabled = false

func _turno_ia(u: Dictionary) -> void:
	var hs := _herois()
	if hs.is_empty(): return
	var alvo: Dictionary = hs[0]
	for h in hs:
		if _dist(u["cel"], h["cel"]) < _dist(u["cel"], alvo["cel"]):
			alvo = h
	var res := _bfs(u)
	var melhor: Vector2i = u["cel"]
	var melhor_nota := 1e9
	for c in res:
		# prefere casas de onde já alcança o alvo; senão, a mais próxima dele
		var falta := maxi(0, _dist(c, alvo["cel"]) - u["rango"])
		var nota: float = falta * 100.0 + res[c]["d"]
		if nota < melhor_nota:
			melhor_nota = nota
			melhor = c
	if melhor != u["cel"]:
		await _andar(u, _caminho(res, melhor))
	var em_alcance := _atacaveis(u, u["cel"])
	if not em_alcance.is_empty():
		var a: Dictionary = alvo if em_alcance.has(alvo) else em_alcance[0]
		await _atacar(u, a)
	await get_tree().create_timer(0.15).timeout
