class_name SoundEvents
## The sound design as data: categories (voice limits, bus, how far a sound carries), named events
## (layers of sample groups with volume, pitch range, delay and chance), fallbacks for groups that
## have no recordings yet, the fighters' weapons and voices, and the acoustics of each stage.
## Sfx plays them: Sfx.event("hit_blade", pos). The group names are the files in res://assets/sfx:
## a group "hit_blade" is hit_blade_1.wav, hit_blade_2.wav ... (or a single hit_blade.wav); how many
## variants there are is found out at runtime.

## Sound categories. max: voices at once (the farthest / quietest is stolen when a louder one comes);
## prio: weight in that contest; unit: distance (m) at full volume; far: beyond this a sound is not
## played at all; cut: the distance low-pass (far sounds lose their highs above this); bus: mixer bus.
const CATS := {
	"hit": {"max": 6, "prio": 3, "unit": 9.0, "far": 60.0, "cut": 7000.0, "bus": &"Combat"},
	"gore": {"max": 4, "prio": 2, "unit": 7.0, "far": 40.0, "cut": 7000.0, "bus": &"Combat"},
	"impact": {"max": 4, "prio": 4, "unit": 12.0, "far": 90.0, "cut": 6000.0, "bus": &"Combat"},
	"swing": {"max": 5, "prio": 2, "unit": 7.0, "far": 40.0, "cut": 8000.0, "bus": &"Combat"},
	"block": {"max": 3, "prio": 3, "unit": 9.0, "far": 60.0, "cut": 7000.0, "bus": &"Combat"},
	"effort": {"max": 2, "prio": 5, "unit": 9.0, "far": 50.0, "cut": 9000.0, "bus": &"Voice"},
	"pain": {"max": 3, "prio": 2, "unit": 7.0, "far": 45.0, "cut": 7000.0, "bus": &"Voice"},
	"death": {"max": 4, "prio": 3, "unit": 8.0, "far": 55.0, "cut": 7000.0, "bus": &"Voice"},
	"shout": {"max": 3, "prio": 3, "unit": 12.0, "far": 110.0, "cut": 6000.0, "bus": &"Voice"},
	"boss": {"max": 2, "prio": 5, "unit": 12.0, "far": 80.0, "cut": 8000.0, "bus": &"Voice"},
	"crowd": {"max": 3, "prio": 2, "unit": 13.0, "far": 120.0, "cut": 6000.0, "bus": &"Voice"},
	"step": {"max": 6, "prio": 1, "unit": 3.0, "far": 18.0, "cut": 9000.0, "bus": &"Combat"},
	"foley": {"max": 5, "prio": 1, "unit": 5.0, "far": 30.0, "cut": 8000.0, "bus": &"Combat"},
	"gun": {"max": 5, "prio": 3, "unit": 14.0, "far": 140.0, "cut": 5000.0, "bus": &"Combat"},
	"gun_far": {"max": 3, "prio": 1, "unit": 40.0, "far": 400.0, "cut": 3000.0, "bus": &"World"},
	"blast": {"max": 3, "prio": 5, "unit": 22.0, "far": 260.0, "cut": 4000.0, "bus": &"Combat"},
	"naval": {"max": 4, "prio": 5, "unit": 90.0, "far": 900.0, "cut": 5000.0, "bus": &"World"},
	"misc": {"max": 10, "prio": 2, "unit": 8.0, "far": 90.0, "cut": 9000.0, "bus": &"Combat"},
	"world": {"max": 6, "prio": 2, "unit": 12.0, "far": 160.0, "cut": 6000.0, "bus": &"World"},
	"ui": {"max": 4, "prio": 9, "unit": 10.0, "far": 1e6, "cut": 20000.0, "bus": &"UI"},
}

## Which category the old Sfx.play() names belong to (anything else is "misc").
const LEGACY_CAT := {
	"hit": "hit", "hit_heavy": "impact", "clang": "block", "swing": "swing", "swing_heavy": "swing",
	"whoosh_super": "swing", "pain": "pain", "death": "death", "player_hurt": "effort", "battle_cry": "shout",
	"cough": "pain", "dog_bark": "shout", "dog_growl": "pain", "dog_yelp": "death", "whistle": "shout",
	"gunshot": "gun", "sniper_shot": "gun", "mg_burst": "gun", "bullet_whiz": "gun", "explosion": "blast",
	"statue_crash": "blast", "wood_crash": "impact", "door_break": "impact", "glass_break": "impact",
	"footstep": "step", "ui_move": "ui", "ui_confirm": "ui", "broadcast": "world", "pa_chime": "world",
	"mortar_whistle": "world", "thunder": "world", "bell_toll_distant": "world", "cheer_distant": "world",
	"revolver": "gun", "mg_start": "gun", "mg_tail": "gun", "horse_neigh": "shout", "horse_snort": "pain",
	"horse_fall": "impact", "dummy_hit": "hit", "dummy_wood": "foley", "revolver_cock": "foley",
	"pigeons_up": "world", "pigeon_coo": "world",
}

## Groups that are another name on disk (the male hurt voice keeps the old player_hurt files).
const ALIAS := {"male_hurt": "player_hurt"}

## What plays while a group has no recordings: [group, pitch multiplier, volume offset dB].
## Groups without an entry (and without files) are silent.
const FALLBACK := {
	"shield_bash": ["hit_shield", 0.8, 3.0], "shield_ring": ["parry", 0.8, 0.0], "shield_whirl": ["whoosh_super", 1.1, -4.0],
	"shield_beat": ["hit_shield", 0.9, 3.0], "shield_plant": ["ground_slam", 1.1, 0.0], "ricochet": ["clang", 1.5, -4.0],
	"fem2_attack": ["fem_attack", 0.9, 0.0], "fem2_hurt": ["fem_hurt", 0.9, 0.0], "fem2_cry": ["fem_cry", 0.92, 0.0],
	"fem2_ko": ["fem_ko", 0.92, 0.0],
	"fem3_attack": ["fem_attack", 1.03, 0.0], "fem3_hurt": ["fem_hurt", 1.04, 0.0], "fem3_cry": ["fem_cry", 1.03, 0.0],
	"fem3_ko": ["fem_ko", 1.04, 0.0],
	"male3_attack": ["male_attack", 0.9, 0.0], "male3_hurt": ["male_hurt", 0.9, 0.0], "male3_cry": ["battle_cry", 0.92, 0.0],
	"male3_ko": ["male_ko", 0.92, 0.0],
	"male4_attack": ["male2_attack", 0.94, 0.0], "male4_hurt": ["male2_hurt", 0.94, 0.0],
	"male4_cry": ["male2_cry", 0.95, 0.0], "male4_ko": ["male2_ko", 0.95, 0.0],
	"mask_attack": ["male2_attack", 0.86, -2.0], "mask_hurt": ["male2_hurt", 0.88, -2.0], "mask_cry": ["male2_cry", 0.9, -2.0],
	"mask_ko": ["male2_ko", 0.9, -2.0],
	"owl_shot": ["sniper_shot", 1.0, 0.0], "bolt_cycle": ["revolver_cock", 0.8, 0.0], "wire_snap": ["parry", 1.4, -6.0],
	"swing_chain": ["swing_polearm", 1.1, 0.0], "hit_chain": ["hit_blunt", 1.1, 0.0], "chain_handle": ["gear_rattle", 1.0, 0.0],
	"anchor_slam": ["ground_slam", 0.84, 4.0], "anchor_drag": ["hit_chain", 0.62, 2.0], "swing_anchor": ["swing_heavy_blunt", 0.82, 2.0],
	"chain_run": ["swing_chain", 0.80, 4.0], "wave_surge": ["water_burst", 0.72, 5.0],
	"nine_bark": ["dog_bark", 0.95, 0.0], "nine_growl": ["dog_growl", 1.0, 0.0], "nine_whine": ["dog_yelp", 1.1, -6.0],
	"pack_bark": ["dog_bark", 0.9, 2.0], "axe_chop": ["hit_blade", 0.8, 2.0], "metal_split": ["clang", 0.7, 0.0],
	"water_hit": ["blood_splat", 0.8, 0.0], "water_burst": ["explosion", 1.3, -8.0], "steam_hiss": ["gas_hiss", 1.2, -4.0],
	"swing_polearm": ["swing", 0.86, 0.0], "swing_heavy_blunt": ["swing_heavy", 1.0, 0.0],
	"swing_blade": ["swing", 1.12, -1.0], "hit_blade": ["hit", 1.06, 0.0], "hit_blunt": ["hit", 0.84, 0.0],
	"hit_armor": ["clang", 0.78, -9.0], "hit_shield": ["clang", 0.68, -3.0], "hit_finisher": ["hit_heavy", 0.72, -2.0],
	"ground_slam": ["hit_heavy", 0.58, 0.0], "parry": ["clang", 1.25, -2.0], "bodyfall": ["footstep", 0.62, 2.0],
	"cloth": ["swing", 0.72, -4.0], "land": ["footstep", 0.75, 0.0], "step_stone": ["footstep", 1.0, 0.0],
	"step_dirt": ["footstep", 0.88, -1.0], "step_metal": ["footstep", 1.18, 0.0], "armor_step": ["footstep", 0.8, 0.0],
	"fem_hurt": ["player_hurt", 1.2, 0.0], "fem_cry": ["battle_cry", 1.22, 0.0], "fem_ko": ["player_hurt", 1.12, 0.0],
	"male_ko": ["player_hurt", 0.86, 0.0], "fury_start": ["whoosh_super", 1.0, 0.0],
	"musou_blast": ["explosion", 0.78, -2.0], "gun_distant": ["gunshot", 0.72, -6.0],
	"step_snow": ["step_dirt", 1.15, -1.0], "step_snow_run": ["step_snow", 1.04, 1.5], "ice_break": ["glass_break", 0.7, -6.0],
	"ice_crack": ["ship_groan", 1.5, -4.0], "avalanche": ["statue_crash", 0.55, 3.0], "snow_slide": ["wave_surge", 0.8, -4.0],
	"arc": ["wire_snap", 1.3, -2.0], "arc_big": ["explosion", 1.35, -3.0], "logs_roll": ["wood_crash", 0.7, 3.0],
	"log_hit": ["bodyfall", 0.85, 0.0], "power_down": ["statue_creak", 0.5, 0.0], "crow": ["gull", 0.6, -4.0],
	"ui_paper": ["ui_move", 1.0, 2.0], "ui_stamp": ["ui_confirm", 1.0, 4.0], "ui_type": ["hit", 1.3, -2.0],
}

