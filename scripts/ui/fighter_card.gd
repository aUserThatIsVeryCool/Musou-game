class_name FighterCard
extends Button
## One fighter in the fighter select and in the training yard's list: an identity card with their photograph,
## name and level. The card of the fighter in the light turns red. Somebody who still has to be earned is a black
## shape behind a padlock, with how much of it is done; whoever has just been earned carries a NEW stamp.

const SIZE := Vector2(206, 112)
const PHOTO := 96.0
const SHAPE := Color(0.045, 0.04, 0.045)   # the black shape of somebody not won over yet

var id := "mara"
var chosen := false: set = _set_chosen
var open_to_all := false       # the training yard: everybody can be tried, locked or not
var _photo: Texture2D
var _first := ""
var _last := ""
var _over := 0.0               # 0..1: how far the red has come up
var _shake := 0.0              # a locked card shakes its head


static func create(who: String, anyone := false) -> FighterCard:
	var c := FighterCard.new()
	c.id = who
	c.open_to_all = anyone
	return c


func _ready() -> void:
	flat = true
	focus_mode = Control.FOCUS_ALL
	custom_minimum_size = SIZE
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	for s in ["normal", "hover", "focus", "pressed", "hover_pressed", "disabled"]:
		add_theme_stylebox_override(s, StyleBoxEmpty.new())
	var p := "res://assets/portraits/%s.png" % id
	_photo = load(p) if ResourceLoader.exists(p) else UiKit.emblem(true)
	var n := String(Fighters.card(id).name)
	_first = n.get_slice(" ", 0)
	_last = n.substr(_first.length() + 1)
	mouse_entered.connect(func(): grab_focus())
	focus_entered.connect(func(): Sfx.event("ui_move"))
	# the photograph is much smaller than the picture: its own layer, with smooth scaling
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS


func is_locked() -> bool:
	return Fighters.locked(id)


## Cannot be picked (yet): the card shakes its head.
func refuse() -> void:
	_shake = 1.0
	Sfx.event("ui_open", null, 2.0, 0.72)
	set_process(true)


func _set_chosen(on: bool) -> void:
	if chosen == on:
		return
	chosen = on
	set_process(true)
	queue_redraw()


func _process(delta: float) -> void:
	_over = move_toward(_over, 1.0 if chosen else 0.0, delta * 7.0)
	_shake = maxf(0.0, _shake - delta * 2.6)
	queue_redraw()
	if _shake <= 0.0 and (_over <= 0.0 or _over >= 1.0):
		set_process(false)


func _draw() -> void:
	var away := is_locked()
	var dim := away and not open_to_all
	var off := Vector2(sin(_shake * 26.0) * 7.0 * _shake, 0.0)
	draw_set_transform(off)
	var r := Rect2(Vector2(4, 2), size - Vector2(10, 8))
	# the card: a block of ink that turns red under the chosen one
	var block := UiKit.slanted(r, 9.0)
	var under := block.duplicate()
	for i in under.size():
		under[i] += Vector2(4, 5)
	draw_colored_polygon(under, Color(0, 0, 0, 0.35))
	UiKit.draw_print(self, block, Color(UiKit.INK, 0.92).lerp(UiKit.RED if not dim else UiKit.RED_DEEP.darkened(0.25), _over), 0.3)
	# its edge on the left, as on the menu's buttons
	var edge := UiKit.slanted(Rect2(r.position, Vector2(14.0, r.size.y)), 9.0)
	draw_colored_polygon(edge, (UiKit.RED if not dim else UiKit.RED_DEEP).lerp(UiKit.GOLD, _over))
	# the photograph on a scrap of paper
	var pr := Rect2(r.position + Vector2(10, (r.size.y - PHOTO) * 0.5), Vector2(PHOTO, PHOTO))
	UiKit.draw_paper(self, UiKit.torn(pr.grow(-1.0), 20 + Fighters.ORDER.find(id), 2.0, 9.0),
			UiKit.PAPER if not dim else UiKit.PAPER_GREY.darkened(0.25), 0.25)
	draw_texture_rect(_photo, pr.grow(-4.0), false, SHAPE if dim else Color.WHITE)
	if dim:
		_padlock(pr.get_center() + Vector2(0, 14), 1.0)
	# name and level
	var x := pr.end.x + 9.0
	var w := r.end.x - x - 6.0
	var ink := UiKit.CREAM if not dim else UiKit.CREAM_DIM.lerp(UiKit.CREAM, _over)
	_fitted(Vector2(x, r.position.y + 33), _first, 25, w, ink)
	_fitted(Vector2(x, r.position.y + 58), _last, 25, w, ink)
	if away:
		_missing(Vector2(x, r.position.y + 66), w)
	else:
		var lv := "LV %d" % Campaign.fighter_level(id)
		var lr := Rect2(x + 1, r.position.y + 70, UiKit.text_width(lv, UiKit.S) + 14, 21)
		UiKit.draw_print(self, UiKit.slanted(lr, 4.0), UiKit.GOLD, 0.3)
		UiKit.text(self, lr.position + Vector2(7, 17), lv, UiKit.S, UiKit.INK)
	if Campaign.unseen.has(id):
		_new_stamp(Vector2(r.position.x + 20, r.position.y + 22))
	draw_set_transform(Vector2.ZERO)


