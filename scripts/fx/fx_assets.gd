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
##   flame        2x2 atlas of flame tongues licking upwards, coloured by heat (FLAME_SHADER), additive
##   fireball     billowing puffs, additive, thin where the hero stands behind them (BLAST_SHADER)     blast_flash   its flash
##   smoke        swirling smoke lit by the scene (SMOKE_SHADER), alpha   smoke_far   the same, fades out further
##                from the lens
##   smoke_thick  the same for the thrown smoke screen and tear gas (as thick at every Settings.fog)
##   chip         2x2 atlas of debris chips            scorch        blackened ground, flat
##   droplet      small soft dot, alpha (rain splashes)
##   trail        weapon trail ribbon (vertex colour + UV), additive
##   trail_blood  the same ribbon turning into a dark red smear (its `blood` 0..1; one per trail: Gore)
##   blood_drop   velocity-aligned droplet of blood (round head, thin tail), alpha  (Gore sets its `tint`)
##   blood_mist   the smoke puffs as a fine red mist, alpha     blood_blob   soft round blob, alpha
##   water        a ribbon of water (Water.Jet, Water.Geyser), lit     water_drop   a drop in flight, lit
##   shot_line    the way of a bullet that hangs in the air (Fx.shot_line), and a wire; feather   a feather floating down
##   owl_eyes     the sign over somebody the Owl has marked        brass         an empty cartridge
##   mist         spray hanging in the air: the smoke puffs, white     puddle       wet ground, flat
##   spray        water thrown up out of the harbour                   foam         white water on it, flat (Water.foam)
## Unshaded alpha-blended materials are listed in `tinted`: Fx dims them at night so they do not glow (the smoke
## shader is lit by the scene, so it darkens at night by itself).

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
## (Every pow() in these shaders keeps its base at 0 or above: at the very tip UV can come out a hair past 1, the power of
## a negative number is no number at all, and the glow turns that one pixel into a white ball for a frame.)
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
	float shape = smoothstep(0.0, head, along) * pow(max(1.0 - along, 0.0), 1.4) * across * across;
	ALBEDO = COLOR.rgb * energy;
	ALPHA = clamp(COLOR.a * shape * 1.6, 0.0, 1.0);
}
"

## Particle billboards for the custom shaders below: face the camera, turn by the particle's angle, keep its
## scale (what BaseMaterial3D's BILLBOARD_PARTICLES does).
const PARTICLE_BILLBOARD := "
	mat4 bw = mat4(normalize(INV_VIEW_MATRIX[0]), normalize(INV_VIEW_MATRIX[1]), normalize(INV_VIEW_MATRIX[2]),
			MODEL_MATRIX[3]);
	float pa = INSTANCE_CUSTOM.x;
	bw = bw * mat4(vec4(cos(pa), -sin(pa), 0.0, 0.0), vec4(sin(pa), cos(pa), 0.0, 0.0), vec4(0.0, 0.0, 1.0, 0.0),
			vec4(0.0, 0.0, 0.0, 1.0));
	MODELVIEW_MATRIX = VIEW_MATRIX * bw * mat4(vec4(length(MODEL_MATRIX[0].xyz), 0.0, 0.0, 0.0),
			vec4(0.0, length(MODEL_MATRIX[1].xyz), 0.0, 0.0), vec4(0.0, 0.0, length(MODEL_MATRIX[2].xyz), 0.0),
			vec4(0.0, 0.0, 0.0, 1.0));
	MODELVIEW_NORMAL_MATRIX = mat3(MODELVIEW_MATRIX);
	age = INSTANCE_CUSTOM.y;
	cell = mod(floor(INSTANCE_CUSTOM.z * 4.0) + float(INSTANCE_ID), 4.0);
	seed = vec2(fract(float(INSTANCE_ID) * 0.6180339), fract(float(INSTANCE_ID) * 0.3819660)) * 17.0;
"

## How far away the scene is at this pixel (metres), from the depth picture's value there. The Compatibility renderer keeps
## its depth on another scale than the two others. Put into every shader that asks for it (with_depth).
const DEPTH_GLSL := "
float fx_scene_z(float d, vec2 uv, mat4 inv_proj) {
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	d = d * 2.0 - 1.0;
#endif
	vec4 v = inv_proj * vec4(uv * 2.0 - 1.0, d, 1.0);
	return -v.z / v.w;
}
"

