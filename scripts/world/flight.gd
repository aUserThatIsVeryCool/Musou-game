class_name Flight
extends RefCounted
## The way of a camera through a row of points, each with a point it looks at. The curve is centripetal, so that it neither overshoots
## nor makes loops where long and short stretches meet, and the camera flies it at an even pace whatever the distance between two
## points; towards the end it slows down. (Cinematics: the opening flights.)

const STEPS := 24                # samples between two points

var secs := 1.0
var _p: Array = []
var _l: Array = []
var _next: Array = []            # where it would go on from the last point: [place, look-at point] (it gives the curve its way out)
var _u := PackedFloat32Array()   # for every sample: its place on the curve (number of the point + share of the way to the next) ...
var _t := PackedFloat32Array()   # ... and when the camera is there


## `points`, `looks`: the way. `next`: where it goes on from the last point (or []). `duration`: seconds for all of it; the last `slow`
## metres are flown at `pace` m/s, and it takes `brake` metres to slow down to that.
func _init(points: Array, looks: Array, next: Array, duration: float, pace := 3.9, slow := 11.0, brake := 46.0) -> void:
	_p = points
	_l = looks
	_next = next
	secs = duration
	var d := PackedFloat32Array([0.0])
	_u.append(0.0)
	var was: Vector3 = points[0]
	for i in points.size() - 1:
		for k in STEPS:
			var u := i + (k + 1.0) / STEPS
			var at := _on(_p, 0, u)
			d.append(d[d.size() - 1] + at.distance_to(was))
			_u.append(u)
			was = at
	# the pace on the open stretch that makes it last as long as it should
	var whole := d[d.size() - 1]
	var low := 1.0
	var high := 200.0
	for n in 24:
		var v := (low + high) * 0.5
		if _clock(d, whole, v, pace, slow, brake) > duration:
			low = v
		else:
			high = v
	secs = _clock(d, whole, high, pace, slow, brake)


## Fills in when the camera is where if it flies `v` m/s on the open stretch; returns how long it takes.
func _clock(d: PackedFloat32Array, whole: float, v: float, pace: float, slow: float, brake: float) -> float:
	_t.resize(d.size())
	_t[0] = 0.0
	for i in range(1, d.size()):
		var at := (d[i] + d[i - 1]) * 0.5
		var left := whole - at
		var k := clampf((left - slow) / brake, 0.0, 1.0)
		var fast := sqrt(lerpf(pace * pace, maxf(v * v, pace * pace), k))      # (an even braking)
		fast *= lerpf(0.45, 1.0, smoothstep(0.0, 14.0, at))
		_t[i] = _t[i - 1] + (d[i] - d[i - 1]) / fast
	return _t[_t.size() - 1]


## [camera position, look-at point] after `t` seconds.
func at(t: float) -> Array:
	var i := clampi(_t.bsearch(t) - 1, 0, _t.size() - 2)
	var k := clampf((t - _t[i]) / maxf(_t[i + 1] - _t[i], 0.00001), 0.0, 1.0)
	var u := lerpf(_u[i], _u[i + 1], k)
	return [_on(_p, 0, u), _on(_l, 1, u)]


func _on(p: Array, which: int, u: float) -> Vector3:
	var i := clampi(int(u), 0, p.size() - 2)
	var f := u - i
	var a: Vector3 = p[i]
	var b: Vector3 = p[i + 1]
	var before: Vector3 = p[i - 1] if i > 0 else a * 2.0 - b
	var after: Vector3 = p[i + 2] if i + 2 < p.size() else (_next[which] if not _next.is_empty() else b * 2.0 - a)
	var ta := maxf(sqrt(before.distance_to(a)), 0.05)
	var tb := maxf(sqrt(a.distance_to(b)), 0.05)
	var tc := maxf(sqrt(b.distance_to(after)), 0.05)
	var m1 := b - a + tb * ((a - before) / ta - (b - before) / (ta + tb))
	var m2 := b - a + tb * ((after - b) / tc - (after - a) / (tb + tc))
	var f2 := f * f
	var f3 := f2 * f
	return a * (2.0 * f3 - 3.0 * f2 + 1.0) + m1 * (f3 - 2.0 * f2 + f) + b * (3.0 * f2 - 2.0 * f3) + m2 * (f3 - f2)
