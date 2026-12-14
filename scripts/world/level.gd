class_name Level
extends Node3D
## Builds the city of Kaldor from the generated props: streets, plazas, the
## four outposts, the walled Ministry district, collision and the A* grid
## used by the AI. The layout is deterministic (fixed random seed).
## The other stages (stages/*_level.gd) extend this class and build their own maps with the same
## helpers; they set the instance values below (half size, streets, spawn points, start).

const HALF := 112.0
const NAV_CELL := 2.0
const AGENT_PAD := 0.55

## Areas that must stay free of buildings: Rect2(x_min, z_min, width, depth).
const OPEN := [
	Rect2(-10, -62, 20, 184),    # Avenue of the Revolution (north-south)
	Rect2(-112, 31, 224, 18),    # Market Street (east-west)
	Rect2(-112, -34, 224, 18),   # Foundry Street (east-west)
	Rect2(-28, -6, 56, 34),      # Unity Plaza
	Rect2(-32, 76, 64, 40),      # rebel camp
	Rect2(-55, -34, 11, 83),     # west alley
	Rect2(44, -34, 11, 83),      # east alley
	Rect2(-94, 22, 36, 36),      # West Checkpoint
	Rect2(58, 22, 36, 36),       # East Checkpoint
	Rect2(-94, -43, 36, 36),     # Labor Camp 7
	Rect2(58, -43, 36, 36),      # Iron Guard Barracks
	Rect2(-66, -114, 132, 60),   # Ministry district (walled)
]
const STREETS := [
	Rect2(-10, -54, 20, 130), Rect2(-112, 31, 224, 18), Rect2(-112, -34, 224, 18),
	Rect2(-55, -16, 11, 47), Rect2(44, -16, 11, 47),
]
const BASES := [
	{"id": "west", "name": "West Checkpoint", "pos": Vector3(-76, 0, 40), "commander": "Captain Hessler",
		"kind": "checkpoint"},
	{"id": "east", "name": "East Checkpoint", "pos": Vector3(76, 0, 40), "commander": "Captain Ostrova",
		"kind": "checkpoint"},
	{"id": "camp", "name": "Labor Camp 7", "pos": Vector3(-76, 0, -25), "commander": "Commissar Dragan",
		"kind": "camp"},
	{"id": "barracks", "name": "Iron Guard Barracks", "pos": Vector3(76, 0, -25), "commander": "Colonel Brandt",
		"kind": "barracks"},
]
const SPAWNS := [
	Vector3(-104, 0, 40), Vector3(104, 0, 40), Vector3(-104, 0, -25), Vector3(104, 0, -25),
	Vector3(-49, 0, -28), Vector3(49, 0, -28), Vector3(0, 0, -47),
]
const PLAYER_START := Vector3(0, 0, 96)
const MINISTRY_POS := Vector3(0, 0, -99)
const STATUE_POS := Vector3(0, 0, -72)
const GATE_POS := Vector3(0, 0, -55)

const FILL_BUILDINGS := ["bld_block_a", "bld_block_b", "bld_block_c", "bld_house_a", "bld_house_b",
	"bld_house_c", "bld_shop"]

## Rough sizes of the newer props, used as grey stand-in boxes if a model file is missing.
const PLACEHOLDER := {
	"factory_hall": Vector3(30, 12, 18), "smokestack": Vector3(3.2, 28, 3.2), "blast_furnace": Vector3(10, 24, 10),
	"pipe_rack": Vector3(12, 5.5, 2), "rail_track": Vector3(12, 0.2, 2.8), "rail_wagon": Vector3(10, 3.8, 3),
	"coal_pile": Vector3(7, 2.6, 6), "steel_beams": Vector3(6, 1.2, 2), "prison_wall": Vector3(10, 7, 0.8),
	"prison_gate": Vector3(16, 9, 6), "cell_block": Vector3(24, 11, 10), "searchlight": Vector3(1, 1.4, 1),
	"barbed_fence": Vector3(6, 2.6, 0.3), "guard_house": Vector3(5, 3.6, 4), "kennel": Vector3(6, 2, 4),
	"radio_house": Vector3(36, 16, 20), "radio_mast": Vector3(3, 40, 3), "relay_station": Vector3(6, 4, 5),
	"billboard": Vector3(6.4, 6, 0.5), "tram": Vector3(12, 3.4, 2.6), "kiosk": Vector3(2.6, 3, 2.6),
	"balloon": Vector3(5, 8, 14), "winch": Vector3(2.6, 3.2, 7),
}
const NO_COLLISION := ["rail_track", "searchlight", "balloon"]

## Ministry steps (Kaldor only): units climb them in Unit._physics_process.
static var steps := true

var half := HALF
var streets: Array = STREETS
var spawns: Array = SPAWNS
var player_start := PLAYER_START
## Areas drawn on the minimap under the buildings: [Rect2, Color]
var map_areas: Array = []
## City fill: buildings never overlap these rects and turn their fronts towards the facing rects.
var open_rects: Array = OPEN
var facing_rects: Array = STREETS + [OPEN[3], OPEN[4]]
var fill_names: Array = FILL_BUILDINGS
var astar := AStarGrid2D.new()
var nav_size := 0
var rng := RandomNumberGenerator.new()
var props_root: Node3D
var body: StaticBody3D
var gate_doors: Array[Node3D] = []
var gate_body: StaticBody3D
var statue_pivot: Node3D
var regime_banners: Array[Sprite3D] = []
var posters: Array[Sprite3D] = []
var buildings: Array = []        # {node, pos, rot, size: Vector2 (x, z extent), h, name}
var speakers: Array = []         # {node, pos, active}
var ground_mats: Array[StandardMaterial3D] = []
var lamp_lights: Array[OmniLight3D] = []
var ministry_flags: Array[Node3D] = []
var _lit_mats: Array[StandardMaterial3D] = []
var barrel_spots: Array[Vector3] = []
var tower_spots: Array[Vector3] = []   # standing watchtowers (snipers stand on their platforms)
var towers: Array[Watchtower] = []
var destructibles: Array = []   # Destructible: loudspeakers, billboards, doors, winches ...
var gate_open := false
var gate_pos := GATE_POS         # the stage's gate (Kaldor: the Ministry gate)
var _scenes: Dictionary = {}
var _footprints: Array = []   # [Rect2] of placed buildings
var _gate_cells: Array[Vector2i] = []
var _tex: Dictionary = {}


