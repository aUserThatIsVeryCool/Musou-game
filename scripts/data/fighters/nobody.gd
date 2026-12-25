extends RefCounted
## No. 307, "the Nobody": one of the thousand soldiers everyone else knocks down. Rifle and bayonet, straight and quick,
## and a coat the regime cannot tell from its own (NobodyKit).

const SHEET := {"model": "nobody", "name": "No. 307", "title": "the Nobody", "hp": 1300.0, "speed": 7.5,
	"weight": 2.4, "crit": 0.14, "radius": 0.45,
	"combo": ["atk1", "atk2", "atk3", "atk4", "atk5", "atk6", "atk7"],
	"charge_for": ["charge1", "charge2", "charge3", "charge4", "charge5", "charge6", "charge7"], "power_from": 99,
	"steer": ["musou", "charge2", "charge4", "atk6"], "trail": [0.55, 1.04],
	"edge": {"bone": "weapon", "from": Vector3(0.0, -0.05, -0.20), "to": Vector3(0.0, -0.06, -0.40)},
	"musou_name": "MUTINY!", "musou_final": {"radius": 9.5, "damage": 340.0}}

## "special" entries are done by NobodyKit; "shot" is a rifle shot that goes through `pierce` soldiers.
const ATK := {
	"atk1": {"cancel": 0.26, "lunge": 5.5, "lunge_t": 0.16, "hits": [
		{"radius": 3.0, "arc": 70, "offset": 1.7, "damage": 38, "kind": "light", "force": 3.0}]},
	"atk2": {"cancel": 0.28, "lunge": 3.5, "lunge_t": 0.18, "hits": [
		{"radius": 3.4, "arc": 200, "offset": 0.4, "damage": 34, "kind": "light", "force": 2.5}]},
	"atk3": {"cancel": 0.3, "lunge": 4.5, "lunge_t": 0.18, "hits": [
		{"radius": 3.1, "arc": 170, "offset": 0.7, "damage": 42, "kind": "heavy", "force": 5.0, "with": "butt"}]},
	"atk4": {"cancel": 0.38, "lunge": 3.5, "lunge_t": 0.24, "hits": [
		{"radius": 3.4, "arc": 130, "offset": 0.9, "damage": 52, "kind": "heavy", "force": 5.0, "fx": "small_wave"}]},
	"atk5": {"cancel": 0.54, "lunge": 7.0, "lunge_t": 0.4, "hits": [
		{"radius": 3.2, "arc": 80, "offset": 1.8, "damage": 34, "kind": "light", "force": 2.0},
		{"radius": 3.6, "arc": 80, "offset": 1.9, "damage": 48, "kind": "launch", "lift": 8.5, "force": 3.0}]},
	"atk6": {"cancel": 0.66, "lunge": 3.0, "lunge_t": 0.5, "hits": [
		{"radius": 3.7, "arc": 360, "damage": 27, "kind": "light", "force": 2.5, "radial": true, "with": "butt"},
		{"radius": 3.7, "arc": 360, "damage": 27, "kind": "light", "force": 2.5, "radial": true, "with": "butt"},
		{"radius": 4.2, "arc": 360, "damage": 52, "kind": "knockdown", "force": 9.0, "radial": true, "with": "butt",
			"fx": "small_wave", "stop": true}]},
	# Last Round: the bayonet to the hilt, then the shot that frees it
	"atk7": {"cancel": 0.86, "lunge": 7.5, "lunge_t": 0.2, "hits": [
		{"radius": 3.4, "arc": 80, "offset": 1.8, "damage": 58, "kind": "heavy", "force": 1.0, "guard_break": true},
		{"special": "shot", "sound": "rifle_shot", "range": 22.0, "width": 1.1, "pierce": 8, "damage": 128, "kind": "blast",
			"lift": 6.0, "force": 13.0, "guard_break": true, "stop": true}]},
	"charge1": {"cancel": 0.58, "lunge": 4.0, "lunge_t": 0.3, "lunge_from": 0.08, "armor": true, "hits": [
		{"radius": 3.5, "arc": 160, "offset": 0.8, "damage": 48, "kind": "launch", "lift": 11.0, "force": 2.0,
			"guard_break": true, "with": "butt", "fx": "small_wave"}]},
	# Bayonet Drill: six straight thrusts as fast as he can, then a long lunge
	"charge2": {"cancel": 1.24, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"radius": 3.0, "arc": 100, "offset": 2.0, "damage": 23, "kind": "light", "force": 1.5, "guard_break": true,
			"times": 6},
		{"radius": 4.2, "arc": 100, "offset": 2.3, "damage": 82, "kind": "blast", "lift": 6.5, "force": 14.0,
			"guard_break": true, "fx": "wave", "stop": true}]},
	# Stick Grenade: lands where the crowd is thickest
	"charge3": {"cancel": 0.72, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "grenade", "radius": 5.0, "damage": 108}]},
	# Trench Sweep: the rifle swung by its barrel, four times round, then straight down
	"charge4": {"cancel": 1.24, "lunge": 2.0, "lunge_t": 0.9, "armor": true, "hits": [
		{"radius": 3.9, "arc": 360, "damage": 31, "kind": "light", "force": 2.0, "radial": true, "guard_break": true,
			"with": "butt", "times": 4},
		{"radius": 4.8, "arc": 360, "offset": 0.8, "damage": 70, "kind": "blast", "lift": 7.0, "force": 11.0,
			"radial": true, "guard_break": true, "with": "butt", "fx": "wave", "stop": true}]},
	# Five Rounds: a full clip, each shot through one man and into the next
	"charge5": {"cancel": 1.4, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "shot", "sound": "rifle_shot", "spread": true, "range": 26.0, "width": 0.8, "pierce": 4, "damage": 62,
			"kind": "heavy", "force": 5.0, "guard_break": true, "times": 4},
		{"special": "shot", "sound": "rifle_shot", "range": 26.0, "width": 1.1, "pierce": 8, "damage": 98, "kind": "blast",
			"lift": 6.0, "force": 12.0, "guard_break": true, "stop": true}]},
	# Over the Top: about 9 m at a run with the bayonet levelled
	"charge6": {"cancel": 0.96, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "rush", "radius": 2.3, "arc": 360, "offset": 1.0, "damage": 88, "kind": "heavy", "force": 7.0,
			"guard_break": true},
		{"radius": 4.6, "arc": 200, "offset": 1.2, "damage": 84, "kind": "blast", "lift": 7.0, "force": 13.0,
			"guard_break": true, "fx": "wave", "stop": true}]},
	# Bundle Charge: seven grenades tied together
	"charge7": {"cancel": 1.24, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "bundle", "radius": 8.4, "damage": 205}]},
	"musou": {"cancel": 9.0, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "call", "times": 3},
		{"special": "volley", "radius": 17.0, "arc": 110, "damage": 195, "kind": "heavy", "force": 6.0, "guard_break": true,
			"times": 2}]},
}

