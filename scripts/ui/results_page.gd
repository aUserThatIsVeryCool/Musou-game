class_name ResultsPage
extends Control
## The results screen as a newspaper front page. After a victory it is the uprising's own paper, THE RED BANNER,
## with a big headline for the stage ("KALDOR RISES", "BLACKWATER FALLS"); the grades, KOs, experience and bonus
## objectives are its articles, the fighter's portrait is printed in halftone and the rank is stamped on in red
## ink. After a defeat it is the Directorate's grey HERALD gloating over the uprising, with the rebels' answer
## stamped on it in red.

const PAGE := Vector2(1340, 1000)
const HEADLINES := {
	"foundry": ["THE IRONWORKS RISE", "ORDER RESTORED AT THE IRONWORKS"],
	"prison": ["BLACKWATER FALLS", "BLACKWATER BREAKOUT FOILED"],
	"radio": ["KALDOR HEARS THE CALL", "TRAITORS' BROADCAST SILENCED"],
	"harbour": ["THE OBEDIENCE IS SUNK", "THE FLEET HAS LANDED"],
	"dam": ["THE LIGHTS ARE OUT", "THE DAM STILL OBEYS HIM"],
	"kaldor": ["KALDOR RISES", "THE UPRISING IS CRUSHED"],
}
const RANK_TITLES := {"S": "Legend of the Revolution", "A": "Hero of the Uprising", "B": "Banner Bearer",
	"C": "Freedom Fighter"}

var buttons: HBoxContainer
var first_button: Button
var _page: PaperPanel
var _reveal: Array = []
var _rank_stamp: PrintStamp
var _best_stamp: PrintStamp
var _answer: PrintStamp
var _backdrop: ColorRect
static var _halftone: Shader


## victory, the battle's results(), Campaign info {new_best, unlocked}, and who fought: [fighter, experience from KOs, bonus
## experience {rank, first_clear, total}] for one or both of them.
func build(victory: bool, res: Dictionary, info: Dictionary, team: Array) -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	_backdrop = ColorRect.new()
	_backdrop.color = Color(UiKit.INK, 0.0)
	_backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_backdrop)
	var holder := Control.new()   # centres the page; the page itself slides in
	holder.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(holder)
	_page = PaperPanel.create(PaperPanel.Look.PAPER if victory else PaperPanel.Look.GREY, Vector4(46, 26, 46, 30), 31)
	_page.shadow = 0.6
	_page.custom_minimum_size = PAGE
	_page.position = -PAGE * 0.5
	_page.rotation_degrees = -0.6
	_page.pivot_offset = PAGE * 0.5
	holder.add_child(_page)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	_page.add_child(v)
	var st: Dictionary = Campaign.stage()
	var sid := Campaign.stage_id()
	var ink := UiKit.INK
	# masthead
	var mast := HBoxContainer.new()
	mast.alignment = BoxContainer.ALIGNMENT_CENTER
	mast.add_theme_constant_override("separation", 22)
	v.add_child(mast)
	mast.add_child(_emblem(victory))
	var mt := UiKit.label("THE RED BANNER" if victory else "THE DIRECTORATE HERALD", 64, ink, 0, UiKit.display_font())
	mast.add_child(mt)
	mast.add_child(_emblem(victory))
	v.add_child(_rule(3.0))
	var date := HBoxContainer.new()
	v.add_child(date)
	var issue := "No. %d" % (Campaign.current + 1)
	date.add_child(_small(issue, HORIZONTAL_ALIGNMENT_LEFT))
	date.add_child(_small(("Voice of the uprising  -  printed in secret, pass it on" if victory else
			"Official organ of the Ministry of Order  -  by authority of the Directorate"), HORIZONTAL_ALIGNMENT_CENTER))
	date.add_child(_small(String(st.place).replace("  -  ", ", "), HORIZONTAL_ALIGNMENT_RIGHT))
	v.add_child(_rule(5.0))
	# headline
	var hl: Array = HEADLINES.get(sid, ["THE UPRISING WINS", "THE UPRISING IS CRUSHED"])
	var head := UiKit.label(String(hl[0] if victory else hl[1]), 84, UiKit.RED if victory else ink, 0, UiKit.display_font())
	head.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(head)
	var sub_text := String(res.get("end_text", ""))
	if victory:
		var sub := UiKit.label(sub_text, UiKit.M, ink, 0, UiKit.italic_font())
		sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		sub.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		sub.custom_minimum_size.x = PAGE.x - 120.0   # wrap at the page width from the first layout on
		v.add_child(sub)
	else:
		var sub := UiKit.label("The Iron Guard has restored calm. Citizens are reminded that the curfew remains in force.",
				UiKit.M, ink, 0, UiKit.italic_font())
		sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		v.add_child(sub)
	v.add_child(_rule(1.5))
	# the articles
	var cols := HBoxContainer.new()
	cols.add_theme_constant_override("separation", 18)
	cols.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(cols)
	cols.add_child(_tally(victory, res))
	cols.add_child(_vrule())
	cols.add_child(_pair(team) if team.size() > 1 else (_fighter(team[0][0], team[0][1], team[0][2]) if team.size() == 1 \
			else _fighter(null, 0, {})))
	cols.add_child(_vrule())
	cols.add_child(_other_news(victory, res, info))
	v.add_child(_rule(1.5))
	buttons = HBoxContainer.new()
	buttons.alignment = BoxContainer.ALIGNMENT_CENTER
	buttons.add_theme_constant_override("separation", 16)
	v.add_child(buttons)


