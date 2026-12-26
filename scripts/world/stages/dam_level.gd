class_name DamLevel
extends ShoreLevel
## Stage 5 map: the Kessel Dam, high above Kaldor, on a clear winter afternoon. A gorge 56 m deep splits the valley: the village
## of Kesselbach and its station lie on the south bank, the cableway and the switchyard on the west bank, the gravel works and the
## labour camp on the east bank. A steel arch bridge and an old stone bridge cross the gorge, the crest of the dam closes it in the
## north; behind it lies the lake, half frozen. Whoever is thrown over an edge is gone.
##
## The land is a list of rectangles (LAND), the raster of ShoreLevel does the rest; the country around it, the cliffs, the falls and
## the lake are built by Valley.

const BOUNDS_D := Rect2(-128, -142, 256, 252)   # x -128..128, z -142..110
const SHORE := -112.0                           # north of this lies the lake
const LAND := [
	Rect2(-128, 40, 256, 70),      # 0 the south bank: village and station
	Rect2(-128, -6, 88, 46),       # 1 the west bank
	Rect2(-128, -52, 96, 46),      # 2
	Rect2(-128, -112, 74, 60),     # 3
	Rect2(42, -10, 86, 24),        # 4 the east bank
	Rect2(34, -52, 94, 42),        # 5
	Rect2(54, -112, 74, 60),       # 6
]
const CREST := Rect2(-54, -110, 108, 18)
const PLATFORM := Rect2(-20, -122, 40, 36)
const ARCH_BRIDGE := Rect2(-32, -34, 66, 10)
const STONE_BRIDGE := Rect2(84, 14, 12, 26)

const STATION := Vector3(-66, 0, 83)
const SAWMILL := Vector3(66, 0, 88)
const CABLEWAY := Vector3(-100, 0, 6)
const GRAVEL := Vector3(110, 0, -30)
const SWITCHYARD := Vector3(-106, 0, -78)
const CAMP := Vector3(108, 0, -80)
const DAM := Vector3(0, 0, -101)
const TOWER := Vector3(0, 0, -118.4)            # the intake tower on the platform
const GATES := [Vector3(-55.5, 0, -101), Vector3(55.5, 0, -101)]
const CABLE_HOUSE := Vector3(-110, 0, 27)
const CABLE_TOWERS := [Vector3(-110, 0, 57), Vector3(-110, 0, 96)]
const ROPE_END := Vector3(-110, -58, 330)       # the lower station, far down in the valley
const PASS := Rect2(95, -4, 33, 8)              # the road over the pass: the avalanche buries it
const HOUSES_SHUT := [Vector3(-38, 0, -108.4), Vector3(38, 0, -108.4)]

const D_STREETS := [
	Rect2(-128, 62, 256, 10),      # 0 the valley road
	Rect2(-84, -108, 10, 170),     # 1 the west road
	Rect2(85, -108, 10, 170),      # 2 the east road
	Rect2(-74, -33, 42, 8),        # 3 to the arch bridge
	Rect2(34, -33, 51, 8),         # 4
	Rect2(-74, -106, 20, 10),      # 5 to the gates of the crest
	Rect2(54, -106, 31, 10),       # 6
	PASS,                          # 7
	Rect2(-6, 72, 12, 32),         # 8 from the end of the line up to the road
]
const D_OPEN := [
	Rect2(-128, -142, 256, 30),    # 0 the lake
	Rect2(-56, -112, 112, 152),    # 1 the gorge with the crest and both bridges
	Rect2(-20, 74, 40, 34),        # 2 the end of the line (start)
	Rect2(-24, 40, 52, 22),        # 3 the terrace over the gorge
	Rect2(-88, 72, 44, 36),        # 4 the station
	Rect2(44, 74, 60, 34),         # 5 the sawmill
	Rect2(-126, -10, 40, 52),      # 6 the cableway
	Rect2(-126, -106, 40, 54),     # 7 the switchyard
	Rect2(95, -52, 33, 46),        # 8 the gravel works
	Rect2(96, -106, 32, 52),       # 9 the camp
]

var valley: Valley
var gate_leaves: Array = []                     # [[left leaf, right leaf, body], ...] of the crest's two gates
var crest_open := false
var fences: Array = []                          # [from, to] of every electric fence (ElectricFence)
var wheel: Node3D                               # the big hand wheel on the platform (the chief engineer's entrance)
var gondolas: Array[Node3D] = []


