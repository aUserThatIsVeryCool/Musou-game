class_name HudOverlay
extends Control
## The part of the HUD that is tied to the world: the objective's diamond (over the target, or on the screen's
## edge pointing the way, with the distance), officers' names over their heads when they are near, the lock-on
## reticle, red markers over the last few soldiers of a nearby outpost (Outpost.marked), and red danger arrows on the edge for threats the hero can't see: a red-flash blow from behind,
## a sniper taking aim, an armoured car about to ram. The units are scanned a few times a second; only the
## projection to the screen happens every frame.

signal danger_seen(kind: String)   # the first frame a threat appears near the hero ("flash", "sniper", "ram")

const TAG_RANGE := 18.0
const THREAT_RANGE := 26.0
const SNIPER_RANGE := 80.0

var battle: Node
var objective := Vector3.INF
var objective_flare := false   # the objective is a unit (a flare over its head instead of a smoke column)
var lock: Unit
var show_objective := true
var show_tags := true
var show_threats := true
var objective_alpha := 1.0
var _t := 0.0
var _scan := 0.0
var _tags: Array = []          # named soldiers near the hero
var _threats: Array = []       # [unit, kind, on_screen]
var _marks: Array = []         # the last soldiers of a nearby outpost
var _seen: Dictionary = {}     # threats already announced (instance id -> true)
var _blow := 0.0               # how far the "FINISH" sign is in (0..1)
var _blow_at := Vector2.INF    # ... and where
var _blow_left := 0.0
var _beaten: Unit              # the one who waits, further away
var _drawn := false            # something is on the glass
var _cam: Camera3D


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED   # for the print's grain


func _process(delta: float) -> void:
	var real := delta / maxf(Engine.time_scale, 0.05)
	_t += real
	_scan -= real
	if _scan <= 0.0:
		_scan = 0.2
		_rescan()
	_find_blow(real)
	var busy := is_instance_valid(lock) or not _tags.is_empty() or not _marks.is_empty() or not _threats.is_empty() \
			or show_objective and objective != Vector3.INF and objective_alpha > 0.01 or _blow > 0.01 or is_instance_valid(_beaten)
	if busy or _drawn:
		_drawn = busy
		queue_redraw()


func _camera() -> Camera3D:
	if battle and battle.cam and is_instance_valid(battle.cam):
		return battle.cam.cam
	return get_viewport().get_camera_3d()


func _rescan() -> void:
	_tags.clear()
	_marks.clear()
	var keep := {}
	var pl := Game.player as Unit
	if pl == null or not is_instance_valid(pl) or pl.dead or battle == null or battle.ended:
		_threats.clear()
		return
	var pp := pl.global_position
	if show_tags:
		for u in Game.units_near(pp, TAG_RANGE, Game.TEAM_REGIME):
			if u.named and not u.dead and not (u is Enemy and u.kind == Enemy.Kind.BOSS) and u.display_name != "":
				_tags.append(u)
	if show_threats and "outposts" in battle:
		for o in battle.outposts:
			if o.marked:
				for u in o.garrison:
					if is_instance_valid(u) and not u.dead:
						_marks.append(u)
	_threats.clear()
	for u in Game.units:
		if not is_instance_valid(u) or u.dead or u.team != Game.TEAM_REGIME:
			continue
		var dx: float = u.global_position.x - pp.x
		var dz: float = u.global_position.z - pp.z
		var d2 := dx * dx + dz * dz
		if d2 > SNIPER_RANGE * SNIPER_RANGE:
			continue
		var kind := ""
		if u is ArmoredCar:
			if (_num(u, "_ram_t") > 0.0 or _num(u, "_danger") > 0.0) and u.get("target") == pl \
					and d2 < THREAT_RANGE * THREAT_RANGE:
				kind = "ram"
		elif u is Enemy and u.kind == Enemy.Kind.SNIPER:
			if u.state == Unit.State.ATTACK and str(u.get("attack_name")) == "shoot" and u.get("target") == pl:
				kind = "sniper"
		elif d2 < THREAT_RANGE * THREAT_RANGE and u.state == Unit.State.ATTACK \
				and (_num(u, "_danger") > 0.0 or (u.get("unblockable") == true and _num(u, "_warn_at", -1.0) >= 0.0)) \
				and (u.get("target") == pl or d2 < 36.0):
			kind = "flash"
		if kind != "":
			_threats.append([u, kind, false])
			var id: int = u.get_instance_id()
			keep[id] = true
			if not _seen.has(id):
				danger_seen.emit(kind)
	_seen = keep


