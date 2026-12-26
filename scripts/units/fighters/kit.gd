class_name FighterKit
extends RefCounted
## What one fighter can do and nobody else can. Player calls these hooks; a fighter's own kit
## (scripts/units/fighters/<id>_kit.gd) overrides the ones it needs. The numbers of the attacks stay in the fighter's data
## file; entries there with a "special" key come to special() instead of being an ordinary blow.

var p: Player
var guard_walk := 0.32          # how fast they shuffle behind a raised guard (of their running speed)
var chip_scale := 1.0           # how much of a blocked heavy blow still gets through
var rest := "idle"              # what they do when they stand and do nothing


static func make(id: String) -> FighterKit:
	var path := "res://scripts/units/fighters/%s_kit.gd" % id
	return (load(path) as GDScript).new() if ResourceLoader.exists(path) else FighterKit.new()


## The models this fighter may call into the battle (they are made ready while the stage loads).
func brings() -> Array:
	return []


## The model stands in the world.
func ready() -> void:
	pass


## Every frame while they live, before the buttons are read.
func tick(_delta: float) -> void:
	pass


## The guard goes up.
func guard_up() -> void:
	pass


## The guard is up. True: the kit does the moving and the buttons itself this frame.
func guarding(_delta: float) -> bool:
	return false


## An attack, dodge or throw begins.
func begin(_n: String) -> void:
	pass


## An attack runs (`t`: where in its animation). True: the kit moves the fighter itself.
func control(_n: String, _t: float, _delta: float) -> bool:
	return false


## A hit entry with a "special" key. True: done, no ordinary blow.
func special(_n: String, _i: int, _hit: Dictionary) -> bool:
	return false


## An ordinary blow has been struck and hurt `landed` of them.
func struck(_n: String, _i: int, _hit: Dictionary, _landed: int) -> void:
	pass


## The last blow of the Fury lands. True: the kit has shown it, otherwise it is an explosion.
func finale() -> bool:
	return false


## An attack is over, or was cut short by a blow or the next attack.
func ended(_n: String) -> void:
	pass


## A blow meets the raised guard. 1: stopped (the kit has done all there is to do), 0: the usual rules.
func block(_h: Dictionary, _dir: Vector3) -> int:
	return 0


## Changes a blow before it hurts (its damage, say). False: it does nothing at all.
func hurt(_h: Dictionary) -> bool:
	return true


## Whether they keep a blow that travels along `dir` off a comrade.
func shelters(_u: Unit, _dir: Vector3) -> bool:
	return false


## The regime does not see them right now.
func hidden() -> bool:
	return false


func died() -> void:
	pass


## They had been struck down and are on their feet again (Duo).
func risen() -> void:
	pass


## The battle is won and they show it.
func celebrate() -> void:
	pass


## The hero has brought `u` down.
func felled(_u: Unit) -> void:
	pass


## What a shot at `u` is worth (1: as much as the data file says).
func worth(_u: Unit) -> float:
	return 1.0


## A shot has gone from `from` to `to`: what there is to see of it.
func streak(from: Vector3, to: Vector3, _hit: Dictionary) -> void:
	var dir := (to - from).normalized()
	var tr := Projectile.new()
	tr.team = p.team
	tr.harmless = true
	tr.life = from.distance_to(to) / 170.0
	p.get_parent().add_child(tr)
	tr.launch(from, dir * 170.0)


## A line for the HUD under the sub-weapons: {"icon", "text", "fill" (0..1), "on"}, or empty.
func badge() -> Dictionary:
	return {}


# --- for the kits ------------------------------------------------------------------------------------------------

static func anim_hit(model: String, anim: String, i: int) -> float:
	var hits: Array = Game.anim_meta(model, anim).get("hits", [])
	return float(hits[clampi(i, 0, hits.size() - 1)]) if not hits.is_empty() else 0.0


## One blow of the attack `n` that strikes each of these units once, wherever they stand (a shot, a volley, a jet of water,
## a trap). `hit` as in Combat.melee, its reach aside. Returns how many it hurt.
func strike_all(n: String, units: Array, hit: Dictionary, dir := Vector3.ZERO) -> int:
	var was := Game.aside
	Game.aside = p.partner and not Duo.at_one()      # (a tripwire goes off on nobody's turn)
	var landed := _strike_each(n, units, hit, dir)
	Game.aside = was
	return landed


func _strike_each(n: String, units: Array, hit: Dictionary, dir: Vector3) -> int:
	var skip := {}
	var landed := 0
	var crits := 0
	for u in units:
		if not is_instance_valid(u) or u.dead:
			continue
		var q := hit.duplicate()
		q.erase("special")
		q["center"] = u.global_position
		q["radius"] = 0.15
		q["arc"] = 360
		q["offset"] = 0.0
		q["radial"] = false
		q["skip"] = skip
		q["damage"] = float(hit.get("damage", 30.0)) * p._power * p.atk_mult * worth(u)
		q["dir"] = dir if dir != Vector3.ZERO else (p.flat_to(u.global_position).normalized() \
				if p.flat_to(u.global_position).length() > 0.3 else p.forward())
		if not q.has("spark"):
			q["spark"] = Color(1.0, 0.8, 0.45)
		landed += Combat.melee(p, q)
		crits += Combat.last_crits
	if landed > 0:
		for k in landed:
			Game.add_hit()
		if n != "musou":
			p.add_fury(landed * (0.5 if n.begins_with("charge") else 0.85))
		Game.shake(0.2 if String(hit.get("kind", "light")) != "light" else 0.1)
		if crits > 0:
			p._crit_feedback()
	return landed


