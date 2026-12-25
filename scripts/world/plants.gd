class_name Plants
extends Node3D
## Everything that grows. Trees, firs, bushes and hedges are models of tools/gen_plants.py (wood and leaf cards); this
## script gives them their leaves (one sheet of pictures composed from scanned leaves), lets them move in the wind and
## swaps a tree for a flat picture of itself that turns to the camera once it is far away. The woods past the edge of the
## map (Backdrop) are made of those pictures only. As a node of a level it also grows grass on the lawns, weeds along the
## walls and rails, and ivy on bare walls: thousands of cards in MultiMeshes, drawn only near the camera.
## Low quality has no grass and no wind.

const DIR := "res://assets/textures/plants/"
const CELLS := {"twig_a": 0, "twig_b": 1, "twig_c": 2, "oak": 3, "yellow": 4, "brown": 5, "hedge": 6, "bare": 7,
	"fir": 8, "turf": 9, "ivy_a": 10, "ivy_b": 11, "grass": 12, "straw": 13, "weed": 14, "nettle": 15}
## Place of a tree's picture in trees.webp and the metres its square shows (tools/gen_plants.py: TREES, FAR).
const FAR := {"tree": [0, 10.2], "tree_b": [1, 11.6], "tree_c": [2, 7.2], "poplar": [3, 15.0], "tree_yellow": [4, 9.6],
	"tree_dead": [5, 9.4], "pine_a": [6, 11.2], "pine_b": [7, 14.4]}
const MODELS := ["tree", "tree_b", "tree_c", "poplar", "tree_yellow", "tree_dead", "pine_a", "pine_b", "bush_a", "bush_b",
	"bush_c", "hedge"]
const NEAR_TREES := [38.0, 58.0, 80.0]    # how far away a tree is still a model, by quality
const NEAR_GRASS := [0.0, 42.0, 60.0]
const PATCH := 24.0                       # the grass is drawn in squares of this size
## How much of a leaf card is leaf, as the side of a square (the root of the share of its opaque pixels), by cell.
const LEAFY := [0.51, 0.43, 0.46, 0.48, 0.46, 0.41, 1.0, 0.3, 0.67, 0.65, 0.77, 0.73, 0.52, 0.5, 0.5, 0.45]

