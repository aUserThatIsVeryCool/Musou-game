class_name Destructible
extends Node3D
## Something the hero can smash that is not a unit: propaganda loudspeakers and billboards (they
## topple and the people's morale rises), cell block doors (burst open and free the prisoners) and the
## winch of the spotter balloon. Struck by Combat.melee / Combat.blast through Level.breakables().
## Collision and navigation cells (if it blocks the way) are freed once it is broken.

signal broken(d: Destructible)

var kind := "speaker"          # speaker, billboard, door, winch
var title := ""
var max_hp := 120.0
var hp := 120.0
var reach := 1.4               # how far from the centre a blow still lands
var height := 3.0              # where damage numbers appear
var morale := 0.0              # morale gained when it breaks
var is_broken := false
var model: Node3D              # the prop (or null if the part lives in another prop)
var part: Node3D               # what flies or falls when it breaks (door leaf, winch drum)
var body: StaticBody3D
var cells: Array[Vector2i] = []
var _level: Node
var _wobble := 0.0
var _wobble_dir := Vector3.ZERO


## Places prop `n` (or adopts `existing_part`) as a destructible at pos.
static func create(level: Node, k: String, n: String, pos: Vector3, rot_deg: float, hp_: float,
		existing_part: Node3D = null) -> Destructible:
	var d := Destructible.new()
	d.kind = k
	d.max_hp = hp_ * (0.8 + 0.2 * Game.difficulty)
	d.hp = d.max_hp
	d._level = level
	d.name = "%s_%d" % [k, level.destructibles.size()]
	level.props_root.add_child(d)
	d.position = pos
	d.rotation.y = deg_to_rad(rot_deg)
	match k:
		"speaker":
			d.reach = 1.3
			d.height = 4.8
			d.morale = 2.0
			d.title = "Loudspeaker"
		"billboard":
			d.reach = 3.2
			d.height = 3.6
			d.morale = 3.0
			d.title = "Propaganda billboard"
		"door":
			d.reach = 1.8
			d.height = 2.2
			d.title = "Cell door"
		"winch":
			d.reach = 2.2
			d.height = 2.0
			d.title = "Balloon winch"
		"logs":
			d.reach = 3.6
			d.height = 2.4
			d.title = "Log stack"
	if n != "":
		d.model = level.scene(n).instantiate()
		d.add_child(d.model)
		level.surface_detail(d.model)
		if AssetMeta.PROPS.has(n) or Level.PLACEHOLDER.has(n):
			d.body = StaticBody3D.new()
			d.body.collision_layer = 1
			level.add_child(d.body)
			var boxes: Array = AssetMeta.PROPS[n]["boxes"] if AssetMeta.PROPS.has(n) else \
					[{"c": [0, Level.PLACEHOLDER[n].y * 0.5, 0], "s": [Level.PLACEHOLDER[n].x, Level.PLACEHOLDER[n].y,
					Level.PLACEHOLDER[n].z]}]
			for bx in boxes:
				d.cells.append_array(level.add_box(pos, rot_deg, Vector3(bx.c[0], bx.c[1], bx.c[2]),
						Vector3(bx.s[0], bx.s[1], bx.s[2]), d.body))
		var named := {"winch": "drum", "billboard": "board"}
		if named.has(k):
			d.part = d.model.find_child(named[k], true, false) as Node3D
		if k == "billboard":
			# one of the Directorate's posters on the panel
			var panel := d.model.find_child("panel", true, false) as MeshInstance3D
			if panel:
				var m := StandardMaterial3D.new()
				m.albedo_texture = level.tex("billboard_%d" % (level.destructibles.size() % 2))
				m.roughness = 0.9
				panel.material_override = m
			if d.part == null:
				d.part = panel
	if existing_part:
		d.part = existing_part
	level.destructibles.append(d)
	return d


func standing() -> bool:
	return not is_broken


func number_height() -> float:
	return height


## A blow or blast. Returns true if it landed.
func damage(amount: float, dir: Vector3, heavy: bool) -> bool:
	if is_broken:
		return false
	hp -= amount * (1.35 if heavy else 1.0)
	_wobble = 1.0
	_wobble_dir = Vector3(dir.x, 0, dir.z).normalized() if Vector2(dir.x, dir.z).length() > 0.01 else Vector3.FORWARD
	var at := global_position + Vector3(0, minf(height * 0.6, 2.0), 0) - _wobble_dir * 0.4
	match kind:
		"billboard", "door", "logs":
			Sfx.play("wood_crash" if hp <= 0.0 else "hit_heavy", at, -6.0, randf_range(1.1, 1.3))
			Fx.dust(at, 0.5)
		_:
			Sfx.play("clang", at, -6.0, randf_range(0.9, 1.1))
			Fx.hit_spark(at, Color(1.0, 0.8, 0.4), heavy)
	if hp <= 0.0:
		_break(_wobble_dir)
	return true


