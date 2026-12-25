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

## What it takes to win a fighter over: `need` times the deed `deed` over all battles (Campaign.deeds; only what the player
## does with their own hands counts), or the stage `stage` cleared once with anybody, with the rank `rank` or better.
## `how` says it in the fighter select, `done` when it has been done (%s: the number).
## Change `need` to make it easier or harder; everybody who is not in this list can be played from the start.
const LOCKS := {
	"halina": {"deed": "blocks", "need": 120, "how": "Stop %s blows with Guard", "done": "%s blows stopped with Guard",
		"unit": "blows stopped"},
	"nobody": {"deed": "own_kos", "need": 1500, "how": "Knock out %s soldiers yourself, all battles together",
		"done": "%s soldiers knocked out", "unit": "soldiers"},
	"radek": {"stage": "prison", "rank": "A", "need": 1, "how": "Clear stage 2, Blackwater Prison, with rank A or better",
		"done": "Blackwater Prison is open", "unit": ""},
	"runa": {"deed": "snipers", "need": 20, "how": "Bring down %s snipers yourself", "done": "%s snipers brought down",
		"unit": "snipers"},
}

## Their cards: name, title, how they fight in a sentence or two (fighter select), a few lines about them (move
## list), and stats out of five (speed, power, reach, toughness).
const CARDS := {
	"mara": {"name": "MARA KADE", "title": "the Red Banner",
		"short": "Fast and far-reaching: one whirl of her glaive clears the street all round her.",
		"text": "A foundry worker whose brother vanished into Labor Camp 7. Her glaive is fast and far-reaching: a combo of up to seven hits, whirling spins and dashing charge attacks that clear whole streets.",
		"stats": [5, 3, 4, 3]},
	"tomas": {"name": "TOMAS VARGA", "title": "the Anvil",
		"short": "Slow and crushing: his sledgehammer shakes the ground. Very hard to bring down.",
		"text": "The blacksmith who forged the uprising's weapons in secret. His sledgehammer is slow but crushing: a combo of up to six hits, ground pounds, an earthquake leap and the Forge Breaker. Very hard to bring down.",
		"stats": [3, 5, 4, 5]},
	"vesna": {"name": "VESNA DRAY", "title": "the Wildcat",
		"short": "Twin machetes, the fastest hands in the city and a satchel of dynamite. She cannot take much.",
		"text": "A railway saboteur the Iron Guard has hunted for years. Her twin machetes strike fast and often: a combo of up to eight hits, an untouchable dash slash, a satchel of dynamite and the Wildcat Frenzy. Hits often critically, but cannot take much.",
		"stats": [5, 3, 3, 2]},
	"ivo": {"name": "IVO RASZEK", "title": "the Deserter",
		"short": "A cavalry sabre with a long reach, and a revolver that finishes what it starts.",
		"text": "An Iron Guard lieutenant who would not fire on a crowd of strikers and went over to them. His cavalry sabre reaches far and his revolver finishes what it starts: a combo of up to seven hits with shots worked in, the Six Shooter, the Lancer's Charge and the Deserter's Fury.",
		"stats": [4, 4, 5, 3]},
	"august": August.CARD,
	"halina": Halina.CARD,
	"nobody": Nobody.CARD,
	"radek": Radek.CARD,
	"runa": Runa.CARD,
}

