class_name MoveList
## What the move list shows: every fighter's combo, charge attacks (with the buttons to press, a name, what
## it does and the level that unlocks it) and the moves everyone has. Names come from Progression.MOVE_NAMES,
## the order and unlock levels from Player.CHARS and Progression.UNLOCKS. The later fighters bring their own
## DESC and COMBO, and what only they can do (OWN), in their data files (scripts/data/fighters).

## What each charge attack and named combo finisher does, in a line.
const DESC := {
	"mara": {
		"charge1": "Rising cut that throws the soldiers in front into the air. Breaks guards.",
		"charge2": "A flurry of glaive thrusts straight ahead, then a heavy finishing thrust. Breaks guards.",
		"charge3": "Slams the banner down: a shockwave all round, launching the soldiers in front.",
		"charge4": "Spinning whirlwind of six cuts, then a blast that throws everyone back.",
		"charge5": "Banner Storm: a rising spiral of six spinning cuts that carries the crowd up, then a diving slam.",
		"atk7": "Leaping chop, then a shockwave that runs about 9 m forward along the ground.",
	},
	"tomas": {
		"charge1": "Hammer uppercut that launches the soldiers in front. Breaks guards.",
		"charge2": "Hammers the ground again and again, knocking back everyone around him.",
		"charge3": "A huge shockwave all round, launching the soldiers in front.",
		"charge4": "Iron Cyclone: spins with the hammer out, then a blast that throws everyone back.",
		"charge5": "Earthshaker: a quake that blasts everyone within about 8 m.",
		"charge6": "Anvil Drop: a high leap and a two-handed slam, then an aftershock that launches a wide ring.",
		"atk6": "Home run: a launching golf swing through the front and on round a full turn.",
	},
	"vesna": {
		"charge1": "Leaping slash that launches the soldiers in front. Breaks guards.",
		"charge2": "A storm of quick cuts straight ahead, then a heavy finish. Breaks guards.",
		"charge3": "Pounces about 7 m forward and launches the soldiers where she lands.",
		"charge4": "Ghost Dash: dashes through the crowd, cutting everyone she passes.",
		"charge5": "Blade Spiral: spinning cuts all round, then a blast.",
		"charge6": "Throws a satchel of dynamite and jumps back.",
		"charge7": "Blade Tornado: rolls forward like a saw blade, eight cuts, then a wide double slash.",
		"atk8": "Four scissor cuts with both blades, then a backflip that opens with a rising launcher.",
	},
	"ivo": {
		"charge1": "Rising cut with a small hop that launches the soldiers in front. Breaks guards.",
		"charge2": "Six Shooter: fans the hammer and fires all six rounds straight ahead.",
		"charge3": "Cavalry Sweep: a huge low sweep all round, launching the soldiers in front.",
		"charge4": "Sabre Whirl: spins with the sabre out, then slams down a blast.",
		"charge5": "Lancer's Charge: dashes about 7 m with the sabre levelled like a lance, cutting through.",
		"charge6": "Execution: a guard-breaking thrust, then a point-blank shot that blows the target away.",
		"charge7": "Iron Rain: leaps up and fires six shots all round in mid-air, then lands with a slash.",
		"atk5": "Two quick cuts and a point-blank revolver shot.",
		"atk7": "Deserter's Verdict: a full sweep of the sabre, then three shots fanned left, centre and right.",
	},
}

## The light combo in a line.
const COMBO := {
	"mara": "Wide glaive slashes, a lunging thrust and a spin: long reach in front and round her.",
	"tomas": "Slow, heavy hammer swings that knock soldiers back; the third shakes the ground.",
	"vesna": "Fast machete cuts that crit often; the seventh spins and knocks everyone down.",
	"ivo": "Sabre slashes and a fencing lunge, with revolver shots worked into the longer combos.",
}


## The level at which `fighter` has at least `n` of `what` ("light" / "charge"); 99 if never.
static func level_for(fighter: String, what: String, n: int) -> int:
	if n <= 0:
		return 1
	var best := 99
	for u in Progression.unlock_table(fighter):
		if u[1] == what and int(u[2]) >= n:
			best = mini(best, int(u[0]))
	return best


