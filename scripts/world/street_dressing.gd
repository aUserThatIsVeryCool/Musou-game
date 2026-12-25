class_name StreetDressing
extends Node3D
## What makes the ground look used, laid once a level is built (Level.backdrop):
## - the grime map for the ground shader (GroundShading): everything that stands on the ground,
##   rasterised at half a metre; its mipmaps blur it into soot and dirt at the foot of the walls;
## - granite kerbs along the roads with a dark gutter, a drain grate every so often, manhole covers;
## - tram rails set into the road (Level.tram_lines);
## - things lying about: leaves, leaflets, newspaper, poster scraps, oil, cracks, soot, damp, litter, mud
##   (flat quads from one atlas, tools/gen_ground_textures.py), and broken brick and stone along the walls.
## The quality setting decides how many of the loose things are shown (all of them are built).

const RES := 0.5                          # grime map: metres per pixel
const KERB := Vector3(1.0, 0.16, 0.26)    # one kerb stone: length, height, width
const GUTTER_W := 0.45
const GAUGE := 1.0                        # tram rails: metre gauge
const SHOWN := [0.35, 0.7, 1.0]           # share of the loose things shown at Low / Medium / High
const SQUARE := 48.0                      # kerbs and rubble: only the squares in view are drawn, the far ones with simpler stones

# atlas cells
const LEAVES_A := 0
const LEAVES_B := 1
const LEAVES_C := 2
const LEAFLET := 3
const PAPER := 4
const SCRAPS := 5
const OIL := 6
const OIL_DROPS := 7
const CRACKS := 8
const CRACK := 9
const MANHOLE := 10
const GRATE := 11
const SOOT := 12
const DAMP := 13
const LITTER := 14
const MUD := 15
const CUTOUT := [LEAVES_A, LEAVES_B, LEAVES_C, LEAFLET, PAPER, SCRAPS, MANHOLE, GRATE, LITTER]
## cell: [size range (m), roughness]
const LOOKS := {
	LEAVES_A: [Vector2(0.9, 1.5), 0.8], LEAVES_B: [Vector2(0.8, 1.4), 0.8], LEAVES_C: [Vector2(0.9, 1.6), 0.7],
	LEAFLET: [Vector2(0.45, 0.65), 0.9], PAPER: [Vector2(0.7, 0.95), 0.9], SCRAPS: [Vector2(0.7, 1.0), 0.85],
	OIL: [Vector2(1.2, 2.6), 0.18], OIL_DROPS: [Vector2(1.0, 1.6), 0.22], CRACKS: [Vector2(1.6, 3.0), 0.95],
	CRACK: [Vector2(2.0, 4.0), 0.95], MANHOLE: [Vector2(0.95, 0.95), 0.45], GRATE: [Vector2(0.7, 0.7), 0.5],
	SOOT: [Vector2(1.4, 3.0), 0.95], DAMP: [Vector2(1.6, 3.2), 0.5], LITTER: [Vector2(1.0, 1.4), 0.8],
	MUD: [Vector2(1.2, 2.2), 0.7],
}
## What lies about on each kind of ground: [cell, weight, ...]
const MIX := {
	"asphalt": [OIL, 3, OIL_DROPS, 3, CRACK, 2, CRACKS, 1, LEAFLET, 2, PAPER, 1, LITTER, 2, LEAVES_A, 1, DAMP, 1],
	"concrete": [OIL, 4, OIL_DROPS, 3, CRACKS, 2, CRACK, 2, SOOT, 2, DAMP, 1, LITTER, 1],
	"cobblestone": [LEAVES_A, 2, LEAVES_B, 1, LEAVES_C, 1, LEAFLET, 2, PAPER, 1, SCRAPS, 1, LITTER, 2, MUD, 1,
		DAMP, 1, SOOT, 1],
	"plaza_tiles": [LEAFLET, 3, PAPER, 2, SCRAPS, 2, LITTER, 2, LEAVES_B, 1, CRACKS, 1, DAMP, 1],
	"dirt": [LEAVES_A, 2, LEAVES_C, 2, MUD, 3, PAPER, 1, LITTER, 1],
	"gravel": [MUD, 3, LEAVES_C, 1, LITTER, 1, OIL_DROPS, 1, SOOT, 1],
}

