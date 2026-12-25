class_name Combat
## Hit queries shared by the player, enemies and allies.

## Number of critical hits the last melee() call landed (player only).
static var last_crits := 0
## What the last melee() call did, for its sound: targets knocked out, armoured targets struck, and
## whether the hero was among those hit.
static var last_kos := 0
static var last_armored := 0
static var last_soaked := 0       # how many of them were soaked by it and could still shoot before
static var last_hit_player := false


## Melee strike in an arc in front of `attacker` (or a full circle).
## p: radius, arc (degrees), offset (center pushed forward), damage, kind,
##    force, lift, height, guard_break, radial (knock away from the attacker
##    instead of along its facing), spark (Color), launch_arc (degrees: a launcher only lifts the
##    targets inside this front arc; the rest are just staggered),
##    center (Vector3) and dir: a blow struck away from the attacker (a thrown shield, a jet of water),
##    skip (Dictionary of instance ids): those it has struck already; whoever is struck now joins them
##    clear: walls protect whoever stands behind one (a shot, not a blow that shakes the ground),
##    with: what struck, if not the fighter's main weapon ("shield", "butt", "shot" ...)
## The player's blows can be critical hits (Player.crit_chance) and show damage
## numbers; everybody else's damage is scaled by battle morale.
## Returns the number of targets that took damage.
static func melee(attacker: Unit, p: Dictionary) -> int:
	var fwd: Vector3 = p.get("dir", attacker.forward())
	var origin: Vector3 = p.get("center", attacker.global_position)
	var center: Vector3 = origin + fwd * float(p.get("offset", 0.0))
	var skip = p.get("skip")
	var r: float = p.get("radius", 2.5)
	var half_arc: float = deg_to_rad(float(p.get("arc", 360.0))) * 0.5
	var height: float = p.get("height", 2.6)
	var radial: bool = p.get("radial", false)
	var launch_half: float = deg_to_rad(float(p.get("launch_arc", 360.0))) * 0.5
	var spark: Color = p.get("spark", Color(1.0, 0.65, 0.3))
	var water: bool = p.get("water", false)     # it soaks them instead of making them bleed
	var walls: bool = p.get("clear", false)
	var landed := 0
	last_crits = 0
	last_kos = 0
	last_armored = 0
	last_soaked = 0
	last_hit_player = false
	var is_player := attacker == Game.player
	var is_hero := attacker is Player             # either of the two (Duo)
	var crit_chance: float = float(attacker.get("crit_chance")) if is_hero else 0.0
	var mult := 1.0 if is_hero else Game.morale_mult(attacker.team)
	var targets := Game.units_near(center, r + 1.0, -1, attacker.team)
	for u in targets:
		if skip != null and skip.has(u.get_instance_id()):
			continue
		var to: Vector3 = u.global_position - origin
		to.y = 0.0
		var dc: Vector3 = u.global_position - center
		dc.y = 0.0
		if dc.length() > r + u.radius:
			continue
		if half_arc < PI - 0.01 and to.length() > 0.6:
			if fwd.angle_to(to.normalized()) > half_arc:
				continue
		# soldiers perched on watchtowers can be knocked down by striking the tower
		if absf(u.global_position.y - origin.y) > height and not u.ground_y > 1.0:
			continue
		if walls and u.ground_y < 1.0 and not FighterKit.clear(origin + Vector3(0, 1.3, 0),
				u.global_position + Vector3(0, 1.1, 0)):
			continue
		if skip != null:
			skip[u.get_instance_id()] = true
		var dir := to.normalized() if to.length() > 0.2 else fwd
		if not radial:
			dir = (dir + fwd * 1.5).normalized()
		var kind: String = p.get("kind", "light")
		if kind == "launch" and launch_half < PI - 0.01 and to.length() > 0.6 \
				and fwd.angle_to(to.normalized()) > launch_half:
			kind = "heavy"
		var dmg: float = float(p.get("damage", 20.0)) * randf_range(0.9, 1.1) * mult
		var crit: bool = is_hero and u.team != Game.TEAM_NEUTRAL and randf() < crit_chance
		if crit:
			dmg *= 1.8
		var h := {
			"damage": dmg, "kind": kind, "dir": dir,
			"force": p.get("force", 3.0), "lift": p.get("lift", 7.0), "source": attacker,
			"guard_break": p.get("guard_break", false), "unblockable": p.get("unblockable", false),
		}
		if p.has("with"):
			h["with"] = p.with
		if water:
			h["water"] = true
			if u is Enemy and (u as Enemy).soak():
				last_soaked += 1
		var res: int = u.take_hit(h)
		var at: Vector3 = u.global_position + Vector3(0, 1.1, 0)
		if res > 0:
			landed += 1
			if u.dead:
				last_kos += 1
			if u.armored:
				last_armored += 1
			if u == Game.player:
				last_hit_player = true
			if water:
				Fx.splash(at, dir, 1.1 if h.kind != "light" else 0.75)
			if crit:
				last_crits += 1
				Fx.crit_burst(at)
			elif not water:
				Fx.hit_spark(at, spark, h.kind != "light", dir)
			if is_player or is_hero and Duo.at_one():
				Fx.damage_number(at, dmg, crit)
		elif res < 0:
			Fx.hit_spark(at, Color(0.8, 0.9, 1.0), false, -dir)
			var be: String = u.block_event()
			if be != "":
				Sfx.event(be, at, 0.0, 1.0, is_player or u == Game.player)
	# the hero can hack at the legs of a watchtower, smash loudspeakers, billboards, doors ...
	if is_player and Game.level != null:
		var dmg: float = float(p.get("damage", 20.0))
		var heavy: bool = p.get("kind", "light") != "light"
		for w in Game.level.breakables():
			if not w.standing() or skip != null and skip.has(w.get_instance_id()):
				continue
			var to: Vector3 = w.global_position - origin
			to.y = 0.0
			var dc: Vector3 = w.global_position - center
			dc.y = 0.0
			if dc.length() > r + float(w.reach):
				continue
			if half_arc < PI - 0.01 and to.length() > 0.6 and fwd.angle_to(to.normalized()) > half_arc + 0.3:
				continue
			if skip != null:
				skip[w.get_instance_id()] = true
			var dir := (to.normalized() + fwd).normalized() if to.length() > 0.2 else fwd
			if w.damage(dmg, dir, heavy):
				landed += 1
				Fx.damage_number(w.global_position + Vector3(0, w.number_height(), 0) - dir * 1.3,
						dmg * (1.35 if heavy else 1.0))
	return landed


