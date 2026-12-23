# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Probe for test_song_facts.py (#860): runs the real main scene on a generated library and
#  - mode `flow`: reads the facts of the focused row, presses "Überrasch mich" with the right stick (controller)
#    and F9 (keyboard) and reports where the focus goes; with --usn-shots=DIR it saves screenshots;
#  - mode `fit`: measures the facts line in both locales at both window sizes for the longest line there can be
#    and checks that it stays under the cover, inside the caption width and above the button hints.
# Also formats synthetic rows through SongFacts (record, last sung, missing values) in both locales.
# Prints one "FACTS {json}" line. Run: godot --headless --path product/godot --script <this> --
#   --usn-folder-probe=DIR --usn-lang=de|en --usn-mode=flow|fit <app flags>
extends SceneTree

var main: Node
var shots := ""
var out := {}


func _init() -> void:
	_run.call_deferred()


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _feed(event: InputEvent) -> void:
	Input.parse_input_event(event)
	await _frames(3)


func _button(index: JoyButton) -> void:
	for down in [true, false]:
		var e := InputEventJoypadButton.new()
		e.button_index = index
		e.pressed = down
		await _feed(e)


func _stick_up() -> void:
	for v in [-1.0, 0.0]:
		var e := InputEventJoypadMotion.new()
		e.axis = JOY_AXIS_RIGHT_Y
		e.axis_value = v
		await _feed(e)


func _key(code: Key) -> void:
	for down in [true, false]:
		var e := InputEventKey.new()
		e.keycode = code
		e.physical_keycode = code
		e.pressed = down
		await _feed(e)


func _state() -> Dictionary:
	var d: Dictionary = JSON.parse_string(main.app.songs_json())
	var focus := {}
	for r in d["rows"]:
		if r["focus"]:
			focus = r
	var carousel: CoverCarousel = main.song_list.rows_box
	return {"total": d["total"], "focus": focus.get("path", ""), "row": focus, "line": carousel.facts[carousel.focus] if carousel.focus >= 0 and carousel.focus < carousel.facts.size() else {},
		"no_surprise": d["no_surprise"], "notice": main.song_list.notice_label.text, "notice_visible": main.song_list.notice_label.visible,
		"screen": main.app.screen()}


func _shot(name: String) -> void:
	if shots.is_empty():
		return
	await _frames(3)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(shots.path_join(name + ".png"))


func _to_songs(folder: String) -> void:
	main.app.choose_folder(folder)
	await _button(JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)
	var deadline := Time.get_ticks_msec() + 30000
	while JSON.parse_string(main.app.songs_json())["status"] == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(4)


# SongFacts on synthetic rows (a day is 86400 s; the zone is UTC+1): what a row with and without values shows.
func _formats() -> Dictionary:
	var now := 1_800_000_000_000  # ms
	var hour := 3_600_000
	var day := 86_400_000
	# 12:00 local on the day: noon, so "yesterday" is a calendar day, not 24 hours
	var noon: int = (floori((now / 1000.0 + 3600) / 86400) * 86400 - 3600 + 43200) * 1000
	var rows := {
		"full": {"duet": true, "length_s": 222, "decade": 1990, "language": "English",
			"facts": {"record": {"name": "ANNA", "points": 9850}, "last_sung_ms": noon - 3 * day, "now_ms": noon + hour}},
		"today": {"facts": {"record": null, "last_sung_ms": noon - hour, "now_ms": noon}},
		"yesterday": {"facts": {"record": null, "last_sung_ms": noon - day + hour, "now_ms": noon}},
		"empty": {"duet": false, "length_s": null, "decade": null, "language": null, "facts": {"record": null, "last_sung_ms": null, "now_ms": noon}},
		"zero_length": {"length_s": 0},
		"after_midnight": {"facts": {"last_sung_ms": noon - day / 2 + 1000, "now_ms": noon}},
		"before_midnight": {"facts": {"last_sung_ms": noon - day / 2 - 1000, "now_ms": noon}},
	}
	var res := {}
	for k in rows:
		res[k] = SongFacts.line(rows[k], 3600)
	res["duration"] = [SongFacts.duration(5), SongFacts.duration(222), SongFacts.duration(3600 + 61)]
	return res


