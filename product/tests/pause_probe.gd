# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Controller-only probe for test_pause.py: runs the real main scene on a synthetic song folder
# (--usn-lib=DIR) and feeds it joypad events (song list -> sing -> pause -> resume -> restart ->
# abort). Prints one "PAUSE {json}" line. With --usn-shots=DIR (a window is needed) it also
# saves screenshots of the flow.
# Run: godot --headless --path product/godot --script <this> -- <app flags>
extends "pad_probe.gd"


func _wait_clock(ms: int) -> void:
	var deadline := Time.get_ticks_msec() + 60000
	while main.app.clock_ms() < ms and Time.get_ticks_msec() < deadline:
		await process_frame


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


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
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # menu: songs
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)  # player setup: continue
	var deadline := Time.get_ticks_msec() + 60000
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # third song
	await _button(JOY_BUTTON_A)
	out.sung = await _wait_for("play")
	await _wait_clock(2500)
	await _shot("1_singing")
	await _button(JOY_BUTTON_START)
	out.overlay = main.app.paused() and main.pause_menu.visible
	out.by_start = Array(main.app.items())
	await _shot("2_paused")
	await _button(JOY_BUTTON_B)
	out.resumed_by_cancel = main.app.playing() and not main.pause_menu.visible
	await _button(JOY_BUTTON_B)  # cancel pauses too
	await _button(JOY_BUTTON_A)  # focus: resume
	out.resumed_by_confirm = main.app.playing()
	await _button(JOY_BUTTON_START)
	await _button(JOY_BUTTON_DPAD_DOWN)
	await _shot("3_restart_focused")
	var before: int = main.app.clock_ms()
	await _button(JOY_BUTTON_A)
	out.restarted = main.app.playing() and main.app.clock_ms() < before
	await _wait_clock(1200)
	await _shot("4_restarted")
	await _button(JOY_BUTTON_START)
	await _button(JOY_BUTTON_DPAD_UP)
	await _shot("5_abort_focused")
	await _button(JOY_BUTTON_A)
	out.aborted = main.app.screen()
	out.focus_after = _songs().focus
	await _shot("6_back_on_list")
	print("PAUSE " + JSON.stringify(out))
	main.app.shutdown()
	quit()
