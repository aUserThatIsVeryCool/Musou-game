class_name StageSky
extends ShaderMaterial
## The sky of every stage and of the title screen: photographed panoramas (assets/textures/sky, packed by
## tools/gen_skies.py from CC0 photographs) with real clouds, sunsets, stars and the moon, instead of a plain
## colour gradient.
##
## - Two photographs are on at a time and blend into each other as the time of day goes on (DayCycle), an
##   overcast one comes in with the rain. Each is turned so that its sun or moon stands where the game's light
##   comes from, and is scaled to the brightness and the tint of the moment (`gain`).
## - The camera looks slightly down, so mostly the lowest 16 degrees of the sky are in the picture: `shift` and
##   `squeeze` bring the interesting part of a photograph (clouds, the moon) down to the roofs.
## - The clouds drift very slowly (the `sky_drift` global): only on screen, so the reflections and the ambient light
##   that the engine derives from the sky are not made anew every frame.
## - Below the horizon it returns the colour of the ground, which is the light that falls on ceilings, balconies
##   and everything else that faces down.

const DIR := "res://assets/textures/sky/"

## Photographs: sun = where its sun or moon stands (degrees from the left edge); horizon, top = average colour there with
## a mean brightness of 1 (all three printed by tools/gen_skies.py); shift, squeeze = see above; drift = clouds per second;
## tint = a correction of its colours.
const SKIES := {
	"fire": {"sun": 240.8, "horizon": Vector3(2.41, 1.40, 1.25), "top": Vector3(0.86, 0.86, 1.36), "squeeze": 1.35},
	"belfast": {"sun": 216.2, "horizon": Vector3(2.85, 2.03, 1.19), "top": Vector3(0.66, 0.70, 1.09), "squeeze": 1.5},
	"morning": {"sun": 218.3, "horizon": Vector3(1.15, 0.96, 0.84), "top": Vector3(0.36, 0.51, 0.80), "squeeze": 1.6},
	"evening": {"sun": 216.9, "horizon": Vector3(0.79, 0.87, 0.84), "top": Vector3(0.34, 0.52, 0.75), "squeeze": 1.6},
	"rose": {"sun": 208.5, "horizon": Vector3(0.46, 0.50, 0.60), "top": Vector3(0.97, 1.05, 1.27), "shift": 5.0, "squeeze": 1.6},
	"moon_clouds": {"sun": 215.5, "horizon": Vector3(0.99, 0.98, 1.00), "top": Vector3(0.83, 0.96, 1.16), "shift": 16.0, "squeeze": 1.6,
		"tint": Vector3(0.62, 0.8, 1.25)},
	"noon": {"sun": 214.1, "horizon": Vector3(1.05, 1.13, 1.37), "top": Vector3(1.16, 1.28, 1.71), "squeeze": 1.6},
	"alpine": {"sun": 229.6, "horizon": Vector3(1.77, 2.11, 2.23), "top": Vector3(0.36, 0.41, 0.59), "squeeze": 1.5},
	"overcast": {"sun": 168.4, "horizon": Vector3(0.64, 0.59, 0.55), "top": Vector3(1.42, 1.41, 1.42), "shift": 4.0, "squeeze": 1.8, "drift": 2.0},
}
const RAIN := "overcast"

