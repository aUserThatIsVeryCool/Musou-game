class_name Player
extends Unit
## The hero, whoever is playing them: light combo, charge attacks that branch off any point of the combo,
## the Fury (musou) super attack, dodge, guard and counter, a lock-on for officers and thrown sub-weapons
## (Molotov, smoke grenade, dynamite, signal flare). The fighter's level (Progression) sets health, attack
## and how much of the combo and charge list is unlocked.
## What they do is up to their `hands`: the player's buttons (Hands), or the head of the second fighter while the player has
## the other one (PartnerMind). Two of them make a pair: see Duo.
## The first four fighters (Mara, Tomas, Vesna, Ivo) have their tables here; the others bring a data file and
## a kit with what only they can do (see Fighters and FighterKit).

signal fury_changed(value: float, max_value: float)
signal hp_changed(value: float, max_value: float)
signal regen_changed(on: bool)
signal lock_changed(target: Unit)
signal sub_changed(selected: String, counts: Dictionary)
signal xp_changed(level: int, into: int, needed: int)
signal leveled_up(level: int, unlocks: Array)
signal floored                   # knocked off their feet (the HUD teaches the quick rise)
signal fell(who: Player)         # out of the fight for a while: the other one of the two goes on (Duo)

const FURY_MAX := 100.0
const CALM_DELAY := 7.0      # seconds out of combat before wounds start to close
const REGEN_RATE := 0.02     # share of max HP healed per second once fully recovering
const CALM_RADIUS := 9.0     # a hostile soldier this close keeps you in combat
const LOCK_RANGE := 32.0
const COUNTER_WINDOW := 0.8  # seconds after a block (longer after an evade) in which Attack counters
# Getting out of chain stuns (see _stun_guard): stun time counts into a meter (time knocked down or in
# the air at half weight) that drains while the hero is free. When it fills, the hero breaks free with a
# shove and stands steady for a moment: blows still hurt but no longer stagger or floor them.
const BREAK_AT := 1.6        # weighted seconds of stun that make the hero break free
const BREAK_DRAIN := 0.45    # how fast the meter drains per second while the hero can act
const STEADY_TIME := 1.8     # seconds the hero can't be staggered after breaking free
const BREAK_RADIUS := 3.6    # soldiers this close are shoved away
const DODGE_OUT_AT := 0.14   # this far into a stagger, Dodge cancels it...
const DODGE_OUT_CD := 1.2    # ...once in this many seconds
const QUICK_RISE_AT := 0.3   # this long after hitting the ground, Dodge or Attack gets the hero up at once
const AIR_LIFTS := 2         # blows that can keep a hero in the air before they just fall

const _AUGUST := preload("res://scripts/data/fighters/august.gd")
const _HALINA := preload("res://scripts/data/fighters/halina.gd")
const _NOBODY := preload("res://scripts/data/fighters/nobody.gd")
const _RADEK := preload("res://scripts/data/fighters/radek.gd")
const _RUNA := preload("res://scripts/data/fighters/runa.gd")

## Character sheets (see Game.character).
const CHARS := {
	"mara": {"model": "hero", "name": "Mara Kade", "title": "the Red Banner", "hp": 1400.0, "speed": 7.6,
		"weight": 2.5, "crit": 0.12, "combo": ["atk1", "atk2", "atk3", "atk4", "atk5", "atk6", "atk7"],
		"charge_for": ["charge1", "charge2", "charge3", "charge4", "charge3", "charge4", "charge5"], "power_from": 4,
		"steer": ["musou", "charge4", "atk6", "charge2", "atk7", "charge5"], "trail": [1.15, 1.95],
		"musou_name": "REVOLUTIONARY FURY!", "musou_final": {"radius": 9.5, "damage": 260.0}},
	"tomas": {"model": "tomas", "name": "Tomas Varga", "title": "the Anvil", "hp": 1750.0, "speed": 6.9,
		"weight": 3.5, "crit": 0.16, "combo": ["atk1", "atk2", "atk3", "atk4", "atk5", "atk6"],
		"charge_for": ["charge1", "charge2", "charge3", "charge4", "charge5", "charge6"], "power_from": 99,
		"steer": ["musou", "charge4", "charge2", "atk5"], "trail": [1.1, 1.6],
		"musou_name": "FORGE BREAKER!", "musou_final": {"radius": 10.5, "damage": 300.0}},
	"vesna": {"model": "vesna", "name": "Vesna Dray", "title": "the Wildcat", "hp": 1150.0, "speed": 8.3,
		"weight": 2.0, "crit": 0.22, "combo": ["atk1", "atk2", "atk3", "atk4", "atk5", "atk6", "atk7", "atk8"],
		"charge_for": ["charge1", "charge2", "charge3", "charge4", "charge5", "charge6", "charge5", "charge7"],
		"power_from": 5, "steer": ["musou", "charge2", "charge4", "charge5", "atk7", "charge7"], "trail": [0.1, 0.56], "trail_l": true,
		"musou_name": "WILDCAT FRENZY!", "musou_final": {"radius": 9.0, "damage": 240.0}},
	"ivo": {"model": "ivo", "name": "Ivo Raszek", "title": "the Deserter", "hp": 1300.0, "speed": 7.4,
		"weight": 2.4, "crit": 0.15, "combo": ["atk1", "atk2", "atk3", "atk4", "atk5", "atk6", "atk7"],
		"charge_for": ["charge1", "charge2", "charge3", "charge4", "charge5", "charge6", "charge7"],
		"power_from": 99, "steer": ["musou", "charge4", "charge2", "charge7", "atk7"], "trail": [0.12, 0.95],
		"musou_name": "DESERTER'S FURY!", "musou_final": {"radius": 9.5, "damage": 280.0}},
	"august": _AUGUST.SHEET,
	"halina": _HALINA.SHEET,
	"nobody": _NOBODY.SHEET,
	"radek": _RADEK.SHEET,
	"runa": _RUNA.SHEET,
}

## Sub-weapons: thrown with E / RB, chosen with 1-4, the mouse wheel or the D-pad.
const SUBS := ["molotov", "smoke", "dynamite", "flare"]
const SUB_NAMES := {"molotov": "Molotov", "smoke": "Smoke grenade", "dynamite": "Dynamite", "flare": "Signal flare"}
const SUB_START := {"molotov": 3, "smoke": 2, "dynamite": 2, "flare": 1}
const SUB_MAX := {"molotov": 5, "smoke": 3, "dynamite": 3, "flare": 2}
const THROW_DATA := {"cancel": 0.42, "hits": []}

## Per-attack data. hits[i] applies to the i-th hit frame of the animation
## (the last entry repeats). lunge = forward speed during the first lunge_t s.
const ATK_MARA := {
	"atk1": {"cancel": 0.25, "lunge": 3.5, "lunge_t": 0.16, "hits": [
		{"radius": 3.4, "arc": 210, "offset": 0.3, "damage": 30, "kind": "light", "force": 3.0}]},
	"atk2": {"cancel": 0.25, "lunge": 3.5, "lunge_t": 0.16, "hits": [
		{"radius": 3.4, "arc": 210, "offset": 0.3, "damage": 30, "kind": "light", "force": 3.0}]},
	"atk3": {"cancel": 0.32, "lunge": 7.0, "lunge_t": 0.22, "hits": [
		{"radius": 3.9, "arc": 70, "offset": 1.0, "damage": 38, "kind": "heavy", "force": 5.0}]},
	"atk4": {"cancel": 0.42, "lunge": 2.5, "lunge_t": 0.3, "hits": [
		{"radius": 3.3, "arc": 360, "damage": 26, "kind": "light", "force": 3.5, "radial": true}]},
	"atk5": {"cancel": 0.42, "lunge": 4.0, "lunge_t": 0.28, "hits": [
		{"radius": 3.6, "arc": 130, "offset": 1.2, "damage": 45, "kind": "heavy", "force": 6.0, "fx": "small_wave"}]},
	"atk6": {"cancel": 0.8, "lunge": 2.0, "lunge_t": 0.6, "hits": [
		{"radius": 3.5, "arc": 360, "damage": 22, "kind": "light", "force": 2.5, "radial": true},
		{"radius": 3.5, "arc": 360, "damage": 22, "kind": "light", "force": 2.5, "radial": true},
		{"radius": 3.5, "arc": 360, "damage": 22, "kind": "light", "force": 2.5, "radial": true},
		{"radius": 4.3, "arc": 360, "damage": 60, "kind": "knockdown", "force": 9.0, "radial": true,
			"fx": "wave", "stop": true}]},
	# Banner Breaker: leaping chop, then a shockwave that runs ~9 m forward along the ground
	"atk7": {"cancel": 0.82, "lunge": 8.0, "lunge_t": 0.4, "lunge_from": 0.1, "hits": [
		{"radius": 3.0, "arc": 140, "offset": 1.4, "damage": 60, "kind": "knockdown", "force": 7.0, "guard_break": true,
			"fx": "small_wave"},
		{"radius": 2.4, "arc": 360, "offset": 3.4, "damage": 45, "kind": "launch", "lift": 8.5, "force": 4.0,
			"guard_break": true, "fx": "small_wave"},
		{"radius": 2.4, "arc": 360, "offset": 5.2, "damage": 45, "kind": "launch", "lift": 8.5, "force": 4.0,
			"guard_break": true, "fx": "small_wave"},
		{"radius": 2.7, "arc": 360, "offset": 7.0, "damage": 65, "kind": "blast", "lift": 8.0, "force": 9.0,
			"guard_break": true, "fx": "fury_wave", "stop": true}]},
	"charge1": {"cancel": 0.6, "lunge": 4.0, "lunge_t": 0.3, "lunge_from": 0.08, "armor": true, "hits": [
		{"radius": 3.4, "arc": 140, "offset": 0.8, "damage": 42, "kind": "launch", "lift": 10.5, "force": 2.0,
			"guard_break": true, "fx": "small_wave"}]},
	"charge2": {"cancel": 0.95, "lunge": 2.5, "lunge_t": 0.8, "armor": true, "hits": [
		{"radius": 4.2, "arc": 60, "offset": 1.0, "damage": 19, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 4.2, "arc": 60, "offset": 1.0, "damage": 19, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 4.2, "arc": 60, "offset": 1.0, "damage": 19, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 4.2, "arc": 60, "offset": 1.0, "damage": 19, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 4.2, "arc": 60, "offset": 1.0, "damage": 19, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 4.4, "arc": 70, "offset": 1.0, "damage": 45, "kind": "heavy", "force": 8.0, "guard_break": true,
			"stop": true}]},
	"charge3": {"cancel": 0.85, "lunge": 5.5, "lunge_t": 0.5, "lunge_from": 0.12, "armor": true, "hits": [
		{"radius": 5.2, "arc": 360, "launch_arc": 220, "damage": 70, "kind": "launch", "lift": 8.5, "force": 6.0,
			"radial": true, "guard_break": true, "fx": "wave", "stop": true}]},
	"charge4": {"cancel": 1.15, "lunge": 1.5, "lunge_t": 1.0, "armor": true, "hits": [
		{"radius": 3.7, "arc": 360, "damage": 22, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.7, "arc": 360, "damage": 22, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.7, "arc": 360, "damage": 22, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.7, "arc": 360, "damage": 22, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.7, "arc": 360, "damage": 22, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.7, "arc": 360, "damage": 22, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 4.5, "arc": 360, "damage": 50, "kind": "blast", "lift": 7.0, "force": 11.0, "radial": true,
			"guard_break": true, "fx": "wave", "stop": true}]},
	# Banner Storm: a rising spiral of six spinning cuts that carries the crowd up, then a diving slam
	"charge5": {"cancel": 1.42, "lunge": 2.0, "lunge_t": 0.9, "armor": true, "hits": [
		{"radius": 3.8, "arc": 360, "damage": 24, "kind": "launch", "lift": 7.5, "force": 1.5, "radial": true,
			"guard_break": true},
		{"radius": 3.8, "arc": 360, "damage": 24, "kind": "launch", "lift": 7.5, "force": 1.5, "radial": true,
			"guard_break": true},
		{"radius": 3.8, "arc": 360, "damage": 24, "kind": "launch", "lift": 7.5, "force": 1.5, "radial": true,
			"guard_break": true},
		{"radius": 3.8, "arc": 360, "damage": 24, "kind": "launch", "lift": 7.5, "force": 1.5, "radial": true,
			"guard_break": true},
		{"radius": 3.8, "arc": 360, "damage": 24, "kind": "launch", "lift": 7.5, "force": 1.5, "radial": true,
			"guard_break": true},
		{"radius": 3.8, "arc": 360, "damage": 24, "kind": "launch", "lift": 7.5, "force": 1.5, "radial": true,
			"guard_break": true},
		{"radius": 5.0, "arc": 360, "damage": 85, "kind": "blast", "lift": 5.0, "force": 12.0, "radial": true,
			"guard_break": true, "fx": "wave", "stop": true}]},
	"musou": {"cancel": 9.0, "lunge": 2.5, "lunge_t": 2.0, "armor": true, "hits": [
		{"radius": 5.2, "arc": 360, "damage": 48, "kind": "launch", "lift": 5.0, "force": 2.0, "radial": true,
			"guard_break": true, "fx": "fury"},
		{"radius": 5.2, "arc": 360, "damage": 48, "kind": "light", "lift": 5.0, "force": 2.0, "radial": true,
			"guard_break": true, "fx": "fury"}]},
}

