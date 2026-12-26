extends Node
## The campaign: six stages played in order, which stages are unlocked, the best results per
## stage and fighter, each fighter's experience, and the deeds that win further fighters over
## (Fighters.LOCKS). Saved to user://progress.cfg.

signal fighter_unlocked(id: String)

const PATH := "user://progress.cfg"
const RANK_POINTS := {"S": 4, "A": 3, "B": 2, "C": 1}

const STAGES := [
	{"id": "foundry", "scene": "res://scenes/stage_foundry.tscn", "chapter": "STAGE 1", "title": "THE FOUNDRY",
		"place": "Ironworks District  -  morning", "boss": "Overseer Brask", "par_time": 1200.0, "ko_target": 700,
		"short": "Free the six workshops and stop the sappers before they blow up the blast furnace.",
		"briefing": "The morning before the uprising. The Directorate has put the ironworks under military guard and drives the workers through forced shifts under Overseer Brask.\n\nLiberate the six workshops - from the coke ovens to the ore yard and the workers' quarter - stop the sappers before they blow up the blast furnace, and the workers of Kaldor will forge the weapons of the revolution."},
	{"id": "prison", "scene": "res://scenes/stage_prison.tscn", "chapter": "STAGE 2", "title": "BLACKWATER PRISON",
		"place": "Blackwater  -  night", "boss": "Warden Ilse Marr", "par_time": 1080.0, "ko_target": 500,
		"short": "Knock out the searchlights, open the cells and lead the prisoners out along the quarry road.",
		"briefing": "Ilya Sorn, the voice of the underground, is held in Blackwater Prison with hundreds of political prisoners.\n\nKnock out the searchlight towers, break into the compound, smash open the cell blocks and get Ilya out. Then lead the prisoners through the work gate and down the quarry road, where Warden Marr waits at the quarry halt."},
	{"id": "radio", "scene": "res://scenes/stage_radio.tscn", "chapter": "STAGE 3", "title": "RADIO KALDOR",
		"place": "Boulevard of Unity  -  dusk", "boss": "Colonel Anton Kreutz", "par_time": 1200.0, "ko_target": 650,
		"short": "Take the relay stations, then hold the transmitter hall while the call to rise goes out.",
		"briefing": "The whole city must hear the call to rise. Fight down the Boulevard of Unity, take the two relay stations and the Arcades, the Press House and the Tram Depot that guard them, then hold the transmitter hall while Dana puts Ilya's broadcast on the air.\n\nColonel Kreutz, the Iron Guard's champion duelist, guards the station himself."},
	{"id": "harbour", "scene": "res://scenes/stage_harbour.tscn", "chapter": "STAGE 4", "title": "THE HARBOUR",
		"place": "Docks of Kaldor  -  noon", "boss": "Commodore Jorund Skarn", "par_time": 1320.0, "ko_target": 800,
		"short": "Free the docks, take the coastal battery and sink the cruiser that brings Vorn's reserves.",
		"briefing": "Tonight the city will rise. But Grand Marshal Vorn has called in his reserves: an army on barges, and the cruiser Obedience to put it ashore. Whoever holds the docks tonight holds Kaldor.\n\nTake the six strongpoints along the quays, shut the berths to the landing barges and cross the drawbridge to Battery Point. Then turn the Directorate's own coastal gun on its cruiser - and on Commodore Skarn, who has never lost a ship."},
	{"id": "dam", "scene": "res://scenes/stage_dam.tscn", "chapter": "STAGE 5", "title": "THE KESSEL DAM",
		"place": "Kessel Valley  -  winter afternoon", "boss": "Chief Engineer Viktor Strahl", "par_time": 1320.0, "ko_target": 850,
		"short": "Fight up both banks of the gorge, take the crest of the dam and turn off the Marshal's lights.",
		"briefing": "The harbour is shut, and Grand Marshal Vorn has given his last order: Nightfall. If Kaldor rises, the Kessel Dam is to be blown up, and the city drowned with everybody in it.\n\nFree the strongpoints on both banks of the gorge, storm the crest and stop the charges before they reach the shafts. Then turn off the turbines: without them the searchlights, the loudspeakers and the gates of Kaldor are dead. Chief Engineer Strahl built this dam. He will not hand it over."},
	{"id": "kaldor", "scene": "res://scenes/battle.tscn", "chapter": "STAGE 6", "title": "THE BATTLE OF KALDOR",
		"place": "Kaldor  -  dusk to dawn", "boss": "Grand Marshal Vorn", "par_time": 1500.0, "ko_target": 1000,
		"short": "Cross the river, break the outposts, open the Ministry gate and bring down the Grand Marshal.",
		"briefing": "The whole city heard the broadcast, the harbour is shut and the turbines of the Kessel Dam stand still: no help is coming for the Grand Marshal, and the only lamps left burning hang on the generators of his Ministry. Tonight Kaldor rises.\n\nCross the river, break the Directorate outposts from the rail yard to the parade ground, open the Ministry gate and bring down Grand Marshal Vorn. One city. A thousand soldiers of the regime."},
]