## Whether somebody beaten waits for the last blow at the hero's feet (Finisher), and where on the screen.
func _find_blow(real: float) -> void:
	var f := Finisher.current()
	var p := f.prompt() if f else {}
	var on := false
	_beaten = p.get("unit") if not p.get("near", false) else null
	if p.get("near", false):
		_cam = _camera()
		var u: Unit = p.unit
		var up := 2.0 if u.radius < 1.0 else 3.1
		if _cam and is_instance_valid(u):
			var s := _on_screen(u.visual_origin() + Vector3(0, up, 0))
			if s == Vector2.INF:
				s = size * Vector2(0.5, 0.4)
			_blow_at = s.clamp(size * Vector2(0.22, 0.24), size * Vector2(0.78, 0.7))
			_blow_left = p.left
			on = true
	_blow = move_toward(_blow, 1.0 if on else 0.0, real * (7.0 if on else 5.0))


## "[key] FINISH" on a torn red strip, large, with a ring that closes until the blow comes by itself. The word, the
## key and the closing ring say it; no colour has to.
func _draw_blow() -> void:
	var k := _blow * _blow * (3.0 - 2.0 * _blow)
	var big := 1.0 + 0.045 * sin(_t * 7.0) + 0.5 * (1.0 - k)
	draw_set_transform(_blow_at, -0.035, Vector2.ONE * big)
	var key := UiKit.key_for("attack")
	var word := "FINISH"
	var fs := UiKit.HEADLINE - 10
	var font := UiKit.display_font()
	var tw := UiKit.text_width(word, fs, font)
	var kw := UiKit.text_width(key, UiKit.M) + 14.0
	var w := kw + 16.0 + tw
	var x := -w * 0.5
	UiKit.draw_print(self, UiKit.torn(Rect2(x - 58.0, -40.0, w + 92.0, 66.0), 41), Color(UiKit.INK, 0.8 * k))
	UiKit.draw_print(self, UiKit.torn(Rect2(x - 50.0, -35.0, w + 78.0, 56.0), 17), Color(UiKit.RED, 0.96 * k))
	UiKit.key_cap(self, Vector2(x, 5.0), key, UiKit.M, Color(UiKit.CREAM, k))
	UiKit.text(self, Vector2(x + kw + 16.0, 12.0), word, fs, Color(UiKit.CREAM, k), 0, font)
	var c := Vector2(x - 28.0, -7.0)
	draw_circle(c, 13.0, Color(UiKit.INK, 0.85 * k))
	draw_arc(c, 9.0, -PI * 0.5, -PI * 0.5 + TAU * (1.0 - _blow_left), 28, Color(UiKit.CREAM, k), 5.0, true)
	draw_set_transform(Vector2.ZERO)


## The same one from further away: a sign over the head (or on the screen's edge) that says where to go.
func _draw_beaten() -> void:
	var pl := Game.player as Node3D
	if not is_instance_valid(pl):
		return
	var s := _on_screen(_beaten.visual_origin() + Vector3(0, 2.4 if _beaten.radius < 1.0 else 3.6, 0), 40.0)
	if s == Vector2.INF:
		s = _edge_point(edge_angle(_beaten.global_position), 120.0)
	var txt := "FINISH   %d m" % int(pl.global_position.distance_to(_beaten.global_position))
	var tw := UiKit.text_width(txt, UiKit.M)
	var y := 4.0 * sin(_t * 6.0)
	UiKit.draw_print(self, UiKit.torn(Rect2(s.x - tw * 0.5 - 16.0, s.y - 26.0 + y, tw + 32.0, 34.0), 23), Color(UiKit.RED, 0.92))
	UiKit.text(self, s + Vector2(-tw * 0.5, y), txt, UiKit.M, UiKit.CREAM)


