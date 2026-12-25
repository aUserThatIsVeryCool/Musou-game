class_name LoadCard
extends Control
## The card shown while a stage loads (see Loader): a print-style poster with the stage's chapter, title,
## place and briefing, the chosen fighter's portrait and name, a tip, and a burning fuse for the progress.
## The fuse's lit part and its spark are Node2D children: moving them updates the renderer at once, so the
## Loader can redraw the card (RenderingServer.force_draw) while the stage is still being built.

const TIPS := [
	"Red flash = dodge! A red star at an enemy's head means the blow can't be guarded. Dodge through it at the last moment to slow time.",
	"The charge attack changes with the number of attacks before it: Attack, Attack, Charge launches; four attacks, then Charge, whirls.",
	"Hold Guard to block blows from the front, then press Attack at once for a counter.",
	"Landing hits and taking damage burn down the Fury fuse. When it reaches the dynamite, unleash Fury: nothing can hurt you until the blast.",
	"Liberated outposts can be lost again: if Directorate troops outnumber the defenders, the hold drains. Drive them off.",
	"Officers rally the soldiers around them. Lock on (officers come first) and cut them down to break the line.",
	"Smoke hides you from snipers, searchlights and the spotter balloon, and soldiers inside it fight blind.",
	"Dynamite brings down a watchtower and every sniper on it. So do enough blows against the tower itself.",
	"A signal flare calls four comrades running from the side streets.",
	"Fallen officers sometimes drop green supply crates: they refill your sub-weapons.",
	"Morale decides how hard both sides hit. Liberate outposts and defeat officers to swing it to the uprising.",
	"Out of the fighting your health slowly comes back. Catch your breath between battles.",
	"Armoured cars flash red before they ram. Dodge out of the way, then get close and hit hard.",
	"Open the full map to plan your route: the battle goes on while you look.",
	"Some fighters have to be won over first. Their cards in the fighter select say what it takes and how far you are.",
	"A fighter you have not won over yet can still be tried out in the Training Yard.",
	"You can swap fighters every 30 seconds. Whoever comes in brings a blow of their own, the other one gets their breath back.",
	"When both Fury fuses have burnt down, the Fury button lets both fighters loose at once, with one more blast at the end.",
	"A fighter who is struck down is not lost: stay close and they are back on their feet much sooner.",
	"Experience goes to the fighter you are playing. Whoever fights beside you gets only a tenth of it, so swap now and then.",
]

var stage: Dictionary = {}
var fighter := "mara"
var second := ""             # who goes along ("": nobody)
var tip := ""
var progress := 0.0          # 0..1, shown by the fuse
var status := "PREPARING THE STAGE"

var _portrait: Texture2D
var _portrait_2: Texture2D
var _brief: Label
var _status: Label
var _lit: Line2D
var _spark: Node2D
var _fuse := Rect2()         # x from the start of the cord to its end, y the cord's centre line
var _t := 0.0
var _rng := RandomNumberGenerator.new()


func setup(st: Dictionary, who: String, tip_i := -1, with := "") -> void:
	stage = st
	fighter = who if Fighters.exists(who) else "mara"
	second = with if Fighters.exists(with) else ""
	_portrait = _picture(fighter)
	_portrait_2 = _picture(second) if second != "" else null
	tip = TIPS[tip_i if tip_i >= 0 else randi() % TIPS.size()]


static func _picture(id: String) -> Texture2D:
	var path := "res://assets/portraits/%s.png" % id
	return load(path) if ResourceLoader.exists(path) else null


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	_brief = UiKit.label(String(stage.get("briefing", "")).get_slice("\n", 0), 23, UiKit.CREAM, 0, UiKit.body_font())
	_brief.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_brief.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_brief)
	_status = UiKit.label(status, UiKit.S, UiKit.CREAM_DIM, 0, UiKit.display_font())
	_status.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_status.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_status)
	_lit = Line2D.new()
	_lit.width = 6.0
	_lit.points = PackedVector2Array([Vector2.ZERO, Vector2(1, 0)])
	var g := Gradient.new()
	g.colors = PackedColorArray([UiKit.RED_DEEP, Color(1.0, 0.42, 0.12)])
	_lit.gradient = g
	add_child(_lit)
	_spark = _Spark.new()
	add_child(_spark)
	resized.connect(_layout)
	_layout()


## The left edge of the 1920-wide design area (the canvas is wider on wide screens).
func _x0() -> float:
	return floorf((size.x - 1920.0) * 0.5)


