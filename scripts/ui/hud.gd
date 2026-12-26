class_name Hud
extends CanvasLayer
## In-battle interface, printed like the uprising's posters and leaflets (see UiKit for the look).
##
## What shows when (see also README, "The HUD"):
## - Always: the health banner (top left), the dialogue subtitles, the objective's smoke column in the world and
##   its diamond on the screen's edge, and red danger arrows for threats the hero can't see.
## - In a fight (a soldier within CALM_RANGE, or a blow given or taken in the last CALM_TIME seconds): the Fury
##   fuse, the chosen item, the small map with the outposts' count, the KO counter, the objective leaflet and the
##   event log. Out of a fight they fade away and come back at once when the fighting starts again.
## - When it matters: a clock for timed objectives, the boss's / locked target's health, the morale tug-of-war
##   when it moves, toasts with an arrow when an outpost is attacked or lost, a LIBERATED stamp, KO milestones,
##   the LEVEL UP banner, and a few contextual prompts ("[E] Throw...") that are shown a few times and then never.
## The HUD modes (Settings / H): Full, Minimal (status, items, markers and warnings) and Hidden. M opens the
## full map (the battle goes on). The static helpers below style the menus as well.

const C_PANEL := Color(0.075, 0.065, 0.065, 0.86)
const C_HP := UiKit.RED
const C_HP_LOW := UiKit.RED_BRIGHT
const C_FURY := Color(1.0, 0.55, 0.2)
const C_RED := UiKit.RED
const C_GOLD := UiKit.GOLD

const CALM_RANGE := 20.0       # a Directorate soldier this close: in a fight
const CALM_TIME := 5.0         # seconds without a blow given or taken before the HUD calms down
const NOT_YET := "SWAP AGAIN IN"
const LOG_LINES := 3
const LOG_HOLD := 3.5
const KO_MILESTONES := {100: "A HUNDRED DOWN", 250: "THE STREETS ANSWER", 500: "THE GUARD WAVERS",
	1000: "A THOUSAND FALLEN"}
const MAP_SIZE := 800.0
const LOW_HP := 0.35           # the screen darkens below this share of health
const LENS_DROPS := 12         # drops of blood on the lens at once (Gore)

var battle: Node
var dialogue: DialogueBox
var pause_layer: Control
var end_layer: Control
var touch: TouchControls          # on-screen controls (phones / tablets)
var status: HudStatus
var pair: HudPartner              # the other one of the two fighters (Duo)
var _pair_holder: Control
var _mine: Player                 # whose health, Fury and so on are shown ...
var _links: Array = []            # ... and what is connected to them: [signal, callable]
var _sub_holder: Control
var _badge_holder: Control
var _badge: KitBadge
var sub_bar: SubBar
var minimap: Minimap
var overlay: HudOverlay

var _root: Control
var _layer_min: Control           # shown in the Full and Minimal modes
var _layer_full: Control          # shown in the Full mode only
var _calm_items: Array[Control] = []   # fade out of a fight
var _banners: Array = []        # [banner, seconds] still to be shown
var _banner: WoodcutBanner
var _vignette: ColorRect
var _vig_mat: ShaderMaterial
var _vig := 0.0
var _drops: Array = []            # blood on the lens: {p: UV, top: where it landed, r, a, v (run speed), t, seed}
# the top stack: objective leaflet, clock, focus bar, morale, toast
var _stack_holder: Control
var _stack: Array[Control] = []
var _want: Dictionary = {}
var _leaflet: PaperPanel
var _objective: Label
var _events: Label
var _clock: Control
var _focus: Control
var _morale: Control
var _toast: Control
# the rest
var _map_small: Control           # holder of the small map and the outposts' line
var _outpost_line: Label
var _ko_holder: Control
var _ko: Control
var _ko_swell: Node2D
var _combo: Control
var _log_holder: Control
var _log_box: VBoxContainer
var _log_style: StyleBoxTexture
var _prompt: Control
var _fx: Control                  # stamps and the level-up banner
var _milestones: Control
var _map_layer: Control
var _full_map: Minimap
var _map_title: Label
var _legend: Control
var _map_fade := 0.0              # the small map gives way to the full one
var _pause_row: HBoxContainer
var _back_down := false         # (B) went down on the pause menu itself, not on a sheet over it
var _bars: Array[ColorRect] = []  # cinematic letterbox
var _badge_t := 0.0
const KO_GROWS := float(UiKit.L + 8) / (UiKit.M + 6)       # how large the KO counter gets at a blow
var _ko_big := false
var _softly := Vector2.ZERO        # the display takes its time to come back: [seconds before, seconds for it] (come_up_softly)
var _title_box: VBoxContainer
var _title: Label
var _subtitle: Label
var _subtitle_panel: PaperPanel
var _fade: ColorRect
var _pause_info: Label
var _controls_label: Label   # the pause menu's "How to fight" leaflet (rebuilt after a remap)
var _moves: MoveListPanel     # the move list while it is open
var _training: Control        # the training yard's options while they are open
var _pause_buttons: Array[Button] = []
var _beacon: ObjectiveBeacon

# state
var _pulse := 0.0
var _lock: Unit
var _focus_signal: Unit           # e.g. an outpost's commander stepping out (Game.focus_changed)
var _focus_unit: Unit
var _focus_lag := 1.0
var _calm := 0.0                  # 0 fighting .. 1 calm (smoothed)
var _fight := true
var _awake := 8.0                 # seconds the whole HUD stays up regardless (battle start, new objective)
var _scan := 0.0
var _scan_slow := 0.0
var _phase_names: Dictionary = {}
var _phase := ""
var _noun := "OUTPOSTS"
var _needed := 0
var _clock_info: Array = []
var _tick := -1                    # the second that was last heard
var _objective_pos := Vector3.INF
var _objective_unit: Node3D
var _morale_t := 0.0
var _morale_v := 0.0
var _morale_shown := 0.0
var _toast_t := 0.0
var _toast_text := ""
var _toast_title := ""
var _toast_pos := Vector3.INF
var _toast_col := UiKit.RED
var _ostate: Dictionary = {}       # outpost -> its last state (Minimap.outpost_state)
var _ko_n := 0
var _ko_pop := 0.0
var _combo_n := 0
var _combo_t := 0.0
var _prompt_t := 0.0
var _prompt_key := ""
var _prompt_text := ""
var _tips_now: Dictionary = {}     # tips shown in this battle (each at most once per battle)
var _fury_full := false
var _map_open := false
var _map_down := false
var _ending := false
var _last_msg := ""
var _last_msg_t := -10.0
var _stamp: Control
var _re_time := RegEx.create_from_string("(\\d+:\\d\\d|\\d+ s)$")


# --- shared style helpers (also used by the menus) ------------------------------------------------------------

static func label_settings(size: int, color := Color.WHITE, outline := 6) -> LabelSettings:
	return UiKit.label_settings(size, color, mini(outline, 5))


## The display font (Oswald).
static func heading_font() -> Font:
	return UiKit.display_font()


static func make_label(text: String, size: int, color := Color.WHITE, outline := 6) -> Label:
	var l := Label.new()
	l.text = text
	l.label_settings = label_settings(size, color, outline)
	return l


## A slanted printed bar: `fill` on ink.
static func make_bar(fill: Color, bg := Color(0.075, 0.065, 0.065, 0.88), h := 18.0) -> ProgressBar:
	var b := ProgressBar.new()
	b.show_percentage = false
	b.custom_minimum_size = Vector2(0, h)
	var sf := StyleBoxFlat.new()
	sf.bg_color = fill
	sf.skew = Vector2(0.35, 0.0)
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = Color(UiKit.INK, 0.95)
	sb.set_border_width_all(2)
	sb.skew = Vector2(0.35, 0.0)
	b.add_theme_stylebox_override("fill", sf)
	b.add_theme_stylebox_override("background", sb)
	b.max_value = 1.0
	b.step = 0.0001
	b.value = 1.0
	return b


