class_name BattleAudio
extends Node
## The battle's soundscape:
## - dynamic music: calm exploring music, combat music when soldiers close in, boss music for the
##   armoured car and Vorn, a dawn theme for the ending;
## - the Directorate's loudspeakers, which crackle out propaganda until their district is liberated;
## - the crowd's chants, which swell as the uprising's morale rises;
## - the tramp of many boots wherever a crowd of soldiers and rebels is running (only the few nearest units
##   have footsteps of their own, see Sfx.foley_slot);
## - moments of silence: when a district or a named enemy falls the music drops away for a few seconds -
##   only the wind, a bell somewhere across the city and distant cheering - then it comes back (breath).

const PROPAGANDA := [
	"Citizens: remain in your homes. The disturbance is being corrected.",
	"Order is freedom. Obedience is safety. The Directorate protects.",
	"Report all agitators to your block warden. Informers will be rewarded with bread.",
	"The so-called uprising is the work of foreign saboteurs. Do not believe their lies.",
	"Curfew is in effect. Anyone found in the streets is an enemy of the state.",
	"Grand Marshal Vorn watches over you. Sleep well, loyal citizens.",
	"Workers! Return to the foundries. The production quota will not wait.",
	"Rebellion is a sickness. The Iron Guard is the cure.",
	"Lower your eyes. Lower your voice. Kaldor is at peace.",
	"Those who shelter rebels will share their cells.",
]

var battle: Node
var mode := "auto"           # auto (explore/combat), intro, boss, dawn, none
var _combat := false
var _calm_t := 0.0
var _scan := 0.0
var _bc_t := 18.0
var _line := 0
var _has_explore := false
var explore_track := "music_explore"   # stages may swap these (e.g. the prison's stealth theme)
var combat_track := "music_battle"
var boss_track := "music_boss"
var boss_db := -6.0          # its volume: the old boss theme is a quiet recording
var _breath_last := -100.0
var _breath_until := -100.0

var _boots: AudioStreamPlayer3D      # many people running
var _boots_db := -60.0               # what its volume moves towards
var _boots_at := Vector3.ZERO

const BOOTS_R := 32.0        # metres round the hero in which running people are counted
const BREATH_GAP := 40.0     # seconds between two moments of silence at the most
const BREATH_HOLD := 5.8     # seconds the music stays away (the bell tolls twice in it)


func _ready() -> void:
	_line = randi() % PROPAGANDA.size()


## Use other music for this stage; tracks that are missing fall back to the defaults.
func use_tracks(explore: String, combat: String, boss := "") -> void:
	if explore != "" and Sfx.stream(explore) != null:
		explore_track = explore
	if combat != "" and Sfx.stream(combat) != null:
		combat_track = combat
	if boss != "" and Sfx.stream(boss) != null:
		boss_track = boss
		boss_db = -9.0


## The music this stage may play.
func tracks() -> Array:
	var out := [explore_track, combat_track, boss_track]
	if battle != null and battle.stage_key() == "kaldor":
		out.append("music_dawn")         # (the ending)
	return out


func set_mode(m: String) -> void:
	mode = m
	_has_explore = Sfx.stream(explore_track) != null
	match m:
		"intro":
			if Sfx.stream("music_intro") != null:
				Sfx.play_music("music_intro", -8.0, 1.0)
			else:
				Sfx.play_music(explore_track if _has_explore else combat_track, -12.0, 1.0)
		"boss":
			if Sfx.stream(boss_track) != null:
				Sfx.play_music(boss_track, boss_db, 1.2)
			else:
				Sfx.play_music(combat_track, -7.0, 1.2)
		"dawn":
			if Sfx.stream("music_dawn") != null:
				Sfx.play_music("music_dawn", -6.0, 2.5)
			else:
				Sfx.stop_music(2.0)
		"none":
			Sfx.stop_music(1.5)
		_:
			_apply_auto(true)


func _apply_auto(force := false) -> void:
	if not _has_explore:
		if force or Sfx.current_music() != combat_track:
			Sfx.play_music(combat_track, -9.0, 2.0)
		return
	var want := combat_track if _combat else explore_track
	if force or Sfx.current_music() != want:
		Sfx.play_music(want, -9.0 if _combat else -11.0, 2.5 if _combat else 4.0)


func _process(delta: float) -> void:
	var over: bool = battle == null or battle.ended or not Game.in_battle
	if is_instance_valid(_boots):
		var want := -60.0 if over or Game.cinematic else _boots_db
		_boots.volume_db = move_toward(_boots.volume_db, want, delta * (24.0 if want > -59.0 else 34.0))
		_boots.global_position = _boots.global_position.lerp(_boots_at, 1.0 - exp(-3.0 * delta))
		_boots.stream_paused = _boots.volume_db < -58.0
	if over:
		return
	var pl: Node3D = battle.player
	if not is_instance_valid(pl):
		return
	_scan -= delta
	if _scan <= 0.0:
		_scan = 0.5
		_update_intensity(pl)
		_update_crowd()
		_update_boots(pl)
	if not Game.cinematic:
		_bc_t -= delta
		if _bc_t <= 0.0:
			_bc_t = randf_range(26.0, 42.0)
			_broadcast(pl.global_position)


