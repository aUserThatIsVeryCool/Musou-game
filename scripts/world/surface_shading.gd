class_name SurfaceShading
extends RefCounted
## What walls, roofs, wood and metal of every prop are made of: photo-scanned surfaces over the props' plain palette
## colours, from Medium quality up (Level.surface_detail).
##
## Every matt or metal surface of a prop gets one shader. The palette cell under its UV gives the class of the surface
## (assets/textures/detail_classes.png, tools/gen_detail_textures.py), the class gives the scan (a layer of the atlas
## packed by tools/gen_scans.py), its size in metres and how it is laid. The scan is projected along the nearest axis of the
## model (no UVs needed; up the slope on roofs), and coloured: the palette gives the hue, the scan the rest, with a share
## of the scan's own colour.
## - Worn places: bare bricks where the plaster has come off, rust where the paint has flaked, moss and damp at the foot
##   of the walls, rain streaks, soft drifts of colour. Large noise places them, shifted per building.
## - Window glass mirrors the sky and has a room behind it: walls, floor, ceiling and a lamp worked out per pixel
##   (interior mapping), dark by day, warm where somebody is at home (`lit_material` for windows that light up).
## - In the rain everything porous turns darker, and roofs and metal shine.
## - In winter (Snow.cover) snow lies on whatever looks up and in little drifts at the foot of the walls; on Low quality
##   the plain colours get a small shader of their own for that (LITE).

const DIR := "res://assets/textures/scans/"

## The scan layers, in the order of tools/gen_scans.py WALLS.
const LAYERS := ["brick", "brick_dark", "plaster", "concrete", "stone", "ashlar", "masonry", "tiles", "slate", "planks",
	"timber", "paint", "rust", "corrugated", "hessian", "felt", "bark", "rock", "plaster_off", "paint_off"]

## Average colour of every scan (linear), printed by tools/gen_scans.py walls.
const MEANS := [Vector3(0.228, 0.133, 0.088), Vector3(0.140, 0.077, 0.051), Vector3(0.407, 0.366, 0.351),
	Vector3(0.207, 0.197, 0.177), Vector3(0.272, 0.247, 0.199), Vector3(0.189, 0.149, 0.101), Vector3(0.188, 0.137, 0.076),
	Vector3(0.278, 0.096, 0.041), Vector3(0.194, 0.201, 0.199), Vector3(0.123, 0.092, 0.064), Vector3(0.153, 0.128, 0.101),
	Vector3(0.050, 0.074, 0.034), Vector3(0.133, 0.055, 0.023), Vector3(0.100, 0.098, 0.083), Vector3(0.437, 0.283, 0.149),
	Vector3(0.043, 0.038, 0.035), Vector3(0.128, 0.105, 0.063), Vector3(0.322, 0.222, 0.138), Vector3(0.301, 0.233, 0.177),
	Vector3(0.106, 0.074, 0.056)]

## The classes of tools/gen_detail_textures.py, in the order of the shader's CA / CB / CC.
const CLASSES := ["generic", "brick", "plaster", "concrete", "stone", "tiles", "wood", "metal", "rust", "corrugated",
	"cloth", "tar", "brick_dark", "slate", "ashlar", "masonry", "timber", "bark", "rock", "glass", "snow", "ice"]

const COMMON := """
uniform sampler2DArray scans : filter_linear_mipmap_anisotropic, repeat_enable;     // rgb sqrt(ratio / 3), a: see gen_scans.py
uniform sampler2DArray scans_n : filter_linear_mipmap_anisotropic, repeat_enable;   // rg normal, b roughness
uniform sampler2D weather : filter_linear_mipmap, repeat_enable;                    // r drifts, g rain streaks, b ragged noise
global uniform vec4 char_rim;                                                       // a: how wet it is (rain)

// average colour of every scan (linear)
const vec3 MEAN[20] = vec3[20](
//MEANS//);

struct Scan { vec3 rgb; float a; vec3 n; float rough; };

// one scan, laid on the surface: `ax` 0 / 1 / 2 = projected along x / y / z, `t` and `b` its right and up
Scan lay(int layer, vec3 p, vec3 dx, vec3 dy, vec3 t, vec3 b, float size) {
	vec2 uv = vec2(dot(p, t), -dot(p, b)) / size;
	vec2 gx = vec2(dot(dx, t), -dot(dx, b)) / size;
	vec2 gy = vec2(dot(dy, t), -dot(dy, b)) / size;
	vec4 c = textureGrad(scans, vec3(uv, float(layer)), gx, gy);
	vec4 n = textureGrad(scans_n, vec3(uv, float(layer)), gx, gy);
	Scan s;
	s.rgb = c.rgb * c.rgb * 3.0;
	s.a = c.a;
	s.n = vec3(n.rg * 2.0 - 1.0, 0.0);
	s.rough = n.b;
	return s;
}
"""