func _layout() -> void:
	var x0 := _x0()
	_brief.position = Vector2(x0 + 860, 492)
	_brief.size = Vector2(900, 0)
	_brief.custom_minimum_size = Vector2(900, 0)
	_fuse = Rect2(x0 + 180, size.y - 74, 1500, 0)
	_status.position = Vector2(x0 + 1180, size.y - 124)
	_status.size = Vector2(500, 30)
	_lit.position = _fuse.position
	_lit.points = PackedVector2Array([Vector2.ZERO, Vector2(_fuse.size.x, 0)])
	set_progress(progress)
	queue_redraw()


## Moves the fuse (immediate: no redraw needed, so it also shows through RenderingServer.force_draw).
func set_progress(p: float) -> void:
	progress = clampf(p, 0.0, 1.0)
	if _lit == null:
		return
	_lit.scale.x = maxf(progress, 0.001)
	_spark.position = _fuse.position + Vector2(_fuse.size.x * progress, 0)
	_spark.rotation = _rng.randf() * TAU
	_spark.scale = Vector2.ONE * _rng.randf_range(0.85, 1.2)


func set_status(s: String, col := UiKit.CREAM_DIM) -> void:
	status = s
	if _status:
		_status.text = s
		_status.label_settings.font_color = col


func _process(delta: float) -> void:
	_t += delta
	if _spark:
		_spark.rotation += delta * 7.0
		_spark.scale = Vector2.ONE * (1.0 + 0.15 * sin(_t * 23.0))


func _draw() -> void:
	var x0 := _x0()
	var h := size.y
	# ink ground, and a red block slanting up behind the portrait (a constructivist poster)
	UiKit.draw_print(self, PackedVector2Array([Vector2.ZERO, Vector2(size.x, 0), size, Vector2(0, h)]), UiKit.INK, 0.3)
	UiKit.draw_print(self, PackedVector2Array([Vector2(x0 + 120, 120), Vector2(x0 + 760, 120),
			Vector2(x0 + 620, h - 200), Vector2(x0 - 20, h - 200)]), UiKit.RED_DEEP, 0.4)
	UiKit.draw_hatch(self, PackedVector2Array([Vector2(x0 + 600, 120), Vector2(x0 + 760, 120),
			Vector2(x0 + 620, h - 200), Vector2(x0 + 460, h - 200)]), Color(UiKit.INK, 0.35))
	# the fighter: a portrait pasted on as a paper print, tilted a little, the name below. Two of them: side by side, the
	# second one's print over the edge of the first
	if second == "":
		_print(_portrait, Vector2(x0 + 400, 410), 410.0, -3.0, 7)
		_who(fighter, Vector2(x0 + 200, 700), 50)
	else:
		_print(_portrait, Vector2(x0 + 300, 356), 330.0, -4.0, 7)
		_print(_portrait_2, Vector2(x0 + 556, 470), 330.0, 3.0, 11)
		_who(fighter, Vector2(x0 + 130, 706), 38)
		_who(second, Vector2(x0 + 440, 706), 38)
	# the stage: chapter, title over a red underline, place, briefing, boss
	var chapter := " ".join(String(stage.get("chapter", "")).split(""))
	UiKit.text(self, Vector2(x0 + 862, 240), chapter, 30, UiKit.RED_BRIGHT, 0)
	var title := String(stage.get("title", ""))
	var ts := 100 if UiKit.text_width(title, 100) < 920.0 else 80
	UiKit.text(self, Vector2(x0 + 856, 350), title, ts, UiKit.CREAM, 0)
	var tw := minf(UiKit.text_width(title, ts), 920.0)
	UiKit.draw_print(self, UiKit.banner(Rect2(x0 + 856, 372, tw * 0.62, 12), 6.0, 0.0), UiKit.RED, 0.3)
	UiKit.text(self, Vector2(x0 + 860, 440), String(stage.get("place", "")), 28, UiKit.CREAM_DIM, 0, UiKit.body_font())
	var bh := _brief.get_minimum_size().y if _brief else 120.0
	var by := 492.0 + bh + 44.0
	if String(stage.get("boss", "")) != "":
		UiKit.text(self, Vector2(x0 + 860, by), "BOSS", UiKit.S, UiKit.RED_BRIGHT, 0)
		UiKit.text(self, Vector2(x0 + 860 + UiKit.text_width("BOSS", UiKit.S) + 14, by),
				String(stage.get("boss", "")).to_upper(), UiKit.S + 3, UiKit.CREAM, 0)
	# this fighter's best run here, if any
	var rec := Campaign.record(String(stage.get("id", "")), fighter)
	if not rec.is_empty():
		var t := float(rec.get("time", 0.0))
		var line := "RANK %s   %d POINTS   %02d:%02d" % [rec.get("rank", "-"), int(rec.get("score", 0)),
				int(t) / 60, int(t) % 60]
		UiKit.text(self, Vector2(x0 + 860, by + 40), "BEST", UiKit.S, UiKit.GOLD, 0)
		UiKit.text(self, Vector2(x0 + 860 + UiKit.text_width("BEST", UiKit.S) + 14, by + 40), line, UiKit.S + 3,
				UiKit.CREAM_DIM, 0)
	# the uprising's emblem, printed faintly into the corner
	var em := UiKit.emblem(true)
	if em:
		draw_texture_rect(em, Rect2(x0 + 1440, h - 560, 300, 300), false, Color(1, 1, 1, 0.07))
	# a tip on a strip of paper
	var tr := Rect2(x0 + 180, h - 236, 1500, 64)
	UiKit.draw_paper(self, UiKit.torn(tr, 3, 2.5), UiKit.PAPER, 0.4)
	var stamp := Rect2(tr.position + Vector2(18, 14), Vector2(66, 36))
	UiKit.draw_print(self, UiKit.slanted(stamp, 5.0), UiKit.RED, 0.3)
	UiKit.text(self, stamp.position + Vector2(13, 28), "TIP", UiKit.S + 3, UiKit.CREAM, 0)
	UiKit.text(self, tr.position + Vector2(104, 41), tip, 21, UiKit.INK, 0, UiKit.body_font(), 1380.0)
	# the fuse: the cord with its twisted wrap, a bundle of dynamite at the end (the lit part is _lit)
	var y := _fuse.position.y
	var fx0 := _fuse.position.x
	var fx1 := _fuse.end.x
	draw_line(Vector2(fx0, y), Vector2(fx1, y), Color(0.02, 0.02, 0.02, 0.9), 6.0)
	var pts := PackedVector2Array()
	var x := fx0
	var up := true
	while x < fx1:
		pts.append(Vector2(x, y + (-3.0 if up else 3.0)))
		up = not up
		x += 4.0
	draw_polyline(pts, Color(UiKit.CREAM_DIM, 0.55), 2.0)
	var cx := fx1 + 26.0
	for i in 3:
		var r := Rect2(cx - 14.0 + i * 10.0, y - 15, 9, 30)
		draw_rect(r, UiKit.RED)
		draw_rect(r, UiKit.INK, false, 2.0)
	draw_rect(Rect2(cx - 16, y - 3, 34, 6), UiKit.INK)


