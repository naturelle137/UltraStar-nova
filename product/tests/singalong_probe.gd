# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Screenshot probe for singalong_shots.py (#828): the real song list on a library of three plain files
# (line times in an `.lrc`, line times in a `SYLT` tag, no text). Controller input only: the choice
# "sing now / prepare", the line-synced play screen, the list with the preparation queued after the
# song, and a song without line times. Prints one "SING {json}" line.
# Needs a window and --usn-shots=DIR --usn-lib=DIR.
# Run: godot --path product/godot --script <this> -- <app flags>
extends "pad_probe.gd"


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


func _focus(path: String) -> void:
	for i in 6:
		var s := _songs()
		if s.rows[int(s.focus) % 10].path == path:
			return
		await _button(JOY_BUTTON_DPAD_DOWN)


func _sing(path: String, tag: String, at_s: float) -> void:
	await _focus(path)
	await _button(JOY_BUTTON_A)
	out[tag + "_choice"] = _songs().choice != null
	await _shot("%s-1-choice" % tag)
	await _button(JOY_BUTTON_A)  # "sing now" is the default
	var t0 := Time.get_ticks_msec()
	out[tag + "_playing"] = await _wait_for("play")
	out[tag + "_start_ms"] = Time.get_ticks_msec() - t0
	out[tag + "_along"] = main.app.sing_along_json()
	await create_timer(at_s).timeout
	await _shot("%s-2-play" % tag)
	var deadline := Time.get_ticks_msec() + 60000
	while main.app.screen() == "play" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(3)
	out[tag + "_after"] = main.app.screen()
	out[tag + "_queued"] = _songs().rows.filter(func(r): return r.state == "preparing" or r.state == "queued").size()
	await _shot("%s-3-queued" % tag)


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
	await _sing("Aurora Fixtures - First Tune.wav", "synced", 2.2)
	# the worker is busy with the first song: the bare file waits behind it
	await _sing("Cobalt Trio - Third Tune.flac", "bare", 1.5)
	print("SING " + JSON.stringify(out))
	main.app.shutdown()
	quit()
