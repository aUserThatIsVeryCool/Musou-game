class_name Unit
extends CharacterBody3D
## Base class for every combatant: model + animation handling, hit reactions
## (flinch, knockback, launch/juggle, knockdown, get-up), attacks with timed
## hit frames, crowd separation and death.

signal died(unit: Unit)

enum State { IDLE, MOVE, ATTACK, HIT, AIR, DOWN, GETUP, DEAD, GUARD }

const GRAVITY := 26.0
const FOLEY_RANGE := 13.0       # footsteps are only played for units this close to the hero
const AWE_DIST := 5.4           # metres everybody keeps from a broken boss

## Light on a body that leaves it its shape: the outline flares, the rest only brightens (a flat coat of colour made paper
## cut-outs of people at night). char_fill tells what counts as bright on this stage (CharShading).
const GLOW_SHADER := """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_back, shadows_disabled, fog_disabled;
global uniform vec4 char_fill;
uniform vec3 tint : source_color = vec3(1.0, 0.9, 0.72);
uniform float fill = 0.08;
uniform float edge = 1.4;
void fragment() {
	float rim = 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	ALBEDO = tint * ((fill + edge * rim * rim) * max(dot(char_fill.rgb, vec3(0.333)), 0.35));
}
"""

static var _glow_shader: Shader
static var _flash_mat: ShaderMaterial
static var _loops_done: Dictionary = {}

var team: int = 1  # Game.TEAM_REGIME
var model_name := ""
var display_name := ""
var max_hp := 100.0
var hp := 100.0
var move_speed := 4.5
var radius := 0.45
var weight := 1.0
var size_spread := 0.0   # how far its size may differ from its model's (0.045: up to 4.5 %)
var super_armor := false        # light/heavy hits don't interrupt
var named := false              # show a health bar when engaged
var damage_scale := 1.0         # multiplies the damage this unit takes (comrades: set anew each tick, see Ally.sturdy)
var invuln := false
var dead := false
var broken := false             # out of health, on their knees, waiting for the last blow: nothing hurts them (Finisher)
var puppet := false             # moved by a finisher's film alone: no AI, no physics
var patient := false            # one of many who arrive together: the figure may come later (Muster) ...
var hollow := false             # ... and has not come yet: in line for it, or far off in the crowd, which is drawn without figures
var build := 0.0                # how tall, compared with the model (0: not decided yet)
var rest_time := 3.0            # seconds the body lies there before it sinks
var awe_t := 0.0                # > 0: steps back and stares at a broken boss (awe_at) instead of fighting
var awe_at := Vector3.ZERO
var state := State.IDLE
var state_time := 0.0
var vy := 0.0
var knock := Vector3.ZERO
var move_dir := Vector3.ZERO     # set by the controller (length <= 1)
var extra_vel := Vector3.ZERO    # lunges, dashes
var down_duration := 0.9
var getup_invuln := false
var armored := false             # plate and helmet: blows on it ring (hit_armor), steps clank

var model: Node3D
var anim: AnimationPlayer
var skeleton: Skeleton3D
var meshes: Array[MeshInstance3D] = []
var cur_anim := ""
var attack_name := ""
var attack_len := 1.0
var attack_speed := 1.0
var attack_hits: Array = []
var _hit_i := 0
var _flash := 0.0
var unblockable := false         # the current attack can't be guarded and breaks through armour
var _warn_at := -1.0             # attack time at which the red warning flashes
var _warn_ring := Vector2.ZERO   # (reach, offset) of a slam's red ground ring
var _danger := 0.0
var _danger_mat: ShaderMaterial
var _stun := 0.0
var _hit_alt := false
var _lod_t := 0.0
var anim_rate := 1.0             # per-unit tempo of idle loops, so a crowd never breathes in step
var _lean := Vector2.ZERO        # procedural lean of the model: (forward, sideways)
var lean_scale := 1.0            # how strongly the body leans into acceleration and turns
var wakeful := false             # keeps acting even far from the hero (e.g. a counterattack on the march)
var _prev_hv := Vector3.ZERO
var _prev_yaw := 0.0
var dormant := false
var scripted := false            # keeps acting during cut-scenes
var sinking := false   # corpse sinking into the ground: physics off
var overboard := false # it has gone over the edge of a quay (see the end of this file)
var ground_y := 0.0     # floor height (snipers stand on watchtower platforms)
var last_attacker: Node
var _path: PackedVector3Array = PackedVector3Array()
var _path_i := 0
var _repath := 0.0
var _direct := true
var _direct_t := 0.0
var _foley_near := false         # close enough to the hero for footsteps (refreshed with the LOD)
var _foot_ph := -1.0             # phase of the run cycle last frame (foot contacts at 0 and 0.5)
var _foot_anim := ""             # ... and which cycle it was
## The model hangs under `vis`, which is drawn part of the way between the last two physics steps:
## bodies move 60 times a second, the screen may show 144 frames, and without this the hero shakes.
var vis: Node3D
var _tick_from := Vector3.ZERO   # where the body stood when the last physics step began
var _tick_yaw := 0.0
const SMOOTH_RANGE := 45.0       # units this close to the hero are drawn smoothed
var life: BodyLife               # the head that looks round, the jolt of a blow (near the hero)
var _jar := Vector3.ZERO         # a body that has just been struck shakes: which way and how far ...
var _jar_t := 0.0                # ... for how much longer (real seconds: it goes on while a hit holds time still)
var _fidget := 0.0               # seconds until somebody who stands about does something else than stand
const LIFE_RANGE := 14.0
const JAR := 0.13


func _ready() -> void:
	collision_layer = 2
	collision_mask = 1 | Level.EDGE
	motion_mode = CharacterBody3D.MOTION_MODE_FLOATING
	var lv := Game.level as Level
	_quay = lv if lv != null and is_instance_valid(lv) and lv.deep else null
	add_child(_make_shape())
	hp = max_hp
	if model_name != "":
		if patient and Muster.put_off(self):
			hollow = true
			visible = false
			process_mode = Node.PROCESS_MODE_DISABLED
		else:
			setup_model(model_name)
	Game.register(self)
	_lod_t = randf() * 0.5
	_beats += 1
	_beat = _beats
	_tick_from = global_position
	_tick_yaw = rotation.y


## It is their turn (Muster). Far off they join the crowd at once and need no figure yet; near by they get theirs.
func fall_in() -> void:
	visible = true
	process_mode = Node.PROCESS_MODE_INHERIT
	stand_here()
	var c := Game.crowd_lod()
	if c == null or not c.takes(self):
		dress()


## Gets the figure that was put off.
func dress() -> void:
	if hollow:
		hollow = false
		setup_model(model_name)


func stature() -> float:
	if build == 0.0:
		build = randf_range(1.0 - size_spread, 1.0 + size_spread)
	return build


## Collision shape of the unit. Override for non-human units (vehicles).
func _make_shape() -> CollisionShape3D:
	var shape := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = radius
	cap.height = 1.8
	shape.shape = cap
	shape.position.y = 0.95
	return shape