## A slanted ink button with a red edge; red with a gold edge when it has the focus.
static func make_button(text: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(320, 52)
	b.add_theme_font_override("font", UiKit.display_font())
	b.add_theme_font_size_override("font_size", UiKit.M)
	var n := StyleBoxFlat.new()
	n.bg_color = Color(UiKit.INK, 0.9)
	n.border_color = UiKit.RED
	n.border_width_left = 6
	n.skew = Vector2(0.22, 0.0)
	n.content_margin_left = 22
	n.content_margin_right = 22
	n.shadow_color = Color(0, 0, 0, 0.35)
	n.shadow_size = 1
	n.shadow_offset = Vector2(4, 5)
	var hv := n.duplicate() as StyleBoxFlat
	hv.bg_color = UiKit.RED
	hv.border_color = UiKit.GOLD
	hv.border_width_left = 8
	var pr := hv.duplicate() as StyleBoxFlat
	pr.bg_color = UiKit.RED_DEEP
	var dis := n.duplicate() as StyleBoxFlat
	dis.bg_color = Color(UiKit.INK, 0.6)
	dis.border_color = Color(UiKit.RED, 0.4)
	b.add_theme_stylebox_override("normal", n)
	b.add_theme_stylebox_override("hover", hv)
	b.add_theme_stylebox_override("focus", hv)
	b.add_theme_stylebox_override("pressed", pr)
	b.add_theme_stylebox_override("hover_pressed", pr)
	b.add_theme_stylebox_override("disabled", dis)
	b.add_theme_color_override("font_color", UiKit.CREAM)
	b.add_theme_color_override("font_hover_color", UiKit.CREAM)
	b.add_theme_color_override("font_focus_color", UiKit.CREAM)
	b.add_theme_color_override("font_pressed_color", UiKit.CREAM)
	b.add_theme_color_override("font_disabled_color", Color(UiKit.CREAM_DIM, 0.5))
	b.pressed.connect(func():
		Sfx.event("ui_confirm")
		cb.call())
	b.focus_entered.connect(func(): Sfx.event("ui_move"))
	b.mouse_entered.connect(func(): b.grab_focus())
	return b


static func controls_text() -> String:
	return "\n".join([
		"Move: %s / Left Stick      Camera: Mouse / Right Stick      Re-center camera: %s" % [
			"".join([_kb("move_forward"), _kb("move_left"), _kb("move_back"), _kb("move_right")]), _both("cam_reset")],
		"Attack: %s      Charge Attack: %s" % [_both("attack"), _both("charge")],
		"Charge after N attacks = a different finisher (C1 - C8): see the Move List",
		"Fury (Musou) when the fuse has burnt down to the dynamite: %s" % _both("musou"),
		"Swap fighters: %s      Both Furies ready: %s lets both of them loose" % [_both("swap"), _both("musou")],
		"Dodge: %s      Lock-on (officers first): %s      Pause: %s" % [_both("dodge"), _both("lock_on"), _both("pause")],
		"Guard (hold): %s - blocks blows from the front; Attack right after = Counter" % _both("guard"),
		"A RED FLASH means the blow can't be guarded and breaks through armour: dodge it (a last-moment dodge slows time)",
		"Throw item: %s      Pick item: 1-4 / %s / %s" % [_both("subweapon"), _both("sub_prev"), _both("sub_next")],
		"Map: %s      Hide / show HUD: %s      Photo mode: %s or Pause menu" % [_both("map"), _both("toggle_hud"),
			_both("photo_mode")],
		"Skip cut-scene: Enter / Space / Esc / Click / (A) / (Start)      Change buttons: Settings > Controls",
		"Touch: drag on the left to move, on the right to turn the camera; tap to skip a cut-scene",
	])


## "LMB / J / (X)": an action's keyboard and mouse buttons, then its gamepad button in brackets.
static func _both(action: String) -> String:
	var parts: PackedStringArray = []
	for e in Bindings.events(action, "kb"):
		parts.append(Bindings.event_label(e))
	for e in Bindings.events(action, "pad"):
		parts.append("(%s)" % Bindings.event_label(e))
	return " / ".join(parts) if parts.size() > 0 else "-"


static func _kb(action: String) -> String:
	var ev := Bindings.events(action, "kb")
	return Bindings.event_label(ev[0]) if ev.size() > 0 else "-"


# --- building ---------------------------------------------------------------------------------------------------

## An anchored, zero-sized holder at a screen anchor (+ offset); the HUD's pieces sit (and slide) inside.
func _holder(parent: Control, preset: int, at: Vector2) -> Control:
	var h := Control.new()
	h.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(h)
	h.set_anchors_and_offsets_preset(preset)
	_place(h, at)
	return h


func _place(h: Control, at: Vector2) -> void:
	h.offset_left = at.x
	h.offset_right = at.x
	h.offset_top = at.y
	h.offset_bottom = at.y


func _layer(parent: Control) -> Control:
	var c := Control.new()
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(c)
	c.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	return c


## A Control drawn by `fn`, with texture repeat on (paper, grain).
func _canvas(parent: Node, sz: Vector2, fn: Callable) -> Control:
	var c := Control.new()
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	c.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	c.custom_minimum_size = sz
	c.size = sz
	c.draw.connect(fn)
	parent.add_child(c)
	return c


func _ready() -> void:
	layer = 10
	process_mode = Node.PROCESS_MODE_ALWAYS
	_root = Control.new()
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	# low health: the screen darkens and greys at the edges, pulsing (blood red with Gore); drops of blood on
	# the lens are drawn by the same pass
	_vignette = ColorRect.new()
	_vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_vig_mat = ShaderMaterial.new()
	_vig_mat.shader = _vignette_shader()
	_vignette.material = _vig_mat
	_vignette.visible = false
	_root.add_child(_vignette)
	_vignette.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	_layer_min = _layer(_root)
	_layer_full = _layer(_root)

	overlay = HudOverlay.new()
	_layer_min.add_child(overlay)
	overlay.danger_seen.connect(_on_danger)

	# --- the hero (top left)
	var sh := _holder(_layer_min, Control.PRESET_TOP_LEFT, Vector2(UiKit.MARGIN, 24))
	status = HudStatus.new()
	sh.add_child(status)
	_pair_holder = _holder(_layer_min, Control.PRESET_TOP_LEFT, Vector2(UiKit.MARGIN, 124))
	pair = HudPartner.new()
	pair.visible = false
	_pair_holder.add_child(pair)
	_sub_holder = _holder(_layer_min, Control.PRESET_TOP_LEFT, Vector2(UiKit.MARGIN + 4, 136))
	sub_bar = SubBar.new()
	_sub_holder.add_child(sub_bar)
	sub_bar.picked_up.connect(_on_pickup)
	_calm_items.append(_sub_holder)
	_badge = KitBadge.new()
	_badge.visible = false
	_badge_holder = _holder(_layer_min, Control.PRESET_TOP_LEFT, Vector2(UiKit.MARGIN + 2, 226))
	_badge_holder.add_child(_badge)

	# --- the top stack (centre)
	_stack_holder = _holder(_layer_min, Control.PRESET_CENTER_TOP, Vector2(0, 22))
	_leaflet = PaperPanel.create(PaperPanel.Look.PAPER, Vector4(24, 8, 26, 11), 5)
	_leaflet.shadow = 0.3
	var lv := VBoxContainer.new()
	lv.add_theme_constant_override("separation", 0)
	lv.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_leaflet.add_child(lv)
	_objective = UiKit.label("", UiKit.M, UiKit.INK, 0, UiKit.display_font())
	_objective.uppercase = true
	_objective.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lv.add_child(_objective)
	_events = UiKit.label("", UiKit.S, UiKit.RED_DEEP, 0, UiKit.bold_font())
	_events.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_events.visible = false
	lv.add_child(_events)
	_stack_add(_leaflet, true)
	_clock = _canvas(_stack_holder, Vector2(330, 62), _draw_clock)
	_stack_add(_clock, false)
	_focus = _canvas(_stack_holder, Vector2(640, 52), _draw_focus)
	_stack_add(_focus, false)
	_morale = _canvas(_stack_holder, Vector2(560, 52), _draw_morale)
	_stack_add(_morale, true)
	_toast = _canvas(_stack_holder, Vector2(560, 58), _draw_toast)
	_stack_add(_toast, false)

	# --- combo (left middle)
	var ch := _holder(_layer_min, Control.PRESET_CENTER_LEFT, Vector2(UiKit.MARGIN + 6, -70))
	_combo = _canvas(ch, Vector2(220, 80), _draw_combo)
	_combo.modulate.a = 0.0
	_combo.visible = false

	# --- stamps, banners and KO milestones
	_fx = _holder(_layer_min, Control.PRESET_CENTER, Vector2(0, -60))
	_milestones = _holder(_layer_min, Control.PRESET_CENTER_RIGHT, Vector2(-UiKit.MARGIN - 210, -170))

	# --- small map + outposts' line (top right)
	_map_small = _holder(_layer_full, Control.PRESET_TOP_RIGHT, Vector2(-UiKit.MARGIN, 24))
	minimap = Minimap.new()
	_map_small.add_child(minimap)
	minimap.position = Vector2(-190, 0)
	minimap.custom_minimum_size = Vector2(190, 190)
	minimap.size = Vector2(190, 190)
	_outpost_line = UiKit.label("", UiKit.S, UiKit.CREAM, 4, UiKit.display_font())
	_outpost_line.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_map_small.add_child(_outpost_line)
	_outpost_line.position = Vector2(-300, 196)
	_outpost_line.size = Vector2(300, 26)
	_calm_items.append(_map_small)

	# --- KO counter (right)
	_ko_holder = _holder(_layer_full, Control.PRESET_CENTER_RIGHT, Vector2(-UiKit.MARGIN, -30))
	_ko_swell = Node2D.new()             # (a Control would be drawn again whenever its scale changes)
	_ko_swell.position = Vector2(0, 30)
	_ko_holder.add_child(_ko_swell)
	_ko = _canvas(_ko_swell, Vector2(260, 90), _draw_ko)
	_ko.position = Vector2(-260, -30)
	_calm_items.append(_ko_holder)

	# --- event log (bottom left)
	_log_holder = _holder(_layer_full, Control.PRESET_BOTTOM_LEFT, Vector2(UiKit.MARGIN, -UiKit.MARGIN))
	_log_box = VBoxContainer.new()
	_log_box.alignment = BoxContainer.ALIGNMENT_END
	_log_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_log_box.add_theme_constant_override("separation", 3)
	_log_holder.add_child(_log_box)
	_log_box.position = Vector2(0, -112)
	_log_box.size = Vector2(700, 112)
	_log_style = StyleBoxTexture.new()
	_log_style.texture = UiKit.band_texture()
	_log_style.modulate_color = Color(UiKit.INK, 0.5)
	_log_style.content_margin_left = 14
	_log_style.content_margin_right = 34
	_log_style.content_margin_top = 1
	_log_style.content_margin_bottom = 2

	# --- the full map (M)
	_map_layer = _layer(_root)
	_map_layer.visible = false
	_map_layer.modulate.a = 0.0
	var dim := ColorRect.new()
	dim.color = Color(UiKit.INK, 0.6)
	dim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_map_layer.add_child(dim)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var mh := _holder(_map_layer, Control.PRESET_CENTER, Vector2(0, 10))
	var head := PaperPanel.create(PaperPanel.Look.RED, Vector4(26, 2, 34, 4), 21)
	head.slant = 12.0
	_map_title = UiKit.label("", UiKit.L, UiKit.CREAM, 0, UiKit.display_font())
	head.add_child(_map_title)
	mh.add_child(head)
	head.position = Vector2(-MAP_SIZE * 0.5 - 14, -MAP_SIZE * 0.5 - 52)
	_full_map = Minimap.new()
	_full_map.full = true
	mh.add_child(_full_map)
	_full_map.position = -Vector2(MAP_SIZE, MAP_SIZE) * 0.5
	_full_map.custom_minimum_size = Vector2(MAP_SIZE, MAP_SIZE)
	_full_map.size = Vector2(MAP_SIZE, MAP_SIZE)
	_legend = _canvas(mh, Vector2(MAP_SIZE, 56), _draw_legend)
	_legend.position = Vector2(-MAP_SIZE * 0.5, MAP_SIZE * 0.5 + 8)

	# --- contextual prompt (below the middle of the screen)
	var ph := _holder(_root, Control.PRESET_CENTER, Vector2(0, 250))
	_prompt = _canvas(ph, Vector2(1000, 56), _draw_prompt)
	_prompt.position = Vector2(-500, 0)
	_prompt.visible = false
	_prompt.modulate.a = 0.0

	# --- cinematic layer: letterbox bars, title card, dialogue subtitles, fade
	for i in 2:
		var bar := ColorRect.new()
		bar.color = UiKit.INK
		bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_root.add_child(bar)
		bar.anchor_left = 0.0
		bar.anchor_right = 1.0
		bar.anchor_top = 0.0 if i == 0 else 1.0
		bar.anchor_bottom = 0.0 if i == 0 else 1.0
		bar.offset_left = 0.0
		bar.offset_right = 0.0
		bar.offset_top = 0.0
		bar.offset_bottom = 0.0
		_bars.append(bar)
	_title_box = VBoxContainer.new()
	_title_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_title_box.alignment = BoxContainer.ALIGNMENT_CENTER
	_title_box.add_theme_constant_override("separation", 4)
	_root.add_child(_title_box)
	_title_box.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	_title_box.offset_left = -760
	_title_box.offset_right = 760
	_title_box.offset_top = -250
	_title_box.offset_bottom = -90
	_title_box.modulate.a = 0.0
	_title = UiKit.label("", UiKit.HEADLINE + 8, UiKit.CREAM, 8, UiKit.display_font())
	_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_title_box.add_child(_title)
	_subtitle_panel = PaperPanel.create(PaperPanel.Look.RED, Vector4(26, 2, 30, 5), 13)
	_subtitle_panel.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_title_box.add_child(_subtitle_panel)
	_subtitle = UiKit.label("", UiKit.M, UiKit.CREAM, 0, UiKit.display_font())
	_subtitle.uppercase = true
	_subtitle_panel.add_child(_subtitle)
	dialogue = DialogueBox.new()
	_root.add_child(dialogue)
	dialogue.anchor_left = 0.5
	dialogue.anchor_right = 0.5
	dialogue.anchor_top = 1.0
	dialogue.anchor_bottom = 1.0
	dialogue.grow_horizontal = Control.GROW_DIRECTION_BOTH
	dialogue.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_place_dialogue()
	_fade = ColorRect.new()
	_fade.color = Color(0, 0, 0, 0)
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_fade)
	_fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	_build_pause()
	Game.message.connect(_on_message)
	Game.ko_changed.connect(_on_ko)
	Game.combo_changed.connect(_on_combo)
	Game.objective_changed.connect(_on_objective)
	Game.focus_changed.connect(_on_focus)
	Game.morale_changed.connect(_on_morale)
	_morale_v = Game.morale
	_morale_shown = Game.morale
	Settings.changed.connect(_sync_touch)
	Settings.changed.connect(apply_hud_mode)
	Game.cinematic_changed.connect(func(_on: bool): apply_hud_mode())
	_sync_touch()
	apply_hud_mode()