const SHADER := """
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform sampler2D palette : source_color, filter_nearest, repeat_disable;
uniform sampler2D classes : filter_nearest, repeat_disable;
uniform int kind = -1;              // one class for everything, in world space, coloured by `tint` and the vertex colours
uniform vec4 tint : source_color = vec4(1.0);
uniform float metallic = 0.0;
uniform float roughness = 0.9;
uniform float specular = 0.5;
uniform float metal = 0.0;
uniform float house = 0.0;          // 1: every house has its own shade of plaster, brick and roof tiles
global uniform float cam_near_fade;
global uniform float snow_cover;
//COMMON//
// generic, brick, plaster, concrete, stone, tiles, wood, metal, rust, corrugated, cloth, tar,
// brick_dark, slate, ashlar, masonry, timber, bark, rock
// x scan, y size (m), z colour strength, w normal strength
const vec4 CA[19] = vec4[19](
	vec4(2.0, 2.4, 0.45, 0.3), vec4(0.0, 2.3, 1.0, 1.0), vec4(2.0, 2.6, 0.9, 0.8), vec4(3.0, 2.6, 0.9, 0.9),
	vec4(4.0, 1.7, 0.9, 0.9), vec4(7.0, 2.7, 1.0, 1.2), vec4(9.0, 1.7, 1.0, 1.0), vec4(11.0, 1.7, 0.8, 0.7),
	vec4(12.0, 1.6, 1.0, 0.9), vec4(13.0, 2.2, 0.8, 1.6), vec4(14.0, 0.45, 0.6, 0.7), vec4(15.0, 7.0, 0.9, 0.6),
	vec4(1.0, 1.5, 0.9, 1.0), vec4(8.0, 1.8, 1.0, 1.0), vec4(5.0, 2.6, 0.9, 1.0), vec4(6.0, 2.4, 1.0, 1.2),
	vec4(10.0, 1.3, 1.0, 1.0), vec4(16.0, 1.1, 1.0, 1.2), vec4(17.0, 9.0, 0.75, 1.2));
// x share of the scan's own colour, y weathering, z share of the scan's own roughness, w drinks rain
const vec4 CB[19] = vec4[19](
	vec4(0.0, 0.45, 0.2, 0.5), vec4(0.75, 1.0, 0.9, 1.0), vec4(0.12, 1.0, 0.9, 1.0), vec4(0.3, 0.9, 0.9, 1.0),
	vec4(0.15, 0.8, 0.9, 0.9), vec4(0.45, 0.6, 0.9, 0.8), vec4(0.35, 0.35, 0.9, 0.9), vec4(0.0, 0.25, 0.5, 0.2),
	vec4(0.5, 0.3, 0.8, 0.4), vec4(0.25, 0.6, 0.7, 0.3), vec4(0.1, 0.3, 0.9, 1.0), vec4(0.4, 0.3, 0.9, 0.5),
	vec4(0.75, 1.0, 0.9, 1.0), vec4(0.4, 0.6, 0.9, 0.7), vec4(0.5, 1.0, 0.9, 1.0), vec4(0.6, 1.0, 0.9, 1.0),
	vec4(0.4, 0.4, 0.9, 0.9), vec4(0.7, 0.5, 0.9, 0.9), vec4(0.2, 0.9, 0.9, 0.9));
// worn places: x scan (-1 none), y size (m), z from which noise on (lower = more of it), w up the slope (roofs, sheets)
const vec4 CC[19] = vec4[19](
	vec4(-1.0, 1.0, 9.0, 0.0), vec4(-1.0, 1.0, 9.0, 0.0), vec4(18.0, 2.5, 0.8, 0.0), vec4(-1.0, 1.0, 9.0, 0.0),
	vec4(-1.0, 1.0, 9.0, 0.0), vec4(-1.0, 1.0, 9.0, 1.0), vec4(-1.0, 1.0, 9.0, 0.0), vec4(19.0, 1.9, 0.86, 0.0),
	vec4(-1.0, 1.0, 9.0, 0.0), vec4(19.0, 2.2, 0.74, 1.0), vec4(-1.0, 1.0, 9.0, 0.0), vec4(-1.0, 1.0, 9.0, 0.0),
	vec4(-1.0, 1.0, 9.0, 0.0), vec4(-1.0, 1.0, 9.0, 1.0), vec4(-1.0, 1.0, 9.0, 0.0), vec4(-1.0, 1.0, 9.0, 0.0),
	vec4(-1.0, 1.0, 9.0, 0.0), vec4(-1.0, 1.0, 9.0, 0.0), vec4(-1.0, 1.0, 9.0, 0.0));
const int ROCK = 18;
const int GLASS = 19;
const int SNOW = 20;
const int ICE = 21;
const vec3 WHITE = vec3(0.6, 0.65, 0.71);
const vec3 PLASTERS[7] = vec3[7](vec3(1.0), vec3(1.14, 0.98, 0.72), vec3(0.84, 0.97, 0.82), vec3(1.12, 0.88, 0.77), vec3(0.82, 0.92, 1.03),
	vec3(0.74, 0.72, 0.7), vec3(1.16, 1.12, 1.03));
const vec3 BRICKS[4] = vec3[4](vec3(1.0), vec3(0.78, 0.76, 0.77), vec3(1.2, 1.06, 0.84), vec3(0.96, 0.82, 0.82));
const vec3 ROOFS[4] = vec3[4](vec3(1.0), vec3(0.76, 0.72, 0.7), vec3(1.08, 0.92, 0.8), vec3(0.62, 0.62, 0.66));

varying vec3 opos;
varying vec3 onrm;
varying flat vec3 place;    // where the model stands: no two houses are worn alike

//ROOM//
void vertex() {
	opos = VERTEX;
	onrm = NORMAL;
	place = MODEL_MATRIX[3].xyz;
	if (kind >= 0) {
		opos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
		onrm = mat3(MODEL_MATRIX) * (NORMAL / vec3(dot(MODEL_MATRIX[0], MODEL_MATRIX[0]), dot(MODEL_MATRIX[1], MODEL_MATRIX[1]),
				dot(MODEL_MATRIX[2], MODEL_MATRIX[2])));
		place = vec3(0.0);
	}
}

void fragment() {
//NEAR_FADE//
	vec4 base = COLOR * tint;
	int c = kind;
	bool along = false;                               // boards that lie: ships' sides and decks, packing cases
	if (kind < 0) {
		base = texture(palette, UV) * tint * COLOR;   // COLOR: the tint of a whole building in the backdrop, else white
		ivec2 cell = ivec2(UV * vec2(textureSize(palette, 0))) / 8;
		vec3 cv = texelFetch(classes, cell, 0).rgb * 255.0;
		c = int((metal > 0.5 ? cv.y : cv.x) + 0.5);
		along = abs(cv.z - 1.0) < 0.5;
	}
	vec3 n = normalize(onrm);
	float wet = char_rim.a;
	if (c == GLASS) {
		vec3 eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
		ALBEDO = room(opos, normalize(opos - eye), n, place, 0.0) * base.rgb * 6.0;
		METALLIC = 0.0;
		SPECULAR = 0.9;
		ROUGHNESS = 0.07;
	} else if (c == SNOW || c == ICE) {
		vec4 wa = texture(weather, opos.xz / 4.3 + place.xz * 0.13);
		vec4 wb = texture(weather, vec2(opos.x + opos.z, opos.y + opos.z * 0.3) / 1.7);
		vec3 nn = normalize(n + vec3(wb.r - 0.5, 0.0, wa.b - 0.5) * (c == SNOW ? 0.24 : 0.1));
		ALBEDO = c == SNOW ? base.rgb * 0.8 * (0.86 + 0.24 * wa.r) : base.rgb * mix(0.4, 0.85, wb.b);
		ROUGHNESS = c == SNOW ? 0.8 : mix(0.08, 0.34, wb.b);
		SPECULAR = c == SNOW ? 0.3 : 0.7;
		METALLIC = 0.0;
		NORMAL = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(nn, 0.0)).xyz);
	} else if (c > GLASS) {
		ALBEDO = base.rgb;
		METALLIC = metallic;
		ROUGHNESS = roughness;
		SPECULAR = specular;
	} else {
		vec4 a = CA[c];
		vec4 b = CB[c];
		vec4 w = CC[c];
		vec3 dx = dFdx(opos);
		vec3 dy = dFdy(opos);
		// the nearest axis; a second one only in a narrow seam (round things), never on roofs and sheets
		vec3 an = abs(n);
		vec3 ax = pow(an, vec3(9.0));
		if (w.w > 0.5) {
			ax = an.y > 0.95 ? vec3(0.0, 1.0, 0.0) : (an.x > an.z ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 0.0, 1.0));
		}
		ax /= ax.x + ax.y + ax.z;
		ax = max(ax - 0.06, 0.0);
		ax /= ax.x + ax.y + ax.z;
		// weathering noise: along the wall and up it, or flat on roofs and floors
		float hz = an.x > an.z ? opos.z : opos.x;
		vec2 off = place.xz * 0.137;
		vec4 ms = texture(weather, vec2(hz / 11.0, opos.y / 9.0) + off);
		vec4 mt = texture(weather, opos.xz / 13.0 + off);
		vec4 mc = mix(ms, mt, ax.y);
		vec4 mf = texture(weather, vec2(hz + opos.x * ax.y, opos.y + opos.z * ax.y) / 3.1 + off * 1.7);
		float worn = 0.0;
		if (w.x >= 0.0) {
			float d = mc.b * 0.62 + mf.b * 0.3 + mc.r * 0.18 + 0.1 * (1.0 - smoothstep(0.4, 2.2, opos.y));
			worn = smoothstep(w.z, w.z + 0.035, d);
		}
		vec3 rgb = vec3(0.0);
		vec3 pert = vec3(0.0);
		float rough = 0.0;
		vec3 own = MEAN[int(a.x)];
		vec3 tone = vec3(1.0);
		if (house > 0.5) {
			float h = hash21(place.xz * 0.173 + 3.7);
			tone = c == 2 ? PLASTERS[int(h * 6.99)] : (c == 1 || c == 12 ? BRICKS[int(h * 3.99)] : (c == 5 ? ROOFS[int(fract(h * 31.0) * 3.99)] : tone));
		}
		for (int i = 0; i < 3; i++) {
			if (ax[i] <= 0.0) continue;
			vec3 t = i == 0 ? vec3(0.0, 0.0, -sign(n.x)) : (i == 1 ? vec3(1.0, 0.0, 0.0) : vec3(sign(n.z), 0.0, 0.0));
			vec3 up = i == 1 ? vec3(0.0, 0.0, -sign(n.y)) : vec3(0.0, 1.0, 0.0);
			if (w.w > 0.5 && i != 1) up.y = 1.0 / max(length(n.xz), 0.2);   // up the slope, not up in the air
			if (along) {
				vec3 side = t;
				t = up;
				up = -side;
			}
			Scan s = lay(int(a.x), opos, dx, dy, t, up, a.y);
			if (c == ROCK) {                     // a second one, larger and shifted: a cliff shows no repeats
				Scan o = lay(int(a.x), opos + vec3(3.7, 5.3, 4.1), dx, dy, t, up, a.y * 2.6);
				float k = smoothstep(0.35, 0.65, mt.r * 0.6 + ms.b * 0.4);
				s.rgb = mix(s.rgb, o.rgb, k);
				s.n = mix(s.n, o.n, k);
				s.rough = mix(s.rough, o.rough, k);
			}
			vec3 col = mix(vec3(1.0), s.rgb, a.z) * mix(base.rgb, own, b.x) * tone;
			if (worn > 0.0) {
				Scan o = lay(int(w.x), opos, dx, dy, t, up, w.y);
				vec3 oc = mix(o.rgb * base.rgb, o.rgb, step(0.5, o.a));
				if (w.x > 18.5) {                // on dark paint rust is dark as well: bright flakes looked like leaves from afar
					float lum = dot(mix(base.rgb, own, b.x), vec3(0.25, 0.65, 0.1));
					oc = mix(vec3(dot(oc, vec3(0.33))), oc, 0.8) * mix(0.42, 1.0, smoothstep(0.03, 0.3, lum));
				}
				col = mix(col, oc, worn);
				s.n = mix(s.n, o.n, worn);
				s.rough = mix(s.rough, o.rough, worn);
			}
			rgb += col * ax[i];
			rough += s.rough * ax[i];
			vec3 bt = i == 1 ? up : normalize(cross(n, t));
			pert += (t * s.n.x + bt * s.n.y) * ax[i];
		}
		// a wash of colour, rain streaks, moss and damp at the foot of the walls
		float cw = b.y;
		float vert = 1.0 - ax.y;
		rgb *= 1.0 + (mc.r - 0.5) * 0.5 * cw;
		rgb *= 1.0 - smoothstep(0.6, 1.0, ms.g) * vert * 0.32 * cw;
		float damp = (1.0 - smoothstep(0.0, 0.5 + ms.b * 1.5, opos.y)) * vert;
		rgb = mix(rgb, rgb * vec3(0.52, 0.55, 0.42), damp * 0.7 * cw);
		// rain
		float up_ = clamp(n.y * 0.5 + 0.6, 0.0, 1.0);
		rgb *= 1.0 - wet * b.w * 0.42 * up_;
		float r = mix(roughness, rough, b.z * (metallic > 0.4 ? 0.5 : 1.0));
		r = mix(r, r * 0.35 + 0.08, wet * up_ * (1.0 - b.w * 0.35));
		vec3 nn = normalize(n + pert * a.w);
		if (!FRONT_FACING) {
			nn = -nn;
		}
		float snow = 0.0;
		if (snow_cover > 0.0) {      // it settles on what looks up, and drifts against the foot of the walls
			snow = smoothstep(0.44, 0.62, nn.y + (mc.b - 0.5) * 0.34 + (mf.b - 0.5) * 0.2);
			if (kind < 0) {
				snow = max(snow, 1.0 - smoothstep(0.02, 0.05 + ms.b * ms.b * 0.42, opos.y));
			}
			snow *= snow_cover;
			rgb = mix(rgb, WHITE * (0.84 + 0.28 * mf.r), snow);
			r = mix(r, 0.8, snow);
			nn = normalize(mix(nn, normalize(n + vec3(mf.r - 0.5, 0.0, mf.b - 0.5) * 0.3), snow));
		}
		ALBEDO = rgb;
		METALLIC = metallic * (1.0 - worn) * (c == 8 ? 0.35 : 1.0) * (1.0 - snow);
		ROUGHNESS = clamp(r, 0.05, 1.0);
		SPECULAR = specular;
		NORMAL = normalize((VIEW_MATRIX * (kind < 0 ? MODEL_MATRIX * vec4(nn, 0.0) : vec4(nn, 0.0))).xyz);
	}
}
"""

