class_name Projetil
extends Area2D
## Projétil do mago/ladino (prévia de ação).

var dir := Vector2.RIGHT
var dano := 10.0
var vel := 520.0
var vida := 1.2
var cor := Color(0.4, 0.8, 1.0)

func _ready() -> void:
	collision_layer = 0
	collision_mask = 1 | 4
	var cs := CollisionShape2D.new()
	var c := CircleShape2D.new()
	c.radius = 10
	cs.shape = c
	add_child(cs)
	body_entered.connect(_ao_entrar)
	z_index = 50

func _ao_entrar(corpo: Node) -> void:
	if corpo.is_in_group("inimigos"):
		corpo.sofrer(dano, dir * 260.0)
		queue_free()
	elif corpo is StaticBody2D:
		queue_free()

func _physics_process(dt: float) -> void:
	position += dir * vel * dt
	vida -= dt
	if vida <= 0.0:
		queue_free()

func _draw() -> void:
	draw_circle(Vector2.ZERO, 14, Color(cor, 0.25))
	draw_circle(Vector2.ZERO, 9, cor)
	draw_circle(Vector2.ZERO, 4, Color.WHITE)
