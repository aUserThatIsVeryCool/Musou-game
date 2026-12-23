class_name Fighters
## Who can be played: their order in the menus, their cards, and which of them have to be earned.
##
## The first four fighters live in Player, Progression, MoveList and Outfits. Everyone who came later has a file of
## their own in scripts/data/fighters/ with everything about them that is numbers or words (SHEET, ATK, UNLOCKS,
## MOVE_NAMES, DESC, COMBO, OUTFITS, CARD, LINES), and a "kit" in scripts/units/fighters/ with what only they can do
## (FighterKit).

const August := preload("res://scripts/data/fighters/august.gd")
const Halina := preload("res://scripts/data/fighters/halina.gd")
const Nobody := preload("res://scripts/data/fighters/nobody.gd")
const Radek := preload("res://scripts/data/fighters/radek.gd")
const Runa := preload("res://scripts/data/fighters/runa.gd")

const ORDER := ["mara", "tomas", "vesna", "ivo", "august", "halina", "nobody", "radek", "runa"]
const MEN := ["tomas", "ivo", "august", "nobody", "radek"]

## What it takes to win a fighter over: `need` times the deed `deed` over all battles (Campaign.deeds), or the stage
## `stage` cleared once with anybody. `how` says it in the fighter select, `done` when it has been done (%s: the number).
## Change `need` to make it easier or harder; everybody who is not in this list can be played from the start.
const LOCKS := {
	"halina": {"deed": "blocks", "need": 50, "how": "Stop %s blows with Guard", "done": "%s blows stopped with Guard",
		"unit": "blows stopped"},
	"nobody": {"deed": "kos", "need": 1000, "how": "Knock out %s soldiers, all battles together",
		"done": "%s soldiers knocked out", "unit": "soldiers"},
	"radek": {"stage": "prison", "need": 1, "how": "Clear stage 2, Blackwater Prison", "done": "Blackwater Prison is open",
		"unit": ""},
	"runa": {"deed": "snipers", "need": 10, "how": "Bring down %s snipers yourself", "done": "%s snipers brought down",
		"unit": "snipers"},
}

## Their cards: name, title, a few lines about them, and stats out of five (speed, power, reach, toughness).
const CARDS := {
	"mara": {"name": "MARA KADE", "title": "the Red Banner",
		"text": "A foundry worker whose brother vanished into Labor Camp 7. Her glaive is fast and far-reaching: a combo of up to seven hits, whirling spins and dashing charge attacks that clear whole streets.",
		"stats": [5, 3, 4, 3]},
	"tomas": {"name": "TOMAS VARGA", "title": "the Anvil",
		"text": "The blacksmith who forged the uprising's weapons in secret. His sledgehammer is slow but crushing: a combo of up to six hits, ground pounds, an earthquake leap and the Forge Breaker. Tougher than anyone, but slower.",
		"stats": [3, 5, 4, 5]},
	"vesna": {"name": "VESNA DRAY", "title": "the Wildcat",
		"text": "A railway saboteur the Iron Guard has hunted for years. Her twin machetes strike fast and often: a combo of up to eight hits, an untouchable dash slash, a satchel of dynamite and the Wildcat Frenzy. Hits often critically, but can take the least.",
		"stats": [5, 3, 3, 2]},
	"ivo": {"name": "IVO RASZEK", "title": "the Deserter",
		"text": "An Iron Guard lieutenant who would not fire on a crowd of strikers and went over to them. His cavalry sabre reaches far and his revolver finishes what it starts: a combo of up to seven hits with shots worked in, the Six Shooter, the Lancer's Charge and the Deserter's Fury.",
		"stats": [4, 4, 5, 3]},
	"august": August.CARD,
	"halina": Halina.CARD,
	"nobody": Nobody.CARD,
	"radek": Radek.CARD,
	"runa": Runa.CARD,
}

## How far past the camera each of them stands turned in the fighter select.
const STANCE := {"mara": -0.05, "tomas": 0.2, "vesna": 0.3, "ivo": 0.3, "august": 0.25, "halina": 0.35, "nobody": 0.3,
	"radek": 0.25, "runa": 0.3}


## The data file of a fighter who has one, or null.
static func data(id: String) -> Script:
	match id:
		"august":
			return August
		"halina":
			return Halina
		"nobody":
			return Nobody
		"radek":
			return Radek
		"runa":
			return Runa
	return null


## Something from a fighter's data file (UNLOCKS, MOVE_NAMES, OUTFITS ...); `fallback` if there is none.
static func own(id: String, what: String, fallback: Variant) -> Variant:
	var d := data(id)
	return d.get_script_constant_map().get(what, fallback) if d else fallback


static func exists(id: String) -> bool:
	return ORDER.has(id)


static func card(id: String) -> Dictionary:
	return CARDS.get(id, CARDS["mara"])


## "him" / "her" for lines about a fighter.
static func pronoun(id: String) -> String:
	return "him" if MEN.has(id) else "her"


## Their first radio line on a stage ([speaker, text] pairs), or an empty list if they have none of their own.
static func lines(id: String, stage: String) -> Array:
	return (own(id, "LINES", {}) as Dictionary).get(stage, [])


# --- earning them -----------------------------------------------------------------------------------------------

static func locked(id: String) -> bool:
	if not LOCKS.has(id):
		return false
	return not Campaign.won_over.has(id) and progress(id) < int(LOCKS[id].need)


## How much of what it takes is done.
static func progress(id: String) -> int:
	var l: Dictionary = LOCKS.get(id, {})
	if l.has("stage"):
		return 1 if Campaign.best_rank(String(l.stage)) != "" else 0
	return int(Campaign.deeds.get(l.get("deed", ""), 0))


## What it takes, and the same as something that has been done.
static func how(id: String) -> String:
	return _filled(id, "how")


static func done(id: String) -> String:
	return _filled(id, "done")


static func _filled(id: String, what: String) -> String:
	var l: Dictionary = LOCKS.get(id, {})
	var t := String(l.get(what, ""))
	return t % _num(int(l.need)) if t.contains("%s") else t


## "23 / 60 blows stopped", or "" if there is nothing to count.
static func progress_text(id: String) -> String:
	var l: Dictionary = LOCKS.get(id, {})
	if l.is_empty() or int(l.need) <= 1:
		return ""
	return "%s / %s %s" % [_num(mini(progress(id), int(l.need))), _num(int(l.need)), l.unit]


## The same, short enough for their card: "23 / 60", or the stage that has to be cleared.
static func progress_short(id: String) -> String:
	var l: Dictionary = LOCKS.get(id, {})
	if l.has("stage"):
		return "STAGE %d" % (Campaign.index_of(String(l.stage)) + 1)
	return "%s / %s" % [_num(mini(progress(id), int(l.get("need", 1)))), _num(int(l.get("need", 1)))]


static func _num(n: int) -> String:
	return "%d,%03d" % [n / 1000, n % 1000] if n >= 1000 else str(n)


## The fighters who can be chosen now, in order.
static func ready_to_play() -> Array:
	return ORDER.filter(func(id): return not locked(id))
