class_name Civilians
extends Node3D
## The people of the city. Light-weight figures (no physics body, not combatants, nobody targets them):
## while the Directorate holds their street they cower against the walls and flee from soldiers; once
## the street is liberated they come out, wave at the hero, pelt nearby soldiers with stones, and the
## bravest pick up a rifle and join the rebels. At the end of a stage everybody celebrates.

const MODELS := ["civilian_a", "civilian_b", "civilian_c", "worker_a", "worker_b"]
const THINK := 0.25          # behaviour update rate (4 Hz, staggered)
const MAX_PEOPLE := 60
const VIEW := 95.0           # simulated / visible distance from the player

enum Mood { AFRAID, FREE, CHEER }


class Person:
	var node: Node3D
	var anim: AnimationPlayer
	var model := ""
	var mood := Mood.AFRAID
	var home := Vector3.ZERO
	var goal := Vector3.ZERO
	var speed := 0.0
	var think := 0.0
	var cd := 0.0        # stone throw cool-down
	var busy := 0.0      # playing a one-shot animation (throw, wave)
	var cur := ""
	var joy := ""        # how this one cheers at the moment
	var brave := false   # may join the rebels
	var tempo := randf_range(0.93, 1.07)  # personal pace of idle loops


var battle: Node
var people: Array[Person] = []
var _models: Array = []
var _joined := 0
var _murmur: Node
var _scream_t := -100.0      # when somebody may cry out again


func setup(b: Node) -> void:
	battle = b
	for m in MODELS:
		if ResourceLoader.exists("res://assets/models/%s.glb" % m):
			_models.append(m)


## Restricts the crowd to some of the models (e.g. only workers at the Foundry), if they exist.
func use_models(list: Array) -> void:
	var keep := _models.filter(func(m): return m in list)
	if not keep.is_empty():
		_models = keep


## Puts `n` people around the given points (distributed evenly, each on an open cell).
func scatter(points: Array, n: int) -> void:
	if points.is_empty() or _models.is_empty():
		return
	for i in mini(n, MAX_PEOPLE - people.size()):
		var c: Vector3 = points[i % points.size()]
		var pos := _open_near(c, 7.0)
		if pos == Vector3.INF:
			continue
		_add(pos)
	if not people.is_empty() and _murmur == null:
		# a low murmur of voices around the first crowd
		var spot := Node3D.new()
		add_child(spot)
		spot.position = points[0]
		_murmur = spot
		Sfx.loop3d(spot, "crowd_murmur_loop", -14.0, 40.0, 10.0)


func _add(pos: Vector3, model := "") -> Person:
	var p := Person.new()
	p.model = model if model != "" else _models.pick_random()
	p.node = Game.model(p.model).instantiate()
	CharShading.apply(p.node)
	FaceLife.add(p.node, p.model)
	add_child(p.node)
	p.node.position = pos
	p.node.rotation.y = randf() * TAU
	p.anim = p.node.find_child("AnimationPlayer", true, false)
	for m in p.node.find_children("*", "MeshInstance3D", true, false):
		(m as MeshInstance3D).visibility_range_end = VIEW + 10.0
	if p.anim:
		for an in p.anim.get_animation_list():
			if Game.anim_meta(p.model, an).get("loop", false):
				p.anim.get_animation(an).loop_mode = Animation.LOOP_LINEAR
	p.home = pos
	p.goal = pos
	p.think = randf() * THINK
	p.brave = randf() < 0.3
	people.append(p)
	_play(p, _fear_anim(p))
	return p


## The Directorate has been driven out of this area: its people come out and help.
func liberate(center: Vector3, r: float) -> void:
	var joining := 0
	for p in people:
		if p.mood != Mood.AFRAID or p.node.position.distance_to(center) > r:
			continue
		p.mood = Mood.FREE
		p.think = randf_range(0.2, 1.5)   # they don't all come out at the same moment
		if p.brave and joining < 3 and _joined < 12:
			joining += 1
			_join_later(p, randf_range(2.0, 5.0))
	var out := people.filter(func(p): return p.mood == Mood.FREE and p.node.position.distance_to(center) < r)
	if out.size() > 2:
		Sfx.later(1.8, "town_cheer", out[0].node.position + Vector3(0, 1.6, 0), 2.0)
	if joining > 0:
		Game.say("%d citizens take up arms and join the uprising!" % joining, Game.COL_GOOD)


## Everybody cheers (end of the stage).
func celebrate() -> void:
	for p in people:
		p.mood = Mood.CHEER
		p.goal = p.node.position
		p.think = randf() * 0.8


## Adds a few people who are already free (a liberated district, freed prisoners, the crowd at the end).
## models: use these models for them instead of the usual ones (if they exist).
func crowd(points: Array, n: int, models: Array = []) -> void:
	var keep := _models
	if not models.is_empty():
		var have := models.filter(func(m): return ResourceLoader.exists("res://assets/models/%s.glb" % m))
		if not have.is_empty():
			_models = have
	var before := people.size()
	scatter(points, n)
	_models = keep
	for i in range(before, people.size()):
		people[i].mood = Mood.FREE
		people[i].think = randf_range(0.5, 2.0)


