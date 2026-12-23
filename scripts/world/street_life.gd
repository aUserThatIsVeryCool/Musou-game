class_name StreetLife
extends Node3D
## What makes the streets look lived in: avenues of trees and hedges, parked cars, handcarts and bins along the walls, café
## tables in front of the shops, telegraph poles, the tram's overhead line, washing between the houses, pigeons, and the big
## set pieces of a stage. Each stage lists its own in Level.life; this script finds the exact spots and leaves out every one
## that would be in the way: things need open ground around them, keep clear of the watchtowers and of the flags of the
## outposts, and never stand at the mouth of a side street. It has its own random numbers, so the layout of the city does
## not depend on it.
##
##  "pieces": [[model, position, yaw, exact (false)], ...]   set down there, or on the nearest free spot
##  "tram":   [[from, to, mast's distance (+-) from the track, gap, both sides?], ...]    masts and the wire over a track
##  "wires":  [[from, to, gap], ...]                         telegraph poles and their wires
##  "rows":   [[from, to, [plants], gap, size (1)], ...]     trees in a line
##  "spots":  [[plant, position, size (1)], ...]             single trees
##  "hedges": [[from, to, pieces, gap, model ("hedge")], ...]   runs of 4 m pieces with gaps to pass through
##  "cars":   [[from, to, chance, [models]], ...]            along the kerb, heading along the line
##  "walls":  [[Rect2, count, [models]], ...]                against the walls of the houses inside an area
##  "cafes":  how many shops have tables outside
##  "scaffolds": how many house fronts are being repaired
##  "bushes": [[Rect2, count, [plants]], ...]                close to walls and heaps inside an area
##  "laundry": how many washing lines hang between the houses
##  "flocks": [[Rect2, count], ...]                          pigeons on the ground

const CROWN := {"tree": 2.9, "tree_b": 4.0, "tree_c": 1.7, "poplar": 1.4, "tree_yellow": 2.8, "tree_dead": 2.8, "pine_a": 2.6, "pine_b": 2.9}
const CARS := ["car_black", "car_black", "car_green", "car_red"]
## Seen from how far (m); the rest of the models: always.
const REACH := {"bicycle": 65.0, "bins": 75.0, "post_box": 75.0, "street_pump": 80.0, "cafe_table": 70.0, "coal_sacks": 80.0, "handcart": 90.0,
	"crate_stack": 110.0, "planter": 90.0, "iron_fence": 120.0, "car_black": 150.0, "car_green": 150.0, "car_red": 150.0,
	"laundry_a": 110.0, "laundry_b": 110.0, "laundry_c": 110.0}

## A wire as thin as it is, but never thinner than a pixel: far away it fades instead of flickering.
const WIRE := """
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform;
uniform vec3 ink = vec3(0.016, 0.016, 0.018);
varying float cover;
void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	w += vec3(sin(TIME * 1.1 + w.x * 0.21 + w.z * 0.17), 0.0, cos(TIME * 0.9 + w.x * 0.17)) * 0.05 * COLOR.r;    // slack wires swing
	vec3 at = (VIEW_MATRIX * vec4(w, 1.0)).xyz;
	vec3 side = normalize(cross(mat3(VIEW_MATRIX) * NORMAL, at));
	float px = max(-at.z, 0.05) * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	float wide = max(UV.y, px * 0.75);
	cover = clamp(UV.y / wide, 0.0, 1.0);
	VERTEX = at + side * UV.x * wide * 1.35;
}
void fragment() {
	ALBEDO = ink;
	ALPHA = cover * (1.0 - smoothstep(0.55, 1.0, abs(UV.x)));
}
"""

