class_name Prisoner
extends Unit
## A prisoner of Labor Camp 7, marched in a convoy towards the Ministry.
## Prisoners can't fight and nobody targets them (they are not registered as
## combatants); the battle script moves their convoy slot.

var slot := Vector3.ZERO
var walking := true
var freed := false


func _init() -> void:
	team = Game.TEAM_NEUTRAL
	model_name = "prisoner_a" if randf() < 0.5 else "prisoner_b"
	size_spread = 0.04
	max_hp = 1.0
	invuln = true
	move_speed = 2.7
	radius = 0.4


func _ready() -> void:
	super._ready()
	Game.unregister(self)
	collision_layer = 0
	slot = global_position


func _tick(delta: float) -> void:
	move_dir = Vector3.ZERO
	if freed and not walking:
		state = State.GUARD
		play("cheer", 0.3)
		return
	var to := flat_to(slot)
	if to.length() > 0.7:
		nav_move(slot, clampf(to.length() / 2.0, 0.45, 1.0), delta)
		face(move_dir, 6.0, delta)
	if move_dir.length() > 0.05:
		state = State.MOVE
		play_run(0.2, clampf(move_dir.length() * move_speed / 2.2, 0.6, 1.4))
	else:
		state = State.IDLE
		play("idle", 0.3)


func _update_lod() -> void:
	pass  # always simulated (few of them, and the convoy must keep moving)


## Fades out (taken into the Ministry or gone home).
func leave() -> void:
	sinking = true
	var t := create_tween()
	t.tween_property(self, "position:y", position.y - 2.0, 1.5)
	t.tween_callback(queue_free)
