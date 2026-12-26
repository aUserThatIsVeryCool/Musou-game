class_name HudStatus
extends Control
## The hero's status, top left: name and level on an ink block, health as a red banner strip, Fury as a
## burning fuse that reaches a bundle of dynamite when it is full (sparks and the Fury button then), and a thin
## gold experience line that shows when experience comes in. Out of combat (calm = 1) only the health banner
## stays.
## Every piece is a layer of its own that is drawn again only when something about it has changed; what glows or fades does so
## by its layer's colour, and what flickers (the spark) is a small drawing apart.

const W := 400.0
const BANNER_Y := 42.0
const BANNER_H := 26.0
const FUSE_Y := 84.0
const FUSE_W := 362.0

var display_name := ""
var level := 1
var hp := 1.0
var hp_max := 1.0
var hp_frac := 1.0
var lag := 1.0              # the cream "damage taken" trail behind the red
var fill := 1.0             # the red as drawn: it grows up to hp_frac after a heal instead of jumping
const HEAL_GLOW := Color(0.55, 1.0, 0.55)   # the colour of healing in the world (Fx.heal_glow, ration pickups)
var regen := false
var fury := 0.0             # 0..1
var xp_frac := 0.0
var calm := 0.0             # 0 in combat .. 1 out of combat (name, fuse and experience fade)
var _xp_show := 0.0         # seconds the experience line still shows
var _t := 0.0
var _hit_flash := 0.0
var _heal_flash := 0.0
var _layers := {}           # name, banner, cord, lit, spark, xp -> Control
var _was := {}              # what each of them showed when it was last drawn
var _next := {}             # those that are on the move: seconds until they may be drawn again

const LIVELY := 1.0 / 30.0  # what moves is drawn this often


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	custom_minimum_size = Vector2(W + 40.0, 104.0)
	size = custom_minimum_size
	for e in [["name", _draw_name], ["banner", _draw_banner], ["cord", _draw_cord], ["lit", _draw_lit], ["spark", _draw_spark], ["xp", _draw_xp]]:
		var c := Control.new()
		c.mouse_filter = Control.MOUSE_FILTER_IGNORE
		c.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
		c.size = size
		c.draw.connect((e[1] as Callable).bind(c))
		add_child(c)
		_layers[e[0]] = c


## Draws `layer` again if what it shows (`now`) is not what it showed the last time; at most `every` seconds.
func _show(layer: String, now: Array, real: float, every := 0.0) -> void:
	_next[layer] = float(_next.get(layer, 0.0)) - real
	if _was.get(layer) == now or float(_next[layer]) > 0.0:
		return
	_was[layer] = now
	_next[layer] = every
	(_layers[layer] as Control).queue_redraw()


func set_hp(v: float, m: float) -> void:
	var f := clampf(v / maxf(m, 1.0), 0.0, 1.0)
	if f < hp_frac - 0.001:
		_hit_flash = 1.0
	if f > hp_frac + 0.02:   # a real heal (a ration, an outpost), not the slow regeneration
		_heal_flash = 1.0
	hp = v
	hp_max = m
	hp_frac = f
	if lag < f:
		lag = f


func set_fury(f: float) -> void:
	fury = clampf(f, 0.0, 1.0)


func set_xp(lv: int, f: float, flash: bool) -> void:
	level = lv
	xp_frac = clampf(f, 0.0, 1.0)
	if flash:
		_xp_show = 2.5


