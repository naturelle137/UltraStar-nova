# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Input probe for test_account.py: runs the real main scene (real containers, window 1280x720) on
# the Settings screen, opens the USDB account dialog from the Songs topic and enters, replaces and
# forgets an account with keyboard and controller events. Prints one "ACCOUNT {json}" line. With
# --usn-shots=DIR (a rendering display is needed) it saves a screenshot per step and locale.
# Run: godot --path product/godot --script <this> -- --usn-audio=null --usn-skip-start <app flags>
extends SceneTree

var main: Node
var shots := ""


func _init() -> void:
	_run.call_deferred()


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _feed(event: InputEvent) -> void:
	Input.parse_input_event(event)
	await _frames(2)


func _action(name: String) -> void:
	for down in [true, false]:
		var e := InputEventAction.new()
		e.action = name
		e.pressed = down
		await _feed(e)


func _type(text: String) -> void:
	for c in text:
		for down in [true, false]:
			var e := InputEventKey.new()
			e.keycode = c.unicode_at(0)
			e.unicode = c.unicode_at(0)
			e.pressed = down
			await _feed(e)


func _shot(name: String) -> void:
	if shots.is_empty():
		return
	await _frames(3)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(shots.path_join(name + ".png"))


func _state() -> Dictionary:
	var d = main.usdb_account
	var rows: Array = []
	for i in d.list.entries.size():
		rows.append(d.list.entries[i])
	var bottom: float = d.list.position.y + d.list.custom_minimum_size.y
	var label_w: float = ThemeDB.fallback_font.get_string_size(d.state_label.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 30).x
	return {"visible": d.visible, "column_visible": main.column.visible, "rows": rows, "status": d.state_label.text,
		"result": d.result_label.text, "focus": d.focus, "editing": d.editing, "bottom": bottom, "window": d.size.y,
		"right": d.list.position.x + d.list.custom_minimum_size.x, "window_w": d.size.x, "status_w": label_w,
		"hints": main.hints.hints.duplicate(true), "row_value": _row_value()}


func _row_value() -> String:
	for r in main.settings_view.rows:
		if r["label"].begins_with(tr("ITEM_USDB_ACCOUNT").split(":")[0]):
			return r["value"]
	return ""


func _to_dialog() -> void:
	main.app.input("navigate", "down")  # topic Songs
	main.app.input("select", "")  # its column
	for _i in 64:  # bounded: a row that never shows must fail below, not hang the CI job (#849)
		if main.app.items()[main.app.focus()] == "usdb-account":
			break
		main.app.input("navigate", "down")
	assert(main.app.items()[main.app.focus()] == "usdb-account", "row usdb-account not reached; focus on " + str(main.app.items()[main.app.focus()]))
	await _frames(3)


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	root.size = Vector2i(1280, 720)
	main.app.input("navigate", "down")
	main.app.input("select", "")  # menu: settings
	var out := {}
	for loc in ["de", "en"]:
		TranslationServer.set_locale(loc)
		await _frames(3)
		var o := {}
		await _to_dialog()
		o["row"] = _state()["row_value"]
		await _shot("settings-row-" + loc)
		await _action("ui_accept")
		await _frames(3)
		o["opened"] = _state()
		await _shot("account-empty-" + loc)
		# user: confirm starts the entry, typed keys, confirm ends it
		await _action("ui_accept")
		await _type("me")
		o["typing_user"] = _state()
		await _action("ui_accept")
		await _action("ui_down")
		# password with the stick: the last character cycles, right adds one
		await _action("ui_accept")
		await _action("ui_down")  # a
		await _action("ui_down")  # b
		await _action("ui_right")
		await _action("ui_up")  # the new character wraps to the last of the set
		o["typing_password"] = _state()
		await _shot("account-password-" + loc)
		await _action("ui_accept")
		await _action("ui_down")
		await _action("ui_accept")  # store
		await _frames(3)
		o["saved"] = _state()
		await _shot("account-stored-" + loc)
		# replace: another user, then store again
		await _action("ui_up")
		await _action("ui_up")  # user row
		await _action("ui_accept")
		await _type("2")
		await _action("ui_accept")
		await _action("ui_down")
		await _action("ui_accept")
		await _type("newpw")
		await _action("ui_accept")
		await _action("ui_down")
		await _action("ui_accept")
		o["replaced"] = _state()
		# forget
		await _action("ui_down")
		await _action("ui_accept")
		o["forgotten"] = _state()
		await _shot("account-forgotten-" + loc)
		# nothing entered: the store is refused with a visible reason
		await _action("ui_up")
		await _action("ui_accept")
		o["incomplete"] = _state()
		await _action("ui_cancel")
		await _frames(3)
		o["closed"] = _state()
		main.app.input("abort", "")  # the column closes; back on the first topic for the next locale
		main.app.input("navigate", "up")
		out[loc] = o
	print("ACCOUNT " + JSON.stringify(out))
	quit()