## A room behind a window (interior mapping, after van Dongen): the ray goes on behind the glass until it meets the walls,
## the floor or the ceiling of a box as wide as two windows and one storey high. Returns its colour; `lit` 1 switches the
## lamp on (the colour is light then), 0 leaves it to the daylight.
const ROOM := """
float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

vec3 room(vec3 p, vec3 d, vec3 n, vec3 where, float lit) {
	vec3 t = abs(n.x) > abs(n.z) ? vec3(0.0, 0.0, -sign(n.x)) : vec3(sign(n.z), 0.0, 0.0);
	vec3 size = vec3(4.6, 3.3, 4.2);
	vec2 q = vec2(dot(p, t) + 1.3, p.y);
	vec3 r = vec3(dot(d, t), d.y, max(-dot(d, n), 0.02));
	vec2 id = floor(q / size.xy);
	vec2 f = q - id * size.xy;
	float h1 = hash21(id + where.xz * 0.31 + n.xz * 7.0);
	float h2 = fract(h1 * 57.31);
	float h3 = fract(h1 * 191.7);
	vec2 far2 = vec2(r.x > 0.0 ? size.x - f.x : -f.x, r.y > 0.0 ? size.y - f.y : -f.y) / (abs(r.xy) + 1e-4) * sign(r.xy + 1e-6);
	float tz = size.z / r.z;
	float k = min(abs(far2.x), min(abs(far2.y), tz));
	vec3 hit = vec3(f, 0.0) + r * k;
	vec3 paper = mix(vec3(0.62, 0.48, 0.3), vec3(0.4, 0.46, 0.36), step(0.4, h1));
	paper = mix(paper, vec3(0.55, 0.3, 0.24), step(0.75, h1));
	vec3 c = paper;
	if (k == tz) {
		// the back wall: a cupboard, a picture, a door
		c *= 0.95 + 0.05 * sin(hit.x * 40.0);
		float cup = step(0.5 + h2 * 1.5, hit.x) * step(hit.x, 1.9 + h2 * 1.5) * step(hit.y, 1.5 + h3 * 0.7);
		float pic = step(abs(hit.x - 3.3), 0.35) * step(abs(hit.y - 1.9), 0.28);
		c = mix(c, vec3(0.13, 0.08, 0.045), cup);
		c = mix(c, vec3(0.3, 0.26, 0.2), pic * (1.0 - cup));
	} else if (k == abs(far2.y)) {
		c = r.y > 0.0 ? vec3(0.7, 0.66, 0.58) : vec3(0.22, 0.13, 0.07) * (0.8 + 0.2 * step(0.5, fract(hit.x * 4.0)));
	} else {
		c *= 0.8;
	}
	vec3 lamp = vec3(size.x * 0.5, size.y - 0.75, size.z * 0.45);
	vec3 ld = hit - lamp;
	if (lit > 0.5) {
		vec3 warm = mix(vec3(1.0, 0.66, 0.34), vec3(1.0, 0.78, 0.52), h3);
		c *= warm * (2.6 / (1.0 + dot(ld, ld) * 0.55) + 0.12);
		vec3 o = vec3(f, 0.0) - lamp;                                    // the lamp shade itself
		vec3 rn = normalize(r);
		float md = length(o - rn * dot(o, rn));
		c += warm * (smoothstep(0.26, 0.2, md) * 2.2 + 0.1 / (0.15 + md * md));
	} else {
		c *= 0.32 * exp(-hit.z * 0.45);
	}
	return c;
}
"""

