# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Screenshot probe for stems_shots.py (#863): Settings › Songs with the row "vocals separated" and the
# free-space dialog that names the stems the budget removes. Controller input only. Prints one
# "STEMS {json}" line. Needs a window and --usn-shots=DIR --usn-lib=DIR.
# Run: godot --path product/godot --script <this> -- <app flags>
extends "pad_probe.gd"


func _dialog() -> Dictionary:
	var j: String = main.app.storage_json()
	return JSON.parse_string(j) if j != "" else {}


# Moves the focus to a row with a bounded number of presses; the test names the row it missed.
func _focus_row(row: int) -> void:
	for _i in 64:
		if main.app.focus() == row:
			return
		await _button(JOY_BUTTON_DPAD_UP if main.app.focus() > row else JOY_BUTTON_DPAD_DOWN)
	assert(main.app.focus() == row, "focus row %d not reached; focus on %d" % [row, main.app.focus()])


func _t(msg: String) -> void:
	print("TRACE %s screen=%s focus=%s" % [msg, main.app.screen(), main.app.focus()])


# Moves the focus to the item `id` of the current screen with a bounded number of presses.
func _goto_item(id: String) -> void:
	for _i in 16:
		var items: Array = main.app.items()
		if main.app.focus() < items.size() and items[main.app.focus()] == id:
			return
		await _button(JOY_BUTTON_DPAD_DOWN)
	assert(main.app.items()[main.app.focus()] == id, "item %s not reached" % id)


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			var library: String = a.substr(10)
			out.library = library
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	_t("start")
	main.app.choose_folder(out.library)
	# the list is read once so that the songs are known; then back to the menu
	await _frames(10)
	await _goto_item("songs")
	await _button(JOY_BUTTON_A)
	await _wait_for("players")
	await _button(JOY_BUTTON_A)
	out.songs_open = await _wait_for("songs")
	_t("songs")
	var scanned := Time.get_ticks_msec() + 30000
	while JSON.parse_string(main.app.songs_json()).rows.is_empty() and Time.get_ticks_msec() < scanned:
		await process_frame
	await _frames(5)
	out.list = JSON.parse_string(main.app.songs_json()).status
	out.rows = JSON.parse_string(main.app.songs_json()).rows.size()
	# the background counts the songs that have stems while the game is idle
	var deadline := Time.get_ticks_msec() + 60000
	while Time.get_ticks_msec() < deadline:
		var c = JSON.parse_string(main.app.settings_json()).get("stems")
		if c != null and int(c["total"]) > 0:
			break
		await process_frame
	for _k in 4:
		if main.app.screen() == "menu":
			break
		await _button(JOY_BUTTON_B)
		await _frames(5)
	out.after_b = main.app.screen()
	await _frames(5)
	# Settings, topic Songs, down to the row
	await _goto_item("settings")
	await _button(JOY_BUTTON_A)
	out.settings_open = await _wait_for("settings")
	_t("settings")
	await _frames(20)
	await _focus_row(1)  # the topic "songs"
	out.topic = main.app.focus()
	await _button(JOY_BUTTON_A)
	await _frames(5)
	await _goto_item("stems")
	out.screen = main.app.screen()
	out.row = main.app.items()[main.app.focus()]
	out.stems = JSON.parse_string(main.app.settings_json()).get("stems")
	await _frames(5)
	await _shot("1-settings-songs")
	# the free-space row opens the dialog: the stems that the budget removes are named
	await _button(JOY_BUTTON_DPAD_UP)
	await _button(JOY_BUTTON_A)
	var plan := _dialog()
	out.dialog = {"items": plan.get("items", []), "stems": plan.get("plan", {}).get("stems", {})}
	await _shot("2-free-space")
	print("STEMS " + JSON.stringify(out))
	main.app.shutdown()
	quit()
