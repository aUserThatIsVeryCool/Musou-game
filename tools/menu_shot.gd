extends Node
## Screenshots of the main menu and its panels:
##   godot --path . res://tools/menu_shot.tscn -- <out_dir>

func _ready() -> void:
	var out: String = OS.get_cmdline_user_args()[0] if OS.get_cmdline_user_args().size() > 0 else "user://shots"
	DirAccess.make_dir_recursive_absolute(out)
	var menu: Node = load("res://scenes/main_menu.tscn").instantiate()
	get_tree().root.add_child.call_deferred(menu)
	await get_tree().create_timer(2.5).timeout
	await _shot(out + "/menu.png")
	menu._show_story()
	await get_tree().create_timer(0.5).timeout
	await _shot(out + "/story.png")
	menu._show_panel("CREDITS", menu.CREDITS, false)
	await get_tree().create_timer(0.5).timeout
	await _shot(out + "/credits.png")
	menu._hide_panel()
	menu._show_stages()
	await get_tree().create_timer(0.8).timeout
	await _shot(out + "/stages.png")
	(menu._stage_buttons[1] as Button).grab_focus()
	await get_tree().create_timer(0.5).timeout
	await _shot(out + "/stages_2.png")
	menu._stage_chosen(0)
	menu._pick("mara")
	await get_tree().create_timer(0.8).timeout
	await _shot(out + "/select_mara.png")
	(menu._sel_buttons["tomas"] as Button).grab_focus()
	await get_tree().create_timer(0.8).timeout
	await _shot(out + "/select_tomas.png")
	(menu._sel_buttons["vesna"] as Button).grab_focus()
	await get_tree().create_timer(0.8).timeout
	await _shot(out + "/select_vesna.png")
	menu._hide_select()
	menu._open_settings()
	await get_tree().create_timer(0.5).timeout
	await _shot(out + "/settings.png")
	get_tree().quit()


func _shot(path: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(path)