const LIT_SHADER := """
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform sampler2D palette : source_color, filter_nearest, repeat_disable;
uniform sampler2D classes : filter_nearest, repeat_disable;
uniform bool all_rooms = false;    // the whole surface is window glass (dark windows that are switched on)
uniform vec4 glow : source_color = vec4(1.0);
uniform float energy = 1.0;
uniform float room_energy = 1.35;
global uniform float cam_near_fade;

varying vec3 opos;
varying vec3 onrm;
varying flat vec3 place;

//ROOM//
void vertex() {
	opos = VERTEX;
	onrm = NORMAL;
	place = MODEL_MATRIX[3].xyz;
}

void fragment() {
//NEAR_FADE//
	bool glass = all_rooms;
	vec3 col = glow.rgb;
	if (!all_rooms) {
		col *= texture(palette, UV).rgb;
		glass = int(texelFetch(classes, ivec2(UV * vec2(textureSize(palette, 0))) / 8, 0).b * 255.0 + 0.5) == 2;
	}
	if (glass) {
		vec3 eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
		ALBEDO = vec3(0.02);
		EMISSION = room(opos, normalize(opos - eye), normalize(onrm), place, 1.0) * room_energy;
		ROUGHNESS = 0.08;
		SPECULAR = 0.8;
	} else {
		ALBEDO = col;
		EMISSION = col * energy;
		ROUGHNESS = 0.6;
	}
}
"""

