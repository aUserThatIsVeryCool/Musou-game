class_name HarbourLevel
extends Level
## Stage 4 map: the docks of Kaldor at noon. The town lies in the south, with the Long Quay along its front. Three arms
## reach out into the water: the shipyard in the west, the Coal Pier in the middle, the Crane Quay in the east. A lock
## bridge and a pontoon bridge join them across the two inner basins. North of the pier, beyond a drawbridge, lies Battery
## Point with the coastal gun and the lighthouse; the cruiser is anchored in the roads outside.
##
## The land is a list of rectangles (LAND). Everything about the water's edge follows from it: quay walls, coping stones,
## bollards, fenders, ladders, where one can walk, and the brink that holds back whoever walks but not whoever is thrown.

const BOUNDS_H := Rect2(-124, -146, 248, 250)   # x -124..124, z -146..104
const COAST := -78.0                            # past the map's edge the shore runs on west and east at this z
const PAST := 460.0                             # ... this far
const LAND := [
	Rect2(-124, 6, 248, 98),       # 0 the town and its Long Quay
	Rect2(-124, -78, 48, 84),      # 1 the west arm: the shipyard
	Rect2(-22, -82, 44, 88),       # 2 the Coal Pier
	Rect2(74, -78, 50, 84),        # 3 the east arm: the Crane Quay
	Rect2(-76, -40, 18, 20),       # 4 the two heads of the lock
	Rect2(-40, -40, 18, 20),       # 5
	Rect2(-46, -134, 92, 36),      # 6 Battery Point
]
const LOCK_BRIDGE := Rect2(-58, -34, 18, 10)
const PONTOON := Rect2(22, -26, 52, 10)
const DRAWBRIDGE := Rect2(-4, -98, 8, 16)       # (a cell narrower than its deck: nobody walks on the girders)
const HINGE := Vector3(0, 0.05, -82)
const RAISED := 74.0                            # degrees

const MARKET := Vector3(-84, 0, 40)
const CUSTOMS := Vector3(0, 0, 40)
const GRANARY := Vector3(84, 0, 40)
const YARD := Vector3(-98, 0, -40)
const PIER := Vector3(0, 0, -52)
const CRANES := Vector3(98, 0, -40)
const BATTERY := Vector3(-12, 0, -114)
const GUN := Vector3(22, 0, -121)
const LIGHTHOUSE := Vector3(-39, 0, -127)
const SLIP := Vector3(-98, 0, -66)              # the unfinished ship on the stocks, stern to the east
const AFLOAT := Vector3(-49, 0, -66)            # ... and where she comes to lie, across the way into the west basin
const BERTH_E := Vector3(92, 0, -78)            # where the barges land at the Crane Quay

const H_STREETS := [
	Rect2(-124, 62, 248, 14),      # 0 Harbour Street
	Rect2(-124, 18, 248, 6),       # 1 the road along the Long Quay
	Rect2(-48, 24, 10, 38),        # 2 west lane
	Rect2(38, 24, 10, 38),         # 3 east lane
	Rect2(-90, 56, 10, 6),         # 4 fish lane
	Rect2(80, 56, 10, 6),          # 5 granary lane
	Rect2(-7, 76, 14, 28),         # 6 south street
	Rect2(-124, -16, 48, 9),       # 7 slip road
	Rect2(74, -16, 50, 9),         # 8 crane road
	Rect2(-5, -80, 10, 86),        # 9 pier road
]
const H_OPEN := [
	Rect2(-124, -146, 248, 170),   # 0 the harbour: water, quays, piers
	Rect2(-22, 76, 44, 28),        # 1 the square at the end of the south street (start)
	Rect2(-22, 22, 44, 40),        # 2 the yard of the Customs House
	Rect2(-106, 24, 42, 32),       # 3 the fish market
	Rect2(64, 24, 42, 32),         # 4 the granary's yard
]

enum { WATER, SOIL, DECK, LEAF }                # what a cell of the shore raster is

var sea: Sea
var bridge_down := false
var leaf: Node3D                                # the drawbridge
var hull: Node3D                                # the ship on the stocks
var gun: Node3D
var cranes: Array[Node3D] = []
var freighter: Node3D
var boats: Array[Node3D] = []
var quay_free: Array = []                       # [Rect2]: quay edges to keep clear of bollards (barges land there)
var fleet: Array[Node3D] = []                   # the cutters that bar the way to the Coal Pier
var cargo: Node3D                               # what hangs from the crane over the freighter
var _rope: MeshInstance3D
var _slip_body: StaticBody3D
var _raster := PackedByteArray()
var _ro := Vector2i(-96, -78)                   # the raster's first cell (x, z) in cells of 2 m
var _rn := Vector2i(192, 134)
var _brink: StaticBody3D                        # Level.EDGE: stops whoever walks
var _leaf_stops: Array = []                     # the brink across the drawbridge's mouths while it is up