func _stack_add(c: Control, full_only: bool) -> void:
	if c.get_parent() == null:
		_stack_holder.add_child(c)
	c.set_meta("full_only", full_only)
	c.visible = false
	c.modulate.a = 0.0
	_stack.append(c)
	_want[c] = false


func bind(b: Node) -> void:
	battle = b
	follow(b.player)
	Campaign.fighter_unlocked.connect(_on_fighter)
	minimap.battle = b
	_full_map.battle = b
	overlay.battle = b
	_beacon = ObjectiveBeacon.new()
	_beacon.hud = self
	b.add_child.call_deferred(_beacon)
	var st: Dictionary = Campaign.stage()
	_map_title.text = String(st.get("title", "MAP")).to_upper()
	# the stage's phases by name, and what its outposts are called
	var ph = _const(b, "Phase", {})
	if ph is Dictionary:
		for k in ph:
			_phase_names[ph[k]] = String(k)
	var first := String(_phase_names.get(0, ""))
	if first in ["OUTPOSTS", "WORKSHOPS", "RELAYS"]:
		_noun = first
	_needed = int(_const(b, "OUTPOSTS_NEEDED", 0))
	if _needed <= 0:
		var arr = _const(b, _noun, [])
		_needed = (arr as Array).size() if arr is Array else 0
	_sync_outposts()
	_update_objective()


## Everything about the hero shows this fighter from now on: whoever is in the player's hands (Duo).
func follow(p: Player) -> void:
	if _mine != null and is_instance_valid(_mine):
		for l in _links:
			(l[0] as Signal).disconnect(l[1])
	_mine = p
	_links = [[p.hp_changed, _on_hp], [p.regen_changed, _on_regen], [p.fury_changed, _on_fury], [p.lock_changed, _on_lock],
		[p.xp_changed, _on_xp], [p.leveled_up, _on_level_up], [p.floored, _on_floored]]
	for l in _links:
		(l[0] as Signal).connect(l[1])
	sub_bar.bind(p)
	status.display_name = p.display_name
	status.regen = p.regenerating
	var prog := Progression.progress(Campaign.fighter_xp(p.char_id))
	status.set_xp(p.level, float(prog.x) / float(prog.y) if prog.y > 0 else 1.0, false)
	status.set_hp(p.hp, p.max_hp)
	status.set_fury(p.fury / Player.FURY_MAX)
	status.lag = status.hp_frac
	status.fill = status.hp_frac
	_fury_full = p.fury >= Player.FURY_MAX
	_on_lock(p.lock_target)
	var pal := Game.pal()
	pair.show_whom(pal)
	var down := 46.0 if pal != null else 0.0     # what stands under the strip makes room for it
	_place(_sub_holder, Vector2(UiKit.MARGIN + 4, 136 + down))
	_place(_badge_holder, Vector2(UiKit.MARGIN + 2, 226 + down))


## A constant of a node's script (a stage's Phase enum, OUTPOSTS_NEEDED...), or `def`.
static func _const(obj: Object, n: String, def: Variant = null) -> Variant:
	if obj == null:
		return def
	var s: Script = obj.get_script()
	while s != null:
		var m := s.get_script_constant_map()
		if m.has(n):
			return m[n]
		s = s.get_base_script()
	return def


## Starts listening to every outpost of the battle (stages can add outposts later on).
func _sync_outposts() -> void:
	if battle == null or not "outposts" in battle:
		return
	for o in battle.outposts:
		if not is_instance_valid(o) or _ostate.has(o):
			continue
		_ostate[o] = Minimap.outpost_state(o)
		o.status_changed.connect(_on_outpost)
		o.captured.connect(_on_captured)
		o.lost.connect(_on_lost)
	_update_outpost_line()


## Adds or removes the on-screen touch controls to match Settings.touch_controls.
func _sync_touch() -> void:
	var want := Settings.touch_active()
	if want and touch == null:
		touch = TouchControls.new()
		touch.hud = self
		_root.add_child(touch)
		_root.move_child(touch, _fade.get_index())
	elif not want and touch != null:
		touch.release_all()
		touch.queue_free()
		touch = null
	# the KO counter, the log and the subtitles move out of the way of the touch buttons
	var t := touch != null
	_place(_ko_holder, Vector2(-UiKit.MARGIN, -30.0 - (170.0 if t else 0.0)))
	_place(_log_holder, Vector2(UiKit.MARGIN + (0.0 if not t else 360.0), -UiKit.MARGIN))
	_place_dialogue()


func _place_dialogue() -> void:
	var bottom := -36.0 - (300.0 if touch != null else 0.0)
	dialogue.offset_bottom = bottom
	dialogue.offset_top = bottom - DialogueBox.PORTRAIT - 20.0
	var x := -90.0 if touch != null else 0.0   # the text ends before the touch buttons
	dialogue.offset_left = x - DialogueBox.WIDTH * 0.5
	dialogue.offset_right = x + DialogueBox.WIDTH * 0.5


# --- HUD mode, cut-scenes ----------------------------------------------------------------------------------

## Full / Minimal / Hidden (Settings.hud_mode). During cut-scenes and on the results only the subtitles stay.
func apply_hud_mode() -> void:
	var mode := Settings.hud_mode
	var off := Game.cinematic or end_layer != null or _ending
	_show_layer(_layer_full, mode == 0 and not off)
	_show_layer(_layer_min, mode <= 1 and not off)
	_softly = Vector2.ZERO
	if off and _map_open:
		_set_map(false)


## The next time the display comes back it takes its time: after `wait` seconds, within `secs` (the opening flight glides into play).
func come_up_softly(wait: float, secs: float) -> void:
	_softly = Vector2(wait, secs)


func _show_layer(c: Control, on: bool) -> void:
	if bool(c.get_meta("on", true)) == on:
		return
	c.set_meta("on", on)
	if on and _softly != Vector2.ZERO:
		var tw := UiKit._tween(c)
		c.visible = true
		tw.tween_property(c, "modulate:a", 1.0, _softly.y).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT).set_delay(_softly.x)
	elif on:
		UiKit.show_item(c, Vector2.ZERO, UiKit.T_IN)
	else:
		UiKit.hide_item(c, UiKit.T_OUT * 0.6)


func cycle_hud_mode() -> void:
	Settings.hud_mode = (Settings.hud_mode + 1) % 3
	Settings.save_settings()
	Settings.apply()
	_show_prompt("", "HUD:  %s" % String(Settings.HUD_NAMES[Settings.hud_mode]).to_upper(), 1.4)


func letterbox(on: bool, time: float = 0.6) -> void:
	var h := 92.0 if on else 0.0
	for i in _bars.size():
		var bar := _bars[i]
		var t := bar.create_tween().set_ignore_time_scale(true).set_trans(Tween.TRANS_QUAD if time < 0.8 else Tween.TRANS_SINE).set_ease(
				Tween.EASE_OUT if time < 0.8 else Tween.EASE_IN_OUT)
		if bar.has_meta("tween") and is_instance_valid(bar.get_meta("tween")):
			(bar.get_meta("tween") as Tween).kill()       # (the last word counts)
		bar.set_meta("tween", t)
		if i == 0:
			t.tween_property(bar, "offset_bottom", h, time)
		else:
			t.tween_property(bar, "offset_top", -h, time)


## A big centred title, e.g. a boss name, over a red strip. Fades in, holds, fades out.
func title_card(title: String, subtitle: String = "", hold: float = 2.4) -> void:
	_title.text = title
	_subtitle.text = subtitle
	_subtitle_panel.visible = subtitle != ""
	var t := _title_box.create_tween().set_ignore_time_scale(true)
	_title_box.modulate.a = 0.0
	_title_box.pivot_offset = _title_box.size * 0.5
	_title_box.scale = Vector2(1.06, 1.06)
	t.tween_property(_title_box, "modulate:a", 1.0, 0.45)
	t.parallel().tween_property(_title_box, "scale", Vector2.ONE, 0.9).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	t.tween_interval(hold)
	t.tween_property(_title_box, "modulate:a", 0.0, 0.6)


## Fades the screen to black (alpha 1) or back (alpha 0). Await the returned tween to wait.
func fade_to(alpha: float, time: float) -> Tween:
	var t := _fade.create_tween().set_ignore_time_scale(true)
	t.tween_property(_fade, "color:a", alpha, time)
	return t


# --- events -------------------------------------------------------------------------------------------------

func _on_hp(v: float, m: float) -> void:
	status.set_hp(v, m)


func _on_regen(on: bool) -> void:
	status.regen = on


func _on_lock(u: Unit) -> void:
	_lock = u
	overlay.lock = u


func _on_floored() -> void:
	_tip("rise", "dodge", "KNOCKED DOWN  -  DODGE TO GET UP AT ONCE", 3)


