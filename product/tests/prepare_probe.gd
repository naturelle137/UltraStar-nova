# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Controller-only probe for test_prepare.py (ADR-0032): runs the real main scene on a folder with
# one plain audio file (--usn-lib=DIR): offer -> confirm -> preparation progress -> prepared ->
# sing -> result. Prints one "PREP {json}" line. With --usn-shots=DIR (a window is needed) it saves
# screenshots; --usn-sing-shot-s=S[,S...] takes a singing one at each S seconds into the song
# (default 3; several values name them 4-singing-S), --usn-stop-after-shots ends the run after the
# last one (a long song), --usn-wait-s=S bounds preparation and song (default 240).
# Run: godot --headless --path product/godot --script <this> -- <app flags>
extends "pad_probe.gd"


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


func _state() -> String:
	var r = _songs().readiness
	return r.state if r != null else ""


# The result card with the reduced-mode label (ADR-0034): the label band lies inside the card, under
# the tiles and above the singer; none for a song scored by its notes.
func _result_card() -> Dictionary:
	var at: Dictionary = main.result_view.card_layout()
	var inside: bool = at.mode.end.y <= main.result_view.size.y and at.mode.position.x >= 0.0 and at.mode.end.x <= main.result_view.size.x
	return {"contour_label": main.result_view.contour(), "mode_inside": inside,
		"mode_below_tiles": at.mode.position.y >= at.tiles.end.y,
		"singer_below_mode": main.result_view.singer.is_empty() or at.singer.position.y >= at.mode.end.y,
		"mode_font": main.result_view.mode_font_size(), "note_font": main.highscores.contour_note_size(),
		"note": main.highscores.contour(), "highscores_wide": main.highscores.size.x,
		"tile_height": at.tiles.size.y}


func _run() -> void:
	var library := ""
	var sing_at: Array = [3.0]
	var stop_after := false
	var wait_s := 240.0
	var locale := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			library = a.substr(10)
		elif a.begins_with("--usn-locale="):
			locale = a.substr(13)
		elif a.begins_with("--usn-sing-shot-s="):
			sing_at = Array(a.substr(18).split(",")).map(func(x): return float(x))
		elif a == "--usn-stop-after-shots":
			stop_after = true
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
	out.before = _state()
	out.offer = main.song_list.notice_label.visible and main.song_list.notice_label.text.begins_with(TranslationServer.translate("SONGS_PREPARE_OFFER"))
	await _shot("1-offer")
	await _button(JOY_BUTTON_A)
	out.stages = []
	var shot_taken := false
	while _state() == "preparing" and Time.get_ticks_msec() < deadline:
		var p = _songs().preparation
		if p != null and p.stage != null and not out.stages.has(p.stage):
			out.stages.append(p.stage)
		if not shot_taken and p != null and p.stage == "separate" and p.progress > 0.2:
			shot_taken = true
			await _shot("2-preparing")
		await process_frame
	if not shot_taken:
		await _shot("2-preparing")
	await _frames(3)
	out.after = _state()
	out.flags = _songs().readiness.flags
	out.row = main.song_list.rows_box.suffixes[0] if main.song_list.rows_box.suffixes.size() > 0 else ""
	await _shot("3-prepared")
	# a `.txt` written into the song folder (PFS-45) makes the next scan list it as the classic song
	var rescan_until := Time.get_ticks_msec() + 4000
	while _state() != "classic-valid" and Time.get_ticks_msec() < rescan_until:
		await process_frame
	await _frames(3)
	await _shot("3b-rescanned")
	await _button(JOY_BUTTON_A)
	out.playing = await _wait_for("play")
	var t0 := Time.get_ticks_msec()
	for at in sing_at:
		while main.app.screen() == "play" and Time.get_ticks_msec() - t0 < int(at * 1000):
			await process_frame
		await _shot("4-singing" if sing_at.size() == 1 else "4-singing-%d" % int(at))
	if stop_after:
		out.screen = main.app.screen()
		print("PREP " + JSON.stringify(out))
		quit()
		return
	while main.app.screen() != "result" and Time.get_ticks_msec() < deadline + int(wait_s * 1000):
		await process_frame
	await _frames(3)
	out.screen = main.app.screen()
	out.score = JSON.parse_string(main.app.score_json()) if not main.app.score_json().is_empty() else null
	out.card = _result_card()
	if main.app.entering_name():
		await _button(JOY_BUTTON_B)  # skip the name
	await _shot("5-result")
	print("PREP " + JSON.stringify(out))
	quit()