func build() -> void:
	_init_world_rect(BOUNDS_H, 1866)
	steps = false
	deep = true
	streets = H_STREETS
	open_rects = H_OPEN + H_STREETS
	facing_rects = H_STREETS.slice(0, 7) + [H_OPEN[1], H_OPEN[2], H_OPEN[3], H_OPEN[4]]
	fill_names = ["bld_block_a", "bld_house_a", "bld_block_c", "bld_house_b", "bld_house_c", "bld_shop"]
	player_start = Vector3(0, 0, 94)
	slogans = [0, 5, 7, 2, 4]
	spawns = [Vector3(-120, 0, 69), Vector3(120, 0, 69), Vector3(-120, 0, 21), Vector3(120, 0, 21), Vector3(-120, 0, -11),
		Vector3(120, 0, -11), Vector3(0, 0, 101), Vector3(-43, 0, 58), Vector3(43, 0, 58)]
	quay_free = [Rect2(-80, -58, 8, 12), Rect2(18, -58, 8, 12), Rect2(86, -82, 12, 8), Rect2(42, -122, 8, 12), Rect2(-50, -116, 8, 12)]
	var sand := Color(0.3, 0.28, 0.25, 0.85)
	map_areas = [[Rect2(-124, -146, 248, 152), Color(0.13, 0.27, 0.34, 0.62)]]
	for r in LAND.slice(1):
		map_areas.append([r, Color(0.78, 0.7, 0.56, 0.95)])
	for r in [LOCK_BRIDGE, PONTOON]:
		map_areas.append([r, Color(0.36, 0.28, 0.2, 0.9)])
	for r in [H_OPEN[1], H_OPEN[2], H_OPEN[3], H_OPEN[4]]:
		map_areas.append([r, sand])
	keep_open = [Rect2(-82, -36, 10, 14), Rect2(-26, -36, 10, 14), Rect2(16, -28, 10, 14), Rect2(70, -28, 12, 14),
		Rect2(-7, -92, 14, 20), Rect2(-7, -104, 14, 10)]
	_lay_out()
	_h_ground()
	_h_shore()
	_h_decks()
	_h_town()
	_h_quay()
	_h_shipyard()
	_h_pier()
	_h_crane_quay()
	_h_battery()
	_fill_city()
	_h_lamps()
	_h_water()
	_bounds()
	var gulls := Gulls.new()
	add_child(gulls)
	gulls.build([Rect2(-70, -56, 42, 54), Rect2(28, -62, 40, 48), Rect2(-62, -104, 120, 16), Rect2(-64, -4, 60, 20)], 18, 1866)
	life = _h_life()
	backdrop({"seed": 1866, "sea": COAST, "n": "none", "w": "industry", "e": "industry", "s": "city", "far_n": "none", "far_s": "city",
		"far_w": "industry", "far_e": "town", "hills": 0.9, "ground": ["cobblestone", "setts_dark", Color(0.95, 0.94, 0.92)],
		"vistas": {"s": ["church_a"], "w": ["", "works_silos"], "e": ["", "works_gasholder"]},
		"land": [["works_cooling", -262, 44, 0.0], ["works_cooling", -300, 8, 0.0], ["land_townhall", 86, 214, 180.0]]})


# --- land and water ------------------------------------------------------------------------------------------

## The raster of the harbour: what every 2 m of it is.
func _lay_out() -> void:
	_raster.resize(_rn.x * _rn.y)
	_raster.fill(WATER)
	for r in _land_far():
		_fill(r, SOIL)
	_fill(LOCK_BRIDGE, DECK)
	_fill(PONTOON, DECK)
	_fill(DRAWBRIDGE, LEAF)
	# nobody finds a way across the water
	for x in nav_w:
		for y in nav_h:
			var w := cell_to_world(Vector2i(x, y))
			if not _what(w) in [SOIL, DECK]:
				_block(Vector2i(x, y))


func _block(c: Vector2i) -> void:
	astar.set_point_solid(c, true)
	_solid_refs[c] = int(_solid_refs.get(c, 0)) + 1


## LAND, with what lies past the map's west and east edge.
func _land_far() -> Array:
	return LAND + [Rect2(-124 - PAST, COAST, PAST, 300), Rect2(124, COAST, PAST, 300)]


func _fill(r: Rect2, what: int) -> void:
	for j in range(maxi(int(r.position.y / 2.0) - _ro.y, 0), mini(int(r.end.y / 2.0) - _ro.y, _rn.y)):
		for i in range(maxi(int(r.position.x / 2.0) - _ro.x, 0), mini(int(r.end.x / 2.0) - _ro.x, _rn.x)):
			_raster[j * _rn.x + i] = what


func _what(p: Vector3) -> int:
	return _cell(floori(p.x * 0.5) - _ro.x, floori(p.z * 0.5) - _ro.y)


func _cell(i: int, j: int) -> int:
	if i < 0 or i >= _rn.x or j >= _rn.y:
		return SOIL if j >= int(COAST / 2.0) - _ro.y else WATER
	return _raster[j * _rn.x + i] if j >= 0 else WATER


func over_water(p: Vector3) -> bool:
	var k := _what(p)
	return k == WATER or k == LEAF and not bridge_down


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


func _h_shore() -> void:
	var bollards: Array = []
	var fenders: Array = []
	var ladders: Array = []
	for run in _runs(func(k): return k == SOIL):
		var a: Vector2 = run[0]
		var b: Vector2 = run[1]
		var o: Vector2 = run[2]
		var length := a.distance_to(b)
		var along := (b - a) / length
		var mid := (a + b) * 0.5
		var ew := absf(along.x) > 0.5
		var box := func(depth: float, inset: float, y0: float, y1: float, what: String, tint: Color, more := 0.0):
			var c := mid - o * (inset + depth * 0.5)
			_slab(Vector3(c.x, (y0 + y1) * 0.5, c.y), Vector3(length + more, y1 - y0, depth) if ew \
					else Vector3(depth, y1 - y0, length + more), what, tint, false)
		box.call(0.9, 0.0, -4.4, -0.02, "ashlar", Color(0.47, 0.45, 0.42))
		box.call(0.7, -0.05, -0.3, 0.11, "ashlar", Color(0.64, 0.61, 0.57), 0.1)      # the coping stones
		box.call(0.1, -0.03, -2.2, -1.02, "ashlar", Color(0.15, 0.19, 0.12), 0.06)    # weed up to where the tide stands
		if absf(mid.x) > 150.0 and length > 60.0:
			continue                          # past the map's edge
		var yaw := atan2(o.x, o.y)
		var d := 3.0 if length > 8.0 else length * 0.5
		var n := 0
		while d < length - 1.0:
			var p := a + along * d
			if not _landing(p):
				if n % 4 == 0:
					var q := p - o * 0.6
					bollards.append(Transform3D(Basis(Vector3.UP, yaw), Vector3(q.x, 0.11, q.y)))
				elif n % 4 == 2 or n % 4 == 3:
					fenders.append(Transform3D(Basis(Vector3.UP, yaw), Vector3(p.x + o.x * 0.05, 0.0, p.y + o.y * 0.05)))
				elif n % 12 == 5:
					ladders.append(Transform3D(Basis(Vector3.UP, yaw), Vector3(p.x + o.x * 0.05, 0.0, p.y + o.y * 0.05)))
			n += 1
			d += 3.4
	scatter("bollard", bollards)
	scatter("quay_fender", fenders)
	scatter("quay_ladder", ladders)
	# the brink: high enough for any leap, seen by no ray
	_brink = StaticBody3D.new()
	_brink.name = "Brink"
	_brink.collision_layer = EDGE
	_brink.collision_mask = 0
	add_child(_brink)
	for run in _runs(func(k): return k != WATER):
		_stop(run[0], run[1], run[2])
	var d := DRAWBRIDGE
	_leaf_stops = [_stop(Vector2(d.position.x, d.end.y), Vector2(d.end.x, d.end.y), Vector2(0, -1)),
		_stop(d.position, Vector2(d.end.x, d.position.y), Vector2(0, 1))]


