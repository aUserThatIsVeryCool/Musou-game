class_name Projectile
extends Node3D
## Rifle bullet with a visible tracer (a glowing streak, brightest at its head). Stopped by walls,
## hits the first unit of another team it passes.

static var _mesh: Mesh

var team := 1
var damage := 25.0
var kind := "bullet"
var source: Node
var vel := Vector3.ZERO
var life := 1.4
var harmless := false   # only the tracer (the hero's revolver: the shot itself is settled at once)
var _whizzed := false


func launch(from: Vector3, velocity: Vector3) -> void:
	global_position = from
	vel = velocity
	if vel.length() > 0.01:
		look_at(from + vel, Vector3.UP, true)   # +Z (and the tracer's head) along the flight
		Fx.note_shot(from, vel)


func _ready() -> void:
	if _mesh == null:
		# a camera-facing streak: the quad's +Y is turned onto the flight direction below
		var q := QuadMesh.new()
		q.size = Vector2(0.075, 1.5)
		q.material = FxAssets.mat("tracer")
		_mesh = q
	var mi := MeshInstance3D.new()
	mi.mesh = _mesh
	mi.rotation_degrees = Vector3(90, 0, 0)
	mi.position = Vector3(0, 0, -0.55)          # the head sits on the bullet, the tail trails behind
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


func _physics_process(delta: float) -> void:
	var from := global_position
	var to := from + vel * delta
	var q := PhysicsRayQueryParameters3D.create(from, to, 1)
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	if not hit.is_empty():
		var n: Vector3 = hit.normal
		Fx.hit_spark(hit.position, Color(1.0, 0.8, 0.5), false, (n * 1.4 - vel.normalized()).normalized())
		queue_free()
		return
	var mid := (from + to) * 0.5
	for u in ([] if harmless else Game.units_near(mid, vel.length() * delta * 0.5 + 1.0, -1, team)):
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
				Fx.hit_spark(closest, Color(1.0, 0.6, 0.3), false, -vel.normalized())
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