func build() -> void:
	_init_world(HALF, 1917)
	steps = true
	map_areas = [[Rect2(-66, -114, 132, 60), Color(0.32, 0.1, 0.09, 0.55)],
		[Rect2(-28, -6, 56, 34), Color(0.3, 0.28, 0.27, 0.9)], [Rect2(-20, -108, 40, 21), Color(0.45, 0.12, 0.1)]]
	_ground()
	_ministry_district()
	_camp()
	_plaza()
	for b in BASES:
		_base_decor(b)
	_fill_city()
	_street_props()
	_loudspeakers()
	_bounds()


## Empty map of the given half size: props root, collision body, navigation grid.
func _init_world(h: float, seed_: int) -> void:
	half = h
	rng.seed = seed_
	props_root = Node3D.new()
	props_root.name = "Props"
	add_child(props_root)
	body = StaticBody3D.new()
	body.name = "Collision"
	body.collision_layer = 1
	add_child(body)
	nav_size = int(half * 2.0 / NAV_CELL)
	astar.region = Rect2i(0, 0, nav_size, nav_size)
	astar.cell_size = Vector2(NAV_CELL, NAV_CELL)
	astar.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	astar.default_compute_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	astar.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	astar.update()


## Gate state for the minimap: [Rect2, open] or [] if the map has no gate.
func map_gate() -> Array:
	if gate_doors.is_empty() and gate_body == null:
		return []
	return [Rect2(gate_pos.x - 5, gate_pos.z - 1, 10, 2), gate_body == null]


# --- helpers ----------------------------------------------------------------------------------------

func scene(n: String) -> PackedScene:
	if not _scenes.has(n):
		var path := "res://assets/models/%s.glb" % n
		_scenes[n] = load(path) if ResourceLoader.exists(path) else _placeholder(n)
	return _scenes[n]


## A grey box of the prop's size, for a model that has not been generated yet.
func _placeholder(n: String) -> PackedScene:
	var size: Vector3 = PLACEHOLDER.get(n, Vector3(2, 2, 2))
	var root := Node3D.new()
	root.name = n
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.position.y = size.y * 0.5
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.45, 0.43, 0.42)
	mi.material_override = m
	root.add_child(mi)
	mi.owner = root
	var ps := PackedScene.new()
	ps.pack(root)
	root.free()
	return ps


func tex(n: String) -> Texture2D:
	if not _tex.has(n):
		var path := "res://assets/textures/%s.png" % n
		var fallback := {"concrete": "asphalt", "gravel": "dirt", "billboard_0": "poster_0", "billboard_1": "poster_1"}
		if not ResourceLoader.exists(path):
			path = "res://assets/textures/%s.png" % fallback.get(n, "asphalt")
		_tex[n] = load(path)
	return _tex[n]


## Fine surface grain for the props' plain colours: plaster, stone, wood and painted metal get a
## faint mottling and tiny bumps (object-space triplanar detail maps), from Medium quality up.
func surface_detail(inst: Node) -> void:
	if Settings.quality < 1:
		return
	for mi in inst.find_children("*", "MeshInstance3D", true, false):
		var m := (mi as MeshInstance3D).mesh
		if m == null:
			continue
		for i in m.get_surface_count():
			var mat := m.surface_get_material(i) as StandardMaterial3D
			if mat == null or mat.has_meta("detail"):
				continue
			mat.set_meta("detail", true)
			if mat.emission_enabled or mat.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
				continue   # lamps, windows that light up, flags and posters stay clean
			var metal := mat.metallic > 0.4
			mat.texture_repeat = true   # glTF palettes come in clamped; the detail maps must tile
			mat.detail_enabled = true
			mat.detail_uv_layer = BaseMaterial3D.DETAIL_UV_2
			mat.uv2_triplanar = true
			mat.uv2_world_triplanar = false
			mat.uv2_triplanar_sharpness = 6.0
			mat.uv2_scale = Vector3.ONE * (1.4 if metal else 0.7)
			mat.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL
			mat.detail_albedo = _detail_tex("albedo_metal" if metal else "albedo")
			mat.detail_normal = _detail_tex("normal")


func _detail_tex(kind: String) -> Texture2D:
	if _tex.has("detail_" + kind):
		return _tex["detail_" + kind]
	var n := FastNoiseLite.new()
	n.seed = 7 if kind == "normal" else 3
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.fractal_type = FastNoiseLite.FRACTAL_FBM
	n.fractal_octaves = 5
	n.frequency = 0.03 if kind == "normal" else 0.018
	var t := NoiseTexture2D.new()
	t.width = 256
	t.height = 256
	t.seamless = true
	t.noise = n
	if kind == "normal":
		t.as_normal_map = true
		t.bump_strength = 3.0
	else:
		var g := Gradient.new()
		var lo := 0.88 if kind == "albedo_metal" else 0.78
		g.set_color(0, Color(lo, lo * 0.98, lo * 0.96))
		g.set_color(1, Color(1, 1, 1))
		t.color_ramp = g
	_tex["detail_" + kind] = t
	return t


