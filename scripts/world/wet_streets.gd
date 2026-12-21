class_name WetStreets
extends Node3D
## Rain on the cobbles (Medium and High quality; Weather makes one when it rains):
## - screen-space reflections: the wet street mirrors the houses, the lit windows and the fighters;
## - puddles (decals that make the ground mirror-smooth), scattered in fixed places around the camera;
## - glints: the long, broken streaks of light that street lamps and fires draw on a wet street towards
##   whoever looks at them, at the spot where a mirror would show the light. Every lamp of the level and
##   every light in the group "glint" (fires) gets one when it is near the camera.
## Everything follows Weather.amount, so the street dries out (and the puddles last a little longer) at dawn.

const GLINTS := 20
const GLINT_RANGE := 46.0
const PUDDLE_CELL := 18.0
const PUDDLES := 28
const PUDDLE_RANGE := 58.0

## The streak: a quad on the ground between the camera and the light's foot, turned towards the camera in the
## vertex shader (world coordinates). Its width grows with the distance from the camera, so on screen it is a
## narrow upright streak under the light. Brightest where a mirror would show the light, fading quickly towards
## the viewer and slowly towards the light's foot, broken up by the cobbles and the puddles.
const GLINT_SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled, world_vertex_coords;
instance uniform vec3 tint = vec3(1.0, 0.75, 0.45);
instance uniform float strength = 1.0;
instance uniform float height = 4.9;
uniform sampler2D stones : repeat_enable, filter_linear_mipmap;
uniform sampler2D puddles : repeat_enable, filter_linear_mipmap;
varying vec3 wpos;
varying vec3 foot;

const float LIFT = 0.085;      // above the paving (the street planes lie up to 6 cm over the floor)
const float SPREAD = 0.022;    // half-width of the streak, as a slope of the distance from the camera

float mirror(float D, float hc) {
	return D * hc / (height + hc);
}

void vertex() {
	foot = MODEL_MATRIX[3].xyz;
	vec3 cam = INV_VIEW_MATRIX[3].xyz;
	vec2 to = foot.xz - cam.xz;
	float D = max(length(to), 0.05);
	to /= D;
	vec2 side = vec2(-to.y, to.x);
	float xm = mirror(D, max(cam.y - foot.y, 0.4));
	float x0 = max(xm * 0.45, 0.3);
	float x1 = max(D - 0.05, x0 + 0.5);
	float x = mix(x0, x1, UV.y);
	float w = (0.05 + SPREAD * x) * 1.7;
	vec2 p = cam.xz + to * x + side * (UV.x * 2.0 - 1.0) * w;
	VERTEX = vec3(p.x, foot.y + LIFT, p.y);
	wpos = VERTEX;
}

void fragment() {
	vec3 cam = INV_VIEW_MATRIX[3].xyz;
	vec2 to = foot.xz - cam.xz;
	float D = max(length(to), 0.05);
	to /= D;
	vec2 rel = wpos.xz - cam.xz;
	float x = dot(rel, to);
	float y = dot(rel, vec2(-to.y, to.x));
	float w = 0.05 + SPREAD * x;
	float g = exp(-y * y / (w * w) * 2.4);
	float xm = mirror(D, max(cam.y - foot.y, 0.4));
	float u = x < xm ? (x - xm) / (xm * 0.3 + 0.3) : (x - xm) / ((D - xm) * 0.6 + 0.5);
	float l = exp(-u * u * 2.0) * (1.0 - smoothstep(D - 0.9, D, x));
	float st = texture(stones, wpos.xz * 0.2).r;
	float pd = texture(puddles, wpos.xz * 0.055).r;
	float k = g * l * mix(0.12, 1.15, smoothstep(0.3, 0.75, st)) * mix(0.45, 1.5, pd);
	float fade = 1.0 - smoothstep(GLINT_FAR - 14.0, GLINT_FAR, D);
	ALBEDO = tint * strength * k * fade;
}
"

var weather: Weather
var level: Level
var env: Environment
var amount := 0.0
var _on := false
var _glints: Array[MeshInstance3D] = []
var _glint_light: Array = []           # the light each glint shows (or null)
var _glint_mat: ShaderMaterial
var _puddles: Array[Decal] = []
var _puddle_cell: Array = []
var _scan := 0.0
static var _puddle_tex: Texture2D
static var _orm_tex: Texture2D
static var _albedo_tex: Texture2D


