class_name CharShading
extends RefCounted
## How every character is lit: one shared ShaderMaterial per source material of a model (never one per
## unit), applied with apply() to the model instance of every fighter, enemy, boss, ally, prisoner,
## civilian and dog, to the menu's models, the cut-scene actors and the portrait tool.
##
## Everything it reads comes with the model (tools/gen_character_shading.py, tools/char_ao.py):
## - the palette colour (UV), its material class from assets/textures/char_classes.png (R on matt
##   surfaces, G on metal ones), or the class the vertex colour's alpha overrides it with;
## - baked ambient occlusion and cavity in the vertex colour (creases, armpits, under brims and collars);
## - the rest-pose position and normal (UV2, CUSTOM0), on which the detail normal is projected so it
##   stays put on the skinned body;
## - on clothes the place in the fold textures (CUSTOM0.zw, assets/textures/cloth_folds.png): folds from a
##   cloth simulation, seams, dirt and wear (tools/gen_cloth.py).
## Per class: roughness, metallic, specular, a tileable detail (cloth weave, knit, denim, canvas,
## leather grain, brushed steel, wood, hair strands; none on skin), how it darkens in the rain. Skin
## takes the light softly round the terminator with a warm scatter, hair gets a broad second sheen.
## A thin rim along the silhouette keeps dark uniforms apart from the street: brighter on the side
## that faces each light (sun, lamps), plus a little from the sky (the char_rim global that DayCycle
## sets), relatively stronger on dark materials, soft on skin, and kept off seams and small ridges by
## a mask baked with the model.
## Glowing parts (gas-mask lenses) keep the emission of their source material.
##
## Quality (Settings.quality): Low has the occlusion, the folds and the class values only (built-in lighting);
## Medium and High add the lighting model and the detail (fading out by 14 m / 24 m).
## The crowd (Crowd) draws far-off soldiers with the same classes, occlusion and lighting (crowd_code()).
## material_overlay (the hit flash, the red danger glow) is untouched.
##
## Blood (Gore, Settings.gore >= 1), per unit through instance uniforms (set_blood / set_wounds, never a
## material per unit): a splatter on the body and clothes and a coat on the weapon that spread with
## `blood_amt` (noise on the rest-pose position, so it stays put on the moving body; sprays land on the
## front and low first, the weapon - what sticks out in front of the body in the rest pose - and the hands
## first of all), and up to three wounds where blows landed, running down the body. Fresh blood is glossy
## and crimson, dried blood dull and near black. None of it is evaluated while a unit has none (the default).

const DETAIL_RANGE := [0.0, 14.0, 24.0]
const LAYER := 1 << 10        # the characters' visual layer (decals on the ground leave it out)

## Start of every character vertex(): splits the vertex colour's alpha (gen_character_shading.py).
const CHAR_VERTEX := """
	int char_code = int(COLOR.a * 255.0 + 0.5);
	v_ov = char_code % 32;
	v_mask = 1.0 - float(char_code / 32) / 7.0;"""