## Instances a prop, adds its collision boxes and marks the nav grid.
func place(n: String, pos: Vector3, rot_deg: float = 0.0, collide: bool = true, parent: Node3D = null) -> Node3D:
	var inst: Node3D = scene(n).instantiate()
	surface_detail(inst)
	(parent if parent else props_root).add_child(inst)
	inst.position = pos
	inst.rotation.y = deg_to_rad(rot_deg)
	if n.begins_with("flag_"):
		_play_flag(inst)
	if collide and AssetMeta.PROPS.has(n):
		for bx in AssetMeta.PROPS[n]["boxes"]:
			add_box(pos, rot_deg, Vector3(bx.c[0], bx.c[1], bx.c[2]), Vector3(bx.s[0], bx.s[1], bx.s[2]))
	elif collide and PLACEHOLDER.has(n) and not n in NO_COLLISION:
		var sz: Vector3 = PLACEHOLDER[n]
		add_box(pos, rot_deg, Vector3(0, sz.y * 0.5, 0), sz)
	return inst


## A watchtower the hero can bring down (see Watchtower); it keeps its own collision.
func add_tower(pos: Vector3) -> Watchtower:
	var w := Watchtower.new()
	w.name = "Watchtower%d" % towers.size()
	props_root.add_child(w)
	w.position = pos
	w.setup(self, scene("watchtower"))
	tower_spots.append(pos)
	towers.append(w)
	return w


## The standing watchtower whose platform is above `pos`, or null.
func tower_at(pos: Vector3) -> Watchtower:
	for w in towers:
		if is_instance_valid(w) and w.standing():
			var d := w.global_position - pos
			if d.x * d.x + d.z * d.z < 2.25:
				return w
	return null


# --- helpers for the stage maps (stages/*_level.gd) -----------------------------------------------------------

## Footprint (x, z extent) of a prop at a rotation, from its collision boxes or placeholder size.
func prop_size(n: String) -> Vector3:
	if AssetMeta.PROPS.has(n):
		var lo := Vector3(INF, INF, INF)
		var hi := -lo
		for bx in AssetMeta.PROPS[n]["boxes"]:
			var c := Vector3(bx.c[0], bx.c[1], bx.c[2])
			var sz := Vector3(bx.s[0], bx.s[1], bx.s[2]) * 0.5
			lo = Vector3(minf(lo.x, c.x - sz.x), minf(lo.y, c.y - sz.y), minf(lo.z, c.z - sz.z))
			hi = Vector3(maxf(hi.x, c.x + sz.x), maxf(hi.y, c.y + sz.y), maxf(hi.z, c.z + sz.z))
		return hi - lo
	return PLACEHOLDER.get(n, Vector3(4, 4, 4))


## A big building placed by hand: the city filler keeps clear of it, liberation lights its windows.
func add_building(n: String, pos: Vector3, rot: float) -> Node3D:
	var sz := prop_size(n)
	var w := sz.x
	var d := sz.z
	if absf(fmod(rot, 180.0)) == 90.0:
		w = sz.z
		d = sz.x
	_footprints.append(Rect2(pos.x - w / 2, pos.z - d / 2, w, d))
	var node := place(n, pos, rot)
	buildings.append({"node": node, "pos": pos, "rot": rot, "size": Vector2(w, d), "h": sz.y, "name": n})
	return node


## A propaganda loudspeaker the hero can knock down.
func add_speaker(pos: Vector3, rot: float) -> Node3D:
	var d := Destructible.create(self, "speaker", "loudspeaker", pos, rot, 150.0)
	speakers.append({"node": d, "pos": pos, "active": true, "ministry": false})
	return d


## A street lamp; every other one casts real light (the day cycle dims them in daylight).
func add_lamp(pos: Vector3, rot: float, lit: bool) -> void:
	place("lamp", pos, rot)
	if lit:
		var l := OmniLight3D.new()
		l.light_color = Color(1.0, 0.75, 0.45)
		l.light_energy = 1.6
		l.omni_range = 10.0
		l.position = pos + Basis(Vector3.UP, deg_to_rad(rot)) * Vector3(0, 4.9, 0.9)
		add_child(l)
		lamp_lights.append(l)


## Ground plane helper for the stages (public wrapper).
func ground(rect: Rect2, y: float, texture: String, tile: float, tint := Color.WHITE) -> void:
	_ground_plane(rect, y, texture, tile, tint)


## Everything the hero can strike that is not a unit.
func breakables() -> Array:
	return towers + destructibles


func add_box(pos: Vector3, rot_deg: float, center: Vector3, size: Vector3, target: StaticBody3D = null,
		mark_nav: bool = true) -> Array[Vector2i]:
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = size
	cs.shape = bs
	var basis := Basis(Vector3.UP, deg_to_rad(rot_deg))
	cs.transform = Transform3D(basis, pos + basis * center)
	(target if target else body).add_child(cs)
	var cells: Array[Vector2i] = []
	if mark_nav and size.y > 0.4:
		cells = _mark_rect(pos + basis * center, size, rot_deg, true)
	return cells


func _mark_rect(center: Vector3, size: Vector3, rot_deg: float, solid: bool) -> Array[Vector2i]:
	var cells: Array[Vector2i] = []
	var half := Vector2(size.x, size.z) * 0.5 + Vector2(AGENT_PAD, AGENT_PAD)
	var r := half.length()
	var a := -deg_to_rad(rot_deg)
	var c0 := world_to_cell(center - Vector3(r, 0, r))
	var c1 := world_to_cell(center + Vector3(r, 0, r))
	for x in range(maxi(c0.x, 0), mini(c1.x, nav_size - 1) + 1):
		for y in range(maxi(c0.y, 0), mini(c1.y, nav_size - 1) + 1):
			var w := cell_to_world(Vector2i(x, y)) - center
			var lx := w.x * cos(a) + w.z * sin(a)
			var lz := -w.x * sin(a) + w.z * cos(a)
			if absf(lx) <= half.x and absf(lz) <= half.y:
				astar.set_point_solid(Vector2i(x, y), solid)
				cells.append(Vector2i(x, y))
	return cells


