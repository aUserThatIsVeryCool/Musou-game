class_name GroundShading
extends RefCounted
## The ground's material: photo-scanned setts, slabs, asphalt, earth, gravel and grass (assets/textures/scans,
## packed by tools/gen_scans.py) with real depth.
##
## Every scan carries its height in alpha and has a map of its relief and roughness. The shader adds:
## - depth: parallax (joints sink in, stones stand up; High: a short ray march, Medium: one offset step), the
##   relief lit by the sun and the lamps, worn tops and gritty joints;
## - dirt and moss: earth that fills the joints first and then covers the stones, moss where it is damp, soot and dirt
##   along the walls (a map of what stands on the ground, made by StreetDressing once the level is built);
## - variation at world scale, so the tiling does not show: light and dark drifts, a second, turned sample on
##   asphalt, earth, gravel and grass, repaired patches and wheel tracks on the roads;
## - ragged edges: gravel, earth and grass spill over the paving instead of ending in a straight line;
## - rain: the joints fill with water first, then the whole surface turns dark and glossy.
## Quality (global `ground_detail`): 0 Low (flat: relief map only), 1 Medium, 2 High.

const DIR := "res://assets/textures/scans/"

## look: [scan, metres per repeat, depth (m), relief strength, turned second sample, ragged edge (m), share of the
## level's dirt, share of its moss]
const LOOKS := {
	"setts": ["setts", 2.6, 0.03, 1.0, 0.0, 0.0, 1.0, 0.7],
	"setts_fan": ["setts_fan", 2.5, 0.025, 1.0, 0.0, 0.0, 0.9, 0.6],
	"setts_dark": ["setts_dark", 2.6, 0.03, 1.0, 0.0, 0.0, 1.0, 0.5],
	"setts_moss": ["setts_moss", 2.6, 0.03, 1.0, 0.0, 0.0, 1.0, 1.0],
	"slabs": ["slabs", 3.6, 0.015, 1.0, 0.0, 0.0, 0.8, 0.8],
	"slabs_square": ["slabs_square", 3.4, 0.02, 1.0, 0.0, 0.0, 0.8, 0.8],
	"asphalt": ["asphalt", 4.8, 0.008, 1.0, 1.0, 0.0, 0.7, 0.0],
	"concrete": ["concrete", 4.0, 0.006, 1.0, 1.0, 0.0, 0.8, 0.3],
	"gravel": ["gravel", 2.6, 0.03, 1.0, 1.0, 1.8, 0.5, 0.0],
	"stones": ["stones", 2.6, 0.03, 1.1, 1.0, 2.2, 0.0, 0.25],
	"earth": ["earth", 3.6, 0.02, 1.0, 1.0, 2.2, 0.0, 0.2],
	"clods": ["clods", 3.2, 0.035, 1.0, 1.0, 2.2, 0.0, 0.2],
	"grass": ["grass", 2.6, 0.03, 1.0, 1.0, 0.5, 0.5, 0.0],
	"rubble": ["rubble", 3.0, 0.05, 1.0, 1.0, 2.4, 0.4, 0.0],
	"snow": ["snow", 5.2, 0.05, 0.85, 1.0, 1.8, 0.0, 0.0],
	"snow_trodden": ["snow_trodden", 4.6, 0.03, 0.5, 1.0, 1.8, 0.0, 0.0],
	"snow_mud": ["snow_mud", 2.8, 0.05, 1.0, 1.0, 2.2, 0.55, 0.0],
}

