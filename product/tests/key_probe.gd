# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Screenshot probe for key_shots.py (#862): the real song list on a one-song library, the key picker
# opened from the keyboard action, moved with the controller (left/right), confirmed into the play
# screen, whose title names the key. Prints one "KEY {json}" line.
# Needs a window and --usn-shots=DIR --usn-lib=DIR.
# Run: godot --path product/godot --script <this> -- <app flags>
extends "pad_probe.gd"


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


func _run() -> void:
	var library := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			library = a.substr(10)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	main.app.choose_folder(library)
	await _button(JOY_BUTTON_DPAD_DOWN, 2)
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)
	var deadline := Time.get_ticks_msec() + 30000
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(5)
	await _shot("0-list")
	await _button(JOY_BUTTON_MISC1)
	out["opened"] = _songs().key_pick != null
	out["hints"] = main.hints.hints.duplicate(true)
	await _shot("1-picker-original")
	await _button(JOY_BUTTON_DPAD_RIGHT, 3)
	out["key_after_right"] = _songs().key_pick.key
	await _shot("2-picker-plus-3")
	await _button(JOY_BUTTON_DPAD_LEFT, 8)
	out["key_after_left"] = _songs().key_pick.key
	await _shot("3-picker-minus-5")
	await _button(JOY_BUTTON_DPAD_RIGHT, 2)  # back to -3
	await _button(JOY_BUTTON_A)
	out["playing"] = await _wait_for("play")
	await create_timer(1.2).timeout
	out["song_key"] = main.app.song_key()
	out["title"] = main.highway.song_title
	await _shot("4-play")
	print("KEY " + JSON.stringify(out))
	main.app.shutdown()
	quit()
