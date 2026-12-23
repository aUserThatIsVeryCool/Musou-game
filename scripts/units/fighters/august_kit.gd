extends FighterKit
## August Brand, "the Fire Chief".
## His hose is a real jet (WaterJet): it strikes whoever the water reaches, stops at walls, wets the street and puts out
## fire. Soaked soldiers cannot shoot for a while (Enemy.soak). The long axe splits shields (Enemy.split_shield). Burst
## Main and the Fury (Hydrant) open the pipes under the street.

# speed (m/s), how far (m), how thick, how torn, how steep (null: as the nozzle points), seconds until it strikes again
const HOSE := {
	"charge2": [24.0, 13.0, 1.3, 0.0, 0.02, INF],
	"charge3": [9.6, 11.5, 1.25, 0.42, null, INF],
	"charge6": [20.0, 5.0, 1.5, 0.0, null, INF],
	"charge7": [30.0, 15.0, 1.35, 0.0, null, 0.125],
}
const FIREPROOF := 0.3          # how much of a flame's damage gets through his coat
const SPRAY := 80.0             # Wet Powder: degrees of the circle that each of its six pulses covers
const STREET := Vector3(3.0, 2.05, 0.0)         # Burst Main: metres to the first fountain and from one to the next
const FOUNTAINS := 7            # Hydrant: how many round him ...
const RING := 4.7               # ... and how far off

var jet: WaterJet
var _hit := {}                  # the jet's blow
var _move := ""
var _dir := Vector3.FORWARD
var _open := 0                  # how far down the street the main has burst
var _ring: Array = []
var _said := -60.0


func ready() -> void:
	jet = WaterJet.create(p.get_parent(), _nozzle)
	jet.team = p.team
	jet.touch = _wet


## Where the water leaves the nozzle and which way.
func _nozzle() -> Array:
	var sk := p.skeleton
	var m := sk.find_bone("muzzle") if sk else -1
	if m < 0:
		return [p.global_position + Vector3(0, 1.2, 0) + p.forward() * 0.8, p.forward()]
	var at := (sk.global_transform * sk.get_bone_global_pose(m)).origin
	var dir := (at - (sk.global_transform * sk.get_bone_global_pose(sk.find_bone("weapon_L"))).origin).normalized()
	if _move == "charge7":          # Full Pressure goes where he looks, however he holds the nozzle
		return [at, (p.global_position + p.forward() * 11.0 + Vector3(0, 1.15, 0) - at).normalized()]
	var steep = HOSE.get(_move, HOSE.charge2)[4]
	if steep != null:
		dir = (Vector3(dir.x, 0.0, dir.z).normalized() + Vector3(0, float(steep), 0)).normalized()
	return [at, dir]


func tick(_delta: float) -> void:
	if jet != null and jet.on and p.state != Unit.State.ATTACK:
		_shut()


func begin(n: String) -> void:
	_move = n
	_dir = p.forward()
	_open = 0
	if HOSE.has(n) or n == "charge5":
		p._set_trail(false)
	if n == "charge7" or n == "charge5":        # down the fullest row
		p.face_now(best_row(14.0, 0.9))
		_dir = p.forward()


func ended(_n: String) -> void:
	_shut()


func died() -> void:
	_shut()


func _turn_on(hit: Dictionary) -> void:
	var h: Array = HOSE[_move]
	jet.speed = h[0]
	jet.reach = h[1]
	jet.thick = h[2]
	jet.tear = h[3]
	jet.again = h[5]
	_hit = hit
	jet.on = true
	Game.rumble(0.35, 0.2, 0.5)


func _shut() -> void:
	if jet != null and is_instance_valid(jet):
		jet.on = false


## Flames do him little harm.
func hurt(h: Dictionary) -> bool:
	if String(h.get("kind", "")) == "burn":
		h["damage"] = float(h.get("damage", 0.0)) * FIREPROOF
	return true


func control(n: String, t: float, delta: float) -> bool:
	match n:
		"atk6":
			# after the boot he goes after them with the axe
			p.extra_vel = p.forward() * (7.5 if t < 0.24 else (6.0 if t > 0.4 and t < 0.66 else 0.0))
			return true
		"charge2":
			if t > 1.17:
				_shut()
			_turn(1.1, delta)
			return true
		"charge3":
			if t > 1.17:
				_shut()
			return true
		"charge6":
			p.invuln = t > 0.3 and t < 1.12         # up there nobody reaches him
			if t > 0.8:
				_shut()
			if t > 0.95 and t < 1.2:
				if not p.trail.emitting:
					p._set_trail(true, Color(1.0, 0.25, 0.12))
				p.extra_vel = p.forward() * 5.0
			elif t > 0.3 and t < 0.9 and p._wish.length() > 0.2:
				p.extra_vel = p._wish * 6.5         # steering while he is up
				p.face(p._wish, 3.0, delta)
			return true
		"charge7":
			if t > 1.58:
				_shut()
			_turn(1.5, delta)
			if jet.on:
				Game.shake(0.05)
				p.extra_vel = -p.forward() * 0.35   # it pushes him back
			return true
	return false