## Fades the backdrop in, slides the page up, reveals the grades one after another, then stamps the rank.
func play() -> void:
	modulate.a = 1.0
	_page.reset_size()   # fit the page to its text, centred on screen
	_page.position = -_page.size * 0.5
	_page.pivot_offset = _page.size * 0.5
	var tw := create_tween().set_parallel(true).set_ignore_time_scale(true)
	tw.tween_property(_backdrop, "color:a", 0.84, 0.8)
	_page.modulate.a = 0.0
	var home := _page.position
	_page.position = home + Vector2(0, 60)
	tw.tween_property(_page, "modulate:a", 1.0, 0.5)
	tw.tween_property(_page, "position", home, 0.6).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	Sfx.event("ui_open")
	var delay := 0.8
	for gl in _reveal:
		(gl as CanvasItem).modulate.a = 0.0
		var t2: Tween = (gl as Node).create_tween().set_ignore_time_scale(true)
		t2.tween_interval(delay)
		t2.tween_property(gl, "modulate:a", 1.0, 0.15)
		t2.tween_callback(func(): Sfx.event("ui_type"))
		if gl == _reveal[-1]:   # the typewriter's bell at the end of the line
			t2.tween_interval(0.15)
			t2.tween_callback(func(): Sfx.event("ui_bell"))
		delay += 0.3
	if _rank_stamp:
		_rank_stamp.slam(delay + 0.3, -1.0)
	if _best_stamp:
		_best_stamp.slam(delay + 1.1, -1.0)
	if _answer:
		_answer.slam(1.6, -1.0)


# --- building blocks ------------------------------------------------------------------------------------------

func _emblem(rebel: bool) -> TextureRect:
	var e := TextureRect.new()
	e.texture = UiKit.emblem(rebel)
	e.custom_minimum_size = Vector2(70, 70)
	e.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	e.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	e.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	return e


func _rule(h: float) -> ColorRect:
	var r := ColorRect.new()
	r.color = UiKit.INK
	r.custom_minimum_size = Vector2(0, h)
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return r


func _vrule() -> ColorRect:
	var r := ColorRect.new()
	r.color = Color(UiKit.INK, 0.8)
	r.custom_minimum_size = Vector2(1.5, 0)
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return r


func _small(t: String, align: HorizontalAlignment) -> Label:
	var l := UiKit.label(t, 15, UiKit.INK, 0, UiKit.italic_font())
	l.horizontal_alignment = align
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return l


func _column(title: String, w: float) -> VBoxContainer:
	var c := VBoxContainer.new()
	c.custom_minimum_size = Vector2(w, 0)
	c.add_theme_constant_override("separation", 5)
	var h := UiKit.label(title, UiKit.M + 4, UiKit.INK, 0, UiKit.display_font())
	c.add_child(h)
	return c