## Combat music when several soldiers are on the hero (or a named enemy is engaged); back to calm
## after a few quiet seconds.
func _update_intensity(pl: Node3D) -> void:
	var n := 0
	for u in Game.units_near(pl.global_position, 24.0, Game.TEAM_REGIME):
		if u is Enemy and (u.aggro or u.state == Unit.State.ATTACK):
			n += 3 if u.named else 1
		elif u is ArmoredCar:
			n += 4
	if n >= 4:
		_calm_t = 0.0
		_combat = true
	elif n <= 1:
		_calm_t += 0.5
		if _calm_t > 9.0:
			_combat = false
	if mode == "auto" and not Game.cinematic:
		_apply_auto()


## Counts who is running near the hero (the nearer the more) and moves the tramp to the middle of them.
func _update_boots(pl: Node3D) -> void:
	var w := 0.0
	var mid := Vector3.ZERO
	if not Game.cinematic:
		for u: Unit in Game.units_near(pl.global_position, BOOTS_R):
			if u.state != Unit.State.MOVE or u.dead or u == pl or u is ArmoredCar or u is MountedPolice \
					or u is Enemy and (u as Enemy).kind == Enemy.Kind.DOG:
				continue
			var k := 1.0 - u.global_position.distance_to(pl.global_position) / BOOTS_R * 0.75
			w += k
			mid += u.global_position * k
	if w < 3.0:
		_boots_db = -60.0
		return
	_boots_at = mid / w + Vector3(0, 0.3, 0)
	_boots_db = lerpf(-18.0, 1.0, sqrt(clampf((w - 3.0) / 17.0, 0.0, 1.0)))
	if _boots == null and is_instance_valid(battle.level):
		_boots = Sfx.loop3d(battle.level, "army_run_loop", -60.0, 60.0, 11.0)
		if _boots:
			_boots.global_position = _boots_at


func _update_crowd() -> void:
	if Game.cinematic or Game.clock() < _breath_until:
		return
	var m := Game.morale
	var vol := -60.0 if m < 15.0 else lerpf(-30.0, -12.0, clampf((m - 15.0) / 85.0, 0.0, 1.0))
	Sfx.set_loop("crowd_chant_loop", vol, 3.0)


## The nearest working loudspeaker chimes and plays a propaganda announcement.
func _broadcast(p: Vector3) -> void:
	var list: Array = battle.level.active_speakers_near(p, 70.0)
	if list.is_empty():
		return
	var sp: Dictionary = list[0]
	var top: Vector3 = sp.pos + Vector3(0, 6.0, 0)
	Sfx.play("pa_chime", top, 6.0, 1.0, 0.0)
	var delay := 1.6 if Sfx.stream("pa_chime") != null else 0.0
	get_tree().create_timer(delay, false).timeout.connect(func():
		if not sp.active:
			return
		Sfx.play("broadcast", top, 8.0, 1.0, 0.0)
		if top.distance_to(p) < 38.0:
			Game.talk("vorn:Loudspeaker", PROPAGANDA[_line % PROPAGANDA.size()], "broadcast_ambient")
			_line += 1)


## A moment of silence after a district or a named enemy falls: the music fades away and the sounds of the
## fight with it; the wind comes up, a bell tolls across the city, people cheer far off; then the music
## returns. Not during cut-scenes or boss music, and not more often than every BREATH_GAP seconds.
func breath(delay: float = 0.5) -> void:
	if battle == null or battle.ended or mode != "auto" or Game.cinematic:
		return
	var now := Game.clock()
	if now - _breath_last < BREATH_GAP:
		return
	_breath_last = now
	get_tree().create_timer(delay, false).timeout.connect(_breathe)


func _breathe() -> void:
	if battle == null or battle.ended or mode != "auto":
		return
	_breath_until = Game.clock() + BREATH_HOLD + 1.0
	Sfx.duck(-42.0, BREATH_HOLD, 3.2, 1.1, 0.0)   # the music fades out over a second, back after the hold
	Sfx.set_loop("battle_distant_loop", -60.0, 1.4)
	Sfx.set_loop("crowd_chant_loop", -60.0, 1.4)
	Sfx.set_loop("wind_city_loop", -12.0, 2.0)
	get_tree().create_timer(0.6, false).timeout.connect(func():
		Sfx.play("bell_toll_distant", null, -6.0, 1.0, 0.03, 0.0))
	get_tree().create_timer(2.3, false).timeout.connect(func():
		Sfx.play("cheer_distant", null, -8.0, 1.0, 0.05, 0.0))
	get_tree().create_timer(BREATH_HOLD + 0.6, false).timeout.connect(func():
		_breath_until = -100.0
		Sfx.restore_loops(["wind_city_loop", "battle_distant_loop"], 3.0)
		_update_crowd())


## The stage is won: the wind and a bell over the silent city before the fanfare (stage_won).
func toll() -> void:
	Sfx.set_loop("battle_distant_loop", -60.0, 1.0)
	Sfx.set_loop("wind_city_loop", -13.0, 1.5)
	Sfx.play("bell_toll_distant", null, -5.0, 1.0, 0.0, 0.0)
	get_tree().create_timer(1.0, false).timeout.connect(func():
		Sfx.play("cheer_distant", null, -9.0, 1.0, 0.03, 0.0))
