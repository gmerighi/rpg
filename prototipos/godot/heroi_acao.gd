class_name HeroiAcao
extends CharacterBody2D
## Herói da prévia de ação top-down.

signal morreu

const STATS := {
	"warrior": {"nome": "Guerreiro", "hp": 120.0, "vel": 220.0, "dano": 18.0, "raio": 80.0, "arco": 110.0, "cd": 0.34, "kb": 320.0, "ranged": false},
	"dwarf":   {"nome": "Anão",      "hp": 150.0, "vel": 190.0, "dano": 26.0, "raio": 70.0, "arco": 100.0, "cd": 0.50, "kb": 420.0, "ranged": false},
	"mage":    {"nome": "Mago",      "hp": 80.0,  "vel": 210.0, "dano": 16.0, "raio": 0.0,  "arco": 0.0,   "cd": 0.50, "kb": 200.0, "ranged": true, "cor": Color(0.4, 0.75, 1.0)},
	"rogue":   {"nome": "Ladino",    "hp": 90.0,  "vel": 265.0, "dano": 9.0,  "raio": 0.0,  "arco": 0.0,   "cd": 0.22, "kb": 140.0, "ranged": true, "cor": Color(0.7, 1.0, 0.5)},
}

var classe := "warrior"
var st: Dictionary
var hp := 100.0
var hp_max := 100.0
var vivo := true
var facing := Vector2.RIGHT
var vel_in := Vector2.ZERO      # velocidade vinda do controle
var kb := Vector2.ZERO          # empurrão (decai)
var t_ataque := 0.0
var cd_ataque := 0.0
var golpe_em := -1.0            # contagem até o golpe efetivo
var t_dash := 0.0
var cd_dash := 0.0
var dash_dir := Vector2.RIGHT
var invul := 0.0
var defendendo := false
var sprite: AnimatedSprite2D
var barra: Barra
var cena_pai: Node

signal mudou_classe(nome: String)

func _ready() -> void:
	collision_layer = 2
	collision_mask = 1
	motion_mode = CharacterBody2D.MOTION_MODE_FLOATING
	var cs := CollisionShape2D.new()
	var c := CircleShape2D.new()
	c.radius = 18
	cs.shape = c
	cs.position = Vector2(0, -18)
	add_child(cs)
	barra = Barra.new()
	barra.position = Vector2(0, -128)
	barra.largura = 56
	add_child(barra)
	add_to_group("heroi")
	trocar_classe("warrior", true)

func trocar_classe(nova: String, inicial := false) -> void:
	var frac := 1.0 if inicial else hp / hp_max
	classe = nova
	st = STATS[nova]
	hp_max = st["hp"]
	hp = hp_max * frac
	if sprite:
		sprite.queue_free()
	sprite = U.criar_heroi(nova, 105)
	add_child(sprite)
	move_child(sprite, 0)
	barra.definir(hp, hp_max)
	mudou_classe.emit(st["nome"])

func curar_total() -> void:
	hp = hp_max
	vivo = true
	invul = 1.0
	barra.definir(hp, hp_max)
	sprite.modulate.a = 1.0

func _draw() -> void:
	draw_set_transform(Vector2.ZERO, 0, Vector2(1, 0.4))
	draw_circle(Vector2.ZERO, 30, Color(0, 0, 0, 0.3))

