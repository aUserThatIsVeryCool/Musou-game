class_name Gore
extends Node3D
## Blood (Settings.gore: 0 Off - hits show their sparks and nothing else; 1 Blood - everything below;
## 2 Full - Blood plus the dismemberment of Dismember). A static API (Unit calls on_hit / on_death,
## Dismember calls burst / spurt / splat / pool / stain) over one manager node under Fx, made on the
## first drop of blood, that pools and caps everything:
## - Sprays matched to the weapon: blades fling a spray along the cut (the hero's blade tip motion),
##   the hammer and other blunt blows burst into a fine mist and spatter, bullets leave a small puff and
##   spray out of the far side, explosions throw a burst all round. Finishers and Fury blows burst
##   heavily. Droplets fly under gravity; where they will land is worked out when they are thrown (no
##   collisions) and a small splat appears there as they come down.
## - The ground: splatters where blows land and pools that spread under bodies (from where the chest
##   lies once the body has come to rest; the pool stays when the body sinks). Decals, so they follow
##   the cobbles, kerbs and the Ministry's steps, but never characters (CharShading puts them on their
##   own layer); wet (normal-mapped rim, glossy where thick), darkening as they dry, fading after a few
##   minutes and three times faster in the rain. Ring buffers; Low graphics quality halves the caps.
## - Characters (CharShading's instance uniforms): wounds where blows landed, a spatter on the body;
##   the hero's weapon and clothes get bloodier with every kill and the rain slowly washes it off, the
##   weapon trail turns dark red after kills and fades back.
## - Close kills: drops of blood on the lens (Hud draws them); the low-health edge turns blood red (Hud).
## - Sound: wet layers under the hits (SoundEvents "gore" category).
## Who bleeds: soldiers of every kind, officers, bosses, rebels and the heroes - not dogs, civilians,
## prisoners, workers or vehicles. Far from the camera (> NEAR, or a crowd unit) at most a small puff.

const FRESH := Color(0.42, 0.02, 0.03)       # a spray of fresh blood (sRGB)
const DARK := Color(0.22, 0.01, 0.02)        # thick or drying blood
const P_DROP := Color(0.27, 0.0035, 0.005)   # the same for particles (their colours are linear)
const P_MIST := Color(0.27, 0.005, 0.007)
const NEAR := 40.0                           # beyond this from the camera: at most a small puff
const PUFF_FAR := 65.0                       # ... and beyond this nothing at all
const SPLATS := 150                          # ground splatters kept (Low quality: half)
const POOLS := 40                            # pools kept (Low quality: half)
const SPLAT_LIFE := 150.0                    # seconds a splatter lasts (rain washes three times faster)
const POOL_LIFE := 210.0
const DROP_G := 15.0                         # droplets fall a little slower than bodies: the spray hangs
const QUALITY := [0.5, 0.75, 1.0]
const DECAL_MASK := 0xFFFFF & ~CharShading.LAYER   # every visual layer but the characters'
const DECAL_H := 1.8                         # decal boxes reach 0.8 m below where the blood lies (steps, kerbs)
const HITS_PER_FRAME := 10                   # sprays started per frame (the rest of a big sweep puffs)
const SPLATS_PER_SEC := 40                   # new small splats per second at most

static var _inst: Gore
## The hero's blood: x body and clothes, y weapon (0..1), z seed, w fresh (1) .. dried (0).
static var hero := Vector4.ZERO
static var _lens: Array = []                 # drops for the lens, taken by the Hud: [uv, size, count]


## Settings.gore: 0 off, 1 blood, 2 full.
static func level() -> int:
	return clampi(int(Settings.gore), 0, 2)


## The two fighters of a pair trade places (Duo): each keeps the blood they have on them.
static func trade(from: Player, to: Player) -> void:
	from.set_meta(&"gore_blood", hero)
	hero = to.get_meta(&"gore_blood", Vector4(0, 0, randf(), 0))
	if _inst != null and is_instance_valid(_inst):
		_inst._hero_sent = Vector4(-1, -1, -1, -1)


## The "who bleeds" rule.
static func bleeds(u: Node) -> bool:
	if u == null or not is_instance_valid(u) or not u is Unit:
		return false
	if u is TrainingDummy:
		return false   # straw
	if u is Enemy:
		return (u as Enemy).kind != Enemy.Kind.DOG
	if u is Player:
		return true
	if u is Ally:
		var m := String((u as Unit).model_name)
		return not (m.begins_with("worker") or m.begins_with("civilian") or m.begins_with("prisoner"))
	return false


## Called by Unit.take_hit for every blow that dealt damage (the killing one too).
static func on_hit(u: Unit, h: Dictionary, dir: Vector3) -> void:
	if level() == 0 or not bleeds(u):
		return
	var w := weapon_of(h)
	if w != "":
		_mgr()._queue_hit(u, h, dir, w)


## Called by Unit._die (after on_hit for the killing blow).
static func on_death(u: Unit, h: Dictionary, dir: Vector3) -> void:
	if level() == 0 or not bleeds(u):
		return
	var w := weapon_of(h)
	_mgr()._death(u, h, dir, w)


## A burst of blood and mist at `pos` thrown along `dir` (ZERO: all round). size 1 = a heavy blow.
static func burst(pos: Vector3, dir: Vector3, size: float) -> void:
	if level() == 0 or not pos.is_finite():
		return
	_mgr()._burst(pos, dir, maxf(size, 0.1))


## A pumping jet from a wound that follows `at` (a stump on a body, a flying piece) for `secs` seconds.
## dir: world direction now; the jet keeps it relative to `at` as that moves and turns.
static func spurt(at: Node3D, dir: Vector3, secs: float, strength: float) -> void:
	if level() == 0 or at == null or not is_instance_valid(at) or not at.is_inside_tree():
		return
	_mgr()._spurt(at, dir, secs, strength)