const DECAL_SHADER := """
shader_type spatial;
render_mode %s, cull_disabled, diffuse_burley, specular_schlick_ggx;

uniform sampler2D atlas : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
varying float cell;
varying vec2 look;

void vertex() {
	cell = INSTANCE_CUSTOM.r;
	look = INSTANCE_CUSTOM.gb;
	// lifted a few centimetres towards the eye: no flicker against the ground, however far away
	POSITION = PROJECTION_MATRIX * (MODELVIEW_MATRIX * vec4(VERTEX, 1.0) + vec4(0.0, 0.0, 0.03, 0.0));
}

void fragment() {
	int c = int(cell + 0.5);
	vec2 uv = (vec2(float(c %% 4), float(c / 4)) + mix(vec2(0.01), vec2(0.99), UV)) / 4.0;
	vec4 t = texture(atlas, uv);
	ALBEDO = t.rgb * COLOR.rgb;
	ROUGHNESS = look.x;
	NORMAL = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	%s
}
"""

const GUTTER_SHADER := """
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, diffuse_burley, specular_schlick_ggx;

uniform float wet = 0.0;

void vertex() {
	POSITION = PROJECTION_MATRIX * (MODELVIEW_MATRIX * vec4(VERTEX, 1.0) + vec4(0.0, 0.0, 0.02, 0.0));
}

void fragment() {
	float k = 1.0 - UV.y;   // 1 against the kerb, 0 out in the road
	ALBEDO = vec3(0.045, 0.04, 0.035);
	ALPHA = smoothstep(0.0, 0.85, k) * mix(0.5, 0.75, wet);
	ROUGHNESS = mix(0.55, 0.06, wet);
	NORMAL = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
}
"""

var level: Level
var rng := RandomNumberGenerator.new()
var _img: Image            # the grime raster: 255 where something stands
var _rect: Rect2           # what it covers (x, z)
var _boxes: Array = []     # [Rect2] footprints of everything standing, for things piled against walls
var _perimeter := 0.0
var _cut: Array = []       # [Transform3D, cell, Color]
var _stain: Array = []
var _rocks: Array = []     # [Transform3D, Color]
var _bricks: Array = []
var _scaled: Array = []    # [MultiMesh, base count]
var _order := 0
var _surf: Array = []      # the drawn ground patches [Rect2, height, kind] (not the footstep-only ones)
var _grid := {}            # Vector2i (16 m cell) -> [indices into _surf]
const GRID := 16.0


func build(lv: Level) -> void:
	level = lv
	name = "StreetDressing"
	add_to_group("street_dressing")
	rng.seed = int(lv.bounds.size.x * 31.0 + lv.bounds.size.y * 7.0) + 5150
	var t0 := Time.get_ticks_msec()
	_index()
	_grime_map()
	_kerbs()
	_manholes()
	_rails()
	_scatter()
	_build_meshes()
	apply_quality()
	print("StreetDressing: %d loose things, %d rubble pieces in %d ms" % [_cut.size() + _stain.size(),
			_rocks.size() + _bricks.size(), Time.get_ticks_msec() - t0])


func apply_quality() -> void:
	for s in _scaled:
		(s[0] as MultiMesh).visible_instance_count = int(float(s[1]) * SHOWN[clampi(Settings.quality, 0, 2)])


# --- the grime map ----------------------------------------------------------------------------------------