const UNLOCKS := [[1, "light", 4], [1, "charge", 3], [3, "charge", 4], [5, "light", 5], [7, "charge", 5],
	[9, "light", 6], [11, "charge", 6], [14, "light", 7], [20, "charge", 7]]

const MOVE_NAMES := {"charge1": "Butt Stroke", "charge2": "Bayonet Drill", "charge3": "Stick Grenade",
	"charge4": "Trench Sweep", "charge5": "Five Rounds", "charge6": "Over the Top", "charge7": "Bundle Charge",
	"atk7": "Last Round"}

const DESC := {
	"charge1": "Brings the rifle butt up under their chins: launches the soldiers in front and breaks guards.",
	"charge2": "Bayonet Drill: six quick thrusts straight ahead, just as they taught him, then a long lunge.",
	"charge3": "Stick Grenade: lands where the crowd ahead is thickest. It does nothing to his own side.",
	"charge4": "Trench Sweep: swings the rifle round by its barrel, four times, and brings it down.",
	"charge5": "Five Rounds: a full clip, each shot through one soldier and into the next. Walls stop it.",
	"charge6": "Over the Top: runs about 9 m with the bayonet levelled, through everyone in the way.",
	"charge7": "Bundle Charge: seven grenades tied together. Nobody within 8 m stays on their feet.",
	"atk7": "Last Round: the bayonet goes in, and a shot blasts the whole row behind away.",
}

const COMBO := "Quick, straight thrusts with a long reach, and the rifle butt for whoever stands beside them."

const OWN := [
	[[], "One of Them", "Stand still for a moment: in that coat and mask the soldiers lose you among their own. Dogs, officers close by and bosses do not."],
	[["guard"], "Marching Along", "While they have lost you, hold Guard and walk: you pass through their ranks and searchlights unseen. The first blow out of the ranks does more than double the damage."],
]

const FURY := "Lifts the rifle and calls: up to eight soldiers nearby tie on a red cloth and change sides. They fire two volleys with him, then fight on for a while."

const OUTFITS := [
	["The Nobody", {}],
	["Winter Front", {"main": Color(0.62, 0.61, 0.56), "second": Color(0.3, 0.31, 0.3),
		"accent": Color(0.66, 0.1, 0.09)}],
	["Blackwater Guard", {"main": Color(0.115, 0.125, 0.15), "second": Color(0.2, 0.19, 0.18),
		"accent": Color(0.75, 0.55, 0.16)}],
	["First of the Mutiny", {"main": Color(0.46, 0.07, 0.075), "second": Color(0.14, 0.13, 0.13),
		"accent": Color(0.88, 0.68, 0.24)}],
]

const CARD := {"name": "NO. 307", "title": "the Nobody",
	"short": "Hides among the enemy and strikes from inside. His Fury brings his old company over to your side.",
	"text": "One of the thousand soldiers you knock down. He was told to burn the letters of the dead, read one, and tore off his badge. Stand still and they lose you among their own; march through their ranks and strike from inside. Bayonet, rifle and grenades, and a Fury that brings his old company over to your side.",
	"stats": [4, 3, 4, 3]}

const LINES := {
	"kaldor": [["player", "Nobody ever asked my name. Good. Tonight nobody will see me coming."]],
	"foundry": [["player", "I stood guard at this gate for two winters. They still leave the key under the same brick."]],
	"prison": [["player", "I carried the letters out of here. To the stove. Tonight the people who wrote them walk out."]],
	"radio": [["player", "They read out numbers on that radio, never names. Let's change the programme."]],
	"harbour": [["player", "Somebody over there counts the men who get off the boats. Nobody counts the ones who don't."]],
	"dam": [["player", "Four hundred men under that wall. I carried the list once. No names on it, only numbers. That's how I know it's true."]],
	"dam_boss": [["player", "You reckoned us in cubic metres, Engineer. I was number three hundred and seven."]],
	"prison_boss": [["player", "I burned their letters for you, Warden. The last one I read."]],
	"kaldor_boss": [["player", "I saluted you every morning for two years, Marshal. You never once looked down."]],
	"ending": [["citizen", "You there, with the number on your helmet! We're writing down everyone who was here. What's your name?"],
		["player:No. 307", "Nobody has asked me that in four years."],
		["player:Emil Sander", "Emil. Emil Sander."]],
}

## He tells it at the very end; from then on he is not a number any more (Fighters.known_as).
const TRUE_NAME := "Emil Sander"
const TRUE_TITLE := "once No. 307"
