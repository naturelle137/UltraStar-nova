# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Probe for test_covers.py: draws the synthetic cover images the generated songs name (#COVER
# starting with "art"; "wrong.jpg" gets PNG content), runs the real main scene on the library and
# prints one "COVERS {json}" line. Default: what the list shows with each song focused.
# --usn-scroll-probe: scrolls the whole library and reports frame times and the cache size.
# With --usn-shots=DIR (a window is needed) it also saves screenshots.
# Run: godot --headless --path product/godot --script <this> -- --usn-folder-probe=DIR <app flags>
extends SceneTree

var main: Node
var shots := ""
var out := {}


func _init() -> void:
	_run.call_deferred()


func _frames(n: int) -> void:
	for i in n:
		await process_frame


# A synthetic cover: two-colour sky, a disc and stripes, different for every index.
func _art(index: int, side: int) -> Image:
	var image := Image.create(side, side, false, Image.FORMAT_RGB8)
	var hue := fmod(index * 0.37, 1.0)
	for y in range(0, side, 4):
		image.fill_rect(Rect2i(0, y, side, 4), Color.from_hsv(hue, 0.7, 0.25 + 0.6 * y / side))
	var c := Vector2(side * 0.5, side * 0.42)
	var rad := int(side * 0.24)
	for y in range(-rad, rad):
		var w := int(sqrt(rad * rad - y * y))
		image.fill_rect(Rect2i(int(c.x) - w, int(c.y) + y, 2 * w, 1), Color.from_hsv(fmod(hue + 0.5, 1.0), 0.6, 1.0))
	for k in 1 + index % 4:
		image.fill_rect(Rect2i(side / 10, int(side * (0.72 + 0.07 * k)), side * 8 / 10, side / 30), Color.WHITE)
	return image


func _make_covers(folder: String) -> void:
	var made := {}  # extension -> bytes, reused so that large libraries are written quickly
	var names := Array(DirAccess.get_directories_at(folder))
	names.sort()
	var reuse := names.size() > 50
	for i in names.size():
		var dir: String = folder.path_join(names[i])
		for line in FileAccess.get_file_as_string(dir.path_join("song.txt")).split("\n"):
			if not line.begins_with("#COVER:art"):
				continue
			var file := line.substr(7).strip_edges()
			var path := dir.path_join(file)
			var png := file.ends_with(".png") or file.ends_with("wrong.jpg")
			if reuse and made.has(png):
				FileAccess.open(path, FileAccess.WRITE).store_buffer(made[png])
				continue
			var image := _art(i, 640)
			if png:
				made[png] = image.save_png_to_buffer()
			else:
				made[png] = image.save_jpg_to_buffer()
			FileAccess.open(path, FileAccess.WRITE).store_buffer(made[png])


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


func _paths(rows: Array) -> Array:
	return rows.filter(func(r): return r["cover"] != null).map(func(r): return r["cover"])


# Frames until every cover on screen was tried.
func _settle() -> void:
	var deadline := Time.get_ticks_msec() + 30000
	await _frames(2)
	while not _paths(_songs()["rows"]).all(main.song_list.cover_cache.settled) and Time.get_ticks_msec() < deadline:
		await process_frame
	assert(_paths(_songs()["rows"]).all(main.song_list.cover_cache.settled), "covers not settled within 30 s")
	await _frames(2)


func _view() -> Dictionary:
	var view: Node = main.song_list
	var list: FocusList = view.rows_box
	var rows := _songs()["rows"] as Array
	var at := 0
	for i in rows.size():
		if rows[i]["focus"]:
			at = i
	var first := at - list.focus  # beside the on-screen keyboard only a window of the page shows
	var shown := {}
	var focused := ""
	var fits := true
	for i in list.entries.size():
		shown[rows[first + i]["path"]] = list.covers[i] != null
		fits = fits and list.fits(i)
		if i == list.focus:
			focused = rows[first + i]["path"]
	var column: Control = view.get_parent()
	var need := column.get_combined_minimum_size()
	var screen := root.get_visible_rect().size
	return {"rows": shown, "focused": focused,
		"large": view.preview.visible and view.preview.texture != null, "preview": view.preview.visible,
		"large_side": view.preview.size.y, "row_side": list.row_height - 4.0,
		"fits": fits and need.x <= screen.x and need.y <= screen.y}


func _shot(name: String) -> void:
	if shots.is_empty():
		return
	await _frames(3)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(shots.path_join(name + ".png"))


# One command per frame; the time each frame took in ms.
func _scroll(command: String, times: int, ms: Array) -> void:
	for i in times:
		var t := Time.get_ticks_usec()
		main.app.input(command, "down")
		await process_frame
		ms.append((Time.get_ticks_usec() - t) / 1000.0)
		out.kept = maxi(out.kept, main.song_list.cover_cache.size())


func _stats(ms: Array) -> Dictionary:
	ms.sort()
	return {"frames": ms.size(), "median": ms[ms.size() / 2], "p95": ms[ms.size() * 95 / 100], "max": ms[-1]}


func _run() -> void:
	var folder := ""
	var locale := ""
	var scroll := false
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-folder-probe="):
			folder = a.substr(19)
		elif a.begins_with("--usn-locale-probe="):
			locale = a.substr(19)
		elif a == "--usn-scroll-probe":
			scroll = true
	_make_covers(folder)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	if not locale.is_empty():
		TranslationServer.set_locale(locale)
	main.app.choose_folder(folder)
	main.app.input("navigate", "down")
	main.app.input("navigate", "down")  # menu: songs
	main.app.input("select", "")
	main.app.input("select", "")  # player setup: continue
	var deadline := Time.get_ticks_msec() + 60000
	while _songs()["status"] == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	var total := int(_songs()["total"])
	await _settle()
	if scroll:
		out = {"total": total, "kept": 0}
		var ms := []
		await _scroll("navigate", 200, ms)
		await _scroll("page", total / 10, ms)
		out.frame_ms = _stats(ms)
		await _settle()
		out.end = _view()
		out.focus = _songs()["focus"]
	else:
		out.views = []
		for i in total:
			await _settle()
			out.views.append(_view())
			await _shot("%02d_focus" % i)
			if i < total - 1:
				main.app.input("navigate", "down")
		main.app.input("keyboard", "")  # the tightest layout: search field, keyboard and large cover
		await _settle()
		out.keyboard = _view()
		out.keyboard.open = main.app.keyboard_open()
		await _shot("keyboard")
		main.app.input("keyboard", "")
		await _settle()
		main.app.input("select", "")  # the last song has a broken cover and is still playable
		await _frames(3)
		deadline = Time.get_ticks_msec() + 30000
		while main.app.screen() != "play" and Time.get_ticks_msec() < deadline:
			await process_frame
		out.screen = main.app.screen()
	print("COVERS " + JSON.stringify(out))
	main.app.shutdown()
	main.queue_free()
	await _frames(2)
	quit()