func build() -> void:
	Snow.lie(1.0)
	winter = true
	_init_world_rect(BOUNDS_D, 1931)
	steps = false
	deep = true
	streets = D_STREETS
	open_rects = D_OPEN + D_STREETS
	facing_rects = [D_STREETS[0], D_STREETS[1], D_STREETS[2], D_OPEN[2], D_OPEN[3]]
	fill_names = ["bld_chalet_a", "bld_chalet_b", "bld_chalet_c"]
	player_start = Vector3(0, 0, 97)
	slogans = [0, 5, 7, 2]
	spawns = [Vector3(-124, 0, 67), Vector3(124, 0, 67), Vector3(-124, 0, 100), Vector3(124, 0, 0), Vector3(-124, 0, -29),
		Vector3(-79, 0, -106), Vector3(90, 0, -106), Vector3(-79, 0, 40), Vector3(90, 0, 48)]
	map_areas = [[Rect2(-128, -142, 256, 30), Color(0.60, 0.70, 0.76, 1.0)], [Rect2(-54, -92, 108, 40), Color(0.45, 0.44, 0.43, 1.0)],
		[Rect2(-32, -52, 66, 92), Color(0.45, 0.44, 0.43, 1.0)], [Rect2(-40, -6, 82, 46), Color(0.45, 0.44, 0.43, 1.0)],
		[Rect2(42, 14, 86, 26), Color(0.45, 0.44, 0.43, 1.0)]]
	for r in [CREST, PLATFORM, ARCH_BRIDGE, STONE_BRIDGE]:
		map_areas.append([r, Color(0.93, 0.89, 0.79, 1.0)])
	keep_open = [Rect2(-46, -35, 16, 12), Rect2(32, -35, 14, 12), Rect2(82, 8, 16, 8), Rect2(82, 38, 16, 10), Rect2(-76, -108, 22, 14), Rect2(54, -108, 22, 14)]
	_lay_out()
	_d_ground()
	_d_shore()
	_d_dam()
	_d_bridges()
	_d_village()
	_d_station()
	_d_sawmill()
	_d_cableway()
	_d_gravel()
	_d_switchyard()
	_d_camp()
	_d_wild()
	_bounds()
	valley = Valley.new()
	add_child(valley)
	valley.build(self)
	add_child(SnowPrints.new())
	life = _d_life()
	backdrop({"seed": 1931, "valley": true, "far": "city", "roofs": 0.42, "hills": 0.5})


# --- land, water and gorge ------------------------------------------------------------------------------------

func _lay_out() -> void:
	_new_raster(Vector2i(-64, -78), Vector2i(128, 134), SHORE)
	_fill(Rect2(-128, SHORE, 256, 230), DROP)
	for r in LAND:
		_fill(r, SOIL)
	for r in [CREST, PLATFORM, ARCH_BRIDGE, STONE_BRIDGE]:
		_fill(r, DECK)
	_no_way_over()
	_hold_back(func(k): return k == SOIL or k == DECK)


func _d_ground() -> void:
	soil = {"dirt": 1.35, "dirt_tint": Color(0.93, 0.97, 1.03), "moss": 0.0, "look": "snow_trodden"}
	var white := Color(0.93, 0.97, 1.03)
	for r in LAND:
		ground(r, 0.0, "snow", "snow", white)
	# roads: the wheels keep their tracks clear
	for i in D_STREETS.size():
		var s: Rect2 = D_STREETS[i]
		var up := 0.03 + (0.004 if s.size.y > s.size.x else 0.0)
		if i in [0, 1, 2]:
			ground(s, up, "asphalt", "asphalt", Color(1.05, 1.05, 1.1))
		else:
			ground(s, up, "snow", "snow_mud", Color(0.95, 0.96, 1.0))
	ground(Rect2(-20, 74, 40, 34), 0.045, "snow", "snow_trodden", white)
	ground(Rect2(-24, 42, 50, 20), 0.045, "cobblestone", "setts", Color(1.0, 1.0, 1.04))
	ground(Rect2(-84, 73, 40, 20), 0.045, "snow", "snow_trodden", white)
	ground(Rect2(-88, 97.6, 72, 3.6), 0.09, "concrete", "slabs", Color(1.0, 1.0, 1.04))     # the platform's edge
	ground(Rect2(48, 76, 44, 30), 0.045, "snow", "snow_trodden", Color(0.98, 0.95, 0.9))
	ground(Rect2(-116, -8, 32, 30), 0.045, "snow", "snow_trodden", white)
	ground(Rect2(97, -50, 30, 42), 0.045, "gravel", "gravel", Color(0.95, 0.96, 1.0))
	ground(Rect2(-125, -104, 38, 48), 0.045, "gravel", "gravel", Color(0.9, 0.92, 0.98))
	ground(Rect2(98, -104, 29, 46), 0.045, "snow", "snow_mud")
	# the crest: big slabs, the bridges
	ground(CREST, 0.02, "concrete", "slabs_square", Color(1.1, 1.1, 1.12))
	ground(PLATFORM, 0.03, "concrete", "slabs_square", Color(1.14, 1.13, 1.12))
	surface(ARCH_BRIDGE, "metal", 0.2)
	ground(STONE_BRIDGE.grow_side(SIDE_LEFT, -0.4).grow_side(SIDE_RIGHT, -0.4), 0.05, "cobblestone", "setts", Color(0.95, 0.95, 1.0))


