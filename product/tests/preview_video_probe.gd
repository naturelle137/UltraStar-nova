# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Host probe of the song selection preview video (#614), driven by measure_preview_video.py: runs
# the real main scene on a library, focuses every row in turn, waits until its preview video is
# fully faded in (or settled without one) and records the frame times of the next seconds.
# Prints "PREVIEW_VIDEO_PID <pid>", "PREVIEW_VIDEO_WARMUP <ms> ok|throttled", "PREVIEW_VIDEO_PHASE <row> begin|end" around each measured
# span and one "PREVIEW_VIDEO_PROBE {json}" line at the end.
# Run: godot --path product/godot --script <this> -- --usn-audio=null --usn-skip-start
#   --usn-config-dir=<dir> --usn-probe-folder=<library> [--usn-probe-seconds=10]
#   [--usn-probe-size=1920x1080] [--usn-shots=DIR] (a rendering display is needed for shots, e.g.
#   gamescope --backend headless with the same nested size: -w/-h)
extends SceneTree


func _init() -> void:
	call_deferred("_run")


func _arg(name: String, fallback: String) -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with(name + "="):
			return a.substr(name.length() + 1)
	return fallback


func _video(main) -> Dictionary:
	var v = JSON.parse_string(main.app.preview_video_json())
	return v if v is Dictionary else {}


# The focused row's video has faded in, or it settled without one (no video, failed, ended).
func _settled(main, path: String) -> bool:
	var cur = _video(main).get("current")
	if not (cur is Dictionary) or cur.get("song") != path:
		return false
	return cur.get("alpha", 0.0) >= 1.0 or cur.get("state") in ["none", "failed", "ended"]


func _run() -> void:
	var folder := _arg("--usn-probe-folder", "")
	var seconds := _arg("--usn-probe-seconds", "10").to_float()
	var shots := _arg("--usn-shots", "")
	var wh := _arg("--usn-probe-size", "1920x1080").split("x")
	var size := Vector2i(wh[0].to_int(), wh[1].to_int())
	print("PREVIEW_VIDEO_PID %d" % OS.get_process_id())
	var main = load("res://main.tscn").instantiate()
	root.add_child(main)
	# warm-up: the window has the size of the nested gamescope display (-w/-h; otherwise it
	# presents about once per second); measure once 30 frames in a row took less than 50 ms
	root.size = size
	var t_warm := Time.get_ticks_msec()
	var fast := 0
	var prev := Time.get_ticks_usec()
	while fast < 30 and Time.get_ticks_msec() - t_warm < 20000:
		await process_frame
		var now := Time.get_ticks_usec()
		fast = fast + 1 if now - prev < 50000 else 0
		prev = now
	# "throttled": the display never presented at full rate; the frame times are then invalid
	print("PREVIEW_VIDEO_WARMUP %d %s" % [Time.get_ticks_msec() - t_warm, "ok" if fast >= 30 else "throttled"])
	main.app.choose_folder(folder)
	for step in [["navigate", "down"], ["navigate", "down"], ["select", ""], ["select", ""]]:
		main.app.input(step[0], step[1])
		await process_frame
	var rows := []
	while true:
		var sj = JSON.parse_string(main.app.songs_json())
		if sj.get("status") != "scanning" and not sj.get("rescanning", false) and not sj.get("rows", []).is_empty():
			rows = sj["rows"]
			break
		await process_frame
	var out := []
	for i in rows.size():
		var path := ""
		for r in JSON.parse_string(main.app.songs_json())["rows"]:
			if r.get("focus", false):
				path = r["path"]
		var t0 := Time.get_ticks_msec()
		while not _settled(main, path) and Time.get_ticks_msec() - t0 < 10000:
			await process_frame
		var waited := Time.get_ticks_msec() - t0
		print("PREVIEW_VIDEO_PHASE %d begin" % i)
		var deltas := PackedFloat64Array()
		var last := Time.get_ticks_usec()
		var end := last + int(seconds * 1e6)
		while Time.get_ticks_usec() < end:
			await process_frame
			var now := Time.get_ticks_usec()
			deltas.append((now - last) / 1000.0)
			last = now
		print("PREVIEW_VIDEO_PHASE %d end" % i)
		var v := _video(main)
		deltas.sort()
		var n := deltas.size()
		out.append({"row": i, "settle_ms": waited, "video": v.get("current"), "decoders": v.get("decoders", 0),
			"frames": n, "frame_ms": {"p50": deltas[n / 2], "p95": deltas[int(n * 0.95)], "p99": deltas[int(n * 0.99)], "max": deltas[n - 1]},
			"fps": n / seconds})
		if not shots.is_empty() and v.get("current") is Dictionary and v["current"].get("alpha", 0.0) >= 1.0:
			root.get_texture().get_image().save_png("%s/row%d-%dx%d.png" % [shots, i, size.x, size.y])
		main.app.input("navigate", "down")
		await process_frame
	main.app.shutdown()
	print("PREVIEW_VIDEO_PROBE " + JSON.stringify(out))
	quit()
