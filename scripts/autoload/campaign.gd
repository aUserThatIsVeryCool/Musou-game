extends Node
## The campaign: four stages played in order, which stages are unlocked and the best results per
## stage and fighter (saved to user://progress.cfg).

const PATH := "user://progress.cfg"
const RANK_POINTS := {"S": 4, "A": 3, "B": 2, "C": 1}

const STAGES := [
	{"id": "foundry", "scene": "res://scenes/stage_foundry.tscn", "chapter": "STAGE 1", "title": "THE FOUNDRY",
		"place": "Ironworks District  -  morning", "boss": "Overseer Brask", "par_time": 780.0, "ko_target": 380,
		"briefing": "The morning before the uprising. The Directorate has put the ironworks under military guard and drives the workers through forced shifts under Overseer Brask.\n\nLiberate the three workshops, stop the sappers before they blow up the blast furnace, and the workers of Kaldor will forge the weapons of the revolution."},
	{"id": "prison", "scene": "res://scenes/stage_prison.tscn", "chapter": "STAGE 2", "title": "BLACKWATER PRISON",
		"place": "Blackwater  -  night", "boss": "Warden Ilse Marr", "par_time": 780.0, "ko_target": 320,
		"briefing": "Ilya Sorn, the voice of the underground, is held in Blackwater Prison with hundreds of political prisoners.\n\nKnock out the searchlight towers, break into the compound, smash open the cell blocks and get Ilya out - before Warden Marr and her dogs find you."},
	{"id": "radio", "scene": "res://scenes/stage_radio.tscn", "chapter": "STAGE 3", "title": "RADIO KALDOR",
		"place": "Boulevard of Unity  -  dusk", "boss": "Colonel Anton Kreutz", "par_time": 840.0, "ko_target": 400,
		"briefing": "The whole city must hear the call to rise. Fight down the Boulevard of Unity, take the two relay stations and hold the transmitter hall while Dana puts Ilya's broadcast on the air.\n\nColonel Kreutz, the Iron Guard's champion duelist, guards the station himself."},
	{"id": "kaldor", "scene": "res://scenes/battle.tscn", "chapter": "STAGE 4", "title": "THE BATTLE OF KALDOR",
		"place": "Kaldor  -  dusk to dawn", "boss": "Grand Marshal Vorn", "par_time": 1200.0, "ko_target": 650,
		"briefing": "The whole city heard the broadcast. Tonight Kaldor rises.\n\nBreak the four Directorate outposts, open the Ministry gate and bring down Grand Marshal Vorn. One fighter. One city. A thousand soldiers of the regime."},
]

var open_select := false   # the main menu opens on the stage select (after "Stage Select" on the results)
var current := 0          # index of the stage being played
var unlocked := 1         # stages 0 .. unlocked-1 can be played
var records: Dictionary = {}   # "stage_id:fighter" -> {rank, score, time, ko, combo}


func _ready() -> void:
	load_progress()


func stage() -> Dictionary:
	return STAGES[clampi(current, 0, STAGES.size() - 1)]


func stage_id() -> String:
	return String(stage().id)


func index_of(id: String) -> int:
	for i in STAGES.size():
		if STAGES[i].id == id:
			return i
	return -1


func has_next() -> bool:
	return current + 1 < STAGES.size()


func is_unlocked(i: int) -> bool:
	return i < unlocked


func record(id: String, fighter: String) -> Dictionary:
	return records.get("%s:%s" % [id, fighter], {})


## Best rank of a stage over all fighters ("" if never cleared).
func best_rank(id: String) -> String:
	var best := ""
	for k in records:
		if String(k).begins_with(id + ":"):
			var r := String(records[k].get("rank", ""))
			if best == "" or RANK_POINTS.get(r, 0) > RANK_POINTS.get(best, 0):
				best = r
	return best


## A stage was won: unlocks the next one and keeps the best result. Returns the flags
## {"new_best": bool, "unlocked": String (title of a newly unlocked stage or "")}.
func complete(result: Dictionary) -> Dictionary:
	var out := {"new_best": false, "unlocked": ""}
	var id := stage_id()
	var key := "%s:%s" % [id, Game.character]
	var old: Dictionary = records.get(key, {})
	if old.is_empty() or float(result.score) > float(old.get("score", -1.0)):
		out.new_best = not old.is_empty()
		var rec := {"rank": result.rank, "score": result.score, "time": result.time, "ko": result.ko,
			"combo": result.combo}
		if not old.is_empty():  # keep the fastest time and the most KOs of all runs
			rec.time = minf(float(old.get("time", 1e9)), float(result.time))
			rec.ko = maxi(int(old.get("ko", 0)), int(result.ko))
		records[key] = rec
	else:
		old["time"] = minf(float(old.get("time", 1e9)), float(result.time))
		old["ko"] = maxi(int(old.get("ko", 0)), int(result.ko))
		records[key] = old
	if current + 1 < STAGES.size() and unlocked < current + 2:
		unlocked = current + 2
		out.unlocked = String(STAGES[current + 1].title)
	save_progress()
	return out


func start_stage(i: int) -> void:
	current = clampi(i, 0, STAGES.size() - 1)
	Engine.time_scale = 1.0
	get_tree().paused = false
	get_tree().change_scene_to_file(String(stage().scene))


func load_progress() -> void:
	var cf := ConfigFile.new()
	if cf.load(PATH) != OK:
		return
	unlocked = clampi(int(cf.get_value("campaign", "unlocked", 1)), 1, STAGES.size())
	current = clampi(int(cf.get_value("campaign", "current", 0)), 0, STAGES.size() - 1)
	records = cf.get_value("campaign", "records", {})


func save_progress() -> void:
	var cf := ConfigFile.new()
	cf.set_value("campaign", "unlocked", unlocked)
	cf.set_value("campaign", "current", current)
	cf.set_value("campaign", "records", records)
	cf.save(PATH)
