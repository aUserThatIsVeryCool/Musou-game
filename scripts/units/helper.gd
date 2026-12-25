class_name Helper
extends Militia
## Someone who fights at the hero's side for a while and then goes: the comrades of Halina's shield wall, the soldiers
## of the Nobody's mutiny, the Houndmaster's pack. They do not count as the uprising's own fighters.

const MAX := 14                    # at once; whoever has been there longest makes room

static var all: Array = []
static var _alike := 0

var stay := 20.0                   # seconds they fight before they go
var line: Player:                  # holds a place in a line beside this hero (Shield Wall), in step with them ...
	set(v):
		line = v
		think_every = 1 if v != null else 2
var line_at := Vector2.ZERO        # ... metres to the right of and in front of them
var hits := {"radius": 2.4, "arc": 100.0, "offset": 0.8, "kind": "light", "force": 2.5}
var sounds := ["swing_blade", "hit_blunt"]
var red_cloth := false             # a soldier who has changed sides: a red cloth over his uniform ...
var rifle := false                 # ... and his rifle in his hands: he shoots from a distance
var companion := false             # belongs to the hero and never leaves (Nine)
var _volley_dir := Vector3.ZERO
var _volley_t := -1.0
var _shoot_cd := 0.0
var _going := false
var _gone_t := 0.0


## A helper with this model; the caller adds them to the world.
static func recruit(model: String, seconds: float) -> Helper:
	var h := Helper.new()
	if model == "rebel_shield":
		_alike += 1
		h.model_name = "rebel_shield_a" if _alike % 2 == 0 else "rebel_shield_b"
	else:
		h.model_name = model
	if not ResourceLoader.exists("res://assets/models/%s.glb" % h.model_name):
		h.model_name = "militia_a"
	h.stay = seconds
	h.max_hp = 160.0
	h.damage = 20.0
	h.swing_cd = Vector2(1.1, 2.0)
	h.move_speed = randf_range(5.6, 6.2)
	if model == "rebel_shield":
		h.max_hp = 260.0
		h.armored = true
		h.hits = {"radius": 2.5, "arc": 120.0, "offset": 0.9, "kind": "heavy", "force": 5.0}
		h.sounds = ["swing_blunt", "hit_blunt"]
	return h


func _ready() -> void:
	super._ready()
	if companion:
		return
	all = all.filter(func(h): return is_instance_valid(h) and not h.dead)
	while all.size() >= MAX:
		(all.pop_front() as Helper).leave()
	all.append(self)
	if red_cloth:
		_tie_cloth()


## The red cloths of the mutiny: a skin of their own on the soldier's bones.
func _tie_cloth() -> void:
	if skeleton == null or not ResourceLoader.exists("res://assets/models/red_cloth.glb"):
		return
	var root: Node3D = Game.model("red_cloth").instantiate()
	CharShading.apply(root)
	for m: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
		m.owner = null
		m.get_parent().remove_child(m)
		skeleton.add_child(m)
		m.skeleton = NodePath("..")
		m.visibility_range_end = 90.0
		meshes.append(m)
	root.queue_free()


## Everybody together: he turns the way the Nobody points and fires `wait` seconds from now.
func salute_volley(dir: Vector3, wait: float) -> void:
	if dead:
		return
	_volley_dir = dir
	_volley_t = wait
	if not state in [State.IDLE, State.MOVE, State.ATTACK]:
		_volley_t = -1.0
		return
	face_now(dir)
	start_attack("shoot", 2.6, 0.04)
	attack_hits = []


func _fire_volley() -> void:
	var muzzle := global_position + Vector3(0, 1.5, 0) + _volley_dir * 1.05
	Fx.muzzle_flash(muzzle, _volley_dir)
	var b := Projectile.new()
	b.team = team
	b.harmless = true
	b.life = 0.16
	get_parent().add_child(b)
	b.launch(muzzle, _volley_dir.rotated(Vector3.UP, randf_range(-0.09, 0.09)) * 110.0)


func _exit_tree() -> void:
	super._exit_tree()
	all.erase(self)


func _crowd_allowed() -> bool:
	return false


