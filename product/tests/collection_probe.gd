# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Input probe for test_collection_panel.py: runs the real main scene on a generated library and
# operates the collections of the song list with input events only: controller (D-pad, A, B, right
# trigger) or keyboard (arrows, Enter, Esc, F7). Prints one "COLLECTIONS {json}" line.
# Stages share one config directory and are separate game runs (a restart between them):
#   1 create "AB", add three songs, rename to "ABC", show it
#   2 (restart) the list is as it was; remove one song; show it
#   3 (restart, one member's song folder gone) the missing member is shown as unavailable; delete
# Mode `fit` measures every level of the panel in both locales at both window sizes instead.
# With --usn-shots=DIR (a window is needed) it also saves screenshots of the flow.
# Run: godot --headless --path product/godot --script <this> -- --usn-folder-probe=DIR
#   --usn-stage=N --usn-input=pad|keys --usn-lang=de|en <app flags>
extends SceneTree

var main: Node
var shots := ""
var pad := true
var out := {}


func _init() -> void:
	_run.call_deferred()


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _feed(event: InputEvent) -> void:
	Input.parse_input_event(event)
	await _frames(2)


func _button(index: JoyButton) -> void:
	for down in [true, false]:
		var e := InputEventJoypadButton.new()
		e.button_index = index
		e.pressed = down
		await _feed(e)


func _key(code: Key) -> void:
	for down in [true, false]:
		var e := InputEventKey.new()
		e.keycode = code
		e.physical_keycode = code
		e.pressed = down
		await _feed(e)


# One press of a named button on the controller or the keyboard, `times` in a row.
func _press(name: String, times := 1) -> void:
	for i in times:
		if pad:
			match name:
				"open":
					for value in [1.0, 0.0]:
						var e := InputEventJoypadMotion.new()
						e.axis = JOY_AXIS_TRIGGER_RIGHT
						e.axis_value = value
						await _feed(e)
				"up": await _button(JOY_BUTTON_DPAD_UP)
				"down": await _button(JOY_BUTTON_DPAD_DOWN)
				"left": await _button(JOY_BUTTON_DPAD_LEFT)
				"right": await _button(JOY_BUTTON_DPAD_RIGHT)
				"accept": await _button(JOY_BUTTON_A)
				"cancel": await _button(JOY_BUTTON_B)
		else:
			match name:
				"open": await _key(KEY_F7)
				"up": await _key(KEY_UP)
				"down": await _key(KEY_DOWN)
				"left": await _key(KEY_LEFT)
				"right": await _key(KEY_RIGHT)
				"accept": await _key(KEY_ENTER)
				"cancel": await _key(KEY_ESCAPE)


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


func _lists() -> Dictionary:
	return JSON.parse_string(main.app.collections_json())


func _state() -> Dictionary:
	var d := _songs()
	var panel: CollectionPanel = main.song_list.collection_panel
	var focused := {}
	for r in d["rows"]:
		if r["focus"]:
			focused = r
	var lists := _lists()
	var chips: Array = []
	if d["focus"] != null:
		var rows_box: CoverCarousel = main.song_list.rows_box
		for i in rows_box.rows.size():
			if rows_box.rows[i]["focus"]:
				chips = rows_box.chips[i].map(func(c): return c[0])
	return {"total": d["total"], "collection": d["collection"], "filter": d["filter"], "paths": d["rows"].map(func(r): return r["path"]),
		"focus_path": focused.get("path"), "focus_collections": focused.get("collections", []), "chips": chips,
		"open": main.song_list.collections_open(), "level": panel.level, "panel": Array(panel.list.entries),
		"suffixes": Array(panel.list.suffixes), "blocked": Array(panel.list.blocked), "cursor": panel.list.focus,
		"title": panel.title.text, "notice": panel.notice.text if panel.notice.visible else "",
		"line": main.song_list.filter_label.text, "line_visible": main.song_list.filter_label.visible,
		"rows_visible": main.song_list.rows_box.visible, "name": panel.name_text,
		"lists": lists["lists"].map(func(l): return {"id": l["id"], "name": l["name"], "count": l["count"], "missing": l["missing"],
			"members": l["members"].map(func(m): return m["id"])}),
		"status": lists["status"], "screen": main.app.screen(), "hint": main.hints.hints.duplicate(true)}