## Where the land meets the lake: a low wall of blocks.
func _d_shore() -> void:
	for x in [[-128.0, -54.0], [54.0, 128.0]]:
		var w: float = x[1] - x[0]
		var c: float = (x[0] + x[1]) * 0.5
		_slab(Vector3(c, -2.3, SHORE + 0.45), Vector3(w, 4.6, 0.9), "ashlar", Color(0.5, 0.49, 0.48), false)
		_slab(Vector3(c, 0.12, SHORE + 0.4), Vector3(w, 0.5, 0.8), "ashlar", Color(0.62, 0.61, 0.6))


# --- the dam --------------------------------------------------------------------------------------------------

func _d_dam() -> void:
	place("dam_wall", DAM, 0.0, false)
	place("power_house", Vector3(35.5, Valley.BED + 0.2, -58.0), 0.0, false)
	for x in [44.5, 51.5]:
		place("penstock", DAM + Vector3(x, 0, 16.9), 0.0, false)
	place("intake_tower", TOWER, 0.0)
	for p in HOUSES_SHUT:
		place("valve_house", p + Vector3(0, 0, -5.0), 0.0)
	wheel = place("sluice_wheel", Vector3(-6.6, -0.35, -113.6), 72.0)       # (its top as high as his palm, see the chief engineer's entrance)
	place("sluice_wheel", Vector3(6.6, -0.35, -113.6), -72.0)
	for p in HOUSES_SHUT:
		place("sluice_wheel", p + Vector3(3.2, 0, 0.4), 0.0)
	# railings along both sides, open where the platform juts out and the valve houses stand
	var rails_: Array = []
	var along := func(a: Vector3, b: Vector3):
		var d := b - a
		var n := roundi(d.length() / 6.0)
		var yaw := atan2(-d.z, d.x)
		for i in n:
			rails_.append(Transform3D(Basis(Vector3.UP, yaw).scaled_local(Vector3(d.length() / n / 6.0, 1, 1)), a + d * ((i + 0.5) / n)))
	along.call(Vector3(-54, 0, -92.25), Vector3(-20, 0, -92.25))
	along.call(Vector3(20, 0, -92.25), Vector3(54, 0, -92.25))
	along.call(Vector3(-20, 0, -86.25), Vector3(20, 0, -86.25))
	along.call(Vector3(-20, 0, -121.75), Vector3(20, 0, -121.75))
	for s in [-1.0, 1.0]:
		along.call(Vector3(s * 19.75, 0, -92.0), Vector3(s * 19.75, 0, -86.0))
		along.call(Vector3(s * 19.75, 0, -122.0), Vector3(s * 19.75, 0, -110.0))
		along.call(Vector3(s * 20, 0, -109.75), Vector3(s * 34, 0, -109.75))
		along.call(Vector3(s * 42, 0, -109.75), Vector3(s * 54, 0, -109.75))
	scatter("crest_rail", rails_, true)
	for i in GATES.size():
		var g := place("crest_gate", GATES[i], -90.0 if i == 0 else 90.0)
		var l := g.find_child("door_l", true, false) as Node3D
		var r := g.find_child("door_r", true, false) as Node3D
		var b := StaticBody3D.new()
		b.collision_layer = 1
		add_child(b)
		var cells := add_box(GATES[i], 90.0, Vector3(0, 2.75, 0), Vector3(8.4, 5.5, 0.8), b)
		gate_leaves.append([l, r, b, cells])
	gate_pos = GATES[0]
	for p in [Vector3(-47, 0, -94.4), Vector3(-30, 0, -94.4), Vector3(47, 0, -94.4), Vector3(30, 0, -94.4)]:
		add_lamp(p, 180.0, true)
	for c in [["crate_stack", Vector3(-26, 0, -107), 0.0], ["cable_drum", Vector3(-48, 0, -107), 30.0], ["sandbags", Vector3(-24, 0, -97), 90.0], ["sandbags", Vector3(24, 0, -97), 90.0],
			["sandbags", Vector3(-24, 0, -103), 90.0], ["sandbags", Vector3(24, 0, -103), 90.0], ["crate_stack", Vector3(28, 0, -107), 0.0], ["steel_beams", Vector3(47, 0, -107), 0.0],
			["barricade", Vector3(-12, 0, -89.5), 0.0], ["barricade", Vector3(12, 0, -89.5), 0.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(-33, 0, -107.4), Vector3(33, 0, -107.4)])
	for x in [-9.5, 9.5]:
		_shaft(Vector3(x, 0, -100))


