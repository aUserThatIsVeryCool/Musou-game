class_name Hands
extends RefCounted
## What moves a fighter: here the player's own buttons. The second fighter, whoever is not in the player's hands (Duo), has
## a head of their own instead (PartnerMind). Player only ever asks these things and cannot tell the difference, so both
## of them move, strike, guard and dodge by the very same rules.

var p: Player


## Once in every step of the physics, before anything is asked.
func think(_delta: float) -> void:
	pass


## The button went down just now.
func tapped(action: String) -> bool:
	return Input.is_action_just_pressed(action)


## The button is held down.
func held(action: String) -> bool:
	return Input.is_action_pressed(action)


## Where the fighter is to go: a direction in the world, as long as the stick is pushed (0 to 1).
func way() -> Vector3:
	if p.cam == null:
		return Vector3.ZERO
	var iv := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	return p.cam.flat_right() * iv.x + p.cam.flat_forward() * (-iv.y)
