class_name ShoreLevel
extends Level
## A map with an edge one can be thrown over: the quays of the harbour, the gorge and the lake of the Kessel Dam.
##
## A raster of 2 m cells says what is where (WATER, SOIL, DECK, LEAF, DROP). Everything about the edge follows from it: where
## one can walk, who falls and how deep, where to climb out again, the outlines the stage builds its quay walls or cliffs
## along (`_runs`), and the brink, a collision layer of its own that holds back whoever walks but not whoever is thrown.

enum { WATER, SOIL, DECK, LEAF, DROP }          # LEAF: a bridge that is not down yet, DROP: a gorge

var bridge_down := false
var _raster := PackedByteArray()
var _ro := Vector2i.ZERO                        # the raster's first cell (x, z) in cells of 2 m
var _rn := Vector2i.ZERO
var _coast := 0.0                               # past the raster's edge there is land south of this z, water north of it
var _brink: StaticBody3D                        # Level.EDGE: stops whoever walks


func _new_raster(first: Vector2i, size: Vector2i, coast: float) -> void:
	_ro = first
	_rn = size
	_coast = coast
	_raster.resize(size.x * size.y)
	_raster.fill(WATER)


## Nobody finds a way across water and gorge.
func _no_way_over() -> void:
	for x in nav_w:
		for y in nav_h:
			if not _what(cell_to_world(Vector2i(x, y))) in [SOIL, DECK]:
				_block(Vector2i(x, y))


func _block(c: Vector2i) -> void:
	astar.set_point_solid(c, true)
	_solid_refs[c] = int(_solid_refs.get(c, 0)) + 1


func _fill(r: Rect2, what: int) -> void:
	for j in range(maxi(int(r.position.y / 2.0) - _ro.y, 0), mini(int(r.end.y / 2.0) - _ro.y, _rn.y)):
		for i in range(maxi(int(r.position.x / 2.0) - _ro.x, 0), mini(int(r.end.x / 2.0) - _ro.x, _rn.x)):
			_raster[j * _rn.x + i] = what


func _what(p: Vector3) -> int:
	return _cell(floori(p.x * 0.5) - _ro.x, floori(p.z * 0.5) - _ro.y)


func _cell(i: int, j: int) -> int:
	if i < 0 or i >= _rn.x or j >= _rn.y:
		return SOIL if j >= int(_coast / 2.0) - _ro.y else WATER
	return _raster[j * _rn.x + i] if j >= 0 else WATER


func over_water(p: Vector3) -> bool:
	var k := _what(p)
	return k == WATER or k == DROP or k == LEAF and not bridge_down


func chasm(p: Vector3) -> bool:
	return _what(p) == DROP


## The nearest place on land where one can stand (for whoever climbs out of the water).
func ashore(p: Vector3) -> Vector3:
	var c := world_to_cell(p)
	for r in range(0, 40):
		var best := Vector3.INF
		for dx in range(-r, r + 1):
			for dy in range(-r, r + 1):
				if maxi(absi(dx), absi(dy)) != r:
					continue
				var n := c + Vector2i(dx, dy)
				if not _solid(n):
					var w := cell_to_world(n)
					if best == Vector3.INF or w.distance_squared_to(p) < best.distance_squared_to(p):
						best = w
		if best != Vector3.INF:
			return Vector3(best.x, 0.0, best.z)
	return p


## The lines between what `in_` accepts and the rest: [from, to, towards the outside], x and z in metres.
func _runs(in_: Callable) -> Array:
	var out: Array = []
	for j in range(0, _rn.y + 1):                # west-east lines
		var from := -1
		var was := 0
		for i in _rn.x + 1:
			var a: bool = i < _rn.x and in_.call(_cell(i, j - 1))
			var b: bool = i < _rn.x and in_.call(_cell(i, j))
			var side := 0 if a == b else (1 if a else -1)
			if side != was:
				if was != 0:
					out.append([Vector2(from + _ro.x, j + _ro.y) * 2.0, Vector2(i + _ro.x, j + _ro.y) * 2.0, Vector2(0, was)])
				from = i
				was = side
	for i in range(1, _rn.x):                    # north-south lines
		var from := -1
		var was := 0
		for j in _rn.y + 1:
			var a: bool = j < _rn.y and in_.call(_cell(i - 1, j))
			var b: bool = j < _rn.y and in_.call(_cell(i, j))
			var side := 0 if a == b else (1 if a else -1)
			if side != was:
				if was != 0:
					out.append([Vector2(i + _ro.x, from + _ro.y) * 2.0, Vector2(i + _ro.x, j + _ro.y) * 2.0, Vector2(was, 0)])
				from = j
				was = side
	return out


## The brink round whatever `in_` accepts: high enough for any leap, seen by no ray.
func _hold_back(in_: Callable) -> void:
	_brink = StaticBody3D.new()
	_brink.name = "Brink"
	_brink.collision_layer = EDGE
	_brink.collision_mask = 0
	add_child(_brink)
	for run in _runs(in_):
		_stop(run[0], run[1], run[2])


## A stretch of the brink from a to b, the water on the side of `o`.
func _stop(a: Vector2, b: Vector2, o: Vector2) -> CollisionShape3D:
	var mid := (a + b) * 0.5 + o * 0.42
	var ew := absf(o.y) > 0.5
	var length := a.distance_to(b) + 0.6
	add_box(Vector3(mid.x, 0, mid.y), 0.0, Vector3(0, 6, 0), Vector3(length, 14, 1.55) if ew else Vector3(1.55, 14, length), _brink, false)
	return _last_shape