## A splatter on the ground below `pos`, `size` metres across.
static func splat(pos: Vector3, size: float) -> void:
	if level() == 0 or not pos.is_finite():
		return
	_mgr()._splat_at(pos, size, "")


## A pool spreading on the ground below `pos` to `radius` metres over `grow_secs` seconds.
static func pool(pos: Vector3, radius: float, grow_secs: float) -> void:
	if level() == 0 or not pos.is_finite():
		return
	_mgr()._pool_at(pos, radius, grow_secs)


## Blood on a character (or any node with character meshes): amount 0..1 adds to its spatter.
static func stain(u: Node, amount: float) -> void:
	if level() == 0 or u == null or not is_instance_valid(u):
		return
	_mgr()._stain(u, amount, 0.0)


## The hero wipes off the worst of it: no more than `most` is left on them (their face is shown in close-up now).
static func wipe(most: float) -> void:
	if level() > 0:
		_mgr().hero.x = minf(_mgr().hero.x, most)


## Which weapon a blow was struck with, for its blood: "blade", "blunt", "bullet", "blast" or "" (no blood:
## flames, gas, a fire hose, a drowning).
static func weapon_of(h: Dictionary) -> String:
	var kind := String(h.get("kind", "light"))
	if kind == "burn" or kind == "gas" or h.get("water", false):
		return ""
	var raw = h.get("dir", Vector3.ZERO)
	if raw is Vector3 and absf((raw as Vector3).y) > 0.99:
		return ""   # straight down: no blow at all (the river)
	if kind == "bullet":
		return "bullet"
	var src = _from(h)
	if not h.has("unblockable"):   # not a melee blow (Combat.melee): explosions, falling towers, rams, stones
		return "blast" if kind == "blast" else "blunt"
	if src is Player:
		var f: Dictionary = SoundEvents.FIGHTERS.get((src as Player).char_id, {})
		return "blunt" if String(f.get("hit", "")) == "hit_blunt" else "blade"
	if src is Enemy:
		var hit = SoundEvents.WEAPONS.get((src as Enemy).weapon, {}).get("hit", "hit_blunt")
		if hit is Array:
			hit = (hit as Array).pick_random()   # a rifle: the butt or the bayonet
		return "blade" if String(hit) in ["hit_blade", "hit_bite"] else "blunt"
	return "blade" if randf() < 0.5 else "blunt"   # rebels: bayonets and clubs


## Whoever struck a blow, or nobody if they have left the battle since.
static func _from(h: Dictionary):
	var src = h.get("source")
	return src if is_instance_valid(src) else null


## How hard a blow was, for its blood: 0 light, 1 heavy, 2 a finisher or a Fury blow.
static func weight_of(h: Dictionary) -> int:
	var kind := String(h.get("kind", "light"))
	var src = _from(h)
	if src is Player and (src as Player).state == Unit.State.ATTACK:
		var p := src as Player
		if p.attack_name == "musou":
			return 2
		var hits: Array = p.atk.get(p.attack_name, {}).get("hits", [])
		if not hits.is_empty():
			var hd: Dictionary = hits[clampi(p._hit_i - 1, 0, hits.size() - 1)]
			if hd.get("stop", false) or String(hd.get("fx", "")) in ["wave", "fury_wave", "quake", "fury"]:
				return 2
		if p.attack_name.begins_with("charge") and kind != "light":
			return 2
	if kind == "blast":
		return 2
	return 0 if kind == "light" or kind == "bullet" else 1


## Drops for the lens the Hud has not drawn yet (taken: the list is emptied).
static func take_lens() -> Array:
	var out := _lens
	_lens = []
	return out


## Makes the stock of sprays while the stage is being built, not at the first drop.
static func warm() -> void:
	if level() > 0:
		_mgr()


static func _mgr() -> Gore:
	if _inst == null or not is_instance_valid(_inst):
		_inst = Gore.new()
		_inst.name = "Gore"
		Fx.add_child(_inst)
	return _inst


# --- the manager ------------------------------------------------------------------------------------

## A decal on the ground and how it ages.
class Mark:
	var d: Decal
	var age := 0.0
	var life := 100.0
	var alpha := 1.0
	var size := Vector2.ONE       # final size (x, z)
	var grow := 0.0               # seconds to spread to full size (0 = at once)


var _sets := {}                   # pool name -> {"sets": [[CPUParticles3D ...] ...], "i": next}
var _marks := {"splat": [], "pool": []}
var _mark_i := {"splat": 0, "pool": 0}
var _tex := {}                    # shape -> [albedo, normal, orm]
var _hits: Array = []             # blows waiting for their spray this frame
var _due: Array = []              # droplets in flight: [landing time, position, size]
var _waiting: Array = []          # bodies whose pool starts once they lie still: [unit, since, radius]
var _jets: Array = []             # pumping jets: {p, at, dir, t, secs, k, splat}
var _now := 0.0
var _battle_id := 0
var _tint_t := 0.0
var _fade_t := 0.0
var _hero_t := 0.0
var _hero_sent := Vector4(-1, -1, -1, -1)
var _trail := 0.0                 # how red the hero's weapon trail is (0..1)
var _splat_budget := 0.0
var _rain := 0.0
var _drop_mat: ShaderMaterial
var _off := false


