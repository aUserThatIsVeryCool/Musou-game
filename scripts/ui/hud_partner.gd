class_name HudPartner
extends Control
## The other one of the two fighters (Duo), in one small strip under the health banner: their face, how they are, how far
## their Fury is, and the button that brings them in: after a swap it counts down the seconds until it works again. The strip
## turns golden when both can let their Fury loose together, and grey while they are down (the bar shows how far they have
## come round). Goes away with the rest of the HUD when nothing is going on, unless they are in a bad way.

const W := 268.0
const H := 40.0
const BAR := Rect2(50, 20, 146, 8)

var who: Player
var _photo: Texture2D
var _name := ""
var _hp := 1.0
var _lag := 1.0
var _fury := 0.0
var _down := false
var _round := 1.0            # how far they have come round
var _gold := 0.0
var _pop := 0.0              # just changed over
var _wait := 0.0             # seconds until the button works again
var _back := 0.0             # it has just come back
var _t := 0.0
var _shown: Array = []       # what was drawn the last time ...
var _next := 0.0             # ... and how soon it may be drawn again (what beats: 30 times a second)
var _look := 0.0
var _up_to := ""
var _about := ""             # what they are up to on their own ...
var _about_a := 0.0          # ... fading in and out beside the strip


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	custom_minimum_size = Vector2(W, H)
	size = custom_minimum_size


## Shows this fighter (null: nobody goes along).
func show_whom(p: Player) -> void:
	who = p
	visible = p != null
	if p == null:
		return
	var path := "res://assets/portraits/%s.png" % p.char_id
	_photo = load(path) if ResourceLoader.exists(path) else UiKit.emblem(true)
	_name = Fighters.short_name(p.char_id).to_upper()
	_hp = p.hp / maxf(p.max_hp, 1.0)
	_lag = _hp
	_pop = 1.0
	queue_redraw()


## Whether they need to be seen even while nothing else is going on.
func matters() -> bool:
	return _down or _hp < 0.35 or _pop > 0.0


func _process(delta: float) -> void:
	if who == null or not is_instance_valid(who) or not is_visible_in_tree():
		return
	var real := delta / maxf(Engine.time_scale, 0.05)
	_t += real
	var hp := clampf(who.hp / maxf(who.max_hp, 1.0), 0.0, 1.0)
	var fury := clampf(who.fury / Player.FURY_MAX, 0.0, 1.0)
	_hp = hp
	_fury = fury
	_down = who.fallen
	_lag = maxf(_hp, move_toward(_lag, _hp, real * 0.4))
	_round = Duo.current.recovered() if Duo.current else 1.0
	_gold = move_toward(_gold, 1.0 if Duo.both_ready() else 0.0, real * 4.0)
	_pop = maxf(0.0, _pop - real * 0.7)
	var wait := Duo.current.wait() if Duo.current else 0.0
	if _wait > 0.0 and wait <= 0.0 and not _down:
		_back = 1.0
		Sfx.event("swap_ready")
	elif _back > 0.0:
		_back = maxf(0.0, _back - real * 1.6)
	_wait = wait
	_look -= real
	if _look <= 0.0:
		_look = 0.2
		_up_to = Duo.current.pals_errand() if Duo.current and not _down else ""
	if _up_to != "":
		_about = _up_to
	_about_a = move_toward(_about_a, 1.0 if _up_to != "" else 0.0, real * 4.0)
	# drawn again only when it looks different: half a pixel of a bar, another second on the clock, something that beats
	var beats := _down or _hp < 0.3 or _fury >= 1.0 or _gold > 0.0
	var now := [roundi(_hp * BAR.size.x * 2.0), roundi(_lag * BAR.size.x * 2.0), roundi(_fury * BAR.size.x * 2.0), _down, roundi(_round * BAR.size.x * 2.0) if _down else 0,
		_gold, _pop, ceili(_wait), _back, Duo.current.refused if Duo.current else 0.0, _about, _about_a, _t if beats else 0.0]
	_next -= real
	if now != _shown and _next <= 0.0:
		_shown = now
		_next = 1.0 / 30.0
		queue_redraw()