func _grime_map() -> void:
	_rect = level.bounds.grow(8.0)
	var w := int(ceilf(_rect.size.x / RES))
	var h := int(ceilf(_rect.size.y / RES))
	_img = Image.create(w, h, false, Image.FORMAT_L8)
	for n in level.find_children("*", "CollisionShape3D", true, false):
		var cs := n as CollisionShape3D
		var box := cs.shape as BoxShape3D
		if box == null or box.size.y < 0.5:
			continue
		var r := _footprint(_level_xf(cs), box.size)
		if r.size.x > _rect.size.x * 0.8 or r.size.y > _rect.size.y * 0.8 or not r.intersects(_rect):
			continue   # the invisible walls round the map
		_boxes.append(r)
		_perimeter += (r.size.x + r.size.y) * 2.0
		var p0 := Vector2i(((r.position - _rect.position) / RES).floor())
		var p1 := Vector2i(((r.end - _rect.position) / RES).ceil())
		_img.fill_rect(Rect2i(p0, p1 - p0), Color.WHITE)
	var t := _img.duplicate() as Image
	t.generate_mipmaps()
	GroundShading.set_grime(t, _rect)


## A node's transform relative to the level (the level may not be in the tree yet).
func _level_xf(n: Node3D) -> Transform3D:
	var xf := Transform3D.IDENTITY
	var p: Node = n
	while p != null and p != level:
		if p is Node3D:
			xf = (p as Node3D).transform * xf
		p = p.get_parent()
	return xf


static func _footprint(xf: Transform3D, size: Vector3) -> Rect2:
	var a := xf.basis.x * size.x * 0.5
	var b := xf.basis.z * size.z * 0.5
	var ext := Vector2(absf(a.x) + absf(b.x), absf(a.z) + absf(b.z))
	return Rect2(Vector2(xf.origin.x, xf.origin.z) - ext, ext * 2.0)


func _solid_at(p: Vector2) -> bool:
	var q := Vector2i(((p - _rect.position) / RES).floor())
	if q.x < 0 or q.y < 0 or q.x >= _img.get_width() or q.y >= _img.get_height():
		return true
	return _img.get_pixel(q.x, q.y).r > 0.5


func _index() -> void:
	for s in level._surfaces:
		if s[2] in ["metal", "wood"]:
			continue   # footstep-only patches (rails, the decks of the bridges)
		var i := _surf.size()
		_surf.append(s)
		var r: Rect2 = s[0]
		var c0 := Vector2i((r.position / GRID).floor())
		var c1 := Vector2i((r.end / GRID).floor())
		for x in range(c0.x, c1.x + 1):
			for y in range(c0.y, c1.y + 1):
				var k := Vector2i(x, y)
				if not _grid.has(k):
					_grid[k] = []
				_grid[k].append(i)


## The top patch of drawn ground at a point: [height, kind], or [] off the ground (the river, the map's edge).
func _top(p: Vector2) -> Array:
	var best: Array = []
	for i in _grid.get(Vector2i((p / GRID).floor()), []):
		var s: Array = _surf[i]
		if (best.is_empty() or float(s[1]) > float(best[0])) and (s[0] as Rect2).has_point(p):
			best = [float(s[1]), String(s[2])]
	return best


func _covered(p: Vector2, y: float) -> bool:
	var t := _top(p)
	return t.is_empty() or float(t[0]) > y + 0.001


func _other_street(p: Vector2, r: Rect2) -> bool:
	for i in _grid.get(Vector2i((p / GRID).floor()), []):
		var s: Array = _surf[i]
		if s[2] == "asphalt" and s[0] != r and (s[0] as Rect2).has_point(p):
			return true
	return false


# --- kerbs, gutters, drains, manholes, rails ------------------------------------------------------------------

