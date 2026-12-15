# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Controller-only probe for test_gameflow.py: runs the real main scene on a synthetic song folder
# (--usn-lib=DIR) and feeds it joypad events: song list -> sing -> result -> list -> next song,
# three times. With a microphone that cannot be opened it checks the way back with the message.
# Per song it also records the highest live score shown while singing (#565) and the result total.
# Prints one "FLOW {json}" line. With --usn-shots=DIR (a window is needed) it saves screenshots.
# Run: godot --headless --path product/godot --script <this> -- <app flags>
extends "pad_probe.gd"


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


# The help the screen shows: the button hints, or the prose line where a screen still uses it.
func _help() -> Control:
	return main.hint_label if main.hint_label.is_visible_in_tree() else main.hints


# The error panel as the real containers lay it out, and the help text it must not be part of.
func _notice() -> Dictionary:
	var label: Label = main.song_list.notice_label
	var message: String = TranslationServer.translate("SONG_ERR_MIC")
	var screen := root.get_visible_rect()
	var need: Vector2 = main.column.get_combined_minimum_size()
	return {"shown": label.is_visible_in_tree() and label.text == message,
		"panel": label.get_theme_stylebox("normal") is StyleBoxFlat,
		"in_help": message in main.hint_label.text,
		"font": label.get_theme_font_size("font_size"),
		"white": label.get_theme_color("font_color") != main.hint_label.get_theme_color("font_color"),
		"above_help": label.get_global_rect().end.y <= _help().global_position.y,
		"fits": screen.encloses(label.get_global_rect()) and need.x <= screen.size.x and need.y <= screen.size.y}


# The score card as main.gd lays it out: caption, large score, tiles, top to bottom inside the card.
func _score_card() -> Dictionary:
	var at: Dictionary = main.result_view.card_layout()
	return {"caption_clear": at.caption.end.y <= at.points.position.y + 0.01,
		"points_above_tiles": at.points.end.y <= at.tiles.position.y,
		"tiles_inside": at.tiles.end.y <= main.result_view.size.y
			and (main.result_view.singer.is_empty() or (at.tiles.end.y <= at.singer.position.y and at.singer.end.y <= main.result_view.size.y)),
		"tile_height": at.tiles.size.y,
		"contour_label": main.result_view.contour(), "mode": main.result_view.score.get("mode", "")}


# Waits for the result while the song is sung: the highest live score and the label that showed it.
func _sing(shot: bool) -> Dictionary:
	var song := {"live": 0}
	var deadline := Time.get_ticks_msec() + 60000
	while main.app.screen() != "result" and Time.get_ticks_msec() < deadline:
		await process_frame
		var label: Label = main.highway.score
		var points := label.text.to_int()  # the number on screen ("–" reads as 0)
		if main.app.screen() == "play" and label.is_visible_in_tree() and points > song.live:
			song.live = points
			if shot:
				shot = false
				await _shot("2-singing")
	song.sung = await _wait_for("result")
	return song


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
	await _button(JOY_BUTTON_A)  # player setup: continue
	var deadline := Time.get_ticks_msec() + 60000
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	if unplugged:
		main.app.input("type", "m")  # the tallest list: a full page below the search field
		await _frames(3)
		await _button(JOY_BUTTON_A)
		while main.app.load_error() == "" and Time.get_ticks_msec() < deadline:
			await process_frame
		await _frames(3)
		out.screen = main.app.screen()
		out.error = main.app.load_error()
		out.rows = main.song_list.rows_box.entries.size()
		out.notice = _notice()
		await _shot("mic-unavailable")
		await _button(JOY_BUTTON_B)
		out.dismissed = [main.app.screen(), main.app.load_error()]
		out.notice_after = main.song_list.notice_label.visible
	else:
		out.songs = []
		for i in 3:
			if i == 0:
				await _shot("1-list")
			await _button(JOY_BUTTON_A)
			var song := await _sing(i == 0)
			var score: String = main.app.score_json()
			song.points = 0 if score.is_empty() else int(JSON.parse_string(score).points)
			if main.app.entering_name():
				if i == 0:
					await _shot("3-result-name-entry")
				await _button(JOY_BUTTON_B)  # skip the name
			if i == 0:
				if not shots.is_empty():
					await create_timer(1.5).timeout  # the points count up for 1.2 s
				await _shot("4-result")
				out.card = _score_card()
			await _button(JOY_BUTTON_A)  # back
			song.left = main.app.screen()
			song.focus = _songs().focus
			out.songs.append(song)
			if i < 2:
				await _button(JOY_BUTTON_DPAD_DOWN)
				if i == 0:
					await _shot("5-list-next-song")
	print("FLOW " + JSON.stringify(out))
	main.app.shutdown()
	quit()
