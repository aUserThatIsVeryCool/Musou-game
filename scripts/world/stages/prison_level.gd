class_name PrisonLevel
extends Level
## Stage 2 map: Blackwater Prison at night. The hero comes up the approach road from the south. Three
## searchlight towers watch the approach; the main gate in the south wall only opens once they are
## dark. Inside the walls: the courtyard, three cell blocks (Ilya Sorn is in block C, to the north),
## the kennels and the warden's house. The town's houses crowd round the outside of the walls.

const H := 80.0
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

const P_OPEN := [
	Rect2(-50, 31, 100, 49),          # approach (outside the south wall)
	Rect2(-48, -60, 96, 88),          # courtyard
	Rect2(-8, 22, 16, 16),            # gateway
	Rect2(-80, 60, 160, 14),          # town road (east-west, south of the approach)
]
const P_STREETS := [Rect2(-8, 30, 16, 50), Rect2(-80, 60, 160, 14), Rect2(-8, -40, 16, 66)]

var cell_doors: Array = []          # [Node3D door part or null] per block
var block_nodes: Array = []
var searchlights: Array = []        # {tower: Watchtower, lamp: Node3D}


func build() -> void:
	_init_world(H, 1952)
	steps = false
	gate_pos = GATE
	streets = P_STREETS
	open_rects = P_OPEN
	facing_rects = [P_OPEN[3], P_OPEN[0]]
	fill_names = ["bld_block_a", "bld_block_b", "bld_house_a", "bld_house_b", "bld_house_c", "bld_shop"]
	player_start = Vector3(0, 0, 72)
	spawns = [Vector3(-74, 0, 66), Vector3(74, 0, 66), Vector3(-40, 0, 40), Vector3(40, 0, 44),
		Vector3(-40, 0, -50), Vector3(40, 0, -30), Vector3(0, 0, -56)]
	map_areas = [[Rect2(-WALL_X, WALL_N, WALL_X * 2, WALL_S - WALL_N), Color(0.22, 0.2, 0.24, 0.9)],
		[P_OPEN[0], Color(0.26, 0.24, 0.2, 0.8)]]
	# the whole compound is off limits to the town's houses
	_footprints.append(Rect2(-WALL_X - 2, WALL_N - 2, WALL_X * 2 + 4, WALL_S - WALL_N + 4))
	_p_ground()
	_p_walls()
	_p_blocks()
	_p_approach()
	_fill_city()
	_p_lamps()
	_bounds()


func _p_ground() -> void:
	ground(Rect2(-H - 60, -H - 60, H * 2 + 120, H * 2 + 120), 0.0, "cobblestone", 5.0, Color(0.62, 0.6, 0.6))
	ground(Rect2(-WALL_X, WALL_N, WALL_X * 2, WALL_S - WALL_N), 0.04, "gravel", 5.0, Color(0.56, 0.54, 0.52))
	ground(P_OPEN[0], 0.04, "dirt", 6.0, Color(0.5, 0.47, 0.44))
	for s in P_STREETS:
		ground(s, 0.05, "concrete", 6.0, Color(0.7, 0.68, 0.66))


func _p_walls() -> void:
	# south wall with the gate
	for x in [13.0, 23.0, 33.0, 43.0]:
		for sx in [-1.0, 1.0]:
			place("prison_wall", Vector3(sx * x, 0, WALL_S), 0.0)
	for z in range(int(WALL_N) + 5, int(WALL_S), 10):
		for sx in [-1.0, 1.0]:
			place("prison_wall", Vector3(sx * WALL_X, 0, z), 90.0)
	for x in range(-45, 50, 10):
		place("prison_wall", Vector3(x, 0, WALL_N), 0.0)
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
	# corner guard towers on the walls (no searchlights)
	for p in [Vector3(-WALL_X + 3, 0, WALL_N + 3), Vector3(WALL_X - 3, 0, WALL_N + 3)]:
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
			["truck", Vector3(-38, 0, 6), 90.0], ["barricade", Vector3(0, 0, -30), 0.0],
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
	# regime banners on the wall
	for x in [-23.0, 23.0]:
		_banner(Vector3(x, 5.0, WALL_S + 0.6), 0.0, false)


func _p_lamps() -> void:
	for x in [-60.0, -36.0, -12.0, 12.0, 36.0, 60.0]:
		add_lamp(Vector3(x, 0, 60.5), 0.0, int(x) % 24 == 12 or int(x) % 24 == -12)
	for z in [-10.0, 6.0]:
		add_lamp(Vector3(-8.5, 0, z), 90.0, true)
		add_lamp(Vector3(8.5, 0, z), -90.0, false)