func _kerbs() -> void:
	var kerbs: Array = []
	var gutters: Array = []
	var lim := level.bounds.grow(70.0)
	for s in level._surfaces:
		if s[2] != "asphalt":
			continue
		var r: Rect2 = s[0]
		var y: float = s[1]
		var along_x := r.size.x >= r.size.y
		var dir := Vector2(1, 0) if along_x else Vector2(0, 1)
		var length := r.size.x if along_x else r.size.y
		for side in [-1.0, 1.0]:
			var nrm := Vector2(0, side) if along_x else Vector2(side, 0)
			var start := Vector2(r.position.x, r.get_center().y + side * r.size.y * 0.5) if along_x \
					else Vector2(r.get_center().x + side * r.size.x * 0.5, r.position.y)
			var z3 := Vector3(-nrm.x, 0, -nrm.y)              # towards the road
			var basis := Basis(Vector3.UP.cross(z3), Vector3.UP, z3)
			var run := 0
			for i in int(length / KERB.x):
				var p := start + dir * ((float(i) + 0.5) * KERB.x)
				if not lim.has_point(p) or _covered(p - nrm * 0.3, y) or _other_street(p + nrm * 0.6, r) \
						or _top(p + nrm * 0.6).is_empty():
					run = 0
					continue
				run += 1
				var b := basis.rotated(Vector3.UP, rng.randf_range(-0.012, 0.012))
				b = b.scaled_local(Vector3(KERB.x * rng.randf_range(0.965, 0.99), KERB.y, KERB.z))
				var o := p + nrm * KERB.z * 0.5
				kerbs.append([Transform3D(b, Vector3(o.x, KERB.y * 0.5 - 0.03 + rng.randf_range(-0.008, 0.008), o.y)),
						Color.from_hsv(0.08, rng.randf_range(0.02, 0.1), rng.randf_range(0.5, 0.68))])
				var g := p - nrm * GUTTER_W * 0.5
				gutters.append(Transform3D(basis.scaled_local(Vector3(KERB.x, 1.0, GUTTER_W)), Vector3(g.x, y + 0.004, g.y)))
				if run % 18 == 9:   # a drain grate in the gutter
					var d := p - nrm * 0.24
					_add(GRATE, Vector3(d.x, y, d.y), basis.scaled_local(Vector3(0.72, 1.0, 0.44)))
	if kerbs.is_empty():
		return
	var km := SurfaceShading.plain("stone", Color(0.62, 0.62, 0.62))
	var bm := BoxMesh.new()
	bm.size = Vector3.ONE
	for square in _squares(kerbs):
		_mmi(_filled(bm, square), km, true)
	var gm := ShaderMaterial.new()
	gm.shader = Shader.new()
	gm.shader.code = GUTTER_SHADER
	level.ground_mats.append(gm)   # the rain makes it shine (Weather sets `wet`)
	var pm := PlaneMesh.new()
	pm.size = Vector2.ONE
	var gmm := _multimesh(pm, gutters.size(), false, false)
	for i in gutters.size():
		gmm.set_instance_transform(i, gutters[i])
	_mmi(gmm, gm, false)


## Manhole covers down the middle of the roads.
func _manholes() -> void:
	for s in level._surfaces:
		if s[2] != "asphalt":
			continue
		var r: Rect2 = s[0]
		if not level.bounds.intersects(r):
			continue
		var along_x := r.size.x >= r.size.y
		var length := r.size.x if along_x else r.size.y
		var t := rng.randf_range(8.0, 24.0)
		while t < length - 4.0:
			var off := rng.randf_range(-0.25, 0.25) * minf(r.size.x, r.size.y)
			var p := Vector2(r.position.x + t, r.get_center().y + off) if along_x \
					else Vector2(r.get_center().x + off, r.position.y + t)
			if level.bounds.has_point(p) and not _covered(p, float(s[1])) and not _solid_at(p):
				_add(MANHOLE, Vector3(p.x, float(s[1]), p.y), Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(0.95, 1, 0.95)))
			t += rng.randf_range(30.0, 46.0)


