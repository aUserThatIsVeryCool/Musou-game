class_name Projectile
extends Node3D
## Rifle bullet with a visible tracer. Stopped by walls, hits the first
## unit of another team it passes.

static var _mesh: Mesh

var team := 1
var damage := 25.0
var kind := "bullet"
var source: Node
var vel := Vector3.ZERO
var life := 1.4
var _whizzed := false


func launch(from: Vector3, velocity: Vector3) -> void:
	global_position = from
	vel = velocity
	if vel.length() > 0.01:
		look_at(from + vel, Vector3.UP)


func _ready() -> void:
	if _mesh == null:
		var c := CapsuleMesh.new()
		c.radius = 0.035
		c.height = 1.1
		c.radial_segments = 6
		c.rings = 1
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.albedo_color = Color(1.0, 0.85, 0.45)
		m.emission_enabled = true
		m.emission = Color(1.0, 0.7, 0.3)
		m.emission_energy_multiplier = 4.0
		c.material = m
		_mesh = c
	var mi := MeshInstance3D.new()
	mi.mesh = _mesh
	mi.rotation_degrees = Vector3(90, 0, 0)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


func _physics_process(delta: float) -> void:
	var from := global_position
	var to := from + vel * delta
	var q := PhysicsRayQueryParameters3D.create(from, to, 1)
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	if not hit.is_empty():
		Fx.hit_spark(hit.position, Color(1.0, 0.8, 0.5))
		queue_free()
		return
	var mid := (from + to) * 0.5
	for u in Game.units_near(mid, vel.length() * delta * 0.5 + 1.0, -1, team):
		if u.team == Game.TEAM_NEUTRAL:
			continue
		var chest: Vector3 = u.global_position + Vector3(0, 1.1, 0)
		var seg := to - from
		var tt := clampf((chest - from).dot(seg) / maxf(seg.length_squared(), 1e-6), 0.0, 1.0)
		var closest := from + seg * tt
		if closest.distance_to(chest) < 0.75:
			var res: int = u.take_hit({"damage": damage, "kind": kind, "dir": vel.normalized(),
				"force": 2.0 if kind == "bullet" else 5.0, "source": source})
			if res != 0:
				Fx.hit_spark(closest, Color(1.0, 0.6, 0.3))
				Sfx.play("hit", closest, -8.0)
				queue_free()
				return
	# a near miss whizzes past the hero's head
	var pl := Game.player as Node3D
	if not _whizzed and team != Game.TEAM_REBEL and is_instance_valid(pl):
		var head := pl.global_position + Vector3(0, 1.5, 0)
		var seg2 := to - from
		var k := clampf((head - from).dot(seg2) / maxf(seg2.length_squared(), 1e-6), 0.0, 1.0)
		var near := from + seg2 * k
		if k > 0.0 and k < 1.0 and near.distance_to(head) < 2.6:
			_whizzed = true
			Sfx.play("bullet_whiz", near, 0.0, 1.0, 0.12, 0.08)
	global_position = to
	life -= delta
	if life <= 0.0 or to.y < 0.0:
		queue_free()
