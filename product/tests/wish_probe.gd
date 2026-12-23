# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Screenshot probe for wish_shots.py (#833): the real main scene with song wishes on (the setting is in
# the configuration directory). Writes the address to --usn-handshake=FILE once the helper serves,
# waits for the guest's wish (made by the script over HTTP), then saves the TV: song list with the
# address and its QR code, the toast, and the evening panel with the wished song. Needs a window and --usn-shots=DIR
# --usn-lib=DIR. Prints "WISH {json}".
extends "evening_probe.gd"


func _wishes() -> Dictionary:
	return JSON.parse_string(main.app.wishes_json())


func _run() -> void:
	var library := ""
	var handshake := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			library = a.substr(10)
		elif a.begins_with("--usn-handshake="):
			handshake = a.substr(16)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	main.app.choose_folder(library)
	main.app.answer_lyrics_question(-1)
	await _button(JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)
	var deadline := Time.get_ticks_msec() + 30000
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	deadline = Time.get_ticks_msec() + 15000
	while _wishes().status != "ready" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(10)
	out.status = _wishes().status
	out.address = main.wish_address.text if main.wish_address.visible else ""
	out.qr = main.wish_qr.visible and main.wish_qr.modules() > 0 and main.wish_qr.size.x >= 200.0
	out.qr_rect = [main.wish_qr.global_position.x, main.wish_qr.global_position.y, main.wish_qr.size.x, main.wish_qr.size.y]
	out.qr_inside = Rect2(Vector2.ZERO, main.content.size).encloses(main.wish_qr.get_global_rect())
	await _shot("tv-1-song-list-address")
	var f := FileAccess.open(handshake, FileAccess.WRITE)
	f.store_string(_wishes().url)
	f.close()
	deadline = Time.get_ticks_msec() + 60000
	while _wishes().count < 1 and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(6)
	out.toast = main.wish_toast.text if main.wish_toast.visible else ""
	await _shot("tv-2-toast")
	await _open_evening()
	out.qr_in_panel = main.wish_qr.visible
	out.queue = _queue().map(func(m): return m["id"])
	await _shot("tv-3-evening-list")
	print("WISH " + JSON.stringify(out))
	main.app.shutdown()
	quit()
