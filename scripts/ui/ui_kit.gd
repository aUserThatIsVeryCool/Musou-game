class_name UiKit
extends RefCounted
## The interface's look, shared by the HUD, the menus and the results page: a protest-poster / constructivist
## print style in red, black ink and off-white paper (gold for rewards). One display font (Oswald) and one
## body font (Barlow Semi Condensed), three text sizes, one margin, and the same slide and fade everywhere.
## Paper, ink and stamp textures come from tools/gen_ui_textures.py; the torn edges, slants and banners are
## drawn here so they fit any size.

const RED := Color(0.80, 0.11, 0.09)
const RED_DEEP := Color(0.50, 0.05, 0.05)
const RED_BRIGHT := Color(0.96, 0.24, 0.16)
const INK := Color(0.075, 0.065, 0.065)
const CREAM := Color(0.95, 0.91, 0.82)
const CREAM_DIM := Color(0.76, 0.72, 0.64)
const PAPER := Color(0.95, 0.90, 0.79)        # tint of the paper texture
const PAPER_GREY := Color(0.74, 0.74, 0.72)   # the Directorate's newsprint
const GOLD := Color(1.0, 0.78, 0.28)
const STEEL := Color(0.36, 0.38, 0.42)        # the Directorate on maps and tags

## The three HUD text sizes (at 1920 x 1080), plus one poster size for the big moments (level up, stamps).
const S := 17
const M := 24
const L := 40
const HEADLINE := 64

const MARGIN := 32.0       # from the screen edges
const GAP := 10.0
const T_IN := 0.22         # slide / fade in
const T_OUT := 0.45        # fade out

const FONT_DIR := "res://assets/fonts/"

static var _fonts: Dictionary = {}
static var _tex: Dictionary = {}
## The last device used: "key" (keyboard and mouse), "pad" or "touch". Prompts name its buttons.
static var device := "key"


# --- fonts -----------------------------------------------------------------------------------------------

## Oswald, semi-bold: headings, names, numbers, buttons.
static func display_font() -> Font:
	if not _fonts.has("display"):
		var f := FontVariation.new()
		f.base_font = _file("oswald/Oswald-VariableFont_wght.ttf")
		f.variation_opentype = {TextServerManager.get_primary_interface().name_to_tag("wght"): 600}
		_fonts["display"] = f
	return _fonts["display"]


## Barlow Semi Condensed Medium: running text.
static func body_font() -> Font:
	if not _fonts.has("body"):
		_fonts["body"] = _file("barlow/BarlowSemiCondensed-Medium.ttf")
	return _fonts["body"]


static func bold_font() -> Font:
	if not _fonts.has("bold"):
		_fonts["bold"] = _file("barlow/BarlowSemiCondensed-SemiBold.ttf")
	return _fonts["bold"]


static func italic_font() -> Font:
	if not _fonts.has("italic"):
		_fonts["italic"] = _file("barlow/BarlowSemiCondensed-MediumItalic.ttf")
	return _fonts["italic"]


static func _file(path: String) -> Font:
	var p := FONT_DIR + path
	if ResourceLoader.exists(p):
		return load(p)
	return ThemeDB.fallback_font


static func label_settings(size: int, color := CREAM, outline := 4, font: Font = null) -> LabelSettings:
	var ls := LabelSettings.new()
	ls.font = font if font else body_font()
	ls.font_size = size
	ls.font_color = color
	ls.outline_size = outline
	ls.outline_color = Color(INK, 0.9)
	if outline > 0:
		ls.shadow_size = 1
		ls.shadow_color = Color(0, 0, 0, 0.45)
		ls.shadow_offset = Vector2(2, 2)
	return ls


static func label(text: String, size: int, color := CREAM, outline := 4, font: Font = null) -> Label:
	var l := Label.new()
	l.text = text
	l.label_settings = label_settings(size, color, outline, font)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


# --- textures ---------------------------------------------------------------------------------------------