## A stretch of the brink from a to b, the water on the side of `o`.
func _stop(a: Vector2, b: Vector2, o: Vector2) -> CollisionShape3D:
	var mid := (a + b) * 0.5 + o * 0.42
	var ew := absf(o.y) > 0.5
	var length := a.distance_to(b) + 0.6
	add_box(Vector3(mid.x, 0, mid.y), 0.0, Vector3(0, 6, 0), Vector3(length, 14, 1.55) if ew else Vector3(1.55, 14, length), _brink, false)
	return _last_shape


func _landing(p: Vector2) -> bool:
	for r in quay_free:
		if (r as Rect2).has_point(p):
			return true
	for r in [LOCK_BRIDGE, PONTOON, DRAWBRIDGE.grow(2.0)]:
		if (r as Rect2).grow(2.6).has_point(p):
			return true
	return false


# --- ground ---------------------------------------------------------------------------------------------------

func _h_ground() -> void:
	soil = {"dirt": 0.5, "dirt_tint": Color(0.82, 0.8, 0.76), "moss": 0.3}
	var stone := Color(1.0, 0.97, 0.93)
	ground(Rect2(-184, 6, 368, 158), 0.0, "cobblestone", "setts", stone)
	ground(Rect2(-184, -78, 108, 84), 0.0, "concrete", "slabs", Color(0.9, 0.88, 0.85))
	ground(Rect2(74, -78, 110, 84), 0.0, "concrete", "concrete", Color(0.96, 0.95, 0.93))
	ground(LAND[2], 0.0, "cobblestone", "setts_dark")
	for i in [4, 5]:
		ground(LAND[i], 0.0, "plaza_tiles", "slabs_square", stone)
	ground(LAND[6], 0.0, "plaza_tiles", "slabs", Color(0.95, 0.94, 0.9))
	for i in H_STREETS.size():
		var s: Rect2 = H_STREETS[i]
		var up := 0.03 + (0.004 if s.size.y > s.size.x else 0.0)
		if i in [0, 6]:
			ground(s, up, "asphalt", "asphalt", Color(0.95, 0.94, 0.92))
		elif i in [7, 8]:
			ground(s, up, "cobblestone", "setts")
		elif i != 9:
			ground(s, up, "cobblestone", "setts_dark", Color(1.08, 1.05, 1.02))
	ground(H_OPEN[1], 0.05, "cobblestone", "setts_fan", Color(0.95, 0.9, 0.84))
	ground(H_OPEN[2], 0.05, "cobblestone", "setts_fan", Color(1.0, 0.97, 0.93))
	ground(H_OPEN[3], 0.05, "cobblestone", "setts", Color(0.9, 0.9, 0.9))
	ground(H_OPEN[4], 0.05, "concrete", "slabs_square", Color(0.95, 0.9, 0.82))
	# the yard round the stocks is trampled earth, and grass grows over the battery's rock
	ground(Rect2(-121, -74, 40, 54), 0.05, "dirt", "earth", Color(0.98, 0.9, 0.8))
	ground(Rect2(-16, -30, 9, 32), 0.05, "gravel", "gravel", Color(0.3, 0.3, 0.31))
	ground(Rect2(-42, -131, 20, 12), 0.05, "dirt", "grass", Color(0.96, 1.0, 0.88))
	ground(Rect2(32, -131, 11, 28), 0.05, "dirt", "grass", Color(0.96, 1.0, 0.88))
	surface_remap = {}


# --- bridges --------------------------------------------------------------------------------------------------

func _h_decks() -> void:
	var c := LOCK_BRIDGE.get_center()
	place("lock_bridge", Vector3(c.x, 0.02, c.y), 0.0)
	place("lock_gates", Vector3(c.x, 0, -38.2), 0.0, false)
	place("lock_gates", Vector3(c.x, 0, -21.8), 180.0, false)
	surface(LOCK_BRIDGE, "wood", 0.2)        # plank decks, all three of them
	for i in 5:
		place("pontoon_bridge", Vector3(PONTOON.position.x + 5.2 + 10.4 * i, 0.02, PONTOON.get_center().y), 0.0)
	surface(PONTOON, "wood", 0.2)
	place("drawbridge_frame", Vector3(0, 0, -81), 0.0)
	leaf = place("drawbridge_leaf", HINGE, 0.0, false)
	leaf.rotation.x = deg_to_rad(RAISED)
	surface(DRAWBRIDGE, "wood", 0.2)


