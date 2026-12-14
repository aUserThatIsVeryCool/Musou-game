class_name Minimap
extends Control
## Top-down map of the stage: streets, buildings, outposts and every unit.

const BG := Color(0.07, 0.06, 0.06, 0.82)
const STREET := Color(0.3, 0.28, 0.27, 0.9)
const BLOCK := Color(0.16, 0.14, 0.14, 0.95)
const DISTRICT := Color(0.32, 0.1, 0.09, 0.55)

var battle: Node
var _t := 0.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	clip_contents = true


func _process(delta: float) -> void:
	_t += delta
	queue_redraw()


func _half() -> float:
	return battle.level.half if battle and battle.level else Level.HALF


func _to_map(p: Vector3) -> Vector2:
	var h := _half()
	var s := size.x / (h * 2.0)
	return Vector2((p.x + h) * s, (p.z + h) * s)


func _rect(r: Rect2) -> Rect2:
	var h := _half()
	var s := size.x / (h * 2.0)
	return Rect2((r.position + Vector2(h, h)) * s, r.size * s)


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), BG)
	if battle == null or battle.level == null:
		return
	var lvl: Level = battle.level
	for a in lvl.map_areas:
		draw_rect(_rect(a[0]), a[1])
	for r in lvl.streets:
		draw_rect(_rect(r), STREET)
	for f in lvl._footprints:
		draw_rect(_rect(f), BLOCK)
	var gate := lvl.map_gate()
	if not gate.is_empty():
		draw_rect(_rect(gate[0]), Color(0.4, 0.7, 1.0) if gate[1] else Color(0.9, 0.2, 0.15))
	# outposts
	for o in battle.outposts:
		var c := _to_map(o.global_position)
		var col := Color(0.35, 0.65, 1.0) if o.team == Game.TEAM_REBEL else Color(0.95, 0.2, 0.15)
		if o.team == Game.TEAM_REBEL and o.contested and fmod(_t, 0.6) < 0.3:
			col = Color(0.95, 0.2, 0.15)   # under attack: blinks red
		draw_circle(c, 9.0, Color(col, 0.35))
		draw_arc(c, 9.0, 0, TAU, 20, col, 2.0)
		if o.team == Game.TEAM_REBEL and o.control < 99.5:   # how much of it the uprising still holds
			draw_arc(c, 12.0, -PI * 0.5, -PI * 0.5 + TAU * o.control / 100.0, 24, Color(0.45, 0.75, 1.0), 2.5)
	# mission events
	for m in battle.hud_map_markers():
		var mc := _to_map(m[0])
		var col: Color = m[1]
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
