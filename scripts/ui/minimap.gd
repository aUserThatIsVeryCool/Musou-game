class_name Minimap
extends Control
## Top-down map of the stage, printed in ink on a scrap of paper: blocks, outposts (as icons by state:
## Directorate, reinforcing, commander out, under attack, liberated), mission markers, the current objective,
## soldiers (ink) and rebels (red). A small stage fits the frame whole; on a big one the small map shows a
## window of VIEW metres that follows the hero, and outposts and markers beyond its edge are pinned to the frame
## as arrows. With `full` set it shows the whole stage with the outposts' names (the M map).
## Three layers: the paper, the ground (in metres; it is only pushed along under the frame, and drawn again when a gate opens or an outpost
## changes hands) and whatever moves.

const VIEW := 190.0          # metres across the small frame on a stage bigger than this
const REDRAW := 1.0 / 15.0   # the small map is redrawn 15 times a second, the full map 30
const C_BLOCK := Color(0.13, 0.11, 0.11, 0.78)
const C_REBEL := Color(0.80, 0.11, 0.09)
const C_SOLDIER := Color(0.08, 0.07, 0.07)

var battle: Node
var full := false
var objective := Vector3.INF  # set by the HUD
var _t := 0.0
var _redraw := 0.0
var _origin := Vector2.ZERO  # world x/z at the frame's top-left corner
var _scale := 1.0            # pixels per metre
var _pad := Vector2.ZERO     # full map: centring offset
var _paper: Control
var _ground: Control
var _live: Control
var _ground_is: Array = []   # what the ground showed when it was last drawn


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	clip_contents = true
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	_paper = _layer(_draw_paper)
	_ground = _layer(_draw_ground)
	_live = _layer(_draw_live)
	resized.connect(_paper.queue_redraw)


func _layer(fn: Callable) -> Control:
	var c := Control.new()
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	c.draw.connect(fn)
	add_child(c)
	return c


func _process(delta: float) -> void:
	_t += delta
	_redraw -= delta
	if _redraw <= 0.0 and is_visible_in_tree() and modulate.a > 0.01:
		_redraw = REDRAW * (0.5 if full else 1.0)
		if battle != null and battle.level != null:
			_frame()
			_ground.scale = Vector2(_scale, _scale)
			_ground.position = -_origin * _scale
			var now := [full, battle.level.map_gate()]
			for o in battle.outposts:
				now.append(o.team)
			if now != _ground_is:
				_ground_is = now
				_ground.queue_redraw()
		_live.queue_redraw()


## What an outpost is doing, for its icon and the HUD: "regime", "reinforcing", "commander", "contested",
## "holding" (liberated, its hold recovering) or "liberated".
static func outpost_state(o: Outpost) -> String:
	if o.team == Game.TEAM_REBEL:
		if o.contested:
			return "contested"
		return "holding" if o.control < 99.5 else "liberated"
	if o.commander_spawned:
		return "commander"
	return "reinforcing" if o.refilling else "regime"


func _bounds() -> Rect2:
	if battle and battle.level:
		return battle.level.bounds
	return Rect2(-Level.HALF, -Level.HALF, Level.HALF * 2.0, Level.HALF * 2.0)


## Works out which part of the stage the frame shows this frame.
func _frame() -> void:
	var b := _bounds()
	if full:
		_scale = minf(size.x / b.size.x, size.y / b.size.y)
		_pad = (size - b.size * _scale) * 0.5
		_origin = b.position - _pad / _scale
		return
	var span := maxf(b.size.x, b.size.y)
	if span <= VIEW + 0.1:
		_scale = size.x / span
		_origin = b.get_center() - Vector2(span, span) * 0.5
		return
	_scale = size.x / VIEW
	var c := b.get_center()
	var pl := Game.player as Node3D
	if pl and is_instance_valid(pl):
		c = Vector2(pl.global_position.x, pl.global_position.z)
	var h := VIEW * 0.5
	c.x = clampf(c.x, b.position.x + h, b.end.x - h) if b.size.x > VIEW else b.get_center().x
	c.y = clampf(c.y, b.position.y + h, b.end.y - h) if b.size.y > VIEW else b.get_center().y
	_origin = c - Vector2(h, h)


