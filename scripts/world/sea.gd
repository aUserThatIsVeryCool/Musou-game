class_name Sea
extends Node3D
## The open water of a harbour: one sheet from the quay walls to the horizon, a little below the streets.
##
## - Two layers of waves run across each other over a slow swell; gusts of wind roughen patches of it. The sky is
##   mirrored in it, the sun glitters on the waves.
## - Foam where it meets walls, piers and hulls (a map of the land, drawn once when the level is built), white caps
##   further out.
## - Far away it fades into the same air as the hills (StageSky), and a rim of sea moves with the camera and closes the
##   gap to the horizon.
## - `height()` is the swell on the script's side, so that boats and buoys ride on it (`float_on`).
## Works in all three renderers: no reading of the depth or of the picture behind it.

const LEVEL := -1.5              # metres: the mean water line
const STEP := 6.0                # metres between two points of the sheet near the map
const NEAR_ROUND := 110.0        # how far past the map the fine sheet reaches
const REACH := 640.0             # how far the coarse one does
const RIM_R := 372.0             # the rim at the horizon (in front of Backdrop's hills)
const SWELL := 0.1

const SHADER := """
shader_type spatial;
render_mode depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx, fog_disabled;
//SKY//
uniform sampler2D waves : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D noise : filter_linear_mipmap, repeat_enable;       // r soft, b ragged
uniform sampler2D shore : filter_linear_mipmap, repeat_disable;      // where land (or a hull) is
uniform vec4 shore_rect = vec4(0.0, 0.0, 1.0, 1.0);                  // x, z, 1 / width, 1 / depth
uniform vec3 deep : source_color = vec3(0.05, 0.19, 0.24);
uniform vec3 shoal : source_color = vec3(0.12, 0.31, 0.31);
uniform vec3 haze = vec3(0.4);
uniform float density = 0.002;
uniform float now = 0.0;
uniform float swell = 0.1;
varying vec3 at;
//AIR//

float lift(vec2 p, float t) {
	return (sin(p.x * 0.19 + t * 0.9) * 0.45 + sin(p.y * 0.23 - t * 1.1 + p.x * 0.06) * 0.35 + sin((p.x + p.y) * 0.31 + t * 1.5) * 0.2) * swell;
}

void vertex() {
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX.y += lift(at.xz, now) * COLOR.r;
}

void fragment() {
	vec2 w = at.xz;
	float dist = length(VERTEX);
	vec2 uv = (w - shore_rect.xy) * shore_rect.zw;
	float near_land = textureLod(shore, uv, 5.0).r;                  // sheltered water: 0 out at sea, 0.5 at a quay
	float wall = textureLod(shore, uv, 2.2).r;
	float gust = texture(noise, w / 190.0 + vec2(now * 0.0035, now * 0.002)).r;
	float rough_water = mix(1.0, 0.55, smoothstep(0.05, 0.4, near_land)) * mix(0.55, 1.25, gust);
	vec2 a = texture(waves, w / 11.0 + vec2(now * 0.021, now * 0.013)).rg * 2.0 - 1.0;
	vec2 b = texture(waves, vec2(w.y, -w.x) / 6.7 + vec2(-now * 0.027, now * 0.019)).rg * 2.0 - 1.0;
	vec2 c = texture(waves, (w + w.yx * vec2(0.35, -0.35)) / 43.0 + vec2(now * 0.007, -now * 0.009)).rg * 2.0 - 1.0;
	vec2 slope = (a * 0.42 + vec2(-b.y, b.x) * 0.3 + c * 0.42) * rough_water;
	slope *= mix(1.0, 0.45, smoothstep(40.0, 260.0, dist));
	vec3 n = normalize(vec3(slope.x, 1.0, slope.y));
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);

	// the water's own colour: greener over the shallows and where one looks into a wave, darker looking straight down
	vec3 eye = normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz);
	float into = clamp(dot(n, eye), 0.0, 1.0);
	vec3 body = mix(deep, shoal, clamp(near_land * 0.9 + (1.0 - into) * 0.35 + slope.x * 0.5, 0.0, 1.0));
	body *= mix(1.0, 0.62, smoothstep(0.2, 0.75, wall));             // the shade under the quays

	// foam: a broken line along the walls that comes and goes with the swell, white caps in the gusts
	float ragged = texture(noise, w / 4.3 + vec2(now * 0.012, -now * 0.009)).b;
#ifdef LITE
	float fine = 0.5;
	float breathe = 0.5 + 0.5 * sin(now * 0.9 + w.x * 0.11 + w.y * 0.07);
#else
	float fine = texture(noise, w.yx / 1.7 + vec2(-now * 0.02, now * 0.015)).b;
	float breathe = 0.5 + 0.5 * sin(now * 0.9 + texture(noise, w / 60.0).r * 9.0);
#endif
	float edge = smoothstep(0.24, 0.62, wall + breathe * 0.08);
	float foam = smoothstep(0.66, 0.96, ragged * 0.5 + fine * 0.36 + edge * 0.46);
	foam *= smoothstep(0.16, 0.36, wall) * 0.86;
	float crest = smoothstep(0.62, 0.86, a.x * 0.5 + 0.5) * smoothstep(0.55, 0.85, gust) * (1.0 - smoothstep(0.02, 0.2, near_land));
	foam = max(foam, crest * smoothstep(0.55, 0.8, ragged) * 0.75 * (1.0 - smoothstep(90.0, 230.0, dist)));

	// the air between: the same as over the hills
	float far = max(1.0 - exp(-density * dist), smoothstep(90.0, 366.0, dist));
	far = max(far - 0.03, 0.0) / 0.97;
	vec3 far_sea = vec3(0.0);
	if (far > 0.0) {
		vec3 dir = at - CAMERA_POSITION_WORLD;
		float az = atan(dir.x, -dir.z) / TAU;
		far_sea = air_at(az) * FAR_TINT;
	}
	ALBEDO = mix(body, vec3(0.82, 0.87, 0.88), foam) * (1.0 - far);
	ROUGHNESS = mix(mix(0.07, 0.3, smoothstep(15.0, 260.0, dist)), 0.85, foam);
	SPECULAR = 0.5 * (1.0 - far);
	METALLIC = 0.0;
	EMISSION = as_shown(far_sea) * far;
}
"""

