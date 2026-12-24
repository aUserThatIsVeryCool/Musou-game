extends BattleBase
## Stage 4: The Harbour.

const POINTS := [
	{"id": "market", "name": "Fish Market", "pos": HarbourLevel.MARKET, "commander": "Bosun Krell", "kind": "camp"},
	{"id": "customs", "name": "Customs House", "pos": HarbourLevel.CUSTOMS, "commander": "Major Lachner", "kind": "checkpoint"},
	{"id": "granary", "name": "Granary", "pos": HarbourLevel.GRANARY, "commander": "Quartermaster Ahlers", "kind": "barracks"},
	{"id": "yard", "name": "Shipyard", "pos": HarbourLevel.YARD, "commander": "Yardmaster Strom", "kind": "camp"},
	{"id": "pier", "name": "Coal Pier", "pos": HarbourLevel.PIER, "commander": "Captain Norr", "kind": "checkpoint"},
	{"id": "cranes", "name": "Crane Quay", "pos": HarbourLevel.CRANES, "commander": "Lieutenant Iversen", "kind": "barracks"},
]


func stage_key() -> String:
	return "harbour"


func _make_level() -> Level:
	return HarbourLevel.new()


func _start_time() -> float:
	return 0.0


## Noon: a high, clear sun from the west-north-west, white clouds, blue shade.
func _day_keys() -> Array:
	var a := [0.0, -37.0, -104.0, Color(1.0, 0.95, 0.86), 1.95, Color(0.2, 0.42, 0.78), Color(0.66, 0.8, 0.93), Color(0.5, 0.56, 0.6),
		Color(0.16, 0.18, 0.2), 0.8, Color(0.62, 0.74, 0.84), 0.0012, 0.0, 0.92, 20.0, 1.0, Color(0.68, 0.8, 1.0), 0.62]
	var b := a.duplicate()
	b[0] = 1.0
	b[1] = -31.0
	b[2] = -116.0
	return [a, b]


func _mood() -> Dictionary:
	return {"skies": [[0.0, "noon"], [1.0, "noon"]], "shadows": Color(0.96, 1.0, 1.05), "highlights": Color(1.04, 1.01, 0.96), "saturation": 1.08, "contrast": 1.05}


func _setup_stage() -> void:
	day.target = 0.0
	for b in POINTS:
		var o := Outpost.new().setup(b, units_root)
		add_child(o)
		outposts.append(o)


func _set_objective() -> void:
	Game.objective_changed.emit("Free the docks")