## Damage everything of the other teams in a radius (explosions, shockwaves).
static func blast(source: Unit, pos: Vector3, radius: float, damage: float, kind: String = "blast",
		lift: float = 9.0, force: float = 9.0, team_filter: int = -1) -> int:
	var landed := 0
	var exclude := source.team if source != null else -1
	for u in Game.units_near(pos, radius + 0.5, team_filter, exclude):
		var to: Vector3 = u.global_position - pos
		to.y = 0.0
		var falloff := clampf(1.0 - to.length() / (radius + 0.5) * 0.5, 0.5, 1.0)
		var h := {
			"damage": damage * falloff, "kind": kind,
			"dir": to.normalized() if to.length() > 0.1 else Vector3.FORWARD,
			"force": force, "lift": lift, "source": source, "guard_break": true, "at": pos, "radius": radius,
		}
		if u.take_hit(h) > 0:
			landed += 1
			if source == Game.player and u.team != Game.TEAM_NEUTRAL:
				Fx.damage_number(u.global_position + Vector3(0, 1.1, 0), h.damage)
	if source == Game.player and source != null and Game.level != null and team_filter in [-1, Game.TEAM_REGIME]:
		for w in Game.level.breakables():
			var to: Vector3 = w.global_position - pos
			to.y = 0.0
			if w.standing() and to.length() < radius + float(w.reach):
				var falloff := clampf(1.0 - to.length() / (radius + float(w.reach)) * 0.5, 0.5, 1.0)
				if w.damage(damage * falloff, to.normalized() if to.length() > 0.1 else Vector3.FORWARD, true):
					landed += 1
	return landed
