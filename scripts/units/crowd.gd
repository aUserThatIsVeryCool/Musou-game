class_name Crowd
extends Node3D
## Level of detail for big crowds: cheap simulation and batched drawing of far-off soldiers.
##
## Simulation. A soldier far from the hero and from the camera that is only standing about,
## marching or cheering leaves the per-frame simulation: no AnimationPlayer, no physics, no script
## every frame. Crowd updates it a few times a second (Unit.crowd_think: target choice, steering
## along shared and cached A* paths, a little separation, abstract damage while it trades blows
## with another crowd unit) and in between it walks on along its facing at a constant speed.
## Anything that makes it matter hands it straight back to the full simulation (Unit.wake): a blow
## of any kind (melee, bullet, blast, fire, gas), the hero or the camera coming within radius(), the
## hero locking on to it, a fully simulated foe within a few metres or targeting it, a cut-scene focus.
## Commanders, bosses, officers, duelists, snipers on towers, the armored car and anything scripted
## never leave the full simulation (Unit._crowd_allowed).
##
## Drawing. For every soldier model an idle / march / walk / cheer / attack flipbook is baked when the
## battle loads (MeshInstance3D.bake_mesh_from_current_skeleton_pose) into vertex animation
## textures. Whoever is not on the map yet but may come later (prepare) is baked in the background, one model
## after the other: the long loops on another thread, what has to talk to the renderer a little each frame. Until a
## model is ready its units stay fully simulated. A crowd unit is one instance of the model's MultiMesh: its shader plays the flipbook
## (blending between frames, each instance at its own phase and tempo) and extrapolates the march,
## so an instance only changes when its unit is updated. Same palette textures, baked occlusion and
## material classes as the full model (CharShading, without the close-up detail), reduced-detail
## levels of its mesh (coarser with the distance, sooner on Low and Medium: STEPS; only their vertices are baked),
## shadows only within shadow_range(). A model may consist of several skinned meshes (a body and a face).

const THINK := 0.25            # seconds between updates of a crowd unit ...
const THINK_FAR := 0.5         # ... and beyond FAR from the hero and the camera
const FAR := 75.0
const HYSTERESIS := 6.0        # metres beyond radius() before a unit leaves the full simulation
const RADII := [26.0, 34.0, 46.0]     # full-simulation radius per Settings.crowd_detail
const PAL_RADII := [12.0, 14.0, 17.0] # ... and round the second fighter, wherever they are
const SHADOWS := [0.0, 60.0, 70.0]    # crowd units this close to the camera cast shadows (not in the coarsest two meshes)
const DRAW_RANGE := 160.0      # like the full models' visibility range (plus a little)
## The meshes of a crowd soldier: each is the coarsest level of detail of the model that keeps at least this share of its triangles
## (about 2900, 1300, 600 and 300 are left of 20000) ...
enum {NEAR, FAR_OFF, MIDDLE, TINY}
const SHARES := [0.12, 0.05, 0.028, 0.012]
## ... and where a model has none that is coarse enough, the corners within so many metres are drawn together into one.
const DRAWN_TOGETHER := [0.0, 0.0, 0.05, 0.09]
## Which mesh is drawn up to which distance from the camera, per Settings.quality.
const STEPS := [[[NEAR, 40.0], [MIDDLE, 80.0], [TINY, INF]], [[NEAR, 55.0], [MIDDLE, 115.0], [TINY, INF]], [[NEAR, 70.0], [FAR_OFF, INF]]]
const FIGURES := 2             # how many who came without a figure may get theirs in one step (whoever is close or struck: always)
const BAKE_BUDGET := 1300      # microseconds per frame for baking a model in mid-battle
## Baked animations (frames per cycle). The march is "run"; it and "walk" are paced to the ground like the full model.
const ANIMS := {"idle": 16, "run": 12, "walk": 12, "cheer": 10, "attack": 14}

const NUMBER := {"idle": 0, "run": 1, "walk": 2, "cheer": 3, "attack": 4}
const PHASE := 0.99            # how the phase and the clock are handed to the shader (see VAT_VERTEX)
const CLOCK := 8.0

## Switch for tests and benchmarks: off, everybody stays fully simulated (with the old far-off
## dormancy of Unit._update_lod).
static var enabled := true
## Benchmarks: full-simulation radius instead of the setting's (0 = use the setting).
static var radius_override := 0.0

## The flipbook part of the crowd shaders: uniforms and vertex().
const VAT_UNIFORMS := """
global uniform float crowd_time;
global uniform vec3 crowd_eye;
uniform sampler2D vat_pos : filter_nearest;
uniform sampler2D vat_nrm : filter_nearest;
uniform int vert_offset = 0;
uniform float draw_range = 160.0;
uniform vec2 clips[5];      // first row and frames of every flipbook (NUMBER)
const float PHASE = 0.99;   // (as in the script)
const float CLOCK = 8.0;
"""

const VAT_VERTEX := """
void vertex() {
	// INSTANCE_CUSTOM: x = number of the flipbook, plus the phase at the last update in the fraction;
	// y = cycles per second; z = march speed along +Z; w = crowd_time of the update, modulo CLOCK
	// (small numbers all: the Compatibility renderer keeps only 16 bits of each)
	float code = floor(INSTANCE_CUSTOM.x);
	float ph0 = (INSTANCE_CUSTOM.x - code) / PHASE;
	vec2 clip = clips[int(code + 0.5)];
	int row0 = int(clip.x + 0.5);
	int frames = max(int(clip.y + 0.5), 1);
	float dt = clamp(mod(crowd_time - INSTANCE_CUSTOM.w + 1.0, CLOCK) - 1.0, 0.0, 1.0);
	float fp = fract(ph0 + dt * INSTANCE_CUSTOM.y) * float(frames);
	int f0 = min(int(fp), frames - 1);
	float w = fp - float(f0);
	int f1 = f0 + 1 >= frames ? 0 : f0 + 1;
	ivec2 a = ivec2(VERTEX_ID + vert_offset, row0 + f0);
	ivec2 b = ivec2(a.x, row0 + f1);
	VERTEX = mix(texelFetch(vat_pos, a, 0).xyz, texelFetch(vat_pos, b, 0).xyz, w);
	NORMAL = normalize(mix(texelFetch(vat_nrm, a, 0).xyz, texelFetch(vat_nrm, b, 0).xyz, w));
	VERTEX.z += INSTANCE_CUSTOM.z * dt;
	vec3 o = MODEL_MATRIX[3].xyz - crowd_eye;
	if (dot(o.xz, o.xz) > draw_range * draw_range) {
		VERTEX = vec3(0.0);
	}
}
"""

