extends Control

const PREVIAS := [["Turnos", "res://turnos.tscn"], ["Tático", "res://tatico.tscn"]]

func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var fundo := ColorRect.new()
	fundo.color = Color(0.09, 0.1, 0.16)
	fundo.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(fundo)
	var centro := CenterContainer.new()
	centro.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(centro)
	var cx := VBoxContainer.new()
	cx.add_theme_constant_override("separation", 22)
	centro.add_child(cx)
	for p in PREVIAS:
		var b := U.criar_botao(p[0], Vector2(420, 96), Vector2.ZERO, 40)
		b.pressed.connect(func(): get_tree().change_scene_to_file(p[1]))
		cx.add_child(b)