const NOISE_GLSL := "
float fx_hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float fx_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(fx_hash(i), fx_hash(i + vec2(1.0, 0.0)), f.x), mix(fx_hash(i + vec2(0.0, 1.0)),
			fx_hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
float fx_fbm(vec2 p) { return fx_noise(p) * 0.55 + fx_noise(p * 2.07 + 3.7) * 0.3 + fx_noise(p * 4.31 + 7.1) * 0.15; }
"

## Smoke that takes the scene's light: each puff is shaded as a rounded, fluffy volume (the sun, the fires
## and the lamps light one side; light from behind shines through its thin edges), turns slowly as it rises,
## and is torn by drifting noise so it breaks up into wisps as it ages instead of fading as a ball. Soft where
## it meets walls and the ground, gone right in front of the lens.
const SMOKE_SHADER := "
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_lambert_wrap, specular_disabled;
uniform sampler2D puff : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D depth_tex : hint_depth_texture, filter_linear;
uniform float fade_near = 0.4;
uniform float fade_far = 3.0;
uniform float soft = 0.9;
uniform float density = 1.0;
uniform float swirl = 1.0;
uniform float feather = 0.0;        // 1: the puffs melt into each other (a plume seen from afar), 0: billows
// Smoke may hide people from each other, but never the hero from the player: between the play camera and the hero
// it is nearly see-through (clear_view: how much of it is taken away), beside them it thickens, behind them it is whole.
uniform float clear_view = 0.9;
uniform float carpet = 0.0;         // ... but this share of it stays on the ground, to show how far a cloud reaches
global uniform vec3 hero_at;
global uniform float cam_near_fade;  // 1: seen through the play camera
varying flat float hero_z;           // how far away the hero is along the view
varying float age;
varying float cell;
varying vec2 seed;
%s
void vertex() {
%s
	hero_z = hero_at.y > -500.0 ? -(VIEW_MATRIX * vec4(hero_at + vec3(0.0, 1.0, 0.0), 1.0)).z : -1000.0;
}

void fragment() {
	vec2 c = UV - 0.5;
	float spin = age * 1.6 * swirl * (seed.x > 8.5 ? 1.0 : -1.0);
	c = mat2(vec2(cos(spin), sin(spin)), vec2(-sin(spin), cos(spin))) * c;
	vec2 drift = vec2(age * 1.3, -age * 2.2) * swirl;
	vec2 n = vec2(fx_fbm(c * 3.2 + seed + drift), fx_fbm(c * 3.2 + seed.yx * 1.7 - drift.yx)) - 0.5;
	vec2 suv = clamp(c * (1.0 - 0.12 * age) + 0.5 + n * 0.26 * swirl, 0.0, 1.0);
	vec4 t = texture(puff, (suv + vec2(mod(cell, 2.0), floor(cell / 2.0))) * 0.5);
	float wisp = fx_fbm(c * 5.5 + seed * 1.3 + drift * 0.7);
	float erode = 0.3 * age * age;
	float dens = smoothstep(erode, erode + 0.75, t.a * (0.6 + 0.8 * wisp));
	dens *= mix(1.0, smoothstep(0.5, 0.05, length(UV - 0.5)), feather);
	float scene_z = fx_scene_z(texture(depth_tex, SCREEN_UV).r, SCREEN_UV, INV_PROJECTION_MATRIX);
	float z = -VERTEX.z;
	float soft_k = clamp((scene_z - z) / soft, 0.0, 1.0);
	float near_k = smoothstep(fade_near, fade_far, z);
	float before = 1.0 - smoothstep(hero_z - 1.5, hero_z + 3.0, z);
	before *= 1.0 - carpet * (1.0 - smoothstep(0.25, 1.3, (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).y));
	ALPHA = clamp(dens * COLOR.a * density * soft_k * near_k * (1.0 - clear_view * cam_near_fade * before), 0.0, 1.0);
	// a fluffy rounded volume: the normal bulges out at the middle and is ruffled by the same noise
	NORMAL = normalize(vec3((c.x + n.x * 0.6) * 1.8, -(c.y + n.y * 0.6) * 1.8, 0.55));
	// young puffs right above a fire are lit hard by it: keep them from reading as bright clumps
	ALBEDO = COLOR.rgb * mix(0.72, 1.05, t.r) * mix(0.85, 1.05, wisp) * mix(0.75, 1.0, smoothstep(0.0, 0.3, age));
	BACKLIGHT = COLOR.rgb * 0.4 * (1.0 - dens * 0.6);
	ROUGHNESS = 1.0;
}
"

## The fire and the flash of a blast. Like the smoke it never hides the hero from the player, but only where they are on the
## screen: they stand out against it, and beside them it burns whole.
const BLAST_SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled;
uniform sampler2D puff : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D depth_tex : hint_depth_texture, filter_linear;
uniform float soft = 1.1;           // no hard line where the fire meets the ground
uniform float cells = 1.0;          // 2: the texture holds 2 x 2 different puffs
uniform float clear_view = 0.9;
global uniform vec3 hero_at;
global uniform float cam_near_fade;  // 1: seen through the play camera
varying flat vec3 hero_v;            // the hero's chest as the camera sees it
varying float age;
varying float cell;
varying vec2 seed;

void vertex() {
%s
	hero_v = hero_at.y > -500.0 ? (VIEW_MATRIX * vec4(hero_at + vec3(0.0, 1.0, 0.0), 1.0)).xyz : vec3(0.0, 0.0, 1000.0);
}

void fragment() {
	vec4 t = texture(puff, cells > 1.5 ? (UV + vec2(mod(cell, 2.0), floor(cell / 2.0))) * 0.5 : UV);
	float z = max(-VERTEX.z, 0.05);
	float hz = -hero_v.z;
	float before = 1.0 - smoothstep(hz - 0.5, hz + 2.5, z);
	vec2 beside = (VERTEX.xy / z - hero_v.xy / max(hz, 0.05)) * hz;      // metres, at the hero's distance
	float over = 1.0 - smoothstep(0.7, 2.6, length(beside * vec2(1.0, 0.72)));
	float scene_z = fx_scene_z(texture(depth_tex, SCREEN_UV).r, SCREEN_UV, INV_PROJECTION_MATRIX);
	float soft_k = clamp((scene_z - z) / soft, 0.0, 1.0);
	ALBEDO = COLOR.rgb * t.rgb;
	ALPHA = clamp(COLOR.a * t.a * soft_k * (1.0 - clear_view * cam_near_fade * before * over), 0.0, 1.0);
}
"

## Flames: the tongue shapes of the flame atlas, bent sideways and torn at the top by noise that rises through
## them, coloured by heat - a white-hot core, yellow, orange, deep red at the cooling edges. Additive.
const FLAME_SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled;
uniform sampler2D flame_tex : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D depth_tex : hint_depth_texture, filter_linear;
uniform float energy = 1.3;
uniform float heat_shift = 0.0;
varying float age;
varying float cell;
varying vec2 seed;
%s
void vertex() {
%s
}

void fragment() {
	vec2 uv = UV;
	float up = 1.0 - uv.y;
	vec2 q = vec2(uv.x * 2.2, uv.y * 1.6 + TIME * 2.4) + seed;
	float n1 = fx_fbm(q * 1.8);
	float n2 = fx_fbm(q * 3.6 + 5.0);
	vec2 duv = uv + vec2((n1 - 0.5) * 0.3 * up, (n2 - 0.5) * 0.16 * up);
	vec4 f = texture(flame_tex, (clamp(duv, 0.0, 1.0) + vec2(mod(cell, 2.0), floor(cell / 2.0))) * 0.5);
	float heat = f.a * (0.55 + 0.55 * n2);
	heat -= up * up * 0.5 * (1.0 - n1) + age * 0.4 * up;
	heat = clamp(heat + heat_shift, 0.0, 1.0);
	vec3 col = mix(vec3(0.4, 0.04, 0.01), vec3(0.95, 0.26, 0.03), smoothstep(0.04, 0.4, heat));
	col = mix(col, vec3(1.0, 0.6, 0.14), smoothstep(0.4, 0.75, heat));
	col = mix(col, vec3(1.0, 0.9, 0.7), smoothstep(0.85, 1.0, heat));
	float lum = max(max(COLOR.r, COLOR.g), COLOR.b);
	float scene_z = fx_scene_z(texture(depth_tex, SCREEN_UV).r, SCREEN_UV, INV_PROJECTION_MATRIX);
	float soft_k = clamp((scene_z + VERTEX.z) / 0.35, 0.0, 1.0);
	ALBEDO = mix(COLOR.rgb, col * lum, 0.8) * energy;
	ALPHA = clamp(smoothstep(0.02, 0.3, heat) * COLOR.a * soft_k * 0.85, 0.0, 1.0);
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
	float body = pow(max(v, 0.0), 1.5) * 0.55;
	float edge = smoothstep(0.72, 0.95, v) * (1.0 - smoothstep(0.975, 1.0, v));
	float core = edge * (1.0 - age) * (1.0 - UV2.x);        // white-hot, unless the ribbon keeps its own colour (WeaponTrail.pure)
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
	float body = pow(max(v, 0.0), 1.5) * 0.55;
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
	float ball = (along - 0.2) / 0.2;
	float head = sqrt(max(0.0, 1.0 - ball * ball));
	float tail = along > 0.2 ? 0.75 * pow(max(1.0 - (along - 0.2) / 0.8, 0.0), 1.6) : 0.0;
	float prof = max(head, tail);
	float m = smoothstep(prof, prof - 0.25, across) * step(0.0, prof - 0.01);
	float glint = smoothstep(0.5, 0.0, length(vec2(UV.x * 2.0 - 1.35, (along - 0.13) * 3.0)));
	ALBEDO = (COLOR.rgb + vec3(0.2, 0.07, 0.065) * glint) * tint;
	ALPHA = clamp(COLOR.a * m, 0.0, 1.0);
}
"

## Water in one piece: a ribbon that follows a jet or a geyser. UV.x is how many metres of water have passed (so its
## strands travel with it), UV.y runs across it. COLOR.r: how far it has broken up (0 a glassy rope, 1 spray), a: how much
## of it there is. The mesh's NORMAL is the ribbon's own sideways direction. Lit by the scene as a round body of water with
## a rippled skin; nearly gone between the play camera and the hero.
const WATER_SHADER := "
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_lambert_wrap, specular_schlick_ggx;
uniform sampler2D depth_tex : hint_depth_texture, filter_linear;
uniform float soft = 0.35;
global uniform vec3 hero_at;
global uniform float cam_near_fade;
varying vec3 v_side;
varying flat float hero_z;
%s
void vertex() {
	v_side = (VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz;
	hero_z = hero_at.y > -500.0 ? -(VIEW_MATRIX * vec4(hero_at + vec3(0.0, 1.0, 0.0), 1.0)).z : -1000.0;
}

void fragment() {
	float v = UV.y * 2.0 - 1.0;
	float brk = COLOR.r;
	vec2 q = vec2(UV.x, v);
	float n1 = fx_noise(q * vec2(1.3, 2.3));
	float n2 = fx_noise(q * vec2(4.2, 6.0) + 5.3);
	float n3 = fx_noise(q * vec2(9.0, 17.0) + 11.7);
	float n = n1 * 0.45 + n2 * 0.33 + n3 * 0.22;
	float out_k = abs(v) + (n - 0.5) * mix(0.45, 1.5, brk);
	float body = 1.0 - smoothstep(mix(0.62, 0.15, brk), mix(0.95, 0.9, brk), out_k);
	// it tears into strands and drops the further it gets
	float tear = smoothstep(brk * 0.62 - 0.12, brk * 0.62 + 0.2, n + 0.12 * (1.0 - abs(v)));
	float foam = clamp((n2 * 0.6 + n3 * 0.7 - 0.42) * 2.2 + (1.0 - abs(v)) * 0.35, 0.0, 1.0);
	float scene_z = fx_scene_z(texture(depth_tex, SCREEN_UV).r, SCREEN_UV, INV_PROJECTION_MATRIX);
	float z = -VERTEX.z;
	float soft_k = clamp((scene_z - z) / soft, 0.0, 1.0);
	float before = (1.0 - smoothstep(hero_z - 1.4, hero_z - 0.1, z)) * cam_near_fade;
	ALPHA = clamp(body * mix(1.0, tear, smoothstep(0.05, 0.4, brk)) * mix(0.72, 1.0, foam) * COLOR.a, 0.0, 1.0)
			* soft_k * smoothstep(0.3, 1.6, z) * (1.0 - 0.9 * before);
	ALBEDO = mix(vec3(0.36, 0.47, 0.54), vec3(0.93, 0.96, 0.98), foam);
	vec3 side = normalize(v_side);
	vec3 up = normalize(cross(VIEW, side));
	NORMAL = normalize(VIEW * sqrt(max(1.0 - v * v * 0.8, 0.05)) + side * (v * 0.85 + (n2 - 0.5) * 1.3) + up * (n3 - 0.5) * 1.1);
	BACKLIGHT = vec3(0.42, 0.47, 0.5);
	ROUGHNESS = 0.24;
	SPECULAR = 0.55;
}
"

## A drop of water in flight, stretched along its velocity (particle_flag_align_y), lit from all sides.
const WATER_DROP_SHADER := "
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, skip_vertex_transform, diffuse_lambert_wrap, specular_disabled,
		shadows_disabled;
uniform float age_shrink = 0.3;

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
	NORMAL = vec3(0.0, 0.3, 0.954);
}

void fragment() {
	float across = abs(UV.x * 2.0 - 1.0);
	float along = UV.y;
	float ball = (along - 0.2) / 0.2;
	float head = sqrt(max(0.0, 1.0 - ball * ball));
	float tail = along > 0.2 ? pow(max(1.0 - (along - 0.2) / 0.8, 0.0), 1.3) : 0.0;
	float prof = max(head, tail);
	float m = smoothstep(prof, prof - 0.4, across) * step(0.0, prof - 0.01);
	float glint = smoothstep(0.55, 0.0, length(vec2(UV.x * 2.0 - 1.3, (along - 0.16) * 3.0)));
	ALBEDO = COLOR.rgb * mix(0.8, 1.15, glint);
	BACKLIGHT = COLOR.rgb * 0.7;
	ALPHA = clamp(COLOR.a * m, 0.0, 1.0) * smoothstep(0.25, 1.2, -VERTEX.z);
}
"

## Wet ground: a dark, glossy film with a ragged edge that dries from the outside in (`wet`, per puddle).
const PUDDLE_SHADER := "
shader_type spatial;
render_mode blend_mix, depth_draw_never, shadows_disabled;
instance uniform float wet = 1.0;
instance uniform float shape = 0.0;
%s
varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float r = length(UV - 0.5) * 2.0;
	float n = fx_fbm(wpos.xz * 1.7 + shape) - 0.5;
	float fine = fx_noise(wpos.xz * 9.0 + shape) - 0.5;
	float edge = mix(0.1, 0.82, wet);
	float a = 1.0 - smoothstep(edge - 0.22, edge + 0.06, r + n * 0.75 + fine * 0.12);
	ALBEDO = vec3(0.014, 0.017, 0.02);
	ALPHA = a * 0.62 * smoothstep(0.0, 0.25, wet);
	ROUGHNESS = 0.07 + 0.2 * (1.0 - wet);
	SPECULAR = 0.6;
}
"

