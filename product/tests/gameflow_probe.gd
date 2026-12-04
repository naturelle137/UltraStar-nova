# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Controller-only probe for test_gameflow.py: runs the real main scene on a synthetic song folder
# (--usn-lib=DIR) and feeds it joypad events: song list -> sing -> result -> list -> next song,
# three times. With a microphone that cannot be opened it checks the way back with the message.
# Prints one "FLOW {json}" line. With --usn-shots=DIR (a window is needed) it saves screenshots.
# Run: godot --headless --path product/godot --script <this> -- <app flags>
extends "pad_probe.gd"


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


func _run() -> void:
	var library := ""
	var unplugged := false
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			library = a.substr(10)
		elif a.begins_with("--usn-mic=device:"):
			unplugged = true
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	main.app.choose_folder(library)
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # menu: songs
	await _button(JOY_BUTTON_A)
	var deadline := Time.get_ticks_msec() + 60000
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	if unplugged:
		await _button(JOY_BUTTON_A)
		while main.app.load_error() == "" and Time.get_ticks_msec() < deadline:
			await process_frame
		await _frames(3)
		out.screen = main.app.screen()
		out.error = main.app.load_error()
		await _shot("mic-unavailable")
		await _button(JOY_BUTTON_B)
		out.dismissed = [main.app.screen(), main.app.load_error()]
	else:
		out.songs = []
		for i in 3:
			if i == 0:
				await _shot("1-list")
			await _button(JOY_BUTTON_A)
			var song := {"sung": await _wait_for("result")}
			song.scored = not main.app.score_json().is_empty()
			if main.app.entering_name():
				if i == 0:
					await _shot("2-result-name-entry")
				await _button(JOY_BUTTON_B)  # skip the name
			if i == 0:
				await _shot("3-result")
			await _button(JOY_BUTTON_A)  # back
			song.left = main.app.screen()
			song.focus = _songs().focus
			out.songs.append(song)
			if i < 2:
				await _button(JOY_BUTTON_DPAD_DOWN)
				if i == 0:
					await _shot("4-list-next-song")
	print("FLOW " + JSON.stringify(out))
	main.app.shutdown()
	quit()
