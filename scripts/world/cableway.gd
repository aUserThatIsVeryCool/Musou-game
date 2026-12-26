class_name Cableway
extends Node3D
## The cableway of Kesselbach: two ropes from the upper station over the roofs of the village down into the valley, a cabin on each,
## one coming up while the other goes down. While the station is in the Directorate's hands it stands still. Once it is freed, a
## cabin with comrades comes up from the city again and again.

signal arrived(at: Vector3)

const LOUD := -3.0             # dB of the winch at full pace
const RIDE := 34.0             # seconds from end to end
const WAIT := 9.0              # ... and at the station
const SAG := 0.035             # of the length between two supports

var running := false
var rides := 0                 # cabins that have come up
var _ways: Array = []          # two PackedVector3Array: the ropes, from the station down
var _lens: Array = []
var _cabins: Array = []
var _k := 0.62                 # where the first cabin is (0 at the station .. 1 at the bottom)
var _down := false             # ... and where it is going
var _wait := 0.0
var _pace := 0.0
var _vol := 0.0                # the player's own master volume (Sfx.loop3d)
var _snd: AudioStreamPlayer3D
var _t := 0.0


## `house`: the station (its ropes leave towards +z), `towers`: where the supports stand, `end`: the lower station.
func setup(level: Level, house: Vector3, towers: Array, end: Vector3) -> void:
	name = "Cableway"
	for s in [-1.0, 1.0]:
		var pts := [house + Vector3(s * 2.0, 7.5, 1.6)]
		for t: Vector3 in towers:
			pts.append(t + Vector3(s * 2.0, 12.6, 0))
		pts.append(end + Vector3(s * 2.0, 0, 0))
		var way := PackedVector3Array()
		for i in pts.size() - 1:
			var a: Vector3 = pts[i]
			var b: Vector3 = pts[i + 1]
			var sag := a.distance_to(b) * SAG
			var n := maxi(4, int(a.distance_to(b) / 9.0))
			for j in n:
				var k := float(j) / n
				way.append(a.lerp(b, k) - Vector3(0, 4.0 * sag * k * (1.0 - k), 0))
		way.append(pts[-1])
		_ways.append(way)
		var l := 0.0
		for i in way.size() - 1:
			l += way[i].distance_to(way[i + 1])
		_lens.append(l)
		var c := level.scene("gondola").instantiate() as Node3D
		level.surface_detail(c, "gondola")
		add_child(c)
		_cabins.append(c)
	_draw_ropes()
	_place_cabins()


func _draw_ropes() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for way: PackedVector3Array in _ways:
		for i in way.size() - 1:
			for o in [Vector3(0.028, 0, 0), Vector3(0, 0.028, 0)]:
				var a := way[i]
				var b := way[i + 1]
				for v in [a - o, b - o, b + o, a - o, b + o, a + o]:
					st.set_normal(Vector3.UP)
					st.add_vertex(v)
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.07, 0.07, 0.075)
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.roughness = 0.6
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


func start() -> void:
	running = true
	_down = false
	_k = 0.62
	_snd = Sfx.loop3d(self, "cable_car_loop", LOUD, 70.0, 10.0)
	if _snd:
		_snd.position = (_ways[0] as PackedVector3Array)[0]
		_vol = _snd.volume_db - LOUD


func _at(i: int, k: float) -> Array:
	var way: PackedVector3Array = _ways[i]
	var want := k * float(_lens[i])
	for j in way.size() - 1:
		var d := way[j].distance_to(way[j + 1])
		if want <= d or j == way.size() - 2:
			return [way[j].lerp(way[j + 1], clampf(want / d, 0.0, 1.0)), (way[j + 1] - way[j]) / d]
		want -= d
	return [way[-1], Vector3.BACK]


func _place_cabins() -> void:
	for i in 2:
		var a := _at(i, _k if i == 0 else 1.0 - _k)
		var c: Node3D = _cabins[i]
		c.position = a[0]
		c.rotation = Vector3(0.03 * sin(_t * 0.9 + i * 2.0) + _pace * 0.05, PI if i == 0 else 0.0, 0.022 * sin(_t * 0.63 + i))


func _process(delta: float) -> void:
	_t += delta
	if running:
		if _wait > 0.0:
			_wait -= delta
			_pace = move_toward(_pace, 0.0, delta)
			if _wait <= 0.0:
				_down = not _down
				_pace = 0.0
		else:
			_pace = move_toward(_pace, 1.0, delta * 0.5)
			var left := (1.0 - _k) if _down else _k
			_k += (1.0 if _down else -1.0) * _pace * minf(1.0, 0.12 + left * 16.0) * delta / RIDE
			if _k <= 0.002 or _k >= 0.998:
				_k = clampf(_k, 0.0, 1.0)
				_wait = WAIT
				rides += 1
				Sfx.event("cable_car_stop", (_ways[0] as PackedVector3Array)[0] + global_position)
				arrived.emit((_ways[0 if _k < 0.5 else 1] as PackedVector3Array)[0])
	if _snd:                          # the winch is quiet while the cabins stand
		_snd.volume_db = _vol + LOUD + linear_to_db(maxf(_pace, 0.02))
		_snd.pitch_scale = 0.8 + 0.2 * _pace
	if running or Engine.get_process_frames() % 2 == 0:
		_place_cabins()