func setup_model(mname: String) -> void:
	Loader.pulse()   # a stage being built: keep the loading card moving
	model = Game.model(mname).instantiate()
	Uniforms.dress(model, mname)
	CharShading.apply(model)
	if self is Player:
		CharShading.mark_hero(model)
	if vis == null:
		vis = Node3D.new()
		vis.name = "Vis"
		add_child(vis)
	vis.add_child(model)
	model.scale = Vector3.ONE * stature()
	anim = model.find_child("AnimationPlayer", true, false)
	skeleton = model.find_child("Skeleton3D", true, false)
	for m in model.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		meshes.append(mi)
		mi.visibility_range_end = 150.0
	if self is Player:
		(self as Player)._show_part()
	apply_detail()
	FaceLife.add(model, mname, self)
	if life == null and skeleton != null:
		life = BodyLife.add(self)
	_fidget = randf_range(3.0, 14.0)
	anim_rate = randf_range(0.93, 1.07)
	_prev_yaw = rotation.y
	if anim and not _loops_done.has(mname):
		_loops_done[mname] = true
		for an in anim.get_animation_list():
			var meta := Game.anim_meta(mname, an)
			if meta.get("loop", false):
				anim.get_animation(an).loop_mode = Animation.LOOP_LINEAR
	play("idle", 0.0)


## How soon the model gets simpler with the distance (Settings.COARSE).
func apply_detail() -> void:
	var k := Settings.figure_detail(self is Player or named or super_armor)
	for m in meshes:
		if is_instance_valid(m):
			m.lod_bias = k


# --- animation helpers -----------------------------------------------------------

func has_anim(n: String) -> bool:
	return anim != null and anim.has_animation(n)


func play(n: String, blend: float = 0.12, speed: float = 1.0, restart: bool = false) -> void:
	if not has_anim(n):
		return
	var meta := Game.anim_meta(model_name, n)
	var loop: bool = meta.get("loop", false)
	# idle loops run at a slightly personal tempo; locomotion is already paced by move_rate()
	anim.speed_scale = speed * (anim_rate if loop and not meta.has("ground_speed") else 1.0)
	if n == cur_anim and not restart and anim.is_playing():
		return
	if (n == "idle" or n == "idle_low") and not restart and _still_busy():
		anim.speed_scale = _busy_rate
		return   # whoever stands sees the last move through to its end first
	var before := cur_anim
	var phase := -1.0            # from one gait into another: the feet keep step
	if loop and meta.has("ground_speed") and anim.is_playing() and Game.anim_meta(model_name, before).has("ground_speed"):
		phase = fposmod(anim.current_animation_position / maxf(anim.current_animation_length, 0.01), 1.0)
	cur_anim = n
	_busy_rate = anim.speed_scale
	anim.play(n, blend)
	if restart:
		anim.seek(0.0, true)
	elif phase >= 0.0:
		anim.seek(phase * anim.current_animation_length, false)
	elif loop and n == "idle" and before != "" and not Game.anim_meta(model_name, before).get("loop", true):
		anim.seek(0.0, false)    # that ended in the very stance the idle begins with
	elif loop:  # join a loop anywhere in its cycle: no two soldiers step or breathe in unison
		anim.seek(randf() * anim.current_animation_length, false)


var _busy_rate := 1.0


## A blow swings out, a run comes to a stand: such clips run on for a moment after the game has let go of the unit ("clip" is longer
## than "length"). Whoever does nothing else is seen through to the end of it.
func _still_busy() -> bool:
	if cur_anim == "" or anim == null or not anim.is_playing():
		return false
	if cur_anim == "idle_b":
		return true
	var whole := float(Game.anim_meta(model_name, cur_anim).get("clip", 0.0))
	return whole > 0.0 and state == State.IDLE and anim.current_animation_position < whole - 0.03


## Now and then somebody who stands about looks over his shoulder or takes a better hold of his rifle.
func _stand_about(delta: float) -> void:
	_fidget -= delta
	if _fidget <= 0.0:
		_fidget = randf_range(7.0, 18.0)
		if state == State.IDLE and cur_anim == "idle" and has_anim("idle_b"):
			play("idle_b", 0.25)


# --- which clip fits ------------------------------------------------------------------------------

## The one of the clips that this model has (the first of them if it has none).
func _pick(names: Array) -> String:
	var have := names.filter(has_anim)
	return String(have.pick_random()) if not have.is_empty() else String(names[0])


## A blow that pushes towards `dir`: from in front "", from behind "_b", from the left "_l", from the right "_r".
func _side_of(dir: Vector3) -> String:
	var f := -dir.dot(forward())
	var s := -dir.dot(global_basis.x.normalized())
	if absf(s) > absf(f) * 1.15:
		return "_l" if s > 0.0 else "_r"
	return "" if f >= 0.0 else "_b"


## Lying down: on the belly or on the back?
func _face_down() -> bool:
	if skeleton == null:
		return false
	var i := skeleton.find_bone("chest")
	return i >= 0 and (skeleton.global_basis * skeleton.get_bone_global_pose(i).basis).z.y < -0.1


## Gets up from exactly where he lies: struck down or come down after a flight, on his back or on his face.
func _rise_clip() -> String:
	var n := "getup_land" if cur_anim.begins_with("land") or cur_anim == "down" else "getup"
	if cur_anim.ends_with("_f") or not (cur_anim in ["knockdown", "land", "down"]) and _face_down():
		n += "_f"
	return n if has_anim(n) else ("getup_f" if n.ends_with("_f") and has_anim("getup_f") else "getup")


func _tumbling() -> bool:
	return cur_anim.begins_with("air")


## Off his feet: falling, lying or getting up, on his back or on his face.
func _floored_clip() -> bool:
	return cur_anim == "down" or cur_anim.begins_with("knockdown") or cur_anim.begins_with("land") or cur_anim.begins_with("getup")


func _air_clip() -> String:
	return _pick(["air", "air", "air_flip", "air_twist"]) if has_anim("air") else "knockdown"


## Is thrown into the air: off his feet, or up from the ground just as he lies there.
func _fly_up() -> void:
	var c := skeleton.find_bone("chest") if skeleton != null else -1
	if _floored_clip() and c >= 0 and has_anim("air") \
			and (skeleton.global_basis * skeleton.get_bone_global_pose(c).basis).y.normalized().y < 0.45:
		var face := _face_down()
		play("air", 0.12, 1.0, true)
		anim.seek(0.98 if face else 0.22, true)      # (where that tumble has him flat on his face, on his back)
	else:
		play(_air_clip(), 0.08, 1.0, true)


## Comes down after a flight, on whichever side is below.
func _lie_down(blend: float) -> void:
	var n := "land_f" if _face_down() else "land"
	play(n if has_anim(n) else ("down" if has_anim("down") else "knockdown"), blend, 1.0, has_anim(n))


## How somebody dies on his feet: it depends on where the blow came from and how hard it was.
func _death_clip(kind: String, dir: Vector3, force: float) -> String:
	var side := _side_of(dir)
	if side != "":
		var n: String = {"_b": "death_front", "_l": "death_left", "_r": "death_right"}[side]
		if has_anim(n):
			return n
	if kind == "bullet":
		return _pick(["death_knees", "death_head", "death"])
	if kind in ["knockdown", "blast"] or force > 5.5:
		return _pick(["death_thrown", "death_spin", "death_thrown", "death"])
	return _pick(["death", "death_head", "death_spin", "death_knees"])