## The photographs, for the sky itself and for whatever takes the colour of the sky behind it (`copy_to`).
const SAMPLER := """
uniform sampler2D photo_a : filter_linear_mipmap, repeat_enable, hint_default_black;
uniform sampler2D photo_b : filter_linear_mipmap, repeat_enable, hint_default_black;
uniform sampler2D photo_r : filter_linear_mipmap, repeat_enable, hint_default_black;
uniform vec4 map_a = vec4(0.0, 0.0, 1.0, 0.0);   // turn (0..1), shift (degrees), squeeze, drift
uniform vec4 map_b = vec4(0.0, 0.0, 1.0, 0.0);
uniform vec4 map_r = vec4(0.0, 0.0, 1.0, 0.0);
uniform float sun_a = 0.5;                       // where the photo's sun stands (0..1 of its width): no drift there
uniform float sun_b = 0.5;
uniform vec3 gain_a = vec3(0.0);                 // linear colour x brightness x share
uniform vec3 gain_b = vec3(0.0);
uniform vec3 gain_r = vec3(0.0);
uniform vec3 ground = vec3(0.02);
uniform vec4 haze_air = vec4(0.0);                   // the air at the horizon (linear) and how much of it
uniform float haze_height = 3.0;                 // degrees

const float RANGE = 14.0;                        // tools/gen_skies.py
const float GAMMA = 2.4;
const float LOW = -4.21875;

vec3 fetch(sampler2D photo, float u, float e, float lod) {
	return pow(textureLod(photo, vec2(u, clamp((90.0 - e) / (90.0 - LOW), 0.0005, 0.9995)), lod).rgb, vec3(GAMMA)) * RANGE;
}

// the sky at an angle round the horizon (0..1) and a height (degrees), without its drift; lod: how blurred (4: 1.4 degrees)
vec3 sky_at(float az, float el, float lod) {
	vec3 c = vec3(0.0);
	float t = 1.0 - clamp(el, 0.0, 90.0) / 90.0;
	c += fetch(photo_a, az + map_a.x, map_a.y + (90.0 - map_a.y) * (1.0 - pow(t, map_a.z)), lod) * gain_a;
	c += fetch(photo_b, az + map_b.x, map_b.y + (90.0 - map_b.y) * (1.0 - pow(t, map_b.z)), lod) * gain_b;
	c += fetch(photo_r, az + map_r.x, map_r.y + (90.0 - map_r.y) * (1.0 - pow(t, map_r.z)), lod) * gain_r;
	return mix(c, haze_air.rgb, haze_air.a * exp(-max(el, 0.0) / haze_height));
}

// linear light as this renderer wants it: Compatibility takes the colours a shader works out as sRGB, the others as linear
vec3 as_shown(vec3 c) {
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	c = max(c, vec3(0.0));
	c = mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
#endif
	return c;
}
"""

const SHADER := """
shader_type sky;
global uniform float sky_drift;      // seconds of cloud drift
//SAMPLER//
vec3 look(sampler2D photo, float az, float el, vec4 m, float sun, float lod, bool moving) {
	float e = m.y + (90.0 - m.y) * (1.0 - pow(1.0 - clamp(el, 0.0, 90.0) / 90.0, m.z));
	float u = az + m.x;
	if (!moving || m.w <= 0.0) {
		return fetch(photo, u, e, lod);
	}
	// two copies that slide past and take turns, so the clouds seem to drift; still round the sun and at the top
	float d = abs(fract(u - sun + 0.5) - 0.5);
	float amp = 0.011 * smoothstep(0.012, 0.09, d) * (1.0 - smoothstep(50.0, 80.0, el));
	float p = fract(sky_drift * m.w * 0.011);
	float q = fract(p + 0.5);
	return mix(fetch(photo, u + (p - 0.5) * amp, e, lod), fetch(photo, u + (q - 0.5) * amp, e, lod), abs(p * 2.0 - 1.0));
}

void sky() {
	float el = degrees(asin(clamp(EYEDIR.y, -1.0, 1.0)));
	float az = atan(EYEDIR.x, -EYEDIR.z) / TAU;
	bool moving = !AT_CUBEMAP_PASS;
	float lod = AT_CUBEMAP_PASS ? 2.0 : 0.0;
	vec3 c = vec3(0.0);
	if (max(gain_a.r, max(gain_a.g, gain_a.b)) > 0.0) {
		c += look(photo_a, az, el, map_a, sun_a, lod, moving) * gain_a;
	}
	if (max(gain_b.r, max(gain_b.g, gain_b.b)) > 0.0) {
		c += look(photo_b, az, el, map_b, sun_b, lod, moving) * gain_b;
	}
	if (max(gain_r.r, max(gain_r.g, gain_r.b)) > 0.0) {
		c += look(photo_r, az, el, map_r, 0.0, lod, moving) * gain_r;
	}
	c = mix(c, haze_air.rgb, haze_air.a * exp(-max(el, 0.0) / haze_height));
	c = mix(c, ground, smoothstep(0.0, -7.0, el));
	if (!AT_CUBEMAP_PASS) {   // a breath of grain: smooth night skies would show steps otherwise
		c *= 1.0 + (fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715)))) - 0.5) * 0.03;
	}
	COLOR = as_shown(c);
}
"""

