class_name SpotterBalloon
extends Node3D
## A tethered observation balloon over the Foundry. Its searchlight sweeps the yards; if it catches
## the hero, the Directorate's mortars shell the spot (red warning circles, then the blasts). Smash its
## winch on the ground and the balloon tears loose and drifts away.

signal destroyed

const HEIGHT := 21.2   # the balloon model's origin is its tether point
const CABLE_EXIT := Vector3(0, 3.2, -0.5)   # where the cable leaves the winch

var winch: Destructible
var beam: SearchBeam
var balloon: Node3D
var free_flying := false
var _tether: MeshInstance3D
var _t := 0.0


func setup(level: Node, pos: Vector3, path: Array) -> void:
	position = pos
	winch = Destructible.create(level, "winch", "winch", pos, 0.0, 420.0)
	winch.broken.connect(_on_winch_broken)
	balloon = level.scene("balloon").instantiate()
	add_child(balloon)
	balloon.position = Vector3(0, HEIGHT, CABLE_EXIT.z)
	# the tether cable
	_tether = MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 0.035
	cm.bottom_radius = 0.035
	cm.height = 1.0
	cm.radial_segments = 6
	_tether.mesh = cm
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.12, 0.11, 0.1)
	_tether.material_override = m
	add_child(_tether)
	beam = SearchBeam.new()
	beam.source = balloon.find_child("lens", true, false) as Node3D
	if beam.source == null:
		beam.source = balloon
		beam.offset = Vector3(0, -1.2, 0)
	beam.path = path
	beam.speed = 7.5
	beam.spot_time = 1.2
	beam.color = Color(1.0, 0.94, 0.78)
	add_child(beam)
	beam.spotted.connect(_on_spotted)


func _process(delta: float) -> void:
	_t += delta
	if free_flying:
		return
	balloon.position = Vector3(sin(_t * 0.31) * 0.8, HEIGHT + sin(_t * 0.5) * 0.6, CABLE_EXIT.z + cos(_t * 0.27) * 0.8)
	balloon.rotation = Vector3(sin(_t * 0.4) * 0.03, sin(_t * 0.1) * 0.2, cos(_t * 0.35) * 0.03)
	var a := CABLE_EXIT
	var b := balloon.position
	_tether.position = (a + b) * 0.5
	var d := b - a
	_tether.basis = Basis(Quaternion(Vector3.UP, d.normalized())) * Basis.from_scale(Vector3(1, d.length(), 1))


func _on_spotted(pos: Vector3) -> void:
	if free_flying or (Game.battle and Game.battle.ended):
		return
	Game.say("The spotter balloon has seen you - MORTARS INCOMING!", Game.COL_BAD)
	Sfx.play("whistle", balloon.global_position, 4.0, 1.0, 0.0)
	strike(pos, randi_range(4, 6), 7.0)


## The circle that announces a shell (Cruiser): it lands in `life` seconds and spares nobody within `r` metres.
static func shell_mark(root: Node, p: Vector3, life: float, r: float) -> void:
	_warning(root, p, life, r)


## A mortar barrage around pos: warning circles first, then the shells land one by one.
static func strike(pos: Vector3, n: int, spread: float) -> void:
	var root: Node = Game.battle if Game.battle else Game.level
	if root == null:
		return
	Sfx.play("mortar_launch", null, -6.0, 1.0, 0.1)
	var pl := Game.player as Unit
	for i in n:
		var p := pos + Vector3(randf_range(-spread, spread), 0, randf_range(-spread, spread))
		if i == 0 and pl:
			p = pl.global_position + pl.velocity * 1.2   # one shell leads the hero
		p.y = 0.0
		var delay := 0.4 + i * 0.35 + randf() * 0.2
		_warning(root, p, delay + 1.4)
		root.get_tree().create_timer(delay + 0.6, false).timeout.connect(func():
			Sfx.play("mortar_whistle", p + Vector3(0, 6, 0), 0.0, randf_range(0.9, 1.1), 0.0))
		root.get_tree().create_timer(delay + 1.4, false).timeout.connect(func():
			if Game.battle == null or Game.battle.ended:
				return
			Fx.explosion(p, 1.0)
			Sfx.play("explosion", p, 2.0, randf_range(0.9, 1.1))
			Game.shake(0.45 if pl and pl.global_position.distance_to(p) < 12.0 else 0.15)
			Combat.blast(null, p, 4.5, 110.0 * Game.difficulty, "blast", 8.0, 9.0, -1))


## A pulsing red circle on the ground (or on the water) where a shell will land in `life` seconds.
static func _warning(root: Node, p: Vector3, life: float, r := 4.5) -> void:
	p.y = Water.surface(p)
	var mi := MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = r - 0.4
	tm.outer_radius = r
	tm.rings = 32
	tm.ring_segments = 4
	mi.mesh = tm
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.albedo_color = Color(1.0, 0.15, 0.08, 0.8)
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.scale = Vector3(1, 0.05, 1)
	root.add_child(mi)
	mi.global_position = p + Vector3(0, 0.08, 0)
	var dot := MeshInstance3D.new()
	var dm := CylinderMesh.new()
	dm.top_radius = r - 0.2
	dm.bottom_radius = r - 0.2
	dm.height = 0.01
	dot.mesh = dm
	var m2 := m.duplicate() as StandardMaterial3D
	m2.albedo_color = Color(1.0, 0.1, 0.05, 0.12)
	dot.material_override = m2
	mi.add_child(dot)
	var t := mi.create_tween().set_loops(int(life / 0.3))
	t.tween_property(m, "albedo_color:a", 0.25, 0.15)
	t.tween_property(m, "albedo_color:a", 0.9, 0.15)
	mi.get_tree().create_timer(life, false).timeout.connect(mi.queue_free)


func _on_winch_broken(_d: Destructible) -> void:
	free_flying = true
	beam.set_active(false)
	_tether.visible = false
	Game.say("The balloon tears loose and drifts away - no more mortars!", Game.COL_GOOD)
	Game.add_morale(5.0, "Spotter balloon down")
	var t := create_tween()
	var drift := Vector3(randf_range(-30, 30), 55, randf_range(-30, -10))
	t.tween_property(balloon, "position", balloon.position + drift, 14.0).set_trans(Tween.TRANS_SINE)
	t.parallel().tween_property(balloon, "rotation:z", 0.6, 14.0)
	t.tween_callback(balloon.queue_free)
	destroyed.emit()