## Washing on a line at y = 0: the lower, the more it swings.
const WASH := """
shader_type spatial;
render_mode cull_disabled;
uniform sampler2D palette : source_color, filter_nearest, repeat_disable;
global uniform vec4 char_rim;        // a: how wet it is (rain)
varying vec3 at;
varying vec3 along;
void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	at = vec3(VERTEX.xy, fract(w.x * 0.37 + w.z * 0.73) * 40.0);
	along = (MODELVIEW_MATRIX * vec4(1.0, 0.0, 0.0, 0.0)).xyz;
	float hang = clamp(-VERTEX.y / 1.3, 0.0, 1.0);
	float gust = (0.55 + 0.45 * sin(TIME * 0.43 + w.x * 0.045 + w.z * 0.03)) * (1.0 - 0.6 * char_rim.a);
	float t = TIME * 1.7 + (w.x + w.z) * 0.9;
	VERTEX.z += (sin(t) * 0.24 + 0.1 + sin(t * 2.7 - VERTEX.y * 4.0) * 0.06) * hang * hang * gust;
	VERTEX.y += (0.5 + 0.5 * sin(t)) * 0.07 * hang * gust;
}
void fragment() {
	// folds that fall from the pegs, creases of the mangle, a weave that only shows close by
	float hang = clamp(-at.y / 1.3, 0.0, 1.0);
	float x = at.x + at.z;
	float s = cos(x * 9.0 + 1.7 * sin(x * 1.9 + at.y * 1.6)) * (0.32 - 0.14 * hang) + cos(x * 21.0 - at.y * 2.6 + 2.0 * sin(x * 3.1)) * 0.1
			+ cos(x * 4.3 + at.y * 4.1) * 0.2;
	NORMAL = normalize(NORMAL - normalize(along) * s * (FRONT_FACING ? 1.0 : -1.0));
	vec3 c = texture(palette, UV).rgb;
	c = mix(vec3(dot(c, vec3(0.3, 0.55, 0.15))), c, 0.72) * (0.8 - 0.14 * s);
	float crease = min(abs(fract(at.y * 2.2) - 0.5), abs(fract(x * 1.9) - 0.5));
	c *= 0.93 + 0.07 * smoothstep(0.0, 0.05, crease);
	ALBEDO = c * (1.0 - 0.35 * char_rim.a);
	BACKLIGHT = ALBEDO * 0.45;
	ROUGHNESS = 0.92;
	SPECULAR = 0.12;
}
"""

static var _mats := {}

var level: Level
var rng := RandomNumberGenerator.new()
var set_down := 0
var _wires: Array = []      # [from, to, sag, radius]


func build(lv: Level, life: Dictionary) -> void:
	level = lv
	var t0 := Time.get_ticks_msec()
	rng.seed = int(lv.bounds.size.x * 7.0 + lv.bounds.size.y * 11.0) + 1871
	for p in life.get("pieces", []):
		_piece(p[0], p[1], p[2], p.size() > 3 and p[3])
	for t in life.get("tram", []):
		_tram(t[0], t[1], t[2], t[3], t[4])
	for w in life.get("wires", []):
		_poles(w[0], w[1], w[2])
	for r in life.get("rows", []):
		_row(r[0], r[1], r[2], r[3], r[4] if r.size() > 4 else 1.0)
	for s in life.get("spots", []):
		_tree(s[0], s[1], s[2] if s.size() > 2 else 1.0, [])
	for h in life.get("hedges", []):
		_hedge(h[0], h[1], h[2], h[3], h[4] if h.size() > 4 else "hedge")
	_scaffolds(life.get("scaffolds", 0))
	_cafes(life.get("cafes", 0))
	for c in life.get("cars", []):
		_cars(c[0], c[1], c[2], c[3] if c.size() > 3 else CARS)
	for w in life.get("walls", []):
		_along_walls(w[0], w[1], w[2])
	for b in life.get("bushes", []):
		_bushes(b[0], b[1], b[2])
	_laundry(life.get("laundry", 0))
	_draw_wires()
	if not life.get("flocks", []).is_empty():
		var birds := Birds.new()
		birds.name = "Birds"
		add_child(birds)
		birds.build(level, life.flocks, rng.randi())
	print("StreetLife: %d things set down in %d ms" % [set_down, Time.get_ticks_msec() - t0])


# --- where there is room ------------------------------------------------------------------------------------

## Open ground (for walking too) all round a point, away from the watchtowers and the flags.
func _open(p: Vector3, r: float) -> bool:
	if not level.bounds.grow(-1.0).has_point(Vector2(p.x, p.z)):
		return false
	var c0 := level.world_to_cell(p - Vector3(r, 0, r))
	var c1 := level.world_to_cell(p + Vector3(r, 0, r))
	for x in range(c0.x, c1.x + 1):
		for y in range(c0.y, c1.y + 1):
			if level._solid(Vector2i(x, y)):
				return false
	return not _reserved(p, r)


