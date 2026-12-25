class_name Duo
extends Node
## Two fighters in one battle. The player takes two along: one is in their hands, the other one fights beside them with a
## head of their own (PartnerMind) and gets their breath back meanwhile. One button (the action "swap") and the two trade
## places: the other one dashes in with a move of theirs, the camera, the HUD and the whole stage follow, and the first
## one fights on alone. Then it takes a while (AGAIN) until the button works again.
## With both Furies full, the Fury button lets them loose together (unleash). Whoever is struck down lies there for a
## while and comes round again; the stage is lost only when both of them are down.
## Whoever goes alone has no Duo: nothing here runs then.

const MIGHT := 0.5               # what a blow of the one beside the player is worth ...
const HURT := 0.4                # ... and how much of a blow they feel
const MENDS := 0.006             # the share of their health they get back every second
const LEARNS := 0.1              # the experience they get, of what the one in the player's hands gets
const AGAIN := 30.0              # seconds until the player can swap the two again (whoever falls is always relieved)
const RUSH_R := 7.5              # somebody has to stand this close, or there is nobody to strike
const RUSH_SPEED := 27.0         # metres a second
const FAR := 11.0                # farther away than this they don't run: they come in from behind the camera
const OUT := 70.0                # seconds somebody who has been struck down lies there ...
const OUT_NEAR := 30.0           # ... or only so many, if the other one stays beside them ...
const HELP_R := 3.4              # ... this near
const BACK_WITH := 0.4           # the share of their health they get up with

## What each of them comes in with: one of their own moves, and how hard. (The moves of a veteran are worth less here.)
const RUSH := {"mara": ["charge3", 1.0], "tomas": ["charge3", 1.0], "vesna": ["charge3", 1.0], "ivo": ["charge3", 1.0],
	"august": ["atk7", 0.6], "halina": ["charge3", 1.0], "nobody": ["charge6", 0.6], "radek": ["charge3", 0.8],
	"runa": ["charge5", 0.7]}

# both Furies at once
const TOGETHER := 1.2            # what every blow is worth then
const SIDE := 2.3                # metres between the two
const LAST_R := 14.0             # the last word, from both of them: how far it reaches ...
const LAST_DAMAGE := 300.0       # ... and what it does
const LAST_AFTER := 0.16         # seconds after the later of their two own last blows
const LAST_WALL := 6.5           # and the wall of fire that goes up behind them: how far away
const AT_MOST := 9.0             # seconds, whatever happens

static var current: Duo          # the pair of the running battle, or null

var battle: BattleBase
var together := false            # both Furies are running
var out_t := 0.0                 # how long the one on the ground has been lying there (up to OUT)
var swaps := 0                   # (for tests)
var unleashed := 0
var _again := 0.0                # seconds until the next swap
var _wanted := 0.0               # the button was pressed at a bad moment: they trade places as soon as it is over
var refused := 0.0               # 1 .. 0: it was pressed much too early (for the display)
var _finals := 0
var _last_t := -1.0
var _t := 0.0
var _told := false               # that both are ready
var _minds := {}                 # fighter -> their PartnerMind


func _enter_tree() -> void:
	current = self


func _exit_tree() -> void:
	if current == self:
		current = null


## Puts the second fighter into the battle, next to the first.
func setup(b: BattleBase, who: String) -> void:
	battle = b
	var hero := b.player
	var pal := Player.new(who)
	pal.stand_by(_mind(pal), MIGHT, HURT)
	pal.subs = hero.subs                 # one bag for both of them
	pal.position = hero.position + Vector3(2.0, 0, 0.8).rotated(Vector3.UP, hero.rotation.y - PI)
	pal.rotation.y = hero.rotation.y
	b.units_root.add_child(pal)
	for h in [hero, pal]:
		h.fell.connect(_on_fell)
		h.fury_changed.connect(_on_fury)


func _mind(who: Player) -> PartnerMind:
	if not _minds.has(who.char_id):
		_minds[who.char_id] = PartnerMind.new()
	var m: PartnerMind = _minds[who.char_id]
	m.fresh()
	return m


## The one who is not in the player's hands.
func pal() -> Player:
	return Game.pal()


## What they are up to on their own, in a few words, and how far away they are ("" while they are with the hero).
func pals_errand() -> String:
	var p := pal()
	if p == null or p.fallen or not p.hands is PartnerMind:
		return ""
	var m := p.hands as PartnerMind
	var far := battle.player.flat_to(p.global_position).length()
	if m.about == "" or m.about_t > 4.0 and far < 22.0:
		return ""
	return m.about if far < 22.0 else "%s  %d m" % [m.about, roundi(far)]


