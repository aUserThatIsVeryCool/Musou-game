class_name Level
extends Node3D
## Builds the city of Kaldor from the generated props: streets, plazas, the
## nine outposts, the walled Ministry district, the river with its bridges, collision and the A*
## grid used by the AI. The layout is deterministic (fixed random seed).
## The other stages (stages/*_level.gd) extend this class and build their own maps with the same
## helpers; they set the instance values below (bounds, streets, spawn points, start).
##
## Kaldor, south to north: the workers' quarter on the south bank of the Kalda (the rebels' camp),
## three bridges, the quay with Bridge Square, the old centre (Market Street, Unity Plaza, Foundry
## Street, the Ministry behind its wall). West of the centre the Tenements (tall blocks, narrow
## alleys round a courtyard) and the rail yard where an armoured train patrols; east the Old Market
## (stalls and kiosks) and the park with the regime's parade ground.

## A district has been freed (liberate_area): the battle's music holds its breath (BattleAudio.breath).
signal area_liberated(center: Vector3)

const HALF := 176.0
const BOUNDS := Rect2(-176, -112, 352, 288)
const NAV_CELL := 2.0
const AGENT_PAD := 0.55
const PATH_LOOKAHEAD := 36     # cells the string pulling looks ahead along an A* path

## The river Kalda between its quay walls, and the bridges over it.
const RIVER := Rect2(-176, 120, 352, 18)
const BRIDGES := [Rect2(-150, 118, 12, 22), Rect2(-9, 118, 18, 22), Rect2(138, 118, 12, 22)]
const RAIL_X := [-168.0, -158.0, -148.0]   # the rail yard's three tracks (north-south)
const TRAIN_TRACK := 1                      # the armoured train runs on the middle one
const PARADE := Rect2(112, -100, 52, 46)    # the parade ground's paving
const TRIBUNE_POS := Vector3(138, 0, -101)
const MARKET_SQ := Rect2(120, -14, 48, 44)

## Areas that must stay free of buildings: Rect2(x_min, z_min, width, depth).
const OPEN := [
	Rect2(-10, -62, 20, 238),    # Avenue of the Revolution (north-south, over the Avenue Bridge to the camp)
	Rect2(-176, 31, 352, 18),    # Market Street (east-west)
	Rect2(-176, -34, 352, 18),   # Foundry Street (east-west)
	Rect2(-28, -6, 56, 34),      # Unity Plaza
	Rect2(-32, 76, 64, 32),      # Bridge Square
	Rect2(-55, -34, 11, 83),     # west alley
	Rect2(44, -34, 11, 83),      # east alley
	Rect2(-94, 22, 36, 36),      # West Checkpoint
	Rect2(58, 22, 36, 36),       # East Checkpoint
	Rect2(-94, -43, 36, 36),     # Labor Camp 7
	Rect2(58, -43, 36, 36),      # Iron Guard Barracks
	Rect2(-66, -114, 132, 60),   # Ministry district (walled)
	Rect2(-176, 108, 352, 12),   # the quay (north bank)
	Rect2(-176, 120, 352, 18),   # the river
	Rect2(-176, 138, 352, 9),    # the south bank
	Rect2(-36, 147, 72, 29),     # rebel camp
	Rect2(-176, -112, 80, 78),   # rail yard
	Rect2(-96, -112, 10, 78),    # Depot Road
	Rect2(86, -112, 10, 78),     # Park Road
	Rect2(96, -112, 80, 78),     # the park and the parade ground
	Rect2(-147, -16, 6, 47),     # Tenements: Stair Alley (north)
	Rect2(-176, 4, 64, 6),       # Tenements: Laundry Alley (east-west)
	Rect2(-147, 49, 6, 59),      # Tenements: Well Alley (south, through the courtyard to the bridge)
	Rect2(-162, 60, 36, 36),     # Tenement Yard
	Rect2(-126, 75, 94, 6),      # Weavers' Lane (Tenements to Bridge Square)
	Rect2(32, 75, 144, 6),       # Stall Row (Bridge Square to the Old Market)
	Rect2(141, 49, 6, 59),       # Fish Lane (Market Street to the East Bridge)
	Rect2(120, -14, 48, 44),     # Old Market square
]
const STREETS := [
	Rect2(-10, -54, 20, 130), Rect2(-176, 31, 352, 18), Rect2(-176, -34, 352, 18),
	Rect2(-55, -16, 11, 47), Rect2(44, -16, 11, 47), Rect2(-176, 108, 352, 12), Rect2(-176, 138, 352, 9),
	Rect2(-10, 147, 20, 29), Rect2(-96, -112, 10, 78), Rect2(86, -112, 10, 78), Rect2(-147, -16, 6, 47),
	Rect2(-176, 4, 64, 6), Rect2(-147, 49, 6, 59), Rect2(-126, 75, 94, 6), Rect2(32, 75, 144, 6),
	Rect2(141, 49, 6, 59), Rect2(-150, 118, 12, 22), Rect2(-9, 118, 18, 22), Rect2(138, 118, 12, 22),
]
const BASES := [
	{"id": "bridge", "name": "Bridgehead", "pos": Vector3(0, 0, 92), "commander": "Captain Varga",
		"kind": "checkpoint", "strength": 40},
	{"id": "west", "name": "West Checkpoint", "pos": Vector3(-76, 0, 40), "commander": "Captain Hessler",
		"kind": "checkpoint"},
	{"id": "east", "name": "East Checkpoint", "pos": Vector3(76, 0, 40), "commander": "Captain Ostrova",
		"kind": "checkpoint"},
	{"id": "tenements", "name": "Tenement Yard", "pos": Vector3(-144, 0, 78), "commander": "Lieutenant Pell",
		"kind": "camp"},
	{"id": "market", "name": "Old Market", "pos": Vector3(144, 0, 8), "commander": "Quartermaster Dorn",
		"kind": "checkpoint"},
	{"id": "camp", "name": "Labor Camp 7", "pos": Vector3(-76, 0, -25), "commander": "Commissar Dragan",
		"kind": "camp"},
	{"id": "barracks", "name": "Iron Guard Barracks", "pos": Vector3(76, 0, -25), "commander": "Colonel Brandt",
		"kind": "barracks"},
	{"id": "depot", "name": "Rail Depot", "pos": Vector3(-116, 0, -72), "commander": "Major Kobel",
		"kind": "barracks"},
	{"id": "parade", "name": "Parade Ground", "pos": Vector3(138, 0, -74), "commander": "Colonel Strakh",
		"kind": "barracks"},
]
## Street entrances at the edge of the city where the Directorate's columns march in.
const SPAWNS := [
	Vector3(-172, 0, -25), Vector3(172, 0, -25), Vector3(-172, 0, 40), Vector3(172, 0, 40),
	Vector3(-172, 0, 114), Vector3(172, 0, 114), Vector3(-91, 0, -108), Vector3(91, 0, -108),
	Vector3(-138, 0, -108), Vector3(150, 0, -108), Vector3(-172, 0, 7), Vector3(172, 0, 78),
	Vector3(-172, 0, 142), Vector3(172, 0, 142), Vector3(-49, 0, -28), Vector3(49, 0, -28), Vector3(0, 0, -47),
]
const PLAYER_START := Vector3(0, 0, 160)
const MINISTRY_POS := Vector3(0, 0, -99)
const STATUE_POS := Vector3(0, 0, -72)
const GATE_POS := Vector3(0, 0, -55)

const FILL_BUILDINGS := ["bld_block_a", "bld_block_b", "bld_block_c", "bld_house_a", "bld_house_b",
	"bld_house_c", "bld_shop"]
const WANTED_Y := 1.75        # eye level: the centre of a wanted poster above the street
const WANTED_PIXEL := 0.0026  # 1.0 x 1.33 m
const WANTED_ROOM := 1.3      # the bare wall a wanted poster needs


## Rough sizes of the newer props, used as grey stand-in boxes if a model file is missing.
const PLACEHOLDER := {
	"factory_hall": Vector3(30, 12, 18), "smokestack": Vector3(3.2, 28, 3.2), "blast_furnace": Vector3(10, 24, 10),
	"pipe_rack": Vector3(12, 5.5, 2), "rail_track": Vector3(12, 0.2, 2.8), "rail_wagon": Vector3(10, 3.8, 3),
	"coal_pile": Vector3(7, 2.6, 6), "steel_beams": Vector3(6, 1.2, 2), "prison_wall": Vector3(10, 7, 0.8),
	"prison_gate": Vector3(16, 9, 6), "cell_block": Vector3(24, 11, 10), "searchlight": Vector3(1, 1.4, 1),
	"barbed_fence": Vector3(6, 2.6, 0.3), "guard_house": Vector3(5, 3.6, 4), "kennel": Vector3(6, 2, 4),
	"radio_house": Vector3(36, 16, 20), "radio_mast": Vector3(3, 40, 3), "relay_station": Vector3(6, 4, 5),
	"billboard": Vector3(6.4, 6, 0.5), "tram": Vector3(12, 3.4, 2.6), "kiosk": Vector3(2.6, 3, 2.6),
	"balloon": Vector3(5, 8, 14), "winch": Vector3(2.6, 3.2, 7),
	"cruiser": Vector3(124, 12, 14), "landing_barge": Vector3(15, 1.8, 4.8), "coast_gun": Vector3(4, 4, 10), "gun_pit": Vector3(1, 1, 1),
	"drawbridge_frame": Vector3(0.4, 0.3, 0.4), "drawbridge_leaf": Vector3(9, 0.4, 18), "slip_hull": Vector3(40, 8, 8), "slip_scaffold": Vector3(38, 9, 3),
	"pontoon_bridge": Vector3(10.4, 0.04, 10), "lock_bridge": Vector3(18.6, 0.04, 10), "lock_gates": Vector3(18, 0.1, 1.2), "freighter": Vector3(64, 8, 11),
	"fishing_cutter_a": Vector3(12, 3, 3.8), "fishing_cutter_b": Vector3(12, 3, 3.8), "rowboat": Vector3(4.2, 0.7, 1.5),
	"dock_crane": Vector3(0.6, 24, 0.6), "lighthouse": Vector3(7, 24, 7), "dock_shed_a": Vector3(28, 12, 14), "dock_shed_b": Vector3(22, 8, 12),
	"fish_hall": Vector3(26, 9, 14), "customs_house": Vector3(26, 16, 14), "granary": Vector3(30, 28, 16), "breakwater": Vector3(12, 3, 7),
	"far_ship": Vector3(70, 9, 9), "net_rack": Vector3(5, 2.4, 0.8), "signal_mast": Vector3(0.5, 14, 0.5), "bollard": Vector3(0.5, 0.7, 0.5),
	"quay_fender": Vector3(2.4, 0.3, 0.4), "quay_ladder": Vector3(0.5, 0.9, 0.1),
}
const NO_COLLISION := ["rail_track", "searchlight", "balloon"]

## The brink of a quay (see HarbourLevel): a physics layer of its own that no ray looks at. It holds back whoever walks,
## not whoever is thrown (Unit._brink).
const EDGE := 16
const DROWNED := -3.6         # how deep whoever goes over the edge sinks
const ABYSS := -55.5          # ... or falls, where there is a gorge (chasm)

## Watchtowers stand free: no prop within this distance of a tower's centre (its legs stand 1.5 m out, so two
## metres of open ground all round to walk up to it and hack at the legs, and nothing growing out of them).
const TOWER_CLEAR := 3.5
## The props that may be pushed out of the way (decor and loose cover). Buildings, walls, fences, rails, lamps,
## flags and the machine-gun nest stay where the stage put them.
const MOVABLE := ["crate", "car_wreck", "sandbags", "barricade", "rubble", "hedgehog", "steel_beams", "coal_pile",
	"bench", "tent", "apc", "booth", "tree_dead", "tree", "tree_b", "tree_c", "tree_yellow", "poplar", "pine_a", "pine_b", "hedge", "barrel", "market_stall", "kennel", "campfire", "car_black", "car_green", "car_red", "lorry_army", "lorry_open", "handcart", "bins",
	"coal_sacks", "crate_stack", "planter", "cafe_table",
	"kiosk", "fish_crates", "net_rack", "cable_drum", "lobster_pots", "anchor_old"]

## Ministry steps (Kaldor only): units climb them in Unit._physics_process.
static var steps := true