## Leaves. //CARD//: grass, weeds and ivy, whose card is picked by the instance's custom data (cell, light, dryness
## (+ 2 on a lawn), sway).
const LEAF := """
shader_type spatial;
render_mode cull_disabled, world_vertex_coords;
uniform sampler2D sheet : source_color, filter_linear_mipmap, repeat_disable;
uniform float sway = 1.0;
global uniform vec4 char_rim;        // a: how wet it is (rain)
global uniform vec3 hero_at;
global uniform float cam_near_fade;
global uniform float snow_cover;
varying vec4 grow;                   // -, -, light, yellow
varying float up;                    // cards: 0 at the foot, 1 at the top
varying vec3 at;
varying flat vec3 ground;            // cards: the colour of the ground they stand on
void vertex() {
	grow = COLOR;
	float k = COLOR.r * sway * (1.0 + char_rim.a * 0.8);
	float beat = COLOR.g * TAU;
	up = COLOR.r;
#ifdef CARD
	UV = (vec2(mod(INSTANCE_CUSTOM.x, 4.0), floor(INSTANCE_CUSTOM.x / 4.0 + 0.001)) + clamp(UV, 0.01, 0.99)) * 0.25;
	grow = vec4(0.0, 0.0, INSTANCE_CUSTOM.y * mix(0.62, 1.0, COLOR.r), mod(INSTANCE_CUSTOM.z, 2.0));
	ground = INSTANCE_CUSTOM.z > 1.5 ? vec3(0.14, 0.125, 0.052) : vec3(0.115, 0.095, 0.045);
	beat = fract(MODEL_MATRIX[3].x * 0.71 + MODEL_MATRIX[3].z * 0.37) * TAU;
	vec2 away = VERTEX.xz - hero_at.xz;       // grass gives way to the hero's feet
	float d = length(away);
	VERTEX.xz += away / max(d, 0.05) * smoothstep(1.1, 0.2, d) * 0.35 * COLOR.r * INSTANCE_CUSTOM.w;
	k *= INSTANCE_CUSTOM.w;
#endif
	float gust = 0.6 + 0.4 * sin(TIME * 0.43 + VERTEX.x * 0.045 + VERTEX.z * 0.03);
	vec3 off = vec3(sin(TIME * 1.1 + VERTEX.x * 0.15 + VERTEX.z * 0.1) * 0.11, 0.0, cos(TIME * 0.9 + VERTEX.z * 0.13) * 0.05);
	off += vec3(sin(TIME * 3.3 + beat), sin(TIME * 2.7 + beat * 1.7) * 0.7, cos(TIME * 3.0 + beat)) * 0.032;
	VERTEX += off * gust * k;
	at = VERTEX;
}
void fragment() {
	vec4 t = texture(sheet, UV);
	float hole = 0.5;
	if (cam_near_fade > 0.5) {               // leaves right in front of the camera thin out
		float near = distance(at, CAMERA_POSITION_WORLD);
		hole += (1.0 - smoothstep(1.6, 4.6, near)) * (fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715)))) + 0.15);
	}
	if (t.a < hole) {
		discard;
	}
	vec3 c = t.rgb * mix(vec3(1.0), vec3(1.7, 1.2, 0.62), grow.w * grow.w);
	ALBEDO = c * (0.42 + 0.68 * grow.z) * (1.0 - 0.25 * char_rim.a);
	AO = 0.35 + 0.65 * grow.z;
#ifdef CARD
	ALBEDO = mix(ground, ALBEDO, smoothstep(0.0, 0.42, up));     // the foot sinks into the soil
	AO = mix(1.0, AO, smoothstep(0.0, 0.42, up));
#endif
	if (snow_cover > 0.0) {                  // the branches carry snow where they look out and up
		float wy = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).y;
		float s = smoothstep(0.34, 0.62, wy * 0.55 + grow.z * 0.4 + sin(at.x * 5.3 + at.y * 7.1) * sin(at.z * 6.1 - at.y * 5.3) * 0.2);
		ALBEDO = mix(ALBEDO, vec3(0.56, 0.61, 0.67), s * snow_cover * 0.92);
	}
	BACKLIGHT = ALBEDO * vec3(0.55, 0.6, 0.35) * (1.0 - 0.6 * snow_cover);
	ROUGHNESS = mix(0.78, 0.42, char_rim.a);
	SPECULAR = 0.25;
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;                    // both sides take the light of the crown's outside
	}
}
"""