## The iron lid of one of the dam's shafts, let into the paving: where the charges are bound for.
func _shaft(p: Vector3) -> void:
	for c in [[1.7, 0.07, Color(0.32, 0.31, 0.3)], [1.42, 0.10, Color(0.17, 0.17, 0.18)], [0.3, 0.14, Color(0.4, 0.3, 0.12)]]:
		var mi := MeshInstance3D.new()
		var cm := CylinderMesh.new()
		cm.top_radius = c[0]
		cm.bottom_radius = c[0]
		cm.height = c[1]
		cm.radial_segments = 28
		cm.rings = 1
		mi.mesh = cm
		mi.material_override = SurfaceShading.plain("metal", c[2])
		mi.position = p + Vector3(0, float(c[1]) * 0.5 + 0.03, 0)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mi)
	keep_clear.append([p, 3.0])


## The two gates of the crest swing open (`time` seconds; 0: at once).
func open_crest(time := 2.6) -> void:
	if crest_open:
		return
	crest_open = true
	for g in gate_leaves:
		for i in 2:
			var leaf := g[i] as Node3D
			if leaf == null:
				continue
			var to := deg_to_rad(86.0 if i == 0 else -86.0)
			if time > 0.0:
				create_tween().tween_property(leaf, "rotation:y", to, time).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN_OUT)
			else:
				leaf.rotation.y = to
	if time > 0.0:
		await get_tree().create_timer(time * 0.6, false).timeout
	for i in gate_leaves.size():
		(gate_leaves[i][2] as Node).queue_free()
		_release_cells(gate_leaves[i][3])


# --- bridges --------------------------------------------------------------------------------------------------

func _d_bridges() -> void:
	var a := ARCH_BRIDGE.get_center()
	place("arch_bridge", Vector3(a.x, 0.02, a.y), 0.0, false)
	var s := STONE_BRIDGE.get_center()
	place("stone_bridge", Vector3(s.x, 0.0, s.y), 0.0, false)


# --- the south bank -------------------------------------------------------------------------------------------

func _house(n: String, x: float, z: float, yaw: float) -> void:
	add_building(n, Vector3(x, 0, z), yaw)


func _d_village() -> void:
	add_building("chapel", Vector3(20, 0, 51), -90.0)
	# north of the valley road, their backs to the gorge
	_house("bld_chalet_b", -120, 53, 0)
	_house("bld_chalet_a", -96, 53.5, 0)
	_house("bld_chalet_c", -68, 54, 0)
	_house("bld_chalet_a", -54, 53, 0)
	_house("bld_chalet_b", -36, 52, 0)
	_house("bld_chalet_a", 40, 53, 0)
	_house("bld_chalet_c", 53, 54, 0)
	_house("bld_chalet_b", 70, 52.5, 0)
	_house("bld_chalet_a", 106, 53.5, 0)
	_house("bld_chalet_c", 119, 53, 0)
	# south of it
	_house("bld_chalet_a", -30, 81, 180)
	_house("bld_chalet_c", -29, 95, 90)
	_house("bld_chalet_b", 32, 81.5, 180)
	_house("bld_chalet_c", 31, 97, -90)
	_house("bld_chalet_c", -118, 81, 180)
	_house("bld_chalet_a", 113, 81, 180)
	for c in [["snowman", Vector3(-14, 0, 56), 160.0], ["woodpile", Vector3(-27.4, 0, 73.6), 0.0], ["woodpile", Vector3(47, 0, 60.4), 0.0], ["sledge", Vector3(-9, 0, 60), 70.0],
			["sledge", Vector3(25, 0, 73.4), 100.0], ["woodpile", Vector3(100, 0, 60), 90.0], ["bench", Vector3(-6, 0, 43.4), 180.0], ["bench", Vector3(4, 0, 43.4), 180.0],
			["street_pump", Vector3(6, 0, 57), 0.0], ["handcart", Vector3(-45, 0, 60), 20.0], ["barricade", Vector3(-4, 0, 73), 0.0], ["hedgehog", Vector3(7, 0, 71), 30.0],
			["barricade", Vector3(44, 0, 67), 90.0], ["sandbags", Vector3(-50, 0, 67), 90.0], ["crate_stack", Vector3(14, 0, 78), 20.0], ["lorry_army", Vector3(-104, 0, 68), 90.0],
			["lorry_open", Vector3(56, 0, 64.6), 90.0], ["crate", Vector3(-15, 0, 84), 10.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(-22, 0, 65), Vector3(28, 0, 70), Vector3(104, 0, 70), Vector3(16, 0, 90)])
	for s in [[Vector3(-19, 0, 61), 45.0], [Vector3(34, 0, 61.4), -30.0], [Vector3(-88, 0, 73.4), 150.0], [Vector3(98, 0, 61), -60.0]]:
		add_speaker(s[0], s[1])
	Destructible.create(self, "billboard", "billboard", Vector3(-16, 0, 73.6), 180.0, 260.0)
	# the terrace: a railing over the gorge
	var rail_: Array = []
	for i in 9:
		rail_.append(Transform3D(Basis(), Vector3(-24.0 + 6.0 * i, 0, 40.4)))
	scatter("crest_rail", rail_, true)
	for x in [-20.0, 0.0, 22.0]:
		add_lamp(Vector3(x, 0, 42.4), 180.0, false)
	for x in [-118.0, -92.0, -62.0, -36.0, 44.0, 72.0, 100.0, 122.0]:
		add_lamp(Vector3(x, 0, 61.4), 0.0, false)