## For a model without the characters' shading data: Godot's material values.
const SHADER_PLAIN := """
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;
%s
uniform sampler2D albedo_tex : source_color, filter_nearest_mipmap, hint_default_white;
uniform vec4 albedo_color : source_color = vec4(1.0);
uniform float roughness = 1.0;
uniform float metallic = 0.0;
uniform float specular = 0.5;
uniform vec4 emission_color : source_color = vec4(0.0, 0.0, 0.0, 1.0);
uniform float emission_energy = 0.0;
uniform sampler2D emission_tex : source_color, filter_nearest_mipmap, hint_default_black;
uniform bool emission_add = true;
%s
void fragment() {
	ALBEDO = albedo_color.rgb * texture(albedo_tex, UV).rgb;
	ROUGHNESS = roughness;
	METALLIC = metallic;
	SPECULAR = specular;
	vec3 e = texture(emission_tex, UV).rgb;
	EMISSION = (emission_add ? emission_color.rgb + e : emission_color.rgb * e) * emission_energy;
}
"""

static var _shaders := {}         # "plain" / "char_low" / "char", + "_face" -> Shader
static var _globals := false


## One MultiMesh of a model (with or without shadows) and the units drawn by it, by slot.
class Batch:
	var mm: MultiMesh
	var node: MultiMeshInstance3D
	var units: Array = []


## A model ready for batched drawing: baked animations (name -> [first row, frames, length]) and
## its batches: one per mesh (NEAR ...), and those that can stand near the camera a second time with shadows.
class Model:
	var anims := {}
	var ground_speed := {"run": 0.0, "walk": 0.0}      # metres a second at the tempo of the clip
	var plain: Array[Batch] = []
	var shadow: Array[Batch] = []                      # null where there is none


var time := 0.0                  # crowd clock (game time, stops with the game)
var members: Array = []          # units in crowd mode
var promoted := 0                # counters for the stats
var demoted := 0
var think_usec := 0              # time spent in the last physics frame
var _rr := 0
var _models := {}                # model name -> Model, or null if it can't be batched
var _jobs := {}                  # model name -> BakeJob under way
var _ahead: Array = []           # models to be baked when there is nothing else to bake (prepare)
var _paths := {}                 # (from, to) in 8 m cells -> [time, path]
var _paths_sweep := 0.0
var _player_pos := Vector3.INF
var _pal_pos := Vector3.INF
var _cam_pos := Vector3.INF
var _radius := 34.0
var _figures := 0              # ... left in this step
var _shadow_r := 60.0
var _steps: Array = STEPS[2]
var _char_mats: Array[ShaderMaterial] = []   # crowd materials with the character shading


func _ready() -> void:
	process_physics_priority = 100   # after the units: they hand themselves over in their own frame
	if not _globals:   # the rendering server keeps them for the whole run
		_globals = true
		Settings.shared_parameter(&"crowd_time", RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 0.0)
		Settings.shared_parameter(&"crowd_eye", RenderingServer.GLOBAL_VAR_TYPE_VEC3, Vector3.ZERO)
	RenderingServer.global_shader_parameter_set(&"crowd_time", 0.0)
	_apply_settings()
	Settings.changed.connect(_apply_settings)
	Game.focus_changed.connect(_on_focus)
	# bake the soldiers already on the map now, while the stage loads (others when they first appear)
	var names := {}
	for u in Game.units:
		if is_instance_valid(u) and u is Unit and u.model_name != "" and u._crowd_allowed():
			names[u.model_name] = true
	for n in names:
		_bake_now(n)


func _apply_settings() -> void:
	var q := clampi(Settings.crowd_detail, 0, RADII.size() - 1)
	_radius = RADII[q] if radius_override <= 0.0 else radius_override
	_shadow_r = SHADOWS[q]
	_steps = STEPS[clampi(Settings.quality, 0, STEPS.size() - 1)]
	for mat in _char_mats:
		mat.shader = _shader_for(true, mat.get_meta("face", false))


## The crowd shader: the character shading (the same look as the full models beyond their detail
## range, CharShading) or, for a model without its data, Godot's material values.
static func _shader_for(char_shading: bool, face := false) -> Shader:
	var kind := "plain"
	if char_shading:
		kind = ("char_low" if Settings.quality < 1 else "char") + ("_face" if face else "")
	if not _shaders.has(kind):
		var sh := Shader.new()
		if kind == "plain":
			sh.code = SHADER_PLAIN % [VAT_UNIFORMS, VAT_VERTEX]
		else:
			sh.code = CharShading.crowd_code(VAT_VERTEX, VAT_UNIFORMS, kind.begins_with("char_low"), face)
		_shaders[kind] = sh
	return _shaders[kind]


func _on_focus(u: Node) -> void:
	if u is Unit:
		(u as Unit).wake()


## Full-simulation radius around the hero and the camera.
func radius() -> float:
	return _radius


func shadow_range() -> float:
	return _shadow_r


## Units in crowd mode right now.
func count() -> int:
	return members.size()


# --- hand-over ---------------------------------------------------------------------------------------------

## Whether this unit may be drawn and simulated as part of the crowd at all.
func can_batch(u: Unit) -> bool:
	return u._crowd_allowed() and _model(u.model_name) != null


## Whether the unit is in the crowd or about to join it (far off, nothing keeping it fully simulated).
func joins_crowd(u: Unit) -> bool:
	return u.crowd or (can_batch(u) and far(u.global_position))


## True if p is far enough from the hero and the camera for a unit there to join the crowd.
func far(p: Vector3) -> bool:
	var r := _radius + HYSTERESIS
	var q: float = PAL_RADII[Settings.crowd_detail] + HYSTERESIS
	return _flat_d2(p, _player_pos) > r * r and _flat_d2(p, _cam_pos) > r * r and _flat_d2(p, _pal_pos) > q * q


func _near(p: Vector3) -> bool:
	var q: float = PAL_RADII[Settings.crowd_detail]
	return _flat_d2(p, _player_pos) < _radius * _radius or _flat_d2(p, _cam_pos) < _radius * _radius or _flat_d2(p, _pal_pos) < q * q