var half := HALF
## Playable area: Rect2(x_min, z_min, width, depth). The navigation grid covers exactly this.
var bounds := BOUNDS
var nav_w := 0
var nav_h := 0
## District-specific building sets for the city fill: [[Rect2, names, small names (optional)], ...]
var fill_zones: Array = []
var streets: Array = STREETS
var spawns: Array = SPAWNS
var player_start := PLAYER_START
## Areas drawn on the minimap under the buildings: [Rect2, Color]
var map_areas: Array = []
## City fill: buildings never overlap these rects and turn their fronts towards the facing rects.
var open_rects: Array = OPEN
var facing_rects: Array = STREETS + [OPEN[3], OPEN[4], OPEN[23], OPEN[27]]
var fill_names: Array = FILL_BUILDINGS
var astar := AStarGrid2D.new()
var nav_size := 0
var rng := RandomNumberGenerator.new()
var props_root: Node3D
var body: StaticBody3D
var gate_doors: Array[Node3D] = []
var gate_body: StaticBody3D
var statue_pivot: Node3D
var regime_banners: Array[Sprite3D] = []
var posters: Array[Sprite3D] = []
var slogans: Array = [0, 1, 2, 4, 5, 7]    # what the rebels paint on the walls of this stage (tools/gen_street_art.py)
var _sheets: Array = []                 # posters and slogans to come: [poster?, which, house, pos, rot, size, where along the front]
var _walls_used: Array[Vector3] = []    # the feet of the stretches of wall that carry a poster, a slogan or ivy
var buildings: Array = []        # {node, pos, rot, size: Vector2 (x, z extent), h, name}
var speakers: Array = []         # {node, pos, active}
var ground_mats: Array[ShaderMaterial] = []   # GroundShading materials (Weather wets them)
var soil := {"dirt": 0.55, "dirt_tint": Color(0.8, 0.76, 0.72), "moss": 0.35}   # what gathers in the joints here
var lamp_lights: Array[OmniLight3D] = []
var ministry_flags: Array[Node3D] = []
var _lit_mats: Array[Material] = []
var barrel_spots: Array[Vector3] = []
var tower_spots: Array[Vector3] = []   # standing watchtowers (snipers stand on their platforms)
var towers: Array[Watchtower] = []
var rails: Array[Node3D] = []   # rail_track pieces (Backdrop lays the lines that leave the map on)
var life := {}                  # the stage's trees, parked cars, wires, washing lines, ... (StreetLife)
var keep_clear: Array = []      # [centre, radius] where nothing may be set down: the flags of the outposts ...
var keep_open: Array = []       # [Rect2] ... and the ways onto bridges, through gates
var ivy_walls: Array = []       # [foot of the wall, outward normal, height, half the width]: walls ivy grows on (Plants)
var tram_lines: Array = []      # [Vector3 a, Vector3 b]: tram tracks set into the road (StreetDressing)
var destructibles: Array = []   # Destructible: loudspeakers, billboards, doors, winches ...
var deep := false               # there is water (or a gorge) here to be thrown into (over_water)
var winter := false             # snow: on everything (Snow.cover), and in the air instead of rain (Weather)
var gate_open := false
var gate_pos := GATE_POS         # the stage's gate (Kaldor: the Ministry gate)
var train: Node3D                # Kaldor: the armoured train in the rail yard (ArmouredTrain)
var water_mats: Array[StandardMaterial3D] = []
var _scenes: Dictionary = {}
var _footprints: Array = []   # [Rect2] of placed buildings
var _tower_rects: Array = []  # [Rect2] the open ground round each watchtower (the city filler keeps off it)
var _movables: Array[Node3D] = []   # placed MOVABLE props: meta "prop", "rot", "collide", "shapes", "cells"
var _solid_refs := {}         # nav cell -> how many boxes mark it solid (a moved prop frees only its own)
var _gate_cells: Array[Vector2i] = []
var _tex: Dictionary = {}
## Ground under foot, for footsteps: [Rect2, height, surface] (the highest patch at a point wins).
var _surfaces: Array = []
## A stage can make one kind of ground sound like another (e.g. the foundry's cinder-covered concrete).
var surface_remap: Dictionary = {}


func build() -> void:
	_init_world_rect(BOUNDS, 1917)
	steps = true
	map_areas = [[Rect2(-66, -114, 132, 60), Color(0.32, 0.1, 0.09, 0.55)],
		[Rect2(-28, -6, 56, 34), Color(0.3, 0.28, 0.27, 0.9)], [Rect2(-20, -108, 40, 21), Color(0.45, 0.12, 0.1)],
		[RIVER, Color(0.12, 0.2, 0.26, 0.95)], [Rect2(-176, -112, 80, 78), Color(0.24, 0.21, 0.18, 0.85)],
		[Rect2(96, -112, 80, 78), Color(0.16, 0.22, 0.13, 0.85)], [PARADE, Color(0.3, 0.28, 0.27, 0.9)],
		[MARKET_SQ, Color(0.33, 0.27, 0.2, 0.85)], [Rect2(-162, 60, 36, 36), Color(0.26, 0.24, 0.22, 0.85)],
		[Rect2(-36, 147, 72, 29), Color(0.25, 0.3, 0.35, 0.8)]]
	fill_zones = [
		[Rect2(-176, -16, 64, 124), ["bld_block_b", "bld_block_a", "bld_block_b", "bld_block_c"],
			["bld_house_b", "bld_house_a"]],
		[Rect2(112, -16, 64, 124), ["bld_shop", "bld_house_a", "bld_house_b", "bld_house_c", "bld_shop"],
			["bld_shop", "bld_house_c", "bld_house_a"]],
		[Rect2(-176, 138, 352, 38), ["bld_house_a", "bld_house_b", "bld_house_c", "bld_shop"]],
	]
	_ground()
	_river()
	_ministry_district()
	_camp()
	_plaza()
	for b in BASES:
		_base_decor(b)
	_rail_yard()
	_park()
	_market()
	_tenements()
	_fill_city()
	_street_props()
	tram_lines = [[Vector3(bounds.position.x - 60.0, 0, 114), Vector3(bounds.end.x + 60.0, 0, 114)]]
	_loudspeakers()
	_bounds()
	var limes := ["tree", "tree", "tree_yellow"]
	var clipped := ["tree_c", "tree_c", "tree_yellow"]
	for br in BRIDGES:                # nothing in the way onto a bridge
		var r := br as Rect2
		keep_open.append(Rect2(r.position.x - 1.5, r.position.y - 14.0, r.size.x + 3.0, r.size.y + 26.0))
	keep_open.append(Rect2(-7.5, -56, 15, 144))      # the middle of the avenue
	life = {
		"pieces": [
			["triumph_arch", Vector3(0, 0, 64), 0.0, true], ["metro_entrance", Vector3(26, 0, 91), -90.0], ["street_clock", Vector3(-12.6, 0, 26.6), 0.0],
			["street_clock", Vector3(35, 0, 110.4), 90.0], ["ad_column", Vector3(13, 0, -7.6), 0.0], ["ad_column", Vector3(-24, 0, 82), 60.0],
			["ad_column", Vector3(-60, 0, 46.2), 0.0], ["ad_column", Vector3(62, 0, 33.4), 0.0], ["ad_column", Vector3(112, 0, 110.4), 0.0],
			["ad_column", Vector3(-118, 0, 143.6), 0.0], ["post_box", Vector3(-12.6, 0, 29.6), 180.0], ["post_box", Vector3(29, 0, 104.6), 180.0],
			["planter", Vector3(-13, 0, 6), 0.0], ["planter", Vector3(-13, 0, 14), 0.0], ["planter", Vector3(13, 0, 14), 0.0], ["planter", Vector3(-23, 0, 88), 0.0], ["planter", Vector3(-23, 0, 95), 0.0],
			["lorry_army", Vector3(-103, 0, -52), 10.0], ["lorry_army", Vector3(-125, 0, -52), 90.0], ["lorry_army", Vector3(56, 0, -66), 180.0], ["lorry_army", Vector3(56, 0, -76), 180.0],
			["lorry_army", Vector3(-56, 0, -96), 0.0], ["lorry_open", Vector3(-54, 0, 26), 0.0], ["lorry_open", Vector3(122, 0, -24), 90.0], ["lorry_open", Vector3(-20, 0, 141), 80.0],
			["crate_stack", Vector3(-160, 0, -54), 90.0], ["crate_stack", Vector3(-126, 0, -66), 0.0], ["crate_stack", Vector3(22, 0, 158), 20.0], ["handcart", Vector3(-25, 0, 158), 130.0],
			["handcart", Vector3(150, 0, 12), 40.0], ["handcart", Vector3(-134, 0, 70), 160.0], ["street_pump", Vector3(-150, 0, 72), 0.0], ["coal_sacks", Vector3(-30, 0, 164), 90.0],
			["bins", Vector3(-160.6, 0, 80), 90.0],
		],
		"tram": [[Vector3(-168, 0, 114), Vector3(168, 0, 114), 3.4, 24.0, false]],
		"wires": [[Vector3(-122, 0, 74.4), Vector3(-34, 0, 74.4), 22.0], [Vector3(36, 0, 81.6), Vector3(172, 0, 81.6), 22.6], [Vector3(-141.4, 0, -12), Vector3(-141.4, 0, 28), 20.0],
			[Vector3(-147.6, 0, 52), Vector3(-147.6, 0, 106), 18.0], [Vector3(-95.2, 0, -108), Vector3(-95.2, 0, -46), 20.6], [Vector3(147.6, 0, 50), Vector3(147.6, 0, 106), 18.6],
			[Vector3(-172, 0, 10.6), Vector3(-114, 0, 10.6), 19.4]],
		"rows": [
			[Vector3(-168, 0, 109.6), Vector3(168, 0, 109.6), limes, 13.0], [Vector3(-168, 0, 145.8), Vector3(168, 0, 145.8), ["tree", "tree_b"], 14.0],
			[Vector3(-168, 0, 32.5), Vector3(-58, 0, 32.5), clipped, 12.0], [Vector3(58, 0, 32.5), Vector3(168, 0, 32.5), clipped, 12.0],
			[Vector3(-162, 0, 47.5), Vector3(-14, 0, 47.5), clipped, 12.0], [Vector3(14, 0, 47.5), Vector3(164, 0, 47.5), clipped, 12.0],
			[Vector3(-94, 0, -32.5), Vector3(-14, 0, -32.5), clipped, 13.0], [Vector3(14, 0, -32.5), Vector3(94, 0, -32.5), clipped, 13.0],
		],
		"spots": [["tree_b", Vector3(-144, 0, 78)], ["tree_dead", Vector3(-132, 0, 92)], ["tree", Vector3(-24, 0, 168)], ["tree_b", Vector3(26, 0, 166)]],
		"hedges": [[Vector3(100, 0, -51.6), Vector3(170, 0, -51.6), 2, 5.5], [Vector3(112.8, 0, -104), Vector3(112.8, 0, -56), 2, 6.0],
			[Vector3(165.2, 0, -104), Vector3(165.2, 0, -56), 2, 6.0]],
		"cars": [[Vector3(-170, 0, 35.2), Vector3(-14, 0, 35.2), 0.5], [Vector3(170, 0, 44.8), Vector3(14, 0, 44.8), 0.5], [Vector3(-170, 0, -18.2), Vector3(-14, 0, -18.2), 0.45],
			[Vector3(170, 0, -18.2), Vector3(14, 0, -18.2), 0.4], [Vector3(-53.6, 0, -14), Vector3(-53.6, 0, 29), 0.45], [Vector3(53.6, 0, 29), Vector3(53.6, 0, -14), 0.45],
			[Vector3(-166, 0, 143.2), Vector3(-40, 0, 143.2), 0.3], [Vector3(166, 0, 143.2), Vector3(48, 0, 143.2), 0.3], [Vector3(-8.4, 0, -14), Vector3(-8.4, 0, -52), 0.3],
			[Vector3(87.4, 0, -108), Vector3(87.4, 0, -40), 0.35]],
		"cafes": 7, "scaffolds": 4, "laundry": 26,
		"walls": [[Rect2(-176, -50, 352, 90), 34, ["bins", "bicycle", "bicycle", "crate_stack", "coal_sacks", "bins"]],
			[Rect2(-176, 48, 352, 62), 44, ["bins", "bicycle", "bicycle", "coal_sacks", "handcart", "bins", "crate_stack"]],
			[Rect2(-176, 146, 352, 30), 20, ["bins", "bicycle", "coal_sacks", "handcart"]]],
		"bushes": [[Rect2(96, -112, 80, 78), 34, ["bush_a", "bush_b"]], [Rect2(-162, 60, 36, 36), 8, ["bush_c", "bush_b"]],
			[Rect2(-176, -112, 80, 78), 16, ["bush_c"]], [Rect2(-60, 147, 120, 29), 10, ["bush_a", "bush_b"]]],
		"flocks": [[Rect2(-26, -5, 52, 32), 2], [Rect2(-30, 78, 60, 28), 2], [Rect2(100, -100, 70, 48), 2], [Rect2(-34, 150, 68, 24), 1], [Rect2(124, -6, 40, 32), 1], [Rect2(-56, -108, 112, 46), 2]],
	}
	backdrop({"seed": 1917, "n": "city", "w": "city", "e": "city", "s": "houses", "far": "city", "far_s": "town",
		"hills": 0.8, "ground": ["cobblestone", "setts", Color(0.96, 0.93, 0.9)], "river": RIVER,
		"vistas": {"n": ["land_townhall", "land_cathedral"], "w": ["land_dome", "tower_a"], "e": ["church_c", "tower_b"],
			"s": ["church_b"]},
		"land": [["works_crane", -204, 112, 60.0], ["works_crane", -232, 112, 30.0], ["works_crane", 206, 113, 130.0]]})


