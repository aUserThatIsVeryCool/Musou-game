class_name TrainingDummy
extends Enemy
## A straw dummy of the training yard: it never moves, never strikes back and never falls. Blows make it
## rock on its post (harder blows, more swing), and a tally over its head counts the hits and the damage
## of the current string, with the best string so far. It bleeds straw, not blood.

const STRING_GAP := 1.6       # seconds without a hit that end a string
const SHOW_FOR := 5.0         # how long the tally stays up after the last hit

var _pivot: Node3D
var _tilt := Vector2.ZERO     # rocking angle (x: about the dummy's own x axis, y: about z)
var _tilt_v := Vector2.ZERO
var _tally: Label3D
var _hits := 0
var _sum := 0.0
var _best := 0.0
var _last_hit := -100.0


func setup_dummy() -> TrainingDummy:
	configure(Kind.GRUNT)
	think_every = 1
	model_name = "training_dummy" if ResourceLoader.exists("res://assets/models/training_dummy.glb") else ""
	display_name = "Straw Dummy"
	max_hp = 1000000.0
	move_speed = 0.0
	weight = 50.0
	radius = 0.45
	drop_chance = 0.0
	damage = 0.0
	aggro_range = 0.0
	return self


func _ready() -> void:
	super._ready()
	if model == null:
		model = _straw_model()
		if vis == null:
			vis = Node3D.new()
			vis.name = "Vis"
			add_child(vis)
		vis.add_child(model)
		for m in model.find_children("*", "MeshInstance3D", true, false):
			meshes.append(m as MeshInstance3D)
	# the whole dummy rocks about the foot of its post
	_pivot = Node3D.new()
	_pivot.name = "Rock"
	vis.add_child(_pivot)
	model.reparent(_pivot, false)
	_tally = Label3D.new()
	_tally.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_tally.no_depth_test = true
	_tally.fixed_size = false
	_tally.pixel_size = 0.0055
	_tally.font_size = 52
	_tally.outline_size = 14
	_tally.outline_modulate = Color(0.05, 0.03, 0.02, 0.9)
	_tally.font = UiKit.display_font()
	_tally.position = Vector3(0, 3.35, 0)
	_tally.modulate = Color(1, 1, 1, 0)
	add_child(_tally)


## A post, a straw body bound with rope, a sack head and a crossbar for arms (used until a modelled dummy
## has been built: tools/build_assets.py).
func _straw_model() -> Node3D:
	var root := Node3D.new()
	root.name = "StrawDummy"
	var wood := _mat(Color(0.32, 0.22, 0.14), 0.9)
	var straw := _mat(Color(0.78, 0.64, 0.33), 1.0)
	var sack := _mat(Color(0.62, 0.52, 0.38), 1.0)
	var rope := _mat(Color(0.42, 0.33, 0.22), 1.0)
	var rag := _mat(Color(0.55, 0.1, 0.08), 0.95)
	var post := CylinderMesh.new()
	post.top_radius = 0.07
	post.bottom_radius = 0.09
	post.height = 2.1
	_part(root, post, wood, Vector3(0, 1.05, 0))
	var foot := BoxMesh.new()
	foot.size = Vector3(0.9, 0.12, 0.18)
	_part(root, foot, wood, Vector3(0, 0.06, 0))
	_part(root, foot, wood, Vector3(0, 0.06, 0), Vector3(0, PI * 0.5, 0))
	var body := CapsuleMesh.new()
	body.radius = 0.3
	body.height = 1.0
	_part(root, body, straw, Vector3(0, 1.25, 0))
	var band := CylinderMesh.new()
	band.top_radius = 0.315
	band.bottom_radius = 0.315
	band.height = 0.05
	for y in [1.02, 1.3, 1.52]:
		_part(root, band, rope, Vector3(0, y, 0))
	var bar := CylinderMesh.new()
	bar.top_radius = 0.05
	bar.bottom_radius = 0.05
	bar.height = 1.3
	_part(root, bar, wood, Vector3(0, 1.5, 0), Vector3(0, 0, PI * 0.5))
	var arm := CapsuleMesh.new()
	arm.radius = 0.1
	arm.height = 0.5
	for sx in [-1.0, 1.0]:
		_part(root, arm, straw, Vector3(sx * 0.48, 1.5, 0), Vector3(0, 0, PI * 0.5))
	var head := SphereMesh.new()
	head.radius = 0.2
	head.height = 0.42
	_part(root, head, sack, Vector3(0, 1.95, 0))
	var patch := BoxMesh.new()
	patch.size = Vector3(0.3, 0.3, 0.03)
	_part(root, patch, rag, Vector3(0, 1.32, 0.29))   # a red rag pinned over the heart: aim here
	return root