## Low quality in winter: the plain palette colours, with snow on what looks up.
const LITE := """
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;
uniform sampler2D palette : source_color, filter_nearest, repeat_disable;
uniform bool plain = false;
uniform vec4 tint : source_color = vec4(1.0);
uniform float metallic = 0.0;
uniform float roughness = 0.9;
uniform float specular = 0.5;
global uniform float cam_near_fade;
global uniform float snow_cover;
varying float up;
varying vec3 at;
void vertex() {
	up = normalize(mat3(MODEL_MATRIX) * NORMAL).y;
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
void fragment() {
//NEAR_FADE//
	vec3 c = plain ? tint.rgb * COLOR.rgb : texture(palette, UV).rgb * tint.rgb * COLOR.rgb;
	float snow = snow_cover * smoothstep(0.46, 0.6, up + sin(at.x * 2.1 + sin(at.z * 1.7) * 1.3) * 0.05);
	ALBEDO = mix(c, vec3(0.6, 0.65, 0.71), snow);
	METALLIC = metallic * (1.0 - snow);
	ROUGHNESS = mix(roughness, 0.85, snow);
	SPECULAR = specular;
}
"""

static var _shaders := {}
static var _tex := {}


## Big, closed things that never fade in front of the lens (the camera keeps out of them). Without the see-through test
## the engine draws their shadows and their depth the cheap way, and they cover most of the picture.
const SOLID := ["blast_furnace", "factory_hall", "ministry", "cell_block", "prison_gate", "prison_wall", "radio_house",
	"relay_station", "tribune", "gate", "wall", "smokestack", "guard_house", "booth", "tram", "rail_wagon", "armored_loco",
	"coal_pile", "fountain", "statue", "rail_track", "quay_railing", "rubble",
	"customs_house", "granary", "dock_shed_a", "dock_shed_b", "lighthouse", "freighter", "slip_hull", "cruiser", "far_ship",
	"dam_wall", "power_house", "penstock", "intake_tower", "valve_house", "crest_gate", "stone_bridge", "chapel", "mountain_station", "cable_station",
	"gravel_tower", "barrack_hut"]