## The class tables, the class lookup and the lighting model, shared with the crowd shader.
## Classes (tools/gen_character_shading.py CLASSES): skin, hair, cloth, knit, denim, canvas, leather,
## boot, rubber, steel, brass, gunmetal, glass, glow, wood, paint, eye, matte, mouth, fur, coat (a horse's sleek one).
const COMMON := """
global uniform vec4 char_rim;   // rgb: faint rim light from the sky (linear), a: wetness (rain)
global uniform float snow_cover;       // winter: how much snow lies on everything (Snow)
global uniform vec4 char_fill;  // rgb: the characters' own soft light (linear), a: how much of it black cloth returns

uniform sampler2D palette : source_color, filter_nearest, repeat_disable;
uniform sampler2D classes : filter_nearest, repeat_disable;
uniform vec4 tint : source_color = vec4(1.0);
uniform float metal = 0.0;     // 1: the source material is the metal one (G of the class map)
uniform vec4 emission_color : source_color = vec4(0.0, 0.0, 0.0, 1.0);
uniform float emission_energy = 0.0;
uniform sampler2D emission_tex : source_color, filter_nearest, hint_default_black;
uniform bool emission_add = true;

// x roughness, y metallic, z specular, w detail layer (-1: none)
const vec4 CLS_A[21] = vec4[21](
	vec4(0.5, 0.0, 0.5, -1.0), vec4(0.45, 0.0, 0.35, 8.0), vec4(0.88, 0.0, 0.32, 0.0), vec4(0.95, 0.0, 0.28, 1.0),
	vec4(0.82, 0.0, 0.32, 2.0), vec4(0.86, 0.0, 0.32, 3.0), vec4(0.52, 0.0, 0.45, 4.0), vec4(0.27, 0.0, 0.55, 4.0),
	vec4(0.62, 0.0, 0.4, 7.0), vec4(0.3, 0.92, 0.5, 5.0), vec4(0.28, 0.95, 0.5, 5.0), vec4(0.44, 0.8, 0.5, 5.0),
	vec4(0.06, 0.0, 0.9, -1.0), vec4(0.6, 0.0, 0.3, -1.0), vec4(0.5, 0.0, 0.42, 6.0), vec4(0.42, 0.1, 0.5, 7.0),
	vec4(0.18, 0.0, 0.6, -1.0), vec4(0.95, 0.0, 0.3, 7.0), vec4(0.55, 0.0, 0.2, -1.0), vec4(0.6, 0.0, 0.3, 8.0),
	vec4(0.48, 0.0, 0.35, 8.0));
// x detail tile (m), y normal strength, z colour / roughness variation, w porosity (darkens when wet)
const vec4 CLS_B[21] = vec4[21](
	vec4(0.1, 0.0, 0.0, 0.3), vec4(0.05, 0.7, 0.8, 0.5), vec4(0.06, 0.8, 1.0, 1.0), vec4(0.07, 1.0, 1.0, 1.0),
	vec4(0.05, 0.8, 1.0, 1.0), vec4(0.05, 0.8, 1.0, 1.0), vec4(0.08, 0.45, 0.6, 0.4), vec4(0.16, 0.35, 0.6, 0.1),
	vec4(0.06, 0.3, 0.5, 0.0), vec4(0.12, 0.3, 1.0, 0.0), vec4(0.1, 0.25, 0.8, 0.0), vec4(0.1, 0.2, 0.8, 0.0),
	vec4(0.1, 0.0, 0.0, 0.0), vec4(0.1, 0.0, 0.0, 0.0), vec4(0.2, 0.5, 1.0, 0.5), vec4(0.06, 0.15, 0.6, 0.0),
	vec4(0.1, 0.0, 0.0, 0.0), vec4(0.06, 0.4, 1.0, 0.8), vec4(0.1, 0.0, 0.0, 0.0), vec4(0.06, 0.7, 0.8, 0.5),
	vec4(0.05, 0.16, 0.22, 0.4));
// x skin wrap, y hair sheen, z rim (0..1)
const vec3 CLS_C[21] = vec3[21](
	vec3(0.7, 0.0, 0.35), vec3(0.0, 1.0, 1.0), vec3(0.0, 0.0, 1.0), vec3(0.0, 0.0, 1.0),
	vec3(0.0, 0.0, 1.0), vec3(0.0, 0.0, 1.0), vec3(0.0, 0.0, 1.0), vec3(0.0, 0.0, 0.6),
	vec3(0.0, 0.0, 1.0), vec3(0.0, 0.0, 0.7), vec3(0.0, 0.0, 0.7), vec3(0.0, 0.0, 0.8),
	vec3(0.0, 0.0, 0.5), vec3(0.0, 0.0, 0.0), vec3(0.0, 0.0, 1.0), vec3(0.0, 0.0, 1.0),
	vec3(0.0, 0.0, 0.12), vec3(0.0, 0.0, 1.0), vec3(0.0, 0.0, 0.0), vec3(0.0, 0.35, 1.0),
	vec3(0.0, 0.45, 1.0));

// From the vertex colour's alpha (CHAR_VERTEX): the class override, constant over a triangle
// (class + 1, 0 = the palette cell's), and where the rim may show (1 on broad surfaces, 0 on seams).
varying flat int v_ov;
varying float v_mask;

// The class of this fragment: the palette cell's, or the override.
int char_class(vec2 uv) {
	if (v_ov > 0) {
		return clamp(v_ov - 1, 0, 20);
	}
	ivec2 cell = ivec2(uv * vec2(textureSize(palette, 0))) / 8;
	vec2 cv = texelFetch(classes, cell, 0).rg;
	return clamp(int((metal > 0.5 ? cv.y : cv.x) * 255.0 + 0.5), 0, 20);
}

// Baked occlusion: darkens the colour a little and the ambient and direct light (AO / AO_LIGHT_AFFECT).
vec3 char_occlude(vec3 alb, float occ) {
	return alb * mix(1.0, occ, 0.45);
}

// A change of the normal given in the rest pose, carried onto the skinned surface by the shortest rotation
// from the rest normal to the current one (twist about the normal does not matter here).
vec3 char_bend(mat3 mv, vec3 rn, vec3 nrm, vec3 pert) {
	vec3 ra = normalize(mv * rn);
	vec3 d = mv * pert;
	vec3 q = cross(ra, nrm);
	d += cross(q, d) + cross(q, cross(q, d)) / max(1.0 + dot(ra, nrm), 0.05);
	return normalize(nrm + d);
}

// The rest normal packed in CUSTOM0.y (gen_character_shading.py).
vec3 char_rest_normal(float packed) {
	float a = floor(packed / 2048.0);
	vec2 o = vec2(a, packed - a * 2048.0) * (2.0 / 2047.0) - 1.0;
	vec3 n = vec3(o, 1.0 - abs(o.x) - abs(o.y));
	float t = max(-n.z, 0.0);
	n.xy += vec2(n.x >= 0.0 ? -t : t, n.y >= 0.0 ? -t : t);
	return normalize(n);
}

// The rain (and `soak`: the Fire Chief's hose): porous materials darken, everything gets glossier.
void char_wet(float porosity, float soak, inout vec3 alb, inout float rough) {
	float w = max(char_rim.a, soak);
	alb *= 1.0 - 0.38 * w * porosity;
	rough = mix(rough, max(0.22, rough * 0.55), w * (0.5 + 0.5 * porosity));
}

// Winter (Snow.cover): flakes settle on hats, helmets and shoulders, boots and shins are caked with it. p, n: the rest pose, so it
// stays where it is while they move. share: how much of it (the hero in the player's hands brushes most of it off).
void char_snow(vec3 p, vec3 n, int c, float share, inout vec3 alb, inout float rough) {
	if (snow_cover <= 0.0 || c == 0 || c == 12 || c == 13 || c == 16 || c == 18) {
		return;
	}
	float grain = sin(p.x * 61.0 + sin(p.z * 47.0) * 1.7) * sin(p.z * 53.0 + p.y * 31.0) * 0.5 + 0.5;
	float top = smoothstep(0.36, 0.74, n.y + (grain - 0.5) * 0.5) * smoothstep(1.1, 1.36, p.y) * (c == 1 ? 0.35 : 0.88);
	float foot = (1.0 - smoothstep(0.06, 0.4, p.y + (grain - 0.5) * 0.34)) * 0.7;
	float s = max(top, foot) * snow_cover * share;
	alb = mix(alb, vec3(0.54, 0.59, 0.65), s);
	rough = mix(rough, 0.92, s);
}

// Dripping wet (Enemy.soak): the film of water mirrors the sky at a glance, and drops run down it.
// p: the rest pose. It tells from the play camera's distance whose rifle will not fire.
vec3 char_drench(vec3 nrm, vec3 view, vec3 p, float soak) {
	if (soak < 0.01) {
		return vec3(0.0);
	}
	float edge = 1.0 - clamp(dot(nrm, view), 0.0, 1.0);
	float col = floor((p.x + p.z * 0.8) * 105.0);
	float h = fract(sin(col * 12.9898 + 4.1) * 43758.5453);
	float t = fract(p.y * (1.6 + h * 1.3) + TIME * (0.45 + h * 0.5) + h * 9.0);
	float run = smoothstep(0.62, 0.97, t) * (1.0 - smoothstep(0.97, 1.0, t)) * step(0.42, h);
	return vec3(0.27, 0.38, 0.47) * soak * (0.3 * edge * edge + 0.02 + 0.26 * run);
}

// The rim: a thin edge along the silhouette (it keeps dark uniforms apart from the street). Its
// colour leans a little to the surface's hue, and dark materials get relatively more of it than
// bright ones, which read anyway.
const float RIM_LIGHT = 2.0;   // from each light, on the side facing it
const float RIM_SKY = 1.3;    // from the sky (char_rim), on edges that face up or sideways

float char_rim_edge(float ndv) {
	float e = 1.0 - smoothstep(0.0, 0.5, ndv);
	return e * e;
}

// How much of the edge light a piece takes (v_mask: 1 on the body, less on wide loose cloth, 0 on seams). A cape or a coat's
// skirt seen at a flat angle is all "edge" and would shine white from hem to collar: they get next to none.
float char_rim_body(float body) {
	body = clamp(body, 0.0, 1.0);   // (between vertices it can end up a hair below 0)
	return body * body * sqrt(body);
}

// The gloss of cloth class c: wide loose cloth (v_mask) seen at a flat angle with the light behind it would mirror the sky
// and the sun like polished stone; wool does not.
float char_gloss(float spec, int c, float body) {
	return c >= 2 && c <= 5 ? spec * mix(0.1, 1.0, body) : spec;
}

vec3 char_rim_tint(vec3 alb) {
	float lum = dot(alb, vec3(0.3, 0.59, 0.11));
	vec3 hue = alb / max(max(alb.r, max(alb.g, alb.b)), 1e-3);
	return mix(vec3(1.0), hue, 0.35) * mix(1.0, 0.3, sqrt(clamp(lum * 2.5, 0.0, 1.0)));
}

vec3 char_sky_rim(vec3 nrm, vec3 view, mat4 inv_view, vec3 alb, float k) {
	float ndv = clamp(dot(nrm, view), 0.0, 1.0);
	float up = (inv_view * vec4(nrm, 0.0)).y;
	float sky = clamp(0.55 + 0.6 * up, 0.0, 1.0);
	return char_rim.rgb * (char_rim_edge(ndv) * sky * k * RIM_SKY) * char_rim_tint(alb);
}

// The characters' own light: soft, from above the camera's shoulder, on nobody and nothing else, so a
// dark uniform with the sun behind it still shows its folds and straps instead of a black hole. It
// models the shape (bright from the upper left of the picture, falling off to the lower right), stays
// out of the creases, and black cloth returns a little more of it than its colour would.
const vec3 FILL_DIR = vec3(-0.34, 0.56, 0.756);

vec3 char_own_light(vec3 nrm, vec3 alb, float occ) {
	float k = clamp(0.5 + 0.5 * dot(nrm, FILL_DIR), 0.0, 1.0);
	float lum = dot(alb, vec3(0.3, 0.59, 0.11));
	return char_fill.rgb * (alb + char_fill.a / (1.0 + 40.0 * lum)) * (k * k * occ);
}

vec3 char_emission(vec2 uv, vec3 base) {
	vec3 e = texture(emission_tex, uv).rgb;
	return (emission_add ? emission_color.rgb + e : emission_color.rgb * e) * emission_energy;
}
"""