func _shot(name: String) -> void:
	if shots.is_empty():
		return
	await _frames(4)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(shots.path_join(name + ".png"))


# Turn the wheel (the shorter way) to `id` and take it.
func _wheel_to(id: String) -> void:
	var panel: CollectionPanel = main.song_list.collection_panel
	for i in 60:
		var w: Dictionary = JSON.parse_string(main.app.wheel_json(panel.name_text, panel.choice, CollectionPanel.NAME_MAX))
		if w["choice"] == id:
			break
		var chars := "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜ0123456789 -"
		var at := chars.find(id) if id.length() == 1 else (chars.length() + 1 if id == "done" else chars.length())
		var here := panel.choice
		var wheel := chars.length() + 2
		await _press("right" if (at - here + wheel) % wheel <= wheel / 2 else "left")
	await _press("accept")


func _type(text: String) -> void:
	for ch in text:
		await _wheel_to(ch)
	await _wheel_to("done")


func _to_songs(folder: String) -> void:
	main.app.choose_folder(folder)
	await _button(JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_DPAD_DOWN)  # menu: songs
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)  # player setup: continue
	var deadline := Time.get_ticks_msec() + 30000
	while _songs()["status"] == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(6)


func _stage1() -> void:
	out.start = _state()
	await _press("open")
	out.opened = _state()
	await _shot("1_collections_empty")
	await _press("accept")  # new collection: the name wheel
	out.wheel = _state()
	await _shot("2_name_wheel")
	await _type("AB")
	out.created = _state()
	await _shot("3_collection_actions")
	await _press("down")  # add the focused song
	await _press("accept")
	out.added1 = _state()
	await _press("cancel")
	await _press("cancel")
	out.closed = _state()
	for n in [2, 3]:
		await _press("down")  # the next song is focused
		await _press("open")
		await _press("accept")
		await _press("down")
		await _press("accept")
		out["added%d" % n] = _state()
		await _press("cancel")
		await _press("cancel")
	await _press("open")
	out.listed = _state()
	await _shot("4_collections_list")
	await _press("accept")
	await _press("down", 3)  # rename
	await _press("accept")
	out.rename_wheel = _state()
	await _type("C")
	out.renamed = _state()
	await _press("up", 3)  # show only this collection
	await _press("accept")
	out.shown = _state()
	await _shot("5_song_list_with_collection")


func _stage2() -> void:
	out.start = _state()
	await _press("open")
	await _press("accept")
	await _press("down", 2)  # the songs in it
	await _press("accept")
	out.members = _state()
	await _shot("6_collection_members")
	await _press("accept")  # takes the first member out
	out.removed = _state()
	await _press("cancel")
	await _press("up", 2)  # show only this collection
	await _press("accept")
	out.shown = _state()


func _stage3() -> void:
	out.start = _state()
	await _press("open")
	await _press("accept")
	await _press("down")
	out.actions = _state()
	await _press("up")
	await _press("accept")  # show only this collection: the missing member is not a row
	out.shown = _state()
	await _shot("7_song_list_missing_member")
	await _press("open")
	await _press("accept")
	await _press("down", 2)
	await _press("accept")
	out.members = _state()
	await _shot("8_missing_member_in_the_panel")
	await _press("cancel")
	await _press("down", 2)  # delete
	await _press("accept")
	out.confirm = _state()
	await _shot("9_delete_collection")
	await _press("accept")  # the cursor starts on "keep it"
	out.kept = _state()
	await _press("accept")
	await _press("up")
	await _press("accept")  # deletes it
	out.deleted = _state()
	await _press("cancel")
	out.end = _state()