func _to_map(p: Vector3) -> Vector2:
	return (Vector2(p.x, p.z) - _origin) * _scale


func _inside(m: Vector2, margin := 0.0) -> bool:
	return m.x >= margin and m.y >= margin and m.x <= size.x - margin and m.y <= size.y - margin


## A point beyond the frame, pinned to its edge (towards the point from the frame's centre).
func _pin(m: Vector2, margin: float) -> Vector2:
	var c := size * 0.5
	var d := m - c
	var k := 1.0
	if absf(d.x) > c.x - margin:
		k = minf(k, (c.x - margin) / absf(d.x))
	if absf(d.y) > c.y - margin:
		k = minf(k, (c.y - margin) / absf(d.y))
	return c + d * k


func _arrow(at: Vector2, towards: Vector2, col: Color, s := 1.0) -> void:
	var f := (towards - at).normalized()
	if f == Vector2.ZERO:
		f = Vector2.UP
	var r := Vector2(-f.y, f.x)
	var pts := PackedVector2Array([at + f * 7.0 * s, at - f * 4.0 * s + r * 5.0 * s, at - f * 4.0 * s - r * 5.0 * s])
	_live.draw_colored_polygon(pts, col)
	_live.draw_polyline(pts + PackedVector2Array([pts[0]]), Color(UiKit.PAPER, 0.9), 1.0)


## A wash of colour for a map area (the stages' area colours are dark; on paper they become light tones).
static func _wash(c: Color) -> Color:
	if c.a >= 1.0:
		return Color(c.r, c.g, c.b, 0.78)      # as it is: a gorge has to show
	var t := Color(c.r * 1.7, c.g * 1.7, c.b * 1.7)
	return Color(UiKit.PAPER.lerp(t, 0.45), 0.55)


func _draw_paper() -> void:
	UiKit.draw_paper(_paper, UiKit.torn(Rect2(Vector2.ZERO, size), 77, 3.0, 9.0), UiKit.PAPER, 0.0)


## In metres: x and z of the stage.
func _draw_ground() -> void:
	if battle == null or battle.level == null:
		return
	var lvl: Level = battle.level
	if full:
		_ground.draw_rect(lvl.bounds, Color(UiKit.INK, 0.06))
	for a in lvl.map_areas:
		_ground.draw_rect(a[0], _wash(a[1]))
	# liberated districts: a wash of red ink round every outpost the uprising holds
	for o in battle.outposts:
		if o.team == Game.TEAM_REBEL:
			_ground.draw_circle(Vector2(o.global_position.x, o.global_position.z), 42.0, Color(C_REBEL, 0.13))
	for r in lvl.streets:
		_ground.draw_rect(r, Color(1, 1, 1, 0.22))
	for f in lvl._footprints:
		_ground.draw_rect(f, C_BLOCK)
	var gate := lvl.map_gate()
	if not gate.is_empty():
		_ground.draw_rect(gate[0], C_REBEL if gate[1] else C_SOLDIER)


