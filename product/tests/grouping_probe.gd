# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Input probe for test_grouping.py: runs the real main scene on a generated library and groups the
# song list (WP-M5-04) with input events only: controller (R3 opens the filter, A on its grouping row,
# RB jumps to the next group, D-pad, B) or keyboard (F4 takes the next grouping, PgDn jumps).
# Prints one "GROUPING {json}" line. With --usn-shots=DIR (a window is needed) it also saves
# screenshots of every grouping.
# Run: godot --headless --path product/godot --script <this> -- --usn-folder-probe=DIR
#   --usn-input=pad|keys --usn-lang=de|en <app flags>
extends SceneTree

const BY := ["artist", "genre", "language", "decade"]

var main: Node
var shots := ""
var pad := true
var out := {}


func _init() -> void:
	_run.call_deferred()


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _feed(event: InputEvent) -> void:
	Input.parse_input_event(event)
	await _frames(2)


func _button(index: JoyButton, times := 1) -> void:
	for i in times:
		for down in [true, false]:
			var e := InputEventJoypadButton.new()
			e.button_index = index
			e.pressed = down
			await _feed(e)


func _key(code: Key, times := 1) -> void:
	for i in times:
		for down in [true, false]:
			var e := InputEventKey.new()
			e.keycode = code
			e.physical_keycode = code
			e.pressed = down
			await _feed(e)


# One press of a named action on the controller or the keyboard.
func _press(name: String, times := 1) -> void:
	if pad:
		match name:
			"filter": await _button(JOY_BUTTON_RIGHT_STICK, times)
			"down": await _button(JOY_BUTTON_DPAD_DOWN, times)
			"accept": await _button(JOY_BUTTON_A, times)
			"cancel": await _button(JOY_BUTTON_B, times)
			"jump": await _button(JOY_BUTTON_RIGHT_SHOULDER, times)
			"jump_back": await _button(JOY_BUTTON_LEFT_SHOULDER, times)
	else:
		match name:
			"filter": await _key(KEY_F6, times)
			"down": await _key(KEY_DOWN, times)
			"accept": await _key(KEY_ENTER, times)
			"cancel": await _key(KEY_ESCAPE, times)
			"jump": await _key(KEY_PAGEDOWN, times)
			"jump_back": await _key(KEY_PAGEUP, times)


func _state() -> Dictionary:
	var d: Dictionary = JSON.parse_string(main.app.songs_json())
	var label: Label = main.song_list.group_label
	var panel: FilterPanel = main.song_list.filter_panel
	var focus := {}
	for r in d["rows"]:
		if r["focus"]:
			focus = r
	var font := label.get_theme_font("font")
	var size_px := label.get_theme_font_size("font_size")
	return {"total": d["total"], "group": d["group"], "filter": d["filter"], "focus_path": focus.get("path"),
		"focus_index": d["focus"], "starts": d["rows"].map(func(r): return r["group_start"]),
		"label": label.text, "label_visible": label.visible, "label_font": size_px,
		"label_width": font.get_string_size(label.text, HORIZONTAL_ALIGNMENT_LEFT, -1, size_px).x, "label_room": label.size.x,
		"filter_line": main.song_list.filter_label.text, "filter_line_visible": main.song_list.filter_label.visible,
		"open": main.song_list.filter_open(), "panel": Array(panel.list.entries), "cursor": panel.list.focus,
		"rows_visible": main.song_list.rows_box.visible, "sort": d["sort"], "screen": main.app.screen(),
		"facet_artist": d["facets"]["artist"].size(), "paths": d["rows"].map(func(r): return r["path"])}


func _shot(name: String) -> void:
	if shots.is_empty():
		return
	await _frames(4)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(shots.path_join(name + ".png"))


# Next grouping: the grouping row of the filter on the controller, F4 on the keyboard.
func _next_group() -> void:
	if pad:
		await _press("filter")
		await _press("accept")  # the grouping row is first
		await _press("cancel")
	else:
		await _key(KEY_F4)
	await _frames(2)


