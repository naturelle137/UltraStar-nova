# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Input probe for test_readiness.py: runs the real main scene on a generated library with broken
# songs and drives marker, refused choice, dismissal and a ready choice with joypad events only.
# Prints one "READY {json}" line with what the views show. With --usn-shots=DIR (a window is
# needed) it also saves screenshots; --usn-locale-probe=ID sets the language first.
# Run: godot --headless --path product/godot --script <this> -- --usn-folder-probe=DIR <app flags>
extends SceneTree

var main: Node
var shots := ""
var out := {"refused": []}


func _init() -> void:
	_run.call_deferred()


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _button(index: JoyButton) -> void:
	for down in [true, false]:
		var e := InputEventJoypadButton.new()
		e.button_index = index
		e.pressed = down
		Input.parse_input_event(e)
		await _frames(2)


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


# What the player sees: texts of the list view and the marked rows.
func _view() -> Dictionary:
	var view: Node = main.song_list
	var list: FocusList = view.rows_box
	var marked := []
	var fit := true
	for i in list.entries.size():
		if list.is_blocked(i):
			marked.append(list.entries[i] + list.suffixes[i])
		fit = fit and list.fits(i)
	var column: Control = view.get_parent()
	return {"screen": main.app.screen(), "marked": marked, "rows": list.entries.size(),
		"notice": view.notice_label.text if view.notice_label.visible else "",
		"chosen": view.chosen_label.text if view.chosen_label.visible else "",
		"fits": fit and column.get_combined_minimum_size().y <= root.get_visible_rect().size.y}


func _focused() -> Dictionary:
	for r in _songs()["rows"]:
		if r["focus"]:
			return r
	return {}


func _shot(name: String) -> void:
	if shots.is_empty():
		return
	await _frames(3)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(shots.path_join(name + ".png"))


func _run() -> void:
	var folder := ""
	var locale := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-folder-probe="):
			folder = a.substr(19)
		elif a.begins_with("--usn-locale-probe="):
			locale = a.substr(19)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	if not locale.is_empty():
		TranslationServer.set_locale(locale)
	main.app.choose_folder(folder)
	await _button(JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_DPAD_DOWN)  # menu: songs
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)  # player setup: continue
	var deadline := Time.get_ticks_msec() + 30000
	while _songs()["status"] == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(3)
	out.listed = _view()
	await _shot("1_marked_songs")
	var ready := -1
	var total := int(_songs()["total"])
	for i in total:
		if _focused()["valid"]:
			ready = i
		else:
			await _button(JOY_BUTTON_A)
			out.refused.append(_view())
			await _shot("2_refused_%d" % out.refused.size())
			await _button(JOY_BUTTON_B)  # dismisses the reason, stays on the list
			out.dismissed = _view()
		if i < total - 1:
			await _button(JOY_BUTTON_DPAD_DOWN)
	for _i in 256:
		if int(_songs()["focus"]) <= ready:
			break
		await _button(JOY_BUTTON_DPAD_UP)
	assert(int(_songs()["focus"]) <= ready, "focus did not reach row %d; on %d" % [ready, int(_songs()["focus"])])
	await _button(JOY_BUTTON_A)
	deadline = Time.get_ticks_msec() + 30000
	while main.app.screen() != "play" and Time.get_ticks_msec() < deadline:
		await process_frame
	main.app.input("abort", "")  # leave the chosen song: back on the list
	await _frames(3)
	# read here: on the way to the play screen the label shows only while the song loads
	out.picked = _view()
	await _shot("3_ready_chosen")
	# the tightest layout: a full page, the search field and the reason of a refused song
	main.app.input("type", "q")
	await _frames(3)
	for _i in 256:
		if not _focused()["valid"]:
			break
		await _button(JOY_BUTTON_DPAD_DOWN)
	assert(not _focused()["valid"], "focus never reached a row that is not a valid song")
	await _button(JOY_BUTTON_A)
	out.searched = _view()
	await _shot("4_refused_while_searching")
	print("READY " + JSON.stringify(out))
	main.app.shutdown()
	quit()
