class_name Gore
extends RefCounted
## Blood (stand-in: the blood effects come with their own change). Only level() works here: the
## "Blood and gore" setting, 0 Off, 1 Blood, 2 Full (dismemberment and gibs, see Dismember); Full
## until the setting exists. Everything else does nothing yet.


static func level() -> int:
	var g = Settings.get("gore")
	return 2 if g == null else int(g)


static func bleeds(_u: Node) -> bool:
	return false


static func on_hit(_u: Unit, _h: Dictionary, _dir: Vector3) -> void:
	pass


static func on_death(_u: Unit, _h: Dictionary, _dir: Vector3) -> void:
	pass


static func burst(_pos: Vector3, _dir: Vector3, _size: float) -> void:
	pass


static func spurt(_at: Node3D, _dir: Vector3, _secs: float, _strength: float) -> void:
	pass


static func splat(_pos: Vector3, _size: float) -> void:
	pass


static func pool(_pos: Vector3, _radius: float, _grow_secs: float) -> void:
	pass


static func stain(_u: Node, _amount: float) -> void:
	pass
