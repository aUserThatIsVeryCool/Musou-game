class_name SubBar
extends Control
## The sub-weapon pouch on the HUD. Only the chosen item shows (a scrap of paper with an ink drawing of it, how
## many are left and the throw button); the other three slide out beside it for a moment when you switch
## (1-4 / wheel) or pick up supplies, then tuck away again.

signal picked_up    # supplies came in (a count went up)

const CARD := 60.0
const SMALL := 44.0
const GAP := 8.0
const HOLD := 1.8

var selected := "molotov"
var _of: Player             # whose bag it is
var counts: Dictionary = {}
var _open := 0.0            # 0 only the chosen item .. 1 all four
var _hold := 0.0
var _flash := 0.0
var _gained: Dictionary = {} # items just picked up (flash)


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	custom_minimum_size = Vector2(CARD + 3 * (SMALL + GAP) + 140, CARD + 24)
	size = custom_minimum_size


func bind(p: Player) -> void:
	if _of != null and is_instance_valid(_of) and _of.sub_changed.is_connected(_on_changed):
		_of.sub_changed.disconnect(_on_changed)
	_of = p
	p.sub_changed.connect(_on_changed)
	selected = Player.SUBS[p.sub_sel]
	counts = p.subs.duplicate()
	queue_redraw()


func _on_changed(sel: String, c: Dictionary) -> void:
	var picked := false
	_gained.clear()
	for k in c:
		if int(c[k]) > int(counts.get(k, 0)):
			picked = true
			_gained[k] = true
	if sel != selected or picked:
		_hold = HOLD
		_flash = 1.0
	selected = sel
	counts = c.duplicate()
	if picked:
		picked_up.emit()
	queue_redraw()



func _process(delta: float) -> void:
	var real := delta / maxf(Engine.time_scale, 0.05)
	var was := _open
	if _hold > 0.0:
		_hold -= real
		_open = move_toward(_open, 1.0, real / UiKit.T_IN)
	else:
		_open = move_toward(_open, 0.0, real / UiKit.T_OUT)
	if _flash > 0.0:
		_flash = maxf(0.0, _flash - real * 2.0)
	if _open != was or _flash > 0.0:
		queue_redraw()


func _draw() -> void:
	var si := Player.SUBS.find(selected)
	# the others, sliding out from behind the chosen one
	if _open > 0.001:
		var e := 1.0 - pow(1.0 - _open, 3.0)
		var slot := 0
		for i in Player.SUBS.size():
			if i == si:
				continue
			var k: String = Player.SUBS[i]
			var x := lerpf(CARD - SMALL, CARD + GAP + slot * (SMALL + GAP), e)
			var r := Rect2(Vector2(x, (CARD - SMALL) * 0.5), Vector2(SMALL, SMALL))
			_card(r, k, i, false, e)
			slot += 1
	_card(Rect2(Vector2.ZERO, Vector2(CARD, CARD)), selected, si, true, 1.0)
	# the throw button and the item's name under the card
	var ky := CARD + 20.0
	var kw := UiKit.key_cap(self, Vector2(0, ky), UiKit.key_for("subweapon"), 15)
	UiKit.text(self, Vector2(kw + 6, ky), String(Player.SUB_NAMES.get(selected, "")).to_upper(), 15, UiKit.CREAM, 4)


func _card(r: Rect2, k: String, i: int, main: bool, a: float) -> void:
	var n := int(counts.get(k, 0))
	var tint := UiKit.PAPER
	if main and _flash > 0.0:
		tint = tint.lerp(UiKit.GOLD, _flash * 0.6)
	elif _gained.has(k) and _flash > 0.0:
		tint = tint.lerp(UiKit.GOLD, _flash * 0.5)
	UiKit.draw_paper(self, UiKit.torn(r, 40 + i, 2.5, 7.0), Color(tint, a), 0.3 * a)
	var ia := (1.0 if n > 0 else 0.35) * a
	var s := r.size.x / CARD
	_icon(k, r.get_center() + Vector2(-3, 2) * s, s, ia)
	var t := "%d" % n
	var fs := int(round((UiKit.M if main else UiKit.S) * 1.0))
	var tw := UiKit.text_width(t, fs)
	UiKit.text(self, r.end - Vector2(tw + 5, 4), t, fs, Color(UiKit.RED if n == 0 else UiKit.INK, a))
	if not main:
		UiKit.text(self, r.position + Vector2(4, 14), str(i + 1), 12, Color(UiKit.INK, 0.6 * a))


## The items in ink and red, as on a printed leaflet.
func _icon(k: String, c: Vector2, s: float, a: float) -> void:
	var ink := Color(UiKit.INK, a)
	var red := Color(UiKit.RED, a)
	match k:
		"molotov":
			draw_rect(Rect2(c + Vector2(-8, -4) * s, Vector2(16, 20) * s), ink)
			draw_rect(Rect2(c + Vector2(-3, -13) * s, Vector2(6, 10) * s), ink)
			draw_rect(Rect2(c + Vector2(-5, 2) * s, Vector2(10, 8) * s), Color(UiKit.PAPER, a))
			draw_line(c + Vector2(0, -13) * s, c + Vector2(2, -19) * s, red, 2.5 * s)
			draw_colored_polygon(PackedVector2Array([c + Vector2(-4, -19) * s, c + Vector2(2, -30) * s,
				c + Vector2(6, -18) * s]), red)
		"smoke":
			draw_rect(Rect2(c + Vector2(-7, -4) * s, Vector2(14, 20) * s), ink)
			draw_rect(Rect2(c + Vector2(-8, -7) * s, Vector2(16, 4) * s), red)
			for p in [Vector2(-8, -14), Vector2(1, -19), Vector2(9, -13)]:
				draw_arc(c + p * s, 5.5 * s, 0, TAU, 14, ink, 2.0 * s)
		"dynamite":
			for x in [-9.0, -1.0, 7.0]:
				draw_rect(Rect2(c + Vector2(x - 3, -8) * s, Vector2(7, 24) * s), red)
			draw_rect(Rect2(c + Vector2(-13, 2) * s, Vector2(24, 4) * s), ink)
			draw_line(c + Vector2(0, -8) * s, c + Vector2(6, -18) * s, ink, 2.0 * s)
			draw_circle(c + Vector2(6, -19) * s, 2.6 * s, red)
		"flare":
			draw_rect(Rect2(c + Vector2(-4, -4) * s, Vector2(8, 22) * s), red)
			draw_rect(Rect2(c + Vector2(-5, -7) * s, Vector2(10, 4) * s), ink)
			for j in 6:
				var d := Vector2.from_angle(j * TAU / 6.0 - PI * 0.5)
				draw_line(c + (Vector2(0, -15) + d * 3.0) * s, c + (Vector2(0, -15) + d * 9.0) * s, ink, 2.0 * s)