## The drawbridge comes down (`time` seconds; 0: at once) and the way to Battery Point is open.
func lower_bridge(time := 5.0) -> void:
	if bridge_down:
		return
	if time > 0.0:
		var t := create_tween()
		t.tween_property(leaf, "rotation:x", 0.0, time).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN_OUT)
		await t.finished
	leaf.rotation.x = 0.0
	bridge_down = true
	for s in _leaf_stops:
		(s as CollisionShape3D).queue_free()
	_leaf_stops.clear()
	_mark_rect(Vector3(0, 0, DRAWBRIDGE.get_center().y), Vector3(DRAWBRIDGE.size.x - 1.2, 1, DRAWBRIDGE.size.y + 1.0), 0.0, false)
	for x in [-1.0, 1.0]:         # its girders
		add_box(Vector3.ZERO, 0.0, Vector3(4.45 * x, 0.65, DRAWBRIDGE.get_center().y), Vector3(0.4, 1.3, DRAWBRIDGE.size.y), null, false)


# --- what the strongpoints set going -------------------------------------------------------------------------

## The dockers knock the wedges out: the hull goes down the slip stern first, off the edge of the quay and out into the
## west basin's mouth, where nothing gets past her any more. `time` seconds, 0: at once.
func launch_hull(time := 6.5) -> void:
	if _slip_body == null:
		return
	_slip_body.queue_free()
	_slip_body = null
	_mark_rect(SLIP + Vector3(0, 4, 0), Vector3(40, 8, 8), 0.0, false)
	var ship := hull.find_child("hull", true, false) as Node3D
	if ship == null:
		ship = hull
	else:
		ship.reparent(props_root)
	hull = ship
	var from := ship.position
	var way := AFLOAT.x - from.x
	var glide := func(k: float):
		var s := way * k
		var over := s - (-76.0 - 20.0 - SLIP.x)     # metres of her past the edge of the quay (she is 40 long)
		var tip := deg_to_rad(-9.0) * smoothstep(12.0, 22.0, over) * (1.0 - smoothstep(30.0, 42.0, over))
		var y := lerpf(0.0, Sea.LEVEL - 3.0, smoothstep(14.0, 40.0, over)) - 0.9 * smoothstep(30.0, 42.0, over) * (1.0 - smoothstep(42.0, 49.0, over))
		ship.transform = Transform3D(Basis(Vector3.BACK, tip), Vector3(from.x + s, y, from.z))
	if time > 0.0:
		var t := create_tween()
		t.tween_method(glide, 0.0, 1.0, time).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
		await t.finished
	glide.call(1.0)
	sea.float_on(ship, 40.0, 8.0, 0.5)


## Turns a crane and leans its jib so that the hook hangs over `at`.
func aim_crane(c: Node3D, at: Vector3) -> void:
	var pose := crane_pose(c, at)
	_pose_crane(c, pose[0], pose[1])


func _pose_crane(c: Node3D, yaw: float, lean: float) -> void:
	var house := c.get_meta("house") as Node3D
	if house == null:
		return
	house.rotation.y = yaw
	var jib := house.find_child("jib", true, false) as Node3D
	if jib:
		jib.rotation.x = lean


## [turn of the house, lean of the jib] for a hook over `at`.
func crane_pose(c: Node3D, at: Vector3) -> Array:
	var house := c.get_meta("house") as Node3D
	if house == null:
		return [0.0, 0.0]
	var to := (house.get_parent() as Node3D).to_local(at) - house.position
	var yaw := atan2(to.x, to.z)
	var want := Vector2(to.x, to.z).length()
	var jib := house.find_child("jib", true, false) as Node3D
	var tip := jib.find_child("tip*", true, false) as Node3D if jib else null
	if tip == null:
		return [yaw, 0.0]
	var best := 0.0
	var gap := INF
	for i in 61:
		var a := deg_to_rad(-35.0 + 1.25 * i)
		var reach := (jib.transform.origin + Basis(Vector3.RIGHT, a) * tip.position).z
		if absf(reach - want) < gap:
			gap = absf(reach - want)
			best = a
	return [yaw, best]


## The crane's load hangs `high` metres over the quay, on the rope from the jib's tip.
func hang(c: Node3D, high: float) -> void:
	var tip := c.find_child("tip*", true, false) as Node3D
	var top := tip.global_position if tip else c.global_position + Vector3(0, 24, 0)
	cargo.global_position = Vector3(top.x, high, top.z)
	var d := maxf(top.y - high, 0.1)
	_rope.transform = Transform3D(Basis.from_scale(Vector3(1, d, 1)), Vector3(top.x, high + d * 0.5, top.z))


## The crane at the freighter swings its load round and lets go of it over the barges' berth. `time` seconds; 0: at once.
func drop_load(time := 4.0) -> void:
	var c := cranes[2]
	var house := c.get_meta("house") as Node3D
	var at := BERTH_E + Vector3(-0.5, 0, -5.5)
	var pose := crane_pose(c, at)
	if house and time > 0.0:
		var jib := house.find_child("jib", true, false) as Node3D
		var y0 := house.rotation.y
		var a0 := jib.rotation.x if jib else 0.0
		var y1 := y0 + wrapf(float(pose[0]) - y0, -PI, PI)
		var t := create_tween()
		t.tween_method(func(k: float):
			_pose_crane(c, lerpf(y0, y1, k), lerpf(a0, float(pose[1]), k))
			hang(c, 9.0 + 3.0 * sin(k * PI)), 0.0, 1.0, time * 0.72).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
		await t.finished
		_rope.visible = false
		var fall := create_tween()
		fall.tween_property(cargo, "position", Vector3(cargo.position.x, 1.6, cargo.position.z), 0.72).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		fall.parallel().tween_property(cargo, "rotation:z", 0.35, 0.72)
		await fall.finished
	else:
		_pose_crane(c, pose[0], pose[1])
		_rope.visible = false
	cargo.visible = false
	# what is left of it bars the edge of the quay
	for p in [["crate_stack", Vector3(-4.0, 0, 3.0), 12.0], ["steel_beams", Vector3(1.0, 0, 2.2), 8.0], ["crate_stack", Vector3(5.6, 0, 3.4), -20.0], ["rubble", Vector3(0.6, 0, 4.8), 40.0]]:
		place(p[0], BERTH_E + (p[1] as Vector3), p[2])


