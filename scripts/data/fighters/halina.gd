extends RefCounted
## Halina Mur, "the Wall": fifteen years behind a riot shield, and one order too many. Slow, very tough, and at her
## best standing still: a guard raised at the last moment throws everything back (HalinaKit).

const SHEET := {"model": "halina", "name": "Halina Mur", "title": "the Wall", "hp": 1900.0, "speed": 6.4,
	"weight": 3.6, "crit": 0.1, "radius": 0.5,
	"combo": ["atk1", "atk2", "atk3", "atk4", "atk5", "atk6", "atk7"],
	"charge_for": ["charge1", "charge2", "charge3", "charge4", "charge5", "charge6", "charge7"], "power_from": 99,
	"steer": ["musou", "charge2", "charge5", "atk6"], "trail": [0.12, 0.72],
	"edge": {"bone": "shield_L", "from": Vector3(0.0, -0.5, 0.08), "to": Vector3(0.0, 0.52, 0.08)},
	"musou_name": "SHIELD WALL!", "musou_final": {"radius": 9.5, "damage": 290.0}}

## Shield and baton. "special" entries are done by HalinaKit.
const ATK := {
	"atk1": {"cancel": 0.31, "lunge": 4.0, "lunge_t": 0.18, "hits": [
		{"radius": 3.0, "arc": 150, "offset": 0.7, "damage": 36, "kind": "light", "force": 5.0, "with": "shield"}]},
	"atk2": {"cancel": 0.33, "lunge": 3.5, "lunge_t": 0.2, "hits": [
		{"radius": 3.3, "arc": 200, "offset": 0.4, "damage": 38, "kind": "light", "force": 3.0}]},
	"atk3": {"cancel": 0.36, "lunge": 3.5, "lunge_t": 0.2, "hits": [
		{"radius": 3.3, "arc": 230, "offset": 0.4, "damage": 42, "kind": "heavy", "force": 7.0, "with": "shield"}]},
	"atk4": {"cancel": 0.42, "lunge": 4.0, "lunge_t": 0.26, "hits": [
		{"radius": 3.3, "arc": 120, "offset": 0.9, "damage": 54, "kind": "heavy", "force": 5.0, "fx": "small_wave"}]},
	"atk5": {"cancel": 0.62, "lunge": 7.5, "lunge_t": 0.42, "hits": [
		{"radius": 3.0, "arc": 130, "offset": 1.0, "damage": 26, "kind": "heavy", "force": 6.0, "with": "shield"},
		{"radius": 3.5, "arc": 160, "offset": 0.9, "damage": 50, "kind": "launch", "lift": 9.0, "force": 4.0,
			"with": "shield", "fx": "small_wave"}]},
	"atk6": {"cancel": 0.74, "lunge": 3.5, "lunge_t": 0.5, "hits": [
		{"radius": 3.4, "arc": 200, "offset": 0.5, "damage": 32, "kind": "light", "force": 2.5},
		{"radius": 3.4, "arc": 200, "offset": 0.5, "damage": 32, "kind": "light", "force": 2.5},
		{"radius": 4.1, "arc": 250, "offset": 0.5, "damage": 62, "kind": "knockdown", "force": 10.0, "radial": true,
			"with": "shield", "fx": "small_wave", "stop": true}]},
	# Gate Breaker: the edge of the shield, straight down
	"atk7": {"cancel": 0.92, "lunge": 4.0, "lunge_t": 0.5, "lunge_from": 0.1, "hits": [
		{"radius": 5.4, "arc": 360, "offset": 1.3, "damage": 118, "kind": "blast", "lift": 7.5, "force": 10.0,
			"radial": true, "guard_break": true, "with": "shield", "fx": "wave", "stop": true}]},
	"charge1": {"cancel": 0.6, "lunge": 4.0, "lunge_t": 0.3, "lunge_from": 0.08, "armor": true, "hits": [
		{"radius": 3.6, "arc": 160, "offset": 0.8, "damage": 54, "kind": "launch", "lift": 11.0, "force": 2.0,
			"guard_break": true, "with": "shield", "fx": "small_wave"}]},
	# Battering Ram: whoever stands in the way is pushed along in front of the shield and thrown off at the end
	"charge2": {"cancel": 1.36, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "ram", "radius": 2.6, "arc": 170, "offset": 0.9, "damage": 16, "kind": "heavy", "force": 3.0,
			"guard_break": true, "with": "shield", "times": 5},
		{"special": "ram_end", "radius": 4.4, "arc": 180, "offset": 1.2, "damage": 78, "kind": "blast", "lift": 8.0,
			"force": 15.0, "guard_break": true, "with": "shield", "fx": "wave", "stop": true}]},
	"charge3": {"cancel": 0.8, "lunge": 4.0, "lunge_t": 0.45, "lunge_from": 0.16, "armor": true, "hits": [
		{"radius": 5.8, "arc": 360, "launch_arc": 220, "offset": 0.4, "damage": 80, "kind": "launch", "lift": 8.5,
			"force": 6.0, "radial": true, "guard_break": true, "with": "shield", "fx": "wave", "stop": true}]},
	# Shield Throw: out and back again, through everybody on the way
	"charge4": {"cancel": 1.22, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "throw", "radius": 1.7, "arc": 360, "damage": 50, "kind": "knockdown", "force": 7.0,
			"guard_break": true, "with": "shield"},
		{"special": "catch"}]},
	"charge5": {"cancel": 1.26, "lunge": 3.0, "lunge_t": 0.95, "armor": true, "hits": [
		{"radius": 4.0, "arc": 360, "damage": 29, "kind": "heavy", "force": 3.0, "radial": true, "guard_break": true,
			"with": "shield", "times": 4},
		{"radius": 5.0, "arc": 360, "damage": 66, "kind": "blast", "lift": 7.5, "force": 12.0, "radial": true,
			"guard_break": true, "with": "shield", "fx": "wave", "stop": true}]},
	# Make Way: two beats of the baton on the shield that everybody hears, and a shove that clears the street
	"charge6": {"cancel": 0.98, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "beat"}, {"special": "beat"},
		{"special": "make_way", "radius": 7.6, "arc": 130, "damage": 84, "kind": "blast", "lift": 6.5, "force": 18.0,
			"guard_break": true, "with": "shield", "stop": true}]},
	# The Wall Falls: a leap, and the shield comes down flat with all of her behind it
	"charge7": {"cancel": 1.4, "lunge": 4.5, "lunge_t": 1.0, "lunge_from": 0.2, "armor": true, "hits": [
		{"radius": 8.2, "arc": 360, "offset": 1.2, "damage": 172, "kind": "blast", "lift": 10.0, "force": 12.0,
			"radial": true, "guard_break": true, "with": "shield", "fx": "quake", "stop": true}]},
	"musou": {"cancel": 9.0, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "muster", "times": 3},
		{"special": "advance", "radius": 6.4, "arc": 200, "offset": 1.0, "damage": 88, "kind": "launch", "lift": 6.0,
			"force": 7.0, "guard_break": true, "with": "shield"}]},
}