## Empty map of the given half size: props root, collision body, navigation grid.
func _init_world(h: float, seed_: int) -> void:
	_init_world_rect(Rect2(-h, -h, h * 2.0, h * 2.0), seed_)


## Empty map covering `r` (x, z extent; need not be square or centred on the origin).
func _init_world_rect(r: Rect2, seed_: int) -> void:
	bounds = r
	half = maxf(r.size.x, r.size.y) * 0.5
	rng.seed = seed_
	props_root = Node3D.new()
	props_root.name = "Props"
	add_child(props_root)
	body = StaticBody3D.new()
	body.name = "Collision"
	body.collision_layer = 1
	add_child(body)
	nav_w = int(ceilf(r.size.x / NAV_CELL))
	nav_h = int(ceilf(r.size.y / NAV_CELL))
	nav_size = maxi(nav_w, nav_h)
	astar.region = Rect2i(0, 0, nav_w, nav_h)
	astar.cell_size = Vector2(NAV_CELL, NAV_CELL)
	astar.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	astar.default_compute_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	astar.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	astar.update()


## Gate state for the minimap: [Rect2, open] or [] if the map has no gate.
func map_gate() -> Array:
	if gate_doors.is_empty() and gate_body == null:
		return []
	return [Rect2(gate_pos.x - 5, gate_pos.z - 1, 10, 2), gate_body == null]


# --- helpers ----------------------------------------------------------------------------------------

func scene(n: String) -> PackedScene:
	if not _scenes.has(n):
		var path := "res://assets/models/%s.glb" % n
		_scenes[n] = load(path) if ResourceLoader.exists(path) else _placeholder(n)
	return _scenes[n]


## A grey box of the prop's size, for a model that has not been generated yet.
func _placeholder(n: String) -> PackedScene:
	var size: Vector3 = PLACEHOLDER.get(n, Vector3(2, 2, 2))
	var root := Node3D.new()
	root.name = n
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.position.y = size.y * 0.5
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.45, 0.43, 0.42)
	mi.material_override = m
	root.add_child(mi)
	mi.owner = root
	var ps := PackedScene.new()
	ps.pack(root)
	root.free()
	return ps


func tex(n: String) -> Texture2D:
	if not _tex.has(n):
		var path := "res://assets/textures/%s.png" % n
		_tex[n] = load(path)
	return _tex[n]


## Photo-scanned surfaces for the props' plain palette colours, from Medium quality up: brick, render, stone, roof
## tiles, boards, painted and rusty metal, window glass with rooms behind it, wear and rain (SurfaceShading). Flags and
## posters stay clean; characters never come through here.
func surface_detail(inst: Node, prop := "") -> void:
	SurfaceShading.apply(inst, prop)


## Instances a prop, adds its collision boxes and marks the nav grid.
func place(n: String, pos: Vector3, rot_deg: float = 0.0, collide: bool = true, parent: Node3D = null) -> Node3D:
	Loader.pulse()
	var inst: Node3D = scene(n).instantiate()
	Uniforms.dress(inst, n)          # the army's vehicles wear the troop's colours
	surface_detail(inst, n)
	Settings.thing_detail(inst)
	Plants.dress(inst, n)
	if n.begins_with("bld_"):
		for w in ["win_a", "win_b"]:
			var panes := inst.find_child(w, true, false) as VisualInstance3D
			if panes:
				panes.layers = 1 << 1    # slogans are painted on the walls, not on the glass
	(parent if parent else props_root).add_child(inst)
	inst.position = pos
	inst.rotation.y = deg_to_rad(rot_deg)
	if n == "rail_track":
		rails.append(inst)
	if n.begins_with("flag_"):
		_play_flag(inst)
	inst.set_meta("prop", n)
	var movable := n in MOVABLE and (parent == null or parent == props_root)
	if movable:
		inst.set_meta("rot", rot_deg)
		inst.set_meta("collide", collide)
		_movables.append(inst)
		if not towers.is_empty() and _tower_gap(inst) < TOWER_CLEAR:
			var was := inst.position
			var lift := _stack_shift(inst)   # on top of a crate that was pushed: go with it
			inst.position = was + lift if lift != Vector3.ZERO else _clear_spot(inst)   # off the tower's ground
			pos = inst.position
			inst.set_meta("moved", pos - was)
	var shapes: Array = []
	var cells: Array = []
	if collide and AssetMeta.PROPS.has(n):
		for bx in AssetMeta.PROPS[n]["boxes"]:
			cells.append_array(add_box(pos, rot_deg, Vector3(bx.c[0], bx.c[1], bx.c[2]),
					Vector3(bx.s[0], bx.s[1], bx.s[2])))
			shapes.append(_last_shape)
	elif collide and PLACEHOLDER.has(n) and not n in NO_COLLISION:
		var sz: Vector3 = PLACEHOLDER[n]
		cells.append_array(add_box(pos, rot_deg, Vector3(0, sz.y * 0.5, 0), sz))
		shapes.append(_last_shape)
	if movable:
		inst.set_meta("shapes", shapes)
		inst.set_meta("cells", cells)
	return inst


## A watchtower the hero can bring down (see Watchtower); it keeps its own collision.
func add_tower(pos: Vector3) -> Watchtower:
	var w := Watchtower.new()
	w.name = "Watchtower%d" % towers.size()
	props_root.add_child(w)
	w.position = pos
	w.setup(self, scene("watchtower"))
	tower_spots.append(pos)
	towers.append(w)
	_tower_rects.append(Rect2(pos.x - TOWER_CLEAR, pos.z - TOWER_CLEAR, TOWER_CLEAR * 2.0, TOWER_CLEAR * 2.0))
	# props the stage set down before the tower: crates, coal, beams ... are pushed out of its way
	for inst in _movables:
		if is_instance_valid(inst) and _tower_gap(inst) < TOWER_CLEAR:
			_move_prop(inst)
	return w


# --- keeping the ground round the watchtowers clear ----------------------------------------------------------

static var _prop_rects := {}   # prop name -> [lo, hi]: its footprint in its own frame

## A placed prop's footprint on the ground: [centre (x, z), half extents (x, z), angle]. What you see counts,
## not only what you bump into: its collision boxes (or stand-in size) together with its meshes (a coal pile
## spreads wider than its box).
func _prop_rect(inst: Node3D) -> Array:
	var n: String = inst.get_meta("prop", "")
	if _prop_rects.has(n):
		return _rect_at(inst, _prop_rects[n])
	var lo := Vector2(INF, INF)
	var hi := -lo
	if AssetMeta.PROPS.has(n):
		for bx in AssetMeta.PROPS[n]["boxes"]:
			lo = Vector2(minf(lo.x, bx.c[0] - bx.s[0] * 0.5), minf(lo.y, bx.c[2] - bx.s[2] * 0.5))
			hi = Vector2(maxf(hi.x, bx.c[0] + bx.s[0] * 0.5), maxf(hi.y, bx.c[2] + bx.s[2] * 0.5))
	elif PLACEHOLDER.has(n):
		var sz: Vector3 = PLACEHOLDER[n]
		lo = -Vector2(sz.x, sz.z) * 0.5
		hi = -lo
	var inv := inst.global_transform.affine_inverse()
	for mi in inst.find_children("*", "MeshInstance3D", true, false):
		var m := mi as MeshInstance3D
		var a: AABB = (inv * m.global_transform) * m.get_aabb()
		if a.size.y < 0.08:
			continue   # flat decals on the ground (stains, shadows) don't stand in anyone's way
		lo = Vector2(minf(lo.x, a.position.x), minf(lo.y, a.position.z))
		hi = Vector2(maxf(hi.x, a.end.x), maxf(hi.y, a.end.z))
	if lo.x > hi.x:
		lo = Vector2(-0.5, -0.5)
		hi = Vector2(0.5, 0.5)
	_prop_rects[n] = [lo, hi]
	return _rect_at(inst, [lo, hi])


func _rect_at(inst: Node3D, lh: Array) -> Array:
	var lo: Vector2 = lh[0]
	var hi: Vector2 = lh[1]
	var a := deg_to_rad(float(inst.get_meta("rot", 0.0)))
	var c := (lo + hi) * 0.5
	var off := Vector3(c.x, 0, c.y).rotated(Vector3.UP, a)
	return [Vector2(inst.position.x + off.x, inst.position.z + off.z), (hi - lo) * 0.5, a]


## Distance from point p (x, z) to a footprint.
static func _rect_gap(r: Array, p: Vector2) -> float:
	var d: Vector2 = (p - r[0]).rotated(float(r[2]))   # into the prop's frame (Godot's +y rotation turns x to -z)
	var h: Vector2 = r[1]
	return Vector2(maxf(0.0, absf(d.x) - h.x), maxf(0.0, absf(d.y) - h.y)).length()


## How close a prop comes to the nearest watchtower's centre.
func _tower_gap(inst: Node3D) -> float:
	var best := INF
	var r: Array = []
	for t in tower_spots:
		if Vector2(t.x - inst.position.x, t.z - inst.position.z).length() > 16.0:
			continue
		if r.is_empty():
			r = _prop_rect(inst)
		best = minf(best, _rect_gap(r, Vector2(t.x, t.z)))
	return best


## The nearest spot for a prop out of every tower's way: pushed straight away from the tower first, then
## turned a little either side, on open ground inside the map. Failing that the prop is left where it was
## pushed straight to (a prop leaning on a wall is better than one growing out of a tower).
func _clear_spot(inst: Node3D) -> Vector3:
	var start := inst.position
	var t := _nearest_tower(start)
	var away := Vector3(start.x - t.x, 0, start.z - t.z)
	if away.length() < 0.05:
		away = Vector3(1, 0, 0).rotated(Vector3.UP, rng.randf() * TAU)
	away = away.normalized()
	var fallback := start
	for turn in [0.0, 0.5, -0.5, 1.0, -1.0, 1.6, -1.6, 2.3, -2.3, PI]:
		var dir := away.rotated(Vector3.UP, turn)
		var step := 0.0
		while step < 9.0:
			step += 0.5
			inst.position = start + dir * step
			if _tower_gap(inst) < TOWER_CLEAR:
				continue
			if turn == 0.0 and fallback == start:
				fallback = inst.position
			if _ground_free(inst):
				var p := inst.position
				inst.position = start
				return p
			break
	inst.position = start
	return fallback if fallback != start else start + away * (TOWER_CLEAR + 4.0)


func _nearest_tower(p: Vector3) -> Vector3:
	var best := Vector3.ZERO
	var bd := INF
	for t in tower_spots:
		var d := Vector2(t.x - p.x, t.z - p.z).length()
		if d < bd:
			bd = d
			best = t
	return best


## True if a prop's footprint lies inside the map on ground no building, wall or other prop marks as blocked.
func _ground_free(inst: Node3D) -> bool:
	var r := _prop_rect(inst)
	var c: Vector2 = r[0]
	var h: Vector2 = r[1]
	var a: float = r[2]
	for k in [Vector2(0, 0), Vector2(1, 1), Vector2(-1, 1), Vector2(1, -1), Vector2(-1, -1), Vector2(1, 0),
			Vector2(-1, 0), Vector2(0, 1), Vector2(0, -1)]:
		var q: Vector2 = c + (Vector2(k.x * h.x, k.y * h.y) * 0.85).rotated(-a)
		if not bounds.grow(-1.0).has_point(q) or _solid(world_to_cell(Vector3(q.x, 0, q.y))):
			return false
	return true


## Moves a prop that is in a tower's way, collision and navigation marks with it.
func _move_prop(inst: Node3D) -> void:
	for s in inst.get_meta("shapes", []):
		if is_instance_valid(s):
			(s as Node).free()
	_release_cells(inst.get_meta("cells", []))
	var p := _clear_spot(inst)
	var delta := p - inst.position
	inst.position = p
	_attach_collision(inst, delta)
	# a crate stacked on it (set down later, without collision of its own) goes along
	for o in _movables:
		if o != inst and is_instance_valid(o) and o.position.y > 0.3 and not o.has_meta("moved"):
			if Vector2(o.position.x - (p.x - delta.x), o.position.z - (p.z - delta.z)).length() < 1.6:
				o.position += delta
				o.set_meta("moved", delta)
				_attach_collision(o, delta, true)


## (Re)makes a movable prop's collision boxes and navigation marks where it stands now.
func _attach_collision(inst: Node3D, delta: Vector3, release := false) -> void:
	if release:
		for s in inst.get_meta("shapes", []):
			if is_instance_valid(s):
				(s as Node).free()
		_release_cells(inst.get_meta("cells", []))
	var p := inst.position
	var n: String = inst.get_meta("prop")
	var rot: float = inst.get_meta("rot", 0.0)
	var shapes: Array = []
	var cells: Array = []
	if bool(inst.get_meta("collide", true)):
		if AssetMeta.PROPS.has(n):
			for bx in AssetMeta.PROPS[n]["boxes"]:
				cells.append_array(add_box(p, rot, Vector3(bx.c[0], bx.c[1], bx.c[2]), Vector3(bx.s[0], bx.s[1], bx.s[2])))
				shapes.append(_last_shape)
		elif PLACEHOLDER.has(n) and not n in NO_COLLISION:
			var sz: Vector3 = PLACEHOLDER[n]
			cells.append_array(add_box(p, rot, Vector3(0, sz.y * 0.5, 0), sz))
			shapes.append(_last_shape)
	inst.set_meta("shapes", shapes)
	inst.set_meta("cells", cells)
	inst.set_meta("moved", delta)