func _turn(speed: float, delta: float) -> void:
	if p._wish.length() > 0.2:
		p.face(p._wish, speed, delta)
	elif p.lock_target and is_instance_valid(p.lock_target) and not p.lock_target.dead and _move == "charge7":
		p.face(p.flat_to(p.lock_target.global_position), speed, delta)


func special(n: String, i: int, hit: Dictionary) -> bool:
	match String(hit.special):
		"axe":
			_split(hit)
			var q := hit.duplicate()
			q.erase("special")
			p.strike(n, q)
		"jet":
			if not jet.on:
				_turn_on(hit)
			_hit = hit
		"rain":
			_rain(n, i, hit)
		"geyser":
			_main(n, hit)
		"lift":
			if i == 0:
				_turn_on({})
			_ground_ring(hit)
			_report(p.strike(n, _plain(hit), false))
		"ring":
			_ground_ring(hit)
			_report(p.strike(n, _plain(hit), false))
		"burst":
			_burst(n, hit)
		"hydrant":
			_hydrant(n, i, hit)
	return true


static func _plain(hit: Dictionary) -> Dictionary:
	var q := hit.duplicate()
	q.erase("special")
	return q


# --- the axe ---------------------------------------------------------------------------------------------------------

## Shields in the way of the axe go first: then the blow itself lands on whoever held them.
func _split(hit: Dictionary) -> void:
	var at := p.global_position + p.forward() * float(hit.get("offset", 0.0))
	var half := deg_to_rad(float(hit.get("arc", 360))) * 0.5
	for u in Game.units_near(at, float(hit.radius) + 0.4, Game.TEAM_REGIME):
		var to := p.flat_to(u.global_position)
		if u is Enemy and (to.length() < 0.6 or p.forward().angle_to(to.normalized()) < half + 0.1):
			(u as Enemy).split_shield(to.normalized() if to.length() > 0.2 else p.forward())


# --- the hose --------------------------------------------------------------------------------------------------------

## The jet has reached these soldiers.
func _wet(units: Array, ways: Array) -> void:
	if _hit.is_empty() or p == null or not is_instance_valid(p):
		return
	for k in units.size():
		var u: Unit = units[k]
		if strike_all(_move, [u], _hit, ways[k]) > 0:
			Sfx.event("water_hit", u.global_position + Vector3(0, 1.1, 0), 0.0, 1.0, true)
	_report(1)


## The first time, the player is told what soaking does.
func _report(_landed: int) -> void:
	if Combat.last_soaked > 0 and Game.battle_time - _said > 45.0:
		_said = Game.battle_time
		Game.say("Soaked! Their guns won't fire for a while.", Game.COL_GOLD)


## Wet Powder: the drops come down all round him, slice by slice as he turns.
func _rain(n: String, i: int, hit: Dictionary) -> void:
	if not jet.on:
		_turn_on({})
	var way: Vector3 = _nozzle()[1]
	way = Vector3(way.x, 0.0, way.z).normalized()
	var under: Array = []
	for u in Game.units_near(p.global_position, float(hit.radius), Game.TEAM_REGIME):
		var to := p.flat_to(u.global_position)
		if to.length() < 1.6 and i % 2 == 0 or way.angle_to(to) < deg_to_rad(SPRAY) * 0.5:
			if FighterKit.clear(p.global_position + Vector3(0, 2.4, 0), u.global_position + Vector3(0, 2.0, 0)):
				under.append(u)
	if strike_all(n, under, hit) > 0:
		Sfx.event("water_hit", p.global_position + way * 5.0 + Vector3(0, 1, 0), 0.0, 0.9, true)
	_report(under.size())
	Water.rain(p.global_position + way * 6.4, 3.6, 0.3)
	Water.douse(p.global_position + way * 6.0, 4.5, 0.35)


## Full Pressure lets go: one last hammer of water down the whole length of the jet.
func _burst(n: String, hit: Dictionary) -> void:
	var from := p.global_position + Vector3(0, 1.1, 0)
	var dir := p.forward()
	var far := float(hit.range)
	var w := FighterKit.wall(from, from + dir * far)
	if w != Vector3.INF:
		far = from.distance_to(w)
	var row: Array = []
	for u in Game.units_near(from + dir * far * 0.5, far * 0.5 + 1.5, Game.TEAM_REGIME):
		var to := p.flat_to(u.global_position)
		var along := to.dot(dir)
		if along > -0.3 and along < far + 0.6 and (to - dir * along).length() < 1.0 + along * 0.05 + u.radius:
			row.append(u)
	var landed := strike_all(n, row, hit, dir)
	for k in 4:
		var at := from + dir * far * (0.25 + 0.25 * k)
		Fx.splash(at, dir, 1.6)
		if k > 0:
			Fx.shockwave(Vector3(at.x, 0.0, at.z), 2.6, Color(0.7, 0.86, 1.0), 0.3, false)
	Sfx.event("water_burst", from + dir * 2.0, 0.0, 1.0, true)
	Game.shake(0.45)
	Game.rumble(0.6, 0.6, 0.25)
	if landed > 0:
		Game.hitstop(0.07, 0.08)
	_report(landed)


