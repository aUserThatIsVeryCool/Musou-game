class_name GroundShading
extends RefCounted
## The ground's material: stone, asphalt, slabs, earth and gravel with real depth.
##
## Each ground texture carries its height in alpha and has a normal map (tools/gen_ground_textures.py).
## The shader adds:
## - relief: parallax (joints sink in, stones stand up; High: a short ray march, Medium: one offset step),
##   the normal map lit by the sun and the lamps, polished stone tops, rough gritty joints;
## - variation at world scale, so the tiling does not show: light and dark drifts, dirt and damp patches
##   that settle in the low parts first;
## - grime along the walls: soot and dirt at the foot of every building and wall (a map of what stands on
##   the ground, made by StreetDressing once the level is built);
## - rain: the joints fill with water first, then the whole surface turns dark and glossy.
## Quality (global `ground_detail`): 0 Low (flat: normal map only), 1 Medium, 2 High.

## kind: [relief (m), normal strength, roughness of the tops, roughness of the joints, break-up]
const KINDS := {
	"cobblestone": [0.045, 1.0, 0.62, 0.95, 0.0],
	"plaza_tiles": [0.022, 0.9, 0.6, 0.95, 0.0],
	"concrete": [0.012, 0.8, 0.82, 0.95, 0.0],
	"asphalt": [0.008, 0.9, 0.78, 0.9, 1.0],
	"dirt": [0.025, 0.9, 0.92, 0.98, 1.0],
	"gravel": [0.03, 1.0, 0.86, 0.97, 1.0],
}

const SHADER := """
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D macro_tex : filter_linear_mipmap, repeat_enable;
uniform vec4 tint : source_color = vec4(1.0);
uniform float tile = 5.0;
uniform float relief = 0.03;
uniform float normal_strength = 1.0;
uniform float rough_top = 0.7;
uniform float rough_joint = 0.95;
uniform float breakup = 0.0;
uniform float wet = 0.0;
global uniform float ground_detail;
global uniform sampler2D ground_grime : filter_linear_mipmap, repeat_disable;
global uniform vec4 ground_grime_rect;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec4 ground(vec2 uv) {
	return texture(albedo_tex, uv);
}

void fragment() {
	vec2 uv = wpos.xz / tile;
	vec3 vw = normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz);   // towards the eye, world space
	float dist = length(VERTEX);
	// parallax: the visible point lies towards the eye where the surface stands proud, away where it sinks
	vec2 par = vw.xz / max(vw.y, 0.2) * relief / tile * clamp(1.6 - dist / 30.0, 0.0, 1.0);
	if (ground_detail > 1.5) {
		// High: march down from the tops until the ray is below the surface, then interpolate
		const int STEPS = 8;
		vec2 gx = dFdx(uv);
		vec2 gy = dFdy(uv);
		float layer = 1.0 / float(STEPS);
		float d = 1.0;
		vec2 p = uv;
		float h = textureGrad(albedo_tex, p, gx, gy).a;
		float prev_h = h;
		float prev_d = d;
		vec2 prev_p = p;
		for (int i = 0; i < STEPS; i++) {
			if (h >= d) break;
			prev_p = p; prev_h = h; prev_d = d;
			d -= layer;
			p = uv + par * (d - 1.0);
			h = textureGrad(albedo_tex, p, gx, gy).a;
		}
		float a0 = prev_h - prev_d;
		float a1 = h - d;
		float t = clamp(a0 / max(a0 - a1, 1e-4), 0.0, 1.0);
		uv = mix(prev_p, p, t);
	} else if (ground_detail > 0.5) {
		float h = texture(albedo_tex, uv).a;
		uv += par * (h - 1.0) * 0.6;
		h = texture(albedo_tex, uv).a;
		uv += par * (h - 1.0) * 0.4;
	}
	vec4 t = ground(uv);
	float h = t.a;
	vec3 nm = texture(normal_tex, uv).rgb * 2.0 - 1.0;
	// asphalt, earth and gravel: a second, turned sample blended in by world noise (no repeating patches)
	vec4 mac = texture(macro_tex, wpos.xz / 61.0);
	vec4 mac2 = texture(macro_tex, wpos.xz / 17.0 + vec2(0.37, 0.71));
	if (breakup > 0.5) {
		vec2 uv2 = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * uv * 0.73 + vec2(0.31, 0.57);
		vec4 t2 = texture(albedo_tex, uv2);
		vec3 n2 = texture(normal_tex, uv2).rgb * 2.0 - 1.0;
		n2.xy = mat2(vec2(0.8, -0.6), vec2(0.6, 0.8)) * n2.xy;
		float k = smoothstep(0.35, 0.65, mac2.a);
		t = mix(t, t2, k);
		nm.xy = mix(nm.xy, n2.xy, k);
		h = t.a;
	}
	vec3 alb = t.rgb * tint.rgb;
	// world-scale drifts: lighter and darker stretches, a little warmer or cooler
	alb *= 0.84 + 0.32 * mac.r;
	alb *= mix(vec3(1.04, 1.0, 0.95), vec3(0.96, 0.99, 1.04), mac2.g);
	// dirt and damp patches, settling in the joints first
	float patch = smoothstep(0.5, 0.78, mac.b + (0.5 - h) * 0.25);
	alb = mix(alb, alb * vec3(0.62, 0.55, 0.46) + vec3(0.025, 0.02, 0.012), patch * 0.55);
	// grime at the foot of the walls: soot and dirt, wider where the walls are long
	vec2 gp = (wpos.xz - ground_grime_rect.xy) / ground_grime_rect.zw;
	float inside = step(0.0, gp.x) * step(gp.x, 1.0) * step(0.0, gp.y) * step(gp.y, 1.0);
	float g1 = textureLod(ground_grime, gp, 1.0).r;
	float g2 = textureLod(ground_grime, gp, 3.0).r;
	float grime = clamp(g1 * 1.3 + g2 * 0.9, 0.0, 1.0) * inside;
	grime *= 0.75 + 0.5 * mac2.b;
	alb = mix(alb, alb * vec3(0.42, 0.38, 0.34), grime * 0.75);
	// rough gritty joints, smoother worn tops; damp gathers low
	float rough = mix(rough_joint, rough_top, smoothstep(0.15, 0.8, h));
	rough = mix(rough, 1.0, grime * 0.4);
	// rain: water stands in the joints first, then the whole surface darkens and shines
	float pool = wet * smoothstep(0.45, 0.1, h - wet * 0.25);
	alb *= mix(vec3(1.0), vec3(0.6, 0.62, 0.68), clamp(wet * 1.1, 0.0, 1.0));
	alb *= 1.0 - pool * 0.25;
	rough = mix(rough, 0.32, wet);
	rough = mix(rough, 0.06, pool);
	nm.xy *= normal_strength * (1.0 - pool * 0.9) * (1.0 - grime * 0.3);
	nm.z = sqrt(max(1.0 - dot(nm.xy, nm.xy), 0.0));
	// texture x = world x, texture y (down the rows) = world z
	vec3 wn = normalize(vec3(nm.x, nm.z, nm.y));
	NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
	ALBEDO = alb;
	ROUGHNESS = rough;
	SPECULAR = mix(0.4, 0.6, wet);
	AO = mix(0.55, 1.0, smoothstep(0.0, 0.5, h)) * (1.0 - grime * 0.35);
	AO_LIGHT_AFFECT = 0.25;
}
"""