func _physics_process(dt: float) -> void:
	if not vivo:
		velocity = Vector2.ZERO
		return
	cd_ataque -= dt
	cd_dash -= dt
	invul -= dt
	t_ataque -= dt
	t_dash -= dt
	for i in range(1, 5):
		if Input.is_action_just_pressed("classe_%d" % i) and U.HEROIS[i - 1] != classe:
			trocar_classe(U.HEROIS[i - 1])
	var dir := Input.get_vector("mover_esq", "mover_dir", "mover_cima", "mover_baixo")
	defendendo = Input.is_action_pressed("defender") and t_dash <= 0.0 and t_ataque <= 0.0
	if dir.length() > 0.1 and t_ataque <= 0.0:
		facing = dir.normalized()
	# dash: invulnerabilidade curta
	if Input.is_action_just_pressed("dash") and cd_dash <= 0.0 and t_dash <= 0.0:
		t_dash = 0.18
		cd_dash = 0.65
		invul = maxf(invul, 0.28)
		dash_dir = dir.normalized() if dir.length() > 0.1 else facing
		U.piscar(sprite, 0.1)
	# ataque
	if Input.is_action_just_pressed("atacar") and cd_ataque <= 0.0 and not defendendo and t_dash <= 0.0:
		t_ataque = 0.28
		cd_ataque = st["cd"]
		golpe_em = 0.1
		sprite.play("attack")
	if golpe_em >= 0.0:
		golpe_em -= dt
		if golpe_em < 0.0:
			if st["ranged"]: _disparar()
			else: _golpe()
	# movimento: aceleração e atrito
	var vmax: float = st["vel"]
	if defendendo: vmax *= 0.4
	if t_ataque > 0.0: vmax *= 0.5
	if t_dash > 0.0:
		vel_in = dash_dir * 640.0
	elif dir.length() > 0.1:
		vel_in = vel_in.move_toward(dir * vmax, 1900.0 * dt)
	else:
		vel_in = vel_in.move_toward(Vector2.ZERO, 1600.0 * dt)
	kb = kb.move_toward(Vector2.ZERO, 1300.0 * dt)
	velocity = vel_in + kb
	move_and_slide()
	_animar()

func _animar() -> void:
	if absf(facing.x) > 0.1:
		sprite.flip_h = facing.x < 0.0
	var alvo := "idle"
	if t_ataque > 0.0: alvo = "attack"
	elif defendendo: alvo = "defend"
	elif vel_in.length() > 25.0: alvo = "walk"
	if sprite.animation != alvo:
		sprite.play(alvo)
	if invul > 0.0 and t_dash <= 0.0:
		sprite.modulate.a = 0.45 if int(invul * 22.0) % 2 == 0 else 1.0
	elif t_dash > 0.0:
		sprite.modulate.a = 0.4
	else:
		sprite.modulate.a = 1.0

func _golpe() -> void:
	var acertou := false
	var raio: float = st["raio"]
	var meio: float = deg_to_rad(st["arco"]) * 0.5
	for e in get_tree().get_nodes_in_group("inimigos"):
		var d: Vector2 = e.global_position - global_position
		if d.length() < raio + 18.0 and absf(facing.angle_to(d)) < meio:
			e.sofrer(st["dano"], d.normalized() * st["kb"])
			acertou = true
	_efeito_arco(raio, meio)
	if acertou:
		U.hit_stop(get_tree(), 0.06)

func _efeito_arco(raio: float, meio: float) -> void:
	var p := Polygon2D.new()
	var pts := PackedVector2Array([Vector2.ZERO])
	for i in range(13):
		pts.append(Vector2.RIGHT.rotated(lerpf(-meio, meio, i / 12.0)) * raio)
	p.polygon = pts
	p.color = Color(1, 1, 1, 0.55)
	p.global_position = global_position + Vector2(0, -30)
	p.rotation = facing.angle()
	p.z_index = 60
	get_parent().add_child(p)
	var t := p.create_tween()
	t.tween_property(p, "modulate:a", 0.0, 0.16)
	t.tween_callback(p.queue_free)

func _disparar() -> void:
	var pr := Projetil.new()
	pr.dir = facing
	pr.dano = st["dano"]
	pr.cor = st["cor"]
	pr.position = position + Vector2(0, -45) + facing * 30.0
	get_parent().add_child(pr)

func sofrer(dano: float, de: Vector2) -> void:
	if not vivo or invul > 0.0:
		return
	var f := 1.0
	if defendendo: f = 0.3
	var real := ceilf(dano * f)
	hp -= real
	barra.definir(hp)
	U.numero_flutuante(get_parent(), global_position + Vector2(0, -120), str(int(real)), Color(1, 0.4, 0.4))
	U.piscar(sprite)
	var d := (global_position - de).normalized()
	kb = d * (130.0 if defendendo else 360.0)
	invul = 0.35 if defendendo else 0.7
	if hp <= 0.0:
		vivo = false
		sprite.modulate.a = 0.4
		sprite.stop()
		morreu.emit()