func _flow() -> void:
	out.start = _state()
	await _shot("1_facts_line")
	if not shots.is_empty():  # the full line (duet, record, last sung) as a synthetic row: no song was sung in this run
		var carousel: CoverCarousel = main.song_list.rows_box
		var full: Dictionary = out.start.row.duplicate()
		full["duet"] = true
		full["facts"] = {"record": {"name": "ANNA", "points": 9850}, "last_sung_ms": 1000, "now_ms": 1000 + 3 * 86_400_000}
		var lines: Array = carousel.facts.duplicate()
		lines[carousel.focus] = SongFacts.line(full, 0)
		main.set_process(false)  # the frame refresh would put the real line back
		carousel.facts = lines
		carousel.queue_redraw()
		await _shot("1b_facts_line_full")
		main.set_process(true)
	var seen := [out.start.focus]
	out.pad = []
	for i in 6:
		await _stick_up()  # the right stick up
		var s := _state()
		out.pad.append(s)
		seen.append(s.focus)
		if i == 0:
			await _shot("2_surprise")
	out.keys = []
	for i in 3:
		await _key(KEY_F9)
		out.keys.append(_state())
	# a filter nothing passes: the surprise finds no song, says so, and the next command takes the message away
	main.app.set_filter(JSON.stringify({"genre": ["no such genre"]}))
	await _frames(3)
	await _key(KEY_F9)
	out.empty = _state()
	await _shot("3_surprise_none")
	main.app.set_filter("{}")
	await _frames(3)
	out.cleared = _state()
	# the search leaves a single song: there is no other one to come up
	for c in "usn":
		main.app.input("type", c)
	await _frames(3)
	out.searched = _state()
	await _key(KEY_ESCAPE)


# The longest facts line there is, at both sizes in both locales: inside the caption, under the cover.
func _fit() -> void:
	var carousel: CoverCarousel = main.song_list.rows_box
	var res := []
	for loc in ["de", "en"]:
		TranslationServer.set_locale(loc)
		for size in [Vector2i(1280, 800), Vector2i(1920, 1080)]:
			root.size = size
			await _frames(4)
			var d: Dictionary = JSON.parse_string(main.app.songs_json())
			var rows: Array = d["rows"]
			var focus := 0
			for i in rows.size():
				if rows[i]["focus"]:
					focus = i
			var row: Dictionary = rows[focus].duplicate()
			row["duet"] = true
			row["length_s"] = 3599
			row["decade"] = 2020
			row["language"] = "Mazedonisch / Mazedonisch"
			row["facts"] = {"record": {"name": "ÄÖÜ-ÄÖÜ-0123", "points": 10000}, "last_sung_ms": 1000, "now_ms": 1000 + 123 * 86_400_000}
			var line := SongFacts.line(row, 0)
			var facts := carousel.facts.duplicate()
			facts[carousel.focus] = line
			carousel.facts = facts
			carousel.queue_redraw()
			await _frames(3)
			var lay := carousel.facts_layout(carousel.focus)
			var cover: Rect2 = Rect2(main.song_list.preview.global_position, main.song_list.preview.size * main.song_list.preview.scale)
			var carousel_scale := carousel.scale.x
			# y of the facts line in screen space: below the title and the artist, which sit under the cover band
			var line_top: float = carousel.global_position.y + (CoverCarousel.BAND + 70.0) * carousel_scale
			var line_bottom: float = carousel.global_position.y + CoverCarousel.CONTENT_HEIGHT * carousel_scale
			res.append({"locale": loc, "res": "%dx%d" % [size.x, size.y], "text": line["text"], "layout": lay,
				"cover_bottom": cover.end.y, "line_top": line_top, "line_bottom": line_bottom,
				"hints_top": main.hints.position.y if main.hints.visible else float(size.y), "width": float(size.x),
				"scale": carousel_scale, 
				"view_w": main.song_list.size.x, "hint": {"visible": main.song_list.surprise_hint.visible, "rect": [main.song_list.surprise_hint.position.x, main.song_list.surprise_hint.position.y,
					main.song_list.surprise_hint.position.x + main.song_list.surprise_hint.size.x, main.song_list.surprise_hint.position.y + main.song_list.surprise_hint.size.y],
					"status": [main.song_list.position_label.position.x, main.song_list.position_label.position.x + main.song_list.position_label.size.x],
					"text": main.song_list.position_label.text, "header_room": main.song_list.header_room}})
	out.fit = res
	# the check must fail when the room is too small: the same line in a caption of 200 px
	var narrow := CoverCarousel.new()
	narrow.size = Vector2(200.0, 700.0)
	narrow.facts = [{"duet": true, "text": "3:59 · 2020s · Mazedonisch · Rekord: ÄÖÜ-ÄÖÜ-0123 10.000 · zuletzt gesungen: vor 123 Tagen"}]
	out.narrow = narrow.facts_layout(0)
	narrow.free()


func _run() -> void:
	var folder := ""
	var lang := ""
	var mode := "flow"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-folder-probe="):
			folder = a.substr(19)
		elif a.begins_with("--usn-lang="):
			lang = a.substr(11)
		elif a.begins_with("--usn-mode="):
			mode = a.substr(11)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	if lang != "":
		TranslationServer.set_locale(lang)
	await _to_songs(folder)
	out.formats = _formats()
	if mode == "fit":
		await _fit()
	else:
		await _flow()
	print("FACTS " + JSON.stringify(out))
	main.app.shutdown()
	quit()