## The clothes (tools/gen_cloth.py): two layers per kind of cloth - the change of the rest-pose normal and
## how deep it lies in a fold; dirt, wear and seams.
const FOLDS := """
uniform sampler2DArray folds : filter_linear_mipmap_anisotropic, repeat_disable;
varying vec2 v_fold;   // kind of cloth + u, v; 0 off the clothes

// x: how dirty, y: how worn a kind of cloth is (uniform, work clothes, heavy cloth and leather)
const vec2 FOLD_K[3] = vec2[3](vec2(0.5, 0.55), vec2(0.8, 0.8), vec2(0.65, 0.7));
const vec3 DIRT = vec3(0.052, 0.042, 0.032);   // linear: dried mud and soot

// Darkens the hollows, rubs the ridges pale, puts dirt and seams on; returns the change of the normal.
vec3 char_cloth(inout vec3 alb, inout float rough, inout float occ) {
	int kind = clamp(int(v_fold.x), 0, 2);
	vec2 uv = vec2(v_fold.x - float(kind), v_fold.y);
	vec4 f = texture(folds, vec3(uv, float(kind * 2)));
	vec4 w = texture(folds, vec3(uv, float(kind * 2 + 1)));
	float dirt = w.r * FOLD_K[kind].x;
	float worn = w.g * FOLD_K[kind].y;
	float lum = dot(alb, vec3(0.3, 0.59, 0.11));
	alb *= mix(0.92, 1.0, f.a);
	alb = mix(alb, mix(vec3(lum), alb, 0.78) * 1.32 + 0.005, worn);
	alb = mix(alb, mix(DIRT, alb, 0.4), dirt * 0.7);
	alb *= 1.0 - 0.5 * w.b;
	rough = mix(rough, 0.95, dirt * 0.7);
	occ *= mix(0.86, 1.0, f.a);
	return (f.rgb * 255.0 - 128.0) / 127.0 * 0.75;
}
"""

