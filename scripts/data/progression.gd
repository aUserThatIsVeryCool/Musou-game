class_name Progression
## Fighter levels. Every KO gives experience (officers, duelists, armoured cars and bosses much more),
## and a cleared stage adds a bonus for its rank. Levels raise health and attack and unlock longer
## combos and further charge attacks, up to two moves per fighter that only veterans get. XP and
## levels are kept per fighter across stages (Campaign saves them).

const MAX_LEVEL := 30
const RANK_XP := {"S": 2500, "A": 1800, "B": 1200, "C": 700}
## Experience for a plain soldier. A stage has 650 to 1000 KOs, so the crowd adds up.
const GRUNT_XP := 1
const FIRST_CLEAR_XP := 1000
const HP_PER_LEVEL := 0.035      # +3.5 % health per level (level 30: about double)
const ATK_PER_LEVEL := 0.03      # +3 % attack per level

## What each level unlocks: [level, "light", lights in the combo] or [level, "charge", charge attacks
## usable], counting from the start of the fighter's combo / charge list (Player.CHARS). The later fighters
## have theirs, and their moves' names, in their own data files (see unlock_table and move_names).
const UNLOCKS := {
	"mara": [[1, "light", 4], [1, "charge", 3], [3, "charge", 4], [5, "light", 5], [7, "charge", 5],
		[9, "light", 6], [11, "charge", 6], [14, "light", 7], [20, "charge", 7]],
	"tomas": [[1, "light", 3], [1, "charge", 3], [3, "charge", 4], [5, "light", 4], [7, "charge", 5],
		[9, "light", 5], [14, "light", 6], [20, "charge", 6]],
	"vesna": [[1, "light", 5], [1, "charge", 3], [3, "charge", 4], [5, "charge", 5], [7, "light", 6],
		[7, "charge", 6], [9, "light", 7], [11, "charge", 7], [14, "light", 8], [20, "charge", 8]],
	"ivo": [[1, "light", 4], [1, "charge", 3], [3, "charge", 4], [5, "light", 5], [7, "charge", 5],
		[9, "light", 6], [11, "charge", 6], [14, "light", 7], [20, "charge", 7]],
}

## Names of the charge attacks, for unlock messages and the fighter select.
const MOVE_NAMES := {
	"mara": {"charge1": "Rising Glaive", "charge2": "Banner Flurry", "charge3": "Crimson Crash",
		"charge4": "Red Whirlwind", "charge5": "Banner Storm", "atk7": "Overhead Cleave"},
	"tomas": {"charge1": "Hammer Uppercut", "charge2": "Forge Hammering", "charge3": "Anvil Rush",
		"charge4": "Iron Cyclone", "charge5": "Earthshaker", "charge6": "Anvil Drop", "atk6": "Great Swing"},
	"vesna": {"charge1": "Wildcat Leap", "charge2": "Machete Storm", "charge3": "Pounce", "charge4": "Ghost Dash",
		"charge5": "Blade Spiral", "charge6": "Satchel Toss", "charge7": "Blade Tornado",
		"atk8": "Cross Flurry"},
	"ivo": {"charge1": "Rising Cut", "charge2": "Six Shooter", "charge3": "Cavalry Sweep", "charge4": "Sabre Whirl",
		"charge5": "Lancer's Charge", "charge6": "Execution", "charge7": "Iron Rain", "atk5": "Point Blank",
		"atk7": "Deserter's Verdict"},
}


static func unlock_table(fighter: String) -> Array:
	return UNLOCKS[fighter] if UNLOCKS.has(fighter) else Fighters.own(fighter, "UNLOCKS", [])


static func move_names(fighter: String) -> Dictionary:
	return MOVE_NAMES[fighter] if MOVE_NAMES.has(fighter) else Fighters.own(fighter, "MOVE_NAMES", {})


## XP needed to go from `level` to the next one.
static func xp_to_next(level: int) -> int:
	return 500 + 150 * (level - 1)


## Total XP at which `level` is reached.
static func xp_at(level: int) -> int:
	var total := 0
	for l in range(1, clampi(level, 1, MAX_LEVEL)):
		total += xp_to_next(l)
	return total


static func level_for(xp: int) -> int:
	var level := 1
	while level < MAX_LEVEL and xp >= xp_at(level + 1):
		level += 1
	return level


## Progress inside the current level: (xp into it, xp it takes). At the top level: (0, 0).
static func progress(xp: int) -> Vector2i:
	var level := level_for(xp)
	if level >= MAX_LEVEL:
		return Vector2i(0, 0)
	return Vector2i(xp - xp_at(level), xp_to_next(level))


static func hp_mult(level: float) -> float:
	return 1.0 + HP_PER_LEVEL * (level - 1.0)


static func atk_mult(level: float) -> float:
	return 1.0 + ATK_PER_LEVEL * (level - 1.0)


# --- the regime's officers keep up ---------------------------------------------------------------------------------
# The farther the uprising gets, the better the men the regime puts in charge. Officers and duelists (the commanders of the
# camps, the leaders of counterattacks and roadblocks) grow a little with the heroes, or they would be over in a moment
# later on: they stand up to stronger blows, strike a little harder themselves, and know more (Enemy.skill). It is less than
# the heroes gain, and what those have LEARNED (longer combos, further charges) stays their own advantage. Soldiers and
# bosses never change.