func _part(root: Node3D, mesh: Mesh, mat: Material, pos: Vector3, rot := Vector3.ZERO) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.position = pos
	mi.rotation = rot
	root.add_child(mi)


static func _mat(c: Color, rough: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = rough
	return m


# --- it takes every blow and stays up ----------------------------------------------------------------

func take_hit(h: Dictionary) -> int:
	if dead:
		return 0
	var dir: Vector3 = h.get("dir", -forward())
	dir.y = 0.0
	dir = dir.normalized() if dir.length() > 0.01 else -forward()
	var dmg: float = float(h.get("damage", 10.0))
	var k := String(h.get("kind", "light"))
	hurt_t = Game.battle_time
	last_attacker = h.get("source")
	hp = max_hp
	if k != "burn":
		_flash_hit()
	# rock away from the blow: heavier blows (and launchers) swing it further
	var push := {"light": 1.6, "heavy": 3.2, "launch": 4.2, "knockdown": 4.0, "blast": 4.5}.get(k, 1.0) as float
	var local := global_transform.basis.inverse() * dir
	_tilt_v += Vector2(local.z, -local.x) * push
	Fx.dust(global_position + Vector3(0, 1.2, 0) + dir * 0.2, 0.18 if k == "light" else 0.32)
	if SoundEvents.EVENTS.has("dummy_hit"):
		Sfx.event("dummy_hit", global_position + Vector3(0, 1.3, 0))
	if k != "light" and SoundEvents.EVENTS.has("dummy_wood"):
		Sfx.event("dummy_wood", global_position + Vector3(0, 0.6, 0), -3.0)   # the post creaks
	_tally_hit(dmg)
	return 1


func _tally_hit(dmg: float) -> void:
	var now := Game.clock()
	if now - _last_hit > STRING_GAP:
		_hits = 0
		_sum = 0.0
	_last_hit = now
	_hits += 1
	_sum += dmg
	_best = maxf(_best, _sum)
	_tally.text = "%d\n%d HIT%s   BEST %d" % [roundi(_sum), _hits, "" if _hits == 1 else "S", roundi(_best)]
	_tally.modulate = Color(1.0, 0.86, 0.5, 1.0)


func reset_tally() -> void:
	_hits = 0
	_sum = 0.0
	_best = 0.0
	_last_hit = -100.0
	if _tally:
		_tally.modulate.a = 0.0


func _tick(delta: float) -> void:
	move_dir = Vector3.ZERO
	knock = Vector3.ZERO
	extra_vel = Vector3.ZERO
	state = State.IDLE
	# a stiff spring with some give: a few swings, then still
	_tilt_v += (-_tilt * 38.0 - _tilt_v * 5.5) * delta
	_tilt += _tilt_v * delta
	_tilt = _tilt.clamp(Vector2(-0.5, -0.5), Vector2(0.5, 0.5))
	if _pivot:
		_pivot.rotation = Vector3(_tilt.x, 0.0, _tilt.y)
	var idle := Game.clock() - _last_hit
	if idle > SHOW_FOR and _tally.modulate.a > 0.0:
		_tally.modulate.a = maxf(0.0, _tally.modulate.a - delta * 2.0)
	elif idle > STRING_GAP:
		_tally.modulate = Color(0.95, 0.9, 0.82, _tally.modulate.a)


func _update_lod() -> void:
	pass   # always fully simulated (and never handed to the crowd)


func _crowd_allowed() -> bool:
	return false


func max_attackers() -> int:
	return 0
