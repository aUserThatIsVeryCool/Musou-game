class_name Cinematics
extends Node3D
## Cut-scenes: the intro flight over Kaldor during Vorn's broadcast, the entrance shots of the
## armoured car and of Vorn, and the ending in which the crowd pulls down Vorn's statue at sunrise.
## While one plays, Game.cinematic is on: units hold still, the hero can't be hurt, the HUD hides
## (except the dialogue box) and black bars slide in. Enter / Space / Esc / click / A / Start skip.

const WORDS_AT := 5.0            # seconds into the ending's last shot: the hero speaks

var battle: Node
var cam: Camera3D
var playing := ""
var _skipped := false
var _skip_lock := 0.0
var _voice: AudioStreamPlayer
var _ropes: Array = []          # [MeshInstance3D straight part, MeshInstance3D part in their hands, attach (pivot local), lead, tail]
var _slack := false             # the statue is down: the ropes lie on the ground
var _crowd: Node3D
var _statue_tween: Tween
var elapsed := 0.0               # camera time of the running cut-scene (for tests)
var _late := 0.0                 # how far past the end of its shot the last frame was (seconds)
var _subject: Node3D             # entrance shots: the unit the camera frames
var _subject_h := 1.6            # height of its chest / face above its origin
var _hidden: Array = []          # units hidden because they stood between the camera and the subject
var _key: OmniLight3D            # a soft key light on the subject, so it isn't a black silhouette at night


func _ready() -> void:
	cam = Camera3D.new()
	cam.fov = 55.0
	cam.far = 500.0
	add_child(cam)
	_voice = AudioStreamPlayer.new()
	_voice.bus = &"Voice"
	add_child(_voice)
	_key = OmniLight3D.new()
	_key.light_color = Color(1.0, 0.9, 0.8)
	_key.omni_range = 9.0
	_key.light_energy = 1.6
	_key.shadow_enabled = false
	_key.visible = false
	add_child(_key)


func _process(delta: float) -> void:
	if playing == "":
		return
	_skip_lock -= delta / maxf(Engine.time_scale, 0.05)
	if _skip_lock <= 0.0 and Input.is_action_just_pressed("skip"):
		_skipped = true
	if not _ropes.is_empty():
		_update_ropes()


# --- helpers ---------------------------------------------------------------------------------------------

func _begin(n: String, lock: float) -> void:
	if battle.finisher:
		battle.finisher.cut_short()   # the screen is needed
	playing = n
	elapsed = 0.0
	_skipped = false
	_skip_lock = lock
	Game.set_cinematic(true)
	battle.hud.letterbox(true, 0.5)
	cam.current = true
	for p: Player in Game.heroes():
		p.invuln = true
		p.move_dir = Vector3.ZERO
	var hero: Player = battle.player
	if is_instance_valid(hero) and hero.lock_target != null:
		hero.set_lock(null)


func _end() -> void:
	playing = ""
	_frame_subject(null)
	battle.cam.cam.current = true
	battle.hud.letterbox(false, 0.5)
	Game.set_cinematic(false)
	for p: Player in Game.heroes():
		if not p.dead:
			p.invuln = false
	if battle.duo:
		battle.duo.gather()


func _look(pos: Vector3, at: Vector3) -> void:
	cam.global_position = pos
	if pos.distance_to(at) > 0.01:
		var up := Vector3.UP if absf((at - pos).normalized().y) < 0.98 else Vector3.FORWARD
		cam.look_at(at, up)


## Real seconds since the last call, capped so a long frame (e.g. shaders compiling when the crowd
## first appears) doesn't swallow half a shot.
static func _step(clock: Array) -> float:
	var now := Game.clock()
	var dt := clampf(now - float(clock[0]), 0.0, 1.0 / 15.0)
	clock[0] = now
	return dt


## Waits `sec` seconds; returns true if the player skipped.
func _wait(sec: float) -> bool:
	var t := 0.0
	var clock := [Game.clock()]
	while t < sec:
		if _skipped or not is_inside_tree():
			return true
		await get_tree().process_frame
		t += _step(clock)
	return _skipped


## Moves the camera for `dur` seconds; f(t: 0..1) returns [camera position, look-at point].
## `events` maps a time in seconds to a Callable fired once the shot gets there.
func _shot(dur: float, f: Callable, events: Dictionary = {}) -> bool:
	var el := 0.0
	var fired := {}
	var clock := [Game.clock()]
	while is_inside_tree():
		var t := clampf(el / dur, 0.0, 1.0)
		var pl: Array = f.call(t)
		_look(pl[0], pl[1])
		_late = maxf(el - dur, 0.0)
		if _subject != null:
			_clear_view()
		for k in events:
			if el >= float(k) and not fired.has(k):
				fired[k] = true
				(events[k] as Callable).call()
		if t >= 1.0 or _skipped:
			break
		await get_tree().process_frame
		var dt := _step(clock)
		el += dt
		elapsed += dt
	return _skipped


static func _smooth(t: float) -> float:
	return t * t * (3.0 - 2.0 * t)


## Entrance shots: light `who` softly from the camera side and keep other units out of the way.
func _frame_subject(who: Node3D, h := 1.6) -> void:
	_subject = who if is_instance_valid(who) else null
	_subject_h = h
	_key.visible = _subject != null
	if _subject == null:
		for u in _hidden:
			if is_instance_valid(u):
				(u as Node3D).visible = true
		_hidden.clear()