## Body text wrapped at the width w. The width is set up front: a wrapped label with no width yet would ask for
## one line per word, and the page would grow to fit that first, too tall layout.
func _text(t: String, col := UiKit.INK, font: Font = null, size := UiKit.S + 1, w := 360.0) -> Label:
	var l := UiKit.label(t, size, col, 0, font)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size.x = w
	return l


func _tally(victory: bool, res: Dictionary) -> VBoxContainer:
	var c := _column("THE TALLY", 400)
	c.add_child(_text("How the day was won, as our correspondent counted it." if victory else
			"Losses reported by the Ministry.", UiKit.INK, UiKit.italic_font(), UiKit.S + 1, 400.0))
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 14)
	grid.add_theme_constant_override("v_separation", 2)
	c.add_child(grid)
	for g in res.get("grades", []):
		grid.add_child(_cell(String(g[0]), UiKit.bold_font()))
		grid.add_child(_cell(String(g[1])))
		var gl := UiKit.label(String(g[2]) if victory else "-", UiKit.M + 4, UiKit.RED, 0, UiKit.display_font())
		grid.add_child(gl)
		if victory:
			_reveal.append(gl)
	grid.add_child(_cell("Max combo", UiKit.bold_font()))
	grid.add_child(_cell("%d hits" % Game.max_combo))
	grid.add_child(Control.new())
	for e in res.get("extra", []):
		grid.add_child(_cell(String(e[0]), UiKit.bold_font()))
		grid.add_child(_cell(String(e[1])))
		grid.add_child(Control.new())
	if not victory:   # the uprising's answer, stamped on the Herald in red
		c.add_child(_space())
		var box := Control.new()
		box.custom_minimum_size = Vector2(400, 176)
		c.add_child(box)
		_answer = PrintStamp.create("THE RED BANNER", "WILL RISE AGAIN", UiKit.RED, 48, false, 34)
		_answer.tilt = -5.0
		box.add_child(_answer)
		_answer.position = Vector2(200, 88) - _answer.custom_minimum_size * 0.5
		_answer.modulate.a = 0.0
	return c


## A table cell: one line, no wrapping.
func _cell(t: String, font: Font = null) -> Label:
	var l := UiKit.label(t, UiKit.S + 1, UiKit.INK, 0, font)
	l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	return l


func _fighter(pl: Player, ko_xp: int, bonus: Dictionary) -> VBoxContainer:
	var c := _column("THE FIGHTER", 380)
	c.add_child(_photograph(Game.character, Vector2(380, 230)))
	if pl == null or not is_instance_valid(pl):
		return c
	c.add_child(_text("%s, %s. Photograph smuggled out of the district." % [Fighters.known_as(pl.char_id),
			Fighters.title_of(pl.char_id)], UiKit.INK,
			UiKit.italic_font(), 15, 380.0))
	var total := ko_xp + int(bonus.get("total", 0))
	c.add_child(UiKit.label("+%d EXPERIENCE" % total, UiKit.M + 4, UiKit.RED, 0, UiKit.display_font()))
	var parts := PackedStringArray(["KOs +%d" % ko_xp])
	if int(bonus.get("rank", 0)) > 0:
		parts.append("rank +%d" % int(bonus.rank))
	if int(bonus.get("first_clear", 0)) > 0:
		parts.append("first clear +%d" % int(bonus.first_clear))
	c.add_child(_text(",  ".join(parts)))
	c.add_child(_text(_levels(pl), UiKit.INK, UiKit.bold_font()))
	c.add_child(_xp_bar(pl, 360.0))
	for u in Progression.unlocks_between(pl.char_id, pl.start_level, pl.level):
		c.add_child(_text("New o%s" % u.substr(1) if u.begins_with("Outfit: ") else "New move: %s" % u, UiKit.RED_DEEP,
				UiKit.bold_font()))
	var nxt := Progression.next_unlock(pl.char_id, pl.level)
	if not nxt.is_empty():
		c.add_child(_text("Next, at level %d: %s" % nxt, UiKit.INK, UiKit.italic_font(), 15))
	return c


