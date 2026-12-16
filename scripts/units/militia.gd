class_name Militia
extends Ally
## Freed workers of a liberated district who take up whatever came to hand (a pipe wrench, a furnace
## bar) when the Directorate comes back for their outpost (see Outpost). Weak fighters: little health,
## light blows, slower swings, and they count only half when the outpost's hold is weighed. When the
## fight is over they go home and are townspeople again (Civilians).

const MODELS := ["militia_a", "militia_b"]
const HOLD_WEIGHT := 0.5   # what one of them counts for in the contest of a liberated outpost


func _init() -> void:
	super._init()
	model_name = MODELS.pick_random()
	max_hp = 90.0
	damage = 9.0
	swing_cd = Vector2(1.7, 3.0)
	move_speed = randf_range(4.8, 5.4)


func _ready() -> void:
	super._ready()
	Game.allies_total -= 1   # townspeople, not comrades: the results count only the uprising's own fighters


func _on_death(_h: Dictionary) -> void:
	vips.erase(self)
	Sfx.play("pain", global_position + Vector3(0, 1.4, 0), -6.0, 1.05)
	Game.add_morale(-0.3)


## The townsman model this fighter goes back to being (see Civilians.welcome_back).
func civilian_model() -> String:
	return "worker_b" if model_name == "militia_b" else "worker_a"


## The fight is over: puts down the wrench and leaves the battle (the outpost hands him back to the
## townspeople at this spot).
func go_home() -> void:
	if dead:
		return
	if crowd:
		Game.crowd.drop(self)
	dead = true
	Game.unregister(self)
	collision_layer = 0
	queue_free()


func _on_attack_hit(n: String, i: int) -> void:
	if _shove:
		super(n, i)
		return
	var landed := Combat.melee(self, {"radius": 2.4, "arc": 90, "offset": 0.8, "damage": damage,
		"kind": "light", "force": 2.0, "spark": Color(1.0, 0.8, 0.55)})
	Sfx.event("swing_blade", global_position + Vector3(0, 1.2, 0), -7.0, 0.8)
	if landed > 0:
		var at := global_position + forward() + Vector3(0, 1, 0)
		Sfx.event("hit_blunt", at, -5.0)
		if Combat.last_armored > 0:
			Sfx.event("hit_armor", at, -6.0)