func _ready() -> void:
	_battle_id = Game.battle.get_instance_id() if Game.battle else 0
	_drop_mat = FxAssets.mat("blood_drop") as ShaderMaterial
	for shape in ["splat_1", "splat_2", "splat_3", "spray_1", "spray_2", "pool_1", "pool_2"]:
		_tex[shape] = [load("res://assets/textures/blood_%s.png" % shape),
			load("res://assets/textures/blood_%s_n.png" % shape), load("res://assets/textures/blood_%s_orm.png" % shape)]
	_pool("small", 16, _make_set.bind(22, 20, 4))
	_pool("big", 6, _make_set.bind(48, 40, 9))
	_pool("puff", 12, _make_set.bind(0, 6, 2))
	for i in 6:
		_jets.append({"p": _make_jet(), "at": null, "t": 0.0, "secs": 0.0})
	_update_tint()


func _process(delta: float) -> void:
	var bid := Game.battle.get_instance_id() if Game.battle and is_instance_valid(Game.battle) else 0
	if bid != _battle_id:
		_battle_id = bid
		_clear()
	if level() == 0:   # switched off in the middle of a battle: nothing of it may stay in view
		if not _off:
			_off = true
			_clear()
			_clean_units()
		return
	_off = false
	_now += delta
	_splat_budget = minf(_splat_budget + delta * SPLATS_PER_SEC, SPLATS_PER_SEC * 0.5)
	var n := 0
	for hit in _hits:
		if not is_instance_valid(hit[0]):
			continue   # gone in the very step it was hit (a rider thrown from the saddle)
		_hit(hit[0], hit[1], hit[2], hit[3], n >= HITS_PER_FRAME)
		n += 1
	_hits.clear()
	_land(delta)
	_settle()
	_update_jets(delta)
	_fade_t -= delta
	if _fade_t <= 0.0:
		_fade_t = 0.25
		_rain = _rain_amount()
		_age_marks(0.25)
	_grow_pools()
	_update_hero(delta)
	_tint_t -= delta
	if _tint_t <= 0.0:
		_tint_t = 0.5
		_update_tint()


func _clear() -> void:
	for k in _marks:
		for m in _marks[k]:
			if is_instance_valid((m as Mark).d):
				(m as Mark).d.queue_free()
		_marks[k] = []
		_mark_i[k] = 0
	_hits.clear()
	_due.clear()
	_waiting.clear()
	for j in _jets:
		j.at = null
		(j.p as CPUParticles3D).emitting = false
	for s in _sets.values():
		for set in s.sets:
			for p in set:
				if p != null:   # the "puff" sets have no drop emitter
					(p as CPUParticles3D).emitting = false
	hero = Vector4(0, 0, randf(), 0)
	_hero_sent = Vector4(-1, -1, -1, -1)
	_trail = 0.0
	_lens.clear()


## Takes the blood off every character (the setting was switched off).
func _clean_units() -> void:
	for u in Game.units:
		if is_instance_valid(u) and (u.has_meta(&"gore_wounds") or u.has_meta(&"gore_blood")):
			u.remove_meta(&"gore_wounds")
			u.remove_meta(&"gore_blood")
			CharShading.set_wounds(u.meshes, [])
			CharShading.set_blood(u.meshes, Vector4.ZERO)
	var pl := Game.player as Player
	if is_instance_valid(pl):
		pl.remove_meta(&"gore_wounds")
		CharShading.set_wounds(pl.meshes, [])
		CharShading.set_blood(pl.meshes, Vector4.ZERO)
		for tr in [pl.trail, pl.trail_l]:
			if tr:
				(tr as WeaponTrail).blood = 0.0


func _cam() -> Camera3D:
	return get_viewport().get_camera_3d()


func _cam_dist(p: Vector3) -> float:
	var c := _cam()
	return c.global_position.distance_to(p) if c else 0.0


static func _rain_amount() -> float:
	var b = Game.battle
	if b == null or not is_instance_valid(b):
		return 0.0
	var w = b.get("weather")
	if w == null or not is_instance_valid(w) or not w.raining:
		return 0.0
	return clampf(float(w.amount), 0.0, 1.0)


## Height of the ground (the Ministry's steps rise in front of it).
static func _ground_y(p: Vector3) -> float:
	if Game.level == null:
		return 0.0
	return Water.surface(p)


func _update_tint() -> void:
	var t := Effects._night_tint()
	_drop_mat.set_shader_parameter("tint", Vector3(t.r, t.g, t.b))
	var pl := Game.player as Player
	if is_instance_valid(pl):
		for tr in [pl.trail, pl.trail_l]:
			if tr:
				(tr as WeaponTrail).set_tint(t)


# --- particles ----------------------------------------------------------------------------------------

func _pool(pool_name: String, n: int, maker: Callable) -> void:
	var sets := []
	for i in n:
		sets.append(maker.call())
	_sets[pool_name] = {"sets": sets, "i": 0}


func _next(pool_name: String) -> Array:
	var pool: Dictionary = _sets[pool_name]
	var i: int = pool.i
	pool.i = (i + 1) % (pool.sets as Array).size()
	return pool.sets[i]


func _scaled(n: int) -> int:
	return n if n <= 2 else maxi(2, roundi(n * QUALITY[clampi(Settings.quality, 0, 2)]))


func _ps(mesh: Mesh, amount: int, life: float) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.emitting = false
	p.one_shot = true
	p.explosiveness = 1.0
	p.amount = _scaled(amount)
	p.lifetime = life
	p.mesh = mesh
	p.local_coords = false
	p.visibility_aabb = AABB(Vector3(-6, -4, -6), Vector3(12, 9, 12))
	add_child(p)
	return p