## What the first four say as a stage begins, and at the very end (the others have LINES in their own file; a
## fighter who has met a stage's boss before has "<stage>_boss" too).
const LINES := {
	"mara": {
		"kaldor": [["player", "Today the city takes back its streets. With me, comrades!"]],
		"foundry": [["player", "The workers have waited long enough. Today they put down their tools - and pick us up!"]],
		"prison": [["player", "Hold on, Ilya. We're coming for you."]],
		"radio": [["player", "Kaldor has listened to their lies long enough. Tonight it hears the truth!"]],
		"harbour": [["player", "The whole city heard Ilya last night. So did their fleet. Come on - let's welcome them to Kaldor."]],
		"dam": [["player", "There's a labour camp up here too. Somebody in it may remember my brother. Let's go and ask - and nobody drowns today."]],
		"ending": [["player", "Camp 7 is open, they say. My brother is somewhere on that road. I'm going to meet him."]]},
	"tomas": {
		"kaldor": [["player", "Twenty years I forged their chains. Tonight we break them! With me, comrades!"]],
		"foundry": [["player", "My own forge, turned into a barracks. Not for one more shift. With me!"]],
		"prison": [["player", "Walls, wire and searchlights. They built this place to keep people like Ilya quiet."]],
		"radio": [["player", "One broadcast and the whole city hears us. Let's make it loud."]],
		"harbour": [["player", "Half the anchors in this harbour came off my anvil. Time they held something down for us."]],
		"harbour_boss": [["player", "I forged that anchor, Commodore. It was made to hold a ship. Not to break people."]],
		"dam": [["player", "Good concrete. Honest work, done by men in chains. The wall stays up. Everybody standing on it comes down."]],
		"ending": [["player", "All that bronze. That's bells for half the city. I'd better light the forge."]]},
	"vesna": {
		"kaldor": [["player", "Every train they ran to the camps, I stopped one tonight. Now the city! Follow me!"]],
		"foundry": [["player", "Rails, coal and guards. I've derailed worse. Let's wake up the ironworks!"]],
		"prison": [["player", "Lights first, then the gate. Quiet as a cat... for about a minute."]],
		"radio": [["player", "Billboards, loudspeakers, a radio house. They talk a lot. Time we answered."]],
		"harbour": [["player", "I've stopped trains, trams and a bridge. Never a warship. I'm told it's only a matter of size."]],
		"dam": [["player", "A whole dam, mined and ready, and for once it's my job that it doesn't go off. Don't tell anybody."]],
		"dam_boss": [["player", "Neat fuses, Engineer. A little slow. I'd have used the short ones."]],
		"ending": [["player", "First train leaves at noon. No guards, no wire. I checked the rails myself."]]},
	"ivo": {
		"kaldor": [["player", "I wore their uniform on this square once. Tonight I take it back - for the people I was told to shoot. Forward!"]],
		"foundry": [["player", "I used to guard these gates. I know every sentry post - and every weak one. Let's go!"]],
		"prison": [["player", "I signed men into this place once. Now I'm signing them out. Lights first."]],
		"radio": [["player", "They read my name on that radio as a traitor. Let's see who the city believes now."]],
		"harbour": [["player", "Two thousand marines, and every one of them has been told we are a mob. Let's show them a city."]],
		"dam": [["player", "Nightfall. I saw that file once, years ago, and took it for a threat. It was a plan. Quickly now!"]],
		"ending": [["player", "A full square, and nobody gives the order to fire. I waited years to see that."]]},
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


## Is one of a pair somebody who has not been won over yet, and can only be tried in the training yard?
static func only_tried(one: String, two: String) -> bool:
	return locked(one) or not exists(one) or exists(two) and locked(two)


static func card(id: String) -> Dictionary:
	var c: Dictionary = CARDS.get(id, CARDS["mara"])
	if _named(id):
		c = c.duplicate()
		c.name = known_as(id).to_upper()
		c.title = title_of(id)
	return c


## No. 307 is only a number until he has seen the last stage through: then somebody asks him for his name.
static func _named(id: String) -> bool:
	return own(id, "TRUE_NAME", "") != "" and not Campaign.record("kaldor", id).is_empty()


## The name a fighter goes by.
static func known_as(id: String) -> String:
	return String(own(id, "TRUE_NAME", "")) if _named(id) else String(Player.CHARS[id].name)


static func title_of(id: String) -> String:
	return String(own(id, "TRUE_TITLE", "")) if _named(id) else String(Player.CHARS[id].title)


## What comrades call them over the radio.
static func short_name(id: String) -> String:
	return "307" if known_as(id).begins_with("No.") else known_as(id).get_slice(" ", 0)


## "him" / "her" for lines about a fighter.
static func pronoun(id: String) -> String:
	return "him" if MEN.has(id) else "her"


## What they say ([speaker, text] pairs) as a stage begins ("kaldor"), to its boss ("kaldor_boss") or at the very end
## ("ending"); an empty list if they have nothing of their own to say.
static func lines(id: String, when: String) -> Array:
	return (own(id, "LINES", LINES.get(id, {})) as Dictionary).get(when, [])


# --- earning them -----------------------------------------------------------------------------------------------

static var all_open := false      # automated tests: nobody has to be earned


static func locked(id: String) -> bool:
	if all_open or not LOCKS.has(id):
		return false
	return not Campaign.won_over.has(id) and progress(id) < int(LOCKS[id].need)


## How much of what it takes is done.
static func progress(id: String) -> int:
	var l: Dictionary = LOCKS.get(id, {})
	if l.has("stage"):
		var points: Dictionary = Campaign.RANK_POINTS
		return 1 if int(points.get(Campaign.best_rank(String(l.stage)), 0)) >= int(points.get(l.get("rank", "C"), 1)) else 0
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


## The same, short enough for their card: "23 / 60", or the stage that has to be cleared (and the best rank so far).
static func progress_short(id: String) -> String:
	var l: Dictionary = LOCKS.get(id, {})
	if l.has("stage"):
		var best := Campaign.best_rank(String(l.stage))
		return "STAGE %d" % (Campaign.index_of(String(l.stage)) + 1) if best == "" else "SO FAR: %s" % best
	return "%s / %s" % [_num(mini(progress(id), int(l.get("need", 1)))), _num(int(l.get("need", 1)))]


static func _num(n: int) -> String:
	return "%d,%03d" % [n / 1000, n % 1000] if n >= 1000 else str(n)


## The fighters who can be chosen now, in order.
static func ready_to_play() -> Array:
	return ORDER.filter(func(id): return not locked(id))
