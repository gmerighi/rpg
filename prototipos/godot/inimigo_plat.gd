class_name InimigoPlat
extends CharacterBody2D
## Inimigo que patrulha entre dois limites (slime lento, goblin mais rápido).

const TIPOS := {
	"green-slime":   {"alt": 56.0, "larg": 56.0, "hp": 1, "vel": 55.0},
	"goblin-scout":  {"alt": 84.0, "larg": 44.0, "hp": 2, "vel": 95.0},
}

var tipo := "green-slime"
var cfg: Dictionary
var x_min := 0.0
var x_max := 0.0
var dir := -1.0
var hp := 1
var sprite: Sprite2D
var corpo: Node2D
var morto := false
var t := 0.0
var atordoado := 0.0

func _ready() -> void:
	cfg = TIPOS[tipo]
	hp = cfg["hp"]
	collision_layer = 4
	collision_mask = 1
	var cs := CollisionShape2D.new()
	var r := RectangleShape2D.new()
	r.size = Vector2(cfg["larg"], cfg["alt"])
	cs.shape = r
	cs.position = Vector2(0, -cfg["alt"] * 0.5)
	add_child(cs)
	corpo = Node2D.new()
	add_child(corpo)
	sprite = U.criar_inimigo(tipo, cfg["alt"] * 1.05)
	corpo.add_child(sprite)
	add_to_group("inimigos")
	t = randf() * 5.0

func retangulo() -> Rect2:
	return Rect2(global_position.x - cfg["larg"] * 0.5, global_position.y - cfg["alt"], cfg["larg"], cfg["alt"])

func _physics_process(dt: float) -> void:
	if morto:
		return
	t += dt
	atordoado -= dt
	velocity.y += 1800.0 * dt
	if atordoado > 0.0:
		velocity.x = move_toward(velocity.x, 0.0, 1500.0 * dt)
	else:
		velocity.x = dir * cfg["vel"]
		if global_position.x <= x_min: dir = 1.0
		elif global_position.x >= x_max: dir = -1.0
		elif is_on_wall(): dir = -dir
	move_and_slide()
	sprite.flip_h = dir > 0.0       # a arte olha para a esquerda
	if tipo == "green-slime":
		var k := sin(t * 5.0) * 0.07
		corpo.scale = Vector2(1.0 + k, 1.0 - k)
	else:
		corpo.rotation = sin(t * 9.0) * 0.06

func sofrer(dano: int, de_x: float) -> void:
	if morto:
		return
	hp -= dano
	U.piscar(sprite, 0.15)
	if hp <= 0:
		morto = true
		remove_from_group("inimigos")
		collision_layer = 0
		var tw := create_tween().set_parallel(true)
		tw.tween_property(corpo, "scale", Vector2(1.4, 0.1), 0.25)
		tw.tween_property(self, "modulate:a", 0.0, 0.25)
		tw.chain().tween_callback(queue_free)
	else:
		atordoado = 0.3
		velocity.x = signf(global_position.x - de_x) * 260.0
		velocity.y = -250.0