func _reserved(p: Vector3, r: float) -> bool:
	var at := Vector2(p.x, p.z)
	for k in level.keep_open:
		if (k as Rect2).grow(r * 0.5).has_point(at):
			return true
	for t in level._tower_rects:
		if (t as Rect2).grow(1.0 + r).has_point(at):
			return true
	for k in level.keep_clear:
		if Vector2(k[0].x, k[0].z).distance_to(at) < float(k[1]) + r:
			return true
	return false


## The ground a model covers, in its own axes.
static func _footprint(n: String) -> Rect2:
	var out := Rect2()
	if AssetMeta.PROPS.has(n):
		for bx in AssetMeta.PROPS[n]["boxes"]:
			var r := Rect2(bx.c[0] - bx.s[0] * 0.5, bx.c[2] - bx.s[2] * 0.5, bx.s[0], bx.s[2])
			out = r if out.size == Vector2.ZERO else out.merge(r)
	return out if out.size != Vector2.ZERO else Rect2(-0.4, -0.4, 0.8, 0.8)


## Whether a model fits there with `pad` metres of open ground round it. `wall`: its back (-z) may touch something.
func _fits(n: String, p: Vector3, yaw: float, pad := 0.5, wall := false) -> bool:
	var f := _footprint(n)
	var b := Basis(Vector3.UP, deg_to_rad(yaw))
	var z0 := f.position.y + (0.6 if wall else -pad)
	var nx := maxi(2, ceili((f.size.x + pad * 2.0) / 0.8))
	var nz := maxi(2, ceili((f.end.y + pad - z0) / 0.8))
	for i in nx + 1:
		for j in nz + 1:
			var q := p + b * Vector3(lerpf(f.position.x - pad, f.end.x + pad, float(i) / nx), 0, lerpf(z0, f.end.y + pad, float(j) / nz))
			if not level.bounds.grow(-0.5).has_point(Vector2(q.x, q.z)) or level._solid(level.world_to_cell(q)):
				return false
	return not _reserved(p, maxf(f.size.x, f.size.y) * 0.5)


## Whether the model would close a narrow way: the open cells round it must stay connected without going a long way round.
func _blocks_way(n: String, p: Vector3, yaw: float) -> bool:
	if not AssetMeta.PROPS.has(n):
		return false
	var c := level.world_to_cell(p)
	var back := Basis(Vector3.UP, -deg_to_rad(yaw))
	var f := _footprint(n).grow(Level.AGENT_PAD)
	var before := {}
	var after := {}
	for x in range(c.x - 5, c.x + 6):
		for y in range(c.y - 5, c.y + 6):
			var cell := Vector2i(x, y)
			if level._solid(cell):
				continue
			before[cell] = true
			var q := back * (level.cell_to_world(cell) - p)
			if not f.has_point(Vector2(q.x, q.z)):
				after[cell] = true
	return _parts(after) > _parts(before)


## Into how many separate pieces a set of cells falls.
static func _parts(cells: Dictionary) -> int:
	var seen := {}
	var n := 0
	for start in cells:
		if seen.has(start):
			continue
		n += 1
		seen[start] = true
		var todo: Array = [start]
		while not todo.is_empty():
			var c: Vector2i = todo.pop_back()
			for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
				if cells.has(c + d) and not seen.has(c + d):
					seen[c + d] = true
					todo.append(c + d)
	return n


## Not in the mouth of a street that crosses the one it stands in.
func _clear_of_crossings(p: Vector3, own: Array, by: float) -> bool:
	for s in level.streets:
		if not s in own and (s as Rect2).grow(by).has_point(Vector2(p.x, p.z)):
			return false
	return true


func _streets_along(a: Vector3, b: Vector3) -> Array:
	return level.streets.filter(func(s): return (s as Rect2).grow(0.5).has_point(Vector2(a.x, a.z)) and (s as Rect2).grow(0.5).has_point(Vector2(b.x, b.z)))


## A model at (or, if something is in the way, near) a chosen place. `exact`: there and nowhere else, whatever is round it.
func _piece(n: String, p: Vector3, yaw: float, exact: bool) -> void:
	if exact:
		_put(n, p, yaw)
		return
	for ring in 7:
		for k in maxi(1, ring * 6):
			var q := p + Vector3(0, 0, ring * 0.9).rotated(Vector3.UP, TAU * k / maxi(1, ring * 6))
			if _fits(n, q, yaw, 0.4) and not _blocks_way(n, q, yaw):
				_put(n, q, yaw)
				return
	push_warning("StreetLife: no room for %s at %s" % [n, p])