## The stages there were when a save did not name them yet.
const FIRST_FOUR := ["foundry", "prison", "radio", "kaldor"]

## The training yard: not a campaign stage (no results, no experience), loaded the same way.
const TRAINING := {"id": "yard", "scene": "res://scenes/training_yard.tscn", "chapter": "PRACTICE",
	"title": "THE TRAINING YARD", "place": "Old brickworks  -  rebel hideout", "boss": "", "par_time": 0.0,
	"ko_target": 0,
	"briefing": "Behind the old brickworks the underground drills its fighters. Straw dummies to try every combo on, and captured uniforms to spar with: call up any soldier of the Directorate, let them fight back or not.\n\nNo experience is earned here, and nobody stays down for long."}

var training := false     # the training yard is being played (Campaign.stage() is TRAINING then)
var open_select := false   # the main menu opens on the stage select (after "Stage Select" on the results)
var current := 0          # index of the stage being played
var unlocked := 1         # stages 0 .. unlocked-1 can be played
var fresh: Array = []     # stages (ids) that came with an update, open already and not looked at yet
var records: Dictionary = {}   # "stage_id:fighter" -> {rank, score, time, ko, combo, and "aside", see _keep}
var xp: Dictionary = {}        # fighter -> total experience (see Progression)
## What has been done over all battles, by whoever was playing: blows stopped with the guard, soldiers knocked
## out (by anybody on our side, and with the player's own hands), snipers brought down.
var deeds := {"blocks": 0, "kos": 0, "own_kos": 0, "snipers": 0,
	"notches": 0}              # (the officers the Owl has brought down: her own count, it wins nobody over)
var won_over: Array = []       # the fighters who had to be earned and have been (they stay)
var unseen: Array = []         # ... and have not been looked at in the fighter select yet
var joined: Array = []         # who joined since this battle began (the results page tells it)
var _dirty := false


func _ready() -> void:
	load_progress()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST or what == NOTIFICATION_APPLICATION_PAUSED:
		if _dirty:
			save_progress()


# --- deeds: winning fighters over --------------------------------------------------------------------

## Counts something towards the fighters who have to be earned. The training yard doesn't count.
func deed(what: String, n := 1) -> void:
	if training or n <= 0:
		return
	deeds[what] = int(deeds.get(what, 0)) + n
	_dirty = true
	check_fighters()


## Whoever has been earned by now joins.
func check_fighters() -> void:
	for id in Fighters.LOCKS:
		if not won_over.has(id) and Fighters.progress(id) >= int(Fighters.LOCKS[id].need):
			won_over.append(id)
			unseen.append(id)
			joined.append(id)
			_dirty = true
			fighter_unlocked.emit(id)


## The player has had a look at a new fighter: no "NEW" on their card any more.
func seen(id: String) -> void:
	if unseen.has(id):
		unseen.erase(id)
		save_progress()


# --- experience -----------------------------------------------------------------------------------

func fighter_xp(fighter: String) -> int:
	return int(xp.get(fighter, 0))


func fighter_level(fighter: String) -> int:
	return Progression.level_for(fighter_xp(fighter))


## Adds experience to a fighter (kept in memory; written with the next save). Returns the new level.
func add_xp(fighter: String, amount: int) -> int:
	if amount <= 0:
		return fighter_level(fighter)
	xp[fighter] = mini(fighter_xp(fighter) + amount, Progression.xp_at(Progression.MAX_LEVEL))
	_dirty = true
	return fighter_level(fighter)


## Writes the save if experience was gained since the last save (leaving or restarting a stage).
func flush() -> void:
	if _dirty:
		save_progress()


## A fighter's bonus for clearing the current stage: {rank, first_clear, total}. `aside`: at the end somebody else was in the
## player's hands. Then it is only their share of the rank (Duo.LEARNS), and the bonus for a first clear waits until the
## player wins the stage with them.
func stage_bonus(rank: String, fighter: String, aside := false) -> Dictionary:
	var r := int(Progression.RANK_XP.get(rank, 0))
	var f := 0
	if aside:
		r = roundi(r * Duo.LEARNS)
	else:
		var rec := record(stage_id(), fighter)
		f = Progression.FIRST_CLEAR_XP if rec.is_empty() or rec.has("aside") else 0
	return {"rank": r, "first_clear": f, "total": r + f}


func stage() -> Dictionary:
	if training:
		return TRAINING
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


## The player has had a look at a stage that came with an update: no "NEW" on it any more.
func saw_stage(id: String) -> void:
	if fresh.has(id):
		fresh.erase(id)
		save_progress()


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
	var fought := Game.heroes()             # two of them, perhaps: it counts for both
	if fought.is_empty():
		out.new_best = _keep(Game.character, result, false)
	for h: Player in fought:
		if _keep(h.char_id, result, h.partner):
			out.new_best = true
	if current + 1 < STAGES.size() and unlocked < current + 2:
		unlocked = current + 2
		out.unlocked = String(STAGES[current + 1].title)
	check_fighters()
	save_progress()
	return out


