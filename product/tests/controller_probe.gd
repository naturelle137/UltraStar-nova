# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Controller-only probe for test_controller.py: runs the real main scene and feeds it the events
# of a controller that is not the first one (device 3): choose the song folder in the settings,
# sing, lose the controller, resume with another one. Prints one "CONTROLLER {json}" line.
# Run: godot --headless --path product/godot --script <this> -- <app flags>
extends SceneTree

const DEVICE := 3  # whatever the system listed first holds device 0

var main: Node
var out := {}


func _init() -> void:
	_run.call_deferred()


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _button(index: JoyButton, times := 1, device := DEVICE) -> void:
	for i in times:
		for down in [true, false]:
			var e := InputEventJoypadButton.new()
			e.device = device
			e.button_index = index
			e.pressed = down
			Input.parse_input_event(e)
			await _frames(2)


func _until(done: Callable) -> bool:
	var deadline := Time.get_ticks_msec() + 30000
	while not done.call() and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(2)
	return done.call()


func _run() -> void:
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	await _button(JOY_BUTTON_DPAD_DOWN)  # menu: settings
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_DPAD_DOWN)  # topic: songs
	await _button(JOY_BUTTON_A)  # its rows, the folder first
	await _button(JOY_BUTTON_A)
	var picker: Control = main.folder_picker
	out.opened = [picker.visible, picker.shown_path(), main.column.visible]
	await _button(JOY_BUTTON_B)
	out.cancelled = [picker.visible, main.app.screen(), main.app.folder()]
	await _button(JOY_BUTTON_A)
	for i in 2:  # use, up, then the one subfolder: Music, Karaoke
		await _button(JOY_BUTTON_DPAD_DOWN, 2)
		await _button(JOY_BUTTON_A)
	out.inside = picker.shown_path()
	await _button(JOY_BUTTON_DPAD_DOWN)  # up one level, the focus stays on the folder left
	await _button(JOY_BUTTON_A)
	out.up = [picker.shown_path(), picker.focus]
	await _button(JOY_BUTTON_A)  # into it again
	await _button(JOY_BUTTON_A)  # use this folder
	out.chosen = [picker.visible, main.app.folder()]
	out.asked = main.lyrics_question.visible  # the folder choice asks about the online lyrics (#823)
	await _button(JOY_BUTTON_B)  # decide later
	out.asked_closed = not main.lyrics_question.visible
	await _button(JOY_BUTTON_B)  # the topics
	await _button(JOY_BUTTON_B)  # menu
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # songs
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)  # player setup: continue
	await _until(func(): return JSON.parse_string(main.app.songs_json()).status == "ready")
	await _button(JOY_BUTTON_X)
	out.keyboard = main.app.keyboard_open()
	await _button(JOY_BUTTON_B)
	await _button(JOY_BUTTON_A)  # sing
	await _until(func(): return main.app.playing())
	await _button(JOY_BUTTON_START)
	out.start_pauses = main.app.paused()
	await _button(JOY_BUTTON_START)
	Input.joy_connection_changed.emit(DEVICE, false)
	await _frames(3)
	out.disconnect_pauses = main.app.paused()
	await _button(JOY_BUTTON_A, 1, DEVICE + 1)
	out.resumed = main.app.playing()
	print("CONTROLLER " + JSON.stringify(out))
	main.app.shutdown()
	quit()
