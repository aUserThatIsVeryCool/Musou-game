class_name FaceLife
extends Node
## Brings the faces to life. The "face" mesh of everybody without a mask carries the shapes blink, talk, oh, shout,
## angry, pain and smile (tools/faces.py). People blink, move their lips when a line of theirs is on the screen,
## shout when they strike, wince when they are hit, smile when they cheer, and the dead close their eyes.
##
## One node looks after all of them: five times a second it picks the faces that are large enough on the screen
## to be read, and only those are moved. FaceLife.add() registers a model; units show what they are doing by
## themselves, everything else goes by the animation that is playing.

const RANGE := 17.0            # metres from the camera (at a field of view of 50 degrees)
const MAX_FACES := 24
const MAX_FACES_LOW := 8       # on low quality
const SCAN := 0.2

enum { BLINK, TALK, OH, SHOUT, ANGRY, PAIN, SMILE }
const SHAPES := [&"blink", &"talk", &"oh", &"shout", &"angry", &"pain", &"smile"]
## How fast a face takes on / lets go of each of them (per second).
const RISE := [0.0, 26.0, 22.0, 24.0, 7.0, 18.0, 5.0]
const FALL := [0.0, 20.0, 18.0, 8.0, 3.0, 5.0, 3.0]
const LIDS := Vector3(0.06, 0.04, 0.12)     # seconds a blink takes: closing, closed, opening
## The models behind the speakers of the dialogue box (DialogueBox.SPEAKERS); the fighters speak for themselves.
const WHO := {
	"vorn": ["general"], "brask": ["brask"], "marr": ["warden"], "kreutz": ["kreutz"], "skarn": ["commodore"], "strahl": ["strahl"],
	"ilya": ["rebel_a"], "dana": ["rebel_b"], "rebel": ["rebel_a", "rebel_b"],
	"officer": ["officer", "duelist"], "prisoner": ["prisoner_a", "prisoner_b"],
	"worker": ["worker_a", "worker_b", "militia_a", "militia_b"],
	"citizen": ["civilian_a", "civilian_b", "civilian_c"],
}

static var _inst: FaceLife
static var stand_ins := {}      # who plays the heroes in the ending: fighter -> model (their lips move then)

var _faces: Array[Face] = []
var _near: Array[Face] = []
var _scan_t := 0.0


## Registers the person under `root` (a model scene); `unit`: whose model it is, if it fights.
static func add(root: Node3D, model_name: String, unit: Unit = null) -> void:
	for m in root.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		if mi.mesh == null or mi.mesh.get_blend_shape_count() == 0 or mi.find_blend_shape_by_name(SHAPES[0]) < 0:
			continue
		var f := Face.new()
		f.mesh = mi
		f.model = model_name
		f.unit = unit
		f.anim = root.find_child("AnimationPlayer", true, false)
		for n in SHAPES:
			f.idx.append(mi.find_blend_shape_by_name(n))
		f.now.resize(SHAPES.size())
		f.want.resize(SHAPES.size())
		f.shown.resize(SHAPES.size())
		f.phase = randf() * TAU
		f.blink_in = randf_range(0.3, 4.0)
		root.set_meta(&"face_life", f)
		_mgr()._faces.append(f)
		return


static func _mgr() -> FaceLife:
	if _inst == null or not is_instance_valid(_inst):
		_inst = FaceLife.new()
		_inst.name = "FaceLife"
		Fx.add_child(_inst)
	return _inst


## The face of a model or a unit, or null (masked, an animal, a machine).
static func of(who: Node) -> Face:
	if who is Unit:
		who = (who as Unit).model
	if who == null or not is_instance_valid(who) or not who.has_meta(&"face_life"):
		return null
	return who.get_meta(&"face_life")


## A shout, a battle cry or the effort of a blow: the mouth flies open for `seconds`.
static func shout(who: Node, seconds: float, strength := 1.0) -> void:
	var f := of(who)
	if f:
		f.shout_t = maxf(f.shout_t, seconds)
		f.shout_k = strength


## A film (Finisher) decides what a face shows whatever its owner is doing: "angry", "shout", "pain", "calm" or
## "dead" (the eyes close); "" lets go of it.
static func hold(who: Node, mood: String) -> void:
	var f := of(who)
	if f and f.held != mood:
		f.held = mood
		f.asleep = false