func _rails() -> void:
	var steel := StandardMaterial3D.new()
	steel.albedo_color = Color(0.36, 0.34, 0.32)
	steel.metallic = 0.85
	steel.roughness = 0.32
	var groove := StandardMaterial3D.new()
	groove.albedo_color = Color(0.035, 0.03, 0.028)
	groove.roughness = 0.9
	for line in level.tram_lines:
		var a: Vector3 = line[0]
		var b: Vector3 = line[1]
		var length := a.distance_to(b)
		var dir := (b - a) / length
		var side := Vector3(-dir.z, 0, dir.x)
		var mid := (a + b) * 0.5
		var t := _top(Vector2(mid.x, mid.z))
		var y := float(t[0]) if not t.is_empty() else 0.03
		var basis := Basis(dir, Vector3.UP, dir.cross(Vector3.UP))
		for sgn in [-1.0, 1.0]:
			var c: Vector3 = mid + side * sgn * GAUGE * 0.5
			_bar(c + Vector3(0, y + 0.002, 0), basis, Vector3(length, 0.024, 0.06), steel)
			_bar(c - side * sgn * 0.052 + Vector3(0, y + 0.0, 0), basis, Vector3(length, 0.012, 0.04), groove)


func _bar(c: Vector3, basis: Basis, size: Vector3, mat: Material) -> void:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = mat
	mi.transform = Transform3D(basis.orthonormalized(), c)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


# --- things lying about -------------------------------------------------------------------------------------

func _scatter() -> void:
	var area := level.bounds
	# over the open ground: by what the ground is
	for i in int(area.get_area() / 12.0):
		var p := Vector2(rng.randf_range(area.position.x, area.end.x), rng.randf_range(area.position.y, area.end.y))
		var t := _top(p)
		if t.is_empty() or _solid_at(p) or not MIX.has(t[1]):
			continue
		_add(_pick(MIX[t[1]]), Vector3(p.x, float(t[0]), p.y), Basis(Vector3.UP, rng.randf() * TAU))
	# blown against the walls: leaves, paper, soot, damp - and broken brick and stone
	if _boxes.is_empty():
		return
	for i in mini(int(_perimeter / 1.6), 12000):
		var b: Rect2 = _boxes[_weighted_box()]
		var e := rng.randi() % 4
		var u := rng.randf()
		var out := rng.randf_range(0.12, 0.9)
		var p: Vector2
		match e:
			0: p = Vector2(b.position.x + u * b.size.x, b.position.y - out)
			1: p = Vector2(b.position.x + u * b.size.x, b.end.y + out)
			2: p = Vector2(b.position.x - out, b.position.y + u * b.size.y)
			_: p = Vector2(b.end.x + out, b.position.y + u * b.size.y)
		var t := _top(p)
		if t.is_empty() or _solid_at(p):
			continue
		var y := float(t[0])
		var roll := rng.randf()
		if roll < 0.42:
			_rubble(Vector3(p.x, y, p.y), String(t[1]))
		elif roll < 0.72:
			_add(_pick([LEAVES_A, 3, LEAVES_B, 2, LEAVES_C, 2]), Vector3(p.x, y, p.y), Basis(Vector3.UP, rng.randf() * TAU))
		elif roll < 0.88:
			_add(_pick([LEAFLET, 2, PAPER, 2, SCRAPS, 1, LITTER, 2]), Vector3(p.x, y, p.y), Basis(Vector3.UP, rng.randf() * TAU))
		else:
			_add(_pick([SOOT, 1, DAMP, 2]), Vector3(p.x, y, p.y), Basis(Vector3.UP, rng.randf() * TAU))


func _weighted_box() -> int:
	var k := rng.randf() * _perimeter
	# a binary search would do; the lists are short enough to walk
	for i in _boxes.size():
		var r: Rect2 = _boxes[i]
		k -= (r.size.x + r.size.y) * 2.0
		if k <= 0.0:
			return i
	return _boxes.size() - 1