## Blood on the character (see the class comment): the instance uniforms and the coverage.
const BLOOD := """
instance uniform vec4 blood_amt = vec4(0.0);   // x body and clothes, y weapon (0..1), z seed, w fresh (1) .. dried (0)
instance uniform vec4 wound_a = vec4(0.0);     // xyz rest-pose position (m); w: floor = angle (16ths of PI), fract = size (m)
instance uniform vec4 wound_b = vec4(0.0);
instance uniform vec4 wound_c = vec4(0.0);
instance uniform float soaked = 0.0;           // dripping wet (Enemy.soak)

const vec3 BLOOD_WET = vec3(0.1, 0.0025, 0.004);   // linear: dark crimson
const vec3 BLOOD_DRY = vec3(0.035, 0.0015, 0.002);

float bl_hash(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

float bl_noise(vec3 x) {
	vec3 i = floor(x);
	vec3 f = fract(x);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(bl_hash(i), bl_hash(i + vec3(1, 0, 0)), f.x), mix(bl_hash(i + vec3(0, 1, 0)), bl_hash(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(bl_hash(i + vec3(0, 0, 1)), bl_hash(i + vec3(1, 0, 1)), f.x), mix(bl_hash(i + vec3(0, 1, 1)), bl_hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

// A wound: a gash across the body along the blow, with the blood running down from it.
float bl_wound(vec3 p, vec4 w, float n) {
	if (w.w <= 0.0) {
		return 0.0;
	}
	float size = max(fract(w.w), 0.02);
	float ang = floor(w.w) * (PI / 16.0);
	vec3 d = p - w.xyz;
	vec2 dir = vec2(cos(ang), sin(ang));
	float along = dot(d.xy, dir);
	float across = dot(d.xy, vec2(-dir.y, dir.x));
	float gash = length(vec3(along, across * 2.6, d.z * 0.8)) / size;
	// the run: narrow, straight down from the gash, longer the bigger the wound
	float below = max(-d.y, 0.0);
	float run = length(vec2(d.x * (2.2 + 4.0 * below), d.z * 1.2)) / size + below / (size * 4.5) * (0.7 + 0.6 * n);
	float r = min(gash, d.y < 0.0 ? run : gash) + (n - 0.5) * 0.55;
	return 1.0 - smoothstep(0.7, 1.0, r);
}

// Coverage (0..1) at rest-pose point p with rest normal n; `deep` comes back 1 at the heart of a wound.
float char_blood(vec3 p, vec3 n, out float deep) {
	deep = 0.0;
	float cov = 0.0;
	float weapon = smoothstep(0.26, 0.42, p.z);
	float amt = mix(blood_amt.x, max(blood_amt.y * 0.6, blood_amt.x), weapon);   // the steel never all red
	float nz = bl_noise(p * 23.0 + blood_amt.z * 5.0);
	if (amt > 0.002) {
		vec3 q = p * 6.0 + blood_amt.z * 13.0;
		float f = bl_noise(q) * 0.55 + bl_noise(q * 2.7 + 3.1) * 0.3 + nz * 0.15;
		// sprays land on the front and low first; the weapon and the hands that hold it before anything
		float bias = mix(0.6 + 0.3 * clamp(n.z, 0.0, 1.0) + 0.3 * (1.0 - clamp(p.y / 1.7, 0.0, 1.0)), 1.0, weapon);
		// never a whole coat: however many kills, blood stays in patches and the clothes still read
		float t = 1.0 - min(amt * bias, mix(0.47, 0.62, weapon));
		cov = smoothstep(t, t + 0.04, f);
		// a fine spatter shows before the big patches
		float s = bl_noise(p * 61.0 + blood_amt.z * 9.0);
		cov = max(cov, step(1.0 - amt * 0.3, s) * clamp(amt * 6.0, 0.0, 1.0));
	}
	float w = max(bl_wound(p, wound_a, nz), max(bl_wound(p, wound_b, nz), bl_wound(p, wound_c, nz)));
	deep = w * w;
	return max(cov, w);
}

// Lays the blood over the surface: dark crimson, glossy while fresh, dull and near black once dried.
void char_bleed(vec3 p, vec3 n, inout vec3 alb, inout float rough, inout float met) {
	if (blood_amt.x + blood_amt.y + wound_a.w + wound_b.w + wound_c.w <= 0.0) {
		return;
	}
	float deep;
	float cov = char_blood(p, n, deep);
	if (cov <= 0.0) {
		return;
	}
	float fresh = clamp(max(blood_amt.w, deep), 0.0, 1.0);
	vec3 c = mix(BLOOD_DRY, BLOOD_WET, fresh) * mix(1.0, 0.45, deep) * mix(1.0, 0.55, smoothstep(0.26, 0.42, p.z));
	alb = mix(alb, c, cov);
	rough = mix(rough, mix(0.62, 0.26, fresh), cov);
	met = mix(met, 0.0, cov);
}
"""

