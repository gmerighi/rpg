class_name InimigoAcao
extends CharacterBody2D
## Inimigo da prévia de ação: slime (pula), goblin (persegue), esqueleto (persegue lento).

signal morreu

const TIPOS := {
	"green-slime":      {"modo": "pulo", "alt": 62.0, "hp": 30.0, "dano": 8.0, "vel": 260.0, "espera": 0.9},
	"blue-slime":       {"modo": "pulo", "alt": 66.0, "hp": 40.0, "dano": 9.0, "vel": 300.0, "espera": 0.7},
	"goblin-scout":     {"modo": "perseguir", "alt": 92.0, "hp": 40.0, "dano": 10.0, "vel": 125.0},
	"hopper-goblin":    {"modo": "perseguir", "alt": 84.0, "hp": 35.0, "dano": 9.0, "vel": 155.0},
	"skeleton-warrior": {"modo": "perseguir", "alt": 118.0, "hp": 70.0, "dano": 14.0, "vel": 85.0},
	"skeleton-mage":    {"modo": "perseguir", "alt": 118.0, "hp": 55.0, "dano": 12.0, "vel": 70.0},
}

var tipo: String
var cfg: Dictionary
var hp := 1.0
var hp_max := 1.0
var alvo: HeroiAcao
var corpo: Node2D
var sprite: Sprite2D
var barra: Barra
var kb := Vector2.ZERO
var atordoado := 0.0
var t := 0.0
var saltando := 0.0       # tempo restante do salto
var salto_dir := Vector2.ZERO
var tempo_anim := 0.0
var morto := false

func _ready() -> void:
	cfg = TIPOS[tipo]
	hp_max = cfg["hp"]
	hp = hp_max
	collision_layer = 4
	collision_mask = 1
	motion_mode = CharacterBody2D.MOTION_MODE_FLOATING
	var cs := CollisionShape2D.new()
	var c := CircleShape2D.new()
	c.radius = 22
	cs.shape = c
	cs.position = Vector2(0, -20)
	add_child(cs)
	corpo = Node2D.new()
	add_child(corpo)
	sprite = U.criar_inimigo(tipo, cfg["alt"])
	corpo.add_child(sprite)
	barra = Barra.new()
	barra.position = Vector2(0, -cfg["alt"] - 14)
	barra.largura = 46
	barra.altura = 6
	barra.definir(hp, hp_max)
	add_child(barra)
	add_to_group("inimigos")
	t = randf() * 1.0
	tempo_anim = randf() * 6.0

func _draw() -> void:
	draw_set_transform(Vector2.ZERO, 0, Vector2(1, 0.4))
	draw_circle(Vector2.ZERO, 28, Color(0, 0, 0, 0.3))

func _physics_process(dt: float) -> void:
	if morto:
		return
	tempo_anim += dt
	kb = kb.move_toward(Vector2.ZERO, 1100.0 * dt)
	atordoado -= dt
	var v := Vector2.ZERO
	var perto := alvo != null and alvo.vivo
	var d := Vector2.ZERO
	var dist := 99999.0
	if perto:
		d = alvo.global_position - global_position
		dist = d.length()
	if atordoado <= 0.0 and perto and dist < 650.0:
		if cfg["modo"] == "perseguir":
			v = d.normalized() * cfg["vel"]
			corpo.rotation = sin(tempo_anim * 11.0) * 0.07
			sprite.position.y = -absf(sin(tempo_anim * 11.0)) * 5.0
		else:
			_pulo(dt, d)
			if saltando > 0.0:
				v = salto_dir * cfg["vel"]
	elif cfg["modo"] == "pulo":
		corpo.scale = Vector2(1.0 + sin(tempo_anim * 3.0) * 0.03, 1.0 - sin(tempo_anim * 3.0) * 0.03)
	if absf(d.x) > 4.0 and perto:
		sprite.flip_h = d.x > 0.0     # a arte olha para a esquerda
	# separação simples entre inimigos
	for o in get_tree().get_nodes_in_group("inimigos"):
		if o != self:
			var dd: Vector2 = global_position - o.global_position
			if dd.length() < 46.0 and dd.length() > 0.1:
				v += dd.normalized() * 60.0
	velocity = v + kb
	move_and_slide()
	# dano por contato (o herói decide se está invulnerável)
	if perto and dist < 40.0:
		alvo.sofrer(cfg["dano"], global_position)

func _pulo(dt: float, d: Vector2) -> void:
	if saltando > 0.0:
		saltando -= dt
		var prog := 1.0 - saltando / 0.45
		sprite.position.y = -sin(prog * PI) * 38.0
		corpo.scale = Vector2(0.9, 1.15) if prog < 0.5 else Vector2(1.05, 0.95)
		if saltando <= 0.0:
			sprite.position.y = 0.0
			var tw := corpo.create_tween()      # aterrissagem: amassa e volta
			corpo.scale = Vector2(1.3, 0.7)
			tw.tween_property(corpo, "scale", Vector2.ONE, 0.2)
			t = cfg["espera"]
	else:
		t -= dt
		var k := sin(tempo_anim * 6.0) * 0.05
		corpo.scale = Vector2(1.0 + k, 1.0 - k)
		if t <= 0.0:
			saltando = 0.45
			salto_dir = d.normalized()

func sofrer(dano: float, impulso: Vector2) -> void:
	if morto:
		return
	hp -= dano
	barra.definir(hp)
	U.numero_flutuante(get_parent(), global_position + Vector2(0, -cfg["alt"] - 10), str(int(dano)))
	U.piscar(sprite)
	kb = impulso
	atordoado = 0.25
	saltando = 0.0
	sprite.position.y = 0.0
	var tw := corpo.create_tween()
	corpo.scale = Vector2(1.25, 0.8)
	tw.tween_property(corpo, "scale", Vector2.ONE, 0.18)
	if hp <= 0.0:
		_morrer()

func _morrer() -> void:
	morto = true
	remove_from_group("inimigos")
	collision_layer = 0
	barra.visible = false
	morreu.emit()
	var tw := create_tween().set_parallel(true)
	tw.tween_property(corpo, "scale", Vector2(1.4, 0.1), 0.3)
	tw.tween_property(self, "modulate:a", 0.0, 0.3)
	tw.chain().tween_callback(queue_free)
