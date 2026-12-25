# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Screenshot probe for party_shots.py (#830): the real main scene on a generated library walks the
# Party flow with the same commands as the keys (app.input): setup with four entrants, the announced
# Duell, the table after round 1, the podium after three rounds, then a new evening from the menu while
# the library is loading. Prints one "PARTY {json}" line.
# With --usn-shots=DIR (a rendering display is needed, e.g. gamescope --backend headless) it saves
# the screenshots. Run: godot --path product/godot --script <this> -- --usn-lib=DIR --usn-mic=WAV
#   --usn-mic2=WAV --usn-locale=de|en --usn-res=1280x800 --usn-config-dir=DIR
extends "pad_probe.gd"


func _input_cmd(name: String, dir := "", times := 1) -> void:
	for i in times:
		main.app.input(name, dir)
		await _frames(2)


func _party() -> Dictionary:
	return JSON.parse_string(main.app.party_json())


# The window shows what was drawn a few frames ago: wait before the screenshot.
func _shot(name: String) -> void:
	if shots.is_empty():
		return
	await create_timer(1.0).timeout
	await super._shot(name)


func _to_row(row: String) -> void:
	for i in 12:
		if JSON.parse_string(main.app.players_json())["row"] == row:
			return
		await _input_cmd("navigate", "down")


# The menu keeps its focus: move until the entry is the focused one.
func _to_item(id: String) -> void:
	for i in 6:
		if main.app.focus() < main.app.items().size() and main.app.items()[main.app.focus()] == id:
			return
		await _input_cmd("navigate", "down")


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
	await _input_cmd("players")  # back to "Wer singt?"
	await _to_row("mode")
	await _input_cmd("navigate", "right", 2)  # Party
	await _to_row("count")
	await _input_cmd("navigate", "right", 2)  # four entrants
	await _to_row("kind")
	await _shot("party-1-setup")
	out.setup = JSON.parse_string(main.app.players_json())
	await _to_row("continue")
	await _input_cmd("select")
	await _wait_for("party")
	await _shot("party-2-next")
	out.next = _party()
	for round in 3:
		await _input_cmd("select")  # sing the Duell
		await _wait_for("play")
		await _wait_for("party")
		await _frames(6)
		if round == 0:
			out.standings = _party()
			await _shot("party-3-standings")
		await _input_cmd("select")
	out.podium = _party()
	await _shot("party-4-podium")
	# #892: the menu drops the library; a new evening loads it again when the round is asked for
	await _input_cmd("select")  # done: the menu
	await _to_item("songs")
	await _input_cmd("select")  # "Wer singt?"
	await _input_cmd("abort")  # leaving for the menu forgets the song list
	await _to_item("songs")
	await _input_cmd("select")
	await _to_row("continue")
	await _input_cmd("select")
	await _wait_for("party")
	await _input_cmd("select")  # sing the Duell
	out.loading = _party()
	await _shot("party-5-loading")
	await _wait_for("play")
	out.cold_screen = main.app.screen()
	print("PARTY " + JSON.stringify(out))
	main.app.shutdown()
	quit()