## The lighting model (fragment() fills the v_ varyings).
const LIGHT := """
varying float v_spec;    // specular of the class (F0 of dielectrics)
varying float v_wrap;    // skin: light wraps past the terminator
varying float v_sheen;   // hair: a broad second highlight
varying float v_rim;     // rim strength (class x occlusion)
varying vec3 v_gn;       // the surface normal without the detail (the rim follows the silhouette)

void light() {
	float ndl_raw = dot(NORMAL, LIGHT);
	float ndl = clamp(ndl_raw, 0.0, 1.0);
	float ndv = clamp(dot(NORMAL, VIEW), 1e-4, 1.0);
	vec3 lc = LIGHT_COLOR * ATTENUATION;
	vec3 H = normalize(VIEW + LIGHT);
	float ndh = clamp(dot(NORMAL, H), 0.0, 1.0);
	float ldh = clamp(dot(LIGHT, H), 0.0, 1.0);
	// diffuse: Burley, as Godot's own; on skin wrapped round the terminator with a warm scattering tint
	float fd90 = 2.0 * ldh * ldh * ROUGHNESS - 0.5;
	float fd = (1.0 + fd90 * pow(1.0 - ndv, 5.0)) * (1.0 + fd90 * pow(1.0 - ndl, 5.0));
	vec3 w = v_wrap * vec3(0.5, 0.24, 0.16);
	vec3 dif = pow(clamp((vec3(ndl_raw) + w) / (1.0 + w), 0.0, 1.0), 1.0 + w) * fd;
	DIFFUSE_LIGHT += lc * dif * (1.0 / PI);
	// specular: Schlick-GGX, as Godot's own
	float a = max(ROUGHNESS * ROUGHNESS, 0.002);
	float a2 = a * a;
	float dd = ndh * ndh * (a2 - 1.0) + 1.0;
	float D = a2 / (PI * dd * dd);
	float V = 0.5 / max(mix(2.0 * ndl * ndv, ndl + ndv, a), 1e-4);
	vec3 f0 = mix(vec3(0.16 * v_spec * v_spec), ALBEDO, METALLIC);
	float f90 = clamp(dot(f0, vec3(50.0 * 0.33)), METALLIC, 1.0);
	vec3 F = f0 + (f90 - f0) * pow(1.0 - ldh, 5.0);
	vec3 spec = F * (D * V * ndl);
	// hair: a broad, hair-coloured sheen under the sharp highlight
	float ds = ndh * ndh * (0.3 - 1.0) + 1.0;
	spec += v_sheen * ALBEDO * (0.09 / (PI * ds * ds)) * ndl;
	SPECULAR_LIGHT += spec * lc * SPECULAR_AMOUNT;
	// rim: the silhouette catches the light on the side that faces it (char_rim_edge)
	float gdv = clamp(dot(v_gn, VIEW), 0.0, 1.0);
	float facing = smoothstep(-0.1, 0.5, dot(v_gn, LIGHT));
	float k = v_rim * RIM_LIGHT * (1.0 - 0.4 * char_rim.a) / PI;   // softer under the rain's flat sky
	SPECULAR_LIGHT += lc * (char_rim_edge(gdv) * facing * k) * char_rim_tint(ALBEDO);
}
"""

