class_name Backdrop
extends Node3D
## The world past the edge of the playable map, so its borders do not open onto an empty plain:
##  - the ring: streets of town houses, cottages, works or woods just past the edge, with gaps where the map's streets,
##    quays and railway lines leave it. These run on, with street lamps, and a landmark closes the view at their end;
##  - the skyline: bigger blocks, towers, halls and chimneys a hundred metres further out, fading into the haze, and the
##    landmarks of the stage (cathedral, cooling towers, a castle on its hill);
##  - ground (and the river) out to the horizon, and on the horizon hills and distant roofs that move with the camera like
##    the sky does; they take their colour from the sky right behind them, so they sit in the haze at any time of day.
## The models are the simple houses of tools/gen_backdrop.py (one file, one node per model, picked by the first part of
## their name), with the same scanned surfaces as the houses on the map. They are merged into a few meshes per 128 m
## square, without collision: nothing out there can be reached.
## Each stage's Level calls Level.backdrop() with its style (see build()).

const MODELS := "res://assets/models/backdrop.glb"
const EDGE := 6.0         # gap between the map's edge and the first buildings
const RING_DEPTH := 64.0  # how far out the ring of buildings reaches
const FAR_FROM := 95.0    # the skyline starts this far past the edge...
const FAR_TO := 175.0     # ...and ends here
const HORIZON_R := 385.0  # the hills (just inside the camera's far plane at 400 m)
const CHUNK := 128.0
const SIDES := {"n": [Vector3.FORWARD, 0.0], "s": [Vector3.BACK, PI], "w": [Vector3.LEFT, PI * 0.5], "e": [Vector3.RIGHT, -PI * 0.5]}

## Tints of whole buildings (times the colours of the model), so that no two in a street look the same.
const TINTS := [Color(1, 1, 1), Color(0.9, 0.88, 0.86), Color(1.06, 1.0, 0.92), Color(0.84, 0.86, 0.9), Color(0.95, 0.88, 0.8),
	Color(0.8, 0.78, 0.76), Color(1.08, 1.05, 1.02)]

static var _lib := {}         # model name -> {"mesh", "box", "parts"}
static var _src := {}         # part ("stone", "cloth", "metal", "glow") -> the material of the model file

var level: Level
var style: Dictionary
var rng := RandomNumberGenerator.new()
var _clear: Array[Rect2] = []
var _mats := {}               # part -> material
var _hills: MeshInstance3D
var _hill_mat: ShaderMaterial
var _env: Environment
var _sky: StageSky
var _tick := 0.0
var _chunks := {}             # "layer x z" -> {"center": Vector3, "far": bool, "parts": {part: [[arrays, transform, turn, tint]]}}
var _last := {}               # kind -> the model picked last (never the same twice in a row)
var _coast := -1e6            # z of the shore: no land north of it
var _trees := {}              # Vector2i square -> [[tree, position, size, how yellow]] (Plants.wood)
var pieces := 0               # models placed (tests)
var _lamps: ShaderMaterial    # the lamps of the city down in the plain (_city_lights)
var _dark := 0.0              # how far the current has failed down there: 0 all burn .. 1.2 none


## style: "seed"; "n" / "s" / "w" / "e": the ring past each edge ("city", "houses", "industry", "woods", "quarry" or
## "none"); "far" (or "far_n" ...): the skyline ("city", "industry", "town" or "none"); "hills": height of the hills on
## the horizon (1 = rolling country); "trees": which trees grow here (Plants.FAR); "ground": [kind, look, tint] of the land out to the horizon;
## "river": Rect2 whose z range is a river running west-east out of the map; "clear": more Rect2s to keep free;
## "land": landmarks [[model, x, z, yaw in degrees, scale (, tint)], ...]; "vistas": {side: [model, ...]}, what stands at
## the end of the streets that leave the map on that side (in the order of the level's list of streets; "" = nothing);
## "sea": the z of a coast. North of it is nothing but water, which the stage brings along (Sea).
## "valley": the stage brings its own country along (Valley): only the horizon is made here; "roofs": how high its roofs are.
func build(lv: Level, st: Dictionary) -> void:
	level = lv
	style = st
	rng.seed = int(st.get("seed", 1))
	_library()
	_materials()
	for r in st.get("clear", []):
		_clear.append(r)
	_coast = float(st.get("sea", -1e6))
	_clear.append(Rect2(-2e6, -2e6, 4e6, 2e6 + _coast - 3.0))
	if st.get("valley", false):
		_horizon()
		_city_lights()
		return
	_ways_out()
	_far_ground()
	for l in st.get("land", []):
		_landmark(l)
	for side in SIDES:
		_ring(side, String(st.get(side, "city")))
	for side in SIDES:
		_skyline(side, String(st.get("far_" + side, st.get("far", "city"))))
	_commit()
	_horizon()