func world_to_cell(p: Vector3) -> Vector2i:
	return Vector2i(floori((p.x + half) / NAV_CELL), floori((p.z + half) / NAV_CELL))


func cell_to_world(c: Vector2i) -> Vector3:
	return Vector3(c.x * NAV_CELL - half + NAV_CELL * 0.5, 0.0, c.y * NAV_CELL - half + NAV_CELL * 0.5)


func _solid(c: Vector2i) -> bool:
	if c.x < 0 or c.y < 0 or c.x >= nav_size or c.y >= nav_size:
		return true
	return astar.is_point_solid(c)


## True if a unit can walk straight from a to b.
func line_clear(a: Vector3, b: Vector3) -> bool:
	var d := Vector3(b.x - a.x, 0, b.z - a.z)
	var len := d.length()
	var steps := int(len / (NAV_CELL * 0.5)) + 1
	for i in range(1, steps):
		var p := a + d * (float(i) / steps)
		if _solid(world_to_cell(p)):
			return false
	return true


func _free_cell(c: Vector2i) -> Vector2i:
	if not _solid(c):
		return c
	for r in range(1, 6):
		for dx in range(-r, r + 1):
			for dy in range(-r, r + 1):
				var n := c + Vector2i(dx, dy)
				if not _solid(n):
					return n
	return c


func find_path(from: Vector3, to: Vector3) -> PackedVector3Array:
	var out := PackedVector3Array()
	var a := _free_cell(world_to_cell(from))
	var b := _free_cell(world_to_cell(to))
	if _solid(a) or _solid(b):
		return out
	var ids := astar.get_id_path(a, b, true)
	if ids.is_empty():
		return out
	# string pulling: keep only the waypoints needed to avoid walls
	var cur := from
	var i := 0
	while i < ids.size():
		var j := ids.size() - 1
		while j > i:
			if line_clear(cur, cell_to_world(ids[j])):
				break
			j -= 1
		var wp := cell_to_world(ids[j])
		out.append(wp)
		cur = wp
		i = j + 1
	if line_clear(cur, to):
		out.append(to)
	return out


## Height of the Ministry's front steps at p (0 elsewhere): four 0.4 m steps, each 1.6 m shallower
## than the one below, in front of the portico (see ministry() in tools/gen_props.py).
static func step_lift(p: Vector3) -> float:
	if not steps:
		return 0.0
	var z := p.z - MINISTRY_POS.z
	if absf(p.x - MINISTRY_POS.x) > 16.5 or z < 11.3 or z > 17.7:
		return 0.0
	return clampf(ceilf((17.7 - z) / 1.6), 0.0, 4.0) * 0.4


func is_open(p: Vector3) -> bool:
	return not _solid(world_to_cell(p))


# --- ground ---------------------------------------------------------------------------------------------

func _ground_plane(rect: Rect2, y: float, texture: String, tile: float, tint := Color.WHITE) -> void:
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = rect.size
	mi.mesh = pm
	var m := StandardMaterial3D.new()
	m.albedo_texture = tex(texture)
	m.albedo_color = tint
	m.roughness = 0.95
	m.uv1_scale = Vector3(rect.size.x / tile, rect.size.y / tile, 1.0)
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	m.set_meta("dry_color", tint)
	ground_mats.append(m)
	mi.material_override = m
	mi.position = Vector3(rect.position.x + rect.size.x * 0.5, y, rect.position.y + rect.size.y * 0.5)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


func _ground() -> void:
	_ground_plane(Rect2(-HALF - 60, -HALF - 60, HALF * 2 + 120, HALF * 2 + 120), 0.0, "cobblestone", 5.0,
			Color(0.85, 0.82, 0.8))
	for s in STREETS:
		_ground_plane(s, 0.03, "asphalt", 6.0)
	_ground_plane(Rect2(-28, -6, 56, 34), 0.06, "plaza_tiles", 8.0)
	_ground_plane(Rect2(-60, -110, 120, 54), 0.06, "plaza_tiles", 8.0, Color(0.9, 0.88, 0.86))
	_ground_plane(Rect2(-32, 76, 64, 40), 0.06, "dirt", 6.0, Color(0.72, 0.66, 0.6))
	for b in BASES:
		var p: Vector3 = b.pos
		_ground_plane(Rect2(p.x - 17, p.z - 17, 34, 34), 0.05, "dirt", 6.0, Color(0.68, 0.64, 0.6))


func _bounds() -> void:
	var e := half + 1.0
	for spec in [[Vector3(0, 5, -e), Vector3(half * 2 + 4, 10, 2)], [Vector3(0, 5, e), Vector3(half * 2 + 4, 10, 2)],
			[Vector3(-e, 5, 0), Vector3(2, 10, half * 2 + 4)], [Vector3(e, 5, 0), Vector3(2, 10, half * 2 + 4)]]:
		add_box(Vector3.ZERO, 0.0, spec[0], spec[1], null, false)


# --- districts ---------------------------------------------------------------------------------------------