func _draw() -> void:
	if who == null:
		return
	var pulse := 0.5 + 0.5 * sin(_t * 7.0)
	var edge := UiKit.CREAM_DIM.lerp(UiKit.GOLD, maxf(_gold, minf(_pop * 2.0, 1.0)))
	var block := UiKit.slanted(Rect2(0, 0, W, H), -9.0)
	UiKit.draw_print(self, block, Color(UiKit.INK, 0.82), 0.3)
	if _gold > 0.0 or _pop > 0.0:
		draw_polyline(block + PackedVector2Array([block[0]]), Color(edge, maxf(_gold * (0.55 + 0.45 * pulse), minf(_pop * 2.0, 1.0))), 2.0)
	# the face, in a frame that leans the same way
	var f := UiKit.slanted(Rect2(7, 2, 36, H - 4.0), -8.0)
	draw_colored_polygon(f, UiKit.PAPER if not _down else UiKit.PAPER_GREY.darkened(0.3))
	if _photo:
		var uv := PackedVector2Array()
		for c in f:
			uv.append(Vector2(clampf((c.x - 1.0) / 46.0, 0.0, 1.0), clampf((c.y + 1.0) / 42.0, 0.0, 1.0)))
		draw_polygon(f, PackedColorArray([Color.WHITE if not _down else Color(0.5, 0.5, 0.5)]), uv, _photo)
	UiKit.text(self, Vector2(BAR.position.x, 15), _name, 15, UiKit.CREAM if not _down else UiKit.CREAM_DIM, 3)
	# health; or how far they have come round
	draw_colored_polygon(UiKit.slanted(BAR, -2.5), Color(0, 0, 0, 0.55))
	if _down:
		_part(_round, Color(UiKit.CREAM_DIM, 0.6 + 0.3 * pulse))
		var w := UiKit.text_width("DOWN", 13)
		UiKit.text(self, Vector2(BAR.end.x - w, 15), "DOWN", 13, UiKit.RED_BRIGHT, 3)
	else:
		if _lag > _hp + 0.002:
			_part(_lag, Color(UiKit.CREAM, 0.8))
		_part(_hp, UiKit.RED if _hp > 0.3 else UiKit.RED.lerp(UiKit.RED_BRIGHT, pulse))
		# the Fury, a thin glowing line
		var y := BAR.end.y + 5.0
		draw_line(Vector2(BAR.position.x, y), Vector2(BAR.end.x, y), Color(0, 0, 0, 0.55), 3.0)
		if _fury > 0.01:
			var col := Color(1.0, 0.55, 0.18) if _fury < 1.0 else Color(1.0, 0.6, 0.2).lerp(UiKit.GOLD, pulse)
			draw_line(Vector2(BAR.position.x, y), Vector2(BAR.position.x + BAR.size.x * _fury, y), col, 3.0)
	if _about_a > 0.01:
		UiKit.text(self, Vector2(W + 6.0 - 10.0 * (1.0 - _about_a), 27), _about, 18, Color(UiKit.CREAM, _about_a), 5)
	# the button; or how long until it works again
	var soon := _wait > 0.0 and not _down
	var key := UiKit.key_for("swap") if not soon else str(ceili(_wait))
	var kw := UiKit.text_width(key, 15) + 14.0
	var at := Vector2(BAR.end.x + 12.0 + maxf(0.0, (48.0 - kw) * 0.5), 26)
	var col := UiKit.CREAM.lerp(UiKit.GOLD, _back)
	if _down:
		col = Color(UiKit.CREAM_DIM, 0.5)
	elif soon:
		col = Color(UiKit.CREAM_DIM, 0.75).lerp(UiKit.RED_BRIGHT, Duo.current.refused if Duo.current else 0.0)
	UiKit.key_cap(self, at, key, 15, col)


func _part(k: float, col: Color) -> void:
	if k > 0.01:
		draw_colored_polygon(UiKit.slanted(Rect2(BAR.position, Vector2(BAR.size.x * k, BAR.size.y)), -2.5), col)