## A unit's number field read by name, so a renamed field only turns a warning off instead of failing.
static func _num(u: Object, field: String, default := 0.0) -> float:
	var v = u.get(field)
	return float(v) if v is float or v is int else default


func _draw() -> void:
	_cam = _camera()
	if _cam == null or battle == null:
		return
	if is_instance_valid(lock) and not lock.dead:
		_draw_reticle()
	if show_tags:
		for u in _tags:
			if is_instance_valid(u) and not u.dead and u != lock:
				_draw_tag(u)
	if show_threats:
		for u in _marks:
			if is_instance_valid(u) and not u.dead and u != lock:
				_draw_mark(u)
	if show_objective and objective != Vector3.INF and objective_alpha > 0.01:
		_draw_objective()
	if show_threats:
		for th in _threats:
			var u = th[0]
			if is_instance_valid(u) and not u.dead:
				_draw_threat(u, th[1])
	if _blow > 0.01 and _blow_at != Vector2.INF:
		_draw_blow()
	elif is_instance_valid(_beaten) and not _beaten.dead:
		_draw_beaten()


# --- helpers ----------------------------------------------------------------------------------------------------

## Screen position of a world point, or Vector2.INF when it is behind the camera or off the screen.
func _on_screen(p: Vector3, margin := 0.0) -> Vector2:
	if _cam.is_position_behind(p):
		return Vector2.INF
	var s := get_global_transform_with_canvas().affine_inverse() * _cam.unproject_position(p)
	if not s.is_finite() or s.x < margin or s.y < margin or s.x > size.x - margin or s.y > size.y - margin:
		return Vector2.INF
	return s


## Where a world point lies round the hero, seen from above with the camera's heading up: the angle for an
## edge marker (0 = right, -PI/2 = ahead / screen top, PI/2 = behind / screen bottom).
func edge_angle(p: Vector3) -> float:
	if _cam == null:
		_cam = _camera()
	if _cam == null:
		return -PI * 0.5
	var local := _cam.global_transform.basis.inverse() * (p - _cam.global_position)
	return atan2(local.z, local.x)


## A point on the inset ellipse round the screen's centre at `ang`.
func _edge_point(ang: float, inset := 90.0) -> Vector2:
	var c := size * 0.5
	return c + Vector2(cos(ang) * (c.x - inset), sin(ang) * (c.y - inset * 0.9))


func _diamond(c: Vector2, k: float, fill: Color, rim: Color) -> void:
	var dm := PackedVector2Array([c + Vector2(0, -k), c + Vector2(k * 0.72, 0), c + Vector2(0, k), c + Vector2(-k * 0.72, 0)])
	draw_colored_polygon(dm, fill)
	draw_polyline(dm + PackedVector2Array([dm[0]]), rim, 2.5)


# --- the pieces --------------------------------------------------------------------------------------------------