## Vesna Dray's twin machetes: a long, fast combo of small hits that crit often.
const ATK_VESNA := {
	"atk1": {"cancel": 0.2, "lunge": 4.0, "lunge_t": 0.14, "hits": [
		{"radius": 3.1, "arc": 200, "offset": 0.3, "damage": 22, "kind": "light", "force": 2.5}]},
	"atk2": {"cancel": 0.2, "lunge": 4.0, "lunge_t": 0.14, "hits": [
		{"radius": 3.1, "arc": 200, "offset": 0.3, "damage": 22, "kind": "light", "force": 2.5}]},
	"atk3": {"cancel": 0.3, "lunge": 5.0, "lunge_t": 0.2, "hits": [
		{"radius": 3.3, "arc": 160, "offset": 0.5, "damage": 17, "kind": "light", "force": 2.0},
		{"radius": 3.3, "arc": 160, "offset": 0.5, "damage": 21, "kind": "light", "force": 3.0}]},
	"atk4": {"cancel": 0.3, "lunge": 3.0, "lunge_t": 0.22, "hits": [
		{"radius": 3.4, "arc": 360, "damage": 24, "kind": "light", "force": 3.5, "radial": true}]},
	"atk5": {"cancel": 0.42, "lunge": 6.0, "lunge_t": 0.3, "hits": [
		{"radius": 3.6, "arc": 60, "offset": 1.0, "damage": 15, "kind": "light", "force": 1.5},
		{"radius": 3.6, "arc": 60, "offset": 1.0, "damage": 15, "kind": "light", "force": 1.5},
		{"radius": 3.8, "arc": 70, "offset": 1.0, "damage": 22, "kind": "heavy", "force": 4.5}]},
	"atk6": {"cancel": 0.46, "lunge": 7.0, "lunge_t": 0.26, "lunge_from": 0.08, "hits": [
		{"radius": 3.5, "arc": 120, "offset": 1.2, "damage": 20, "kind": "light", "force": 2.0},
		{"radius": 3.8, "arc": 140, "offset": 1.4, "damage": 30, "kind": "heavy", "force": 5.0, "fx": "small_wave"}]},
	"atk7": {"cancel": 0.75, "lunge": 2.5, "lunge_t": 0.5, "hits": [
		{"radius": 3.6, "arc": 360, "damage": 18, "kind": "light", "force": 2.0, "radial": true},
		{"radius": 3.6, "arc": 360, "damage": 18, "kind": "light", "force": 2.0, "radial": true},
		{"radius": 3.6, "arc": 360, "damage": 18, "kind": "light", "force": 2.0, "radial": true},
		{"radius": 4.2, "arc": 360, "damage": 52, "kind": "knockdown", "force": 9.0, "radial": true,
			"fx": "wave", "stop": true}]},
	# Cross Fang: four scissor cuts with both blades, then a backflip that opens with a rising launcher
	"atk8": {"cancel": 0.82, "lunge": 5.0, "lunge_t": 0.34, "hits": [
		{"radius": 3.3, "arc": 170, "offset": 0.5, "damage": 19, "kind": "light", "force": 1.5},
		{"radius": 3.3, "arc": 170, "offset": 0.5, "damage": 19, "kind": "light", "force": 1.5},
		{"radius": 3.3, "arc": 170, "offset": 0.5, "damage": 19, "kind": "light", "force": 1.5},
		{"radius": 3.3, "arc": 170, "offset": 0.5, "damage": 19, "kind": "light", "force": 1.5},
		{"radius": 3.8, "arc": 220, "offset": 0.3, "damage": 60, "kind": "launch", "lift": 11.0, "force": 3.0,
			"guard_break": true, "fx": "slash", "stop": true}]},
	"charge1": {"cancel": 0.55, "lunge": 4.5, "lunge_t": 0.28, "lunge_from": 0.1, "armor": true, "hits": [
		{"radius": 3.3, "arc": 140, "offset": 0.8, "damage": 36, "kind": "launch", "lift": 11.0, "force": 2.0,
			"guard_break": true, "fx": "small_wave"}]},
	"charge2": {"cancel": 0.9, "lunge": 3.5, "lunge_t": 0.8, "armor": true, "hits": [
		{"radius": 3.8, "arc": 70, "offset": 1.0, "damage": 16, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 3.8, "arc": 70, "offset": 1.0, "damage": 16, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 3.8, "arc": 70, "offset": 1.0, "damage": 16, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 3.8, "arc": 70, "offset": 1.0, "damage": 16, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 3.8, "arc": 70, "offset": 1.0, "damage": 16, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 4.1, "arc": 80, "offset": 1.0, "damage": 40, "kind": "heavy", "force": 7.0, "guard_break": true,
			"stop": true}]},
	"charge3": {"cancel": 0.8, "lunge": 7.0, "lunge_t": 0.45, "lunge_from": 0.11, "armor": true, "hits": [
		{"radius": 5.0, "arc": 360, "launch_arc": 220, "offset": 1.0, "damage": 64, "kind": "launch", "lift": 8.5,
			"force": 6.0, "radial": true, "guard_break": true, "fx": "wave", "stop": true}]},
	"charge4": {"cancel": 0.7, "lunge": 22.0, "lunge_t": 0.26, "lunge_from": 0.06, "armor": true, "dash": true, "hits": [
		{"radius": 4.6, "arc": 360, "offset": -2.0, "damage": 70, "kind": "heavy", "force": 7.0, "radial": true,
			"guard_break": true, "fx": "slash"}]},
	"charge5": {"cancel": 1.0, "lunge": 3.0, "lunge_t": 0.9, "armor": true, "hits": [
		{"radius": 4.0, "arc": 360, "damage": 21, "kind": "launch", "lift": 6.0, "force": 1.5, "radial": true,
			"guard_break": true},
		{"radius": 4.0, "arc": 360, "damage": 21, "kind": "light", "lift": 4.0, "force": 1.5, "radial": true,
			"guard_break": true},
		{"radius": 4.0, "arc": 360, "damage": 21, "kind": "light", "lift": 4.0, "force": 1.5, "radial": true,
			"guard_break": true},
		{"radius": 4.0, "arc": 360, "damage": 21, "kind": "light", "lift": 4.0, "force": 1.5, "radial": true,
			"guard_break": true},
		{"radius": 4.6, "arc": 360, "damage": 48, "kind": "blast", "lift": 7.0, "force": 10.0, "radial": true,
			"guard_break": true, "fx": "wave", "stop": true}]},
	"charge6": {"cancel": 0.6, "lunge": -3.0, "lunge_t": 0.5, "lunge_from": 0.26, "armor": true, "hits": [
		{"special": "satchel"}]},
	# Wildcat Buzzsaw: flies ~7 m forward rolling like a saw blade (eight cuts), lands with a wide double slash
	"charge7": {"cancel": 1.15, "lunge": 8.5, "lunge_t": 0.85, "lunge_from": 0.13, "armor": true, "hits": [
		{"radius": 3.2, "arc": 360, "damage": 15, "kind": "launch", "lift": 5.5, "force": 2.5, "guard_break": true},
		{"radius": 3.2, "arc": 360, "damage": 15, "kind": "launch", "lift": 5.5, "force": 2.5, "guard_break": true},
		{"radius": 3.2, "arc": 360, "damage": 15, "kind": "launch", "lift": 5.5, "force": 2.5, "guard_break": true},
		{"radius": 3.2, "arc": 360, "damage": 15, "kind": "launch", "lift": 5.5, "force": 2.5, "guard_break": true},
		{"radius": 3.2, "arc": 360, "damage": 15, "kind": "launch", "lift": 5.5, "force": 2.5, "guard_break": true},
		{"radius": 3.2, "arc": 360, "damage": 15, "kind": "launch", "lift": 5.5, "force": 2.5, "guard_break": true},
		{"radius": 3.2, "arc": 360, "damage": 15, "kind": "launch", "lift": 5.5, "force": 2.5, "guard_break": true},
		{"radius": 3.2, "arc": 360, "damage": 15, "kind": "launch", "lift": 5.5, "force": 2.5, "guard_break": true},
		{"radius": 4.4, "arc": 360, "damage": 55, "kind": "blast", "lift": 7.0, "force": 11.0, "radial": true,
			"guard_break": true, "fx": "wave", "stop": true}]},
	"musou": {"cancel": 9.0, "lunge": 6.0, "lunge_t": 2.2, "armor": true, "hits": [
		{"radius": 4.6, "arc": 360, "damage": 40, "kind": "launch", "lift": 5.0, "force": 2.0, "radial": true,
			"guard_break": true, "fx": "fury_dash"}]},
}

## Tomas Varga's sledgehammer: slower, wider, harder.
const ATK_TOMAS := {
	"atk1": {"cancel": 0.36, "lunge": 3.0, "lunge_t": 0.2, "hits": [
		{"radius": 3.7, "arc": 200, "offset": 0.4, "damage": 40, "kind": "light", "force": 4.0}]},
	"atk2": {"cancel": 0.34, "lunge": 3.0, "lunge_t": 0.2, "hits": [
		{"radius": 3.7, "arc": 200, "offset": 0.4, "damage": 40, "kind": "light", "force": 4.0}]},
	"atk3": {"cancel": 0.48, "lunge": 4.0, "lunge_t": 0.3, "lunge_from": 0.1, "hits": [
		{"radius": 3.4, "arc": 360, "offset": 1.5, "damage": 58, "kind": "heavy", "force": 6.0, "radial": true,
			"fx": "small_wave"}]},
	"atk4": {"cancel": 0.45, "lunge": 3.0, "lunge_t": 0.25, "hits": [
		{"radius": 3.5, "arc": 140, "offset": 0.8, "damage": 46, "kind": "launch", "lift": 9.0, "force": 2.5}]},
	"atk5": {"cancel": 0.75, "lunge": 2.5, "lunge_t": 0.6, "hits": [
		{"radius": 4.0, "arc": 360, "damage": 40, "kind": "heavy", "force": 5.0, "radial": true},
		{"radius": 4.4, "arc": 360, "damage": 62, "kind": "knockdown", "force": 9.0, "radial": true, "fx": "wave",
			"stop": true}]},
	# Home Run: coiled backswing, a launching golf swing through the front and on round a full turn
	"atk6": {"cancel": 1.0, "lunge": 2.5, "lunge_t": 0.45, "lunge_from": 0.16, "hits": [
		{"radius": 4.4, "arc": 200, "offset": 0.6, "damage": 75, "kind": "launch", "lift": 10.0, "force": 9.0,
			"guard_break": true, "fx": "small_wave"},
		{"radius": 4.6, "arc": 360, "damage": 60, "kind": "blast", "lift": 9.0, "force": 13.0, "radial": true,
			"guard_break": true, "fx": "wave", "stop": true}]},
	"charge1": {"cancel": 0.62, "lunge": 3.5, "lunge_t": 0.35, "lunge_from": 0.1, "armor": true, "hits": [
		{"radius": 3.8, "arc": 150, "offset": 0.8, "damage": 58, "kind": "launch", "lift": 11.5, "force": 2.0,
			"guard_break": true, "fx": "small_wave"}]},
	"charge2": {"cancel": 1.0, "lunge": 3.0, "lunge_t": 1.0, "armor": true, "hits": [
		{"radius": 3.6, "arc": 360, "offset": 1.6, "damage": 42, "kind": "heavy", "force": 5.0, "radial": true,
			"guard_break": true, "fx": "small_wave"},
		{"radius": 3.6, "arc": 360, "offset": 1.6, "damage": 42, "kind": "heavy", "force": 5.0, "radial": true,
			"guard_break": true, "fx": "small_wave"},
		{"radius": 4.4, "arc": 360, "offset": 1.6, "damage": 60, "kind": "knockdown", "force": 9.0, "radial": true,
			"guard_break": true, "fx": "wave", "stop": true}]},
	"charge3": {"cancel": 0.9, "lunge": 6.0, "lunge_t": 0.55, "lunge_from": 0.21, "armor": true, "hits": [
		{"radius": 6.2, "arc": 360, "launch_arc": 220, "offset": 0.6, "damage": 85, "kind": "launch", "lift": 9.0,
			"force": 6.0, "radial": true, "guard_break": true, "fx": "wave", "stop": true}]},
	"charge4": {"cancel": 1.2, "lunge": 1.8, "lunge_t": 1.1, "armor": true, "hits": [
		{"radius": 4.3, "arc": 360, "damage": 26, "kind": "light", "force": 2.5, "radial": true, "guard_break": true},
		{"radius": 4.3, "arc": 360, "damage": 26, "kind": "light", "force": 2.5, "radial": true, "guard_break": true},
		{"radius": 4.3, "arc": 360, "damage": 26, "kind": "light", "force": 2.5, "radial": true, "guard_break": true},
		{"radius": 4.3, "arc": 360, "damage": 26, "kind": "light", "force": 2.5, "radial": true, "guard_break": true},
		{"radius": 4.3, "arc": 360, "damage": 26, "kind": "light", "force": 2.5, "radial": true, "guard_break": true},
		{"radius": 4.8, "arc": 360, "damage": 55, "kind": "blast", "lift": 7.0, "force": 11.0, "radial": true,
			"guard_break": true, "fx": "wave", "stop": true}]},
	"charge5": {"cancel": 1.1, "lunge": 2.0, "lunge_t": 0.3, "armor": true, "hits": [
		{"radius": 8.5, "arc": 360, "offset": 1.2, "damage": 150, "kind": "blast", "lift": 10.0, "force": 12.0,
			"radial": true, "guard_break": true, "fx": "quake", "stop": true}]},
	# Anvil Drop: a high leap and a two-handed slam (quake), then an aftershock that launches a wide ring
	"charge6": {"cancel": 1.45, "lunge": 4.0, "lunge_t": 0.75, "lunge_from": 0.3, "armor": true, "hits": [
		{"radius": 7.5, "arc": 360, "offset": 1.4, "damage": 140, "kind": "blast", "lift": 11.0, "force": 13.0,
			"radial": true, "guard_break": true, "fx": "quake", "stop": true},
		{"radius": 10.0, "arc": 360, "offset": 1.4, "damage": 55, "kind": "launch", "lift": 9.0, "force": 6.0,
			"radial": true, "guard_break": true, "fx": "wave"}]},
	"musou": {"cancel": 9.0, "lunge": 2.0, "lunge_t": 2.4, "armor": true, "hits": [
		{"radius": 5.8, "arc": 360, "offset": 1.2, "damage": 62, "kind": "launch", "lift": 6.0, "force": 3.0,
			"radial": true, "guard_break": true, "fx": "fury_wave"},
		{"radius": 5.8, "arc": 360, "offset": 1.2, "damage": 62, "kind": "launch", "lift": 6.0, "force": 3.0,
			"radial": true, "guard_break": true, "fx": "fury_wave"},
		{"radius": 5.8, "arc": 360, "offset": 1.2, "damage": 62, "kind": "launch", "lift": 6.0, "force": 3.0,
			"radial": true, "guard_break": true, "fx": "fury_wave"},
		{"radius": 5.0, "arc": 360, "damage": 45, "kind": "light", "lift": 5.0, "force": 2.0, "radial": true,
			"guard_break": true, "fx": "fury"}]},
}