# The header lines at both window sizes in both locales, with the longest artist name of the library
# (the first one) and an active filter line above: no overlap, the text fits at a font size of 18 or more.
func _fit() -> void:
	var d: Dictionary = JSON.parse_string(main.app.songs_json())
	var artist: String = d["facets"]["artist"][0]
	var res := []
	for loc in ["de", "en"]:
		TranslationServer.set_locale(loc)
		for size in [Vector2i(1280, 800), Vector2i(1920, 1080)]:
			root.size = size
			await _frames(4)
			main.app.input("group", "")  # artist
			main.app.set_filter(JSON.stringify({"artist": [artist]}))
			await _frames(4)
			var st := _state()
			var gl: Label = main.song_list.group_label
			var fl: Label = main.song_list.filter_label
			var rows: Control = main.song_list.rows_box
			var view: Control = main.song_list
			res.append({"locale": loc, "res": "%dx%d" % [size.x, size.y], "group": st["group"], "text": gl.text,
				"font": st["label_font"], "width": st["label_width"], "room": gl.size.x,
				"group_rect": [gl.global_position.x, gl.global_position.y, gl.global_position.x + gl.size.x, gl.global_position.y + gl.size.y],
				"filter_rect": [fl.global_position.x, fl.global_position.y, fl.global_position.x + fl.size.x, fl.global_position.y + fl.size.y],
				"filter_visible": fl.visible, "rows_top": rows.global_position.y, "view": [view.size.x, view.size.y]})
			main.app.set_filter("{}")
			main.app.input("group", "")
			main.app.input("group", "")
			main.app.input("group", "")
			main.app.input("group", "")  # back to none
			await _frames(2)
	out.fit = res
	out.artist = artist
	# the check fails at a broken width: the same text in a label that is too narrow
	var narrow := Label.new()
	narrow.add_theme_font_size_override("font_size", 28)
	var font := narrow.get_theme_font("font")
	out.narrow_fits = font.get_string_size(res[0]["text"], HORIZONTAL_ALIGNMENT_LEFT, -1, 28).x <= 120.0
	narrow.free()


func _run() -> void:
	var mode := "flow"
	var folder := ""
	var lang := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-folder-probe="):
			folder = a.substr(19)
		elif a.begins_with("--usn-input="):
			pad = a.substr(12) == "pad"
		elif a.begins_with("--usn-lang="):
			lang = a.substr(11)
		elif a.begins_with("--usn-mode="):
			mode = a.substr(11)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	if lang != "":
		TranslationServer.set_locale(lang)
	main.app.choose_folder(folder)
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # menu: songs
	await _button(JOY_BUTTON_A, 2)  # player setup: continue
	var deadline := Time.get_ticks_msec() + 30000
	while JSON.parse_string(main.app.songs_json())["status"] == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(6)
	if mode == "fit":
		await _fit()
		print("GROUPING " + JSON.stringify(out))
		main.app.shutdown()
		quit()
		return
	out.start = _state()
	await _shot("0_not_grouped")
	if pad:
		await _press("filter")
		out.opened = _state()
		await _shot("1_filter_with_grouping_row")
		await _press("cancel")
	var steps := []
	for i in BY.size():
		await _next_group()
		var s := _state()
		await _shot("%d_by_%s" % [i + 2, BY[i]])
		await _press("jump")
		var jumped := _state()
		await _shot("%d_by_%s_next_group" % [i + 2, BY[i]])
		await _press("jump_back")
		s.jumped = jumped
		s.back = _state()
		steps.append(s)
	out.steps = steps
	# the artist as a filter beside the grouping: R3, down to the artist row, confirm twice
	await _press("filter")
	await _press("down")
	await _press("accept")
	out.artist_values = _state()
	await _shot("6_artist_values")
	await _press("accept")  # the first artist
	out.artist_chosen = _state()
	await _press("cancel")
	await _press("cancel")
	out.artist_filtered = _state()
	await _shot("7_by_decade_with_artist_filter")
	# the next grouping ends the cycle: not grouped
	await _next_group()
	out.cycled = _state()
	print("GROUPING " + JSON.stringify(out))
	main.app.shutdown()
	quit()