## Both of them side by side: photograph, name, experience and level; and what they have learned under it.
func _pair(team: Array) -> VBoxContainer:
	const W := 184.0
	var c := _column("THE FIGHTERS", 380)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	c.add_child(row)
	for t in team:
		var pl: Player = t[0]
		var v := VBoxContainer.new()
		v.add_theme_constant_override("separation", 3)
		v.custom_minimum_size.x = W
		row.add_child(v)
		v.add_child(_photograph(pl.char_id, Vector2(W, 168), 46.0))
		v.add_child(_text(Fighters.known_as(pl.char_id).to_upper(), UiKit.INK, UiKit.display_font(), UiKit.S + 4, W))
		v.add_child(UiKit.label("+%d XP" % (int(t[1]) + int(t[2].get("total", 0))), UiKit.M, UiKit.RED, 0, UiKit.display_font()))
		v.add_child(_text(_levels(pl), UiKit.INK, UiKit.bold_font(), UiKit.S, W))
		v.add_child(_xp_bar(pl, W))
	c.add_child(_text("Photographs smuggled out of the district.", UiKit.INK, UiKit.italic_font(), 15, 380.0))
	for t in team:
		var pl: Player = t[0]
		var who := Fighters.short_name(pl.char_id)
		for u in Progression.unlocks_between(pl.char_id, pl.start_level, pl.level).slice(0, 3):
			c.add_child(_text("New for %s: %s" % [who, "o" + u.substr(1) if u.begins_with("Outfit: ") else u], UiKit.RED_DEEP,
					UiKit.bold_font(), UiKit.S))
	return c


## A portrait as it is printed in the paper.
func _photograph(who: String, px: Vector2, dots := 72.0) -> TextureRect:
	var photo := TextureRect.new()
	photo.texture = load("res://assets/portraits/%s.png" % who) if ResourceLoader.exists(
			"res://assets/portraits/%s.png" % who) else UiKit.emblem(true)
	photo.custom_minimum_size = px
	photo.texture_repeat = CanvasItem.TEXTURE_REPEAT_DISABLED   # the paper round it repeats
	photo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	photo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	var sm := ShaderMaterial.new()
	sm.shader = _halftone_shader()
	sm.set_shader_parameter("cells", dots)
	photo.material = sm
	return photo


static func _levels(pl: Player) -> String:
	return "Level %d" % pl.level if pl.level == pl.start_level else "Level %d  >  Level %d" % [pl.start_level, pl.level]


func _xp_bar(pl: Player, w: float) -> Control:
	var prog := Progression.progress(Campaign.fighter_xp(pl.char_id))
	var bar := Control.new()
	bar.custom_minimum_size = Vector2(w, 8)
	var f := float(prog.x) / float(prog.y) if prog.y > 0 else 1.0
	bar.draw.connect(func():
		bar.draw_rect(Rect2(Vector2.ZERO, bar.size), Color(UiKit.INK, 0.2))
		bar.draw_rect(Rect2(Vector2.ZERO, Vector2(bar.size.x * f, bar.size.y)), UiKit.INK)
		bar.draw_rect(Rect2(Vector2.ZERO, bar.size), UiKit.INK, false, 1.0))
	return bar


func _other_news(victory: bool, res: Dictionary, info: Dictionary) -> VBoxContainer:
	var c := _column("OTHER NEWS", 360)
	for b in res.get("bonus", []):
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 8)
		row.add_child(_check(bool(b[1])))
		var l := _text(String(b[0]), UiKit.INK if b[1] else Color(UiKit.INK, 0.55), UiKit.bold_font() if b[1] else null,
				UiKit.S + 1, 328.0)
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(l)
		c.add_child(row)
	if String(info.get("unlocked", "")) != "":
		c.add_child(_text("Now open: %s" % info.unlocked, UiKit.RED_DEEP, UiKit.bold_font()))
	for id in Campaign.joined:
		c.add_child(_newcomer(id))
	if not victory:
		c.add_child(_text(String(res.get("end_text", "")), UiKit.RED_DEEP, UiKit.italic_font(), UiKit.S + 3, 350.0))
	c.add_child(_space())
	# the rank, stamped on in red ink
	var rank := String(res.get("rank", ""))
	var stamp_box := Control.new()
	stamp_box.custom_minimum_size = Vector2(360, 160)
	c.add_child(stamp_box)
	if victory and rank != "":
		_rank_stamp = PrintStamp.create("RANK " + rank, RANK_TITLES.get(rank, "").to_upper(),
				UiKit.GOLD.darkened(0.25) if rank == "S" else UiKit.RED, 64)
		_rank_stamp.tilt = -8.0
		stamp_box.add_child(_rank_stamp)
		_rank_stamp.position = Vector2(170, 76) - _rank_stamp.custom_minimum_size * 0.5
		_rank_stamp.modulate.a = 0.0
	else:
		var none := UiKit.label(("Recruit" if Game.ko_count < 300 else "Martyr of the Uprising").to_upper(), UiKit.M,
				UiKit.INK, 0, UiKit.display_font())
		none.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		none.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		none.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		stamp_box.add_child(none)
	if victory:
		c.add_child(_text("Score  %d" % int(res.get("score", 0)), UiKit.INK, UiKit.bold_font(), UiKit.M))
		var rec := Campaign.record(Campaign.stage_id(), Game.character)
		if info.get("new_best", false):
			_best_stamp = PrintStamp.create("NEW BEST!", "", UiKit.GOLD.darkened(0.3), UiKit.M + 4)
			_best_stamp.tilt = 6.0
			stamp_box.add_child(_best_stamp)
			_best_stamp.position = Vector2(230, 120)
			_best_stamp.modulate.a = 0.0
		elif not rec.is_empty():
			c.add_child(_text("Best: %s  (%d)" % [rec.get("rank", "-"), int(rec.get("score", 0))]))
	return c


