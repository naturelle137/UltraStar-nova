# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Screenshot tour for tour.py: draws the demo covers, runs the real main scene in a window and
# walks start, menu, settings, song list (with search keyboard), play, pause and result, saving
# one PNG per screen. Needs a window (not --headless).
extends SceneTree

var main: Node
var out := ""


func _init() -> void:
	_run.call_deferred()


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _wait(seconds: float) -> void:
	var until := Time.get_ticks_msec() + int(seconds * 1000.0)
	while Time.get_ticks_msec() < until:
		await process_frame


func _shot(name: String) -> void:
	await _frames(4)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(out.path_join(name + ".png"))
	print("TOUR shot ", name)


func _press(cmd: String, dir := "") -> void:
	main.app.input(cmd, dir)
	await _frames(2)


# Moves the focus of the current list to the entry `id`.
func _focus(id: String) -> void:
	var items: PackedStringArray = main.app.items()
	var want := items.find(id)
	print("TOUR focus ", main.app.screen(), " ", items, " ", main.app.focus(), " -> ", want)
	for i in 12:
		if main.app.focus() == want:
			return
		await _press("navigate", "down" if main.app.focus() < want else "up")


# Demo cover art: a gradient sky, a sun or planet and stripes, different per song.
func _art(index: int, side: int) -> Image:
	var image := Image.create(side, side, false, Image.FORMAT_RGB8)
	var hues := [0.50, 0.78, 0.92, 0.12, 0.58, 0.02, 0.70, 0.45, 0.85, 0.08, 0.15, 0.62]
	var hue: float = hues[index % hues.size()]
	for y in side:
		var t := float(y) / side
		image.fill_rect(Rect2i(0, y, side, 1), Color.from_hsv(hue, 0.75, 0.18 + 0.35 * t))
	var c := Vector2(side * (0.35 + 0.3 * fmod(index * 0.41, 1.0)), side * 0.42)
	var rad := side * (0.18 + 0.08 * (index % 3))
	var sun := Color.from_hsv(fmod(hue + 0.45, 1.0), 0.55, 1.0)
	for y in range(int(c.y - rad), int(c.y + rad)):
		var w := sqrt(maxf(rad * rad - (y - c.y) * (y - c.y), 0.0))
		image.fill_rect(Rect2i(int(c.x - w), y, int(2.0 * w), 1), sun)
	var hill := Color.from_hsv(fmod(hue + 0.9, 1.0), 0.65, 0.95)
	for x in side:
		var top := int(side * (0.68 + 0.06 * sin(x * 0.012 + index)))
		image.fill_rect(Rect2i(x, top, 1, side - top), hill)
	return image


func _make_covers(folder: String) -> void:
	var names := Array(DirAccess.get_directories_at(folder))
	names.sort()
	for i in names.size():
		_art(i, 512).save_png(folder.path_join(names[i]).path_join("art%d.png" % i))


func _run() -> void:
	var folder := ""
	var only_start := false
	for a in OS.get_cmdline_user_args():
		if a == "--usn-tour-only-start":
			only_start = true
		if a.begins_with("--usn-tour-folder="):
			folder = a.substr(18)
		elif a.begins_with("--usn-tour-out="):
			out = a.substr(15)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(10)
	await _wait(1.5)
	if only_start:
		await _shot("01-start")
		main.app.shutdown()
		quit()
		return
	_make_covers(folder)
	main.app.choose_folder(folder)
	if main.app.screen() == "start":
		await _press("select")
	await _wait(0.6)
	await _shot("02-menu")
	await _focus("settings")
	await _press("select")
	await _wait(0.4)
	await _shot("03-settings")
	await _focus("back")
	await _press("select")
	await _focus("songs")
	await _press("select")
	await _press("select")  # player setup: continue
	var deadline := Time.get_ticks_msec() + 20000
	while JSON.parse_string(main.app.songs_json())["status"] != "ready" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _press("navigate", "down")
	await _wait(1.5)  # covers decode on worker threads
	await _shot("04-songs")
	await _press("keyboard")
	await _press("navigate", "right")
	await _press("navigate", "down")
	await _wait(0.3)
	await _shot("05-songs-keyboard")
	await _press("abort")
	await _press("navigate", "up")
	await _wait(0.5)
	await _press("select")
	deadline = Time.get_ticks_msec() + 20000
	while not main.app.playing() and Time.get_ticks_msec() < deadline:
		if main.app.screen() == "voice":
			await _press("select")
		await process_frame
	await _wait(9.0)
	await _shot("06-play")
	await _press("pause")
	await _wait(0.3)
	await _shot("07-pause")
	await _press("resume")
	deadline = Time.get_ticks_msec() + 90000
	while main.app.screen() == "play" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _wait(1.0)
	await _shot("08-result")
	print("TOUR done ", main.app.screen())
	main.app.shutdown()
	quit()
