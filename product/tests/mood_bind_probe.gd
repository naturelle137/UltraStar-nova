# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Input probe for test_mood.py (#865): with a mood filter on, the player opens the mood picker of the
# focused song, unticks the filtered mood and confirms once more. Controller input only.
# Prints one "MOOD {json}" line.
# Run: godot --headless --path product/godot --script <this> -- <app flags> --usn-lib=DIR
extends "mood_probe.gd"


func _view() -> Dictionary:
	var panel = main.song_list.collection_panel
	var s := _songs_state()
	return {"open": panel.open, "level": panel.level, "title": panel.title.text, "cursor": panel.cursor,
		"rows": s.rows.map(func(r: Dictionary) -> String: return r.path),
		"focused": JSON.parse_string(main.app.collections_json()).focused}


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-lib="):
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
		var heard: Array = _songs_state().rows.filter(func(r: Dictionary) -> bool: return not r.mood.is_empty())
		if heard.size() >= 3:
			break
		await process_frame
	await _frames(15)
	out.plain_listed = _songs_state().rows.any(func(r: Dictionary) -> bool: return r.path == "Plain - Tune.wav")
	out.plain_picker = JSON.parse_string(main.app.mood_json("Plain - Tune.wav"))
	# filter by the first mood of the loud songs (two songs have it)
	var loud: Array = _songs_state().rows.filter(func(r: Dictionary) -> bool: return r.path == "Anna - Laut")
	var want: String = loud[0].mood[0]
	await _button(JOY_BUTTON_RIGHT_STICK)
	await _frames(5)
	await _presses(JOY_BUTTON_DPAD_DOWN, 7)
	await _button(JOY_BUTTON_A)
	await _frames(5)
	await _presses(JOY_BUTTON_DPAD_DOWN, _songs_state().facets.mood.find(want))
	await _button(JOY_BUTTON_A)
	await _presses(JOY_BUTTON_B, 2)
	await _frames(10)
	out.filtered = _view()
	# the picker of the focused song: the mood row is the third entry
	await _button(JOY_BUTTON_GUIDE)
	await _frames(5)
	await _presses(JOY_BUTTON_DPAD_DOWN, 2)
	await _button(JOY_BUTTON_A)
	await _frames(5)
	out.opened = _view()
	var mood: Dictionary = JSON.parse_string(main.app.mood_json(out.filtered.focused))
	var all: Array = mood.all
	var at := 0
	if mood.moods.size() == 1:  # the last mood cannot be unticked: tick another one first
		var other: String = all.filter(func(m: String) -> bool: return m != want)[0]
		await _presses(JOY_BUTTON_DPAD_DOWN, all.find(other))
		await _button(JOY_BUTTON_A)
		at = all.find(other)
	await _presses(JOY_BUTTON_DPAD_DOWN, posmod(all.find(want) - at, all.size() + 1))
	await _button(JOY_BUTTON_A)  # untick: the song leaves the filtered list
	await _frames(10)
	out.unticked = _view()
	await _button(JOY_BUTTON_A)  # once more: still the same song
	await _frames(10)
	out.again = _view()
	out.want = want
	out.moods = JSON.parse_string(main.app.mood_json(out.filtered.focused)).moods
	await _button(JOY_BUTTON_B)
	out.back = _view()
	print("MOOD " + JSON.stringify(out))
	main.app.shutdown()
	quit()
