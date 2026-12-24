class_name SeaWave
extends Node3D
## The sea that Commodore Skarn calls up: a breaking wave, a man high and six metres wide, that runs along the ground, sweeps
## everybody off their feet once - his own men too - and drenches them. It can be stepped out of or dodged through; walls stop
## it. One mesh with a shader of its own, drops off the crest and wet stones behind it: nothing of it stays in the air.

const WIDE := 6.0
const HIGH := 1.95
const FAR := 15.0
const SPEED := 9.0
const RISE := 0.24             # seconds until it stands
const SINK := 0.40             # and until it has run out
const COLUMNS := 36

## The wave cut through along its way (metres ahead, height; both for a wave one metre high), from its back over the lip to its foot
const PROFILE: Array[Vector2] = [Vector2(-1.95, 0.0), Vector2(-1.50, 0.08), Vector2(-1.08, 0.24), Vector2(-0.70, 0.48),
	Vector2(-0.36, 0.74), Vector2(-0.06, 0.92), Vector2(0.20, 0.995), Vector2(0.42, 0.965), Vector2(0.58, 0.86), Vector2(0.65, 0.73),
	Vector2(0.60, 0.63), Vector2(0.48, 0.60), Vector2(0.35, 0.52), Vector2(0.27, 0.40), Vector2(0.25, 0.27), Vector2(0.31, 0.14),
	Vector2(0.50, 0.05), Vector2(0.86, 0.0)]

const SHADER := "
shader_type spatial;
render_mode blend_mix, depth_draw_always, cull_disabled, diffuse_lambert_wrap, specular_schlick_ggx;
global uniform vec3 hero_at;
global uniform float cam_near_fade;
uniform sampler2D weather : filter_linear_mipmap, repeat_enable;   // r soft, g streaks, b ragged
uniform float high = 0.0;           // metres in its middle
uniform float fade = 1.0;
uniform float seed = 0.0;
varying float lip;                  // 1 where it breaks
varying float tall;                 // how high this drop of it is, 0 .. 1
varying float edge;                 // 1 at its two ends
varying flat float hero_z;
%s
// It is never one straight wall: how high it stands and how far it hangs back at x (-1 .. 1)
float rise_at(float x) {
	return smoothstep(1.0, 0.42, abs(x)) * (1.0 + (fx_noise(vec2(x * 2.4 + seed, TIME * 1.2)) - 0.5) * 0.30
			+ (fx_noise(vec2(x * 7.0 - seed, TIME * 2.4)) - 0.5) * 0.20);
}

float lag_at(float x) {
	return -x * x * 0.95 + (fx_noise(vec2(x * 2.9 - seed, TIME * 0.9)) - 0.5) * 0.75 + (fx_noise(vec2(x * 8.0 + seed, TIME * 1.7)) - 0.5) * 0.16;
}

void vertex() {
	float x = UV.x * 2.0 - 1.0;
	float h = max(high * rise_at(x), 0.001);
	float e = 0.05;
	float dh = high * (rise_at(x + e) - rise_at(x - e)) / (e * 6.0);
	float dz = (lag_at(x + e) - lag_at(x - e)) / (e * 6.0);
	float reach = mix(0.55, 1.05, clamp(h / 1.7, 0.0, 1.0));
	vec3 n = vec3(0.0, NORMAL.y / max(h, 0.1), NORMAL.z / reach);
	n.x = -(n.y * VERTEX.y * dh + n.z * dz);
	NORMAL = normalize(n);
	tall = VERTEX.y;
	lip = UV2.x;
	edge = smoothstep(0.80, 1.0, abs(x));
	VERTEX = vec3(VERTEX.x, VERTEX.y * h, VERTEX.z * reach + lag_at(x));
	hero_z = hero_at.y > -500.0 ? -(VIEW_MATRIX * vec4(hero_at + vec3(0.0, 1.0, 0.0), 1.0)).z : -1000.0;
}

