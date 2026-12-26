class_name Duel
extends Node3D
## A duelist officer challenges the hero. His soldiers form a ring and watch; beat him inside the
## ring within the time limit for a big boost of morale and Fury. Leave the ring and the people lose
## heart (and the ring joins the fight); run out of time and the ring closes in anyway. The ring is heard:
## boots and shields as it closes, its murmur, a gasp for every hard blow its champion takes, cheers for his.

signal finished(won: bool)

const RING_R := 9.0
const LEAVE_R := 12.5
const TIME := 60.0
const TAUNTS := ["Face me, rebel - steel to steel, if you have the nerve!",
	"Stand back, men. This one is mine.",
	"They say you are the best the rabble has. Show me.",
	"A duel, then. The winner keeps the street."]

static var current: Duel      # the one that is being fought (or was the last), or null

var duelist: Enemy
var ring: Array = []
var time_left := TIME          # INF: no time limit (boss duels)
var ring_r := RING_R
var leave_r := LEAVE_R
var done := false
var won := false
var _ring_mesh: MeshInstance3D
var _mat: StandardMaterial3D
var _t := 0.0
var _crowd: AudioStreamPlayer3D   # the ring's murmur
var _heat := 0.0                  # how excited it is (0..1)
var _look_t := 0.0
var _was := Vector2.ZERO          # the duelist's and the hero's health at the last look
var _who: Unit                    # which hero that was


## Starts a duel at `center` (the duelist is placed in the ring). Returns the Duel.
## `time_limit` <= 0 means no limit; `radius` sets the size of the ring.
static func challenge(parent: Node, units_root: Node3D, d: Enemy, center: Vector3, time_limit := TIME,
		radius := RING_R) -> Duel:
	var duel := Duel.new()
	current = duel
	duel.duelist = d
	duel.time_left = time_limit if time_limit > 0.0 else INF
	duel.ring_r = radius
	duel.leave_r = radius + (LEAVE_R - RING_R)
	parent.add_child(duel)
	duel.global_position = Vector3(center.x, 0, center.z)
	d.duel = duel
	duel._start(units_root)
	return duel


func _start(units_root: Node3D) -> void:
	# the watching soldiers
	var n := 8 if ring_r <= RING_R else 12
	for i in n:
		var a := i * TAU / float(n) + 0.2
		var p := global_position + Vector3(cos(a), 0, sin(a)) * (ring_r + 1.3)
		var e := Enemy.new().configure(Enemy.Kind.GRUNT if i % 3 else Enemy.Kind.SHIELD)
		e.position = p
		e.passive = 3
		e.watch_at = global_position
		e.patient = true
		units_root.add_child(e)
		ring.append(e)
	# a ring of light on the ground
	_ring_mesh = MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = ring_r - 0.15
	tm.outer_radius = ring_r + 0.15
	tm.rings = 64
	tm.ring_segments = 4
	_ring_mesh.mesh = tm
	_mat = StandardMaterial3D.new()
	_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_mat.albedo_color = Color(1.0, 0.7, 0.25, 0.7)
	_ring_mesh.material_override = _mat
	_ring_mesh.scale = Vector3(1, 0.05, 1)
	_ring_mesh.position.y = 0.08
	_ring_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_ring_mesh)
	if not duelist is Boss:   # bosses have their own entrance line
		Game.talk("officer:" + duelist.display_name, TAUNTS.pick_random())
	if is_inf(time_left):
		Game.say("DUEL!  Defeat %s inside the ring" % duelist.display_name, Game.COL_GOLD)
	else:
		Game.say("DUEL!  Defeat %s inside the ring within %d seconds" % [duelist.display_name, int(time_left)],
				Game.COL_GOLD)
	for i in 3:
		Sfx.later(0.45 + i * 0.8, "ring_stomp", global_position + Vector3(0, 1, 0), -3.0 + i * 1.5)
	_crowd = Sfx.loop3d(self, "ring_crowd_loop", -40.0, 60.0, 10.0)
	Game.focus_changed.emit(duelist)
	duelist.died.connect(func(_u): _end(true, ""))
	if duelist.has_anim("taunt"):
		duelist.start_attack("taunt")