## Whether p is further away than this share of the radius at which everybody is fully simulated.
func _further(p: Vector3, share: float) -> bool:
	var r := _radius * share
	return _flat_d2(p, _player_pos) > r * r and _flat_d2(p, _cam_pos) > r * r and _flat_d2(p, _pal_pos) > r * r


static func _flat_d2(a: Vector3, b: Vector3) -> float:
	var dx := a.x - b.x
	var dz := a.z - b.z
	return dx * dx + dz * dz


## A newcomer without a figure joins at once, if they may and are far enough away. Returns whether they did. (Not somebody who is being
## carried, such as the men on a landing barge.)
func takes(u: Unit) -> bool:
	if not u.puppet and can_batch(u) and far(u.global_position) and u._crowd_ready():
		demote(u)
	return u.crowd


## The unit leaves the full simulation: model and its shadow hidden, animation and physics off,
## an instance of the batched model in its place (same frame, same pose phase, same facing).
func demote(u: Unit) -> void:
	if u.crowd or u.dead:
		return
	var m: Model = _model(u.model_name)
	if m == null:
		return
	u._crowd_enter()
	u.crowd = true
	u.dormant = false
	demoted += 1
	var cb := _on_unit_visibility.bind(u)
	if not u.visibility_changed.is_connected(cb):
		u.visibility_changed.connect(cb)
	u.set_physics_process(false)
	u.set_smoothing(false)
	u.velocity = Vector3.ZERO
	u.knock = Vector3.ZERO
	u.move_dir = Vector3.ZERO
	u._lean = Vector2.ZERO
	u.crowd_size = u.stature()
	u.crowd_lift = 0.0
	if u.model != null:
		u.model.rotation.x = 0.0
		u.model.rotation.z = 0.0
		u.model.visible = false
		u.crowd_size = u.model.scale.x
		u.crowd_lift = u.model.position.y
	var an := "idle"
	var ph := randf()
	if u.anim:
		if u.cur_anim in ["run", "walk", "cheer"] and m.anims.has(u.cur_anim):
			an = u.cur_anim
		var l := u.anim.current_animation_length
		if an == u.cur_anim and l > 0.0:
			ph = fposmod(u.anim.current_animation_position / l, 1.0)
		u.anim.active = false
	u.crowd_anim = an
	u.crowd_ph = ph
	u.crowd_cps = 0.0
	u.crowd_speed = 0.0
	u.crowd_t0 = time
	members.append(u)
	_visit(u)


## Back to the full simulation, exactly where and how the crowd instance was.
func promote(u: Unit) -> void:
	if not u.crowd:
		return
	var dt := clampf(time - u.crowd_t0, 0.0, 1.0)
	if u.crowd_speed > 0.0:
		u.global_position += u.forward() * (u.crowd_speed * dt)
	_unplace(u)
	members.erase(u)
	u.crowd = false
	promoted += 1
	u.move_dir = Vector3.ZERO
	u._prev_yaw = u.rotation.y
	u._tick_from = u.global_position   # no smoothing across the jump back into the full simulation
	u._tick_yaw = u.rotation.y
	u._prev_hv = Vector3.ZERO
	u._lod_t = randf_range(1.5, 2.5)   # stays a while before it may leave again
	u.dress()                          # (if it came without a figure)
	u.model.visible = true
	u.model.position.y = u.crowd_lift
	if u.anim:
		u.anim.active = true
		var an := u.crowd_anim
		if not u.has_anim(an) or an == "attack":
			an = "idle"
		if an != "run" and an != "walk" and u.state == Unit.State.MOVE:
			u.state = Unit.State.IDLE
		u.cur_anim = an
		u.anim.play(an, 0.0)
		var l := u.anim.current_animation_length
		u.anim.seek(fposmod(u.crowd_ph + dt * u.crowd_cps, 1.0) * l, true)
	u.crowd_speed = 0.0
	u.set_physics_process(true)


## A cut-scene hides units in its way (Cinematics._clear_view) and shows them again: at once.
func _on_unit_visibility(u: Unit) -> void:
	if not u.crowd or not is_instance_valid(u):
		return
	if u.visible:
		_visit(u)
	else:
		_unplace(u)


## Forgets a unit that is leaving the battle (vanishing, freed) without bringing it back.
func drop(u: Unit) -> void:
	if not u.crowd:
		return
	_unplace(u)
	members.erase(u)
	u.crowd = false


# --- simulation ----------------------------------------------------------------------------------------------

func _physics_process(delta: float) -> void:
	var t0 := Time.get_ticks_usec()
	time += delta
	RenderingServer.global_shader_parameter_set(&"crowd_time", time)
	var p := Game.player as Node3D
	_player_pos = p.global_position if p != null and is_instance_valid(p) else Vector3.INF
	var pal := Game.pal()
	_pal_pos = pal.global_position if pal != null and not pal.fallen else _player_pos
	var cam := get_viewport().get_camera_3d()
	_cam_pos = cam.global_position if cam != null else _player_pos
	if cam != null:
		RenderingServer.global_shader_parameter_set(&"crowd_eye", _cam_pos)
	if not _jobs.is_empty() or not _ahead.is_empty():
		_bake_some(BAKE_BUDGET)
	_paths_sweep -= delta
	if _paths_sweep <= 0.0:
		_paths_sweep = 10.0
		for k in _paths.keys():
			if time - float(_paths[k][0]) > 6.0:
				_paths.erase(k)
	_figures = FIGURES
	# every member is visited about every THINK seconds, round robin
	var n := members.size()
	var budget := mini(n, int(ceil(n * delta / THINK)) + 1)
	for i in budget:
		if members.is_empty():
			break
		if _rr >= members.size():
			_rr = 0
		var u = members[_rr]
		if not is_instance_valid(u) or u.dead or not u.crowd:
			members.remove_at(_rr)
			continue
		_rr += 1
		if time >= u.crowd_next:
			_visit(u)
	think_usec = Time.get_ticks_usec() - t0