## Their liberated outpost is attacked: up to `n` freed people within `r` of `center` (the nearest first)
## drop what they were doing and take up arms. They leave the crowd; returns [{pos, model}] for each, so
## the outpost can put a militia fighter (Militia) in their place.
func take_up_arms(center: Vector3, r: float, n: int) -> Array:
	var near: Array = []
	for p in people:
		if p.mood == Mood.FREE and is_instance_valid(p.node) and p.node.position.distance_to(center) < r:
			near.append(p)
	near.sort_custom(func(a, b): return a.node.position.distance_squared_to(center) \
			< b.node.position.distance_squared_to(center))
	var out: Array = []
	for p in near.slice(0, n):
		out.append({"pos": p.node.position, "model": p.model})
		people.erase(p)
		_remove(p)
	return out


## A militia fighter goes home after the fight: a freed townsman again, at `pos`.
func welcome_back(pos: Vector3, model: String) -> void:
	if people.size() >= MAX_PEOPLE or not ResourceLoader.exists("res://assets/models/%s.glb" % model):
		return
	var p := _add(pos, model)
	p.mood = Mood.FREE
	p.think = randf_range(0.5, 1.5)
	p.node.scale = Vector3(0.01, 0.01, 0.01)
	p.node.create_tween().tween_property(p.node, "scale", Vector3.ONE, 0.25)


func _join_later(p: Person, delay: float) -> void:
	await get_tree().create_timer(delay, false).timeout
	if not is_instance_valid(p.node) or not is_instance_valid(battle) or battle.ended:
		return
	_joined += 1
	var at := p.node.position
	people.erase(p)
	_remove(p)
	var allies: Array = battle._spawn_allies(at, 1)
	for a in allies:
		a.position = at
		Fx.dust(at, 0.6)


func _remove(p: Person) -> void:
	var t := p.node.create_tween()
	t.tween_property(p.node, "scale", Vector3(0.01, 0.01, 0.01), 0.25)
	t.tween_callback(p.node.queue_free)


# --- update ---------------------------------------------------------------------------------------------

func _physics_process(delta: float) -> void:
	if people.is_empty():
		return
	var pl: Node3D = Game.player
	var ppos: Vector3 = pl.global_position if is_instance_valid(pl) else Vector3.ZERO
	for p in people:
		var near := p.node.position.distance_to(ppos) < VIEW
		p.node.visible = near
		if not near:
			continue
		p.cd -= delta
		p.busy -= delta
		p.think -= delta
		if p.think <= 0.0:
			p.think = THINK + randf() * 0.1
			_decide(p, ppos)
		_walk(p, delta)


func _decide(p: Person, ppos: Vector3) -> void:
	var pos := p.node.position
	if Effects.in_gas(pos):
		_flee_from(p, pos + Vector3(randf_range(-1, 1), 0, randf_range(-1, 1)), 3.6)
		if randf() < 0.3:
			Sfx.play("cough", pos + Vector3(0, 1.5, 0), -12.0, randf_range(0.95, 1.2))
		return
	match p.mood:
		Mood.AFRAID:
			var e: Node = Game.nearest_unit(pos, 7.0, Game.TEAM_REGIME)
			if e and e.state != Unit.State.DEAD:
				if p.speed == 0.0:
					_scream(p)
				_flee_from(p, e.global_position, 3.4)
			elif p.speed > 0.0 and pos.distance_to(p.goal) < 0.6:
				p.speed = 0.0
			if p.speed == 0.0:
				_play(p, _fear_anim(p))
		Mood.FREE:
			if p.busy > 0.0:
				return
			var e: Node = Game.nearest_unit(pos, 15.0, Game.TEAM_REGIME)
			if e and not e.dead and e.global_position.distance_to(pos) < 5.0:
				if p.speed < 3.0:
					_scream(p)
				_flee_from(p, e.global_position, 3.6)
				return
			if e and not e.dead and p.cd <= 0.0 and Game.level.line_clear(pos, e.global_position):
				_throw_stone(p, e)
				return
			var dp := pos.distance_to(ppos)
			if dp < 9.0 and dp > 2.5 and p.cd < -4.0 and randf() < 0.25:
				# wave at the hero
				p.speed = 0.0
				_face(p, ppos)
				_play(p, "wave" if _has(p, "wave") else "cheer")
				p.busy = 1.6
				p.cd = 0.0
				return
			if p.speed == 0.0 and randf() < 0.06:
				var g := _open_near(p.home, 6.0)
				if g != Vector3.INF:
					p.goal = g
					p.speed = 1.3
			if p.speed == 0.0:
				if p.cur != "idle_b" or not p.anim.is_playing():
					_play(p, "idle_b" if p.cur == "idle" and randf() < 0.05 and _has(p, "idle_b") else "idle")
		Mood.CHEER:
			p.speed = 0.0
			_face(p, ppos)
			if p.cur == p.joy and randf() > 0.12:      # (now and then somebody cheers another way)
				return
			p.joy = ["cheer", "cheer_b", "clap", "cheer", "cheer_b"].pick_random()
			_play(p, p.joy if _has(p, p.joy) else ("cheer" if _has(p, "cheer") else "idle"))