## Writes down how a fighter has done on the current stage. True if they have never done better, and had been there before.
## `aside`: at the end somebody else was in the player's hands (as long as it has never been them: see stage_bonus).
func _keep(fighter: String, result: Dictionary, aside: bool) -> bool:
	var better := false
	var key := "%s:%s" % [stage_id(), fighter]
	var old: Dictionary = records.get(key, {})
	var first := old.is_empty()
	var only_aside := old.has("aside")
	if first or float(result.score) > float(old.get("score", -1.0)):
		better = not first
		var rec := {"rank": result.rank, "score": result.score, "time": result.time, "ko": result.ko,
			"combo": result.combo}
		if not first:           # keep the fastest time and the most KOs of all runs
			rec.time = minf(float(old.get("time", 1e9)), float(result.time))
			rec.ko = maxi(int(old.get("ko", 0)), int(result.ko))
		records[key] = rec
	else:
		old["time"] = minf(float(old.get("time", 1e9)), float(result.time))
		old["ko"] = maxi(int(old.get("ko", 0)), int(result.ko))
		records[key] = old
	if aside and (first or only_aside):
		records[key]["aside"] = true
	else:
		records[key].erase("aside")
	return better


## Starts stage i behind the loading card (Loader).
func start_stage(i: int) -> void:
	training = false
	current = clampi(i, 0, STAGES.size() - 1)
	Loader.start(current)


## Opens the training yard behind the loading card.
func start_training() -> void:
	training = true
	Loader.start_scene(TRAINING)


## The stage being played, again from the start (the training yard too).
func restart() -> void:
	if training:
		start_training()
	else:
		start_stage(current)


func load_progress() -> void:
	var cf := ConfigFile.new()
	if cf.load(PATH) != OK:
		return
	_find_place(cf.get_value("campaign", "stages", FIRST_FOUR), int(cf.get_value("campaign", "unlocked", 1)),
			int(cf.get_value("campaign", "current", 0)), cf.get_value("campaign", "fresh", []))
	records = cf.get_value("campaign", "records", {})
	xp = cf.get_value("fighters", "xp", {})
	if not cf.has_section_key("fighters", "xp"):
		_veteran_xp()
	won_over = cf.get_value("deeds", "won_over", [])
	unseen = cf.get_value("deeds", "unseen", [])
	for k in deeds:
		deeds[k] = int(cf.get_value("deeds", k, 0))
	if not cf.has_section("deeds"):
		# a save from before anybody had to be earned: at least the knock-outs of the recorded battles count
		for k in records:
			deeds.kos += int(records[k].get("ko", 0))
	if not cf.has_section_key("deeds", "own_kos"):
		deeds.own_kos = roundi(deeds.kos * 0.6)      # nobody kept count of whose they were: the larger part
	check_fighters()
	if Fighters.locked(Game.character):
		Game.character = "mara"


## A save counts stages in the order they had when it was written (`known`: their ids). Where the player is in today's
## order: the last stage reached stays open, and with it every stage that has been put in before it since then.
func _find_place(known: Array, open: int, at: int, new_ones: Array) -> void:
	var ids := STAGES.map(func(s): return s.id)
	unlocked = 1
	for i in mini(open, known.size()):
		unlocked = maxi(unlocked, ids.find(known[i]) + 1)
	current = clampi(ids.find(known[clampi(at, 0, known.size() - 1)]) if not known.is_empty() else 0, 0, unlocked - 1)
	fresh = new_ones.filter(func(id): return ids.has(id))
	for i in unlocked:
		if not known.has(ids[i]) and not fresh.has(ids[i]):
			fresh.append(ids[i])


## Saves from before fighter levels existed: every stage a fighter already cleared counts as experience.
func _veteran_xp() -> void:
	for k in records:
		var fighter := String(k).get_slice(":", 1)
		var rec: Dictionary = records[k]
		var gained := int(rec.get("ko", 0)) * Progression.GRUNT_XP \
				+ int(Progression.RANK_XP.get(String(rec.get("rank", "C")), 700)) \
				+ Progression.FIRST_CLEAR_XP
		xp[fighter] = fighter_xp(fighter) + gained
	if not xp.is_empty():
		_dirty = true


func save_progress() -> void:
	var cf := ConfigFile.new()
	cf.set_value("campaign", "stages", STAGES.map(func(s): return s.id))
	cf.set_value("campaign", "unlocked", unlocked)
	cf.set_value("campaign", "fresh", fresh)
	cf.set_value("campaign", "current", current)
	cf.set_value("campaign", "records", records)
	cf.set_value("fighters", "xp", xp)
	for k in deeds:
		cf.set_value("deeds", k, deeds[k])
	cf.set_value("deeds", "won_over", won_over)
	cf.set_value("deeds", "unseen", unseen)
	cf.save(PATH)
	_dirty = false