## One update of a crowd unit: where it has got to, whether it must be fully simulated again,
## what it wants to do next (Unit.crowd_think) and its new instance.
func _visit(u: Unit) -> void:
	var dt := time - u.crowd_t0
	var p := u.global_position
	if u.crowd_speed > 0.0:
		p += u.forward() * (u.crowd_speed * minf(dt, 1.0))
		u.global_position = p
	var pl := Game.player as Unit
	if _near(p) or not u._crowd_allowed() or (pl != null and is_instance_valid(pl) and pl.get("lock_target") == u):
		if not u.hollow or _figures > 0 or not _further(p, 0.75):
			_figures -= int(u.hollow)
			promote(u)
			return
	if Game.cinematic and not u.scripted:   # everyone holds still while a cut-scene plays
		u.move_dir = Vector3.ZERO
		u.crowd_fight = false
		u.crowd_face = Vector3.ZERO
		if u.state == Unit.State.MOVE:
			u.state = Unit.State.IDLE
	elif u.crowd_think(dt):
		promote(u)
		return
	if not u.crowd or u.dead:
		return
	var m: Model = _models[u.model_name]
	var far_off := _flat_d2(p, _player_pos) > FAR * FAR and _flat_d2(p, _cam_pos) > FAR * FAR
	var interval := (THINK_FAR if far_off else THINK) * randf_range(0.9, 1.1)
	# speed and facing: it walks where its controller wants to go, nudged apart from its neighbours
	var yaw := u.rotation.y
	var want := u.move_dir * u.move_speed
	var speed := want.length()
	if speed > 0.05:
		want += _separation(u, p)
		speed = minf(want.length(), u.move_speed * 1.15)
		var diff := wrapf(atan2(want.x, want.z) - yaw, -PI, PI)
		if absf(diff) > 1.2:   # turning about: barely moves on meanwhile
			yaw += diff * 0.6
			speed *= 0.35
		else:
			yaw += diff * 0.8
		var lvl = Game.level
		if lvl != null and lvl.is_open(p):   # never walks into a wall (one already inside may walk out)
			var reach := speed * interval + 0.5
			if not lvl.is_open(p + Vector3(sin(yaw), 0.0, cos(yaw)) * reach):
				yaw = atan2(u.move_dir.x, u.move_dir.z)
				if not lvl.is_open(p + Vector3(sin(yaw), 0.0, cos(yaw)) * reach):
					speed = 0.0
					u._path = PackedVector3Array()   # another way next time
					u._repath = 0.0
	else:
		speed = 0.0
		var f := u.crowd_face
		if f.x * f.x + f.z * f.z > 0.01:
			yaw = lerp_angle(yaw, atan2(f.x, f.z), 0.6)
	u.rotation.y = yaw
	# the animation it shows, at the tempo of the full model
	var an := "idle"
	if speed > 0.05:
		an = "walk" if speed < u.walks_up_to and m.anims.has("walk") else "run"
	elif u.state == Unit.State.GUARD:
		an = "cheer"
	elif u.crowd_fight:
		an = "attack"
	if not m.anims.has(an):
		an = "idle"
	var length: float = m.anims[an][2]
	var cps := 1.0 / length
	match an:
		"run", "walk":
			var rate := clampf(speed / 4.6, 0.5, 1.4)
			var gs: float = m.ground_speed[an]
			if gs > 0.0:
				rate = clampf(speed / (gs * u.crowd_size), 0.45, 1.6)
			cps = rate / length
		"idle":
			cps = u.anim_rate / length
		"attack":
			cps = 1.1 / length
	var ph := randf()
	if an == u.crowd_anim:
		ph = fposmod(u.crowd_ph + dt * u.crowd_cps, 1.0)
	u.crowd_anim = an
	u.crowd_cps = cps
	u.crowd_ph = ph
	u.crowd_speed = speed
	u.crowd_t0 = time
	u.crowd_next = time + interval
	if u.ground_y < 0.5:   # the Ministry steps
		u.crowd_lift = Level.step_lift(p)
	_place(u, m, p)


func _separation(u: Unit, p: Vector3) -> Vector3:
	var push := Vector3.ZERO
	for o in Game.units_near(p, u.radius + 1.1):
		if o == u:
			continue
		var d: Vector3 = p - o.global_position
		d.y = 0.0
		var dist := d.length()
		var min_d: float = u.radius + o.radius + 0.3
		if dist < min_d and dist > 0.01:
			push += d / dist * (min_d - dist)
	return push.limit_length(1.0) * 3.0


## A path from `from` to `to` over the level's navigation grid, shared by everybody setting out
## from about the same place to about the same goal for a few seconds (squads march together).
func path(from: Vector3, to: Vector3) -> PackedVector3Array:
	var lvl = Game.level
	if lvl == null:
		return PackedVector3Array()
	var a: Vector2i = lvl.world_to_cell(from)
	var b: Vector2i = lvl.world_to_cell(to)
	var key := Vector4i(a.x >> 2, a.y >> 2, b.x >> 2, b.y >> 2)
	var hit = _paths.get(key)
	if hit != null and time - float(hit[0]) < 5.0:
		var cp: PackedVector3Array = hit[1]
		if cp.is_empty() or lvl.line_clear(from, cp[0]):
			return cp
	var np: PackedVector3Array = lvl.find_path(from, to)
	_paths[key] = [time, np]
	return np


# --- drawing ------------------------------------------------------------------------------------------------------

func _place(u: Unit, m: Model, p: Vector3) -> void:
	if not u.visible:   # hidden by a cut-scene (Cinematics._clear_view)
		_unplace(u)
		return
	var d2 := _flat_d2(p, _cam_pos)
	var i := 0
	while i < _steps.size() - 1 and d2 >= float(_steps[i][1]) * float(_steps[i][1]):
		i += 1
	var k: int = _steps[i][0]
	var b: Batch = m.shadow[k] if d2 < _shadow_r * _shadow_r else null
	if b == null:
		b = m.plain[k]
	if u.crowd_batch != b:
		_unplace(u)
		_add(b, u)
	var size := u.crowd_size      # no two men are quite the same height
	u.crowd_xf = Transform3D(Basis(Vector3.UP, u.rotation.y).scaled(Vector3.ONE * size), p + Vector3(0.0, u.crowd_lift, 0.0))
	u.crowd_data = Color(float(NUMBER[u.crowd_anim]) + u.crowd_ph * PHASE, u.crowd_cps, u.crowd_speed / size, fposmod(time, CLOCK))
	b.mm.set_instance_transform(u.crowd_slot, u.crowd_xf)
	b.mm.set_instance_custom_data(u.crowd_slot, u.crowd_data)