## The rows of the move list: {inputs: [actions], name, desc, level (to unlock), group}.
static func rows(fighter: String) -> Array:
	var sheet: Dictionary = Player.CHARS.get(fighter, {})
	var names := Progression.move_names(fighter)
	var desc: Dictionary = DESC[fighter] if DESC.has(fighter) else Fighters.own(fighter, "DESC", {})
	var combo_text := String(COMBO[fighter] if COMBO.has(fighter) else Fighters.own(fighter, "COMBO", ""))
	var out: Array = []
	var combo: Array = sheet.get("combo", [])
	var first_lights := Progression.lights(fighter, 1)
	out.append({"group": "COMBO", "inputs": ["attack", "attack", "attack", "..."], "name": "Attack combo",
		"desc": "%s  Starts as %d hits; up to %d." % [combo_text, first_lights, combo.size()],
		"level": 1})
	for i in combo.size():
		var mv := String(combo[i])
		if names.has(mv):
			var ins: Array = []
			for k in i + 1:
				ins.append("attack")
			out.append({"group": "COMBO", "inputs": _short(ins), "name": String(names[mv]),
				"desc": "The %d-hit combo's last blow. %s" % [i + 1, String(desc.get(mv, ""))],
				"level": level_for(fighter, "light", i + 1)})
	var list: Array = sheet.get("charge_for", [])
	for i in list.size():
		var c := String(list[i])
		var ins: Array = []
		for k in i:
			ins.append("attack")
		ins.append("charge")
		var repeat := list.find(c) < i
		var lvl := maxi(level_for(fighter, "charge", i + 1), level_for(fighter, "light", i))
		var d := String(desc.get(c, ""))
		if repeat:
			d = "A powered-up %s: hits harder." % String(names.get(c, c.capitalize()))
		out.append({"group": "CHARGE ATTACKS", "inputs": _short(ins),
			"name": "C%d  %s%s" % [i + 1, String(names.get(c, c.capitalize())), "+" if repeat else ""],
			"desc": d, "level": lvl})
	var own: Array = Fighters.own(fighter, "OWN", [])
	for o in own:
		out.append({"group": "ONLY %s" % String(Fighters.card(fighter).name).get_slice(" ", 0), "inputs": o[0],
			"name": o[1], "desc": o[2], "level": 1})
	var fury := String(sheet.get("musou_name", "FURY!")).trim_suffix("!").capitalize()
	out.append({"group": "EVERYONE", "inputs": ["musou"], "name": "Fury: " + fury,
		"desc": String(Fighters.own(fighter, "FURY",
			"When the fuse has burnt down to the dynamite. You can't be hurt, and it ends in a huge blast.")),
		"level": 1})
	out.append({"group": "EVERYONE", "inputs": ["dodge"], "name": "Dodge",
		"desc": "A dodge through a red-flash blow at the last moment slows time; the next attack is a counter.",
		"level": 1})
	out.append({"group": "EVERYONE", "inputs": ["guard", "attack"], "name": "Guard, then counter",
		"desc": "Hold Guard to block blows from the front. Attack right after a block for a fast, hard counter.",
		"level": 1})
	out.append({"group": "EVERYONE", "inputs": ["subweapon"], "name": "Throw sub-weapon",
		"desc": "Molotov, smoke grenade, dynamite or signal flare. Pick one with the sub-weapon buttons.",
		"level": 1})
	out.append({"group": "EVERYONE", "inputs": ["dodge"], "name": "Quick rise",
		"desc": "Knocked down? Press Dodge or Attack to get up at once (you can't be hurt while getting up).",
		"level": 1})
	out.append({"group": "EVERYONE", "inputs": ["dodge"], "name": "Roll out",
		"desc": "Press Dodge while staggered to roll out of it. Stunned too long, you break free on your own.",
		"level": 1})
	return out


## Long strings of the same button read better shortened: attack x5 -> [attack, x5].
static func _short(ins: Array) -> Array:
	var lights := ins.count("attack")
	if lights <= 4:
		return ins
	var out: Array = ["attack", "x%d" % lights]
	if ins.has("charge"):
		out.append("charge")
	return out