const SHADER := """
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back;
instance uniform float near_fade = 1.0;   // 0 for the hero: never faded out in front of the lens
global uniform float cam_near_fade;

uniform sampler2DArray detail : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float detail_range = 24.0;
%s
%s
%s
%s
varying vec3 rest_p;
varying vec3 rest_n;

void vertex() {
%s
	rest_p = vec3(UV2, CUSTOM0.x);
	v_fold = CUSTOM0.zw;
	rest_n = char_rest_normal(CUSTOM0.y);
}

void fragment() {
//NEAR_FADE//
	vec4 base = texture(palette, UV) * tint;
	int c = char_class(UV);
	vec4 ca = CLS_A[c];
	vec4 cb = CLS_B[c];
	vec3 cc = CLS_C[c];
	vec3 alb = base.rgb;
	float rough = ca.x;
	vec3 nrm = NORMAL;
	v_gn = normalize(NORMAL);
	float occ = COLOR.r;
	float dist = length(VERTEX);
	vec3 rn = normalize(rest_n) * (FRONT_FACING ? 1.0 : -1.0);
	vec3 pert = vec3(0.0);   // change of the normal in the rest pose
	if (v_fold.x > 0.001) {
		pert = char_cloth(alb, rough, occ);
	}
	if (ca.w >= 0.0 && dist < detail_range) {
		float fade = 1.0 - smoothstep(detail_range * 0.6, detail_range, dist);
		vec3 w = pow(abs(rn), vec3(4.0));
		w /= w.x + w.y + w.z;
		vec3 p = rest_p / cb.x;
		vec4 tx = texture(detail, vec3(c >= 19 ? p.yz : p.zy, ca.w));
		tx = c >= 19 ? tx.grba : tx;   // fur lies along the body, hair hangs
		vec4 ty = texture(detail, vec3(p.xz, ca.w));
		vec4 tz = texture(detail, vec3(p.xy, ca.w));
		vec4 tex = tx * w.x + ty * w.y + tz * w.z;
		vec2 dx = tx.rg * 2.0 - 1.0;
		vec2 dy = ty.rg * 2.0 - 1.0;
		vec2 dz = tz.rg * 2.0 - 1.0;
		pert += (w.x * vec3(0.0, dx.y, dx.x) + w.y * vec3(dy.x, 0.0, dy.y) + w.z * vec3(dz.x, dz.y, 0.0))
				* cb.y * fade;
		alb *= 1.0 + (tex.b - 0.5) * cb.z * fade;
		rough += (tex.a - 0.5) * cb.z * fade;
	}
	nrm = char_bend(mat3(VIEW_MATRIX) * mat3(MODEL_MATRIX), rn, nrm, pert);
	char_wet(cb.w, soaked, alb, rough);
	char_snow(rest_p, rest_n, c, mix(0.4, 1.0, near_fade), alb, rough);
	float met = ca.y;
	char_bleed(rest_p, rest_n, alb, rough, met);
	ALBEDO = char_occlude(alb, occ);
	ROUGHNESS = clamp(rough, 0.04, 1.0);
	METALLIC = met;
	v_spec = char_gloss(ca.z, c, v_mask);
	SPECULAR = v_spec;
	AO = occ;
	AO_LIGHT_AFFECT = 0.75;
	NORMAL = nrm;
	v_wrap = cc.x;
	v_sheen = cc.y;
	v_rim = cc.z * occ * char_rim_body(v_mask);
	EMISSION = char_emission(UV, base.rgb) + char_drench(NORMAL, VIEW, rest_p, soaked) * occ
			+ char_sky_rim(v_gn, VIEW, INV_VIEW_MATRIX, alb, v_rim)
			+ char_own_light(nrm, alb, occ);
}
%s
"""

## Low quality: occlusion, folds and the class values only, Godot's own lighting.
const SHADER_LOW := """
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;
instance uniform float near_fade = 1.0;
global uniform float cam_near_fade;
%s
%s
%s
varying vec3 rest_p;
varying vec3 rest_n;

void vertex() {
%s
	rest_p = vec3(UV2, CUSTOM0.x);
	rest_n = char_rest_normal(CUSTOM0.y);
	v_fold = CUSTOM0.zw;
}

void fragment() {
//NEAR_FADE//
	vec4 base = texture(palette, UV) * tint;
	int c = char_class(UV);
	vec4 ca = CLS_A[c];
	vec3 alb = base.rgb;
	float rough = ca.x;
	float occ = COLOR.r;
	if (v_fold.x > 0.001) {
		vec3 pert = char_cloth(alb, rough, occ);
		NORMAL = char_bend(mat3(VIEW_MATRIX) * mat3(MODEL_MATRIX), normalize(rest_n) * (FRONT_FACING ? 1.0 : -1.0),
				NORMAL, pert);
	}
	char_wet(CLS_B[c].w, soaked, alb, rough);
	char_snow(rest_p, rest_n, c, mix(0.4, 1.0, near_fade), alb, rough);
	float met = ca.y;
	char_bleed(rest_p, vec3(0.0, 0.0, 1.0), alb, rough, met);
	ALBEDO = char_occlude(alb, occ);
	ROUGHNESS = rough;
	METALLIC = met;
	SPECULAR = ca.z;
	AO = occ;
	AO_LIGHT_AFFECT = 0.75;
	EMISSION = char_emission(UV, base.rgb) + char_own_light(NORMAL, alb, occ)
			+ char_drench(NORMAL, VIEW, rest_p, soaked) * occ;
}
"""

static var _shaders := {}
static var _mats: Array[ShaderMaterial] = []
static var _detail: Texture2DArray
static var _folds: TextureLayered
static var _classes: Texture2D
static var _ready := false
static var _globals_done := false


## Gives every character mesh under `node` the character shading (meshes without its data are skipped).
static func apply(node: Node) -> void:
	if node == null:
		return
	if node is MeshInstance3D:
		apply_mesh(node)
	for mi in node.find_children("*", "MeshInstance3D", true, false):
		apply_mesh(mi as MeshInstance3D)


static func apply_mesh(mi: MeshInstance3D) -> void:
	var m := mi.mesh as ArrayMesh
	if m == null:
		return
	mi.layers = LAYER   # their own visual layer: blood on the ground (Gore's decals) never paints them
	for s in m.get_surface_count():
		var src := m.surface_get_material(s) as StandardMaterial3D
		if src == null or not has_data(m, s):
			continue
		var sm := material(src)
		if sm != null:
			mi.set_surface_override_material(s, sm)


## The hero's own materials: they also mark the pixels where the hero is in plain view (stencil), so the
## silhouette shown through a crowd (CameraRig.xray_material) never draws the hero's own far side - a
## scarf, a buckle, the other knee - through the body in front of it.
static func mark_hero(node: Node) -> void:
	for n in node.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi.mesh == null:
			continue
		for s in mi.mesh.get_surface_count():
			var sm := mi.get_surface_override_material(s) as ShaderMaterial
			if sm == null or not sm.has_meta("char_src"):
				continue
			var src := sm.get_meta("char_src") as StandardMaterial3D
			if not src.has_meta("char_mat_hero"):
				var hm := sm.duplicate() as ShaderMaterial
				hm.set_meta("char_src", src)
				hm.set_meta("char_cull", sm.get_meta("char_cull", false))
				hm.set_meta("char_face", sm.get_meta("char_face", false))
				hm.set_meta("char_hero", true)
				hm.shader = _shader_of(hm)
				src.set_meta("char_mat_hero", hm)
				_mats.append(hm)
			mi.set_surface_override_material(s, src.get_meta("char_mat_hero"))


