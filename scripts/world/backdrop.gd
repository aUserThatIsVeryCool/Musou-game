class_name Backdrop
extends Node3D
## The world past the edge of the playable map, so its borders no longer open onto an empty plain:
##  - the ring: plain, low-detail buildings (boxes with a window texture, lit windows at night) just past the
##    edge, with gaps where the map's streets, quays and railway lines leave it, so these seem to run on;
##  - the skyline: big blocks, towers, halls and chimneys a hundred metres further out, fading into the haze;
##  - ground (and the river) out to the horizon, and a band of hills on the horizon that moves with the camera
##    like the sky does, coloured from the fog and the sky so it sits in the haze at any time of day.
## Everything is merged into a few meshes per 128 m square, without collision: nothing out there can be reached.
## Each stage's Level calls Level.backdrop() with its style (see build()).

const BAY := 4.0          # metres per window bay
const STOREY := 3.2       # metres per storey
const TILES := 8          # bays (and storeys) in one repeat of the facade texture
const EDGE := 6.0         # gap between the map's edge and the first buildings
const RING_DEPTH := 64.0  # how far out the ring of buildings reaches
const FAR_FROM := 95.0    # the skyline starts this far past the edge...
const FAR_TO := 175.0     # ...and ends here
const HORIZON_R := 385.0  # the hill band (just inside the camera's far plane at 400 m)
const CHUNK := 128.0

## Wall tints (multiplied with the facade texture) and roof colours per kind of district.
const WALLS := {
	"city": [Color(0.78, 0.7, 0.6), Color(0.66, 0.6, 0.55), Color(0.72, 0.52, 0.42), Color(0.6, 0.62, 0.62),
		Color(0.8, 0.74, 0.62), Color(0.55, 0.45, 0.4)],
	"houses": [Color(0.7, 0.5, 0.4), Color(0.78, 0.72, 0.62), Color(0.62, 0.58, 0.52), Color(0.68, 0.46, 0.36)],
	"industry": [Color(0.5, 0.36, 0.3), Color(0.46, 0.44, 0.42), Color(0.56, 0.42, 0.34), Color(0.4, 0.4, 0.4)],
}
const ROOFS := [Color(0.24, 0.22, 0.22), Color(0.3, 0.25, 0.23), Color(0.2, 0.2, 0.22), Color(0.36, 0.24, 0.2)]
const TREE := [Color(0.16, 0.22, 0.14), Color(0.2, 0.25, 0.15), Color(0.14, 0.18, 0.13)]

var level: Level
var style: Dictionary
var rng := RandomNumberGenerator.new()
var _clear: Array[Rect2] = []
var _facade: StandardMaterial3D
var _plain: StandardMaterial3D
var _roof: StandardMaterial3D
var _hills: MeshInstance3D
var _hill_mat: ShaderMaterial
var _env: Environment
var _sky: ProceduralSkyMaterial
var _tick := 0.0
var _chunks := {}             # "layer x z" -> {"center": Vector3, "far": bool, kind: SurfaceTool}
# the building being built: its chunk, local-to-chunk transform, facade texture offset
var _cur: Dictionary
var _xf := Transform3D.IDENTITY
var _uo := Vector2.ZERO
var pieces := 0               # buildings, chimneys and trees made (tests)


## style: "seed"; "n" / "s" / "w" / "e": the ring past each edge ("city", "houses", "industry", "open" or
## "none"); "far" (or "far_n" ...): the skyline ("city", "industry", "town" or "none"); "hills": height of the
## hills on the horizon (1 = rolling country); "ground": [texture, tile, tint] of the land out to the horizon;
## "river": Rect2 whose z range is a river running west-east out of the map; "clear": more Rect2s to keep free.
func build(lv: Level, st: Dictionary) -> void:
	level = lv
	style = st
	rng.seed = int(st.get("seed", 1))
	_materials()
	for r in st.get("clear", []):
		_clear.append(r)
	_ways_out()
	_far_ground()
	for side in ["n", "s", "w", "e"]:
		_ring(side, String(st.get(side, "city")))
		_skyline(side, String(st.get("far_" + side, st.get("far", "city"))))
	_commit()
	_horizon()


