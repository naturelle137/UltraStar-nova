# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Screenshot probe for correction_shots.py (WP-M4-08): the real song list with one prepared song:
# the export offer on the focused row, the right trigger (controller only), the result line, and
# the song as the corrected classic entry after the scan. Prints one "CORRECTION {json}" line.
# Needs a window and --usn-shots=DIR.
# Run: godot --path product/godot --script <this> -- <app flags>
extends "pad_probe.gd"


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


func _trigger(value: float) -> void:
	var e := InputEventJoypadMotion.new()
	e.axis = JOY_AXIS_TRIGGER_RIGHT
	e.axis_value = value
	await _feed(e)


func _notice() -> Label:
	return main.song_list.notice_label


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
	var deadline := Time.get_ticks_msec() + 30000
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(5)
	out.before = _songs().rows.map(func(r): return {"path": r.path, "exportable": r.exportable})
	out.offer = _notice().text
	out.offer_visible = _notice().visible
	await _shot("1-export-offer")
	await _trigger(1.0)
	await _trigger(0.0)
	out.export = _songs().export
	out.result = _notice().text
	out.result_fits = _notice().get_line_count() <= 2 and _notice().size.x <= main.song_list.size.x
	await _shot("2-export-result")
	# the next scan lists the folder as the classic song; the auto entry is gone
	deadline = Time.get_ticks_msec() + 30000
	while _songs().rows.any(func(r): return r.audio_only) and Time.get_ticks_msec() < deadline:
		await _button(JOY_BUTTON_BACK)
		await _frames(20)
	await _frames(5)
	out.after = _songs().rows.map(func(r): return {"path": r.path, "audio_only": r.audio_only, "manual": r.manual_intervention, "contour": r.contour})
	out.chip = main.song_list.rows_box.chips[0][0][0] if not main.song_list.rows_box.chips[0].is_empty() else ""
	await _shot("3-corrected-song")
	print("CORRECTION " + JSON.stringify(out))
	main.app.shutdown()
	quit()