func _add(b: Batch, u: Unit) -> void:
	var i := b.units.size()
	if i >= b.mm.instance_count:
		_grow(b)
	b.units.append(u)
	u.crowd_batch = b
	u.crowd_slot = i
	b.mm.visible_instance_count = b.units.size()
	b.node.visible = true


func _unplace(u: Unit) -> void:
	var b: Batch = u.crowd_batch
	if b == null:
		return
	var i := u.crowd_slot
	var last := b.units.size() - 1
	if i >= 0 and i < last:   # the last instance takes the free slot
		var o: Unit = b.units[last]
		b.units[i] = o
		o.crowd_slot = i
		b.mm.set_instance_transform(i, o.crowd_xf)
		b.mm.set_instance_custom_data(i, o.crowd_data)
	b.units.pop_back()
	b.mm.visible_instance_count = b.units.size()
	b.node.visible = not b.units.is_empty()
	u.crowd_batch = null
	u.crowd_slot = -1


func _grow(b: Batch) -> void:
	Settings.batch(b.mm, maxi(64, b.mm.instance_count * 2))   # clears the buffer: put everybody back
	b.mm.visible_instance_count = b.units.size()
	for i in b.units.size():
		var o: Unit = b.units[i]
		b.mm.set_instance_transform(i, o.crowd_xf)
		b.mm.set_instance_custom_data(i, o.crowd_data)


## Draw calls of the crowd this frame (non-empty batches x surfaces), for the stats.
func batches_in_use() -> int:
	var n := 0
	for k in _models:
		var m: Model = _models[k]
		if m == null:
			continue
		for b in m.shadow + m.plain:
			if b != null and not b.units.is_empty():
				n += b.mm.mesh.get_surface_count()
	return n


# --- baking ---------------------------------------------------------------------------------------------------------

func _model(mname: String) -> Model:
	if mname == "":
		return null
	if _models.has(mname):
		return _models[mname]
	if not _jobs.has(mname):   # first seen in mid-battle: baked a little each frame, meanwhile null
		_begin(mname)
	return null


## These may come later: they are baked in the background, one after the other.
func prepare(names: Array) -> void:
	for n in names:
		if not _models.has(n) and not _jobs.has(n) and not _ahead.has(n):
			_ahead.append(n)


## Whether nothing is left to be baked.
func ready_for_all() -> bool:
	return _jobs.is_empty() and _ahead.is_empty()


func _begin(mname: String) -> void:
	_ahead.erase(mname)
	var job := _bake_start(mname)
	if job == null:
		_models[mname] = null
	else:
		_jobs[mname] = job


## Bakes a model at once (while the stage loads).
func _bake_now(mname: String) -> void:
	if _models.has(mname):
		return
	if not _jobs.has(mname):
		_begin(mname)
	var job: BakeJob = _jobs.get(mname)
	if job != null:
		while not _bake_step(job, 1 << 30, true):
			pass
		_jobs.erase(mname)
		_models[mname] = job.model if not job.failed else null


## Works on the model bakes under way for about `usec` microseconds.
func _bake_some(usec: int) -> void:
	var t0 := Time.get_ticks_usec()
	if _jobs.is_empty():
		var next: String = _ahead[0]
		if _models.has(next):
			_ahead.pop_front()
		elif Game.model_ready(next):
			_begin(next)
		return                                   # (that was enough for one frame)
	for mname in _jobs.keys():
		var job: BakeJob = _jobs[mname]
		if _bake_step(job, usec - (Time.get_ticks_usec() - t0)):
			_jobs.erase(mname)
			_models[mname] = job.model if not job.failed else null
		if Time.get_ticks_usec() - t0 >= usec:
			return


## One surface of a model being baked, with only the vertices its crowd levels of detail use.
class Part:
	var mat: Material          # as imported
	var shading := false       # it has the characters' shading data
	var arrays := []           # vertices, normals, uvs, colours, places in the fold textures (uv2), bones, weights
	var meshes: Array[PackedInt32Array] = []   # the triangles of each level (NEAR ...)
	var offset := 0            # its first column in the vertex animation textures


## A surface as it comes from the model.
class Raw:
	var arr := []
	var lods: Array[PackedByteArray] = []      # the triangles of its levels of detail, as the renderer keeps them ...
	var wide := false                          # ... in 32 or in 16 bits a corner
	var mat: Material
	var shading := false
	var painted := false                       # a picture of a face, not one colour


## What a bake does one after the other. THINK and PRESS run on another thread.
enum {READ, THINK_IT_OUT, WAIT_FOR_PARTS, DRESS, POSE, PRESS, WAIT_FOR_PICTURES, TEXTURES, MESHES, DONE}

## A model being baked: a hidden instance posed frame by frame, the vertex data so far.
class BakeJob:
	var name := ""
	var step := READ
	var task := -1
	var inst: Node3D
	var ap: AnimationPlayer
	var skel: Skeleton3D
	var skin_of: Array[MeshInstance3D] = []  # the model's own meshes ...
	var raw: Array = []                      # ... and their surfaces: [[Raw ...], number of the head's bind, the head bone's place]
	var parts: Array[Part] = []
	var skins: Array[MeshInstance3D] = []   # the reduced meshes on the model's skeleton, in the order of parts
	var baked: Array[ArrayMesh] = []
	var width := 0
	var tris := [0, 0, 0, 0, 0]             # triangles: full model, then each of the meshes
	var model: Model
	var draw := true
	var pos := PackedByteArray()
	var nrm := PackedByteArray()
	var pictures: Array = []                 # [positions, normals] as images
	var mats: Array[ShaderMaterial] = []
	var level := 0
	var rows := 0
	var todo: Array = []   # [animation, frames] still to bake
	var frame := 0
	var failed := false
	var usec := 0          # on the main thread
	var most := 0          # ... at once


