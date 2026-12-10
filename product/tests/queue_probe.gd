# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Controller-only probe for test_prepare.py: runs the real main scene on a folder of plain audio
# files (--usn-lib=DIR), queues three of them, takes one out again with Start and reports the layout
# the containers gave the song list with a full page and the queue notice. Prints one "QUEUE {json}"
# line. With --usn-shots=DIR (a window is needed) it saves screenshots.
# Run: godot --headless --path product/godot --script <this> -- <app flags>
extends "pad_probe.gd"


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


# What is on screen, as laid out: the lowest and rightmost edge of the list and the hint below it.
func _layout() -> Dictionary:
	await _frames(3)
	var view: Vector2 = root.get_visible_rect().size
	var bottom := 0.0
	var right := 0.0
	for n in [main.song_list.notice_label, main.song_list.position_label, main.song_list.rows_box, main.hint_label]:
		if n.is_visible_in_tree():
			var r: Rect2 = n.get_global_rect()
			bottom = maxf(bottom, r.end.y)
			right = maxf(right, r.end.x)
	var notice: Label = main.song_list.notice_label
	# what the notice must stay clear of: the caption with its chips, the chosen song, the hints
	var overlaps := []
	if notice.is_visible_in_tree():
		var box := notice.get_global_rect()
		var rows: Control = main.song_list.rows_box
		if box.position.y < (rows.get_global_transform() * Vector2(0, CoverCarousel.CONTENT_HEIGHT)).y:
			overlaps.append("chips")
		for n in [main.song_list.preview, main.song_list.chosen_label, main.song_list.search_box, main.hints]:
			if n.is_visible_in_tree() and box.intersects(n.get_global_transform() * Rect2(Vector2.ZERO, n.size)):
				overlaps.append(String(n.name))
	return {"overlaps": overlaps, "view": [view.x, view.y], "top": main.title_label.get_global_rect().position.y, "bottom": bottom,
		"right": right, "notice": notice.text, "status": main.song_list.position_label.text,
		"font": notice.get_theme_font_size("font_size"), "lines": notice.get_line_count(),
		"hidden_lines": notice.get_line_count() - notice.get_visible_line_count()}


func _run() -> void:
	var library := ""
	var locale := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			library = a.substr(10)
		elif a.begins_with("--usn-locale="):
			locale = a.substr(13)
		elif a.begins_with("--usn-res="):  # headless ignores --resolution
			var res := a.substr(10).split("x")
			root.size = Vector2i(int(res[0]), int(res[1]))
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	if not locale.is_empty():
		TranslationServer.set_locale(locale)
	main.app.choose_folder(library)
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # menu: songs
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)  # player setup: continue
	var deadline := Time.get_ticks_msec() + 60000
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _button(JOY_BUTTON_A)  # first song: prepared at once
	for i in 2:
		await _button(JOY_BUTTON_DPAD_DOWN)
		await _button(JOY_BUTTON_A)  # queued
	while _songs().preparation.stage != "separate" and Time.get_ticks_msec() < deadline:
		await process_frame
	out.queued = await _layout()
	await _shot("1-queue")
	await _button(JOY_BUTTON_DPAD_DOWN)
	out.offer = await _layout()
	await _shot("2-add-to-queue")
	await _button(JOY_BUTTON_X)  # on-screen keyboard
	out.keyboard = await _layout()
	await _button(JOY_BUTTON_B)
	main.app.input("type", "s")  # search field over a full page
	out.search = await _layout()
	await _shot("3-search")
	await _button(JOY_BUTTON_B)  # clear the query
	for i in 30:  # to the song being prepared: its chip shows the progress
		if _songs().readiness.state == "preparing":
			break
		await _button(JOY_BUTTON_DPAD_UP)
	out.preparing = await _layout()
	await _shot("3b-preparing")
	for i in 30:  # to a waiting song
		if _songs().readiness.state == "queued":
			break
		await _button(JOY_BUTTON_DPAD_DOWN)
	out.before = _songs().readiness.state
	await _button(JOY_BUTTON_START)
	out.after = _songs().readiness.state
	out.waiting = _songs().preparation.waiting
	await _shot("4-removed")
	await _button(JOY_BUTTON_B)  # leave the list: the queue goes on
	out.screen = main.app.screen()
	await _button(JOY_BUTTON_A)  # focus is back on the first menu item or on songs
	out.running = _songs().preparation != null
	print("QUEUE " + JSON.stringify(out))
	main.app.shutdown()
	quit()