## Playback rate at which the planted foot of a locomotion cycle keeps pace with the ground
## at `mps` metres per second (no sliding feet), or `fallback` for anims without that data.
func move_rate(n: String, mps: float, fallback: float = 1.0) -> float:
	var gs := float(Game.anim_meta(model_name, n).get("ground_speed", 0.0))
	if gs <= 0.0:
		return fallback
	var sc := model.scale.x if model else 1.0
	return clampf(mps / (gs * sc), 0.45, 1.6)


## Runs at the pace of the unit's current movement.
func play_run(blend: float = 0.15, fallback: float = 1.0) -> void:
	play("run", blend, move_rate("run", move_dir.length() * move_speed, fallback))


var walks_up_to := 2.1       # metres a second; faster than that he runs


## Goes on foot in a direction (move_dir: a share of the unit's speed), whichever way he faces: backing off and sidestepping with
## his eyes in front, a walk when there is no hurry, else a run.
func step_towards(dir: Vector3, blend: float = 0.15) -> void:
	var mps := dir.length() * move_speed
	var f := dir.dot(forward()) * move_speed
	var s := dir.dot(global_basis.x.normalized()) * move_speed
	var n := "run"
	if f < -0.5 * mps and has_anim("backstep"):
		n = "backstep"
	elif absf(s) > 0.75 * mps and mps < 3.6 and has_anim("side_l"):
		n = "side_l" if s > 0.0 else "side_r"
	elif mps < walks_up_to and has_anim("walk"):
		n = "walk"
	var gs := absf(float(Game.anim_meta(model_name, n).get("ground_speed", 0.0)))
	play(n, blend, clampf(mps / (gs * (model.scale.x if model else 1.0)), 0.5, 2.0) if gs > 0.0 else clampf(mps / 4.6, 0.5, 1.4))


func anim_length(n: String) -> float:
	var m := Game.anim_meta(model_name, n)
	return float(m.get("length", 1.0))


# --- orientation ---------------------------------------------------------------------

func forward() -> Vector3:
	return Vector3(sin(rotation.y), 0.0, cos(rotation.y))


func face(dir: Vector3, rate: float, delta: float) -> void:
	if dir.x * dir.x + dir.z * dir.z < 1e-5:
		return
	_turn_to = atan2(dir.x, dir.z)
	_turn_rate = rate
	_turn(minf(delta, _step))


func face_now(dir: Vector3) -> void:
	if dir.x * dir.x + dir.z * dir.z < 1e-5:
		return
	rotation.y = atan2(dir.x, dir.z)
	_turn_rate = 0.0


func _turn(delta: float) -> void:
	rotation.y = lerp_angle(rotation.y, _turn_to, clampf(_turn_rate * delta, 0.0, 1.0))


func flat_to(p: Vector3) -> Vector3:
	var d := p - global_position
	d.y = 0.0
	return d


# --- main loop -----------------------------------------------------------------------
# A hundred soldiers making up their minds is the dearest thing there is in a battle. So they do it at every second step of
# the physics (30 times a second), one half of them at the even and the other half at the odd ones. In between they carry on:
# the same way, the same turn, the same pressing apart. A blow is steered at every step, and whoever has to be exact (the hero,
# bosses, a duel) decides at every step, too.

var think_every := 1             # physics steps from one decision to the next
var _beat := 0                   # which of the steps are this one's
var _thinks := true              # this is one of them
var _unthought := 0.0            # seconds since the last decision
var _step := 1.0 / 60.0          # length of this physics step
var _turn_to := 0.0              # the way he is turning to ...
var _turn_rate := 0.0            # ... and how fast (0: he is not turning)
var _apart := Vector3.ZERO       # what those around him push him aside with (see _separation)
static var _beats := 0


func _physics_process(delta: float) -> void:
	if puppet:
		return
	_step = delta
	_thinks = think_every < 2 or state == State.ATTACK or (Engine.get_physics_frames() + _beat) % think_every == 0
	_tick_from = global_position
	_tick_yaw = rotation.y
	if sinking:
		return
	state_time += delta
	if _flash > 0.0:
		_flash -= delta / maxf(Engine.time_scale, 0.05)   # real time: a slow-motion kill must not hold it white
		if _flash <= 0.0:
			_set_overlay(_danger_mat if _danger > 0.0 else null)
	if _danger > 0.0:
		_danger_glow(delta)
	_lod_t -= delta
	if _lod_t <= 0.0:
		_lod_t = 0.5
		_update_lod()
	if not dead:
		if Game.cinematic and not scripted:
			_hold_still()   # everyone freezes while a cut-scene plays
		elif broken:
			move_dir = Vector3.ZERO
		elif not dormant:
			_unthought += delta
			if _thinks:
				_turn_rate = 0.0
				_tick(_unthought)
				_unthought = 0.0
			elif _turn_rate > 0.0 and state in [State.IDLE, State.MOVE, State.GUARD]:
				_turn(delta)
		_update_state(delta)
		_update_attack()
		if _foley_near:
			_foot_tick()
	_move(delta)
	_update_lean(delta)
	if model and ground_y < 0.5:   # climb the Ministry steps (they have no collision of their own)
		model.position.y = move_toward(model.position.y, Level.step_lift(global_position), 3.0 * delta)


func _process(delta: float) -> void:
	_smooth_visual()
	if _jar_t > 0.0 and vis:         # struck: the body shakes on the spot, even while time stands still for the hit
		_jar_t -= delta / maxf(Engine.time_scale, 0.03)
		if _jar_t > 0.0:
			vis.position += global_basis.inverse() * _jar * (_jar_t / JAR) * sin((JAR - _jar_t) * 118.0)


## How far back to draw the model: the body's place eased back towards where the last physics step
## began, by the part of a step that has not passed yet. A jump of more than 1.5 m (a teleport) shows
## at once.
func _smooth_offset() -> Vector3:
	var d := global_position - _tick_from
	if d.length_squared() > 2.25:
		return Vector3.ZERO
	return d * -(1.0 - Engine.get_physics_interpolation_fraction())


func _smooth_visual() -> void:
	if vis == null:
		return
	var off := _smooth_offset()
	vis.position = global_basis.inverse() * off
	vis.rotation.y = 0.0 if off == Vector3.ZERO else \
			-wrapf(rotation.y - _tick_yaw, -PI, PI) * (1.0 - Engine.get_physics_interpolation_fraction())


## The body's position as the player sees it (HUD markers and the camera follow this).
func visual_origin() -> Vector3:
	return global_position + (_smooth_offset() if is_processing() else Vector3.ZERO)


## It has been carried here: the smoothing starts from this place.
func stand_here() -> void:
	_tick_from = global_position
	_tick_yaw = rotation.y


## Turns the smoothing on near the hero and off further away (it costs a little every frame).
func set_smoothing(on: bool) -> void:
	if on == is_processing():
		return
	set_process(on)
	if not on and vis:
		vis.transform = Transform3D.IDENTITY


## Leans the whole body into acceleration and banks it into turns while moving.
func _update_lean(delta: float) -> void:
	if model == null or dormant or delta <= 0.0:
		return
	var hv := Vector3(velocity.x, 0.0, velocity.z)
	var target := Vector2.ZERO
	if not dead and state == State.MOVE:
		var acc := (hv - _prev_hv) / delta
		var yaw_rate := wrapf(rotation.y - _prev_yaw, -PI, PI) / delta
		var spd := hv.length()
		target.x = clampf(acc.dot(forward()) * 0.01 + spd * 0.005, -0.1, 0.14)
		target.y = clampf(-yaw_rate * spd * 0.02, -0.18, 0.18)
	_lean = _lean.lerp(target * lean_scale, 1.0 - exp(-7.0 * delta))
	model.rotation.x = _lean.x
	model.rotation.z = _lean.y
	_prev_hv = hv
	_prev_yaw = rotation.y