## The cutters put out and moor in a row across the mouth of the middle basin. `time` seconds; 0: at once.
func bar_basin(time := 16.0) -> void:
	var spots := [Vector3(28.6, 0, -84.5), Vector3(42, 0, -86), Vector3(55, 0, -85)]
	for i in fleet.size():
		var b := fleet[i]
		sea.let_go(b)
		var from := Transform3D(Basis(Vector3.UP, b.rotation.y), Vector3(b.position.x, Sea.LEVEL, b.position.z))
		var to := Transform3D(Basis(Vector3.UP, deg_to_rad([4.0, -3.0, 176.0][i])), Vector3(spots[i].x, Sea.LEVEL, spots[i].z))
		if time <= 0.0:
			b.transform = to
			sea.float_on(b, 12.0, 3.8)
			continue
		var a := from.origin
		var d := to.origin
		var y0 := b.rotation.y
		var yn := PI * 0.5                                   # bow to the north while they are under way
		var y1 := to.basis.get_euler().y
		var t := create_tween()
		t.tween_interval(0.7 * i)
		t.tween_method(func(k: float):
			var p := a.lerp(d, k)
			p.x = lerpf(a.x, d.x, smoothstep(0.1, 0.9, k))
			p.y = Sea.LEVEL + sea.height(p.x, p.z) + 0.06 * sin(sea.time * 1.7 + i)
			var yaw := lerp_angle(lerp_angle(y0, yn, smoothstep(0.0, 0.25, k)), y1, smoothstep(0.75, 1.0, k))
			b.transform = Transform3D(Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, 0.03 * sin(sea.time * 1.3 + i)), p), 0.0, 1.0, time)\
			.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
		t.tween_callback(func():
			b.transform = to
			sea.float_on(b, 12.0, 3.8))


# --- the town -------------------------------------------------------------------------------------------------

func _h_town() -> void:
	add_building("customs_house", Vector3(-30, 0, 42), 90.0)
	add_building("fish_hall", Vector3(-115, 0, 40), 90.0)
	add_building("granary", Vector3(115, 0, 40), -90.0)
	add_building("dock_shed_a", Vector3(-56, 0, 41), -90.0)
	add_building("dock_shed_a", Vector3(56, 0, 41), 90.0)
	_base_decor({"pos": MARKET, "kind": "camp"})
	_base_decor({"pos": CUSTOMS, "kind": "checkpoint"})
	_base_decor({"pos": GRANARY, "kind": "barracks"})
	for c in [
			# the fish market: stalls, boxes, nets drying
			["fish_crates", Vector3(-104, 0, 31), 90.0], ["fish_crates", Vector3(-104.4, 0, 34), 84.0], ["fish_crates", Vector3(-103.8, 0, 49), 100.0],
			["net_rack", Vector3(-79, 0, 54), 0.0], ["net_rack", Vector3(-67, 0, 34), 90.0], ["market_stall", Vector3(-101, 0, 53.5), 180.0],
			["market_stall", Vector3(-88, 0, 54), 180.0], ["market_stall", Vector3(-101, 0, 26.5), 0.0], ["lobster_pots", Vector3(-67, 0, 45), 20.0],
			["fish_crates", Vector3(-70, 0, 38), 10.0],
			# the Customs House: goods waiting for a stamp
			["crate", Vector3(-17, 0, 58), 12.0], ["crate", Vector3(-18.4, 0, 57), 40.0], ["cable_drum", Vector3(17, 0, 57), 30.0],
			["crate", Vector3(18, 0, 33), 0.0], ["anchor_old", Vector3(-17, 0, 25.5), 20.0],
			# the granary: sacks and lorries
			["coal_sacks", Vector3(102, 0, 33), 90.0], ["coal_sacks", Vector3(102, 0, 48), 100.0], ["lorry_open", Vector3(70, 0, 50), 180.0],
			["crate", Vector3(68, 0, 30), 24.0], ["handcart", Vector3(100, 0, 41), 60.0],
			# barricades across Harbour Street and the south street
			["barricade", Vector3(-3, 0, 72), 0.0], ["hedgehog", Vector3(6, 0, 66), 30.0], ["car_wreck", Vector3(-34, 0, 69), 100.0],
			["rubble", Vector3(-62, 0, 65), 0.0], ["barricade", Vector3(56, 0, 69), 90.0], ["crate", Vector3(16, 0, 82), 20.0], ["crate", Vector3(-17, 0, 90), 0.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(-46, 0, 30), Vector3(47, 0, 52), Vector3(-20, 0, 64), Vector3(26, 0, 73)])
	for s in [[Vector3(-22.5, 0, 24), 45.0], [Vector3(36, 0, 25), -30.0], [Vector3(-62, 0, 57), 120.0], [Vector3(62.5, 0, 57), -120.0], [Vector3(9, 0, 78), -90.0]]:
		add_speaker(s[0], s[1])
	Destructible.create(self, "billboard", "billboard", Vector3(-12, 0, 77.5), 180.0, 260.0)
	Destructible.create(self, "billboard", "billboard", Vector3(33, 0, 77.5), 180.0, 260.0)
	_banner(Vector3(-22.8, 8.5, 42), 90.0, false)
	_banner(Vector3(-107.8, 6.2, 40), 90.0, false)
	_banner(Vector3(106.8, 9.0, 40), -90.0, false)


# --- the quays ------------------------------------------------------------------------------------------------

