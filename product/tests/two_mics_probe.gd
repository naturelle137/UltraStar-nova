# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Screenshot probe of two_mics_shots.py (#903): the real main scene on an injected device list,
# driven by joypad events. Settings > Audio with both singers' level bars, the listening prompt, the
# delay row of the second device, and a song paused because the second microphone was unplugged.
# Prints one "SHOTS {json}" line with what was checked.
extends SceneTree

var main: Node
var shots := ""
var list := ""
var out := {}


func _init() -> void:
	_run.call_deferred()


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _button(index: JoyButton, times := 1) -> void:
	for i in times:
		for down in [true, false]:
			var e := InputEventJoypadButton.new()
			e.button_index = index
			e.pressed = down
			Input.parse_input_event(e)
			await _frames(2)


func _wait(what: Callable, name: String) -> void:
	var deadline := Time.get_ticks_msec() + 20000
	while Time.get_ticks_msec() < deadline and not what.call():
		await process_frame
	if not what.call():
		push_error("timeout: " + name)


func _mics() -> Array:
	return JSON.parse_string(main.app.mics_json())


func _shot(name: String) -> void:
	await _frames(6)
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	image.save_png(shots.path_join("%s_%dx%d.png" % [name, image.get_width(), image.get_height()]))


# Every row label fits beside its value, and the bars lie inside their rows.
func _fits() -> bool:
	var view: Control = main.settings_view
	for i in view.rows.size():
		var bar: Rect2 = view.bar_rect(i)
		if not view.row_metrics(i).label_fits or (bar.size.x > 0.0 and not view.row_rect(i).encloses(bar)):
			return false
	return view.position.y + view.panel_rect().end.y <= view.get_viewport_rect().size.y


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-list="):
			list = a.substr(11)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	await _button(JOY_BUTTON_DPAD_DOWN)  # menu: settings
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # topic Audio
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_DPAD_DOWN)  # singer 2: none -> the other microphone
	await _button(JOY_BUTTON_A)
	await _wait(func(): return _mics().size() == 2 and _mics()[0].level > 0.3, "level bar")
	out.mics = _mics().map(func(m): return [m.name, m.device, m.level > 0.0])
	await _shot("1_settings_two_microphones")
	out.fits = _fits()
	await _button(JOY_BUTTON_DPAD_DOWN)  # sing into your microphone
	await _button(JOY_BUTTON_A)
	out.asked = main.settings_view.panel_title
	await _shot("2_settings_listening")
	out.fits = out.fits and _fits()
	await _button(JOY_BUTTON_B)  # stop listening
	await _button(JOY_BUTTON_DPAD_DOWN, 3)  # the second delay row
	out.delay_row = main.settings_view.rows[main.app.focus()].label
	await _button(JOY_BUTTON_A)
	await _shot("3_calibration_second")
	await _button(JOY_BUTTON_B)
	await _button(JOY_BUTTON_B, 2)  # out of the column, to the menu
	await _button(JOY_BUTTON_A)
	await _wait(func(): return main.app.screen() == "play", "play")
	main.app.input("start", "")
	await _wait(func(): return main.app.playing(), "playing")
	await _frames(90)
	await _shot("4_play_two_microphones")
	var all: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(list))
	var kept: Array = all.inputs.filter(func(d): return d.id == "builtin")
	all.inputs = kept
	var file := FileAccess.open(list, FileAccess.WRITE)
	file.store_string(JSON.stringify(all))
	file.close()  # else the game may read a half-written list
	await _wait(func(): return main.app.paused(), "paused")
	out.notice = main.notice_label.text if main.notice_label.visible else ""
	await _shot("5_paused_microphone_missing")
	print("SHOTS " + JSON.stringify(out))
	main.app.shutdown()
	quit()