func _hold_still() -> void:
	move_dir = Vector3.ZERO
	if state == State.MOVE:
		state = State.IDLE
		play("idle", 0.25)


## Controller logic (player input / AI). Override.
func _tick(_delta: float) -> void:
	pass


func _update_lod() -> void:
	if Game.player == null or not is_instance_valid(Game.player) or self == Game.player:
		return
	var d2 := global_position.distance_squared_to(Game.player.global_position)
	set_smoothing(not crowd and d2 < SMOOTH_RANGE * SMOOTH_RANGE)
	_foley_near = not crowd and d2 < FOLEY_RANGE * FOLEY_RANGE and Sfx.foley_slot(self, d2)
	if life != null:
		_look_about(d2)
	var c := Game.crowd_lod()
	if c != null and c.can_batch(self):
		if c.far(global_position) and _crowd_ready():
			c.demote(self)   # hands the unit over to the cheap crowd simulation (Crowd)
		return
	var d := global_position.distance_to(Game.player.global_position)
	var pal := Game.pal()
	if pal != null:
		d = minf(d, global_position.distance_to(pal.global_position))
	var should_sleep := d > 95.0 and not wakeful and state in [State.IDLE, State.MOVE]
	if should_sleep != dormant:
		dormant = should_sleep
		if anim:
			anim.active = not dormant
		if dormant:
			move_dir = Vector3.ZERO


## Near the hero, heads turn to whoever they are dealing with.
func _look_about(d2: float) -> void:
	var on := d2 < LIFE_RANGE * LIFE_RANGE and not dead and not crowd and not broken and state in [State.IDLE, State.MOVE, State.GUARD, State.ATTACK]
	life.at = _eyes_on() if on else Vector3.INF
	if on and not life.active:
		life.active = true
	elif not on and life.active and not life.busy():
		life.active = false


## What this one keeps an eye on (a place in the world, INF: nothing in particular). Override.
func _eyes_on() -> Vector3:
	return Vector3.INF


func _update_state(delta: float) -> void:
	match state:
		State.HIT:
			_stun -= delta
			if _stun <= 0.0:
				_to_idle()
		State.DOWN:
			if state_time >= down_duration:
				state = State.GETUP
				state_time = 0.0
				if getup_invuln:
					invuln = true
				play(_rise_clip(), 0.15, 1.0, true)
		State.GETUP:
			if state_time >= anim_length("getup") * 0.95:
				if getup_invuln:
					invuln = false
				_to_idle()


func _to_idle() -> void:
	unblockable = false
	_warn_at = -1.0
	state = State.IDLE
	state_time = 0.0
	play("idle", 0.2)


func _move(delta: float) -> void:
	var hv := Vector3.ZERO
	if not dead and (state == State.IDLE or state == State.MOVE):
		hv = _walk_velocity(move_dir * move_speed, delta)
	else:
		_walk_velocity(Vector3.ZERO, 1.0)
	hv += extra_vel + knock
	var floor_y := ground_y if _quay == null or ground_y > 1.0 else _quay_floor()
	if overboard:
		hv = _drop_in(hv, delta)
		if sinking:
			return
	var grounded := (position.y <= floor_y + 0.001 or is_on_floor()) and vy <= 0.0
	knock = knock.move_toward(Vector3.ZERO, (16.0 if grounded else 3.0) * delta)
	if not dead and not dormant and not broken and not overboard:
		if _thinks:
			_apart = _separation()
		hv += _apart
	if ground_y > 1.0 and not dead:  # perched on a watchtower platform: nothing pushes it off sideways
		hv = Vector3.ZERO
		knock = Vector3.ZERO
	if not grounded or state == State.AIR:
		vy -= GRAVITY * delta
	velocity = Vector3(hv.x, vy, hv.z)
	if velocity.length_squared() > 1e-6:
		move_and_slide()
	# came down on the ground, or on something standing on it (sandbags, a crate, a tower platform).
	# Floating motion never reports a floor, so look for a collision that faces up.
	var on_thing := false
	if vy < 0.0 and position.y > floor_y + 0.001:
		for i in get_slide_collision_count():
			if get_slide_collision(i).get_normal().y > 0.6:
				on_thing = true
				break
	if position.y <= floor_y or on_thing:
		if not on_thing:
			position.y = floor_y
		if vy < 0.0:
			var impact := vy
			vy = 0.0
			if state == State.AIR or (dead and impact < -1.5):
				_on_land(impact)
			elif dead and _tumbling():
				_lie_down(0.1)   # a short drop: no dust, it just ends lying down


## The velocity of walking for the one asked for. Override for somebody who takes a moment to get going.
func _walk_velocity(want: Vector3, _delta: float) -> Vector3:
	return want


# --- the edge of a quay --------------------------------------------------------------------------
# Where there is water (or a gorge) beside the paving (Level.deep), the brink - a physics layer of its own - holds back whoever walks,
# but not whoever is thrown: he goes over it, falls and drowns.

const THROWN := 3.5              # m/s: a blow this hard carries a soldier over the edge
var _quay: Level                 # the level, if there is water in it
var _held := true                # the brink holds this one back at the moment


## Whether this one can end up in the water at all. Override.
func _can_fall() -> bool:
	return false


## The height it comes down on: the paving, or the bottom of the harbour, or of the gorge.
func _quay_floor() -> float:
	if overboard:
		return _quay.depth_at(position)
	var loose := _can_fall() and (dead or state == State.AIR or knock.length_squared() > THROWN * THROWN)
	if _held == loose:
		_held = not loose
		collision_mask = (1 | Level.EDGE) if _held else 1
	if position.y + minf(vy, 0.0) * 0.03 > 0.3 or not _quay.over_water(position):
		return ground_y
	if not _can_fall():
		var p := _quay.ashore(global_position)   # it has no business there (a film that ended beyond the edge)
		global_position = Vector3(p.x, global_position.y, p.z)
		return ground_y
	if position.y <= 0.02 or dead:
		overboard = true
		if not dead and state != State.AIR:
			state = State.AIR
			state_time = 0.0
			play(_air_clip(), 0.15, 1.0, true)
	return _quay.depth_at(position)


## On the way down: clear of the quay wall, then into the water, or down the gorge.
func _drop_in(hv: Vector3, delta: float) -> Vector3:
	if _quay.chasm(position):
		if position.y < -2.4:
			_go_down(hv)
			return Vector3.ZERO
	elif position.y < Sea.LEVEL + 0.35:
		_go_under()
		return Vector3.ZERO
	var nxt := position + hv * (delta + 0.12)
	if position.y < 0.0 and not _quay.over_water(nxt):
		knock = Vector3.ZERO
		return Vector3.ZERO
	return hv


func _go_under() -> void:
	Fx.plunge(global_position, 1.0)
	_lost_below()
	create_tween().tween_property(self, "position:y", Level.DROWNED, 1.5).set_ease(Tween.EASE_IN)