## Hides units standing between the camera and the subject (and any right in front of the lens);
## shows them again once they are out of the line.
func _clear_view() -> void:
	if not is_instance_valid(_subject):
		return
	var a := cam.global_position
	var b := _subject.global_position + Vector3(0, _subject_h, 0)
	var ab := b - a
	var l := ab.length()
	_key.global_position = b + (a - b).normalized() * 3.0 + Vector3(0, 1.6, 0)
	var block: Array = []
	for u in battle.units_root.get_children():
		if u == _subject or not (u is Unit):
			continue
		var c: Vector3 = (u as Node3D).global_position + Vector3(0, 1.0, 0)
		var near_lens := c.distance_to(a) < 2.5
		var t := clampf((c - a).dot(ab) / maxf(l * l, 0.01), 0.0, 1.0)
		var in_line := t * l < l - 2.0 and (a + ab * t).distance_to(c) < 1.5
		if near_lens or in_line:
			block.append(u)
	for u in _hidden.duplicate():
		if not is_instance_valid(u):
			_hidden.erase(u)
		elif not block.has(u):
			(u as Node3D).visible = true
			_hidden.erase(u)
	for u in block:
		if (u as Node3D).visible:
			(u as Node3D).visible = false
			_hidden.append(u)


func _rig_view() -> Array:
	var rig: CameraRig = battle.cam
	var center: Vector3 = battle.player.global_position + Vector3(0, rig.height, 0)
	var b := Basis.from_euler(Vector3(rig.pitch, rig.yaw, 0.0))
	return [center + b * Vector3(0, 0, rig.distance), center + b * Vector3(0, 0, -4.0)]


# --- intro -------------------------------------------------------------------------------------------------

const INTRO_LINES := [
	"Citizens of Kaldor. This is your Grand Marshal speaking.",
	"For fourteen years the Directorate has given you order, bread and silence.",
	"Tonight a handful of criminals wave red rags in your streets. Stay in your homes.",
	"Whoever stands with them will hang beside them. Long live the Directorate.",
]


## How the opening flight ends, on every stage: down to the hero from the front, past their face and half round them, slower and
## slower, until the play camera takes over behind their back. In metres from the hero: [ahead, to the side, up].
const TO_THE_HERO := [[19.0, 9.0, 8.5], [6.8, 5.2, 2.5], [0.6, 5.5, 1.9], [-4.6, 4.8, 2.5]]
const SETTLE := 1.7              # seconds the play camera takes to get into place from there. The player already has control.


func intro() -> void:
	_begin("intro", 0.4)
	var hud: Hud = battle.hud
	if not Loader.covering():   # else the loading card dissolves straight into the flight
		hud.fade_to(1.0, 0.0)
		hud.fade_to(0.0, 1.6)
	battle.audio.set_mode("intro")
	# the stage's camera path: one look-at point per camera point; then on to the hero
	var data: Dictionary = battle.intro_data()
	var side := float(data.get("side", 1.0))         # which side of the hero it passes: 1 their right, -1 their left
	var pts: Array = data.pts.duplicate()
	var looks: Array = data.looks.duplicate()
	var fwd: Vector3 = battle.player.forward()
	var right := fwd.cross(Vector3.UP)
	var feet: Vector3 = battle.player.global_position
	for p in TO_THE_HERO:
		pts.append(feet + fwd * p[0] + right * p[1] * side + Vector3(0, p[2], 0))
		looks.append(feet + fwd * maxf(0.0, 0.6 - 0.45 * float(p[0])) * 0.8 + Vector3(0, 1.45, 0))
	_make_way(side)
	_rings(false)
	var way := Flight.new(pts, looks, _rig_view(), data.get("duration", 14.0))
	if data.get("broadcast", false):
		_broadcast_voice()
	for l in data.get("lines", []):
		Game.talk(l[0], l[1], l[2] if l.size() > 2 else "")
	var title: String = data.get("title", "")
	var subtitle: String = data.get("subtitle", "")
	var skipped := await _shot(way.secs, func(t: float): return way.at(t * way.secs), {2.2: func():
			hud.title_card(title, subtitle, 3.2)
			Sfx.play("cinematic_boom", null, -3.0, 1.0, 0.0),
		maxf(way.secs - 4.2, 0.1): _get_ready})
	_voice.stop()
	if skipped:
		hud.dialogue.clear()
		await hud.fade_to(1.0, 0.22).finished
	# how fast the camera moves and turns at the end of its way: the play camera goes on from there
	var near := way.at(way.secs - 0.04)
	var last := way.at(way.secs)
	_look(near[0], near[1])
	var a := cam.global_basis.get_euler()
	_look(last[0], last[1])
	var b := cam.global_basis.get_euler()
	_hand_over(SETTLE, (last[0] - near[0]) / 0.04, Vector2(b.x - a.x, wrapf(b.y - a.y, -PI, PI)) / 0.04, 0.0 if skipped else _late)
	if skipped:
		hud.fade_to(0.0, 0.6)
	battle.audio.set_mode("auto")
	battle.intro_done()