## Both Furies at once: the two of them on one ribbon.
func pair_up(a: String, b: String) -> void:
	if Settings.hud_mode >= 2:
		return
	var w := WoodcutBanner.create("TOGETHER!", PackedStringArray(["%s  AND  %s" % [Fighters.short_name(a).to_upper(),
			Fighters.short_name(b).to_upper()]]))
	w.picture = _portrait(a)
	w.picture_right = _portrait(b)
	_fx.add_child(w)
	w.position = Vector2(-w.size.x * 0.5, -380)
	w.play(1.1)
	Sfx.event("ui_stamp")


static func _portrait(id: String) -> Texture2D:
	var p := "res://assets/portraits/%s.png" % id
	return load(p) if ResourceLoader.exists(p) else UiKit.emblem(true)


func _on_fury(v: float, m: float) -> void:
	status.set_fury(v / m if m > 0.0 else 0.0)
	var full := v >= m
	if full and not _fury_full and not Duo.both_ready():
		_tip("fury", "musou", "FURY IS READY  -  UNLEASH IT", 2)
	_fury_full = full


## Both fighters' Furies are full (Duo).
func both_ready() -> void:
	_tip("together", "musou", "BOTH OF YOU ARE READY  -  FURY TOGETHER", 3)


func _on_xp(level: int, into: int, needed: int) -> void:
	status.set_xp(level, float(into) / float(needed) if needed > 0 else 1.0, true)


## A woodcut banner, LEVEL n, with the moves it unlocked.
func _on_level_up(level: int, unlocks: Array) -> void:
	if end_layer != null or _ending:
		return   # the results page lists it
	var lines := PackedStringArray(["HEALTH AND ATTACK UP"])
	for u in unlocks:
		lines.append("NEW MOVE:  %s" % String(u).to_upper())
	var b := WoodcutBanner.create("LEVEL %d" % level, lines)
	_banners.append([b, 2.2 + 0.8 * unlocks.size()])


## Somebody who had to be earned joins the uprising: a banner with their portrait.
func _on_fighter(id: String) -> void:
	if end_layer != null or _ending:
		return   # the results page lists it
	var f: Dictionary = Fighters.card(id)
	var b := WoodcutBanner.create(f.name, PackedStringArray(["NEW FIGHTER  -  %s" % String(f.title).to_upper(),
		"%s.  Choose %s for your next battle." % [Fighters.done(id), Fighters.pronoun(id)]]))
	var p := "res://assets/portraits/%s.png" % id
	b.picture = load(p) if ResourceLoader.exists(p) else UiKit.emblem(true)
	_banners.append([b, 5.0])


## The banners one after another, never over a cut-scene.
func _next_banner() -> void:
	if _banners.is_empty() or is_instance_valid(_banner) or Game.cinematic or end_layer != null:
		return
	var e: Array = _banners.pop_front()
	_banner = e[0]
	_fx.add_child(_banner)
	_banner.position = Vector2(-_banner.size.x * 0.5, -330)
	_banner.play(e[1])
	if _banner.picture:
		Sfx.play("capture", null, 0.0, 1.0, 0.0)
		Sfx.event("ui_stamp")
	_wake(e[1] + 0.8)


func _on_morale(v: float) -> void:
	_morale_v = v
	_morale_t = 4.0


func _on_ko(n: int) -> void:
	_ko_n = n
	_ko_pop = 1.0
	_pop_ko()
	var phrase := String(KO_MILESTONES.get(n, ""))
	if phrase == "" and n > 1000 and n % 500 == 0:
		phrase = "THE UPRISING ROARS"
	if phrase != "" and Settings.hud_mode < 2 and not Game.cinematic:
		var s := PrintStamp.create("%d KO" % n, phrase, UiKit.RED, UiKit.HEADLINE, true)
		s.tilt = -6.0
		_milestones.add_child(s)
		s.position = -s.size * 0.5
		s.slam(0.0, 1.6)


func _on_combo(n: int) -> void:
	if n <= 1:
		return  # a reset (0) lets the counter fade out on its own
	_combo_n = n
	_combo_t = 2.2
	if not _combo.visible or _combo.modulate.a < 0.99:
		UiKit.show_item(_combo, Vector2(-30, 0), 0.12)
	_combo.queue_redraw()


func _on_objective(t: String) -> void:
	if t == _objective.text:
		return
	_objective.text = t
	_leaflet.reset_size()
	_wake(6.0)


func _on_focus(u: Node) -> void:
	if u is Unit and not (u as Unit).dead:
		_focus_signal = u


func _on_message(text: String, color: Color) -> void:
	if _toast_t > 0.0 and _toast_title != "" and text.contains(_toast_title):
		return   # the toast says it already
	if text == _last_msg and _pulse - _last_msg_t < 2.5:
		return
	if text.begins_with("LEVEL UP!") or text.begins_with("NEW MOVE:"):
		return   # the level-up banner says it
	_last_msg = text
	_last_msg_t = _pulse
	var col := color
	if color.is_equal_approx(Game.COL_INFO) or color.is_equal_approx(Game.COL_GOOD):
		col = UiKit.CREAM
	elif color.is_equal_approx(Game.COL_BAD):
		col = Color(1.0, 0.42, 0.34)
	elif color.is_equal_approx(Game.COL_GOLD):
		col = UiKit.GOLD
	var l := UiKit.label(text, UiKit.S, col, 3, UiKit.bold_font())
	l.add_theme_stylebox_override("normal", _log_style)
	l.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_log_box.add_child(l)
	while _log_box.get_child_count() > LOG_LINES:
		var old := _log_box.get_child(0)
		_log_box.remove_child(old)
		old.queue_free()
	l.modulate.a = 0.0
	var t := l.create_tween().set_ignore_time_scale(true)
	t.tween_property(l, "modulate:a", 1.0, UiKit.T_IN)
	t.tween_interval(LOG_HOLD)
	t.tween_property(l, "modulate:a", 0.0, UiKit.T_OUT)
	t.tween_callback(l.queue_free)


func _on_outpost(o: Outpost) -> void:
	var was := String(_ostate.get(o, ""))
	var now := Minimap.outpost_state(o)
	_ostate[o] = now
	if now == "contested" and was in ["liberated", "holding"]:
		_show_toast(String(o.title).to_upper(), "UNDER ATTACK", o.global_position, UiKit.RED)
	_update_outpost_line()


func _on_captured(o: Outpost) -> void:
	_ostate[o] = Minimap.outpost_state(o)
	_update_outpost_line()
	if Settings.hud_mode >= 2 or Game.cinematic:
		return
	if is_instance_valid(_stamp):
		_stamp.queue_free()
	var s := PrintStamp.create("LIBERATED", String(o.title).to_upper(), UiKit.RED, UiKit.HEADLINE)
	_fx.add_child(s)
	s.position = -s.size * 0.5
	s.slam(0.1, 1.4)
	_stamp = s


func _on_lost(o: Outpost) -> void:
	_ostate[o] = Minimap.outpost_state(o)
	_update_outpost_line()
	_show_toast(String(o.title).to_upper(), "LOST TO THE DIRECTORATE", o.global_position, UiKit.INK)


func _update_outpost_line() -> void:
	if battle == null or not "outposts" in battle or battle.outposts.is_empty():
		_outpost_line.visible = false
		return
	var held := 0
	var attacked := 0
	for o in battle.outposts:
		if is_instance_valid(o) and o.team == Game.TEAM_REBEL:
			held += 1
			if o.contested:
				attacked += 1
	var need: int = _needed if _needed > 0 else battle.outposts.size()
	_outpost_line.visible = true
	_outpost_line.text = "%s  %d / %d" % [_noun, mini(held, need), need]
	if attacked > 0:
		_outpost_line.text += "   %d UNDER ATTACK" % attacked
	_outpost_line.label_settings.font_color = Color(1.0, 0.42, 0.34) if attacked > 0 else UiKit.CREAM


func _show_toast(title: String, line: String, at: Vector3, col: Color) -> void:
	if Game.cinematic or battle == null or battle.ended:
		return
	_toast_title = title
	_toast_text = line
	_toast_pos = at
	_toast_col = col
	_toast_t = 4.5
	_toast.queue_redraw()
	Sfx.event("ui_open", null, 0.0, 0.85)


func _on_pickup() -> void:
	var p := Game.player as Player
	if p == null or not is_instance_valid(p):
		return
	var k := sub_bar.selected
	_tip("throw", "subweapon", "THROW  %s" % String(Player.SUB_NAMES.get(k, k)).to_upper(), 3)


func _on_danger(kind: String) -> void:
	match kind:
		"flash":
			_tip("dodge", "dodge", "RED FLASH  -  DODGE IT, IT CAN'T BE BLOCKED", 3)
		"sniper":
			_tip("sniper", "", "A SNIPER HAS YOU IN HIS SIGHTS  -  KEEP MOVING", 2)
		"ram":
			_tip("ram", "dodge", "ARMOURED CAR  -  DODGE ITS RAM", 2)


## A contextual prompt, shown at most `limit` times ever (Settings.tips) and once per battle.
func _tip(id: String, action: String, text: String, limit: int) -> void:
	if _tips_now.has(id) or not Settings.tip_due(id, limit) or Settings.hud_mode >= 2 or Game.cinematic \
			or end_layer != null:
		return
	_tips_now[id] = true
	Settings.tip_shown(id)
	_show_prompt(UiKit.key_for(action) if action != "" else "", text, 3.5)


## The button to swap the two was pressed too early.
func swap_again_in(seconds: float) -> void:
	if Settings.hud_mode < 2 and (_prompt_t <= 0.0 or _prompt_text.begins_with(NOT_YET)):
		var s := ceili(seconds)
		_show_prompt(UiKit.key_for("swap"), "%s %d SECOND%s" % [NOT_YET, s, "" if s == 1 else "S"], 1.4)


func _show_prompt(key: String, text: String, hold: float) -> void:
	_prompt_key = key
	_prompt_text = text
	_prompt_t = hold
	_prompt.queue_redraw()
	UiKit.show_item(_prompt, Vector2(0, 16))


## Takes a control hint off the screen at once (a film begins).
func drop_prompt() -> void:
	if _prompt_t > 0.0:
		_prompt_t = 0.0
		UiKit.hide_item(_prompt, 0.08)


## During a finisher's film: the first press of a button that also strikes only shows this (see Finisher).
func skip_hint(hold: float) -> void:
	_show_prompt("", "PRESS AGAIN TO SKIP", hold)


func _wake(t: float) -> void:
	_awake = maxf(_awake, t)


# --- the full map --------------------------------------------------------------------------------------------

