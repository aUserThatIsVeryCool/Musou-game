extends RefCounted
## Runa Lind, "the Owl": the Directorate's best tower sniper, until she was told to shoot the woman at the microphone.
## Kills from far away and whole rows at once, and is weak up close (RunaKit).

const SHEET := {"model": "runa", "name": "Runa Lind", "title": "the Owl", "hp": 1050.0, "speed": 7.3,
	"weight": 2.0, "crit": 0.16, "radius": 0.42,
	"combo": ["atk1", "atk2", "atk3", "atk4", "atk5", "atk6", "atk7"],
	"charge_for": ["charge1", "charge2", "charge3", "charge4", "charge5", "charge6", "charge7"], "power_from": 99,
	"steer": ["musou"], "trail": [0.74, 1.24],
	"edge": {"bone": "weapon", "from": Vector3(0.0, -0.03, -0.16), "to": Vector3(0.0, -0.04, -0.35)},
	"musou_name": "FORTY-ONE!", "musou_final": {"radius": 10.0, "damage": 330.0, "clear": true}}

## "special" entries are done by RunaKit. "shot" goes through `pierce` soldiers; the numbers are for a shot from 8 m: from
## farther away it does more, up close less (RunaKit.worth).
const ATK := {
	"atk1": {"cancel": 0.3, "lunge": 0.0, "lunge_t": 0.0, "hits": [
		{"special": "shot", "range": 24.0, "width": 1.1, "pierce": 3, "damage": 34, "kind": "light", "force": 4.0}]},
	"atk2": {"cancel": 0.34, "lunge": 0.0, "lunge_t": 0.0, "hits": [
		{"special": "shot", "spread": true, "range": 24.0, "width": 1.1, "pierce": 3, "damage": 36, "kind": "light",
			"force": 4.0}]},
	# the bayonet, for whoever has come too close: it pushes them away
	"atk3": {"cancel": 0.34, "lunge": 2.5, "lunge_t": 0.16, "lunge_from": 0.04, "hits": [
		{"radius": 3.3, "arc": 200, "offset": 0.4, "damage": 40, "kind": "heavy", "force": 11.0}]},
	"atk4": {"cancel": 0.42, "lunge": 0.0, "lunge_t": 0.0, "hits": [
		{"special": "shot", "range": 24.0, "width": 1.5, "pierce": 5, "damage": 44, "kind": "launch", "lift": 8.5,
			"force": 4.0}]},
	# a leap back with a shot in it
	"atk5": {"cancel": 0.56, "lunge": 0.0, "lunge_t": 0.0, "hits": [
		{"special": "shot", "range": 24.0, "width": 1.5, "pierce": 5, "damage": 56, "kind": "knockdown", "force": 8.0}]},
	"atk6": {"cancel": 0.72, "lunge": 0.0, "lunge_t": 0.0, "hits": [
		{"special": "shot", "fan": 26.0, "spread": true, "range": 24.0, "width": 1.4, "pierce": 4, "damage": 54,
			"kind": "heavy", "force": 6.0},
		{"special": "shot", "fan": -26.0, "spread": true, "range": 24.0, "width": 1.4, "pierce": 4, "damage": 54,
			"kind": "heavy", "force": 6.0}]},
	# Held Breath
	"atk7": {"cancel": 0.9, "lunge": 0.0, "lunge_t": 0.0, "hits": [
		{"special": "shot", "big": true, "range": 32.0, "width": 2.0, "pierce": 14, "damage": 150, "kind": "blast",
			"lift": 7.0, "force": 13.0, "guard_break": true, "stop": true}]},
	# Talon
	"charge1": {"cancel": 0.56, "lunge": 4.0, "lunge_t": 0.26, "lunge_from": 0.1, "armor": true, "hits": [
		{"radius": 3.4, "arc": 160, "offset": 0.8, "damage": 46, "kind": "launch", "lift": 11.0, "force": 2.0,
			"guard_break": true, "fx": "small_wave"}]},
	# Through and Through: one shot, one whole row
	"charge2": {"cancel": 0.98, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "row", "big": true, "range": 34.0, "width": 2.2, "pierce": 60, "damage": 235, "kind": "blast",
			"lift": 5.5, "force": 14.0, "guard_break": true, "stop": true}]},
	# Tripwire
	"charge3": {"cancel": 0.8, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "wire", "damage": 165}]},
	# Marked
	"charge4": {"cancel": 1.12, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "shot", "range": 28.0, "width": 1.3, "pierce": 5, "damage": 92, "kind": "heavy", "force": 4.0,
			"guard_break": true},
		{"special": "mark", "range": 30.0}]},
	# Silent Wings: over their heads, three shots straight down
	"charge5": {"cancel": 1.2, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "dive", "radius": 2.5, "arc": 360, "damage": 68, "kind": "heavy", "force": 7.0, "radial": true,
			"guard_break": true, "clear": true, "times": 2},
		{"special": "dive", "radius": 3.2, "arc": 360, "damage": 92, "kind": "blast", "lift": 7.0, "force": 9.0,
			"radial": true, "guard_break": true, "clear": true}]},
	# Feather Storm: three turns with the bayonet, the cloak flying, and a shot out of the last
	"charge6": {"cancel": 1.2, "lunge": 2.0, "lunge_t": 0.8, "armor": true, "hits": [
		{"radius": 3.9, "arc": 360, "damage": 38, "kind": "light", "force": 3.0, "radial": true, "guard_break": true,
			"times": 2},
		{"radius": 4.2, "arc": 360, "damage": 50, "kind": "knockdown", "force": 10.0, "radial": true, "guard_break": true,
			"fx": "small_wave"},
		{"special": "shot", "big": true, "range": 28.0, "width": 2.0, "pierce": 14, "damage": 140, "kind": "blast",
			"lift": 7.0, "force": 13.0, "guard_break": true, "stop": true}]},
	# Helmet to Helmet: one bullet, from one to the next
	"charge7": {"cancel": 1.3, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"special": "chain", "range": 30.0, "next": 7.5, "count": 16, "damage": 176, "kind": "blast", "lift": 5.0,
			"force": 9.0, "guard_break": true}]},
	# Forty-One: `again`: what a second shot at the same one is worth
	"musou": {"cancel": 9.0, "lunge": 0.0, "lunge_t": 0.0, "armor": true, "hits": [
		{"range": 28.0, "width": 1.0, "pierce": 3, "damage": 310, "again": 0.055, "kind": "heavy", "force": 8.0,
			"guard_break": true}]},
}