## Single recordings that sit off the rest of their group: a volume trim (dB) by file name.
const TRIM := {"gunshot_3": 4.5, "gunshot_4": 3.5, "gunshot_5": 3.5,
	# the bone cracks and blood splats were recorded about 5 dB under the other gore sounds
	"bone_crack_1": 4.0, "bone_crack_2": 4.0, "bone_crack_3": 4.0, "bone_crack_4": 4.0,
	"blood_splat_1": 4.0, "blood_splat_2": 4.0, "blood_splat_3": 4.0, "blood_splat_4": 4.0}

## Groups made of some files of another group: [file names without extension].
const SUBSETS := {"ui_type_key": ["ui_type_1", "ui_type_2"], "ui_type_bell": ["ui_type_3"]}

## Loops that may start in the middle of a battle (Sfx.warm_rest).
const LOOPS := ["wind_city_loop", "march_loop", "army_run_loop", "radio_static_loop", "fire_loop", "heartbeat_loop", "ring_crowd_loop", "crowd_chant_loop",
	"mg_loop", "flamethrower_loop", "horse_gallop_loop", "engine_loop", "barge_engine_loop", "train_loop", "tram_loop", "water_jet_loop", "arc_loop"]

## Named events. cat: category (above); max: instances of this event at once; cd: seconds before it
## may play again; layers: g group, v volume dB, p pitch range, d delay (s), c chance (0..1), fb / fbp /
## fbv: a fallback for this layer only (group, pitch, volume). far: [event, metres] played instead
## beyond that distance. duck: [depth dB, hold s, release s] for the music and ambience (scaled by
## closeness for positional events).
## Levels: the hero's hits lead (about -10 LUFS momentary at the source), swings sit some 8 dB under them,
## efforts and pains under the hits, footsteps and cloth well under everything.
const EVENTS := {
	# --- weapons ---------------------------------------------------------------------------------------------
	"swing_polearm": {"cat": "swing", "max": 3, "cd": 0.03, "layers": [
		{"g": "swing_polearm", "v": -7.5, "p": [0.95, 1.05]}]},
	"swing_polearm_heavy": {"cat": "swing", "max": 3, "cd": 0.03, "layers": [
		{"g": "swing_polearm", "v": -4.5, "p": [0.84, 0.92]}, {"g": "cloth", "v": -12.0, "p": [0.9, 1.0], "c": 0.6}]},
	"swing_blunt": {"cat": "swing", "max": 3, "cd": 0.03, "layers": [
		{"g": "swing_heavy_blunt", "v": -8.0, "p": [1.0, 1.1]}]},
	"swing_blunt_heavy": {"cat": "swing", "max": 3, "cd": 0.03, "layers": [
		{"g": "swing_heavy_blunt", "v": -5.0, "p": [0.86, 0.95]}]},
	"swing_blade": {"cat": "swing", "max": 3, "cd": 0.025, "layers": [
		{"g": "swing_blade", "v": -9.5, "p": [1.0, 1.14]}]},
	"swing_blade_heavy": {"cat": "swing", "max": 3, "cd": 0.025, "layers": [
		{"g": "swing_blade", "v": -6.0, "p": [0.9, 1.0]}, {"g": "cloth", "v": -12.0, "p": [1.0, 1.1], "c": 0.6}]},
	"hit_blade": {"cat": "hit", "max": 4, "cd": 0.03, "layers": [
		{"g": "hit_blade", "v": 7.5, "p": [0.95, 1.07]}]},
	"hit_blade_heavy": {"cat": "hit", "max": 4, "cd": 0.03, "layers": [
		{"g": "hit_blade", "v": 9.5, "p": [0.88, 0.97]}, {"g": "hit_blunt", "v": 0.0, "p": [0.8, 0.9]}]},
	"hit_blunt": {"cat": "hit", "max": 4, "cd": 0.03, "layers": [
		{"g": "hit_blunt", "v": 8.5, "p": [0.95, 1.06]}]},
	"hit_blunt_heavy": {"cat": "hit", "max": 4, "cd": 0.03, "layers": [
		{"g": "hit_blunt", "v": 11.0, "p": [0.82, 0.92]}]},
	# Halina's shield: driven into people, planted, thrown, beaten with the baton
	"swing_shield": {"cat": "swing", "max": 3, "cd": 0.03, "layers": [
		{"g": "swing_heavy_blunt", "v": -8.0, "p": [0.84, 0.92]}]},
	"swing_shield_heavy": {"cat": "swing", "max": 3, "cd": 0.03, "layers": [
		{"g": "swing_heavy_blunt", "v": -5.0, "p": [0.74, 0.82]}, {"g": "cloth", "v": -11.0, "p": [0.85, 0.95], "c": 0.6}]},
	"hit_bash": {"cat": "hit", "max": 4, "cd": 0.03, "layers": [
		{"g": "shield_bash", "v": 4.0, "p": [0.98, 1.08]}]},
	"hit_bash_heavy": {"cat": "hit", "max": 4, "cd": 0.03, "layers": [
		{"g": "shield_bash", "v": 6.0, "p": [0.88, 0.97]}, {"g": "hit_blunt", "v": 3.0, "p": [0.78, 0.86]}]},
	"shield_plant": {"cat": "impact", "max": 2, "cd": 0.1, "layers": [{"g": "shield_plant", "v": 2.0, "p": [0.95, 1.05]}]},
	"shield_beat": {"cat": "impact", "max": 2, "cd": 0.1, "layers": [
		{"g": "shield_beat", "v": 2.0, "p": [0.97, 1.03]}, {"g": "shield_ring", "v": -10.0, "p": [0.8, 0.86]}]},
	"shield_throw": {"cat": "swing", "max": 1, "cd": 0.2, "layers": [
		{"g": "shield_whirl", "v": -3.0, "p": [0.98, 1.04]}, {"g": "swing_heavy_blunt", "v": -5.0, "p": [0.9, 1.0]}]},
	"shield_catch": {"cat": "block", "max": 1, "cd": 0.2, "layers": [
		{"g": "shield_ring", "v": 0.0, "p": [0.92, 1.0]}, {"g": "cloth", "v": -8.0, "p": [0.9, 1.0]}]},
	"shield_ricochet": {"cat": "impact", "max": 2, "cd": 0.1, "layers": [
		{"g": "ricochet", "v": 0.0, "p": [0.9, 1.05]}, {"g": "shield_ring", "v": 0.0, "p": [0.95, 1.05]}]},
	"perfect_block": {"cat": "impact", "max": 2, "cd": 0.06, "duck": [-4.0, 0.25, 0.5], "layers": [
		{"g": "shield_ring", "v": 5.0, "p": [0.97, 1.03]}, {"g": "shield_bash", "v": 3.0, "p": [0.82, 0.9]},
		{"g": "hit_finisher", "v": -3.0, "p": [1.0, 1.08]}]},
	# No. 307 behind his mask
	"mask_breath": {"cat": "effort", "max": 1, "cd": 3.0, "layers": [{"g": "mask_breath", "v": -4.0, "p": [0.96, 1.03]}]},
	"mutiny_call": {"cat": "effort", "max": 2, "cd": 0.1, "layers": [
		{"g": "mask_cry", "v": -3.0, "p": [0.97, 1.05]}, {"g": "enemy_charge", "v": -4.0, "p": [0.95, 1.05], "d": 0.16}]},
	"rifle_shot": {"cat": "gun", "max": 4, "cd": 0.03, "far": ["gun_far", 48.0], "layers": [
		{"g": "gunshot", "v": 1.0, "p": [0.9, 0.98]}]},
	"volley": {"cat": "gun", "max": 2, "cd": 0.2, "layers": [
		{"g": "gunshot", "v": 0.0, "p": [0.94, 1.02], "d": 0.03}, {"g": "gunshot", "v": -1.0, "p": [0.88, 0.96], "d": 0.075},
		{"g": "gunshot", "v": -2.0, "p": [0.98, 1.06], "d": 0.12}, {"g": "gun_distant", "v": 2.0, "p": [0.95, 1.05], "d": 0.1}]},
	"bolt_cycle": {"cat": "foley", "max": 2, "cd": 0.08, "layers": [{"g": "bolt_cycle", "v": 0.0, "p": [0.97, 1.04]}]},
	# Runa's long rifle, her wire and her owl
	"owl_shot": {"cat": "gun", "max": 3, "cd": 0.04, "far": ["gun_far", 60.0], "layers": [
		{"g": "owl_shot", "v": 1.0, "p": [0.97, 1.03]}]},
	"owl_shot_heavy": {"cat": "gun", "max": 2, "cd": 0.1, "duck": [-4.0, 0.3, 0.6], "layers": [
		{"g": "owl_shot", "v": 4.0, "p": [0.84, 0.9]}, {"g": "gun_distant", "v": 0.0, "p": [0.8, 0.9], "d": 0.06}]},
	"casing": {"cat": "foley", "max": 3, "cd": 0.05, "layers": [{"g": "casing", "v": 2.0, "p": [0.95, 1.06], "c": 0.8}]},
	"wire_set": {"cat": "foley", "max": 1, "cd": 0.1, "layers": [{"g": "wire_set", "v": 0.0, "p": [0.97, 1.03]}]},
	"wire_snap": {"cat": "impact", "max": 2, "cd": 0.05, "layers": [
		{"g": "wire_snap", "v": 3.0, "p": [0.95, 1.05]}, {"g": "swing_blade", "v": -4.0, "p": [1.1, 1.2]}]},
	"owl_call": {"cat": "shout", "max": 1, "cd": 1.0, "layers": [{"g": "owl_call", "v": -5.0, "p": [0.98, 1.02]}]},
	# Radek's chain, Nine and the pack
	"swing_chain": {"cat": "swing", "max": 3, "cd": 0.03, "layers": [{"g": "swing_chain", "v": -5.0, "p": [0.97, 1.06]}]},
	"swing_chain_heavy": {"cat": "swing", "max": 3, "cd": 0.03, "layers": [
		{"g": "swing_chain", "v": -2.0, "p": [0.84, 0.93]}, {"g": "swing_polearm", "v": -8.0, "p": [0.84, 0.92]}]},
	"hit_chain": {"cat": "hit", "max": 4, "cd": 0.03, "layers": [{"g": "hit_chain", "v": 4.0, "p": [0.96, 1.07]}]},
	"hit_chain_heavy": {"cat": "hit", "max": 4, "cd": 0.03, "layers": [
		{"g": "hit_chain", "v": 6.0, "p": [0.85, 0.94]}, {"g": "hit_blunt", "v": 4.0, "p": [0.8, 0.9]}]},
	# Commodore Skarn's anchor and the wave he calls up
	"swing_anchor": {"cat": "swing", "max": 2, "cd": 0.12, "layers": [
		{"g": "swing_anchor", "v": 2.0, "p": [0.94, 1.04]}, {"g": "swing_chain", "v": -7.0, "p": [0.72, 0.82]}]},
	"swing_anchor_heavy": {"cat": "swing", "max": 2, "cd": 0.12, "layers": [
		{"g": "swing_anchor", "v": 4.0, "p": [0.84, 0.92]}, {"g": "swing_chain", "v": -4.0, "p": [0.66, 0.76]}]},
	"anchor_slam": {"cat": "blast", "max": 2, "cd": 0.2, "layers": [
		{"g": "anchor_slam", "v": 5.0, "p": [0.95, 1.04]}, {"g": "hit_chain", "v": -5.0, "p": [0.66, 0.76], "d": 0.06},
		{"g": "debris", "v": -8.0, "p": [0.92, 1.06], "d": 0.12, "c": 0.7}]},
	"anchor_drag": {"cat": "impact", "max": 2, "cd": 0.12, "layers": [{"g": "anchor_drag", "v": 2.0, "p": [0.94, 1.05]}]},
	"chain_run": {"cat": "misc", "max": 2, "cd": 0.12, "layers": [{"g": "chain_run", "v": 1.0, "p": [0.95, 1.05]}]},
	"hit_anchor": {"cat": "hit", "max": 4, "cd": 0.03, "layers": [
		{"g": "hit_chain", "v": 5.0, "p": [0.74, 0.84]}, {"g": "hit_blunt", "v": 5.0, "p": [0.78, 0.88]}]},
	"wave_surge": {"cat": "blast", "max": 2, "cd": 0.2, "layers": [{"g": "wave_surge", "v": 3.0, "p": [0.95, 1.04]}]},
	"chain_handle": {"cat": "foley", "max": 2, "cd": 0.15, "layers": [{"g": "chain_handle", "v": -4.0, "p": [0.95, 1.05]}]},
	"dog_command": {"cat": "effort", "max": 1, "cd": 0.3, "layers": [
		{"g": "dog_command", "v": -1.0, "p": [0.98, 1.02], "fb": "male2_attack", "fbp": 1.1, "fbv": -4.0}]},
	"nine_bark": {"cat": "shout", "max": 2, "cd": 0.15, "layers": [{"g": "nine_bark", "v": -2.0, "p": [0.95, 1.05]}]},
	"pack_bark": {"cat": "shout", "max": 3, "cd": 0.12, "layers": [{"g": "pack_bark", "v": -2.0, "p": [0.92, 1.08]}]},
	"nine_growl": {"cat": "pain", "max": 1, "cd": 0.8, "layers": [{"g": "nine_growl", "v": 1.0, "p": [0.96, 1.04]}]},
	"nine_whine": {"cat": "pain", "max": 1, "cd": 0.8, "layers": [{"g": "nine_whine", "v": -6.0, "p": [0.97, 1.04]}]},
	"pack_howl": {"cat": "shout", "max": 1, "cd": 1.0, "duck": [-6.0, 1.2, 1.2], "layers": [
		{"g": "pack_howl", "v": 3.0}, {"g": "pack_bark", "v": -2.0, "d": 0.8}]},
	# August's axe and water
	"swing_axe": {"cat": "swing", "max": 3, "cd": 0.03, "layers": [{"g": "swing_heavy_blunt", "v": -7.0, "p": [0.92, 1.0]}]},
	"swing_axe_heavy": {"cat": "swing", "max": 3, "cd": 0.03, "layers": [
		{"g": "swing_heavy_blunt", "v": -4.0, "p": [0.78, 0.86]}, {"g": "cloth", "v": -11.0, "p": [0.85, 0.95], "c": 0.6}]},
	"hit_axe": {"cat": "hit", "max": 4, "cd": 0.03, "layers": [{"g": "axe_chop", "v": 4.0, "p": [0.97, 1.07]}]},
	"hit_axe_heavy": {"cat": "hit", "max": 4, "cd": 0.03, "layers": [
		{"g": "axe_chop", "v": 6.0, "p": [0.86, 0.95]}, {"g": "hit_blunt", "v": 3.0, "p": [0.78, 0.86]}]},
	"metal_split": {"cat": "impact", "max": 2, "cd": 0.15, "layers": [{"g": "metal_split", "v": 4.0, "p": [0.95, 1.05]}]},
	"water_start": {"cat": "misc", "max": 2, "cd": 0.1, "layers": [{"g": "water_jet_start", "v": 1.0, "p": [0.96, 1.05]}]},
	"water_end": {"cat": "misc", "max": 2, "cd": 0.1, "layers": [{"g": "water_jet_end", "v": -1.0, "p": [0.96, 1.05]}]},
	"water_hit": {"cat": "hit", "max": 3, "cd": 0.07, "layers": [{"g": "water_hit", "v": 1.0, "p": [0.92, 1.1]}]},
	"water_burst": {"cat": "blast", "max": 3, "cd": 0.08, "layers": [
		{"g": "water_burst", "v": 2.0, "p": [0.92, 1.06]}, {"g": "ground_slam", "v": -2.0, "p": [0.95, 1.05]}]},
	"steam": {"cat": "misc", "max": 3, "cd": 0.12, "layers": [{"g": "steam_hiss", "v": -1.0, "p": [0.94, 1.08]}]},
	"misfire": {"cat": "foley", "max": 2, "cd": 0.08, "layers": [{"g": "revolver_cock", "v": -5.0, "p": [1.2, 1.38]}]},   # wet powder
	"gear_drop": {"cat": "foley", "max": 3, "cd": 0.06, "layers": [
		{"g": "clang", "v": -13.0, "p": [0.92, 1.2]}, {"g": "gear_rattle", "v": -5.0, "p": [0.9, 1.05]}]},
	"hit_bite": {"cat": "hit", "max": 2, "cd": 0.05, "layers": [
		{"g": "hit_blade", "v": 2.0, "p": [1.2, 1.35]}]},
	"hit_armor": {"cat": "hit", "max": 3, "cd": 0.04, "layers": [
		{"g": "hit_armor", "v": -1.0, "p": [0.92, 1.08]}]},
	"hit_shield": {"cat": "block", "max": 3, "cd": 0.04, "layers": [
		{"g": "hit_shield", "v": -2.0, "p": [0.92, 1.06]}]},
	"parry": {"cat": "block", "max": 3, "cd": 0.04, "layers": [
		{"g": "parry", "v": 3.0, "p": [0.95, 1.08]}, {"g": "clang", "v": -10.0, "p": [1.1, 1.25]}]},
	"guard_break": {"cat": "impact", "max": 2, "cd": 0.1, "layers": [
		{"g": "parry", "v": 4.0, "p": [0.8, 0.9]}, {"g": "clang", "v": -1.0, "p": [0.75, 0.82]},
		{"g": "hit_shield", "v": -4.0, "p": [0.85, 0.95]}]},
	"hit_finisher": {"cat": "impact", "max": 2, "cd": 0.2, "layers": [
		{"g": "hit_finisher", "v": 4.0, "p": [0.95, 1.05]}]},
	"ground_slam": {"cat": "impact", "max": 2, "cd": 0.25, "layers": [
		{"g": "ground_slam", "v": 8.0, "p": [0.92, 1.05]}, {"g": "debris", "v": -9.0, "p": [0.95, 1.1], "d": 0.12, "c": 0.35}]},
	"debris": {"cat": "impact", "max": 1, "cd": 0.5, "layers": [{"g": "debris", "v": -5.0, "p": [0.92, 1.06]}]},
	"shockwave": {"cat": "impact", "max": 2, "cd": 0.08, "layers": [
		{"g": "hit_heavy", "v": -1.0, "p": [0.78, 0.84]}]},
	"kill_crowd": {"cat": "impact", "max": 2, "cd": 0.25, "layers": [
		{"g": "kill_crowd", "v": 4.0, "p": [0.95, 1.05], "d": 0.08}]},
	# --- blood (Gore; only with Settings.gore >= 1): wet layers under the hits, which stay in the lead --------
	"flesh_hit": {"cat": "gore", "max": 3, "cd": 0.03, "layers": [
		{"g": "flesh_hit", "v": 1.0, "p": [0.92, 1.08]}]},
	"flesh_heavy": {"cat": "gore", "max": 2, "cd": 0.05, "layers": [
		{"g": "flesh_heavy", "v": 2.5, "p": [0.9, 1.04]}, {"g": "blood_splat", "v": -9.0, "p": [0.95, 1.08], "d": 0.2, "c": 0.5}]},
	"flesh_crunch": {"cat": "gore", "max": 2, "cd": 0.05, "layers": [
		{"g": "flesh_heavy", "v": 2.0, "p": [0.88, 0.98]}, {"g": "bone_crack", "v": 0.0, "p": [0.92, 1.06], "d": 0.015, "c": 0.8}]},
	"blood_spurt": {"cat": "gore", "max": 2, "cd": 0.15, "layers": [
		{"g": "blood_spurt", "v": -5.0, "p": [0.92, 1.08]}]},
	"blood_splat": {"cat": "gore", "max": 2, "cd": 0.12, "layers": [
		{"g": "blood_splat", "v": -8.0, "p": [0.9, 1.1]}]},
	"crit": {"cat": "impact", "max": 2, "cd": 0.05, "layers": [
		{"g": "clang", "v": -4.0, "p": [1.45, 1.55]}, {"g": "hit_heavy", "v": -2.0, "p": [1.2, 1.3]}]},
	"musou_blast": {"cat": "blast", "max": 1, "cd": 0.6, "duck": [-8.0, 0.5, 1.2], "layers": [
		{"g": "musou_blast", "v": 8.0, "p": [0.95, 1.02]}, {"g": "debris", "v": -3.0, "d": 0.25}]},
	"fury_ready": {"cat": "ui", "max": 1, "cd": 1.0, "layers": [{"g": "whoosh_super", "v": -10.0, "p": [1.38, 1.42]}]},
	"swap": {"cat": "ui", "max": 1, "cd": 0.1, "layers": [       # from one fighter to the other (Duo)
		{"g": "whoosh_super", "v": -9.0, "p": [1.18, 1.24]}, {"g": "cloth", "v": -6.0, "p": [0.95, 1.05]}]},
	"swap_ready": {"cat": "ui", "max": 1, "cd": 1.0, "layers": [ # the button works again
		{"g": "gear_rattle", "v": -5.0, "p": [1.05, 1.12]}, {"g": "cloth", "v": -9.0, "p": [1.0, 1.1], "d": 0.07}]},
	"slowmo": {"cat": "ui", "max": 2, "cd": 0.2, "layers": [{"g": "slowmo_whoosh", "v": -4.0, "p": [0.98, 1.02]}]},
	"counter": {"cat": "swing", "max": 1, "cd": 0.1, "layers": [{"g": "whoosh_super", "v": -6.0, "p": [1.35, 1.45]}]},
	# --- the fighters' voices (wordless efforts) ---------------------------------------------------------------
	"effort_fem": {"cat": "effort", "max": 1, "cd": 0.6, "layers": [{"g": "fem_attack", "v": -3.0, "p": [0.97, 1.03]}]},
	"effort_male": {"cat": "effort", "max": 1, "cd": 0.6, "layers": [{"g": "male_attack", "v": -3.0, "p": [0.97, 1.03]}]},
	"hurt_fem": {"cat": "effort", "max": 1, "cd": 0.4, "layers": [{"g": "fem_hurt", "v": -4.5, "p": [0.97, 1.03]}]},
	"hurt_male": {"cat": "effort", "max": 1, "cd": 0.4, "layers": [{"g": "male_hurt", "v": -3.5, "p": [0.97, 1.03]}]},
	"ko_fem": {"cat": "effort", "max": 1, "cd": 1.0, "layers": [{"g": "fem_ko", "v": -2.0}]},
	"ko_male": {"cat": "effort", "max": 1, "cd": 1.0, "layers": [{"g": "male_ko", "v": 1.0}]},
	"effort_fem2": {"cat": "effort", "max": 1, "cd": 0.6, "layers": [{"g": "fem2_attack", "v": -3.0, "p": [0.97, 1.03]}]},
	"hurt_fem2": {"cat": "effort", "max": 1, "cd": 0.4, "layers": [{"g": "fem2_hurt", "v": -4.0, "p": [0.97, 1.03]}]},
	"ko_fem2": {"cat": "effort", "max": 1, "cd": 1.0, "layers": [{"g": "fem2_ko", "v": -1.0}]},
	"fury_fem2": {"cat": "effort", "max": 1, "cd": 1.0, "duck": [-10.0, 1.6, 1.4], "layers": [
		{"g": "fury_start", "v": 2.0}, {"g": "fem2_cry", "v": -2.0, "p": [0.99, 1.01], "d": 0.05}]},
	"effort_fem3": {"cat": "effort", "max": 1, "cd": 0.6, "layers": [{"g": "fem3_attack", "v": -3.0, "p": [0.97, 1.03]}]},
	"hurt_fem3": {"cat": "effort", "max": 1, "cd": 0.4, "layers": [{"g": "fem3_hurt", "v": -6.0, "p": [0.97, 1.03]}]},
	"ko_fem3": {"cat": "effort", "max": 1, "cd": 1.0, "layers": [{"g": "fem3_ko", "v": -1.0}]},
	"fury_fem3": {"cat": "effort", "max": 1, "cd": 1.0, "duck": [-10.0, 1.6, 1.4], "layers": [
		{"g": "fury_start", "v": 2.0}, {"g": "fem3_cry", "v": -2.0, "p": [0.99, 1.01], "d": 0.05}]},
	"effort_male3": {"cat": "effort", "max": 1, "cd": 0.6, "layers": [{"g": "male3_attack", "v": -3.0, "p": [0.97, 1.03]}]},
	"hurt_male3": {"cat": "effort", "max": 1, "cd": 0.4, "layers": [{"g": "male3_hurt", "v": -4.0, "p": [0.97, 1.03]}]},
	"ko_male3": {"cat": "effort", "max": 1, "cd": 1.0, "layers": [{"g": "male3_ko", "v": -1.0}]},
	"fury_male3": {"cat": "effort", "max": 1, "cd": 1.0, "duck": [-10.0, 1.6, 1.4], "layers": [
		{"g": "fury_start", "v": 2.0}, {"g": "male3_cry", "v": -2.0, "p": [0.99, 1.01], "d": 0.05}]},
	"effort_male4": {"cat": "effort", "max": 1, "cd": 0.6, "layers": [{"g": "male4_attack", "v": -3.0, "p": [0.97, 1.03]}]},
	"hurt_male4": {"cat": "effort", "max": 1, "cd": 0.4, "layers": [{"g": "male4_hurt", "v": -4.0, "p": [0.97, 1.03]}]},
	"ko_male4": {"cat": "effort", "max": 1, "cd": 1.0, "layers": [{"g": "male4_ko", "v": -1.0}]},
	"fury_male4": {"cat": "effort", "max": 1, "cd": 1.0, "duck": [-10.0, 1.6, 1.4], "layers": [
		{"g": "fury_start", "v": 2.0}, {"g": "male4_cry", "v": -2.0, "p": [0.99, 1.01], "d": 0.05}]},
	"effort_mask": {"cat": "effort", "max": 1, "cd": 0.6, "layers": [{"g": "mask_attack", "v": -6.0, "p": [0.97, 1.03]}]},
	"hurt_mask": {"cat": "effort", "max": 1, "cd": 0.4, "layers": [{"g": "mask_hurt", "v": -4.0, "p": [0.97, 1.03]}]},
	"ko_mask": {"cat": "effort", "max": 1, "cd": 1.0, "layers": [{"g": "mask_ko", "v": -1.0}]},
	"fury_mask": {"cat": "effort", "max": 1, "cd": 1.0, "duck": [-10.0, 1.6, 1.4], "layers": [
		{"g": "fury_start", "v": 2.0}, {"g": "mask_cry", "v": -2.0, "p": [0.99, 1.01], "d": 0.05}]},
	"fury_fem": {"cat": "effort", "max": 1, "cd": 1.0, "duck": [-10.0, 1.6, 1.4], "layers": [
		{"g": "fury_start", "v": 2.0}, {"g": "fem_cry", "v": -2.5, "p": [0.99, 1.01], "d": 0.05}]},
	"fury_male": {"cat": "effort", "max": 1, "cd": 1.0, "duck": [-10.0, 1.6, 1.4], "layers": [
		{"g": "fury_start", "v": 2.0}, {"g": "battle_cry", "v": 1.0, "p": [0.99, 1.01], "d": 0.05}]},
	# Ivo: a second, gruffer male performer (male2_*)
	"effort_male2": {"cat": "effort", "max": 1, "cd": 0.6, "layers": [{"g": "male2_attack", "v": -3.0, "p": [0.96, 1.01]}]},
	"hurt_male2": {"cat": "effort", "max": 1, "cd": 0.4, "layers": [{"g": "male2_hurt", "v": -3.5, "p": [0.96, 1.01]}]},
	"ko_male2": {"cat": "effort", "max": 1, "cd": 1.0, "layers": [{"g": "male2_ko", "v": -1.0, "p": [0.97, 1.0]}]},
	"fury_male2": {"cat": "effort", "max": 1, "cd": 1.0, "duck": [-10.0, 1.6, 1.4], "layers": [
		{"g": "fury_start", "v": 2.0}, {"g": "male2_cry", "v": 3.0, "p": [0.98, 1.0], "d": 0.05}]},
	# --- the bosses, each with a voice of their own (Boss.speak: roar_, effort_, hurt_, ko_ + the boss's id) ------
	"roar_brask": {"cat": "boss", "max": 1, "cd": 1.5, "layers": [{"g": "brask_roar", "v": 1.0, "p": [0.97, 1.02]}]},
	"effort_brask": {"cat": "boss", "max": 1, "cd": 0.2, "layers": [{"g": "brask_attack", "v": -4.0, "p": [0.96, 1.03]}]},
	"hurt_brask": {"cat": "boss", "max": 1, "cd": 0.2, "layers": [{"g": "brask_hurt", "v": -3.0, "p": [0.96, 1.03]}]},
	"ko_brask": {"cat": "boss", "max": 1, "cd": 1.0, "layers": [{"g": "brask_death", "v": -2.0}]},
	"roar_marr": {"cat": "boss", "max": 1, "cd": 1.5, "layers": [{"g": "marr_roar", "v": -2.0, "p": [0.98, 1.03]}]},
	"effort_marr": {"cat": "boss", "max": 1, "cd": 0.2, "layers": [{"g": "marr_attack", "v": -6.5, "p": [0.97, 1.03]}]},
	"hurt_marr": {"cat": "boss", "max": 1, "cd": 0.2, "layers": [{"g": "marr_hurt", "v": -4.0, "p": [0.97, 1.03]}]},
	"ko_marr": {"cat": "boss", "max": 1, "cd": 1.0, "layers": [{"g": "marr_death", "v": -3.0}]},
	"laugh_marr": {"cat": "boss", "max": 1, "cd": 4.0, "layers": [{"g": "marr_laugh", "v": -1.0, "p": [0.98, 1.02]}]},
	"roar_kreutz": {"cat": "boss", "max": 1, "cd": 1.5, "layers": [{"g": "kreutz_roar", "v": 0.0, "p": [0.98, 1.03]}]},
	"effort_kreutz": {"cat": "boss", "max": 1, "cd": 0.2, "layers": [{"g": "kreutz_attack", "v": -4.0, "p": [0.97, 1.03]}]},
	"hurt_kreutz": {"cat": "boss", "max": 1, "cd": 0.2, "layers": [{"g": "kreutz_hurt", "v": -4.0, "p": [0.97, 1.03]}]},
	"ko_kreutz": {"cat": "boss", "max": 1, "cd": 1.0, "layers": [{"g": "kreutz_death", "v": -1.0}]},
	"roar_skarn": {"cat": "boss", "max": 1, "cd": 1.5, "layers": [{"g": "skarn_roar", "v": 1.0, "p": [0.97, 1.02]}]},
	"effort_skarn": {"cat": "boss", "max": 1, "cd": 0.2, "layers": [{"g": "skarn_attack", "v": -3.0, "p": [0.96, 1.03]}]},
	"hurt_skarn": {"cat": "boss", "max": 1, "cd": 0.2, "layers": [{"g": "skarn_hurt", "v": -2.0, "p": [0.96, 1.03]}]},
	"ko_skarn": {"cat": "boss", "max": 1, "cd": 1.0, "layers": [{"g": "skarn_death", "v": -3.0}]},
	"roar_vorn": {"cat": "boss", "max": 1, "cd": 1.5, "layers": [{"g": "vorn_roar", "v": 0.0, "p": [0.98, 1.02]}]},
	"effort_vorn": {"cat": "boss", "max": 1, "cd": 0.2, "layers": [{"g": "vorn_attack", "v": -3.0, "p": [0.96, 1.03]}]},
	"hurt_vorn": {"cat": "boss", "max": 1, "cd": 0.2, "layers": [{"g": "vorn_hurt", "v": -3.0, "p": [0.96, 1.03]}]},
	"ko_vorn": {"cat": "boss", "max": 1, "cd": 1.0, "layers": [{"g": "vorn_death", "v": -3.0}]},
	"roar_strahl": {"cat": "boss", "max": 1, "cd": 1.5, "layers": [{"g": "strahl_roar", "v": -3.0, "p": [0.98, 1.02]}]},
	"effort_strahl": {"cat": "boss", "max": 1, "cd": 0.2, "layers": [{"g": "strahl_attack", "v": -4.0, "p": [0.97, 1.02]}]},
	"hurt_strahl": {"cat": "boss", "max": 1, "cd": 0.2, "layers": [{"g": "strahl_hurt", "v": -4.0, "p": [0.97, 1.02]}]},
	"ko_strahl": {"cat": "boss", "max": 1, "cd": 1.0, "layers": [{"g": "strahl_death", "v": -2.5}]},
	"laugh_strahl": {"cat": "boss", "max": 1, "cd": 6.0, "layers": [{"g": "strahl_laugh", "v": -1.0, "p": [0.98, 1.02]}]},
	# --- soldiers' voices -------------------------------------------------------------------------------------
	"pain": {"cat": "pain", "max": 3, "cd": 0.1, "layers": [{"g": "pain", "v": -6.0, "p": [0.92, 1.08]}]},
	"death": {"cat": "death", "max": 3, "cd": 0.1, "layers": [{"g": "death", "v": -7.0, "p": [0.92, 1.08]}]},
	"enemy_alert": {"cat": "shout", "max": 2, "cd": 0.9, "layers": [{"g": "enemy_alert", "v": -6.0, "p": [0.9, 1.08]}]},
	"enemy_charge": {"cat": "shout", "max": 1, "cd": 6.0, "layers": [{"g": "enemy_charge", "v": -6.0, "p": [0.95, 1.05]}]},
	# the soldiers' ring round a duel: boots and shields as it closes, a gasp when their champion is hit hard,
	# cheers when the hero is, booing (Duel); the ring's own murmur is the loop ring_crowd_loop
	"ring_stomp": {"cat": "crowd", "max": 2, "cd": 0.3, "layers": [{"g": "ring_stomp", "v": -4.0, "p": [0.95, 1.03]}]},
	"ring_gasp": {"cat": "crowd", "max": 1, "cd": 3.0, "layers": [{"g": "ring_gasp", "v": -7.0, "p": [0.96, 1.03]}]},
	"ring_cheer": {"cat": "crowd", "max": 1, "cd": 3.0, "layers": [{"g": "ring_cheer", "v": -7.0, "p": [0.97, 1.03]}]},
	"ring_boo": {"cat": "crowd", "max": 1, "cd": 4.0, "layers": [{"g": "ring_boo", "v": -7.0, "p": [0.97, 1.03]}]},
	# --- our own side: a rebel's shout with a blow and when they fall (men and women), a group yelling together -----
	"rebel_attack": {"cat": "pain", "max": 1, "cd": 0.7, "layers": [{"g": "rebel_attack", "v": -13.0, "p": [0.92, 1.08]}]},
	"rebel_down": {"cat": "death", "max": 2, "cd": 0.2, "layers": [{"g": "rebel_down", "v": -13.0, "p": [0.93, 1.07]}]},
	"rebelf_attack": {"cat": "pain", "max": 1, "cd": 0.7, "layers": [{"g": "rebelf_attack", "v": -16.0, "p": [0.95, 1.06]}]},
	"rebelf_down": {"cat": "death", "max": 2, "cd": 0.2, "layers": [{"g": "rebelf_down", "v": -15.0, "p": [0.95, 1.06]}]},
	"rebel_cheer": {"cat": "crowd", "max": 1, "cd": 2.5, "layers": [
		{"g": "rebel_cheer", "v": -10.0, "p": [0.95, 1.04]}, {"g": "rebel_cheer", "v": -14.0, "p": [0.88, 0.95], "d": 0.22}]},
	# the townspeople: a scream when the fight comes to them, the street cheering once it is free
	"town_scream": {"cat": "crowd", "max": 1, "cd": 7.0, "layers": [{"g": "town_scream", "v": -21.0, "p": [0.93, 1.05]}]},
	"town_cheer": {"cat": "crowd", "max": 1, "cd": 6.0, "layers": [{"g": "town_cheer", "v": -12.0, "p": [0.97, 1.03]}]},
	# --- foley ---------------------------------------------------------------------------------------------------
	"step_stone": {"cat": "step", "max": 6, "cd": 0.0, "layers": [{"g": "step_stone", "v": -11.0, "p": [0.92, 1.08]}]},
	"step_dirt": {"cat": "step", "max": 6, "cd": 0.0, "layers": [{"g": "step_dirt", "v": -12.0, "p": [0.92, 1.08]}]},
	"step_metal": {"cat": "step", "max": 6, "cd": 0.0, "layers": [{"g": "step_metal", "v": -12.0, "p": [0.92, 1.08]}]},
	"step_wood": {"cat": "step", "max": 6, "cd": 0.0, "layers": [{"g": "step_wood", "v": -10.0, "p": [0.92, 1.08]}]},
	"step_wet": {"cat": "step", "max": 4, "cd": 0.05, "layers": [{"g": "step_wet", "v": -15.0, "p": [0.92, 1.12]}]},   # on top of the others in the rain
	"armor_step": {"cat": "step", "max": 3, "cd": 0.05, "layers": [{"g": "armor_step", "v": -15.0, "p": [0.9, 1.05]}]},
	"cloth": {"cat": "foley", "max": 3, "cd": 0.08, "layers": [{"g": "cloth", "v": -10.0, "p": [0.95, 1.1]}]},
	"dodge": {"cat": "foley", "max": 1, "cd": 0.1, "layers": [
		{"g": "cloth", "v": -5.0, "p": [0.95, 1.08]}, {"g": "land", "v": -11.0, "p": [1.0, 1.1], "d": 0.3}]},
	"land": {"cat": "foley", "max": 2, "cd": 0.1, "layers": [{"g": "land", "v": -6.0, "p": [0.95, 1.05]}]},
	"bodyfall": {"cat": "foley", "max": 4, "cd": 0.05, "layers": [{"g": "bodyfall", "v": -7.0, "p": [0.9, 1.08]}]},
	"bodyfall_gear": {"cat": "foley", "max": 4, "cd": 0.05, "layers": [
		{"g": "bodyfall", "v": -7.0, "p": [0.9, 1.08]}, {"g": "gear_rattle", "v": -13.0, "p": [0.92, 1.08], "d": 0.04, "c": 0.6}]},
	# --- gore (Dismember): a part chopped off, a soldier torn apart, a severed part landing ------------------------
	"sever": {"cat": "impact", "max": 2, "cd": 0.06, "layers": [
		{"g": "sever", "v": 3.0, "p": [0.92, 1.06]}, {"g": "bone_crack", "v": -4.0, "p": [0.9, 1.1], "d": 0.02, "c": 0.7}]},
	"gib": {"cat": "impact", "max": 2, "cd": 0.1, "layers": [
		{"g": "gib", "v": 4.0, "p": [0.9, 1.05]}, {"g": "flesh_heavy", "v": -1.0, "p": [0.85, 0.98], "d": 0.03},
		{"g": "bone_crack", "v": -5.0, "p": [0.8, 1.0], "d": 0.06, "c": 0.6}]},
	"gore_thud": {"cat": "foley", "max": 3, "cd": 0.05, "layers": [{"g": "flesh_heavy", "v": -12.0, "p": [1.1, 1.3]}]},
	# --- guns and explosions ------------------------------------------------------------------------------------
	"gunshot": {"cat": "gun", "max": 5, "cd": 0.03, "far": ["gun_far", 48.0], "layers": [
		{"g": "gunshot", "v": -3.0, "p": [0.94, 1.06]}]},
	"gun_far": {"cat": "gun_far", "max": 3, "cd": 0.12, "layers": [{"g": "gun_distant", "v": -1.0, "p": [0.94, 1.06]}]},
	"explosion": {"cat": "blast", "max": 3, "cd": 0.06, "duck": [-5.0, 0.25, 0.9], "layers": [
		{"g": "explosion", "v": 2.0, "p": [0.95, 1.05]}, {"g": "debris", "v": -8.0, "p": [0.95, 1.08], "d": 0.35, "c": 0.6}]},
	# Ivo's heavy revolver (a little louder than the soldiers' rifles) and its hammer
	"revolver": {"cat": "gun", "max": 3, "cd": 0.05, "far": ["gun_far", 48.0], "layers": [
		{"g": "revolver", "v": 0.0, "p": [0.96, 1.03]}]},
	"revolver_cock": {"cat": "foley", "max": 1, "cd": 0.2, "layers": [{"g": "revolver_cock", "v": -6.0, "p": [0.97, 1.03]}]},
	# the machine-gun nest: mg_start, then the positional loop mg_loop (Sfx.loop3d, about -7 dB), then mg_tail
	"mg_start": {"cat": "gun", "max": 2, "cd": 0.3, "layers": [{"g": "mg_start", "v": -3.0, "p": [0.98, 1.02]}]},
	"mg_tail": {"cat": "gun", "max": 2, "cd": 0.3, "layers": [{"g": "mg_tail", "v": -3.0, "p": [0.98, 1.02]}]},
	# the grenadiers: a lit fuse (a warning, so it carries) and the grenade landing
	"grenade_fuse": {"cat": "misc", "max": 3, "cd": 0.1, "layers": [{"g": "grenade_fuse", "v": -6.0, "p": [0.95, 1.05]}]},
	"grenade_bounce": {"cat": "misc", "max": 3, "cd": 0.05, "layers": [{"g": "grenade_bounce", "v": -2.0, "p": [0.92, 1.08]}]},
	# --- the harbour -----------------------------------------------------------------------------------------------
	"body_splash": {"cat": "impact", "max": 3, "cd": 0.08, "layers": [
		{"g": "splash_body", "v": 0.0, "p": [0.92, 1.08], "fb": "water_burst", "fbp": 1.3, "fbv": -5.0}]},
	"water_blast": {"cat": "blast", "max": 3, "cd": 0.06, "duck": [-4.0, 0.2, 0.8], "layers": [
		{"g": "water_blast", "v": 2.0, "p": [0.95, 1.05], "fb": "water_burst", "fbp": 0.65, "fbv": 1.0}]},
	# the cruiser: its broadside, the shells on their way in
	"naval_gun": {"cat": "naval", "max": 2, "cd": 0.2, "duck": [-4.0, 0.3, 1.2], "layers": [
		{"g": "naval_gun", "v": 1.0, "p": [0.96, 1.03], "fb": "explosion", "fbp": 0.6, "fbv": 0.0}]},
	"naval_gun_far": {"cat": "naval", "max": 3, "cd": 0.1, "layers": [
		{"g": "naval_gun_far", "v": 2.0, "p": [0.95, 1.04], "fb": "explosion", "fbp": 0.5, "fbv": -5.0}]},
	"shell_incoming": {"cat": "world", "max": 3, "cd": 0.1, "layers": [
		{"g": "shell_incoming", "v": 0.0, "p": [0.94, 1.06], "fb": "mortar_whistle", "fbp": 0.8, "fbv": 0.0}]},
	# the coastal gun
	"coast_gun": {"cat": "blast", "max": 2, "cd": 0.3, "duck": [-9.0, 0.6, 1.6], "layers": [
		{"g": "coast_gun", "v": 5.0, "p": [0.98, 1.02], "fb": "explosion", "fbp": 0.55, "fbv": 5.0}]},
	"gun_load": {"cat": "misc", "max": 2, "cd": 0.2, "layers": [
		{"g": "gun_load", "v": 2.0, "p": [0.96, 1.04], "fb": "clang", "fbp": 0.55, "fbv": 0.0}]},
	"ship_groan": {"cat": "naval", "max": 2, "cd": 1.0, "layers": [{"g": "ship_groan", "v": 2.0, "p": [0.94, 1.04]}]},
	"ship_sink": {"cat": "naval", "max": 1, "cd": 4.0, "layers": [{"g": "ship_sink", "v": 4.0, "p": [0.99, 1.01]}]},
	"ship_horn": {"cat": "naval", "max": 1, "cd": 3.0, "layers": [{"g": "ship_horn", "v": -1.0, "p": [0.97, 1.03]}]},
	"buoy_bell": {"cat": "world", "max": 1, "cd": 3.0, "layers": [{"g": "buoy_bell", "v": -6.0, "p": [0.97, 1.03]}]},
	"gull": {"cat": "world", "max": 3, "cd": 0.4, "layers": [{"g": "gull", "v": -7.0, "p": [0.93, 1.08]}]},
	# the berths: a hull goes down the slip, a load comes down, a landing barge runs onto the quay, the bridge drops
	"hull_launch": {"cat": "naval", "max": 1, "cd": 3.0, "duck": [-5.0, 2.0, 2.0], "layers": [
		{"g": "hull_launch", "v": 4.0, "p": [1.0, 1.0], "fb": "statue_creak", "fbp": 0.5, "fbv": 4.0}]},
	"cargo_crash": {"cat": "blast", "max": 2, "cd": 0.5, "duck": [-5.0, 0.4, 1.0], "layers": [
		{"g": "cargo_crash", "v": 3.0, "p": [0.97, 1.03], "fb": "statue_crash", "fbp": 0.9, "fbv": 2.0}]},
	"barge_land": {"cat": "impact", "max": 2, "cd": 0.4, "layers": [
		{"g": "barge_land", "v": 3.0, "p": [0.95, 1.05], "fb": "door_break", "fbp": 0.6, "fbv": 2.0}]},
	"drawbridge_move": {"cat": "naval", "max": 1, "cd": 2.0, "layers": [
		{"g": "drawbridge_move", "v": 2.0, "p": [1.0, 1.0], "fb": "statue_creak", "fbp": 0.6, "fbv": 2.0}]},
	"drawbridge_slam": {"cat": "blast", "max": 1, "cd": 1.0, "duck": [-4.0, 0.3, 0.8], "layers": [
		{"g": "drawbridge_slam", "v": 3.0, "p": [0.98, 1.02], "fb": "door_break", "fbp": 0.5, "fbv": 4.0}]},
	# --- mounted police (the gallop is the positional loop horse_gallop_loop) ------------------------------------
	"horse_neigh": {"cat": "shout", "max": 2, "cd": 1.5, "layers": [{"g": "horse_neigh", "v": -3.0, "p": [0.95, 1.05]}]},
	"horse_snort": {"cat": "pain", "max": 2, "cd": 0.8, "layers": [{"g": "horse_snort", "v": -6.0, "p": [0.93, 1.07]}]},
	"horse_fall": {"cat": "impact", "max": 2, "cd": 0.2, "layers": [
		{"g": "horse_fall", "v": 2.0, "p": [0.95, 1.03]}, {"g": "horse_neigh", "v": -8.0, "p": [1.05, 1.12], "c": 0.4}]},
	# --- training yard -------------------------------------------------------------------------------------------
	"dummy_hit": {"cat": "hit", "max": 4, "cd": 0.03, "layers": [{"g": "dummy_hit", "v": 0.0, "p": [0.92, 1.08]}]},
	"dummy_wood": {"cat": "foley", "max": 2, "cd": 0.3, "layers": [{"g": "dummy_wood", "v": -4.0, "p": [0.94, 1.06]}]},
	# --- trains, gates, banners ------------------------------------------------------------------------------------
	# the armoured train and the armoured tram (ArmouredTrain): their loops are train_loop and tram_loop
	"train_whistle": {"cat": "world", "max": 1, "cd": 3.0, "layers": [{"g": "train_whistle", "v": 3.0, "p": [0.97, 1.02]}]},
	"train_start": {"cat": "world", "max": 1, "cd": 3.0, "layers": [{"g": "train_start", "v": 1.0, "p": [0.98, 1.02]}]},
	"train_brake": {"cat": "world", "max": 1, "cd": 3.0, "layers": [{"g": "train_brake", "v": -2.0, "p": [0.97, 1.02]}]},
	"tram_bell": {"cat": "world", "max": 1, "cd": 1.0, "layers": [{"g": "tram_bell", "v": 0.0, "p": [0.99, 1.01]}]},
	"tram_brake": {"cat": "world", "max": 1, "cd": 3.0, "layers": [{"g": "tram_brake", "v": -3.0, "p": [0.97, 1.02]}]},
	"gate_open": {"cat": "naval", "max": 1, "cd": 1.0, "layers": [{"g": "gate_open", "v": -6.0}, {"g": "gate_slam", "v": -12.0, "p": [0.9, 0.94], "d": 2.6}]},
	"gate_slam": {"cat": "naval", "max": 1, "cd": 1.0, "duck": [-4.0, 0.3, 0.8], "layers": [{"g": "gate_slam", "v": -0.5, "p": [0.92, 0.98]}]},
	"banner_fall": {"cat": "world", "max": 3, "cd": 0.12, "layers": [{"g": "banner_fall", "v": 1.0, "p": [0.9, 1.08]}]},
	"paper_rip": {"cat": "world", "max": 2, "cd": 0.15, "layers": [{"g": "paper_rip", "v": -3.0, "p": [0.92, 1.1]}]},
	# --- the Kessel Dam: snow, ice, current, the works -----------------------------------------------------------
	"step_snow": {"cat": "step", "max": 6, "cd": 0.0, "layers": [{"g": "step_snow", "v": -13.0, "p": [0.93, 1.07]}]},
	"step_snow_run": {"cat": "step", "max": 6, "cd": 0.0, "layers": [{"g": "step_snow_run", "v": -11.5, "p": [0.93, 1.07]}]},
	"ice_crack": {"cat": "naval", "max": 2, "cd": 0.5, "layers": [{"g": "ice_crack", "v": 3.0, "p": [0.92, 1.04]}]},
	"ice_break": {"cat": "impact", "max": 3, "cd": 0.08, "layers": [
		{"g": "ice_break", "v": 1.0, "p": [0.94, 1.06]}, {"g": "splash_body", "v": -4.0, "p": [0.92, 1.04], "d": 0.14}]},
	"avalanche": {"cat": "naval", "max": 1, "cd": 8.0, "duck": [-6.0, 3.0, 4.0], "layers": [{"g": "avalanche", "v": 3.0}]},   # 13.7 s, full weight from 3 s to 10 s
	"snow_slide": {"cat": "world", "max": 2, "cd": 0.4, "layers": [{"g": "snow_slide", "v": 0.0, "p": [0.94, 1.05]}]},
	"fall_far": {"cat": "naval", "max": 2, "cd": 0.25, "layers": [
		{"g": "body_fall_far", "v": -6.0, "p": [0.95, 1.05], "fb": "bodyfall", "fbp": 0.72, "fbv": -8.0}]},
	"logs_roll": {"cat": "blast", "max": 2, "cd": 0.5, "duck": [-3.0, 0.4, 0.9], "layers": [{"g": "logs_roll", "v": 3.0, "p": [0.95, 1.04]}]},
	"log_hit": {"cat": "impact", "max": 4, "cd": 0.05, "layers": [{"g": "log_hit", "v": 1.0, "p": [0.9, 1.1]}]},
	# current
	"arc": {"cat": "blast", "max": 3, "cd": 0.04, "layers": [{"g": "arc", "v": -4.0, "p": [0.93, 1.07]}]},
	"arc_small": {"cat": "foley", "max": 3, "cd": 0.06, "layers": [{"g": "arc", "v": -13.0, "p": [1.15, 1.35]}]},   # sparks on the fence
	"arc_big": {"cat": "blast", "max": 2, "cd": 0.15, "duck": [-4.0, 0.25, 0.9], "layers": [
		{"g": "arc_big", "v": 1.0, "p": [0.95, 1.05]}, {"g": "arc", "v": -8.0, "p": [0.8, 0.9], "d": 0.05, "c": 0.7}]},
	"arc_ring": {"cat": "blast", "max": 2, "cd": 0.3, "duck": [-3.0, 0.2, 0.7], "layers": [
		{"g": "arc_big", "v": -4.0, "p": [1.1, 1.2]}, {"g": "arc", "v": -6.0, "p": [0.78, 0.88], "d": 0.08}]},
	"coil_charge": {"cat": "blast", "max": 1, "cd": 0.8, "layers": [{"g": "coil_charge", "v": -5.0, "p": [0.97, 1.05]}]},
	"power_down": {"cat": "naval", "max": 1, "cd": 4.0, "duck": [-4.0, 1.0, 2.5], "layers": [{"g": "power_down", "v": 2.0, "p": [0.98, 1.01]}]},
	# the works
	"cable_car_stop": {"cat": "misc", "max": 1, "cd": 2.0, "layers": [{"g": "cable_car_stop", "v": -5.0}]},   # when cable_car_loop is taken away
	"big_wheel": {"cat": "misc", "max": 1, "cd": 1.0, "layers": [{"g": "big_wheel", "v": -1.0, "p": [0.98, 1.02]}]},   # two turns, 2.7 s
	"sluice_open": {"cat": "naval", "max": 1, "cd": 3.0, "layers": [
		{"g": "sluice_open", "v": -6.0, "p": [0.98, 1.01]}, {"g": "water_burst", "v": -7.0, "p": [0.72, 0.8], "d": 7.4}]},   # 9.5 s; as loud as gate_open, water behind it
	# valley
	"crow": {"cat": "world", "max": 2, "cd": 0.8, "layers": [{"g": "crow", "v": -5.0, "p": [0.94, 1.05]}]},
	"station_bell": {"cat": "naval", "max": 1, "cd": 3.0, "layers": [{"g": "station_bell", "v": -5.0, "p": [0.98, 1.01]}]},
	"church_bell_far": {"cat": "naval", "max": 1, "cd": 20.0, "layers": [{"g": "church_bell_far", "v": -9.0}]},   # four strokes
	# --- UI -------------------------------------------------------------------------------------------------------
	"ui_move": {"cat": "ui", "max": 2, "cd": 0.03, "layers": [{"g": "ui_paper", "v": -16.0, "p": [0.95, 1.08]}]},
	"ui_open": {"cat": "ui", "max": 2, "cd": 0.08, "layers": [{"g": "ui_paper", "v": -12.0, "p": [0.9, 1.0]}]},
	"ui_confirm": {"cat": "ui", "max": 2, "cd": 0.05, "layers": [{"g": "ui_stamp", "v": -8.0, "p": [1.0, 1.08]}]},
	"ui_stamp": {"cat": "ui", "max": 2, "cd": 0.1, "layers": [
		{"g": "ui_stamp", "v": -1.0, "p": [0.95, 1.02], "fb": "hit_heavy", "fbp": 0.75, "fbv": -2.0}]},
	"ui_type": {"cat": "ui", "max": 3, "cd": 0.03, "layers": [
		{"g": "ui_type_key", "v": -4.0, "p": [0.95, 1.08], "fb": "hit", "fbp": 1.3, "fbv": -6.0}]},
	"ui_bell": {"cat": "ui", "max": 1, "cd": 0.5, "layers": [{"g": "ui_type_bell", "v": -2.0, "p": [0.99, 1.01]}]},
	"clock_tick": {"cat": "ui", "max": 1, "cd": 0.3, "layers": [{"g": "clock_tick", "v": -9.0, "p": [0.98, 1.02]}]},   # the last seconds of a countdown
	"level_up": {"cat": "ui", "max": 1, "cd": 1.0, "layers": [{"g": "level_up", "v": -3.0}]},
	"shutter": {"cat": "ui", "max": 1, "cd": 0.3, "layers": [{"g": "shutter", "v": 0.0}]},
}