## Someone speaks a line of the dialogue box for `seconds`: the nearest one who looks like the speaker moves
## their lips. Voices from the radio or a loudspeaker belong to nobody in sight, unless it is the hero.
static func say(speaker: String, text: String, seconds: float, mode := "") -> void:
	var f: Face = null
	var key := speaker.get_slice(":", 0)
	if key == "player":
		key = Game.in_hand()
	if Fighters.exists(key):
		var double = stand_ins.get(key)
		if is_instance_valid(double):
			f = of(double)
		else:
			for h in Game.heroes():
				if h.char_id == key:
					f = of(h)
	elif mode == "" and _inst and is_instance_valid(_inst):
		f = _inst._speaker(key, speaker.get_slice(":", 1) if ":" in speaker else "")
	if f == null:
		return
	f.talk_t = seconds
	# spoken, called out or screamed
	var letters := 0
	var caps := 0
	for i in text.length():
		var c := text[i]
		if c.to_lower() != c.to_upper():
			letters += 1
			caps += int(c == c.to_upper())
	f.loud = clampf(float(caps) / maxf(letters, 1.0) * 1.6 - 0.2 + 0.22 * text.count("!"), 0.0, 1.0)


func _speaker(key: String, full_name: String) -> Face:
	var models: Array = WHO.get(key, [])
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return null
	var best: Face = null
	var best_d := 40.0
	for f in _faces:
		if not is_instance_valid(f.mesh) or not f.mesh.is_visible_in_tree() or f.dead():
			continue
		var named: bool = f.unit != null and f.unit.display_name != "" and \
				(f.unit.display_name == full_name or f.unit.display_name.to_lower().begins_with(key))
		if not named and not f.model in models:
			continue
		var d := f.mesh.global_position.distance_to(cam.global_position) - (30.0 if named else 0.0)
		if d < best_d:
			best_d = d
			best = f
	return best


func _process(delta: float) -> void:
	_scan_t -= delta
	if _scan_t <= 0.0:
		_scan_t = SCAN
		_scan()
	for f in _near:
		if is_instance_valid(f.mesh):
			f.tick(delta)


## Picks the faces worth moving, the nearest first.
func _scan() -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var o := cam.global_position
	var ahead := -cam.global_transform.basis.z
	var zoom := tan(deg_to_rad(cam.fov * 0.5)) / tan(deg_to_rad(25.0))
	var list: Array = []
	for i in range(_faces.size() - 1, -1, -1):
		var f := _faces[i]
		if not is_instance_valid(f.mesh):
			_faces[i] = _faces[-1]
			_faces.pop_back()
			continue
		if f.asleep and f.dead():
			continue
		var to := f.mesh.global_position - o
		var d := to.length() * zoom
		if d < RANGE and to.dot(ahead) > -1.0 and f.mesh.is_visible_in_tree():
			list.append([d, f])
		elif f.dead():
			f.lay_to_rest()
	list.sort_custom(func(a, b): return a[0] < b[0])
	var most := MAX_FACES_LOW if Settings.quality == 0 else MAX_FACES
	var now: Array[Face] = []
	for i in mini(list.size(), most):
		now.append(list[i][1])
	for f in _near:
		if is_instance_valid(f.mesh) and not f in now and not f.asleep:
			f.relax()
	_near = now


