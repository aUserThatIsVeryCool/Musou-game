class_name Valley
extends Node3D
## The country round the Kessel Dam (DamLevel): the mountains, the woods on their feet, the gorge with its cliffs, its river and the
## water that falls from the spillways, and the lake behind the dam.
##
## - The mountains are one mesh and one picture made by tools/gen_mountains.py: the picture holds the lie of the ground, the long
##   shadows of this stage's one sun and the woods, so the shader needs next to nothing. The camera sees 400 m; whatever lies further
##   away is drawn on a thin shell in front of that, in its true direction, so that the peaks can stand a kilometre off.
## - The cliffs follow the outline of the map's raster (ShoreLevel), always a little outside of it: nobody stands on air.
## - Falls, river and lake are shaders on a few strips; the soldiers who are thrown over end in one or the other.

const MESH := "res://assets/models/kessel_valley.glb"
const PICTURE := "res://assets/textures/kessel_valley.png"
const BED := -56.4                   # the bottom of the gorge
const LAKE := -1.5                   # Sea.LEVEL: the splashes of the harbour fit

const LAND := """
shader_type spatial;
render_mode skip_vertex_transform, cull_back, fog_disabled, shadows_disabled, specular_disabled;
//SKY//
uniform sampler2D lie : filter_linear_mipmap_anisotropic, repeat_enable;     // rg normal x z, b sun, a woods
uniform sampler2D noise : filter_linear_mipmap, repeat_enable;
uniform sampler2D snow_n : filter_linear_mipmap, repeat_enable;
uniform vec3 haze = vec3(0.4);
uniform float density = 0.002;
varying vec3 at;
varying float dist;
varying float sunlit;                    // how much sun reaches here: light() needs it
void vertex() {
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 d = at - CAMERA_POSITION_WORLD;
	dist = length(d);
	// beyond 300 m everything is drawn closer, in the same direction and in the same order
	float k = dist > 300.0 ? (300.0 + 84.0 * (1.0 - exp(-(dist - 300.0) / 330.0))) / dist : 1.0;
	VERTEX = (VIEW_MATRIX * vec4(CAMERA_POSITION_WORLD + d * k, 1.0)).xyz;
	NORMAL = normalize((VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
}
void fragment() {
	vec4 t = texture(lie, UV);
	vec3 n;
	n.xz = t.rg * 2.0 - 1.0;
	n.y = sqrt(max(1.0 - dot(n.xz, n.xz), 0.02));
	vec4 na = texture(noise, at.xz / 61.0);
	// down the fall line the rock is streaked, across it lies in ledges that hold snow
	float facing = smoothstep(0.35, 0.65, n.x * n.x / max(dot(n.xz, n.xz), 0.01));         // which way the slope looks: east or west, north or south
	vec4 nb = mix(texture(noise, vec2(at.x / 13.0, at.y / 37.0)), texture(noise, vec2(at.z / 13.0 + 0.4, at.y / 37.0)), facing);
	vec4 nd = mix(texture(noise, vec2(at.x / 47.0 + 0.2, at.y / 23.0 + at.x / 90.0)), texture(noise, vec2(at.z / 47.0, at.y / 23.0 - at.z / 90.0)), facing);
	vec4 nc = texture(noise, at.xz / 13.0);
	float close = 1.0 - smoothstep(120.0, 520.0, dist);      // small things are small out there: no zebra stripes
	float steep = n.y + ((nb.b - 0.5) * 0.12 + (nd.b - 0.5) * 0.12) * (0.45 + 0.55 * close) + (na.b - 0.5) * mix(0.26, 0.09, close);
	float rock = 1.0 - smoothstep(mix(0.66, 0.62, close), mix(0.79, 0.72, close), steep);
	rock *= 0.72 + 0.28 * close;
	// a cliff the mesh itself makes (the walls of the gorge on its way out)
	vec3 face = normalize(cross(dFdx(at), dFdy(at)));
	float wall = (1.0 - smoothstep(0.30, 0.55, abs(face.y))) * step(dist, 520.0);
	if (wall > 0.0) {
		vec4 nw = texture(noise, vec2((at.x - at.z) / 23.0, at.y / 9.0));
		rock = max(rock, wall * smoothstep(0.12, 0.3, nw.b + 0.12));
		n = normalize(mix(n, vec3(face.x, 0.25, face.z) * sign(dot(face, CAMERA_POSITION_WORLD - at)), wall * 0.8));
	}
	vec3 stone = mix(vec3(0.105, 0.11, 0.125), vec3(0.215, 0.215, 0.225), nb.r * 0.6 + nd.r * 0.4);
	stone = mix(stone, vec3(0.6, 0.65, 0.71), 0.16 * (1.0 - close));      // snow in every crack
	vec3 white = vec3(0.6, 0.65, 0.71) * (0.9 + 0.16 * na.r);
	vec3 c = mix(white, stone, rock);
	// the woods: dark firs with snow between and on them
	float wood = max(t.a - 0.06, 0.0) / 0.94;
	float fir = smoothstep(0.36, 0.52, nc.b * 0.7 + wood * 0.42) * smoothstep(0.1, 0.4, wood);
	fir = mix(fir, wood * (0.62 + 0.3 * na.b), smoothstep(170.0, 420.0, dist));
	c = mix(c, mix(vec3(0.028, 0.042, 0.036), white * 0.5, 0.22 + 0.3 * nc.r), fir * 0.9 * smoothstep(60.0, 150.0, dist));
	if (dist < 70.0) {
		vec2 s = texture(snow_n, at.xz / 5.2).rg * 2.0 - 1.0;
		n = normalize(n + vec3(s.x, 0.0, s.y) * 0.55 * (1.0 - smoothstep(30.0, 70.0, dist)) * (1.0 - rock));
	}
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	// the air between, the colour of the sky behind it
	float far = max(1.0 - exp(-density * dist * (1.0 - 0.45 * smoothstep(-20.0, 240.0, at.y))) - 0.02, 0.0) / 0.98;
	vec3 dir = at - CAMERA_POSITION_WORLD;
	vec3 air = haze * 0.45 + sky_at(atan(dir.x, -dir.z) / TAU, 1.5, 5.0) * 0.4;
	ALBEDO = c * (1.0 - far);
	EMISSION = as_shown(air) * far;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	AO = 0.72 + 0.28 * t.b;                  // less of the sky's light in the hollows that lie in the shade
	AO_LIGHT_AFFECT = 0.0;
	sunlit = t.b;
}
void light() {
	if (LIGHT_IS_DIRECTIONAL) {
		DIFFUSE_LIGHT += clamp(dot(NORMAL, LIGHT), 0.0, 1.0) * sunlit * LIGHT_COLOR / PI;
	}
}
"""