void fragment() {
	vec2 at = vec2((UV.x - 0.5) * 6.0, UV2.y * 1.6 + TIME * 2.4);     // metres across it and along its skin: the water is drawn up its face
	float s1 = texture(weather, vec2(at.x / 3.4 + seed, at.y / 6.0)).g;
	float s2 = texture(weather, vec2(at.x / 1.3 - seed, at.y / 2.9)).g;
	float s2b = texture(weather, vec2(at.x / 1.3 - seed + 0.02, at.y / 2.9)).g;
	float r1 = texture(weather, vec2(at.x / 3.1 + seed * 0.7, at.y / 3.1)).b;
	float r2 = texture(weather, vec2(at.x / 1.05 + 0.4, at.y / 1.05 + seed)).b;
	float r2b = texture(weather, vec2(at.x / 1.05 + 0.4, at.y / 1.05 + seed + 0.025)).b;
	float face = smoothstep(0.47, 0.60, UV.y);                        // 0 on its back, 1 on its face
	float foot = smoothstep(0.80, 1.0, UV.y) + smoothstep(0.30, 0.0, UV.y) * 0.8;
	float rag = r1 * 0.55 + r2 * 0.45;
	// foam: broken water on the lip, threads of it drawn up the face, and where it rolls over the stones
	float foam = smoothstep(0.62, 0.94, lip * 0.62 + rag * 0.80);
	foam = max(foam, smoothstep(0.74, 0.96, s1 * 0.5 + s2 * 0.52) * mix(0.55, 0.62, face) * smoothstep(0.1, 0.5, r1 + tall * 0.3));
	foam = max(foam, smoothstep(0.55, 0.95, max(foot, edge) * 0.75 + rag * 0.5));
	float thin = clamp(smoothstep(0.15, 0.9, tall) * mix(0.45, 1.0, face) * (0.55 + 0.75 * s1), 0.0, 1.0);
	vec3 water = mix(vec3(0.012, 0.060, 0.072), vec3(0.085, 0.33, 0.31), thin);
	ALBEDO = mix(water, vec3(0.80, 0.87, 0.89) * mix(0.70, 1.0, r2), foam);
	BACKLIGHT = mix(vec3(0.10, 0.36, 0.32) * thin, vec3(0.28), foam);
	EMISSION = vec3(0.012, 0.050, 0.046) * thin * (1.0 - foam);
	vec3 across = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(1.0, 0.0, 0.0, 0.0)).xyz);
	vec3 along = normalize(cross(NORMAL, across));
	NORMAL = normalize(NORMAL + across * (s2 - s2b) * 1.5 + along * (r2 - r2b) * 2.2);
	ROUGHNESS = mix(0.09, 0.8, foam);
	SPECULAR = mix(0.55, 0.2, foam);
	// ragged where it meets the ground and at its ends, and torn as it runs out
	float body = 1.0 - max(smoothstep(0.86, 1.0, UV.y), smoothstep(0.14, 0.0, UV.y));
	body = min(body, 1.0 - smoothstep(0.2, 1.0, edge) * 0.8);
	float holes = smoothstep(-0.10, 0.22, body - (1.0 - rag) * 0.75 + 0.18 - (1.0 - fade) * 1.1);
	float before = (1.0 - smoothstep(hero_z - 1.4, hero_z - 0.2, -VERTEX.z)) * cam_near_fade;
	ALPHA = clamp(mix(0.96, 1.0, foam) * holes, 0.0, 1.0) * (1.0 - 0.75 * before) * smoothstep(0.3, 1.8, -VERTEX.z);
}
"

static var _mesh: ArrayMesh
static var _shader: Shader

var source: Unit
var damage := 50.0
var far := FAR                 # how far it still has to run
var _dir := Vector3.BACK
var _gone := 0.0               # metres run
var _age := 0.0
var _over := -1.0              # seconds since it began to run out
var _hit := {}
var _wet_at := 0.0
var _wall: MeshInstance3D
var _mat: ShaderMaterial
var _drops: CPUParticles3D
var _foam: CPUParticles3D
var _spray: CPUParticles3D


