# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Screenshot probe for rounds_shots.py (#832): the real main scene on a generated library walks one
# evening per round type (Staffel, Blind, Medley) with the same commands as the keys: the setup rows,
# the announced round, the play screen at the moments that matter (the microphone is passed, the
# hand-over is announced, a Blind line has faded out, the second excerpt of a Medley). Prints one
# "ROUNDS {json}" line. With --usn-shots=DIR (a rendering display is needed) it saves screenshots.
# Run: godot --path product/godot --script <this> -- --usn-lib=DIR --usn-mic=WAV --usn-locale=de|en
#   --usn-res=1280x800 --usn-config-dir=DIR
extends "pad_probe.gd"


func _input_cmd(name: String, dir := "", times := 1) -> void:
	for i in times:
		main.app.input(name, dir)
		await _frames(2)


# The window shows what was drawn a few frames ago: wait before the screenshot.
func _shot(name: String) -> void:
	if shots.is_empty():
		return
	await create_timer(0.6).timeout
	await super._shot(name)


func _to_row(row: String) -> void:
	for i in 14:
		if JSON.parse_string(main.app.players_json())["row"] == row:
			return
		await _input_cmd("navigate", "down")


func _frame() -> Dictionary:
	var f: String = main.app.frame_json()
	return JSON.parse_string(f) if not f.is_empty() else {}


# Wait until the song time reaches `t` (or `cond` holds on the frame); false when the song ended first.
func _until(cond: Callable) -> bool:
	var deadline := Time.get_ticks_msec() + 90000
	while Time.get_ticks_msec() < deadline and main.app.screen() == "play":
		var f := _frame()
		if not f.is_empty() and cond.call(f):
			return true
		await process_frame
	return false


func _evening(kind: String) -> void:
	await _input_cmd("players")
	await _to_row("type")
	for i in 4:  # the setup keeps the type of the evening before
		if JSON.parse_string(main.app.players_json())["party"]["type"] == kind:
			break
		await _input_cmd("navigate", "right")
	await _shot("%s-1-setup" % kind)
	out[kind] = {"setup": JSON.parse_string(main.app.players_json())}
	await _to_row("continue")
	await _input_cmd("select")
	await _wait_for("party")
	await _shot("%s-2-next" % kind)
	await _input_cmd("select")
	await _wait_for("play")
	await _frames(10)
	out[kind]["round"] = JSON.parse_string(main.app.round_json())


func _finish_round() -> void:
	main.app.input("abort", "")  # the round is left: it is announced again
	await _wait_for("party")
	main.app.input("abort", "")  # back to the setup
	await _frames(4)


func _run() -> void:
	var library := ""
	var locale := "en"
	var res := Vector2i(1280, 800)
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			library = a.substr(10)
		elif a.begins_with("--usn-locale="):
			locale = a.substr(13)
		elif a.begins_with("--usn-res="):
			var parts := a.substr(10).split("x")
			res = Vector2i(int(parts[0]), int(parts[1]))
	root.size = res
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	main._set_locale(locale)
	main.app.choose_folder(library)
	await _wait_for("menu")
	await _input_cmd("navigate", "down", 2)
	await _input_cmd("select")  # "Wer singt?"
	await _input_cmd("select")  # the song list: the library is scanned
	var deadline := Time.get_ticks_msec() + 60000
	while JSON.parse_string(main.app.songs_json()).status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	var evening: String = JSON.parse_string(main.app.collection_command(JSON.stringify({"cmd": "list-create", "kind": "evening", "name": "Friday"}))).result.id
	for song in ["A", "B", "C"]:
		main.app.collection_command(JSON.stringify({"cmd": "list-add", "list": evening, "song": song}))
	await _input_cmd("players")
	await _to_row("mode")
	await _input_cmd("navigate", "right", 2)  # Party
	await _to_row("player")
	await _input_cmd("navigate", "right", 3)  # the difficulty field of the first entrant
	await _input_cmd("select")
	out.difficulty = JSON.parse_string(main.app.players_json())

	# Staffel: the microphone has the first side, then the hand-over is announced
	await _evening("staffel")
	var plan: Dictionary = out.staffel.round
	var handover := float(plan.parts[1].start_s)
	await _until(func(f: Dictionary) -> bool: return float(f.time_s) >= 1.0)
	await _shot("staffel-3-first-part")
	await _until(func(f: Dictionary) -> bool: return float(f.time_s) >= handover - 1.5)
	await _shot("staffel-4-handover-cue")
	await _until(func(f: Dictionary) -> bool: return float(f.time_s) >= handover + 1.0)
	await _shot("staffel-5-second-part")
	await _finish_round()

	# Blind: the first line of a part is shown, the following ones fade out
	await _evening("blind")
	await _until(func(f: Dictionary) -> bool: return f.line != null and int(f.line.index) == 0 and float(f.line_progress) > 0.3)
	await _shot("blind-3-first-line")
	await _until(func(f: Dictionary) -> bool: return f.line != null and int(f.line.index) == 1 and float(f.line_progress) > 0.5)
	await _shot("blind-4-faded")
	await _finish_round()

	# Medley: four excerpts back to back
	await _evening("medley")
	var segments: Array = out.medley.round.segments
	await _until(func(f: Dictionary) -> bool: return float(f.time_s) >= 1.5)
	await _shot("medley-3-first-excerpt")
	await _until(func(f: Dictionary) -> bool: return float(f.time_s) >= float(segments[1][0]) + 2.0)
	await _shot("medley-4-second-excerpt")
	await _finish_round()
	print("ROUNDS " + JSON.stringify(out))
	main.app.shutdown()
	quit()
