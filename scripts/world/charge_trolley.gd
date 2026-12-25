class_name ChargeTrolley
extends PlantedCharge
## "Order Nightfall": the chief engineer's men send charges on electric trolleys along the crest of the dam to its shafts. A
## trolley rolls by itself. Whoever steps up to it stops it and, after a moment beside it, cuts its wires. If it reaches its shaft
## its fuse begins to burn; when that has run out, the shaft goes up.

signal blown(t: ChargeTrolley)

const FUSE := 16.0             # seconds at the shaft

var to := Vector3.ZERO
var speed := 1.0
var side := ""                 # "west" / "east" (HUD)
var at_shaft := false
var fuse := FUSE
var _model: Node3D
var _roll: AudioStreamPlayer3D
var _warned := false


static func send(level: Level, parent: Node, from: Vector3, goal: Vector3, pace: float, from_side: String) -> ChargeTrolley:
	var t := ChargeTrolley.new()
	t.to = goal
	t.speed = pace
	t.side = from_side
	parent.add_child(t)
	t.global_position = from
	var d := goal - from
	t.rotation.y = atan2(d.x, d.z)
	t._model = level.scene("charge_trolley").instantiate()
	level.surface_detail(t._model, "charge_trolley")
	t.add_child(t._model)
	return t


func _own_look() -> bool:
	return true


func _ready() -> void:
	super()
	_light.position.y = 1.6
	_sparks.position = Vector3(0, 1.45, 0)
	_blink.position = Vector3(0, 1.45, 0)
	_roll = Sfx.loop3d(self, "trolley_loop", -4.0, 45.0, 6.0)


## Seconds until it is at its shaft (or until it blows).
func eta() -> int:
	if at_shaft:
		return ceili(fuse)
	return ceili(global_position.distance_to(to) / speed)


func _physics_process(delta: float) -> void:
	super(delta)
	if done or exploded or Game.cinematic:
		return
	if progress > 0.0:                 # somebody is at it: it stands
		_hum(false)
		return
	if not at_shaft:
		_hum(true)
		var d := to - global_position
		d.y = 0.0
		if d.length() <= speed * delta + 0.05:
			at_shaft = true
			_hum(false)
			Sfx.event("arc", global_position + Vector3(0, 1, 0))
		else:
			global_position += d.normalized() * speed * delta
			_model.position.y = 0.012 * sin(Game.clock() * 23.0)
		return
	fuse -= delta
	if fuse < 6.0 and not _warned:
		_warned = true
		if _snd:
			_snd.volume_db += 9.0
	if fuse <= 0.0:
		explode()
		blown.emit(self)


func _hum(on: bool) -> void:
	if _roll and _roll.playing != on:
		_roll.playing = on


func _defuse() -> void:
	super()
	_hum(false)
	get_tree().create_timer(9.0, false).timeout.connect(queue_free)