## One face and what it is doing.
class Face:
	var mesh: MeshInstance3D
	var model := ""
	var unit: Unit
	var anim: AnimationPlayer
	var idx := PackedInt32Array()
	var now := PackedFloat32Array()     # how far each shape is in
	var want := PackedFloat32Array()    # where it is going
	var shown := PackedFloat32Array()   # what the mesh has been told
	var phase := 0.0
	var asleep := false                 # dead, and its eyes are closed: nothing to do any more
	var blink_in := 1.0
	var blink_t := -1.0
	var talk_t := 0.0
	var loud := 0.0
	var shout_t := 0.0
	var shout_k := 1.0
	var _syl_t := 0.0
	var _syl := 0.0
	var _round := false
	var _left := 8                      # syllables before the next breath
	var _tense := 0.0                   # seconds of fight left in the face
	var _dead_t := 0.0
	var _last := -1                     # the unit's last state
	var held := ""                      # what a film wants the face to show (FaceLife.hold)


	func dead() -> bool:
		return unit != null and is_instance_valid(unit) and unit.dead


	func tick(delta: float) -> void:
		phase += delta
		if dead() or held == "dead":
			_die(delta)
			return
		asleep = false
		_dead_t = 0.0
		_mood(delta)
		if talk_t > 0.0:
			_speak(delta)
		if shout_t > 0.0:
			shout_t -= delta
			want[SHOUT] = maxf(want[SHOUT], shout_k)
		_ease(delta)
		_lids(delta)
		_show()


	## What the face says about what its owner is doing.
	func _mood(delta: float) -> void:
		want.fill(0.0)
		match held:
			"angry":
				want[ANGRY] = 0.95
			"shout":
				want[SHOUT] = 1.0
				want[ANGRY] = 0.7
			"pain":
				want[PAIN] = 0.95
				want[OH] = 0.25 + 0.2 * sin(phase * 6.0)
			"calm":
				want[ANGRY] = 0.15
		if held != "":
			return
		var an := ""
		if unit and is_instance_valid(unit):
			an = unit.cur_anim
			_tense = maxf(0.0, _tense - delta)
			match unit.state:
				Unit.State.HIT, Unit.State.AIR, Unit.State.DOWN:
					want[PAIN] = 0.85
					_tense = 3.0
				Unit.State.ATTACK:
					want[ANGRY] = 0.8
					_tense = 3.0
					if _last != Unit.State.ATTACK and not unit is Player and randf() < 0.65:
						shout_t = randf_range(0.3, 0.55)
						shout_k = randf_range(0.6, 0.9)
				Unit.State.GUARD:
					want[ANGRY] = 0.6
					_tense = 3.0
				_:
					if _tense > 0.0:
						want[ANGRY] = 0.35
			_last = unit.state
		elif anim and is_instance_valid(anim):
			an = anim.current_animation
		match an:
			"roar":
				want[SHOUT] = 1.0
			"cheer", "victory", "wave":
				want.fill(0.0)
				want[SMILE] = 0.75
				if an != "wave":
					want[TALK] = clampf(sin(phase * 5.2) * 1.6 + 0.2, 0.0, 1.0)
			"cower":
				want.fill(0.0)
				want[PAIN] = 0.45 + 0.1 * sin(phase * 3.0)
				want[OH] = 0.3
			"pull":
				want[ANGRY] = 0.5
				want[PAIN] = 0.25 + 0.25 * sin(phase * 2.2)
			"whistle":
				want[OH] = 0.9


	## Syllables: the mouth opens by a different amount every tenth of a second, closes in between, now and then
	## takes a breath.
	func _speak(delta: float) -> void:
		talk_t -= delta
		_syl_t -= delta
		if _syl_t <= 0.0:
			_left -= 1
			if _left <= 0:
				_left = randi_range(7, 13)
				_syl_t = randf_range(0.18, 0.32)
				_syl = 0.0
			else:
				_syl_t = randf_range(0.075, 0.15)
				_syl = 0.0 if randf() < 0.2 else randf_range(0.55, 1.35)
				_round = randf() < 0.3
		want[OH if _round else TALK] = _syl
		want[SHOUT] = maxf(want[SHOUT], _syl * loud * 0.55)


	## Moves every shape towards where it should be; an open mouth can't do two things at once.
	func _ease(delta: float) -> void:
		for i in range(1, now.size()):
			var rate: float = RISE[i] if want[i] > now[i] else FALL[i]
			now[i] += (want[i] - now[i]) * (1.0 - exp(-rate * delta))


	func _lids(delta: float) -> void:
		if blink_t < 0.0:
			blink_in -= delta * (1.4 if talk_t > 0.0 else 1.0)
			if blink_in <= 0.0:
				blink_t = 0.0
			now[BLINK] = 0.0
			return
		blink_t += delta
		if blink_t < LIDS.x:
			now[BLINK] = blink_t / LIDS.x
		elif blink_t < LIDS.x + LIDS.y:
			now[BLINK] = 1.0
		elif blink_t < LIDS.x + LIDS.y + LIDS.z:
			now[BLINK] = 1.0 - (blink_t - LIDS.x - LIDS.y) / LIDS.z
		else:
			now[BLINK] = 0.0
			blink_t = -1.0
			blink_in = 0.14 if randf() < 0.13 else randf_range(1.6, 5.5)


	## The pain leaves the face, the eyes close and the jaw goes slack.
	func _die(delta: float) -> void:
		_dead_t += delta
		blink_t = -1.0
		want.fill(0.0)
		if _dead_t < 0.45:
			want[PAIN] = 0.9
		else:
			want[TALK] = 0.4
		_ease(delta)
		now[BLINK] = maxf(now[BLINK], smoothstep(0.45, 1.3, _dead_t))
		_show()
		if _dead_t > 2.2:
			lay_to_rest()


	## Dead for good (or out of sight): eyes closed, no more updates.
	func lay_to_rest() -> void:
		now.fill(0.0)
		now[BLINK] = 1.0
		now[TALK] = 0.4
		_show()
		asleep = true


	## Out of sight: an even face, eyes open.
	func relax() -> void:
		blink_t = -1.0
		now.fill(0.0)
		_show()


	func _show() -> void:
		var open := now[SHOUT]
		for i in idx.size():
			if idx[i] < 0:
				continue
			var v := now[i]
			match i:
				BLINK:      # screwed-up eyes are half closed already
					v *= 1.0 - 0.55 * now[PAIN]
				TALK, OH:
					v *= 1.0 - open
				ANGRY:
					v *= 1.0 - 0.6 * open
				PAIN:
					v *= 1.0 - 0.5 * open
			if absf(v - shown[i]) > 0.004 or (v == 0.0 and shown[i] != 0.0):
				shown[i] = v
				mesh.set_blend_shape_value(idx[i], v)
