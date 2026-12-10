# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Input probe for test_browse.py: runs the real main scene on a generated library and drives
# sort and search with joypad events only, then with keyboard events. Prints one "BROWSE {json}"
# line. With --usn-shots=DIR (a window is needed) it also saves screenshots of the flow.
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
	var focused := ""
	for r in d["rows"]:
		if r["focus"]:
			focused = r["path"]
	return {"screen": main.app.screen(), "sort": d["sort"], "query": d["query"], "total": d["total"],
		"focus": focused, "cursor": null if d["keyboard"] == null else d["keyboard"]["cursor"]}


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
	await _button(JOY_BUTTON_RIGHT_SHOULDER)
	await _button(JOY_BUTTON_DPAD_DOWN, 2)
	out.start = _songs()
	await _shot("1_by_artist")
	await _button(JOY_BUTTON_Y)
	out.by_title = _songs()
	await _button(JOY_BUTTON_Y)
	out.by_recent = _songs()
	await _shot("2_recently_added")
	await _button(JOY_BUTTON_RIGHT_SHOULDER)
	out.paged = _songs()
	await _button(JOY_BUTTON_X)  # on-screen keyboard, cursor on "a"
	await _button(JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_DPAD_LEFT, 2)  # wraps in the row to "s"
	await _button(JOY_BUTTON_A)
	out.keyboard = _songs()
	await _button(JOY_BUTTON_DPAD_UP)  # "i"
	await _button(JOY_BUTTON_A)
	out.typed = _songs()
	await _shot("3_keyboard_search")
	await _button(JOY_BUTTON_B)  # close the keyboard, keep the query
	out.closed = _songs()
	await _shot("4_search_results")
	await _button(JOY_BUTTON_Y)
	out.sorted_hits = _songs()
	await _button(JOY_BUTTON_B)  # clear the search
	out.cleared = _songs()
	# keyboard: typing (space is text here, not confirm), backspace, Tab
	for c in "zz ":
		await _key(KEY_SPACE if c == " " else KEY_Z, c.unicode_at(0))
	out.no_match = _songs()
	await _shot("5_no_match")
	for i in 3:
		await _key(KEY_BACKSPACE)
	out.erased = _songs()
	await _key(KEY_S, 115)
	out.many = _songs()
	var column: Control = main.song_list.get_parent()
	out.fits = column.get_combined_minimum_size().y <= root.get_visible_rect().size.y
	await _shot("6_many_hits")
	await _key(KEY_BACKSPACE)
	await _key(KEY_TAB)
	out.tabbed = _songs()
	out.rescans = []
	for press in [_button.bind(JOY_BUTTON_BACK), _key.bind(KEY_F5)]:
		var before: int = JSON.parse_string(main.app.songs_json())["scan"]
		await press.call()
		deadline = Time.get_ticks_msec() + 30000
		while JSON.parse_string(main.app.songs_json())["rescanning"] and Time.get_ticks_msec() < deadline:
			await process_frame
		var after: Dictionary = JSON.parse_string(main.app.songs_json())
		out.rescans.append({"new": after["scan"] > before, "parsed": after["parsed"], "total": after["total"]})
	await _button(JOY_BUTTON_B)
	out.left = main.app.screen()
	print("BROWSE " + JSON.stringify(out))
	main.app.shutdown()
	quit()
