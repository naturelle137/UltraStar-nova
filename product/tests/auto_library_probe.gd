# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Screenshot probe for auto_library_shots.py (WP-M4-07): the real song list on a library of five
# plain audio files (--usn-lib=DIR) in the states unprepared, prepared, reduced and failed, then
# the last one is confirmed and its preparation shown. Controller input only. Prints one
# "AUTOLIB {json}" line. Needs a window and --usn-shots=DIR.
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
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # menu: songs
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)  # player setup: continue
	var deadline := Time.get_ticks_msec() + 30000
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(5)
	out.rows = _songs().rows.map(func(r): return {"path": r.path, "state": r.state, "valid": r.valid, "flags": r.flags})
	# one picture per row, top to bottom: unprepared, prepared, reduced, failed (damaged store), unprepared
	for i in out.rows.size():
		var state: String = out.rows[i].state
		await _frames(3)
		await _shot("%d-%s" % [i + 1, state])
		if i < out.rows.size() - 1:
			await _button(JOY_BUTTON_DPAD_DOWN)
	# the last song is confirmed and the held worker keeps it preparing
	await _button(JOY_BUTTON_A)
	while _songs().readiness.state != "preparing" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(5)
	out.after = _songs().readiness.state
	await _shot("6-preparing")
	print("AUTOLIB " + JSON.stringify(out))
	main.app.shutdown()
	quit()