func _ministry_district() -> void:
	place("ministry", MINISTRY_POS, 0.0)
	# walls around the district with a gate in the south wall
	for x in [-14.0, -24.0, -34.0, -44.0, -54.0, -64.0, 14.0, 24.0, 34.0, 44.0, 54.0, 64.0]:
		place("wall", Vector3(x, 0, GATE_POS.z), 0.0)
	for z in range(-60, -116, -10):
		place("wall", Vector3(-66, 0, z), 90.0)
		place("wall", Vector3(66, 0, z), 90.0)
	var g := place("gate", GATE_POS, 0.0)
	gate_doors = []
	for n in ["door_L", "door_R"]:
		var d := g.find_child(n, true, false) as Node3D
		if d:
			d.set_meta("y0", d.position.y)
			gate_doors.append(d)
	gate_body = StaticBody3D.new()
	gate_body.collision_layer = 1
	add_child(gate_body)
	_gate_cells = add_box(GATE_POS, 0.0, Vector3(0, 4, 0), Vector3(10.4, 8, 1.2), gate_body)
	# statue of the Supreme Director
	var st := place("statue", STATUE_POS, 0.0)
	var fig := st.find_child("figure", true, false) as Node3D
	if fig:
		statue_pivot = Node3D.new()
		fig.get_parent().add_child(statue_pivot)
		statue_pivot.position = Vector3(0, 3.25, 0)
		fig.reparent(statue_pivot, false)
		fig.position = Vector3(0, -3.25, 0)
	for x in [-30.0, 30.0]:
		add_tower(Vector3(x * 1.7, 0, -105))
		place("apc", Vector3(x, 0, -80), 90.0 if x < 0 else -90.0)
	for i in 6:
		var x := -20.0 + i * 8.0
		_banner(Vector3(x, 12.0, MINISTRY_POS.z + 9.15), 0.0, false)
	for side in [-1.0, 1.0]:
		place("lamp", Vector3(side * 12, 0, -64), 90.0 * -side)
		place("lamp", Vector3(side * 12, 0, -80), 90.0 * -side)
		place("sandbags", Vector3(side * 9, 0, -60), 180.0)
		ministry_flags.append(place("flag_regime", Vector3(side * 22, 0, -68), 0.0))
	for i in 4:
		barrel_spots.append(Vector3(rng.randf_range(-40, 40), 0, rng.randf_range(-90, -62)))


func _camp() -> void:
	var c := PLAYER_START
	for i in 5:
		var a := -0.9 + i * 0.45
		place("tent", c + Vector3(sin(a) * 18, 0, cos(a) * 9 + 3), rad_to_deg(a) + 180.0)
	place("campfire", c + Vector3(0, 0, 4))
	var fire := OmniLight3D.new()
	fire.light_color = Color(1.0, 0.55, 0.2)
	fire.light_energy = 3.0
	fire.omni_range = 12.0
	fire.position = c + Vector3(0, 1.5, 4)
	add_child(fire)
	var flick := fire.create_tween().set_loops()
	flick.tween_property(fire, "light_energy", 2.2, 0.17)
	flick.tween_property(fire, "light_energy", 3.3, 0.23)
	place("flag_rebel", c + Vector3(7, 0, 8))
	place("crate", c + Vector3(-10, 0, -4), 20.0)
	place("crate", c + Vector3(-11, 0, -2.8), 5.0)
	place("crate", c + Vector3(-10.4, 1, -3.4), 40.0, false)
	place("barricade", c + Vector3(-12, 0, -16), 0.0)
	place("barricade", c + Vector3(12, 0, -16), 0.0)
	place("car_wreck", c + Vector3(-20, 0, -14), 70.0)
	place("sandbags", c + Vector3(20, 0, -12), 10.0)


func _plaza() -> void:
	place("fountain", Vector3(0, 0, 11))
	for p in [Vector3(-20, 0, 0), Vector3(20, 0, 0), Vector3(-20, 0, 22), Vector3(20, 0, 22)]:
		place("tree_dead", p, rng.randf_range(0, 360))
	for p in [Vector3(-14, 0, 2), Vector3(14, 0, 2), Vector3(-14, 0, 20), Vector3(14, 0, 20)]:
		place("bench", p, 0.0 if p.z < 10 else 180.0)
	for p in [Vector3(-26, 0, -4), Vector3(26, 0, -4), Vector3(-26, 0, 26), Vector3(26, 0, 26)]:
		place("lamp", p, 45.0)
	place("apc", Vector3(18, 0, 8), 25.0)
	place("rubble", Vector3(-17, 0, 14), 30.0)
	barrel_spots.append(Vector3(-6, 0, 2))
	barrel_spots.append(Vector3(7, 0, 22))


func _base_decor(b: Dictionary) -> void:
	var p: Vector3 = b.pos
	var sx := -1.0 if p.x < 0 else 1.0   # outer side
	var kind: String = b.kind
	add_tower(p + Vector3(sx * 12, 0, -12))
	add_tower(p + Vector3(sx * 12, 0, 12))
	place("sandbags", p + Vector3(-sx * 12, 0, 6), 90.0 * sx)
	place("sandbags", p + Vector3(-sx * 12, 0, -6), 90.0 * sx)
	place("sandbags", p + Vector3(0, 0, 13), 0.0)
	place("booth", p + Vector3(-sx * 7, 0, -11), 0.0)
	place("hedgehog", p + Vector3(-sx * 15, 0, 13), 20.0)
	place("hedgehog", p + Vector3(-sx * 15, 0, -13), 50.0)
	place("crate", p + Vector3(sx * 6, 0, -9), 10.0)
	place("crate", p + Vector3(sx * 7.1, 0, -9.3), 35.0)
	if kind == "barracks":
		place("apc", p + Vector3(sx * 4, 0, 8), 0.0)
		place("tent", p + Vector3(sx * 8, 0, 2), 90.0)
	elif kind == "camp":
		for i in 3:
			place("barricade", p + Vector3(sx * 9, 0, -6 + i * 6), 90.0)
	else:
		place("barricade", p + Vector3(-sx * 4, 0, 14), 0.0)
	barrel_spots.append(p + Vector3(sx * 5, 0, 10))
	barrel_spots.append(p + Vector3(-sx * 9, 0, -4))


# --- city fill ------------------------------------------------------------------------------------------------