## The air over the horizon at an angle round it, as over the hills (Backdrop), and the colour the sea has in it: shared by
## the sheet and the rim.
const AIR := """
const vec3 FAR_TINT = vec3(0.47, 0.61, 0.71);
vec3 air_at(float az) {
	vec3 air = haze * 0.5;
#ifdef LITE
	air += sky_at(az, 0.6, 5.0) * 0.5;
#else
	for (int i = -1; i <= 1; i++) {
		air += sky_at(az + float(i) * 0.01, 0.6, 4.5) * 0.16667;
	}
#endif
	return air;
}
"""

const RIM_SHADER := """
shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, shadows_disabled;
//SKY//
uniform vec3 haze = vec3(0.4);
uniform float coast = -1e6;          // land from here on
//AIR//
varying vec3 dir;
varying float z;
void vertex() {
	vec3 p = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	z = p.z;
	dir = p - CAMERA_POSITION_WORLD;
}
void fragment() {
	if (z > coast) {
		discard;
	}
	vec3 air = air_at(atan(dir.x, -dir.z) / TAU);
	// the last strip below the horizon already lies in the haze
	float el = degrees(atan(dir.y, length(dir.xz)));
	ALBEDO = as_shown(clamp(mix(air * FAR_TINT, air, smoothstep(-1.1, 0.0, el) * 0.35), vec3(0.0), vec3(14.0)));
}
"""

var level: Level
var time := 0.0
var _mat: ShaderMaterial
var _rim: Rim
var _rim_mat: ShaderMaterial
var _boats: Array = []           # [node, rest transform, length, beam, how lively]
var _env: Environment
var _sky: StageSky
var _tick := 0.0


## `land`: every Rect2 (x, z) that is not water, far past the map's edge too; `hulls`: moored ships and breakwaters,
## round which the water foams a little as well; `coast`: past the map the land begins at this z.
func build(lv: Level, land: Array, hulls: Array = [], coast := 0.0) -> void:
	level = lv
	name = "Sea"
	var sh := Shader.new()
	sh.code = _code(SHADER)
	_mat = ShaderMaterial.new()
	_mat.shader = sh
	_mat.set_shader_parameter("waves", _waves())
	_mat.set_shader_parameter("noise", GroundShading.map("weather"))
	_mat.set_shader_parameter("swell", SWELL)
	_shore_map(land, hulls)
	var mi := MeshInstance3D.new()
	mi.name = "Water"
	mi.mesh = _sheet(lv.bounds.grow(NEAR_ROUND))
	mi.material_override = _mat
	mi.position.y = LEVEL
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.extra_cull_margin = 4.0
	add_child(mi)
	_make_rim(coast)


