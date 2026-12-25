extends RefCounted
## Radek Wolny, "the Houndmaster": the kennel master of Blackwater Prison, a chain five metres long, and Nine (RadekKit,
## Hound).

const SHEET := {"model": "radek", "name": "Radek Wolny", "title": "the Houndmaster", "hp": 1400.0, "speed": 7.5,
	"weight": 2.4, "crit": 0.1, "radius": 0.45,
	"combo": ["atk1", "atk2", "atk3", "atk4", "atk5", "atk6", "atk7"],
	"charge_for": ["charge1", "charge2", "charge3", "charge4", "charge5", "charge6", "charge7"], "power_from": 99,
	"steer": ["musou", "charge3", "charge4"], "trail": [0.0, 0.0], "trail_bones": ["chain_17", "chain_20"],
	"musou_name": "THE PACK!", "musou_final": {"radius": 9.5, "damage": 310.0}}

## "special" entries are done by RadekKit. "clear": whoever stands behind a wall is out of the chain's reach.
const ATK := {
	"atk1": {"cancel": 0.33, "lunge": 3.5, "lunge_t": 0.2, "lunge_from": 0.05, "hits": [
		{"radius": 5.0, "arc": 130, "offset": 0.4, "damage": 25, "kind": "light", "force": 2.5, "clear": true}]},
	"atk2": {"cancel": 0.32, "lunge": 3.5, "lunge_t": 0.2, "lunge_from": 0.05, "hits": [
		{"radius": 5.0, "arc": 130, "offset": 0.4, "damage": 25, "kind": "light", "force": 2.5, "clear": true}]},
	"atk3": {"cancel": 0.42, "lunge": 3.5, "lunge_t": 0.28, "lunge_from": 0.1, "hits": [
		{"radius": 5.3, "arc": 62, "offset": 0.4, "damage": 46, "kind": "heavy", "force": 4.0, "fx": "small_wave",
			"clear": true}]},
	# low, once all the way round: it takes their feet away
	"atk4": {"cancel": 0.58, "lunge": 2.0, "lunge_t": 0.26, "lunge_from": 0.08, "hits": [
		{"radius": 5.2, "arc": 360, "damage": 31, "kind": "knockdown", "force": 4.0, "radial": true, "clear": true}]},
	"atk5": {"cancel": 0.68, "lunge": 4.0, "lunge_t": 0.46, "lunge_from": 0.08, "hits": [
		{"radius": 5.2, "arc": 120, "offset": 0.4, "damage": 27, "kind": "light", "force": 2.0, "clear": true},
		{"radius": 5.2, "arc": 120, "offset": 0.4, "damage": 37, "kind": "heavy", "force": 5.0, "clear": true}]},
	# the padded arm, then the chain for those behind
	"atk6": {"cancel": 0.78, "lunge": 6.0, "lunge_t": 0.22, "lunge_from": 0.05, "hits": [
		{"radius": 2.7, "arc": 100, "offset": 0.9, "damage": 48, "kind": "heavy", "force": 6.0, "guard_break": true,
			"with": "sleeve", "clear": true},
		{"radius": 5.4, "arc": 170, "offset": 0.4, "damage": 48, "kind": "knockdown", "force": 7.0, "clear": true}]},
	# Come to Heel: round over his head, then all of it on the stones
	"atk7": {"cancel": 0.98, "lunge": 0.0, "lunge_t": 0.0, "hits": [
		{"radius": 5.6, "arc": 210, "offset": 1.2, "damage": 122, "kind": "blast", "lift": 7.5, "force": 10.0,
			"guard_break": true, "fx": "wave", "stop": true, "clear": true}]},
	"charge1": {"cancel": 0.58, "lunge": 4.0, "lunge_t": 0.3, "lunge_from": 0.1, "armor": true, "hits": [
		{"radius": 4.8, "arc": 85, "offset": 0.4, "damage": 46, "kind": "launch", "lift": 11.0, "force": 1.5,
			"guard_break": true, "fx": "small_wave", "clear": true}]},
	# "Nine, hold!"
	"charge2": {"cancel": 0.62, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "hold", "radius": 4.2, "arc": 60, "offset": 0.4, "damage": 34, "kind": "light", "force": 2.0,
			"clear": true}]},
	# Chain Sweep: all of it, three times round
	"charge3": {"cancel": 1.12, "lunge": 1.6, "lunge_t": 1.0, "armor": true, "hits": [
		{"radius": 5.6, "arc": 360, "damage": 36, "kind": "light", "force": 2.5, "radial": true, "guard_break": true,
			"clear": true, "times": 2},
		{"radius": 6.0, "arc": 360, "damage": 78, "kind": "blast", "lift": 6.5, "force": 12.0, "radial": true,
			"guard_break": true, "clear": true, "fx": "wave", "stop": true}]},
	# Hailstorm: seven lashes, faster than anyone can look
	"charge4": {"cancel": 1.5, "lunge": 2.2, "lunge_t": 1.3, "armor": true, "hits": [
		{"radius": 5.2, "arc": 95, "offset": 0.4, "damage": 25, "kind": "light", "force": 1.5, "guard_break": true,
			"clear": true, "times": 6},
		{"radius": 5.5, "arc": 110, "offset": 0.4, "damage": 84, "kind": "blast", "lift": 6.5, "force": 12.0,
			"guard_break": true, "clear": true, "stop": true}]},
	# "Nine, fetch!"
	"charge5": {"cancel": 0.68, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "fetch", "damage": 74, "kind": "knockdown", "force": 5.0}]},
	# Leash: the collar closes, whoever wears it comes along, and the padded arm waits for them
	"charge6": {"cancel": 1.06, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "leash", "range": 7.5, "width": 1.0, "damage": 40, "kind": "light", "force": 0.5, "guard_break": true},
		{"radius": 3.8, "arc": 150, "offset": 0.9, "damage": 158, "kind": "blast", "lift": 7.0, "force": 14.0,
			"guard_break": true, "with": "sleeve", "fx": "wave", "stop": true, "clear": true}]},
	# Full Length: the shock runs on where the chain ends
	"charge7": {"cancel": 1.38, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "length", "range": 10.5, "width": 2.1, "damage": 210, "kind": "blast", "lift": 8.5, "force": 9.0,
			"guard_break": true}]},
	"musou": {"cancel": 9.0, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"radius": 6.6, "arc": 360, "damage": 80, "kind": "heavy", "force": 5.0, "radial": true, "guard_break": true,
			"clear": true, "times": 5},
		{"radius": 9.5, "arc": 360, "damage": 310}]},
}