## Reads what is needed to bake the model's idle / march / walk / cheer / attack cycles into vertex animation textures and to build
## its batched mesh (reduced detail, the crowd shader with the model's own material values).
func _bake_start(mname: String) -> BakeJob:
	var t0 := Time.get_ticks_usec()
	var ps: PackedScene = Game.model(mname)
	if ps == null:
		return null
	var inst: Node3D = ps.instantiate()
	var ap: AnimationPlayer = inst.find_child("AnimationPlayer", true, false)
	var skel: Skeleton3D = inst.find_child("Skeleton3D", true, false)
	var mis := inst.find_children("*", "MeshInstance3D", true, false)
	var ok := ap != null and skel != null and not mis.is_empty() and ap.has_animation("idle")
	for m in mis:
		ok = ok and (m as MeshInstance3D).skin != null and (m as MeshInstance3D).mesh is ArrayMesh
	if not ok:
		inst.free()
		return null
	var job := BakeJob.new()
	job.name = mname
	job.inst = inst
	job.ap = ap
	job.skel = skel
	job.model = Model.new()
	for an in job.model.ground_speed:
		job.model.ground_speed[an] = float(Game.anim_meta(mname, an).get("ground_speed", 0.0))
	# without a renderer (headless runs) there is no skinning to bake from, and nothing is drawn:
	# the bookkeeping stays the same
	job.draw = DisplayServer.get_name() != "headless"
	for an in ANIMS:
		if ap.has_animation(an):
			job.todo.append([an, ANIMS[an]])
			job.model.anims[an] = [job.rows, ANIMS[an], ap.get_animation(an).length]
			job.rows += ANIMS[an]
	var bone := skel.find_bone("head")
	for m in mis:
		var mi := m as MeshInstance3D
		var bind := -1
		for i in mi.skin.get_bind_count():
			if mi.skin.get_bind_name(i) == &"head" or mi.skin.get_bind_bone(i) == bone:
				bind = i
		var list: Array[Raw] = []
		job.raw.append([list, bind if bone >= 0 else -1, skel.get_bone_global_rest(bone).origin if bone >= 0 else Vector3.ZERO])
		job.skin_of.append(mi)
	inst.visible = false
	add_child(inst)
	_count(job, t0)
	return job


## Fetches the next surface from the renderer (one a frame). True when that was the last one.
func _read(job: BakeJob) -> bool:
	for n in job.skin_of.size():
		var mi := job.skin_of[n]
		var src := mi.mesh as ArrayMesh
		var list: Array[Raw] = job.raw[n][0]
		var s := list.size()
		if src == null:
			continue
		var r := Raw.new()
		r.arr = src.surface_get_arrays(s)
		var sd: Dictionary = RenderingServer.mesh_get_surface(src.get_rid(), s)
		var corners: int = sd.get("index_count", 0)
		if corners > 0:
			r.wide = (sd.get("index_data", PackedByteArray()) as PackedByteArray).size() / corners == 4
			for lod in sd.get("lods", []):
				r.lods.append(lod.get("index_data", PackedByteArray()))
		r.mat = mi.get_active_material(s)
		r.shading = CharShading.has_data(src, s)
		r.painted = src.surface_get_name(s).begins_with("face")
		list.append(r)
		if list.size() == src.get_surface_count():
			mi.mesh = null
			return n == job.skin_of.size() - 1
		return false
	return true


static func _count(job: BakeJob, t0: int) -> void:
	var us := Time.get_ticks_usec() - t0
	job.usec += us
	job.most = maxi(job.most, us)


