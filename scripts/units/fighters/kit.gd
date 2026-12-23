class_name FighterKit
extends RefCounted
## What one fighter can do and nobody else can. Player calls these hooks; a fighter's own kit
## (scripts/units/fighters/<id>_kit.gd) overrides the ones it needs. The numbers of the attacks stay in the fighter's data
## file; entries there with a "special" key come to special() instead of being an ordinary blow.

var p: Player
var guard_walk := 0.32          # how fast they shuffle behind a raised guard (of their running speed)
var chip_scale := 1.0           # how much of a blocked heavy blow still gets through


static func make(id: String) -> FighterKit:
	var path := "res://scripts/units/fighters/%s_kit.gd" % id
	return (load(path) as GDScript).new() if ResourceLoader.exists(path) else FighterKit.new()


## The model stands in the world.
func ready() -> void:
	pass


## Every frame while they live, before the buttons are read.
func tick(_delta: float) -> void:
	pass


## The guard goes up.
func guard_up() -> void:
	pass


## The guard is up. True: the kit does the moving and the buttons itself this frame.
func guarding(_delta: float) -> bool:
	return false


## An attack, dodge or throw begins.
func begin(_n: String) -> void:
	pass


## An attack runs (`t`: where in its animation). True: the kit moves the fighter itself.
func control(_n: String, _t: float, _delta: float) -> bool:
	return false


## A hit entry with a "special" key. True: done, no ordinary blow.
func special(_n: String, _i: int, _hit: Dictionary) -> bool:
	return false


## An ordinary blow has been struck and hurt `landed` of them.
func struck(_n: String, _i: int, _hit: Dictionary, _landed: int) -> void:
	pass


## An attack is over, or was cut short by a blow or the next attack.
func ended(_n: String) -> void:
	pass


## A blow meets the raised guard. 1: stopped (the kit has done all there is to do), 0: the usual rules.
func block(_h: Dictionary, _dir: Vector3) -> int:
	return 0


## Changes a blow before it hurts (its damage, say). False: it does nothing at all.
func hurt(_h: Dictionary) -> bool:
	return true


## Whether they keep a blow that travels along `dir` off a comrade.
func shelters(_u: Unit, _dir: Vector3) -> bool:
	return false


## The regime does not see them right now.
func hidden() -> bool:
	return false


func died() -> void:
	pass


## A line for the HUD under the sub-weapons: {"icon", "text", "fill" (0..1), "on"}, or empty.
func badge() -> Dictionary:
	return {}


# --- for the kits ------------------------------------------------------------------------------------------------

static func anim_hit(model: String, anim: String, i: int) -> float:
	var hits: Array = Game.anim_meta(model, anim).get("hits", [])
	return float(hits[clampi(i, 0, hits.size() - 1)]) if not hits.is_empty() else 0.0


## Whether nothing solid stands between two places (chest height unless given otherwise).
static func clear(a: Vector3, b: Vector3) -> bool:
	return wall(a, b) == Vector3.INF


## Where a wall cuts the line from a to b, or INF.
static func wall(a: Vector3, b: Vector3) -> Vector3:
	if Game.level == null or not Game.level.is_inside_tree():
		return Vector3.INF
	var q := PhysicsRayQueryParameters3D.create(a, b, 1)
	var hit := Game.level.get_world_3d().direct_space_state.intersect_ray(q)
	return Vector3.INF if hit.is_empty() else hit.position