func _tick(delta: float) -> void:
	if line != null:
		_in_line(delta)
		return
	if _volley_t >= 0.0:
		_volley_t -= delta
		if _volley_t < 0.0:
			_fire_volley()
	stay -= delta
	if stay <= 0.0 and not _going:
		leave()
	if _going and state in [State.IDLE, State.MOVE]:
		_run_off(delta)
		return
	_shoot_cd -= delta
	if rifle and _shoot_cd <= 0.0 and state in [State.IDLE, State.MOVE] and target and is_instance_valid(target) \
			and not target.dead:
		var to := flat_to(target.global_position)
		if to.length() > 4.0 and to.length() < 17.0 and not Effects.in_smoke(target.global_position) \
				and (Game.level == null or Game.level.line_clear(global_position, target.global_position)):
			face_now(to)
			start_attack("shoot", 1.25)
			_shoot_cd = randf_range(1.6, 2.8)
			return
	super._tick(delta)


## Shoulder to shoulder with the hero: keeps the place, whatever else goes on.
func _in_line(_delta: float) -> void:
	if not is_instance_valid(line) or line.dead:
		line = null
		return
	var to := flat_to(line_pos())
	face_now(line.forward())
	if state == State.ATTACK:
		extra_vel = to * 6.0
		return
	if not state in [State.IDLE, State.MOVE, State.GUARD]:
		return
	move_dir = Vector3.ZERO
	extra_vel = (to * 7.0).limit_length(9.0)
	state = State.IDLE
	if extra_vel.length() > 1.6:
		play("run", 0.1, clampf(extra_vel.length() / 5.0, 0.7, 1.5))
	else:
		play("guard" if has_anim("guard") else "idle", 0.12)


func line_pos() -> Vector3:
	var fwd := line.forward()
	return line.global_position + Vector3.UP.cross(fwd) * line_at.x + fwd * line_at.y


## A blow with the rest of the line (the hero's strike does the harm).
func shove() -> void:
	if dead or not state in [State.IDLE, State.MOVE, State.GUARD, State.ATTACK]:
		return
	start_attack("attack2" if has_anim("attack2") else "attack", 1.7, 0.05)
	attack_hits = []


func leave() -> void:
	_going = true
	line = null
	target = null
	_gone_t = 0.0


## Off to other fights: away from the hero, and gone once nobody looks.
func _run_off(delta: float) -> void:
	_gone_t += delta
	var pl := Game.player as Player
	var away := -flat_to(pl.global_position) if is_instance_valid(pl) else forward()
	if away.length() < 0.5:
		away = -forward()
	away = away.normalized().rotated(Vector3.UP, 0.5 if get_instance_id() % 2 == 0 else -0.5)
	nav_move(global_position + away * 14.0, 1.0, delta)
	face(move_dir, 8.0, delta)
	state = State.MOVE
	step_towards(move_dir, 0.15)
	var cam := get_viewport().get_camera_3d()
	var seen := cam != null and cam.is_position_in_frustum(global_position + Vector3(0, 1.0, 0))
	if _gone_t > 1.2 and not seen or _gone_t > 9.0 or not is_instance_valid(pl) \
			or global_position.distance_to(pl.global_position) > 40.0:
		go_home()


## A comrade with a shield stops most of what comes from the front, and everything while the wall stands.
func _try_block(h: Dictionary, dir: Vector3) -> bool:
	if super._try_block(h, dir):
		return true
	if not armored or not state in [State.IDLE, State.MOVE, State.GUARD] or h.get("unblockable", false) \
			or forward().dot(-dir) < 0.2 or line == null and randf() > 0.6:
		return false
	if has_anim("guard_hit"):
		play("guard_hit", 0.05, 1.0, true)
	return true


func _on_attack_hit(n: String, i: int) -> void:
	if n == "shoot":
		_fire()
		return
	if _shove:
		super._on_attack_hit(n, i)
		return
	var q := hits.duplicate()
	q["damage"] = damage
	q["spark"] = Color(1.0, 0.7, 0.45)
	var landed := Combat.melee(self, q)
	Sfx.event(sounds[0], global_position + Vector3(0, 1.2, 0), -6.0)
	if landed > 0:
		Sfx.event(sounds[1], global_position + forward() + Vector3(0, 1, 0), -5.0)


## Nobody counts them as losses: they came of their own accord.
func _on_death(_h: Dictionary) -> void:
	vips.erase(self)
	Sfx.play("pain", global_position + Vector3(0, 1.4, 0), -6.0, 1.05)