## Whether a surface carries the characters' shading data (vertex colour, rest pose).
static func has_data(m: ArrayMesh, s: int) -> bool:
	var f: int = m.surface_get_format(s)
	return (f & Mesh.ARRAY_FORMAT_COLOR) != 0 and (f & Mesh.ARRAY_FORMAT_CUSTOM0) != 0 \
			and (f & Mesh.ARRAY_FORMAT_TEX_UV2) != 0


## The shading material of an imported character material (one per source material, cached on it).
static func material(src: StandardMaterial3D) -> ShaderMaterial:
	if src.has_meta("char_mat"):
		return src.get_meta("char_mat")
	if src.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED or src.albedo_texture == null:
		return null
	_setup()
	var sm := ShaderMaterial.new()
	sm.resource_name = src.resource_name
	sm.set_meta("char_src", src)
	sm.set_meta("char_cull", src.cull_mode == BaseMaterial3D.CULL_DISABLED)
	sm.set_meta("char_face", is_face(src))
	sm.shader = _shader_of(sm)
	sm.set_shader_parameter("detail_range", DETAIL_RANGE[clampi(Settings.quality, 0, 2)])
	set_source_params(sm, src)
	sm.set_shader_parameter("detail", _detail)
	src.set_meta("char_mat", sm)
	_mats.append(sm)
	return sm


## Whether an imported material is a painted face (a texture of its own in place of the palette).
static func is_face(src: BaseMaterial3D) -> bool:
	return src.resource_name.begins_with("face")


## The source material's values (palette, tint, metal or not, emission) onto a character / crowd material.
static func set_source_params(sm: ShaderMaterial, src: BaseMaterial3D) -> void:
	_setup()
	sm.set_shader_parameter("folds", _folds)
	sm.set_shader_parameter("palette", src.albedo_texture)
	sm.set_shader_parameter("classes", _classes)
	sm.set_shader_parameter("tint", src.albedo_color)
	sm.set_shader_parameter("metal", 1.0 if src.metallic > 0.4 else 0.0)
	if src.emission_enabled:
		sm.set_shader_parameter("emission_color", src.emission)
		sm.set_shader_parameter("emission_energy", src.emission_energy_multiplier)
		sm.set_shader_parameter("emission_tex", src.emission_texture)
		sm.set_shader_parameter("emission_add", src.emission_operator == BaseMaterial3D.EMISSION_OP_ADD)


## The imported material a character / crowd material was made from (itself if it is one).
static func source(mat: Material) -> BaseMaterial3D:
	if mat is BaseMaterial3D:
		return mat
	if mat != null and mat.has_meta("char_src"):
		return mat.get_meta("char_src")
	return null


## Blood on one character (Gore): every mesh of `meshes` gets the same instance values.
## amount: x body and clothes, y weapon (0..1), z seed, w fresh (1) .. dried (0).
static func set_blood(meshes: Array, amount: Vector4) -> void:
	for m in meshes:
		if is_instance_valid(m) and m is GeometryInstance3D:
			(m as GeometryInstance3D).set_instance_shader_parameter(&"blood_amt", amount)


## Dripping wet, 0..1 (Enemy.soak).
static func set_soaked(meshes: Array, amount: float) -> void:
	for m in meshes:
		if is_instance_valid(m) and m is GeometryInstance3D:
			(m as GeometryInstance3D).set_instance_shader_parameter(&"soaked", amount)


## Up to three wounds (rest-pose position; angle and size packed as the shader reads them; ZERO = none).
static func set_wounds(meshes: Array, wounds: Array) -> void:
	for m in meshes:
		if not is_instance_valid(m) or not m is GeometryInstance3D:
			continue
		var g := m as GeometryInstance3D
		g.set_instance_shader_parameter(&"wound_a", wounds[0] if wounds.size() > 0 else Vector4.ZERO)
		g.set_instance_shader_parameter(&"wound_b", wounds[1] if wounds.size() > 1 else Vector4.ZERO)
		g.set_instance_shader_parameter(&"wound_c", wounds[2] if wounds.size() > 2 else Vector4.ZERO)


## The rim light from the sky (linear colour) and how wet the characters are, 0..1 (DayCycle).
static func set_sky(rim: Color, wet: float) -> void:
	_globals()
	RenderingServer.global_shader_parameter_set(&"char_rim", Vector4(rim.r, rim.g, rim.b, clampf(wet, 0.0, 1.0)))


## The characters' own soft light (linear colour x strength) and how much of it black cloth returns (DayCycle).
static func set_fill(light: Color, lift := 0.02) -> void:
	_globals()
	RenderingServer.global_shader_parameter_set(&"char_fill", Vector4(light.r, light.g, light.b, lift))


