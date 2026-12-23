class_name KitBadge
extends Control
## What only this fighter has, in one line under the item bar (FighterKit.badge): Radek's dog and what she is doing,
## whether the soldiers still take No. 307 for one of their own, the notches left in the Owl's rifle. An ink drawing
## in a ring that fills up, and a word or two beside it; it turns gold while it works for the player.

const RING := 17.0

var icon := ""
var text := ""
var fill := 1.0
var on := false
var _shown_fill := 1.0
var _glow := 0.0
var _pop := 0.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	custom_minimum_size = Vector2(280, 40)
	size = custom_minimum_size


## {icon, text, fill 0..1, on}, or {} for nothing.
func put(b: Dictionary) -> void:
	visible = not b.is_empty()
	if b.is_empty():
		return
	var t := String(b.get("text", ""))
	var now_on := bool(b.get("on", false))
	if t != text or now_on != on:
		if now_on and not on:
			_pop = 1.0
		queue_redraw()
	icon = String(b.get("icon", ""))
	text = t
	on = now_on
	fill = clampf(float(b.get("fill", 1.0)), 0.0, 1.0)


func _process(delta: float) -> void:
	if not visible:
		return
	var real := delta / maxf(Engine.time_scale, 0.05)
	var was := [_shown_fill, _glow, _pop]
	_shown_fill = move_toward(_shown_fill, fill, real * 2.5)
	_glow = move_toward(_glow, 1.0 if on else 0.0, real * 6.0)
	_pop = maxf(0.0, _pop - real * 3.0)
	if was != [_shown_fill, _glow, _pop]:
		queue_redraw()


func _draw() -> void:
	var c := Vector2(20, 20)
	var r := RING * (1.0 + 0.25 * _pop)
	var ink := UiKit.CREAM.lerp(UiKit.GOLD, _glow)
	draw_circle(c, r + 3.0, Color(UiKit.INK, 0.9))
	draw_arc(c, r, 0.0, TAU, 32, Color(UiKit.CREAM_DIM, 0.35), 3.0)
	if _shown_fill > 0.01:
		draw_arc(c, r, -PI * 0.5, -PI * 0.5 + TAU * _shown_fill, 32, UiKit.RED_BRIGHT.lerp(UiKit.GOLD, _glow), 3.0)
	_icon(c, ink)
	UiKit.text(self, Vector2(46, 26), text.to_upper(), 16, ink, 4)


func _icon(c: Vector2, ink: Color) -> void:
	match icon:
		"dog":      # the head of a shepherd dog from the front: two pointed ears, the muzzle, the nose
			draw_colored_polygon(PackedVector2Array([c + Vector2(-9, -11), c + Vector2(-3, -5), c + Vector2(3, -5),
				c + Vector2(9, -11), c + Vector2(8.5, -1), c + Vector2(4.5, 5), c + Vector2(3.5, 10),
				c + Vector2(-3.5, 10), c + Vector2(-4.5, 5), c + Vector2(-8.5, -1)]), ink)
			for x in [-3.6, 3.6]:
				draw_circle(c + Vector2(x, -0.5), 1.3, UiKit.INK)
			draw_colored_polygon(PackedVector2Array([c + Vector2(-2.4, 6), c + Vector2(2.4, 6), c + Vector2(0, 9)]), UiKit.INK)
		"mask":     # a gas mask: two round glasses and the canister
			draw_circle(c + Vector2(0, -2), 10.0, ink)
			for x in [-4.3, 4.3]:
				draw_circle(c + Vector2(x, -3), 3.3, UiKit.INK)
			draw_circle(c + Vector2(0, 7), 4.6, ink)
			draw_circle(c + Vector2(0, 7), 2.6, UiKit.INK)
		"eye":      # the owl's eye behind a scope's cross hairs
			draw_circle(c, 9.5, ink)
			draw_circle(c, 6.0, UiKit.INK)
			draw_circle(c, 2.4, ink)
			for d in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
				draw_line(c + d * 5.0, c + d * 12.0, ink, 1.6)
		_:
			draw_circle(c, 6.0, ink)