const UNLOCKS := [[1, "light", 4], [1, "charge", 3], [3, "charge", 4], [5, "light", 5], [7, "charge", 5],
	[9, "light", 6], [11, "charge", 6], [14, "light", 7], [20, "charge", 7]]

const MOVE_NAMES := {"charge1": "Heave", "charge2": "Battering Ram", "charge3": "Stamp", "charge4": "Shield Throw",
	"charge5": "Turnstile", "charge6": "Make Way", "charge7": "The Wall Falls", "atk7": "Gate Breaker"}

const DESC := {
	"charge1": "Gets the shield's rim under the soldiers in front and heaves them into the air. Breaks guards.",
	"charge2": "Battering Ram: runs about 9 m behind the shield, carries a whole squad along and throws it off in a heap.",
	"charge3": "Stamps the shield down: a shockwave all round, launching the soldiers in front.",
	"charge4": "Shield Throw: cuts a lane through the crowd, out and back into her hand. Walls stop it.",
	"charge5": "Turnstile: four full turns with the shield out, then a slam that throws everyone back.",
	"charge6": "Make Way: beats the shield twice so that everybody looks, then one shove clears the street ahead.",
	"charge7": "The Wall Falls: leaps up and comes down flat on the shield. Nobody within 8 m stays on their feet.",
	"atk7": "Gate Breaker: drives the edge of the shield into the ground and blasts everyone around it away.",
}

const COMBO := "Slow, heavy blows with shield and baton in turn: short reach, and nobody she hits stays close."

## What only she can do, for the move list: [buttons, name, what it does].
const OWN := [
	[["guard"], "Perfect Block", "Raise the shield just before a blow lands: nothing gets through, not even a red flash. Blows and bullets go back to whoever sent them."],
	[["guard"], "Cover", "Behind her raised shield fire and explosions from the front do little, and the rebels standing behind her are safe."],
]

const OUTFITS := [
	["The Wall", {}],
	["Night Watch", {"main": Color(0.13, 0.15, 0.19), "second": Color(0.28, 0.27, 0.25),
		"accent": Color(0.62, 0.1, 0.09)}],
	["Bread Queue", {"main": Color(0.43, 0.36, 0.27), "second": Color(0.24, 0.22, 0.2),
		"accent": Color(0.8, 0.77, 0.7)}],
	["Shield of the People", {"main": Color(0.48, 0.07, 0.08), "second": Color(0.13, 0.12, 0.13),
		"accent": Color(0.86, 0.64, 0.2)}],
]

const CARD := {"name": "HALINA MUR", "title": "the Wall",
	"short": "Her shield throws blows and bullets back and pushes a whole squad along in front of her.",
	"text": "Fifteen years a sergeant of the riot police, until they told her to clear the bread queue. She turned her shield around instead. Slow and very hard to move: a perfectly timed guard throws blows and bullets back, a whole squad is pushed along in front of her, and whoever stands behind her is safe.",
	"stats": [2, 4, 2, 5]}

const LINES := {
	"kaldor": [["player", "Fifteen years I stood in this line, facing the wrong way. Get behind me, all of you!"]],
	"foundry": [["player", "Last time I stood at this gate, my orders were to keep the workers in. Orders change."]],
	"prison": [["player", "I brought people to this door. Tonight I hold it open until the last of them is out."]],
	"radio": [["player", "The radio says I stole this shield. It's the one true thing I ever heard on it."]],
	"harbour": [["player", "Fifteen years I was paid to push people back. Today I push for nothing. Mind the edge."]],
	"dam": [["player", "A wall that is supposed to keep people safe. I used to think I was one of those. This one we keep standing."]],
	"kaldor_boss": [["player", "You gave me this shield to keep them away from you, Marshal. Look which way it faces now."]],
	"ending": [["player", "There will be a queue for bread tomorrow. I'll be standing in it."]],
}