## The long part, on another thread: which triangles and corners are left of every surface.
func _parts_of(job: BakeJob) -> void:
	for r in job.raw:
		var list: Array[Raw] = r[0]
		var head := _head(list, r[1], r[2])
		for s in list.size():
			var p := _reduce(list[s], job.tris, head[1] if head[0] == s else PackedInt32Array())
			p.mat = list[s].mat
			p.offset = job.width
			job.width += (p.arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
			job.parts.append(p)


## The reduced meshes on the skeleton, to be posed.
func _dress(job: BakeJob) -> void:
	var k := 0
	for n in job.skin_of.size():
		var mi := job.skin_of[n]
		var skin := ArrayMesh.new()
		for s in (job.raw[n][0] as Array).size():
			var p := job.parts[k]
			k += 1
			if job.draw:
				var a := p.arrays.duplicate()
				a[Mesh.ARRAY_INDEX] = p.meshes[NEAR]
				var eight := (a[Mesh.ARRAY_BONES] as PackedInt32Array).size() \
						== 8 * (a[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
				skin.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {},
						Mesh.ARRAY_FLAG_USE_8_BONE_WEIGHTS if eight else 0)
		if job.draw:
			var lite := MeshInstance3D.new()
			lite.mesh = skin
			lite.skin = mi.skin
			job.skel.add_child(lite)
			lite.skeleton = NodePath("..")
			job.skins.append(lite)
			job.baked.append(null)
	job.raw.clear()


## A stand-in for the head: in the two coarsest meshes a helmet often floats over an empty collar. Eight triangles between the outermost
## corners of what the model has there between brim and collar, all of one colour. Returns [surface, indices].
static func _head(list: Array[Raw], bind: int, o: Vector3) -> Array:
	var out := [-1, PackedInt32Array()]
	if bind < 0:
		return out
	var skull := AABB(o + Vector3(-0.11, -0.03, -0.10), Vector3(0.22, 0.21, 0.25))
	var most := 40
	for s in list.size():
		var arr := list[s].arr
		var v: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		var bones: PackedInt32Array = arr[Mesh.ARRAY_BONES]
		var weights: PackedFloat32Array = arr[Mesh.ARRAY_WEIGHTS]
		var uv: PackedVector2Array = arr[Mesh.ARRAY_TEX_UV]
		var n := bones.size() / v.size()
		var painted := list[s].painted
		var by := {}
		for i in v.size():
			if skull.has_point(v[i]) and bones[i * n] == bind and weights[i * n] > 0.6:
				var c := Vector2i.ZERO if painted else Vector2i(uv[i] * 512.0)
				if not by.has(c):
					by[c] = PackedInt32Array()
				by[c].append(i)
		for c in by:
			var mine: PackedInt32Array = by[c]
			if mine.size() <= most:
				continue
			most = mine.size()
			var far := []                 # the outermost: +x, -x, +y, -y, +z, -z
			for d in [Vector3.RIGHT, Vector3.LEFT, Vector3.UP, Vector3.DOWN, Vector3.BACK, Vector3.FORWARD]:
				var best := mine[0]
				for i in mine:
					if d.dot(v[i]) > d.dot(v[best]):
						best = i
				far.append(best)
			var idx := PackedInt32Array()
			for x in 2:
				for y in 2:
					for z in 2:
						var t := [far[x], far[2 + y], far[4 + z]]
						if (x + y + z) % 2 == 0:
							t.reverse()
						idx.append_array(t)
			out = [s, idx]
	return out


## One surface of a model with only the vertices that its reduced levels of detail use (`head`: _head's triangles, if they go here).
static func _reduce(r: Raw, tris: Array, head := PackedInt32Array()) -> Part:
	var p := Part.new()
	p.shading = r.shading
	var arr := r.arr
	var full: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
	var map := PackedInt32Array()
	map.resize((arr[Mesh.ARRAY_VERTEX] as PackedVector3Array).size())
	map.fill(-1)
	var keep := PackedInt32Array()
	for k in SHARES.size():
		var from := _coarsest(r, full, SHARES[k])
		if DRAWN_TOGETHER[k] > 0.0 and from.size() > full.size() * float(SHARES[k]) * 1.6:
			from = _drawn_together(arr, from, DRAWN_TOGETHER[k], r.painted)
		if k >= MIDDLE:
			from = from + head
		var to := PackedInt32Array()
		to.resize(from.size())
		for i in from.size():
			var v := from[i]
			if map[v] < 0:
				map[v] = keep.size()
				keep.append(v)
			to[i] = map[v]
		p.meshes.append(to)
		tris[k + 1] += to.size() / 3
	tris[0] += full.size() / 3
	p.arrays.resize(Mesh.ARRAY_MAX)
	for a in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_TEX_UV, Mesh.ARRAY_COLOR, Mesh.ARRAY_BONES, Mesh.ARRAY_WEIGHTS]:
		if arr[a] != null:
			p.arrays[a] = _pick(arr[a], keep, arr[a].size() / map.size())
	# where the clothes lie in the fold textures (the rest pose itself is not needed this far off)
	var uv2 := PackedVector2Array()
	uv2.resize(keep.size())
	var c0 = arr[Mesh.ARRAY_CUSTOM0]
	if c0 is PackedFloat32Array and c0.size() == map.size() * 4:
		for i in keep.size():
			uv2[i] = Vector2(c0[keep[i] * 4 + 2], c0[keep[i] * 4 + 3])
	p.arrays[Mesh.ARRAY_TEX_UV2] = uv2
	return p


## The entries of a vertex array (`stride` values each) at the places in `keep`.
static func _pick(from: Variant, keep: PackedInt32Array, stride: int) -> Variant:
	var to: Variant = from.duplicate()
	to.resize(keep.size() * stride)
	for i in keep.size():
		for k in stride:
			to[i * stride + k] = from[keep[i] * stride + k]
	return to


## Goes on with the job for about `usec` microseconds. True when it is done. `now`: nothing is left to another thread.
func _bake_step(job: BakeJob, usec: int, now := false) -> bool:
	var t0 := Time.get_ticks_usec()
	match job.step:
		READ:
			if _read(job):
				job.step = THINK_IT_OUT
		THINK_IT_OUT:
			if now:
				_parts_of(job)
				job.step = DRESS
			else:
				job.task = WorkerThreadPool.add_task(_parts_of.bind(job), false, "Crowd: %s" % job.name)
				job.step = WAIT_FOR_PARTS
		WAIT_FOR_PARTS, WAIT_FOR_PICTURES:
			if not now and not WorkerThreadPool.is_task_completed(job.task):
				return false
			WorkerThreadPool.wait_for_task_completion(job.task)
			job.task = -1
			job.step += 1
		DRESS:
			_dress(job)
			job.step = POSE
		POSE:
			if _pose(job, usec):
				var inst := job.inst
				remove_child(inst)
				inst.queue_free()
				job.inst = null
				job.skins.clear()
				job.baked.clear()
				if job.failed or job.rows == 0 or job.width > 16384:
					push_warning("Crowd: cannot batch model '%s'" % job.name)
					job.failed = true
					return true
				job.step = PRESS
		PRESS:
			if not job.draw:
				job.step = TEXTURES
			elif now:
				_press(job)
				job.step = TEXTURES
			else:
				job.task = WorkerThreadPool.add_task(_press.bind(job), false, "Crowd: %s" % job.name)
				job.step = WAIT_FOR_PICTURES
		TEXTURES:
			_materials(job)
			job.step = MESHES
		MESHES:                                  # one a frame
			var mesh := _crowd_mesh(job.parts, job.mats, job.level)
			job.model.plain.append(_batch(mesh, false))
			job.model.shadow.append(_batch(mesh, true) if job.level in [NEAR, MIDDLE] else null)
			job.level += 1
			if job.level >= SHARES.size():
				job.step = DONE
	_count(job, t0)
	if job.step == DONE:
		print("Crowd: baked %s (%d frames, %d vertices, %s of %d triangles) in %.1f ms, %.1f ms at once" % [job.name, job.rows,
				job.width, " / ".join(job.tris.slice(1).map(str)), job.tris[0], job.usec / 1000.0, job.most / 1000.0])
		return true
	return false


## Bakes frames of the job for about `usec` microseconds (at least one). True when all are done.
func _pose(job: BakeJob, usec: int) -> bool:
	var t0 := Time.get_ticks_usec()
	while not job.todo.is_empty() and not job.failed:
		if not job.draw:
			job.todo.clear()
			break
		var an: String = job.todo[0][0]
		var frames: int = job.todo[0][1]
		var anim := job.ap.get_animation(an)
		if job.frame == 0:
			job.ap.play(an, 0.0)
		job.ap.seek(anim.length * job.frame / frames, true)
		# the bake reads the bone transforms the skeleton hands the renderer, which it otherwise only
		# does once a frame (deferred): push this pose now, or every frame of the cycle gets the same one
		job.skel.notification(Skeleton3D.NOTIFICATION_UPDATE_SKELETON)
		for i in job.skins.size():
			job.baked[i] = job.skins[i].bake_mesh_from_current_skeleton_pose(job.baked[i])
			if job.baked[i] == null:
				job.failed = true
				break
			for s in job.baked[i].get_surface_count():
				var arr := job.baked[i].surface_get_arrays(s)
				job.pos.append_array((arr[Mesh.ARRAY_VERTEX] as PackedVector3Array).to_byte_array())
				job.nrm.append_array((arr[Mesh.ARRAY_NORMAL] as PackedVector3Array).to_byte_array())
		job.frame += 1
		if job.frame >= frames:
			job.frame = 0
			job.todo.pop_front()
		if Time.get_ticks_usec() - t0 >= usec:
			break
	return job.todo.is_empty() or job.failed


## The baked places and directions as pictures of half the size, on another thread.
func _press(job: BakeJob) -> void:
	for data in [job.pos, job.nrm]:
		var img := Image.create_from_data(job.width, job.rows, false, Image.FORMAT_RGBF, data)
		img.convert(Image.FORMAT_RGBAH)
		job.pictures.append(img)
	job.pos = PackedByteArray()
	job.nrm = PackedByteArray()


func _materials(job: BakeJob) -> void:
	var m := job.model
	var ptex: Texture2D = null
	var ntex: Texture2D = null
	if job.draw:
		ptex = ImageTexture.create_from_image(job.pictures[0])
		ntex = ImageTexture.create_from_image(job.pictures[1])
		job.pictures.clear()
	for p in job.parts:
		var mat := ShaderMaterial.new()
		var sm := CharShading.source(p.mat)
		var char_shading := sm != null and sm.albedo_texture != null and p.shading \
				and sm.transparency == BaseMaterial3D.TRANSPARENCY_DISABLED
		var face := char_shading and CharShading.is_face(sm)
		mat.set_meta("face", face)
		mat.shader = _shader_for(char_shading, face)
		mat.set_shader_parameter("vat_pos", ptex)
		mat.set_shader_parameter("vat_nrm", ntex)
		mat.set_shader_parameter("vert_offset", p.offset)
		var clips := PackedVector2Array()
		for an in NUMBER:
			clips.append(Vector2(m.anims[an][0], m.anims[an][1]) if m.anims.has(an) else Vector2(0, 1))
		mat.set_shader_parameter("clips", clips)
		mat.set_shader_parameter("draw_range", DRAW_RANGE)
		if char_shading:
			CharShading.set_source_params(mat, sm)
			_char_mats.append(mat)
		elif sm != null:
			mat.set_shader_parameter("albedo_tex", sm.albedo_texture)
			mat.set_shader_parameter("albedo_color", sm.albedo_color)
			mat.set_shader_parameter("roughness", sm.roughness)
			mat.set_shader_parameter("metallic", sm.metallic)
			mat.set_shader_parameter("specular", sm.metallic_specular)
			if sm.emission_enabled:
				mat.set_shader_parameter("emission_color", sm.emission)
				mat.set_shader_parameter("emission_energy", sm.emission_energy_multiplier)
				mat.set_shader_parameter("emission_tex", sm.emission_texture)
				mat.set_shader_parameter("emission_add", sm.emission_operator == BaseMaterial3D.EMISSION_OP_ADD)
		job.mats.append(mat)


## A battle that ends in the middle of a bake waits for the other thread.
func _exit_tree() -> void:
	for n in _jobs:
		if (_jobs[n] as BakeJob).task >= 0:
			WorkerThreadPool.wait_for_task_completion((_jobs[n] as BakeJob).task)
	_jobs.clear()
	_ahead.clear()


## The model's mesh for the crowd shader: rest-pose vertices (the shader replaces them), uvs, vertex colours
## (the characters' baked occlusion), places in the fold textures and the indices of a level of detail.
func _crowd_mesh(parts: Array[Part], mats: Array[ShaderMaterial], level: int) -> ArrayMesh:
	var mesh := ArrayMesh.new()
	for i in parts.size():
		var out := parts[i].arrays.duplicate()
		out[Mesh.ARRAY_BONES] = null
		out[Mesh.ARRAY_WEIGHTS] = null
		out[Mesh.ARRAY_INDEX] = parts[i].meshes[level]
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, out)
		mesh.surface_set_material(i, mats[i])
	return mesh