func _process(delta: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam and _hills:
		_hills.global_position = Vector3(cam.global_position.x, 0.0, cam.global_position.z)
	_tick -= delta
	if _tick > 0.0:
		return
	_tick = 0.3
	if _env == null:
		var we := get_tree().get_first_node_in_group("world_env") as WorldEnvironment
		if we:
			_env = we.environment
			_sky = _env.sky.sky_material as ProceduralSkyMaterial if _env.sky else null
	if _env and _hill_mat:
		var haze := _env.fog_light_color
		var hz := _sky.sky_horizon_color if _sky else haze
		_hill_mat.set_shader_parameter("haze", haze)
		_hill_mat.set_shader_parameter("far_col", haze.lerp(hz, 0.3) * 0.84)
		_hill_mat.set_shader_parameter("near_col", haze.lerp(hz, 0.15) * 0.7)
	# windows light up with the street lamps (DayCycle drives their energy: dusk 1.25, night 2.4)
	var k := 1.0
	for l in level.lamp_lights:
		if is_instance_valid(l):
			k = l.light_energy / 1.25
			break
	_facade.emission_energy_multiplier = 1.3 * k


# --- materials ---------------------------------------------------------------------------------------------

func _materials() -> void:
	var tx := _facade_textures(int(style.get("seed", 1)))
	_facade = StandardMaterial3D.new()
	_facade.albedo_texture = tx[0]
	_facade.vertex_color_use_as_albedo = true
	_facade.emission_enabled = true
	_facade.emission_texture = tx[1]
	_facade.emission = Color.WHITE
	_facade.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY   # only the lit windows glow
	_facade.emission_energy_multiplier = 1.3
	_facade.roughness = 0.9
	_facade.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	_plain = StandardMaterial3D.new()
	_plain.vertex_color_use_as_albedo = true
	_plain.roughness = 0.92
	_roof = StandardMaterial3D.new()
	_roof.vertex_color_use_as_albedo = true
	_roof.roughness = 0.85


## Facade texture: TILES x TILES window bays (one storey high each), and the matching glow of the windows
## that are lit at night (about one in four, in warm lamp colours).
static func _facade_textures(seed_: int) -> Array:
	var px := 64
	var n := px * TILES
	var alb := Image.create(n, n, false, Image.FORMAT_RGB8)
	var emi := Image.create(n, n, false, Image.FORMAT_RGB8)
	alb.fill(Color(0.64, 0.62, 0.59))
	emi.fill(Color.BLACK)
	var r := RandomNumberGenerator.new()
	r.seed = seed_
	var warm := [Color(1.0, 0.7, 0.36), Color(1.0, 0.8, 0.5), Color(0.95, 0.6, 0.3)]
	for by in TILES:
		for bx in TILES:
			var x0 := bx * px
			var y0 := by * px
			alb.fill_rect(Rect2i(x0, y0, px, 4), Color(0.5, 0.48, 0.45))          # cornice at each storey
			var win := Rect2i(x0 + 20, y0 + 16, 24, 32)
			alb.fill_rect(win.grow(2), Color(0.46, 0.44, 0.42))                   # stone surround
			var lit := r.randf() < 0.24
			alb.fill_rect(win, Color(0.32, 0.25, 0.18) if lit else Color(0.1, 0.11, 0.13))
			alb.fill_rect(Rect2i(x0 + 31, y0 + 16, 2, 32), Color(0.36, 0.34, 0.32))   # mullion
			alb.fill_rect(Rect2i(x0 + 18, y0 + 49, 28, 3), Color(0.58, 0.56, 0.53))    # sill
			if lit:
				emi.fill_rect(win, (warm[r.randi() % warm.size()] as Color) * r.randf_range(0.55, 1.0))
				emi.fill_rect(Rect2i(x0 + 31, y0 + 16, 2, 32), Color.BLACK)
	alb.generate_mipmaps()
	emi.generate_mipmaps()
	return [ImageTexture.create_from_image(alb), ImageTexture.create_from_image(emi)]


# --- ways out of the map: streets, quays, railway lines ------------------------------------------------------

## Streets that reach the edge run on through the ring (kept free and paved); railway tracks that reach it
## are laid on into the ring.
func _ways_out() -> void:
	var b := level.bounds
	var out := EDGE + RING_DEPTH + 4.0
	for s in level.streets:
		var r := s as Rect2
		if r.position.x <= b.position.x + 1.0:
			_way(Rect2(b.position.x - out, r.position.y, out, r.size.y))
		if r.end.x >= b.end.x - 1.0:
			_way(Rect2(b.end.x, r.position.y, out, r.size.y))
		if r.position.y <= b.position.y + 1.0:
			_way(Rect2(r.position.x, b.position.y - out, r.size.x, out))
		if r.end.y >= b.end.y - 1.0:
			_way(Rect2(r.position.x, b.end.y, r.size.x, out))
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
			var a: Vector3 = tip
			var e: Vector3 = tip + dir * 74.0
			_clear.append(Rect2(minf(a.x, e.x) - 3.0, minf(a.z, e.z) - 3.0, absf(e.x - a.x) + 6.0,
					absf(e.z - a.z) + 6.0))


func _way(r: Rect2) -> void:
	_clear.append(r)
	level.ground(r, 0.03, "asphalt", 6.0, Color(0.85, 0.83, 0.8))


## The land (and the river) out past the stage's own ground (which reaches 60 m past the edge).
func _far_ground() -> void:
	var g: Array = style.get("ground", ["concrete", 6.0, Color(0.7, 0.68, 0.66)])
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
	if r.size.x > 0.5 and r.size.y > 0.5:
		level.ground(r, -0.02, String(g[0]), float(g[1]), g[2])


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
		level._slab(Vector3(r.get_center().x, -1.3, z + inward * 0.4), Vector3(r.size.x, 2.6, 0.8), "concrete", 3.0,
				Color(0.62, 0.6, 0.58), false)


# --- the ring -------------------------------------------------------------------------------------------

## A side's strip: [edge position, outward direction, along axis, along from, along to].
func _side(side: String, reach: float) -> Array:
	var b := level.bounds
	match side:
		"n":
			return [b.position.y, Vector3.FORWARD, Vector3.RIGHT, b.position.x - reach, b.end.x + reach]
		"s":
			return [b.end.y, Vector3.BACK, Vector3.RIGHT, b.position.x - reach, b.end.x + reach]
		"w":
			return [b.position.x, Vector3.LEFT, Vector3.BACK, b.position.y - EDGE + 1.0, b.end.y + EDGE - 1.0]
		_:
			return [b.end.x, Vector3.RIGHT, Vector3.BACK, b.position.y - EDGE + 1.0, b.end.y + EDGE - 1.0]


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


func _ring(side: String, kind: String) -> void:
	if kind == "none":
		return
	var sd := _side(side, EDGE + RING_DEPTH)
	var rows: Array
	match kind:
		"city":
			rows = [[12.0, 16.0, 4, 7], [12.0, 18.0, 4, 8], [14.0, 18.0, 5, 9]]
		"houses":
			rows = [[8.0, 10.0, 2, 3], [8.0, 10.0, 2, 3], [8.0, 12.0, 2, 4], [8.0, 10.0, 2, 3]]
		"industry":
			rows = [[16.0, 28.0, 3, 5], [20.0, 32.0, 3, 6]]
		_:
			rows = []
	var d := EDGE
	for row in rows:
		var depth := snappedf(rng.randf_range(row[0], row[1]), BAY)
		if d + depth > EDGE + RING_DEPTH:
			break
		_row(sd, kind, d, depth, row[2], row[3])
		d += depth + rng.randf_range(5.0, 9.0)
	if kind == "open" or kind == "houses":
		_trees(sd, 0.55 if kind == "open" else 0.18)
	if kind == "open":
		_scatter_houses(sd)


## One row of buildings along a side, `d` metres out, `depth` deep, `s0`-`s1` storeys high.
func _row(sd: Array, kind: String, d: float, depth: float, s0: int, s1: int) -> void:
	var s := float(sd[3]) + rng.randf_range(0.0, 6.0)
	var count := 0
	var block := rng.randi_range(3, 5)
	while s < float(sd[4]):
		var w: float
		match kind:
			"industry":
				w = BAY * rng.randi_range(6, 12)
			"houses":
				w = BAY * rng.randi_range(2, 3)
			_:
				w = BAY * rng.randi_range(3, 5)
		var c := _at(sd, d + depth * 0.5, s + w * 0.5)
		var rot := 0.0 if absf((sd[2] as Vector3).x) > 0.5 else PI * 0.5
		if _free(c, w, depth, rot):
			match kind:
				"industry":
					_hall(c, rot, w, depth, rng.randf_range(9.0, 15.0), false)
					if rng.randf() < 0.35:
						_chimney(_at(sd, d + depth + 4.0, s + rng.randf_range(2.0, w - 2.0)),
								rng.randf_range(1.2, 2.0), rng.randf_range(24.0, 40.0), false)
				"houses":
					_house(c, rot, w, depth, rng.randi_range(s0, s1), false)
				_:
					_block(c, rot, w, depth, rng.randi_range(s0, s1), "city", false)
		s += w
		count += 1
		# a side street every few buildings (and detached houses stand apart)
		if kind == "houses":
			s += rng.randf_range(3.0, 7.0)
		elif count % block == 0:
			s += rng.randf_range(7.0, 10.0)
			block = rng.randi_range(3, 5)
		elif kind == "industry":
			s += rng.randf_range(5.0, 12.0)


func _trees(sd: Array, density: float) -> void:
	var s := float(sd[3])
	while s < float(sd[4]):
		s += rng.randf_range(4.0, 9.0) / density
		var p := _at(sd, rng.randf_range(EDGE + 2.0, EDGE + RING_DEPTH + 30.0), s)
		if _free(p, 3.0, 3.0, 0.0):
			_tree(p, rng.randf_range(7.0, 13.0), false)
			# often in small groups
			for i in rng.randi_range(0, 3):
				var q := p + Vector3(rng.randf_range(-6, 6), 0, rng.randf_range(-6, 6))
				if _free(q, 3.0, 3.0, 0.0):
					_tree(q, rng.randf_range(6.0, 12.0), false)


func _scatter_houses(sd: Array) -> void:
	var s := float(sd[3])
	while s < float(sd[4]):
		s += rng.randf_range(26.0, 50.0)
		var w := BAY * rng.randi_range(2, 3)
		var c := _at(sd, rng.randf_range(EDGE + 8.0, EDGE + RING_DEPTH - 6.0), s)
		var rot := 0.0 if absf((sd[2] as Vector3).x) > 0.5 else PI * 0.5
		if _free(c, w, 8.0, rot):
			_house(c, rot, w, 8.0, rng.randi_range(1, 2), false)


## Nothing may stand on the map, on a way out of it, on the river or on another building.
func _free(c: Vector3, w: float, d: float, rot: float) -> bool:
	var ex := w if rot == 0.0 else d
	var ez := d if rot == 0.0 else w
	var r := Rect2(c.x - ex * 0.5, c.z - ez * 0.5, ex, ez)
	if r.intersects(level.bounds.grow(EDGE - 1.0)):
		return false
	for k in _clear:
		if r.intersects(k):
			return false
	for f in level._footprints:
		if r.intersects((f as Rect2).grow(1.0)):
			return false
	_clear.append(r.grow(0.6))
	return true


# --- the skyline ----------------------------------------------------------------------------------------

func _skyline(side: String, kind: String) -> void:
	if kind == "none":
		return
	var b := level.bounds
	var sd := _side(side, FAR_TO)
	if side == "w" or side == "e":
		sd[3] = b.position.y - FAR_FROM + 10.0
		sd[4] = b.end.y + FAR_FROM - 10.0
	var rot := 0.0 if absf((sd[2] as Vector3).x) > 0.5 else PI * 0.5
	var river: Rect2 = style.get("river", Rect2())
	var s := float(sd[3])
	while s < float(sd[4]):
		var d := rng.randf_range(FAR_FROM, FAR_TO - 30.0)
		if river.size.y > 0.0 and absf(_at(sd, d, s).z - river.get_center().y) < river.size.y * 0.5 + 40.0:
			s += 30.0   # leave the river's valley open
			continue
		match kind:
			"industry":
				var w := BAY * rng.randi_range(9, 18)
				var c := _at(sd, d, s + w * 0.5)
				var roll := rng.randf()
				if roll < 0.5:
					_hall(c, rot, w, BAY * rng.randi_range(6, 9), rng.randf_range(12.0, 20.0), true)
				elif roll < 0.72:
					_gasholder(c, rng.randf_range(10.0, 15.0), rng.randf_range(18.0, 28.0))
				else:
					_block(c, rot, BAY * rng.randi_range(5, 8), BAY * 5, rng.randi_range(4, 7), "industry", true)
				for i in rng.randi_range(0, 2):
					_chimney(_at(sd, d + rng.randf_range(-12.0, 20.0), s + rng.randf_range(0.0, w)),
							rng.randf_range(1.8, 3.2), rng.randf_range(40.0, 75.0), true)
				s += w + rng.randf_range(6.0, 18.0)
			"town":
				var w := BAY * rng.randi_range(3, 6)
				var c := _at(sd, d, s + w * 0.5)
				if rng.randf() < 0.12:
					_church(c, rng.randf_range(26.0, 38.0))
				else:
					_house(c, rot, w, BAY * rng.randi_range(2, 3), rng.randi_range(2, 4), true)
				if rng.randf() < 0.5:
					_tree(_at(sd, d + rng.randf_range(-14.0, 14.0), s), rng.randf_range(9.0, 15.0), true)
				s += w + rng.randf_range(4.0, 16.0)
			_:
				var w := BAY * rng.randi_range(4, 9)
				var c := _at(sd, d, s + w * 0.5)
				if rng.randf() < 0.16:
					_tower(c, BAY * rng.randi_range(3, 4), rng.randi_range(14, 26))
				else:
					_block(c, rot, w, BAY * rng.randi_range(4, 7), rng.randi_range(5, 12), "city", true)
				if rng.randf() < 0.08:
					_chimney(_at(sd, d + 20.0, s), rng.randf_range(1.6, 2.4), rng.randf_range(36.0, 55.0), true)
				s += w + rng.randf_range(2.0, 14.0)


# --- pieces ---------------------------------------------------------------------------------------------

func _begin(c: Vector3, rot: float, far: bool) -> void:
	var key := "%s %d %d" % ["far" if far else "ring", floori(c.x / CHUNK), floori(c.z / CHUNK)]
	if not _chunks.has(key):
		_chunks[key] = {"center": Vector3((floori(c.x / CHUNK) + 0.5) * CHUNK, 0.0, (floori(c.z / CHUNK) + 0.5) * CHUNK),
			"far": far}
	_cur = _chunks[key]
	_xf = Transform3D(Basis(Vector3.UP, rot), c - (_cur.center as Vector3))
	_uo = Vector2(rng.randi_range(0, TILES - 1), rng.randi_range(0, TILES - 1)) / float(TILES)
	pieces += 1


func _surface(kind: String) -> SurfaceTool:
	if not _cur.has(kind):
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		_cur[kind] = st
	return _cur[kind]


## A quad (bottom-left, bottom-right, top-right, top-left seen from outside) or a triangle (bottom-left,
## bottom-right, top) in the piece's own space. `out` points away from the piece: the face is turned to it.
func _emit(kind: String, pts: Array, uvs: Array, col: Color, out: Vector3) -> void:
	var st := _surface(kind)
	var w: Array[Vector3] = []
	for p in pts:
		w.append(_xf * (p as Vector3))
	var n := (w[1] - w[0]).cross(w[pts.size() - 1] - w[0]).normalized()
	var order: Array = [0, 2, 1, 0, 3, 2] if pts.size() == 4 else [0, 2, 1]
	if n.dot(_xf.basis * out) < 0.0:
		n = -n
		order = [0, 1, 2, 0, 2, 3] if pts.size() == 4 else [0, 1, 2]
	for i in order:
		st.set_normal(n)
		st.set_color(col)
		st.set_uv(uvs[i])
		st.add_vertex(w[i])


## A vertical wall from a to b (bottom edge, piece space) between heights y0 and y1.
func _wall(kind: String, a: Vector3, b: Vector3, y0: float, y1: float, col: Color) -> void:
	var l := a.distance_to(b) / (BAY * TILES)
	var v0 := _uo.y - y0 / (STOREY * TILES)
	var v1 := _uo.y - y1 / (STOREY * TILES)
	var out := (a + b) * 0.5
	out.y = 0.0
	_emit(kind, [a + Vector3(0, y0, 0), b + Vector3(0, y0, 0), b + Vector3(0, y1, 0), a + Vector3(0, y1, 0)],
			[Vector2(_uo.x, v0), Vector2(_uo.x + l, v0), Vector2(_uo.x + l, v1), Vector2(_uo.x, v1)], col, out)


const _UV4 := [Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO]


## A box: walls of `kind` (facade or plain), a flat top of `top` (roof, plain or "" for none).
func _box(sx: float, sz: float, y0: float, y1: float, kind: String, top: String, col: Color, top_col: Color,
		at := Vector3.ZERO) -> void:
	var hx := sx * 0.5
	var hz := sz * 0.5
	var c := [Vector3(-hx, 0, hz), Vector3(hx, 0, hz), Vector3(hx, 0, -hz), Vector3(-hx, 0, -hz)]
	for i in 4:
		_wall(kind, at + c[i], at + c[(i + 1) % 4], y0, y1, col)
	if top != "":
		var y := Vector3(0, y1, 0)
		_emit(top, [at + c[0] + y, at + c[1] + y, at + c[2] + y, at + c[3] + y], _UV4, top_col, Vector3.UP)


## A gabled roof over a w x d footprint (ridge along x) from height h, rh high, with its two gables.
func _gable_roof(w: float, d: float, h: float, rh: float, wall_col: Color, roof_col: Color) -> void:
	var hx := w * 0.5 + 0.4
	var hz := d * 0.5 + 0.4
	var t := h + rh
	_emit("roof", [Vector3(-hx, h, hz), Vector3(hx, h, hz), Vector3(hx, t, 0), Vector3(-hx, t, 0)], _UV4, roof_col,
			Vector3(0, 1, 1))
	_emit("roof", [Vector3(hx, h, -hz), Vector3(-hx, h, -hz), Vector3(-hx, t, 0), Vector3(hx, t, 0)], _UV4, roof_col,
			Vector3(0, 1, -1))
	var gx := w * 0.5
	var gz := d * 0.5
	_emit("plain", [Vector3(gx, h, gz), Vector3(gx, h, -gz), Vector3(gx, t, 0)], [Vector2.ZERO, Vector2.ZERO,
			Vector2.ZERO], wall_col, Vector3.RIGHT)
	_emit("plain", [Vector3(-gx, h, -gz), Vector3(-gx, h, gz), Vector3(-gx, t, 0)], [Vector2.ZERO, Vector2.ZERO,
			Vector2.ZERO], wall_col, Vector3.LEFT)


## An n-sided prism (chimney, tower, gas holder): radius r from y0 to y1, capped.
func _prism(r: float, y0: float, y1: float, n: int, col: Color, cap_col: Color, at := Vector3.ZERO) -> void:
	for i in n:
		var a0 := TAU * i / n
		var a1 := TAU * (i + 1) / n
		var pa := at + Vector3(cos(a1), 0, sin(a1)) * r
		var pb := at + Vector3(cos(a0), 0, sin(a0)) * r
		_wall("plain", pa, pb, y0, y1, col)
		_emit("plain", [pb + Vector3(0, y1, 0), pa + Vector3(0, y1, 0), at + Vector3(0, y1, 0)],
				[Vector2.ZERO, Vector2.ZERO, Vector2.ZERO], cap_col, Vector3.UP)


## A cone (tree crown, spire): radius r at y0, apex at y1.
func _cone(r: float, y0: float, y1: float, n: int, col: Color, at := Vector3.ZERO) -> void:
	for i in n:
		var a0 := TAU * i / n
		var a1 := TAU * (i + 1) / n
		var pa := at + Vector3(cos(a1), 0, sin(a1)) * r + Vector3(0, y0, 0)
		var pb := at + Vector3(cos(a0), 0, sin(a0)) * r + Vector3(0, y0, 0)
		var mid := (pa + pb) * 0.5 - at
		mid.y = 0.0
		_emit("plain", [pa, pb, at + Vector3(0, y1, 0)], [Vector2.ZERO, Vector2.ZERO, Vector2.ZERO], col,
				mid + Vector3(0, r * 0.5, 0))


func _pick(list: Array) -> Color:
	return list[rng.randi() % list.size()]


## A block of flats or offices: facade walls, a flat roof, now and then a stair house or a water tank on it.
func _block(c: Vector3, rot: float, w: float, d: float, storeys: int, palette: String, far: bool) -> void:
	_begin(c, rot, far)
	var col := _pick(WALLS[palette]) * rng.randf_range(0.9, 1.08)
	var h := storeys * STOREY + 0.8
	var roof := _pick(ROOFS)
	_box(w, d, 0.0, h, "facade", "roof", col, roof)
	if rng.randf() < 0.45:
		var rx := rng.randf_range(-w * 0.3, w * 0.3)
		var rz := rng.randf_range(-d * 0.25, d * 0.25)
		_box(rng.randf_range(3.0, 5.0), rng.randf_range(3.0, 4.5), h, h + rng.randf_range(2.2, 3.2), "plain", "roof",
				col * 0.85, roof, Vector3(rx, 0, rz))
	if rng.randf() < 0.3:
		_prism(0.35, h, h + 2.4, 4, col * 0.7, roof, Vector3(rng.randf_range(-w * 0.4, w * 0.4), 0, -d * 0.3))


## A house: facade walls, a gabled roof and a chimney.
func _house(c: Vector3, rot: float, w: float, d: float, storeys: int, far: bool) -> void:
	_begin(c, rot, far)
	var col := _pick(WALLS["houses"]) * rng.randf_range(0.9, 1.08)
	var h := storeys * STOREY + 0.4
	var roof := _pick(ROOFS) * Color(1.15, 1.0, 0.95)
	_box(w, d, 0.0, h, "facade", "", col, roof)
	_gable_roof(w, d, h, d * rng.randf_range(0.3, 0.45), col, roof)
	if rng.randf() < 0.7:
		_box(0.8, 0.8, h, h + d * 0.45 + 0.8, "plain", "plain", col * 0.75, roof,
				Vector3(rng.randf_range(-w * 0.35, w * 0.35), 0, rng.randf_range(-d * 0.2, d * 0.2)))


## A works hall: plain brick walls with a band of windows high up, a gabled roof.
func _hall(c: Vector3, rot: float, w: float, d: float, h: float, far: bool) -> void:
	_begin(c, rot, far)
	var col := _pick(WALLS["industry"]) * rng.randf_range(0.9, 1.1)
	var roof := _pick(ROOFS) * 0.9
	var band := h - STOREY - 0.6
	_box(w, d, 0.0, band, "plain", "", col, roof)
	_box(w, d, band, h, "facade", "", col * 1.05, roof)
	_gable_roof(w, d, h, minf(d * 0.22, 6.0), col, roof)


func _chimney(p: Vector3, r: float, h: float, far: bool) -> void:
	if not far and not _free(p, r * 2.0, r * 2.0, 0.0):
		return
	_begin(p, 0.0, far)
	var brick := Color(0.46, 0.3, 0.25) * rng.randf_range(0.85, 1.05)
	_prism(r * 1.3, 0.0, h * 0.08, 8, brick * 0.8, brick * 0.6)
	_prism(r, 0.0, h, 8, brick, Color(0.08, 0.07, 0.07))
	_prism(r * 1.12, h - 1.6, h - 0.8, 8, brick * 0.6, brick * 0.5)


func _gasholder(p: Vector3, r: float, h: float) -> void:
	_begin(p, 0.0, true)
	var metal := Color(0.42, 0.44, 0.45) * rng.randf_range(0.85, 1.05)
	_prism(r, 0.0, h, 16, metal, metal * 0.8)


func _tower(c: Vector3, w: float, storeys: int) -> void:
	_begin(c, 0.0, true)
	var col := _pick(WALLS["city"]) * rng.randf_range(0.85, 1.0)
	var h := storeys * STOREY
	var roof := _pick(ROOFS)
	_box(w + BAY, w + BAY, 0.0, h * 0.35, "facade", "roof", col, roof)
	_box(w, w, h * 0.35, h, "facade", "roof", col * 1.04, roof)
	if rng.randf() < 0.5:
		_cone(w * 0.35, h, h + rng.randf_range(8.0, 16.0), 4, roof)   # a spire on the Directorate's towers
	else:
		_prism(0.25, h, h + rng.randf_range(6.0, 12.0), 4, Color(0.2, 0.2, 0.2), Color(0.2, 0.2, 0.2))   # a mast


func _church(c: Vector3, h: float) -> void:
	_begin(c, 0.0, true)
	var col := Color(0.7, 0.66, 0.6) * rng.randf_range(0.9, 1.05)
	var roof := Color(0.26, 0.3, 0.28)
	_box(10.0, 18.0, 0.0, 9.0, "plain", "", col, roof, Vector3(0, 0, 6))
	_box(6.0, 6.0, 0.0, h, "plain", "roof", col, roof)
	_cone(3.6, h, h + h * 0.4, 8, roof)


func _tree(p: Vector3, h: float, far: bool) -> void:
	_begin(p, rng.randf() * TAU, far)
	var col := _pick(TREE) * rng.randf_range(0.85, 1.15)
	_prism(0.25, 0.0, h * 0.3, 4, Color(0.22, 0.17, 0.13), col)
	_cone(h * rng.randf_range(0.22, 0.3), h * 0.22, h, 7, col)
	_cone(h * 0.2, h * 0.55, h * 1.06, 7, col * 1.1)


# --- building the meshes ----------------------------------------------------------------------------------

func _commit() -> void:
	var mats := {"facade": _facade, "plain": _plain, "roof": _roof}
	for key in _chunks:
		var c: Dictionary = _chunks[key]
		var mesh := ArrayMesh.new()
		for kind in ["facade", "plain", "roof"]:
			if c.has(kind):
				(c[kind] as SurfaceTool).commit(mesh)
				mesh.surface_set_material(mesh.get_surface_count() - 1, mats[kind])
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


## Two ridges of hills on the horizon (the far one higher and paler), moved with the camera so they stay
## at the horizon like the sky; coloured from the fog and the sky in _process. In the city style some
## distant roofs stand on the near ridge.
func _horizon() -> void:
	var amp := float(style.get("hills", 1.0))
	var city := String(style.get("far", "city")) in ["city", "industry"]
	var noise := FastNoiseLite.new()
	noise.seed = rng.randi()
	noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	noise.fractal_octaves = 4
	noise.frequency = 1.0
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var seg := 720
	for layer in 2:
		var r := HORIZON_R - 10.0 * layer
		var roof_h := 0.0
		var roof_left := 0
		for i in seg:
			var a0 := TAU * i / seg
			var a1 := TAU * (i + 1) / seg
			var am := (a0 + a1) * 0.5
			var sx := cos(am) * (5.0 if layer == 0 else 8.0)
			var sz := sin(am) * (5.0 if layer == 0 else 8.0)
			var n01 := noise.get_noise_3d(sx, sz, layer * 7.0) * 0.5 + 0.5
			var h := (14.0 + 34.0 * n01) * amp if layer == 0 else (4.0 + 20.0 * n01) * amp
			if city and layer == 1:
				# distant rooftops: runs of flat tops at a few heights
				if roof_left <= 0:
					roof_left = rng.randi_range(2, 9)
					roof_h = rng.randf_range(4.0, 16.0) if rng.randf() < 0.7 else 0.0
				roof_left -= 1
				h = maxf(h * 0.6, roof_h)
			var p0 := Vector3(cos(a0), 0, sin(a0)) * r
			var p1 := Vector3(cos(a1), 0, sin(a1)) * r
			var pts := [p0 + Vector3(0, -60, 0), p1 + Vector3(0, -60, 0), p1 + Vector3(0, h, 0), p0 + Vector3(0, h, 0)]
			for k in [0, 2, 1, 0, 3, 2]:
				st.set_uv(Vector2(float(layer), 0.0))
				st.set_normal(-(pts[k] as Vector3).normalized())
				st.add_vertex(pts[k])
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, shadows_disabled;
uniform vec3 haze : source_color = vec3(0.42, 0.34, 0.36);
uniform vec3 far_col : source_color = vec3(0.4, 0.3, 0.3);
uniform vec3 near_col : source_color = vec3(0.3, 0.24, 0.25);
varying float vy;
varying float layer;
void vertex() {
	vy = VERTEX.y;
	layer = UV.x;
}
void fragment() {
	vec3 top = mix(far_col, near_col, layer);
	ALBEDO = mix(haze, top, smoothstep(-6.0, 22.0, vy));
}
"""
	_hill_mat = ShaderMaterial.new()
	_hill_mat.shader = sh
	_hills = MeshInstance3D.new()
	_hills.mesh = st.commit()
	_hills.material_override = _hill_mat
	_hills.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_hills.extra_cull_margin = 16384.0
	add_child(_hills)