## A tree's picture, upright and turned to the camera.
const PICTURE := """
shader_type spatial;
render_mode cull_disabled, world_vertex_coords;
uniform sampler2D sheet : source_color, filter_linear_mipmap, repeat_disable;
global uniform vec4 char_rim;
global uniform float snow_cover;
varying vec2 on;                     // where on the tree: -1..1 across, 0..1 up
varying vec3 right;
varying vec3 out_;
varying flat float yellow;
void vertex() {
	vec3 foot = MODEL_MATRIX[3].xyz;
	float s = length(MODEL_MATRIX[1].xyz);
	vec3 to = CAMERA_POSITION_WORLD - foot;
	out_ = normalize(vec3(to.x, 0.0, to.z) + vec3(0.0001, 0.0, 0.0));
	right = vec3(out_.z, 0.0, -out_.x);
	on = vec2(UV.x * 2.0 - 1.0, 1.0 - UV.y);
	vec2 size = vec2(length(MODEL_MATRIX[0].xyz), s);
#ifdef MANY
	float cell = INSTANCE_CUSTOM.x;
	float metres = INSTANCE_CUSTOM.y;
	float side = INSTANCE_CUSTOM.z > 0.5 ? 1.0 : 0.0;
	UV.x = mix(UV.x, 1.0 - UV.x, side);
	yellow = INSTANCE_CUSTOM.w;
#else
	float cell = COLOR.r * 255.0;
	float metres = UV2.x;
	yellow = 0.0;
#endif
	VERTEX = foot + right * on.x * 0.5 * metres * size.x + vec3(0.0, on.y * metres * size.y, 0.0);
	UV = (vec2(mod(floor(cell + 0.5), 4.0), floor((cell + 0.5) / 4.0)) + clamp(UV, 0.004, 0.996)) * vec2(0.25, 0.5);
}
void fragment() {
	vec4 t = texture(sheet, UV);
	if (t.a < 0.5) {
		discard;
	}
	ALBEDO = t.rgb * mix(vec3(1.0), vec3(1.5, 1.15, 0.6), yellow) * (0.62 + 0.5 * on.y) * (1.0 - 0.25 * char_rim.a);
	if (snow_cover > 0.0) {
		float light = dot(t.rgb, vec3(0.3, 0.6, 0.1));
		float tier = sin(on.y * 58.0 + abs(on.x) * 15.0 + sin(on.x * 21.0) * 0.8) * 0.5 + 0.5;      // it lies on the branches, in tiers
		float s = smoothstep(0.42, 0.8, tier * 0.6 + smoothstep(0.02, 0.11, light) * 0.34 + on.y * 0.16);
		ALBEDO = mix(ALBEDO, vec3(0.5, 0.55, 0.61), s * snow_cover * 0.88);
	}
	BACKLIGHT = ALBEDO * 0.3;
	ROUGHNESS = 0.85;
	SPECULAR = 0.15;
	vec3 n = normalize(right * on.x * 0.9 + vec3(0.0, on.y * 1.1 - 0.1, 0.0) + out_ * 0.6);
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
}
"""

static var _mats := {}
static var _quads := {}
static var _shades := {}
static var _globals_done := false

var level: Level
var dressing: StreetDressing
var rng := RandomNumberGenerator.new()
var _patches := {}            # Vector2i -> [[Transform3D, Color]]
var _drawn: Array[MultiMeshInstance3D] = []


static func register_globals() -> void:
	if _globals_done:
		return
	_globals_done = true
	RenderingServer.global_shader_parameter_add(&"hero_at", RenderingServer.GLOBAL_VAR_TYPE_VEC3, Vector3(0, -1000, 0))


static func ready_to_use() -> bool:
	return ResourceLoader.exists(DIR + "leaves.webp") and ResourceLoader.exists(DIR + "trees.webp")


## The material of leaves ("leaf"), of grass, weeds and ivy ("card"), of a single tree's picture ("tree") or of a wood of
## them ("trees").
static func material(kind: String) -> ShaderMaterial:
	if _mats.has(kind):
		return _mats[kind]
	register_globals()
	Snow.register_globals()
	CharShading._globals()   # how wet it is, and the near fade of the camera
	var sh := Shader.new()
	match kind:
		"leaf":
			sh.code = LEAF
		"card":
			sh.code = LEAF.replace("shader_type spatial;", "shader_type spatial;\n#define CARD")
		"tree":
			sh.code = PICTURE
		_:
			sh.code = PICTURE.replace("shader_type spatial;", "shader_type spatial;\n#define MANY")
	var m := ShaderMaterial.new()
	m.shader = sh
	m.set_shader_parameter("sheet", load(DIR + ("leaves.webp" if kind in ["leaf", "card"] else "trees.webp")))
	_mats[kind] = m
	return m


