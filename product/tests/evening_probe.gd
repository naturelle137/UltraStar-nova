# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Input probe for test_evening.py (WP-M5-03): runs the real main scene on a generated library of three
# songs and builds, reorders, empties and sings the singing evening with input events only:
# controller (D-pad, A, B, Guide button) or keyboard (arrows, Enter, Esc, F8). Prints one
# "EVENING {json}" line. Mode `fit` measures the evening panel and the result screen with the offer in
# both locales at both window sizes instead. With --usn-shots=DIR (a window is needed) it also saves
# screenshots of the flow.
# Run: godot --headless --path product/godot --script <this> -- --usn-lib=DIR --usn-mic=WAV
#   --usn-lang=de|en --usn-input=pad|keys --usn-mode=flow|fit <app flags>
extends "collection_probe.gd"

const LISTS := 0
const EVENING := 5
const ENTRY := 6
const CLEAR := 7


func _queue() -> Array:
	return _lists()["evening"]["members"]


func _evening_state() -> Dictionary:
	var s := _state()
	s["queue"] = _queue().map(func(m): return {"id": m["id"], "missing": m["missing"], "unplayable": m["unplayable"]})
	return s


# The panel on the singing evening; the cursor on its first entry.
func _open_evening() -> void:
	await _press("open")
	await _press("down", _lists()["lists"].size() + (2 if _lists()["shown"] != null else 1))
	await _press("accept")


# Moves the cursor of the panel to entry `n` with the directions.
func _goto(n: int) -> void:
	var panel: CollectionPanel = main.song_list.collection_panel
	var delta := n - panel.cursor
	await _press("down" if delta > 0 else "up", absi(delta))


func _close_panel() -> void:
	for i in 8:
		if not main.song_list.collections_open():
			return
		await _press("cancel")


# Adds the focused song, then the next two songs of the list.
func _add_three(name: String) -> void:
	for n in [1, 2, 3]:
		await _open_evening()
		await _press("accept")  # add the focused song
		out["%s%d" % [name, n]] = _evening_state()
		if n == 1:
			await _shot("1_evening_one_song")
		await _close_panel()
		if n < 3:
			await _press("down")  # the next song is focused


func _result_state() -> Dictionary:
	var ev: Dictionary = JSON.parse_string(main.app.evening_json())
	var players: Dictionary = JSON.parse_string(main.app.players_json())
	var items := Array(main.app.items())
	var offer = ev["offer"]
	return {"screen": main.app.screen(), "items": items, "focus": main.app.focus(),
		"entries": Array(main.items_box.entries), "label": main.evening_label.text if main.evening_label.visible else "",
		"singer": players["singer"]["name"] if players["singer"] != null else "",
		"current": ev["current"]["id"] if ev["current"] != null else null,
		"current_title": ev["current"]["title"] if ev["current"] != null else "", "title_shown": main._song["title"],
		"active": ev["active"], "next": offer["next"]["id"] if offer != null and offer["next"] != null else null,
		"skipped": offer["skipped"].map(func(k): return [k["id"], k["reason"]]) if offer != null else [],
		"hint": main.hints.hints.duplicate(true)}


# The result screen of the evening entry `id` (a name entry is skipped).
func _wait_result(id: String) -> bool:
	var deadline := Time.get_ticks_msec() + 90000
	while Time.get_ticks_msec() < deadline:
		await process_frame
		if main.app.screen() != "result" or main.app.score_json().is_empty():
			continue
		var ev: Dictionary = JSON.parse_string(main.app.evening_json())
		if ev["current"] != null and ev["current"]["id"] == id:
			break
	await _frames(4)
	return main.app.screen() == "result"


func _wait_screen(screen: String) -> void:
	var deadline := Time.get_ticks_msec() + 30000
	while main.app.screen() != screen and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(4)


# Make the entry `path` of the library unplayable and wait until the lists know.
func _remove_song(library: String, name: String) -> void:
	for f in DirAccess.get_files_at(library.path_join(name)):
		DirAccess.remove_absolute(library.path_join(name).path_join(f))
	DirAccess.remove_absolute(library.path_join(name))
	var deadline := Time.get_ticks_msec() + 30000
	while Time.get_ticks_msec() < deadline:
		await process_frame
		var gone := _queue().filter(func(m): return m["unplayable"] != null)
		if not gone.is_empty():
			break
	await _frames(4)