func _process(delta: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam and _hills:
		_hills.global_position = Vector3(cam.global_position.x, 0.0, cam.global_position.z)
	if _lamps and _dark < 1.2 and level.has_meta("blackout"):         # the current is off, one quarter of the city after the other
		_dark = minf(_dark + delta / 2.7, 1.2)
		_lamps.set_shader_parameter("dark", _dark)
	_tick -= delta
	if _tick > 0.0:
		return
	_tick = 0.3
	if _env == null:
		var we := get_tree().get_first_node_in_group("world_env") as WorldEnvironment
		if we:
			_env = we.environment
			_sky = _env.sky.sky_material as StageSky if _env.sky else null
	# windows and lamps light up with the street lamps (DayCycle drives those)
	var k := 2.0
	for l in level.lamp_lights:
		if is_instance_valid(l):
			k = l.light_energy
			break
	k *= clampf(1.0 - _dark, 0.0, 1.0)
	_night(k)
	if _env and _hill_mat:
		var hz := _env.fog_light_color.srgb_to_linear() * _env.fog_light_energy
		_hill_mat.set_shader_parameter("haze", Vector3(hz.r, hz.g, hz.b))
		_hill_mat.set_shader_parameter("density", _env.fog_density)
		_hill_mat.set_shader_parameter("lights", clampf(k * 0.3 - 0.2, 0.0, 1.0))
		if _lamps:
			_lamps.set_shader_parameter("lights", clampf(_burning() * 0.3 - 0.2, 0.0, 1.0))
		if _sky:
			_sky.copy_to(_hill_mat)


func _night(lamps: float) -> void:
	var m: Material = _mats.get("glow")
	if m is ShaderMaterial:
		(m as ShaderMaterial).set_shader_parameter("room_energy", clampf(lamps * 0.34, 0.1, 1.35))
		(m as ShaderMaterial).set_shader_parameter("energy", clampf(lamps * 0.5, 0.15, 2.0))
	elif m is StandardMaterial3D:
		(m as StandardMaterial3D).emission_energy_multiplier = clampf(lamps * 0.4, 0.1, 1.5)


# --- the models --------------------------------------------------------------------------------------------

static func _library() -> void:
	if not _lib.is_empty() or not ResourceLoader.exists(MODELS):
		return
	var root := (load(MODELS) as PackedScene).instantiate()
	for n in root.find_children("*", "MeshInstance3D", true, false):
		var mesh := (n as MeshInstance3D).mesh
		_lib[String(n.name)] = {"mesh": mesh, "box": mesh.get_aabb()}
	root.free()


## A model's triangles by part, as plain lists that can be appended to a bigger mesh.
static func _parts(n: String) -> Dictionary:
	var m: Dictionary = _lib[n]
	if not m.has("parts"):
		var parts := {}
		var mesh: Mesh = m.mesh
		for i in mesh.get_surface_count():
			var st := SurfaceTool.new()
			st.create_from(mesh, i)
			st.deindex()
			var a := st.commit_to_arrays()
			var mat := mesh.surface_get_material(i)
			_src[mat.resource_name] = mat
			parts[mat.resource_name] = [a[Mesh.ARRAY_VERTEX], a[Mesh.ARRAY_NORMAL], a[Mesh.ARRAY_TEX_UV]]
		m.parts = parts
	return m.parts


func _materials() -> void:
	for n in ["city_a", "road_lamp"]:   # between them they have every part
		if _lib.has(n):
			_parts(n)
	for part in _src:
		var src: StandardMaterial3D = _src[part]
		var m: Material = null
		if Settings.quality > 0:
			m = SurfaceShading.material(src, false)
		if m == null:
			var flat := src.duplicate() as StandardMaterial3D
			flat.vertex_color_use_as_albedo = true
			m = flat
		_mats[part] = m


## A tree outside the map: a picture of one of the trees of tools/gen_plants.py.
func _tree(p: Vector3, s := 1.0) -> void:
	var kinds: Array = style.get("trees", ["tree", "tree_b", "tree_yellow", "poplar"])
	var k := Vector2i(floori(p.x / CHUNK), floori(p.z / CHUNK))
	if not _trees.has(k):
		_trees[k] = []
	(_trees[k] as Array).append([kinds[rng.randi() % kinds.size()], p, s * rng.randf_range(0.8, 1.25), rng.randf() * 0.35])


## A model of a kind ("city", "house", ...), another one than the last time.
func _pick(kind: String) -> String:
	var all: Array[String] = []
	for n in _lib:
		if (n as String).get_slice("_", 0) == kind and n != _last.get(kind, ""):
			all.append(n)
	if all.is_empty():
		return _last.get(kind, "")
	var n: String = all[rng.randi() % all.size()]
	_last[kind] = n
	return n


func _size(n: String) -> Vector3:
	return (_lib[n].box as AABB).size if _lib.has(n) else Vector3.ONE


## Adds a model to the mesh of its 128 m square.
func _put(n: String, p: Vector3, yaw: float, far := false, tint := Color.WHITE, s := Vector3.ONE) -> void:
	if not _lib.has(n):
		return
	var key := "%s %d %d" % ["far" if far else "ring", floori(p.x / CHUNK), floori(p.z / CHUNK)]
	if not _chunks.has(key):
		_chunks[key] = {"center": Vector3((floori(p.x / CHUNK) + 0.5) * CHUNK, 0.0, (floori(p.z / CHUNK) + 0.5) * CHUNK),
			"far": far, "parts": {}}
	var c: Dictionary = _chunks[key]
	var turn := Basis(Vector3.UP, yaw)
	var xf := Transform3D(turn * Basis.from_scale(s), p - (c.center as Vector3))
	var nx := Transform3D(turn * Basis.from_scale(Vector3.ONE / s), Vector3.ZERO)
	var parts := _parts(n)
	for k in parts:
		var a: Array = parts[k]
		if not c.parts.has(k):
			c.parts[k] = []
		(c.parts[k] as Array).append([a, xf, nx, tint])
	pieces += 1


func _tint() -> Color:
	return (TINTS[rng.randi() % TINTS.size()] as Color) * rng.randf_range(0.94, 1.05)


func _commit() -> void:
	for key in _chunks:
		var c: Dictionary = _chunks[key]
		var mesh := ArrayMesh.new()
		for k in c.parts:
			var points := PackedVector3Array()
			var normals := PackedVector3Array()
			var uvs := PackedVector2Array()
			var colors := PackedColorArray()
			for piece in c.parts[k]:
				var src: Array = piece[0]
				var v: PackedVector3Array = src[0]
				var nr: PackedVector3Array = src[1]
				var tint := PackedColorArray()
				tint.resize(v.size())
				tint.fill(piece[3])
				points.append_array((piece[1] as Transform3D) * v)
				normals.append_array((piece[2] as Transform3D) * nr)
				uvs.append_array(src[2])
				colors.append_array(tint)
			var a := []
			a.resize(Mesh.ARRAY_MAX)
			a[Mesh.ARRAY_VERTEX] = points
			a[Mesh.ARRAY_NORMAL] = normals
			a[Mesh.ARRAY_TEX_UV] = uvs
			a[Mesh.ARRAY_COLOR] = colors
			mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
			mesh.surface_set_material(mesh.get_surface_count() - 1, _mats.get(k))
		if mesh.get_surface_count() == 0:
			continue
		var mi := MeshInstance3D.new()
		mi.mesh = mesh
		mi.position = c.center
		# the ring's shadows fall into the streets along the edge; the skyline is too far for any
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if c.far else \
				GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		add_child(mi)
	_chunks.clear()
	for k in _trees:
		Plants.wood(self, _trees[k])
	_trees.clear()


# --- ways out of the map: streets, quays, railway lines ------------------------------------------------------

## Streets that reach the edge run on through the ring (kept free, paved and lit); railway tracks that reach it are laid
## on into the ring.
func _ways_out() -> void:
	var b := level.bounds
	var out := EDGE + RING_DEPTH + 4.0
	for s in level.streets:
		var r := s as Rect2
		if r.position.x <= b.position.x + 1.0:
			_way("w", Rect2(b.position.x - out, r.position.y, out, r.size.y))
		if r.end.x >= b.end.x - 1.0:
			_way("e", Rect2(b.end.x, r.position.y, out, r.size.y))
		if r.position.y <= b.position.y + 1.0:
			_way("n", Rect2(r.position.x, b.position.y - out, r.size.x, out))
		if r.end.y >= b.end.y - 1.0:
			_way("s", Rect2(r.position.x, b.end.y, r.size.x, out))
	for t in level.rails.duplicate():
		if not is_instance_valid(t):
			continue
		var along := Vector3.RIGHT.rotated(Vector3.UP, t.rotation.y)
		along = Vector3(roundf(along.x), 0, roundf(along.z))
		for sgn in [-1.0, 1.0]:
			var tip: Vector3 = t.position + along * 6.0 * sgn
			var dir: Vector3 = along * sgn
			var leaves := (dir.x < 0 and tip.x <= b.position.x + 4.0) or (dir.x > 0 and tip.x >= b.end.x - 4.0) \
					or (dir.z < 0 and tip.z <= b.position.y + 4.0) or (dir.z > 0 and tip.z >= b.end.y - 4.0)
			if not leaves:
				continue
			for i in range(1, 7):
				level.place("rail_track", t.position + dir * 12.0 * i, t.rotation_degrees.y, false)
			for i in 3:   # telegraph poles beside the line
				_put("road_pole", tip + dir * (4.0 + 24.0 * i) + Vector3(dir.z, 0, dir.x) * 3.4, atan2(dir.x, dir.z))
			var a: Vector3 = tip
			var e: Vector3 = tip + dir * 74.0
			_clear.append(Rect2(minf(a.x, e.x) - 4.0, minf(a.z, e.z) - 4.0, absf(e.x - a.x) + 8.0,
					absf(e.z - a.z) + 8.0))


func _way(side: String, r: Rect2) -> void:
	if style.get(side, "") == "quarry":
		return
	_clear.append(r)
	level.ground(r, 0.03, "asphalt", "asphalt")
	var out: Vector3 = SIDES[side][0]
	var along_x := absf(out.x) > 0.5
	var width := r.size.y if along_x else r.size.x
	var length := r.size.x if along_x else r.size.y
	var from := Vector3(r.position.x if out.x > 0.0 else r.end.x, 0, r.get_center().y) if along_x else \
			Vector3(r.get_center().x, 0, r.position.y if out.z > 0.0 else r.end.y)
	var side_v := Vector3(out.z, 0, out.x).abs()
	var n := 0
	var d := 8.0
	while d < length and width > 5.0:
		var s := 1.0 if n % 2 == 0 else -1.0
		var p := from + out * d + side_v * (width * 0.5 - 0.6) * s
		_put("road_lamp", p, atan2(-side_v.x * s, -side_v.z * s))
		n += 1
		d += 13.0
	# a landmark closes the view
	var list: Array = (style.get("vistas", {}) as Dictionary).get(side, [])
	var nth: int = _last.get("way " + side, 0)
	_last["way " + side] = nth + 1
	var m: String = list[nth] if nth < list.size() else ""
	if not _lib.has(m):
		return
	var sz := _size(m)
	var c := from + out * (length + 6.0 + sz.z * 0.5)
	if _free(c, sz.x, sz.z, along_x):
		_put(m, c, SIDES[side][1], true, Color.WHITE)


func _landmark(l: Array) -> void:
	if not _lib.has(l[0]):
		return
	var s: float = l[4] if l.size() > 4 else 1.0
	var sz := _size(l[0]) * s
	var p := Vector3(l[1], 0, l[2])
	var yaw := deg_to_rad(l[3])
	var turned := absf(sin(yaw)) > 0.7
	var r := Rect2(p.x - (sz.z if turned else sz.x) * 0.5, p.z - (sz.x if turned else sz.z) * 0.5,
			sz.z if turned else sz.x, sz.x if turned else sz.z)
	_clear.append(r.grow(2.0))
	_put(l[0], p, yaw, not level.bounds.grow(EDGE + 40.0).intersects(r), l[5] if l.size() > 5 else Color.WHITE,
			Vector3.ONE * s)


## The land (and the river) out past the stage's own ground (which reaches 60 m past the edge).
func _far_ground() -> void:
	var g: Array = style.get("ground", ["concrete", "concrete", Color.WHITE])
	var inner := level.bounds.grow(60.0)
	var outer := level.bounds.grow(520.0)
	var strips := [
		Rect2(outer.position.x, outer.position.y, outer.size.x, inner.position.y - outer.position.y),   # north
		Rect2(outer.position.x, inner.end.y, outer.size.x, outer.end.y - inner.end.y),                   # south
		Rect2(outer.position.x, inner.position.y, inner.position.x - outer.position.x, inner.size.y),   # west
		Rect2(inner.end.x, inner.position.y, outer.end.x - inner.end.x, inner.size.y),                   # east
	]
	var river: Rect2 = style.get("river", Rect2())
	for s in strips:
		var r := s as Rect2
		if river.size.y > 0.0 and r.size.y == inner.size.y:
			# the river runs out of the map west and east: land above and below it, water between
			_land(Rect2(r.position.x, r.position.y, r.size.x, river.position.y - r.position.y), g)
			_land(Rect2(r.position.x, river.end.y, r.size.x, r.end.y - river.end.y), g)
			_river(Rect2(r.position.x, river.position.y, r.size.x, river.size.y))
		else:
			_land(r, g)
	if river.size.y > 0.0:
		_clear.append(Rect2(outer.position.x, river.position.y - 3.0, outer.size.x, river.size.y + 6.0))


func _land(r: Rect2, g: Array) -> void:
	r = r.intersection(Rect2(-1e6, _coast, 2e6, 2e6))
	if r.size.x > 0.5 and r.size.y > 0.5:
		level.ground(r, -0.02, String(g[0]), String(g[1]), g[2])


func _river(r: Rect2) -> void:
	var src: StandardMaterial3D = level.water_mats[0] if not level.water_mats.is_empty() else null
	var water := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = r.size
	water.mesh = pm
	if src:
		var wm := src.duplicate() as StandardMaterial3D
		wm.uv1_scale = Vector3(r.size.x / 14.0, r.size.y / 14.0, 1.0)
		water.material_override = wm
		level.water_mats.append(wm)
		var flow := create_tween().set_loops()
		flow.tween_property(wm, "uv1_offset", Vector3(1.0, 0.0, 0.0), 120.0 * r.size.x / 470.0).from(Vector3.ZERO)
	water.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	water.position = Vector3(r.get_center().x, -1.15, r.get_center().y)
	add_child(water)
	# the quay walls run on with it
	for z in [r.position.y, r.end.y]:
		var inward := 1.0 if z == r.position.y else -1.0
		level._slab(Vector3(r.get_center().x, -1.3, z + inward * 0.4), Vector3(r.size.x, 2.6, 0.8), "ashlar",
				Color(0.44, 0.42, 0.4), false)


# --- the ring -------------------------------------------------------------------------------------------

## A side's strip: [edge position, outward direction, along axis, along from, along to, yaw of a front that looks at the map].
func _side(side: String, reach: float) -> Array:
	var b := level.bounds
	var yaw: float = SIDES[side][1]
	match side:
		"n":
			return [b.position.y, Vector3.FORWARD, Vector3.RIGHT, b.position.x - reach, b.end.x + reach, yaw]
		"s":
			return [b.end.y, Vector3.BACK, Vector3.RIGHT, b.position.x - reach, b.end.x + reach, yaw]
		"w":
			return [b.position.x, Vector3.LEFT, Vector3.BACK, b.position.y - EDGE + 1.0, b.end.y + EDGE - 1.0, yaw]
		_:
			return [b.end.x, Vector3.RIGHT, Vector3.BACK, b.position.y - EDGE + 1.0, b.end.y + EDGE - 1.0, yaw]


## The point `d` metres out from the side's edge at position `s` along it.
func _at(sd: Array, d: float, s: float) -> Vector3:
	var out: Vector3 = sd[1]
	var along: Vector3 = sd[2]
	var p := along * s + out * d
	if absf(out.x) > 0.5:
		p.x += float(sd[0])
	else:
		p.z += float(sd[0])
	return p


## Nothing may stand on the map, on a way out of it, on the river or on another building. w along the side, d away from it.
func _free(c: Vector3, w: float, d: float, turned: bool) -> bool:
	var r := Rect2(c.x - (d if turned else w) * 0.5, c.z - (w if turned else d) * 0.5, d if turned else w, w if turned else d)
	if r.intersects(level.bounds.grow(EDGE - 2.0)):
		return false
	for k in _clear:
		if r.intersects(k):
			return false
	for f in level._footprints:
		if r.intersects((f as Rect2).grow(1.0)):
			return false
	_clear.append(r)
	return true


## Puts a model beside the last one along a side if there is room; true if it stands.
func _stand(sd: Array, n: String, d: float, s: float, far := false, tint := Color.WHITE, scale_ := Vector3.ONE) -> bool:
	var sz := _size(n) * scale_
	var c := _at(sd, d + sz.z * 0.5, s)
	var turned := absf((sd[1] as Vector3).x) > 0.5
	if not _free(c, sz.x - 0.6, sz.z - 0.6, turned):
		return false
	_put(n, c, sd[5], far, tint, scale_)
	return true


func _ring(side: String, kind: String) -> void:
	var sd := _side(side, EDGE + RING_DEPTH)
	match kind:
		"city":
			_streets(sd)
		"houses":
			_cottages(sd)
		"industry":
			_works(sd)
		"woods":
			_woods(sd)
		"quarry":
			_quarry(sd)


## Closed rows of town houses, broken by side streets; the first row in full, those behind it simpler.
func _streets(sd: Array) -> void:
	for row in (3 if Settings.quality > 0 else 2):
		var d: float = [EDGE, EDGE + 25.0, EDGE + 48.0][row]
		var kind := "city" if row == 0 else "cityfar"
		var s := float(sd[3]) + rng.randf_range(0.0, 6.0)
		var left := rng.randi_range(3, 5)
		while s < float(sd[4]):
			var n := _pick(kind)
			var w := _size(n).x - 0.55
			_stand(sd, n, d, s + w * 0.5, false, _tint())
			s += w
			left -= 1
			if left <= 0:   # a side street
				s += rng.randf_range(6.0, 9.0)
				left = rng.randi_range(3, 5)
				_grove(_at(sd, d + 18.0, s - 4.0), 1)
	# trees in the courtyards
	_trees_along(sd, 0.16, EDGE + 15.0, EDGE + 22.0)


## Detached houses in gardens, behind walls and fences.
func _cottages(sd: Array) -> void:
	for row in 3:
		var d := EDGE + 3.0 + 19.0 * row
		var s := float(sd[3]) + rng.randf_range(0.0, 8.0)
		while s < float(sd[4]):
			var n := _pick("house")
			var w := _size(n).x
			_stand(sd, n, d + rng.randf_range(0.0, 4.0), s + w * 0.5, false, _tint())
			var gap := rng.randf_range(4.0, 9.0)
			if row == 0 and rng.randf() < 0.8:
				var f := "road_wall" if rng.randf() < 0.45 else "road_fence"
				var c := _at(sd, d - 1.6, s + w * 0.5 + rng.randf_range(-2.0, 2.0))
				if _free(c, 8.0, 0.8, absf((sd[1] as Vector3).x) > 0.5):
					_put(f, c, sd[5], false, _tint())
			if rng.randf() < 0.7:
				_grove(_at(sd, d + rng.randf_range(1.0, 13.0), s + w + gap * 0.5), 1)
			s += w + gap
	_trees_along(sd, 0.3, EDGE + 2.0, EDGE + RING_DEPTH + 20.0)


## Machine halls and mills with their chimneys, silos, coal bridges.
func _works(sd: Array) -> void:
	for row in 2:
		var d: float = [EDGE, EDGE + 33.0][row]
		var s := float(sd[3]) + rng.randf_range(0.0, 10.0)
		while s < float(sd[4]):
			var big := row == 1 and rng.randf() < 0.34
			var n: String = ["works_silos", "works_conveyor", "works_watertower", "works_gasholder"][rng.randi() % 4] if big \
					else _pick("hall")
			var w := _size(n).x
			_stand(sd, n, d + rng.randf_range(0.0, 2.0), s + w * 0.5, false, _tint())
			if rng.randf() < 0.4:
				var c := _pick("stack")
				var k := rng.randf_range(0.7, 1.0)
				_stand(sd, c, d + 24.0, s + rng.randf_range(4.0, w - 2.0), false, _tint(), Vector3.ONE * k)
			s += w + rng.randf_range(4.0, 11.0)


## Fir woods with a house or a barn at their edge.
func _woods(sd: Array) -> void:
	var s := float(sd[3])
	while s < float(sd[4]):
		s += rng.randf_range(34.0, 60.0)
		var n := _pick("house")
		_stand(sd, n, rng.randf_range(EDGE + 4.0, EDGE + 26.0), s, false, _tint())
	_trees_along(sd, 1.6, EDGE + 1.0, EDGE + 24.0)
	_trees_along(sd, 1.9, EDGE + 24.0, EDGE + RING_DEPTH + 10.0)


## The faces of a quarry, one above the other, with trees along their edges.
func _quarry(sd: Array) -> void:
	for row in 2:
		var s := float(sd[3])
		while s < float(sd[4]):
			var n := _pick("cliff")
			var k := rng.randf_range(0.85, 1.15) * (1.0 + 0.5 * row)
			var w := _size(n).x * k
			var p := _at(sd, EDGE + 5.0 + 34.0 * row + rng.randf_range(0.0, 4.0), s + w * 0.5)
			_put(n, p, sd[5], false, Color.WHITE * rng.randf_range(0.86, 1.05), Vector3.ONE * k)
			_pines_on(n, Transform3D(Basis(Vector3.UP, sd[5]).scaled(Vector3.ONE * k), p), 16)
			s += w * 0.86
	_clear.append(Rect2(level.bounds.position.x - 80.0, level.bounds.position.y - 90.0, level.bounds.size.x + 160.0, 84.0))


## Pines along the top of a cliff.
func _pines_on(n: String, at: Transform3D, count: int) -> void:
	var tm: TriangleMesh = (_lib[n].mesh as Mesh).generate_triangle_mesh()
	var box: AABB = _lib[n].box
	for i in count:
		var p := Vector3(rng.randf_range(box.position.x + 3.0, box.end.x - 3.0), 200.0,
				rng.randf_range(box.position.z + box.size.z * 0.35, box.position.z + box.size.z * 0.62))
		var hit := tm.intersect_ray(p, Vector3.DOWN)
		if not hit.is_empty() and (hit.normal as Vector3).y > 0.3:
			_tree(at * (hit.position as Vector3) - Vector3(0, 0.5, 0), 0.9)


func _grove(p: Vector3, most: int) -> void:
	for i in rng.randi_range(1, most):
		var q := p + Vector3(rng.randf_range(-5, 5), 0, rng.randf_range(-5, 5)) * (0.0 if i == 0 else 1.0)
		if _free(q, 1.6, 1.6, false):
			_tree(q)


## `density`: groups of trees per 6 m of the edge.
func _trees_along(sd: Array, density: float, from: float, to: float) -> void:
	var s := float(sd[3])
	while s < float(sd[4]):
		s += rng.randf_range(4.0, 9.0) / density
		_grove(_at(sd, rng.randf_range(from, to), s), 4)


# --- the skyline ----------------------------------------------------------------------------------------

func _skyline(side: String, kind: String) -> void:
	if kind == "none":
		return
	var b := level.bounds
	var sd := _side(side, FAR_TO)
	if side == "w" or side == "e":
		sd[3] = b.position.y - FAR_FROM + 10.0
		sd[4] = b.end.y + FAR_FROM - 10.0
	var river: Rect2 = style.get("river", Rect2())
	for row in 2:
		var s := float(sd[3]) + rng.randf_range(0.0, 12.0)
		while s < float(sd[4]):
			var d := rng.randf_range(FAR_FROM - 12.0, FAR_FROM + 12.0) + row * 42.0
			if river.size.y > 0.0 and absf(_at(sd, d, s).z - river.get_center().y) < river.size.y * 0.5 + 40.0:
				s += 30.0   # leave the river's valley open
				continue
			var n := ""
			var k := 1.0
			var gap := rng.randf_range(2.0, 12.0)
			var roll := rng.randf()
			match kind:
				"industry":
					if roll < 0.5:
						n = _pick("hall")
						k = rng.randf_range(1.1, 1.5)
					elif roll < 0.85:
						n = _pick("works")
					else:
						n = _pick("tall")
				"town":
					n = _pick("house") if roll < 0.86 else (_pick("cityfar") if roll < 0.95 else _pick("church"))
					k = rng.randf_range(1.0, 1.3)
					gap = rng.randf_range(4.0, 16.0)
				_:
					n = _pick("cityfar") if roll < 0.6 else (_pick("tall") if roll < 0.93 else _pick("church"))
					k = rng.randf_range(1.0, 1.3)
			var w := _size(n).x * k
			_stand(sd, n, d, s + w * 0.5, true, _tint(), Vector3.ONE * k)
			if kind == "industry" and rng.randf() < 0.55 or rng.randf() < 0.05:
				_stand(sd, _pick("stack"), d + rng.randf_range(24.0, 34.0), s + rng.randf_range(0.0, w), true, _tint(),
						Vector3.ONE * rng.randf_range(0.8, 1.15))
			if kind == "town" and rng.randf() < 0.6:
				_grove(_at(sd, d + rng.randf_range(-10.0, 14.0), s), 3)
			s += w + gap


# --- the horizon ----------------------------------------------------------------------------------------

const HILL_SHADER := """
shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, shadows_disabled;
//SKY//
uniform vec3 haze = vec3(0.1);       // the stage's haze: colour (linear) and density
uniform float density = 0.004;
uniform float lights = 0.0;          // the windows out there: 0 by day, 1 at night
uniform float coast = -1e6;          // north of this z lies the sea: the hills run out into it as headlands
varying float vy;
varying float layer;
varying vec2 at;                     // metres along the horizon, height of the building there
varying vec3 air;
void vertex() {
	layer = UV.x;
	at = UV2;
	if (VERTEX.y > -50.0) {
		float z = (MODEL_MATRIX * vec4(VERTEX, 1.0)).z;
		VERTEX.y = mix(-14.0, VERTEX.y, layer < 1.5 ? smoothstep(coast - 120.0, coast + 40.0, z) : smoothstep(coast + 4.0, coast + 46.0, z));
	}
	vy = VERTEX.y;
	// the same haze that lies over the last real houses (Environment's fog, aerial perspective 0.5): half its own colour,
	// half that of the sky right behind, blurred along the horizon so that no cloud shows in a hill
	vec3 d = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz - CAMERA_POSITION_WORLD;
	float az = atan(d.x, -d.z) / TAU;
	float el = max(degrees(atan(d.y, length(d.xz))), 0.0);
	air = haze * 0.5;
	for (int i = -2; i <= 2; i++) {
		air += sky_at(az + float(i) * 0.006, el, 4.5) * 0.1;
	}
}
void fragment() {
	// what is painted here stands for hills and roofs that are much further away than this wall of triangles
	float far = layer < 0.5 ? 1500.0 : (layer < 1.5 ? 900.0 : 460.0);
	float seen = exp(-density * far) * smoothstep(-4.0, 16.0 + 14.0 * (2.0 - layer), vy);   // mist at the foot
	vec3 c = air * mix(1.0, 0.3, seen);
	if (layer > 1.5 && vy > 2.0 && vy < at.y - 1.6 && lights > 0.0) {
		vec2 cell = vec2(at.x / 3.2, vy / 3.1);
		vec2 f = fract(cell);
		float h = fract(sin(dot(floor(cell), vec2(12.9898, 78.233))) * 43758.5453);
		float in_ = step(0.3, f.x) * step(f.x, 0.72) * step(0.25, f.y) * step(f.y, 0.75);
		c += vec3(1.0, 0.62, 0.3) * in_ * step(0.9, h) * lights * 0.5 * fract(h * 37.0);
	}
	ALBEDO = as_shown(clamp(c, vec3(0.0), vec3(14.0)));
}
"""


## Two ranges of hills, the far one paler, and in front of them the roofs of the city or the edge of the woods, moved with
## the camera so that they stay at the horizon like the sky.
func _horizon() -> void:
	var amp := float(style.get("hills", 1.0))
	var far := String(style.get("far", "city"))
	var noise := FastNoiseLite.new()
	noise.seed = rng.randi()
	noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	noise.fractal_octaves = 5
	noise.frequency = 1.0
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for layer in 2:
		var pts := PackedVector3Array()   # angle, height, height of the building
		var n := 540
		for i in n + 1:
			var a := TAU * i / n
			var h := noise.get_noise_3d(cos(a) * (2.6 + layer), sin(a) * (2.6 + layer), layer * 7.0) * 0.5 + 0.5
			pts.append(Vector3(a, (10.0 + 52.0 * h * h if layer == 0 else 3.0 + 30.0 * h * h) * amp, 0.0))
		_strip(st, pts, float(layer), HORIZON_R - 4.0 * layer)
	var front := _roofs(far) if far in ["city", "industry"] else _treeline(noise, amp)
	var low := float(style.get("roofs", 1.0))
	if low != 1.0:
		for i in front.size():
			front[i] *= Vector3(1.0, low, low)
	_strip(st, front, 2.0, HORIZON_R - 8.0)
	var sh := Shader.new()
	sh.code = HILL_SHADER.replace("//SKY//", StageSky.SAMPLER)
	_hill_mat = ShaderMaterial.new()
	_hill_mat.shader = sh
	_hill_mat.set_shader_parameter("coast", _coast)
	_hills = MeshInstance3D.new()
	_hills.mesh = st.commit()
	_hills.material_override = _hill_mat
	_hills.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_hills.extra_cull_margin = 16384.0
	add_child(_hills)


const CITY_LIGHTS := """
shader_type spatial;
render_mode unshaded, blend_add, fog_disabled, depth_draw_never, cull_disabled, shadows_disabled;
//SKY//
uniform float lights = 0.0;          // 0 by day, 1 at night: they come on one after the other
uniform float dark = 0.0;            // the current fails: those with a smaller number are out, the next ones flicker
varying float on;
void vertex() {
	float gone = dark - INSTANCE_CUSTOM.x;
	float ph = INSTANCE_CUSTOM.y;
	on = gone <= 0.0 ? 1.0 : (gone < 0.1 ? step(0.5, fract(gone * 47.0 + ph)) : 0.0);
	on *= smoothstep(ph * 0.6, ph * 0.6 + 0.25, lights) * (0.9 + 0.1 * sin(TIME * (2.0 + 3.0 * ph) + ph * 50.0));
}
void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = dot(p, p);
	ALBEDO = as_shown(COLOR.rgb * (exp(-r * 16.0) * 1.5 + 0.13 * exp(-r * 3.4)) * step(r, 1.0) * on);
}
"""

## The quarters of the city, seen from the mountains in the north: where (degrees from the south, + = east; metres away), how wide, how many
## lamps, and when the current fails there (0 first .. 1 last).
const QUARTERS := [[4.0, 3400.0, 900.0, 250, 0.55], [-7.0, 2900.0, 620.0, 120, 0.3], [11.0, 2500.0, 480.0, 95, 0.75], [-16.0, 3700.0, 700.0, 110, 0.12],
	[17.0, 3300.0, 640.0, 95, 0.95], [-2.0, 1900.0, 240.0, 40, 0.42], [8.0, 1650.0, 170.0, 26, 0.85], [-12.0, 2050.0, 210.0, 32, 0.2], [22.0, 2300.0, 240.0, 30, 1.0],
	[-23.0, 2700.0, 300.0, 34, 0.0]]
const PLAIN := 165.0          # metres it lies below the valley


func _burning() -> float:
	for l in level.lamp_lights:
		if is_instance_valid(l):
			return l.light_energy
	return 0.0


## Down in the plain lies the whole of Kaldor, and in the dusk one sees every lamp of it: streets, quarters, the road up to the valley.
func _city_lights() -> void:
	var r2 := RandomNumberGenerator.new()
	r2.seed = 77
	var spots := []                    # [place on the plain, order, brightness]
	for q in QUARTERS:
		var a := deg_to_rad(q[0])
		var c := Vector2(sin(a), cos(a)) * float(q[1])
		var turn := r2.randf() * PI
		for i in int(q[3]):
			var u := r2.randfn(0.0, 0.42) * float(q[2])
			var v := r2.randfn(0.0, 0.42) * float(q[2])
			if r2.randf() < 0.75:          # along the streets
				if r2.randf() < 0.5:
					u = snappedf(u, 130.0)
				else:
					v = snappedf(v, 170.0)
			spots.append([c + Vector2(u, v).rotated(turn), clampf(float(q[4]) + r2.randf_range(-0.05, 0.05), 0.0, 1.0), r2.randf_range(0.45, 1.0)])
	for i in 34:                       # the road that comes up from there
		var k := i / 33.0
		spots.append([Vector2(120.0 * sin(k * 5.0), lerpf(1250.0, 2700.0, k)), 0.45 - 0.35 * k, 0.55])
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.use_custom_data = true
	var qm := QuadMesh.new()
	qm.size = Vector2.ONE
	mm.mesh = qm
	mm.instance_count = spots.size()
	var far := HORIZON_R - 11.0
	for i in spots.size():
		var p: Vector2 = spots[i][0]
		var d := Vector3(p.x, -PLAIN, p.y).normalized()
		var bright: float = spots[i][2]
		mm.set_instance_transform(i, Transform3D(Basis.looking_at(d, Vector3.UP).scaled(Vector3.ONE * (1.5 + 1.3 * bright)), d * far))
		var hue := r2.randf()
		mm.set_instance_color(i, (Color(1.0, 0.66, 0.3) if hue < 0.7 else (Color(1.0, 0.86, 0.62) if hue < 0.93 else Color(1.0, 0.3, 0.2))) * bright)
		mm.set_instance_custom_data(i, Color(spots[i][1], r2.randf(), 0, 0))
	var sh := Shader.new()
	sh.code = CITY_LIGHTS.replace("//SKY//", StageSky.SAMPLER)
	_lamps = ShaderMaterial.new()
	_lamps.shader = sh
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.material_override = _lamps
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.extra_cull_margin = 16384.0
	_hills.add_child(mi)


## An outline round the horizon as a wall of triangles that reaches down below the ground. Where it goes straight up or
## down (two points at the same angle) there is nothing to draw: slivers without width gave single broken pixels, which the
## glow turned into white balls.
func _strip(st: SurfaceTool, pts: PackedVector3Array, layer: float, r: float) -> void:
	for i in pts.size() - 1:
		var a := pts[i]
		var b := pts[i + 1]
		if b.x == a.x:
			continue
		var da := Vector3(sin(a.x), 0, -cos(a.x)) * r
		var db := Vector3(sin(b.x), 0, -cos(b.x)) * r
		var q := [da + Vector3(0, -60, 0), db + Vector3(0, -60, 0), db + Vector3(0, b.y, 0), da + Vector3(0, a.y, 0)]
		for k in [0, 2, 1, 0, 3, 2]:
			var o := a if k == 0 or k == 3 else b
			st.set_uv(Vector2(layer, 0.0))
			st.set_uv2(Vector2(o.x * r, a.z))
			st.set_normal(-(q[k] as Vector3).normalized())
			st.add_vertex(q[k])


## Roofs of a distant town: blocks, gables, towers, chimneys, gaps.
func _roofs(far: String) -> PackedVector3Array:
	var pts := PackedVector3Array()
	var m := 1.0 / HORIZON_R
	var a := 0.0
	while a < TAU:
		var roll := rng.randf()
		var w := rng.randf_range(12.0, 26.0) * m
		var h := rng.randf_range(9.0, 19.0)
		if roll < 0.12:                    # a gap, a street, a park
			pts.append_array([Vector3(a, 4.0, 0), Vector3(a + w, 4.0, 0)])
		elif roll < 0.4:                   # a flat roof with a stair house or a chimney
			var k := a + w * rng.randf_range(0.2, 0.7)
			pts.append_array([Vector3(a, h, h), Vector3(k, h, h), Vector3(k, h + 2.8, h), Vector3(k + 2.4 * m, h + 2.8, h),
				Vector3(k + 2.4 * m, h, h), Vector3(a + w, h, h)])
		elif roll < 0.72:                  # a gabled or a mansard roof
			var k := rng.randf_range(0.0, 0.32)
			pts.append_array([Vector3(a, h, h), Vector3(a + w * (0.5 - k), h + 5.0, h), Vector3(a + w * (0.5 + k), h + 5.0, h),
				Vector3(a + w, h, h)])
		elif roll < (0.8 if far == "city" else 0.94):   # a chimney
			var t := rng.randf_range(26.0, 44.0)
			pts.append_array([Vector3(a, 8.0, 0), Vector3(a + 0.4 * w, 8.0, 0), Vector3(a + 0.4 * w, t, 0),
				Vector3(a + 0.4 * w + 2.0 * m, t, 0), Vector3(a + 0.4 * w + 2.4 * m, 8.0, 0), Vector3(a + w, 8.0, 0)])
		elif roll < 0.95:                  # a tower block
			h = rng.randf_range(20.0, 34.0)
			pts.append_array([Vector3(a, h * 0.7, h * 0.7), Vector3(a + w * 0.25, h * 0.7, h * 0.7), Vector3(a + w * 0.25, h, h),
				Vector3(a + w * 0.75, h, h), Vector3(a + w * 0.75, h * 0.7, h * 0.7), Vector3(a + w, h * 0.7, h * 0.7)])
		else:                              # a church
			var c := a + w * 0.3
			pts.append_array([Vector3(a, 12.0, 0), Vector3(c, 12.0, 0), Vector3(c, 26.0, 0), Vector3(c + 2.6 * m, 48.0, 0),
				Vector3(c + 5.2 * m, 26.0, 0), Vector3(c + 5.2 * m, 14.0, 0), Vector3(a + w, 14.0, 0)])
		a += w
	return pts


## The edge of the woods: pointed firs and round crowns on low hills.
func _treeline(noise: FastNoiseLite, amp: float) -> PackedVector3Array:
	var pts := PackedVector3Array()
	var a := 0.0
	while a < TAU:
		var base := (2.0 + 11.0 * (noise.get_noise_3d(cos(a) * 5.0, sin(a) * 5.0, 31.0) * 0.5 + 0.5)) * amp
		var w := rng.randf_range(2.6, 5.0) / HORIZON_R
		var h := rng.randf_range(4.0, 9.0)
		if rng.randf() < 0.55:
			pts.append_array([Vector3(a, base + h * 0.35, 0), Vector3(a + w * 0.5, base + h, 0)])
		else:
			pts.append_array([Vector3(a, base + h * 0.4, 0), Vector3(a + w * 0.3, base + h * 0.72, 0), Vector3(a + w * 0.7, base + h * 0.7, 0)])
		a += w
	pts.append(Vector3(TAU, pts[0].y, 0))
	return pts