func _process(delta: float) -> void:
	var real := delta / maxf(Engine.time_scale, 0.05)
	_t += real
	lag = move_toward(lag, hp_frac, real * 0.35) if lag > hp_frac else lag
	if fill != hp_frac:
		fill = hp_frac if fill > hp_frac else move_toward(fill, hp_frac, real * 0.9)
	_heal_flash = maxf(0.0, _heal_flash - real * 1.4)
	_hit_flash = maxf(0.0, _hit_flash - real * 4.0)
	_xp_show = maxf(0.0, _xp_show - real)
	var a := 1.0 - calm
	_show("name", [display_name, level, a], real)
	# the banner: a third of a pixel is the least that counts; the beat of low or returning health is drawn as it goes
	var beats := regen or hp_frac < 0.3
	_show("banner", [ceili(hp), roundi(hp_frac * W * 3.0), roundi(lag * W * 3.0), roundi(fill * W * 3.0), _hit_flash, _heal_flash, regen, _t if beats else 0.0],
			real, LIVELY)
	# the fuse
	var full := fury >= 0.999
	var burning := fury > 0.0
	for n in ["cord", "lit", "spark"]:
		var c: Control = _layers[n]
		c.visible = a > 0.01 and (n == "cord" or burning)
		c.modulate.a = a
	if a > 0.01:
		_show("cord", [roundi(fury * FUSE_W * 2.0), full, UiKit.key_for("musou") if full else "", _t if full else 0.0], real, LIVELY)
		if burning:
			_show("lit", [roundi(fury * FUSE_W * 2.0)], real)
			(_layers.lit as Control).modulate.g = 0.75 + 0.25 * sin(_t * 11.0)       # it glows like an ember
			(_layers.spark as Control).position = Vector2(FUSE_W * fury, FUSE_Y) if not full else Vector2(FUSE_W + 18.0, FUSE_Y - 12.0)
			_show("spark", [_t, full], real, LIVELY)
	var xa := clampf(_xp_show / 0.4, 0.0, 1.0) * a
	(_layers.xp as Control).visible = xa > 0.01
	(_layers.xp as Control).modulate.a = xa
	_show("xp", [xp_frac], real)


func _draw_xp(c: Control) -> void:
	var y := FUSE_Y + 14.0
	c.draw_rect(Rect2(0, y, FUSE_W, 3), Color(UiKit.INK, 0.7))
	c.draw_rect(Rect2(0, y, FUSE_W * xp_frac, 3), UiKit.GOLD)


func _draw_name(c: Control) -> void:
	var a := 1.0 - calm
	var name_w := UiKit.text_width(display_name, UiKit.M)
	var lv := "LV %d" % level
	var lv_w := UiKit.text_width(lv, UiKit.S)
	var r := Rect2(0, 0, 48 + name_w + 18 + lv_w + 26, 36)
	# the emblem and the level stay; the name block fades out of combat
	if a > 0.01:
		UiKit.draw_print(c, UiKit.slanted(r, -12.0), Color(UiKit.INK, 0.9 * a), 0.3)
		UiKit.text(c, Vector2(44, 28), display_name, UiKit.M, Color(UiKit.CREAM, a))
	c.draw_texture_rect(UiKit.emblem(true), Rect2(6, 3, 30, 30), false)
	var lr := Rect2(48 + name_w + 12, 7, lv_w + 16, 22)
	if a < 0.01:
		lr.position.x = 42
	UiKit.draw_print(c, UiKit.slanted(lr, 4.0), UiKit.GOLD, 0.3)
	UiKit.text(c, lr.position + Vector2(8, 18), lv, UiKit.S, UiKit.INK)


func _draw_banner(c: Control) -> void:
	var r := Rect2(0, BANNER_Y, W, BANNER_H)
	var shape := UiKit.banner(r, 10.0, 16.0)
	var sh := shape.duplicate()
	for i in sh.size():
		sh[i] += Vector2(4, 5)
	c.draw_colored_polygon(sh, Color(0, 0, 0, 0.35))
	UiKit.draw_print(c, shape, Color(UiKit.INK, 0.92), 0.25)
	var low := hp_frac < 0.3
	if lag > hp_frac + 0.002:
		_fill(c, shape, lag, Color(UiKit.CREAM, 0.85), 0.0)
	var col := UiKit.RED
	if regen:
		col = UiKit.RED.lerp(UiKit.RED_BRIGHT, 0.5 + 0.5 * sin(_t * 3.0)).lerp(UiKit.CREAM, 0.12)
	elif low:
		col = UiKit.RED.lerp(UiKit.RED_BRIGHT, 0.5 + 0.5 * sin(_t * 9.0))
	col = col.lerp(UiKit.CREAM, _hit_flash * 0.5)
	var heal := _heal_flash * _heal_flash
	if heal > 0.0:
		col = col.lerp(HEAL_GLOW, heal * 0.3)
		if hp_frac > fill + 0.002:   # the part about to fill, glowing ahead of the red
			_fill(c, shape, hp_frac, Color(HEAL_GLOW, 0.75 * heal), 0.0)
	if fill > 0.0:
		_fill(c, shape, fill, col, 0.35)
		# woodcut shading along the lower edge
		var shade := Geometry2D.intersect_polygons(shape, PackedVector2Array([Vector2(0, BANNER_Y + BANNER_H * 0.62),
			Vector2(W * fill, BANNER_Y + BANNER_H * 0.62), Vector2(W * fill, BANNER_Y + BANNER_H),
			Vector2(0, BANNER_Y + BANNER_H)]))
		for p in shade:
			UiKit.draw_hatch(c, p, Color(UiKit.RED_DEEP, 0.8), 64.0)
	c.draw_polyline(shape + PackedVector2Array([shape[0]]), Color(UiKit.INK, 0.9), 2.0)
	var t := ("+ %d" if regen else "%d") % ceili(hp)
	var tw := UiKit.text_width(t, UiKit.S, UiKit.bold_font())
	UiKit.text(c, Vector2(W - 26 - tw, BANNER_Y + 19), t, UiKit.S, UiKit.CREAM.lerp(HEAL_GLOW, heal * 0.8), 4,
			UiKit.bold_font())