## Down the gorge: lost at once, and for a while yet one sees them fall and turn over.
func _go_down(hv: Vector3) -> void:
	_lost_below()
	var from := position
	var v := Vector3(hv.x * 0.7, minf(vy, -1.0), hv.z * 0.7).limit_length(14.0)
	var h := from.y - Level.ABYSS
	var secs := (v.y + sqrt(v.y * v.y + 2.0 * GRAVITY * h)) / GRAVITY
	var spin := Vector3(randf_range(1.2, 2.6) * (1.0 if randf() < 0.5 else -1.0), randf_range(-0.8, 0.8), randf_range(-1.5, 1.5))
	var base := model.transform if model else Transform3D()
	var middle := Vector3(0, 0.95, 0)
	var t := create_tween()
	t.tween_method(func(k: float):
		position = from + Vector3(v.x * k, v.y * k - 0.5 * GRAVITY * k * k, v.z * k)
		if model:
			model.transform = Transform3D(Basis(), middle) * Transform3D(Basis(spin.normalized(), spin.length() * k * 0.6), Vector3.ZERO) \
					* Transform3D(Basis(), -middle) * base, 0.0, secs, secs)
	t.tween_callback(func(): Fx.landed_below(global_position))


## It is gone: whoever struck last gets it, and the battle counts it.
func _lost_below() -> void:
	sinking = true
	velocity = Vector3.ZERO
	if is_instance_valid(Game.battle) and Game.battle.has_method("went_under"):
		Game.battle.went_under(self)
	if not dead:
		var by: Unit = last_attacker if is_instance_valid(last_attacker) and last_attacker is Unit else null
		var h := {"damage": hp + 1.0, "kind": "knockdown", "dir": Vector3.DOWN, "source": by, "no_finisher": true, "water": true,
			"drowned": true, "guard_break": true}
		hp = 0.0
		_on_damaged(h)
		_die(h, Vector3.ZERO)


func _separation() -> Vector3:
	return Game.pressing(self)


# --- attacks ---------------------------------------------------------------------------

func start_attack(n: String, speed: float = 1.0, blend: float = 0.08) -> void:
	state = State.ATTACK
	state_time = 0.0
	attack_name = n
	attack_speed = speed
	var meta := Game.anim_meta(model_name, n)
	attack_hits = meta.get("hits", []).duplicate()
	attack_len = float(meta.get("length", 1.0))
	_hit_i = 0
	unblockable = false
	_warn_at = -1.0
	play(n, blend, speed, true)


## Makes the attack just started unblockable (no guard stops it and it breaks through armour). A red
## flash warns `lead` real seconds before its first blow; ring > 0 also marks a slam's reach.
func mark_unblockable(lead: float = 0.5, ring: float = 0.0, ring_offset: float = 0.0) -> void:
	unblockable = true
	_warn_ring = Vector2(ring, ring_offset)
	var first := float(attack_hits[0]) if attack_hits.size() > 0 else 0.0
	_warn_at = maxf(0.0, first - lead * attack_speed)
	if attack_hits.is_empty():
		warn_danger(lead)


## The red flash itself (also for attacks without hit frames, such as charges and rams).
func warn_danger(lead: float) -> void:
	_warn_at = -1.0
	var h := 1.75 * (model.scale.y if model else 1.0)
	Fx.danger_flash(self, lead, h, _warn_ring.x, _warn_ring.y)
	_warn_ring = Vector2.ZERO
	if Sfx.stream("danger") != null:
		Sfx.play("danger", global_position + Vector3(0, h, 0), 2.0, 1.0, 0.04, 0.0)
	else:
		Sfx.play("clang", global_position + Vector3(0, h, 0), 1.0, 1.9, 0.03, 0.0)
	if _danger_mat == null:
		_danger_mat = _glow_material()
	_danger = maxf(lead, 0.25)
	_danger_glow(0.0)
	_set_overlay(_danger_mat)


## The body glows red, pulsing, until the blow lands.
func _danger_glow(delta: float) -> void:
	_danger -= delta
	if _danger <= 0.0 or dead:
		_danger = 0.0
		if _flash <= 0.0:
			_set_overlay(null)
		return
	var pulse := 0.5 + 0.5 * sin(state_time * 28.0)
	_danger_mat.set_shader_parameter(&"tint", Settings.danger_color())
	_danger_mat.set_shader_parameter(&"fill", 0.12 + 0.12 * pulse)
	_danger_mat.set_shader_parameter(&"edge", 1.2 + 1.2 * pulse)


## A dodge through, or just out of, a red-flash blow counts as an evade (time slows, counter).
func _near_miss(reach: float) -> void:
	var pl := Game.player as Player
	if pl == null or not is_instance_valid(pl) or pl.dead or pl == self:
		return
	if pl.state == State.ATTACK and pl.attack_name == "dodge" and pl.invuln \
			and flat_to(pl.global_position).length() < reach + 2.0:
		pl._evaded()


func _clear_danger() -> void:
	unblockable = false
	_warn_at = -1.0
	if _danger > 0.0:
		_danger = 0.0
		if _flash <= 0.0:
			_set_overlay(null)


func attack_t() -> float:
	return state_time * attack_speed


func _update_attack() -> void:
	if state != State.ATTACK:
		return
	var t := attack_t()
	if _warn_at >= 0.0 and t >= _warn_at:
		warn_danger(maxf((float(attack_hits[0]) - t) / maxf(attack_speed, 0.01), 0.2) if attack_hits.size() > 0 else 0.4)
	while _hit_i < attack_hits.size() and t >= float(attack_hits[_hit_i]):
		var i := _hit_i
		_hit_i += 1
		_on_attack_hit(attack_name, i)
		if state != State.ATTACK:
			return
	if t >= attack_len:
		_on_attack_end(attack_name)


func _on_attack_hit(_n: String, _i: int) -> void:
	pass


func _on_attack_end(_n: String) -> void:
	extra_vel = Vector3.ZERO
	_to_idle()


# --- taking damage ------------------------------------------------------------------------

## h: damage, kind ("light", "heavy", "launch", "knockdown", "blast", "bullet"),
## dir (knockback direction), force, lift, source, guard_break
## Returns 1 if damage was dealt, 0 if ignored, -1 if blocked.
func take_hit(h: Dictionary) -> int:
	if dead or invuln or broken or puppet:
		return 0
	wake()
	if hollow:                       # (still in line)
		return 0
	hurt_t = Game.battle_time
	if not is_instance_valid(h.get("source")):
		h["source"] = null   # whoever fired this has left the battle since
	var dir: Vector3 = h.get("dir", -forward())
	dir.y = 0.0
	dir = dir.normalized() if dir.length() > 0.01 else -forward()
	if _try_block(h, dir):
		knock += dir * 2.5 / weight
		return -1
	var dmg: float = h.get("damage", 10.0) * damage_scale
	hp -= dmg
	last_attacker = h.get("source")
	if h.get("kind", "light") != "burn":
		_flash_hit()   # fire and gas tick constantly: a flash on every tick would make crowds flicker white
		_jar = dir * clampf(0.025 + float(h.get("force", 3.0)) * 0.006, 0.03, 0.08)
		_jar_t = JAR
	_on_damaged(h)
	Gore.on_hit(self, h, dir)
	if hp <= 0.0:
		hp = 0.0
		if not Finisher.claim(self, h, dir):
			_die(h, dir)
		return 1
	_react(String(h.get("kind", "light")), dir, h)
	return 1


