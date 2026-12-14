# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Exercise a real failed preparation and capture the resulting song-list state.
extends "pad_probe.gd"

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
		elif a.begins_with("--usn-res="):
			var res := a.substr(10).split("x")
			root.size = Vector2i(int(res[0]), int(res[1]))
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	TranslationServer.set_locale(locale)
	main.app.choose_folder(library)
	await _button(JOY_BUTTON_DPAD_DOWN, 2)
	await _button(JOY_BUTTON_A, 2)
	var deadline := Time.get_ticks_msec() + 60000
	var songs := JSON.parse_string(main.app.songs_json()) as Dictionary
	while songs.status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
		songs = JSON.parse_string(main.app.songs_json())
	await _button(JOY_BUTTON_A)
	while Time.get_ticks_msec() < deadline:
		await process_frame
		songs = JSON.parse_string(main.app.songs_json())
		if songs.readiness != null and songs.readiness.state == "failed":
			break
	await _frames(5)
	out.state = songs.readiness
	out.suffix = main.song_list.rows_box.suffixes[0]
	out.fits = main.song_list.rows_box.fits(0)
	var notice: Control = main.song_list.notice_label
	var rows: Control = main.song_list.rows_box
	var box := notice.get_global_rect()
	var overlaps := []
	for node in [main.song_list.preview, main.song_list.chosen_label, main.song_list.search_box, main.hints]:
		if notice.is_visible_in_tree() and node.is_visible_in_tree() and box.intersects(node.get_global_transform() * Rect2(Vector2.ZERO, node.size)):
			overlaps.append(node.name)
	if notice.is_visible_in_tree() and box.position.y < (rows.get_global_transform() * Vector2(0, CoverCarousel.CONTENT_HEIGHT)).y:
		overlaps.append("chips")
	out.overlaps = overlaps
	out.view = [root.get_visible_rect().size.x, root.get_visible_rect().size.y]
	out.notice_right = box.end.x
	out.notice_bottom = box.end.y
	out.notice_font = main.song_list.notice_label.get_theme_font_size("font_size")
	out.hidden_lines = main.song_list.notice_label.get_line_count() - main.song_list.notice_label.get_visible_line_count()
	await _shot("failure")
	print("FAILURE " + JSON.stringify(out))
	main.app.shutdown()
	quit()