func _put(n: String, p: Vector3, yaw: float, collide := true) -> Node3D:
	var i := level.place(n, p, yaw, collide)
	var reach: float = REACH.get(n, 0.0)
	if reach > 0.0:
		reach *= [0.6, 0.85, 1.0][clampi(Settings.quality, 0, 2)]
		for mi in i.find_children("*", "GeometryInstance3D", true, false):
			(mi as GeometryInstance3D).visibility_range_end = reach
	if n == "planter":
		var b := level.scene("bush_b").instantiate() as Node3D
		level.surface_detail(b, "bush_b")
		Plants.dress(b, "bush_b")
		i.add_child(b)
		b.position.y = 0.5
		b.scale = Vector3.ONE * 0.8
	set_down += 1
	return i


# --- trees and hedges ---------------------------------------------------------------------------------------

func _row(a: Vector3, b: Vector3, kinds: Array, gap: float, size: float) -> void:
	var along := (b - a).normalized()
	var own := _streets_along(a, b)     # the streets the row runs along; every other one it meets is a crossing
	var n := int(a.distance_to(b) / gap)
	for i in n + 1:
		var p := a + along * gap * i
		p += Vector3(rng.randf_range(-0.25, 0.25), 0, rng.randf_range(-0.25, 0.25))
		if not _tree(kinds[rng.randi() % kinds.size()], p, size, own):
			_tree(kinds[0], p + along * 2.5, size, own)


func _tree(kind: String, p: Vector3, size: float, own: Array) -> bool:
	if not _open(p, 1.2) or not own.is_empty() and not _clear_of_crossings(p, own, 3.0):
		return false
	var at := Vector2(p.x, p.z)
	var s := size * rng.randf_range(0.88, 1.12)
	for f in level._footprints:      # the crown may touch a wall, not grow through it
		if (f as Rect2).grow(float(CROWN.get(kind, 2.0)) * s * 0.55).has_point(at):
			return false
	var t := level.place(kind, p, rng.randf() * 360.0)
	t.scale = Vector3.ONE * s
	set_down += 1
	return true


func _hedge(a: Vector3, b: Vector3, pieces: int, gap: float, kind: String) -> void:
	var along := (b - a).normalized()
	var turn := rad_to_deg(atan2(-along.z, along.x))
	var d := 0.0
	var k := 0
	while d + 4.0 <= a.distance_to(b):
		var p := a + along * (d + 2.0)
		if _open(p - along * 1.4, 0.8) and _open(p + along * 1.4, 0.8) and not _blocks_way(kind, p, turn):
			_put(kind, p, turn)
		d += 4.0
		k += 1
		if k % pieces == 0:
			d += gap


## Bushes stand where nobody walks: close to a wall, a fence or a heap, half against it.
func _bushes(area: Rect2, count: int, kinds: Array) -> void:
	var done := 0
	for i in count * 30:
		if done >= count:
			return
		var p := Vector3(rng.randf_range(area.position.x, area.end.x), 0, rng.randf_range(area.position.y, area.end.y))
		if not level.is_open(p) or not level.bounds.grow(-1.5).has_point(Vector2(p.x, p.z)):
			continue
		var c := level.world_to_cell(p)
		var walls := 0
		for o in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			if level._solid(c + o):
				walls += 1
		if walls == 0 or not _clear_of_crossings(p, [], -1.5) or _reserved(p, 0.0):
			continue
		var b := level.place(kinds[rng.randi() % kinds.size()], p, rng.randf() * 360.0, false)
		b.scale = Vector3.ONE * rng.randf_range(0.65, 1.1)
		done += 1
		set_down += 1


# --- vehicles, café tables, what leans against the walls ----------------------------------------------------

func _cars(a: Vector3, b: Vector3, chance: float, models: Array) -> void:
	var along := (b - a).normalized()
	var yaw := rad_to_deg(atan2(along.x, along.z))
	var own := _streets_along(a, b)
	var d := rng.randf_range(0.0, 6.0)
	while d < a.distance_to(b):
		var n: String = models[rng.randi() % models.size()]
		var p := a + along * d
		if rng.randf() < chance and _clear_of_crossings(p, own, 3.5) and _fits(n, p, yaw, 0.7) and not _blocks_way(n, p, yaw):
			_put(n, p, yaw + (180.0 if rng.randf() < 0.2 else 0.0) + rng.randf_range(-2.5, 2.5))
			d += 2.0
		d += rng.randf_range(5.5, 9.0)