## Nobody stands between the hero and the camera that passes them on that side: whoever would (nobody sees them yet) stands on the
## other one.
func _make_way(side: float) -> void:
	var hero: Player = battle.player
	var fwd := hero.forward()
	var right := fwd.cross(Vector3.UP) * side
	for u in battle.units_root.get_children():
		if not u is Unit or u == hero or u.team != Game.TEAM_REBEL:
			continue
		var off: Vector3 = u.global_position - hero.global_position
		var s := off.dot(right)
		var f := off.dot(fwd)
		if off.length() < 12.0 and s > -1.4 and f > -10.5:
			var at: Vector3 = hero.global_position + fwd * f - right * (maxf(absf(s), 1.6) + 0.4)
			if Game.level.is_open(at):
				u.global_position = at
				u.stand_here()
				if u is Ally:
					u.home = at


## The camera is on its way down to them: the two of them get ready.
func _get_ready() -> void:
	for h: Player in Game.heroes():
		if h.has_anim("pose") and not h.dead:
			h.play("pose", 0.5)


## The film is over, and nothing jumps: the play camera takes over right where this one is, at the same speed, and glides to its place
## behind the hero while the bars slide away and the display comes up. The player has control from the first moment. `speed`,
## `turning`: as for CameraRig.glide_from; `late`: seconds of this frame that belong to the play camera already.
func _hand_over(secs: float, speed: Vector3, turning: Vector2, late: float) -> void:
	battle.hud.come_up_softly(0.3, 0.75)
	battle.cam.glide_from(cam.global_transform, cam.fov, secs, 0.0, speed, turning)
	battle.cam._glide_on(late, cam.fov)
	_end()
	_rings(true)
	if battle.duo:
		battle.duo.gather(4.0)           # (nobody runs off before the player has looked round)
	battle.hud.letterbox(false, secs * 0.75)


## The rings under the feet of the two are no part of a film.
func _rings(on: bool) -> void:
	for h: Player in Game.heroes():
		if is_instance_valid(h.marker):
			h.marker.visible = on


func _broadcast_voice() -> void:
	var n := 0
	while playing == "intro" and n < 8:
		var s := Sfx.stream("broadcast")
		if s == null:
			return
		_voice.stream = s
		_voice.volume_db = -2.0
		_voice.play()
		Sfx.duck(-7.0, s.get_length(), 0.8)   # the music steps back under the voice
		await _voice.finished
		n += 1
		if await _wait(0.35):
			return


# --- something big happens -------------------------------------------------------------------------------------

## A short film of something the hero has set going. `view`(t: 0..1) returns [camera position, look-at point]; `events`
## as in _shot, but none is lost: what had yet to happen when the player skipped happens then. True if skipped.
func set_piece(n: String, dur: float, view: Callable, events: Dictionary = {}) -> bool:
	if playing != "":
		await _over()
	var left := events.duplicate()
	var once := {}
	for k in events:
		once[k] = func():
			if left.erase(k):
				(events[k] as Callable).call()
	_begin(n, 0.6)
	var skipped := await _shot(dur, view, once)
	_end()
	for k in left.keys():
		(once[k] as Callable).call()
	return skipped


## Until the film that is running is over.
func _over() -> void:
	while playing != "" and is_inside_tree():
		await get_tree().process_frame


# --- entrances -----------------------------------------------------------------------------------------------

## The armoured car rolls into view.
func vehicle_entrance(apc: Unit) -> void:
	if not is_instance_valid(apc):
		return
	_begin("apc", 1.0)
	apc.scripted = true
	apc.set("cine_drive", true)
	battle.audio.set_mode("boss")
	Sfx.play("cinematic_boom", null, -2.0, 0.9, 0.0)
	Sfx.duck(-8.0, 2.6, 1.2)
	Game.rumble(0.4, 0.7, 0.5)
	battle.hud.title_card("ARMORED CAR \"IRON FIST\"", "Pride of the Iron Guard", 2.4)
	var f: Vector3 = apc.forward()
	var r := f.cross(Vector3.UP)
	var base: Vector3 = apc.global_position
	var lead := 11.0
	var side := 3.2
	for c in [[11.0, 3.2], [11.0, -3.2], [8.0, 2.0], [8.0, -2.0], [6.0, 0.0]]:
		if battle.level.is_open(base + f * c[0] + r * c[1]):
			lead = c[0]
			side = c[1]
			break
	_frame_subject(apc, 1.7)
	await _shot(3.6, func(t: float):
		var a: Vector3 = apc.global_position if is_instance_valid(apc) else base
		var c := base + f * (lead + 1.5 * t) + r * side + Vector3(0, 0.6 + 0.3 * t, 0)
		var ahead := (c - a).dot(f)
		if ahead < 8.0:       # back away as it comes on, so it never fills the screen
			c += f * (8.0 - ahead)
		return [c, a + Vector3(0, 1.7, 0)])
	if is_instance_valid(apc):
		apc.set("cine_drive", false)
		apc.scripted = false
	_end()