func setup(w: Weather, lv: Level, e: Environment) -> void:
	weather = w
	level = lv
	env = e
	add_to_group("wet_streets")
	_glint_mat = ShaderMaterial.new()
	var sh := Shader.new()
	sh.code = GLINT_SHADER.replace("GLINT_FAR", "%.1f" % GLINT_RANGE)
	_glint_mat.shader = sh
	var cob := load("res://assets/textures/cobblestone.png") as Texture2D
	_glint_mat.set_shader_parameter("stones", cob)
	_glint_mat.set_shader_parameter("puddles", _puddle_mask())
	var quad := PlaneMesh.new()
	quad.size = Vector2(1, 1)
	quad.custom_aabb = AABB(Vector3(-70, -2, -70), Vector3(140, 4, 140))
	for i in GLINTS:
		var mi := MeshInstance3D.new()
		mi.mesh = quad
		mi.material_override = _glint_mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.visible = false
		add_child(mi)
		mi.top_level = true
		_glints.append(mi)
		_glint_light.append(null)
	for i in PUDDLES:
		var d := Decal.new()
		d.size = Vector3(PUDDLE_CELL * 0.8, 1.6, PUDDLE_CELL * 0.8)
		d.texture_albedo = _puddle_albedo()
		d.texture_orm = _orm()
		d.albedo_mix = 0.35
		d.normal_fade = 0.6          # flat ground only: not the walls, the kerbs or the fighters' legs
		d.upper_fade = 0.4
		d.lower_fade = 0.4
		d.distance_fade_enabled = true
		d.distance_fade_begin = PUDDLE_RANGE - 14.0
		d.distance_fade_length = 12.0
		d.cull_mask = 1
		d.visible = false
		add_child(d)
		d.top_level = true
		_puddles.append(d)
		_puddle_cell.append(null)
	apply_quality()


func apply_quality() -> void:
	_on = Settings.quality >= 1 and RenderingServer.get_current_rendering_method() == "forward_plus"
	if env:
		env.ssr_max_steps = 64 if Settings.quality >= 2 else 40
		env.ssr_fade_in = 0.12
		env.ssr_fade_out = 2.5
		env.ssr_depth_tolerance = 0.3
	if not _on:
		if env:
			env.ssr_enabled = false
		for g in _glints:
			g.visible = false
		for i in _puddles.size():
			_puddles[i].visible = false
			_puddle_cell[i] = null
		for i in _glint_light.size():
			_glint_light[i] = null


## Blobs of standing water: a world-scale noise, cut off so roughly a third of the ground is puddle.
static func _puddle_mask() -> Texture2D:
	if _puddle_tex == null:
		var fn := FastNoiseLite.new()
		fn.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
		fn.frequency = 0.012
		fn.fractal_octaves = 4
		fn.seed = 11
		var nt := NoiseTexture2D.new()
		nt.width = 256
		nt.height = 256
		nt.seamless = true
		nt.noise = fn
		var g := Gradient.new()
		g.offsets = PackedFloat32Array([0.0, 0.48, 0.6, 1.0])
		g.colors = PackedColorArray([Color(0, 0, 0, 1), Color(0, 0, 0, 1), Color(1, 1, 1, 1), Color(1, 1, 1, 1)])
		nt.color_ramp = g
		_puddle_tex = nt
	return _puddle_tex


static func _puddle_albedo() -> Texture2D:
	# the decal's albedo: dark wet ground, its alpha the puddle mask (the alpha also masks the ORM), with the
	# square's edges faded so no decal shows its outline
	if _albedo_tex == null:
		var fn := FastNoiseLite.new()
		fn.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
		fn.frequency = 0.02
		fn.fractal_octaves = 4
		fn.seed = 23
		var src := fn.get_image(128, 128)
		var img := Image.create(128, 128, false, Image.FORMAT_RGBA8)
		for y in 128:
			for x in 128:
				var v := src.get_pixel(x, y).r
				var e := Vector2(x / 127.0 - 0.5, y / 127.0 - 0.5).length() * 2.0
				var a := smoothstep(0.5, 0.6, v) * (1.0 - smoothstep(0.6, 0.97, e))
				img.set_pixel(x, y, Color(0.15, 0.16, 0.18, a))
		img.generate_mipmaps()
		_albedo_tex = ImageTexture.create_from_image(img)
	return _albedo_tex


static func _orm() -> Texture2D:
	if _orm_tex == null:
		var img := Image.create(4, 4, false, Image.FORMAT_RGB8)
		img.fill(Color(1.0, 0.04, 0.0))   # no occlusion, mirror-smooth, not metal
		_orm_tex = ImageTexture.create_from_image(img)
	return _orm_tex