func _pick(mix: Array) -> int:
	var total := 0.0
	for i in range(1, mix.size(), 2):
		total += float(mix[i])
	var k := rng.randf() * total
	for i in range(0, mix.size(), 2):
		k -= float(mix[i + 1])
		if k <= 0.0:
			return int(mix[i])
	return int(mix[0])


## A little heap of broken stone and brick against a wall.
func _rubble(c: Vector3, kind: String) -> void:
	var brick := rng.randf() < (0.6 if kind in ["cobblestone", "plaza_tiles", "asphalt"] else 0.3)
	for k in rng.randi_range(3, 9):
		var o := Vector3(rng.randf_range(-0.55, 0.55), 0, rng.randf_range(-0.4, 0.4))
		var s := rng.randf_range(0.05, 0.2) * (1.0 if k > 0 else 1.5)
		var b := Basis.from_euler(Vector3(rng.randf_range(-0.6, 0.6), rng.randf() * TAU, rng.randf_range(-0.6, 0.6)))
		if brick and rng.randf() < 0.7:
			var f := rng.randf_range(0.6, 1.0)   # whole bricks and broken halves
			_bricks.append([Transform3D(b.scaled_local(Vector3(f * rng.randf_range(0.5, 1.0), f, f)),
					c + o + Vector3(0, 0.02 * f, 0)),
					Color.from_hsv(rng.randf_range(0.02, 0.05), rng.randf_range(0.45, 0.6), rng.randf_range(0.38, 0.55))])
		else:
			var g := rng.randf_range(0.42, 0.62)
			_rocks.append([Transform3D(b.scaled_local(Vector3(s, s, s)), c + o + Vector3(0, s * 0.18, 0)),
					Color(g, g * 0.97, g * 0.93)])


## One flat thing on the ground. `basis` sets its size (x, z) and turn; the cell's own size range is used
## when the basis is not scaled.
func _add(cell: int, pos: Vector3, basis: Basis, tint := Color.WHITE) -> void:
	if level.winter and cell in [LEAVES_A, LEAVES_B, LEAVES_C, DAMP]:
		return                       # under the snow
	var look: Array = LOOKS[cell]
	if is_equal_approx(basis.get_scale().x, 1.0):
		var s := rng.randf_range(look[0].x, look[0].y)
		basis = basis.scaled_local(Vector3(s, 1.0, s))
	_order = (_order + 1) % 23
	var y := pos.y + 0.008 + _order * 0.0004
	var a := 1.0 if cell in CUTOUT else rng.randf_range(0.55, 1.0)
	var col := tint * Color(rng.randf_range(0.85, 1.05), rng.randf_range(0.85, 1.05), rng.randf_range(0.85, 1.05))
	var entry := [Transform3D(basis, Vector3(pos.x, y, pos.z)), Color(cell, look[1], a, 0.0), col]
	if cell in CUTOUT:
		_cut.append(entry)
	else:
		_stain.append(entry)


# --- meshes -----------------------------------------------------------------------------------------------

func _build_meshes() -> void:
	var atlas: Texture2D = load("res://assets/textures/ground_decals.png") \
			if ResourceLoader.exists("res://assets/textures/ground_decals.png") else null
	var quad := PlaneMesh.new()
	quad.size = Vector2.ONE
	for group in [[_cut, true], [_stain, false]]:
		var list: Array = group[0]
		if list.is_empty() or atlas == null:
			continue
		var m := ShaderMaterial.new()
		m.shader = Shader.new()
		if group[1]:
			m.shader.code = DECAL_SHADER % ["depth_draw_opaque", "ALPHA = t.a;\n\tALPHA_SCISSOR_THRESHOLD = 0.5;"]
		else:
			m.shader.code = DECAL_SHADER % ["blend_mix, depth_draw_never", "ALPHA = t.a * look.y;"]
		m.set_shader_parameter("atlas", atlas)
		var mm := _multimesh(quad, list.size(), true, true)
		for i in list.size():
			mm.set_instance_transform(i, list[i][0])
			mm.set_instance_custom_data(i, list[i][1])
			mm.set_instance_color(i, list[i][2])
		_mmi(mm, m, false)
		_scaled.append([mm, list.size()])
	for group in [[_rocks, _rock_mesh()], [_bricks, _brick_mesh()]]:
		var list: Array = group[0]
		if list.is_empty():
			continue
		var m := SurfaceShading.plain("concrete" if list == _rocks else "generic", Color(0.66, 0.66, 0.66))
		for square in _squares(list):
			var mm := _filled(group[1], square)
			_mmi(mm, m, false)
			_scaled.append([mm, square.size()])