## The fighters: swing / hit events for light and heavy blows, and their voices (pitch sets Mara and
## Vesna apart when they share recordings; Ivo has his own recordings, male2_*). with: the events of blows
## struck with something else than the main weapon (an attack's hit entry names it in "with").
const FIGHTERS := {
	"mara": {"swing": "swing_polearm", "hit": "hit_blade", "voice": "fem", "pitch": 0.97},
	"tomas": {"swing": "swing_blunt", "hit": "hit_blunt", "voice": "male", "pitch": 1.0, "slam": true},
	"vesna": {"swing": "swing_blade", "hit": "hit_blade", "voice": "fem", "pitch": 1.07, "quick": true},
	"ivo": {"swing": "swing_blade", "hit": "hit_blade", "voice": "male2", "pitch": 1.0},
	"halina": {"swing": "swing_blunt", "hit": "hit_blunt", "voice": "fem2", "pitch": 1.0, "slam": true,
		"with": {"shield": ["swing_shield", "hit_bash"]}},
	"nobody": {"swing": "swing_blade", "hit": "hit_blade", "voice": "mask", "pitch": 1.0,
		"with": {"butt": ["swing_blunt", "hit_blunt"]}},
	"august": {"swing": "swing_axe", "hit": "hit_axe", "voice": "male3", "pitch": 1.0, "slam": true,
		"with": {"water": ["", "water_hit"]}},
	"runa": {"swing": "swing_blade", "hit": "hit_blade", "voice": "fem3", "pitch": 1.0,
		"with": {"butt": ["swing_blunt", "hit_blunt"]}},
	"radek": {"swing": "swing_chain", "hit": "hit_chain", "voice": "male4", "pitch": 1.0, "slam": true,
		"with": {"sleeve": ["swing_blunt", "hit_blunt"]}},
}