# --- the pipes under the street --------------------------------------------------------------------------------------

func _ground_ring(hit: Dictionary) -> void:
	var at := p.global_position + p.forward() * float(hit.get("offset", 0.0))
	Fx.shockwave(at, float(hit.radius), Color(0.66, 0.84, 1.0), 0.4, false)
	for k in 6:
		var way := Vector3.FORWARD.rotated(Vector3.UP, TAU * k / 6.0 + 0.3)
		Fx.splash(at + way * 1.7 + Vector3(0, 0.15, 0), way, 1.3)
	Water.puddle(at, float(hit.radius) * 0.45)
	Sfx.event("water_burst", at, -3.0, 1.1, true)


## Burst Main: with every stroke the next stretch of pipe gives way, as far as no wall stands on it.
func _main(n: String, hit: Dictionary) -> void:
	if _open < 0:
		return
	if _open == 0:
		Sfx.event("metal_split", p.global_position + p.forward() * 1.5, -2.0, 0.85, true)
		Game.shake(0.4)
	var at := p.global_position + _dir * (STREET.x + STREET.y * _open)
	if not FighterKit.clear(p.global_position + Vector3(0, 0.9, 0), at + Vector3(0, 0.9, 0)):
		_open = -1
		return
	_open += 1
	Water.geyser(at, 4.6 + 0.25 * _open, 1.6, 0.45)
	Fx.shockwave(at, 2.8, Color(0.66, 0.84, 1.0), 0.35, false)
	Water.douse(at, 3.0)
	Sfx.event("water_burst", at, 0.0, 1.0 + 0.03 * _open, true)
	Game.rumble(0.4, 0.5, 0.15)
	var over: Array = Game.units_near(at, float(hit.radius), Game.TEAM_REGIME)
	var landed := strike_all(n, over, hit, _dir)
	if landed > 0:
		Game.hitstop(0.03, 0.15)
	_report(landed)


## Hydrant (Fury): the first stroke opens the main, every push at the haft sends it up again.
func _hydrant(n: String, i: int, hit: Dictionary) -> void:
	var at := p.global_position
	if i == 0:
		_ring.clear()
		_split({"radius": 9.0})
		Sfx.event("metal_split", at, 0.0, 0.8, true)
		Water.douse(at, 20.0)
		var cam := p.get_viewport().get_camera_3d()
		var to_cam := (p.flat_to(cam.global_position).normalized() if cam else -p.forward())
		for k in FOUNTAINS:
			var way := to_cam.rotated(Vector3.UP, TAU * (k + 0.5) / FOUNTAINS)
			var where := at + way * RING
			if FighterKit.clear(at + Vector3(0, 0.9, 0), where + Vector3(0, 0.9, 0)):
				_ring.append(Water.geyser(where, 5.0, 1.9, 2.05))
	for g in _ring:
		if is_instance_valid(g):
			g.push(0.3 + 0.12 * i)
	Fx.shockwave(at, float(hit.radius), Color(0.66, 0.84, 1.0), 0.45, false)
	Sfx.event("water_burst", at, 1.0, 1.0 + 0.04 * i, true)
	Game.shake(0.4)
	Game.rumble(0.6, 0.7, 0.25)
	_report(p.strike(n, _plain(hit), false))


## The last of it: everything the pipe has left goes up at once and comes down as rain.
func finale() -> bool:
	var at := p.global_position
	for g in _ring:
		if is_instance_valid(g):
			g.push(1.0)
			g.last(0.55)
	_ring.clear()
	Fx.shockwave(at, 10.0, Color(0.72, 0.88, 1.0), 0.6, false)
	for k in 8:
		var way := Vector3.FORWARD.rotated(Vector3.UP, TAU * k / 8.0)
		Fx.splash(at + way * 2.4 + Vector3(0, 0.3, 0), way, 2.0)
	Water.rain(at, 9.0, 4.0)
	Water.puddle(at, 5.5, 16.0)
	Water.douse(at, 20.0)
	Sfx.event("water_burst", at, 4.0, 0.8, true)
	for u in Game.units_near(at, 13.0, Game.TEAM_REGIME):
		if u is Enemy:
			(u as Enemy).soak()
	return true