# --- asked by others ------------------------------------------------------------------------------------------

## Both Furies are running at once.
static func at_one() -> bool:
	return current != null and current.together


## Both are on their feet, and both Furies are full.
static func both_ready() -> bool:
	if current == null or current.together:
		return false
	for h in Game.heroes():
		if h.dead or h.fallen or h.fury < Player.FURY_MAX:
			return false
	return Game.heroes().size() == 2


## Whether the fight goes on without `who`: the other one of the two is still on their feet.
static func goes_on_without(who: Player) -> bool:
	if current == null or current.battle.ended:
		return false
	for h in Game.heroes():
		if h != who and not h.dead and not h.fallen:
			return true
	return false


## The Fury button: true if both of them let loose now.
static func join(who: Player) -> bool:
	if not both_ready() or who.partner:
		return false
	current.unleash()
	return true


## 0..1: how far the one on the ground has come round (1: nobody lies there).
func recovered() -> float:
	var p := pal()
	return clampf(out_t / OUT, 0.0, 1.0) if p != null and p.fallen else 1.0


# --- every step -------------------------------------------------------------------------------------------------

func _physics_process(delta: float) -> void:
	var p := pal()
	if p == null or Game.cinematic:
		return
	var real := delta / maxf(Engine.time_scale, 0.05)
	_again = maxf(_again - real, 0.0)
	_wanted = maxf(_wanted - real, 0.0)
	refused = maxf(refused - real * 2.0, 0.0)
	if together:
		_run_together(delta)
		return
	if battle.ended:
		return
	if p.fallen:
		_lies_there(p, delta)
	if Input.is_action_just_pressed("swap"):
		_wanted = 0.9
		if p.fallen:
			_wanted = 0.0
			Sfx.play("ui_move", null, -8.0, 0.6, 0.0)
			Game.say_anyway("%s is still down" % p.display_name, Game.COL_BAD)
		elif _again > _wanted:
			_wanted = 0.0
			refused = 1.0
			Sfx.play("ui_move", null, -8.0, 0.6, 0.0)
			battle.hud.swap_again_in(_again)
	if _wanted > 0.0 and can_swap():
		swap()


# --- trading places ---------------------------------------------------------------------------------------------

## Seconds until the player can swap again (0: now), for the display.
func wait() -> float:
	return _again


func can_swap() -> bool:
	var p := pal()
	var h := battle.player
	return p != null and not p.dead and not p.fallen and _again <= 0.0 and not together and not battle.ended \
			and not Game.cinematic and not Game.film \
			and not (h.state == Unit.State.ATTACK and h.attack_name in ["musou", "enter"])


## The two trade places. `down`: the one who was in the player's hands has been struck down.
func swap() -> void:
	var old := battle.player
	var new := pal()
	if new == null:
		return
	_wanted = 0.0
	_again = AGAIN
	swaps += 1
	var lock := _standing(old.lock_target)
	var at := old.global_position
	var foe := _somebody_near(old)
	var far := new.flat_to(at).length() > FAR or not _clear(new.global_position, at)
	if far:
		_from_behind(new, old)
	# hand over
	new.take_over(battle.cam)
	old.stand_by(_mind(old), MIGHT, HURT)
	new.sub_sel = old.sub_sel
	battle.player = new
	Game.player = new
	Game.partner = old
	battle.cam.go_over_to(new)
	Gore.trade(old, new)
	battle.hud.follow(new)
	if lock != null and new.flat_to(lock.global_position).length() < Player.LOCK_RANGE:
		new.lock_target = lock
		new.lock_changed.emit(lock)
	# ... and in they come
	if foe != null:
		var to := old.flat_to(foe.global_position)
		var dir := to.normalized() if to.length() > 0.2 else old.forward()
		var side := Vector3.UP.cross(dir)
		if side.dot(new.global_position - at) < 0.0:
			side = -side
		var goal := at + dir * clampf(to.length() - 2.6, -0.5, 3.5) + side * 1.5
		new.dash_in(goal if _clear(at, goal) and _open(goal) else at, foe, RUSH[new.char_id])
	elif far:
		new.dash_in(at + (new.global_position - at).limit_length(1.8), null, [])
	Fx.flash_light(new.global_position + Vector3(0, 1.4, 0), Color(1.0, 0.72, 0.35), 3.0, 6.0, 0.25)
	Sfx.event("swap", null, 0.0, 1.0, true)
	Game.rumble(0.15, 0.3, 0.1)