func _process(delta: float) -> void:
	if _wobble > 0.0 and not is_broken and model:
		_wobble = maxf(0.0, _wobble - delta * 4.0)
		var w := sin(_wobble * 30.0) * _wobble * 0.04
		model.rotation = Vector3(_wobble_dir.z, 0, -_wobble_dir.x).rotated(Vector3.UP, -rotation.y) * w
	elif _wobble <= 0.0:
		set_process(false)


func _break(dir: Vector3) -> void:
	is_broken = true
	hp = 0.0
	# free the way
	if is_instance_valid(body):
		body.queue_free()
	for c in cells:
		_level.astar.set_point_solid(c, false)
	var top := global_position + Vector3(0, height, 0)
	match kind:
		"speaker":
			Fx.hit_spark(top, Color(1.0, 0.8, 0.4), true)
			Sfx.play("radio_off", top, 2.0, 0.7, 0.05, 0.0)
			for sp in _level.speakers:
				if (sp.pos as Vector3).distance_to(global_position) < 1.5:
					sp.active = false
			_topple(dir, 1.45, 0.9)
		"billboard":
			Sfx.play("wood_crash", global_position + Vector3(0, 2, 0), 0.0, 0.9)
			Fx.dust(global_position, 2.0)
			_topple(dir, 1.5, 1.1)
		"door":
			Sfx.play("door_break", global_position + Vector3(0, 1.5, 0), 2.0, 1.0, 0.05)
			Sfx.play("wood_crash", global_position + Vector3(0, 1.5, 0), -4.0, 1.2)
			Fx.dust(global_position + Vector3(0, 1, 0), 1.5)
			Game.shake(0.3)
			_fly_part(-global_transform.basis.z if dir == Vector3.ZERO else dir, 7.0)
		"winch":
			Fx.explosion(global_position + Vector3(0, 1, 0), 0.8)
			Sfx.play("explosion", global_position, -2.0, 1.2)
			Game.shake(0.4)
			_fly_part(dir, 5.0)
		"logs":                 # the trunks go on by themselves (LogStack)
			Sfx.play("wood_crash", global_position + Vector3(0, 1, 0), 0.0, 0.8)
			if model:
				model.visible = false
	if morale > 0.0:
		Game.add_morale(morale, title + " destroyed")
	broken.emit(self)


## Tips the whole prop over in direction dir, like a felled pole.
func _topple(dir: Vector3, angle: float, time: float) -> void:
	if model == null:
		return
	var local := dir.rotated(Vector3.UP, -rotation.y)
	var axis := Vector3.UP.cross(local).normalized()
	if axis.length() < 0.1:
		axis = Vector3.RIGHT
	var start := model.transform
	var t := create_tween()
	t.tween_method(func(a: float):
		model.transform = Transform3D(Basis(axis, a), Vector3.ZERO) * start, 0.0, angle, time) \
			.set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	t.tween_callback(func():
		Fx.dust(global_position + dir * height * 0.6, 1.4)
		Sfx.play("hit_heavy", global_position + dir * height * 0.6, -2.0, 0.6)
		Game.shake(0.25))
	t.tween_method(func(a: float):
		model.transform = Transform3D(Basis(axis, a), Vector3.ZERO) * start, angle, angle - 0.08, 0.15)


## The door leaf / drum is torn off and tumbles away.
func _fly_part(dir: Vector3, speed: float) -> void:
	if part == null or not is_instance_valid(part):
		return
	var gt := part.global_transform
	part.get_parent().remove_child(part)
	_level.props_root.add_child(part)
	part.global_transform = gt
	var v := Vector3(dir.x, 0, dir.z).normalized() * speed + Vector3(0, 4.0, 0)
	var spin := Vector3(randf_range(-6, 6), randf_range(-3, 3), randf_range(-6, 6))
	var start := part.global_position
	var t := part.create_tween()
	t.tween_method(func(k: float):
		var tt := k * 0.9
		part.global_position = start + v * tt + Vector3(0, -0.5 * 20.0 * tt * tt, 0)
		part.rotation = spin * tt, 0.0, 1.0, 0.9)
	t.tween_callback(func():
		part.global_position.y = maxf(part.global_position.y, 0.1)
		Fx.dust(part.global_position, 1.0))