## The soldiers' and bosses' weapons: swing and hit event bases ("" = none). hit may be a list (one is picked).
const WEAPONS := {
	"saber": {"swing": "swing_blade", "hit": "hit_blade"},
	"rifle": {"swing": "swing_blade", "hit": ["hit_blunt", "hit_blade"]},   # rifle butt or bayonet
	"baton": {"swing": "swing_blunt", "hit": "hit_blunt"},
	"mace": {"swing": "swing_blunt", "hit": "hit_blunt"},
	"anchor": {"swing": "swing_anchor", "hit": "hit_anchor"},
	"shield": {"swing": "swing_blunt", "hit": "hit_blunt"},
	"bite": {"swing": "", "hit": "hit_bite"},
	"club": {"swing": "swing_blade", "hit": ["hit_blunt", "hit_blade"]},
}

## Footstep surfaces by ground texture (Level.surface_at).
const SURFACES := {"cobblestone": "stone", "asphalt": "stone", "concrete": "stone", "plaza_tiles": "stone",
	"gravel": "dirt", "dirt": "dirt", "metal": "metal", "stone": "stone", "wood": "wood", "snow": "snow"}

## Acoustics. The open-air preset drives the "Reverb" bus, the enclosed one "ReverbRoom". room / damp /
## spread / pre (pre-delay ms) / fb (pre-delay feedback, the slap of facades) / hp (high-pass) set the
## reverb; send is how much of every positional sound goes to it, uni its uniformity.
const SPACES := {
	"street": {"room": 0.36, "damp": 0.6, "spread": 0.7, "pre": 42.0, "fb": 0.32, "hp": 0.15, "send": 0.12, "uni": 0.25},
	"plaza": {"room": 0.45, "damp": 0.55, "spread": 0.85, "pre": 65.0, "fb": 0.35, "hp": 0.12, "send": 0.17, "uni": 0.3},
	"prison": {"room": 0.55, "damp": 0.45, "spread": 0.8, "pre": 24.0, "fb": 0.36, "hp": 0.08, "send": 0.24, "uni": 0.35},
	"stone_room": {"room": 0.66, "damp": 0.38, "spread": 0.9, "pre": 14.0, "fb": 0.3, "hp": 0.06, "send": 0.33, "uni": 0.45},
	"foundry": {"room": 0.72, "damp": 0.22, "spread": 1.0, "pre": 48.0, "fb": 0.4, "hp": 0.06, "send": 0.24, "uni": 0.4},
	"hall": {"room": 0.8, "damp": 0.18, "spread": 1.0, "pre": 30.0, "fb": 0.38, "hp": 0.05, "send": 0.25, "uni": 0.45},
	"broadcast": {"room": 0.6, "damp": 0.48, "spread": 0.9, "pre": 30.0, "fb": 0.3, "hp": 0.1, "send": 0.27, "uni": 0.4},
}