## A prop set on top of another (a crate on crates): the offset its base was pushed by, if it was.
func _stack_shift(inst: Node3D) -> Vector3:
	if inst.position.y < 0.3:
		return Vector3.ZERO
	for o in _movables:
		if o != inst and is_instance_valid(o) and o.position.y < 0.3 and o.has_meta("moved"):
			var d: Vector3 = o.get_meta("moved")
			var was := o.position - d
			if Vector2(was.x - inst.position.x, was.z - inst.position.z).length() < 1.6:
				return d
	return Vector3.ZERO


## Frees navigation cells a moved prop marked, unless another box still blocks them.
func _release_cells(cells: Array) -> void:
	for c in cells:
		var k: int = int(_solid_refs.get(c, 1)) - 1
		if k <= 0:
			_solid_refs.erase(c)
			if c.x >= 0 and c.y >= 0 and c.x < nav_w and c.y < nav_h:
				astar.set_point_solid(c, false)
		else:
			_solid_refs[c] = k


## A spot near p that is not on a watchtower's open ground (explosive barrels, for one).
func off_tower_ground(p: Vector3, radius: float = 0.6) -> Vector3:
	for t in tower_spots:
		var d := Vector3(p.x - t.x, 0, p.z - t.z)
		if d.length() < TOWER_CLEAR + radius:
			var dir := d.normalized() if d.length() > 0.05 else Vector3.RIGHT
			p = Vector3(t.x, p.y, t.z) + dir * (TOWER_CLEAR + radius + 0.3)
	return p


## The standing watchtower whose platform is above `pos`, or null.
func tower_at(pos: Vector3) -> Watchtower:
	for w in towers:
		if is_instance_valid(w) and w.standing():
			var d := w.global_position - pos
			if d.x * d.x + d.z * d.z < 2.25:
				return w
	return null


# --- helpers for the stage maps (stages/*_level.gd) -----------------------------------------------------------

## Footprint (x, z extent) of a prop at a rotation, from its collision boxes or placeholder size.
func prop_size(n: String) -> Vector3:
	if AssetMeta.PROPS.has(n):
		var lo := Vector3(INF, INF, INF)
		var hi := -lo
		for bx in AssetMeta.PROPS[n]["boxes"]:
			var c := Vector3(bx.c[0], bx.c[1], bx.c[2])
			var sz := Vector3(bx.s[0], bx.s[1], bx.s[2]) * 0.5
			lo = Vector3(minf(lo.x, c.x - sz.x), minf(lo.y, c.y - sz.y), minf(lo.z, c.z - sz.z))
			hi = Vector3(maxf(hi.x, c.x + sz.x), maxf(hi.y, c.y + sz.y), maxf(hi.z, c.z + sz.z))
		return hi - lo
	return PLACEHOLDER.get(n, Vector3(4, 4, 4))


## A big building placed by hand: the city filler keeps clear of it, liberation lights its windows.
func add_building(n: String, pos: Vector3, rot: float) -> Node3D:
	var sz := prop_size(n)
	var w := sz.x
	var d := sz.z
	if absf(fmod(rot, 180.0)) == 90.0:
		w = sz.z
		d = sz.x
	_footprints.append(Rect2(pos.x - w / 2, pos.z - d / 2, w, d))
	var node := place(n, pos, rot)
	buildings.append({"node": node, "pos": pos, "rot": rot, "size": Vector2(w, d), "h": sz.y, "name": n})
	return node


## A propaganda loudspeaker the hero can knock down.
func add_speaker(pos: Vector3, rot: float) -> Node3D:
	var d := Destructible.create(self, "speaker", "loudspeaker", pos, rot, 150.0)
	speakers.append({"node": d, "pos": pos, "active": true, "ministry": false})
	return d


## A street lamp; every other one casts real light (the day cycle dims them in daylight).
func add_lamp(pos: Vector3, rot: float, lit: bool) -> void:
	place("lamp", pos, rot)
	if lit:
		var l := OmniLight3D.new()
		l.light_color = Color(1.0, 0.75, 0.45)
		l.light_energy = 1.6
		l.omni_range = 10.0
		l.position = pos + Basis(Vector3.UP, deg_to_rad(rot)) * Vector3(0, 4.9, 0.9)
		add_child(l)
		lamp_lights.append(l)


## Marks what the ground in `rect` is made of (footsteps: see SoundEvents.SURFACES), without drawing it.
func surface(rect: Rect2, kind: String, y: float = 0.1, look := "") -> void:
	_surfaces.append([rect, y, kind, look])


## The ground at a point: "cobblestone", "gravel", "metal", "wood" ... (the top-most patch).
func surface_at(p: Vector3) -> String:
	var best := ""
	var by := -INF
	var q := Vector2(p.x, p.z)
	for s in _surfaces:
		if float(s[1]) > by and (s[0] as Rect2).has_point(q):
			by = float(s[1])
			best = s[2]
	return String(surface_remap.get(best, best))


## Ground plane helper for the stages (public wrapper).
func ground(rect: Rect2, y: float, kind: String, look: String, tint := Color.WHITE) -> void:
	_ground_plane(rect, y, kind, look, tint)


## Everything the hero can strike that is not a unit.
func breakables() -> Array:
	return towers + destructibles


var _last_shape: CollisionShape3D   # the shape add_box made last (place() keeps a prop's shapes with it)

func add_box(pos: Vector3, rot_deg: float, center: Vector3, size: Vector3, target: StaticBody3D = null,
		mark_nav: bool = true) -> Array[Vector2i]:
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = size
	cs.shape = bs
	var basis := Basis(Vector3.UP, deg_to_rad(rot_deg))
	cs.transform = Transform3D(basis, pos + basis * center)
	(target if target else body).add_child(cs)
	_last_shape = cs
	var cells: Array[Vector2i] = []
	# only boxes down at street level block the way: a billboard's board or a heap's crown up in the air
	# blocks sight lines (and bullets) but not the ground under it
	if mark_nav and size.y > 0.4 and (pos + basis * center).y - size.y * 0.5 < 1.2:
		cells = _mark_rect(pos + basis * center, size, rot_deg, true)
	return cells


func _mark_rect(center: Vector3, size: Vector3, rot_deg: float, solid: bool) -> Array[Vector2i]:
	var cells: Array[Vector2i] = []
	var half := Vector2(size.x, size.z) * 0.5 + Vector2(AGENT_PAD, AGENT_PAD)
	var r := half.length()
	var a := -deg_to_rad(rot_deg)
	var c0 := world_to_cell(center - Vector3(r, 0, r))
	var c1 := world_to_cell(center + Vector3(r, 0, r))
	for x in range(maxi(c0.x, 0), mini(c1.x, nav_w - 1) + 1):
		for y in range(maxi(c0.y, 0), mini(c1.y, nav_h - 1) + 1):
			var w := cell_to_world(Vector2i(x, y)) - center
			var lx := w.x * cos(a) + w.z * sin(a)
			var lz := -w.x * sin(a) + w.z * cos(a)
			if absf(lx) <= half.x and absf(lz) <= half.y:
				var cell := Vector2i(x, y)
				astar.set_point_solid(cell, solid)
				if solid:
					_solid_refs[cell] = int(_solid_refs.get(cell, 0)) + 1
				else:
					_solid_refs.erase(cell)
				cells.append(cell)
	return cells


func world_to_cell(p: Vector3) -> Vector2i:
	return Vector2i(floori((p.x - bounds.position.x) / NAV_CELL), floori((p.z - bounds.position.y) / NAV_CELL))


func cell_to_world(c: Vector2i) -> Vector3:
	return Vector3(c.x * NAV_CELL + bounds.position.x + NAV_CELL * 0.5, 0.0,
			c.y * NAV_CELL + bounds.position.y + NAV_CELL * 0.5)


func _solid(c: Vector2i) -> bool:
	if c.x < 0 or c.y < 0 or c.x >= nav_w or c.y >= nav_h:
		return true
	return astar.is_point_solid(c)


## True if a unit can walk straight from a to b.
func line_clear(a: Vector3, b: Vector3) -> bool:
	var d := Vector3(b.x - a.x, 0, b.z - a.z)
	var len := d.length()
	var steps := int(len / (NAV_CELL * 0.5)) + 1
	for i in range(1, steps):
		var p := a + d * (float(i) / steps)
		if _solid(world_to_cell(p)):
			return false
	return true


func _free_cell(c: Vector2i) -> Vector2i:
	if not _solid(c):
		return c
	for r in range(1, 6):
		for dx in range(-r, r + 1):
			for dy in range(-r, r + 1):
				var n := c + Vector2i(dx, dy)
				if not _solid(n):
					return n
	return c


## Whether a way leads from one free cell to another.
func joined(a: Vector2i, b: Vector2i) -> bool:
	return a == b or not _solid(a) and not _solid(b) and not astar.get_id_path(a, b).is_empty()


func find_path(from: Vector3, to: Vector3) -> PackedVector3Array:
	var out := PackedVector3Array()
	var a := _free_cell(world_to_cell(from))
	var b := _free_cell(world_to_cell(to))
	if _solid(a) or _solid(b):
		return out
	var ids := astar.get_id_path(a, b, true)
	if ids.is_empty():
		return out
	# string pulling: keep only the waypoints needed to avoid walls. The look-ahead is bounded, so a
	# long march across the city costs a few hundred cheap line checks, not the square of its length.
	var cur := from
	var i := 0
	while i < ids.size():
		var j := mini(ids.size() - 1, i + PATH_LOOKAHEAD)
		while j > i:
			if line_clear(cur, cell_to_world(ids[j])):
				break
			j -= 1
		var wp := cell_to_world(ids[j])
		out.append(wp)
		cur = wp
		i = j + 1
	if line_clear(cur, to):
		out.append(to)
	return out


## Height of the Ministry's front steps at p (0 elsewhere): four 0.4 m steps, each 1.6 m shallower
## than the one below, in front of the portico (see ministry() in tools/gen_props.py).
static func step_lift(p: Vector3) -> float:
	if not steps:
		return 0.0
	var z := p.z - MINISTRY_POS.z
	if absf(p.x - MINISTRY_POS.x) > 16.5 or z < 11.3 or z > 17.7:
		return 0.0
	return clampf(ceilf((17.7 - z) / 1.6), 0.0, 4.0) * 0.4


func is_open(p: Vector3) -> bool:
	return not _solid(world_to_cell(p))


# --- water and gorges one can fall into (ShoreLevel) ---------------------------------------------------------

func over_water(_p: Vector3) -> bool:
	return false


## Whether what lies below `p` is no water but a long drop.
func chasm(_p: Vector3) -> bool:
	return false


## How far down whoever goes over the edge at `p` gets.
func depth_at(p: Vector3) -> float:
	return ABYSS if chasm(p) else DROWNED


## The height of what is below `p` there: the water, or the bottom of the gorge.
func below(p: Vector3) -> float:
	return ABYSS if chasm(p) else Sea.LEVEL


## The nearest place on dry land.
func ashore(p: Vector3) -> Vector3:
	return p


## Many copies of a small prop, drawn in one go and without collision. `xfs`: where they stand (Transform3D).
func scatter(n: String, xfs: Array, shadow := false) -> void:
	if xfs.is_empty():
		return
	var inst: Node3D = scene(n).instantiate()
	surface_detail(inst, n)
	for m in inst.find_children("*", "MeshInstance3D", true, false):
		var own := Transform3D.IDENTITY
		var k: Node3D = m
		while k != inst:
			own = k.transform * own
			k = k.get_parent()
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = (m as MeshInstance3D).mesh
		mm.instance_count = xfs.size()
		for i in xfs.size():
			mm.set_instance_transform(i, (xfs[i] as Transform3D) * own)
		var mi := MultiMeshInstance3D.new()
		mi.name = n
		mi.multimesh = mm
		mi.material_override = (m as MeshInstance3D).material_override
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		props_root.add_child(mi)
	inst.free()


# --- ground ---------------------------------------------------------------------------------------------

## `kind`: what it sounds like underfoot and what lies about on it; `look`: what it looks like (GroundShading.LOOKS).
func _ground_plane(rect: Rect2, y: float, kind: String, look: String, tint := Color.WHITE) -> void:
	surface(rect, kind, y, look)
	rect = rect.grow(GroundShading.spill(look))   # earth and gravel run out raggedly over the paving
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = rect.size
	mi.mesh = pm
	var m := GroundShading.material(look, rect, tint, soil)
	ground_mats.append(m)
	mi.material_override = m
	mi.position = Vector3(rect.position.x + rect.size.x * 0.5, y, rect.position.y + rect.size.y * 0.5)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