## Gives a freshly placed plant its leaves, and a tree the picture that takes over far away.
static func dress(inst: Node3D, n: String) -> void:
	if not n in MODELS or not ready_to_use():
		return
	var reach: float = NEAR_TREES[clampi(Settings.quality, 0, 2)]
	var far := FAR.has(n)
	for c in inst.find_children("*", "MeshInstance3D", true, false):
		var mi := c as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var src := mi.mesh.surface_get_material(i)
			if src and src.resource_name == "leaf":
				mi.set_surface_override_material(i, material("leaf"))
		mi.visibility_range_end = reach if far else reach * 1.25
		mi.visibility_range_end_margin = 3.0
		var sh := MeshInstance3D.new()
		sh.name = "Shade"
		sh.mesh = _shade(mi.mesh)
		sh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.add_child(sh)
	if far:
		var p := MeshInstance3D.new()
		p.name = "Far"
		p.mesh = _picture(n)
		p.material_override = material("tree")
		p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		p.visibility_range_begin = reach
		p.visibility_range_begin_margin = 3.0
		p.extra_cull_margin = float(FAR[n][1]) * 0.5
		inst.add_child(p)


## What throws a plant's shadow: its wood as it is, and every leaf card as four small solid triangles that cover as much as
## the leaves on it do. Cutting the leaves out of their cards once more for the shadows would cost more than drawing the
## whole plant, and the shadows on the ground look the same.
static func _shade(m: Mesh) -> ArrayMesh:
	if _shades.has(m):
		return _shades[m]
	var pts := PackedVector3Array()
	for i in m.get_surface_count():
		var ar := m.surface_get_arrays(i)
		var v: PackedVector3Array = ar[Mesh.ARRAY_VERTEX]
		var uv: PackedVector2Array = ar[Mesh.ARRAY_TEX_UV]
		var ix := PackedInt32Array()
		if ar[Mesh.ARRAY_INDEX] != null:
			ix = ar[Mesh.ARRAY_INDEX]
		else:
			ix.resize(v.size())
			for k in v.size():
				ix[k] = k
		var src := m.surface_get_material(i)
		var leaf := src != null and src.resource_name == "leaf"
		for k in range(0, ix.size(), 3):
			var a := v[ix[k]]
			var b := v[ix[k + 1]]
			var c := v[ix[k + 2]]
			if leaf:
				var mid := (a + b + c) / 3.0
				var at := (uv[ix[k]] + uv[ix[k + 1]] + uv[ix[k + 2]]) / 3.0
				var share: float = LEAFY[clampi(int(at.y * 4.0), 0, 3) * 4 + clampi(int(at.x * 4.0), 0, 3)]
				a = mid + (a - mid) * share
				b = mid + (b - mid) * share
				c = mid + (c - mid) * share
				if (a - c).cross(a - b).y < 0.0:     # every leaf turns its face up, to the light
					var t := b
					b = c
					c = t
			pts.append(a)
			pts.append(b)
			pts.append(c)
	var out := ArrayMesh.new()
	if not pts.is_empty():
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = pts
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	_shades[m] = out
	return out


## The card a tree's picture is drawn on: its place on the sheet in the colour, its size in the second UV.
static func _picture(n: String) -> Mesh:
	if not _quads.has(n):
		_quads[n] = _card(FAR[n][0], FAR[n][1])
	return _quads[n]


static func _card(cell: int, metres: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for c in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 0), Vector2(1, 1), Vector2(0, 1)]:
		st.set_color(Color8(cell, 0, 0))
		st.set_uv(Vector2(c.x, 1.0 - c.y))
		st.set_uv2(Vector2(metres, 0.0))
		st.set_normal(Vector3.UP)
		st.add_vertex(Vector3((c.x - 0.5) * metres, c.y * metres, 0.0))
	return st.commit()