## One spray: [drops in flight (streaks), fine droplets, mist]. A count of 0 leaves the layer out (null).
func _make_set(drops: int, specks: int, mist: int) -> Array:
	var d: CPUParticles3D = null
	if drops > 0:
		d = _ps(FxAssets.quad("blood_drop", 0.032, 0.15), drops, 0.9)
		d.particle_flag_align_y = true
		d.gravity = Vector3(0, -DROP_G, 0)
		d.lifetime_randomness = 0.3
		d.scale_amount_min = 0.5
		d.scale_amount_max = 1.4
		d.color_ramp = FxAssets.grad([0.0, 0.85, 1.0], [Color.WHITE, Color.WHITE, Color(1, 1, 1, 0)])
		d.color_initial_ramp = FxAssets.grad([0.0, 1.0], [Color(0.75, 0.75, 0.75), Color(1.15, 1.15, 1.15)])
	var s := _ps(FxAssets.quad("blood_blob", 0.035), specks, 0.8)
	s.gravity = Vector3(0, -DROP_G, 0)
	s.lifetime_randomness = 0.35
	s.scale_amount_min = 0.35
	s.scale_amount_max = 1.3
	s.color_ramp = FxAssets.grad([0.0, 0.85, 1.0], [Color.WHITE, Color.WHITE, Color(1, 1, 1, 0)])
	var m := _ps(FxAssets.quad("blood_mist", 0.55), mist, 0.75)
	m.lifetime_randomness = 0.3
	m.damping_min = 3.0
	m.damping_max = 5.0
	m.gravity = Vector3(0, -0.6, 0)
	m.angle_max = 360.0
	m.angular_velocity_min = -50.0
	m.angular_velocity_max = 50.0
	m.anim_offset_max = 1.0
	m.scale_amount_curve = FxAssets.curve([Vector2(0, 0.35), Vector2(0.3, 0.85), Vector2(1, 1.35)])
	m.color_ramp = FxAssets.grad([0.0, 0.12, 0.45, 1.0], [Color(1, 1, 1, 0), Color(1, 1, 1, 0.36),
		Color(1, 1, 1, 0.18), Color(1, 1, 1, 0)])
	m.draw_order = CPUParticles3D.DRAW_ORDER_VIEW_DEPTH
	return [d, s, m]


static func _aim(p: CPUParticles3D, dir: Vector3, spread: float) -> void:
	if dir.length_squared() > 0.01:
		p.direction = dir.normalized()
		p.spread = spread
	else:
		p.direction = Vector3.UP
		p.spread = 180.0


static func _fire(p: CPUParticles3D, at: Vector3, color: Color) -> void:
	if p == null:
		return
	p.color = color
	p.global_position = at
	p.restart()


## A random direction within `spread` degrees of `dir` (as CPUParticles3D throws them).
static func _rand_dir(dir: Vector3, spread: float) -> Vector3:
	if dir.length_squared() < 0.01:
		return Vector3(randf_range(-1, 1), randf_range(-0.2, 1), randf_range(-1, 1)).normalized()
	dir = dir.normalized()
	var axis := dir.cross(Vector3.UP if absf(dir.y) < 0.95 else Vector3.RIGHT).normalized()
	return dir.rotated(axis, deg_to_rad(spread) * randf()).rotated(dir, randf() * TAU)


## Fires a spray and works out where some of its drops will land (a splat appears there as they come down).
## v: speed range of the drops; n: drops to follow to the ground; ss: their splats' size.
func _spray(set: Array, at: Vector3, dir: Vector3, spread: float, v: Vector2, k: float, n: int, ss: float,
		mist_k: float = 1.0) -> void:
	var col := P_DROP
	# fine drops up close; further off they are drawn bigger, or the spray would vanish at the game
	# camera's distance (a few pixels a drop)
	var z := clampf(_cam_dist(at) / 3.5, 1.0, 2.4)
	var d: CPUParticles3D = set[0]
	if d:
		_aim(d, dir, spread)
		d.initial_velocity_min = v.x
		d.initial_velocity_max = v.y
		d.scale_amount_min = 0.5 * k * z
		d.scale_amount_max = 1.4 * k * z
		_fire(d, at, col)
	var s: CPUParticles3D = set[1]
	_aim(s, dir, minf(spread * 1.7, 180.0))
	s.initial_velocity_min = v.x * 0.5
	s.initial_velocity_max = v.y * 0.85
	s.scale_amount_min = 0.35 * k * z
	s.scale_amount_max = 1.3 * k * z
	_fire(s, at, col)
	var m: CPUParticles3D = set[2]
	if mist_k > 0.0:
		_aim(m, dir, minf(spread * 1.5, 180.0))
		m.initial_velocity_min = 0.6 * mist_k
		m.initial_velocity_max = 2.4 * mist_k
		m.scale_amount_min = 0.7 * k * mist_k * sqrt(z)
		m.scale_amount_max = 1.3 * k * mist_k * sqrt(z)
		_fire(m, at, P_MIST)
	for i in n:
		var vel := _rand_dir(dir, spread) * randf_range(v.x, v.y)
		_drop(at, vel, ss * randf_range(0.6, 1.3))


## A drop thrown from `at` with `vel`: where and when it lands (ballistic, as the particles fly).
func _drop(at: Vector3, vel: Vector3, size: float) -> void:
	var gy := _ground_y(at)
	var t := _flight(at.y - gy, vel.y)
	var land := at + Vector3(vel.x, 0.0, vel.z) * t
	gy = _ground_y(land)
	t = _flight(at.y - gy, vel.y)
	land = at + Vector3(vel.x, 0.0, vel.z) * t
	land.y = gy
	_due.append([_now + t, land, size])


static func _flight(h: float, vy: float) -> float:
	return (vy + sqrt(maxf(vy * vy + 2.0 * DROP_G * maxf(h, 0.0), 0.0))) / DROP_G