## Grand Marshal Vorn steps forward.
func boss_entrance(boss: Enemy) -> void:
	if not is_instance_valid(boss):
		return
	_begin("vorn", 1.0)
	var p: Unit = battle.player
	var to := (p.global_position - boss.global_position) * Vector3(1, 0, 1)
	if to.length() > 0.1:
		boss.face_now(to.normalized())
	battle.audio.set_mode("boss")
	Sfx.play("cinematic_boom", null, -1.0, 0.8, 0.0)
	Sfx.duck(-10.0, 3.4, 1.6)   # the boss music swells in under the roar and the line
	var f: Vector3 = boss.forward()
	var r := f.cross(Vector3.UP)
	var bp: Vector3 = boss.global_position
	battle.hud.dialogue.clear()
	var info: Dictionary = boss.entrance_info() if boss.has_method("entrance_info") else {}
	if info.has("line"):
		Game.talk(info.get("speaker", "vorn"), info.line)
	_frame_subject(boss, 2.2)
	var lift := Level.step_lift(bp)   # he may stand on the Ministry steps
	await _shot(4.4, func(t: float):
		var e := _smooth(t)
		var c := bp + f * lerpf(6.5, 4.4, e) + r * lerpf(2.6, 1.6, e)
		c.y = Level.step_lift(c) + lerpf(0.45, 0.7, e)
		return [c, bp + Vector3(0, lift + lerpf(2.0, 2.4, e), 0)], {0.7: func():
				if is_instance_valid(boss):
					boss.cinematic_roar()
					Game.rumble(0.6, 1.0, 0.6)
					battle.hud.title_card(String(info.get("title", boss.display_name.to_upper())),
							String(info.get("subtitle", "")), 2.6)})
	_end()


## Chief Engineer Strahl at the big wheel of the sluices: under his palm it comes to a stop, the water below roars louder; then he
## looks round, lets go and strikes his lance on the ground. `boss` stands beside the `wheel`, `f` is where he looks in the end.
func wheel_entrance(boss: Enemy, wheel: Node3D, f: Vector3) -> void:
	if not is_instance_valid(boss) or not boss.has_anim("entrance") or wheel == null:
		await boss_entrance(boss)
		return
	_begin("strahl", 1.0)
	var at: Vector3 = boss.global_position
	boss.face_now(f)
	var r := f.cross(Vector3.UP)
	var info: Dictionary = boss.entrance_info() if boss.has_method("entrance_info") else {}
	battle.hud.dialogue.clear()
	battle.audio.set_mode("none")
	boss.puppet = true
	_frame_subject(boss, 2.2)
	boss.play("entrance", 0.0, 1.0, true)
	var rim := wheel.find_child("wheel", true, false) as Node3D
	if rim:
		var t := rim.create_tween()
		t.tween_property(rim, "rotation:z", rim.rotation.z - 1.1, 1.0).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	Sfx.event("big_wheel", wheel.global_position + Vector3(0, 1.2, 0))
	# 1. his hand on the wheel, across it
	if not await _shot(1.75, func(t: float):
			var e := _smooth(t)
			return [at + r * lerpf(2.7, 2.5, e) + f * lerpf(0.9, 1.5, e) + Vector3(0, lerpf(1.35, 1.5, e), 0),
				at + r * lerpf(0.45, 0.1, e) + Vector3(0, lerpf(1.25, 1.6, e), 0)], {0.9: func(): Sfx.event("sluice_open", at)}):
		# 2. the lance comes down
		await _shot(3.0, func(t: float):
			var e := _smooth(t)
			return [at + f * lerpf(4.6, 3.6, e) + r * lerpf(1.6, 0.9, e) + Vector3(0, lerpf(0.5, 0.8, e), 0), at + Vector3(0, lerpf(1.3, 1.75, e), 0)],
			{0.2: func(): battle.audio.set_mode("boss"), 1.87: func():
				var foot := at + f * 0.6
				Fx.shockwave(foot, 3.4, Color(0.5, 0.75, 1.0), 0.5)
				for k in 6:
					var a := TAU * k / 6.0
					Arcs.bolt(foot + Vector3(0, 0.2, 0), foot + Vector3(cos(a), 0.05, sin(a)) * randf_range(1.6, 3.0), 0.3, 0.05)
				Sfx.event("arc_big", foot)
				Game.shake(0.5)
				Game.rumble(0.6, 1.0, 0.5)})
	if not is_instance_valid(boss):
		_end()
		return
	boss.puppet = false
	boss.play("idle", 0.15 if not _skipped else 0.0)
	battle.audio.set_mode("boss")
	if info.has("line") and not _skipped:
		Game.talk(info.get("speaker", "strahl"), info.line)
	if not _skipped:
		await _shot(4.4, func(t: float):
			var e := _smooth(t)
			return [at + f * lerpf(3.6, 2.7, e) - r * lerpf(1.3, 0.8, e) + Vector3(0, lerpf(1.1, 1.45, e), 0),
				at + Vector3(0, lerpf(1.6, 1.85, e), 0)], {0.5: func():
					if is_instance_valid(boss):
						battle.hud.title_card(String(info.get("title", boss.display_name.to_upper())), String(info.get("subtitle", "")), 2.8)})
	if is_instance_valid(boss):
		boss.puppet = false
	_end()