func _set_map(on: bool) -> void:
	_map_open = on
	if on:
		UiKit.show_item(_map_layer)
		_tips_now["map"] = true
	else:
		UiKit.hide_item(_map_layer, UiKit.T_IN)


# --- the per-frame update ---------------------------------------------------------------------------------------

func _process(delta: float) -> void:
	var real := delta / maxf(Engine.time_scale, 0.05)
	if get_tree().paused:
		real = 0.0
	_pulse += real
	if Input.is_action_just_pressed("toggle_hud") and not get_tree().paused and not Game.cinematic \
			and Game.in_battle and end_layer == null:
		cycle_hud_mode()
	# the map key, by its edge (a touch button or a test presses the action between frames)
	var map_down := Input.is_action_pressed("map")
	if map_down and not _map_down and not get_tree().paused and not Game.cinematic and Game.in_battle \
			and end_layer == null:
		_set_map(not _map_open)
	_map_down = map_down
	if battle == null:
		return
	_scan -= real
	if _scan <= 0.0:
		_scan = 0.2
		_scan_fight()
		_update_events()
		_update_objective()
	_scan_slow -= real
	if _scan_slow <= 0.0:
		_scan_slow = 1.0
		if "outposts" in battle and battle.outposts.size() != _ostate.size():
			_sync_outposts()
		_scan_tips()
	_awake = maxf(0.0, _awake - real)
	# calm: fade out quickly enough to notice, come back at once
	var calm_to := 0.0 if (_fight or _awake > 0.0 or _map_open) else 1.0
	_calm = move_toward(_calm, calm_to, real / (1.2 if calm_to > _calm else 0.12))
	status.calm = _calm
	_map_fade = move_toward(_map_fade, 1.0 if _map_open else 0.0, real * 6.0)
	for c in _calm_items:
		c.modulate.a = 1.0 - _calm
	pair.modulate.a = 1.0 if pair.matters() else 1.0 - _calm
	_map_small.modulate.a *= 1.0 - _map_fade
	if _map_open:
		_legend.queue_redraw()
	_update_focus(real)
	_update_vignette()
	_next_banner()
	var pl := Game.player as Player
	if is_instance_valid(pl):
		_badge_t -= real
		if _badge_t <= 0.0:
			_badge_t = 0.1
			_badge.put(pl.kit.badge() if not pl.dead else {})
		_badge.modulate.a = 1.0 if _badge.on else 1.0 - _calm   # what works for the player stays to be seen
	# timers
	_morale_t = maxf(0.0, _morale_t - real)
	_toast_t = maxf(0.0, _toast_t - real)
	if _prompt_t > 0.0:
		_prompt_t -= real
		if _prompt_t <= 0.0:
			UiKit.hide_item(_prompt, UiKit.T_OUT, 0.0, Vector2(0, 10))
	if _ko_pop > 0.0:
		_ko_pop = maxf(0.0, _ko_pop - real * 0.5)
		_pop_ko()
	if _combo_t > 0.0:
		_combo_t -= real
		if _combo_t <= 0.0:
			UiKit.hide_item(_combo, UiKit.T_OUT)
	if _morale_shown != _morale_v:
		_morale_shown = move_toward(_morale_shown, _morale_v, real * 40.0)
	# the top stack
	var events_on := _events.visible
	_want[_leaflet] = _objective.text != "" and (_calm < 0.5 or events_on)
	_want[_clock] = not _clock_info.is_empty()
	_want[_focus] = _focus_unit != null
	_want[_morale] = _morale_t > 0.0
	_want[_toast] = _toast_t > 0.0
	_reflow(real)
	# each of them is drawn again only when it looks different
	if _clock.visible and not _clock_info.is_empty():
		_redraw(_clock, [_clock_info[0], ceili(float(_clock_info[1])), _clock_info[2], floorf(_pulse * 30.0) if _clock_info[2] else 0.0])
	if _focus.visible and is_instance_valid(_focus_unit):
		var w := _focus.size.x * 2.0
		_redraw(_focus, [_focus_unit.get_instance_id(), _focus_unit.display_name, roundi(clampf(_focus_unit.hp / _focus_unit.max_hp, 0.0, 1.0) * w),
			roundi(_focus_lag * w), (_focus_unit as Enemy).stripes() if _focus_unit is Enemy else 0])
	if _morale.visible:
		_redraw(_morale, [roundi(_morale_shown * 3.0), _morale_v])
	if _toast.visible:
		var far := _toast_pos != Vector3.INF and is_instance_valid(pl)
		_redraw(_toast, [_toast_title, _toast_text, _toast_col, roundi(rad_to_deg(overlay.edge_angle(_toast_pos))) if far else 0,
			int(pl.global_position.distance_to(_toast_pos)) if far else 0])
	overlay.objective = _objective_pos
	overlay.objective_flare = _objective_unit != null
	overlay.show_objective = not _map_open
	minimap.objective = _objective_pos
	_full_map.objective = _objective_pos


## Draws a piece again if what it shows (`now`) is something else than the last time.
func _redraw(c: Control, now: Array) -> void:
	if c.get_meta("now", []) != now:
		c.set_meta("now", now)
		c.queue_redraw()


## Shows / hides the stack's pieces and slides them into place under each other.
func _reflow(delta: float) -> void:
	var y := 0.0
	for c in _stack:
		var ok: bool = _want[c] and (Settings.hud_mode == 0 or not c.get_meta("full_only"))
		var hiding: bool = c.get_meta("hiding", true)
		if ok and hiding:
			c.set_meta("hiding", false)
			if not c.visible or c.modulate.a < 0.02:
				c.position = Vector2(-c.size.x * 0.5, y)
			UiKit.show_item(c)
		elif not ok and not hiding:
			c.set_meta("hiding", true)
			UiKit.hide_item(c, UiKit.T_OUT * 0.7)
		if c.visible:
			var to := Vector2(-c.size.x * 0.5, y)
			c.position = c.position.lerp(to, minf(1.0, delta * 12.0)) if delta > 0.0 else to
			y += c.size.y + UiKit.GAP


## In a fight? (a Directorate soldier near, or a blow given or taken lately)
func _scan_fight() -> void:
	var pl := Game.player as Unit
	if pl == null or not is_instance_valid(pl) or pl.dead:
		_fight = true
		return
	var ct = pl.get("calm_t")
	var calm_t := float(ct) if ct != null else 0.0
	_fight = calm_t < CALM_TIME or _foe_near(pl.global_position)


func _foe_near(at: Vector3) -> bool:
	for u in Game.units_near(at, CALM_RANGE, Game.TEAM_REGIME):
		if is_instance_valid(u) and not u.dead and not (u is Enemy and (u as Enemy).passive != 0):
			return true
	return false


## Tips that depend on where the hero is (once a second).
func _scan_tips() -> void:
	var pl := Game.player as Node3D
	if pl == null or not is_instance_valid(pl) or Game.cinematic:
		return
	if Game.battle_time > 12.0:
		_tip("map", "map", "OPEN THE MAP", 2)
	var pal := Game.pal()
	if pal != null and Game.battle_time > 20.0 and _prompt_t <= 0.0 and Duo.current.wait() <= 0.0:
		_tip("swap", "swap", "PLAY AS %s" % Fighters.short_name(pal.char_id).to_upper(), 3)
	var lvl = battle.get("level")
	if lvl != null and "towers" in lvl:
		for w in lvl.towers:
			if is_instance_valid(w) and w.standing() and pl.global_position.distance_to(w.global_position) < 11.0:
				_tip("tower", "", "WATCHTOWER  -  HIT ITS LEGS TO BRING IT DOWN", 3)
				break
	var boss = battle.get("boss")
	if is_instance_valid(boss) and boss is Unit and not boss.dead:
		_tip("lock", "lock_on", "LOCK ON TO THE BOSS", 2)


## The stage's event lines on the leaflet, less what the clock already shows.
func _update_events() -> void:
	_clock_info = _read_clock()
	if not _clock_info.is_empty() and _clock_info[2] and float(_clock_info[1]) <= 10.0:
		var s := ceili(float(_clock_info[1]))
		if s != _tick and s > 0:
			Sfx.event("clock_tick", null, lerpf(4.0, -2.0, s / 10.0))   # the last ten seconds can be heard
		_tick = s
	var lines: PackedStringArray = battle.hud_event_lines() if battle.has_method("hud_event_lines") \
			else PackedStringArray()
	var out := PackedStringArray()
	for line in lines:
		if out.size() >= 3:
			break
		if line.begins_with("BROADCAST"):
			var cut := line.find("INTERRUPTED: ")
			if cut >= 0:
				out.append(line.substr(cut + 13).capitalize())
			continue
		if not _clock_info.is_empty():
			var parts := line.split("  -  ")
			var keep := PackedStringArray()
			for p in parts:
				if _re_time.search(p.strip_edges()) == null:
					keep.append(p)
			line = "  -  ".join(keep)
		if line != "":
			out.append(line)
	var txt := "\n".join(out)
	if txt != _events.text:
		_events.text = txt
		_events.visible = txt != ""
		_leaflet.reset_size()


## [label, seconds left, urgent] for a timed objective, or [].
func _read_clock() -> Array:
	if battle.ended:
		return []
	var t = battle.get("_gate_timer")
	if t != null and float(t) > 0.0:
		return ["THE GATE CLOSES IN", float(t), float(t) < 30.0]
	t = battle.get("_gate_reopen")
	if t != null and float(t) > 0.0:
		return ["THE GATE REOPENS IN", float(t), false]
	t = battle.get("_sapper_t")
	if t != null and float(t) > 0.0:
		return ["THE FURNACE BLOWS IN", float(t), float(t) < 30.0]
	if _phase == "HOLD":
		var sent = battle.get("broadcast")
		if sent != null:
			var hold := float(_const(battle, "HOLD_TIME", 120.0))
			var blocked: bool = battle.get("_blocked") == true
			return ["BROADCAST INTERRUPTED" if blocked else "ON THE AIR  -  TIME LEFT", maxf(0.0, hold - float(sent)),
				blocked]
	return []


## Works out the current objective's place (or unit) for the beacon, the diamond and the maps.
func _update_objective() -> void:
	_phase = String(_phase_names.get(battle.phase, "")) if "phase" in battle else ""
	var target := _find_objective()
	var pos: Vector3 = target[0]
	var unit: Node3D = target[1]
	_objective_pos = pos
	_objective_unit = unit
	if _beacon:
		_beacon.aim(pos, unit)