func _land(_delta: float) -> void:
	if _due.is_empty():
		return
	var keep: Array = []
	for d in _due:
		if _now < float(d[0]):
			keep.append(d)
		elif _splat_budget >= 1.0:
			_splat_budget -= 1.0
			_splat_at(d[1], float(d[2]), "")
	_due = keep


# --- blows -------------------------------------------------------------------------------------------

func _queue_hit(u: Unit, h: Dictionary, dir: Vector3, w: String) -> void:
	# the weapon and wounds are noted now; the spray is started once per frame (a sweep through a crowd
	# starts at most HITS_PER_FRAME sprays, the rest puff)
	_hits.append([u, h, dir, w])
	var at := _hit_point(u, dir)
	if _cam_dist(at) <= NEAR and not u.crowd:
		_wound(u, at, h, w)


## Where a blow lands on `u`: chest high, on the side it came from.
static func _hit_point(u: Unit, dir: Vector3) -> Vector3:
	var hgt := 1.45 if u is Boss else 1.1
	return u.global_position + Vector3(0, hgt, 0) - dir * u.radius * 0.55


func _hit(u: Unit, h: Dictionary, dir: Vector3, w: String, cheap: bool) -> void:
	var at := _hit_point(u, dir)
	var dist := _cam_dist(at)
	if dist > PUFF_FAR:
		return
	if dist > NEAR or u.crowd or cheap:
		_puff(at, dir)
		return
	var heavy := weight_of(h)
	var src = _from(h)
	var raw: Vector3 = h.get("dir", dir)
	var bdir := raw.normalized() if raw.length() > 0.01 else dir
	var k := [1.0, 1.35, 1.8][heavy] as float
	match w:
		"blade":
			var cut := _cut_dir(src, dir)
			_spray(_next("big" if heavy == 2 else "small"), at, cut, 22.0 + 8.0 * heavy,
					Vector2(3.0, 7.5) * sqrt(k), k, 2 + heavy * 3, 0.22 * k, 0.6)
			if heavy > 0 or randf() < 0.45:
				_spray_mark(u.global_position, Vector3(cut.x, 0, cut.z), 0.9 * k)
		"blunt":
			var out := (dir + Vector3.UP * 0.35).normalized()
			_spray(_next("big" if heavy == 2 else "small"), at, out, 62.0 + 10.0 * heavy,
					Vector2(1.8, 6.0) * sqrt(k), k * 0.85, 2 + heavy * 3, 0.2 * k, 1.5 + 0.3 * heavy)
			if heavy > 0:
				_splat_at(u.global_position + dir * 0.5, 0.7 * k, "")
		"bullet":
			# a small puff where it went in, a spray out of the far side along the shot
			var s: Array = _next("puff")
			(s[1] as CPUParticles3D).initial_velocity_min = 0.6
			(s[1] as CPUParticles3D).initial_velocity_max = 2.0
			_aim(s[1], -bdir, 50.0)
			_fire(s[1], at - bdir * 0.15, P_DROP)
			_aim(s[2], -bdir, 40.0)
			(s[2] as CPUParticles3D).initial_velocity_min = 0.3
			(s[2] as CPUParticles3D).initial_velocity_max = 0.8
			(s[2] as CPUParticles3D).scale_amount_min = 0.35
			(s[2] as CPUParticles3D).scale_amount_max = 0.55
			_fire(s[2], at - bdir * 0.15, P_MIST)
			var exitp := u.global_position + Vector3(0, 1.1, 0) + bdir * u.radius * 0.6
			_spray(_next("small"), exitp, (bdir + Vector3.UP * 0.1).normalized(), 14.0, Vector2(5.0, 10.0),
					0.8, 2, 0.18, 0.5)
		"blast":
			_spray(_next("big"), at, (dir + Vector3.UP * 0.6).normalized(), 80.0, Vector2(3.0, 8.0), 1.4, 6,
					0.3, 1.6)
	_hit_sound(at, w, heavy)
	# blood on the weapon that drew it
	if src is Unit and is_instance_valid(src) and src != u and (w == "blade" or w == "blunt"):
		if src == Game.player:
			hero.y = minf(1.0, hero.y + 0.012 * k)
			hero.w = 1.0
		elif _cam_dist((src as Unit).global_position) <= NEAR:
			_stain(src, 0.0, 0.05 * k)


## Which way a blade's spray flies: along the cut (the hero's blade tip), away from the blow, a little up.
func _cut_dir(src, dir: Vector3) -> Vector3:
	var m := Vector3.ZERO
	if src is Player and is_instance_valid(src):
		for t in [(src as Player).trail, (src as Player).trail_l]:
			if t and m == Vector3.ZERO:
				m = (t as WeaponTrail).tip_motion()
	if m == Vector3.ZERO:
		m = dir.cross(Vector3.UP).normalized() * (1.0 if randf() < 0.5 else -1.0)
	return (m * 0.9 + dir * 0.55 + Vector3.UP * 0.22).normalized()


## A small puff (far away, or one blow too many in this frame).
func _puff(at: Vector3, dir: Vector3) -> void:
	var s: Array = _next("puff")
	_aim(s[1], dir + Vector3.UP * 0.3, 60.0)
	(s[1] as CPUParticles3D).initial_velocity_min = 1.5
	(s[1] as CPUParticles3D).initial_velocity_max = 4.0
	_fire(s[1], at, P_DROP)
	_aim(s[2], dir, 50.0)
	(s[2] as CPUParticles3D).initial_velocity_min = 0.5
	(s[2] as CPUParticles3D).initial_velocity_max = 1.5
	(s[2] as CPUParticles3D).scale_amount_min = 0.6
	(s[2] as CPUParticles3D).scale_amount_max = 1.0
	_fire(s[2], at, P_MIST)