func _ground() -> void:
	var b := bounds.grow(60.0)
	var tint := Color(0.96, 0.93, 0.9)
	# the land north and south of the Kalda (the river runs below in its channel)
	_ground_plane(Rect2(b.position.x, b.position.y, b.size.x, RIVER.position.y - b.position.y), 0.0, "cobblestone",
			"setts", tint)
	_ground_plane(Rect2(b.position.x, RIVER.end.y, b.size.x, b.end.y - RIVER.end.y), 0.0, "cobblestone", "setts", tint)
	for s in STREETS:
		if not (s as Rect2).intersects(RIVER):
			_ground_plane(s, 0.03 + (0.004 if s.size.y > s.size.x else 0.0), "asphalt", "asphalt")
	_ground_plane(Rect2(-28, -6, 56, 34), 0.06, "plaza_tiles", "slabs")
	_ground_plane(Rect2(-60, -110, 120, 54), 0.06, "plaza_tiles", "slabs_square")
	_ground_plane(Rect2(-32, 76, 64, 32), 0.05, "cobblestone", "setts_fan")
	_ground_plane(Rect2(-36, 147, 72, 29), 0.06, "dirt", "stones")
	for bs in BASES:
		var p: Vector3 = bs.pos
		if bs.id in ["bridge", "market", "parade"]:
			continue   # paved squares
		_ground_plane(Rect2(p.x - 17, p.z - 17, 34, 34), 0.05, "dirt", "stones")


## A box of masonry (quay walls, bridge decks, piers); `what` is one of SurfaceShading.CLASSES.
func _slab(center: Vector3, size: Vector3, what: String, tint := Color.WHITE, shadow := true) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = SurfaceShading.plain(what, tint)
	mi.position = center
	if not shadow:
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	props_root.add_child(mi)
	return mi


## The Kalda: dark water in a stone channel, railings along both quays, three bridges.
func _river() -> void:
	var b := bounds.grow(60.0)
	var water := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(b.size.x, RIVER.size.y)
	water.mesh = pm
	var wm := StandardMaterial3D.new()
	wm.albedo_color = Color(0.09, 0.14, 0.16)
	wm.roughness = 0.06
	wm.metallic = 0.3
	wm.metallic_specular = 0.7
	var n := FastNoiseLite.new()
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.frequency = 0.04
	var nt := NoiseTexture2D.new()
	nt.width = 256
	nt.height = 256
	nt.seamless = true
	nt.as_normal_map = true
	nt.bump_strength = 2.0
	nt.noise = n
	wm.normal_enabled = true
	wm.normal_texture = nt
	wm.normal_scale = 0.6
	wm.uv1_scale = Vector3(b.size.x / 14.0, RIVER.size.y / 14.0, 1.0)
	water.material_override = wm
	water.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	water.position = Vector3(b.get_center().x, -1.15, RIVER.get_center().y)
	add_child(water)
	water_mats.append(wm)
	var flow := create_tween().set_loops()   # the current drifts slowly west
	flow.tween_property(wm, "uv1_offset", Vector3(1.0, 0.0, 0.0), 120.0).from(Vector3.ZERO)
	# quay walls down to the water, with a coping stone along the top
	for z in [RIVER.position.y, RIVER.end.y]:
		var inward := 1.0 if z == RIVER.position.y else -1.0
		_slab(Vector3(b.get_center().x, -1.3, z + inward * 0.4), Vector3(b.size.x, 2.6, 0.8), "ashlar",
				Color(0.44, 0.42, 0.4), false)
	# no walking into the river
	_mark_rect(Vector3(RIVER.get_center().x, 0, RIVER.get_center().y), Vector3(RIVER.size.x, 1, RIVER.size.y - 0.4),
			0.0, true)
	# bridges: deck, piers, parapets
	for br in BRIDGES:
		var r := br as Rect2
		var c := Vector3(r.get_center().x, 0, r.get_center().y)
		_slab(c + Vector3(0, -0.35, 0), Vector3(r.size.x, 0.8, r.size.y), "ashlar", Color(0.5, 0.48, 0.46))
		_ground_plane(Rect2(r.position.x + 0.5, r.position.y, r.size.x - 1.0, r.size.y), 0.06, "asphalt", "asphalt")
		for pz in [RIVER.position.y + 6.0, RIVER.end.y - 6.0]:
			_slab(Vector3(c.x, -1.4, pz), Vector3(r.size.x - 1.0, 2.0, 1.8), "ashlar", Color(0.4, 0.38, 0.36), false)
		_mark_rect(c, Vector3(r.size.x - 2.0 * AGENT_PAD - 0.2, 1, RIVER.size.y + 2.0), 0.0, false)
		for sx in [-1.0, 1.0]:
			_railing_run(Vector3(c.x + sx * (r.size.x * 0.5 - 0.3), 0, r.position.y + 0.6),
					Vector3(c.x + sx * (r.size.x * 0.5 - 0.3), 0, r.end.y - 0.6))
	# railings along both quays, leaving the bridges open
	for z in [RIVER.position.y - 0.25, RIVER.end.y + 0.25]:
		var x0 := bounds.position.x - 30.0
		var cuts: Array = BRIDGES.duplicate()
		cuts.sort_custom(func(a, b2): return a.position.x < b2.position.x)
		for br in cuts:
			_railing_run(Vector3(x0, 0, z), Vector3((br as Rect2).position.x + 0.3, 0, z))
			x0 = (br as Rect2).end.x - 0.3
		_railing_run(Vector3(x0, 0, z), Vector3(bounds.end.x + 30.0, 0, z))


## A straight railing from a to b: 10 m sections (the last one stretched to fit) and one collision box.
func _railing_run(a: Vector3, b: Vector3) -> void:
	var d := b - a
	var length := d.length()
	if length < 0.5:
		return
	var rot := rad_to_deg(atan2(-d.z, d.x))
	var n := maxi(1, int(round(length / 10.0)))
	var seg := length / n
	for i in n:
		var inst := place(_railing(), a + d * ((i + 0.5) / n), rot, false)
		inst.scale.x = seg / 10.0
	add_box((a + b) * 0.5, rot, Vector3(0, 0.6, 0), Vector3(length, 1.2, 0.5))


func _railing() -> String:
	return "quay_railing" if ResourceLoader.exists("res://assets/models/quay_railing.glb") else "barbed_fence"


## The world past the map's edge (see Backdrop for the style keys).
func backdrop(style: Dictionary) -> void:
	_paper_the_walls()
	if not has_meta("no_life"):      # (tools that compare)
		var sl := StreetLife.new()
		sl.name = "StreetLife"
		add_child(sl)
		sl.build(self, life)
	var bd := Backdrop.new()
	bd.name = "Backdrop"
	bd.process_mode = Node.PROCESS_MODE_ALWAYS   # the hills go with the camera in photo mode too
	add_child(bd)
	bd.build(self, style)
	_ballast()
	# last of all: kerbs, gutters, rails, grime along the walls and the things lying about
	var sd := StreetDressing.new()
	add_child(sd)
	sd.build(self)
	var plants := Plants.new()
	add_child(plants)
	plants.build(self, sd)


## Beds of crushed stone under the railway tracks: one patch for every straight run of rail_track pieces.
func _ballast() -> void:
	var lines := {}                  # [along x?, where the line lies (dm)] -> centres of its pieces
	for t in rails:
		if is_instance_valid(t):
			var ew := absf(cos(t.rotation.y)) > 0.99
			if ew or absf(sin(t.rotation.y)) > 0.99:
				var key := [ew, roundi((t.position.z if ew else t.position.x) * 10.0)]
				lines[key] = lines.get(key, []) + [t.position.x if ew else t.position.z]
	for key in lines:
		var at: Array = lines[key]
		at.sort()
		var c := float(key[1]) * 0.1 - 1.4
		var from: float = at[0] - 6.0
		for i in at.size():
			if i == at.size() - 1 or float(at[i + 1]) - float(at[i]) > 12.5:
				var n := float(at[i]) + 6.0 - from
				_ground_plane(Rect2(from, c, n, 2.8) if key[0] else Rect2(c, from, 2.8, n), 0.062, "gravel", "stones", Color(0.84, 0.8, 0.77))
				if i < at.size() - 1:
					from = float(at[i + 1]) - 6.0


func _bounds() -> void:
	var b := bounds
	var c := b.get_center()
	for spec in [[Vector3(c.x, 5, b.position.y - 1.0), Vector3(b.size.x + 4, 10, 2)],
			[Vector3(c.x, 5, b.end.y + 1.0), Vector3(b.size.x + 4, 10, 2)],
			[Vector3(b.position.x - 1.0, 5, c.y), Vector3(2, 10, b.size.y + 4)],
			[Vector3(b.end.x + 1.0, 5, c.y), Vector3(2, 10, b.size.y + 4)]]:
		add_box(Vector3.ZERO, 0.0, spec[0], spec[1], null, false)


# --- districts ---------------------------------------------------------------------------------------------

func _ministry_district() -> void:
	place("ministry", MINISTRY_POS, 0.0)
	# walls around the district with a gate in the south wall
	for x in [-14.0, -24.0, -34.0, -44.0, -54.0, -64.0, 14.0, 24.0, 34.0, 44.0, 54.0, 64.0]:
		place("wall", Vector3(x, 0, GATE_POS.z), 0.0)
	for z in range(-60, -116, -10):
		place("wall", Vector3(-66, 0, z), 90.0)
		place("wall", Vector3(66, 0, z), 90.0)
	var g := place("gate", GATE_POS, 0.0)
	gate_doors = []
	for n in ["door_L", "door_R"]:
		var d := g.find_child(n, true, false) as Node3D
		if d:
			d.set_meta("y0", d.position.y)
			gate_doors.append(d)
	gate_body = StaticBody3D.new()
	gate_body.collision_layer = 1
	add_child(gate_body)
	_gate_cells = add_box(GATE_POS, 0.0, Vector3(0, 4, 0), Vector3(10.4, 8, 1.2), gate_body)
	# statue of the Supreme Director
	var st := place("statue", STATUE_POS, 0.0)
	var fig := st.find_child("figure", true, false) as Node3D
	if fig:
		statue_pivot = Node3D.new()
		fig.get_parent().add_child(statue_pivot)
		statue_pivot.position = Vector3(0, 3.25, 0)
		fig.reparent(statue_pivot, false)
		fig.position = Vector3(0, -3.25, 0)
	for x in [-30.0, 30.0]:
		add_tower(Vector3(x * 1.7, 0, -105))
		place("apc", Vector3(x, 0, -80), 90.0 if x < 0 else -90.0)
	for i in 6:
		var x := -20.0 + i * 8.0
		_banner(Vector3(x, 12.0, MINISTRY_POS.z + 9.15), 0.0, false)
	for side in [-1.0, 1.0]:
		place("lamp", Vector3(side * 12, 0, -64), 90.0 * -side)
		place("lamp", Vector3(side * 12, 0, -80), 90.0 * -side)
		place("sandbags", Vector3(side * 9, 0, -60), 180.0)
		ministry_flags.append(place("flag_regime", Vector3(side * 22, 0, -68), 0.0))
	for i in 4:
		barrel_spots.append(Vector3(rng.randf_range(-40, 40), 0, rng.randf_range(-90, -62)))


func _camp() -> void:
	var c := PLAYER_START
	for i in 5:
		var a := -0.9 + i * 0.45
		place("tent", c + Vector3(sin(a) * 18, 0, cos(a) * 9 + 3), rad_to_deg(a) + 180.0)
	place("campfire", c + Vector3(0, 0, 4))
	var fire := OmniLight3D.new()
	fire.light_color = Color(1.0, 0.55, 0.2)
	fire.light_energy = 3.0
	fire.omni_range = 12.0
	fire.position = c + Vector3(0, 1.5, 4)
	add_child(fire)
	fire.add_to_group("glint")
	var flick := fire.create_tween().set_loops()
	flick.tween_property(fire, "light_energy", 2.2, 0.17)
	flick.tween_property(fire, "light_energy", 3.3, 0.23)
	place("flag_rebel", c + Vector3(7, 0, 8))
	place("crate", c + Vector3(-10, 0, -4), 20.0)
	place("crate", c + Vector3(-11, 0, -2.8), 5.0)
	place("crate", c + Vector3(-10.4, 1, -3.4), 40.0, false)
	place("barricade", c + Vector3(-12, 0, -16), 0.0)
	place("barricade", c + Vector3(12, 0, -16), 0.0)
	place("car_wreck", c + Vector3(-20, 0, -14), 70.0)
	place("sandbags", c + Vector3(20, 0, -12), 10.0)


func _plaza() -> void:
	place("fountain", Vector3(0, 0, 11))
	for p in [Vector3(-20, 0, 0), Vector3(20, 0, 0), Vector3(-20, 0, 22), Vector3(20, 0, 22)]:
		place("tree_yellow" if p.x * p.z > 0.0 else "tree_dead", p, rng.randf_range(0, 360))
	for p in [Vector3(-14, 0, 2), Vector3(14, 0, 2), Vector3(-14, 0, 20), Vector3(14, 0, 20)]:
		place("bench", p, 0.0 if p.z < 10 else 180.0)
	for p in [Vector3(-26, 0, -4), Vector3(26, 0, -4), Vector3(-26, 0, 26), Vector3(26, 0, 26)]:
		place("lamp", p, 45.0)
	place("apc", Vector3(18, 0, 8), 25.0)
	place("rubble", Vector3(-17, 0, 14), 30.0)
	barrel_spots.append(Vector3(-6, 0, 2))
	barrel_spots.append(Vector3(7, 0, 22))