func _process(delta: float) -> void:
	amount = weather.amount if weather else 0.0
	if not _on:
		return
	var wet := smoothstep(0.05, 0.6, amount)
	env.ssr_enabled = wet > 0.02
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var c := cam.global_position
	_scan -= delta
	if _scan <= 0.0:
		_scan = 0.4
		_assign_glints(c)
		_assign_puddles(c)
	for i in _glints.size():
		var l = _glint_light[i]
		var g := _glints[i]
		if l == null or not is_instance_valid(l) or not (l as Light3D).is_visible_in_tree():
			g.visible = false
			_glint_light[i] = null
			continue
		var lt := l as Light3D
		var p := lt.global_position
		var fy: float = lt.get_meta("glint_floor", 0.0)
		g.visible = wet > 0.02 and lt.light_energy > 0.05
		g.global_position = Vector3(p.x, fy, p.z)
		g.set_instance_shader_parameter("tint", Color(lt.light_color.r, lt.light_color.g, lt.light_color.b))
		g.set_instance_shader_parameter("strength", lt.light_energy * 0.4 * wet)
		g.set_instance_shader_parameter("height", maxf(p.y - fy, 0.5))
	# the puddles outlast the rain a little: they follow the wet amount slowly
	var pa := clampf(amount * 1.6, 0.0, 1.0)
	for d in _puddles:
		if d.visible:
			d.modulate = Color(1, 1, 1, pa)


## The nearest lamps and fires each get a glint.
func _assign_glints(c: Vector3) -> void:
	var cands: Array = []
	var lights: Array = []
	if level:
		lights.append_array(level.lamp_lights)
	lights.append_array(get_tree().get_nodes_in_group("glint"))
	for l in lights:
		if not is_instance_valid(l) or not (l as Node3D).is_visible_in_tree():
			continue
		var p: Vector3 = (l as Node3D).global_position
		var d := Vector2(p.x - c.x, p.z - c.z).length()
		if d < GLINT_RANGE:
			cands.append([d, l])
	cands.sort_custom(func(a, b): return a[0] < b[0])
	var want: Dictionary = {}
	for e in cands.slice(0, GLINTS):
		want[e[1]] = true
	for i in _glint_light.size():
		var l = _glint_light[i]
		if l != null and (not is_instance_valid(l) or not want.has(l)):
			_glint_light[i] = null
		elif l != null:
			want.erase(l)
	for l in want:
		var i := _glint_light.find(null)
		if i < 0:
			break
		_glint_light[i] = l
		if not (l as Node).has_meta("glint_floor"):
			(l as Node).set_meta("glint_floor", _street_under((l as Node3D).global_position))


## Puddles sit in a fixed grid of cells (a hash picks each cell's offset and turn), so they stay put.
func _assign_puddles(c: Vector3) -> void:
	var cx := floori(c.x / PUDDLE_CELL)
	var cz := floori(c.z / PUDDLE_CELL)
	var n := int(ceil(PUDDLE_RANGE / PUDDLE_CELL))
	var want: Dictionary = {}
	for x in range(cx - n, cx + n + 1):
		for z in range(cz - n, cz + n + 1):
			var ctr := Vector2((x + 0.5) * PUDDLE_CELL, (z + 0.5) * PUDDLE_CELL)
			if ctr.distance_to(Vector2(c.x, c.z)) < PUDDLE_RANGE:
				want[Vector2i(x, z)] = true
	for i in _puddles.size():
		var k = _puddle_cell[i]
		if k != null and want.has(k):
			want.erase(k)
		elif k != null:
			_puddle_cell[i] = null
			_puddles[i].visible = false
	for k in want:
		var i := _puddle_cell.find(null)
		if i < 0:
			break
		var h := hash(k)
		var off := Vector2(float(h % 97) / 97.0 - 0.5, float((h / 97) % 89) / 89.0 - 0.5) * PUDDLE_CELL * 0.4
		var p := Vector3((k.x + 0.5) * PUDDLE_CELL + off.x, 0.0, (k.y + 0.5) * PUDDLE_CELL + off.y)
		p.y = _floor_under(p + Vector3(0, 12.0, 0))
		if p.y > 1.2:
			continue   # a roof or a wall top: no puddle there
		var d := _puddles[i]
		_puddle_cell[i] = k
		d.global_position = p
		d.rotation.y = float(h % 360) * PI / 180.0
		d.visible = true


## The street under a light: the median of nine rays (under it and on a ring 2.6 m round it), so the burning
## car, barrel or lamp post right under the flame does not count as the street.
func _street_under(p: Vector3) -> float:
	var hs: Array[float] = [_floor_under(p)]
	for i in 8:
		var a := TAU * i / 8.0
		hs.append(_floor_under(p + Vector3(cos(a), 0, sin(a)) * 2.6))
	hs.sort()
	return hs[4]


func _floor_under(p: Vector3) -> float:
	var space := get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.create(p + Vector3(0, 0.5, 0), p - Vector3(0, 40.0, 0), 1)
	var hit := space.intersect_ray(q)
	return float(hit.position.y) if hit else 0.0