func _overlaps_open(r: Rect2) -> bool:
	for o in open_rects:
		if (o as Rect2).intersects(r):
			return true
	for f in _footprints:
		if (f as Rect2).intersects(r):
			return true
	return false


func _facing(center: Vector3) -> float:
	var best := INF
	var dir := Vector2(0, 1)
	for o in facing_rects:
		var r := o as Rect2
		var q := Vector2(clampf(center.x, r.position.x, r.end.x), clampf(center.z, r.position.y, r.end.y))
		var d := q.distance_to(Vector2(center.x, center.z))
		if d < best:
			best = d
			dir = q - Vector2(center.x, center.z)
	if absf(dir.x) > absf(dir.y):
		return 90.0 if dir.x > 0 else -90.0
	return 0.0 if dir.y > 0 else 180.0


func _fill_city() -> void:
	var offsets := [Vector2.ZERO, Vector2(3, 0), Vector2(-3, 0), Vector2(0, 3), Vector2(0, -3),
		Vector2(4, 4), Vector2(-4, 4), Vector2(4, -4), Vector2(-4, -4), Vector2(6, 0), Vector2(-6, 0),
		Vector2(0, 6), Vector2(0, -6)]
	for pass_i in 2:
		var step := 16.0 if pass_i == 0 else 11.0
		var start := -half + 8.0 + (0.0 if pass_i == 0 else 5.0)
		var z := start
		while z < half:
			var x := start
			while x < half:
				_try_building(Vector3(x, 0, z), offsets, pass_i == 1)
				x += step
			z += step


func _try_building(c: Vector3, offsets: Array, small_only: bool) -> void:
	var names := fill_names.duplicate()
	if small_only:
		names = ["bld_house_a", "bld_house_b", "bld_house_c", "bld_shop"]
	names.shuffle()
	for off in offsets:
		var pos := c + Vector3(off.x, 0, off.y)
		var rot := _facing(pos)
		for n in names:
			var box: Dictionary = AssetMeta.PROPS[n]["boxes"][0]
			var w: float = box.s[0]
			var d: float = box.s[2]
			if absf(rot) == 90.0:
				var tmp := w
				w = d
				d = tmp
			var r := Rect2(pos.x - w / 2 - 1.2, pos.z - d / 2 - 1.2, w + 2.4, d + 2.4)
			if pos.x - w / 2 < -half - 6 or pos.x + w / 2 > half + 6 or pos.z - d / 2 < -half - 6 \
					or pos.z + d / 2 > half + 6:
				continue
			if _overlaps_open(r):
				continue
			_footprints.append(Rect2(pos.x - w / 2, pos.z - d / 2, w, d))
			var node := place(n, pos, rot)
			buildings.append({"node": node, "pos": pos, "rot": rot, "size": Vector2(w, d), "h": float(box.s[1]),
				"name": n})
			_decorate_facade(n, pos, rot, Vector2(box.s[0], box.s[2]), float(box.s[1]))
			return


func _decorate_facade(n: String, pos: Vector3, rot: float, size: Vector2, height: float) -> void:
	var basis := Basis(Vector3.UP, deg_to_rad(rot))
	var front := basis * Vector3(0, 0, size.y * 0.5 + 0.09)
	var right := basis * Vector3(1, 0, 0)
	var roll := rng.randf()
	if roll < 0.55:
		var s := Sprite3D.new()
		s.texture = tex("poster_%d" % rng.randi_range(0, 3))
		s.pixel_size = 0.0036
		s.shaded = true
		s.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
		s.position = pos + front + right * rng.randf_range(-size.x * 0.3, size.x * 0.3) + Vector3(0, 2.6, 0)
		s.rotation.y = deg_to_rad(rot)
		props_root.add_child(s)
		posters.append(s)
	elif roll < 0.8:
		var s := Sprite3D.new()
		var gi := rng.randi_range(0, 2)
		s.texture = tex("graffiti_%d" % gi)
		s.pixel_size = 0.007 if gi < 2 else 0.009
		s.shaded = true
		s.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
		s.position = pos + front * 1.005 + right * rng.randf_range(-size.x * 0.25, size.x * 0.25) + Vector3(0, 1.7, 0)
		s.rotation.y = deg_to_rad(rot)
		props_root.add_child(s)
	if height > 11.0 and rng.randf() < 0.6:
		_banner(pos + front + Vector3(0, height - 5.5, 0), rot, false)


func _banner(pos: Vector3, rot: float, rebel: bool) -> void:
	var s := Sprite3D.new()
	s.texture = tex("banner_rebel" if rebel else "banner_regime")
	s.pixel_size = 0.0085
	s.shaded = true
	s.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	s.position = pos
	s.rotation.y = deg_to_rad(rot)
	props_root.add_child(s)
	if not rebel:
		regime_banners.append(s)


