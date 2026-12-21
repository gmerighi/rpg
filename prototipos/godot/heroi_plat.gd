class_name HeroiPlat
extends CharacterBody2D
## Herói de plataforma: coyote time, jump buffer, altura variável.

signal morreu
signal mudou_hp(hp: int, maximo: int)

const GRAV := 1800.0
const VMAX := 270.0
const ACEL := 2400.0
const ATRITO := 2800.0
const ACEL_AR := 1700.0
const PULO := -740.0
const CORTE := 0.45
const COYOTE := 0.10
const BUFFER := 0.10

var classe := "warrior"
var hp := 5
var hp_max := 5
var coyote := 0.0
var buffer := 0.0
var invul := 0.0
var t_ataque := 0.0
var cd_ataque := 0.0
var golpe_em := -1.0
var facing := 1.0
var sprite: AnimatedSprite2D
var inicio := Vector2.ZERO
var vivo := true
var fim := false

func _ready() -> void:
	collision_layer = 2
	collision_mask = 1
	var cs := CollisionShape2D.new()
	var c := CapsuleShape2D.new()
	c.radius = 20
	c.height = 86
	cs.shape = c
	cs.position = Vector2(0, -43)
	add_child(cs)
	_sprite("warrior")
	inicio = position

func _sprite(c: String) -> void:
	classe = c
	if sprite:
		sprite.queue_free()
	sprite = U.criar_heroi(c, 108)
	add_child(sprite)

func _draw() -> void:
	draw_set_transform(Vector2.ZERO, 0, Vector2(1, 0.3))
	draw_circle(Vector2.ZERO, 26, Color(0, 0, 0, 0.25))

func _physics_process(dt: float) -> void:
	if not vivo or fim:
		velocity.x = move_toward(velocity.x, 0.0, ATRITO * dt)
		velocity.y += GRAV * dt
		move_and_slide()
		return
	invul -= dt
	cd_ataque -= dt
	t_ataque -= dt
	for i in range(1, 5):
		if Input.is_action_just_pressed("classe_%d" % i) and U.HEROIS[i - 1] != classe:
			_sprite(U.HEROIS[i - 1])
	var no_chao := is_on_floor()
	coyote = COYOTE if no_chao else coyote - dt
	buffer = BUFFER if Input.is_action_just_pressed("plat_pular") else buffer - dt
	if not no_chao:
		velocity.y = minf(velocity.y + GRAV * dt, 1200.0)
	if buffer > 0.0 and coyote > 0.0:
		velocity.y = PULO
		buffer = 0.0
		coyote = 0.0
	if Input.is_action_just_released("plat_pular") and velocity.y < 0.0:
		velocity.y *= CORTE          # altura variável: soltar cedo corta o pulo
	var dir := Input.get_axis("mover_esq", "mover_dir")
	if absf(dir) > 0.1:
		facing = signf(dir)
		var a := ACEL if no_chao else ACEL_AR
		velocity.x = move_toward(velocity.x, dir * VMAX, a * dt)
	else:
		velocity.x = move_toward(velocity.x, 0.0, ATRITO * dt)
	# ataque
	if Input.is_action_just_pressed("plat_atacar") and cd_ataque <= 0.0:
		cd_ataque = 0.4
		t_ataque = 0.3
		golpe_em = 0.1
		sprite.play("attack")
	if golpe_em >= 0.0:
		golpe_em -= dt
		if golpe_em < 0.0:
			_golpe()
	var vy_antes := velocity.y
	move_and_slide()
	_contato(vy_antes)
	if global_position.y > 1000.0:
		_cair()
	_animar(no_chao)

func _animar(no_chao: bool) -> void:
	sprite.flip_h = facing < 0.0
	if t_ataque > 0.0:
		pass
	elif not no_chao:
		if sprite.animation != "walk":
			sprite.play("walk")
		sprite.pause()
		sprite.frame = 1
	elif absf(velocity.x) > 30.0:
		if sprite.animation != "walk" or not sprite.is_playing():
			sprite.play("walk")
		sprite.speed_scale = clampf(absf(velocity.x) / VMAX, 0.5, 1.2)
	else:
		sprite.speed_scale = 1.0
		if sprite.animation != "idle":
			sprite.play("idle")
	if t_ataque <= 0.0 and sprite.animation == "attack":
		sprite.play("idle")
	sprite.modulate.a = (0.45 if int(invul * 22.0) % 2 == 0 else 1.0) if invul > 0.0 else 1.0

func _retangulo() -> Rect2:
	return Rect2(global_position.x - 18, global_position.y - 84, 36, 84)

func _golpe() -> void:
	var caixa := Rect2(global_position.x + (8 if facing > 0 else -78), global_position.y - 90, 70, 80)
	var efeito := Polygon2D.new()
	efeito.polygon = PackedVector2Array([caixa.position, caixa.position + Vector2(caixa.size.x, 0), caixa.position + caixa.size, caixa.position + Vector2(0, caixa.size.y)])
	efeito.color = Color(1, 1, 1, 0.4)
	efeito.z_index = 60
	get_parent().add_child(efeito)
	var tw := efeito.create_tween()
	tw.tween_property(efeito, "modulate:a", 0.0, 0.15)
	tw.tween_callback(efeito.queue_free)
	for e in get_tree().get_nodes_in_group("inimigos"):
		if caixa.intersects(e.retangulo()):
			e.sofrer(1, global_position.x)
			U.numero_flutuante(get_parent(), e.global_position + Vector2(0, -e.cfg["alt"]), "1")

func _contato(vy_antes: float) -> void:
	for e in get_tree().get_nodes_in_group("inimigos"):
		if not _retangulo().intersects(e.retangulo()):
			continue
		var topo: float = e.global_position.y - e.cfg["alt"]
		if vy_antes > 0.0 and global_position.y < topo + 34.0:
			e.sofrer(99, global_position.x)      # pisão
			velocity.y = -520.0
			coyote = 0.0
		else:
			sofrer(global_position.x - e.global_position.x)

func sofrer(sentido: float) -> void:
	if invul > 0.0 or not vivo:
		return
	hp -= 1
	mudou_hp.emit(hp, hp_max)
	U.piscar(sprite)
	invul = 1.0
	velocity = Vector2(signf(sentido) * 320.0, -380.0)
	if hp <= 0:
		vivo = false
		morreu.emit()

func _cair() -> void:
	hp -= 1
	mudou_hp.emit(hp, hp_max)
	if hp <= 0:
		vivo = false
		morreu.emit()
		return
	global_position = inicio
	velocity = Vector2.ZERO
	invul = 1.0