## A rifle shot from the muzzle: through up to `pierce` soldiers within `width` metres of its line, `range` metres far or
## until a wall stops it. It goes to the locked-on or nearest soldier ahead; `spread` looks for one this attack has not
## shot yet. Returns how many it hurt.
func line_shot(n: String, hit: Dictionary) -> int:
	var reach := float(hit.get("range", 24.0))
	var aim := p._shot_target(p.forward() if not hit.has("fan") else p._shot_fwd.rotated(Vector3.UP, deg_to_rad(float(hit.fan))),
			reach, deg_to_rad(float(hit.get("cone", 40.0))), hit.get("spread", false))
	if aim:
		p.face_now(p.flat_to(aim.global_position).normalized())
	return shoot_at(n, hit, p._muzzle(), aim)


## The same from any place, at `aim` or (null) straight ahead.
func shoot_at(n: String, hit: Dictionary, from: Vector3, aim: Unit) -> int:
	var reach := float(hit.get("range", 24.0))
	var dir := p.forward()
	if aim:
		dir = (aim.global_position + Vector3(0, 1.1, 0) - from).normalized()
	var far := reach
	var w := wall(p.global_position + Vector3(0, 1.3, 0), from + dir * reach)
	if w != Vector3.INF:
		far = from.distance_to(w)
		if aim and aim.ground_y > 1.0:
			far = maxf(far, from.distance_to(aim.global_position) + 0.5)     # a man on a tower: its planks do not save him
	var row: Array = []
	for u in Game.units_near(from + dir * far * 0.5, far * 0.5 + 1.5, -1, p.team):
		if u.dead or u.team == Game.TEAM_NEUTRAL:
			continue
		var c: Vector3 = u.global_position + Vector3(0, 1.0, 0) - from
		var along := c.dot(dir)
		if along < -0.4 or along > far + u.radius:
			continue
		var off := c - dir * along
		if Vector2(off.x, off.z).length() < float(hit.get("width", 0.8)) * 0.5 + u.radius and absf(off.y) < 1.3 or u == aim:
			row.append([along, u])
	row.sort_custom(func(a, b): return a[0] < b[0])
	row = row.slice(0, int(hit.get("pierce", 1)))
	for r in row:
		p._shot_at[r[1].get_instance_id()] = true
	var end := from + dir * far
	Fx.muzzle_flash(from, dir)
	Sfx.event(String(hit.get("sound", "rifle_shot")), from, 0.0, randf_range(0.97, 1.03), true)
	streak(from, end, hit)
	var shot := hit.duplicate()
	shot["with"] = "shot"
	var landed := strike_all(n, row.map(func(r): return r[1]), shot, Vector3(dir.x, 0.0, dir.z).normalized())
	if landed > 0:
		Sfx.event(String(p._fs.hit), row[0][1].global_position + Vector3(0, 1, 0), -5.0, 1.1, true)
		if String(hit.get("kind", "")) == "blast":
			Fx.shockwave(row[0][1].global_position, 2.4, Color(1.0, 0.7, 0.4), 0.25)
		if hit.get("stop", false):
			Game.hitstop(0.05, 0.1)
	return landed


## The way, within `cone` degrees of where the hero looks, along which a line `far` metres long and `wide` metres to each
## side meets the most soldiers that no wall protects.
func best_row(far: float, wide: float, cone := 35.0) -> Vector3:
	var fwd := p.forward()
	var eye := Vector3(0, 1.2, 0)
	var tos: Array[Vector3] = []
	for u in Game.units_near(p.global_position, far, Game.TEAM_REGIME):
		var to := p.flat_to(u.global_position)
		if to.length() > 0.8 and fwd.angle_to(to) < deg_to_rad(cone) + 0.2 \
				and clear(p.global_position + eye, u.global_position + eye):
			tos.append(to)
		if tos.size() >= 26:
			break
	var best := fwd
	var most := -INF
	for way in [fwd] + tos.map(func(t): return t.normalized()):
		var off := fwd.angle_to(way)
		if off > deg_to_rad(cone):
			continue
		var n := -off * 1.2
		for to in tos:
			var along: float = to.dot(way)
			if along > 0.0 and (to - way * along).length() < wide + 0.35:
				n += 1.0
		if n > most:
			most = n
			best = way
	return best


## Whether nothing solid stands between two places (chest height unless given otherwise).
static func clear(a: Vector3, b: Vector3) -> bool:
	return wall(a, b) == Vector3.INF


## Where a wall cuts the line from a to b, or INF.
static func wall(a: Vector3, b: Vector3) -> Vector3:
	if Game.level == null or not Game.level.is_inside_tree():
		return Vector3.INF
	var q := PhysicsRayQueryParameters3D.create(a, b, 1)
	var hit := Game.level.get_world_3d().direct_space_state.intersect_ray(q)
	return Vector3.INF if hit.is_empty() else hit.position
