extends RefCounted
## August Brand, "the Fire Chief": head of Kaldor's fire brigade. A long axe for everyone who stands in the way and a hose
## for everyone further off: slow and heavy, and nobody he has soaked fires a shot for a while (AugustKit).

const SHEET := {"model": "august", "name": "August Brand", "title": "the Fire Chief", "hp": 1600.0, "speed": 6.4,
	"weight": 3.2, "crit": 0.12, "radius": 0.48,
	"combo": ["atk1", "atk2", "atk3", "atk4", "atk5", "atk6", "atk7"],
	"charge_for": ["charge1", "charge2", "charge3", "charge4", "charge5", "charge6", "charge7"], "power_from": 99,
	"steer": ["musou", "charge4", "atk5"], "trail": [0.5, 0.95],
	"musou_name": "HYDRANT!", "musou_final": {"radius": 10.0, "damage": 330.0}}

## "special" entries are done by AugustKit: "axe" splits the shields it meets before it strikes, "jet" is the hose, "rain"
## the hose turned up into the air, "geyser" the burst main, "lift" the push that carries him up, "hydrant" the Fury.
const ATK := {
	"atk1": {"cancel": 0.34, "lunge": 3.5, "lunge_t": 0.2, "hits": [
		{"radius": 3.6, "arc": 200, "offset": 0.4, "damage": 42, "kind": "light", "force": 4.0}]},
	"atk2": {"cancel": 0.33, "lunge": 3.2, "lunge_t": 0.2, "hits": [
		{"radius": 3.6, "arc": 200, "offset": 0.4, "damage": 42, "kind": "light", "force": 4.0}]},
	"atk3": {"cancel": 0.5, "lunge": 4.5, "lunge_t": 0.3, "lunge_from": 0.1, "hits": [
		{"radius": 3.4, "arc": 150, "offset": 1.1, "damage": 62, "kind": "heavy", "force": 5.0, "fx": "small_wave"}]},
	"atk4": {"cancel": 0.44, "lunge": 3.0, "lunge_t": 0.25, "hits": [
		{"radius": 3.5, "arc": 140, "offset": 0.8, "damage": 48, "kind": "launch", "lift": 9.0, "force": 2.5}]},
	"atk5": {"cancel": 0.74, "lunge": 2.5, "lunge_t": 0.6, "hits": [
		{"radius": 4.0, "arc": 360, "damage": 40, "kind": "heavy", "force": 5.0, "radial": true},
		{"radius": 4.3, "arc": 360, "damage": 60, "kind": "knockdown", "force": 9.0, "radial": true, "fx": "wave",
			"stop": true}]},
	# Break the Door: the boot, then the axe through whatever is left standing
	"atk6": {"cancel": 0.86, "lunge": 7.5, "lunge_t": 0.24, "hits": [
		{"radius": 2.7, "arc": 120, "offset": 1.1, "damage": 38, "kind": "heavy", "force": 7.0, "guard_break": true,
			"with": "boot"},
		{"special": "axe", "radius": 4.0, "arc": 150, "offset": 1.4, "damage": 96, "kind": "blast", "lift": 7.0,
			"force": 10.0, "guard_break": true, "fx": "wave", "stop": true}]},
	# Through the Roof: a run-up, a leap, all of him behind the blade
	"atk7": {"cancel": 1.0, "lunge": 8.0, "lunge_t": 0.62, "lunge_from": 0.14, "hits": [
		{"special": "axe", "radius": 5.6, "arc": 360, "offset": 1.6, "damage": 152, "kind": "blast", "lift": 9.0,
			"force": 11.0, "radial": true, "guard_break": true, "fx": "quake", "stop": true}]},
	# Fire Axe: up from the ground, through a shield if there is one
	"charge1": {"cancel": 0.74, "lunge": 3.5, "lunge_t": 0.35, "armor": true, "hits": [
		{"special": "axe", "radius": 3.9, "arc": 150, "offset": 0.8, "damage": 72, "kind": "launch", "lift": 11.5,
			"force": 2.5, "guard_break": true, "fx": "small_wave", "stop": true}]},
	# Water Cannon: across the whole front from right to left; whoever the water reaches goes down
	"charge2": {"cancel": 1.26, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "jet", "damage": 92, "kind": "knockdown", "force": 11.5, "guard_break": true, "water": true,
			"times": 6}]},
	# Wet Powder: the nozzle opened wide and up into the air, once all the way round
	"charge3": {"cancel": 1.24, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "rain", "radius": 10.5, "damage": 46, "kind": "heavy", "force": 7.0, "guard_break": true,
			"water": true, "times": 6}]},
	# Clear the Way: three turns with the axe at arm's length, and a chop to end it
	"charge4": {"cancel": 1.3, "lunge": 1.8, "lunge_t": 1.0, "armor": true, "hits": [
		{"radius": 4.2, "arc": 360, "damage": 24, "kind": "light", "force": 2.0, "radial": true, "guard_break": true,
			"times": 6},
		{"special": "axe", "radius": 4.8, "arc": 360, "offset": 0.8, "damage": 76, "kind": "blast", "lift": 7.0,
			"force": 11.0, "radial": true, "guard_break": true, "fx": "wave", "stop": true}]},
	# Burst Main: the pick goes through the cobbles into the pipe; it bursts at his feet, and on and on down the street
	"charge5": {"cancel": 1.2, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "geyser", "radius": 2.7, "damage": 112, "kind": "blast", "lift": 12.0, "force": 3.0,
			"guard_break": true, "water": true, "times": 5}]},
	# Water Lift: up over their heads on the jet, down again behind the axe
	"charge6": {"cancel": 1.5, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "lift", "radius": 4.8, "arc": 360, "damage": 34, "kind": "knockdown", "force": 4.0, "radial": true,
			"guard_break": true, "water": true, "times": 2},
		{"special": "axe", "radius": 6.4, "arc": 360, "offset": 1.0, "damage": 138, "kind": "blast", "lift": 10.0,
			"force": 12.0, "radial": true, "guard_break": true, "fx": "quake", "stop": true},
		{"special": "ring", "radius": 8.5, "arc": 360, "offset": 1.0, "damage": 48, "kind": "launch", "lift": 8.0,
			"force": 7.0, "radial": true, "guard_break": true, "water": true}]},
	# Full Pressure: both ends of the valve open; a straight jet that no row stands up to
	"charge7": {"cancel": 1.66, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "jet", "damage": 32, "kind": "heavy", "force": 7.0, "guard_break": true, "water": true, "times": 8},
		{"special": "burst", "range": 14.5, "damage": 150, "kind": "blast", "lift": 7.5, "force": 19.0,
			"guard_break": true, "water": true, "stop": true}]},
	"musou": {"cancel": 9.0, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "hydrant", "radius": 9.0, "arc": 360, "damage": 88, "kind": "launch", "lift": 10.5, "force": 2.0,
			"radial": true, "guard_break": true, "water": true, "times": 5}]},
}