## The women cry out as they run from the soldiers, the men gasp (seldom: see the events' pauses).
func _scream(p: Person) -> void:
	var now := Game.clock()
	if now > _scream_t and randf() < 0.5:
		_scream_t = now + randf_range(4.0, 9.0)
		Sfx.event("town_scream" if p.model == "civilian_b" else "rebel_down", p.node.position + Vector3(0, 1.5, 0),
				0.0 if p.model == "civilian_b" else -5.0)


func _walk(p: Person, delta: float) -> void:
	if p.speed <= 0.0:
		return
	var pos := p.node.position
	var to := Vector3(p.goal.x - pos.x, 0, p.goal.z - pos.z)
	var d := to.length()
	if d < 0.4:
		p.speed = 0.0
		return
	var step := to / d * minf(p.speed * delta, d)
	var nxt := pos + step
	if Game.level and not Game.level.is_open(nxt):
		p.speed = 0.0
		return
	nxt.y = Level.step_lift(nxt)
	p.node.position = nxt
	p.node.rotation.y = lerp_angle(p.node.rotation.y, atan2(to.x, to.z), minf(1.0, delta * 8.0))
	var gait := "walk" if p.speed < 2.2 and _has(p, "walk") else "run"
	_play(p, gait, _pace(p, gait, p.speed))


## Playback rate that keeps a walking / running person's planted foot on the ground.
func _pace(p: Person, n: String, mps: float) -> float:
	var gs := float(Game.anim_meta(p.model, n).get("ground_speed", 0.0))
	return clampf(mps / gs, 0.45, 1.6) if gs > 0.0 else mps / 3.0


func _flee_from(p: Person, danger: Vector3, speed: float) -> void:
	var pos := p.node.position
	var away := Vector3(pos.x - danger.x, 0, pos.z - danger.z)
	if away.length() < 0.1:
		away = Vector3(randf_range(-1, 1), 0, randf_range(-1, 1))
	away = away.normalized()
	for i in 4:
		var dir := away.rotated(Vector3.UP, randf_range(-0.7, 0.7))
		var g := pos + dir * randf_range(5.0, 9.0)
		if Game.level.is_open(g) and Game.level.line_clear(pos, g):
			p.goal = g
			p.speed = speed
			return


func _throw_stone(p: Person, e: Node) -> void:
	p.speed = 0.0
	p.cd = randf_range(3.5, 7.0)
	_face(p, e.global_position)
	var has_throw := _has(p, "throw")
	_play(p, "throw" if has_throw else "cheer", 1.0, true)
	p.busy = 0.9
	await get_tree().create_timer(0.35 if has_throw else 0.15, false).timeout
	if not is_instance_valid(e) or e.dead or not is_instance_valid(p.node):
		return
	var from := p.node.position + Vector3(0, 1.6, 0) + p.node.basis.z * 0.3
	var at: Vector3 = e.global_position + Vector3(randf_range(-0.8, 0.8), 0, randf_range(-0.8, 0.8))
	Thrown.launch(self, "stone", from, at)


func _face(p: Person, at: Vector3) -> void:
	var to := at - p.node.position
	p.node.rotation.y = atan2(to.x, to.z)


func _fear_anim(p: Person) -> String:
	return "cower" if _has(p, "cower") else "idle"


func _has(p: Person, n: String) -> bool:
	return p.anim != null and p.anim.has_animation(n)


func _play(p: Person, n: String, speed: float = 1.0, restart: bool = false) -> void:
	if not _has(p, n):
		return
	var meta := Game.anim_meta(p.model, n)
	p.anim.speed_scale = speed * (p.tempo if meta.get("loop", false) and not meta.has("ground_speed") else 1.0)
	if n == p.cur and not restart and p.anim.is_playing():
		return
	p.cur = n
	p.anim.play(n, 0.25)
	if restart:
		p.anim.seek(0.0, true)
	elif meta.get("loop", false):  # a crowd never moves in unison
		p.anim.seek(randf() * p.anim.current_animation_length, false)


## A random open spot within `r` of `c` (or INF if there is none).
func _open_near(c: Vector3, r: float) -> Vector3:
	var lvl = Game.level if Game.level else (battle.level if battle else null)
	for i in 10:
		var p := c + Vector3(randf_range(-r, r), 0, randf_range(-r, r))
		if lvl == null or lvl.is_open(p):
			p.y = Level.step_lift(p)
			return p
	return Vector3.INF


func _exit_tree() -> void:
	if is_instance_valid(_murmur):
		_murmur.queue_free()