## Ivo Raszek's cavalry sabre and revolver: quick, reaching cuts with shots worked in. A hit entry with
## "special": "shot" is a revolver shot (see _revolver_shot): it hits one soldier up to "range" m away in
## a "cone" (degrees either side) ahead, or turned "fan" degrees from where the attack began; "spread"
## shots look for a soldier this attack hasn't shot yet.
const ATK_IVO := {
	"atk1": {"cancel": 0.24, "lunge": 4.0, "lunge_t": 0.15, "hits": [
		{"radius": 3.2, "arc": 190, "offset": 0.4, "damage": 32, "kind": "light", "force": 2.5}]},
	"atk2": {"cancel": 0.24, "lunge": 4.0, "lunge_t": 0.15, "hits": [
		{"radius": 3.2, "arc": 190, "offset": 0.4, "damage": 32, "kind": "light", "force": 2.5}]},
	"atk3": {"cancel": 0.3, "lunge": 6.5, "lunge_t": 0.2, "lunge_from": 0.06, "hits": [
		{"radius": 3.8, "arc": 60, "offset": 1.2, "damage": 42, "kind": "heavy", "force": 5.0}]},
	"atk4": {"cancel": 0.4, "lunge": 2.5, "lunge_t": 0.3, "hits": [
		{"radius": 3.4, "arc": 360, "damage": 33, "kind": "light", "force": 3.5, "radial": true}]},
	"atk5": {"cancel": 0.45, "lunge": 4.0, "lunge_t": 0.25, "hits": [
		{"radius": 3.3, "arc": 170, "offset": 0.4, "damage": 23, "kind": "light", "force": 2.0},
		{"radius": 3.3, "arc": 170, "offset": 0.4, "damage": 23, "kind": "light", "force": 2.0},
		{"special": "shot", "range": 14.0, "cone": 35.0, "damage": 64, "kind": "heavy", "force": 6.0}]},
	"atk6": {"cancel": 0.5, "lunge": 3.0, "lunge_t": 0.35, "hits": [
		{"radius": 3.5, "arc": 200, "offset": 0.5, "damage": 30, "kind": "light", "force": 2.5},
		{"radius": 3.8, "arc": 220, "offset": 0.5, "damage": 51, "kind": "launch", "lift": 9.5, "force": 2.5,
			"fx": "small_wave"}]},
	# Deserter's Verdict: a full sweep of the sabre, then three shots fanned left, centre and right
	"atk7": {"cancel": 0.8, "lunge": 2.0, "lunge_t": 0.4, "hits": [
		{"radius": 4.2, "arc": 360, "damage": 56, "kind": "heavy", "force": 5.0, "radial": true, "fx": "slash"},
		{"special": "shot", "fan": 35.0, "range": 16.0, "cone": 22.0, "damage": 58, "kind": "knockdown",
			"force": 7.0, "guard_break": true},
		{"special": "shot", "fan": 0.0, "range": 16.0, "cone": 22.0, "damage": 58, "kind": "knockdown",
			"force": 7.0, "guard_break": true},
		{"special": "shot", "fan": -35.0, "range": 16.0, "cone": 22.0, "damage": 58, "kind": "knockdown",
			"force": 7.0, "guard_break": true, "stop": true}]},
	"charge1": {"cancel": 0.6, "lunge": 4.0, "lunge_t": 0.3, "lunge_from": 0.1, "armor": true, "hits": [
		{"radius": 3.5, "arc": 150, "offset": 0.8, "damage": 49, "kind": "launch", "lift": 11.0, "force": 2.0,
			"guard_break": true, "fx": "small_wave"}]},
	# Six Shooter: fans the hammer, six shots at six different soldiers ahead
	"charge2": {"cancel": 0.95, "lunge": 0.5, "lunge_t": 0.8, "armor": true, "hits": [
		{"special": "shot", "spread": true, "range": 18.0, "cone": 50.0, "damage": 38, "kind": "light",
			"force": 2.0, "guard_break": true},
		{"special": "shot", "spread": true, "range": 18.0, "cone": 50.0, "damage": 38, "kind": "light",
			"force": 2.0, "guard_break": true},
		{"special": "shot", "spread": true, "range": 18.0, "cone": 50.0, "damage": 38, "kind": "light",
			"force": 2.0, "guard_break": true},
		{"special": "shot", "spread": true, "range": 18.0, "cone": 50.0, "damage": 38, "kind": "light",
			"force": 2.0, "guard_break": true},
		{"special": "shot", "spread": true, "range": 18.0, "cone": 50.0, "damage": 38, "kind": "light",
			"force": 2.0, "guard_break": true},
		{"special": "shot", "spread": true, "range": 18.0, "cone": 50.0, "damage": 60, "kind": "heavy",
			"force": 6.0, "guard_break": true, "stop": true}]},
	# Cavalry Sweep: a huge low sweep all round
	"charge3": {"cancel": 0.85, "lunge": 5.0, "lunge_t": 0.45, "lunge_from": 0.1, "armor": true, "hits": [
		{"radius": 5.4, "arc": 360, "launch_arc": 220, "damage": 80, "kind": "launch", "lift": 8.5, "force": 6.0,
			"radial": true, "guard_break": true, "fx": "wave", "stop": true}]},
	# Sabre Whirl: five spinning cuts, then a blast
	"charge4": {"cancel": 1.1, "lunge": 1.5, "lunge_t": 1.0, "armor": true, "hits": [
		{"radius": 3.9, "arc": 360, "damage": 27, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.9, "arc": 360, "damage": 27, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.9, "arc": 360, "damage": 27, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.9, "arc": 360, "damage": 27, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.9, "arc": 360, "damage": 27, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 4.6, "arc": 360, "damage": 61, "kind": "blast", "lift": 7.0, "force": 11.0, "radial": true,
			"guard_break": true, "fx": "wave", "stop": true}]},
	# Lancer's Charge: dashes ~7 m with the sabre levelled, cutting through everyone on the way
	"charge5": {"cancel": 0.7, "lunge": 20.0, "lunge_t": 0.35, "lunge_from": 0.07, "armor": true, "dash": true, "hits": [
		{"radius": 4.4, "arc": 360, "offset": -2.0, "damage": 84, "kind": "heavy", "force": 7.0, "radial": true,
			"guard_break": true, "fx": "slash"}]},
	# Execution: a guard-breaking thrust, then a point-blank shot
	"charge6": {"cancel": 0.9, "lunge": 3.0, "lunge_t": 0.25, "lunge_from": 0.08, "armor": true, "hits": [
		{"radius": 3.6, "arc": 60, "offset": 1.1, "damage": 47, "kind": "heavy", "force": 1.0, "guard_break": true},
		{"special": "shot", "range": 6.0, "cone": 30.0, "damage": 140, "kind": "blast", "lift": 6.0,
			"force": 13.0, "guard_break": true, "stop": true}]},
	# Iron Rain: leaps up and fires six shots all round in mid-air, then lands with a slash
	"charge7": {"cancel": 1.3, "lunge": 2.0, "lunge_t": 0.6, "lunge_from": 0.16, "armor": true, "hits": [
		{"special": "shot", "spread": true, "range": 15.0, "cone": 180.0, "damage": 40, "kind": "heavy",
			"force": 4.0, "guard_break": true},
		{"special": "shot", "spread": true, "range": 15.0, "cone": 180.0, "damage": 40, "kind": "heavy",
			"force": 4.0, "guard_break": true},
		{"special": "shot", "spread": true, "range": 15.0, "cone": 180.0, "damage": 40, "kind": "heavy",
			"force": 4.0, "guard_break": true},
		{"special": "shot", "spread": true, "range": 15.0, "cone": 180.0, "damage": 40, "kind": "heavy",
			"force": 4.0, "guard_break": true},
		{"special": "shot", "spread": true, "range": 15.0, "cone": 180.0, "damage": 40, "kind": "heavy",
			"force": 4.0, "guard_break": true},
		{"special": "shot", "spread": true, "range": 15.0, "cone": 180.0, "damage": 40, "kind": "heavy",
			"force": 4.0, "guard_break": true},
		{"radius": 4.8, "arc": 360, "damage": 82, "kind": "blast", "lift": 7.0, "force": 11.0, "radial": true,
			"guard_break": true, "fx": "wave", "stop": true}]},
	# Deserter's Fury: sabre waves with shots all round between them (hits 2, 5, 7 and 9), then the blast
	"musou": {"cancel": 9.0, "lunge": 3.0, "lunge_t": 2.2, "lunge_from": 0.18, "armor": true, "hits": [
		{"radius": 5.4, "arc": 360, "offset": 1.0, "damage": 61, "kind": "launch", "lift": 5.5, "force": 2.5,
			"radial": true, "guard_break": true, "fx": "fury_wave"},
		{"special": "shot", "spread": true, "range": 18.0, "cone": 180.0, "damage": 73, "kind": "heavy",
			"force": 6.0, "guard_break": true},
		{"radius": 5.4, "arc": 360, "offset": 1.0, "damage": 61, "kind": "launch", "lift": 5.5, "force": 2.5,
			"radial": true, "guard_break": true, "fx": "fury_wave"},
		{"radius": 5.4, "arc": 360, "offset": 1.0, "damage": 61, "kind": "launch", "lift": 5.5, "force": 2.5,
			"radial": true, "guard_break": true, "fx": "fury_wave"},
		{"special": "shot", "spread": true, "range": 18.0, "cone": 180.0, "damage": 73, "kind": "heavy",
			"force": 6.0, "guard_break": true},
		{"radius": 5.4, "arc": 360, "offset": 1.0, "damage": 61, "kind": "launch", "lift": 5.5, "force": 2.5,
			"radial": true, "guard_break": true, "fx": "fury_wave"},
		{"special": "shot", "spread": true, "range": 18.0, "cone": 180.0, "damage": 73, "kind": "heavy",
			"force": 6.0, "guard_break": true},
		{"radius": 5.4, "arc": 360, "offset": 1.0, "damage": 61, "kind": "launch", "lift": 5.5, "force": 2.5,
			"radial": true, "guard_break": true, "fx": "fury_wave"},
		{"special": "shot", "spread": true, "range": 18.0, "cone": 180.0, "damage": 73, "kind": "heavy",
			"force": 6.0, "guard_break": true},
		{"radius": 5.0, "arc": 360, "damage": 54, "kind": "light", "lift": 5.0, "force": 2.0, "radial": true,
			"guard_break": true, "fx": "fury"}]},
}