func _try_block(_h: Dictionary, _dir: Vector3) -> bool:
	return false


func _on_damaged(_h: Dictionary) -> void:
	pass


func _react(kind: String, dir: Vector3, h: Dictionary) -> void:
	var force: float = float(h.get("force", 3.0)) / weight
	var lift: float = float(h.get("lift", 7.0))
	if overboard:
		return
	if kind == "burn":  # flames: damage without flinching
		knock += dir * 0.6
		return
	if state == State.AIR or position.y > ground_y + 0.05:  # juggle
		vy = maxf(vy, lift * 0.55 if kind != "blast" else lift)
		knock = dir * force * 0.6
		return
	if state == State.DOWN or state == State.GETUP:
		if kind == "launch" or kind == "blast":
			_launch(dir, lift, force)
		return
	if super_armor and kind in ["light", "heavy", "bullet"] and not h.get("unblockable", false):
		knock += dir * force * 0.15
		if life != null and is_processing():
			life.jolt(dir, 1.0 if kind == "heavy" else 0.6)   # he takes it without stopping, but he feels it
		return
	match kind:
		"launch", "blast":
			_launch(dir, lift, force)
		"knockdown":
			_knockdown(dir, force)
		"heavy":
			_stagger(dir, force * 1.4, 0.5)
		_:
			_stagger(dir, force, 0.32)


func _interrupt() -> void:
	extra_vel = Vector3.ZERO
	_clear_danger()


func _stagger(dir: Vector3, force: float, stun: float) -> void:
	_interrupt()
	state = State.HIT
	state_time = 0.0
	_stun = stun
	knock = dir * force
	_hit_alt = not _hit_alt
	var n := "hit" + _side_of(dir)
	if n == "hit" and _hit_alt or not has_anim(n):
		n = "hit2" if _hit_alt and has_anim("hit2") else "hit"
	play(n, 0.05, 1.0, true)


func _launch(dir: Vector3, lift: float, force: float) -> void:
	_interrupt()
	state = State.AIR
	state_time = 0.0
	vy = lift
	position.y = maxf(position.y, ground_y + 0.02)
	knock = dir * force * 0.5
	if not self is Player and not _floored_clip():
		face_now(-dir)           # he goes over backwards, away from the blow
	_fly_up()


func _knockdown(dir: Vector3, force: float) -> void:
	_interrupt()
	state = State.DOWN
	state_time = 0.0
	down_duration = anim_length("knockdown") + 0.6
	knock = dir * force
	play("knockdown_f" if has_anim("knockdown_f") and _side_of(dir) == "_b" else "knockdown", 0.06, 1.0, true)
	_body_sfx(0.4)


func _on_land(impact: float) -> void:
	# a body torn apart by a blast is hidden: only its flying pieces land, with their own sound
	if not dead or model == null or model.visible:
		Fx.dust(global_position, 0.8)
		if impact < -3.0:
			_body_sfx(0.0, clampf((-impact - 8.0) * 0.4, -4.0, 2.0))
	if dead:
		# a body thrown by the killing blow comes to rest lying down, not frozen in the falling pose
		if _tumbling():
			_lie_down(0.08)
		return
	state = State.DOWN
	state_time = 0.0
	down_duration = 0.8
	_lie_down(0.08)


func _die(h: Dictionary, dir: Vector3) -> void:
	dead = true
	_interrupt()
	Game.unregister(self)
	collision_layer = 0
	var kind := String(h.get("kind", "light"))
	var force: float = float(h.get("force", 3.0)) / weight
	knock = dir * maxf(force, 2.5) * 1.2
	if overboard:
		pass   # falling, or in the water already
	elif state == State.AIR or position.y > ground_y + 0.05 or kind in ["launch", "blast"]:
		vy = maxf(vy, float(h.get("lift", 7.0)) * (1.0 if kind == "blast" else 0.6))
		position.y = maxf(position.y, ground_y + 0.02)
		if not self is Player and dir != Vector3.ZERO and state != State.AIR and not _floored_clip():
			face_now(-dir)
		if not _tumbling() or state != State.AIR:
			if has_anim("air"):
				_fly_up()
			else:
				play("death", 0.08, 1.0, true)
	elif state == State.DOWN:
		pass
	else:
		play(_death_clip(kind, dir, force), 0.08, 1.0, true)
		_body_sfx(0.55)
	state = State.DEAD
	state_time = 0.0
	_on_death(h)
	if not h.get("finisher", false):   # a finisher has shown it all already
		Gore.on_death(self, h, dir)
		if Gore.level() >= 2:
			Dismember.on_death(self, h, dir)
	died.emit(self)
	_fade_out()


func _on_death(_h: Dictionary) -> void:
	pass


## Whether the regime has lost sight of this one (the Nobody among his old comrades).
func unseen() -> bool:
	return false


## Out of health, but the last blow is still to come (Finisher): called as they break. Override to call off
## whatever the unit was doing.
func _on_broken() -> void:
	pass


## A boss lies beaten close by: backs away to a few metres and stares. Returns true while that lasts.
func _awed(delta: float) -> bool:
	if awe_t <= 0.0:
		return false
	awe_t -= delta
	if not state in [State.IDLE, State.MOVE, State.GUARD]:
		return false
	var to := flat_to(awe_at)
	face(to, 6.0, delta)
	if to.length() < AWE_DIST:
		move_dir = -to.normalized() * 0.5
		state = State.MOVE
		if has_anim("backstep"):
			play("backstep", 0.15, clampf(0.5 * move_speed / 1.62, 0.6, 2.0))
		else:
			play_run(0.2, 0.5)
	else:
		move_dir = Vector3.ZERO
		state = State.IDLE
		play("idle", 0.25)
	return true


func _fade_out() -> void:
	await get_tree().create_timer(rest_time, false).timeout
	if not is_instance_valid(self):
		return
	if position.y > ground_y + 0.01:
		await get_tree().create_timer(1.0, false).timeout
	if _tumbling():
		_lie_down(0.15)
	sinking = true
	var t := create_tween()
	t.tween_property(self, "position:y", position.y - 1.2, 1.6)
	t.tween_callback(queue_free)


func heal(amount: float) -> void:
	if dead:
		return
	hp = minf(max_hp, hp + amount)


# --- foley ---------------------------------------------------------------------------------------------

## Footsteps from the locomotion cycle itself: the generated run and walk cycles plant the left foot at
## the start of the loop and the right one half-way (see tools/gen_characters.py), so a step sounds when
## the playback crosses phase 0 or 0.5 - in time with the feet at any playback speed.
func _foot_tick() -> void:
	if state != State.MOVE or anim == null or not anim.is_playing() or position.y > ground_y + 0.05:
		_foot_ph = -1.0
		return
	var n := anim.current_animation
	var length := anim.current_animation_length
	if n != _foot_anim or length <= 0.0 or not Game.anim_meta(model_name, n).has("ground_speed"):
		_foot_anim = n   # a new cycle (it starts anywhere in its loop): wait for its next foot contact
		_foot_ph = -1.0
		return
	var ph := fposmod(anim.current_animation_position / length, 1.0)
	if _foot_ph >= 0.0:
		var d := ph - _foot_ph
		if d < -0.5:
			d += 1.0   # wrapped round the end of the loop
		# only a plain step forward through the cycle counts (not a jump back or a seek)
		if d > 0.0 and d < 0.35 and (_foot_ph + d >= 1.0 or (_foot_ph < 0.5 and _foot_ph + d >= 0.5)):
			_footstep()
	_foot_ph = ph