## A wood of tree pictures. trees: [[name, position, size, 0..1 how yellow], ...]
static func wood(parent: Node3D, trees: Array) -> MultiMeshInstance3D:
	if trees.is_empty() or not ready_to_use():
		return null
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = _card(0, 1.0)
	Settings.batch(mm, trees.size())
	var top := 0.0
	for i in trees.size():
		var t: Array = trees[i]
		var f: Array = FAR[t[0]]
		mm.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * float(t[2])), t[1]))
		mm.set_instance_custom_data(i, Color(f[0], f[1], 1.0 if i % 2 else 0.0, t[3]))
		top = maxf(top, float(f[1]) * float(t[2]))
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.material_override = material("trees")
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.extra_cull_margin = top
	parent.add_child(mi)
	return mi


# --- grass, weeds and ivy on a level ------------------------------------------------------------------------

func build(lv: Level, d: StreetDressing) -> void:
	level = lv
	dressing = d
	name = "Plants"
	add_to_group("plants")
	rng.seed = int(lv.bounds.size.x * 13.0 + lv.bounds.size.y * 3.0) + 77
	if not ready_to_use():
		set_process(false)
		return
	var t0 := Time.get_ticks_msec()
	if not lv.winter:            # (in winter it all lies under the snow)
		_lawns()
		_weeds()
	var n := 0
	for k in _patches:
		n += (_patches[k] as Array).size()
	_grow(_tuft(), 0.0)
	var ivy := _ivy()
	apply_quality()
	print("Plants: %d tufts, %d patches of ivy in %d ms" % [n, ivy, Time.get_ticks_msec() - t0])


func _process(_delta: float) -> void:
	var h := Game.player
	RenderingServer.global_shader_parameter_set(&"hero_at", h.global_position if is_instance_valid(h) else Vector3(0, -1000, 0))


func apply_quality() -> void:
	var q := clampi(Settings.quality, 0, 2)
	for k in ["leaf", "card"]:
		material(k).set_shader_parameter("sway", 1.0 if q > 0 else 0.0)
	for mi in _drawn:
		var ivy := bool(mi.get_meta("ivy", false))
		mi.visible = q > 0 or ivy
		mi.visibility_range_end = 90.0 if ivy else float(NEAR_GRASS[q])
		if not ivy:
			mi.multimesh.visible_instance_count = int(mi.multimesh.instance_count * (0.55 if q == 1 else 1.0))


func _tuft_at(p: Vector3, cell: String, size: float, dry := 0.0, lawn := false) -> void:
	var k := Vector2i((Vector2(p.x, p.z) / PATCH).floor())
	if not _patches.has(k):
		_patches[k] = []
	var wide := size * rng.randf_range(1.0, 1.4) * (1.8 if cell == "turf" else 1.0)
	var b := Basis(Vector3.UP, rng.randf() * TAU).scaled_local(Vector3(wide, size, wide))
	(_patches[k] as Array).append([Transform3D(b, p + Vector3(0, -0.03, 0)), Color(CELLS[cell], rng.randf_range(0.72, 1.0),
			clampf(dry + rng.randf_range(-0.2, 0.2), 0.0, 1.0) + (2.0 if lawn else 0.0), minf(1.0, size))])


## Grass on everything that looks like a meadow: short turf in drifts with bare patches between, and taller tufts in it.
func _lawns() -> void:
	var drift := FastNoiseLite.new()
	drift.seed = rng.randi()
	drift.frequency = 0.06
	for s in level._surfaces:
		if s.size() < 4 or s[3] != "grass":
			continue
		var r: Rect2 = s[0]
		for i in int(r.get_area() * 3.4):
			var p := Vector2(rng.randf_range(r.position.x, r.end.x), rng.randf_range(r.position.y, r.end.y))
			var k := drift.get_noise_2d(p.x, p.y) + 0.5 + drift.get_noise_2d(p.x * 3.0 + 90.0, p.y * 3.0) * 0.35
			if rng.randf() > smoothstep(0.12, 0.62, k):
				continue
			var top := dressing._top(p)
			if top.is_empty() or float(top[0]) > float(s[1]) + 0.001 or dressing._solid_at(p):
				continue
			var roll := rng.randf()
			var cell := "turf" if roll < 0.9 else ("grass" if roll < 0.94 else ("straw" if roll < 0.985 else "weed"))
			var size := rng.randf_range(0.34, 0.6) * (0.75 + 0.5 * k) if cell == "turf" else rng.randf_range(0.3, 0.55)
			_tuft_at(Vector3(p.x, top[0], p.y), cell, size, 0.05 + 0.22 * k, true)