var cam: CameraRig           # null for the one who is not in the player's hands
var hands: Hands             # what moves them: the player's buttons or a head of their own
var partner := false         # fights beside the one in the player's hands (Duo) ...
var might := 1.0             # ... and strikes less hard than in them
var fallen := false          # knocked out, and will come round again
var char_id := "mara"
var kit: FighterKit          # what only this fighter can do
var title := ""
var combo_list: Array = []
var charge_for: Array = []
var atk: Dictionary = {}
var crit_chance := 0.12
var lock_target: Unit
var _spin_info: Dictionary = {}   # attack name -> (all-round cuts, reach), for threat_radius()
var _sheet: Dictionary = {}
var combo_step := 0
var queued := ""
var fury := 0.0
var calm_t := 0.0            # time since the last blow given or taken (or a foe close by)
var regenerating := false
var _calm_scan := 0.0
var trail: WeaponTrail
var marker: MeshInstance3D
var trail_l: WeaponTrail
var subs: Dictionary = {}
var sub_sel := 0
var _sub_kind := ""
var _musou_dir := Vector3.ZERO
var aura: CPUParticles3D
var _aura_sparks: CPUParticles3D
var _dodge_dir := Vector3.ZERO
var level := 1
var start_level := 1         # level at the start of the stage (results screen)
var xp_gained := 0           # experience earned in this stage so far ...
var _xp_rest := 0.0          # ... and what does not make a whole point yet
var atk_mult := 1.0
var _counter_t := 0.0        # > 0: the next Attack is a guard counter
var _guard_hit_t := 0.0
var _evade_until := 0.0
var _power := 1.0
var _fs: Dictionary = {}     # weapon and voice sounds (SoundEvents.FIGHTERS)
var _shot_at: Dictionary = {}   # instance ids of the soldiers this attack has shot (Ivo's revolver)
var _shot_fwd := Vector3.FORWARD   # facing at the attack's first hit, for fanned shots
var _wish := Vector3.ZERO
var _pace := Vector3.ZERO        # the velocity of walking and running right now (it follows the stick with a little weight)
var _last_hp_emit := -1.0
var _stun_meter := 0.0       # see BREAK_AT
var steady_t := 0.0          # > 0: blows don't stagger the hero (after breaking free)
var safe_t := 0.0            # > 0: nothing hurts the hero (around a finisher)
var _dodge_out_cd := 0.0
var _air_lifts := 0
var breakouts := 0           # times the hero broke free this stage (tests)


func _init(who := "") -> void:
	team = Game.TEAM_REBEL
	if who == "":
		who = Game.character
	char_id = who if CHARS.has(who) else "mara"
	led_by(Hands.new())
	_sheet = CHARS[char_id]
	model_name = _sheet.model
	display_name = Fighters.known_as(char_id)
	title = Fighters.title_of(char_id)
	move_speed = _sheet.speed
	weight = _sheet.weight
	crit_chance = _sheet.crit
	combo_list = _sheet.combo
	charge_for = _sheet.charge_for
	atk = attacks(char_id)
	_fs = SoundEvents.FIGHTERS[char_id]
	radius = float(_sheet.get("radius", 0.5 if char_id == "tomas" else 0.45))
	kit = FighterKit.make(char_id)
	kit.p = self
	getup_invuln = true
	wakeful = true
	subs = SUB_START.duplicate()
	if not ResourceLoader.exists("res://assets/models/%s.glb" % model_name):
		model_name = "hero"   # model not built yet: borrow Mara's
	level = Campaign.fighter_level(char_id)
	start_level = level
	_apply_level()


## The attack table of a fighter. An entry in their data file may stand for several blows alike ("times").
static func attacks(id: String) -> Dictionary:
	var own := {"mara": ATK_MARA, "tomas": ATK_TOMAS, "vesna": ATK_VESNA, "ivo": ATK_IVO}
	if own.has(id):
		return own[id]
	var out := {}
	var table: Dictionary = Fighters.data(id).ATK
	for n in table:
		var a: Dictionary = table[n].duplicate()
		var list := []
		for h in a.hits:
			for k in int(h.get("times", 1)):
				list.append(h)
		a.hits = list
		out[n] = a
	return out


## Health, attack and the moves the fighter's level allows (see Progression).
func _apply_level() -> void:
	max_hp = float(_sheet.hp) * Progression.hp_mult(level)
	atk_mult = Progression.atk_mult(level) * might
	var has := func(n): return not Game.anim_meta(model_name, String(n)).is_empty()
	var lights: Array = (_sheet.combo as Array).filter(has)
	var charges: Array = (_sheet.charge_for as Array).filter(has)
	combo_list = lights.slice(0, clampi(Progression.lights(char_id, level), 1, lights.size()))
	charge_for = charges.slice(0, clampi(Progression.charges(char_id, level), 1, charges.size()))


## Experience for a KO, a rescue or the stage bonus. Levels gained apply at once.
func gain_xp(amount: float) -> void:
	if amount <= 0.0 or Campaign.training:
		return   # nothing is earned in the training yard
	_xp_rest += amount
	var whole := int(_xp_rest + 0.001)
	if whole < 1:
		return
	_xp_rest -= whole
	xp_gained += whole
	var before := level
	var now := Campaign.add_xp(char_id, whole)
	var p := Progression.progress(Campaign.fighter_xp(char_id))
	if now > before:
		_level_up(before, now)
	xp_changed.emit(level, p.x, p.y)


func _level_up(from: int, to: int) -> void:
	level = to
	var old_max := max_hp
	_apply_level()
	if not dead:
		hp = minf(max_hp, hp + (max_hp - old_max) + max_hp * 0.2)   # a second wind
	hp_changed.emit(hp, max_hp)
	var unlocks := Progression.unlocks_between(char_id, from, to)
	leveled_up.emit(to, unlocks)
	if is_inside_tree() and not dead:
		Fx.crit_burst(global_position + Vector3(0, 1.2, 0))
		Fx.shockwave(global_position, 3.5, Color(1.0, 0.8, 0.3), 0.5)
		if not partner:
			Sfx.play("capture", null, -4.0, 1.25, 0.0)
	var whose := "%s:  " % Fighters.short_name(char_id).to_upper() if partner else ""
	Game.say_anyway("%sLEVEL UP!  Lv %d   (Health and attack up)" % [whose, to], Game.COL_GOLD)
	for u in unlocks:
		Game.say_anyway("%sNEW MOVE:  %s" % [whose, u], Game.COL_GOLD)


func _ready() -> void:
	super._ready()
	if partner:
		Game.partner = self
	else:
		Game.player = self
		_foley_near = true   # the hero's own footsteps always sound
	if model_name == _sheet.model:
		Outfits.apply(model, char_id, Outfits.chosen(char_id))
	_setup_trail()
	_setup_aura()
	_setup_marker()
	hp_changed.emit(hp, max_hp)
	fury_changed.emit(fury, FURY_MAX)
	sub_changed.emit(SUBS[sub_sel], subs)
	var p := Progression.progress(Campaign.fighter_xp(char_id))
	xp_changed.emit(level, p.x, p.y)
	kit.ready()


# --- in the player's hands, or beside them ----------------------------------------------------------------

## Who moves them from now on.
func led_by(h: Hands) -> void:
	h.p = self
	hands = h


## The player takes them over: `rig` follows them, they strike as hard as they can and take what comes.
func take_over(rig: CameraRig) -> void:
	partner = false
	led_by(Hands.new())
	queued = ""                  # (that was not the player's idea ...
	lock_target = null           # ... and whom they had an eye on is not the player's lock)
	cam = rig
	_part(1.0, 1.0)
	_foley_near = true
	set_smoothing(true)


## The player has let go of them: they fight on by themselves, less hard, and not everything that hits them hurts.
func stand_by(mind: Hands, share: float, hurt: float) -> void:
	partner = true
	led_by(mind)
	cam = null
	lock_target = null
	_part(share, hurt)


func _part(share: float, hurt: float) -> void:
	might = share
	damage_scale = hurt
	move_speed = _sheet.speed
	atk_mult = Progression.atk_mult(level) * might
	_show_part()


## Which of the two they are can be seen: the ring under the feet of the one in the player's hands is red, they never
## fade out in front of the lens (even with the camera pressed close against a wall behind them), and through a crowd
## their silhouette shows.
func _show_part() -> void:
	for m in meshes:
		if is_instance_valid(m):
			m.set_instance_shader_parameter(&"near_fade", 1.0 if partner else 0.0)
			m.material_overlay = _resting_overlay()
	if marker:
		(marker.material_override as StandardMaterial3D).albedo_color = RING_ASIDE if partner else RING_OWN


func _resting_overlay() -> Material:
	return null if partner else CameraRig.xray_material()


## Neither of the two is ever handed to the crowd's cheap simulation.
func _crowd_allowed() -> bool:
	return false


## What the second one does on their own shakes no camera and stops no time (Game.aside).
func _physics_process(delta: float) -> void:
	Game.aside = partner and not Duo.at_one()
	super._physics_process(delta)
	Game.aside = false


## Nobody pushes the hero about less than the friend beside them: that one gives way.
func _separation() -> Vector3:
	var pal := Game.pal()
	if partner or pal == null:
		return Game.pressing(self)
	var w := pal.weight
	pal.weight = 0.0
	var push := Game.pressing(self)
	pal.weight = w
	return push


func _update_lod() -> void:
	super._update_lod()
	if life != null:
		_look_about(0.0)


## The locked-on foe, else the nearest one ahead.
func _eyes_on() -> Vector3:
	if state == State.ATTACK or kit.hidden():
		return Vector3.INF
	var u: Unit = lock_target if lock_target and is_instance_valid(lock_target) and not lock_target.dead else null
	if u == null:
		var best := 9.0
		for e in Game.units_near(global_position, 9.0, Game.TEAM_REGIME):
			var to := flat_to(e.global_position)
			if to.length() < best and absf(forward().angle_to(to)) < 1.5:
				best = to.length()
				u = e
	return u.global_position + Vector3(0, 1.5, 0) if u else Vector3.INF


## "him" / "her" for radio lines about the hero.
func pronoun() -> String:
	return Fighters.pronoun(char_id)


func _setup_trail() -> void:
	if skeleton == null:
		return
	var from := Vector3(0, 0, _sheet.trail[0])
	var to := Vector3(0, 0, _sheet.trail[1])
	if _sheet.has("trail_bones"):                # a chain: from one of its links to its end
		trail = _make_trail(_sheet.trail_bones[0], from, to, _sheet.trail_bones[1])
	else:
		trail = _make_trail("weapon", from, to)
	if _sheet.get("trail_l", false) and skeleton.find_bone("weapon_L") >= 0:
		trail_l = _make_trail("weapon_L", from, to)
	elif _sheet.has("edge") and skeleton.find_bone(_sheet.edge.bone) >= 0:
		trail_l = _make_trail(_sheet.edge.bone, _sheet.edge.from, _sheet.edge.to)   # a shield's rim


func _make_trail(bone: String, from: Vector3, to: Vector3, tip_bone := "") -> WeaponTrail:
	return WeaponTrail.on_bone(self, skeleton, bone, from, to, tip_bone)


func _set_trail(on: bool, col := Color.WHITE, strength := 1.0, inner := 0.0, lifetime := 0.16) -> void:
	for t in [trail, trail_l]:
		if t:
			t.emitting = on
			if on:
				t.color = col
				t.strength = strength
				t.inner = inner
				t.lifetime = lifetime


## Only what strikes the next blow leaves a ribbon: the shield, or the weapon in the right hand ("with").
func _lead(n: String, i: int) -> void:
	if not _sheet.has("edge") or trail_l == null or not (trail.emitting or trail_l.emitting):
		return
	var list: Array = atk.get(n, {}).get("hits", [])
	if i >= list.size():
		return
	var edge: bool = list[i].has("with")
	trail_l.emitting = edge
	trail.emitting = not edge


