# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Screenshot probe for eviction_shots.py (WP-M5-06): the real Settings and song list with a store
# of three prepared songs and a storage budget that holds one. Controller input only: the budget
# row, the free-space dialog with the plan, its result, the song list with the evicted songs
# offering to be prepared again, and one of them prepared again. Prints one "EVICT {json}" line.
# Needs a window and --usn-shots=DIR --usn-lib=DIR.
# Run: godot --path product/godot --script <this> -- <app flags>
extends "pad_probe.gd"


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


func _dialog() -> Dictionary:
	var j: String = main.app.storage_json()
	return JSON.parse_string(j) if j != "" else {}


# Moves the focus to a row with a bounded number of presses; the test names the row it missed (#849).
func _focus_row(row: int) -> void:
	for _i in 64:
		if main.app.focus() == row:
			return
		await _button(JOY_BUTTON_DPAD_UP if main.app.focus() > row else JOY_BUTTON_DPAD_DOWN)
	assert(main.app.focus() == row, "focus row %d not reached; focus on %d" % [row, main.app.focus()])


func _run() -> void:
	var library := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			library = a.substr(10)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	main.app.choose_folder(library)
	# the list is read once so that the songs are known; then back to the menu
	await _button(JOY_BUTTON_DPAD_DOWN, 2)
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)
	var deadline := Time.get_ticks_msec() + 30000
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	out.before = _songs().rows.map(func(r): return r.state)
	await _button(JOY_BUTTON_B, 2)
	# Settings, topic Songs, the budget row
	await _focus_row(1)
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_DPAD_DOWN, 4)
	out.row = main.app.items()[main.app.focus()]
	out.budget = main.app.storage_budget()
	await _shot("1-budget-row")
	# the free-space row opens the dialog with the plan; nothing is removed yet
	await _button(JOY_BUTTON_DPAD_DOWN)
	out.row2 = main.app.items()[main.app.focus()]
	await _button(JOY_BUTTON_A)
	var plan := _dialog()
	out.plan = {"songs": plan.get("plan", {}).get("evict", []).size(), "freed": plan.get("plan", {}).get("freed_bytes", 0), "names": plan.get("names", [])}
	await _shot("2-confirm")
	# confirm: removed
	await _button(JOY_BUTTON_A)
	out.done = _dialog().get("done", {})
	await _shot("3-done")
	await _button(JOY_BUTTON_A)
	out.closed = _dialog().is_empty()
	# the song list: the evicted songs are not prepared and offer it
	await _button(JOY_BUTTON_B, 2)
	await _focus_row(2)
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(5)
	out.after = _songs().rows.map(func(r): return r.state)
	await _shot("4-list-evicted")
	# the first one is chosen: prepared again
	await _prepare_focused()
	while _songs().readiness.state != "playable-reduced" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(5)
	out.again = _songs().readiness.state
	await _shot("5-prepared-again")
	print("EVICT " + JSON.stringify(out))
	main.app.shutdown()
	quit()