## Commodore Skarn comes out of the harbour: first his anchor flies over the edge of the quay and bites into the stones, then
## he climbs up its chain and tears it out again. `boss` stands where he ends up, his back to the water, the edge a metre
## behind him.
func climb_entrance(boss: Enemy) -> void:
	if not is_instance_valid(boss) or not boss.has_anim("rise"):
		await boss_entrance(boss)
		return
	_begin("skarn", 1.0)
	var at: Vector3 = boss.global_position
	var f: Vector3 = boss.forward()
	var r := f.cross(Vector3.UP)
	var edge := at - f
	var bite := at + f * 2.75                  # where the anchor holds
	var info: Dictionary = boss.entrance_info() if boss.has_method("entrance_info") else {}
	battle.hud.dialogue.clear()
	battle.audio.set_mode("none")
	boss.puppet = true
	boss.visible = false
	_frame_subject(boss, 2.2)
	const UP := 1.0                            # when the anchor comes, and when he does
	const CLIMB := UP + 1.5
	var fly := {
		0.1: func(): Sfx.event("chain_run", edge + Vector3(0, -1.5, 0), -5.0),
		UP: func():
			boss.visible = true
			boss.play("rise_in", 0.0, 1.0, true),
		UP + 0.05: func():
			Fx.splash(edge - f * 1.3 + Vector3(0, -1.2, 0), Vector3.UP, 1.6)
			Sfx.event("swing_anchor", edge),
		UP + 0.86: func():
			_strike(at + f * 3.1, 1.0)
			battle.audio.set_mode("boss"),
		UP + 1.12: func(): Sfx.event("anchor_drag", bite),
		UP + 1.3: func(): _strike(bite, 0.4),
		CLIMB: func(): boss.play("rise", 0.0, 1.0, true)}
	# 1. the empty edge, the burning sea behind it
	if not await _shot(CLIMB + 0.35, func(t: float):
			var e := _smooth(t)
			return [at + f * lerpf(8.4, 7.4, e) + r * lerpf(1.7, 1.3, e) + Vector3(0, lerpf(0.75, 0.55, e), 0),
				at - f * 2.0 + Vector3(0, lerpf(1.7, 0.9, _smooth(clampf(t * 1.6, 0.0, 1.0))), 0)], fly):
		# 2. his hands, his face
		if not await _shot(1.75, func(t: float):
				var e := _smooth(t)
				return [at + r * lerpf(2.5, 2.7, e) + f * lerpf(0.2, 0.7, e) + Vector3(0, lerpf(0.4, 0.75, e), 0),
					edge - f * lerpf(0.3, 0.0, e) + Vector3(0, lerpf(0.05, 0.95, e), 0)],
				{0.5: func(): Sfx.event("body_splash", edge + Vector3(0, -1.0, 0), -8.0)}):
			# 3. he stands up, and the anchor comes out of the ground
			await _shot(2.1, func(t: float):
				var e := _smooth(t)
				return [at + f * lerpf(5.0, 4.3, e) - r * lerpf(1.9, 1.5, e) + Vector3(0, lerpf(0.5, 0.4, e), 0),
					at + Vector3(0, lerpf(0.8, 1.6, e), 0)],
				{0.05: Water.drip.bind(boss, 9.0),
				1.2: func():
					_strike(bite, 0.7)
					Sfx.event("chain_run", bite)})
	if not is_instance_valid(boss):
		_end()
		return
	boss.visible = true
	boss.puppet = false
	boss.play("idle", 0.15 if not _skipped else 0.0)
	battle.audio.set_mode("boss")
	if info.has("line") and not _skipped:
		Game.talk(info.get("speaker", "skarn"), info.line)
	if not _skipped:
		await _shot(4.6, func(t: float):
			var e := _smooth(t)
			return [at + f * lerpf(4.9, 3.1, e) + r * lerpf(1.9, 1.1, e) + Vector3(0, lerpf(0.55, 1.0, e), 0),
				at + Vector3(0, lerpf(1.6, 1.9, e), 0)], {0.5: func():
					if is_instance_valid(boss):
						boss.cinematic_roar(false)
						Game.rumble(0.6, 1.0, 0.6)
						battle.hud.title_card(String(info.get("title", boss.display_name.to_upper())),
								String(info.get("subtitle", "")), 2.8)})
	_end()


## The anchor in the stones: sparks, dust and a jolt.
func _strike(at: Vector3, power: float) -> void:
	Sfx.event("anchor_slam", at, linear_to_db(power))
	Fx.hit_spark(at + Vector3(0, 0.2, 0), Color(1.0, 0.75, 0.4), power > 0.9)
	Fx.dust(at, 0.5 + 0.8 * power)
	Game.shake(0.8 * power)
	Game.rumble(0.5 * power, 0.9 * power, 0.35)


# --- ending ------------------------------------------------------------------------------------------------------

