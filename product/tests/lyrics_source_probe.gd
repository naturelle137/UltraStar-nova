# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Screenshot probe for lyrics_source_shots.py (#823): the real song list with prepared songs whose
# rows name the source of their words. Needs a window and --usn-shots=DIR --usn-lib=DIR.
extends "pad_probe.gd"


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
	main.app.answer_lyrics_question(-1)
	await _button(JOY_BUTTON_DPAD_DOWN, 2)
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)
	var deadline := Time.get_ticks_msec() + 30000
	while JSON.parse_string(main.app.songs_json()).status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(10)
	await _shot("song-list-lyrics-source")
	out.sources = JSON.parse_string(main.app.songs_json()).rows.map(func(r): return r.lyrics_source)
	print("SRC " + JSON.stringify(out))
	quit()