## A harbour crane. `along_z`: its rails run north-south; `turn`: where the jib points (degrees), `reach` how far it leans.
func _crane(p: Vector3, along_z: bool, turn: float, reach: float) -> Node3D:
	var c := place("dock_crane", p, 0.0 if along_z else 90.0)
	var house := c.find_child("house", true, false) as Node3D
	if house:
		house.rotation.y = deg_to_rad(turn) - c.rotation.y
		var jib := house.find_child("jib", true, false) as Node3D
		if jib:
			jib.rotation.x += deg_to_rad(reach)
	c.set_meta("house", house)
	cranes.append(c)
	return c


## Rails set into the paving.
func _rail(a: Vector3, b: Vector3) -> void:
	var d := b - a
	_slab((a + b) * 0.5 + Vector3(0, 0.045, 0), Vector3(maxf(absf(d.x), 0.13), 0.05, maxf(absf(d.z), 0.13)), "metal", Color(0.42, 0.38, 0.35), false)


func _h_quay() -> void:
	tram_lines = [[Vector3(-184, 0, 12.4), Vector3(184, 0, 12.4)], [Vector3(17, 0, 5), Vector3(17, 0, -78)]]
	for z in [7.4, 17.4]:
		_rail(Vector3(-124, 0, z), Vector3(124, 0, z))
	_crane(Vector3(-58, 0, 12.4), false, 165.0, 8.0)
	_crane(Vector3(52, 0, 12.4), false, 205.0, -4.0)
	for w in [[Vector3(-101, 0, 12.4), 0.0], [Vector3(-89.6, 0, 12.4), 0.0], [Vector3(-34, 0, 12.4), 0.0], [Vector3(31, 0, 12.4), 0.0], [Vector3(96, 0, 12.4), 0.0]]:
		place("rail_wagon", w[0], w[1])
	place("signal_mast", Vector3(-25, 0, 9), 0.0)
	for c in [["crate_stack", Vector3(-72, 0, 9), 0.0], ["cable_drum", Vector3(-20, 0, 8.8), 0.0], ["crate", Vector3(13, 0, 8.6), 20.0],
			["crate", Vector3(14.4, 0, 9.4), 50.0], ["crate_stack", Vector3(72, 0, 9.4), 90.0], ["buoys", Vector3(-44, 0, 9), 10.0],
			["net_rack", Vector3(-112, 0, 9), 0.0], ["lobster_pots", Vector3(-107.5, 0, 9), 0.0], ["sandbags", Vector3(-16, 0, 20), 0.0],
			["barricade", Vector3(16, 0, 21.6), 0.0], ["hedgehog", Vector3(-62, 0, 21), 20.0], ["hedgehog", Vector3(66, 0, 21.4), 0.0],
			["fish_crates", Vector3(-80, 0, 9), 0.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(24, 0, 9), Vector3(-68, 0, 20), Vector3(110, 0, 20)])
	add_speaker(Vector3(-76, 0, 25), 0.0)
	add_speaker(Vector3(76, 0, 25), 0.0)


func _h_shipyard() -> void:
	_base_decor({"pos": YARD, "kind": "camp"})
	hull = place("slip_hull", SLIP, 0.0, false)
	_slip_body = StaticBody3D.new()
	add_child(_slip_body)
	add_box(SLIP, 0.0, Vector3(0, 4, 0), Vector3(40, 8, 8), _slip_body)
	place("slip_scaffold", SLIP + Vector3(0, 0, -7.6), 0.0)
	add_building("dock_shed_b", Vector3(-104, 0, 0), 0.0)
	for c in [["steel_beams", Vector3(-88, 0, -56), 0.0], ["steel_beams", Vector3(-116, 0, -30), 90.0], ["steel_beams", Vector3(-119, 0, -45), 90.0],
			["crate_stack", Vector3(-84, 0, -2), 0.0], ["cable_drum", Vector3(-82, 0, -24), 0.0], ["cable_drum", Vector3(-84, 0, -23), 40.0],
			["anchor_old", Vector3(-80, 0, -70), 200.0], ["crate", Vector3(-88, 0, -20), 15.0], ["lorry_open", Vector3(-114, 0, -19), 90.0],
			["barricade", Vector3(-80, 0, -12), 90.0], ["coal_pile", Vector3(-119, 0, -58), 0.0], ["pipe_rack", Vector3(-104, 0, -21), 0.0]]:
		place(c[0], c[1], c[2])
	place("winch", Vector3(-84, 0, -61), 90.0)
	barrel_spots.append_array([Vector3(-92, 0, -58), Vector3(-80, 0, -34), Vector3(-108, 0, -18)])
	add_speaker(Vector3(-79, 0, -44), -90.0)


func _h_pier() -> void:
	_base_decor({"pos": PIER, "kind": "checkpoint"})
	for c in [["coal_pile", Vector3(-15, 0, -4), 0.0], ["coal_pile", Vector3(-15.4, 0, -13), 30.0], ["coal_pile", Vector3(-14.6, 0, -23), 80.0],
			["coal_sacks", Vector3(-8, 0, -30), 0.0], ["coal_sacks", Vector3(9, 0, -12), 90.0], ["handcart", Vector3(-8, 0, -14), 200.0],
			["lorry_open", Vector3(10.6, 0, -2), 0.0], ["crate", Vector3(12, 0, -28), 0.0], ["crate", Vector3(13.2, 0, -29.2), 40.0],
			["coal_pile", Vector3(-16, 0, -72), 10.0], ["cable_drum", Vector3(-9, 0, -76), 0.0], ["hedgehog", Vector3(-4, 0, -26), 10.0],
			["barricade", Vector3(7, 0, -20), 0.0], ["sandbags", Vector3(-6, 0, -71), 0.0], ["sandbags", Vector3(6, 0, -71), 0.0]]:
		place(c[0], c[1], c[2])
	for z in [-9.0, -32.0, -74.0]:
		place("rail_wagon", Vector3(17, 0, z), 90.0)
	barrel_spots.append_array([Vector3(8, 0, -34), Vector3(-10, 0, -8), Vector3(12, 0, -76)])
	add_speaker(Vector3(-20.4, 0, -44), 90.0)
	add_speaker(Vector3(-9, 0, -79), 0.0)