func _street_props() -> void:
	# lamps along the avenue
	var z := -44.0
	var i := 0
	while z < 74.0:
		for side in [-1.0, 1.0]:
			if z > -6.0 and z < 28.0:
				continue
			if z > 30.0 and z < 50.0:
				continue
			place("lamp", Vector3(side * 9.2, 0, z), -90.0 * side)
			if i % 2 == 0 and side > 0:
				var l := OmniLight3D.new()
				l.light_color = Color(1.0, 0.75, 0.45)
				l.light_energy = 1.6
				l.omni_range = 10.0
				l.position = Vector3(side * 8.3, 4.9, z)
				add_child(l)
				lamp_lights.append(l)
		z += 16.0
		i += 1
	# wrecks, rubble and roadblocks give the streets some cover
	var clutter := [
		["car_wreck", Vector3(-5, 0, 62), 15.0], ["rubble", Vector3(5, 0, 55), 0.0],
		["barricade", Vector3(-3, 0, 70), 0.0], ["hedgehog", Vector3(6, 0, 66), 30.0],
		["car_wreck", Vector3(-30, 0, 44), 95.0], ["rubble", Vector3(32, 0, 36), 60.0],
		["apc", Vector3(-62, 0, 34), 80.0], ["car_wreck", Vector3(28, 0, -22), 100.0],
		["rubble", Vector3(-28, 0, -28), 10.0], ["barricade", Vector3(-3, 0, -40), 0.0],
		["barricade", Vector3(4, 0, -36), 0.0], ["hedgehog", Vector3(-6, 0, -44), 10.0],
		["car_wreck", Vector3(-49, 0, 8), 5.0], ["rubble", Vector3(49, 0, 14), 40.0],
		["crate", Vector3(-48, 0, -8), 15.0], ["crate", Vector3(50, 0, 22), 40.0],
		["car_wreck", Vector3(-96, 0, 34), 80.0], ["car_wreck", Vector3(98, 0, -20), 100.0],
		["rubble", Vector3(-100, 0, -30), 0.0], ["rubble", Vector3(100, 0, 44), 0.0],
	]
	for c in clutter:
		place(c[0], c[1], c[2])
	barrel_spots.append(Vector3(-24, 0, 37))
	barrel_spots.append(Vector3(24, 0, -29))
	barrel_spots.append(Vector3(-3, 0, 48))


# --- events ------------------------------------------------------------------------------------------------------

func open_gate() -> void:
	gate_open = true
	for d in gate_doors:
		var t := d.create_tween()
		if d.has_meta("swing"):   # hinged doors swing open
			t.tween_property(d, "rotation:y", float(d.get_meta("swing")), 2.5).set_trans(Tween.TRANS_SINE)
		else:
			t.tween_property(d, "position:y", -8.3, 3.0).set_trans(Tween.TRANS_SINE)
	if gate_body:
		gate_body.queue_free()
		gate_body = null
	for c in _gate_cells:
		astar.set_point_solid(c, false)
	Fx.dust(gate_pos + Vector3(0, 0, 2), 3.0)


## The Directorate retakes the gate machinery: the doors slam shut again.
func close_gate() -> void:
	gate_open = false
	for d in gate_doors:
		var t := d.create_tween()
		if d.has_meta("swing"):
			t.tween_property(d, "rotation:y", float(d.get_meta("rot0", 0.0)), 1.6).set_trans(Tween.TRANS_QUAD)
		else:
			t.tween_property(d, "position:y", float(d.get_meta("y0", 0.0)), 2.0).set_trans(Tween.TRANS_QUAD) \
					.set_ease(Tween.EASE_IN)
	# anything standing in the gateway is pushed out to the south
	for u in Game.units:
		if is_instance_valid(u) and absf(u.global_position.x - gate_pos.x) < 6.0 \
				and absf(u.global_position.z - gate_pos.z) < 2.0:
			u.global_position.z = gate_pos.z + 2.5
	if gate_body == null:
		gate_body = StaticBody3D.new()
		gate_body.collision_layer = 1
		add_child(gate_body)
		_gate_cells = add_box(gate_pos, 0.0, Vector3(0, 4, 0), Vector3(10.4, 8, 1.2), gate_body)
	Fx.dust(gate_pos + Vector3(0, 0, 2), 3.0)
	Sfx.play("clang", gate_pos, 4.0, 0.5, 0.0)
	Game.shake(0.4)


func topple_statue() -> void:
	if statue_pivot == null:
		return
	var t := statue_pivot.create_tween()
	t.tween_property(statue_pivot, "rotation:x", deg_to_rad(12), 1.2).set_trans(Tween.TRANS_SINE)
	t.tween_property(statue_pivot, "rotation:x", deg_to_rad(84), 1.3).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	t.tween_callback(func():
		Fx.dust(STATUE_POS + Vector3(0, 0, 9), 4.0)
		Fx.shockwave(STATUE_POS + Vector3(0, 0, 9), 10.0, Color(0.9, 0.8, 0.6), 0.8)
		Sfx.play("explosion", STATUE_POS, 4.0, 0.6)
		Game.shake(1.0))
	Sfx.play("clang", STATUE_POS, 2.0, 0.5, 0.0)


func liberate_banners() -> void:
	for s in regime_banners:
		if is_instance_valid(s):
			s.texture = tex("banner_rebel")


# --- loudspeakers -------------------------------------------------------------------------------------------------

func _loudspeakers() -> void:
	var spots: Array = []
	for b in BASES:
		var p: Vector3 = b.pos
		var sx := -1.0 if p.x < 0 else 1.0
		spots.append([p + Vector3(-sx * 14, 0, -15), 90.0 * sx])
	spots.append_array([[Vector3(-24, 0, 26), 135.0], [Vector3(24, 0, -4), -45.0], [Vector3(8.8, 0, 60), -90.0],
		[Vector3(-8.8, 0, -20), 90.0], [Vector3(-20, 0, -62), 180.0], [Vector3(20, 0, -62), 180.0]])
	for sp in spots:
		var n := place("loudspeaker", sp[0], sp[1])
		speakers.append({"node": n, "pos": sp[0], "active": true, "ministry": (sp[0] as Vector3).z < GATE_POS.z})


## Silences the loudspeakers within radius r (spark + static); ministry=true includes the Ministry's own.
func silence_speakers(center: Vector3, r: float, ministry := false) -> void:
	for sp in speakers:
		if not sp.active or (sp.ministry and not ministry):
			continue
		if (sp.pos as Vector3).distance_to(center) > r:
			continue
		sp.active = false
		var top: Vector3 = sp.pos + Vector3(0, 6.0, 0)
		Fx.hit_spark(top, Color(1.0, 0.8, 0.4), true)
		Sfx.play("radio_off", top, 2.0, 0.7, 0.05, 0.0)