## The things of a list ([Transform3D, Color]) by the square of the map they lie in.
static func _squares(list: Array) -> Array:
	var by := {}
	for e in list:
		var o: Vector3 = e[0].origin
		var k := Vector2i(floori(o.x / SQUARE), floori(o.z / SQUARE))
		if not by.has(k):
			by[k] = []
		by[k].append(e)
	return by.values()


func _filled(mesh: Mesh, list: Array) -> MultiMesh:
	var mm := _multimesh(mesh, list.size(), true, false)
	for i in list.size():
		mm.set_instance_transform(i, list[i][0])
		mm.set_instance_color(i, list[i][1])
	return mm


func _multimesh(mesh: Mesh, count: int, colors: bool, custom: bool) -> MultiMesh:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = colors
	mm.use_custom_data = custom
	mm.mesh = mesh
	mm.instance_count = count
	return mm


func _mmi(mm: MultiMesh, mat: Material, shadow: bool) -> void:
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow \
			else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


## A chipped lump of stone: a coarse sphere, squashed and dented, with flat faces. From afar (30 m on Low) it is a stub with
## five sides.
static func _rock_mesh() -> ArrayMesh:
	var sm := SphereMesh.new()
	sm.radial_segments = 7
	sm.rings = 4
	sm.radius = 0.5
	sm.height = 0.8
	var arr := sm.get_mesh_arrays()
	var v: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
	for i in v.size():
		var p := v[i]
		var hsh := sin(p.x * 12.9898 + p.y * 78.233 + p.z * 37.719) * 43758.5453
		var k := 0.72 + 0.5 * (hsh - floorf(hsh))
		v[i] = Vector3(p.x * k, p.y * k * 0.7, p.z * k)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(-1)
	for i in (arr[Mesh.ARRAY_INDEX] as PackedInt32Array):
		st.add_vertex(v[i])
	st.generate_normals()
	st.index()
	var near := st.commit_to_arrays()
	var stub := SurfaceTool.new()
	stub.begin(Mesh.PRIMITIVE_TRIANGLES)
	stub.set_smooth_group(-1)
	var ring := func(k: int, r: float, y: float) -> Vector3: return Vector3(cos(k * TAU / 5.0) * r, y, sin(k * TAU / 5.0) * r)
	for k in 5:
		var a: Vector3 = ring.call(k, 0.42, -0.2)
		var b: Vector3 = ring.call(k + 1, 0.42, -0.2)
		var c: Vector3 = ring.call(k, 0.45, 0.08)
		var d: Vector3 = ring.call(k + 1, 0.45, 0.08)
		for p in [a, d, c, a, b, d, c, d, Vector3(0.05, 0.27, -0.03)]:
			stub.add_vertex(p)
	stub.generate_normals()
	stub.index()
	var far := stub.commit_to_arrays()
	var index: PackedInt32Array = far[Mesh.ARRAY_INDEX]
	for i in index.size():
		index[i] += (near[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
	for part in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL]:
		near[part] += far[part]
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, near, [], {0.14: index})
	return mesh


static func _brick_mesh() -> Mesh:
	var bm := BoxMesh.new()
	bm.size = Vector3(0.22, 0.065, 0.105)
	return bm