## Crowd shader code (Crowd): its own vertex() (the baked flipbook) with the class values, occlusion, the
## shades of the folds (their places in UV2) and, from Medium quality up, the same lighting as the full
## models. No detail and no bumps: they are sub-pixel there. face: for a painted face.
static func crowd_code(vertex_code: String, uniforms: String, low: bool, face := false) -> String:
	_globals()
	var head := "shader_type spatial;\nrender_mode blend_mix, depth_draw_opaque, cull_back%s;\n" \
			% (", diffuse_burley, specular_schlick_ggx" if low else "")
	var frag := """
void fragment() {
	vec4 base = texture(palette, UV) * tint;
	int c = char_class(UV);
	vec4 ca = CLS_A[c];
	vec3 alb = base.rgb;
	float rough = ca.x;
	float occ = COLOR.r;
	if (v_fold.x > 0.001) {
		char_cloth(alb, rough, occ);
	}
	char_wet(CLS_B[c].w, 0.0, alb, rough);
	if (snow_cover > 0.0 && c != 0) {      // (their rest pose is not known this far off: what looks up)
		float up = (INV_VIEW_MATRIX * vec4(normalize(NORMAL), 0.0)).y;
		alb = mix(alb, vec3(0.54, 0.59, 0.65), smoothstep(0.62, 0.95, up) * 0.6 * snow_cover);
	}
	ALBEDO = char_occlude(alb, occ);
	ROUGHNESS = rough;
	METALLIC = ca.y;
	SPECULAR = char_gloss(ca.z, c, v_mask);
	AO = occ;
	AO_LIGHT_AFFECT = 0.75;
	EMISSION = char_emission(UV, base.rgb) + char_own_light(NORMAL, alb, occ);
"""
	if not low:
		frag += """
	vec3 cc = CLS_C[c];
	v_gn = normalize(NORMAL);
	v_spec = SPECULAR;
	v_wrap = cc.x;
	v_sheen = cc.y;
	v_rim = cc.z * occ * char_rim_body(v_mask);
	EMISSION += char_sky_rim(v_gn, VIEW, INV_VIEW_MATRIX, alb, v_rim);
"""
	frag += "}\n"
	var vert := vertex_code.replace("void vertex() {", "void vertex() {" + CHAR_VERTEX + "\n\tv_fold = UV2;")
	assert(vert != vertex_code, "CharShading.crowd_code: no vertex() to extend")
	var code := head + uniforms + COMMON + FOLDS + ("" if low else LIGHT) + vert + frag
	return _face_code(code) if face else code


## The shader of a painted face: its texture (tools/faces.py) in place of the palette, the alpha the roughness.
static func _face_code(code: String) -> String:
	code = code.replace("palette : source_color, filter_nearest, repeat_disable",
			"palette : source_color, filter_linear_mipmap_anisotropic, repeat_enable")
	return code.replace("float rough = ca.x;", "float rough = base.a;")


static func _shader_of(sm: ShaderMaterial) -> Shader:
	return _shader("low" if Settings.quality < 1 else "full", sm.get_meta("char_cull", false),
			sm.get_meta("char_hero", false), sm.get_meta("char_face", false))


static func _shader(kind: String, both_sides: bool, hero := false, face := false) -> Shader:
	var key := "%s_%s_%s_%s" % [kind, both_sides, hero, face]
	if _shaders.has(key):
		return _shaders[key]
	var code := SHADER % [COMMON, FOLDS, BLOOD, LIGHT, CHAR_VERTEX, ""] if kind == "full" \
			else SHADER_LOW % [COMMON, FOLDS, BLOOD, CHAR_VERTEX]
	code = code.replace("//NEAR_FADE//", CameraRig.near_fade_code(" && near_fade > 0.5"))   # people right in front of the lens fade
	if both_sides:
		code = code.replace("cull_back", "cull_disabled")
	if face:
		code = _face_code(code)
	if hero:
		code = code.replace("instance uniform float near_fade", "stencil_mode write, compare_always, %d;\ninstance uniform float near_fade" % CameraRig.HERO_STENCIL)
	var sh := Shader.new()
	sh.code = code
	_shaders[key] = sh
	return sh


static func _setup() -> void:
	if _ready:
		return
	_ready = true
	_globals()
	_classes = load("res://assets/textures/char_classes.png") as Texture2D
	_folds = load("res://assets/textures/cloth_folds.png") as TextureLayered
	var src := load("res://assets/textures/char_detail.png") as Texture2D
	if src:
		var img := src.get_image()
		if img.is_compressed():
			img.decompress()
		img.clear_mipmaps()
		img.convert(Image.FORMAT_RGBA8)
		var w := img.get_width()
		var tiles: Array[Image] = []
		for k in img.get_height() / w:
			var tile := img.get_region(Rect2i(0, k * w, w, w))
			tile.generate_mipmaps()
			tiles.append(tile)
		var arr := Texture2DArray.new()
		if arr.create_from_images(tiles) == OK:
			_detail = arr
	Settings.changed.connect(func(): CharShading._on_settings())


## Registers the global uniform (before any character shader compiles); the default is a dusk sky.
static func _globals() -> void:
	if _globals_done:
		return
	_globals_done = true
	CameraRig.register_globals()
	Snow.register_globals()
	RenderingServer.global_shader_parameter_add(&"char_rim", RenderingServer.GLOBAL_VAR_TYPE_VEC4,
			Vector4(0.32, 0.1, 0.068, 0.0))
	RenderingServer.global_shader_parameter_add(&"char_fill", RenderingServer.GLOBAL_VAR_TYPE_VEC4, Vector4.ZERO)


static func _on_settings() -> void:
	for sm in _mats:
		sm.shader = _shader_of(sm)
		sm.set_shader_parameter("detail_range", DETAIL_RANGE[clampi(Settings.quality, 0, 2)])
