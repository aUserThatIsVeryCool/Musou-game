class_name SubBar
extends Control
## The sub-weapon pouch on the HUD: four slots (Molotov, smoke grenade, dynamite, signal flare) with
## simple drawn icons and how many of each are left. The selected slot is highlighted.

const SLOT := 54.0
const GAP := 8.0

var selected := "molotov"
var counts: Dictionary = {}
var _font: Font
var _flash := 0.0


func _ready() -> void:
	_font = Hud.heading_font()
	custom_minimum_size = Vector2(4 * SLOT + 3 * GAP, SLOT + 22)
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func bind(p: Player) -> void:
	p.sub_changed.connect(_on_changed)
	_on_changed(Player.SUBS[p.sub_sel], p.subs)


func _on_changed(sel: String, c: Dictionary) -> void:
	if sel != selected:
		_flash = 1.0
	selected = sel
	counts = c.duplicate()
	queue_redraw()


func _process(delta: float) -> void:
	if _flash > 0.0:
		_flash = maxf(0.0, _flash - delta * 3.0)
		queue_redraw()


func _draw() -> void:
	for i in Player.SUBS.size():
		var k: String = Player.SUBS[i]
		var r := Rect2(Vector2(i * (SLOT + GAP), 0), Vector2(SLOT, SLOT))
		var sel := k == selected
		var n := int(counts.get(k, 0))
		draw_rect(r, Color(0.06, 0.05, 0.06, 0.78))
		var edge := Color(1.0, 0.8, 0.3) if sel else Color(0.5, 0.42, 0.38, 0.8)
		if sel and _flash > 0.0:
			draw_rect(r.grow(_flash * 4.0), Color(1.0, 0.8, 0.3, _flash * 0.5), false, 2.0)
		draw_rect(r, edge, false, 3.0 if sel else 1.5)
		var a := 1.0 if n > 0 else 0.3
		_icon(k, r.get_center() + Vector2(0, -2), a)
		var t := "%d" % n
		var w := _font.get_string_size(t, HORIZONTAL_ALIGNMENT_LEFT, -1, 18).x
		var tp := r.end - Vector2(w + 4, 4)
		draw_string_outline(_font, tp, t, HORIZONTAL_ALIGNMENT_LEFT, -1, 18, 4, Color(0, 0, 0, 0.9))
		draw_string(_font, tp, t, HORIZONTAL_ALIGNMENT_LEFT, -1, 18,
				Color(1, 1, 1, a) if n > 0 else Color(1, 0.4, 0.35, 0.8))
		draw_string_outline(_font, r.position + Vector2(4, 15), str(i + 1), HORIZONTAL_ALIGNMENT_LEFT, -1, 13, 3,
				Color(0, 0, 0, 0.8))
		draw_string(_font, r.position + Vector2(4, 15), str(i + 1), HORIZONTAL_ALIGNMENT_LEFT, -1, 13,
				Color(0.85, 0.8, 0.75, 0.7))
	# name of the selected item under the slots
	var nm: String = Player.SUB_NAMES.get(selected, "").to_upper() + "   [E]"
	draw_string_outline(_font, Vector2(0, SLOT + 19), nm, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, 4, Color(0, 0, 0, 0.85))
	draw_string(_font, Vector2(0, SLOT + 19), nm, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color(1.0, 0.85, 0.6))


func _icon(k: String, c: Vector2, a: float) -> void:
	match k:
		"molotov":
			draw_rect(Rect2(c + Vector2(-8, -4), Vector2(16, 20)), Color(0.3, 0.5, 0.25, a))
			draw_rect(Rect2(c + Vector2(-3, -13), Vector2(6, 10)), Color(0.3, 0.5, 0.25, a))
			draw_rect(Rect2(c + Vector2(-3, -17), Vector2(6, 5)), Color(0.9, 0.85, 0.75, a))
			draw_circle(c + Vector2(0, -20), 5.0, Color(1.0, 0.55, 0.1, a))
			draw_circle(c + Vector2(0, -21), 2.5, Color(1.0, 0.9, 0.4, a))
		"smoke":
			draw_rect(Rect2(c + Vector2(-7, -6), Vector2(14, 22)), Color(0.42, 0.44, 0.4, a))
			draw_rect(Rect2(c + Vector2(-7, -9), Vector2(14, 4)), Color(0.25, 0.26, 0.24, a))
			for p in [Vector2(-9, -15), Vector2(0, -19), Vector2(9, -14)]:
				draw_circle(c + p, 6.0, Color(0.85, 0.85, 0.85, 0.75 * a))
		"dynamite":
			for x in [-9.0, -1.0, 7.0]:
				draw_rect(Rect2(c + Vector2(x - 3, -8), Vector2(7, 24)), Color(0.75, 0.15, 0.1, a))
			draw_rect(Rect2(c + Vector2(-13, 2), Vector2(24, 3)), Color(0.15, 0.12, 0.1, a))
			draw_line(c + Vector2(0, -8), c + Vector2(6, -17), Color(0.85, 0.8, 0.7, a), 2.0)
			draw_circle(c + Vector2(6, -18), 2.8, Color(1.0, 0.8, 0.3, a))
		"flare":
			draw_rect(Rect2(c + Vector2(-4, -4), Vector2(8, 22)), Color(0.8, 0.12, 0.08, a))
			draw_rect(Rect2(c + Vector2(-5, -6), Vector2(10, 4)), Color(0.2, 0.2, 0.2, a))
			for i in 6:
				var d := Vector2.from_angle(i * TAU / 6.0 - PI * 0.5)
				draw_line(c + Vector2(0, -14) + d * 3.0, c + Vector2(0, -14) + d * 9.0, Color(1.0, 0.4, 0.3, a), 2.0)