const RING_OWN := Color(1.0, 0.25, 0.12, 0.55)
const RING_ASIDE := Color(0.85, 0.62, 0.2, 0.4)


## Faint red ring on the ground so the hero is easy to find in a crowd (golden for the one who fights beside them).
func _setup_marker() -> void:
	var ring := MeshInstance3D.new()
	var t := TorusMesh.new()
	t.inner_radius = 0.72
	t.outer_radius = 0.84
	t.rings = 32
	t.ring_segments = 4
	ring.mesh = t
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.albedo_color = RING_ASIDE if partner else RING_OWN
	ring.material_override = m
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ring.scale = Vector3(1, 0.04, 1)
	ring.position.y = 0.06
	(vis if vis else self).add_child(ring)   # drawn with the smoothed model
	marker = ring


func _setup_aura() -> void:
	aura = Fx.make_fury_aura()
	aura.position = Vector3(0, 1.0, 0)
	add_child(aura)
	_aura_sparks = aura.get_child(0)


# --- input & control ----------------------------------------------------------------------

func _tick(delta: float) -> void:
	extra_vel = Vector3.ZERO
	hands.think(delta)
	_wish = hands.way()
	if _wish.length() > 1.0:
		_wish = _wish.normalized()
	if Effects.in_gas(global_position):
		_wish *= 0.65   # tear gas: coughing, half blind
	aura.emitting = fury >= FURY_MAX or attack_name == "musou" and state == State.ATTACK
	_aura_sparks.emitting = aura.emitting
	_recover(delta)
	_update_lock()
	_counter_t = maxf(_counter_t - delta, 0.0)
	safe_t = maxf(safe_t - delta, 0.0)
	kit.tick(delta)
	if _stun_guard(delta) or _last_blow():
		return

	if state == State.GUARD:
		if hands.tapped("musou") and fury >= FURY_MAX:
			_start_musou()
			return
		_guarding(delta)
		return
	var can_act := state in [State.IDLE, State.MOVE]
	_sub_select()
	if hands.tapped("subweapon") and (can_act or state == State.ATTACK and
			attack_name != "musou" and attack_name != "throw" and attack_t() >= float(atk.get(attack_name, {}).get("cancel", 9.0))):
		if _use_sub():
			return
	if hands.tapped("musou"):
		if fury >= FURY_MAX and state in [State.IDLE, State.MOVE, State.ATTACK, State.HIT] \
				and not (state == State.ATTACK and attack_name in ["musou", "enter"]):
			_start_musou()
			return
	if can_act:
		if hands.tapped("attack") and _counter_t > 0.0:
			_guard_counter()
			return
		if hands.held("guard"):
			_start_guard()
			return
		if hands.tapped("attack"):
			combo_step = 0
			_light()
			return
		if hands.tapped("charge"):
			combo_step = 0
			_charge()
			return
		if hands.tapped("dodge"):
			_dodge()
			return
		_locomotion(delta)
	elif state == State.ATTACK:
		_attack_control(delta)


## Somebody big lies beaten at the hero's feet: any attack is the last blow (Finisher), no Fury is wasted on it.
func _last_blow() -> bool:
	if partner:
		return false
	if not (hands.tapped("attack") or hands.tapped("charge")
			or hands.tapped("musou")):
		return false
	var f := Finisher.current()
	if f == null or not f.at_hand():
		return false
	queued = ""
	f.strike()
	return true


# --- guard ------------------------------------------------------------------------------------

## Hold Guard: blows from the front are blocked (heavy ones still cost a little health) and the
## hero can shuffle slowly. Attacks that flash red go straight through: dodge those instead.
func _start_guard() -> void:
	_auto_face()
	state = State.GUARD
	state_time = 0.0
	move_dir = Vector3.ZERO
	_guard_hit_t = 0.0
	play("guard" if has_anim("guard") else "idle", 0.08)
	kit.guard_up()


func _guarding(delta: float) -> void:
	move_dir = Vector3.ZERO
	if hands.tapped("dodge"):
		state = State.IDLE
		_dodge()
		return
	if hands.tapped("attack") or hands.tapped("charge"):
		state = State.IDLE
		if _counter_t > 0.0 and hands.tapped("attack"):
			_guard_counter()
		elif hands.tapped("attack"):
			combo_step = 0
			_light()
		else:
			combo_step = 0
			_charge()
		return
	if not hands.held("guard"):
		_to_idle()
		return
	if lock_target and is_instance_valid(lock_target) and not lock_target.dead and not kit.hidden() \
			and flat_to(lock_target.global_position).length() < 14.0:
		face(flat_to(lock_target.global_position), 10.0, delta)
	if kit.guarding(delta):
		return
	extra_vel = _wish * move_speed * kit.guard_walk   # a guarded shuffle; the hero keeps facing the foe
	if _guard_hit_t > 0.0:
		_guard_hit_t -= delta
	if _guard_hit_t <= 0.0:
		_guard_steps(extra_vel)


## Behind the raised guard: standing, or stepping to where the hero goes, eyes on the foe.
func _guard_steps(vel: Vector3) -> void:
	var n := "guard" if has_anim("guard") else "idle"
	var rate := 1.0
	if vel.length() > 0.4:
		var f := vel.dot(forward())
		var s := vel.dot(global_basis.x.normalized())
		var step := "guard" + (("_f" if f > 0.0 else "_b") if absf(f) >= absf(s) else ("_l" if s > 0.0 else "_r"))
		if has_anim(step):
			n = step
			rate = move_rate(step, vel.length(), 1.0)
	play(n, 0.12, rate)


func _try_block(h: Dictionary, dir: Vector3) -> bool:
	if kit.block(h, dir) > 0:
		return true
	if state != State.GUARD or h.get("unblockable", false):
		return false
	var k := String(h.get("kind", "light"))
	if k == "burn" or k == "blast":
		return false
	if forward().dot(-dir) < 0.17:   # only blows from the front
		return false
	var heavy: bool = h.get("guard_break", false)
	var share := 0.3 if heavy else (0.1 if k != "light" and k != "bullet" else 0.0)
	chip(float(h.get("damage", 10.0)) * share * kit.chip_scale)
	guard_shock(dir, heavy)
	return true


## A blow the guard has stopped still costs a little health (never the last of it).
func chip(amount: float) -> void:
	if amount > 0.0:
		hp = maxf(1.0, hp - amount)
		hp_changed.emit(hp, max_hp)


## A blow meets the guard: the arms give, and for a moment the next Attack is a counter.
func guard_shock(dir: Vector3, heavy: bool) -> void:
	if heavy:
		knock += dir * 3.0 / weight
		Game.shake(0.15)
	if has_anim("guard_hit"):
		play("guard_hit", 0.04, 1.0, true)
		_guard_hit_t = anim_length("guard_hit")
	_counter_t = COUNTER_WINDOW
	calm_t = 0.0
	if not Game.aside:
		Game.blocks += 1
		Campaign.deed("blocks")
	Game.rumble(0.12, 0.35 if heavy else 0.15, 0.08)


func unseen() -> bool:
	return kit.hidden() or hands is PartnerMind and (hands as PartnerMind).lying_low()


## Dodging through a blow that flashed red: time slows and the next Attack is a counter.
func take_hit(h: Dictionary) -> int:
	if safe_t > 0.0 or fallen or not dead and not kit.hurt(h):
		return 0
	var was := Game.aside
	Game.aside = was or partner
	if invuln and not dead and h.get("unblockable", false) and state == State.ATTACK and attack_name == "dodge":
		_evaded()
	var res := super.take_hit(h)
	Game.aside = was
	return res


func _evaded() -> void:
	if Game.clock() < _evade_until:
		return
	_evade_until = Game.clock() + 1.0
	_counter_t = COUNTER_WINDOW + 0.6
	add_fury(12.0)
	Fx.afterimage(self, Color(0.45, 0.75, 1.0))
	if partner:
		return
	Game.evades += 1
	Sfx.event("slowmo", null, -2.0, 1.2)
	Game.say("Evaded! Strike back!", Game.COL_GOOD)
	Game.slowmo(0.35, 0.5)


## Attack right after a block or an evade: the fighter's first charge attack, harder and faster.
func _guard_counter() -> void:
	_counter_t = 0.0
	combo_step = 0
	state = State.IDLE
	_begin(String(charge_for[0]), 1.4)
	attack_speed = 1.15
	anim.speed_scale = 1.15
	Fx.flash_light(global_position + Vector3(0, 1.3, 0), Color(1.0, 0.8, 0.4), 3.0, 5.0, 0.2)
	Sfx.event("counter", global_position + Vector3(0, 1.2, 0), 0.0, 1.0, true)
	Game.say("Counter!", Game.COL_GOLD)


func _locomotion(delta: float) -> void:
	if _wish.length() > 0.12:
		state = State.MOVE
		move_dir = _wish
		face(_wish, 14.0, delta)
		_go(_wish.length() * move_speed)
	else:
		if state == State.MOVE:
			state = State.IDLE
			if _pace.length() > move_speed * 0.6 and has_anim("stop"):
				play("stop", 0.08, 1.0, true)    # out of a run: the feet brace, the body catches up
		move_dir = Vector3.ZERO
		_rest(delta)


const BORED := [7.0, 13.0]     # seconds of doing nothing before the fighter does something of their own
var _still_t := 0.0
var _still_at := 0             # the physics frame in which they last stood and did nothing


## Standing: at ease, bent over and out of breath when badly hurt, and after a while with nobody near a habit of their own.
func _rest(delta: float) -> void:
	var now := Engine.get_physics_frames()
	if now - _still_at > 2:
		_still_t = randf_range(BORED[0], BORED[1])
	_still_at = now
	var n := kit.rest
	if n == "idle":
		if hp < max_hp * 0.28 and has_anim("idle_low"):
			n = "idle_low"
		else:
			_still_t -= delta
			if _still_t <= 0.0 and has_anim("idle_b"):
				_still_t = randf_range(BORED[0], BORED[1]) + anim_length("idle_b")
				if lock_target == null and Game.units_near(global_position, 14.0, Game.TEAM_REGIME).is_empty():
					play("idle_b", 0.25)
					return
	play(n, 0.35 if n == "idle_low" or cur_anim == "idle_low" else 0.2)


## Walks, jogs or runs, whatever suits the speed; the feet keep step when it changes.
func _go(speed: float) -> void:
	var gait := "run"
	if speed < 2.9 and has_anim("walk"):
		gait = "walk"
	elif speed < move_speed * 0.72 and has_anim("jog"):
		gait = "jog"
	play(gait, 0.15 if cur_anim != "stop" else 0.1, move_rate(gait, speed, clampf(speed / move_speed * 1.1, 0.6, 1.1)))


## The hero gathers speed within a tenth of a second and needs a step to stop: a body has weight.
func _walk_velocity(want: Vector3, delta: float) -> Vector3:
	var slower := want.length_squared() < _pace.length_squared() * 0.5
	_pace = _pace.move_toward(want, (55.0 if slower and want == Vector3.ZERO else 105.0) * delta)
	return _pace


## How fast a lunge is at `t` (its table gives the average): off at once, then it runs out. Its way is the same
## (tools/anim_check.py, way(): the feet in the clips step in time with this).
static func lunge_pace(data: Dictionary, t: float) -> float:
	var from := float(data.get("lunge_from", 0.0))
	var until := float(data.get("lunge_t", 0.0))
	if t < from or t >= until:
		return 0.0
	var u := (t - from) / (until - from)
	return float(data.get("lunge", 0.0)) * 1.5 * (1.0 - u * u) * until / (until - from)


func _attack_control(_delta: float) -> void:
	move_dir = Vector3.ZERO
	var data: Dictionary = atk.get(attack_name, THROW_DATA if attack_name == "throw" else {})
	var t := attack_t()
	if attack_name == "enter":
		extra_vel = _dash
		invuln = true
		return
	if attack_name == "dodge":
		var k := clampf(1.0 - t / 0.36, 0.0, 1.0)
		extra_vel = _dodge_dir * 17.0 * k
		invuln = t > 0.02 and t < 0.34
		return
	# lunge forward during the first part of the swing
	if attack_name == "musou" and char_id == "vesna":
		_vesna_musou_move(t)
	elif kit.control(attack_name, t, _delta):
		pass   # the kit moves them
	elif t < float(data.get("lunge_t", 0.0)):
		var lunge := lunge_pace(data, t)
		if data.get("dash", false):
			invuln = t > 0.04 and t < float(data.lunge_t)   # dash-through: untouchable for a moment
		if _wish.length() > 0.1 and attack_name in _sheet.steer:
			extra_vel = _wish * lunge * 1.6
		else:
			extra_vel = forward() * lunge
	# input buffer
	if hands.tapped("attack"):
		queued = "light"
	elif hands.tapped("charge"):
		queued = "charge"
	elif hands.tapped("dodge"):
		queued = "dodge"
	var cancel: float = data.get("cancel", attack_len)
	if t >= cancel and queued != "":
		var q := queued
		queued = ""
		if q == "light" and attack_name in combo_list and combo_step < combo_list.size():
			_light()
		elif q == "charge" and attack_name in combo_list:
			_charge()
		elif q == "dodge":
			_dodge()


