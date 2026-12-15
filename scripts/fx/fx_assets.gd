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
##   trail_blood  the same ribbon turning into a dark red smear (its `blood` 0..1; one per trail: Gore)
##   blood_drop   velocity-aligned droplet of blood (round head, thin tail), alpha  (Gore sets its `tint`)
##   blood_mist   the smoke puffs as a fine red mist, alpha     blood_blob   soft round blob, alpha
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

## The weapon trail after kills: the glow turns crimson and gives way to a dark smear of blood thrown off the
## blade (premultiplied alpha: alpha 0 adds like the plain trail, alpha 1 covers). blood = 0 looks like "trail".
const TRAIL_BLOOD_SHADER := "
shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, fog_disabled;
uniform float energy = 2.0;
uniform float blood = 0.0;
uniform vec3 tint = vec3(1.0);

void fragment() {
	float v = UV.y;
	float age = UV.x;
	float body = pow(v, 1.5) * 0.55;
	float edge = smoothstep(0.72, 0.95, v) * (1.0 - smoothstep(0.975, 1.0, v));
	float core = edge * (1.0 - age);
	float a = clamp((body + edge * 0.85) * COLOR.a, 0.0, 1.0);
	float bl = 1.0 - (1.0 - blood) * (1.0 - blood);   // the first kills already show
	// the plain trail's glow fades out as the blood comes; a thin crimson edge stays at the tip
	vec3 c = mix(COLOR.rgb * 0.75, vec3(1.0, 0.95, 0.85) * 1.4, core * 0.8);
	vec3 glow = mix(c * energy * a, vec3(0.3, 0.012, 0.008) * energy * core * COLOR.a, bl);
	// the arc itself turns a dark, see-through red: blood flung off the blade, streaked along the swing
	float streak = 0.75 + 0.25 * sin(v * 57.0) * sin(v * 23.0 + 1.3);
	float b = bl * clamp((body * 1.1 + edge * 0.6) * COLOR.a * streak * 1.6, 0.0, 0.6);
	ALBEDO = glow + vec3(0.09, 0.002, 0.004) * tint * b;
	ALPHA = b;
}
"


## A drop of blood in flight on a camera-facing quad stretched along its velocity (as the streak): a round
## head with a glint of light, a thin tail behind it. Alpha-blended; `tint` dims it under a night sky.
const BLOOD_DROP_SHADER := "
shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, skip_vertex_transform;
uniform vec3 tint = vec3(1.0);
uniform float age_shrink = 0.35;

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
	vec3 world = pos + side * VERTEX.x * w + dir * VERTEX.y * max(len, w);
	VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
}

void fragment() {
	float across = abs(UV.x * 2.0 - 1.0);
	float along = UV.y;
	// round head at the front, tapering tail behind
	float head = sqrt(max(0.0, 1.0 - pow((along - 0.2) / 0.2, 2.0)));
	float tail = along > 0.2 ? 0.75 * pow(1.0 - (along - 0.2) / 0.8, 1.6) : 0.0;
	float prof = max(head, tail);
	float m = smoothstep(prof, prof - 0.25, across) * step(0.0, prof - 0.01);
	float glint = smoothstep(0.5, 0.0, length(vec2(UV.x * 2.0 - 1.35, (along - 0.13) * 3.0)));
	ALBEDO = (COLOR.rgb + vec3(0.2, 0.07, 0.065) * glint) * tint;
	ALPHA = clamp(COLOR.a * m, 0.0, 1.0);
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

## Searchlight beam: a cone of lit air. The mesh is a unit cylinder (lamp at local y = +0.5) that the vertex
## stage tapers to the lens (top_r: the radius at the lamp as a share of the far end). Soft at the silhouette,
## brightest near the lamp, with drifting dust (world-space noise, so the beam sweeps through still air),
## brighter when the beam comes towards the camera (light scatters forwards), and faded where it meets the
## ground or a wall (scene depth) and right in front of the camera.
const BEAM_SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, fog_disabled, shadows_disabled;
uniform vec4 color : source_color = vec4(1.0, 0.96, 0.82, 0.06);
uniform float top_r = 0.1;
uniform float reach = 1.0;      // where the aim point lies along the mesh (0..1); the cone runs on into the ground
uniform float edge = 2.0;       // silhouette softness (higher: thinner, softer edges)
uniform float dust = 0.5;
uniform float scatter = 1.6;
uniform float soft_m = 1.4;     // metres over which the beam fades into the ground
uniform sampler2D depth_tex : hint_depth_texture, repeat_disable, filter_nearest;
varying float along;
varying vec3 wpos;
varying vec3 axis_w;

float hash(vec3 p) {
	p = fract(p * 0.3183099 + 0.1);
	p *= 17.0;
	return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

float noise3(vec3 x) {
	vec3 i = floor(x);
	vec3 f = fract(x);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void vertex() {
	along = 0.5 - VERTEX.y;
	VERTEX.xz *= mix(top_r, 1.0, along);
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	axis_w = normalize(-MODEL_MATRIX[1].xyz);
}

void fragment() {
	float facing = abs(dot(normalize(NORMAL), normalize(VIEW)));
	float a = clamp(along / reach, 0.0, 1.0);
	float fall = mix(1.0, 0.1, sqrt(a)) * smoothstep(0.0, 0.03, along);
	vec3 p = wpos * 0.45 + vec3(TIME * 0.05, TIME * 0.11, TIME * 0.03);
	float n = noise3(p) * 0.6 + noise3(p * 2.9 + 7.0) * 0.4;
	float d = mix(1.0, 0.35 + 1.3 * n, dust);
	float g = max(0.0, dot(normalize(CAMERA_POSITION_WORLD - wpos), axis_w));
	float g4 = g * g * g * g;
	float phase = 1.0 + scatter * g4;
	// seen end-on (looking up the beam at the lamp) the walls are edge-on: the long path through lit air glows
	float shape = mix(pow(facing, edge), 1.0, g4 * g * g);
	float depth = texture(depth_tex, SCREEN_UV).r;
	vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, depth, 1.0);
	float scene_z = -v.z / v.w;
	float frag_z = -VERTEX.z;
	float soft = clamp((scene_z - frag_z) / soft_m, 0.0, 1.0);
	float near = smoothstep(1.0, 9.0, frag_z);
	ALBEDO = color.rgb;
	ALPHA = clamp(color.a * shape * fall * d * phase * soft * near * 3.0, 0.0, 1.0);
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
			"beam": BEAM_SHADER, "trail_blood": TRAIL_BLOOD_SHADER, "blood_drop": BLOOD_DROP_SHADER}[shader_name]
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
		"trail_blood":   # one per trail (its own `blood`): not cached
			return _shader_mat("trail_blood", {"energy": 2.0})
		"blood_drop":
			m = _shader_mat("blood_drop", {"age_shrink": 0.35})
		"blood_mist":
			m = _billboard("smoke", false, 2)
			_soften(m, 0.3, 2.0)
		"blood_blob":
			m = _billboard("soft", false)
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