static func _code(s: String) -> String:
	s = s.replace("//SKY//", StageSky.SAMPLER).replace("//AIR//", AIR)
	return s.replace("shader_type spatial;", "shader_type spatial;\n#define LITE") if Settings.quality == 0 else s


## The normal map of the waves (seamless; made once, on a thread of the engine).
static var _wave_tex: NoiseTexture2D

static func _waves() -> NoiseTexture2D:
	if _wave_tex == null:
		var n := FastNoiseLite.new()
		n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
		n.fractal_type = FastNoiseLite.FRACTAL_RIDGED
		n.fractal_octaves = 3
		n.fractal_gain = 0.42
		n.frequency = 0.012
		n.seed = 11
		_wave_tex = NoiseTexture2D.new()
		_wave_tex.width = 512
		_wave_tex.height = 512
		_wave_tex.seamless = true
		_wave_tex.seamless_blend_skirt = 0.2
		_wave_tex.as_normal_map = true
		_wave_tex.bump_strength = 5.0
		_wave_tex.generate_mipmaps = true
		_wave_tex.noise = n
	return _wave_tex


## The sheet: a grid of STEP metres round the map (COLOR.r: how much of the swell it takes part in, none at its rim),
## four big pieces out to the horizon.
func _sheet(near: Rect2) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_normal(Vector3.UP)
	var nx := int(near.size.x / STEP)
	var nz := int(near.size.y / STEP)
	for j in nz + 1:
		for i in nx + 1:
			var inner := minf(minf(i, nx - i), minf(j, nz - j)) / 6.0
			st.set_color(Color(clampf(inner, 0.0, 1.0), 0, 0))
			st.add_vertex(Vector3(near.position.x + near.size.x * i / nx, 0.0, near.position.y + near.size.y * j / nz))
	for j in nz:
		for i in nx:
			var k := j * (nx + 1) + i
			for v in [k, k + 1, k + nx + 1, k + 1, k + nx + 2, k + nx + 1]:
				st.add_index(v)
	st.set_color(Color.BLACK)
	var base := (nx + 1) * (nz + 1)
	var o := Rect2(-REACH, -REACH, REACH * 2.0, REACH * 2.0)
	for r: Rect2 in [Rect2(o.position.x, o.position.y, o.size.x, near.position.y - o.position.y + 2.0),
			Rect2(o.position.x, near.end.y - 2.0, o.size.x, o.end.y - near.end.y + 2.0),
			Rect2(o.position.x, near.position.y, near.position.x - o.position.x + 2.0, near.size.y),
			Rect2(near.end.x - 2.0, near.position.y, o.end.x - near.end.x + 2.0, near.size.y)]:
		for p in [r.position, Vector2(r.end.x, r.position.y), r.end, Vector2(r.position.x, r.end.y)]:
			st.add_vertex(Vector3(p.x, -0.04, p.y))
		for v in [0, 1, 2, 0, 2, 3]:
			st.add_index(base + v)
		base += 4
	return st.commit()


## Land and hulls as white on black, a metre to the pixel; the mipmaps blur it into the distance to the shore.
func _shore_map(land: Array, hulls: Array) -> void:
	var r := level.bounds.grow(66.0)
	var img := Image.create(int(r.size.x), int(r.size.y), false, Image.FORMAT_L8)
	for k in land + hulls:
		var q := (k as Rect2).intersection(r)
		if q.size.x > 0.0 and q.size.y > 0.0:
			img.fill_rect(Rect2i(Vector2i((q.position - r.position).round()), Vector2i(q.size.round())), Color.WHITE)
	img.generate_mipmaps()
	_mat.set_shader_parameter("shore", ImageTexture.create_from_image(img))
	_mat.set_shader_parameter("shore_rect", Vector4(r.position.x, r.position.y, 1.0 / r.size.x, 1.0 / r.size.y))