## Gives every mesh under `inst` its scanned surfaces (once: the meshes are shared by all instances of a model).
## `prop` is the model's name, if the scene does not know its file.
static func apply(inst: Node, prop := "") -> void:
	if Settings.quality < 1:
		if Snow.cover > 0.0:
			_frost(inst)
		return
	if prop == "":
		prop = inst.scene_file_path.get_file().get_basename()
	var fades := not (prop.begins_with("bld_") or prop in SOLID)
	for mi in inst.find_children("*", "MeshInstance3D", true, false):
		var m := (mi as MeshInstance3D).mesh
		if m == null:
			continue
		for i in m.get_surface_count():
			var mat := m.surface_get_material(i) as StandardMaterial3D   # null: already converted
			if mat:
				var sm := material(mat, fades)
				if sm:
					if prop.begins_with("bld_"):
						sm.set_shader_parameter("house", 1.0)
					m.surface_set_material(i, sm)


## Low quality: snow on the plain materials of a prop.
static func _frost(inst: Node) -> void:
	for mi in inst.find_children("*", "MeshInstance3D", true, false):
		var m := (mi as MeshInstance3D).mesh
		if m == null:
			continue
		for i in m.get_surface_count():
			var src := m.surface_get_material(i) as StandardMaterial3D
			if src == null or src.emission_enabled or src.albedo_texture == null or src.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
				continue
			if not src.has_meta("frost_mat"):
				var sm := ShaderMaterial.new()
				sm.resource_name = src.resource_name
				sm.shader = _shader("lite", src.cull_mode == BaseMaterial3D.CULL_DISABLED, true)
				sm.set_shader_parameter("palette", src.albedo_texture)
				sm.set_shader_parameter("tint", src.albedo_color)
				sm.set_shader_parameter("metallic", src.metallic)
				sm.set_shader_parameter("roughness", src.roughness)
				sm.set_shader_parameter("specular", src.metallic_specular)
				src.set_meta("frost_mat", sm)
			m.surface_set_material(i, src.get_meta("frost_mat"))