func _fill(c: Control, shape: PackedVector2Array, f: float, col: Color, grain: float) -> void:
	var clip := PackedVector2Array([Vector2(-1, BANNER_Y - 1), Vector2(W * f, BANNER_Y - 1),
		Vector2(W * f, BANNER_Y + BANNER_H + 1), Vector2(-1, BANNER_Y + BANNER_H + 1)])
	for p in Geometry2D.intersect_polygons(shape, clip):
		UiKit.draw_print(c, p, col, grain)


## The fuse: a dark core with a twisted wrap, and the charge at its end.
func _draw_cord(c: Control) -> void:
	var y := FUSE_Y
	var x1 := FUSE_W * fury
	var full := fury >= 0.999
	c.draw_line(Vector2(0, y), Vector2(FUSE_W, y), Color(UiKit.INK, 0.85), 6.0)
	_twist(c, x1, FUSE_W, y, Color(UiKit.CREAM_DIM, 0.8))
	if x1 > 1.0:
		c.draw_line(Vector2(0, y), Vector2(x1, y), Color(UiKit.RED_DEEP, 0.9), 6.0)
	var cx := FUSE_W + 18.0
	for i in 3:
		var sx := cx - 9.0 + i * 7.0
		c.draw_rect(Rect2(sx, y - 10, 6, 20), UiKit.RED if not full else UiKit.RED.lerp(UiKit.GOLD, 0.5 + 0.5 * sin(_t * 14.0)))
		c.draw_rect(Rect2(sx, y - 10, 6, 20), UiKit.INK, false, 1.5)
	c.draw_rect(Rect2(cx - 11, y - 2, 24, 4), UiKit.INK)
	if full:
		var p := Vector2(cx + 22, y + 7)
		UiKit.key_cap(c, p, UiKit.key_for("musou"), UiKit.S, UiKit.GOLD)
		var kw := UiKit.text_width(UiKit.key_for("musou"), UiKit.S) + 20.0
		UiKit.text(c, p + Vector2(kw, 0), "FURY", UiKit.S, Color(UiKit.GOLD, 0.7 + 0.3 * sin(_t * 8.0)), 4)


## The part of the wrap that is alight (its layer glows).
func _draw_lit(c: Control) -> void:
	_twist(c, 0.0, FUSE_W * fury, FUSE_Y, Color(1.0, 0.55, 0.18))


## The spark at the tip.
func _draw_spark(c: Control) -> void:
	var s := 1.0 if fury < 0.999 else 1.8
	c.draw_circle(Vector2.ZERO, 7.0 * s, Color(1.0, 0.6, 0.15, 0.25))
	for i in 7:
		var ang := i * TAU / 7.0 + _t * 3.0
		var ln := (4.0 + 5.0 * absf(sin(_t * 17.0 + i * 2.3))) * s
		c.draw_line(Vector2.ZERO, Vector2.from_angle(ang) * ln, Color(1.0, 0.85, 0.35), 1.5)
	c.draw_circle(Vector2.ZERO, 2.6 * s, Color(1, 0.97, 0.85))


## A twisted cord between x0 and x1 (short slanted wraps).
func _twist(c: Control, x0: float, x1: float, y: float, col: Color) -> void:
	if x1 - x0 < 2.0:
		return
	var pts := PackedVector2Array()
	var x := x0
	var up := true
	while x < x1:
		pts.append(Vector2(x, y + (-3.0 if up else 3.0)))
		up = not up
		x += 4.0
	pts.append(Vector2(x1, y))
	c.draw_polyline(pts, col, 2.0)
