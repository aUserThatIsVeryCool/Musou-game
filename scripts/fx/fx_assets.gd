class_name FxAssets
extends RefCounted
## Shared look of the visual effects: particle textures (made by tools/gen_textures.py), shaders and
## materials / quad meshes. Everything is built once on first use and cached, so spawning an effect
## never creates a material, a shader or a mesh.
##
## Materials (FxAssets.mat(name)):
##   spark        velocity-aligned glowing streak (needs particle_flag_align_y), shrinks with age
##   tracer       the same streak for a bullet MeshInstance3D (local +Y = flight direction)
##   flash        star-shaped flash, additive          glow   soft round glow, additive
##   ring         soft ring facing the camera          ground_ring   the same ring lying flat
##   shock        flat ring with a faint shock disc inside (shockwaves)
##   flame        2x2 atlas of flame tongues, additive fireball      billowing puffs, additive
##   smoke        2x2 atlas of lit smoke puffs, alpha  smoke_far     the same, fades out further from the lens
##   chip         2x2 atlas of debris chips            scorch        blackened ground, flat
##   droplet      small soft dot, alpha (rain splashes)
##   trail        weapon trail ribbon (vertex colour + UV), additive
## Alpha-blended materials are listed in `tinted`: Fx dims them at night so smoke does not glow.

const TEX := {
	"soft": preload("res://assets/textures/particle_soft.png"),
	"smoke": preload("res://assets/textures/particle_smoke.png"),
	"flame": preload("res://assets/textures/particle_flame.png"),
	"star": preload("res://assets/textures/particle_star.png"),
	"ring": preload("res://assets/textures/particle_ring.png"),
	"shock": preload("res://assets/textures/particle_shock.png"),
	"glow": preload("res://assets/textures/particle_glow.png"),
	"chip": preload("res://assets/textures/particle_chip.png"),
	"scorch": preload("res://assets/textures/particle_scorch.png"),
}

## A camera-facing quad stretched along the particle's Y axis (its velocity, with
## particle_flag_align_y). Bright at the head, tapering to the tail; shorter as the particle ages.
const STREAK_SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, skip_vertex_transform, fog_disabled;
uniform float energy = 2.2;
uniform float age_shrink = 0.55;
uniform float head = 0.12;

void vertex() {
	vec3 pos = MODEL_MATRIX[3].xyz;
	vec3 axis = MODEL_MATRIX[1].xyz;
	float s = length(axis);
	vec3 dir = axis / max(s, 0.00001);
	vec3 side = cross(dir, INV_VIEW_MATRIX[3].xyz - pos);
	float sl = length(side);
	side = sl > 0.00001 ? side / sl : INV_VIEW_MATRIX[0].xyz;
	float w = length(MODEL_MATRIX[0].xyz);
	float len = s * (1.0 - age_shrink * clamp(INSTANCE_CUSTOM.y, 0.0, 1.0));
	vec3 world = pos + side * VERTEX.x * w + dir * VERTEX.y * len;
	VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
}

void fragment() {
	float across = 1.0 - abs(UV.x * 2.0 - 1.0);
	float along = UV.y;
	float shape = smoothstep(0.0, head, along) * pow(1.0 - along, 1.4) * across * across;
	ALBEDO = COLOR.rgb * energy;
	ALPHA = clamp(COLOR.a * shape * 1.6, 0.0, 1.0);
}
"

## Weapon trail: UV.x = age (0 new .. 1 old), UV.y = 0 at the hilt .. 1 at the blade tip.
const TRAIL_SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, fog_disabled;
uniform float energy = 2.0;

void fragment() {
	float v = UV.y;
	float age = UV.x;
	float body = pow(v, 1.5) * 0.55;
	float edge = smoothstep(0.72, 0.95, v) * (1.0 - smoothstep(0.975, 1.0, v));
	float core = edge * (1.0 - age);
	vec3 c = mix(COLOR.rgb * 0.75, vec3(1.0, 0.95, 0.85) * 1.4, core * 0.8);
	ALBEDO = c * energy;
	ALPHA = clamp((body + edge * 0.85) * COLOR.a, 0.0, 1.0);
}
"

## Afterimage ghost: a glowing rim, faint body.
const GHOST_SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_back, fog_disabled;
uniform vec4 color : source_color = vec4(1.0, 0.25, 0.15, 1.0);
uniform float fade = 1.0;

void fragment() {
	float rim = 1.0 - clamp(abs(dot(normalize(NORMAL), normalize(VIEW))), 0.0, 1.0);
	ALBEDO = color.rgb * (0.22 + 2.2 * rim * rim);
	ALPHA = clamp(fade, 0.0, 1.0);
}
"

## Searchlight cone: soft at the silhouette, fading from the lamp to the ground.
## The cone mesh is 1 unit high with the lamp at local y = +0.5.
const BEAM_SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, fog_disabled;
uniform vec4 color : source_color = vec4(1.0, 0.96, 0.82, 0.06);
varying float along;

void vertex() {
	along = 0.5 - VERTEX.y;
}

void fragment() {
	float facing = abs(dot(normalize(NORMAL), normalize(VIEW)));
	float f = smoothstep(0.0, 0.1, along) * mix(1.25, 0.45, along);
	ALBEDO = color.rgb;
	ALPHA = clamp(color.a * facing * facing * f * 2.4, 0.0, 1.0);
}
"