static func ready() -> bool:
	return ResourceLoader.exists(DIR + "walls.webp") and ResourceLoader.exists(DIR + "walls_n.jpg")


static func _texture(n: String) -> Texture:
	if not _tex.has(n):
		var path: String = {"scans": DIR + "walls.webp", "scans_n": DIR + "walls_n.jpg", "weather": DIR + "weather.png",
				"classes": "res://assets/textures/detail_classes.png"}[n]
		_tex[n] = load(path)
	return _tex[n]


static func _shader(kind: String, both_sides: bool, fades: bool) -> Shader:
	var key := "%s_%s_%s" % [kind, both_sides, fades]
	if not _shaders.has(key):
		CameraRig.register_globals()
		CharShading._globals()
		Snow.register_globals()
		var code: String = {"solid": SHADER, "lit": LIT_SHADER, "lite": LITE}[kind]
		var means := PackedStringArray()
		for m in MEANS:
			means.append("vec3(%.4f, %.4f, %.4f)" % [m.x, m.y, m.z])
		code = code.replace("//COMMON//", COMMON).replace("//MEANS//", ", ".join(means)).replace("//ROOM//", ROOM)
		code = code.replace("//NEAR_FADE//", CameraRig.near_fade_code() if fades else "")   # posts in front of the lens fade
		var sh := Shader.new()
		sh.code = code.replace("cull_back", "cull_disabled") if both_sides else code
		_shaders[key] = sh
	return _shaders[key]