const LAKE_SHADER := """
shader_type spatial;
render_mode depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx, fog_disabled;
//SKY//
uniform sampler2D waves : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D noise : filter_linear_mipmap, repeat_enable;
uniform sampler2D snow : source_color, filter_linear_mipmap, repeat_enable;
uniform vec3 haze = vec3(0.4);
uniform float density = 0.002;
uniform float now = 0.0;
varying vec3 at;
void vertex() {
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
void fragment() {
	vec2 w = at.xz;
	float dist = length(VERTEX);
	// open water before the dam, where the intakes keep it moving; then broken floes, then the closed sheet
	float off = -w.y - 110.0 - 14.0 * exp(-w.x * w.x / 700.0);
	float n1 = texture(noise, w / 83.0).r;
	float n2 = texture(noise, w / 23.0 + vec2(now * 0.0006, 0.0)).b;
	float n3 = texture(noise, w.yx / 9.0).b;
	float shut = smoothstep(24.0, 74.0, off + (n1 - 0.5) * 46.0);
	float edge = n2 * 0.62 + n3 * 0.38 - (1.08 - shut * 1.12);
	float ice = smoothstep(0.0, 0.018, edge);
	float rim = ice * (1.0 - smoothstep(0.02, 0.06, edge));                // the pressed-up edge of a floe
	float crack = 1.0 - smoothstep(0.0, 0.014, abs(texture(noise, w / 47.0 + 0.3).b - 0.5));
	crack = max(crack, 1.0 - smoothstep(0.0, 0.01, abs(texture(noise, w.yx / 31.0 + 0.6).b - 0.46)));
	vec2 a = texture(waves, w / 9.0 + vec2(now * 0.017, now * 0.011)).rg * 2.0 - 1.0;
	vec2 b = texture(waves, w.yx / 5.3 + vec2(-now * 0.021, now * 0.015)).rg * 2.0 - 1.0;
	vec2 slope = (a * 0.13 + b * 0.09) * (1.0 - ice) * (1.0 - smoothstep(40.0, 220.0, dist));
	vec3 sn = texture(snow, w / 6.1).rgb;
	float drift = smoothstep(0.35, 0.62, n1 * 0.5 + n3 * 0.5);                // blown bare in places
	vec3 top = mix(vec3(0.30, 0.42, 0.50), sn, 0.35 + 0.6 * drift);
	top = mix(top, vec3(0.12, 0.22, 0.29), crack * 0.6 * shut);
	top = mix(top, vec3(0.62, 0.68, 0.73), rim);
	vec3 body = mix(vec3(0.012, 0.035, 0.05), top, ice);
	vec3 n = normalize(vec3(slope.x, 1.0, slope.y));
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	float far = max(1.0 - exp(-density * dist) - 0.02, 0.0) / 0.98;
	vec3 dir = at - CAMERA_POSITION_WORLD;
	vec3 air = haze * 0.45 + sky_at(atan(dir.x, -dir.z) / TAU, 1.5, 5.0) * 0.4;
	ALBEDO = body * (1.0 - far);
	EMISSION = as_shown(air) * far;
	ROUGHNESS = mix(0.05, mix(0.32, 0.85, drift), ice);
	SPECULAR = mix(0.5, 0.35, ice);
}
"""