const OFFICERS_FROM := 3.0       # up to this level they are as they have always been ...
const OFFICERS_BEST := 20.0      # ... and from this one on as skilled as they get
const OFFICER_HEALTH := 0.75     # their health gains this share of what the heroes' attack gains ...
const OFFICER_BLOWS := 0.5       # ... and their blows this share of what the heroes' health gains
const OFFICER_TWO := [1.2, 0.25] # against two fighters at once (Duo): times their health, and more skill
const OFFICER_EYES := 0.75       # how much the stronger of the two counts (the other one falls behind: Duo.LEARNS)


## What the heroes' levels do to an officer: {"hp", "damage": what his are multiplied with, "skill": 0..1}. Easy takes half of
## it, Hard a little more.
static func officer(levels: Array) -> Dictionary:
	var level := 1.0
	if not levels.is_empty():
		level = lerpf(float(levels.min()), float(levels.max()), OFFICER_EYES)
	var share := 0.5 if Game.difficulty < 0.85 else (1.0 if Game.difficulty < 1.2 else 1.15)
	var above := maxf(level, OFFICERS_FROM)
	return {
		"hp": (1.0 + (atk_mult(above) / atk_mult(OFFICERS_FROM) - 1.0) * OFFICER_HEALTH * share) \
				* (float(OFFICER_TWO[0]) if levels.size() > 1 else 1.0),
		"damage": 1.0 + (hp_mult(above) / hp_mult(OFFICERS_FROM) - 1.0) * OFFICER_BLOWS * share,
		"skill": clampf((level - OFFICERS_FROM) / (OFFICERS_BEST - OFFICERS_FROM) \
				+ (float(OFFICER_TWO[1]) if levels.size() > 1 else 0.0), 0.0, 1.0) * minf(share, 1.0),
	}


## How many light attacks of the combo the fighter has at `level`.
static func lights(fighter: String, level: int) -> int:
	return _unlocked(fighter, level, "light", 99)


## How many charge attacks (from the start of the fighter's charge list) are usable at `level`.
static func charges(fighter: String, level: int) -> int:
	return _unlocked(fighter, level, "charge", 99)


static func _unlocked(fighter: String, level: int, what: String, fallback: int) -> int:
	var n := -1
	for u in unlock_table(fighter):
		if u[1] == what and level >= int(u[0]):
			n = maxi(n, int(u[2]))
	return n if n > 0 else fallback


## Human-readable unlocks gained by reaching levels (from, to]: ["5-hit combo", "Charge 4: Red Whirlwind"].
static func unlocks_between(fighter: String, from: int, to: int) -> Array:
	var out := []
	for u in unlock_table(fighter):
		if int(u[0]) > from and int(u[0]) <= to:
			out.append(describe(fighter, u))
	for i in range(1, mini(Outfits.count(fighter), Outfits.LEVELS.size())):
		if Outfits.LEVELS[i] > from and Outfits.LEVELS[i] <= to:
			out.append("Outfit: %s" % Outfits.outfit_name(fighter, i))
	return out


## The next thing to unlock above `level`: [level, text], or [] when everything is unlocked.
static func next_unlock(fighter: String, level: int) -> Array:
	var out := []
	for u in unlock_table(fighter):
		if int(u[0]) > level:
			out = [int(u[0]), describe(fighter, u)]
			break
	for i in range(1, mini(Outfits.count(fighter), Outfits.LEVELS.size())):
		if Outfits.LEVELS[i] > level:
			if out.is_empty() or Outfits.LEVELS[i] < int(out[0]):
				out = [Outfits.LEVELS[i], "Outfit: %s" % Outfits.outfit_name(fighter, i)]
			break
	return out


static func describe(fighter: String, u: Array) -> String:
	var sheet: Dictionary = Player.CHARS.get(fighter, {})
	var names := move_names(fighter)
	var n := int(u[2])
	if u[1] == "light":
		var combo: Array = sheet.get("combo", [])
		var move := String(combo[n - 1]) if n - 1 < combo.size() else ""
		return "%d-hit combo%s" % [n, ("  (new: %s)" % names[move]) if names.has(move) else ""]
	var list: Array = sheet.get("charge_for", [])
	var c := String(list[n - 1]) if n - 1 < list.size() else ""
	var repeat := list.find(c) < n - 1
	return "Charge %d: %s%s" % [n, names.get(c, c.capitalize()), "+  (powered up)" if repeat else ""]


## XP for knocking out an enemy of this kind (Enemy.Kind).
static func ko_xp(kind: int) -> int:
	match kind:
		Enemy.Kind.BOSS:
			return 400
		Enemy.Kind.OFFICER, Enemy.Kind.DUELIST:
			return 20
		Enemy.Kind.MOUNTED:
			return 12
		Enemy.Kind.GUNNER:
			return 6
		Enemy.Kind.SHIELD, Enemy.Kind.RIOT, Enemy.Kind.FLAMER, Enemy.Kind.SNIPER, Enemy.Kind.GRENADIER:
			return 3
	return GRUNT_XP