func ending() -> void:
	_begin("ending", 2.0)
	var hud: Hud = battle.hud
	var level: Level = battle.level
	await hud.fade_to(1.0, 1.2).finished
	# a new day: the rain has passed, every flag in the city is red, the people come out
	battle.day.set_now(0.95)
	battle.day.target = 1.0
	battle.day.rate = 0.006
	battle.weather.clear_now()
	battle.units_root.visible = false
	level.liberate_everything()
	_build_crowd(level)
	_clear_way(Vector3(-11.6, 0, -57.9), Vector3(-5.6, 0, -61.0), 2.5)   # the last shot
	Sfx.set_loop("crowd_chant_loop", -8.0, 2.0)
	battle.audio.set_mode("none")
	var pivot := level.statue_pivot
	hud.dialogue.clear()
	hud.fade_to(0.0, 1.4)
	# 1. the wide shot from the side: the square, the ropes, the people heaving
	if await _shot(6.5, func(t: float):
		var e := _smooth(t)
		return [Vector3(lerpf(20, 15, e), lerpf(10.0, 7.5, e), lerpf(-63.5, -64.5, e)), Vector3(0, 5.0, -67)],
			{1.6: _tug.bind(pivot, 2.5), 4.2: _tug.bind(pivot, 5.0)}):
		await _skip_ending(pivot)
		return
	# 2. down among the pullers: one last heave and it goes
	if await _shot(5.8, func(t: float):
		var e := _smooth(t)
		return [Vector3(lerpf(5.8, 5.0, e), lerpf(0.8, 1.0, e), lerpf(-58.4, -59.4, e)),
			Vector3(0, lerpf(6.5, 4.0, e), -71)], {0.4: _tug.bind(pivot, 7.0), 1.5: _fall.bind(pivot)}):
		await _skip_ending(pivot)
		return
	# 3. the hero at sunrise, and what they have to say about it
	var words := Fighters.lines(battle.player.char_id, "ending").duplicate()
	for h: Player in Game.heroes():
		if h != battle.player:                  # and whoever stood by them
			words.append_array(Fighters.lines(h.char_id, "ending").map(func(l): return [h.char_id, l[1]]))
	var long := WORDS_AT + 0.6
	for l in words:
		long += DialogueBox.seconds(l[1])
	if await _shot(maxf(7.0, long), func(t: float):
		var e := _smooth(t)
		return [Vector3(lerpf(-11.6, -10.6, e), lerpf(1.6, 1.85, e), lerpf(-57.9, -58.7, e)),
			Vector3(lerpf(-5.0, -4.6, e), lerpf(2.3, 2.6, e), lerpf(-62.0, -62.5, e))],
			{1.0: func(): hud.title_card("KALDOR IS FREE", "Dawn of the first day", 3.4),
			WORDS_AT: func():
				for l in words:
					Game.talk(l[0], l[1])}):
		await _skip_ending(pivot)
		return
	_finish_ending()


func _skip_ending(pivot: Node3D) -> void:
	playing = "ending_skip"
	await battle.hud.fade_to(1.0, 0.3).finished
	if _statue_tween and _statue_tween.is_valid():
		_statue_tween.kill()
	if pivot:
		pivot.rotation.x = deg_to_rad(84.0)
	_crowd_cheer()
	Sfx.set_loop("crowd_chant_loop", -14.0, 1.0)
	_look(Vector3(-10.6, 1.35, -58.7), Vector3(-4.6, 2.6, -62.5))
	battle.audio.set_mode("dawn")
	battle.hud.fade_to(0.0, 0.6)
	_finish_ending()


func _finish_ending() -> void:
	playing = "ending_done"
	battle.hud.show_end(true)


func _tug(pivot: Node3D, deg: float) -> void:
	if pivot == null or playing != "ending":
		return
	if _statue_tween and _statue_tween.is_valid():
		_statue_tween.kill()
	var t := pivot.create_tween()
	_statue_tween = t
	t.tween_property(pivot, "rotation:x", deg_to_rad(deg), 0.35).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	t.tween_property(pivot, "rotation:x", deg_to_rad(deg * 0.7), 0.6).set_trans(Tween.TRANS_SINE)
	Sfx.play("statue_creak", null, -3.0, randf_range(0.9, 1.1), 0.0)
	Game.rumble(0.2, 0.3, 0.3)
	_crowd_heave()


func _fall(pivot: Node3D) -> void:
	if pivot == null or playing != "ending":
		return
	Sfx.play("statue_creak", null, 0.0, 0.8, 0.0)
	if _statue_tween and _statue_tween.is_valid():
		_statue_tween.kill()
	var t := pivot.create_tween()
	_statue_tween = t
	t.tween_property(pivot, "rotation:x", deg_to_rad(88.0), 1.9).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	t.tween_callback(func():
		var p := Level.STATUE_POS + Vector3(0, 0.5, 6.0)
		Fx.dust(p, 4.5)
		Fx.dust(p + Vector3(0, 0, -3), 3.0)
		Fx.shockwave(p, 10.0, Color(0.9, 0.8, 0.6), 0.8)
		if Sfx.stream("statue_crash") != null:
			Sfx.play("statue_crash", null, 2.0, 1.0, 0.0)
		else:
			Sfx.play("explosion", null, 2.0, 0.6, 0.0)
		Sfx.play("crowd_cheer", null, -2.0, 1.0, 0.0)
		Game.shake(1.0)
		Game.rumble(1.0, 1.0, 0.8)
		battle.audio.set_mode("dawn")
		Sfx.set_loop("crowd_chant_loop", -14.0, 3.0)
		_crowd_cheer())
	t.tween_property(pivot, "rotation:x", deg_to_rad(83.0), 0.18).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	t.tween_property(pivot, "rotation:x", deg_to_rad(84.0), 0.2).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)


## Takes sandbags, crates and the like out of the way of a shot from a to b.
func _clear_way(a: Vector3, b: Vector3, r: float) -> void:
	for n in battle.level.props_root.get_children():
		if n is Node3D and String(n.get_meta("prop", "")) in Level.MOVABLE \
				and Geometry3D.get_closest_point_to_segment(n.position, a, b).distance_to(n.position) < r:
			(n as Node3D).visible = false


# --- the crowd -------------------------------------------------------------------------------------------------