static var _shader: Shader
static var _maps := {}
static var _globals_done := false


## The global switches and the grime map (blank until StreetDressing fills it in).
static func register_globals() -> void:
	if _globals_done:
		return
	_globals_done = true
	RenderingServer.global_shader_parameter_add(&"ground_detail", RenderingServer.GLOBAL_VAR_TYPE_FLOAT,
			float(Settings.quality))
	var blank := Image.create(4, 4, true, Image.FORMAT_L8)
	blank.fill(Color.BLACK)
	blank.generate_mipmaps()
	RenderingServer.global_shader_parameter_add(&"ground_grime", RenderingServer.GLOBAL_VAR_TYPE_SAMPLER2D,
			ImageTexture.create_from_image(blank))
	RenderingServer.global_shader_parameter_add(&"ground_grime_rect", RenderingServer.GLOBAL_VAR_TYPE_VEC4,
			Vector4(0, 0, 1, 1))


static func apply_quality(q: int) -> void:
	register_globals()
	RenderingServer.global_shader_parameter_set(&"ground_detail", float(q))


## The level's map of what stands on the ground (L8, with mipmaps) over `rect` (x, z, width, depth).
static func set_grime(img: Image, rect: Rect2) -> void:
	register_globals()
	RenderingServer.global_shader_parameter_set(&"ground_grime", ImageTexture.create_from_image(img))
	RenderingServer.global_shader_parameter_set(&"ground_grime_rect",
			Vector4(rect.position.x, rect.position.y, rect.size.x, rect.size.y))


## A ground material for one of the ground textures, laid `tile` metres per repeat.
static func material(kind: String, tile: float, tint: Color, albedo: Texture2D) -> ShaderMaterial:
	register_globals()
	if _shader == null:
		_shader = Shader.new()
		_shader.code = SHADER
	var k: Array = KINDS.get(kind, KINDS["concrete"])
	var m := ShaderMaterial.new()
	m.shader = _shader
	m.set_shader_parameter("albedo_tex", albedo)
	m.set_shader_parameter("normal_tex", _map(kind + "_n"))
	m.set_shader_parameter("macro_tex", _map("ground_macro"))
	m.set_shader_parameter("tint", tint)
	m.set_shader_parameter("tile", tile)
	m.set_shader_parameter("relief", k[0])
	m.set_shader_parameter("normal_strength", k[1])
	m.set_shader_parameter("rough_top", k[2])
	m.set_shader_parameter("rough_joint", k[3])
	m.set_shader_parameter("breakup", k[4])
	m.set_meta("dry_color", tint)
	return m


static func _map(n: String) -> Texture2D:
	if not _maps.has(n):
		var path := "res://assets/textures/%s.png" % n
		_maps[n] = load(path) if ResourceLoader.exists(path) else null
	return _maps[n]
