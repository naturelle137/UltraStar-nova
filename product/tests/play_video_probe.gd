# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Host probe of the play screen's video (#821), driven by play_video_shots.py: runs the real main
# scene on a library, starts its first song, waits until the video shows at the wanted song time
# and saves the rendered frame of the window as PNG. Prints one "PLAY_VIDEO_SHOT {json}" line.
# Run: godot --path product/godot --script <this> -- --usn-audio=null --usn-skip-start
#   --usn-config-dir=<dir> --usn-probe-folder=<library> --usn-shot=<file.png> [--usn-shot-ms=6000]
#   (a rendering display is needed: gamescope --backend headless, nested size equal to --resolution)
extends SceneTree


func _init() -> void:
	call_deferred("_run")


func _arg(name: String, fallback: String) -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with(name + "="):
			return a.substr(name.length() + 1)
	return fallback


func _run() -> void:
	var folder := _arg("--usn-probe-folder", "")
	var shot := _arg("--usn-shot", "")
	var at_ms := _arg("--usn-shot-ms", "6000").to_int()
	var main = load("res://main.tscn").instantiate()
	root.add_child(main)
	for i in 30:
		await process_frame
	main.app.choose_folder(folder)
	for step in [["navigate", "down"], ["navigate", "down"], ["select", ""], ["select", ""]]:
		main.app.input(step[0], step[1])
		await process_frame
	var t0 := Time.get_ticks_msec()
	var ready := false
	while not ready and Time.get_ticks_msec() - t0 < 60000:
		var sj = JSON.parse_string(main.app.songs_json())
		ready = sj.get("status") != "scanning" and not sj.get("rescanning", false) and not sj.get("rows", []).is_empty()
		await process_frame
	main.app.input("select", "")
	t0 = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < 90000 and not (main.app.screen() == "play" and main.app.clock_ms() >= at_ms and main.app.play_video_alpha() >= 1.0):
		await process_frame
	for i in 5:
		await process_frame
	var v = JSON.parse_string(main.app.play_video_json())
	var size := DisplayServer.window_get_size()
	root.get_texture().get_image().save_png(shot)
	print("PLAY_VIDEO_SHOT " + JSON.stringify({"shot": shot, "window": [size.x, size.y], "clock_ms": main.app.clock_ms(), "video": v}))
	main.app.shutdown()
	quit()