## Somebody who joined the uprising in this battle: their photograph and a line about it.
func _newcomer(id: String) -> Control:
	var f: Dictionary = Fighters.card(id)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	var photo := TextureRect.new()
	var p := "res://assets/portraits/%s.png" % id
	photo.texture = load(p) if ResourceLoader.exists(p) else UiKit.emblem(true)
	photo.custom_minimum_size = Vector2(92, 92)
	photo.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	photo.texture_repeat = CanvasItem.TEXTURE_REPEAT_DISABLED
	photo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	photo.draw.connect(func(): photo.draw_rect(Rect2(Vector2.ZERO, photo.size), UiKit.INK, false, 2.0))
	row.add_child(photo)
	var t := VBoxContainer.new()
	t.add_theme_constant_override("separation", 0)
	t.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	t.add_child(UiKit.label("%s JOINS US" % f.name, UiKit.M + 2, UiKit.RED, 0, UiKit.display_font()))
	t.add_child(_text("%s, new in the fighter select." % (String(f.title).substr(0, 1).to_upper() + String(f.title).substr(1)),
			UiKit.INK, UiKit.bold_font(), UiKit.S, 252.0))
	row.add_child(t)
	return row


func _space() -> Control:
	var s := Control.new()
	s.size_flags_vertical = Control.SIZE_EXPAND_FILL
	s.custom_minimum_size = Vector2(0, 8)
	return s


func _check(done: bool) -> Control:
	var b := Control.new()
	b.custom_minimum_size = Vector2(22, 22)
	b.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	b.draw.connect(func():
		b.draw_rect(Rect2(2, 3, 17, 17), UiKit.INK, false, 2.0)
		if done:
			b.draw_polyline(PackedVector2Array([Vector2(4, 11), Vector2(9, 17), Vector2(21, 1)]), UiKit.RED, 3.5))
	return b


static func _halftone_shader() -> Shader:
	if _halftone != null:
		return _halftone
	var sh := Shader.new()
	sh.code = """shader_type canvas_item;
// A newspaper halftone: ink dots on a 45 degree screen, bigger where the picture is darker.
uniform float cells = 72.0;

void fragment() {
	mat2 rot = mat2(vec2(0.7071, 0.7071), vec2(-0.7071, 0.7071));
	vec2 g = rot * (UV * cells);
	vec2 cell = floor(g) + 0.5;
	vec2 suv = clamp(transpose(rot) * cell / cells, 0.0, 1.0);
	vec4 c = texture(TEXTURE, suv);
	float l = mix(1.0, dot(c.rgb, vec3(0.3, 0.59, 0.11)), c.a);
	float r = (1.0 - l) * 0.68;
	float d = length(fract(g) - 0.5);
	float dotm = 1.0 - smoothstep(r - 0.08, r + 0.08, d);
	COLOR = vec4(0.075, 0.065, 0.065, dotm * 0.92);
}
"""
	_halftone = sh
	return sh