func _base_decor(b: Dictionary) -> void:
	var p: Vector3 = b.pos
	keep_clear.append([p, 8.0])
	var sx := -1.0 if p.x < 0 else 1.0   # outer side
	var kind: String = b.kind
	add_tower(p + Vector3(sx * 12, 0, -12))
	add_tower(p + Vector3(sx * 12, 0, 12))
	place("sandbags", p + Vector3(-sx * 12, 0, 6), 90.0 * sx)
	place("sandbags", p + Vector3(-sx * 12, 0, -6), 90.0 * sx)
	place("sandbags", p + Vector3(0, 0, 13), 0.0)
	place("booth", p + Vector3(-sx * 7, 0, -11), 0.0)
	place("hedgehog", p + Vector3(-sx * 15, 0, 13), 20.0)
	place("hedgehog", p + Vector3(-sx * 15, 0, -13), 50.0)
	place("crate", p + Vector3(sx * 6, 0, -9), 10.0)
	place("crate", p + Vector3(sx * 7.1, 0, -9.3), 35.0)
	if kind == "barracks":
		place("apc", p + Vector3(sx * 4, 0, 8), 0.0)
		place("tent", p + Vector3(sx * 8, 0, 2), 90.0)
	elif kind == "camp":
		for i in 3:
			place("barricade", p + Vector3(sx * 9, 0, -6 + i * 6), 90.0)
	else:
		place("barricade", p + Vector3(-sx * 4, 0, 14), 0.0)
	barrel_spots.append(p + Vector3(sx * 5, 0, 10))
	barrel_spots.append(p + Vector3(-sx * 9, 0, -4))


# --- the new districts --------------------------------------------------------------------------------------

## A prop if its model has been built, else a stand-in that has (e.g. "tree" -> "tree_dead").
func _have(n: String, fallback: String) -> String:
	return n if ResourceLoader.exists("res://assets/models/%s.glb" % n) else fallback


## North-west: the rail yard. Three tracks run north-south; freight wagons stand on the outer two as
## cover, the armoured train shuttles up and down the middle one. The Rail Depot (an outpost) holds the
## yard's east side in front of the locomotive shed.
func _rail_yard() -> void:
	_ground_plane(Rect2(-176, -112, 80, 78), 0.04, "gravel", "gravel", Color(0.86, 0.82, 0.78))
	for x in RAIL_X:
		var z := -112.0
		while z < -34.0:
			place("rail_track", Vector3(x, 0, z + 6.0), 90.0, false)
			z += 12.0
		surface(Rect2(x - 1.0, -112.0, 2.0, 78.0), "metal")
	for w in [[0, -100.0], [0, -86.0], [0, -58.0], [2, -96.0], [2, -72.0], [2, -48.0], [0, -44.0]]:
		place("rail_wagon", Vector3(RAIL_X[w[0]], 0, w[1]), 90.0)
	add_building("factory_hall", Vector3(-116, 0, -101), 180.0)    # locomotive shed
	var clutter := [
		["coal_pile", Vector3(-138, 0, -46), 10.0], ["coal_pile", Vector3(-139, 0, -100), 80.0],
		["steel_beams", Vector3(-136, 0, -62), 90.0], ["steel_beams", Vector3(-139, 0, -80), 90.0],
		["crate", Vector3(-137, 0, -70), 10.0], ["crate", Vector3(-137.6, 0, -71.2), 40.0],
		["booth", Vector3(-140, 0, -56), 0.0], ["barrel", Vector3(-100, 0, -46), 0.0],
		["rubble", Vector3(-104, 0, -40), 20.0], ["car_wreck", Vector3(-91, 0, -70), 5.0],
	]
	for c in clutter:
		place(c[0], c[1], c[2])
	place("smokestack", Vector3(-100, 0, -110), 0.0)
	barrel_spots.append_array([Vector3(-136, 0, -86), Vector3(-104, 0, -58)])
	var t := ArmouredTrain.new()
	t.name = "ArmouredTrain"
	add_child(t)
	t.setup(self, RAIL_X[TRAIN_TRACK], -104.0, -40.0)
	train = t
	for z in [-96.0, -64.0]:
		add_lamp(Vector3(-131, 0, z), 90.0, z > -80.0)


## North-east: the park and the regime's parade ground: a paved square in front of the reviewing stand,
## flags on both sides, lawns and avenues of trees round it.
func _park() -> void:
	_ground_plane(Rect2(96, -112, 80, 78), 0.04, "dirt", "grass", Color(1.05, 1.16, 0.95))
	_ground_plane(PARADE, 0.06, "plaza_tiles", "slabs_square")
	for r in [Rect2(96, -50, 80, 5), Rect2(108, -112, 4, 62), Rect2(166, -112, 4, 62)]:
		_ground_plane(r, 0.05, "gravel", "gravel")
	add_building(_have("tribune", "booth"), TRIBUNE_POS, 0.0)
	for x in [116.0, 126.0, 150.0, 160.0]:
		ministry_flags.append(place("flag_regime", Vector3(x, 0, -101), 0.0))
	for z in [-92.0, -80.0, -68.0, -58.0]:
		ministry_flags.append(place("flag_regime", Vector3(PARADE.position.x - 1.5, 0, z), 90.0))
		ministry_flags.append(place("flag_regime", Vector3(PARADE.end.x + 1.5, 0, z), -90.0))
	# avenues of trees along the paths, groves in the corners
	var tree := _have("tree", "tree_dead")
	var spots: Array = []
	for z in range(-106, -52, 9):
		spots.append(Vector3(104, 0, z))
		spots.append(Vector3(173, 0, z))
	for x in range(100, 172, 9):
		spots.append(Vector3(x, 0, -40))
		spots.append(Vector3(x + 4, 0, -45 + (x % 2)))
	for i in 10:
		spots.append(Vector3(rng.randf_range(98, 108), 0, rng.randf_range(-48, -38)))
	for p in spots:
		if PARADE.grow(2.0).has_point(Vector2(p.x, p.z)):
			continue
		var kind: String = tree if spots.find(p) % 4 else ["tree_b", "tree_yellow"][spots.find(p) / 4 % 2]
		var tr := place(kind, p + Vector3(rng.randf_range(-1, 1), 0, rng.randf_range(-1, 1)), rng.randf_range(0, 360))
		tr.scale = Vector3.ONE * rng.randf_range(0.85, 1.2)
	for b in [[Vector3(112, 0, -47), 0.0], [Vector3(130, 0, -47), 0.0], [Vector3(150, 0, -47), 0.0]]:
		place("bench", b[0], b[1])
	for x in [118.0, 158.0]:
		add_lamp(Vector3(x, 0, -52), 0.0, true)
	_banner(TRIBUNE_POS + Vector3(-7, 7.5, 2.6), 0.0, false)
	_banner(TRIBUNE_POS + Vector3(7, 7.5, 2.6), 0.0, false)


## East: the Old Market. Rows of stalls round the square (the Directorate's quartermasters hold it as an
## outpost), more along Stall Row; kiosks and crates everywhere.
func _market() -> void:
	_ground_plane(MARKET_SQ, 0.05, "cobblestone", "setts_fan", Color(1.0, 0.95, 0.88))
	var stall := _have("market_stall", "kiosk")
	for z in range(-8, 28, 5):
		place(stall, Vector3(MARKET_SQ.position.x + 2.4, 0, z), 90.0)
		place(stall, Vector3(MARKET_SQ.end.x - 2.4, 0, z), -90.0)
	for x in range(128, 164, 6):
		place(stall, Vector3(x, 0, MARKET_SQ.position.y + 2.2), 0.0)
		if absf(x - 144) > 4:
			place(stall, Vector3(x, 0, MARKET_SQ.end.y - 2.2), 180.0)
	for x in range(40, 176, 7):
		if x > 138 and x < 150:
			continue
		place(stall, Vector3(x, 0, 74.4), 0.0)
	for k in [[Vector3(118, 0, 33), 0.0], [Vector3(170, 0, 47), 0.0], [Vector3(150, 0, 83), 0.0]]:
		place("kiosk", k[0], k[1])
	for c in [["crate", Vector3(126, 0, -3), 15.0], ["crate", Vector3(127, 0, -1.8), 40.0],
			["crate", Vector3(162, 0, 18), 0.0], ["barrel", Vector3(161, 0, 20), 0.0],
			["car_wreck", Vector3(130, 0, 40), 80.0], ["rubble", Vector3(158, 0, 36), 0.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(126, 0, 24), Vector3(100, 0, 79)])
	for x in [60.0, 92.0, 124.0, 160.0]:
		add_lamp(Vector3(x, 0, 80.4), 180.0, int(x) % 64 == 60)


## West: the Tenements. Tall blocks with narrow alleys between them (the city fill puts the blocks up)
## round an inner courtyard - the Tenement Yard outpost.
func _tenements() -> void:
	_ground_plane(Rect2(-162, 60, 36, 36), 0.04, "cobblestone", "setts_moss")
	for c in [["rubble", Vector3(-144, 0, 22), 10.0], ["car_wreck", Vector3(-160, 0, 7), 90.0],
			["crate", Vector3(-144, 0, -8), 30.0], ["barricade", Vector3(-144, 0, 52), 0.0],
			["rubble", Vector3(-118, 0, 78), 90.0], ["barricade", Vector3(-88, 0, 78), 90.0],
			["coal_pile", Vector3(-158, 0, 92), 0.0], ["barrel", Vector3(-128, 0, 64), 0.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(-144, 0, 2), Vector3(-60, 0, 78)])
	for z in [-6.0, 20.0, 56.0, 100.0]:
		add_lamp(Vector3(-141.4, 0, z), -90.0, z > 50.0)


# --- city fill ------------------------------------------------------------------------------------------------

func _overlaps_open(r: Rect2) -> bool:
	for o in open_rects:
		if (o as Rect2).intersects(r):
			return true
	for f in _footprints:
		if (f as Rect2).intersects(r):
			return true
	for f in _tower_rects:
		if (f as Rect2).intersects(r):
			return true
	return false


func _facing(center: Vector3) -> float:
	var best := INF
	var dir := Vector2(0, 1)
	for o in facing_rects:
		var r := o as Rect2
		var q := Vector2(clampf(center.x, r.position.x, r.end.x), clampf(center.z, r.position.y, r.end.y))
		var d := q.distance_to(Vector2(center.x, center.z))
		if d < best:
			best = d
			dir = q - Vector2(center.x, center.z)
	if absf(dir.x) > absf(dir.y):
		return 90.0 if dir.x > 0 else -90.0
	return 0.0 if dir.y > 0 else 180.0


func _fill_city() -> void:
	var offsets := [Vector2.ZERO, Vector2(3, 0), Vector2(-3, 0), Vector2(0, 3), Vector2(0, -3),
		Vector2(4, 4), Vector2(-4, 4), Vector2(4, -4), Vector2(-4, -4), Vector2(6, 0), Vector2(-6, 0),
		Vector2(0, 6), Vector2(0, -6)]
	seed(rng.seed)   # the fill shuffles with the global generator: same city every time ...
	for pass_i in 2:
		var step := 16.0 if pass_i == 0 else 11.0
		var off := 8.0 + (0.0 if pass_i == 0 else 5.0)
		var z := bounds.position.y + off
		while z < bounds.end.y:
			var x := bounds.position.x + off
			while x < bounds.end.x:
				_try_building(Vector3(x, 0, z), offsets, pass_i == 1)
				x += step
			z += step
	randomize()   # ... but not the same battle


func _try_building(c: Vector3, offsets: Array, small_only: bool) -> void:
	var names := fill_names.duplicate()
	var small := ["bld_house_a", "bld_house_b", "bld_house_c", "bld_shop"]
	for z in fill_zones:
		if (z[0] as Rect2).has_point(Vector2(c.x, c.z)):
			names = (z[1] as Array).duplicate()
			if z.size() > 2:
				small = z[2]
			break
	if small_only:
		names = small.duplicate()
	if names.is_empty():
		return
	names.shuffle()
	for off in offsets:
		var pos := c + Vector3(off.x, 0, off.y)
		var rot := _facing(pos)
		for n in names:
			var box: Dictionary = AssetMeta.PROPS[n]["boxes"][0]
			var w: float = box.s[0]
			var d: float = box.s[2]
			if absf(rot) == 90.0:
				var tmp := w
				w = d
				d = tmp
			var r := Rect2(pos.x - w / 2 - 1.2, pos.z - d / 2 - 1.2, w + 2.4, d + 2.4)
			if pos.x - w / 2 < bounds.position.x - 6 or pos.x + w / 2 > bounds.end.x + 6 \
					or pos.z - d / 2 < bounds.position.y - 6 or pos.z + d / 2 > bounds.end.y + 6:
				continue
			if _overlaps_open(r):
				continue
			_footprints.append(Rect2(pos.x - w / 2, pos.z - d / 2, w, d))
			var node := place(n, pos, rot)
			buildings.append({"node": node, "pos": pos, "rot": rot, "size": Vector2(w, d), "h": float(box.s[1]),
				"name": n})
			_decorate_facade(n, pos, rot, Vector2(box.s[0], box.s[2]), float(box.s[1]))
			return