const UNLOCKS := [[1, "light", 4], [1, "charge", 3], [3, "charge", 4], [5, "light", 5], [7, "charge", 5],
	[9, "light", 6], [11, "charge", 6], [14, "light", 7], [20, "charge", 7]]

const MOVE_NAMES := {"charge1": "Talon", "charge2": "Through and Through", "charge3": "Tripwire", "charge4": "Marked",
	"charge5": "Silent Wings", "charge6": "Feather Storm", "charge7": "Helmet to Helmet", "atk7": "Held Breath"}

const DESC := {
	"charge1": "The bayonet comes up from below: launches the soldiers in front and breaks guards.",
	"charge2": "Through and Through: one shot goes through a whole row, however long. She picks the longest row ahead herself.",
	"charge3": "Tripwire: a wire, a grenade, and a leap back. Whoever runs after her sets it off. Up to three at a time.",
	"charge4": "Marked: for 12 seconds all comrades nearby go for one enemy, unseen friends shoot from the roofs, and every blow hurts more. Lock on to choose who.",
	"charge5": "Silent Wings: leaps over their heads and fires three shots straight down. Nothing can touch her in the air.",
	"charge6": "Feather Storm: three turns with the bayonet, then a shot that blasts a row away.",
	"charge7": "Helmet to Helmet: one bullet jumps from soldier to soldier, up to 16 of them.",
	"atk7": "Held Breath: a heavy shot through everyone in line, 32 m far.",
}

const COMBO := "Aimed shots that go through several soldiers, with a slash and a leap back to keep them off her."

const OWN := [
	[[], "Steady Breath", "Her shots do a third more harm beyond 14 m, and a quarter less up close. Keep them away from her."],
	[[], "Forty-One Notches", "She scratches a notch out of her rifle for every officer and boss she brings down herself. Each one makes all her shots a little stronger, for good."],
]

const FURY := "Time nearly stands still, and every press of Attack is a shot at somebody else. Forty in five seconds if you are quick; the forty-first is for everyone still standing."

const OUTFITS := [
	["Tawny Owl", {}],
	["Snowy Owl", {"main": Color(0.74, 0.73, 0.69), "second": Color(0.36, 0.38, 0.41), "accent": Color(0.62, 0.1, 0.09)}],
	["Barn Owl", {"main": Color(0.62, 0.40, 0.17), "second": Color(0.52, 0.43, 0.32), "accent": Color(0.90, 0.86, 0.76)}],
	["Night of the Eagle Owl", {"main": Color(0.115, 0.115, 0.135), "second": Color(0.27, 0.06, 0.06),
		"accent": Color(0.90, 0.66, 0.22)}],
]

const CARD := {"name": "RUNA LIND", "title": "the Owl",
	"short": "Shoots whole rows from far away and strings tripwires behind her. Weak up close.",
	"text": "The Directorate's best tower sniper, until they told her to shoot the woman at the microphone. There are 41 notches in her rifle, and she scratches one out for every officer. She shoots whole rows from far away, strings tripwires for whoever comes after her, and marks the one everybody should go for. Up close she is weak.",
	"stats": [3, 4, 5, 2]}

const LINES := {
	"kaldor": [["player", "Forty-one notches in this stock. Tonight I start counting backwards."]],
	"foundry": [["player", "I watched this gate through a scope for three winters. I know when they blink."]],
	"prison": [["player", "From that tower I was told: shoot whatever runs. Run tonight. I have you covered."]],
	"radio": [["player", "I had her in my sights, right at that microphone. I never pulled the trigger. Let her speak."]],
	"harbour": [["player", "Clear air, hardly any wind, and a view right out to the horizon. They should have come at night."]],
	"dam": [["player", "Thin air, hard light, snow that keeps every footprint. I grew up in weather like this. They didn't."]],
	"radio_boss": [["player", "You gave me an order, Colonel: the woman at the microphone. She's still talking."]],
	"kaldor_boss": [["player", "Forty-one notches, Marshal. Every one of them was your order."]],
	"ending": [["player", "No notch for him. I sanded the stock down this morning. It's only a piece of wood now."]],
}