## One footstep. Override for a different gait (paws) or volume.
func _footstep() -> void:
	Sfx.footstep(self, armored, false, -4.0)


## The body hits the ground (now, or `delay` seconds into a fall).
func _body_sfx(delay: float = 0.0, vol_db: float = 0.0) -> void:
	var ev := _body_event()
	if ev != "":
		Sfx.later(delay, ev, global_position + Vector3(0, 0.3, 0), vol_db, 1.0, self == Game.player)


## Which bodyfall event: soldiers carry kit that rattles ("" = none: barrels, vehicles). Override.
func _body_event() -> String:
	return "bodyfall_gear"


## What a blow stopped by this unit's guard sounds like (see Combat.melee). Override.
func block_event() -> String:
	return "parry"


# --- hit flash --------------------------------------------------------------------------------

func _flash_hit() -> void:
	if Game.film:
		return   # white figures in slow motion
	if _flash_mat == null:
		_flash_mat = _glow_material()
	_flash = 0.08
	_set_overlay(_flash_mat)


static func _glow_material() -> ShaderMaterial:
	if _glow_shader == null:
		_glow_shader = Shader.new()
		_glow_shader.code = GLOW_SHADER
	var m := ShaderMaterial.new()
	m.shader = _glow_shader
	return m


func _set_overlay(mat: Material) -> void:
	if mat == null:
		mat = _resting_overlay()
	for m in meshes:
		if is_instance_valid(m):
			m.material_overlay = mat


## What lies over the body when nothing glows on it (the hero's silhouette through a crowd). Override.
func _resting_overlay() -> Material:
	return null


# --- navigation -------------------------------------------------------------------------------

## Steers towards `goal`: straight line when nothing is in the way, otherwise
## follows an A* path over the level's navigation grid - and round whatever he runs into on the way.
func nav_move(goal: Vector3, speed_mult: float, delta: float) -> void:
	if _rest_t > 0.0:
		_rest_t -= delta
		if goal.distance_squared_to(_rest_goal_at) < 2.0:
			move_dir = Vector3.ZERO   # there is no getting there, and he stands as near as he can
			return
		_rest_t = 0.0
	_head_for(goal, speed_mult, delta)
	if _hug_side != 0.0 or get_slide_collision_count() > 0:
		_round_wall(goal, delta)
		# nobody can stand where he wants to go (in a wall, over the water), or no way leads there: he does not
		# follow the wall away from it for that, but waits at the nearest point and tries again in a while
		var far := flat_to(goal).length()
		_hug_near = minf(_hug_near, far)
		if far > _hug_near + 2.0 and _in_vain(goal):
			_rest_t = randf_range(1.0, 2.0)
			_rest_goal_at = goal
			_hug_side = 0.0
			_hug_t = 0.0
			_hug_near = INF
			move_dir = Vector3.ZERO
	else:
		_hug_near = INF


func _in_vain(goal: Vector3) -> bool:
	if Game.level == null or not _direct and _path_i < _path.size():
		return false   # still on his way
	return not Game.level.is_open(goal) or not _direct and _path.is_empty()


func _head_for(goal: Vector3, speed_mult: float, delta: float) -> void:
	var to := flat_to(goal)
	if to.length() < 0.3:
		move_dir = Vector3.ZERO
		return
	var lvl = Game.level
	_direct_t -= delta
	_repath -= delta
	if lvl == null:
		move_dir = to.normalized() * speed_mult
		return
	if _direct_t <= 0.0:
		_direct_t = randf_range(0.35, 0.6)
		_direct = lvl.line_clear(global_position, goal)
	if _direct:
		_path = PackedVector3Array()
		move_dir = to.normalized() * speed_mult
		return
	if _repath <= 0.0 or _path.is_empty() or _path_i >= _path.size():
		_repath = randf_range(1.0, 1.6)
		_path = lvl.find_path(global_position, goal)
		_path_i = 0
	while _path_i < _path.size() and flat_to(_path[_path_i]).length() < 1.3:
		_path_i += 1
	if _path_i >= _path.size():
		move_dir = to.normalized() * speed_mult
		return
	move_dir = flat_to(_path[_path_i]).normalized() * speed_mult


# The cells of the grid are 2 m wide and know nothing of shoulders: who cuts a corner runs into the wall there, and
# the engine lets nobody slide along a wall that he meets almost head-on - he would stand there running on the spot.
# So whoever is held up walks along the wall, towards the side his way leads to, and keeps to that side until he is
# round it (out of a dead corner, too).
const HUG_STEP := 0.22           # seconds along the wall before the way ahead is tried again (more, if that got him nowhere)
const HUG_FORGET := 0.7          # seconds without a wall in the way: he is round it
const HUG_GIVE_UP := 5.0         # seconds on one side without getting round: the other side, then
var _hug_dir := Vector3.ZERO     # the way along the wall ...
var _hug_t := 0.0                # ... for so much longer
var _hug_side := 0.0             # the side he has chosen (+1 or -1; 0: nothing in the way)
var _hug_for := 0.0              # how long he has been trying it
var _hug_free := 0.0             # how long nothing has held him up
var _hug_len := HUG_STEP         # how far along the wall he goes at a time
var _hug_look := 0.0             # once a second he looks whether he has got anywhere ...
var _hug_from := Vector3.ZERO    # ... since here
var _hug_near := INF             # the nearest he has been to his goal meanwhile
var _wedged := 0.0               # how long he has not moved at all although he wants to
var _rest_t := 0.0               # he has given up for so long ...
var _rest_goal_at := Vector3.ZERO   # ... on getting there


func _round_wall(goal: Vector3, delta: float) -> void:
	var pace := move_dir.length()
	if pace < 0.05:
		return
	_hug_t -= delta
	var way := _hug_dir if _hug_t > 0.0 else move_dir / pace
	var step := pace * move_speed * _step
	if get_slide_collision_count() > 0 and get_position_delta().length() < step * 0.2:
		_wedged += delta
		if _wedged > 0.5:   # caught in a gap too narrow for him: out of it, anywhere
			_wedged = 0.0
			_hug_dir = -way.rotated(Vector3.UP, randf_range(-1.2, 1.2))
			_hug_t = 0.6
			move_dir = _hug_dir * pace
			return
	else:
		_wedged = maxf(_wedged - delta, 0.0)
	if _hug_side != 0.0:
		_hug_look += delta
		if _hug_look > 0.8:   # to and fro between a wall and a crate: farther along it next time, then the other way
			if flat_to(_hug_from).length() < 0.8:
				if _hug_len > 0.5:
					_hug_side = -_hug_side
					_hug_for = 0.0
				_hug_len = minf(_hug_len * 2.2, 1.1)
			_hug_look = 0.0
			_hug_from = global_position
	var n := _held_by(way, step)
	if n == Vector3.ZERO:
		if _hug_t > 0.0:
			move_dir = _hug_dir * pace
			_hug_for += delta
		else:
			_hug_free += delta
			if _hug_free > HUG_FORGET:
				_hug_side = 0.0
		return
	if flat_to(goal).length() < 1.6:
		move_dir = Vector3.ZERO   # as near as one can get
		return
	_hug_free = 0.0
	_hug_for += delta
	var along := Vector3(n.z, 0.0, -n.x)
	if _hug_side == 0.0:
		var lean := along.dot(move_dir) / pace
		_hug_side = signf(lean) if absf(lean) > 0.02 else (1.0 if randf() < 0.5 else -1.0)
		_hug_for = 0.0
		_hug_len = HUG_STEP
		_hug_look = 0.0
		_hug_from = global_position
	elif _hug_for > HUG_GIVE_UP:
		_hug_side = -_hug_side
		_hug_for = 0.0
	_hug_dir = along * _hug_side
	_hug_t = _hug_len
	move_dir = _hug_dir * pace