## Spray thrown up out of the harbour: the smoke shader made of drops - speckled, and white from every side, because each
## drop passes the sunlight on.
static func _spray_code() -> String:
	return SMOKE_SHADER \
		.replace("	dens *= mix(1.0, smoothstep(0.5, 0.05, length(UV - 0.5)), feather);", \
			"	dens *= mix(1.0, smoothstep(0.5, 0.05, length(UV - 0.5)), feather);\n" \
			+ "	float drops = fx_noise(c * 34.0 + seed * 3.0) * 0.6 + fx_noise(c * 71.0 - seed) * 0.4;\n" \
			+ "	dens *= smoothstep(0.62 - 0.5 * dens, 0.86 - 0.36 * dens, drops + 0.16);") \
		.replace("	ALBEDO = COLOR.rgb * mix(0.72, 1.05, t.r) * mix(0.85, 1.05, wisp) * mix(0.75, 1.0, smoothstep(0.0, 0.3, age));", \
			"	NORMAL = normalize(mix(NORMAL, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz, 0.5));\n" \
			+ "	ALBEDO = COLOR.rgb * mix(0.5, 0.86, wisp);") \
		.replace("	BACKLIGHT = COLOR.rgb * 0.4 * (1.0 - dens * 0.6);", "	BACKLIGHT = COLOR.rgb * 0.3;")


