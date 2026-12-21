class_name Barra
extends Node2D
## Barra de vida desenhada. Opcionalmente mostra "atual/máx".

var maximo := 100.0
var valor := 100.0
var largura := 60.0
var altura := 7.0
var mostrar_numero := false
var cor := Color(0.3, 0.85, 0.35)

func definir(v: float, m := -1.0) -> void:
	if m > 0: maximo = m
	valor = clampf(v, 0.0, maximo)
	queue_redraw()

func _draw() -> void:
	var r := Rect2(-largura * 0.5, 0, largura, altura)
	draw_rect(r.grow(1.5), Color(0, 0, 0, 0.8))
	draw_rect(r, Color(0.25, 0.05, 0.05))
	var f := valor / maximo if maximo > 0 else 0.0
	var c := cor if f > 0.35 else Color(0.9, 0.3, 0.2)
	draw_rect(Rect2(r.position, Vector2(r.size.x * f, r.size.y)), c)
	if mostrar_numero:
		var fonte := ThemeDB.fallback_font
		var t := "%d/%d" % [ceili(valor), int(maximo)]
		draw_string_outline(fonte, Vector2(-largura * 0.5, altura + 14), t, HORIZONTAL_ALIGNMENT_CENTER, largura, 13, 4, Color.BLACK)
		draw_string(fonte, Vector2(-largura * 0.5, altura + 14), t, HORIZONTAL_ALIGNMENT_CENTER, largura, 13, Color.WHITE)
