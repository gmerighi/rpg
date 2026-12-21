class_name Previa
extends Node2D
## Base das prévias: botão "Menu" e Esc voltam ao menu. Subclasses sobrescrevem iniciar() e entrada().

var ui: CanvasLayer

func _ready() -> void:
	ui = CanvasLayer.new()
	ui.layer = 20
	add_child(ui)
	var b := U.criar_botao("Menu", Vector2(120, 50), Vector2(1140, 10), 24, Color(0.35, 0.2, 0.2))
	b.pressed.connect(voltar_ao_menu)
	# ancora no canto superior direito mesmo com a janela mais larga (aspect expand)
	b.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	b.position = Vector2(-130, 10)
	ui.add_child(b)
	iniciar()

func iniciar() -> void:
	pass

func entrada(_e: InputEvent) -> void:
	pass

func _unhandled_input(e: InputEvent) -> void:
	if e.is_action_pressed("menu"):
		voltar_ao_menu()
		return
	entrada(e)

func voltar_ao_menu() -> void:
	Engine.time_scale = 1.0
	get_tree().change_scene_to_file("res://menu.tscn")

func _exit_tree() -> void:
	Engine.time_scale = 1.0
