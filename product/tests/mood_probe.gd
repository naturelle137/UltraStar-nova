# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Screenshot probe for mood_shots.py (#865): the focused card with its mood, the mood picker of the
# song and the mood facet of the filter. Controller input only. Prints one "MOOD {json}" line.
# Run: godot --path product/godot --script <this> -- <app flags> --usn-shots=DIR --usn-lib=DIR
extends "pad_probe.gd"


func _songs_state() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


func _goto_item(id: String) -> void:
	for _i in 16:
		var items: Array = main.app.items()
		if main.app.focus() < items.size() and items[main.app.focus()] == id:
			return
		await _button(JOY_BUTTON_DPAD_DOWN)
	assert(main.app.items()[main.app.focus()] == id, "item %s not reached" % id)


func _presses(button: int, n: int) -> void:
	for _i in n:
		await _button(button)
		await _frames(2)


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			var library: String = a.substr(10)
			out.library = library
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	main.app.choose_folder(out.library)
	await _frames(10)
	await _goto_item("songs")
	await _button(JOY_BUTTON_A)
	await _wait_for("players")
	await _button(JOY_BUTTON_A)
	await _wait_for("songs")
	var deadline := Time.get_ticks_msec() + 60000
	while Time.get_ticks_msec() < deadline:
		var rows: Array = _songs_state().rows
		if not rows.is_empty() and rows.all(func(r: Dictionary) -> bool: return not r.mood.is_empty()):
			break
		await process_frame
	await _frames(15)
	out.moods = _songs_state().rows.map(func(r: Dictionary) -> Array: return r.mood)
	await _shot("1-list")
	# the panel of the song: new collection, evening, mood
	await _button(JOY_BUTTON_GUIDE)
	await _frames(5)
	await _presses(JOY_BUTTON_DPAD_DOWN, 2)
	await _shot("2-panel")
	await _button(JOY_BUTTON_A)
	await _frames(10)
	await _shot("3-mood-picker")
	out.picker = main.song_list.collection_panel.title.text
	await _presses(JOY_BUTTON_B, 2)
	# the facet: the grouping row, then the facets; mood is the last one
	await _button(JOY_BUTTON_RIGHT_STICK)
	await _frames(5)
	await _presses(JOY_BUTTON_DPAD_DOWN, 7)
	await _shot("4-filter")
	await _button(JOY_BUTTON_A)
	await _frames(5)
	await _shot("5-mood-values")
	await _button(JOY_BUTTON_A)
	await _presses(JOY_BUTTON_B, 2)
	await _frames(10)
	await _shot("6-filtered")
	out.filter = _songs_state().filter
	out.total = _songs_state().total
	print("MOOD " + JSON.stringify(out))
	main.app.shutdown()
	quit()