func _d_station() -> void:
	for i in 12:
		place("rail_track", Vector3(-123.0 + 10.0 * i, 0, 104), 0.0)
	add_building("mountain_station", Vector3(-68, 0, 95.4), 0.0)
	for w in [[-104.0, "rail_wagon"], [-92.5, "rail_wagon"], [-37.0, "rail_wagon"], [-24.5, "rail_wagon"]]:
		place(w[1], Vector3(w[0], 0, 104), 0.0)
	_decor(STATION, [["sandbags", -11, -6, 90.0], ["sandbags", 11, -6, 90.0], ["sandbags", 0, -9, 0.0], ["booth", 13, 4, -90.0], ["crate_stack", -13, 6, 0.0], ["crate", -9, 7, 20.0],
		["hedgehog", 6, -10, 30.0], ["hedgehog", -7, -10, 10.0], ["snow_pile_b", 16, -6, 80.0], ["snow_pile_a", -17, 1, 100.0]])
	add_tower(Vector3(-86, 0, 91))
	place("signal_mast", Vector3(-20, 0, 101), 0.0)
	place("bench", Vector3(-50, 0, 98.6), 180.0)
	barrel_spots.append(Vector3(-52, 0, 90))
	_banner(Vector3(-68, 4.9, 91.6), 180.0, false)
	add_speaker(Vector3(-56, 0, 99), 200.0)


func _d_sawmill() -> void:
	add_building("saw_shed", Vector3(84, 0, 98), 0.0)
	for c in [["log_stack", Vector3(56, 0, 104), 0.0], ["log_stack", Vector3(66, 0, 104.4), 0.0], ["log_stack", Vector3(100, 0, 88), 90.0], ["board_stack", Vector3(74, 0, 105), 0.0],
			["board_stack", Vector3(50, 0, 98), 90.0], ["board_stack", Vector3(97, 0, 104), 0.0], ["lorry_open", Vector3(50, 0, 82), 180.0], ["woodpile", Vector3(75, 0, 76), 0.0]]:
		place(c[0], c[1], c[2])
	_decor(SAWMILL, [["sandbags", -11, -7, 90.0], ["sandbags", 3, -11, 0.0], ["sandbags", -11, 4, 90.0], ["hedgehog", 10, -10, 20.0], ["crate_stack", 12, -5, 0.0], ["tent", 11, 5, 90.0], ["snow_pile_b", -14, -10, 0.0]])
	add_tower(Vector3(54, 0, 91))
	barrel_spots.append_array([Vector3(78, 0, 86), Vector3(60, 0, 78)])
	add_speaker(Vector3(48, 0, 90), 60.0)


# --- the west bank --------------------------------------------------------------------------------------------

func _d_cableway() -> void:
	add_building("cable_station", CABLE_HOUSE, 180.0)
	for t in CABLE_TOWERS:
		place("cable_tower", t, 0.0)
	_decor(CABLEWAY, [["sandbags", 11, 4, 90.0], ["sandbags", 11, -6, 90.0], ["sandbags", 0, -12, 0.0], ["apc", -12, -8, 20.0], ["tent", -14, 3, 90.0], ["crate_stack", 6, 9, 0.0], ["crate", 9, 9.5, 30.0],
		["hedgehog", 13, 12, 20.0], ["hedgehog", 13, -13, 50.0], ["cable_drum", -7, 10, 0.0], ["cable_drum", -9, 10.6, 40.0], ["snow_pile_a", 2, 13, 0.0]])
	add_tower(Vector3(-118, 0, -8))
	add_tower(Vector3(-88, 0, 16))
	barrel_spots.append_array([Vector3(-94, 0, -4), Vector3(-108, 0, 12)])
	add_speaker(Vector3(-88, 0, -8), 90.0)