## White water on the harbour: solid when something has just gone in, then it spreads and tears into lace until only
## threads are left (`age` 0..1, per patch).
const FOAM_SHADER := "
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, diffuse_burley;
instance uniform float age = 0.0;
instance uniform float shape = 0.0;
%s
varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float r = length(UV - 0.5) * 2.0;
	float rags = fx_fbm(wpos.xz * 0.6 + shape) - 0.5;
	float cells = fx_fbm(wpos.xz * 1.5 - shape + rags * 1.6);
	float fine = fx_noise(wpos.xz * 7.0 + shape);
	float front = mix(0.34, 0.86, 1.0 - pow(1.0 - age, 2.4));
	float d = r + rags * 0.7 + (fine - 0.5) * 0.08;
	float body = 1.0 - smoothstep(front - 0.3, front, d);
	float rim = smoothstep(front - 0.4, front - 0.1, d);
	float line = abs(cells - 0.5) * 2.0 + (fine - 0.5) * 0.12;              // 0 on the threads between the holes
	float wide = mix(0.62, 0.02, pow(age, 0.42)) + rim * 0.12 * (1.0 - age);
	float a = body * (1.0 - smoothstep(wide * 0.3, wide + 0.05, line + fine * 0.22));
	ALBEDO = vec3(0.8, 0.86, 0.88);
	ROUGHNESS = 0.85;
	SPECULAR = 0.2;
	ALPHA = a * 0.85 * (1.0 - smoothstep(0.55, 1.0, age));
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

