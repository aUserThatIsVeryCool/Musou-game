class_name Barrel
extends Unit
## Explosive fuel barrel. Any hit sets it off; the blast hurts the Directorate
## far more than the rebels and chains into nearby barrels.

var _exploded := false


func _init() -> void:
	team = Game.TEAM_NEUTRAL
	max_hp = 1.0
	radius = 0.42
	weight = 60.0
	armored = true   # a steel drum: blows ring on it


func _ready() -> void:
	super._ready()
	var m: Node3D = Game.model("barrel").instantiate()
	add_child(m)
	for mi in m.find_children("*", "MeshInstance3D", true, false):
		meshes.append(mi)
		(mi as MeshInstance3D).visibility_range_end = 150.0
	rotation.y = randf() * TAU


func _react(_kind: String, _dir: Vector3, _h: Dictionary) -> void:
	pass


func _on_death(_h: Dictionary) -> void:
	knock = Vector3.ZERO
	vy = 0.0
	await get_tree().create_timer(0.12, false).timeout
	if is_instance_valid(self):
		explode()


func explode() -> void:
	if _exploded:
		return
	_exploded = true
	var p := global_position
	Fx.explosion(p + Vector3(0, 0.6, 0), 1.3)
	Combat.blast(Game.player as Unit, p, 6.0, 180.0, "blast", 11.0, 10.0, Game.TEAM_REGIME)  # KOs count for the hero
	Combat.blast(null, p, 4.0, 45.0, "knockdown", 6.0, 8.0, Game.TEAM_REBEL)
	Combat.blast(null, p, 6.5, 10.0, "blast", 4.0, 4.0, Game.TEAM_NEUTRAL)
	queue_free()


func _fade_out() -> void:
	pass


func _body_event() -> String:
	return ""
