# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Observer for kpi08.py: runs the real main scene and never feeds input. It writes the window
# state to <dir>/window.json and saves a screenshot when <dir>/shot.req names one.
# Run: godot --path product/godot --script <this> -- <app flags> --usn-kpi08=<dir>
extends SceneTree

var dir := ""
var window := ""


func _init() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-kpi08="):
			dir = a.substr(12)
	_start.call_deferred()


func _start() -> void:
	root.add_child(load("res://main.tscn").instantiate())
	process_frame.connect(_observe)


func _observe() -> void:
	var size := DisplayServer.window_get_size()
	var screen := DisplayServer.screen_get_size()
	var now := JSON.stringify({"size": [size.x, size.y], "screen": [screen.x, screen.y], "pads": Array(Input.get_connected_joypads()).map(Input.get_joy_name)})
	if now != window:
		window = now
		FileAccess.open(dir.path_join("window.json"), FileAccess.WRITE).store_string(now)
	var request := dir.path_join("shot.req")
	if FileAccess.file_exists(request):
		var name := FileAccess.get_file_as_string(request)
		DirAccess.remove_absolute(request)
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(dir.path_join(name + ".png"))