func _d_switchyard() -> void:
	for x in [-119.0, -111.0]:
		place("transformer", Vector3(x, 0, -98), 0.0)
	place("transformer", Vector3(-119, 0, -61), 180.0)
	place("switch_gantry", Vector3(-114, 0, -90.5), 0.0)
	place("switch_gantry", Vector3(-114, 0, -67.5), 0.0)
	for p in [Vector3(-122, 0, -82), Vector3(-122, 0, -78), Vector3(-122, 0, -74), Vector3(-101, 0, -98), Vector3(-97, 0, -98)]:
		place("breaker", p, 90.0 if p.x < -120.0 else 0.0)
	_power_line([Vector3(-94, 0, -60.5), Vector3(-122, 0, -26), Vector3(-160, 6.5, 26), Vector3(-196, 14, 90)])
	_decor(SWITCHYARD, [["sandbags", 13, 4, 90.0], ["sandbags", 13, -4, 90.0], ["sandbags", 0, 11, 0.0], ["booth", 15, -10, 90.0], ["crate", 7, 9, 0.0], ["crate_stack", 9, -9, 0.0], ["cable_drum", -8, 9, 20.0],
		["hedgehog", 18, 6, 0.0]])
	add_tower(Vector3(-91, 0, -92))
	add_tower(Vector3(-108, 0, -59))
	_fence(Vector3(-87, 0, -104), Vector3(-87, 0, -88))
	_fence(Vector3(-87, 0, -70), Vector3(-87, 0, -54))
	_fence(Vector3(-87, 0, -54), Vector3(-103, 0, -54))
	_fence(Vector3(-111, 0, -54), Vector3(-127, 0, -54))
	barrel_spots.append_array([Vector3(-93, 0, -84), Vector3(-116, 0, -74)])
	add_speaker(Vector3(-90, 0, -76), 90.0)


# --- the east bank --------------------------------------------------------------------------------------------

func _d_gravel() -> void:
	add_building("gravel_tower", Vector3(118, 0, -41.6), 90.0)
	place("conveyor", Vector3(118, 0, -24), 90.0)          # up into the hood of the tower
	for c in [["gravel_heap", Vector3(102, 0, -49), 0.0], ["gravel_heap", Vector3(123, 0, -25), 60.0], ["mine_cart", Vector3(109, 0, -45), 0.0],
			["mine_cart", Vector3(108.4, 0, -41.6), 60.0], ["lorry_open", Vector3(124, 0, -35), 0.0]]:
		place(c[0], c[1], c[2])
	_decor(GRAVEL, [["sandbags", -11, 5, 90.0], ["sandbags", -11, -5, 90.0], ["sandbags", 2, 10, 0.0], ["booth", -12, 17.5, 90.0], ["crate_stack", -4, 9.4, 0.0], ["hedgehog", -13, 0, 10.0], ["crate", -6, -9, 0.0]])
	add_tower(Vector3(99, 0, -40))
	add_tower(Vector3(102, 0, -20.5))
	barrel_spots.append_array([Vector3(104, 0, -36), Vector3(114, 0, -22)])
	add_speaker(Vector3(97, 0, -10), -90.0)


func _d_camp() -> void:
	add_building("barrack_hut", Vector3(117, 0, -102), 0.0)
	add_building("barrack_hut", Vector3(118, 0, -92), 0.0)
	add_building("barrack_hut", Vector3(118, 0, -69), 0.0)
	add_building("barrack_hut", Vector3(118, 0, -59.6), 0.0)
	_decor(CAMP, [["sandbags", -9, 6, 90.0], ["sandbags", -9, -6, 90.0], ["campfire", 7, 3, 0.0], ["crate_stack", 13, -5, 90.0], ["woodpile", 15, 2, -90.0], ["hedgehog", -13, 8, 30.0], ["snow_pile_b", 4, -10, 10.0]])
	add_tower(Vector3(103.4, 0, -97))
	add_tower(Vector3(104.4, 0, -66))
	_fence(Vector3(97, 0, -106), Vector3(97, 0, -90))
	_fence(Vector3(97, 0, -72), Vector3(97, 0, -56))
	_fence(Vector3(97, 0, -56), Vector3(113, 0, -56))
	_fence(Vector3(119, 0, -56), Vector3(127, 0, -56))
	barrel_spots.append_array([Vector3(104, 0, -88), Vector3(112, 0, -76)])
	add_speaker(Vector3(99, 0, -84), -90.0)