func _auto_face() -> void:
	var dir := _wish if _wish.length() > 0.2 else forward()
	# a locked-on officer is preferred unless the stick points well away from it
	if lock_target and is_instance_valid(lock_target) and not lock_target.dead:
		var lt := flat_to(lock_target.global_position)
		if lt.length() < 9.0 + lock_target.radius and (_wish.length() < 0.2 or dir.angle_to(lt) < deg_to_rad(100)):
			face_now(lt)
			return
	var best: Node = null
	var best_score := INF
	for u in Game.units_near(global_position, 6.5, Game.TEAM_REGIME):
		var to := flat_to(u.global_position)
		var ang := dir.angle_to(to.normalized()) if to.length() > 0.1 else 0.0
		if ang > deg_to_rad(75):
			continue
		var score := to.length() + ang * 2.0
		if score < best_score:
			best_score = score
			best = u
	if best:
		face_now(flat_to(best.global_position))
	elif _wish.length() > 0.2:
		face_now(_wish)


func _light() -> void:
	var n: String = combo_list[combo_step]
	combo_step += 1
	_begin(n, 1.0)


func _charge() -> void:
	var idx := clampi(combo_step, 0, charge_for.size() - 1)
	combo_step = 0
	# charges late in the combo hit harder (a charge that comes back there is its powered-up version)
	_begin(charge_for[idx], 1.35 if idx >= int(_sheet.power_from) else 1.0)


func _begin(n: String, power: float) -> void:
	if state == State.ATTACK:
		kit.ended(attack_name)   # this one cuts the last one short
	_auto_face()
	_power = power
	queued = ""
	super_armor = bool(atk.get(n, {}).get("armor", false))
	start_attack(n, 1.0, 0.06)
	_effort(n)
	_set_trail(n != "dodge" and n != "throw" and not (char_id == "vesna" and n == "charge6"),
			Color(1.0, 0.25, 0.12) if n == "musou" or n.begins_with("charge") else Color(1.0, 0.62, 0.3))
	_lead(n, 0)
	kit.begin(n)


## A wordless effort as the blow starts: on about a third of the light blows, always on charges and on
## the last blow of the combo.
func _effort(n: String) -> void:
	if n == "dodge" or n == "throw" or n == "musou":
		return
	var big: bool = n.begins_with("charge") or (not combo_list.is_empty() and n == String(combo_list[-1]))
	if big or randf() < 0.3:
		Sfx.event("effort_" + String(_fs.voice), global_position + Vector3(0, 1.6, 0), 0.0 if big else -2.5,
				float(_fs.pitch), true)
		FaceLife.shout(self, 0.55 if big else 0.3, 1.0 if big else 0.7)


## How far around the hero a sweeping spin (or Fury) reaches right now, 0 if none. Soldiers who see one
## coming back off to its edge and rush in the moment it ends (see Enemy._aware).
func threat_radius() -> float:
	if dead or state != State.ATTACK:
		return 0.0
	if attack_name == "musou":
		return 6.0
	if not _spin_info.has(attack_name):
		var n := 0
		var r := 0.0
		for hd in atk.get(attack_name, {}).get("hits", []):
			if float(hd.get("arc", 0)) >= 300.0:
				n += 1
				r = maxf(r, float(hd.get("radius", 3.0)))
		_spin_info[attack_name] = Vector2(n, r)
	var info: Vector2 = _spin_info[attack_name]
	# a spin is three or more all-round cuts; it counts until its last cut has landed
	return info.y + 0.5 if info.x >= 3.0 and _hit_i < attack_hits.size() else 0.0


func _dodge() -> void:
	if state == State.ATTACK:
		kit.ended(attack_name)
	_dodge_dir = _wish.normalized() if _wish.length() > 0.2 else -forward()
	face_now(_dodge_dir if _wish.length() > 0.2 else forward())
	combo_step = 0
	super_armor = false
	start_attack("dodge", 1.0, 0.05)
	if _wish.length() <= 0.2 and has_anim("dodge_back"):
		play("dodge_back", 0.05, 1.0, true)
	_set_trail(false)
	kit.begin("dodge")
	Sfx.event("dodge", global_position + Vector3(0, 0.6, 0), 0.0, 1.0, true)


func _start_musou() -> void:
	if not Duo.join(self):       # (with two of them, and both ready: both at once)
		begin_fury()


func begin_fury(power := 1.0) -> void:
	fury = 0.0
	fury_changed.emit(fury, FURY_MAX)
	combo_step = 0
	invuln = true
	vy = 0.0
	position.y = 0.0
	knock = Vector3.ZERO
	_musou_dir = forward() + Vector3(0, -1, 0)   # y: index of the current dash
	_begin("musou", power)
	invuln = true
	Sfx.event("fury_" + String(_fs.voice), global_position + Vector3(0, 1.6, 0), 0.0, float(_fs.pitch), true)
	FaceLife.shout(self, 1.5)
	Fx.shockwave(global_position, 4.0, Color(1.0, 0.2, 0.1))
	Fx.flash_light(global_position + Vector3(0, 2, 0), Color(1.0, 0.2, 0.1), 6.0, 12.0, 0.8)
	if Duo.at_one():
		return
	if cam:
		cam.set_zoom(10.5, 80.0)   # pull back so the whole Fury attack is in view
	Game.rumble(0.5, 0.8, 0.45)
	Game.say(String(_sheet.musou_name), Color(1.0, 0.3, 0.2))


# --- coming in (Duo) ----------------------------------------------------------------------------------------

var _dash := Vector3.ZERO
var _dash_at: Unit
var _dash_then: Array = []

## Whatever they were doing is over: they stand on their feet, ready for something else.
func call_off() -> void:
	_interrupt()
	knock = Vector3.ZERO
	vy = 0.0
	position.y = ground_y
	invuln = false
	_to_idle()


## Runs to `goal` faster than anyone can look and strikes at `foe` from there. `then`: [the move, how hard], or nothing.
func dash_in(goal: Vector3, foe: Unit, then: Array) -> void:
	call_off()
	combo_step = 0
	var to := flat_to(goal)
	_dash_at = foe
	_dash_then = then
	state = State.ATTACK
	state_time = 0.0
	attack_name = "enter"
	attack_speed = 1.0
	attack_hits = []
	attack_len = clampf(to.length() / Duo.RUSH_SPEED, 0.05, 0.42)
	_hit_i = 0
	unblockable = false
	_warn_at = -1.0
	_dash = to / attack_len
	invuln = true
	safe_t = attack_len + 0.35
	if to.length() > 0.4:
		face_now(to)
		Fx.afterimage(self)
		Fx.dust(global_position, 0.7)
	play("run", 0.05, 1.7, true)
	Sfx.event("dodge", global_position + Vector3(0, 0.6, 0), 0.0, 1.0, true)


## They are there: now the move.
func _strike_in() -> void:
	invuln = false
	extra_vel = Vector3.ZERO
	var foe := _dash_at
	_dash_at = null
	if _dash_then.is_empty() or not has_anim(String(_dash_then[0])):
		_to_idle()
		return
	Fx.afterimage(self)
	state = State.IDLE
	if foe != null and is_instance_valid(foe) and not foe.dead:
		face_now(flat_to(foe.global_position))
	_wish = Vector3.ZERO         # at whoever stands there, wherever the stick points
	_begin(String(_dash_then[0]), float(_dash_then[1]))


func _on_attack_hit(n: String, i: int) -> void:
	if n == "throw":
		_release_sub()
		return
	var data: Dictionary = atk.get(n, {})
	var list: Array = data.get("hits", [])
	if list.is_empty():
		return
	var p: Dictionary = list[mini(i, list.size() - 1)].duplicate()
	_lead(n, i + 1)
	if i == 0:
		_shot_at.clear()
		_shot_fwd = forward()
	if p.has("special") and not (n == "musou" and i == attack_hits.size() - 1) and kit.special(n, i, p):
		return
	if p.get("special", "") == "shot" and not (n == "musou" and i == attack_hits.size() - 1):
		_revolver_shot(n, p)
		return
	if p.get("special", "") == "satchel":
		# Vesna lobs a satchel charge (free: it isn't taken from the sub-weapon pouch)
		Thrown.launch(self, "dynamite", global_position + Vector3(0, 1.5, 0) + forward() * 0.4,
				_throw_target(9.0, 13.0))
		Sfx.event("cloth", global_position + Vector3(0, 1.2, 0), 2.0, 1.0, true)
		return
	var is_final_musou := n == "musou" and i == attack_hits.size() - 1
	if is_final_musou:
		var with := String(p.get("with", ""))
		p = {"radius": _sheet.musou_final.radius, "arc": 360, "damage": _sheet.musou_final.damage, "kind": "blast",
			"lift": 12.0, "force": 15.0, "radial": true, "guard_break": true}
		if with != "":
			p["with"] = with
		if _sheet.musou_final.has("clear"):
			p["clear"] = true
	kit.struck(n, i, p, strike(n, p, true, is_final_musou))


## A blow of the attack `n`, struck now: hurts whoever `hit` reaches (see Combat.melee) and gives all the
## feedback. Returns how many it hurt. swing = false: something already flying strikes (a thrown shield), so
## there is no weapon to hear until it lands.
func strike(n: String, hit: Dictionary, swing := true, is_final_musou := false) -> int:
	var was := Game.aside
	Game.aside = partner and not Duo.at_one()      # (a shield still in the air strikes on nobody's turn)
	var landed := _strike(n, hit, swing, is_final_musou)
	Game.aside = was
	return landed


func _strike(n: String, hit: Dictionary, swing: bool, is_final_musou: bool) -> int:
	var p := hit.duplicate()
	p["damage"] = float(p.get("damage", 20)) * _power * atk_mult
	if _power > 1.0:
		p["radius"] = float(p.get("radius", 3.0)) * 1.15
	if not p.has("spark"):
		p["spark"] = Color(1.0, 0.3, 0.15) if n == "musou" else Color(1.0, 0.65, 0.3)
	var landed := Combat.melee(self, p)
	# feedback
	var heavy := String(p.get("kind", "light")) != "light"
	var fx := String(p.get("fx", ""))
	if swing or landed > 0:
		_strike_sfx(n, p, heavy, landed, is_final_musou, swing)
	if landed > 0:
		for k in landed:
			Game.add_hit()
		if n != "musou":
			add_fury(landed * (0.5 if n.begins_with("charge") else 0.85))
		Game.shake(0.25 if heavy else 0.12)
		if Combat.last_crits > 0:
			_crit_feedback()
	var front := global_position + forward() * float(p.get("offset", 0.0))
	if is_final_musou:
		if not kit.finale():
			if Duo.at_one():
				Fx.explosion(global_position, 1.0, 0.45)      # (the last word follows, and both should be seen)
			else:
				Fx.explosion(global_position, 1.6)
		if Duo.at_one():
			Duo.current.last_of(self)      # there is more to come
		else:
			Game.hitstop(0.12, 0.05)
			Game.rumble(0.9, 1.0, 0.5)
			if cam:
				cam.reset_zoom()
	elif fx == "wave":
		Fx.shockwave(global_position, float(p.get("radius", 4.0)), Color(1.0, 0.55, 0.2))
		Game.shake(0.45)
		if landed > 0:
			Game.hitstop(0.06, 0.08)
	elif fx == "small_wave":
		Fx.dust(front, 1.0)
		if char_id == "tomas":
			Fx.shockwave(front, 2.6, Color(1.0, 0.6, 0.3), 0.3)
	elif fx == "fury":
		Fx.fury_burst(global_position)
	elif fx == "fury_wave":
		Fx.fury_burst(front)
		Fx.shockwave(front, float(p.get("radius", 5.0)), Color(1.0, 0.25, 0.1), 0.35)
		Game.shake(0.4)
	elif fx == "slash":
		Fx.afterimage(self)
		Fx.shockwave(global_position, 3.0, Color(1.0, 0.7, 0.4), 0.25)
		if landed > 0:
			Game.hitstop(0.05, 0.1)
	elif fx == "fury_dash":
		Fx.afterimage(self)
		Fx.fury_burst(global_position)
	elif fx == "quake":
		Fx.explosion(front, 0.9)
		Fx.shockwave(front, float(p.get("radius", 8.0)), Color(1.0, 0.5, 0.15), 0.6)
		if landed > 0:
			Game.hitstop(0.09, 0.06)
	if p.get("stop", false) and landed > 0 and fx != "wave":
		Game.hitstop(0.05, 0.1)
	return landed