func _find_objective() -> Array:
	var none := [Vector3.INF, null]
	var pl := Game.player as Node3D
	if battle.ended or pl == null or not is_instance_valid(pl):
		return none
	var pp := pl.global_position
	var boss = battle.get("boss")
	if is_instance_valid(boss) and boss is Unit and not boss.dead and boss.is_inside_tree():
		return [boss.global_position, boss]
	match _phase:
		"OUTPOSTS", "WORKSHOPS", "RELAYS", "DOCKS", "BATTERY":
			# a liberated outpost being retaken first, then the nearest one still to take
			var best: Node3D = null
			var bd := INF
			for o in battle.outposts:
				if is_instance_valid(o) and o.team == Game.TEAM_REBEL and o.contested:
					var d := pp.distance_squared_to(o.global_position)
					if d < bd:
						bd = d
						best = o
			if best == null:
				for o in battle.outposts:
					if is_instance_valid(o) and o.team != Game.TEAM_REBEL:
						var d := pp.distance_squared_to(o.global_position)
						if d < bd:
							bd = d
							best = o
			if best:
				return [best.global_position, null]
		"MINISTRY":
			var gate: Vector3 = Level.GATE_POS
			if pp.z > gate.z + 2.0:
				return [gate, null]
			return [Level.MINISTRY_POS + Vector3(0, 0, 14), null]
		"SAPPERS":
			return [_nearest(pp, battle.get("charges"), func(c): return not c.done and not c.exploded), null]
		"LIGHTS":
			var towers: Array = []
			var lvl = battle.get("level")
			if lvl != null and "searchlights" in lvl:
				for sl in lvl.searchlights:
					var tw = (sl as Dictionary).get("tower")
					if is_instance_valid(tw) and tw.standing():
						towers.append(tw)
			return [_nearest(pp, towers, Callable()), null]
		"CELLS":
			return [_nearest(pp, battle.get("doors"), func(d): return d.standing()), null]
		"BREAKOUT":
			var i := int(battle.get("_blocks_cleared")) if battle.get("_blocks_cleared") != null else 0
			var rbs = battle.get("roadblocks")
			var lvl = battle.get("level")
			if rbs is Array and i < (rbs as Array).size():
				var r = rbs[i]
				if is_instance_valid(r) and not r.dead:
					return [r.global_position, null]
				var spots = _const(lvl, "ROADBLOCKS", [])
				if spots is Array and i < (spots as Array).size():
					return [spots[i], null]
			var halt = _const(lvl, "HALT", null)
			if halt is Vector3:
				return [halt, null]
		"HOLD":
			var tx = _const(battle.get("level"), "TRANSMIT", null)
			if tx is Vector3:
				return [tx, null]
		"GUN":
			return [battle.objective_spot(), null]
	return none


## The nearest of `nodes` (that pass `ok`) to `from`, or Vector3.INF.
func _nearest(from: Vector3, nodes, ok: Callable) -> Vector3:
	var best := Vector3.INF
	if not nodes is Array:
		return best
	var bd := INF
	for n in nodes:
		if not is_instance_valid(n) or (ok.is_valid() and not ok.call(n)):
			continue
		var d := from.distance_squared_to(n.global_position)
		if d < bd:
			bd = d
			best = n.global_position
	return best


func _update_focus(delta: float) -> void:
	var f: Unit = null
	var boss = battle.get("boss")
	if battle.ended:
		f = null
	elif is_instance_valid(boss) and boss is Unit and not boss.dead and boss.is_inside_tree():
		f = boss
	elif is_instance_valid(_lock) and not _lock.dead:
		f = _lock
	elif is_instance_valid(_focus_signal) and not _focus_signal.dead:
		var pl := Game.player as Node3D
		if is_instance_valid(pl) and pl.global_position.distance_to(_focus_signal.global_position) < 45.0:
			f = _focus_signal
	if f != _focus_unit:
		_focus_lag = f.hp / f.max_hp if f else 1.0
	_focus_unit = f
	if f:
		var v := clampf(f.hp / f.max_hp, 0.0, 1.0)
		_focus_lag = move_toward(_focus_lag, v, delta * 0.4) if _focus_lag > v else v


func _update_vignette() -> void:
	var pl := Game.player as Unit
	var low := 0.0
	if is_instance_valid(pl) and not pl.dead and pl.max_hp > 0.0 and not Game.cinematic and end_layer == null:
		low = clampf((LOW_HP - pl.hp / pl.max_hp) / 0.25, 0.0, 1.0)
	var real := get_process_delta_time() / maxf(Engine.time_scale, 0.05)
	_vig = move_toward(_vig, low, real * 2.5)
	var lens := _update_lens(0.0 if get_tree().paused else real)
	_vignette.visible = _vig > 0.01 or lens
	if _vignette.visible:
		_vig_mat.set_shader_parameter("amount", _vig)
		_vig_mat.set_shader_parameter("pulse", 0.5 + 0.5 * sin(_pulse * (4.0 + 3.0 * _vig)))
		_vig_mat.set_shader_parameter("blood", 1.0 if Gore.level() >= 1 else 0.0)


## Drops of blood on the lens after a heavy kill close in front of the camera (Gore): they land, run down a
## little (the big ones further), leave a thin trail and fade. Returns whether any are on the lens.
func _update_lens(real: float) -> bool:
	for e in Gore.take_lens():
		if Game.cinematic or end_layer != null:
			break
		var at: Vector2 = e[0]
		for i in int(e[2]):
			var r := randf_range(0.011, 0.03) * float(e[1]) * (1.35 if i == 0 else 1.0)
			var p := at + Vector2(randf_range(-0.22, 0.22), randf_range(-0.18, 0.12))
			p = p.clamp(Vector2(0.04, 0.04), Vector2(0.96, 0.9))
			if _drops.size() >= LENS_DROPS:
				_drops.pop_front()
			_drops.append({"p": p, "top": p, "r": r, "a": 0.0, "t": 0.0, "seed": randf(),
				"v": randf_range(0.004, 0.012) + r * (0.9 if randf() < 0.6 else 0.0)})
	if _drops.is_empty():
		return false
	var keep: Array = []
	var dv: Array = []
	var rv: Array = []
	var aspect := get_viewport().get_visible_rect().size.aspect()
	for d in _drops:
		d.t = float(d.t) + real
		var t := float(d.t)
		d.a = minf(1.0, t / 0.06) * (1.0 - smoothstep(1.8, 4.5, t))
		if t > 4.5:
			continue
		# it runs, slowing as it thins out
		d.p = (d.p as Vector2) + Vector2(0.0, float(d.v) * real * maxf(0.0, 1.0 - t / 4.0))
		keep.append(d)
		dv.append(Vector4(d.p.x, d.p.y, float(d.r), float(d.a)))
		rv.append(Vector4(d.top.x, d.top.y, float(d.r) * 0.38, float(d.seed)))
	_drops = keep
	while dv.size() < LENS_DROPS:
		dv.append(Vector4.ZERO)
		rv.append(Vector4.ZERO)
	_vig_mat.set_shader_parameter("drops", dv)
	_vig_mat.set_shader_parameter("runs", rv)
	_vig_mat.set_shader_parameter("aspect", aspect)
	return not _drops.is_empty()


# --- drawing the custom pieces ------------------------------------------------------------------------------------

func _draw_clock() -> void:
	if _clock_info.is_empty():
		return
	var r := Rect2(Vector2(8, 4), _clock.size - Vector2(16, 8))
	var urgent: bool = _clock_info[2]
	var pulse := 0.5 + 0.5 * sin(_pulse * 7.0)
	UiKit.draw_print(_clock, UiKit.slanted(r, 10.0), Color(UiKit.INK, 0.9), 0.3)
	if urgent:
		_clock.draw_polyline(UiKit.slanted(r, 10.0) + PackedVector2Array([UiKit.slanted(r, 10.0)[0]]),
				Color(UiKit.RED_BRIGHT, 0.5 + 0.5 * pulse), 2.5)
	var secs := int(ceil(float(_clock_info[1])))
	var digits := "%d:%02d" % [secs / 60, secs % 60]
	UiKit.text(_clock, Vector2(26, 37), String(_clock_info[0]), UiKit.S, UiKit.CREAM_DIM, 0, UiKit.bold_font())
	var col := UiKit.RED_BRIGHT.lerp(UiKit.CREAM, 0.3 * pulse) if urgent else UiKit.CREAM
	var dw := UiKit.text_width(digits, UiKit.L)
	UiKit.text(_clock, Vector2(r.end.x - dw - 18, 47), digits, UiKit.L, col)


func _draw_focus() -> void:
	var u := _focus_unit
	if u == null or not is_instance_valid(u):
		return
	var boss := u is Enemy and (u as Enemy).kind == Enemy.Kind.BOSS
	var w := _focus.size.x
	var name_s := (u.display_name if u.display_name != "" else "Officer").to_upper()
	var nw := UiKit.text_width(name_s, UiKit.S) + 30.0
	var stripes := (u as Enemy).stripes() if u is Enemy else 0
	# the name on an ink tag
	var tag := Rect2(Vector2(24, 0), Vector2(nw + (stripes * 8.0 + 4.0 if stripes > 0 else 0.0), 24))
	UiKit.draw_print(_focus, UiKit.slanted(tag, 6.0), UiKit.INK if not boss else UiKit.RED, 0.25)
	UiKit.text(_focus, tag.position + Vector2(14, 19), name_s, UiKit.S, UiKit.CREAM)
	UiKit.stripes(_focus, tag.position + Vector2(nw - 9.0, 12.5), stripes)
	# the health strip
	var bar := Rect2(Vector2(12, 26), Vector2(w - 24, 18))
	var shape := UiKit.slanted(bar, 8.0)
	UiKit.draw_print(_focus, shape, Color(UiKit.INK, 0.88), 0.3)
	var inner := bar.grow(-3.0)
	var f := clampf(u.hp / u.max_hp, 0.0, 1.0)
	if _focus_lag > f:
		_focus.draw_colored_polygon(UiKit.slanted(Rect2(inner.position, Vector2(inner.size.x * _focus_lag, inner.size.y)),
				6.0), Color(UiKit.CREAM, 0.85))
	if f > 0.0:
		UiKit.draw_print(_focus, UiKit.slanted(Rect2(inner.position, Vector2(inner.size.x * f, inner.size.y)), 6.0),
				UiKit.RED_BRIGHT if boss else UiKit.RED, 0.3)