## `u`, if they are still there to be fought, or null.
static func _standing(u) -> Unit:
	return u if is_instance_valid(u) and u is Unit and not u.dead and not u.broken else null


## Somebody to strike near the one who is leaving: whom they had an eye on, or the nearest.
func _somebody_near(h: Player) -> Unit:
	var l := _standing(h.lock_target)
	if l != null and h.flat_to(l.global_position).length() < RUSH_R + l.radius:
		return l
	var best: Unit = null
	var best_d := INF
	for u in Game.units_near(h.global_position, RUSH_R, Game.TEAM_REGIME):
		var d := h.flat_to(u.global_position).length()
		if not u.dead and not u.broken and u.ground_y < 1.0 and d < best_d and not (u is Enemy and (u as Enemy).passive > 0):
			best_d = d
			best = u
	return best


## Too far off to run over: they come in from behind the camera, or wherever there is room near the other one.
func _from_behind(new: Player, old: Player) -> void:
	var at := old.global_position
	var back := -battle.cam.flat_forward()
	for r in [5.5, 4.0, 2.6]:
		for turn in [0.45, -0.45, 0.0, 0.95, -0.95, 1.6, -1.6, 2.4, -2.4, PI]:
			var spot: Vector3 = at + back.rotated(Vector3.UP, turn) * r
			if _open(spot) and _clear(at, spot):
				put(new, spot)
				return
	put(new, at)


## A film is over, or the hero has been taken somewhere else: the other one is with them again.
func gather() -> void:
	var p := pal()
	var h := battle.player
	if p == null or p.dead or p.fallen:
		return
	_mind(p)                             # whatever they were up to is over
	if p.flat_to(h.global_position).length() < 9.0:
		return
	var fwd := h.forward()
	for way in [Vector3(2.4, 0, -0.8), Vector3(-2.4, 0, -0.8), Vector3(0, 0, -2.6), Vector3(1.4, 0, -0.4)]:
		var spot: Vector3 = h.global_position + Vector3.UP.cross(fwd) * way.x + fwd * way.z
		if _open(spot) and _clear(h.global_position, spot):
			p.call_off()
			put(p, spot)
			p.face_now(fwd)
			return


## Carries somebody to another place at once.
func put(who: Player, spot: Vector3) -> void:
	who.global_position = Vector3(spot.x, who.ground_y, spot.z)
	who.vy = 0.0
	who.knock = Vector3.ZERO
	who.stand_here()


static func _open(at: Vector3) -> bool:
	return Game.level == null or Game.level.is_open(at)


static func _clear(a: Vector3, b: Vector3) -> bool:
	return Game.level == null or Game.level.line_clear(a, b)


# --- struck down, and up again ------------------------------------------------------------------------------------

func _on_fell(who: Player) -> void:
	out_t = 0.0
	if who.partner:
		var away := battle.player.flat_to(who.global_position).length()
		var where := battle.near_what(who.global_position) if away > 25.0 else ""
		Game.say_anyway("%s is down%s! Stay close to help %s up." % [who.display_name, where, who.pronoun()], Game.COL_BAD)
		return
	Game.slowmo(0.3, 0.8)
	Sfx.event("slowmo", null, 0.0, 0.9)
	battle.cam.reset_zoom()
	_after_fall.call_deferred(who)       # (not in the middle of the blow that did it)


func _after_fall(who: Player) -> void:
	var p := pal()
	if p == null or battle.ended or who != battle.player:
		return
	Game.say_anyway("%s is down! %s takes over." % [who.display_name, p.display_name], Game.COL_BAD)
	swap()                               # (however long it has been since the last time)
	battle.player.safe_t = 1.6


func _lies_there(p: Player, delta: float) -> void:
	var near: bool = battle.player.flat_to(p.global_position).length() < HELP_R
	out_t += delta * (OUT / OUT_NEAR if near else 1.0)
	if out_t >= OUT:
		p.come_round(BACK_WITH)
		Game.say_anyway("%s is back on %s feet!" % [p.display_name, "his" if p.pronoun() == "him" else "her"], Game.COL_GOOD)
		Sfx.event("effort_" + String(p._fs.voice), p.global_position + Vector3(0, 1.2, 0), 0.0, float(p._fs.pitch), true)


## The battle is over: whoever still lies there gets up for it.
func rise() -> void:
	var p := pal()
	if p != null and p.fallen:
		p.come_round(BACK_WITH)
		get_tree().create_timer(1.3, false).timeout.connect(p.celebrate)      # up first, then the cheers