func _print(pic: Texture2D, at: Vector2, px: float, tilt: float, tear: int) -> void:
	draw_set_transform(at, deg_to_rad(tilt))
	UiKit.draw_paper(self, UiKit.torn(Rect2(-px * 0.5, -px * 0.5, px, px), tear, 4.0), UiKit.PAPER, 0.5)
	if pic:
		draw_texture_rect(pic, Rect2(-px * 0.5, -px * 0.5, px, px).grow(-px * 0.05), false)
	draw_set_transform(Vector2.ZERO)


## Name, title and level.
func _who(id: String, at: Vector2, px: int) -> void:
	var card := Fighters.card(id)
	UiKit.text(self, at, String(card.name), px, UiKit.CREAM, 5)
	UiKit.text(self, at + Vector2(4, 14 + px * 0.6), String(card.title), UiKit.M + 2, UiKit.CREAM_DIM, 4, UiKit.italic_font())
	UiKit.text(self, at + Vector2(4, 54 + px * 0.64), "LEVEL %d" % Campaign.fighter_level(id), UiKit.S + 3, UiKit.GOLD, 4)


## The fuse's spark: a glow, a hot core and short rays (rotated and scaled by the card).
class _Spark:
	extends Node2D

	func _draw() -> void:
		draw_circle(Vector2.ZERO, 16.0, Color(1.0, 0.55, 0.15, 0.22))
		draw_circle(Vector2.ZERO, 8.0, Color(1.0, 0.6, 0.15, 0.45))
		for i in 9:
			var ang := i * TAU / 9.0
			var ln := 9.0 + 7.0 * float((i * 5) % 3) / 2.0
			draw_line(Vector2.ZERO, Vector2.from_angle(ang) * ln, Color(1.0, 0.85, 0.35), 1.6)
		draw_circle(Vector2.ZERO, 3.2, Color(1.0, 0.97, 0.85))