## The line that carries the dam's current down to the city: pylons, six wires from each to the next.
func _power_line(at: Array) -> void:
	var ends: Array = []
	for i in at.size():
		var a: Vector3 = at[maxi(i - 1, 0)]
		var b: Vector3 = at[mini(i + 1, at.size() - 1)]
		var yaw := rad_to_deg(atan2(b.x - a.x, b.z - a.z))
		var p := place("pylon", at[i], yaw, bounds.has_point(Vector2(at[i].x, at[i].z)))
		var mine: Array = []
		for k in 6:
			var n := p.find_child("wire_%d" % k, true, false) as Node3D
			mine.append(Transform3D(Basis(Vector3.UP, deg_to_rad(yaw)), at[i]) * (n.position if n else Vector3([-4.0, 4.0][k % 2], 15.0 + 4.0 * (k / 2), 0)))
		ends.append(mine)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in at.size() - 1:
		for k in 6:
			var a: Vector3 = ends[i][k]
			var b: Vector3 = ends[i + 1][k]
			var sag := a.distance_to(b) * 0.045
			for j in 12:
				var p0 := a.lerp(b, j / 12.0) - Vector3(0, 4.0 * sag * (j / 12.0) * (1.0 - j / 12.0), 0)
				var p1 := a.lerp(b, (j + 1) / 12.0) - Vector3(0, 4.0 * sag * ((j + 1) / 12.0) * (1.0 - (j + 1) / 12.0), 0)
				for o in [Vector3(0, 0.02, 0), (b - a).cross(Vector3.UP).normalized() * 0.02]:
					for v in [p0 - o, p1 - o, p1 + o, p0 - o, p1 + o, p0 + o]:
						st.set_normal(Vector3.UP)
						st.add_vertex(v)
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.09, 0.09, 0.1)
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	props_root.add_child(mi)


## An electric fence from a to b (8 m pieces): ElectricFence makes it bite.
func _fence(a: Vector3, b: Vector3) -> void:
	var d := b - a
	var n := maxi(1, roundi(d.length() / 8.0))
	var yaw := rad_to_deg(atan2(-d.z, d.x))
	for i in n:
		place("electric_fence", a + d * ((i + 0.5) / n), yaw, false)
	add_box((a + b) * 0.5, yaw, Vector3(0, 1.35, 0), Vector3(d.length(), 2.7, 0.3))
	fences.append([a, b])


## A strongpoint's furniture: [prop, x and z from the flag, turn].
func _decor(p: Vector3, things: Array) -> void:
	keep_clear.append([p, 8.0])
	for t in things:
		place(t[0], p + Vector3(t[1], 0, t[2]), t[3])


# --- woods, rocks, snow ---------------------------------------------------------------------------------------

func _d_wild() -> void:
	# rocks along the edges of the gorge (they also show where it is)
	var n := 0
	for run in _runs(func(k): return k == SOIL):
		var a: Vector2 = run[0]
		var b: Vector2 = run[1]
		var o: Vector2 = run[2]
		var mid := (a + b) * 0.5
		if mid.y < SHORE + 3.0:
			continue
		var length := a.distance_to(b)
		var d := rng.randf_range(3.0, 7.0)
		while d < length - 2.0:
			var p := a + (b - a) / length * d - o * rng.randf_range(1.6, 2.4)
			var at := Vector3(p.x, 0, p.y)
			if not _in_the_way(at, 3.6) and _what(Vector3(p.x + o.x * 4.0, 0, p.y + o.y * 4.0)) == DROP:
				n += 1
				place(["boulder_b", "boulder_a", "boulder_b", "boulder_c"][n % 4] if n % 3 else "snow_pile_a", at, rng.randf() * 360.0)
			d += rng.randf_range(9.0, 19.0)
	place("cable_drum", Vector3(-60, 0, -98), 20.0)
	for c in [["boulder_c", Vector3(-62, 0, 20)], ["boulder_a", Vector3(-52, 0, 8)], ["boulder_c", Vector3(66, 0, 2)], ["boulder_a", Vector3(74, 0, -46)], ["boulder_c", Vector3(-60, 0, -70)],
			["boulder_a", Vector3(68, 0, -70)], ["boulder_c", Vector3(-122, 0, -40)], ["boulder_a", Vector3(-100, 0, -36)]]:
		place(c[0], c[1], rng.randf() * 360.0)
	for c in [["barricade", Vector3(-52, 0, -26), 90.0], ["barricade", Vector3(52, 0, -32), 90.0], ["sandbags", Vector3(-60, 0, -23), 0.0], ["sandbags", Vector3(60, 0, -35), 0.0],
			["hedgehog", Vector3(-79, 0, -44), 20.0], ["hedgehog", Vector3(90, 0, -56), 40.0], ["car_wreck", Vector3(-80, 0, 24), 30.0], ["lorry_army", Vector3(88, 0, -66), 0.0],
			["snow_pile_b", Vector3(-72.4, 0, 30), 90.0], ["snow_pile_a", Vector3(-85.6, 0, -20), 90.0], ["snow_pile_b", Vector3(83, 0, 4), 90.0], ["snow_pile_a", Vector3(97, 0, 50), 80.0],
			["snow_pile_b", Vector3(-30, 0, 61.0), 0.0], ["snow_pile_a", Vector3(60, 0, 73.2), 0.0], ["snow_pile_b", Vector3(-100, 0, 73.4), 0.0], ["snow_pile_a", Vector3(83.6, 0, -84), 90.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(-70, 0, -38), Vector3(72, 0, -22), Vector3(-72, 0, -88), Vector3(78, 0, -92)])
	add_speaker(Vector3(-72, 0, -34), 90.0)
	add_speaker(Vector3(82, 0, -36), -90.0)