## The way of a bullet (Fx.shot_line): a ribbon from one end of the mesh's Y axis to the other that faces the camera and is
## never thinner than a pixel or so. The bullet runs ahead (front), the line hangs in the air behind it, curls and falls
## apart (age). steady: a wire instead - it stays, and now and then a glint runs along it.
const SHOT_LINE_SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, skip_vertex_transform, fog_disabled, shadows_disabled;
uniform vec3 tint = vec3(1.0, 0.66, 0.26);
uniform float energy = 2.2;
uniform float age = 0.0;
uniform float front = 1.0;
uniform float metres = 10.0;
uniform float steady = 0.0;
varying float along;
%s
void vertex() {
	vec3 axis = MODEL_MATRIX[1].xyz;
	vec3 at = MODEL_MATRIX[3].xyz + axis * VERTEX.y;
	vec3 view = INV_VIEW_MATRIX[3].xyz - at;
	vec3 side = cross(normalize(axis), view);
	side /= max(length(side), 0.0001);
	float w = max(length(MODEL_MATRIX[0].xyz), length(view) * 0.0042) * (1.0 + 1.6 * age);
	at += side * VERTEX.x * w;
	along = VERTEX.y + 0.5;
	VERTEX = (VIEW_MATRIX * vec4(at, 1.0)).xyz;
}

