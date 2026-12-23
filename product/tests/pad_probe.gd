# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Controller-only probe for test_highscores.py: runs the real main scene and feeds it joypad
# events only (menu -> play -> sing -> name entry -> menu). Prints one "PAD {json}" line.
# With --usn-shots=DIR (a window is needed) it also saves screenshots of the flow.
# Run: godot --headless --path product/godot --script <this> -- <app flags>
extends SceneTree

var main: Node
var shots := ""
var out := {}


func _init() -> void:
	_run.call_deferred()


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _feed(event: InputEvent) -> void:
	Input.parse_input_event(event)
	await _frames(2)


func _button(index: JoyButton, times := 1) -> void:
	for i in times:
		for down in [true, false]:
			var e := InputEventJoypadButton.new()
			e.button_index = index
			e.pressed = down
			await _feed(e)


# Confirm the focused song that is not prepared and take "prepare" in the choice (the default sings at once).
func _prepare_focused() -> void:
	await _button(JOY_BUTTON_A)  # the choice opens
	await _button(JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_A)


func _stick(value: float) -> void:
	var e := InputEventJoypadMotion.new()
	e.axis = JOY_AXIS_LEFT_X
	e.axis_value = value
	await _feed(e)


func _entry() -> Dictionary:
	return JSON.parse_string(main.app.highscores_json())


func _shot(name: String) -> void:
	if shots.is_empty():
		return
	await _frames(3)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(shots.path_join(name + ".png"))


func _wait_for(screen: String) -> bool:
	var deadline := Time.get_ticks_msec() + 60000
	while main.app.screen() != screen and Time.get_ticks_msec() < deadline:
		await process_frame
	if main.app.screen() != screen:
		return false
	await _frames(2)
	return true


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	await _button(JOY_BUTTON_A)  # menu: play
	await _button(JOY_BUTTON_A)  # start the song
	out.sung = await _wait_for("result")
	out.opened = _entry()
	await _shot("1_name_entry")
	await _button(JOY_BUTTON_A)  # "A"
	await _stick(0.8)  # one step although the stick keeps reporting
	await _stick(0.9)
	await _stick(1.0)
	await _stick(0.0)
	out.after_stick = _entry().entry.choice
	await _button(JOY_BUTTON_A)  # "B"
	await _button(JOY_BUTTON_DPAD_RIGHT)  # "C"
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_DPAD_LEFT, 3)  # "done" lies before "A"
	out.before_done = _entry().entry
	await _shot("2_name_typed")
	await _button(JOY_BUTTON_A)
	out.stored = _entry()
	await _shot("3_new_entry_highlighted")
	await _button(JOY_BUTTON_B)
	out.left = main.app.screen()
	print("PAD " + JSON.stringify(out))
	main.app.shutdown()
	quit()