func _draw_objective() -> void:
	var pl := Game.player as Node3D
	if pl == null or not is_instance_valid(pl):
		return
	var d := pl.global_position.distance_to(objective)
	var a := objective_alpha
	var lift := 3.2 if objective_flare else 5.0
	var s := _on_screen(objective + Vector3(0, lift, 0), 40.0)
	var txt := "%d m" % int(d)
	if s != Vector2.INF:
		a *= clampf((d - 12.0) / 10.0, 0.0, 1.0)   # close by, the target speaks for itself
		if a < 0.01:
			return
		var k := 11.0 + 1.5 * sin(_t * 4.0)
		_diamond(s, k, Color(UiKit.RED, 0.85 * a), Color(UiKit.CREAM, a))
		var tw := UiKit.text_width(txt, UiKit.S)
		UiKit.text(self, s + Vector2(-tw * 0.5, k + 20), txt, UiKit.S, Color(UiKit.CREAM, a), 4)
		return
	var ang := edge_angle(objective)
	var e := _edge_point(ang, 70.0)
	var dir := Vector2.from_angle(ang)
	var k := 13.0
	_diamond(e, k, Color(UiKit.RED, 0.9 * a), Color(UiKit.CREAM, a))
	var tip := e + dir * (k + 10.0)
	var r := Vector2(-dir.y, dir.x)
	draw_colored_polygon(PackedVector2Array([tip + dir * 8.0, tip + r * 6.0, tip - r * 6.0]), Color(UiKit.RED, a))
	var tw := UiKit.text_width(txt, UiKit.S)
	UiKit.text(self, e - dir * 26.0 + Vector2(-tw * 0.5, 6), txt, UiKit.S, Color(UiKit.CREAM, a), 4)


func _draw_tag(u: Unit) -> void:
	var pl := Game.player as Node3D
	var d := pl.global_position.distance_to(u.global_position) if is_instance_valid(pl) else 0.0
	var s := _on_screen(u.visual_origin() + Vector3(0, 2.35 * (u.model.scale.y if u.model else 1.0), 0), 10.0)
	if s == Vector2.INF:
		return
	var a := clampf((TAG_RANGE - d) / 4.0, 0.0, 1.0)
	var n := u.display_name.to_upper()
	var tw := UiKit.text_width(n, UiKit.S)
	UiKit.text(self, s + Vector2(-tw * 0.5, 0), n, UiKit.S, Color(UiKit.CREAM, a), 4)
	if u is Enemy:
		UiKit.stripes(self, s + Vector2(tw * 0.5 + 7.0, -6.0), (u as Enemy).stripes(), Color(UiKit.GOLD, a))
	var bw := 64.0
	var br := Rect2(s + Vector2(-bw * 0.5, 6), Vector2(bw, 5))
	draw_rect(br.grow(1.0), Color(UiKit.INK, 0.85 * a))
	draw_rect(Rect2(br.position, Vector2(bw * clampf(u.hp / u.max_hp, 0.0, 1.0), 5)), Color(UiKit.RED_BRIGHT, a))


## One of the last soldiers of an outpost: a red pointer over his head, or a small arrow on the screen's
## edge when he is out of view.
func _draw_mark(u: Unit) -> void:
	var pl := Game.player as Node3D
	var d := pl.global_position.distance_to(u.global_position) if is_instance_valid(pl) else 0.0
	var top := u.visual_origin() + Vector3(0, 2.3 * (u.model.scale.y if u.model else 1.0), 0)
	var s := _on_screen(top, 8.0)
	if s != Vector2.INF:
		var k := clampf(16.0 - d * 0.12, 10.0, 16.0)
		var c := s + Vector2(0, -k - 4.0 - 3.0 * absf(sin(_t * 3.5 + u.get_instance_id())))
		var tri := PackedVector2Array([c + Vector2(-k * 0.8, -k), c + Vector2(k * 0.8, -k), c + Vector2(0, 0)])
		draw_colored_polygon(tri, UiKit.RED_BRIGHT)
		draw_polyline(tri + PackedVector2Array([tri[0]]), UiKit.INK, 2.5)
		return
	var ang := edge_angle(u.global_position)
	var dir := Vector2.from_angle(ang)
	var r := Vector2(-dir.y, dir.x)
	var e := _edge_point(ang, 105.0)   # inside the KO counter and the minimap
	var tri := PackedVector2Array([e + dir * 12.0, e - dir * 6.0 + r * 9.0, e - dir * 6.0 - r * 9.0])
	draw_colored_polygon(tri, Color(UiKit.RED_BRIGHT, 0.9))
	draw_polyline(tri + PackedVector2Array([tri[0]]), Color(UiKit.INK, 0.9), 2.0)