func _decorate_facade(n: String, pos: Vector3, rot: float, size: Vector2, height: float) -> void:
	var roll := rng.randf()
	if roll < 0.55:
		_sheets.append([true, rng.randi_range(0, 3), n, pos, rot, size, rng.randf_range(-size.x * 0.3, size.x * 0.3)])
	elif roll < 0.8:
		_sheets.append([false, rng.randi_range(0, 2), n, pos, rot, size, rng.randf_range(-size.x * 0.25, size.x * 0.25)])
	if height > 11.0 and rng.randf() < 0.6:
		_banner(pos + Basis(Vector3.UP, deg_to_rad(rot)) * Vector3(0, 0, size.y * 0.5 + 0.09) + Vector3(0, height - 5.5, 0), rot, false)


## Once all the houses stand, the Directorate's posters and the rebels' slogans go up on the bare stretches of their
## walls: between the windows of the front if there is room, or else on a side wall that faces open ground.
func _paper_the_walls() -> void:
	var r := RandomNumberGenerator.new()
	r.seed = 1789
	for e in _sheets:
		var sheet: bool = e[0]
		var pos: Vector3 = e[3]
		var basis := Basis(Vector3.UP, deg_to_rad(float(e[4])))
		var best: Array = []
		var most := 0.0
		for sp in _front_spots(e[2], e[5]) + _wanted_spots(e[2]):
			var nrm: Vector3 = basis * (sp[1] as Vector3)
			var p: Vector3 = pos + basis * (sp[0] as Vector3)
			var room: float = sp[2]
			if room < 0.85 or not _open_ground(p + nrm * 3.0) or not _wall_free(p, 1.4):
				continue
			var front := absf((sp[1] as Vector3).z) > 0.5
			var score := (10.0 - absf((sp[0] as Vector3).x - float(e[6])) * 0.5 if front else 4.0 + r.randf()) if sheet \
					else minf(room, 2.5) * 3.0 + r.randf() * 1.5
			if score > most:
				most = score
				best = [p, nrm, room]
		if best.is_empty():
			continue
		if sheet:
			var w := minf(1.38, float(best[2]) * 0.93)
			_poster(int(e[1]), best[0], best[1], w, r.randf_range(-0.03, 0.03))
		else:
			paint(slogans[r.randi() % slogans.size()], best[0], best[1], minf(2.5, float(best[2])), String(e[2]) in BRICK)
	_sheets.clear()


const BRICK := ["bld_house_a", "bld_house_c", "bld_block_c"]   # houses with brick at street level: whitewash shows better there

func _wall_free(p: Vector3, d: float) -> bool:
	for q in _walls_used:
		if q.distance_squared_to(p) < d * d:
			return false
	return true


## A poster of the Directorate, `width` metres wide, on the wall above `p` (its foot).
func _poster(i: int, p: Vector3, nrm: Vector3, width: float, tilt := 0.0) -> void:
	var s := Sprite3D.new()
	s.texture = tex("poster_%d" % i)
	s.pixel_size = width / 768.0
	s.shaded = true
	s.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	s.position = p + nrm * 0.05 + Vector3(0, 1.15 + width * 0.6667, 0)
	s.rotation = Vector3(0, atan2(nrm.x, nrm.z), tilt)
	props_root.add_child(s)
	posters.append(s)
	_walls_used.append(p)


## A slogan of the rebels, painted on the wall above `p` (its foot), `width` metres wide.
func paint(i: int, p: Vector3, nrm: Vector3, width: float, white := false, up := -1.0) -> void:
	var d := Decal.new()
	d.texture_albedo = tex("graffiti_%d" % i)
	d.size = Vector3(width, 0.6, width)
	d.basis = Basis(Vector3.UP.cross(nrm), nrm, Vector3.DOWN)
	d.position = p + Vector3(0, up if up > 0.0 else 0.95 + width * 0.5, 0)
	d.modulate = Color(0.87, 0.85, 0.79) if white else Color(0.66, 0.07, 0.07)
	d.albedo_mix = 0.94
	d.normal_fade = 0.35
	d.upper_fade = 0.05
	d.lower_fade = 0.05
	d.cull_mask = 1              # walls, not the window panes (place() puts those on a layer of their own) or the people
	d.distance_fade_enabled = true
	d.distance_fade_begin = 60.0
	d.distance_fade_length = 20.0
	props_root.add_child(d)
	_walls_used.append(p)


## Bare stretches of the ground floor's front on a building model: [point on the wall (local), outward normal, width].
func _front_spots(n: String, size: Vector2) -> Array:
	var w := size.x - 0.3        # the model's own footprint (its collision box is 0.15 larger all round)
	var length := w
	var face := (size.y - 0.3) * 0.5
	var taken: Array = []
	if n.begins_with("bld_block"):       # the entrance with its lamps, shops either side, all 0.15 proud of the wall
		length = w + 0.3
		face += 0.15
		taken.append([length * 0.5 - 1.6, length * 0.5 + 1.6])
		var bays := maxi(1, int(length / 3.0))
		for b in bays:
			var bx := (b + 0.5) * length / bays
			if absf(bx - length * 0.5) >= 1.9:
				var half := minf(2.3, length / bays - 0.6) * 0.5 + 0.12
				taken.append([bx - half, bx + half])
	elif n.begins_with("bld_house"):     # the front door, a window in every other column, the drainpipe
		taken.append([length * 0.5 - 1.05, length * 0.5 + 1.05])
		var cols := maxi(1, int(w / 2.4))
		for c in cols:
			var cx := (c + 0.5) * w / cols
			if absf(cx - w * 0.5) >= 1.2:
				taken.append([cx - 0.64, cx + 0.64])
		taken.append([w - 0.5, w])
	else:
		return []
	var out: Array = []
	for t in _free_stretches(taken, length, 0.85, 0.1):
		out.append([Vector3(t[0] - length * 0.5, 0, face), Vector3(0, 0, 1), t[1]])
	return out


func _banner(pos: Vector3, rot: float, rebel: bool) -> void:
	var s := Sprite3D.new()
	s.texture = tex("banner_rebel" if rebel else "banner_regime")
	s.pixel_size = 0.0085
	s.shaded = true
	s.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	s.position = pos
	s.rotation.y = deg_to_rad(rot)
	props_root.add_child(s)
	if not rebel:
		regime_banners.append(s)


func _street_props() -> void:
	# lamps along the avenue
	var z := -44.0
	var i := 0
	while z < 107.0:
		for side in [-1.0, 1.0]:
			if z > -6.0 and z < 28.0:
				continue
			if z > 30.0 and z < 50.0:
				continue
			if z > 76.0 and z < 108.0 and side < 0.0:
				continue   # Bridge Square: only the east side
			place("lamp", Vector3(side * 9.2, 0, z), -90.0 * side)
			if i % 2 == 0 and side > 0:
				var l := OmniLight3D.new()
				l.light_color = Color(1.0, 0.75, 0.45)
				l.light_energy = 1.6
				l.omni_range = 10.0
				l.position = Vector3(side * 8.3, 4.9, z)
				add_child(l)
				lamp_lights.append(l)
		z += 16.0
		i += 1
	# lamps along both quays
	var x := -168.0
	i = 0
	while x < 170.0:
		if not BRIDGES.any(func(br): return absf((br as Rect2).get_center().x - x) < 12.0):
			add_lamp(Vector3(x, 0, 118.6), 0.0, i % 3 == 0)
			add_lamp(Vector3(x + 12.0, 0, 139.4), 180.0, i % 3 == 1)
		x += 24.0
		i += 1
	# wrecks, rubble and roadblocks give the streets some cover
	var clutter := [
		["car_wreck", Vector3(-5, 0, 62), 15.0], ["rubble", Vector3(5, 0, 55), 0.0],
		["barricade", Vector3(-3, 0, 70), 0.0], ["hedgehog", Vector3(6, 0, 66), 30.0],
		["car_wreck", Vector3(-30, 0, 44), 95.0], ["rubble", Vector3(32, 0, 36), 60.0],
		["apc", Vector3(-62, 0, 34), 80.0], ["car_wreck", Vector3(28, 0, -22), 100.0],
		["rubble", Vector3(-28, 0, -28), 10.0], ["barricade", Vector3(-3, 0, -40), 0.0],
		["barricade", Vector3(4, 0, -36), 0.0], ["hedgehog", Vector3(-6, 0, -44), 10.0],
		["car_wreck", Vector3(-49, 0, 8), 5.0], ["rubble", Vector3(49, 0, 14), 40.0],
		["crate", Vector3(-48, 0, -8), 15.0], ["crate", Vector3(50, 0, 22), 40.0],
		["car_wreck", Vector3(-104, 0, 34), 80.0], ["car_wreck", Vector3(106, 0, -20), 100.0],
		["rubble", Vector3(-112, 0, -30), 0.0], ["rubble", Vector3(110, 0, 44), 0.0],
		["car_wreck", Vector3(-150, 0, 40), 85.0], ["rubble", Vector3(160, 0, -22), 30.0],
		["car_wreck", Vector3(-70, 0, 112), 95.0], ["rubble", Vector3(80, 0, 114), 0.0],
		["car_wreck", Vector3(-110, 0, 142), 85.0], ["crate", Vector3(60, 0, 143), 20.0],
		["tram", Vector3(-40, 0, 114), 0.0], ["bench", Vector3(40, 0, 117), 180.0],
		["bench", Vector3(-100, 0, 117), 180.0], ["car_wreck", Vector3(-150, 0, -25), 90.0],
	]
	for c in clutter:
		place(c[0], c[1], c[2])
	# the Directorate's posts at the north ends of the bridges: sandbags and hedgehogs, a gap to pass
	for br in BRIDGES:
		var bx := (br as Rect2).get_center().x
		var w := (br as Rect2).size.x
		place("sandbags", Vector3(bx - w * 0.3, 0, 115.0), 180.0)
		place("sandbags", Vector3(bx + w * 0.3, 0, 115.0), 180.0)
		place("hedgehog", Vector3(bx - w * 0.5 - 2.0, 0, 112.0), 20.0)
		place("hedgehog", Vector3(bx + w * 0.5 + 2.0, 0, 112.0), 60.0)
	barrel_spots.append(Vector3(-24, 0, 37))
	barrel_spots.append(Vector3(24, 0, -29))
	barrel_spots.append(Vector3(-3, 0, 48))
	barrel_spots.append(Vector3(14, 0, 113))


# --- events ------------------------------------------------------------------------------------------------------

func open_gate() -> void:
	gate_open = true
	for d in gate_doors:
		var t := d.create_tween()
		if d.has_meta("swing"):   # hinged doors swing open
			t.tween_property(d, "rotation:y", float(d.get_meta("swing")), 2.5).set_trans(Tween.TRANS_SINE)
		else:
			t.tween_property(d, "position:y", -8.3, 3.0).set_trans(Tween.TRANS_SINE)
	if gate_body:
		gate_body.queue_free()
		gate_body = null
	for c in _gate_cells:
		astar.set_point_solid(c, false)
	Fx.dust(gate_pos + Vector3(0, 0, 2), 3.0)
	Sfx.event("gate_open", gate_pos + Vector3(0, 3, 0))


## The Directorate retakes the gate machinery: the doors slam shut again.
func close_gate() -> void:
	gate_open = false
	for d in gate_doors:
		var t := d.create_tween()
		if d.has_meta("swing"):
			t.tween_property(d, "rotation:y", float(d.get_meta("rot0", 0.0)), 1.6).set_trans(Tween.TRANS_QUAD)
		else:
			t.tween_property(d, "position:y", float(d.get_meta("y0", 0.0)), 2.0).set_trans(Tween.TRANS_QUAD) \
					.set_ease(Tween.EASE_IN)
	# anything standing in the gateway is pushed out to the south
	for u in Game.units:
		if is_instance_valid(u) and absf(u.global_position.x - gate_pos.x) < 6.0 \
				and absf(u.global_position.z - gate_pos.z) < 2.0:
			u.global_position.z = gate_pos.z + 2.5
	if gate_body == null:
		gate_body = StaticBody3D.new()
		gate_body.collision_layer = 1
		add_child(gate_body)
		_gate_cells = add_box(gate_pos, 0.0, Vector3(0, 4, 0), Vector3(10.4, 8, 1.2), gate_body)
	Fx.dust(gate_pos + Vector3(0, 0, 2), 3.0)
	Sfx.later(1.45, "gate_slam", gate_pos + Vector3(0, 3, 0))   # as the doors meet
	Game.shake(0.4)


