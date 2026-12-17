# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Controller-only probe for test_free_song_flow.py (WP-M4-12, AC-P3 row 7): the real main scene on a
# song folder (--usn-lib=DIR) whose first entry is one audio file: song list -> (offer, confirm,
# preparation when the entry is not prepared yet) -> start -> sing -> result. Joypad events only.
# Records the readiness states in the order they were seen, the entry's verdict and flags, the
# play screen and the result with its contour label. Prints one "FREESONG {json}" line.
# With --usn-shots=DIR (a window is needed) it saves 1-list, 2-preparing, 3-prepared, 4-play,
# 5-result; --usn-locale=de|en, --usn-play-shot-s=S times the play shot (default 5), --usn-wait-s=S bounds preparation and song (default 240).
# Run: godot --headless --path product/godot --script <this> -- <app flags>
extends "pad_probe.gd"

var states: Array = []


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


func _note() -> String:
	var r = _songs().readiness
	var s: String = r.state if r != null else ""
	if states.is_empty() or states[-1] != s:
		states.append(s)
	return s


func _run() -> void:
	var library := ""
	var wait_s := 240.0
	var locale := ""
	var play_shot_s := 5.0
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			library = a.substr(10)
		elif a.begins_with("--usn-locale="):
			locale = a.substr(13)
		elif a.begins_with("--usn-play-shot-s="):
			play_shot_s = float(a.substr(18))
		elif a.begins_with("--usn-wait-s="):
			wait_s = float(a.substr(13))
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	if not locale.is_empty():
		TranslationServer.set_locale(locale)
		await _frames(2)
	main.app.choose_folder(library)
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # menu: songs
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)  # player setup: continue
	var deadline := Time.get_ticks_msec() + int(wait_s * 1000)
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(5)
	out.first = _note()
	await _shot("1-list")
	if out.first == "not-prepared":
		await _button(JOY_BUTTON_A)  # confirm the offer: the song is prepared
		var prep_t0 := Time.get_ticks_msec()
		var shot_taken := false
		while _note() == "preparing" and Time.get_ticks_msec() < deadline:
			if not shot_taken and _songs().preparation != null:
				shot_taken = true
				await _frames(10)
				await _shot("2-preparing")
			await process_frame
		out.prepare_s = (Time.get_ticks_msec() - prep_t0) / 1000.0
		await _frames(3)
	out.after = _note()
	out.states = states
	var songs := _songs()
	out.rows = songs.rows.size()
	out.row = {"state": songs.rows[0].state, "valid": songs.rows[0].valid, "flags": songs.rows[0].flags,
		"contour": songs.rows[0].contour, "audio_only": songs.rows[0].audio_only, "title": songs.rows[0].title}
	out.readiness = songs.readiness
	out.chip = main.song_list.rows_box.suffixes[0] if main.song_list.rows_box.suffixes.size() > 0 else ""
	await _shot("3-prepared")
	if not out.row.valid:  # failed or offered: nothing to sing
		print("FREESONG " + JSON.stringify(out))
		main.app.shutdown()
		quit()
		return
	await _button(JOY_BUTTON_A)  # start the song
	out.playing = await _wait_for("play")
	var t0 := Time.get_ticks_msec()
	while main.app.screen() == "play" and Time.get_ticks_msec() - t0 < int(play_shot_s * 1000):
		await process_frame
	await _shot("4-play")
	out.live = JSON.parse_string(main.app.score_json()) if not main.app.score_json().is_empty() else null
	while main.app.screen() != "result" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(3)
	out.screen = main.app.screen()
	out.sung_s = (Time.get_ticks_msec() - t0) / 1000.0
	out.score = JSON.parse_string(main.app.score_json()) if not main.app.score_json().is_empty() else null
	out.card = {"contour_label": main.result_view.contour(), "mode_font": main.result_view.mode_font_size()}
	if main.app.entering_name():
		await _button(JOY_BUTTON_B)  # skip the name
	if not shots.is_empty():
		await create_timer(2.5).timeout  # the score counts up
	await _shot("5-result")
	print("FREESONG " + JSON.stringify(out))
	main.app.shutdown()
	quit()