func _draw_morale() -> void:
	var v := _morale_shown
	var w := _morale.size.x
	var bw := 300.0
	var x0 := (w - bw) * 0.5
	var bar := Rect2(Vector2(x0, 6), Vector2(bw, 14))
	UiKit.text(_morale, Vector2(x0 - UiKit.text_width("UPRISING", UiKit.S) - 14, 20), "UPRISING", UiKit.S,
			Color(1.0, 0.42, 0.34), 4)
	UiKit.text(_morale, Vector2(bar.end.x + 14, 20), "DIRECTORATE", UiKit.S, UiKit.CREAM_DIM, 4)
	UiKit.draw_print(_morale, UiKit.slanted(bar.grow(2.0), 5.0), UiKit.INK, 0.0)
	var split := bar.size.x * (v + 100.0) / 200.0
	if split > 0.5:
		UiKit.draw_print(_morale, UiKit.slanted(Rect2(bar.position, Vector2(split, bar.size.y)), 4.0), UiKit.RED, 0.3)
	_morale.draw_rect(Rect2(bar.position + Vector2(split - 1.5, -4), Vector2(3, bar.size.y + 8)), UiKit.CREAM)
	var s := ""
	if _morale_v >= 60.0:
		s = "The uprising is unstoppable!  Rebels +%d %% damage" % int(_morale_v * 0.35)
	elif _morale_v >= 20.0:
		s = "The uprising is gaining ground"
	elif _morale_v > -20.0:
		s = "The battle hangs in the balance"
	elif _morale_v > -60.0:
		s = "The Directorate is pushing back"
	else:
		s = "The Directorate dominates!  Enemies +%d %% damage" % int(-_morale_v * 0.25)
	UiKit.text(_morale, Vector2(0, 44), s, UiKit.S, UiKit.CREAM, 4, UiKit.bold_font(), w, HORIZONTAL_ALIGNMENT_CENTER)


func _draw_toast() -> void:
	if _toast_title == "":
		return
	var r := Rect2(Vector2(8, 2), _toast.size - Vector2(16, 4))
	var dark := _toast_col.get_luminance() < 0.2
	UiKit.draw_print(_toast, UiKit.slanted(r, 12.0), _toast_col, 0.3)
	# an arrow that keeps pointing at the place
	var c := Vector2(44, r.get_center().y)
	_toast.draw_circle(c, 19.0, UiKit.CREAM)
	var ang := overlay.edge_angle(_toast_pos) if _toast_pos != Vector3.INF else -PI * 0.5
	var d := Vector2.from_angle(ang)
	var n := Vector2(-d.y, d.x)
	_toast.draw_colored_polygon(PackedVector2Array([c + d * 13.0, c - d * 8.0 + n * 9.0, c - d * 3.0, c - d * 8.0 - n * 9.0]),
			UiKit.RED if dark else UiKit.INK)
	UiKit.text(_toast, Vector2(78, 28), _toast_title, UiKit.M, UiKit.CREAM)
	var pl := Game.player as Node3D
	var sub := _toast_text
	if is_instance_valid(pl) and _toast_pos != Vector3.INF:
		sub += "   %d m" % int(pl.global_position.distance_to(_toast_pos))
	UiKit.text(_toast, Vector2(78, 48), sub, UiKit.S, Color(UiKit.CREAM, 0.85), 0, UiKit.bold_font())


## The counter grows at every KO and settles again. It is drawn once at its largest and then only scaled, and at the end once more in the
## size it keeps: writing it in another size in every frame costs far more than all the rest of the display.
func _pop_ko() -> void:
	var k := ease(_ko_pop, 0.4)
	_ko_big = _ko_pop > 0.0
	_ko_swell.scale = Vector2.ONE * (lerpf(1.0, KO_GROWS, k) / KO_GROWS if _ko_big else 1.0)
	_ko.self_modulate.a = lerpf(0.75, 1.0, k)
	_redraw(_ko, [_ko_n, _ko_big])


func _draw_ko() -> void:
	var u := KO_GROWS if _ko_big else 1.0
	var fs := roundi((UiKit.M + 6) * u)
	var num := str(_ko_n)
	var w := _ko.size.x
	var nw := UiKit.text_width(num, fs)
	var base := 30.0 + fs * 0.95
	UiKit.text(_ko, Vector2(w - nw, base), num, fs, UiKit.CREAM, roundi(5 * u))
	var small := roundi(UiKit.S * u)
	UiKit.text(_ko, Vector2(w - nw - UiKit.text_width("KO", small) - 8 * u, base), "KO", small, Color(1.0, 0.42, 0.34), roundi(4 * u))
	# a red slash under the number
	var y := base + 6.0 * u
	_ko.draw_colored_polygon(PackedVector2Array([Vector2(w - nw - 4 * u, y + 5 * u), Vector2(w - nw + 6 * u, y), Vector2(w, y),
		Vector2(w - 10 * u, y + 5 * u)]), UiKit.RED)


func _draw_combo() -> void:
	var c := UiKit.CREAM
	if _combo_n >= 50:
		c = UiKit.GOLD
	if _combo_n >= 100:
		c = UiKit.RED_BRIGHT
	var num := str(_combo_n)
	UiKit.text(_combo, Vector2(0, 46), num, UiKit.L + 8, c, 6)
	var nw := UiKit.text_width(num, UiKit.L + 8)
	UiKit.text(_combo, Vector2(nw + 10, 46), "HITS", UiKit.S, Color(1.0, 0.42, 0.34), 4)


func _draw_prompt() -> void:
	if _prompt_text == "":
		return
	var w := _prompt.size.x
	var tw := UiKit.text_width(_prompt_text, UiKit.M)
	var kw := (UiKit.text_width(_prompt_key, UiKit.S) + 14.0 + 12.0) if _prompt_key != "" else 0.0
	var total := kw + tw
	var x := (w - total) * 0.5
	_prompt.draw_texture_rect(UiKit.band_texture(), Rect2(Vector2(x - 70, 8), Vector2(total + 140, 40)), false,
			Color(UiKit.INK, 0.6))
	if _prompt_key != "":
		UiKit.key_cap(_prompt, Vector2(x, 36), _prompt_key, UiKit.S, UiKit.GOLD)
	UiKit.text(_prompt, Vector2(x + kw, 37), _prompt_text, UiKit.M, UiKit.CREAM, 4)


func _draw_legend() -> void:
	var c := _legend
	var items := [["regime", "Directorate outpost"], ["liberated", "Liberated"], ["contested", "Under attack"],
		["commander", "Commander out"], ["objective", "Objective"], ["you", "You"]]
	var x := 12.0
	var y := 20.0
	for it in items:
		var p := Vector2(x + 8, y - 5)
		match String(it[0]):
			"regime":
				c.draw_rect(Rect2(p - Vector2(6, 6), Vector2(12, 12)), UiKit.INK)
				c.draw_circle(p, 2.5, UiKit.RED)
			"liberated", "contested":
				var col := UiKit.RED if it[0] == "liberated" or fmod(_pulse, 0.5) < 0.25 else UiKit.INK
				c.draw_line(p + Vector2(-4, 7), p + Vector2(-4, -8), UiKit.CREAM, 2.0)
				c.draw_colored_polygon(PackedVector2Array([p + Vector2(-4, -8), p + Vector2(8, -4), p + Vector2(-4, -1)]), col)
			"commander":
				c.draw_rect(Rect2(p - Vector2(6, 6), Vector2(12, 12)), UiKit.GOLD)
			"objective":
				c.draw_colored_polygon(PackedVector2Array([p + Vector2(0, -8), p + Vector2(6, 0), p + Vector2(0, 8),
					p + Vector2(-6, 0)]), UiKit.RED_BRIGHT)
			"you":
				c.draw_colored_polygon(PackedVector2Array([p + Vector2(0, -8), p + Vector2(6, 6), p + Vector2(0, 3),
					p + Vector2(-6, 6)]), UiKit.RED_BRIGHT)
		UiKit.text(c, Vector2(x + 22, y + 1), String(it[1]), UiKit.S, UiKit.CREAM, 4, UiKit.bold_font())
		x += 44.0 + UiKit.text_width(String(it[1]), UiKit.S, UiKit.bold_font())
	UiKit.text(c, Vector2(0, y + 27), "[%s]  CLOSE THE MAP" % UiKit.key_for("map"), UiKit.S, UiKit.CREAM_DIM, 4, null,
			c.size.x, HORIZONTAL_ALIGNMENT_RIGHT)


static func _vignette_shader() -> Shader:
	var sh := Shader.new()
	sh.code = """shader_type canvas_item;
// Low health: the edges of the screen darken and lose their colour, pulsing like a heartbeat; with blood
// (Settings.gore >= 1) they turn blood red, in a ragged edge. Drops of blood on the lens: each one bends
// the scene behind it like a lens and stains it dark red, with a glint of light and a thin run above it.
uniform sampler2D screen_tex : hint_screen_texture, filter_linear;
uniform float amount = 0.0;
uniform float pulse = 0.0;
uniform float blood = 0.0;
uniform vec4 drops[12];     // xy centre (UV), z radius (share of the screen height), w opacity
uniform vec4 runs[12];      // xy where it landed (the top of its run), z width of the run, w seed
uniform float aspect = 1.7778;

float h21(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1.0, 0.0)), f.x), mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), f.x), f.y);
}

void fragment() {
	vec2 off = vec2(0.0);
	float cover = 0.0;
	float rim = 0.0;
	float glint = 0.0;
	for (int i = 0; i < 12; i++) {
		vec4 dr = drops[i];
		if (dr.w <= 0.0) {
			continue;
		}
		vec4 rn = runs[i];
		vec2 q = (UV - dr.xy) * vec2(aspect, 1.0);
		// a round drop, a little ragged, heavier and longer at the bottom where it sags
		vec2 qs = q * vec2(1.0, q.y > 0.0 ? 0.8 : 1.05);
		vec2 dir = qs / max(length(qs), 1e-5);
		float rr = dr.z * (0.9 + 0.2 * vnoise(dir * 2.2 + rn.w * 31.0) + 0.06 * vnoise(dir * 6.0 + rn.w * 57.0));
		float dist = length(qs);
		float m = 1.0 - smoothstep(rr * 0.86, rr, dist);
		// the run: a thin streak from where the drop landed down to where it is now
		vec2 top = (rn.xy - dr.xy) * vec2(aspect, 1.0);
		float hh = clamp(dot(q, top) / max(dot(top, top), 1e-6), 0.0, 1.0);
		float sd = length(q - top * hh);
		float w = rn.z * (1.0 - 0.55 * hh) * (0.8 + 0.4 * vnoise(vec2(hh * 9.0, rn.w * 40.0)));
		float run = (1.0 - smoothstep(w * 0.4, w, sd)) * step(1e-5, dot(top, top)) * 0.3 * (1.0 - hh * 0.6);
		off -= q / max(rr, 1e-4) * m * min(dr.z, 0.04) * 0.6;
		cover = max(cover, max(m, run) * dr.w);
		rim = max(rim, m * smoothstep(rr * 0.45, rr * 0.95, dist) * dr.w);
		glint = max(glint, (1.0 - smoothstep(0.0, rr * 0.2, length(qs - vec2(-0.32, -0.4) * rr))) * m * dr.w);
	}
	vec3 c = texture(screen_tex, SCREEN_UV + off * vec2(1.0 / aspect, 1.0)).rgb;
	vec2 d = (UV - 0.5) * vec2(1.7, 1.0);
	float edge = smoothstep(0.12, 0.82, length(d));
	float grey = dot(c, vec3(0.299, 0.587, 0.114));
	c = mix(c, vec3(grey) * vec3(1.0, 0.94, 0.9), amount * (0.45 + 0.55 * edge));
	if (blood > 0.0) {
		float n = vnoise(UV * vec2(7.0, 4.5)) * 0.6 + vnoise(UV * vec2(21.0, 14.0)) * 0.4;
		float e2 = smoothstep(0.3, 0.92, length(d) + (n - 0.5) * 0.26);
		vec3 red = vec3(grey) * vec3(0.9, 0.06, 0.05) + vec3(0.075, 0.0, 0.004);
		c = mix(c, red, blood * amount * e2 * (0.8 + 0.2 * pulse));
	}
	c *= 1.0 - amount * edge * mix(0.7 + 0.25 * pulse, 0.5 + 0.2 * pulse, blood);
	if (cover > 0.0) {
		// blood on glass: thin and see-through in the middle, a dark thick rim, a small sharp glint
		vec3 thin = c * vec3(0.78, 0.16, 0.13) + vec3(0.03, 0.0, 0.002);
		vec3 thick = c * vec3(0.3, 0.02, 0.02) + vec3(0.025, 0.0, 0.002);
		vec3 bc = mix(thin, thick, rim);
		bc += vec3(0.55, 0.38, 0.34) * glint * glint;
		c = mix(c, bc, cover * 0.85);
	}
	COLOR = vec4(c, 1.0);
}
"""
	return sh