## One blow at one soldier, outside any swing (thrown back by a perfect block, bitten by a dog ...). h as in
## Unit.take_hit, its damage already scaled by atk_mult. Returns what take_hit did.
func hit_one(u: Unit, h: Dictionary, spark := Color(1.0, 0.75, 0.4)) -> int:
	h["source"] = self
	var was := Game.aside
	Game.aside = partner
	var at := u.global_position + Vector3(0, 1.1, 0)
	var res := u.take_hit(h)
	if res > 0:
		Fx.hit_spark(at, spark, String(h.get("kind", "light")) != "light", h.get("dir", forward()))
		if not partner:
			Fx.damage_number(at, float(h.get("damage", 0.0)), false)
		Game.add_hit()
		if attack_name != "musou" or state != State.ATTACK:
			add_fury(0.6)
	Game.aside = was
	return res


## Ivo's revolver: turns to the best soldier for the shot (see ATK_IVO), fires from the muzzle with a flash
## and a tracer, and hits that soldier (and anyone pressed against them). With no one to shoot, it fires
## at nothing straight ahead. Walls stop the shot: a soldier behind one is never picked.
func _revolver_shot(n: String, p: Dictionary) -> void:
	var dir := _shot_fwd.rotated(Vector3.UP, deg_to_rad(float(p.get("fan", 0.0)))) if p.has("fan") else forward()
	var rng := float(p.get("range", 16.0))
	var tgt := _shot_target(dir, rng, deg_to_rad(float(p.get("cone", 30.0))), p.get("spread", false))
	if tgt:
		face_now(flat_to(tgt.global_position).normalized())
		_shot_at[tgt.get_instance_id()] = true
	else:
		face_now(dir)
	var muzzle := _muzzle()
	var aim: Vector3 = tgt.global_position + Vector3(0, 1.15, 0) if tgt else muzzle + forward() * rng
	Fx.muzzle_flash(muzzle, (aim - muzzle).normalized())
	Sfx.event(String(p.get("sound", "revolver")), muzzle, 0.0, randf_range(0.96, 1.04), true)
	var tr := Projectile.new()
	tr.team = team
	tr.harmless = true
	tr.life = muzzle.distance_to(aim) / 160.0
	get_parent().add_child(tr)
	tr.launch(muzzle, (aim - muzzle).normalized() * 160.0)
	if tgt == null:
		return
	var q := p.duplicate()
	q.erase("special")
	q["with"] = "shot"
	q["offset"] = flat_to(tgt.global_position).length()
	q["radius"] = 0.35
	q["arc"] = 360
	q["damage"] = float(q.get("damage", 30)) * _power * atk_mult
	q["spark"] = Color(1.0, 0.8, 0.45)
	var landed := Combat.melee(self, q)
	if landed > 0:
		for k in landed:
			Game.add_hit()
		if n != "musou":
			add_fury(landed * (0.5 if n.begins_with("charge") else 0.85))
		Game.shake(0.18 if String(q.get("kind", "light")) != "light" else 0.08)
		Sfx.event(String(_fs.hit), aim, -6.0, 1.15, true)
		if Combat.last_crits > 0:
			_crit_feedback()
		if String(q.get("kind", "")) == "blast":
			Fx.shockwave(tgt.global_position, 2.2, Color(1.0, 0.7, 0.4), 0.25)
	if q.get("stop", false) and landed > 0:
		Game.hitstop(0.05, 0.1)


## The soldier a shot goes to: the locked-on one if in reach, else the nearest close to the line of fire
## (`cone` radians either side of `dir`) that a wall doesn't hide. `spread` shots pass over soldiers this
## attack has already shot while others are left.
func _shot_target(dir: Vector3, rng: float, cone: float, spread: bool) -> Unit:
	var free := func(u: Unit) -> bool:
		return Game.level == null or Game.level.line_clear(global_position + Vector3(0, 0.5, 0), u.global_position)
	if lock_target and is_instance_valid(lock_target) and not lock_target.dead \
			and global_position.distance_to(lock_target.global_position) < rng \
			and not (spread and _shot_at.has(lock_target.get_instance_id())):
		var lt := flat_to(lock_target.global_position)
		if lt.length() < 1.0 or dir.angle_to(lt.normalized()) < cone + 0.35:
			return lock_target
	var best: Unit = null
	var best_score := INF
	for u in Game.units_near(global_position, rng, -1, team):
		if u.dead or u.team == Game.TEAM_NEUTRAL:
			continue
		var to := flat_to(u.global_position)
		var d := to.length()
		var ang := dir.angle_to(to.normalized()) if d > 0.3 else 0.0
		if ang > cone:
			continue
		var score := d + ang * 6.0
		if spread and _shot_at.has(u.get_instance_id()):
			score += 100.0
		if score < best_score and free.call(u):
			best_score = score
			best = u
	return best


## Where the revolver's muzzle is: the model's muzzle bone, else in front of the left hand.
func _muzzle() -> Vector3:
	if skeleton:
		var b := skeleton.find_bone("muzzle")
		if b >= 0:
			return (skeleton.global_transform * skeleton.get_bone_global_pose(b)).origin
	return global_position + Vector3(0, 1.4, 0) + forward() * 0.9


## The sound of a blow: the weapon's swing and hit (per fighter: SoundEvents.FIGHTERS), plate ringing if
## armour was struck, a heavy thump under finishers and charge attacks, a crowd tumbling when one blow
## fells many, the ground cracking under slams. Long combos rise slightly in pitch and weight.
func _strike_sfx(n: String, p: Dictionary, heavy: bool, landed: int, final_musou: bool, swing := true) -> void:
	var fx := String(p.get("fx", ""))
	# what struck: the weapon, or the shield, the hose, the chain ... ("with", see SoundEvents.FIGHTERS)
	var own: Array = _fs.get("with", {}).get(p.get("with", ""), [_fs.swing, _fs.hit])
	var hand := global_position + Vector3(0, 1.2, 0)
	var at := global_position + forward() * 1.5 + Vector3(0, 1.0, 0)
	var esc := clampf(float(Game.combo) / 80.0, 0.0, 1.0)
	if p.has("center"):
		at = p.center + Vector3(0, 1.0, 0)
	if swing and own[0] != "":
		Sfx.event(String(own[0]) + ("_heavy" if heavy else ""), hand, 0.0, 1.0, true)
	if landed > 0:
		if own[1] != "":
			Sfx.event(String(own[1]) + ("_heavy" if heavy else ""), at, 1.5 * esc, 1.0 + 0.035 * esc, true)
		if Combat.last_armored > 0:
			Sfx.event("hit_armor", at, 0.0, 1.0, true)
		if final_musou or p.get("stop", false) or (n.begins_with("charge") and heavy):
			Sfx.event("hit_finisher", at, 0.0, 0.95 if _fs.get("slam", false) else 1.0, true)
		if Combat.last_kos >= 3:
			Sfx.event("kill_crowd", at, minf(0.0, -6.0 + Combat.last_kos), 1.0, true)
	var ground := global_position + forward() * float(p.get("offset", 0.0))
	if final_musou:
		Sfx.event("musou_blast", global_position + Vector3(0, 1.0, 0), 0.0, 1.0, true)
	elif fx == "quake":
		Sfx.event("ground_slam", ground, 2.0, 0.9, true)
		Sfx.event("musou_blast", ground, -7.0, 1.1, true)   # a big area move
	elif fx == "wave" or fx == "fury_wave":
		Sfx.event("shockwave", ground, 0.0, 1.0, true)
		if _fs.get("slam", false):
			Sfx.event("ground_slam", ground, -3.0, 1.0, true)
	elif fx == "small_wave" and _fs.get("slam", false):
		Sfx.event("ground_slam", ground, -5.0, 1.05, true)


func _on_attack_end(n: String) -> void:
	if n == "enter":
		_strike_in()
		return
	if n == "musou":
		invuln = false
		if cam and not Duo.at_one():
			cam.reset_zoom()
	if n == "dodge":
		invuln = false
	super_armor = false
	_set_trail(false)
	kit.ended(n)
	if data_dash(n):
		invuln = false
	if not n in combo_list or combo_step >= combo_list.size():
		combo_step = 0
	extra_vel = Vector3.ZERO
	var q := queued
	queued = ""
	if q == "light" and n in combo_list and combo_step < combo_list.size():
		_light()
		return
	if q == "charge" and n in combo_list:
		_charge()
		return
	combo_step = 0
	_to_idle()


func data_dash(n: String) -> bool:
	return bool(atk.get(n, {}).get("dash", false))


func _interrupt() -> void:
	super._interrupt()
	if state == State.ATTACK:
		kit.ended(attack_name)
	_set_trail(false)
	combo_step = 0
	queued = ""
	super_armor = false
	if attack_name in ["musou", "dodge", "enter"] or data_dash(attack_name):
		invuln = false


func add_fury(v: float) -> void:
	var was_full := fury >= FURY_MAX
	fury = minf(FURY_MAX, fury + v)
	fury_changed.emit(fury, FURY_MAX)
	if fury >= FURY_MAX and not was_full and not partner:
		Sfx.event("fury_ready")
		if not Duo.both_ready():             # (then there is more to say, see Duo)
			Game.say("Fury ready! Press %s" % UiKit.key_for("musou"), Color(1.0, 0.4, 0.25))


var _crit_t := 0.0


## Critical hit: a flash of slow motion (once per swing), a sharp ring and shake.
func _crit_feedback() -> void:
	var now := Game.clock()
	Sfx.event("crit", global_position + forward() * 1.5 + Vector3(0, 1.1, 0), 0.0, 1.0, true)
	Game.shake(0.35)
	Game.rumble(0.25, 0.45, 0.1)
	if now - _crit_t > 0.35 and attack_name != "musou":
		_crit_t = now
		Game.hitstop(0.05, 0.08)


# --- lock-on ------------------------------------------------------------------------------

func _update_lock() -> void:
	if partner:
		return      # (whom they have an eye on is their own business: PartnerMind)
	if hands.tapped("lock_on"):
		if lock_target:
			set_lock(null)
		else:
			set_lock(find_lock_target(null, false))
			if lock_target == null:
				Sfx.play("ui_move", null, -10.0, 0.7, 0.0)
	if lock_target == null:
		return
	if not is_instance_valid(lock_target) or lock_target.dead:
		var old := lock_target
		set_lock(find_lock_target(old if is_instance_valid(old) else null, true))
	elif global_position.distance_to(lock_target.global_position) > LOCK_RANGE + 12.0:
		set_lock(null)


## Best enemy to lock on to: officers / named enemies first, then whatever is
## closest to the centre of the camera view.
func find_lock_target(exclude: Unit, named_only: bool) -> Unit:
	var best: Unit = null
	var best_score := INF
	var view := cam.flat_forward() if cam else forward()
	for u in Game.units_near(global_position, LOCK_RANGE, Game.TEAM_REGIME):
		if u == exclude or u.dead or (named_only and not u.named):
			continue
		var to := flat_to(u.global_position)
		var ang := view.angle_to(to.normalized()) if to.length() > 0.1 else 0.0
		var score := to.length() * (0.35 if u.named else 1.0) + ang * 9.0
		if score < best_score:
			best_score = score
			best = u
	return best


func set_lock(u: Unit) -> void:
	if u == lock_target:
		return
	lock_target = u
	lock_changed.emit(u)
	if u:
		Game.focus_changed.emit(u)
		Sfx.play("ui_confirm", null, -10.0, 1.3, 0.0)


func _react(kind: String, dir: Vector3, h: Dictionary) -> void:
	# stray bullets don't interrupt the hero's swings
	if kind == "bullet" and state == State.ATTACK:
		return
	var from_boss: bool = h.get("source") is Boss
	if steady_t > 0.0 and kind != "blast":
		knock += dir * 0.8   # standing steady after breaking free: the blow hurts, nothing more
		return
	if state in [State.DOWN, State.GETUP] and not from_boss and kind != "blast":
		return   # common soldiers can't throw a hero who is already down back into the air
	if state == State.AIR or position.y > ground_y + 0.05:
		_air_lifts += 1
		if _air_lifts > AIR_LIFTS + (1 if kind == "blast" else 0):
			knock += dir * 0.6   # no endless juggling: after a couple of blows (or bombs) the hero just falls
			return
	else:
		_air_lifts = 0
	super._react(kind, dir, h)