func _physics_process(delta: float) -> void:
	if done:
		return
	_t += delta
	_mat.albedo_color.a = 0.5 + 0.25 * sin(_t * 4.0)
	if Game.cinematic or (is_instance_valid(duelist) and duelist.broken):
		return   # a cut-scene, or the duelist is beaten and waits for the last blow
	time_left -= delta
	_murmur(delta)
	var pl := Game.player as Unit
	if pl == null or pl.dead or (Game.battle and Game.battle.ended):
		_end(false, "")
		return
	if Vector2(pl.global_position.x - global_position.x, pl.global_position.z - global_position.z).length() > leave_r:
		Game.add_morale(-10.0, "The hero fled the duel")
		_end(false, "%s fled the duel - the people lose heart!" % pl.display_name)
		return
	if time_left <= 0.0:
		_end(false, "Too slow! The ring closes in!")
		return
	# keep the duelist inside the ring
	if is_instance_valid(duelist) and not duelist.dead:
		var dd := duelist.global_position - global_position
		dd.y = 0.0
		if dd.length() > ring_r - 0.5:
			duelist.position -= dd.normalized() * (dd.length() - (ring_r - 0.5))


## The ring follows the fight: twice a second it looks at who has lost blood.
func _murmur(delta: float) -> void:
	_heat = move_toward(_heat, 0.25, delta * 0.22)
	if _crowd:
		_crowd.volume_db = move_toward(_crowd.volume_db, lerpf(-21.0, -11.0, _heat), delta * 18.0)
	_look_t -= delta
	var pl := Game.player as Unit
	if _look_t > 0.0 or pl == null or not is_instance_valid(duelist) or duelist.dead:
		return
	_look_t = 0.5
	var now := Vector2(duelist.hp / duelist.max_hp, pl.hp / pl.max_hp)
	var lost := _was - now if pl == _who else Vector2.ZERO   # (another one has taken over: nothing to compare)
	_was = now
	_who = pl
	var at := global_position + Vector3(0, 1.6, 0)
	if lost.x > 0.055:
		_heat = minf(1.0, _heat + 0.35)
		Sfx.event("ring_gasp", at)
	elif lost.y > 0.05:
		_heat = minf(1.0, _heat + 0.5)
		Sfx.event("ring_cheer", at)
	elif Vector2(pl.global_position.x - at.x, pl.global_position.z - at.z).length() > ring_r + 0.5:
		Sfx.event("ring_boo", at)       # the hero is about to walk away


## Not one against one any more: a boss has called in his men.
func is_brawl() -> bool:
	return is_instance_valid(duelist) and duelist is Boss and duelist.boss_phase >= 1


func event_line() -> String:
	if done:
		return ""
	if is_inf(time_left):
		return "DUEL  -  stay inside the ring"
	return "DUEL  %d s" % int(ceil(time_left))


func _end(victory: bool, msg: String) -> void:
	if done:
		return
	done = true
	won = victory
	if _crowd:
		_crowd.create_tween().tween_property(_crowd, "volume_db", -60.0, 1.4)
	Sfx.event("ring_gasp" if victory else "ring_cheer", global_position + Vector3(0, 1.6, 0), 3.0)
	if is_instance_valid(duelist):
		duelist.duel = null
	if victory:
		Game.say("Duel won! The ring scatters in panic!", Game.COL_GOLD)
		Game.add_morale(15.0, "Duel won")
		for h in Game.heroes():
			if not h.dead:
				h.add_fury(50.0)
		Sfx.play("crowd_cheer", null, -6.0, 1.0, 0.0)
		var b = Game.battle
		if b != null and is_instance_valid(b) and b.get("audio") != null:
			b.audio.breath(1.5)
		for e in ring:
			if is_instance_valid(e) and not e.dead:
				e.passive = 1
				e.get_tree().create_timer(6.0, false).timeout.connect(e.vanish)
	else:
		if msg != "":
			Game.say(msg, Game.COL_BAD)
		for e in ring:
			if is_instance_valid(e) and not e.dead:
				e.passive = 0
				e.aggro = true
				e.leash = 120.0
	var t := create_tween()
	t.tween_property(_mat, "albedo_color:a", 0.0, 1.0)
	t.tween_callback(queue_free)
	finished.emit(victory)