# --- pause & end screens -------------------------------------------------------------------------------------

func _build_pause() -> void:
	pause_layer = ColorRect.new()
	(pause_layer as ColorRect).color = Color(UiKit.INK, 0.72)
	pause_layer.visible = false
	_root.add_child(pause_layer)
	pause_layer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var center := Control.new()
	center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	pause_layer.add_child(center)
	center.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 44)
	center.add_child(row)
	_pause_row = row
	row.resized.connect(func(): row.position = -row.size * 0.5)
	var left := VBoxContainer.new()
	left.add_theme_constant_override("separation", 12)
	row.add_child(left)
	var head := PaperPanel.create(PaperPanel.Look.RED, Vector4(28, 0, 44, 6), 7)
	head.slant = 18.0
	head.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	head.add_child(UiKit.label("PAUSED", UiKit.HEADLINE, UiKit.CREAM, 0, UiKit.display_font()))
	left.add_child(head)
	_pause_info = UiKit.label("", UiKit.S, UiKit.CREAM_DIM, 3, UiKit.bold_font())
	left.add_child(_pause_info)
	var gap := Control.new()
	gap.custom_minimum_size = Vector2(0, 8)
	left.add_child(gap)
	var specs := [["Resume", _resume], ["Move List", _open_moves], ["Settings", _open_settings],
			["Photo Mode", _photo_mode], ["Restart Stage", _restart], ["Quit to Main Menu", _to_menu]]
	if Campaign.training:   # the training yard: spawn soldiers, switch options (TrainingYard.open_options)
		specs.insert(1, ["Training Options", _open_training])
		specs[5][0] = "Restart Training"
	for spec in specs:
		var b := make_button(spec[0], spec[1])
		b.name = String(spec[0]).replace(" ", "")
		b.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
		b.custom_minimum_size = Vector2(360, 52)
		left.add_child(b)
		_pause_buttons.append(b)
	# the controls, on a leaflet
	var sheet := PaperPanel.create(PaperPanel.Look.PAPER, Vector4(30, 20, 34, 24), 12)
	sheet.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	row.add_child(sheet)
	var sv := VBoxContainer.new()
	sv.add_theme_constant_override("separation", 6)
	sheet.add_child(sv)
	sv.add_child(UiKit.label("HOW TO FIGHT", UiKit.L, UiKit.RED, 0, UiKit.display_font()))
	var rule := ColorRect.new()
	rule.color = UiKit.INK
	rule.custom_minimum_size = Vector2(0, 3)
	sv.add_child(rule)
	var ct := UiKit.label(controls_text(), UiKit.S, UiKit.INK, 0, UiKit.body_font())
	ct.label_settings.line_spacing = 5.0
	sv.add_child(ct)
	_controls_label = ct


## Photo mode from the pause menu (or V in battle): the battle stays frozen behind a free camera.
func _photo_mode() -> void:
	if PhotoMode.active:
		return
	pause_layer.visible = false
	var pm := PhotoMode.open(battle)
	pm.closed.connect(func():
		pause_layer.visible = true
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		_focus_pause("PhotoMode"))


func _open_settings() -> void:
	var sp := SettingsPanel.new()
	_root.add_child(sp)
	sp.closed.connect(func():
		_focus_pause("Settings")
		_controls_label.text = controls_text())


## The move list of the fighter in play (MoveListPanel).
func _open_moves() -> void:
	_moves = MoveListPanel.open(_root, Game.in_hand())
	_moves.closed.connect(func():
		_moves = null
		_focus_pause("MoveList"))


## The training yard's options and spawn list (TrainingYard.open_options); the pause menu waits under it.
func _open_training() -> void:
	if not Game.battle or not Game.battle.has_method("open_options"):
		return
	pause_layer.visible = false
	var panel: Control = Game.battle.open_options(_root)
	_training = panel
	panel.tree_exited.connect(func():
		_training = null
		if is_instance_valid(pause_layer) and get_tree() and get_tree().paused:
			pause_layer.visible = true
			_focus_pause("TrainingOptions"))


func _focus_pause(n: String) -> void:
	for b in _pause_buttons:
		if b.name == n:
			b.grab_focus()
			return
	if not _pause_buttons.is_empty():
		_pause_buttons[0].grab_focus()


func _input(event: InputEvent) -> void:
	UiKit.note_input(event)


func _unhandled_input(event: InputEvent) -> void:
	if end_layer != null:
		return
	for c in _root.get_children():
		if c is SettingsPanel:
			return
	if is_instance_valid(_moves) or is_instance_valid(_training):
		return
	if Game.cinematic or PhotoMode.active:
		return   # Esc / Start skip the cut-scene instead (or leave photo mode)
	if Loader.covering():
		return   # the loading card is still up; the loader owns the pause state
	if event.is_action_pressed("photo_mode") and not pause_layer.visible and Game.in_battle:
		_pause()
		_photo_mode()
		get_viewport().set_input_as_handled()
		return
	if event.is_action_pressed("pause"):
		if pause_layer.visible:
			_resume()
		elif _map_open:
			_set_map(false)
		else:
			_pause()
		get_viewport().set_input_as_handled()
	elif pause_layer.visible and event is InputEventJoypadButton and event.is_action("ui_cancel"):
		if event.pressed:   # (B) goes on with the fight as it is let go: going down it would set off the Fury
			_back_down = true
		elif _back_down:
			_resume()
		get_viewport().set_input_as_handled()
	elif event is InputEventMouseButton and event.pressed and not pause_layer.visible \
			and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT and pause_layer and not pause_layer.visible \
			and end_layer == null and Game.in_battle and not Game.cinematic:
		_pause()


func _pause() -> void:
	get_tree().paused = true
	if _map_open:
		_set_map(false)
	var st: Dictionary = Campaign.stage()
	var t := int(Game.battle_time)
	_pause_info.text = "%s  -  %s      %02d:%02d      %d KO" % [String(st.get("chapter", "")),
			String(st.get("title", "")), t / 60, t % 60, Game.ko_count]
	pause_layer.visible = true
	Sfx.event("ui_open")
	_pause_row.position = -_pause_row.size * 0.5
	pause_layer.modulate.a = 0.0
	UiKit.show_item(pause_layer, Vector2.ZERO, 0.15)
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_pause_buttons[0].grab_focus()


func _resume() -> void:
	_back_down = false
	get_tree().paused = false
	pause_layer.visible = false
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _restart() -> void:
	Campaign.flush()
	Campaign.restart()


func _to_menu() -> void:
	Campaign.flush()
	get_tree().paused = false
	Engine.time_scale = 1.0
	Sfx.stop_music(0.5)
	get_tree().change_scene_to_file("res://scenes/main_menu.tscn")


func _to_stage_select() -> void:
	Campaign.open_select = true
	_to_menu()


## The results: a newspaper front page (ResultsPage) with the grades, the rank, the experience and what next.
func show_end(victory: bool) -> void:
	if end_layer != null:
		return
	_ending = true
	pause_layer.visible = false
	dialogue.clear()
	apply_hud_mode()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var res: Dictionary = battle.results(victory) if battle and battle.has_method("results") else {}
	var info := {"new_best": false, "unlocked": ""}
	# everybody who fought: [fighter, experience from KOs, their bonus for the stage]
	var team: Array = []
	for h: Player in Game.heroes():
		var bonus := {"rank": 0, "first_clear": 0, "total": 0}
		if victory and not res.is_empty():
			bonus = Campaign.stage_bonus(String(res.get("rank", "C")), h.char_id, h.partner)   # before the record is written
		team.append([h, h.xp_gained, bonus])
	team.sort_custom(func(x, y): return x[0].char_id == Game.character and y[0].char_id != Game.character)
	if victory and not res.is_empty():
		info = Campaign.complete(res)
	for t in team:
		(t[0] as Player).gain_xp(float(t[2].total))
	Campaign.flush()
	res["end_text"] = battle.end_text(victory) if battle and battle.has_method("end_text") else ""
	var page := ResultsPage.new()
	end_layer = page
	_root.add_child(page)
	page.build(victory, res, info, team)
	var first: Button
	if victory and Campaign.has_next():
		first = make_button("Next Stage", func(): Campaign.start_stage(Campaign.current + 1))
		page.buttons.add_child(first)
	var retry := make_button("Retry Stage", _restart)
	page.buttons.add_child(retry)
	page.buttons.add_child(make_button("Stage Select", _to_stage_select))
	page.buttons.add_child(make_button("Main Menu", _to_menu))
	for b in page.buttons.get_children():
		(b as Button).custom_minimum_size = Vector2(230, 50)
	page.first_button = first if first else retry
	# not at once: whoever is still hammering the dodge button would be off to the next stage
	get_tree().create_timer(1.0, true, false, true).timeout.connect(func():
		if is_instance_valid(page) and get_viewport().gui_get_focus_owner() == null:
			page.first_button.grab_focus())
	page.play()