## Runs off from `at` along `dir`. Whoever it reaches takes `dmg`; `from` (its maker) is spared.
static func launch(from: Unit, at: Vector3, dir: Vector3, dmg: float) -> SeaWave:
	var w := SeaWave.new()
	w.source = from
	w.damage = dmg
	w._dir = Vector3(dir.x, 0.0, dir.z).normalized()
	w.position = Vector3(at.x, Level.step_lift(at), at.z)
	from.get_parent().add_child(w)
	return w


## Those the blow that called it up has struck already.
func spare(who: Dictionary) -> void:
	_hit.merge(who)


static func _build() -> void:
	_shader = Shader.new()
	_shader.code = SHADER % FxAssets.NOISE_GLSL
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n := PROFILE.size()
	for c in COLUMNS + 1:
		var u := float(c) / COLUMNS
		var way := 0.0
		for i in n:
			var p := PROFILE[i]
			var t := PROFILE[mini(i + 1, n - 1)] - PROFILE[maxi(i - 1, 0)]
			way += p.distance_to(PROFILE[maxi(i - 1, 0)])
			st.set_normal(Vector3(0.0, t.x, -t.y).normalized())
			st.set_uv(Vector2(u, float(i) / (n - 1)))
			st.set_uv2(Vector2(smoothstep(0.70, 0.98, p.y), way))
			st.add_vertex(Vector3((u - 0.5) * WIDE, p.y, p.x))
	for c in COLUMNS:
		for i in n - 1:
			var a := c * n + i
			for k in [a, a + n, a + 1, a + 1, a + n, a + n + 1]:
				st.add_index(k)
	_mesh = st.commit()


func _ready() -> void:
	set_meta("fx_temp", true)
	if _mesh == null:
		_build()
	rotation.y = atan2(_dir.x, _dir.z)
	_wall = MeshInstance3D.new()
	_wall.mesh = _mesh
	_wall.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_wall.custom_aabb = AABB(Vector3(-3.6, -0.2, -3.0), Vector3(7.2, 3.4, 5.4))
	_wall.layers = CharShading.LAYER
	_mat = ShaderMaterial.new()
	_mat.shader = _shader
	_mat.set_shader_parameter(&"weather", GroundShading.map("weather"))
	_mat.set_shader_parameter(&"seed", randf() * 20.0)
	_mat.set_shader_parameter(&"high", 0.05)
	_wall.material_override = _mat
	add_child(_wall)
	# torn off the lip
	_drops = _along("water_drop", 0.036, 0.15, 130, 0.60, 0.40, Vector3(0, HIGH * 0.92, 0.55))
	_drops.direction = Vector3(0, 0.75, 1.0)
	_drops.spread = 32.0
	_drops.initial_velocity_min = 3.0
	_drops.initial_velocity_max = 9.0
	_drops.gravity = Vector3(0, -14.0, 0)
	# where it rolls over the stones
	_foam = _along("water_drop", 0.055, 0.12, 96, 0.36, 0.47, Vector3(0, 0.12, 1.0))
	_foam.direction = Vector3(0, 1.0, 0.8)
	_foam.spread = 45.0
	_foam.initial_velocity_min = 2.0
	_foam.initial_velocity_max = 5.0
	_foam.gravity = Vector3(0, -15.0, 0)
	# a breath of spray over the lip that is gone at once
	_spray = _along("mist", 1.1, 1.1, 30, 0.42, 0.40, Vector3(0, HIGH * 0.86, 0.5))
	_spray.initial_velocity_min = 1.0
	_spray.initial_velocity_max = 3.0
	_spray.gravity = Vector3(0, -3.0, 0)
	_spray.emitting = true
	_drops.emitting = true
	_foam.emitting = true
	Sfx.event("wave_surge", global_position + _dir * 3.0, 3.0, 1.0, true)


