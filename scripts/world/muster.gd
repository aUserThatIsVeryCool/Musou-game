class_name Muster
extends Node
## Reinforcements without a hitch. Two things made the picture halt when a squad came round the corner:
##
## - Twelve to seventeen soldiers got their figures (model, skeleton, clothes) in one and the same frame. Whoever comes with many
##   others is `patient` (Unit) now: they are in the battle at once and count, but they stand in line here, and the line moves on by
##   BUDGET microseconds a frame. Until it is their turn (a tenth of a second or so, at a street entrance out of sight) nobody sees,
##   moves or strikes them. Far off they then join the crowd, which is drawn without figures (Unit.hollow): they get their own when
##   they come near or are struck, so never many at once.
## - A kind of soldier who had not been on the map before had to be loaded, and his far-off version baked (Crowd). Now everybody who
##   may still come on this stage is made ready in the background while the opening flight is on.

const BUDGET := 900              # microseconds a frame for the line (at least one steps in)

static var current: Muster

var _line: Array[Unit] = []
var _told := false               # Crowd knows who may still come
var _parts := false              # the body parts are there (Dismember)
var longest := 0                 # (for tests) the most who stood in line at once


func _enter_tree() -> void:
	current = self


func _exit_tree() -> void:
	if current == self:
		current = null


## Everybody who may still come: `kinds` (Enemy.Kind) and the models of others.
func expect(kinds: Array, others: Array = []) -> void:
	var names := {}
	for k in kinds:
		for i in 12:                     # (the rank and file come in several builds)
			var e := Enemy.create(k)
			names[e.model_name] = true
			e.free()
	for n in others:
		names[n] = true
	if Game.crowd != null and is_instance_valid(Game.crowd):
		Game.crowd.prepare(names.keys())


## Puts `u` in line. False while the stage is still being built: then everybody gets their figure at once.
static func put_off(u: Unit) -> bool:
	if current == null or Loader.covering():
		return false
	current._line.append(u)
	current.longest = maxi(current.longest, current._line.size())
	return true


func _physics_process(_delta: float) -> void:
	if not _told and Game.crowd != null and is_instance_valid(Game.crowd) and Game.crowd.is_inside_tree():
		_told = true
		var who: Array = (get_parent() as BattleBase).who_may_come()
		expect(who[0], who[1])
	if not _parts and _told:
		_parts = Dismember.made_ready()
	if _line.is_empty():
		return
	var t0 := Time.get_ticks_usec()
	while not _line.is_empty():
		var u = _line.pop_front()
		if not is_instance_valid(u) or u.is_queued_for_deletion() or not u.hollow:
			continue
		u.fall_in()
		if Time.get_ticks_usec() - t0 >= BUDGET:
			return