func _hit_sound(at: Vector3, w: String, heavy: int) -> void:
	var ev := "flesh_hit"
	var vol := 0.0
	match w:
		"blade":
			ev = "flesh_heavy" if heavy > 0 else "flesh_hit"
		"blunt":
			ev = "flesh_crunch" if heavy > 0 else "flesh_hit"
		"bullet":
			vol = -4.0
		"blast":
			ev = "flesh_heavy"
			vol = -3.0
	Sfx.event(ev, at, vol)
	if heavy == 2:
		Sfx.event("blood_splat", at - Vector3(0, 0.8, 0), 0.0)


func _death(u: Unit, h: Dictionary, dir: Vector3, w: String) -> void:
	var at := _hit_point(u, dir)
	var dist := _cam_dist(at)
	if dist > NEAR or u.crowd or w == "":
		return
	var heavy := weight_of(h)
	var src = _from(h)
	# a pool spreads from under the body once it lies still
	var r := randf_range(0.7, 1.0) * (1.5 if u is Boss else 1.0) * (1.15 if heavy == 2 else 1.0)
	_waiting.append([u, _now, r])
	if heavy == 2 or w == "blast":
		_burst(at, (dir + Vector3.UP * 0.4).normalized(), 1.0)
	if src == Game.player:
		# (whoever is shot from far away splashes nobody)
		var near := 1.0 - smoothstep(3.0, 7.0, u.global_position.distance_to((src as Unit).global_position))
		hero.x = minf(1.0, hero.x + 0.03 * near)
		hero.y = minf(1.0, hero.y + 0.06 * near)
		hero.w = maxf(hero.w, near)
		_trail = minf(1.0, _trail + 0.16)
	# blood on the lens: a heavy kill right in front of the camera
	var c := _cam()
	if c and heavy > 0 and dist < 6.5 and w != "bullet":
		var to := (at - c.global_position).normalized()
		if to.dot(-c.global_basis.z) > 0.55 and not c.is_position_behind(at):
			var vs := get_viewport().get_visible_rect().size
			var uv := c.unproject_position(at) / vs
			_lens.append([uv, clampf(1.7 - dist * 0.2, 0.5, 1.3), 3 + heavy + randi() % 3])


func _burst(pos: Vector3, dir: Vector3, size: float) -> void:
	var dist := _cam_dist(pos)
	if dist > PUFF_FAR:
		return
	if dist > NEAR:
		_puff(pos, dir)
		return
	var k := clampf(size, 0.3, 2.5)
	_spray(_next("big" if k >= 0.8 else "small"), pos, dir, 70.0 if dir != Vector3.ZERO else 180.0,
			Vector2(2.5, 8.0) * sqrt(k), 1.2 * sqrt(k), int(4 + 4 * k), 0.28 * k, 1.4)
	_splat_at(pos, 0.8 * k, "")
	if k >= 0.8:
		Sfx.event("blood_splat", pos - Vector3(0, 0.6, 0), 0.0)
	var c := _cam()
	if c and k >= 1.0 and dist < 3.5 and not c.is_position_behind(pos):
		var vs := get_viewport().get_visible_rect().size
		_lens.append([c.unproject_position(pos) / vs, 1.0, 3 + randi() % 3])


# --- ground -------------------------------------------------------------------------------------------

func _cap(kind: String) -> int:
	var n := SPLATS if kind == "splat" else POOLS
	return n / 2 if Settings.quality == 0 else n


## A decal of the ring `kind` ("splat" or "pool"): a new one while under the cap, else the oldest reused.
func _mark(kind: String, pos: Vector3, size: Vector2, yaw: float, shape: String, life: float, alpha: float,
		grow: float) -> Mark:
	if _cam_dist(pos) > NEAR or pos.y < -0.8:   # too far off, or it fell into the water
		return null
	var list: Array = _marks[kind]
	var cap := _cap(kind)
	while list.size() > cap:   # the quality went down
		var old: Mark = list.pop_back()
		if is_instance_valid(old.d):
			old.d.queue_free()
	var m: Mark
	if list.size() < cap:
		m = Mark.new()
		m.d = Decal.new()
		m.d.cull_mask = DECAL_MASK
		m.d.normal_fade = 0.35
		m.d.upper_fade = 0.25
		m.d.lower_fade = 0.4
		m.d.distance_fade_enabled = true
		m.d.distance_fade_begin = NEAR - 4.0
		m.d.distance_fade_length = 10.0
		add_child(m.d)
		list.append(m)
	else:
		var i: int = _mark_i[kind] % list.size()
		_mark_i[kind] = (i + 1) % list.size()
		m = list[i]
	var t: Array = _tex[shape]
	m.d.texture_albedo = t[0]
	m.d.texture_normal = t[1]
	m.d.texture_orm = t[2]
	m.age = 0.0
	m.life = life
	m.alpha = alpha
	m.size = size
	m.grow = grow
	var s0 := size * (0.25 if grow > 0.0 else 1.0)
	m.d.size = Vector3(s0.x, DECAL_H, s0.y)
	m.d.modulate = Color(1, 1, 1, alpha)
	m.d.global_position = Vector3(pos.x, pos.y + 0.1, pos.z)
	m.d.rotation = Vector3(0, yaw, 0)
	m.d.visible = true
	return m


func _splat_at(pos: Vector3, size: float, shape: String) -> void:
	if pos.y < -0.8:
		return   # in the river
	var gy := _ground_y(pos)
	if shape == "":
		shape = "splat_%d" % (1 + randi() % 3)
	var s := clampf(size, 0.08, 3.0)
	var asp := randf_range(0.8, 1.2)
	_mark("splat", Vector3(pos.x, gy, pos.z), Vector2(s * asp, s / asp), randf() * TAU, shape,
			SPLAT_LIFE * randf_range(0.8, 1.2), randf_range(0.85, 1.0), 0.0)


