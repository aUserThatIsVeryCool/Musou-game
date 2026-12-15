class_name PaperPanel
extends PanelContainer
## A container drawn as printed matter: a torn sheet of paper (a leaflet, a newspaper) or a slanted block of
## ink or red print. Children are laid out inside its margins as in any PanelContainer.

enum Look { PAPER, INK, RED, GREY }

var look := Look.PAPER
var seed_n := 1
var margin := Vector4(22, 16, 22, 18)   # left, top, right, bottom
var slant := 14.0                       # ink and red blocks lean by this much
var tint := Color.WHITE                 # extra tint over the paper
var shadow := 0.35


static func create(l: Look, m := Vector4(22, 16, 22, 18), s := 1) -> PaperPanel:
	var p := PaperPanel.new()
	p.look = l
	p.margin = m
	p.seed_n = s
	return p


func _ready() -> void:
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var sb := StyleBoxEmpty.new()
	sb.content_margin_left = margin.x
	sb.content_margin_top = margin.y
	sb.content_margin_right = margin.z
	sb.content_margin_bottom = margin.w
	add_theme_stylebox_override("panel", sb)
	resized.connect(queue_redraw)


func _draw() -> void:
	var r := Rect2(Vector2.ZERO, size)
	match look:
		Look.PAPER, Look.GREY:
			var base := UiKit.PAPER if look == Look.PAPER else UiKit.PAPER_GREY
			UiKit.draw_paper(self, UiKit.torn(r, seed_n, 4.0, 11.0), base * tint, shadow)
		Look.INK:
			if shadow > 0.0:
				draw_colored_polygon(UiKit.slanted(Rect2(r.position + Vector2(4, 5), r.size), slant), Color(0, 0, 0, shadow))
			UiKit.draw_print(self, UiKit.slanted(r, slant), Color(UiKit.INK, 0.94 * tint.a), 0.3)
		Look.RED:
			if shadow > 0.0:
				draw_colored_polygon(UiKit.slanted(Rect2(r.position + Vector2(4, 5), r.size), slant), Color(0, 0, 0, shadow))
			UiKit.draw_print(self, UiKit.slanted(r, slant), UiKit.RED * tint, 0.35)