## Whether something at p would stand on a road, a bridge's mouth or a strongpoint's ground.
func _in_the_way(p: Vector3, r: float) -> bool:
	var q := Vector2(p.x, p.z)
	for s in D_STREETS + keep_open:
		if (s as Rect2).grow(r).has_point(q):
			return true
	for k in keep_clear:
		if (k[0] as Vector3).distance_to(p) < float(k[1]) + r:
			return true
	for f in _footprints:
		if (f as Rect2).grow(r * 0.6).has_point(q):
			return true
	return Rect2(-26, 38, 54, 24).has_point(q)


func _d_life() -> Dictionary:
	var spots: Array = []
	var groves := [Rect2(-72, 2, 30, 36), Rect2(-72, -22, 38, 22), Rect2(-72, -90, 16, 50), Rect2(-126, -50, 38, 34), Rect2(-70, -52, 36, 16), Rect2(46, -8, 36, 20), Rect2(38, -24, 44, 14),
		Rect2(38, -50, 44, 16), Rect2(58, -92, 24, 38), Rect2(98, 4, 28, 9), Rect2(98, 41, 28, 6), Rect2(-126, 42, 36, 5), Rect2(-126, 86, 34, 12), Rect2(104, 90, 22, 18), Rect2(-60, 41, 34, 5), Rect2(34, 41, 46, 5)]
	for g: Rect2 in groves:
		var n := int(g.get_area() / 46.0)
		for i in n * 4:
			if n <= 0:
				break
			var p := Vector3(rng.randf_range(g.position.x, g.end.x), 0, rng.randf_range(g.position.y, g.end.y))
			if _in_the_way(p, 2.2) or spots.any(func(s): return (s[1] as Vector3).distance_to(p) < 4.6):
				continue
			spots.append(["pine_a" if rng.randf() < 0.6 else "pine_b", p, rng.randf_range(0.7, 1.15)])
			n -= 1
	for p in [Vector3(-23, 0, 58), Vector3(29, 0, 58.6), Vector3(-18, 0, 77), Vector3(18, 0, 104), Vector3(-40, 0, 88)]:
		spots.append(["pine_a", p, 0.9])
	return {
		"pieces": [["handcart", Vector3(-60, 0, 60), 80.0], ["bench", Vector3(-17, 0, 98), 90.0], ["crate_stack", Vector3(-13, 0, 100), 10.0], ["coal_sacks", Vector3(12, 0, 101), 0.0],
			["street_clock", Vector3(-8, 0, 76), 180.0], ["bins", Vector3(-42, 0, 60.6), 0.0], ["coal_sacks", Vector3(-58, 0, 91.4), 0.0]],
		"wires": [[Vector3(-122, 0, 73.0), Vector3(-24, 0, 73.0), 24.0], [Vector3(24, 0, 73.0), Vector3(122, 0, 73.0), 24.0], [Vector3(-73, 0, 50), Vector3(-73, 0, -46), 24.0], [Vector3(84, 0, 8), Vector3(84, 0, -90), 24.0]],
		"spots": spots,
		"walls": [[Rect2(-128, 42, 256, 66), 26, ["bins", "crate_stack", "bicycle", "handcart", "coal_sacks"]]],
	}