## A band that stands at the camera's far plane, from far below up to the height of the eye: the last bit of sea, wherever
## the horizon lies north of the coast.
func _make_rim(coast: float) -> void:
	var sh := Shader.new()
	sh.code = _code(RIM_SHADER)
	_rim_mat = ShaderMaterial.new()
	_rim_mat.shader = sh
	_rim_mat.set_shader_parameter("coast", coast)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n := 96
	for i in n:
		var a := TAU * i / n
		var b := TAU * (i + 1) / n
		var da := Vector3(sin(a), 0, -cos(a)) * RIM_R
		var db := Vector3(sin(b), 0, -cos(b)) * RIM_R
		var q := [da + Vector3(0, -90, 0), db + Vector3(0, -90, 0), db, da]
		for k in [0, 2, 1, 0, 3, 2]:
			st.add_vertex(q[k])
	_rim = Rim.new()
	_rim.name = "Rim"
	_rim.mesh = st.commit()
	_rim.material_override = _rim_mat
	_rim.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_rim.extra_cull_margin = 16384.0
	_rim.process_mode = Node.PROCESS_MODE_ALWAYS
	add_child(_rim)


## The swell at a place (x, z), in metres above LEVEL. The same as `lift` in the shader.
func height(x: float, z: float) -> float:
	return (sin(x * 0.19 + time * 0.9) * 0.45 + sin(z * 0.23 - time * 1.1 + x * 0.06) * 0.35 \
			+ sin((x + z) * 0.31 + time * 1.5) * 0.2) * SWELL


## Lets something ride on the waves where it lies now: it goes up and down, rolls and pitches with the swell.
## `lively`: 1 for a cutter, more for a rowing boat, less for a ship.
func float_on(node: Node3D, length: float, beam: float, lively := 1.0) -> void:
	_boats.append([node, node.transform, length, beam, lively])


func let_go(node: Node3D) -> void:
	_boats = _boats.filter(func(b): return b[0] != node)


func _process(delta: float) -> void:
	time += delta
	_mat.set_shader_parameter("now", time)
	for b in _boats:
		if is_instance_valid(b[0]):
			_ride(b)
	_tick -= delta
	if _tick <= 0.0:
		_tick = 0.3
		_take_the_air()


func _ride(b: Array) -> void:
	var at: Transform3D = b[1]
	var ahead := at.basis.x.normalized()       # boats are built bow towards +x
	var side := at.basis.z.normalized()
	var p := at.origin
	var l := minf(float(b[2]) * 0.5, 9.0)
	var w := maxf(float(b[3]) * 0.5, 0.7)
	var k: float = b[4]
	var pitch := (height(p.x + ahead.x * l, p.z + ahead.z * l) - height(p.x - ahead.x * l, p.z - ahead.z * l)) / (2.0 * l)
	var roll := (height(p.x + side.x * w, p.z + side.z * w) - height(p.x - side.x * w, p.z - side.z * w)) / (2.0 * w)
	roll += sin(time * 1.15 + p.x * 0.7 + p.z) * 0.018
	var t := at
	t.origin.y += height(p.x, p.z) * minf(k, 1.0)
	t.basis = Basis(side, pitch * k) * Basis(ahead, -roll * k * 1.6) * at.basis
	(b[0] as Node3D).transform = t


## The haze and the sky as they are now (they change with the time of day).
func _take_the_air() -> void:
	if _env == null:
		var we := get_tree().get_first_node_in_group("world_env") as WorldEnvironment
		if we == null:
			return
		_env = we.environment
		_sky = _env.sky.sky_material as StageSky if _env.sky else null
	var hz := _env.fog_light_color.srgb_to_linear() * _env.fog_light_energy
	for m: ShaderMaterial in [_mat, _rim_mat]:
		m.set_shader_parameter("haze", Vector3(hz.r, hz.g, hz.b))
		if _sky:
			_sky.copy_to(m)
	_mat.set_shader_parameter("density", _env.fog_density)


## Goes with the camera, in the photo mode too.
class Rim extends MeshInstance3D:
	func _process(_delta: float) -> void:
		var cam := get_viewport().get_camera_3d()
		if cam:
			global_position = cam.global_position
