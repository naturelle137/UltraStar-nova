# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Input probe for test_filter.py: runs the real main scene on a generated library and drives the
# filter choice of the song list with controller events (R3 opens, D-pad, A, B) and keyboard
# events (F6). Prints one "FILTER {json}" line. With --usn-shots=DIR (a window is needed) it also
# saves screenshots of the flow.
# Run: godot --headless --path product/godot --script <this> -- --usn-folder-probe=DIR <app flags>
extends SceneTree

var main: Node
var shots := ""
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


func _key(code: Key, unicode := 0) -> void:
	for down in [true, false]:
		var e := InputEventKey.new()
		e.keycode = code
		e.physical_keycode = code
		e.unicode = unicode
		e.pressed = down
		await _feed(e)


func _songs() -> Dictionary:
	var d: Dictionary = JSON.parse_string(main.app.songs_json())
	var panel: FilterPanel = main.song_list.filter_panel
	return {"total": d["total"], "query": d["query"], "filter": d["filter"], "facets": d["facets"],
		"paths": d["rows"].map(func(r): return r["path"]), "open": main.song_list.filter_open(),
		"panel": Array(panel.list.entries), "cursor": panel.list.focus, "title": panel.title.text,
		"line": main.song_list.filter_label.text, "line_visible": main.song_list.filter_label.visible,
		"message": main.song_list.message.text, "message_visible": main.song_list.message.visible,
		"rows_visible": main.song_list.rows_box.visible, "screen": main.app.screen()}


func _shot(name: String) -> void:
	if shots.is_empty():
		return
	await _frames(3)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(shots.path_join(name + ".png"))


func _run() -> void:
	var folder := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-folder-probe="):
			folder = a.substr(19)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	main.app.choose_folder(folder)
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # menu: songs
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)  # player setup: continue
	var deadline := Time.get_ticks_msec() + 30000
	while JSON.parse_string(main.app.songs_json())["status"] == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(3)
	out.start = _songs()
	await _shot("1_songs_without_filter")
	await _button(JOY_BUTTON_RIGHT_STICK)  # R3 opens the filter choice
	out.opened = _songs()
	await _shot("2_filter_facets")
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # past the grouping row and the artist: genre
	await _button(JOY_BUTTON_A)  # into the genre values
	out.genre_values = _songs()
	await _shot("3_filter_genre_values")
	await _button(JOY_BUTTON_A)  # toggle the first genre
	out.genre = _songs()
	await _button(JOY_BUTTON_B)  # back to the facets, cursor on genre
	await _button(JOY_BUTTON_DPAD_DOWN, 4)  # decade
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)  # toggle the first decade
	out.both = _songs()
	await _button(JOY_BUTTON_B)
	await _button(JOY_BUTTON_B)  # closes
	out.closed = _songs()
	await _shot("4_songs_with_filter")
	# search inside the filter, typed on the keyboard
	await _key(KEY_S, 115)
	out.searched = _songs()
	await _key(KEY_BACKSPACE)
	# an open filter ignores typing and the sort key
	await _key(KEY_F6)
	out.key_opened = _songs()
	await _key(KEY_S, 115)
	await _key(KEY_TAB)
	out.ignored = _songs()
	await _key(KEY_ESCAPE)
	# no song left: the message names the filter, the panel opens on "clear all"
	main.app.set_filter(JSON.stringify({"genre": ["no such genre"]}))
	await _frames(3)
	out.empty = _songs()
	await _key(KEY_F6)
	out.empty_open = _songs()
	await _shot("5_no_match_filter")
	await _button(JOY_BUTTON_A)  # clear all
	out.cleared = _songs()
	await _button(JOY_BUTTON_B)
	out.end = _songs()
	var column: Control = main.song_list.get_parent()
	out.fits = column.get_combined_minimum_size().y <= root.get_visible_rect().size.y
	print("FILTER " + JSON.stringify(out))
	main.app.shutdown()
	quit()
