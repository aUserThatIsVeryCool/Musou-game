class_name PrisonLevel
extends Level
## Stage 2 map: Blackwater Prison at night. The hero comes up the approach road from the south. Three
## searchlight towers watch the approach; the main gate in the south wall only opens once they are
## dark. Inside the walls: the courtyard, three cell blocks (Ilya Sorn is in block C, to the north),
## the kennels and the warden's house. The town's houses crowd round the outside of the walls.
## Behind the north wall lies the way out for the breakout: the work gate opens onto the exercise yard,
## the quarry road runs north through the lower town (Mill Street crosses it; the garrison's barracks
## and the stone yard flank it) to the quarry halt, where the rebels' train waits. Wire fences seal the
## lower town off from the approach until the breakout.

const BOUNDS_P := Rect2(-90, -196, 180, 276)   # x -90..90, z -196..80
const WALL_S := 30.0      # south wall (with the gate)
const WALL_N := -62.0
const WALL_X := 50.0
const GATE := Vector3(0, 0, 30)
const TOWERS := [Vector3(-34, 0, 40), Vector3(34, 0, 40), Vector3(0, 0, 58)]
const BLOCKS := [
	{"id": "A", "pos": Vector3(-28, 0, -6), "rot": 0.0},
	{"id": "B", "pos": Vector3(28, 0, -6), "rot": 0.0},
	{"id": "C", "pos": Vector3(0, 0, -46), "rot": 0.0},
]
const KENNELS := [Vector3(-40, 0, 66), Vector3(40, 0, 20), Vector3(-38, 0, -32)]
const WARDEN_HOUSE := Vector3(30, 0, -50)
const NORTH_GATE := Vector3(0, 0, -62)         # the work gate, opened for the breakout
const YARD := Rect2(-50, -112, 100, 46)        # the exercise yard behind the north wall
const ROADBLOCKS := [Vector3(0, 0, -108), Vector3(0, 0, -146), Vector3(0, 0, -172)]
const HALT := Vector3(0, 0, -184)
## Street entrances: the approach and the town in the south (used until the breakout), the lower town's
## in the north (used after it).
const SOUTH_SPAWNS := [Vector3(-84, 0, 66), Vector3(84, 0, 66), Vector3(-40, 0, 40), Vector3(40, 0, 44),
	Vector3(-40, 0, -50), Vector3(40, 0, -30), Vector3(0, 0, -56)]
const NORTH_SPAWNS := [Vector3(-86, 0, -147), Vector3(86, 0, -147), Vector3(-56, 0, -192), Vector3(56, 0, -192),
	Vector3(-46, 0, -168), Vector3(46, 0, -168), Vector3(60, 0, -126), Vector3(-70, 0, -126)]

const P_OPEN := [
	Rect2(-50, 31, 100, 49),          # 0 approach (outside the south wall)
	Rect2(-48, -60, 96, 88),          # 1 courtyard
	Rect2(-8, 22, 16, 16),            # 2 gateway
	Rect2(-90, 60, 180, 14),          # 3 town road (east-west, south of the approach)
	Rect2(-8, -70, 16, 12),           # 4 work gate
	YARD,                             # 5 exercise yard
	Rect2(-8, -196, 16, 84),          # 6 quarry road (north-south)
	Rect2(-90, -152, 180, 10),        # 7 Mill Street (west-east)
	Rect2(20, -138, 50, 22),          # 8 garrison barracks yard
	Rect2(-78, -138, 50, 22),         # 9 stone yard
	Rect2(-60, -196, 120, 24),        # 10 quarry halt
	Rect2(-50, -172, 8, 20),          # 11 chapel lane
	Rect2(42, -172, 8, 20),           # 12 coal lane
]
const P_STREETS := [Rect2(-8, 30, 16, 50), Rect2(-90, 60, 180, 14), Rect2(-8, -40, 16, 66),
	Rect2(-8, -196, 16, 84), Rect2(-90, -152, 180, 10), Rect2(-50, -172, 8, 20), Rect2(42, -172, 8, 20)]

var cell_doors: Array = []          # [Node3D door part or null] per block
var block_nodes: Array = []
var searchlights: Array = []        # {tower: Watchtower, lamp: Node3D}
var north_doors: Array[Node3D] = []
var north_body: StaticBody3D
var _north_cells: Array[Vector2i] = []