func _h_crane_quay() -> void:
	_base_decor({"pos": CRANES, "kind": "barracks"})
	for x in [75.0, 85.0]:
		_rail(Vector3(x, 0, -77), Vector3(x, 0, 4))
	_crane(Vector3(80, 0, -68), true, -94.0, 12.0)
	_crane(Vector3(80, 0, -4), true, -150.0, -6.0)
	cargo = place("crane_load", Vector3.ZERO, 0.0, false)
	_rope = MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 0.05
	cm.bottom_radius = 0.05
	cm.height = 1.0
	cm.radial_segments = 6
	_rope.mesh = cm
	var rm := StandardMaterial3D.new()
	rm.albedo_color = Color(0.13, 0.12, 0.11)
	_rope.material_override = rm
	add_child(_rope)
	aim_crane(cranes[2], Vector3(67.6, 0, -58))
	hang(cranes[2], 9.0)
	add_building("dock_shed_b", Vector3(106, 0, 0), 0.0)
	freighter = place("freighter", Vector3(67.6, Sea.LEVEL, -59), 90.0)
	for c in [["crate_stack", Vector3(118, 0, -60), 0.0], ["crate_stack", Vector3(118, 0, -68), 90.0], ["crate_stack", Vector3(90, 0, -20), 0.0],
			["crate", Vector3(104, 0, -73), 0.0], ["crate", Vector3(105.4, 0, -72), 35.0], ["cable_drum", Vector3(120, 0, -20), 0.0],
			["cable_drum", Vector3(118.4, 0, -21), 30.0], ["lorry_army", Vector3(116, 0, -28), 0.0], ["steel_beams", Vector3(120, 0, -46), 90.0],
			["barricade", Vector3(88, 0, -11), 90.0], ["coal_sacks", Vector3(94, 0, 0), 90.0], ["crate_stack", Vector3(119, 0, -8), 0.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(90, 0, -60), Vector3(114, 0, -16), Vector3(88, 0, -28)])
	add_speaker(Vector3(121.6, 0, -36), -90.0)


# --- Battery Point --------------------------------------------------------------------------------------------

func _h_battery() -> void:
	var p := BATTERY
	keep_clear.append([p, 8.0])
	keep_clear.append([GUN, 8.0])
	add_tower(Vector3(-29, 0, -106))
	add_tower(Vector3(-10, 0, -130))
	place("gun_pit", GUN, 180.0)
	gun = place("coast_gun", GUN, 180.0)
	place("lighthouse", LIGHTHOUSE, 150.0)
	_footprints.append(Rect2(LIGHTHOUSE.x - 5, LIGHTHOUSE.z - 5, 10, 10))
	for c in [["sandbags", Vector3(-9, 0, -101), 0.0], ["sandbags", Vector3(9, 0, -101), 0.0], ["sandbags", Vector3(-22, 0, -121), 90.0],
			["shell_rack", Vector3(31.4, 0, -112), 180.0], ["shell_rack", Vector3(34.2, 0, -112), 180.0], ["shell_trolley", Vector3(27, 0, -110), 200.0],
			["guard_house", Vector3(38, 0, -126), -90.0], ["tent", Vector3(-20, 0, -102), 0.0], ["crate", Vector3(10, 0, -131), 10.0],
			["crate", Vector3(11.4, 0, -130.4), 45.0], ["hedgehog", Vector3(12, 0, -103), 0.0], ["cable_drum", Vector3(-43, 0, -103), 0.0],
			["booth", Vector3(-6, 0, -106), 0.0], ["anchor_old", Vector3(42, 0, -104), 0.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(8, 0, -118), Vector3(-26, 0, -128), Vector3(38, 0, -106)])
	add_speaker(Vector3(14, 0, -100.6), 0.0)
	# boulders break the sea on the outer side (but for the gap where Skarn climbs ashore, his wreck behind him)
	var rocks: Array = []
	for i in [0, 1, 2, 5, 6]:
		rocks.append(Transform3D(Basis(Vector3.UP, (0.0 if i % 2 else PI) + rng.randf_range(-0.12, 0.12)),
				Vector3(-39.0 + 13.0 * i, Sea.LEVEL - rng.randf_range(0.3, 0.8), -139.0 + rng.randf_range(-0.8, 0.8))))
	# the breakwaters either side of the harbour mouth
	for sx in [-1.0, 1.0]:
		for i in 12:
			rocks.append(Transform3D(Basis(Vector3.UP, (0.0 if i % 2 else PI) + rng.randf_range(-0.07, 0.07)),
					Vector3(sx * (90.0 + 11.2 * i), Sea.LEVEL, -112.0 + rng.randf_range(-0.5, 0.5))))
	scatter("breakwater", rocks, true)


# --- lamps, boats, life ---------------------------------------------------------------------------------------

func _h_lamps() -> void:
	var lit := 0
	for l in [[Rect2(-116, 61.4, 232, 0), 0.0, 24.0], [Rect2(-116, 24.6, 232, 0), 180.0, 26.0]]:
		var x: float = l[0].position.x
		while x < l[0].end.x:
			if not (absf(absf(x) - 43.0) < 6.0 or absf(x) < 8.0 or absf(absf(x) - 85.0) < 6.0):
				add_lamp(Vector3(x, 0, l[0].position.y), l[1], lit % 3 == 0)
				lit += 1
			x += l[2]
	for z in [-14.0, -34.0, -66.0]:
		add_lamp(Vector3(-6.2, 0, z), 90.0, z == -34.0)
		add_lamp(Vector3(6.2, 0, z - 9.0), -90.0, false)
	for p in [[Vector3(-78, 0, -18), 90.0], [Vector3(-79, 0, -42), 90.0], [Vector3(76.4, 0, -30), 90.0], [Vector3(88, 0, -5.6), 180.0], [Vector3(-6, 0, -99.4), 0.0], [Vector3(6, 0, -99.4), 0.0]]:
		add_lamp(p[0], p[1], false)