# Every level of the panel at both window sizes in both locales: entries fit, the panel stays on
# screen and above the button hints.
func _fit() -> void:
	var panel: CollectionPanel = main.song_list.collection_panel
	var longest := "ÄÖÜ-ÄÖÜ-ÄÖÜ-ÄÖÜ-0123"  # the longest name the wheel can type
	var made: Dictionary = JSON.parse_string(main.app.collection_command(JSON.stringify({"cmd": "list-create", "kind": "collection", "name": longest.left(CollectionPanel.NAME_MAX)})))
	var id: String = made["result"]["id"]
	main.app.collection_command(JSON.stringify({"cmd": "list-add", "list": id, "song": _songs()["rows"][0]["path"]}))
	main.app.collection_command(JSON.stringify({"cmd": "list-add", "list": id, "song": "not/in/the/library"}))
	main.app.collection_command(JSON.stringify({"cmd": "show-collection", "list": id}))
	var res := []
	for loc in ["de", "en"]:
		TranslationServer.set_locale(loc)
		for size in [Vector2i(1280, 800), Vector2i(1920, 1080)]:
			root.size = size
			await _frames(4)
			var levels := {}
			var fits := true
			var min_font := 99
			# walk the levels directly: lists, actions, members, name, delete
			for level in [CollectionPanel.Level.LISTS, CollectionPanel.Level.ACTIONS, CollectionPanel.Level.MEMBERS,
					CollectionPanel.Level.NAME, CollectionPanel.Level.DELETE]:
				panel.open_panel()
				panel.list_id = id
				panel.level = level
				panel.name_text = longest.left(CollectionPanel.NAME_MAX)
				panel.error = "COLLECTION_ERR_NAME_TAKEN"
				panel._load()
				panel._refresh()
				await _frames(3)
				if level != CollectionPanel.Level.NAME:
					for i in panel.list.entries.size():
						fits = fits and panel.list.fits(i)
						min_font = mini(min_font, panel.list.fitted_font_size(i))
				var title_w := panel.title.get_theme_font("font").get_string_size(panel.title.text, HORIZONTAL_ALIGNMENT_LEFT, -1, CollectionPanel.FONT_SIZE_TITLE).x
				var rect := Rect2(panel.global_position, panel.size)
				levels[str(level)] = {"title_fits": title_w <= CollectionPanel.WIDTH, "rect": [rect.position.x, rect.position.y, rect.end.x, rect.end.y],
					"notice": panel.notice.text, "title": panel.title.text}
			panel.close_panel()
			var column: Control = main.song_list
			res.append({"locale": loc, "res": "%dx%d" % [size.x, size.y], "fits": fits, "min_font": min_font, "levels": levels,
				"view": [column.size.x, column.size.y], "hints_top": main.hints.position.y})
	out.fit = res
	# the check must fail at a broken width: the same entries in a list that is too narrow
	var narrow := FocusList.new()
	narrow.min_width = 300.0
	narrow.size = Vector2(300.0, 600.0)
	narrow.row_height = CollectionPanel.ROW_HEIGHT
	narrow.set_entries(PackedStringArray([longest.left(CollectionPanel.NAME_MAX) + " (123)  " + longest]), 0)
	out.narrow_fits = narrow.fits(0)
	narrow.free()


func _run() -> void:
	var folder := ""
	var stage := 1
	var lang := ""
	var mode := "flow"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-folder-probe="):
			folder = a.substr(19)
		elif a.begins_with("--usn-stage="):
			stage = int(a.substr(12))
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
		await _fit()
	else:
		match stage:
			1: await _stage1()
			2: await _stage2()
			_: await _stage3()
	print("COLLECTIONS " + JSON.stringify(out))
	main.app.shutdown()
	quit()