func build() -> void:
	_init_world_rect(BOUNDS_P, 1952)
	steps = false
	gate_pos = GATE
	streets = P_STREETS
	open_rects = P_OPEN
	facing_rects = [P_OPEN[3], P_OPEN[0], P_OPEN[5], P_OPEN[6], P_OPEN[7], P_OPEN[8], P_OPEN[9], P_OPEN[10]]
	fill_names = ["bld_block_a", "bld_block_b", "bld_house_a", "bld_house_b", "bld_house_c", "bld_shop"]
	player_start = Vector3(0, 0, 72)
	slogans = [3, 3, 2, 4, 1]
	spawns = SOUTH_SPAWNS
	map_areas = [[Rect2(-WALL_X, WALL_N, WALL_X * 2, WALL_S - WALL_N), Color(0.22, 0.2, 0.24, 0.9)],
		[P_OPEN[0], Color(0.26, 0.24, 0.2, 0.8)], [YARD, Color(0.24, 0.22, 0.22, 0.85)],
		[P_OPEN[8], Color(0.26, 0.24, 0.2, 0.85)], [P_OPEN[9], Color(0.3, 0.28, 0.26, 0.85)],
		[P_OPEN[10], Color(0.25, 0.3, 0.35, 0.8)]]
	# the whole compound is off limits to the town's houses, and so are the wire fences
	_footprints.append(Rect2(-WALL_X - 2, WALL_N - 2, WALL_X * 2 + 4, WALL_S - WALL_N + 4))
	for sx in [-1.0, 1.0]:
		_footprints.append(Rect2(WALL_X if sx > 0 else -bounds.end.x, -68, bounds.end.x - WALL_X, 4))
	_p_ground()
	_p_walls()
	_p_blocks()
	_p_approach()
	_p_north()
	_fill_city()
	_p_lamps()
	_bounds()
	life = {
		"pieces": [
			["quarry_derrick", Vector3(14, 0, -182), 0.0], ["quarry_derrick", Vector3(-46, 0, -131), 0.0], ["stone_blocks", Vector3(-60, 0, -126), 20.0], ["stone_blocks", Vector3(-34, 0, -122), 90.0],
			["stone_blocks", Vector3(-72, 0, -122), 70.0], ["stone_blocks", Vector3(-46, 0, -119), 0.0], ["stone_blocks", Vector3(24, 0, -176), 15.0], ["stone_blocks", Vector3(-14, 0, -184), 0.0],
			["stone_blocks", Vector3(41, 0, -176), 100.0], ["stone_blocks", Vector3(-38, 0, -176), 80.0], ["stone_blocks", Vector3(-52, 0, -188), 0.0],
			["lorry_open", Vector3(-24, 0, -187), 60.0], ["lorry_open", Vector3(-62, 0, -132), 0.0], ["lorry_army", Vector3(37, 0, -119), 90.0], ["lorry_army", Vector3(54, 0, -119), 95.0],
			["lorry_army", Vector3(38, 0, 70), 90.0], ["lorry_army", Vector3(-54, 0, 70), -90.0], ["crate_stack", Vector3(50, 0, -128), 30.0], ["crate_stack", Vector3(36, 0, -186), 0.0],
			["crate_stack", Vector3(-43, 0, 52), 90.0], ["coal_sacks", Vector3(-44, 0, 44), 90.0], ["coal_sacks", Vector3(44, 0, 54), 90.0], ["coal_sacks", Vector3(57, 0, -176), 0.0],
			["handcart", Vector3(26, 0, 44), 40.0], ["handcart", Vector3(-20, 0, 48), 210.0], ["handcart", Vector3(-30, 0, -132), 0.0], ["bins", Vector3(-16.4, 0, 36), 0.0],
		],
		"wires": [[Vector3(-86, 0, -142.8), Vector3(86, 0, -142.8), 21.5], [Vector3(-86, 0, 61.4), Vector3(-13, 0, 61.4), 18.4], [Vector3(13, 0, 61.4), Vector3(86, 0, 61.4), 18.4]],
		"cars": [[Vector3(-84, 0, 70.6), Vector3(-44, 0, 70.6), 0.4, ["car_black"]], [Vector3(84, 0, 70.6), Vector3(48, 0, 70.6), 0.4, ["car_black"]]],
		"walls": [[Rect2(-90, -178, 180, 78), 22, ["bins", "coal_sacks", "crate_stack", "bicycle", "handcart"]], [Rect2(-90, -80, 180, 146), 26, ["bins", "coal_sacks", "bicycle", "handcart"]]],
		"scaffolds": 1, "laundry": 14,
		"flocks": [[Rect2(-40, 36, 80, 20), 1], [Rect2(-40, -108, 80, 36), 1]],
		"rows": [[Vector3(-86, 0, 73), Vector3(86, 0, 73), ["tree_dead", "tree_yellow", "tree"], 12.0], [Vector3(-86, 0, -151.2), Vector3(86, 0, -151.2), ["tree_yellow", "tree_dead"], 13.0],
			[Vector3(-9.6, 0, -118), Vector3(-9.6, 0, -140), ["tree_yellow", "tree_c"], 11.0], [Vector3(9.6, 0, -118), Vector3(9.6, 0, -140), ["tree_c", "tree_yellow"], 11.0]],
		"spots": [["pine_b", Vector3(-76, 0, -120)], ["pine_a", Vector3(-75, 0, -135)], ["pine_a", Vector3(-57, 0, -193)], ["pine_b", Vector3(56, 0, -193)],
			["tree_dead", Vector3(-46, 0, 40)], ["tree_dead", Vector3(47, 0, 38)]],
		"bushes": [[Rect2(-50, 31, 100, 29), 16, ["bush_c"]], [Rect2(-78, -138, 50, 22), 9, ["bush_c", "bush_b"]], [Rect2(20, -138, 50, 22), 7, ["bush_c"]],
			[Rect2(-60, -196, 120, 24), 12, ["bush_c", "bush_a"]]],
	}
	backdrop({"seed": 1952, "n": "quarry", "s": "houses", "w": "woods", "e": "woods", "far": "none", "far_s": "town",
		"hills": 1.6, "ground": ["dirt", "clods", Color(0.9, 0.88, 0.86)], "trees": ["pine_a", "pine_b", "pine_b", "pine_a", "tree_dead", "tree_yellow"],
		"vistas": {"s": ["church_a"]}, "land": [["land_castle", -196, -96, 90.0, 1.25]]})