## The scanned version of an imported palette material (one per source material, cached on it), or null to leave it as it is.
static func material(src: StandardMaterial3D, fades := true) -> ShaderMaterial:
	if src.has_meta("detail_mat"):
		return src.get_meta("detail_mat")
	if not ready() or src.albedo_texture == null or src.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
		return null
	var both := src.cull_mode == BaseMaterial3D.CULL_DISABLED
	var sm := ShaderMaterial.new()
	sm.resource_name = src.resource_name
	if src.emission_enabled:
		sm.shader = _shader("lit", both, fades)
		sm.set_shader_parameter("energy", src.emission_energy_multiplier)
	else:
		sm.shader = _shader("solid", both, fades)
		_set_scans(sm)
		sm.set_shader_parameter("tint", src.albedo_color)
		sm.set_shader_parameter("metallic", src.metallic)
		sm.set_shader_parameter("roughness", src.roughness)
		sm.set_shader_parameter("specular", src.metallic_specular)
		sm.set_shader_parameter("metal", 1.0 if src.metallic > 0.4 else 0.0)
	sm.set_shader_parameter("palette", src.albedo_texture)
	sm.set_shader_parameter("classes", _texture("classes"))
	src.set_meta("detail_mat", sm)
	return sm


static func _set_scans(sm: ShaderMaterial) -> void:
	sm.set_shader_parameter("scans", _texture("scans"))
	sm.set_shader_parameter("scans_n", _texture("scans_n"))
	sm.set_shader_parameter("weather", _texture("weather"))


## One kind of surface (a name of CLASSES) for anything that is not one of the props: quay walls, bridges, kerbs, rubble.
## Laid in world space; the vertex (or MultiMesh) colours times `tint` give its colour.
static func plain(what: String, tint := Color.WHITE) -> Material:
	if Settings.quality < 1 and Snow.cover > 0.0:
		var lite := ShaderMaterial.new()
		lite.shader = _shader("lite", false, false)
		lite.set_shader_parameter("plain", true)
		lite.set_shader_parameter("tint", tint)
		return lite
	if Settings.quality < 1 or not ready():
		var flat := StandardMaterial3D.new()
		flat.albedo_color = tint
		flat.vertex_color_use_as_albedo = true
		flat.roughness = 0.9
		return flat
	var sm := ShaderMaterial.new()
	sm.shader = _shader("solid", false, false)
	_set_scans(sm)
	sm.set_shader_parameter("kind", CLASSES.find(what))
	sm.set_shader_parameter("tint", tint)
	return sm


## Window glass with the light on behind it, for the dark windows of a liberated house.
static func lit_material(strength: float) -> ShaderMaterial:
	var sm := ShaderMaterial.new()
	sm.shader = _shader("lit", false, false)
	sm.set_shader_parameter("all_rooms", true)
	sm.set_shader_parameter("room_energy", strength)
	return sm