## A name in the display type, smaller if it would not fit.
func _fitted(at: Vector2, s: String, fs: int, w: float, col: Color) -> void:
	while fs > 14 and UiKit.text_width(s, fs) > w:
		fs -= 1
	UiKit.text(self, at, s, fs, col)


## How much of what it takes is done: a small bar with the numbers under it.
func _missing(at: Vector2, w: float) -> void:
	var need := int(Fighters.LOCKS[id].need)
	var f := clampf(float(Fighters.progress(id)) / maxf(1.0, float(need)), 0.0, 1.0)
	if need > 1:
		var b := Rect2(at + Vector2(1, 4), Vector2(w - 4, 6))
		draw_rect(b, Color(UiKit.INK, 0.9))
		draw_rect(Rect2(b.position, Vector2(b.size.x * f, b.size.y)), UiKit.GOLD)
		draw_rect(b, Color(UiKit.CREAM_DIM, 0.8), false, 1.0)
		_fitted(at + Vector2(1, 28), Fighters.progress_short(id), 16, w, UiKit.GOLD)
	else:
		_fitted(at + Vector2(1, 20), Fighters.progress_short(id), 16, w, UiKit.GOLD)


func _padlock(c: Vector2, s: float) -> void:
	var body := Rect2(c + Vector2(-13, -6) * s, Vector2(26, 21) * s)
	draw_arc(c + Vector2(0, -7) * s, 8.5 * s, PI, TAU, 16, UiKit.INK, 8.0 * s)
	draw_line(c + Vector2(-8.5, -8) * s, c + Vector2(-8.5, 0) * s, UiKit.INK, 8.0 * s)
	draw_line(c + Vector2(8.5, -8) * s, c + Vector2(8.5, 0) * s, UiKit.INK, 8.0 * s)
	draw_rect(body.grow(2.0), UiKit.INK)
	draw_arc(c + Vector2(0, -7) * s, 8.5 * s, PI, TAU, 16, UiKit.GOLD, 4.0 * s)
	draw_line(c + Vector2(-8.5, -8) * s, c + Vector2(-8.5, -2) * s, UiKit.GOLD, 4.0 * s)
	draw_line(c + Vector2(8.5, -8) * s, c + Vector2(8.5, -2) * s, UiKit.GOLD, 4.0 * s)
	draw_rect(body, UiKit.GOLD)
	draw_circle(c + Vector2(0, 2) * s, 3.2 * s, UiKit.INK)
	draw_line(c + Vector2(0, 2) * s, c + Vector2(0, 10) * s, UiKit.INK, 2.6 * s)


func _new_stamp(at: Vector2) -> void:
	var w := UiKit.text_width("NEW", 20) + 16.0
	draw_set_transform(at, deg_to_rad(-12.0))
	UiKit.draw_print(self, UiKit.slanted(Rect2(-w * 0.5, -14, w, 27), 3.0), UiKit.RED_BRIGHT, 0.25)
	draw_rect(Rect2(-w * 0.5 + 2, -12, w - 4, 23), UiKit.CREAM, false, 1.5)
	UiKit.text(self, Vector2(-w * 0.5 + 8, 8), "NEW", 20, UiKit.CREAM)
	draw_set_transform(Vector2.ZERO)
