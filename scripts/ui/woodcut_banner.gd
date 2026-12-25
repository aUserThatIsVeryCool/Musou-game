class_name WoodcutBanner
extends Control
## A printed ribbon banner in the woodcut manner: a red band with folded, hatch-shaded tails, the heading cut out
## in cream, and a strip of paper under it for the details. It unrolls from the middle, holds, and lifts away.
## Used for LEVEL UP (with the moves it unlocked) and when a new fighter joins (with their portrait).

const BAND_W := 760.0
const BAND_H := 96.0
const TAIL := 70.0
const PICTURE := 158.0

var heading := ""
var details: PackedStringArray = []
var picture: Texture2D         # pinned to the left end of the band on a scrap of paper ...
var picture_right: Texture2D   # ... and one to the right end
var _unroll := 0.0
var _text_a := 0.0


static func create(h: String, lines: PackedStringArray) -> WoodcutBanner:
	var b := WoodcutBanner.new()
	b.heading = h
	b.details = lines
	return b


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	custom_minimum_size = Vector2(BAND_W + TAIL * 2.0, BAND_H + 30.0 + details.size() * 30.0 + 30.0)
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	size = custom_minimum_size


func _set_unroll(v: float) -> void:
	_unroll = v
	queue_redraw()


func _set_text(v: float) -> void:
	_text_a = v
	queue_redraw()


## Unrolls the banner, holds it for `hold` seconds, then lifts it away and frees it.
func play(hold: float) -> void:
	modulate.a = 1.0
	var tw := create_tween().set_ignore_time_scale(true)
	tw.tween_method(_set_unroll, 0.0, 1.0, 0.32).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tw.tween_method(_set_text, 0.0, 1.0, UiKit.T_IN)
	tw.tween_interval(hold)
	tw.tween_property(self, "modulate:a", 0.0, UiKit.T_OUT)
	tw.parallel().tween_property(self, "position:y", position.y - 24.0, UiKit.T_OUT)
	tw.tween_callback(queue_free)


func _draw() -> void:
	var cx := size.x * 0.5
	var half := BAND_W * 0.5 * _unroll
	var y0 := 8.0
	# the tails, folded behind the band
	if _unroll > 0.6:
		var ta := (_unroll - 0.6) / 0.4
		for side in [-1.0, 1.0]:
			var x_in: float = cx + side * (half - 20.0)
			var x_out: float = cx + side * (half + TAIL * ta)
			var tail := PackedVector2Array([Vector2(x_in, y0 + 22), Vector2(x_out, y0 + 22),
				Vector2(x_out - side * 26.0 * ta, y0 + 22 + BAND_H * 0.5), Vector2(x_out, y0 + 22 + BAND_H),
				Vector2(x_in, y0 + 22 + BAND_H)])
			UiKit.draw_print(self, tail, UiKit.RED_DEEP, 0.3)
			UiKit.draw_hatch(self, tail, Color(UiKit.INK, 0.55), 72.0)
			draw_polyline(tail + PackedVector2Array([tail[0]]), UiKit.INK, 2.0)
			# the fold
			var fold := PackedVector2Array([Vector2(cx + side * half, y0 + BAND_H), Vector2(x_in, y0 + 22 + BAND_H),
				Vector2(cx + side * (half - 20.0), y0 + BAND_H)])
			draw_colored_polygon(fold, UiKit.INK)
	if half < 2.0:
		return
	var band := PackedVector2Array([Vector2(cx - half, y0), Vector2(cx + half, y0), Vector2(cx + half, y0 + BAND_H),
		Vector2(cx - half, y0 + BAND_H)])
	var sh := band.duplicate()
	for i in sh.size():
		sh[i] += Vector2(6, 8)
	draw_colored_polygon(sh, Color(0, 0, 0, 0.35))
	UiKit.draw_print(self, band, UiKit.RED, 0.35)
	# woodcut shading at the top and bottom of the band
	UiKit.draw_hatch(self, PackedVector2Array([Vector2(cx - half, y0 + BAND_H * 0.78), Vector2(cx + half, y0 + BAND_H * 0.78),
		Vector2(cx + half, y0 + BAND_H), Vector2(cx - half, y0 + BAND_H)]), Color(UiKit.RED_DEEP, 0.9), 64.0)
	draw_line(Vector2(cx - half, y0 + 7), Vector2(cx + half, y0 + 7), Color(UiKit.CREAM, 0.6), 2.0)
	draw_line(Vector2(cx - half, y0 + BAND_H - 7), Vector2(cx + half, y0 + BAND_H - 7), Color(UiKit.CREAM, 0.6), 2.0)
	draw_polyline(band + PackedVector2Array([band[0]]), UiKit.INK, 3.0)
	if _text_a <= 0.01:
		return
	var f := UiKit.display_font()
	var hs := UiKit.HEADLINE
	var hx := PICTURE if picture else 0.0      # the heading stands in the middle of what the portraits leave free
	var hw := size.x - hx - (PICTURE if picture_right else 0.0)
	draw_string_outline(f, Vector2(hx, y0 + BAND_H * 0.5 + hs * 0.36 + 3), heading, HORIZONTAL_ALIGNMENT_CENTER,
			hw, hs, 8, Color(UiKit.INK, _text_a))
	draw_string(f, Vector2(hx, y0 + BAND_H * 0.5 + hs * 0.36), heading, HORIZONTAL_ALIGNMENT_CENTER, hw, hs,
			Color(UiKit.CREAM, _text_a))
	if details.is_empty():
		return
	# the paper strip with the details
	var pw := 0.0
	for d in details:
		pw = maxf(pw, UiKit.text_width(d, UiKit.M, UiKit.bold_font()))
	var pr := Rect2(cx - pw * 0.5 - 26, y0 + BAND_H + 14, pw + 52, details.size() * 32.0 + 14)
	UiKit.draw_paper(self, UiKit.torn(pr, 12, 3.0, 9.0), Color(UiKit.PAPER, _text_a), 0.3 * _text_a)
	for i in details.size():
		var col := UiKit.RED_DEEP if details[i].begins_with("NEW") else UiKit.INK
		draw_string(UiKit.bold_font(), Vector2(pr.position.x, pr.position.y + 33 + i * 32.0), details[i],
				HORIZONTAL_ALIGNMENT_CENTER, pr.size.x, UiKit.M, Color(col, _text_a))
	for side in [-1.0, 1.0]:
		var pic := picture if side < 0.0 else picture_right
		if pic == null:
			continue
		draw_set_transform(Vector2(cx + side * (half - PICTURE * 0.5 - 6.0), y0 + BAND_H * 0.5 + 6.0), deg_to_rad(4.0 * side))
		var q := Rect2(-PICTURE * 0.5, -PICTURE * 0.5, PICTURE, PICTURE)
		UiKit.draw_paper(self, UiKit.torn(q, 14 if side < 0.0 else 23, 3.0, 10.0), Color(UiKit.PAPER, _text_a), 0.4 * _text_a)
		draw_texture_rect(pic, q.grow(-7.0), false, Color(1, 1, 1, _text_a))
		draw_set_transform(Vector2.ZERO)