void fragment() {
	float m = along * metres;
	float n = fx_fbm(vec2(m * 1.3, age * 2.0 + 3.0));
	float curl = (fx_noise(vec2(m * 0.9 + 9.0, age * 1.5)) - 0.5) * 1.5 * age * (1.0 - steady);
	float a = abs(UV.x * 2.0 - 1.0 + curl);
	float core = smoothstep(0.34, 0.05, a);
	float glow = pow(max(0.0, 1.0 - a), 2.2);
	float torn = mix(smoothstep(age * 1.15 - 0.3, age * 1.15 + 0.12, n + 0.12), 1.0, steady);
	float ahead = (front - along) * metres;
	float bullet = exp(-abs(ahead) * 0.8) * step(front, 0.999);
	float glint = steady * exp(-abs(fract(along - TIME * 0.45) - 0.5) * 34.0);
	float fade = mix(pow(max(1.0 - age, 0.0), 1.6), 0.55, steady) + glint;
	float lit = step(0.0, ahead) * fade * torn;
	ALBEDO = mix(tint, vec3(1.0, 0.94, 0.82), core * (1.0 - 0.8 * age) * (1.0 - 0.6 * steady)) * energy * (1.0 + 2.0 * bullet);
	ALPHA = clamp((core * 0.9 + glow * 0.4) * (lit + bullet), 0.0, 1.0);
}
"

## A feather on its way down (Fx.feathers): a quad per particle that turns and rocks from side to side, cut and barred like
## an owl's feather, lit by the scene.
const FEATHER_SHADER := "
shader_type spatial;
render_mode cull_disabled, specular_disabled, diffuse_lambert_wrap;
varying float seed;
void vertex() {
	float id = float(INSTANCE_ID);
	seed = fract(id * 0.6180339 + 0.21);
	float s2 = fract(id * 0.3819660 + 0.57);
	float t = INSTANCE_CUSTOM.y * 2.2;
	float a = 6.2832 * s2 + t * mix(-1.8, 1.8, seed);
	float b = 1.1 * sin(t * mix(2.6, 4.2, s2) + 6.2832 * seed) + 0.5;
	mat3 turn = mat3(vec3(cos(a), 0.0, -sin(a)), vec3(0.0, 1.0, 0.0), vec3(sin(a), 0.0, cos(a)));
	mat3 rock = mat3(vec3(1.0, 0.0, 0.0), vec3(0.0, cos(b), sin(b)), vec3(0.0, -sin(b), cos(b)));
	VERTEX.z += 0.9 * VERTEX.y * VERTEX.y;
	VERTEX = turn * (rock * VERTEX);
	NORMAL = turn * (rock * NORMAL);
}

void fragment() {
	vec2 q = vec2(UV.x * 2.0 - 1.0, 1.0 - UV.y);
	float blade = smoothstep(0.10, 0.42, q.y) * sqrt(max(0.0, 1.0 - pow(max(q.y, 0.0), 5.0))) * 0.92;
	float quill = step(abs(q.x), 0.09) * step(q.y, 0.92);
	if (abs(q.x) > blade && quill < 0.5) { discard; }
	float bars = smoothstep(-0.25, 0.25, sin((q.y + abs(q.x) * 0.16) * 22.0 + seed * 6.0));
	vec3 c = mix(vec3(0.20, 0.145, 0.095), vec3(0.50, 0.405, 0.285), bars) * mix(0.8, 1.2, seed);
	ALBEDO = mix(c, vec3(0.62, 0.55, 0.44), quill * 0.7) * COLOR.rgb;
	BACKLIGHT = c * 0.5;
	ROUGHNESS = 1.0;
	if (COLOR.a < fract(seed * 7.0 + q.y * 3.7 + q.x * 1.9) * 0.98 + 0.01) { discard; }
}
"