func _evening_flow(library: String) -> void:
	out.start = _state()
	# the evening is the last entry of the panel, empty at first
	await _press("open")
	out.opened = _state()
	await _press("down")
	await _press("accept")
	out.evening_empty = _evening_state()
	await _shot("0_evening_empty")
	await _close_panel()
	await _add_three("added")
	var songs: Array = _queue().map(func(m): return m["id"])
	out.songs = songs
	# reorder: the last entry moves to the front (twice up), the first one moves down
	await _open_evening()
	await _goto(3 + 2)  # the third entry
	await _press("accept")
	out.entry = _evening_state()
	await _shot("2_evening_entry")
	await _press("accept", 2)  # move up, move up
	out.moved_up = _evening_state()
	await _press("cancel")
	await _goto(3 + 1)  # the entry that was first, now second
	await _press("accept")
	await _press("down")  # move down
	await _press("accept")
	out.moved_down = _evening_state()
	await _shot("3_evening_reordered")
	# remove the middle entry
	await _press("cancel")
	await _goto(3 + 1)
	await _press("accept")
	await _goto(3)  # remove
	await _press("accept")
	out.removed = _evening_state()
	# clear: keep it first, then clear it
	await _goto(2)
	await _press("accept")
	out.cleared_asked = _evening_state()
	await _shot("4_evening_clear_asked")
	await _press("accept")  # the cursor starts on "keep it"
	out.kept = _evening_state()
	await _goto(2)
	await _press("accept")
	await _press("up")
	await _press("accept")
	out.cleared = _evening_state()
	await _close_panel()
	# the evening of the singing: the three songs from the top of the list again; the third is removed
	await _press("up", 2)
	await _add_three("sung")
	await _remove_song(library, songs[2])
	out.third_gone = _evening_state()
	await _open_evening()
	await _shot("5_evening_third_missing")
	await _goto(1)  # sing the evening
	await _press("accept")
	out.sang = _state()
	await _wait_result(songs[0])
	await _frames(40)
	out.result1 = _result_state()
	await _shot("6_next_song_offered")
	await _press("accept")  # the next song
	await _wait_result(songs[1])
	await _frames(40)
	out.result2 = _result_state()
	await _shot("7_skipped_and_end")
	await _press("accept")  # back to the list: the end of the evening
	await _wait_screen("songs")
	out.end = {"screen": main.app.screen(), "evening_active": JSON.parse_string(main.app.evening_json())["active"]}
	# cancel on a result with an offer: sing from the first entry, then back
	await _open_evening()
	await _goto(3)
	await _press("accept")
	await _goto(2)  # sing from here
	await _press("accept")
	await _wait_result(songs[0])
	out.result3 = _result_state()
	await _press("cancel")
	await _wait_screen("songs")
	out.backed = {"screen": main.app.screen(), "evening_active": JSON.parse_string(main.app.evening_json())["active"]}