const ROPES := [[-2.6, Vector3(-0.45, 4.3, 0.3)], [0.4, Vector3(0.0, 4.4, 0.35)], [3.4, Vector3(0.45, 4.3, 0.3)]]
const LEAD_Z := -62.0
const TAIL_Z := -54.5
const ROPE_R := 0.035
## Three strands laid round each other: dark grooves run round the rope, the strands' backs catch the light.
const ROPE_SHADER := "
shader_type spatial;
varying float along;      // metres from the end (UV.y counts in half metres, as on a cylinder mesh)

void vertex() {
	along = UV.y * 2.0 * length(MODEL_MATRIX[1].xyz);
}

void fragment() {
	float s = UV.x * 3.0 + along * 12.5;
	float far = smoothstep(0.35, 1.1, fwidth(s));   // too small to be drawn: its mean
	float back = mix(sin(fract(s) * PI), 0.64, far);
	float fibre = mix(0.5 + 0.5 * sin(UV.x * 88.0 - along * 260.0), 0.5, smoothstep(0.1, 0.5, fwidth(along * 41.0)));
	ALBEDO = mix(vec3(0.07, 0.045, 0.025), vec3(0.36, 0.26, 0.145), smoothstep(0.05, 0.75, back)) * (0.86 + 0.28 * fibre);
	// bumps from the height of the strands (metres), without tangents
	float h = back * 0.011 * (1.0 - far);
	vec3 px = dFdx(VERTEX);
	vec3 py = dFdy(VERTEX);
	vec3 r1 = cross(py, NORMAL);
	vec3 r2 = cross(NORMAL, px);
	float det = dot(px, r1);
	NORMAL = normalize(abs(det) * NORMAL - sign(det) * (dFdx(h) * r1 + dFdy(h) * r2));
	ROUGHNESS = 1.0;
	SPECULAR = 0.2;
}
"


func _actor(level: Level, model: String, pos: Vector3, look_at: Vector3, anim: String, speed := 1.0) -> Node3D:
	var n: Node3D = level.scene(model).instantiate()
	CharShading.apply(n)
	FaceLife.add(n, model)
	_crowd.add_child(n)
	n.position = pos
	var d := (look_at - pos) * Vector3(1, 0, 1)
	if d.length() > 0.01:
		n.rotation.y = atan2(d.x, d.z)
	var ap := n.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if ap and ap.has_animation(anim):
		ap.get_animation(anim).loop_mode = Animation.LOOP_LINEAR
		ap.play(anim, 0.2, speed)
		ap.seek(randf() * ap.get_animation(anim).length, true)
	n.set_meta("anim", ap)
	return n


func _build_crowd(level: Level) -> void:
	_crowd = Node3D.new()
	_crowd.name = "Crowd"
	add_child(_crowd)
	var people := ["civilian_a", "civilian_b", "civilian_c", "prisoner_a", "prisoner_b", "civilian_a", "civilian_b"]
	var mat := ShaderMaterial.new()
	mat.shader = Shader.new()
	mat.shader.code = ROPE_SHADER
	var k := 0
	_slack = false
	for rp in ROPES:
		var x: float = rp[0]
		var z := LEAD_Z + 0.4
		var j := 0
		while z < TAIL_Z:
			var side := 0.32 if j % 2 == 0 else -0.32
			var p := Vector3(x + side, 0, z + 0.35)
			var who: String = people[(k * 3 + j) % people.size()]
			var a := _actor(level, who, p, Vector3(x + side, 0, -80), "pull", randf_range(0.92, 1.08))
			a.set_meta("puller", true)
			z += 1.15
			j += 1
			k += 1
		var straight := MeshInstance3D.new()
		var ground := MeshInstance3D.new()
		for m in [straight, ground]:
			var cm := CylinderMesh.new()
			cm.top_radius = ROPE_R
			cm.bottom_radius = ROPE_R
			cm.height = 1.0
			cm.radial_segments = 6
			cm.rings = 1
			cm.material = mat
			m.mesh = cm
			_crowd.add_child(m)
		_ropes.append([straight, ground, rp[1], Vector3(x, 1.12, LEAD_Z), Vector3(x, 0.9, TAIL_Z + 1.2)])
	# onlookers: rebels and citizens cheering them on
	var spots := [Vector3(-8.5, 0, -64.5), Vector3(-11, 0, -63), Vector3(-7.5, 0, -67.5), Vector3(11.5, 0, -58.5),
		Vector3(10.5, 0, -62), Vector3(9, 0, -66), Vector3(8.5, 0, -69), Vector3(-13.5, 0, -57.5),
		Vector3(13.5, 0, -66.5), Vector3(-12, 0, -60.5), Vector3(12.5, 0, -63.5), Vector3(-14.5, 0, -64)]
	for i in spots.size():
		var m: String = ["rebel_a", "rebel_b", "civilian_b", "civilian_a", "rebel_a", "civilian_c"][i % 6]
		var a := _actor(level, m, spots[i], Level.STATUE_POS, "cheer" if m.begins_with("rebel") else "idle",
				randf_range(0.9, 1.1))
		a.set_meta("onlooker", true)
	# the hero, facing the sunrise camera, and at their side the other one of the two
	var at := Vector3(-5.6, 0, -61.0)
	var cam_at := Vector3(-11.0, 0, -58.3)
	FaceLife.stand_ins.clear()
	var beside := Transform3D.IDENTITY
	for p: Player in Game.heroes():
		var one: bool = p == battle.player
		var h := _actor(level, p.model_name, at if one else beside * Vector3(-1.05, 0, -0.35), cam_at, "idle")
		if one:
			beside = h.transform
		h.set_meta("hero", true)
		Outfits.apply(h, p.char_id, Outfits.chosen(p.char_id))
		FaceLife.stand_ins[p.char_id] = h
		if p.char_id == "radek":   # Nine at his left hand
			_actor(level, "nine", h.transform * Vector3(0.66, 0, 0.12), h.position + (cam_at - h.position) * 3.0, "sit")


