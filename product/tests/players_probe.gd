# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Controller-only probe for test_players.py: runs the real main scene on a synthetic song folder
# (--usn-lib=DIR) and feeds it joypad events only. Default: menu -> setup of two players with
# name, colour and avatar -> two songs sung in turn -> a cancelled song. With --usn-flow=fit it
# measures the setup screen of the stored players in the real containers (de/en, two window
# sizes); with --usn-flow=open-mic it screenshots the Open Mic way to the name entry.
# Prints one "PLAYERS {json}" line. With --usn-shots=DIR (a window is needed) it saves screenshots.
# Run: godot --headless --path product/godot --script <this> -- <app flags>
extends "pad_probe.gd"


func _players() -> Dictionary:
	return JSON.parse_string(main.app.players_json())


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


func _trigger() -> void:
	for value in [1.0, 0.0]:
		var e := InputEventJoypadMotion.new()
		e.axis = JOY_AXIS_TRIGGER_LEFT
		e.axis_value = value
		await _feed(e)


func _wait_scan() -> void:
	var deadline := Time.get_ticks_msec() + 60000
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(3)


# From the menu to the setup screen.
func _to_setup() -> void:
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # menu: songs
	await _button(JOY_BUTTON_A)


func _sing(shot: String) -> void:
	await _button(JOY_BUTTON_A)
	await _wait_for("play")
	if not shot.is_empty() and not shots.is_empty():
		var deadline := Time.get_ticks_msec() + 20000
		while main.app.live_points() <= 0 and Time.get_ticks_msec() < deadline:
			await process_frame
		await _shot(shot)
	await _wait_for("result")


func _run() -> void:
	var library := ""
	var flow := "players"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			library = a.substr(10)
		elif a.begins_with("--usn-flow="):
			flow = a.substr(11)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	if not library.is_empty():
		main.app.choose_folder(library)
	await _to_setup()
	out.screen = main.app.screen()
	match flow:
		"fit":
			await _fit()
		"open-mic":
			await _open_mic()
		_:
			await _two_players()
	print("PLAYERS " + JSON.stringify(out))
	main.app.shutdown()
	quit()


func _two_players() -> void:
	out.start = _players()
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # continue wraps to mode, then the count
	await _button(JOY_BUTTON_DPAD_RIGHT)  # two players
	await _button(JOY_BUTTON_DPAD_DOWN)  # player 1: name
	await _button(JOY_BUTTON_A)  # wheel on "A"
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_DPAD_RIGHT)
	await _button(JOY_BUTTON_A)  # "B"
	await _button(JOY_BUTTON_DPAD_LEFT, 2)  # "done" lies before "A"
	await _shot("1-name-wheel")
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_DPAD_RIGHT)  # colour
	await _button(JOY_BUTTON_A, 3)  # turquoise -> violet
	await _button(JOY_BUTTON_DPAD_RIGHT)  # avatar
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_DPAD_RIGHT)  # difficulty
	await _button(JOY_BUTTON_A, 2)  # normal -> hard -> easy
	await _button(JOY_BUTTON_DPAD_DOWN)  # player 2
	await _button(JOY_BUTTON_DPAD_LEFT, 3)  # name
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_DPAD_RIGHT, 2)
	await _button(JOY_BUTTON_A)  # "C"
	await _button(JOY_BUTTON_DPAD_LEFT, 3)  # "done"
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_DPAD_RIGHT)
	await _button(JOY_BUTTON_A, 2)  # turquoise -> yellow
	await _button(JOY_BUTTON_DPAD_RIGHT)
	await _button(JOY_BUTTON_A, 2)
	await _button(JOY_BUTTON_DPAD_RIGHT)  # difficulty
	await _button(JOY_BUTTON_A)  # hard
	await _button(JOY_BUTTON_DPAD_DOWN)  # continue
	out.set = _players()
	await _shot("2-setup")
	await _button(JOY_BUTTON_A)
	await _wait_scan()
	out.panel = {"visible": main.singer_panel.visible, "singer": main.singer_panel.singer.get("label", "")}
	await _shot("3-songs-next-singer")
	await _button(JOY_BUTTON_LEFT_STICK)
	out.changed = _players().turn
	await _button(JOY_BUTTON_LEFT_STICK)
	await _trigger()
	out.reopened = main.app.screen()
	out.reopened_difficulties = _players().players.map(func(p): return p.difficulty)
	await _button(JOY_BUTTON_A)  # continue
	await _wait_scan()
	out.turns = []
	for i in 2:
		out.turns.append(_players().singer.label)
		await _sing("4-play" if i == 0 else "")
		if i == 0:
			out.entering = main.app.entering_name()
			out.on_screen = {"play": main.highway.singer.get("label", ""), "result": main.result_view.singer.get("label", "")}
			if not shots.is_empty():
				await create_timer(1.5).timeout  # the points count up for 1.2 s
			await _shot("5-result")
		out.get_or_add("scores", []).append(main.result_view.score)
		out.get_or_add("tops", []).append(_entry().top)
		await _button(JOY_BUTTON_A)  # back to the list
		await _button(JOY_BUTTON_DPAD_DOWN)  # the next song
	out.after_two = _players().turn
	await _button(JOY_BUTTON_A)  # a cancelled song
	await _wait_for("play")
	await _button(JOY_BUTTON_START)
	await _button(JOY_BUTTON_DPAD_UP)  # abort
	await _button(JOY_BUTTON_A)
	out.cancelled = [main.app.screen(), _players().turn]


func _open_mic() -> void:
	await _button(JOY_BUTTON_DPAD_DOWN)  # continue wraps to mode
	await _button(JOY_BUTTON_DPAD_RIGHT)  # Open Mic
	await _shot("6-setup-open-mic")
	await _button(JOY_BUTTON_DPAD_UP)  # continue
	await _button(JOY_BUTTON_A)
	await _wait_scan()
	out.panel = main.singer_panel.visible
	await _sing("")
	out.entry = _entry().entry
	if not shots.is_empty():
		await create_timer(1.5).timeout
	await _shot("7-open-mic-entry")
	await _button(JOY_BUTTON_DPAD_LEFT)  # "done" lies before "A"
	await _button(JOY_BUTTON_A)
	out.top = _entry().top


# Every box of the setup screen as the real containers lay it out.
func _fit() -> void:
	out.fit = []
	var view: Control = main.setup_view
	for loc in ["de", "en"]:
		TranslationServer.set_locale(loc)
		for res in [Vector2i(1280, 800), Vector2i(1920, 1080)]:
			root.size = res
			await _frames(3)
			var cells: Array = view.cells()
			var fonts := cells.filter(func(c): return c.text != "").map(func(c): return c.size)
			var inside := true
			for c in cells:
				inside = inside and view.get_rect().encloses(c.rect) and c.rect.end.y <= main.hint_label.position.y
			out.fit.append({"locale": loc, "res": "%dx%d" % [res.x, res.y], "fits": cells.all(func(c): return c.fits),
				"min_font": fonts.min(), "inside": inside, "width": view.size.x,
				"names": cells.filter(func(c): return c.field == "name").map(func(c): return c.text)})
			if loc == "de" and res.x == 1920:
				await _shot("8-setup-four-players")
	# the same screen in a width that is too narrow must fail the check
	var narrow: Control = view.get_script().new()
	narrow.size = Vector2(900, 1080)
	narrow.show_state(_players(), Komet.Glow.FULL)
	out.narrow_fits = narrow.cells().all(func(c): return c.fits)
	narrow.free()