static var tinted: Array[BaseMaterial3D] = []
static var _mats := {}
static var _meshes := {}
static var _shaders := {}


static func tex(tex_name: String) -> Texture2D:
	return TEX[tex_name]


static func shader(shader_name: String) -> Shader:
	if not _shaders.has(shader_name):
		var s := Shader.new()
		s.code = {"streak": STREAK_SHADER, "trail": TRAIL_SHADER, "ghost": GHOST_SHADER,
			"beam": BEAM_SHADER}[shader_name]
		_shaders[shader_name] = s
	return _shaders[shader_name]


static func mat(mat_name: String) -> Material:
	if _mats.has(mat_name):
		return _mats[mat_name]
	var m: Material
	match mat_name:
		"spark":
			m = _shader_mat("streak", {"energy": 2.4, "age_shrink": 0.55, "head": 0.12})
		"tracer":
			m = _shader_mat("streak", {"energy": 3.2, "age_shrink": 0.0, "head": 0.05})
		"muzzle":
			m = _shader_mat("streak", {"energy": 2.6, "age_shrink": 0.3, "head": 0.3})
		"trail":
			m = _shader_mat("trail", {"energy": 2.0})
		"flash":
			m = _billboard("star", true)
		"glow":
			m = _billboard("glow", true)
			# motes and embers drifting past the lens would otherwise turn into big orange balls
			(m as StandardMaterial3D).distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_ALPHA
			(m as StandardMaterial3D).distance_fade_min_distance = 0.5
			(m as StandardMaterial3D).distance_fade_max_distance = 2.5
		"ring":
			m = _billboard("ring", true)
		"ground_ring":
			m = _billboard("ring", true)
			(m as StandardMaterial3D).billboard_mode = BaseMaterial3D.BILLBOARD_DISABLED
		"shock":
			m = _billboard("shock", true)
			(m as StandardMaterial3D).billboard_mode = BaseMaterial3D.BILLBOARD_DISABLED
		"flame":
			m = _billboard("flame", true, 2)
		"fireball":
			m = _billboard("smoke", true, 2)
		"smoke":
			m = _billboard("smoke", false, 2)
			_soften(m, 0.4, 3.0)
		"smoke_far":
			m = _billboard("smoke", false, 2)
			_soften(m, 3.0, 14.0)
		"droplet":
			m = _billboard("glow", false)
		"chip":
			m = _billboard("chip", false, 2)
			(m as StandardMaterial3D).transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
			(m as StandardMaterial3D).alpha_scissor_threshold = 0.4
		"scorch":
			m = _billboard("scorch", false)
			(m as StandardMaterial3D).billboard_mode = BaseMaterial3D.BILLBOARD_DISABLED
	_mats[mat_name] = m
	return m


## A quad mesh with one of the materials above (cached per material and size).
## flat: lies on the ground (faces +Y) instead of facing the camera.
static func quad(mat_name: String, w: float, h: float = -1.0, flat := false) -> QuadMesh:
	if h < 0.0:
		h = w
	var key := "%s:%.3f:%.3f:%s" % [mat_name, w, h, flat]
	if not _meshes.has(key):
		var q := QuadMesh.new()
		q.size = Vector2(w, h)
		if flat:
			q.orientation = PlaneMesh.FACE_Y
		q.material = mat(mat_name)
		_meshes[key] = q
	return _meshes[key]


static func grad(offsets: Array, colors: Array) -> Gradient:
	var g := Gradient.new()
	g.offsets = PackedFloat32Array(offsets)
	g.colors = PackedColorArray(colors)
	return g


static func curve(points: Array) -> Curve:
	var c := Curve.new()
	var top := 1.0
	for p in points:
		top = maxf(top, (p as Vector2).y)
	c.max_value = top
	for p in points:
		c.add_point(p)
	return c


## Colour with its RGB scaled (HDR: > 1 blooms with glow), alpha untouched.
static func hdr(c: Color, energy: float) -> Color:
	return Color(c.r * energy, c.g * energy, c.b * energy, c.a)


static func _shader_mat(shader_name: String, params: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = shader(shader_name)
	for k in params:
		m.set_shader_parameter(k, params[k])
	return m


static func _billboard(tex_name: String, additive: bool, frames: int = 1) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD if additive else BaseMaterial3D.BLEND_MODE_MIX
	m.vertex_color_use_as_albedo = true
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.albedo_texture = TEX[tex_name]
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.disable_receive_shadows = true
	if frames > 1:
		m.particles_anim_h_frames = frames
		m.particles_anim_v_frames = frames
		m.particles_anim_loop = false
	if additive:
		m.disable_fog = true
	else:
		m.set_meta("base_albedo", m.albedo_color)
		tinted.append(m)
	return m


## Smoke must not cut hard lines where it meets the ground (soft particles, where the renderer has a
## depth buffer to read) and must fade away right in front of the lens.
static func _soften(m: StandardMaterial3D, near: float, far: float) -> void:
	m.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_ALPHA
	m.distance_fade_min_distance = near
	m.distance_fade_max_distance = far
	if RenderingServer.get_current_rendering_method() == "forward_plus":
		m.proximity_fade_enabled = true
		m.proximity_fade_distance = 0.8