## paper, grain, stamp_mask or hatch (assets/textures/ui).
static func tex(n: String) -> Texture2D:
	if not _tex.has(n):
		var p := "res://assets/textures/ui/%s.png" % n
		_tex[n] = load(p) if ResourceLoader.exists(p) else null
	return _tex[n]


static func emblem(rebel: bool) -> Texture2D:
	var n := "rebel" if rebel else "regime"
	if not _tex.has(n):
		_tex[n] = load("res://assets/textures/icon_%s.png" % n)
	return _tex[n]


## A soft horizontal band: transparent at both ends, `col` in the middle (subtitles, log lines).
static func band_texture() -> Texture2D:
	if not _tex.has("band"):
		var g := Gradient.new()
		g.offsets = PackedFloat32Array([0.0, 0.14, 0.86, 1.0])
		g.colors = PackedColorArray([Color(1, 1, 1, 0), Color(1, 1, 1, 1), Color(1, 1, 1, 1), Color(1, 1, 1, 0)])
		var gt := GradientTexture2D.new()
		gt.gradient = g
		gt.width = 256
		gt.height = 4
		_tex["band"] = gt
	return _tex["band"]


# --- shapes -----------------------------------------------------------------------------------------------

## A rectangle with torn edges (the paper always stays inside `r`). edges: 1 top, 2 right, 4 bottom, 8 left.
static func torn(r: Rect2, seed_n: int, amp := 3.5, step := 10.0, edges := 15) -> PackedVector2Array:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_n
	var pts := PackedVector2Array()
	var corners := [r.position, Vector2(r.end.x, r.position.y), r.end, Vector2(r.position.x, r.end.y)]
	var inward := [Vector2(0, 1), Vector2(-1, 0), Vector2(0, -1), Vector2(1, 0)]
	for e in 4:
		var a: Vector2 = corners[e]
		var b: Vector2 = corners[(e + 1) % 4]
		var ragged := (edges >> e) & 1 == 1
		var n := maxi(1, int(a.distance_to(b) / step)) if ragged else 1
		for i in n:
			var p := a.lerp(b, float(i) / n)
			if ragged and i > 0:
				p += inward[e] * rng.randf_range(0.0, amp) * (2.2 if rng.randf() < 0.12 else 1.0)
				p += (b - a).normalized() * rng.randf_range(-step * 0.3, step * 0.3)
			pts.append(p)
	return pts


## A parallelogram: the top edge shifted right by `slant` (negative: left).
static func slanted(r: Rect2, slant: float) -> PackedVector2Array:
	var s := maxf(slant, 0.0)
	var t := maxf(-slant, 0.0)
	return PackedVector2Array([r.position + Vector2(s, 0), Vector2(r.end.x, r.position.y) - Vector2(t, 0),
		r.end - Vector2(s, 0), Vector2(r.position.x, r.end.y) + Vector2(t, 0)])


## A banner strip with a swallow-tail notch cut into its right end, the left end slanted.
static func banner(r: Rect2, slant: float, notch: float) -> PackedVector2Array:
	return PackedVector2Array([r.position + Vector2(slant, 0), Vector2(r.end.x, r.position.y),
		Vector2(r.end.x - notch, r.get_center().y), r.end, Vector2(r.position.x, r.end.y)])


# --- drawing ----------------------------------------------------------------------------------------------

## Paper (texture, tint) with a soft drop shadow. The CanvasItem needs texture_repeat enabled.
static func draw_paper(ci: CanvasItem, pts: PackedVector2Array, tint := PAPER, shadow := 0.35) -> void:
	if shadow > 0.0:
		var sh := pts.duplicate()
		for i in sh.size():
			sh[i] += Vector2(4, 6)
		ci.draw_colored_polygon(sh, Color(0, 0, 0, shadow))
	ci.draw_polygon(pts, PackedColorArray([tint]), _uvs(pts, 256.0), tex("paper"))