func _p_ground() -> void:
	soil = {"dirt": 0.5, "dirt_tint": Color(0.7, 0.69, 0.7), "moss": 0.8}   # damp and overgrown
	ground(bounds.grow(60.0), 0.0, "cobblestone", "setts_moss", Color(0.94, 0.94, 0.96))
	ground(Rect2(-WALL_X, WALL_N, WALL_X * 2, WALL_S - WALL_N), 0.04, "gravel", "stones", Color(0.86, 0.83, 0.82))
	ground(P_OPEN[0], 0.04, "dirt", "clods", Color(0.9, 0.88, 0.86))
	for i in P_STREETS.size():
		var s: Rect2 = P_STREETS[i]
		if i == 0 or i == 2:         # flagstones up to the gate and through the courtyard
			ground(s, 0.056, "plaza_tiles", "slabs_square", Color(0.92, 0.92, 0.92))
		elif i < 5:                  # the roads of the town
			ground(s, 0.05 + (0.003 if s.size.y > s.size.x else 0.0), "asphalt", "asphalt", Color(0.9, 0.91, 0.94))
		else:
			ground(s, 0.05, "cobblestone", "setts_dark", Color(0.95, 0.95, 0.97))
	# inside the walls: weeds along the foot of the walls, concrete round the cell blocks, flagstones to their doors
	for sx in [-1.0, 1.0]:
		ground(Rect2(46.2 if sx > 0 else -49.4, WALL_N + 0.6, 3.2, 90.8), 0.044, "dirt", "grass", Color(0.8, 0.84, 0.76))
		ground(Rect2(9.0 if sx > 0 else -46.0, WALL_N + 0.6, 37.0, 2.6), 0.044, "dirt", "grass", Color(0.8, 0.84, 0.76))
		ground(Rect2(8.0 if sx > 0 else -30.0, 0.8, 22.0, 3.4), 0.052, "plaza_tiles", "slabs", Color(0.86, 0.86, 0.88))
	for b in BLOCKS:
		ground(Rect2(b.pos.x - 13.8, b.pos.z - 6.8, 27.6, 13.6), 0.048, "concrete", "concrete", Color(0.74, 0.74, 0.76))
	ground(YARD, 0.04, "gravel", "stones", Color(1.0, 0.98, 0.98))
	for i in [8, 9]:
		ground(P_OPEN[i], 0.045, "dirt", "clods", Color(0.9, 0.88, 0.86))
	ground(P_OPEN[10], 0.045, "gravel", "rubble", Color(0.75, 0.74, 0.74))