## A spray flung over the ground along `flat` from the feet of the one struck.
func _spray_mark(feet: Vector3, flat: Vector3, size: float) -> void:
	if flat.length_squared() < 0.01:
		return
	flat = flat.normalized()
	var length := clampf(size * randf_range(1.3, 1.9), 0.6, 3.5)
	var c := feet + flat * (length * 0.5 + 0.1)
	_mark("splat", Vector3(c.x, _ground_y(c), c.z), Vector2(length, length * randf_range(0.45, 0.6)),
			atan2(-flat.z, flat.x), "spray_%d" % (1 + randi() % 2), SPLAT_LIFE * randf_range(0.8, 1.2),
			randf_range(0.85, 1.0), 0.0)


## rest_y: the height the body lies at, when that is not the ground (sandbags, a car roof, a platform).
func _pool_at(pos: Vector3, radius: float, grow_secs: float, rest_y := -INF) -> void:
	if pos.y < -0.8:
		return   # in the river
	var gy := _ground_y(pos)
	if rest_y > gy + 0.1:
		gy = rest_y
	var r := clampf(radius, 0.2, 4.0) * 2.0
	var asp := randf_range(0.85, 1.15)
	_mark("pool", Vector3(pos.x, gy, pos.z), Vector2(r * asp, r / asp), randf() * TAU,
			"pool_%d" % (1 + randi() % 2), POOL_LIFE * randf_range(0.85, 1.15), 1.0, maxf(grow_secs, 0.0))


## Bodies waiting for their pool: it starts under the chest once the body lies still.
func _settle() -> void:
	if _waiting.is_empty():
		return
	var keep: Array = []
	for w in _waiting:
		if not is_instance_valid(w[0]):
			continue
		var u: Unit = w[0]
		var since := _now - float(w[1])
		if u.sinking and u.position.y < u.ground_y - 0.3:
			continue   # gone under (the river)
		var still := (u.position.y <= u.ground_y + 0.06 or u.is_on_floor()) and absf(u.vy) < 0.1 \
				and u.knock.length() < 0.6
		if since < 0.5 or (not still and since < 4.0):
			keep.append(w)
			continue
		var p := _chest(u)
		_pool_at(Vector3(p.x, u.global_position.y, p.z), float(w[2]), randf_range(5.0, 9.0), u.global_position.y)
	_waiting = keep


## Where a body's chest is (its skeleton's chest bone), else a little behind its feet.
static func _chest(u: Unit) -> Vector3:
	if u.skeleton != null and is_instance_valid(u.skeleton):
		var b := u.skeleton.find_bone("chest")
		if b >= 0:
			return u.skeleton.global_transform * u.skeleton.get_bone_global_pose(b).origin
	return u.global_position - u.forward() * 0.6


func _age_marks(dt: float) -> void:
	var wash := 1.0 + 2.0 * _rain
	for kind in _marks:
		for m in _marks[kind]:
			var mk := m as Mark
			if not mk.d.visible:
				continue
			mk.age += dt * wash
			var k := mk.age / mk.life
			if k >= 1.0:
				mk.d.visible = false
				continue
			# fresh blood is a deeper red; it darkens as it dries, then fades away
			var dry := clampf(mk.age / 60.0, 0.0, 1.0)
			var v := lerpf(1.0, 0.72, dry)
			mk.d.modulate = Color(v, v, v, mk.alpha * (1.0 - smoothstep(0.65, 1.0, k)))


func _grow_pools() -> void:
	for m in _marks.pool:
		var mk := m as Mark
		if mk.grow <= 0.0 or not mk.d.visible:
			continue
		var k := clampf(mk.age / mk.grow, 0.0, 1.0)
		if mk.age < mk.grow + 0.5:
			var s := mk.size * lerpf(0.25, 1.0, 1.0 - (1.0 - k) * (1.0 - k))
			mk.d.size = Vector3(s.x, DECAL_H, s.y)
		else:
			mk.grow = 0.0
			mk.d.size = Vector3(mk.size.x, DECAL_H, mk.size.y)


# --- pumping jets ---------------------------------------------------------------------------------------

func _make_jet() -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.emitting = false
	p.amount = _scaled(48)
	p.lifetime = 0.8
	p.mesh = FxAssets.quad("blood_drop", 0.022, 0.15)
	p.particle_flag_align_y = true
	p.local_coords = false
	p.spread = 9.0
	p.gravity = Vector3(0, -DROP_G, 0)
	p.lifetime_randomness = 0.3
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.3
	p.color = P_DROP
	p.color_ramp = FxAssets.grad([0.0, 0.85, 1.0], [Color.WHITE, Color.WHITE, Color(1, 1, 1, 0)])
	p.visibility_aabb = AABB(Vector3(-5, -4, -5), Vector3(10, 8, 10))
	add_child(p)
	return p


func _spurt(at: Node3D, dir: Vector3, secs: float, strength: float) -> void:
	if _cam_dist(at.global_position) > NEAR or secs <= 0.0:
		return
	var best: Dictionary = _jets[0]
	for j in _jets:   # a free jet, else the one closest to its end
		if j.at == null or not is_instance_valid(j.at):
			best = j
			break
		if float(j.secs) - float(j.t) < float(best.secs) - float(best.t):
			best = j
	var d := dir.normalized() if dir.length_squared() > 1e-4 else Vector3.UP
	best.at = at
	best.dir = at.global_basis.orthonormalized().inverse() * d
	best.t = 0.0
	best.secs = secs
	best.k = clampf(strength, 0.1, 3.0)
	best.splat = 0.0
	var p: CPUParticles3D = best.p
	p.global_position = at.global_position
	p.emitting = true
	Sfx.event("blood_spurt", at.global_position, 0.0)