# --- both Furies at once ----------------------------------------------------------------------------------------------

func _on_fury(_v: float, _most: float) -> void:
	var ready := both_ready()
	if ready and not _told:
		Sfx.event("fury_ready", null, 0.0, 1.12)
		Game.say_anyway("Both of you are ready! Press %s: Fury together" % UiKit.key_for("musou"), Color(1.0, 0.75, 0.25))
		if battle.hud:
			battle.hud.both_ready()
	_told = ready


## Shoulder to shoulder, both of them at once; and when both are through, one more blow from the two of them.
func unleash() -> void:
	var a := battle.player
	var b := pal()
	together = true
	unleashed += 1
	_finals = 0
	_last_t = -1.0
	_t = 0.0
	_wanted = 0.0
	# the other one is at their side with one leap
	var fwd := a.forward()
	var right := Vector3.UP.cross(fwd)
	if right.dot(b.global_position - a.global_position) < 0.0:
		right = -right
	for way in [right, -right, -fwd, fwd]:
		var spot: Vector3 = a.global_position + way * SIDE
		if _open(spot) and _clear(a.global_position, spot):
			if b.flat_to(spot).length() > 0.8:
				Fx.afterimage(b)
			b.call_off()
			put(b, spot)
			break
	b.face_now(fwd)
	b._part(1.0, HURT)
	for h in [a, b]:
		h.call_off()
		h.begin_fury(TOGETHER)
	var mid := (a.global_position + b.global_position) * 0.5
	Fx.shockwave(mid, 7.0, Color(1.0, 0.75, 0.25), 0.5)
	Fx.flash_light(mid + Vector3(0, 2.2, 0), Color(1.0, 0.6, 0.25), 9.0, 18.0, 0.9)
	Sfx.event("fury_ready", null, 2.0, 0.85)
	Game.shake(0.6)
	Game.rumble(0.8, 1.0, 0.5)
	battle.cam.set_zoom(10.0, 69.0)      # both of them, and what they do
	battle.hud.drop_prompt()
	battle.hud.pair_up(a.char_id, b.char_id)


## One of the two has landed the last blow of their own Fury.
func last_of(_who: Player) -> void:
	_finals += 1
	if _finals >= 2:
		_last_t = LAST_AFTER


func _run_together(delta: float) -> void:
	_t += delta
	var a := battle.player
	var b := pal()
	var busy := 0
	for h in [a, b]:
		if h != null and h.state == Unit.State.ATTACK and h.attack_name == "musou":
			busy += 1
	if _last_t >= 0.0:
		_last_t -= delta
		if _last_t < 0.0:
			_last_word(a, b)
	elif busy == 0 and _finals < 2 and _t > 0.5:
		_finals = 2                          # one of them never got that far: the last word all the same
		_last_t = 0.0
	if busy == 0 and _last_t < 0.0 and _finals >= 2 or _t > AT_MOST:
		together = false
		if b != null:
			b._part(MIGHT, HURT)
		battle.cam.reset_zoom()


## The last word, from both of them: rings run out from where they stand, and behind them (as the player sees it) a wall of
## fire goes up, from the middle to both sides. The two of them stay in the picture.
func _last_word(a: Player, b: Player) -> void:
	if a == null or b == null:
		return
	var mid := (a.global_position + b.global_position) * 0.5
	var away := battle.cam.flat_forward() * LAST_WALL
	Fx.explosion(mid + away, 1.35, 0.55)
	create_tween().tween_callback(func():
		for side in [-1.05, 1.05]:
			Fx.explosion(mid + away.rotated(Vector3.UP, side), 1.2, 0.55)).set_delay(0.07)
	Fx.shockwave(mid, LAST_R, Color(1.0, 0.3, 0.12), 0.7)
	Fx.shockwave(mid, LAST_R * 0.62, Color(1.0, 0.8, 0.35), 0.5, false)
	Sfx.event("musou_blast", mid + Vector3(0, 1.0, 0), 3.0, 0.82, true)
	Sfx.event("ground_slam", mid, 2.0, 0.85, true)
	var n := Combat.blast(a, mid, LAST_R, LAST_DAMAGE * (a.atk_mult + b.atk_mult) * 0.5, "blast", 13.0, 15.0, Game.TEAM_REGIME)
	for k in n:
		Game.add_hit()
	Game.hitstop(0.16, 0.04)
	Game.shake(1.0)
	Game.rumble(1.0, 1.0, 0.6)
	Game.add_morale(4.0)