func _p_walls() -> void:
	# south wall with the gate
	for x in [13.0, 23.0, 33.0, 43.0]:
		for sx in [-1.0, 1.0]:
			place("prison_wall", Vector3(sx * x, 0, WALL_S), 0.0)
	for z in range(int(WALL_N) + 5, int(WALL_S), 10):
		for sx in [-1.0, 1.0]:
			place("prison_wall", Vector3(sx * WALL_X, 0, z), 90.0)
	for x in [13.0, 23.0, 33.0, 43.0]:     # the north wall, with the work gate in the middle
		for sx in [-1.0, 1.0]:
			place("prison_wall", Vector3(sx * x, 0, WALL_N), 0.0)
	var ng := place("prison_gate", NORTH_GATE, 180.0, false)
	var pp: Dictionary = AssetMeta.PROPS
	if pp.has("prison_gate"):
		for bx in pp["prison_gate"]["boxes"]:
			if absf(float(bx.c[0])) > 5.5:
				add_box(NORTH_GATE, 180.0, Vector3(bx.c[0], bx.c[1], bx.c[2]), Vector3(bx.s[0], bx.s[1], bx.s[2]))
	else:
		for sx in [-1.0, 1.0]:
			add_box(NORTH_GATE, 180.0, Vector3(sx * 6.8, 4.5, 0), Vector3(2.6, 9, 6))
	for side in [["door_L", -1.0], ["door_R", 1.0]]:
		var d := ng.find_child(side[0], true, false) as Node3D
		if d:
			d.set_meta("swing", d.rotation.y + side[1] * deg_to_rad(-105.0))
			north_doors.append(d)
	north_body = StaticBody3D.new()
	north_body.collision_layer = 1
	add_child(north_body)
	_north_cells = add_box(NORTH_GATE, 0.0, Vector3(0, 4, 0), Vector3(10.4, 8, 1.2), north_body)
	# the gate: posts collide, the doors are opened by the mission
	var g := place("prison_gate", GATE, 0.0, false)
	var props: Dictionary = AssetMeta.PROPS   # not constant-folded: the prop may not be built yet
	if props.has("prison_gate"):
		for bx in props["prison_gate"]["boxes"]:
			if absf(float(bx.c[0])) > 5.5:
				add_box(GATE, 0.0, Vector3(bx.c[0], bx.c[1], bx.c[2]), Vector3(bx.s[0], bx.s[1], bx.s[2]))
	else:
		for sx in [-1.0, 1.0]:
			add_box(GATE, 0.0, Vector3(sx * 6.8, 4.5, 0), Vector3(2.6, 9, 6))
	gate_doors = []
	for side in [["door_L", -1.0], ["door_R", 1.0]]:
		var d := g.find_child(side[0], true, false) as Node3D
		if d:
			d.set_meta("swing", d.rotation.y + side[1] * deg_to_rad(-105.0))
			d.set_meta("rot0", d.rotation.y)
			gate_doors.append(d)
	gate_body = StaticBody3D.new()
	gate_body.collision_layer = 1
	add_child(gate_body)
	_gate_cells = add_box(GATE, 0.0, Vector3(0, 4, 0), Vector3(10.4, 8, 1.2), gate_body)
	# searchlight towers on the approach
	for p in TOWERS:
		var t := add_tower(p)
		var lamp := scene("searchlight").instantiate() as Node3D
		t.model.add_child(lamp)
		lamp.position = Vector3(0, 7.25, 0)
		lamp.rotation.y = PI if p.z > 50.0 else 0.0
		surface_detail(lamp)
		searchlights.append({"tower": t, "lamp": lamp})
	# corner guard towers inside the walls (no searchlights), with room to walk round them
	for p in [Vector3(-WALL_X + 4.2, 0, WALL_N + 4.2), Vector3(WALL_X - 4.2, 0, WALL_N + 4.2)]:
		add_tower(p)