## A flat print colour (ink, red) worn by grain: light specks on dark ink, dark specks on red.
static func draw_print(ci: CanvasItem, pts: PackedVector2Array, col: Color, grain := 0.35) -> void:
	ci.draw_colored_polygon(pts, col)
	if grain > 0.0:
		var g := Color(CREAM, grain * col.a) if col.get_luminance() < 0.2 else Color(INK, grain * col.a)
		ci.draw_polygon(pts, PackedColorArray([g]), _uvs(pts, 256.0), tex("grain"))


## Woodcut hatching over a shape.
static func draw_hatch(ci: CanvasItem, pts: PackedVector2Array, col: Color, scale := 128.0) -> void:
	ci.draw_polygon(pts, PackedColorArray([col]), _uvs(pts, scale), tex("hatch"))


static func _uvs(pts: PackedVector2Array, size: float) -> PackedVector2Array:
	var uv := PackedVector2Array()
	uv.resize(pts.size())
	for i in pts.size():
		uv[i] = pts[i] / size
	return uv


## Text with an ink outline, drawn by a CanvasItem (left-aligned at the baseline `pos`).
static func text(ci: CanvasItem, pos: Vector2, s: String, size: int, col: Color, outline := 0, font: Font = null,
		width := -1.0, align := HORIZONTAL_ALIGNMENT_LEFT) -> void:
	var f := font if font else display_font()
	if outline > 0:
		ci.draw_string_outline(f, pos, s, align, width, size, outline, Color(INK, 0.92 * col.a))
	ci.draw_string(f, pos, s, align, width, size, col)


static func text_width(s: String, size: int, font: Font = null) -> float:
	return (font if font else display_font()).get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x


## A key or button cap, e.g. [E], as an ink tag. Returns its width.
static func key_cap(ci: CanvasItem, pos: Vector2, key: String, size := S, col := CREAM) -> float:
	var w := text_width(key, size) + 14.0
	var r := Rect2(pos + Vector2(0, -size - 2), Vector2(w, size + 9))
	draw_print(ci, slanted(r, 3.0), INK, 0.25)
	ci.draw_polyline(slanted(r, 3.0) + PackedVector2Array([slanted(r, 3.0)[0]]), Color(col, 0.7 * col.a), 1.5)
	text(ci, pos + Vector2(7, 1), key, size, col)
	return w


## Service stripes: `n` small chevrons beside each other, `at` the middle of the left end. Returns how wide they are.
static func stripes(ci: CanvasItem, at: Vector2, n: int, col := GOLD, h := 5.0) -> float:
	for i in n:
		var x := at.x + i * h * 1.5
		ci.draw_polyline(PackedVector2Array([Vector2(x, at.y - h), Vector2(x + h * 0.9, at.y), Vector2(x, at.y + h)]), col, h * 0.48, true)
	return n * h * 1.5


## A small gold tag, a little askew ("NEW"); `at` is the middle of its left end.
static func tag(ci: CanvasItem, at: Vector2, words: String, size := 20) -> void:
	ci.draw_set_transform(at, deg_to_rad(-3.0))
	draw_print(ci, slanted(Rect2(0, -size * 0.75, tag_width(words, size), size * 1.5), size * 0.25), GOLD, 0.15)
	text(ci, Vector2(size * 0.55, size * 0.36), words, size, INK)
	ci.draw_set_transform(Vector2.ZERO)


static func tag_width(words: String, size := 20) -> float:
	return text_width(words, size) + size * 1.1


## A padlock round the point `c`, about 30 * `s` pixels high.
static func padlock(ci: CanvasItem, c: Vector2, s := 1.0, col := GOLD) -> void:
	var body := Rect2(c + Vector2(-13, -6) * s, Vector2(26, 21) * s)
	for e in [[Color(INK, col.a), 8.0, 0.0], [col, 4.0, -2.0]]:
		ci.draw_arc(c + Vector2(0, -7) * s, 8.5 * s, PI, TAU, 16, e[0], e[1] * s)
		for x in [-8.5, 8.5]:
			ci.draw_line(c + Vector2(x, -8) * s, c + Vector2(x, float(e[2])) * s, e[0], e[1] * s)
		ci.draw_rect(body.grow(2.0 * s) if e[1] > 5.0 else body, e[0])
	ci.draw_circle(c + Vector2(0, 2) * s, 3.2 * s, Color(INK, col.a))
	ci.draw_line(c + Vector2(0, 2) * s, c + Vector2(0, 10) * s, Color(INK, col.a), 2.6 * s)