const UNLOCKS := [[1, "light", 4], [1, "charge", 3], [3, "charge", 4], [5, "light", 5], [7, "charge", 5],
	[9, "light", 6], [11, "charge", 6], [14, "light", 7], [20, "charge", 7]]

const MOVE_NAMES := {"charge1": "Rising Lash", "charge2": "Nine, Hold!", "charge3": "Chain Sweep",
	"charge4": "Hailstorm", "charge5": "Fetch", "charge6": "Leash", "charge7": "Full Length",
	"atk7": "Come to Heel"}

const DESC := {
	"charge1": "The chain comes up from the ground: launches everybody in front, even those far out.",
	"charge2": "Nine, Hold!: she pulls down the strongest enemy ahead (or the one you have locked on to) and holds them there. Held enemies take more damage. Bosses and riders she only keeps busy. After an officer, a duelist or a boss she needs nine seconds of rest.",
	"charge3": "Chain Sweep: the whole chain, three times round. Clears everything around him.",
	"charge4": "Hailstorm: six lashes crosswise, faster than anyone can look, then a hard one.",
	"charge5": "Fetch: Nine races through the crowd and knocks people over. She brings back what lies there, or finds what you need most: a ration, supplies or a banner (every 40 seconds).",
	"charge6": "Leash: the collar at the end closes round one enemy up to 7 m away and drags them in, straight on to the padded arm.",
	"charge7": "Full Length: two turns, a leap, and all of the chain on the ground. The shock runs on for 10 m.",
	"atk7": "Come to Heel: round over his head and down on the stones with all its weight.",
}

const COMBO := "Five metres of chain: long, wide lashes that keep a whole crowd away from him and his dog."

const OWN := [
	[[], "Nine", "She stays at his side, goes for whoever comes close and draws their blows. When she has had enough she lies down for a moment and comes back: nobody can kill her."],
	[[], "They Know His Voice", "He raised the regime's guard dogs. They never bite him, and those that come close change sides and fight for him for a while."],
]

const FURY := "One long whistle, and the dogs of Blackwater come: every guard dog around changes sides, six more run in, and they hunt with him for a while. He whirls the chain over his head and brings it down."

const OUTFITS := [
	["The Houndmaster", {}],
	["Kennel Master", {"main": Color(0.16, 0.19, 0.23), "second": Color(0.24, 0.23, 0.21),
		"accent": Color(0.72, 0.55, 0.2)}],
	["Deep Winter", {"main": Color(0.68, 0.66, 0.6), "second": Color(0.27, 0.31, 0.35),
		"accent": Color(0.7, 0.12, 0.1)}],
	["The Huntsman", {"main": Color(0.1, 0.16, 0.085), "second": Color(0.24, 0.18, 0.11),
		"accent": Color(0.8, 0.13, 0.09)}],
]

const CARD := {"name": "RADEK WOLNY", "title": "the Houndmaster",
	"short": "Five metres of chain that nobody gets past, and a dog that listens to you.",
	"text": "Kennel master of Blackwater Prison. He raised its guard dogs by hand; when he was told to let them loose on the runaways, he opened the kennels and the cells instead and took Nine with him. You fight as two: five metres of chain that nobody gets past, and a dog that listens to you.",
	"stats": [4, 3, 5, 3]}

const LINES := {
	"kaldor": [["player", "Easy, Nine. Yes, I smell them too. Stay close to me until I say so."]],
	"foundry": [["player", "Hot iron and coal smoke. She can't smell a thing in here. Then I'll listen for the both of us."]],
	"prison": [["player", "Twenty years I had the keys to this place. Tonight I'm only here to open doors."]],
	"radio": [["player", "They'll call us strays on every loudspeaker. Good. Strays look after each other."]],
	"harbour": [["player", "She can't stand the water, my Nine. Funny. The marines won't like it either. Stay off the edge, girl."]],
	"dam": [["player", "Look at her. Nine loves the snow. Off you go, girl - and when I whistle, you come away from the edge!"]],
	"prison_boss": [["player", "You taught them to bite, Warden. I taught them to come when I call."]],
	"ending": [["player", "The cells are empty, the kennels are empty. Come on, girl. Let's go home."]],
}