func _draw_live() -> void:
	if battle == null or battle.level == null:
		return
	var s := 1.5 if full else 1.0
	# units
	var boss_u: Unit = null
	var ox := _origin.x
	var oy := _origin.y
	var k_ := _scale
	var ex := size.x + 4.0
	var ey := size.y + 4.0
	var dot := Vector2(3, 3) * s
	var half := Vector2(1.5, 1.5) * s
	for u in Game.units:
		if not is_instance_valid(u) or u == Game.player:
			continue
		var w: Vector3 = u.global_position
		var p := Vector2((w.x - ox) * k_, (w.z - oy) * k_)
		if p.x < -4.0 or p.y < -4.0 or p.x > ex or p.y > ey:
			continue
		if u.team == Game.TEAM_REGIME:
			if u.named:
				if u is Enemy and u.kind == Enemy.Kind.BOSS:
					boss_u = u
				else:
					_live.draw_rect(Rect2(p - Vector2(3.5, 3.5) * s, Vector2(7, 7) * s), UiKit.GOLD)
					_live.draw_rect(Rect2(p - Vector2(3.5, 3.5) * s, Vector2(7, 7) * s), C_SOLDIER, false, 1.0)
			else:
				var op = u.get("outpost")
				if u.ground_y > 1.0 and u is Enemy:                      # up on a watchtower: a red point that stands on a block
					var tri := PackedVector2Array([p + Vector2(0, -4.6) * s, p + Vector2(4.0, 2.8) * s, p + Vector2(-4.0, 2.8) * s])
					_live.draw_colored_polygon(tri, UiKit.RED_BRIGHT)
					_live.draw_polyline(tri + PackedVector2Array([tri[0]]), C_SOLDIER, 1.0)
				elif op != null and is_instance_valid(op) and op.marked:   # one of an outpost's last few
					_live.draw_arc(p, (4.5 + sin(_t * 6.0) * 1.2) * s, 0, TAU, 12, UiKit.RED_BRIGHT, 1.5)
					_live.draw_rect(Rect2(p - Vector2(2.5, 2.5) * s, Vector2(5, 5) * s), UiKit.RED_BRIGHT)
				else:
					_live.draw_rect(Rect2(p - half, dot), C_SOLDIER)
		elif u.team == Game.TEAM_REBEL:
			if u != Game.partner:
				_live.draw_rect(Rect2(p - half, dot), C_REBEL)
	# outposts (pinned to the edge when they are off the frame)
	for o in battle.outposts:
		var c := _to_map(o.global_position)
		var st := outpost_state(o)
		if not _inside(c, 6.0):
			_arrow(_pin(c, 8.0), c, C_REBEL if o.team == Game.TEAM_REBEL else C_SOLDIER)
			continue
		_outpost_icon(c, o, st, s)
		if full:
			var t := String(o.title).to_upper()
			var tw := UiKit.text_width(t, 15)
			UiKit.text(_live, c + Vector2(-tw * 0.5, -16 * s), t, 15, UiKit.INK if o.team != Game.TEAM_REBEL
					else UiKit.RED_DEEP)
	# mission events
	for m in battle.hud_map_markers():
		var mc := _to_map(m[0])
		var col: Color = (m[1] as Color).darkened(0.25)
		if not _inside(mc, 4.0):
			_arrow(_pin(mc, 8.0), mc, col)
			continue
		var pr := (6.0 + sin(_t * 6.0) * 2.0) * s
		_live.draw_arc(mc, pr, 0, TAU, 16, col, 2.0)
		_live.draw_colored_polygon(PackedVector2Array([mc + Vector2(0, -4) * s, mc + Vector2(4, 0) * s, mc + Vector2(0, 4) * s,
				mc + Vector2(-4, 0) * s]), col)
	if boss_u:
		var bp := _to_map(boss_u.global_position)
		_live.draw_circle(bp, (6.0 + sin(_t * 6.0) * 2.0) * s, Color(C_REBEL, 0.45))
		_live.draw_rect(Rect2(bp - Vector2(4, 4) * s, Vector2(8, 8) * s), UiKit.GOLD)
		_live.draw_rect(Rect2(bp - Vector2(4, 4) * s, Vector2(8, 8) * s), C_SOLDIER, false, 1.5)
	# the objective: a red diamond (an arrow on the edge when it is off the frame)
	if objective != Vector3.INF:
		var oc := _to_map(objective)
		if _inside(oc, 6.0):
			var k := (8.0 + 2.0 * sin(_t * 5.0)) * s
			var dm := PackedVector2Array([oc + Vector2(0, -k), oc + Vector2(k * 0.7, 0), oc + Vector2(0, k),
				oc + Vector2(-k * 0.7, 0)])
			_live.draw_polyline(dm + PackedVector2Array([dm[0]]), C_REBEL, 2.5)
		else:
			_arrow(_pin(oc, 9.0), oc, C_REBEL, 1.4)
	# whoever fights beside the hero: a smaller arrow in gold (hollow while they are down)
	var pal := Game.pal()
	if pal:
		var c := _to_map(pal.global_position)
		if _inside(c, 4.0):
			var pts := _dart(c, Vector2(pal.forward().x, pal.forward().z), 0.95 * s)
			if not pal.fallen:
				_live.draw_colored_polygon(pts, UiKit.GOLD)
			_live.draw_polyline(pts + PackedVector2Array([pts[0]]), C_SOLDIER if not pal.fallen else UiKit.GOLD.darkened(0.3), 1.5)
	# the hero: a red arrow with an ink rim and the camera's view
	var pl := Game.player as Unit
	if pl and is_instance_valid(pl):
		var c := _to_map(pl.global_position)
		if battle.cam:
			var cf: Vector3 = battle.cam.flat_forward()
			var cv := Vector2(cf.x, cf.z)
			_live.draw_colored_polygon(PackedVector2Array([c, c + cv.rotated(0.5) * 26.0 * s, c + cv.rotated(-0.5) * 26.0 * s]),
					Color(C_REBEL, 0.12))
		var pts := _dart(c, Vector2(pl.forward().x, pl.forward().z), 1.25 * s)
		_live.draw_colored_polygon(pts, UiKit.RED_BRIGHT)
		_live.draw_polyline(pts + PackedVector2Array([pts[0]]), C_SOLDIER, 1.5)
	UiKit.text(_live, Vector2(size.x * 0.5 - 4, 16), "N", 14, Color(UiKit.INK, 0.8))


