class_name Snow
extends Node3D
## Winter: snow on everything that looks up, and snow in the air.
##
## - `cover` (0..1) is a global of the shaders: roofs, crates, branches, bridges and soldiers' shoulders turn white where
##   they look up, and a little drift lies at the foot of every wall (SurfaceShading, Plants, CharShading). A level turns
##   it on with `Level.winter`; everywhere else it is 0 and costs nothing.
## - The flakes are one mesh whose points live in a box around the camera: the shader lets them fall, sway and wrap round, so
##   there is nothing to simulate and nothing to draw twice. `heavy` 0 is a few flakes in the sun, 1 a snowstorm.

const BOX := Vector3(30.0, 13.0, 30.0)
const FLAKES := [700, 1500, 2400]      # by quality

const SHADER := """
shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled, depth_draw_never;
uniform vec3 box = vec3(30.0, 13.0, 30.0);
uniform vec3 wind = vec3(0.6, 0.0, 0.25);       // metres per second
uniform float heavy = 0.0;
uniform vec3 light : source_color = vec3(1.0);
uniform float now = 0.0;
varying float seen;
void vertex() {
	// VERTEX: where in the box (0..1), UV: the corner, UV2: size and a number of its own
	float n = UV2.y;
	vec3 drift = wind * now + vec3(sin(now * (0.7 + n) + n * 40.0) * 0.35, 0.0, cos(now * (0.6 + n * 0.8) + n * 70.0) * 0.35);
	drift.y = -now * mix(0.9 + n * 0.6, 2.2 + n * 1.6, heavy);
	vec3 p = VERTEX * box + drift;
	vec3 c = CAMERA_POSITION_WORLD - (INV_VIEW_MATRIX * vec4(0.0, 0.0, 9.0, 0.0)).xyz;     // the box sits in front of the lens
	p = c + mod(p - c, box) - box * 0.5;
	vec3 v = (VIEW_MATRIX * vec4(p, 1.0)).xyz;
	float d = -v.z;
	// more of them in a storm; the ones that are not there yet have no size
	float on = step(n, mix(0.22, 1.0, heavy));
	seen = smoothstep(0.8, 2.6, d) * (1.0 - smoothstep(box.x * 0.36, box.x * 0.5, length(p - c))) * on;
	float s = UV2.x * mix(1.5, 2.1, heavy);
	// drawn out a little along its way, as the eye sees it
	vec2 fall = (VIEW_MATRIX * vec4(wind.x, -mix(1.2, 3.0, heavy), wind.z, 0.0)).xy * mix(0.004, 0.022, heavy);
	vec2 q = UV - 0.5;
	VERTEX = v + vec3(q * s + fall * dot(q, normalize(fall + vec2(0.0, -1e-5))) * 2.0, 0.0);
	POSITION = PROJECTION_MATRIX * vec4(VERTEX, 1.0);
}
void fragment() {
	float r = length(UV - 0.5) * 2.0;
	ALBEDO = light;
	ALPHA = (1.0 - smoothstep(0.4, 1.0, r)) * seen * 0.92;
}
"""

static var cover := 0.0
static var _done := false

var heavy := 0.0              # 0..1
var wind := Vector3(0.6, 0.0, 0.25)
var _mat: ShaderMaterial
var _t := 0.0


static func register_globals() -> void:
	if _done:
		return
	_done = true
	RenderingServer.global_shader_parameter_add(&"snow_cover", RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 0.0)


## How much snow lies on things (0..1).
static func lie(amount: float) -> void:
	register_globals()
	cover = amount
	RenderingServer.global_shader_parameter_set(&"snow_cover", amount)


func _ready() -> void:
	name = "Snowfall"
	var n: int = FLAKES[clampi(Settings.quality, 0, 2)]
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	var uv2 := PackedVector2Array()
	var idx := PackedInt32Array()
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	for i in n:
		var p := Vector3(rng.randf(), rng.randf(), rng.randf())
		var own := Vector2(rng.randf_range(0.022, 0.05), (i + 0.5) / n)
		for c in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1)]:
			v.append(p)
			uv.append(c)
			uv2.append(own)
		idx.append_array([i * 4, i * 4 + 1, i * 4 + 2, i * 4, i * 4 + 2, i * 4 + 3])
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = v
	a[Mesh.ARRAY_TEX_UV] = uv
	a[Mesh.ARRAY_TEX_UV2] = uv2
	a[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	var sh := Shader.new()
	sh.code = SHADER
	_mat = ShaderMaterial.new()
	_mat.shader = sh
	_mat.set_shader_parameter("box", BOX)
	var mi := MeshInstance3D.new()
	mi.mesh = m
	mi.material_override = _mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.extra_cull_margin = 16384.0
	mi.custom_aabb = AABB(Vector3(-8192, -8192, -8192), Vector3(16384, 16384, 16384))
	add_child(mi)


func _process(delta: float) -> void:
	_t += delta
	_mat.set_shader_parameter("now", fmod(_t, 3600.0))
	_mat.set_shader_parameter("heavy", heavy)
	_mat.set_shader_parameter("wind", wind)


## The colour the flakes have in the light of the moment (DayCycle).
func light_up(c: Color) -> void:
	if _mat:
		_mat.set_shader_parameter("light", c)