## Weeds where nobody treads: at the foot of walls and fences, between the rails, in bare earth.
func _weeds() -> void:
	var b := level.bounds
	for i in int(b.get_area() / 14.0):
		var p := Vector2(rng.randf_range(b.position.x, b.end.x), rng.randf_range(b.position.y, b.end.y))
		var top := dressing._top(p)
		if top.is_empty() or not top[1] in ["dirt", "gravel"] or dressing._solid_at(p):
			continue
		for k in rng.randi_range(1, 3):
			var q := p + Vector2(rng.randf_range(-0.6, 0.6), rng.randf_range(-0.6, 0.6))
			_tuft_at(Vector3(q.x, top[0], q.y), ["turf", "turf", "straw", "weed"][rng.randi() % 4], rng.randf_range(0.2, 0.4), 0.45)
	if dressing._boxes.is_empty():
		return
	for i in mini(int(dressing._perimeter / 2.6), 7000):
		var box: Rect2 = dressing._boxes[dressing._weighted_box()]
		var u := rng.randf()
		var out := rng.randf_range(0.05, 0.3)
		var p: Vector2
		match rng.randi() % 4:
			0: p = Vector2(box.position.x + u * box.size.x, box.position.y - out)
			1: p = Vector2(box.position.x + u * box.size.x, box.end.y + out)
			2: p = Vector2(box.position.x - out, box.position.y + u * box.size.y)
			_: p = Vector2(box.end.x + out, box.position.y + u * box.size.y)
		var top := dressing._top(p)
		if top.is_empty() or dressing._solid_at(p):
			continue
		var soft: bool = top[1] in ["dirt", "gravel"]
		if not soft and rng.randf() < 0.45:
			continue
		var roll := rng.randf()
		var cell := "turf" if roll < 0.46 else ("grass" if roll < 0.6 else ("straw" if roll < 0.7 else ("weed" if roll < 0.86 else "nettle")))
		var size := rng.randf_range(0.2, 0.36) * (1.4 if soft else 1.0) * (1.9 if cell == "nettle" else 1.0)
		for k in rng.randi_range(1, 4):
			_tuft_at(Vector3(p.x + rng.randf_range(-0.25, 0.25), top[0], p.y + rng.randf_range(-0.12, 0.12)), cell, size * rng.randf_range(0.7, 1.1), 0.35)


## Ivy up the bare stretches of side walls: patches that climb from the ground, wide at the foot, and thin out on top.
func _ivy() -> int:
	var list: Array = []
	for b in level.buildings:
		var spots := level._wanted_spots(String(b.name))
		if spots.is_empty() or rng.randf() > 0.42:
			continue
		var basis := Basis(Vector3.UP, deg_to_rad(float(b.rot)))
		for sp in spots:
			if rng.randf() > 0.5:
				continue
			var nrm: Vector3 = basis * (sp[1] as Vector3)
			var foot: Vector3 = (b.pos as Vector3) + basis * (sp[0] as Vector3)
			if level._open_ground(foot + nrm * 1.2) and level._wall_free(foot, 1.7):
				level._walls_used.append(foot)
				climb(list, foot, nrm, minf(float(b.h) - 1.0, rng.randf_range(3.5, 9.0)), rng.randf_range(0.7, 1.3))
	for w in level.ivy_walls:
		climb(list, w[0], w[1], w[2], w[3])
	if list.is_empty():
		return 0
	for e in list:
		var o: Vector3 = (e[0] as Transform3D).origin
		var k := Vector2i((Vector2(o.x, o.z) / PATCH).floor())
		if not _patches.has(k):
			_patches[k] = []
		(_patches[k] as Array).append(e)
	_grow(_leafcard(), 1.0)
	return list.size()