## The light on the ground under a tripwire: a soft amber strip that breathes, with hatching along it.
const TRIP_STRIP_SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, fog_disabled, shadows_disabled;
void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float ends = smoothstep(1.0, 0.86, abs(q.y));
	float soft = pow(max(0.0, 1.0 - abs(q.x)), 1.6);
	vec3 at = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float hatch = 0.55 + 0.45 * smoothstep(-0.2, 0.2, sin((at.x + at.z + (at.x - at.z) * 0.4) * 17.0));
	float beat = 0.8 + 0.2 * sin(TIME * 3.4);
	ALBEDO = vec3(1.0, 0.42, 0.13) * 1.15;
	ALPHA = clamp(soft * ends * hatch * beat * 0.5, 0.0, 1.0);
}
"

## The sign over somebody the Owl has marked: two round owl's eyes under a frown, in amber. shut: how far they are closed.
const OWL_EYES_SHADER := "
shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, depth_test_disabled, fog_disabled, shadows_disabled;
uniform vec3 tint = vec3(1.0, 0.62, 0.16);
uniform float shut = 0.0;
uniform float strength = 1.0;
uniform float left = 1.0;            // how much of its time is left (the brow burns down)
void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
	float d = length((MODELVIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz);
	VERTEX *= length(MODEL_MATRIX[0].xyz) * max(1.0, d / 11.0);        // no smaller on the screen than 11 m away
}

void fragment() {
	vec2 q = (UV * 2.0 - 1.0) * vec2(1.0, -0.62);
	float px = fwidth(q.x) * 1.4;
	vec2 e = vec2(abs(q.x) - 0.42, q.y + 0.08);
	e.y /= max(1.0 - shut, 0.06);
	float r = length(e);
	// the lid comes down from the outside: an owl that means it
	float lid = smoothstep(-px, px, 0.20 - 0.30 * (0.42 - abs(q.x)) - (q.y + 0.08) - 0.05);
	float disc = smoothstep(0.31 + px, 0.31 - px, r);
	float iris = smoothstep(0.255 + px, 0.255 - px, r);
	float pupil = smoothstep(0.115 + px, 0.115 - px, r);
	float light = smoothstep(0.045 + px, 0.045 - px, length(e - vec2(0.05, 0.07)));
	float brow_y = q.y - (0.17 + 0.46 * (abs(q.x) - 0.10));
	float brow = smoothstep(0.052 + px, 0.052 - px, abs(brow_y)) * step(abs(q.x), 0.93) * step(0.06, abs(q.x));
	float beak = smoothstep(px, -px, abs(q.x) - 0.075 * clamp((q.y + 0.46) / 0.26, 0.0, 1.0)) * step(q.y, -0.20) * step(-0.46, q.y);
	float burnt = step(left, abs(q.x) / 0.93);
	vec3 col = vec3(0.03, 0.022, 0.018);
	col = mix(col, tint * mix(1.7, 1.05, smoothstep(0.08, 0.26, r)), iris);
	col = mix(col, vec3(0.012), pupil);
	col = mix(col, vec3(1.0, 0.97, 0.9) * 1.4, light * iris);
	float a = disc * lid;
	col = mix(col, mix(tint * 1.5, vec3(0.2, 0.13, 0.08), burnt), brow);
	a = max(a, brow);
	col = mix(col, tint * 1.2, beak);
	a = max(a, beak);
	// a dark edge round it all, so that it reads against a bright sky too
	float halo = max(smoothstep(0.40, 0.29, r) * lid, smoothstep(0.12, 0.04, abs(brow_y)) * step(abs(q.x), 0.98) * step(0.02, abs(q.x)));
	ALBEDO = mix(vec3(0.0), col, clamp(a, 0.0, 1.0));
	ALPHA = clamp(max(a, halo * 0.5) * strength, 0.0, 1.0);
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
	float scene_z = fx_scene_z(texture(depth_tex, SCREEN_UV).r, SCREEN_UV, INV_PROJECTION_MATRIX);
	float frag_z = -VERTEX.z;
	float soft = clamp((scene_z - frag_z) / soft_m, 0.0, 1.0);
	float near = smoothstep(1.0, 9.0, frag_z);
	ALBEDO = color.rgb;
	ALPHA = clamp(color.a * shape * fall * d * phase * soft * near * 3.0, 0.0, 1.0);
}
"

## Smoke material -> [how thick, how much is gone in front of the hero], each for Settings.fog = off, light, full.
const SMOKE := {
	"smoke": [[0.45, 0.65, 1.0], [0.92, 0.88, 0.6]],
	"smoke_thick": [[1.0, 1.0, 1.0], [0.96, 0.94, 0.8]],
	"smoke_far": [[0.5, 0.8, 1.25], [0.92, 0.88, 0.6]],
	"mist": [[0.5, 0.75, 1.0], [0.96, 0.94, 0.9]],
}

static var tinted: Array[BaseMaterial3D] = []
static var _mats := {}
static var _meshes := {}
static var _shaders := {}


static func tex(tex_name: String) -> Texture2D:
	return TEX[tex_name]