# --- motion -------------------------------------------------------------------------------------------------

## Shows a CanvasItem with a fade, and a slide in from `from` (relative to where it rests) if it was hidden.
## Only free-standing children slide (not anchored ones, not container children): the HUD gives each element
## an anchored holder and slides the body inside it, so a window resize never moves the resting place.
static func show_item(c: CanvasItem, from := Vector2.ZERO, t := T_IN) -> Tween:
	var tw := _tween(c)
	if c is Control and from != Vector2.ZERO and _can_slide(c as Control):
		var ctl := c as Control
		var home: Vector2 = ctl.get_meta("home", ctl.position)
		ctl.set_meta("home", home)
		if not c.visible or c.modulate.a < 0.05:
			ctl.position = home + from
		tw.tween_property(ctl, "position", home, t).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	c.visible = true
	tw.tween_property(c, "modulate:a", 1.0, t).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	return tw


## A fresh tween for an item's show / hide, replacing the one still running.
static func _tween(c: CanvasItem) -> Tween:
	if c.has_meta("ui_tween"):
		var old = c.get_meta("ui_tween")
		if old is Tween and (old as Tween).is_valid():
			(old as Tween).kill()
	var tw := c.create_tween().set_parallel(true).set_ignore_time_scale(true)
	c.set_meta("ui_tween", tw)
	return tw


## Whether a show / hide is running or the item is (nearly) shown.
static func is_shown(c: CanvasItem) -> bool:
	return c.visible and c.modulate.a > 0.5


static func _can_slide(c: Control) -> bool:
	return c.anchor_left == 0.0 and c.anchor_top == 0.0 and c.anchor_right == 0.0 and c.anchor_bottom == 0.0 \
			and not c.get_parent() is Container


## Fades a CanvasItem out (to alpha `to`; at 0 it is hidden afterwards), sliding it by `to_offset` if given.
static func hide_item(c: CanvasItem, t := T_OUT, to := 0.0, to_offset := Vector2.ZERO) -> Tween:
	var tw := _tween(c)
	tw.tween_property(c, "modulate:a", to, t).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	if c is Control and to_offset != Vector2.ZERO and _can_slide(c as Control):
		var ctl := c as Control
		var home: Vector2 = ctl.get_meta("home", ctl.position)
		ctl.set_meta("home", home)
		tw.tween_property(ctl, "position", home + to_offset, t).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	if to <= 0.0:
		tw.chain().tween_callback(func(): c.visible = c.modulate.a > 0.01)
	return tw


# --- prompts --------------------------------------------------------------------------------------------------

## The button for an action on the device in use (for prompts): "E", "RB", "ITEM"...
static func key_for(action: String) -> String:
	if device == "touch":
		return String(({"subweapon": "ITEM", "lock_on": "LOCK", "map": "MAP", "musou": "FURY", "dodge": "DODGE",
			"guard": "GUARD", "attack": "ATK", "charge": "CHG", "swap": "SWAP", "pause": "II"} as Dictionary).get(action, action.to_upper()))
	if InputMap.has_action(action):   # the button the player has it on now (see Bindings)
		return Bindings.label(action, device)
	return action.to_upper()


## Keeps `device` up to date from an input event.
static func note_input(e: InputEvent) -> void:
	if e is InputEventJoypadButton or (e is InputEventJoypadMotion and absf((e as InputEventJoypadMotion).axis_value) > 0.5):
		device = "pad"
	elif e is InputEventScreenTouch:
		device = "touch"
	elif e is InputEventKey or e is InputEventMouseButton:
		device = "key"