func active_speakers_near(p: Vector3, r: float) -> Array:
	var out: Array = []
	for sp in speakers:
		if sp.active and (sp.pos as Vector3).distance_to(p) < r:
			out.append(sp)
	out.sort_custom(func(a, b): return (a.pos as Vector3).distance_to(p) < (b.pos as Vector3).distance_to(p))
	return out


# --- liberated districts -------------------------------------------------------------------------------------------

func _lit_material(i: int) -> StandardMaterial3D:
	if _lit_mats.is_empty():
		for c in [Color(1.0, 0.77, 0.43), Color(1.0, 0.68, 0.35), Color(1.0, 0.86, 0.6)]:
			var m := StandardMaterial3D.new()
			m.albedo_color = c
			m.emission_enabled = true
			m.emission = c
			m.emission_energy_multiplier = 3.0
			m.roughness = 0.6
			_lit_mats.append(m)
	return _lit_mats[i % _lit_mats.size()]


func _set_windows(b: Dictionary, on: bool) -> void:
	var node: Node3D = b.node
	if not is_instance_valid(node):
		return
	var w := node.find_child("win_a", true, false) as MeshInstance3D
	if w:
		w.material_override = _lit_material(int(absf(b.pos.x * 7.0 + b.pos.z * 3.0))) if on else null
	b["lit"] = on


## The people come out: windows light up, regime banners come down and the red banner goes up,
## propaganda posters are torn down and the area's loudspeakers fall silent.
func liberate_area(center: Vector3, r: float) -> void:
	var flat := Vector3(center.x, 0, center.z)
	for b in buildings:
		var d := (b.pos as Vector3).distance_to(flat)
		if d < r and not b.get("lit", false):
			get_tree().create_timer(0.6 + d / r * 3.5 + randf() * 1.2, false).timeout.connect(_set_windows.bind(b, true))
	for s in regime_banners.duplicate():
		if is_instance_valid(s) and Vector3(s.position.x, 0, s.position.z).distance_to(flat) < r:
			_swap_banner(s, true, randf() * 2.5)
	for s in posters.duplicate():
		if is_instance_valid(s) and Vector3(s.position.x, 0, s.position.z).distance_to(flat) < r:
			posters.erase(s)
			_tear_poster(s, 0.4 + randf() * 3.0)
	silence_speakers(flat, r + 6.0)


## The Directorate retakes an area: the lights go out again and its banners return.
func occupy_area(center: Vector3, r: float) -> void:
	var flat := Vector3(center.x, 0, center.z)
	for b in buildings:
		if (b.pos as Vector3).distance_to(flat) < r and b.get("lit", false):
			_set_windows(b, false)
	for s in props_root.get_children():
		if s is Sprite3D and s.has_meta("liberated") and Vector3(s.position.x, 0, s.position.z).distance_to(flat) < r:
			_swap_banner(s, false, randf() * 1.5)


func _swap_banner(s: Sprite3D, rebel: bool, delay: float) -> void:
	if rebel:
		regime_banners.erase(s)
		s.set_meta("liberated", true)
	else:
		s.remove_meta("liberated")
		regime_banners.append(s)
	var home := s.position
	var h := s.texture.get_height() * s.pixel_size if s.texture else 6.0
	var t := s.create_tween()
	t.tween_interval(delay)
	# the old banner drops away ...
	t.tween_property(s, "position:y", home.y - h * 0.6, 0.5).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	t.parallel().tween_property(s, "modulate:a", 0.0, 0.5)
	t.parallel().tween_property(s, "rotation:z", randf_range(-0.4, 0.4), 0.5)
	t.tween_callback(func():
		s.texture = tex("banner_rebel" if rebel else "banner_regime")
		s.rotation.z = 0.0
		s.scale = Vector3(1, 0.02, 1)
		s.position = home + Vector3(0, h * 0.5, 0)
		s.modulate.a = 1.0)
	# ... and the new one unrolls from the top
	t.tween_property(s, "scale:y", 1.0, 0.7).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.parallel().tween_property(s, "position:y", home.y, 0.7).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


func _tear_poster(s: Sprite3D, delay: float) -> void:
	var t := s.create_tween()
	t.tween_interval(delay)
	t.tween_property(s, "rotation:z", randf_range(-0.5, 0.5), 0.25).set_trans(Tween.TRANS_BACK)
	t.tween_property(s, "position:y", 0.15, 0.9).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	t.parallel().tween_property(s, "rotation:x", -PI * 0.45, 0.9)
	t.tween_property(s, "modulate:a", 0.0, 1.5).set_delay(2.0)
	t.tween_callback(s.queue_free)


## Victory: every banner and flag in the city turns red.
func liberate_everything() -> void:
	for s in regime_banners.duplicate():
		if is_instance_valid(s):
			_swap_banner(s, true, randf() * 2.0)
	for f in ministry_flags:
		if is_instance_valid(f):
			var p := f.position
			var rot := f.rotation.y
			f.queue_free()
			place("flag_rebel", p, rad_to_deg(rot), false)
	ministry_flags.clear()
	for b in buildings:
		if not b.get("lit", false) and randf() < 0.8:
			get_tree().create_timer(randf() * 4.0, false).timeout.connect(_set_windows.bind(b, true))
	silence_speakers(Vector3.ZERO, 999.0, true)


func _play_flag(n: Node3D) -> void:
	var ap := n.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if ap and ap.get_animation_list().size() > 0:
		var an: String = "wave" if ap.has_animation("wave") else ap.get_animation_list()[0]
		ap.get_animation(an).loop_mode = Animation.LOOP_LINEAR
		ap.play(an)
		ap.seek(randf() * ap.get_animation(an).length, true)