## A step straight along `way` (a share of the walking speed) without looking for a path: backing off, giving
## ground. With a wall behind him he goes along it.
func step_off(way: Vector3, delta: float) -> void:
	move_dir = way
	if _hug_side != 0.0 or get_slide_collision_count() > 0:
		_round_wall(global_position + way * 10.0, delta)


## Whether a wall keeps him from getting on the way he is going.
func held_up() -> bool:
	var pace := move_dir.length()
	return pace > 0.05 and get_slide_collision_count() > 0 \
			and _held_by(move_dir / pace, pace * move_speed * _step) != Vector3.ZERO


## The wall (its normal, flat) that keeps this one from getting on along `way`, of which he wanted to cover `step`
## metres in the last physics step. Zero if there is none, or if he slides along it well enough.
func _held_by(way: Vector3, step: float) -> Vector3:
	var worst := -0.25
	var out := Vector3.ZERO
	for i in get_slide_collision_count():
		var n := get_slide_collision(i).get_normal()
		if absf(n.y) > 0.6:
			continue
		var against := n.dot(way)
		if against < worst:
			worst = against
			out = n
	if out == Vector3.ZERO or get_position_delta().dot(way) > step * 0.4:
		return Vector3.ZERO
	out.y = 0.0
	return out.normalized()


# --- crowd level of detail -----------------------------------------------------------------------------
# Far from the hero, a unit that is only standing about or marching leaves the per-frame simulation:
# Crowd updates it a few times a second and draws it as one instance of a batched, pre-baked
# animation (see crowd.gd). Anything that makes it matter again hands it straight back (wake()).

var crowd := false               # simulated and drawn by Crowd right now
var hurt_t := -100.0             # Game.battle_time of the last blow taken
var crowd_anim := "idle"         # crowd mode: baked animation shown ...
var crowd_cps := 0.0             # ... its cycles per second
var crowd_ph := 0.0              # ... its phase (0..1) at crowd_t0
var crowd_speed := 0.0           # ... metres per second along the facing
var crowd_t0 := 0.0              # Crowd.time of the last update
var crowd_next := 0.0            # Crowd.time of the next update
var crowd_fight := false         # set by crowd_think: trading blows with a crowd foe
var crowd_face := Vector3.ZERO   # set by crowd_think: where to look while standing
var crowd_batch: Object = null   # Crowd bookkeeping: batch, slot and data of the instance
var crowd_slot := -1
var crowd_size := 1.0
var crowd_lift := 0.0            # up on steps
var crowd_xf := Transform3D()
var crowd_data := Color()
var _path_goal := Vector3.INF


## Hands the unit back to the full simulation right away (a blow, a cut-scene focus, a script that
## needs it to act now). Safe to call on any unit, crowd or not.
func wake() -> void:
	if crowd and Game.crowd != null and is_instance_valid(Game.crowd):
		Game.crowd.promote(self)


func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE and crowd and Game.crowd != null and is_instance_valid(Game.crowd):
		Game.crowd.drop(self)


## Whether this kind of unit may ever be simulated as part of the crowd. Override.
func _crowd_allowed() -> bool:
	return (model != null or hollow) and not named and not super_armor and not scripted and ground_y < 0.5


## Whether the unit may leave the full simulation now (it is far enough away): on its feet and not
## reeling from a blow. A far-off swing is simply called off: the fight goes on in the crowd.
func _crowd_ready() -> bool:
	if dead or sinking or not state in [State.IDLE, State.MOVE, State.ATTACK, State.GUARD] or not _crowd_allowed():
		return false
	if position.y > ground_y + 0.02 or vy != 0.0 or knock.length_squared() > 0.04:
		return false
	return Game.battle_time - hurt_t > 1.5


## Called by Crowd as the unit joins the crowd: calls off what it was doing. Override to tidy up more.
func _crowd_enter() -> void:
	_interrupt()
	if state == State.ATTACK:
		state = State.IDLE


## Crowd-mode controller, called a few times a second by Crowd with the seconds since the last
## call: sets move_dir, state (IDLE / MOVE / GUARD = cheering), crowd_face and crowd_fight.
## Returns true if the unit must go back to the full simulation. Override.
func crowd_think(_dt: float) -> bool:
	move_dir = Vector3.ZERO
	return false


## Damage per second this unit deals in an abstract fight between crowd units. Override.
func crowd_dps() -> float:
	return 0.0


## A blow in an abstract fight between crowd units: just lost health, no reaction. The killing blow
## goes through the full simulation (death animation, KO, outpost and mission bookkeeping).
func crowd_damage(amount: float, source: Unit) -> void:
	if dead or invuln:
		return
	amount *= damage_scale
	if hp > amount:
		hp -= amount
		last_attacker = source
		_on_crowd_hurt(source)
		return
	var dir := -forward()
	if is_instance_valid(source):
		dir = -flat_to(source.global_position)
	take_hit({"damage": amount + 1.0, "kind": "light", "dir": dir, "force": 2.5, "source": source,
		"guard_break": true})


func _on_crowd_hurt(_source: Unit) -> void:
	pass


## Steering in crowd mode: follows a path to `goal` (shared with squad mates, see Crowd.path),
## finding a new one only every few seconds or when the goal has moved a good way.
func crowd_nav(goal: Vector3, speed_mult: float, dt: float) -> void:
	var to := flat_to(goal)
	var dist := to.length()
	if dist < 0.5:
		move_dir = Vector3.ZERO
		return
	_repath -= dt
	var moved := Vector2(_path_goal.x - goal.x, _path_goal.z - goal.z).length() > maxf(3.0, dist * 0.3)
	if moved or _repath <= 0.0:
		_repath = randf_range(4.0, 6.0)
		_path_goal = goal
		_path = Game.crowd.path(global_position, goal) if Game.crowd != null else PackedVector3Array()
		_path_i = 0
	while _path_i < _path.size():
		var wp := _path[_path_i]
		if flat_to(wp).length() < 1.6:
			_path_i += 1
			continue
		if _path_i + 1 < _path.size():   # a shared path may start behind this unit: skip what it has passed
			var nx := _path[_path_i + 1]
			if flat_to(nx).length() < Vector2(nx.x - wp.x, nx.z - wp.z).length() and Game.level != null \
					and Game.level.line_clear(global_position, nx):
				_path_i += 1
				continue
		break
	if _path_i >= _path.size():
		move_dir = to / dist * speed_mult
	else:
		move_dir = flat_to(_path[_path_i]).normalized() * speed_mult