const SHADER := """
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform sampler2D scan : source_color, filter_linear_mipmap_anisotropic, repeat_enable;    // a: height
uniform sampler2D scan_n : filter_linear_mipmap_anisotropic, repeat_enable;                // rg relief, b roughness
uniform sampler2D dirt : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D dirt_n : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D noise : filter_linear_mipmap, repeat_enable;       // r soft, b ragged, spread evenly over 0 .. 1
uniform vec4 tint : source_color = vec4(1.0);
uniform vec4 dirt_tint : source_color = vec4(1.0);
uniform float tile = 3.0;
uniform float relief = 0.03;
uniform float bump = 1.0;
uniform float turned = 0.0;
uniform float ragged = 0.0;
uniform float dirty = 0.0;
uniform float mossy = 0.0;
uniform float road = 0.0;
uniform vec4 rect = vec4(-1e4, -1e4, 1e4, 1e4);     // the patch: x0, z0, x1, z1
uniform float wet = 0.0;
uniform float snowy = 0.0;                          // 1: the "dirt" is snow; the wheels keep the tracks clear of it
uniform float sooty = 1.0;                          // how much of the grime along the walls shows
global uniform float ground_detail;
global uniform sampler2D ground_grime : filter_linear_mipmap, repeat_disable;
global uniform vec4 ground_grime_rect;
const float AROUND = 6.5;           // the mipmap that knows only the wide dips (about 30 cm) of a scan

const mat2 TURN = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

void fragment() {
	vec2 w = wpos.xz;
	vec2 uv = w / tile;
	vec3 vw = normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz);   // towards the eye, world space
	float dist = length(VERTEX);
	vec2 gx = dFdx(uv);
	vec2 gy = dFdy(uv);
	vec4 na = texture(noise, w / 57.0);
	vec4 nb = texture(noise, w / 19.0 + vec2(0.37, 0.71));
	vec4 nc = texture(noise, w / 5.3 + vec2(0.11, 0.43));
	// parallax: the visible point lies towards the eye where the surface stands proud, away where it sinks
	vec2 par = vw.xz / max(vw.y, 0.2) * relief / tile * clamp(1.6 - dist / 30.0, 0.0, 1.0);
	if (ground_detail > 1.5 && dist < 48.0) {
		// High: march down from the tops until the ray is below the surface, then interpolate
		int steps = dist < 14.0 ? 8 : 4;
		float layer = 1.0 / float(steps);
		float d = 1.0;
		vec2 p = uv;
		float hh = textureGrad(scan, p, gx, gy).a;
		float prev_h = hh;
		float prev_d = d;
		vec2 prev_p = p;
		for (int i = 0; i < steps; i++) {
			if (hh >= d) break;
			prev_p = p; prev_h = hh; prev_d = d;
			d -= layer;
			p = uv + par * (d - 1.0);
			hh = textureGrad(scan, p, gx, gy).a;
		}
		float a0 = prev_h - prev_d;
		float a1 = hh - d;
		uv = mix(prev_p, p, clamp(a0 / max(a0 - a1, 1e-4), 0.0, 1.0));
	} else if (ground_detail > 0.5) {
		uv += par * (textureGrad(scan, uv, gx, gy).a - 1.0) * 0.8;
	}
	vec4 t = textureGrad(scan, uv, gx, gy);
	vec3 nm = textureGrad(scan_n, uv, gx, gy).rgb;
	nm.xy = nm.xy * 2.0 - 1.0;
	float around = wet > 0.0 ? textureLod(scan, uv, AROUND).a : 0.0;
	if (turned > 0.5) {
		// asphalt, earth, gravel, grass: a second, turned sample blended in by world noise (no repeating patches)
		vec2 uv2 = TURN * uv * 0.81 + vec2(0.31, 0.57);
		vec4 t2 = textureGrad(scan, uv2, TURN * gx * 0.81, TURN * gy * 0.81);
		vec3 n2 = textureGrad(scan_n, uv2, TURN * gx * 0.81, TURN * gy * 0.81).rgb;
		n2.xy = (n2.xy * 2.0 - 1.0) * TURN;
		float k = smoothstep(-0.12, 0.12, nb.r - 0.5 + (t2.a - t.a) * 0.35);
		t = mix(t, t2, k);
		nm = mix(nm, n2, k);
		if (wet > 0.0) {
			around = mix(around, textureLod(scan, uv2, AROUND).a, k);
		}
	}
	float h = t.a;
	vec2 e = min(w - rect.xy, rect.zw - w);
	float inner = min(e.x, e.y);                 // metres inside the patch
	if (ragged > 0.0 && inner < ragged * 1.3) {
		// the edge runs out raggedly, single stones last
		if (inner + (h - 0.5) * 0.35 < ragged * (nb.b * 0.45 + nc.b * 0.55)) {
			discard;
		}
	}
	vec3 alb = t.rgb * tint.rgb;
	float rough = nm.b;
	// world-scale drifts: lighter and darker stretches, a little warmer or cooler
	alb *= 0.8 + 0.4 * na.r;
	alb *= mix(vec3(1.05, 1.0, 0.94), vec3(0.95, 0.99, 1.05), nb.r);
	// the roads: wheel tracks, and patches where the asphalt was dug up and laid again
	float clear_ = 0.0;
	if (road > 0.5) {
		bool east = rect.z - rect.x > rect.w - rect.y;
		float across = east ? w.y - (rect.y + rect.w) * 0.5 : w.x - (rect.x + rect.z) * 0.5;
		float along = east ? w.x : w.y;
		float lane = abs(abs(across) - 2.1);
		float rut = (lane - 0.85) / 0.28;
		float track = exp(-rut * rut) * (0.5 + 0.5 * nb.r);
		clear_ = track * snowy;
		alb *= 1.0 - 0.2 * track;
		rough *= 1.0 - 0.16 * track;
		vec2 cell = vec2(floor(along / 7.3), floor(across / 3.7));
		float r1 = hash(cell + rect.xy);
		if (r1 < 0.24) {
			vec2 c = vec2(along, across) - (cell + 0.5) * vec2(7.3, 3.7);
			vec2 half_size = vec2(0.6 + 2.4 * fract(r1 * 71.0), 0.5 + 1.1 * fract(r1 * 173.0));
			float edge = max(abs(c.x) - half_size.x, abs(c.y) - half_size.y) + (nc.b - 0.5) * 0.09;
			float inside = 1.0 - smoothstep(-0.02, 0.02, edge);
			float seam = 1.0 - smoothstep(0.03, 0.06, abs(edge));
			alb = mix(alb, alb * (0.62 + 0.3 * fract(r1 * 311.0)), inside);
			alb = mix(alb, vec3(0.016), seam * 0.75);
			rough = mix(rough, 0.55, seam * 0.7);
			nm.xy *= 1.0 - 0.4 * inside;
		}
	}
	// grime at the foot of the walls: soot and dirt, wider where the walls are long
	vec2 gp = (w - ground_grime_rect.xy) / ground_grime_rect.zw;
	float on_map = step(0.0, gp.x) * step(gp.x, 1.0) * step(0.0, gp.y) * step(gp.y, 1.0);
	float grime = clamp(textureLod(ground_grime, gp, 1.0).r * 1.3 + textureLod(ground_grime, gp, 3.0).r * 0.9, 0.0, 1.0)
			* on_map * (0.7 + 0.6 * nb.b) * sooty;
	if (ground_detail > 0.5) {
		// earth settles in the joints first, then it covers the stones; most of it along the walls and in the gutters
		float gutter = road > 0.5 ? exp(-max(inner, 0.0) / 0.5) * (0.35 + 0.65 * nc.r) : 0.0;
		float soil = dirty * (smoothstep(0.35, 1.0, nb.b) * 0.75 + nc.b * 0.22 + grime * 0.75 + gutter) * (1.0 - 0.75 * clear_);
		float k = smoothstep(0.0, 0.25, soil * 1.2 - h * 0.95) * 0.92;
		// moss in the damp joints
		float green = mossy * (smoothstep(0.35, 0.95, na.b * 0.5 + nb.r * 0.5) + grime * 0.35) * (0.55 + 0.5 * nc.b);
		if (k > 0.002 || green > h * 0.9) {
			vec2 dv = w / 3.3 + vec2(0.17, 0.4);
			vec2 dx = gx * tile / 3.3;
			vec2 dy = gy * tile / 3.3;
			vec4 dt = textureGrad(dirt, dv, dx, dy);
			vec3 dn = textureGrad(dirt_n, dv, dx, dy).rgb;
			alb = mix(alb, dt.rgb * dirt_tint.rgb, k);
			nm.xy = mix(nm.xy, dn.xy * 2.0 - 1.0, k);
			rough = mix(rough, dn.b, k);
			h = mix(h, max(h, dt.a * 0.6), k);
			grime *= 1.0 - k * snowy;
			float m = smoothstep(0.0, 0.22, green - h * 0.9) * 0.9;
			alb = mix(alb, mix(vec3(0.035, 0.05, 0.012), vec3(0.11, 0.125, 0.035), nc.r) * (0.7 + dt.g * 2.2), m);
			rough = mix(rough, 0.95, m);
			nm.xy *= 1.0 - 0.35 * m;
		}
	}
	alb = mix(alb, alb * vec3(0.45, 0.41, 0.37), grime * 0.7);
	rough = mix(rough, 1.0, grime * 0.4);
	// rain: water stands in the joints first, then the whole surface darkens and shines. How low a spot lies is judged by
	// its surroundings and by slow drifts of its own: the wide dips of the scan would repeat all over a square
	float pool = 0.0;
	if (wet > 0.0) {
		float level = h - 0.85 * (around - textureLod(scan, uv, 12.0).a) + (nb.r - 0.5) * 0.36 + (na.b - 0.5) * 0.2;
		pool = wet * (1.0 - smoothstep(0.1, 0.45, level - wet * 0.25));
	}
	alb *= mix(vec3(1.0), vec3(0.5, 0.52, 0.58), clamp(wet * 1.1, 0.0, 1.0));
	alb *= 1.0 - pool * 0.25;
	rough = mix(rough, rough * 0.3 + 0.1, wet);
	rough = mix(rough, 0.06, pool);
	nm.xy *= bump * (1.0 - pool * 0.9) * (1.0 - grime * 0.3);
	float nz = sqrt(max(1.0 - dot(nm.xy, nm.xy), 0.05));
	// texture x = world x, texture y (down the rows) = world z
	vec3 wn = normalize(vec3(nm.x, nz, nm.y));
	NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
	ALBEDO = alb;
	ROUGHNESS = clamp(rough, 0.05, 1.0);
	SPECULAR = mix(0.4, 0.6, wet);
	AO = mix(0.7, 1.0, smoothstep(0.0, 0.5, h)) * (1.0 - grime * 0.35);
	AO_LIGHT_AFFECT = 0.2;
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


## Nothing stands on the ground (the title screen).
static func clear_grime() -> void:
	var blank := Image.create(4, 4, true, Image.FORMAT_L8)
	blank.fill(Color.BLACK)
	blank.generate_mipmaps()
	set_grime(blank, Rect2(0, 0, 1, 1))


## How far a look spills over the edge of its patch (m): the patch is drawn this much larger and frays inwards again.
static func spill(look: String) -> float:
	return float((LOOKS[look] as Array)[5]) * 0.5


## The material of a patch of ground. `soil`: the level's dirt and moss, {"dirt", "dirt_tint", "moss"} (0 .. 1).
static func material(look: String, rect: Rect2, tint := Color.WHITE, soil := {}) -> ShaderMaterial:
	register_globals()
	if _shader == null:
		_shader = Shader.new()
		_shader.code = SHADER
	var k: Array = LOOKS[look]
	var m := ShaderMaterial.new()
	m.shader = _shader
	m.set_shader_parameter("scan", map(k[0]))
	m.set_shader_parameter("scan_n", map(k[0] + "_n"))
	var what := String(soil.get("look", "earth"))       # what gathers in the joints: earth, or in winter snow
	m.set_shader_parameter("dirt", map(what))
	m.set_shader_parameter("dirt_n", map(what + "_n"))
	m.set_shader_parameter("snowy", 1.0 if what.begins_with("snow") else 0.0)
	m.set_shader_parameter("sooty", 0.25 if look.begins_with("snow") else 1.0)
	m.set_shader_parameter("noise", map("weather"))
	m.set_shader_parameter("tint", tint)
	m.set_shader_parameter("dirt_tint", soil.get("dirt_tint", Color(0.85, 0.8, 0.76)))
	m.set_shader_parameter("tile", k[1])
	m.set_shader_parameter("relief", k[2])
	m.set_shader_parameter("bump", k[3])
	m.set_shader_parameter("turned", k[4])
	m.set_shader_parameter("ragged", k[5])
	m.set_shader_parameter("dirty", float(soil.get("dirt", 0.6)) * float(k[6]))
	m.set_shader_parameter("mossy", float(soil.get("moss", 0.3)) * float(k[7]))
	m.set_shader_parameter("road", 1.0 if look == "asphalt" else 0.0)
	m.set_shader_parameter("rect", Vector4(rect.position.x, rect.position.y, rect.end.x, rect.end.y))
	return m


## One of the packed scans ("setts", "setts_n", "weather" ...).
static func map(n: String) -> Texture2D:
	if not _maps.has(n):
		_maps[n] = load(DIR + n + (".jpg" if n.ends_with("_n") else ".png" if n == "weather" else ".webp"))
	return _maps[n]