## Tables in front of shop windows.
func _cafes(count: int) -> void:
	var shops := level.buildings.filter(func(b): return b.name == "bld_shop")
	_shuffle(shops)
	for b in shops:
		if count <= 0:
			return
		var basis_ := Basis(Vector3.UP, deg_to_rad(b.rot))
		var some := false
		for x in [-2.9, 2.6]:
			var p: Vector3 = b.pos + basis_ * Vector3(x, 0, b.size.y * 0.5 + 2.3)
			if _fits("cafe_table", p, b.rot, 0.6) and not _blocks_way("cafe_table", p, b.rot):
				_put("cafe_table", p, float(b.rot) + rng.randf_range(-30, 30))
				some = true
		if some:
			count -= 1


## The walls of the houses with room in front of them: [foot of the wall, out of the wall (yaw), length].
func _walls(area: Rect2) -> Array:
	var out: Array = []
	for b in level.buildings:
		if not area.has_point(Vector2(b.pos.x, b.pos.z)):
			continue
		var basis_ := Basis(Vector3.UP, deg_to_rad(b.rot))
		for s in [[Vector3(1, 0, 0), b.size.x, b.size.y, 90.0], [Vector3(-1, 0, 0), b.size.x, b.size.y, -90.0],
				[Vector3(0, 0, -1), b.size.y, b.size.x, 180.0], [Vector3(0, 0, 1), b.size.y, b.size.x, 0.0]]:
			out.append([b.pos + basis_ * (s[0] * float(s[1]) * 0.5), float(b.rot) + float(s[3]), float(s[2]), s[3] == 0.0])
	return out


func _along_walls(area: Rect2, count: int, models: Array) -> void:
	var walls := _walls(area)
	if walls.is_empty():
		return
	var used: Array = []
	for i in count * 14:
		if count <= 0:
			return
		var w: Array = walls[rng.randi() % walls.size()]
		var n: String = models[rng.randi() % models.size()]
		var f := _footprint(n)
		var side := Basis(Vector3.UP, deg_to_rad(w[1]))
		var half: float = float(w[2]) * 0.5 - 0.6
		var x := rng.randf_range(-half, half)
		if w[3]:                       # the front of a house: only at its corners, the doors stay free
			x = signf(x) * (half - rng.randf_range(0.0, 0.8))
		var turn := 90.0 if n == "bicycle" and rng.randf() < 0.5 else 0.0
		var p: Vector3 = w[0] + side * Vector3(x, 0, -f.position.y + 0.12)
		var yaw: float = w[1]
		if n == "bicycle":               # leans against the wall with its left side
			p = w[0] + side * Vector3(x, 0, 0.42)
			yaw += -90.0 if turn == 0.0 else -90.0 + 180.0
			if turn > 0.0:
				continue
		if used.any(func(u): return u.distance_to(p) < 5.0) or _reserved(p, 1.5):
			continue
		if not _clear_of_crossings(p, _streets_along(p, p), 2.0):
			continue
		var in_front := p + side * Vector3(0, 0, f.size.y + 1.2)        # people still get past
		if not level.is_open(in_front) or not level.is_open(in_front + side * Vector3(0, 0, 1.6)):
			continue
		if not _wall_room(p, side, f) or n != "bicycle" and _blocks_way(n, p, yaw):
			continue
		_put(n, p, yaw + (0.0 if n == "bicycle" else rng.randf_range(-6, 6)), n != "bicycle")
		used.append(p)
		count -= 1


## Nothing solid but the wall itself where the model will stand (the cells along a wall count as solid: look at the things).
func _wall_room(p: Vector3, side: Basis, f: Rect2) -> bool:
	for c in level.props_root.get_children():
		if c is Node3D and (c as Node3D).position.distance_squared_to(p) < 9.0:
			return false
	for x in [f.position.x, f.end.x]:
		for z in [f.position.y + 0.3, f.end.y]:
			var q := p + side * Vector3(x, 0, z)
			for r in level._footprints:
				if (r as Rect2).has_point(Vector2(q.x, q.z)):
					return false
	return true