func topple_statue() -> void:
	if statue_pivot == null:
		return
	var t := statue_pivot.create_tween()
	t.tween_property(statue_pivot, "rotation:x", deg_to_rad(12), 1.2).set_trans(Tween.TRANS_SINE)
	t.tween_property(statue_pivot, "rotation:x", deg_to_rad(84), 1.3).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	t.tween_callback(func():
		Fx.dust(STATUE_POS + Vector3(0, 0, 9), 4.0)
		Fx.shockwave(STATUE_POS + Vector3(0, 0, 9), 10.0, Color(0.9, 0.8, 0.6), 0.8)
		Sfx.play("explosion", STATUE_POS, 4.0, 0.6)
		Sfx.later(0.2, "debris", STATUE_POS + Vector3(0, 0, 9), 3.0)
		Game.shake(1.0))
	Sfx.play("clang", STATUE_POS, 2.0, 0.5, 0.0)


func liberate_banners() -> void:
	for s in regime_banners:
		if is_instance_valid(s):
			s.texture = tex("banner_rebel")


# --- loudspeakers -------------------------------------------------------------------------------------------------

func _loudspeakers() -> void:
	var spots: Array = []
	for b in BASES:
		var p: Vector3 = b.pos
		var sx := -1.0 if p.x < 0 else 1.0
		spots.append([p + Vector3(-sx * 14, 0, -15), 90.0 * sx])
	spots.append_array([[Vector3(-24, 0, 26), 135.0], [Vector3(24, 0, -4), -45.0], [Vector3(8.8, 0, 60), -90.0],
		[Vector3(-8.8, 0, -20), 90.0], [Vector3(-20, 0, -62), 180.0], [Vector3(20, 0, -62), 180.0],
		[Vector3(-141.6, 0, 30), -90.0], [Vector3(141.6, 0, 60), 90.0], [Vector3(-60, 0, 108.6), 0.0],
		[Vector3(60, 0, 108.6), 0.0], [Vector3(-132, 0, -40), 90.0], [Vector3(114, 0, -50), 0.0]])
	for sp in spots:
		var n := place("loudspeaker", sp[0], sp[1])
		speakers.append({"node": n, "pos": sp[0], "active": true, "ministry": (sp[0] as Vector3).z < GATE_POS.z})


## Silences the loudspeakers within radius r (spark + static); ministry=true includes the Ministry's own.
func silence_speakers(center: Vector3, r: float, ministry := false) -> void:
	for sp in speakers:
		if not sp.active or (sp.ministry and not ministry):
			continue
		if (sp.pos as Vector3).distance_to(center) > r:
			continue
		sp.active = false
		var top: Vector3 = sp.pos + Vector3(0, 6.0, 0)
		Fx.hit_spark(top, Color(1.0, 0.8, 0.4), true)
		Sfx.play("radio_off", top, 2.0, 0.7, 0.05, 0.0)


func active_speakers_near(p: Vector3, r: float) -> Array:
	var out: Array = []
	for sp in speakers:
		if sp.active and (sp.pos as Vector3).distance_to(p) < r:
			out.append(sp)
	out.sort_custom(func(a, b): return (a.pos as Vector3).distance_to(p) < (b.pos as Vector3).distance_to(p))
	return out


# --- liberated districts -------------------------------------------------------------------------------------------

func _lit_material(i: int) -> Material:
	if _lit_mats.is_empty():
		if Settings.quality > 0 and SurfaceShading.ready():
			_lit_mats.append(SurfaceShading.lit_material(1.35))   # every window its own room
			return _lit_mats[0]
		for c in [Color(1.0, 0.77, 0.43), Color(1.0, 0.68, 0.35), Color(1.0, 0.86, 0.6)]:
			var m := StandardMaterial3D.new()
			m.albedo_color = c
			m.emission_enabled = true
			m.emission = c
			m.emission_energy_multiplier = 3.0
			m.roughness = 0.6
			_lit_mats.append(m)
	return _lit_mats[i % _lit_mats.size()]


func _set_windows(b: Dictionary, on: bool) -> void:
	var node: Node3D = b.node
	if not is_instance_valid(node):
		return
	var w := node.find_child("win_a", true, false) as MeshInstance3D
	if w:
		w.material_override = _lit_material(int(absf(b.pos.x * 7.0 + b.pos.z * 3.0))) if on else null
	b["lit"] = on


## The people come out: windows light up, regime banners come down and the red banner goes up,
## propaganda posters are torn down and the area's loudspeakers fall silent.
func liberate_area(center: Vector3, r: float) -> void:
	var flat := Vector3(center.x, 0, center.z)
	for b in buildings:
		var d := (b.pos as Vector3).distance_to(flat)
		if d < r and not b.get("lit", false):
			get_tree().create_timer(0.6 + d / r * 3.5 + randf() * 1.2, false).timeout.connect(_set_windows.bind(b, true))
	for s in regime_banners.duplicate():
		if is_instance_valid(s) and Vector3(s.position.x, 0, s.position.z).distance_to(flat) < r:
			_swap_banner(s, true, randf() * 2.5)
	for s in posters.duplicate():
		if is_instance_valid(s) and Vector3(s.position.x, 0, s.position.z).distance_to(flat) < r:
			posters.erase(s)
			_tear_poster(s, 0.4 + randf() * 3.0)
	silence_speakers(flat, r + 6.0)
	area_liberated.emit(flat)


## The Directorate retakes an area: the lights go out again and its banners return.
func occupy_area(center: Vector3, r: float) -> void:
	var flat := Vector3(center.x, 0, center.z)
	for b in buildings:
		if (b.pos as Vector3).distance_to(flat) < r and b.get("lit", false):
			_set_windows(b, false)
	for s in props_root.get_children():
		if s is Sprite3D and s.has_meta("liberated") and Vector3(s.position.x, 0, s.position.z).distance_to(flat) < r:
			_swap_banner(s, false, randf() * 1.5)


func _swap_banner(s: Sprite3D, rebel: bool, delay: float) -> void:
	if rebel:
		regime_banners.erase(s)
		s.set_meta("liberated", true)
	else:
		s.remove_meta("liberated")
		regime_banners.append(s)
	var home := s.position
	var h := s.texture.get_height() * s.pixel_size if s.texture else 6.0
	var t := s.create_tween()
	t.tween_interval(delay)
	t.tween_callback(func(): Sfx.event("banner_fall", s.global_position))
	# the old banner drops away ...
	t.tween_property(s, "position:y", home.y - h * 0.6, 0.5).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	t.parallel().tween_property(s, "modulate:a", 0.0, 0.5)
	t.parallel().tween_property(s, "rotation:z", randf_range(-0.4, 0.4), 0.5)
	t.tween_callback(func():
		s.texture = tex("banner_rebel" if rebel else "banner_regime")
		s.rotation.z = 0.0
		s.scale = Vector3(1, 0.02, 1)
		s.position = home + Vector3(0, h * 0.5, 0)
		s.modulate.a = 1.0)
	# ... and the new one unrolls from the top
	t.tween_property(s, "scale:y", 1.0, 0.7).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.parallel().tween_property(s, "position:y", home.y, 0.7).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


func _tear_poster(s: Sprite3D, delay: float) -> void:
	var t := s.create_tween()
	t.tween_interval(delay)
	t.tween_callback(func(): Sfx.event("paper_rip", s.global_position))
	t.tween_property(s, "rotation:z", randf_range(-0.5, 0.5), 0.25).set_trans(Tween.TRANS_BACK)
	t.tween_property(s, "position:y", 0.15, 0.9).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	t.parallel().tween_property(s, "rotation:x", -PI * 0.45, 0.9)
	t.tween_property(s, "modulate:a", 0.0, 1.5).set_delay(2.0)
	t.tween_callback(s.queue_free)


## Wanted posters of the hero, pasted at eye level on bare stretches of wall: between the garage doors on
## the sides of the apartment blocks, between the windows on the sides of the town houses and the shop (the
## generator's facade layouts, see tools/gen_props.py), and only where the wall faces open ground. Picked
## with their own random numbers, so the city's layout stays the same. Torn down with the propaganda when
## their district is freed.
func add_wanted_posters(share := 0.4) -> void:
	var r := RandomNumberGenerator.new()
	r.seed = 4242
	for b in buildings:
		var spots := _wanted_spots(String(b.name))
		if spots.is_empty() or r.randf() > share:
			continue
		var basis := Basis(Vector3.UP, deg_to_rad(float(b.rot)))
		var first := r.randi() % spots.size()
		for i in spots.size():
			var sp: Array = spots[(first + i) % spots.size()]
			var nrm: Vector3 = basis * (sp[1] as Vector3)
			var p: Vector3 = (b.pos as Vector3) + basis * (sp[0] as Vector3)
			if not _open_ground(p + nrm * 3.0) or not _wall_free(p, 1.6):
				continue
			var w := WantedPoster.sprite(self)
			w.pixel_size = WANTED_PIXEL
			w.position = p + nrm * 0.04 + Vector3(0, WANTED_Y, 0)
			w.rotation = Vector3(0, atan2(nrm.x, nrm.z), r.randf_range(-0.035, 0.035))
			props_root.add_child(w)
			posters.append(w)
			break


## Bare stretches of the side walls at street level on a building model: [point on the wall (local), outward normal, width].
func _wanted_spots(n: String) -> Array:
	if not AssetMeta.PROPS.has(n):
		return []
	var box: Array = AssetMeta.PROPS[n]["boxes"][0]["s"]
	var w: float = box[0] - 0.3   # the model's own footprint (its collision box is 0.15 larger all round)
	var d: float = box[2] - 0.3
	var out: Array = []
	for side in [1.0, -1.0]:      # the right (+x) and the left (-x) side wall
		var taken: Array = []     # [from, to] along the wall, from its front corner
		var length := d
		var face := w / 2.0
		if n.begins_with("bld_block"):
			# rusticated ground floor 0.15 proud of the wall; a garage door (2.9 m with its lintel) per 5.5 m
			length = d + 0.3
			face += 0.15
			var m := maxi(1, int(length / 5.5))
			for k in m:
				var gx := (k + 0.5) * length / m
				taken.append([gx - 1.45, gx + 1.45])
		elif n.begins_with("bld_house"):
			# a window (1.24 m with its surround) in each column; a utility box on the right side
			var cols := maxi(1, int(d / 2.4))
			for c in cols:
				var cx := (c + 0.5) * d / cols
				taken.append([cx - 0.62, cx + 0.62])
			if side > 0.0:
				taken.append([d * 0.3 - 0.25, d * 0.3 + 0.25])
		elif n == "bld_shop":
			var cols := maxi(1, int(d / 3.2))
			for c in cols:
				var cx := (c + 0.5) * d / cols
				taken.append([cx - 0.55, cx + 0.55])
			if side > 0.0:
				taken.append([d * 0.7 - 0.25, d * 0.7 + 0.25])
		else:
			return []
		for t in _free_stretches(taken, length):
			# the right wall runs from the front corner backwards, the left one from the back corner forwards
			var z: float = length / 2.0 - t[0] if side > 0.0 else -length / 2.0 + t[0]
			out.append([Vector3(side * face, 0, z), Vector3(side, 0, 0), t[1]])
	return out


## The stretches of a wall of this length that are free and wide enough: [middle, width]. `corner`: how far to keep off the corners.
static func _free_stretches(taken: Array, length: float, room := WANTED_ROOM, corner := 0.3) -> Array:
	taken.sort_custom(func(a, b): return a[0] < b[0])
	var out: Array = []
	var at := corner
	for iv in taken + [[length - corner, length]]:
		if float(iv[0]) - at >= room:
			out.append([(at + float(iv[0])) * 0.5, float(iv[0]) - at])
		at = maxf(at, float(iv[1]))
	return out


## Open ground: inside the map and not inside a building.
func _open_ground(p: Vector3) -> bool:
	if not bounds.has_point(Vector2(p.x, p.z)):
		return false
	for f in _footprints:
		if (f as Rect2).grow(0.5).has_point(Vector2(p.x, p.z)):
			return false
	return true


## Victory: every banner and flag in the city turns red.
func liberate_everything() -> void:
	for s in regime_banners.duplicate():
		if is_instance_valid(s):
			_swap_banner(s, true, randf() * 2.0)
	for f in ministry_flags:
		if is_instance_valid(f):
			var p := f.position
			var rot := f.rotation.y
			f.queue_free()
			place("flag_rebel", p, rad_to_deg(rot), false)
	ministry_flags.clear()
	for b in buildings:
		if not b.get("lit", false) and randf() < 0.8:
			get_tree().create_timer(randf() * 4.0, false).timeout.connect(_set_windows.bind(b, true))
	silence_speakers(Vector3.ZERO, 999.0, true)


func _play_flag(n: Node3D) -> void:
	var ap := n.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if ap and ap.get_animation_list().size() > 0:
		var an: String = "wave" if ap.has_animation("wave") else ap.get_animation_list()[0]
		ap.get_animation(an).loop_mode = Animation.LOOP_LINEAR
		ap.play(an)
		ap.seek(randf() * ap.get_animation(an).length, true)