## An arrowhead that points along `f`.
static func _dart(c: Vector2, f: Vector2, k: float) -> PackedVector2Array:
	var r := Vector2(-f.y, f.x)
	return PackedVector2Array([c + f * 9.0 * k, c - f * 6.0 * k + r * 6.0 * k, c - f * 3.0 * k, c - f * 6.0 * k - r * 6.0 * k])


func _outpost_icon(c: Vector2, o: Outpost, st: String, s: float) -> void:
	var k := 6.0 * s
	match st:
		"liberated", "holding", "contested":
			var blink := st == "contested" and fmod(_t, 0.5) < 0.25
			var col := C_SOLDIER if blink else C_REBEL
			_live.draw_line(c + Vector2(-k * 0.6, k), c + Vector2(-k * 0.6, -k * 1.3), C_SOLDIER, 2.0)
			_live.draw_colored_polygon(PackedVector2Array([c + Vector2(-k * 0.6, -k * 1.3), c + Vector2(k * 1.2, -k * 0.75),
				c + Vector2(-k * 0.6, -k * 0.2)]), col)
			if st != "liberated":
				_live.draw_arc(c, k * 1.9, -PI * 0.5, -PI * 0.5 + TAU * o.control / 100.0, 24, C_REBEL, 2.5)
			if st == "contested":
				_live.draw_arc(c, k * 1.9 + 3.0, 0, TAU, 20, Color(C_REBEL, 0.4 + 0.4 * sin(_t * 10.0)), 1.5)
		"commander":
			var g := k * (1.0 + 0.15 * sin(_t * 7.0))
			_live.draw_rect(Rect2(c - Vector2(g, g), Vector2(g, g) * 2.0), UiKit.GOLD)
			_live.draw_rect(Rect2(c - Vector2(g, g), Vector2(g, g) * 2.0), C_SOLDIER, false, 2.0)
			_live.draw_circle(c, g * 0.35, C_SOLDIER)
		_:
			_live.draw_rect(Rect2(c - Vector2(k, k), Vector2(k, k) * 2.0), C_SOLDIER)
			_live.draw_circle(c, k * 0.45, UiKit.PAPER)
			_live.draw_circle(c, k * 0.2, C_REBEL)
			if st == "reinforcing":
				_live.draw_arc(c, k * 1.6 + 2.0 * sin(_t * 5.0), 0, TAU, 20, Color(C_SOLDIER, 0.6), 1.5)
			else:
				_live.draw_arc(c, k * 1.9, -PI * 0.5, -PI * 0.5 + TAU * float(o.strength) / maxf(1.0, o.strength_max), 24,
						Color(C_SOLDIER, 0.55), 2.0)