## Water that falls or rushes: UV.y runs along with it (metres), UV.x across (0..1); COLOR.r: how white, COLOR.a: how much of it there is.
const TORRENT := """
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_opaque, diffuse_burley, specular_schlick_ggx, shadows_disabled;
uniform sampler2D noise : filter_linear_mipmap, repeat_enable;
uniform float now = 0.0;
uniform float speed = 9.0;
uniform float wide = 6.0;
uniform float fall = 1.0;              // 1: a curtain (see-through at the edges), 0: a river
uniform float thin = 0.0;              // 1: it has run dry
varying vec4 tone;
void vertex() {
	tone = COLOR;
}
void fragment() {
	vec2 p = vec2(UV.x * wide, UV.y);
	float long_ = mix(1.0, 2.6, fall);         // falling water is drawn out into threads
	float a = texture(noise, vec2(p.x / mix(2.3, 1.5, fall), p.y / (21.0 * long_) - now * speed / (21.0 * long_))).b;
	float b = texture(noise, vec2(p.x / mix(1.1, 0.62, fall) + 0.4, p.y / (9.0 * long_) - now * speed * 1.25 / (9.0 * long_))).b;
	float c = texture(noise, vec2(p.x / 6.0, p.y / 40.0 - now * speed * 0.7 / 40.0)).r;
	float white = clamp(a * 0.55 + b * 0.45 + (c - 0.5) * 0.4 + tone.r - 0.5, 0.0, 1.0);
	float side = min(UV.x, 1.0 - UV.x) * wide;
	ALBEDO = mix(vec3(0.05, 0.13, 0.15), vec3(0.72, 0.78, 0.82), smoothstep(0.32, 0.72, white));
	ROUGHNESS = mix(0.12, 0.9, white);
	SPECULAR = 0.4;
	float hole = a * 0.6 + b * 0.4;
	if (fall > 0.5 && (hole > side * 1.3 + 0.32 || hole > 1.03 - thin * 1.05)) {
		discard;
	}
	NORMAL = normalize(NORMAL + vec3(a - 0.5, 0.0, b - 0.5) * 0.7);
}
"""

const RIVER_WAY := [Vector2(0, -58), Vector2(-2, -46), Vector2(-7, -30), Vector2(-2, -10), Vector2(6, 8), Vector2(22, 21),
	Vector2(48, 27), Vector2(88, 28), Vector2(132, 33), Vector2(190, 48), Vector2(290, 82), Vector2(420, 126)]
const RIVER_WIDE := 15.0
const SPILLS := [-10.0, 0.0, 10.0]          # x of the three spillways
## The water's way down a chute (tools/gen_dam.py): height and how far out from the middle of the crest.
const CHUTE := [Vector2(-8.6, 13.7), Vector2(-9.1, 15.0), Vector2(-11.2, 18.4), Vector2(-20.2, 23.4), Vector2(-29.2, 28.3), Vector2(-38.2, 33.2), Vector2(-47.1, 38.1),
	Vector2(-49.5, 41.6), Vector2(-49.7, 45.6), Vector2(-51.6, 49.0), Vector2(-55.9, 52.0)]