static var _shader: Shader
static var _drift := 0.0

## What the sky looks like on average near the horizon and overhead (sRGB colours, for the haze on distant hills etc.).
var sky_horizon_color := Color(0.5, 0.4, 0.4)
var sky_top_color := Color(0.1, 0.1, 0.2)
var _shown := ["", "", ""]
var _yaw := [0.0, 0.0, 0.0]


func _init() -> void:
	if _shader == null:
		RenderingServer.global_shader_parameter_add(&"sky_drift", RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 0.0)
		_shader = Shader.new()
		_shader.code = SHADER.replace("//SAMPLER//", SAMPLER)
	shader = _shader


## Moves the clouds on by `delta` seconds.
static func drift(delta: float) -> void:
	_drift = fmod(_drift + delta, 100000.0)
	RenderingServer.global_shader_parameter_set(&"sky_drift", _drift)


static func texture(photo: String) -> Texture2D:
	return load(DIR + photo + ".jpg")


## Puts a photograph into slot 0 (a), 1 (b) or 2 (rain), turned so that its sun stands over `light_yaw` (degrees; the
## yaw of a DirectionalLight3D, which shines along its -Z).
func put(slot: int, photo: String, light_yaw: float) -> void:
	if _shown[slot] == photo and is_equal_approx(_yaw[slot], light_yaw):
		return
	var s: String = ["a", "b", "r"][slot]
	var info: Dictionary = SKIES[photo]
	if _shown[slot] != photo:
		set_shader_parameter("photo_" + s, texture(photo))
	_shown[slot] = photo
	_yaw[slot] = light_yaw
	var d := Vector3(0, 0, 1).rotated(Vector3.UP, deg_to_rad(light_yaw))   # towards the light
	var turn: float = info.sun / 360.0 - atan2(d.x, -d.z) / TAU
	set_shader_parameter("map_" + s, Vector4(fposmod(turn, 1.0), info.get("shift", 0.0), info.get("squeeze", 1.0),
			info.get("drift", 1.0)))
	if slot < 2:
		set_shader_parameter("sun_" + s, info.sun / 360.0)


## Hands the sky as it is now to another material whose shader includes SAMPLER.
func copy_to(m: ShaderMaterial) -> void:
	for k in ["photo_a", "photo_b", "photo_r", "map_a", "map_b", "map_r", "gain_a", "gain_b", "gain_r", "haze_air"]:
		var v: Variant = get_shader_parameter(k)
		if v != null:
			m.set_shader_parameter(k, v)


## How bright each slot is (linear colours; black: not drawn), the light from the ground, the air at the horizon.
func light(a: Color, b: Color, r: Color, ground: Color, haze: Color, haze_amount: float) -> void:
	var gains := [a, b, r]
	var hz := Vector3.ZERO
	var top := Vector3.ZERO
	for i in 3:
		var g: Color = gains[i]
		var v := Vector3(g.r, g.g, g.b)
		if _shown[i] != "":
			v *= SKIES[_shown[i]].get("tint", Vector3.ONE)
		set_shader_parameter("gain_" + ["a", "b", "r"][i], v)
		if _shown[i] != "":
			hz += SKIES[_shown[i]].horizon * v
			top += SKIES[_shown[i]].top * v
	var hzv := Vector3(haze.r, haze.g, haze.b)
	set_shader_parameter("ground", Vector3(ground.r, ground.g, ground.b))
	set_shader_parameter("haze_air", Vector4(hzv.x, hzv.y, hzv.z, haze_amount))
	hz = hz.lerp(hzv, haze_amount * 0.5)
	sky_horizon_color = Color(hz.x, hz.y, hz.z).linear_to_srgb()
	sky_top_color = Color(top.x, top.y, top.z).linear_to_srgb()
