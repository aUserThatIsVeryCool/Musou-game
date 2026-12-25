class_name Pickup
extends Node3D
## Dropped items. "ration" restores health, "banner" fills the Fury gauge, "supply" refills the
## sub-weapon pouch (Molotovs, smoke, dynamite, flares).
##
## Models (tools/gen_pickups.py): a medic satchel with bread, bandage and canteen; an open ammunition box
## with Molotovs, dynamite and a flare; a hand-held rebel banner. Each kind has one colour - green heals,
## amber supplies, red Fury - in a soft glowing ring on the ground, a rim of light on the model and a few
## motes rising from it, so it reads at a glance in the middle of a fight, day or night. A dropped item pops
## out of the fallen soldier, floats and turns; collected, it flies to you in a burst of its colour.

const MODELS := {
	"ration": preload("res://assets/models/pickup_ration.glb"),
	"supply": preload("res://assets/models/pickup_supply.glb"),
	"banner": preload("res://assets/models/pickup_banner.glb"),
}
const COLORS := {"ration": Color(0.42, 1.0, 0.5), "supply": Color(1.0, 0.74, 0.28), "banner": Color(1.0, 0.24, 0.14)}
const SIZE := {"ration": 1.3, "supply": 1.15, "banner": 0.95}    # model scale
const HOVER := {"ration": 0.42, "supply": 0.4, "banner": 0.12}   # height the model floats at
const REACH := 1.7

static var lying: Array = []       # everything that lies about (PartnerMind looks for rations)

## The rim of light on the model: brightest where its surface turns away from the camera, breathing slowly.
const RIM_SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_back, fog_disabled;
uniform vec3 color : source_color;
uniform float strength = 1.0;
void fragment() {
	float rim = 1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float pulse = 0.75 + 0.25 * sin(TIME * 3.2);
	ALBEDO = color * pow(rim, 3.2) * 1.15 * pulse * strength;
}
"

## The ground ring: a soft pool of light, a bright ring at its edge and a wave running outwards.
const RING_SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled;
uniform vec3 color : source_color;
uniform float strength = 1.0;
void fragment() {
	float r = length(UV * 2.0 - 1.0);
	float t = fract(TIME * 0.55);
	float ring = smoothstep(0.09, 0.0, abs(r - 0.8)) * 0.85;
	float wave = smoothstep(0.07, 0.0, abs(r - t * 0.8)) * (1.0 - t) * 0.6;
	float pool = pow(clamp(1.0 - r, 0.0, 1.0), 1.6) * 0.32;
	ALBEDO = color * (ring + wave + pool) * strength;
}
"

static var _mats := {}   # "rim:kind" / "ring:kind" -> ShaderMaterial

var kind := "ration"
var life := 45.0
var _t := 0.0
var _body: Node3D
var _model: Node3D
var _ring: MeshInstance3D
var _light: OmniLight3D
var _motes: CPUParticles3D
var _taken := -1.0      # time since it was collected (< 0: lying there)
var _by: Player         # the second fighter, if it was them
var _spin := 0.0


func _enter_tree() -> void:
	lying.append(self)


func _exit_tree() -> void:
	lying.erase(self)


func free_to_take() -> bool:
	return _taken < 0.0 and life > 1.5


func _ready() -> void:
	var col: Color = COLORS.get(kind, COLORS.ration)
	_body = Node3D.new()
	add_child(_body)
	_model = (MODELS.get(kind, MODELS.ration) as PackedScene).instantiate()
	_model.scale = Vector3.ONE * float(SIZE.get(kind, 1.0))
	_body.add_child(_model)
	_overlay(_model, _mat("rim", col))
	_spin = randf() * TAU
	_ring = MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(1.5, 1.5)
	q.orientation = PlaneMesh.FACE_Y
	_ring.mesh = q
	_ring.material_override = _mat("ring", col)
	_ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_ring.position.y = 0.04
	add_child(_ring)
	_light = OmniLight3D.new()
	_light.light_color = col
	_light.light_energy = 0.9
	_light.omni_range = 2.2
	_light.position = Vector3(0, 0.12, 0)   # lights the ground pool and the item from below, not tints it
	add_child(_light)
	_motes = _make_motes(col)
	add_child(_motes)
	_body.scale = Vector3.ONE * 0.01   # pops out of the fallen soldier (see _process)