static func shader(shader_name: String) -> Shader:
	if not _shaders.has(shader_name):
		Plants.register_globals()       # hero_at
		CameraRig.register_globals()    # cam_near_fade
		var s := Shader.new()
		s.code = with_depth({"streak": STREAK_SHADER, "trail": TRAIL_SHADER, "ghost": GHOST_SHADER,
			"beam": BEAM_SHADER, "trail_blood": TRAIL_BLOOD_SHADER, "blood_drop": BLOOD_DROP_SHADER,
			"shot_line": SHOT_LINE_SHADER % NOISE_GLSL, "feather": FEATHER_SHADER, "trip_strip": TRIP_STRIP_SHADER, "owl_eyes": OWL_EYES_SHADER,
			"water": WATER_SHADER % NOISE_GLSL, "water_drop": WATER_DROP_SHADER, "puddle": PUDDLE_SHADER % NOISE_GLSL, "foam": FOAM_SHADER % NOISE_GLSL,
			"smoke": SMOKE_SHADER % [NOISE_GLSL, PARTICLE_BILLBOARD], "spray": _spray_code() % [NOISE_GLSL, PARTICLE_BILLBOARD],
			"flame": FLAME_SHADER % [NOISE_GLSL, PARTICLE_BILLBOARD], "blast": BLAST_SHADER % PARTICLE_BILLBOARD}[shader_name])
		_shaders[shader_name] = s
	return _shaders[shader_name]


## A shader's code with fx_scene_z() in it, if it uses that.
static func with_depth(code: String) -> String:
	return code.replace("\nvoid fragment()", DEPTH_GLSL + "\nvoid fragment()") if "fx_scene_z(" in code else code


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
		"shot_line":     # one per line (its own age): not cached
			return _shader_mat("shot_line", {})
		"owl_eyes":      # one per mark
			return _shader_mat("owl_eyes", {})
		"feather":
			m = _shader_mat("feather", {})
		"trip_strip":
			m = _shader_mat("trip_strip", {})
		"brass":
			m = StandardMaterial3D.new()
			(m as StandardMaterial3D).albedo_color = Color(0.86, 0.62, 0.24)
			(m as StandardMaterial3D).metallic = 0.85
			(m as StandardMaterial3D).roughness = 0.32
			(m as StandardMaterial3D).emission_enabled = true
			(m as StandardMaterial3D).emission = Color(0.32, 0.2, 0.06)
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
			m = _shader_mat("flame", {"flame_tex": TEX["flame"], "energy": 0.95})
		"fireball":
			m = _shader_mat("blast", {"puff": TEX["smoke"], "cells": 2.0})
		"blast_flash":
			m = _shader_mat("blast", {"puff": TEX["glow"]})
		"smoke":
			m = _shader_mat("smoke", {"puff": TEX["smoke"], "fade_near": 0.4, "fade_far": 3.0, "soft": 0.8})
		"smoke_thick":   # the thrown smoke screen: it hides people, so the "Fog and smoke" setting leaves it alone
			m = _shader_mat("smoke", {"puff": TEX["smoke"], "fade_near": 0.4, "fade_far": 3.0, "soft": 0.8, "carpet": 0.7})
		"smoke_far":
			m = _shader_mat("smoke", {"puff": TEX["smoke"], "fade_near": 3.0, "fade_far": 14.0, "soft": 2.0,
				"swirl": 0.7, "feather": 1.0})
		"mist":
			m = _shader_mat("smoke", {"puff": TEX["smoke"], "fade_near": 0.5, "fade_far": 3.5, "soft": 0.7, "feather": 0.8})
		"spray":
			m = _shader_mat("spray", {"puff": TEX["smoke"], "fade_near": 0.5, "fade_far": 3.5, "soft": 0.5, "feather": 0.5})
		"water":
			m = _shader_mat("water", {})
		"water_drop":
			m = _shader_mat("water_drop", {})
		"puddle":
			m = _shader_mat("puddle", {})
		"foam":
			m = _shader_mat("foam", {})
			m.render_priority = -1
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
	if SMOKE.has(mat_name):
		apply_smoke()
	return m


## How thick the smoke of fires, blasts and guns is, and the plumes over burning roofs (Settings.fog: off, light, full),
## and how much of it is taken out of the way between the camera and the hero. A finisher's film has little smoke.
static func apply_smoke() -> void:
	var film := 0.3 if Game.film else 1.0
	for n in SMOKE:
		if _mats.has(n):
			var m := _mats[n] as ShaderMaterial
			m.set_shader_parameter("density", float(SMOKE[n][0][Settings.fog]) * film)
			m.set_shader_parameter("clear_view", SMOKE[n][1][Settings.fog])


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