func _draw_reticle() -> void:
	var wp := lock.visual_origin() + Vector3(0, 1.1 if lock.radius < 1.0 else 1.6, 0)
	if _cam.is_position_behind(wp):
		return
	var c := get_global_transform_with_canvas().affine_inverse() * _cam.unproject_position(wp)
	if not c.is_finite() or not Rect2(Vector2.ZERO, size).grow(200.0).has_point(c):
		return                     # (right beside the camera the point flies off to infinity)
	var r := 34.0 + sin(_t * 6.0) * 3.0
	if lock.radius > 1.0:
		r *= 2.2
	var rot := _t * 1.2
	for i in 4:
		var ang := rot + i * PI * 0.5
		var d := Vector2(cos(ang), sin(ang))
		var n := Vector2(-d.y, d.x)
		var corner := c + (d + n).normalized() * r
		draw_line(corner, corner - d * 13.0, Color(UiKit.INK, 0.8), 6.0)
		draw_line(corner, corner - n * 13.0, Color(UiKit.INK, 0.8), 6.0)
		draw_line(corner, corner - d * 12.0, UiKit.GOLD, 3.0)
		draw_line(corner, corner - n * 12.0, UiKit.GOLD, 3.0)
	_diamond(c, 7.0, UiKit.RED_BRIGHT, UiKit.INK)


func _draw_threat(u: Unit, kind: String) -> void:
	var head := u.global_position + Vector3(0, 1.6, 0)
	if _on_screen(head, 60.0) != Vector2.INF:
		return   # in plain view: the unit's own red glow (or laser) says it all
	var ang := edge_angle(u.global_position)
	var dir := Vector2.from_angle(ang)
	var r := Vector2(-dir.y, dir.x)
	var e := _edge_point(ang, 120.0)
	var pulse := 0.6 + 0.4 * sin(_t * 16.0)
	var dc := Settings.danger_color()   # red, or the colour-blind mode's warning colour
	# a heavy red chevron pointing at the threat
	for j in 2:
		var o := e + dir * (j * 14.0 + 6.0 * pulse)
		var pts := PackedVector2Array([o + dir * 16.0, o - dir * 2.0 + r * 22.0, o - dir * 10.0 + r * 22.0,
			o + dir * 6.0, o - dir * 10.0 - r * 22.0, o - dir * 2.0 - r * 22.0])
		draw_colored_polygon(pts, Color(UiKit.INK, 0.7))
		var inner := PackedVector2Array()
		for p in pts:
			inner.append(o + (p - o) * 0.82)
		draw_colored_polygon(inner, Color(dc, 0.55 + 0.45 * pulse))
	var ic := e - dir * 30.0
	draw_circle(ic, 17.0, Color(UiKit.INK, 0.85))
	draw_arc(ic, 17.0, 0, TAU, 24, dc, 2.5)
	match kind:
		"sniper":
			draw_arc(ic, 9.0, 0, TAU, 20, UiKit.CREAM, 2.0)
			for k in 4:
				var v := Vector2.from_angle(k * PI * 0.5)
				draw_line(ic + v * 5.0, ic + v * 13.0, UiKit.CREAM, 2.0)
			draw_circle(ic, 2.0, dc)
		"ram":
			draw_rect(Rect2(ic + Vector2(-10, -5), Vector2(20, 9)), UiKit.CREAM)
			draw_rect(Rect2(ic + Vector2(-5, -9), Vector2(9, 5)), UiKit.CREAM)
			draw_circle(ic + Vector2(-6, 5), 3.0, dc)
			draw_circle(ic + Vector2(6, 5), 3.0, dc)
		_:
			UiKit.text(self, ic + Vector2(-4, 9), "!", UiKit.M, UiKit.CREAM)