## Keeps the hero from being stun-locked. Fills the stun meter while staggered, floored or in the air
## and breaks free when it is full; lets Dodge cancel a stagger and Dodge or Attack get up at once from
## the ground. Returns true when it has taken the hero's input for this frame.
func _stun_guard(delta: float) -> bool:
	steady_t = maxf(steady_t - delta, 0.0)
	_dodge_out_cd = maxf(_dodge_out_cd - delta, 0.0)
	if state == State.DOWN and state_time <= delta:
		floored.emit()
	match state:
		State.HIT:
			_stun_meter += delta
		State.DOWN, State.AIR:
			_stun_meter += delta * 0.5
		State.GETUP:
			pass
		_:
			_stun_meter = maxf(_stun_meter - BREAK_DRAIN * delta, 0.0)
	if _stun_meter >= BREAK_AT and state in [State.HIT, State.DOWN]:
		_break_free()
		return true
	if state == State.HIT and state_time >= DODGE_OUT_AT and _dodge_out_cd <= 0.0 \
			and hands.tapped("dodge"):
		_dodge_out_cd = DODGE_OUT_CD
		_to_idle()
		_dodge()
		return true
	if state == State.DOWN and state_time >= QUICK_RISE_AT and state_time < down_duration - 0.1 \
			and (hands.tapped("dodge") or hands.tapped("attack")):
		state_time = down_duration   # _update_state stands the hero up (invulnerable) this frame
		Sfx.event("cloth", global_position + Vector3(0, 0.5, 0), -4.0, 1.1, true)
		return true
	return false


## The hero shakes off a chain of blows: a shove that throws the nearest soldiers back, then a moment
## in which blows still hurt but can't stagger or floor them (steady_t).
func _break_free() -> void:
	_stun_meter = 0.0
	steady_t = STEADY_TIME
	breakouts += 1
	if state == State.DOWN:
		state_time = down_duration   # straight up again (invulnerable while getting up)
	else:
		knock = Vector3.ZERO
		_to_idle()
		play("idle", 0.1)
	for u in Game.units_near(global_position, BREAK_RADIUS, Game.TEAM_REGIME):
		var e := u as Unit
		if e == null or e.dead or e is Boss or e is ArmoredCar:
			continue
		var away := flat_to(e.global_position)
		away = away.normalized() if away.length() > 0.1 else -e.forward()
		if e.state in [State.IDLE, State.MOVE, State.ATTACK, State.HIT]:
			e._stagger(away, 7.0 / e.weight, 0.45)
		else:
			e.knock += away * 4.0
	var c := global_position + Vector3(0, 0.3, 0)
	Fx.shockwave(c, BREAK_RADIUS, Color(1.0, 0.82, 0.45), 0.35)
	Fx.dust(global_position, 1.4)
	Fx.afterimage(self, Color(1.0, 0.8, 0.4))
	Sfx.event("effort_" + String(_fs.voice), global_position + Vector3(0, 1.6, 0), 0.0, float(_fs.pitch), true)
	FaceLife.shout(self, 0.6)
	Sfx.event("shockwave", c, -6.0, 1.25, true)
	Game.rumble(0.25, 0.5, 0.15)


## Out of combat for a while (no blow given or taken, no hostile soldier close by), wounds
## slowly close: healing starts gently after CALM_DELAY and reaches REGEN_RATE within 3 s.
func _recover(delta: float) -> void:
	calm_t += delta
	if state in [State.ATTACK, State.HIT, State.AIR, State.DOWN, State.GUARD]:
		calm_t = 0.0
	_calm_scan -= delta
	if _calm_scan <= 0.0:
		_calm_scan = 0.4
		for u in Game.units_near(global_position, CALM_RADIUS, Game.TEAM_REGIME):
			if is_instance_valid(u) and not u.dead and u is Enemy and (u as Enemy).passive == 0:
				calm_t = 0.0
				break
	if partner and hp < max_hp:
		hp = minf(max_hp, hp + max_hp * Duo.MENDS * delta)      # whoever is not in the player's hands gets their breath back
		hp_changed.emit(hp, max_hp)
	var was := regenerating
	regenerating = not dead and calm_t >= CALM_DELAY and hp < max_hp
	if regenerating:
		var ramp := clampf((calm_t - CALM_DELAY) / 3.0, 0.2, 1.0)
		heal(max_hp * REGEN_RATE * ramp * delta)
	if was != regenerating:
		regen_changed.emit(regenerating)


func _on_damaged(h: Dictionary) -> void:
	calm_t = 0.0
	var dmg: float = h.get("damage", 0.0)
	if not partner:
		Game.damage_taken += dmg
	add_fury(dmg * 0.06)
	hp_changed.emit(hp, max_hp)
	Sfx.event("hurt_" + String(_fs.voice), global_position + Vector3(0, 1.6, 0), 0.0, float(_fs.pitch), true)
	Game.shake(0.2)
	var heavy := String(h.get("kind", "light")) != "light"
	Game.rumble(0.35 if heavy else 0.2, 0.7 if heavy else 0.3, 0.25 if heavy else 0.12)


func heal(amount: float) -> void:
	var before := hp
	super.heal(amount)
	hp_changed.emit(hp, max_hp)
	if hp - before > max_hp * 0.02:   # a real heal, not the slow regeneration
		Fx.heal_glow(self, (hp - before) / max_hp)


func _on_death(_h: Dictionary) -> void:
	hp_changed.emit(0.0, max_hp)
	Sfx.event("ko_" + String(_fs.voice), global_position + Vector3(0, 1.4, 0), 0.0, float(_fs.pitch), true)
	_set_trail(false)
	aura.emitting = false
	_aura_sparks.emitting = false
	kit.died()


## While the other one of the two is still on their feet, nobody dies: they are knocked out, lie there, and the fight goes
## on without them until they come round (Duo).
func _die(h: Dictionary, dir: Vector3) -> void:
	if not Duo.goes_on_without(self):
		super._die(h, dir)
		return
	fallen = true
	broken = true                # nothing hurts them any more, nobody aims at them
	invuln = false
	_interrupt()
	super_armor = false
	Game.unregister(self)
	if state == State.AIR or position.y > ground_y + 0.05 or String(h.get("kind", "")) in ["launch", "blast"]:
		_launch(dir, maxf(4.0, float(h.get("lift", 7.0)) * 0.6), float(h.get("force", 4.0)) / weight)
	else:
		_knockdown(dir, float(h.get("force", 4.0)) / weight)
	_on_death(h)
	fell.emit(self)


## Back on their feet, with `share` of their health.
func come_round(share: float) -> void:
	if not fallen:
		return
	fallen = false
	broken = false
	hp = max_hp * share
	hp_changed.emit(hp, max_hp)
	_stun_meter = 0.0
	Game.register(self)
	kit.risen()
	if state == State.AIR:
		return                   # (still in the air? Then they get up when they have landed)
	state = State.DOWN
	state_time = 1.0
	down_duration = 0.0          # _update_state stands them up
	Fx.heal_glow(self, share)


## Whoever is knocked out stays on the ground.
func _update_state(delta: float) -> void:
	if not fallen:
		super._update_state(delta)


func _fade_out() -> void:
	pass  # the player's body stays


var _finisher_t := -100.0


## The hero has struck down an officer: a moment of slow motion and a zoom in.
func officer_finisher(_e: Node3D) -> void:
	var now := Game.clock()
	if attack_name == "musou" or now - _finisher_t < 6.0 or dead:
		return
	_finisher_t = now
	Game.slowmo(0.22, 0.95)
	if cam:
		cam.punch(16.0, 2.2, 0.5)
	Game.rumble(0.6, 1.0, 0.35)
	Sfx.event("slowmo", null, 1.0, 1.0)
	Sfx.event("hit_finisher", global_position + Vector3(0, 1, 0), 3.0, 0.85, true)
	Sfx.duck(-6.0, 0.7, 1.0)


func _footstep() -> void:
	Sfx.footstep(self, false, true, 1.0)


func _body_event() -> String:
	return "bodyfall"


func celebrate() -> void:
	state = State.GUARD
	invuln = true
	move_dir = Vector3.ZERO
	_set_trail(false)
	play("victory", 0.3)
	kit.celebrate()


# --- sub-weapons ------------------------------------------------------------------------------

func _sub_select() -> void:
	var old := sub_sel
	if hands.tapped("sub_next"):
		sub_sel = (sub_sel + 1) % SUBS.size()
	elif hands.tapped("sub_prev"):
		sub_sel = (sub_sel + SUBS.size() - 1) % SUBS.size()
	for i in SUBS.size():
		if hands.tapped("sub_%d" % (i + 1)):
			sub_sel = i
	if sub_sel != old:
		Sfx.play("ui_move", null, -8.0, 1.2, 0.0)
		sub_changed.emit(SUBS[sub_sel], subs)


func select_sub(i: int) -> void:
	sub_sel = clampi(i, 0, SUBS.size() - 1)
	sub_changed.emit(SUBS[sub_sel], subs)


## Throws the selected sub-weapon. Returns false if the pouch is empty.
func _use_sub() -> bool:
	var k: String = SUBS[sub_sel]
	if int(subs.get(k, 0)) <= 0:
		Game.say("No %s left - find supplies" % SUB_NAMES[k].to_lower(), Game.COL_BAD)
		Sfx.play("ui_move", null, -8.0, 0.6, 0.0)
		return false
	subs[k] = int(subs[k]) - 1
	sub_changed.emit(k, subs)
	_sub_kind = k
	combo_step = 0
	queued = ""
	if k != "flare" and k != "smoke":
		_auto_face()
	elif _wish.length() > 0.2:
		face_now(_wish)
	super_armor = false
	_set_trail(false)
	if has_anim("throw"):
		start_attack("throw", 1.15, 0.05)
	else:
		_release_sub()
	return true


func _release_sub() -> void:
	var k := _sub_kind
	if k == "":
		return
	_sub_kind = ""
	var from := global_position + Vector3(0, 1.7, 0) + forward() * 0.4
	var at: Vector3
	match k:
		"smoke":
			at = global_position + forward() * 5.0
		"flare":
			at = global_position
			Sfx.play("flare_launch", global_position + Vector3(0, 1.5, 0), -2.0)
		_:
			at = _throw_target(10.0, 16.0)
	Thrown.launch(self, k, from, at)
	Sfx.event("cloth", global_position + Vector3(0, 1.4, 0), 3.0, 0.9, true)


## Where to throw: the locked-on officer, else the thickest group of soldiers ahead, else `dist` ahead.
func _throw_target(dist: float, max_range: float) -> Vector3:
	if lock_target and is_instance_valid(lock_target) and not lock_target.dead and \
			global_position.distance_to(lock_target.global_position) < max_range:
		return lock_target.global_position
	var best := Vector3.INF
	var best_n := 0
	for u in Game.units_near(global_position + forward() * dist * 0.6, max_range * 0.7, Game.TEAM_REGIME):
		var to := flat_to(u.global_position)
		if to.length() < 3.0 or to.length() > max_range or forward().angle_to(to.normalized()) > deg_to_rad(50):
			continue
		var n: int = Game.units_near(u.global_position, 4.0, Game.TEAM_REGIME).size()
		if n > best_n:
			best_n = n
			best = u.global_position
	if best != Vector3.INF:
		return best
	return global_position + forward() * dist


## Adds sub-weapons from a supply crate. Returns what was found (empty if the pouch was full).
func resupply() -> String:
	var got: PackedStringArray = []
	for k in SUBS:
		var add := 2 if k == "molotov" else 1
		var n := mini(int(SUB_MAX[k]), int(subs[k]) + add)
		if n > int(subs[k]):
			got.append("%s +%d" % [SUB_NAMES[k], n - int(subs[k])])
			subs[k] = n
	sub_changed.emit(SUBS[sub_sel], subs)
	return ", ".join(got)


# --- Vesna's Fury: a chain of blurred dash-slashes through the crowd -----------------------------

func _vesna_musou_move(t: float) -> void:
	invuln = true
	if t < 0.4 or t > 2.25:
		return
	# every ~0.17 s she darts towards the next soldier (or keeps her line)
	var seg := int((t - 0.4) / 0.17)
	if seg != int(_musou_dir.y):
		_musou_dir.y = seg
		var flat := Vector3(_musou_dir.x, 0, _musou_dir.z)
		var e: Node = null
		var best := INF
		for u in Game.units_near(global_position, 9.0, Game.TEAM_REGIME):
			var to := flat_to(u.global_position)
			var sc := to.length() + (0.0 if flat.length() < 0.1 else flat.angle_to(to) * 1.5)
			if sc < best and to.length() > 1.2:
				best = sc
				e = u
		var nd := flat_to(e.global_position).normalized() if e else -flat.rotated(Vector3.UP, randf_range(-1.0, 1.0))
		if nd.length() < 0.1:
			nd = forward()
		_musou_dir = Vector3(nd.x, seg, nd.z)
		face_now(nd)
		Fx.afterimage(self)
	var d := Vector3(_musou_dir.x, 0, _musou_dir.z)
	var k := fmod(t - 0.4, 0.17) / 0.17
	extra_vel = d * 24.0 * (1.0 - k)