# Every level of the evening panel and the result screen with the offer, at both window sizes in both locales:
# entries fit, nothing overlaps, everything stays on screen and above the button hints.
func _evening_fit(library: String) -> void:
	var panel: CollectionPanel = main.song_list.collection_panel
	var rows: Array = _songs()["rows"]
	var evening: String = JSON.parse_string(main.app.collection_command(JSON.stringify({"cmd": "list-create", "kind": "evening", "name": "evening"})))["result"]["id"]
	for r in rows:
		main.app.collection_command(JSON.stringify({"cmd": "list-add", "list": evening, "song": r["path"]}))
	var res := []
	for loc in ["de", "en"]:
		TranslationServer.set_locale(loc)
		for size in [Vector2i(1280, 800), Vector2i(1920, 1080)]:
			root_size(size)
			await _frames(4)
			var levels := {}
			var fits := true
			var min_font := 99
			for level in [CollectionPanel.Level.LISTS, CollectionPanel.Level.EVENING, CollectionPanel.Level.ENTRY, CollectionPanel.Level.CLEAR]:
				panel.open_panel()
				panel.level = level
				panel.entry_pos = 1
				panel.error = "EVENING_ERR_UNPLAYABLE"
				panel._load()
				panel._refresh()
				await _frames(3)
				for i in panel.list.entries.size():
					fits = fits and panel.list.fits(i)
					min_font = mini(min_font, panel.list.fitted_font_size(i))
				var title_w := panel.title.get_theme_font("font").get_string_size(panel.title.text, HORIZONTAL_ALIGNMENT_LEFT, -1, CollectionPanel.FONT_SIZE_TITLE).x
				var rect := Rect2(panel.global_position, panel.size)
				levels[str(level)] = {"title_fits": title_w <= CollectionPanel.WIDTH, "rect": [rect.position.x, rect.position.y, rect.end.x, rect.end.y],
					"title": panel.title.text, "notice": panel.notice.text}
			panel.close_panel()
			res.append({"locale": loc, "res": "%dx%d" % [size.x, size.y], "fits": fits, "min_font": min_font, "levels": levels,
				"view": [main.song_list.size.x, main.song_list.size.y], "hints_top": main.hints.position.y})
	out.panel = res
	# the result screen as the real containers lay it out. Evening [A, B (file gone), C]: the result of A
	# offers C and names B (one line under the list), the result of C ends the evening (one line); with
	# [A, B] the result of A names B and the end (two lines).
	await _remove_song(library, rows[1]["path"])
	out.result = []
	for scenario in ["offer", "end", "skipped_end"]:
		if scenario == "skipped_end":
			main.app.collection_command(JSON.stringify({"cmd": "list-remove-at", "list": evening, "pos": 2}))
		if scenario != "end":
			main.app.collection_command(JSON.stringify({"cmd": "evening-start"}))
		else:
			await _press("accept")  # the offer of the first scenario: the next song
		await _wait_result(JSON.parse_string(main.app.evening_json())["current"]["id"] if scenario != "end" else rows[2]["path"])
		await _frames(60)
		out.result.append_array(await _measure_result(scenario))
		if scenario != "offer":
			await _button(JOY_BUTTON_B)
			await _wait_screen("songs")
	# the check must fail at a broken width: the same text in a list that is too narrow
	var narrow := FocusList.new()
	narrow.min_width = 300.0
	narrow.size = Vector2(300.0, 600.0)
	narrow.set_entries(PackedStringArray([TranslationServer.translate("ITEM_EVENING_NEXT") % [2, 3, "A long artist name – an even longer song title"]]), 0)
	out.narrow_fits = narrow.fits(0)
	narrow.free()


func _measure_result(scenario: String) -> Array:
	var res := []
	for loc in ["de", "en"]:
		TranslationServer.set_locale(loc)
		for size in [Vector2i(1280, 800), Vector2i(1920, 1080)]:
			root_size(size)
			await _frames(5)
			var label: Label = main.evening_label
			var items: FocusList = main.items_box
			var item_fits := true
			var item_font := 99
			for i in items.entries.size():
				item_fits = item_fits and items.fits(i)
				item_font = mini(item_font, items.fitted_font_size(i))
			var l_rect := label.get_global_rect()
			var i_rect := Rect2(items.global_position, items.size)
			var h_rect := Rect2(main.highscores.global_position, main.highscores.size)
			res.append({"scenario": scenario, "locale": loc, "res": "%dx%d" % [size.x, size.y], "label": label.text, "label_visible": label.visible,
				"label_rect": [l_rect.position.x, l_rect.position.y, l_rect.end.x, l_rect.end.y], "items_rect": [i_rect.position.x, i_rect.position.y, i_rect.end.x, i_rect.end.y],
				"hints_top": main.hints.global_position.y, "view": [main.column.size.x, main.column.size.y], "items": Array(items.entries),
				"item_fits": item_fits, "item_font": item_font, "label_font": label.get_theme_font_size("font_size"),
				"label_wraps": label.get_line_count(),
				"scores_rect": [h_rect.position.x, h_rect.position.y, h_rect.end.x, h_rect.end.y], "label_hit_items": l_rect.intersects(i_rect)})
	return res


func root_size(size: Vector2i) -> void:
	root.size = size


func _run() -> void:
	var folder := ""
	var lang := ""
	var mode := "flow"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			folder = a.substr(10)
		elif a.begins_with("--usn-input="):
			pad = a.substr(12) == "pad"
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
	if mode == "fit":
		await _evening_fit(folder)
	else:
		await _evening_flow(folder)
	print("EVENING " + JSON.stringify(out))
	main.app.shutdown()
	quit()