## Drops or spray along the whole width of it (`part`: of that width, to either side).
func _along(what: String, w: float, h: float, amount: int, life: float, part: float, at: Vector3) -> CPUParticles3D:
	var p := Water.emitter(self, what, w, h, amount, life)
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(WIDE * part, 0.10, 0.18)
	p.position = at
	return p


func _physics_process(delta: float) -> void:
	_age += delta
	var up := clampf(_age / RISE, 0.0, 1.0)
	up = 1.0 - (1.0 - up) * (1.0 - up)
	var pace := SPEED * lerpf(0.55, 1.0, up)
	if _over >= 0.0:
		_over += delta
		pace *= 1.0 - 0.75 * clampf(_over / SINK, 0.0, 1.0)
		if _over >= SINK + _drops.lifetime:
			queue_free()
			return
	var step := pace * delta
	var ahead := global_position + _dir * (step + 0.9)
	if _over < 0.0:
		_gone += step
		if _gone >= far:
			_run_out()
		elif Game.level != null and is_instance_valid(Game.level) and not _free(ahead):
			Fx.splash(ahead + Vector3(0, 1.0, 0), Vector3.UP, 1.8)
			_run_out()
	global_position += _dir * step
	global_position.y = Level.step_lift(global_position)
	var low := 1.0 - clampf(_over / SINK, 0.0, 1.0) if _over >= 0.0 else 1.0
	_mat.set_shader_parameter(&"high", HIGH * maxf(up * lerpf(0.12, 1.0, low), 0.03))
	_mat.set_shader_parameter(&"fade", low)
	_wall.visible = low > 0.01
	if _gone > _wet_at and low > 0.4:
		_wet_at += 2.6
		for s in [-1.0, 1.0]:
			Water.puddle(global_position + _wall.global_transform.basis.x * s * 1.5 - _dir * 0.6, 2.1, 12.0)
		Water.douse(global_position, 3.0, 0.6)
	if low > 0.55 and up > 0.5:
		_sweep(step)


## The middle of it on open ground? (Its shoulders may brush along a wall.)
func _free(p: Vector3) -> bool:
	var lvl: Level = Game.level
	return lvl.is_open(p)


func _run_out() -> void:
	_over = 0.0
	_drops.emitting = false
	_foam.emitting = false
	_spray.emitting = false


func _sweep(step: float) -> void:
	var side := _wall.global_transform.basis.x
	for u: Unit in Game.units_near(global_position, WIDE * 0.5 + 2.0):
		if u == source or u.dead or u.ground_y > 1.0 or _hit.has(u.get_instance_id()):
			continue
		var to: Vector3 = u.global_position - global_position
		var z := to.dot(_dir)
		var x := absf(to.dot(side))
		if x > WIDE * 0.5 - 0.15 + u.radius * 0.5 or z < -0.7 - step or z > 0.75 + u.radius or to.y > 2.0:
			continue
		if not u.global_position.y - global_position.y < 1.5:
			continue
		_hit[u.get_instance_id()] = true
		var own: bool = is_instance_valid(source) and u.team == source.team
		var dir := (_dir + side * signf(to.dot(side)) * 0.25).normalized()
		var h := {"damage": damage * (0.5 if own else 1.0) * randf_range(0.95, 1.05), "kind": "knockdown", "dir": dir, "force": 8.0,
				"source": source if is_instance_valid(source) else null, "guard_break": true, "unblockable": true, "water": true}
		if u.take_hit(h) > 0:
			Water.drench(u, 9.0)
			Fx.splash(u.global_position + Vector3(0, 1.1, 0), dir, 1.2)
			Sfx.event("water_hit", u.global_position + Vector3(0, 1.0, 0), 2.0, 0.9, u == Game.player)
			if u == Game.player:
				Game.shake(0.45)