func _p_blocks() -> void:
	for b in BLOCKS:
		var n := add_building("cell_block", b.pos, b.rot)
		block_nodes.append(n)
		cell_doors.append(n.find_child("door", true, false))
	add_building("guard_house", WARDEN_HOUSE, 180.0)
	add_building("guard_house", Vector3(-30, 0, -50), 180.0)
	for k in KENNELS:
		place("kennel", k, 0.0 if k.z > 0 else 180.0)
	# fences and cover in the yard
	for f in [[Vector3(-20, 0, 12), 0.0], [Vector3(20, 0, 12), 0.0], [Vector3(-14, 0, -26), 90.0],
			[Vector3(14, 0, -26), 90.0]]:
		place("barbed_fence", f[0], f[1])
	for c in [["crate", Vector3(-40, 0, 18), 10.0], ["crate", Vector3(41, 0, -18), 30.0],
			["sandbags", Vector3(-6, 0, 20), 0.0], ["sandbags", Vector3(6, 0, 20), 0.0],
			["lorry_army", Vector3(-38, 0, 6), 90.0], ["barricade", Vector3(0, 0, -30), 0.0],
			["sandbags", Vector3(-8, 0, -34), 0.0], ["sandbags", Vector3(8, 0, -34), 0.0]]:
		if scene(c[0]) != null:
			place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(-42, 0, 22), Vector3(42, 0, -24), Vector3(-20, 0, -52)])
	add_speaker(Vector3(-46, 0, 0), 90.0)
	add_speaker(Vector3(46, 0, -40), -90.0)
	add_speaker(Vector3(12, 0, 24), 180.0)


func _p_approach() -> void:
	# barbed wire rows with gaps, guard huts and the kennels' run
	for row in [[46.0, [-40.0, -28.0, -16.0, 16.0, 28.0, 40.0]], [36.0, [-44.0, -22.0, 22.0, 44.0]]]:
		for x in row[1]:
			place("barbed_fence", Vector3(x, 0, row[0]), 0.0)
	add_building("guard_house", Vector3(-22, 0, 66), 0.0)
	add_building("guard_house", Vector3(22, 0, 66), 0.0)
	for c in [["car_wreck", Vector3(-12, 0, 50), 20.0], ["rubble", Vector3(14, 0, 54), 0.0],
			["hedgehog", Vector3(-6, 0, 40), 20.0], ["hedgehog", Vector3(8, 0, 44), 60.0],
			["crate", Vector3(30, 0, 52), 10.0], ["barricade", Vector3(0, 0, 50), 0.0]]:
		place(c[0], c[1], c[2])
	for b in [[Vector3(-46, 0, 52), 90.0], [Vector3(46, 0, 52), -90.0]]:
		Destructible.create(self, "billboard", "billboard", b[0], b[1], 260.0)
	add_speaker(Vector3(-9, 0, 62), 90.0)
	paint(3, Vector3(-13.6, 0, WALL_S + 0.5), Vector3.BACK, 3.6, false, 2.3)     # "Free Ilya", right beside the gate
	paint(2, Vector3(33.0, 0, WALL_S + 0.5), Vector3.BACK, 2.6, false, 1.9)
	# regime banners on the wall
	for x in [-23.0, 23.0]:
		_banner(Vector3(x, 5.0, WALL_S + 0.6), 0.0, false)


## The work gate swings open: the way out for the breakout.
func open_north_gate() -> void:
	for d in north_doors:
		var t := d.create_tween()
		t.tween_property(d, "rotation:y", float(d.get_meta("swing")), 2.5).set_trans(Tween.TRANS_SINE)
	if north_body:
		north_body.queue_free()
		north_body = null
	for c in _north_cells:
		astar.set_point_solid(c, false)
	Fx.dust(NORTH_GATE + Vector3(0, 0, -2), 3.0)