func _crowd_heave() -> void:
	for n in _crowd.get_children():
		if n.has_meta("onlooker"):
			var ap: AnimationPlayer = n.get_meta("anim")
			if ap and ap.has_animation("cheer") and not ap.current_animation in ["cheer", "cheer_b", "clap"]:
				ap.play(["cheer", "cheer_b", "clap"].filter(ap.has_animation).pick_random(), 0.3, randf_range(0.9, 1.1))


func _crowd_cheer() -> void:
	for n in _crowd.get_children():
		if not n.has_meta("anim"):
			continue
		var ap: AnimationPlayer = n.get_meta("anim")
		if ap == null:
			continue
		if n.has_meta("hero"):
			if ap.has_animation("victory"):
				ap.play("victory", 0.3)
		elif ap.has_animation("cheer"):
			get_tree().create_timer(randf() * 0.6, false).timeout.connect(func():
				if is_instance_valid(ap):
					ap.play(["cheer", "cheer_b", "clap", "cheer"].filter(ap.has_animation).pick_random(), 0.3, randf_range(0.9, 1.15)))
	_drop_ropes()


func _update_ropes() -> void:
	var pivot := battle.level.statue_pivot as Node3D
	if pivot == null:
		return
	for r in _ropes:
		var top: Vector3 = pivot.global_transform * (r[2] as Vector3)
		if _slack:
			_place_rope(r[0], top, _loose_end(top))
		else:
			_place_rope(r[0], top, r[3])
			_place_rope(r[1], r[3], r[4])


## Where the piece that dangles from the fallen statue's neck touches the ground.
static func _loose_end(top: Vector3) -> Vector3:
	return Vector3(top.x, ROPE_R, top.z + 0.35)


## Nobody pulls any more: the ropes drop out of their hands and lie on the square in loose bends.
func _drop_ropes() -> void:
	var pivot := battle.level.statue_pivot as Node3D
	if _slack or pivot == null:
		return
	_slack = true
	const N := 48
	for i in _ropes.size():
		var r: Array = _ropes[i]
		var from := _loose_end(pivot.global_transform * (r[2] as Vector3))
		var tail: Vector3 = r[4]
		var pts := PackedVector3Array()
		for j in N + 1:
			var f := float(j) / N
			var bend := (sin(f * 11.0 + i * 2.1) * 0.24 + sin(f * 23.0 + i * 4.7) * 0.11) * smoothstep(0.0, 0.1, f)
			pts.append(Vector3(lerpf(from.x, tail.x, smoothstep(0.0, 0.32, f)) + bend, ROPE_R, lerpf(from.z, tail.z, f)))
		var m := r[1] as MeshInstance3D
		m.mesh = _rope_mesh(pts, (m.mesh as CylinderMesh).material)
		m.global_transform = Transform3D(Basis.IDENTITY, Vector3(0, tail.y, 0))
		m.create_tween().tween_property(m, "global_position:y", 0.0, 0.42).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)


## A thin tube with six sides through the given points.
static func _rope_mesh(pts: PackedVector3Array, mat: Material) -> ArrayMesh:
	var v := PackedVector3Array()
	var nrm := PackedVector3Array()
	var uv := PackedVector2Array()
	var idx := PackedInt32Array()
	var along := 0.0
	for i in pts.size():
		if i > 0:
			along += pts[i].distance_to(pts[i - 1])
		var dir := (pts[mini(i + 1, pts.size() - 1)] - pts[maxi(i - 1, 0)]).normalized()
		var side := dir.cross(Vector3.UP).normalized()
		var up := side.cross(dir)
		for k in 7:
			var o := side * cos(TAU * k / 6.0) + up * sin(TAU * k / 6.0)
			v.append(pts[i] + o * ROPE_R)
			nrm.append(o)
			uv.append(Vector2(k / 6.0, along * 0.5))
			if i > 0 and k < 6:
				var p := (i - 1) * 7 + k
				idx.append_array([p, p + 1, p + 7, p + 1, p + 8, p + 7])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_NORMAL] = nrm
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var am := ArrayMesh.new()
	am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	am.surface_set_material(0, mat)
	return am


func _place_rope(m: MeshInstance3D, a: Vector3, b: Vector3) -> void:
	if not m.visible:
		return
	var d := b - a
	var l := d.length()
	if l < 0.01:
		return
	var y := d / l
	var x := y.cross(Vector3.FORWARD if absf(y.z) < 0.9 else Vector3.RIGHT).normalized()
	var z := x.cross(y)
	m.global_transform = Transform3D(Basis(x, y * l, z), (a + b) * 0.5)
