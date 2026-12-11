# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Controller-only probe for test_devices.py: runs the real main scene on an injected device list
# and chooses microphone and output with joypad events only (menu -> settings -> back). Prints
# one "PAD {json}" line. With --usn-shots=DIR (a window is needed) it also saves screenshots in
# German and English (window size: --resolution), including the notice for an unplugged choice;
# with --usn-lib=DIR also the song list and a song with the notice.
# Run: godot --headless --path product/godot --script <this> -- --usn-list=FILE <app flags>
extends SceneTree

var main: Node
var shots := ""
var list := ""
var library := ""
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


func _devices() -> Dictionary:
	return JSON.parse_string(main.app.devices_json())


func _shot(name: String) -> void:
	if shots.is_empty():
		return
	for locale in ["de", "en"]:
		TranslationServer.set_locale(locale)
		await _frames(4)
		await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		image.save_png(shots.path_join("%s_%s_%dx%d.png" % [name, locale, image.get_width(), image.get_height()]))
	TranslationServer.set_locale(main.app.locale())


# Screens other than the settings with the notice on top (screenshots only).
func _shoot_notice_elsewhere() -> void:
	if shots.is_empty() or library.is_empty():
		return
	main.app.choose_folder(library)
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # menu: songs
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)  # player setup: continue
	var deadline := Time.get_ticks_msec() + 20000
	while JSON.parse_string(main.app.songs_json()).status != "ready" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _button(JOY_BUTTON_A)  # sing the focused song: the missing choices are noticed
	while main.app.screen() != "play" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(90)
	await _shot("3_play_notice")
	await _button(JOY_BUTTON_START)
	await _button(JOY_BUTTON_DPAD_UP)
	await _button(JOY_BUTTON_A)  # abort: back to the list
	await _shot("4_songs_notice")
	await _button(JOY_BUTTON_B)


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-list="):
			list = a.substr(11)
		elif a.begins_with("--usn-lib="):
			library = a.substr(10)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	await _button(JOY_BUTTON_DPAD_DOWN)  # menu: settings
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_DPAD_DOWN, 5)  # microphone (after locale, folder, write-files, online-lyrics, difficulty)
	await _button(JOY_BUTTON_A, 2)  # default -> first -> second
	await _button(JOY_BUTTON_DPAD_DOWN)  # output
	await _button(JOY_BUTTON_A, 2)
	out.chosen = [_devices().input.chosen, _devices().output.chosen]
	out.entries = Array(main.items_box.entries)
	out.fits = range(main.items_box.entries.size()).all(func(i): return main.items_box.fits(i))
	await _shot("1_settings_chosen")
	# unplug both chosen devices, leave the settings and come back
	var all: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(list))
	for key in all:
		all[key] = all[key].filter(func(d): return d.get("default", false))
	FileAccess.open(list, FileAccess.WRITE).store_string(JSON.stringify(all))
	await _button(JOY_BUTTON_B)
	await _shoot_notice_elsewhere()  # leaves the focus on the first menu item
	await _button(JOY_BUTTON_DPAD_DOWN)  # menu: settings
	await _button(JOY_BUTTON_A)
	out.notice = main.notice_label.text if main.notice_label.visible else ""
	out.missing_entries = Array(main.items_box.entries)
	await _shot("2_settings_unplugged")
	await _button(JOY_BUTTON_DPAD_DOWN, 5)  # microphone
	await _button(JOY_BUTTON_A)  # a missing choice steps back to the default
	await _button(JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_A)
	out.cleared = [_devices().input.chosen, _devices().output.chosen]
	out.notice_after = main.notice_label.visible
	await _button(JOY_BUTTON_B)
	out.left = main.app.screen()
	print("PAD " + JSON.stringify(out))
	main.app.shutdown()
	quit()