func _boat(n: String, p: Vector3, yaw: float, length: float, beam: float, lively := 1.0) -> Node3D:
	var b := place(n, Vector3(p.x, Sea.LEVEL, p.z), yaw, false)
	sea.float_on(b, length, beam, lively)
	boats.append(b)
	return b


func _h_water() -> void:
	sea = Sea.new()
	add_child(sea)
	var hulls := [Rect2(62, -90, 11.4, 63), Rect2(-46, -142, 39, 6), Rect2(19, -142, 27, 6), Rect2(-232, -115, 146, 7), Rect2(86, -115, 146, 7), Rect2(PONTOON.position + Vector2(0, 1), PONTOON.size - Vector2(0, 2))]
	sea.build(self, _land_far(), hulls, COAST)
	# the fishing fleet lies in the old basin, the rowing boats at the steps
	_boat("fishing_cutter_a", Vector3(-66, 0, 3.2), 4.0, 12.0, 3.8)
	_boat("fishing_cutter_b", Vector3(-52, 0, 3.0), 180.0, 12.0, 3.8)
	_boat("fishing_cutter_b", Vector3(-25.0, 0, -6.0), 91.0, 12.0, 3.8)
	_boat("fishing_cutter_a", Vector3(-37, 0, 2.8), -3.0, 12.0, 3.8)
	_boat("fishing_cutter_a", Vector3(34, 0, 3.0), 178.0, 12.0, 3.8)
	fleet = [_boat("fishing_cutter_b", Vector3(30.5, 0, -29.4), 180.0, 12.0, 3.8), _boat("fishing_cutter_a", Vector3(44, 0, -29.6), 183.0, 12.0, 3.8),
		_boat("fishing_cutter_b", Vector3(57, 0, -29.2), 178.0, 12.0, 3.8)]
	_boat("rowboat", Vector3(-73.8, 0, -8), 84.0, 4.2, 1.5, 1.8)
	_boat("rowboat", Vector3(-72.4, 0, -12), 100.0, 4.2, 1.5, 1.8)
	_boat("rowboat", Vector3(24.2, 0, -8), 92.0, 4.2, 1.5, 1.8)
	_boat("rowboat", Vector3(60, 0, 4.4), 10.0, 4.2, 1.5, 1.8)
	_boat("rowboat", Vector3(-24.0, 0, -58), 88.0, 4.2, 1.5, 1.8)
	_boat("rowboat", Vector3(-30, 0, -96.0), 3.0, 4.2, 1.5, 1.8)
	sea.float_on(freighter, 40.0, 11.0, 0.35)
	# ships far out in the roads
	for s in [[Vector3(-176, 0, -246), 12.0], [Vector3(150, 0, -254), 170.0], [Vector3(226, 0, -206), 200.0]]:
		var f := place("far_ship", Vector3(s[0].x, Sea.LEVEL, s[0].z), s[1], false)
		sea.float_on(f, 40.0, 10.0, 0.4)


func _h_life() -> Dictionary:
	return {
		"pieces": [
			["street_clock", Vector3(10, 0, 60), 180.0], ["ad_column", Vector3(-12, 0, 86), 0.0], ["ad_column", Vector3(33, 0, 60), 0.0],
			["kiosk", Vector3(15, 0, 92), -90.0], ["handcart", Vector3(-94, 0, 58.6), 80.0], ["handcart", Vector3(20, 0, 46), 10.0],
			["street_pump", Vector3(18, 0, 24.8), 0.0], ["bins", Vector3(-36, 0, 60.4), 0.0], ["crate_stack", Vector3(-12, 0, 101), 0.0],
			["coal_sacks", Vector3(64.8, 0, 38), 0.0], ["bench", Vector3(-19, 0, 98), 90.0], ["bench", Vector3(20, 0, 86), -90.0],
			["planter", Vector3(-10, 0, 78.6), 0.0], ["planter", Vector3(10, 0, 102), 0.0],
		],
		"wires": [[Vector3(-120, 0, 77.2), Vector3(-24, 0, 77.2), 22.0], [Vector3(24, 0, 77.2), Vector3(120, 0, 77.2), 22.0]],
		"rows": [[Vector3(-118, 0, 60.4), Vector3(-94, 0, 60.4), ["tree"], 9.0, 0.9], [Vector3(94, 0, 60.4), Vector3(118, 0, 60.4), ["tree"], 9.0, 0.9]],
		"spots": [["tree", Vector3(-18, 0, 80), 0.9], ["tree", Vector3(18, 0, 99), 1.0]],
		"cars": [[Vector3(-116, 0, 74.4), Vector3(-28, 0, 74.4), 0.4, ["lorry_open", "car_black", "lorry_open", "car_green"]],
			[Vector3(116, 0, 74.4), Vector3(40, 0, 74.4), 0.4, ["car_black", "lorry_open", "car_red"]],
			[Vector3(39.4, 0, 28), Vector3(39.4, 0, 58), 0.3, ["lorry_open"]]],
		"walls": [[Rect2(-124, 24, 248, 80), 40, ["fish_crates", "coal_sacks", "bins", "crate_stack", "bicycle", "handcart", "lobster_pots"]]],
		"cafes": 3, "scaffolds": 1, "laundry": 12,
		"flocks": [[Rect2(-20, 78, 40, 22), 1], [Rect2(-104, 26, 34, 28), 1], [Rect2(-22, 26, 40, 30), 1]],
		"bushes": [[Rect2(-44, -132, 24, 14), 7, ["bush_b", "bush_c"]], [Rect2(32, -131, 11, 28), 6, ["bush_c", "bush_b"]], [Rect2(-122, -76, 44, 30), 7, ["bush_c"]]],
	}
