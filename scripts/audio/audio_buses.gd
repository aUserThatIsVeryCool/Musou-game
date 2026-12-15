class_name AudioBuses
## The mixer, built in code at start-up (Settings sets the Music, SFX and Voice volumes on top):
##   Master      hard limiter: nothing clips, however many hits land at once
##   Music       ducking gain (Fury, boss entrances, big explosions, cut-scene voices)
##   SFX         gentle compressor, then a low-pass (slow motion, low health)
##     Combat    weapons, impacts, guns, foley
##     Voice     the fighters' and soldiers' voices
##     World     ambience loops and distant sounds (ducks with the music, a little less)
##     UI        menus
##     Reverb    the open-air reverb of the stage (fed by Area3D sends, see Sfx.set_space)
##     ReverbRoom the reverb of enclosed places (courtyards, gateways, halls)
## A bus can only send to a bus before it, so the parents come first.

const LAYOUT := [["Music", "Master"], ["SFX", "Master"], ["Combat", "SFX"], ["Voice", "SFX"], ["World", "SFX"],
	["UI", "SFX"], ["Reverb", "SFX"], ["ReverbRoom", "SFX"]]

## Effect slots (index on their bus).
const FX_DUCK := 0      # Music and World: AudioEffectAmplify
const FX_COMP := 0      # SFX: AudioEffectCompressor
const FX_LOWPASS := 1   # SFX: AudioEffectLowPassFilter (off until needed)
const FX_REVERB := 0    # Reverb and ReverbRoom: AudioEffectReverb


static func setup() -> void:
	for pair in LAYOUT:
		var n: String = pair[0]
		if AudioServer.get_bus_index(n) == -1:
			AudioServer.add_bus()
			AudioServer.set_bus_name(AudioServer.bus_count - 1, n)
		AudioServer.set_bus_send(AudioServer.get_bus_index(n), pair[1])
	var master := AudioServer.get_bus_index("Master")
	if AudioServer.get_bus_effect_count(master) == 0:
		var lim := AudioEffectHardLimiter.new()
		lim.ceiling_db = -1.5
		lim.pre_gain_db = 2.0
		lim.release = 0.12
		AudioServer.add_bus_effect(master, lim)
	for n in ["Music", "World"]:
		var i := AudioServer.get_bus_index(n)
		if AudioServer.get_bus_effect_count(i) == 0:
			AudioServer.add_bus_effect(i, AudioEffectAmplify.new())
	var sfx := AudioServer.get_bus_index("SFX")
	if AudioServer.get_bus_effect_count(sfx) == 0:
		var comp := AudioEffectCompressor.new()
		comp.threshold = -12.0
		comp.ratio = 2.0
		comp.attack_us = 2000.0   # lets the crack of a blow through before it acts
		comp.release_ms = 250.0
		comp.gain = 1.0
		AudioServer.add_bus_effect(sfx, comp)
		var lp := AudioEffectLowPassFilter.new()
		lp.cutoff_hz = 20000.0
		lp.resonance = 0.6
		lp.db = AudioEffectFilter.FILTER_12DB
		AudioServer.add_bus_effect(sfx, lp, FX_LOWPASS)
		AudioServer.set_bus_effect_enabled(sfx, FX_LOWPASS, false)
	for n in ["Reverb", "ReverbRoom"]:
		var i := AudioServer.get_bus_index(n)
		if AudioServer.get_bus_effect_count(i) == 0:
			var rv := AudioEffectReverb.new()
			rv.dry = 0.0
			rv.wet = 1.0
			AudioServer.add_bus_effect(i, rv)


static func effect(bus: String, slot: int) -> AudioEffect:
	var i := AudioServer.get_bus_index(bus)
	if i < 0 or slot >= AudioServer.get_bus_effect_count(i):
		return null
	return AudioServer.get_bus_effect(i, slot)


## Sets a reverb bus from a SoundEvents.SPACES preset.
static func set_reverb(bus: String, preset: Dictionary) -> void:
	var rv := effect(bus, FX_REVERB) as AudioEffectReverb
	if rv == null:
		return
	rv.room_size = float(preset.get("room", 0.5))
	rv.damping = float(preset.get("damp", 0.5))
	rv.spread = float(preset.get("spread", 1.0))
	rv.predelay_msec = float(preset.get("pre", 40.0))
	rv.predelay_feedback = float(preset.get("fb", 0.3))
	rv.hipass = float(preset.get("hp", 0.1))