const DAM := Vector3(0, 0, -101)            # the middle of the crest

var level: ShoreLevel
var time := 0.0
var _mats: Array[ShaderMaterial] = []       # that want the time
var _airy: Array[ShaderMaterial] = []       # that want the colour of the air
var _env: Environment
var _sky: StageSky
var _tick := 0.0
var _spray: CPUParticles3D


func build(lv: ShoreLevel) -> void:
	level = lv
	name = "Valley"
	_mountains()
	_woods()
	_cliffs()
	_bed()
	_falls()
	_lake()


func _shader(code: String, lit_by_sky := false) -> ShaderMaterial:
	var sh := Shader.new()
	sh.code = code.replace("//SKY//", StageSky.SAMPLER)
	var m := ShaderMaterial.new()
	m.shader = sh
	m.set_shader_parameter("noise", GroundShading.map("weather"))
	if lit_by_sky:
		_airy.append(m)
	return m


func _mesh(m: Mesh, mat: Material, at := Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = m
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.position = at
	add_child(mi)
	return mi


func _mountains() -> void:
	var root := (load(MESH) as PackedScene).instantiate()
	var src := root.find_children("*", "MeshInstance3D", true, false)[0] as MeshInstance3D
	var mat := _shader(LAND, true)
	mat.set_shader_parameter("lie", load(PICTURE))
	mat.set_shader_parameter("snow_n", GroundShading.map("snow_n"))
	var mi := _mesh(src.mesh, mat)
	mi.extra_cull_margin = 16384.0
	mi.custom_aabb = AABB(Vector3(-3000, -3000, -3000), Vector3(6000, 6000, 6000))
	root.free()


## The firs on the slopes, in eight sectors round the map.
func _woods() -> void:
	var raw := Marshalls.base64_to_raw(KesselWoods.TREES)
	var sectors := {}
	var some := [0.55, 0.8, 1.0][clampi(Settings.quality, 0, 2)] as float
	for i in KesselWoods.COUNT:
		if fmod(i * 0.618, 1.0) > some:
			continue
		var p := Vector3(raw.decode_s16(i * 8), raw.decode_s16(i * 8 + 2), raw.decode_s16(i * 8 + 4)) / 20.0
		var k := raw.decode_s16(i * 8 + 6)
		var key := int(floorf(atan2(p.x, p.z) / TAU * 8.0))
		if not sectors.has(key):
			sectors[key] = []
		sectors[key].append(["pine_a" if k % 2 else "pine_b", p, float(k / 2) / 100.0, 0.0])
	for key in sectors:
		Plants.wood(self, sectors[key])


# --- the gorge ------------------------------------------------------------------------------------------------

## The outline of the land along the gorge (the bridges do not count): lists of points 2 m apart, the land on their left.
func _outline() -> Array:
	var next := {}
	var open_ := func(i: int, j: int) -> bool:
		return level._cell(i, j) in [ShoreLevel.DROP, ShoreLevel.DECK]
	for j in level._rn.y:
		for i in level._rn.x:
			if level._cell(i, j) != ShoreLevel.SOIL:
				continue
			# round a cell of land clockwise, seen from above with z to the south: the open side is on the left
			if open_.call(i, j - 1):
				next[Vector2i(i, j)] = Vector2i(i + 1, j)
			if open_.call(i + 1, j):
				next[Vector2i(i + 1, j)] = Vector2i(i + 1, j + 1)
			if open_.call(i, j + 1):
				next[Vector2i(i + 1, j + 1)] = Vector2i(i, j + 1)
			if open_.call(i - 1, j):
				next[Vector2i(i, j + 1)] = Vector2i(i, j)
	var starts := next.keys()
	var ends := {}
	for k in next:
		ends[next[k]] = true
	starts = starts.filter(func(k): return not ends.has(k))
	var out := []
	for s in starts + next.keys():
		if not next.has(s):
			continue
		var line := PackedVector2Array([Vector2(s + level._ro) * 2.0])
		var c: Vector2i = s
		while next.has(c):
			var d: Vector2i = next[c]
			next.erase(c)
			line.append(Vector2(d + level._ro) * 2.0)
			c = d
		out.append(line)
	return out


func _cliffs() -> void:
	var n := FastNoiseLite.new()
	n.seed = 7
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.frequency = 1.0
	# rows down the wall: how far out from the edge, height, how rough
	var rows := [[-1.7, 0.012, 0.0], [-0.8, 0.09, 0.15], [0.0, 0.13, 0.7], [0.35, -0.12, 0.75], [0.45, -0.9, 0.9], [0.3, -2.6, 1.1], [0.5, -5.0, 1.3],
		[1.1, -8.5, 1.6], [1.4, -13.0, 1.9], [2.3, -18.5, 2.2], [2.6, -25.0, 2.6], [3.8, -32.0, 2.9], [4.6, -40.0, 3.2], [7.5, -48.0, 3.4], [12.0, -57.5, 3.0]]
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(0)
	var base := 0
	for line: PackedVector2Array in _outline():
		if line.size() < 3:
			continue
		var m := line.size()
		var shut := line[0].distance_to(line[m - 1]) < 0.1
		# where the outside is, smoothed round the corners
		var side := PackedVector2Array()
		for i in m:
			var a := line[maxi(i - 1, 0)]
			var b := line[mini(i + 1, m - 1)]
			if shut and (i == 0 or i == m - 1):
				a = line[m - 2]
				b = line[1]
			var d := (b - a).normalized()
			side.append(Vector2(d.y, -d.x))
		for turn in 3:
			var s2 := side.duplicate()
			for i in m:
				var a := side[maxi(i - 1, 0)] if not shut or i > 0 else side[m - 2]
				var b := side[mini(i + 1, m - 1)] if not shut or i < m - 1 else side[1]
				s2[i] = (a + side[i] * 2.0 + b).normalized()
			side = s2
		for i in m:
			for r in rows.size():
				var row: Array = rows[r]
				var p := line[i]
				var o := side[i]
				var y: float = row[1]
				var rough: float = row[2]
				var k1 := n.get_noise_3d(p.x * 0.055, y * 0.05, p.y * 0.055)
				var k2 := n.get_noise_3d(p.x * 0.17 + 9.0, y * 0.16, p.y * 0.17)
				var out: float = row[0] + (1.25 if r >= 2 else 0.0)
				out += rough * (0.75 * k1 + 0.6 * k2)
				if r >= 2:
					out = maxf(out, 0.75)            # never inside the line people stop at
				if r > 3:
					y += 0.7 * rough * n.get_noise_3d(p.x * 0.12, y * 0.2, p.y * 0.12 + 31.0)
				var q := p + o * out
				st.set_color(Color.WHITE * lerpf(1.0, 0.5, clampf(-y / 50.0, 0.0, 1.0)))
				st.add_vertex(Vector3(q.x, y, q.y))
		for i in m - 1:
			for r in rows.size() - 1:
				var a := base + i * rows.size() + r
				var b := a + rows.size()
				for v in [a, a + 1, b, b, a + 1, b + 1]:
					st.add_index(v)
		base += m * rows.size()
	st.generate_normals()
	var mi := _mesh(st.commit(), SurfaceShading.plain("rock", Color(0.74, 0.7, 0.68)))
	mi.name = "Cliffs"


func _strip(way: Array, wide: Callable, up: Vector3, tone: Callable) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var run := 0.0
	for i in way.size():
		var a: Vector3 = way[maxi(i - 1, 0)]
		var b: Vector3 = way[mini(i + 1, way.size() - 1)]
		var across := (b - a).cross(up).normalized() * float(wide.call(i)) * 0.5
		if i > 0:
			run += (way[i] as Vector3).distance_to(way[i - 1])
		for s in 3:
			st.set_uv(Vector2(s * 0.5, run))
			st.set_color(tone.call(i))
			st.add_vertex(way[i] + across * (s - 1.0))
	for i in way.size() - 1:
		for s in 2:
			var a := i * 3 + s
			for v in [a, a + 1, a + 3, a + 1, a + 4, a + 3]:
				st.add_index(v)
	st.generate_normals()
	return st.commit()


func _bed() -> void:
	# stones and snow at the bottom
	var r := Rect2(-78, -98, 330, 200)
	var pm := PlaneMesh.new()
	pm.size = r.size
	var c := r.get_center()
	_mesh(pm, GroundShading.material("snow_mud", r.grow(4.0), Color(0.7, 0.74, 0.8)), Vector3(c.x, BED, c.y)).name = "Bed"
	var curve := Curve2D.new()
	for i in RIVER_WAY.size():
		var a: Vector2 = RIVER_WAY[maxi(i - 1, 0)]
		var b: Vector2 = RIVER_WAY[mini(i + 1, RIVER_WAY.size() - 1)]
		curve.add_point(RIVER_WAY[i], -(b - a) * 0.17, (b - a) * 0.17)
	var way := []
	var l := curve.get_baked_length()
	var steps := int(l / 7.0)
	for i in steps + 1:
		var p := curve.sample_baked(l * i / steps)
		way.append(Vector3(p.x, BED + 0.35 - 0.12 * maxf(Vector2(p.x, p.y + 16.0).length() - 145.0, 0.0), p.y))
	var mat := _shader(TORRENT)
	mat.set_shader_parameter("fall", 0.0)
	mat.set_shader_parameter("speed", 4.6)
	mat.set_shader_parameter("wide", RIVER_WIDE)
	_mats.append(mat)
	_mesh(_strip(way, func(i): return RIVER_WIDE * (2.2 if i < 1 else (1.6 if i < 2 else 1.0)), Vector3.UP,
			func(i): return Color(clampf(0.95 - i * 0.07, 0.34, 0.95), 0, 0, 1)), mat).name = "River"


## Three curtains of water down the face of the dam, and the spray where they strike.
func _falls() -> void:
	for x in SPILLS:
		var way := []
		for c: Vector2 in CHUTE:
			way.append(DAM + Vector3(x, c.x, c.y))
		var mat := _shader(TORRENT)
		mat.set_shader_parameter("speed", 13.0)
		mat.set_shader_parameter("wide", 5.6)
		_mats.append(mat)
		_mesh(_strip(way, func(i): return 5.7 + (0.5 * (i - 7) if i > 7 else 0.0), Vector3.BACK, func(i): return Color(lerpf(0.66, 1.05, i / 10.0), 0, 0, 1)), mat).name = "Fall"
	var spray := Water.emitter(self, "mist", 9.0, 9.0, 22, 5.0)
	_spray = spray
	spray.position = DAM + Vector3(0, BED + 3.0, 51.0)
	spray.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	spray.emission_box_extents = Vector3(18, 1.5, 3)
	spray.gravity = Vector3(0, 0.5, 0.25)
	spray.visibility_aabb = AABB(Vector3(-40, -10, -20), Vector3(80, 45, 50))
	spray.preprocess = 5.0
	spray.emitting = true


## The gates are shut and the turbines stand still: the falls thin out and are gone after `secs`.
func dry_up(secs: float) -> void:
	for f: MeshInstance3D in find_children("Fall*", "MeshInstance3D", false, false):
		var m := f.material_override as ShaderMaterial
		var t := create_tween()
		t.tween_method(func(k: float): m.set_shader_parameter("thin", k), 0.0, 1.0, secs)
		t.tween_callback(func(): f.visible = false)
	if _spray:
		_spray.emitting = false


# --- the lake -------------------------------------------------------------------------------------------------

func _lake() -> void:
	var pm := PlaneMesh.new()
	pm.size = Vector2(620, 420)
	var mat := _shader(LAKE_SHADER, true)
	mat.set_shader_parameter("waves", Sea._waves())
	mat.set_shader_parameter("snow", GroundShading.map("snow"))
	_mats.append(mat)
	_mesh(pm, mat, Vector3(20, LAKE, -108.0 - 210.0)).name = "Lake"


func _process(delta: float) -> void:
	time += delta
	for m in _mats:
		m.set_shader_parameter("now", time)
	_tick -= delta
	if _tick > 0.0:
		return
	_tick = 0.3
	if _env == null:
		var we := get_tree().get_first_node_in_group("world_env") as WorldEnvironment
		if we == null:
			return
		_env = we.environment
		_sky = _env.sky.sky_material as StageSky if _env.sky else null
	var hz := _env.fog_light_color.srgb_to_linear() * _env.fog_light_energy
	for m in _airy:
		m.set_shader_parameter("haze", Vector3(hz.r, hz.g, hz.b))
		m.set_shader_parameter("density", _env.fog_density)
		if _sky:
			_sky.copy_to(m)