func climb(list: Array, foot: Vector3, nrm: Vector3, height: float, half: float) -> void:
	var right := Vector3.UP.cross(nrm)
	for strand in rng.randi_range(2, 4):
		var x := rng.randf_range(-half, half)
		var y := 0.0
		var top := height * rng.randf_range(0.55, 1.0)
		while y < top:
			var s := rng.randf_range(0.75, 1.15) * lerpf(1.1, 0.62, y / height)
			var turn := Basis(right, Vector3.UP, nrm).rotated(nrm, rng.randf_range(-0.6, 0.6)).rotated(right, rng.randf_range(-0.2, 0.02))
			list.append([Transform3D(turn.scaled_local(Vector3(s * (1.0 if rng.randf() < 0.5 else -1.0), s, s)),
					foot + right * x + Vector3(0, y - 0.15, 0) + nrm * rng.randf_range(0.03, 0.1)),
					Color(CELLS["ivy_a" if rng.randf() < 0.5 else "ivy_b"], rng.randf_range(0.6, 0.95), rng.randf() * 0.35, 0.16)])
			y += s * rng.randf_range(0.42, 0.6)
			x += rng.randf_range(-0.32, 0.32)


## Turns the collected plants into one MultiMesh per square.
func _grow(mesh: Mesh, ivy: float) -> void:
	for k in _patches:
		var list: Array = _patches[k]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = mesh
		Settings.batch(mm, list.size())
		var c := Vector3((k.x + 0.5) * PATCH, 0.0, (k.y + 0.5) * PATCH)
		for i in list.size():
			var xf: Transform3D = list[i][0]
			xf.origin -= c
			mm.set_instance_transform(i, xf)
			mm.set_instance_custom_data(i, list[i][1])
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		mi.material_override = material("card")
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.position = c
		mi.set_meta("ivy", ivy > 0.5)
		add_child(mi)
		_drawn.append(mi)
	_patches.clear()


## A tuft: two upright cards that cross, one metre high, lit like the ground it stands on.
static func _tuft() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 2:
		var b := Basis(Vector3.UP, PI * 0.5 * i)
		for c in [Vector2(0, 0), Vector2(1, 1), Vector2(1, 0), Vector2(0, 0), Vector2(0, 1), Vector2(1, 1)]:
			st.set_color(Color(c.y, 0.5, 1.0, 0.0))
			st.set_uv(Vector2(c.x, 1.0 - c.y))
			st.set_normal(Vector3.UP)
			st.add_vertex(b * Vector3(c.x - 0.5, c.y, 0.0))
	return st.commit()


## One card a metre square that hangs on a wall, bulging out a little.
static func _leafcard() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_quad(st, Basis.IDENTITY, Vector3(0, 0.45, 0.9).normalized(), 0.08)
	return st.commit()


static func _quad(st: SurfaceTool, b: Basis, n: Vector3, bulge: float) -> void:
	for half in 2:
		var x0 := -0.5 + 0.5 * half
		for c in [Vector2(0, 0), Vector2(1, 1), Vector2(1, 0), Vector2(0, 0), Vector2(0, 1), Vector2(1, 1)]:
			var x: float = x0 + 0.5 * c.x
			st.set_color(Color(c.y, 0.5, 1.0, 0.0))
			st.set_uv(Vector2(x + 0.5, 1.0 - c.y))
			st.set_normal((n + b.x * x * 0.6).normalized())
			st.add_vertex(b * Vector3(x, c.y, bulge * (1.0 - absf(x) * 2.0)))