func _make_motes(col: Color) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.mesh = FxAssets.quad("glow", 0.09)
	p.amount = 8 if Settings.quality > 0 else 4
	p.lifetime = 1.6
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_RING
	p.emission_ring_axis = Vector3.UP
	p.emission_ring_radius = 0.55
	p.emission_ring_inner_radius = 0.35
	p.emission_ring_height = 0.0
	p.direction = Vector3.UP
	p.spread = 8.0
	p.initial_velocity_min = 0.5
	p.initial_velocity_max = 0.9
	p.gravity = Vector3(0, 0.15, 0)
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.2
	p.color_ramp = FxAssets.grad([0.0, 0.25, 1.0], [Color(col, 0.0), FxAssets.hdr(col, 1.8), Color(col, 0.0)])
	p.position.y = 0.05
	return p


static func _mat(what: String, col: Color) -> ShaderMaterial:
	var key := "%s:%s" % [what, col.to_html()]
	if not _mats.has(key):
		var sh := Shader.new()
		sh.code = RIM_SHADER if what == "rim" else RING_SHADER
		var m := ShaderMaterial.new()
		m.shader = sh
		m.set_shader_parameter("color", col)
		_mats[key] = m
	return _mats[key]


static func _overlay(n: Node, m: Material) -> void:
	if n is MeshInstance3D:
		(n as MeshInstance3D).material_overlay = m
	for c in n.get_children():
		_overlay(c, m)


func _process(delta: float) -> void:
	_t += delta
	var hover: float = HOVER.get(kind, 0.4)
	if _taken >= 0.0:
		_fly_to_player(delta)
		return
	life -= delta
	# pop out with a little overshoot and hop, then float and turn
	var pop := clampf(_t / 0.4, 0.0, 1.0)
	var s: float = 1.0 + sin(pop * PI) * 0.25 * (1.0 - pop)
	s *= ease(pop, 0.4)
	if life < 1.0:
		s *= maxf(life, 0.0)
	_body.scale = Vector3.ONE * maxf(s, 0.01)
	_spin += delta * 1.3
	_body.rotation = Vector3(0.12 * sin(_t * 1.7), _spin, 0.08 * sin(_t * 1.3 + 1.0))
	_body.position.y = hover + sin(_t * 2.4) * 0.07 + sin(pop * PI) * 0.35 * (1.0 - pop)
	_ring.scale = Vector3.ONE * (0.92 + 0.08 * sin(_t * 2.4)) * ease(pop, 0.5)
	if life < 5.0:   # about to go: blink
		var on := fmod(_t, 0.3) < 0.2
		_body.visible = on
		_light.visible = on
	if life <= 0.0:
		queue_free()
		return
	var p := Game.player as Player
	if p == null or p.dead:
		return
	if p.global_position.distance_to(global_position) >= REACH:
		# the second fighter takes a ration when one of the two needs it; everything else is left to the hero
		var pal := Game.pal()
		if kind != "ration" or pal == null or pal.fallen or pal.global_position.distance_to(global_position) >= REACH \
				or minf(pal.hp / pal.max_hp, p.hp / p.max_hp) > 0.75:
			return
		_by = pal
	if kind == "ration":
		for h in Game.heroes():
			if not h.dead and not h.fallen:
				h.heal(h.max_hp * 0.3)       # they share it
		Game.say("Ration: +30% health", Game.COL_GOOD)
	elif kind == "supply":
		var got := p.resupply()
		if got == "":
			return   # pouch full: leave the crate for later
		Game.say("Supplies: " + got, Color(1.0, 0.85, 0.5))
	else:
		for h in Game.heroes():
			if not h.dead and not h.fallen:
				h.add_fury(50.0)
		Game.say("Rebel banner: Fury +50", Color(1.0, 0.4, 0.3))
	Sfx.play("pickup", null, -2.0)
	Fx.pickup_burst(_body.global_position, COLORS.get(kind, COLORS.ration))
	_taken = 0.0
	_motes.emitting = false
	_ring.visible = false


## Collected: the item shrinks into the fighter's chest over a fifth of a second, its light fading.
func _fly_to_player(delta: float) -> void:
	_taken += delta
	var k := clampf(_taken / 0.2, 0.0, 1.0)
	var p := _by if is_instance_valid(_by) else Game.player as Node3D
	if is_instance_valid(p):
		var to := p.global_position + Vector3(0, 1.1, 0)
		_body.global_position = _body.global_position.lerp(to, minf(1.0, delta * 18.0))
	_body.scale = Vector3.ONE * maxf(0.01, 1.0 - k)
	_light.light_energy = 0.9 * (1.0 - k) + 2.5 * sin(k * PI)
	if k >= 1.0:
		queue_free()
