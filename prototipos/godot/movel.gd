class_name PlataformaMovel
extends AnimatableBody2D
## Plataforma que vai e volta na horizontal; o herói é carregado pela física.

var origem := Vector2.ZERO
var amplitude := 120.0
var velocidade := 0.9
var t := 0.0

func _ready() -> void:
	sync_to_physics = true
	origem = position

func _physics_process(dt: float) -> void:
	t += dt
	position = origem + Vector2(sin(t * velocidade) * amplitude, 0)