## The triangles with their corners drawn together within cells of `cell` metres; those that shrink to a line are gone. Corners of
## different colours (places in the palette) stay apart, but not in the painting of a face.
static func _drawn_together(arr: Array, index: PackedInt32Array, cell: float, painted: bool) -> PackedInt32Array:
	var v: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
	var uv: PackedVector2Array = arr[Mesh.ARRAY_TEX_UV]
	var at := {}
	var out := PackedInt32Array()
	for i in range(0, index.size() - 2, 3):
		var c := [0, 0, 0]
		for k in 3:
			var j := index[i + k]
			var q := (v[j] / cell).round()
			var key := Vector4(q.x, q.y, q.z, 0.0 if painted else roundf(uv[j].x * 256.0) * 1024.0 + roundf(uv[j].y * 512.0))
			if not at.has(key):
				at[key] = j
			c[k] = at[key]
		if c[0] != c[1] and c[1] != c[2] and c[0] != c[2]:
			out.append_array(c)
	return out if out.size() >= 3 else index


## The triangles of the coarsest level of detail, among those that the importer generated, that still has `share` of all of them (all of
## them if there is none).
static func _coarsest(r: Raw, full: PackedInt32Array, share: float) -> PackedInt32Array:
	var size := 4 if r.wide else 2
	var pick := PackedByteArray()
	for d in r.lods:
		if d.size() / size >= int(full.size() * share) and (pick.is_empty() or d.size() < pick.size()):
			pick = d
	if pick.is_empty():
		return full
	if r.wide:
		return pick.to_int32_array()
	var out := PackedInt32Array()
	out.resize(pick.size() / 2)
	for i in out.size():
		out[i] = pick.decode_u16(i * 2)
	return out


func _batch(mesh: Mesh, shadows: bool) -> Batch:
	var b := Batch.new()
	b.mm = MultiMesh.new()
	b.mm.transform_format = MultiMesh.TRANSFORM_3D
	b.mm.mesh = mesh
	Settings.batch(b.mm, 64)
	b.mm.visible_instance_count = 0
	b.node = MultiMeshInstance3D.new()
	b.node.multimesh = b.mm
	b.node.layers = CharShading.LAYER   # the characters' layer: blood on the ground never paints them
	b.node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadows \
			else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	b.node.visible = false            # (until somebody stands in it)
	# instances move in the shader: cull the batch as a whole, never by the rest pose
	var r := Rect2(-200.0, -200.0, 400.0, 400.0)
	if Game.level != null and Game.level.get("bounds") is Rect2:
		r = Game.level.get("bounds")
	r = r.grow(40.0)
	b.node.custom_aabb = AABB(Vector3(r.position.x, -20.0, r.position.y), Vector3(r.size.x, 60.0, r.size.y))
	add_child(b.node)
	return b