## Behind the north wall: the wire that seals off the lower town, the exercise yard, the garrison's
## barracks, the stone yard and the quarry halt with the rebels' train.
func _p_north() -> void:
	# wire from the prison's north corners to the edges of the town
	for sx in [-1.0, 1.0]:
		var x := WALL_X + 3.0
		while x < bounds.end.x:
			place("barbed_fence", Vector3(sx * x, 0, -66), 0.0)
			x += 6.0
	# the exercise yard: wire round it (gaps to the lanes of the town), towers, a guard post
	for sx in [-1.0, 1.0]:
		for z in [-69.0, -75.0, -81.0, -93.0, -99.0, -105.0]:
			place("barbed_fence", Vector3(sx * YARD.end.x, 0, z), 90.0)
		for x in [11.0, 17.0, 23.0, 29.0, 35.0, 41.0, 47.0]:
			place("barbed_fence", Vector3(sx * x, 0, YARD.position.y), 0.0)
	for p in [Vector3(-44, 0, -106), Vector3(44, 0, -72)]:
		add_tower(p)
	add_building("guard_house", Vector3(40, 0, -100), 270.0)
	place("kennel", Vector3(-40, 0, -74), 180.0)
	for c in [["sandbags", Vector3(-6, 0, -76), 0.0], ["sandbags", Vector3(6, 0, -76), 0.0],
			["barricade", Vector3(-14, 0, -92), 20.0], ["barricade", Vector3(16, 0, -86), -15.0],
			["crate", Vector3(-30, 0, -96), 10.0], ["bench", Vector3(-24, 0, -70), 0.0],
			["bench", Vector3(24, 0, -70), 0.0], ["rubble", Vector3(30, 0, -90), 0.0]]:
		place(c[0], c[1], c[2])
	# roadblocks on the quarry road (the garrison mans them when the breakout starts)
	for r in ROADBLOCKS:
		for sx in [-1.0, 1.0]:
			place("barricade", r + Vector3(sx * 4.5, 0, 2), 0.0)
			place("sandbags", r + Vector3(sx * 6.5, 0, -2), 0.0)
		place("hedgehog", r + Vector3(0, 0, -5), 30.0)
	# the garrison's barracks yard
	var b: Rect2 = P_OPEN[8]
	for t in [[Vector3(30, 0, -131), 0.0], [Vector3(44, 0, -131), 0.0], [Vector3(58, 0, -131), 0.0]]:
		place("tent", t[0], t[1])
	for c in [["apc", Vector3(62, 0, -121), 90.0], ["crate", Vector3(26, 0, -120), 0.0],
			["crate", Vector3(27.2, 0, -119), 30.0], ["booth", Vector3(22, 0, -134), 0.0]]:
		place(c[0], c[1], c[2])
	add_tower(Vector3(b.end.x - 3, 0, b.position.y + 3))
	# the stone yard: heaps of quarry stone and coal for the prison's stoves
	for h in [[Vector3(-68, 0, -130), 0.0], [Vector3(-54, 0, -122), 60.0], [Vector3(-38, 0, -130), 20.0]]:
		place("coal_pile", h[0], h[1])
	for c in [["steel_beams", Vector3(-62, 0, -119), 90.0], ["rubble", Vector3(-46, 0, -134), 0.0]]:
		place(c[0], c[1], c[2])
	# the quarry halt: a siding along the edge of the town with the rebels' train, a signal box
	var x := bounds.position.x + 2.0
	while x < bounds.end.x:
		place("rail_track", Vector3(x + 6.0, 0, -190), 0.0, false)
		x += 12.0
	for w in [-40.0, -28.0, 30.0, 42.0]:
		place("rail_wagon", Vector3(w, 0, -190), 0.0)
	for c in [["booth", Vector3(-20, 0, -178), 0.0], ["crate", Vector3(20, 0, -178), 15.0],
			["crate", Vector3(21.2, 0, -177), 40.0], ["car_wreck", Vector3(-46, 0, -180), 70.0],
			["coal_pile", Vector3(50, 0, -180), 0.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(-20, 0, -100), Vector3(20, 0, -144), Vector3(-30, 0, -180),
		Vector3(40, 0, -122)])
	add_speaker(Vector3(-9, 0, -128), 90.0)
	add_speaker(Vector3(9, 0, -160), -90.0)
	for z in [-120.0, -136.0, -160.0]:
		add_lamp(Vector3(-7.4, 0, z), 90.0, int(z) % 16 == 0)
		add_lamp(Vector3(7.4, 0, z), -90.0, false)
	for x2 in [-40.0, 40.0]:
		add_lamp(Vector3(x2, 0, -142.6), 0.0, true)


func _p_lamps() -> void:
	for x in [-60.0, -36.0, -12.0, 12.0, 36.0, 60.0]:
		add_lamp(Vector3(x, 0, 60.5), 0.0, int(x) % 24 == 12 or int(x) % 24 == -12)
	for z in [-10.0, 6.0]:
		add_lamp(Vector3(-8.5, 0, z), 90.0, true)
		add_lamp(Vector3(8.5, 0, z), -90.0, false)