const UNLOCKS := [[1, "light", 4], [1, "charge", 3], [3, "charge", 4], [5, "light", 5], [7, "charge", 5],
	[9, "light", 6], [11, "charge", 6], [14, "light", 7], [20, "charge", 7]]

const MOVE_NAMES := {"charge1": "Fire Axe", "charge2": "Water Cannon", "charge3": "Wet Powder",
	"charge4": "Clear the Way", "charge5": "Burst Main", "charge6": "Water Lift", "charge7": "Full Pressure",
	"atk6": "Break the Door", "atk7": "Through the Roof"}

const DESC := {
	"charge1": "Fire Axe: a slow, heavy cut from below. It splits shields in two and launches whoever held them.",
	"charge2": "Water Cannon: the jet sweeps the whole front from right to left, some 12 m far, and rolls whole rows off their feet.",
	"charge3": "Wet Powder: it rains on everyone within 10 m. For the next ten seconds their rifles only click and flamethrowers go out.",
	"charge4": "Clear the Way: three turns with the long axe and a chop to end it.",
	"charge5": "Burst Main: he breaks the pipe under the street. Five fountains, one behind the other, throw everybody up.",
	"charge6": "Water Lift: the jet carries him up over the crowd and drives it back, then he comes down behind the axe.",
	"charge7": "Full Pressure: a straight jet, 14 m long, that pushes a whole column down the street. Move to swing it.",
	"atk6": "Break the Door: the boot first, then the axe.",
	"atk7": "Through the Roof: a run-up, a leap, and all of him behind the blade.",
}

const COMBO := "Wide, slow cuts with the long axe. Few blows, but every one of them counts."

const OWN := [
	[[], "Soaked", "Whoever his water hits is soaked for about ten seconds: rifles, machine guns and grenades fail, flamethrowers go out in steam."],
	[[], "Thirty Years of Fire", "Fire does him little harm, and his water puts it out: burning petrol, burning houses."],
]

const FURY := "Splits the main under the street and pumps it open: fountains rise all round him, throw everybody up again and again, soak them, put out every fire near by and end in one great burst."

const OUTFITS := [
	["Fire Chief", {}],
	["Harbour Brigade", {"main": Color(0.47, 0.39, 0.26), "second": Color(0.2, 0.17, 0.14),
		"accent": Color(0.13, 0.28, 0.4)}],
	["Night Shift", {"main": Color(0.1, 0.105, 0.115), "second": Color(0.25, 0.25, 0.26),
		"accent": Color(0.8, 0.58, 0.14)}],
	["Chief of the Free City", {"main": Color(0.44, 0.065, 0.06), "second": Color(0.13, 0.125, 0.13),
		"accent": Color(0.88, 0.7, 0.28)}],
]

const CARD := {"name": "AUGUST BRAND", "title": "the Fire Chief",
	"short": "His axe splits shields, his hose sweeps whole rows off their feet. Nobody he has soaked fires a shot.",
	"text": "Thirty years at the head of Kaldor's fire brigade. When the workers' quarter burned, the Directorate told him to let it burn; he rang the bell and drove out. His axe is slow and splits shields, his hose sweeps whole rows off their feet, and nobody he has soaked fires a shot.",
	"stats": [2, 5, 4, 4]}

const LINES := {
	"kaldor": [["player", "Thirty years I have put out other people's fires. Tonight I ask who lit them."]],
	"foundry": [["player", "Every furnace in there has had my brigade in it. They know the sound of my bell."]],
	"prison": [["player", "Four times I reported this place: no fire exits. Tonight I make one."]],
	"radio": [["player", "All that wire, and not one bucket of water. Let me help them out."]],
	"harbour": [["player", "All the water anybody could wish for, and still they brought fire. I'll have a word with that ship."]],
	"dam": [["player", "I've brought water to fires all my life. Never a whole lake to a city that isn't burning. That wall holds, do you hear me?"]],
	"foundry_boss": [["player", "Three letters I wrote you about these furnace doors, Brask. Now I'm here in person."]],
	"kaldor_boss": [["player", "You let the workers' quarter burn, Vorn. I've come about the fire."]],
	"ending": [["player", "Fire's out. Best news I ever had for this city."]],
}