## Scaffolding in front of a few houses, far from each other.
func _scaffolds(count: int) -> void:
	var fronts := level.buildings.filter(func(b): return String(b.name).begins_with("bld_block") or b.name == "bld_house_b")
	_shuffle(fronts)
	var used: Array = []
	for b in fronts:
		if count <= 0:
			return
		var side := Basis(Vector3.UP, deg_to_rad(b.rot))
		var p: Vector3 = b.pos + side * Vector3(0, 0, b.size.y * 0.5 + 0.25)
		if used.any(func(u): return u.distance_to(p) < 45.0) or _reserved(p, 5.0):
			continue
		var free := true
		for x in [-3.4, -1.7, 0.0, 1.7, 3.4]:
			for z in [1.9, 3.6, 5.2]:
				free = free and level.is_open(p + side * Vector3(x, 0, z))
		if free and _wall_room(p + side * Vector3(0, 0, 0.6), side, Rect2(-3.2, 0.2, 6.4, 1.2)):
			_put("scaffold", p, b.rot)
			used.append(p)
			count -= 1


func _shuffle(a: Array) -> void:
	for i in range(a.size() - 1, 0, -1):
		var j := rng.randi() % (i + 1)
		var t = a[i]
		a[i] = a[j]
		a[j] = t


# --- wires and washing --------------------------------------------------------------------------------------

func _poles(a: Vector3, b: Vector3, gap: float) -> void:
	var along := (b - a).normalized()
	var yaw := rad_to_deg(atan2(along.x, along.z))
	var side := Basis(Vector3.UP, deg_to_rad(yaw))
	var n := maxi(1, roundi(a.distance_to(b) / gap))
	var last := Vector3.INF
	for i in n + 1:
		var p := a.lerp(b, float(i) / n)
		var stand := false
		for off in [0.0, 1.6, -1.6, 3.2, -3.2]:
			if _open(p + along * off, 0.3):
				p += along * off
				stand = true
				break
		if not stand:
			last = Vector3.INF          # no room: the line ends here and starts again
			continue
		_put("wire_pole", p, yaw)
		if last != Vector3.INF:
			for y in [7.07, 6.47]:
				for x in [-0.72, -0.32, 0.32, 0.72]:
					_wires.append([last + side * Vector3(x, y, 0.13), p + side * Vector3(x, y, 0.13), last.distance_to(p) * rng.randf_range(0.026, 0.034), 0.011])
		last = p


## Masts beside a tram track, and the contact wire over it.
func _tram(a: Vector3, b: Vector3, off: float, gap: float, both: bool) -> void:
	var along := (b - a).normalized()
	var right := Vector3(-along.z, 0, along.x)        # to the right of the way from a to b
	var n := maxi(1, roundi(a.distance_to(b) / gap))
	var arm := -right * signf(off)
	var yaw := rad_to_deg(atan2(-arm.z, arm.x))
	var held: Array = []
	for i in n + 1:
		var p := a.lerp(b, float(i) / n) + right * off
		for o in [0.0, 2.0, -2.0, 4.0, -4.0]:
			if _open(p + along * o, 0.3):
				p += along * o
				_put("tram_mast_2" if both else "tram_mast", p, yaw)
				held.append(p)
				break
	for i in held.size() - 1:
		for s in ([1.0, -1.0] if both else [1.0]):
			var p0: Vector3 = held[i] + arm * 3.4 * s
			var p1: Vector3 = held[i + 1] + arm * 3.4 * s
			_wires.append([p0 + Vector3.UP * 5.35, p1 + Vector3.UP * 5.35, 0.12, 0.012])
			_wires.append([p0 + Vector3.UP * 5.78, p1 + Vector3.UP * 5.78, 0.36, 0.01])
			var l := p0.distance_to(p1)
			for k in range(1, int(l / 6.0)):               # droppers
				var t := k / float(int(l / 6.0))
				var q := p0.lerp(p1, t)
				var u := 1.0 - pow(2.0 * t - 1.0, 2.0)
				_wires.append([q + Vector3.UP * (5.35 - 0.12 * u), q + Vector3.UP * (5.78 - 0.36 * u), 0.0, 0.006])