func _update_jets(delta: float) -> void:
	for j in _jets:
		if j.at == null:
			continue
		var p: CPUParticles3D = j.p
		var at: Node3D = j.at if is_instance_valid(j.at) else null
		j.t = float(j.t) + delta
		if at == null or not at.is_inside_tree() or float(j.t) >= float(j.secs):
			p.emitting = false
			j.at = null
			continue
		var dir: Vector3 = (at.global_basis.orthonormalized() * (j.dir as Vector3)).normalized()
		var t := float(j.t)
		# the heart pumps: strong beats that weaken as the jet runs out
		var beat := pow(maxf(0.0, sin(t * TAU * 1.4)), 2.0)
		var left := 1.0 - t / float(j.secs)
		var v := (1.2 + 3.8 * beat) * float(j.k) * (0.35 + 0.65 * left)
		p.global_position = at.global_position
		p.direction = dir
		p.initial_velocity_min = v * 0.75
		p.initial_velocity_max = v
		j.splat = float(j.splat) - delta
		if float(j.splat) <= 0.0:
			j.splat = 0.22
			_drop(at.global_position, dir * v, 0.12 + 0.12 * float(j.k) * left)
		if beat > 0.95 and _cam_dist(at.global_position) < 14.0:
			Sfx.event("blood_spurt", at.global_position, -4.0)


# --- characters --------------------------------------------------------------------------------------

## A wound on `u` where the blow landed (in its rest-pose space: CharShading's wound uniforms).
func _wound(u: Unit, at: Vector3, h: Dictionary, w: String) -> void:
	if u.meshes.is_empty() or not is_instance_valid(u.meshes[0]):
		return
	var mi: MeshInstance3D = u.meshes[0]
	var heavy := weight_of(h)
	# somewhere on the trunk and arms on the struck side (the exact point of a sweep is not known)
	var p := at + Vector3(randf_range(-0.12, 0.12), randf_range(-0.3, 0.35), randf_range(-0.12, 0.12))
	var lp := mi.global_transform.affine_inverse() * p
	var size := (0.1 if w != "bullet" else 0.06) * (1.0 + 0.3 * heavy) * randf_range(0.85, 1.15)
	var ang := randi() % 16 if w == "blade" else 4 + randi() % 8   # a gash runs any way; a bruise-split more upright
	var wv := Vector4(lp.x, lp.y, lp.z, float(ang) + clampf(size, 0.03, 0.29))
	var list: Array = u.get_meta(&"gore_wounds", [])
	var i: int = u.get_meta(&"gore_wound_i", 0)
	if list.size() < 3:
		list.append(wv)
	else:
		list[i % 3] = wv
	u.set_meta(&"gore_wounds", list)
	u.set_meta(&"gore_wound_i", (i + 1) % 3)
	CharShading.set_wounds(u.meshes, list)
	if u != Game.player:
		_stain(u, 0.06 * (1.0 + heavy), 0.0)


## Adds blood to a character's spatter (body) and weapon.
func _stain(u: Node, body: float, weapon: float) -> void:
	if u == Game.player:
		hero.x = minf(1.0, hero.x + body)
		hero.y = minf(1.0, hero.y + weapon)
		hero.w = 1.0
		return
	var b: Vector4 = u.get_meta(&"gore_blood", Vector4(0, 0, randf(), 1))
	b.x = minf(1.0, b.x + body)
	b.y = minf(1.0, b.y + weapon)
	b.w = 1.0
	u.set_meta(&"gore_blood", b)
	var meshes: Array = u.get("meshes") if u.get("meshes") is Array else u.find_children("*", "MeshInstance3D", true, false)
	if u is MeshInstance3D:
		meshes = [u]
	CharShading.set_blood(meshes, b)


## The hero: rain washes the blood off slowly, fresh blood dries; the trail fades back.
func _update_hero(delta: float) -> void:
	var pl := Game.player as Player
	if not is_instance_valid(pl):
		return
	hero.x = maxf(0.0, hero.x - delta * _rain * 0.004)
	hero.y = maxf(0.0, hero.y - delta * _rain * 0.007)
	hero.w = maxf(0.0, hero.w - delta / (90.0 if _rain > 0.3 else 30.0))
	_trail = maxf(0.0, _trail - delta * (1.0 + 2.0 * _rain) / 30.0)
	_hero_t -= delta
	if _hero_t > 0.0:
		return
	_hero_t = 0.2
	if hero.z == 0.0:
		hero.z = randf()
	if (hero - _hero_sent).length() > 0.004:
		_hero_sent = hero
		CharShading.set_blood(pl.meshes, hero)
	for tr in [pl.trail, pl.trail_l]:
		if tr and absf((tr as WeaponTrail).blood - _trail) > 0.01:
			(tr as WeaponTrail).blood = _trail
	# the hero's own wounds close as health comes back
	if pl.regenerating and pl.has_meta(&"gore_wounds"):
		var list: Array = pl.get_meta(&"gore_wounds")
		var changed := false
		for i in list.size():
			var wv: Vector4 = list[i]
			if wv.w > 0.0:
				var size := fposmod(wv.w, 1.0) - 0.004
				wv.w = 0.0 if size < 0.03 else floorf(wv.w) + size
				list[i] = wv
				changed = true
		if changed:
			CharShading.set_wounds(pl.meshes, list)
