class_name Minimap
extends Control
## Top-down map of the stage: streets, buildings, outposts and every unit. A small stage fits the
## frame whole; on a big one the map shows a window of VIEW metres that follows the hero (kept inside
## the stage's bounds), and outposts and mission markers beyond its edge are pinned to the frame as
## arrows pointing the way.

const BG := Color(0.07, 0.06, 0.06, 0.82)
const STREET := Color(0.3, 0.28, 0.27, 0.9)
const BLOCK := Color(0.16, 0.14, 0.14, 0.95)
const DISTRICT := Color(0.32, 0.1, 0.09, 0.55)
const VIEW := 210.0          # metres across the frame on a stage bigger than this

var battle: Node
var _t := 0.0
var _origin := Vector2.ZERO  # world x/z at the frame's top-left corner
var _scale := 1.0            # pixels per metre


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	clip_contents = true


func _process(delta: float) -> void:
	_t += delta
	queue_redraw()


func _bounds() -> Rect2:
	if battle and battle.level:
		return battle.level.bounds
	return Rect2(-Level.HALF, -Level.HALF, Level.HALF * 2.0, Level.HALF * 2.0)


## Works out which part of the stage the frame shows this frame.
func _frame() -> void:
	var b := _bounds()
	var span := maxf(b.size.x, b.size.y)
	if span <= VIEW + 0.1:
		# the whole stage fits: centre it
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


func _rect(r: Rect2) -> Rect2:
	return Rect2((r.position - _origin) * _scale, r.size * _scale)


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


func _arrow(at: Vector2, towards: Vector2, col: Color) -> void:
	var f := (towards - at).normalized()
	if f == Vector2.ZERO:
		f = Vector2.UP
	var r := Vector2(-f.y, f.x)
	draw_colored_polygon(PackedVector2Array([at + f * 6.0, at - f * 4.0 + r * 4.5, at - f * 4.0 - r * 4.5]), col)


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), BG)
	if battle == null or battle.level == null:
		return
	_frame()
	var lvl: Level = battle.level
	var view := Rect2(_origin, size / _scale)
	draw_rect(_rect(lvl.bounds), Color(0.11, 0.1, 0.1, 0.6))
	for a in lvl.map_areas:
		if (a[0] as Rect2).intersects(view):
			draw_rect(_rect(a[0]), a[1])
	for r in lvl.streets:
		if (r as Rect2).intersects(view):
			draw_rect(_rect(r), STREET)
	for f in lvl._footprints:
		if (f as Rect2).intersects(view):
			draw_rect(_rect(f), BLOCK)
	var gate := lvl.map_gate()
	if not gate.is_empty():
		draw_rect(_rect(gate[0]), Color(0.4, 0.7, 1.0) if gate[1] else Color(0.9, 0.2, 0.15))
	# outposts (pinned to the edge when they are off the frame)
	for o in battle.outposts:
		var c := _to_map(o.global_position)
		var col := Color(0.35, 0.65, 1.0) if o.team == Game.TEAM_REBEL else Color(0.95, 0.2, 0.15)
		if o.team == Game.TEAM_REBEL and o.contested and fmod(_t, 0.6) < 0.3:
			col = Color(0.95, 0.2, 0.15)   # under attack: blinks red
		if not _inside(c, 6.0):
			_arrow(_pin(c, 7.0), c, col)
			continue
		draw_circle(c, 9.0, Color(col, 0.35))
		draw_arc(c, 9.0, 0, TAU, 20, col, 2.0)
		if o.team == Game.TEAM_REBEL and o.control < 99.5:   # how much of it the uprising still holds
			draw_arc(c, 12.0, -PI * 0.5, -PI * 0.5 + TAU * o.control / 100.0, 24, Color(0.45, 0.75, 1.0), 2.5)
	# mission events
	for m in battle.hud_map_markers():
		var mc := _to_map(m[0])
		var col: Color = m[1]
		if not _inside(mc, 4.0):
			_arrow(_pin(mc, 7.0), mc, col)
			continue
		var pr := 7.0 + sin(_t * 6.0) * 2.5
		draw_circle(mc, pr, Color(col, 0.28))
		draw_arc(mc, pr, 0, TAU, 16, col, 2.0)
		draw_colored_polygon(PackedVector2Array([mc + Vector2(0, -4), mc + Vector2(4, 0), mc + Vector2(0, 4),
				mc + Vector2(-4, 0)]), col)
	# units
	var boss_u: Unit = null
	for u in Game.units:
		if not is_instance_valid(u) or u == Game.player:
			continue
		var p := _to_map(u.global_position)
		if not _inside(p, -4.0):
			continue
		if u.team == Game.TEAM_REGIME:
			if u.named:
				if u is Enemy and u.kind == Enemy.Kind.BOSS:
					boss_u = u
				else:
					draw_rect(Rect2(p - Vector2(3.5, 3.5), Vector2(7, 7)), Color(1.0, 0.8, 0.2))
			else:
				draw_rect(Rect2(p - Vector2(1.5, 1.5), Vector2(3, 3)), Color(1.0, 0.25, 0.2))
		elif u.team == Game.TEAM_REBEL:
			draw_rect(Rect2(p - Vector2(1.5, 1.5), Vector2(3, 3)), Color(0.4, 0.75, 1.0))
	if boss_u:
		var bp := _to_map(boss_u.global_position)
		var pulse := 6.0 + sin(_t * 6.0) * 2.0
		draw_circle(bp, pulse, Color(1.0, 0.1, 0.1, 0.5))
		draw_rect(Rect2(bp - Vector2(4, 4), Vector2(8, 8)), Color(1.0, 0.85, 0.3))
	# player arrow
	var pl := Game.player as Unit
	if pl and is_instance_valid(pl):
		var c := _to_map(pl.global_position)
		var f := Vector2(pl.forward().x, pl.forward().z)
		var r := Vector2(-f.y, f.x)
		var pts := PackedVector2Array([c + f * 8.0, c - f * 5.0 + r * 5.0, c - f * 2.5, c - f * 5.0 - r * 5.0])
		draw_colored_polygon(pts, Color(1.0, 1.0, 1.0))
		draw_polyline(pts + PackedVector2Array([pts[0]]), Color(0, 0, 0), 1.0)
		# camera view cone
		if battle.cam:
			var cf: Vector3 = battle.cam.flat_forward()
			var cv := Vector2(cf.x, cf.z)
			draw_line(c, c + cv.rotated(0.5) * 22.0, Color(1, 1, 1, 0.25), 1.0)
			draw_line(c, c + cv.rotated(-0.5) * 22.0, Color(1, 1, 1, 0.25), 1.0)
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.55, 0.12, 0.1), false, 2.0)
	draw_string(get_theme_default_font(), Vector2(size.x * 0.5 - 4, 14), "N", HORIZONTAL_ALIGNMENT_LEFT, -1, 13,
			Color(1, 1, 1, 0.8))