## Lines between two houses that face each other across a gap.
func _laundry(count: int) -> void:
	var gaps: Array = []
	for b in level.buildings:
		if not String(b.name).begins_with("bld_") or b.name == "bld_shop":
			continue
		var side := Basis(Vector3.UP, deg_to_rad(b.rot))
		for d in [Vector3(1, 0, 0), Vector3(0, 0, -1)]:
			var out: Vector3 = side * d
			var across: Vector3 = side * Vector3(-d.z, 0, d.x)
			var deep: float = (b.size.y if d.x != 0.0 else b.size.x) * 0.5
			for t in [-0.45, 0.45]:
				var foot: Vector3 = b.pos + out * (float(b.size.x if d.x != 0.0 else b.size.y) * 0.5) + across * deep * t
				var l := _wall_beyond(foot, out, 13.0)
				if l[0] > 5.0 and l[1] > 6.0:
					gaps.append([foot, foot + out * l[0], minf(b.h, l[1])])
	_shuffle(gaps)
	var used: Array = []
	for g in gaps:
		if used.size() >= count:
			return
		var mid: Vector3 = (g[0] + g[1]) * 0.5
		if used.any(func(u): return u.distance_to(mid) < 9.0) or _reserved(mid, 1.0):
			continue
		var y := minf(float(g[2]) - 1.6, rng.randf_range(4.7, 6.4))
		var along: Vector3 = (g[1] - g[0]).normalized()
		var l: float = g[0].distance_to(g[1])
		var n: String = ["laundry_a", "laundry_b", "laundry_c"][rng.randi() % 3]
		var line := _put(n, mid + Vector3.UP * (y - 0.32), rad_to_deg(atan2(-along.z, along.x)), false)
		line.scale.x = minf(1.0, (l - 0.5) / 6.0)
		_dress_washing(line)
		_wires.append([g[0] + Vector3.UP * y, g[1] + Vector3.UP * y, 0.36, 0.008])
		used.append(mid)


## How far it is to the next house in that direction, and how high that house is.
func _wall_beyond(p: Vector3, out: Vector3, most: float) -> Array:
	var d := 0.5
	while d < most:
		var q := p + out * d
		for b in level.buildings:
			var local: Vector3 = Basis(Vector3.UP, -deg_to_rad(b.rot)) * (q - b.pos)
			if absf(local.x) < b.size.x * 0.5 and absf(local.z) < b.size.y * 0.5:
				return [d, b.h]
		d += 0.25
	return [0.0, 0.0]


static func _dress_washing(inst: Node3D) -> void:
	for c in inst.find_children("*", "MeshInstance3D", true, false):
		var mi := c as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var src := mi.mesh.surface_get_material(i)
			if src and src.resource_name == "wash":
				if not _mats.has("wash"):
					var sh := Shader.new()
					sh.code = WASH
					CharShading._globals()
					var m := ShaderMaterial.new()
					m.shader = sh
					m.set_shader_parameter("palette", src.albedo_texture if src is StandardMaterial3D else (src as ShaderMaterial).get_shader_parameter("palette"))
					_mats["wash"] = m
				mi.set_surface_override_material(i, _mats["wash"])


func _draw_wires() -> void:
	if _wires.is_empty():
		return
	if not _mats.has("wire"):
		var sh := Shader.new()
		sh.code = WIRE
		var m := ShaderMaterial.new()
		m.shader = sh
		_mats["wire"] = m
	var squares := {}
	for w in _wires:
		var mid: Vector3 = (w[0] + w[1]) * 0.5
		var key := Vector2i(floori(mid.x / 90.0), floori(mid.z / 90.0))
		if not squares.has(key):
			squares[key] = []
		squares[key].append(w)
	for key in squares:
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for w in squares[key]:
			var a: Vector3 = w[0]
			var b: Vector3 = w[1]
			var n := 10 if w[2] > 0.2 else (4 if w[2] > 0.0 else 1)
			var pts: Array = []
			for i in n + 1:
				var t := float(i) / n
				pts.append(a.lerp(b, t) - Vector3.UP * float(w[2]) * (1.0 - pow(2.0 * t - 1.0, 2.0)))
			for i in n:
				for c in [[i, -1.0], [i, 1.0], [i + 1, 1.0], [i, -1.0], [i + 1, 1.0], [i + 1, -1.0]]:
					var k: int = c[0]
					var dir: Vector3 = (pts[mini(k + 1, n)] - pts[maxi(k - 1, 0)]).normalized()
					var slack := 1.0 - pow(2.0 * float(k) / n - 1.0, 2.0) if w[2] > 0.2 else 0.0
					st.set_color(Color(slack, 0, 0))
					st.set_uv(Vector2(c[1], w[3]))
					st.set_normal(dir)
					st.add_vertex(pts[k])
		var mi := MeshInstance3D.new()
		mi.name = "Wires"
		mi.mesh = st.commit()
		mi.material_override = _mats["wire"]
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mi)
