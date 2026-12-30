# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Input probe for test_lyrics_question.py (#879, PFS-59): the real main scene with a settings file
# that holds a yes to the older lyrics question. The song list asks about the genre lookup before
# the first helper call; --usn-answer=yes|no answers it with controller actions. Prints one
# "GENRE {json}" line. With --usn-shots=DIR (a rendering display is needed) it saves screenshots.
extends "account_probe.gd"


func _q(asked_file: String) -> Dictionary:
	var d = main.lyrics_question
	var bottom: float = d.list.position.y + d.list.custom_minimum_size.y
	return {"screen": main.app.screen(), "visible": d.visible, "title": d.title.text, "rows": Array(d.list.entries),
		"looked_up": FileAccess.file_exists(asked_file), "on": main.app.online_lyrics(), "genre": main.app.online_genre(),
		"genre_asked": main.app.online_genre_asked(), "bottom": bottom, "window": d.size.y}


func _run() -> void:
	var answer := "yes"
	var asked_file := ""
	var folder := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-answer="):
			answer = a.substr(13)
		elif a.begins_with("--usn-lib="):
			folder = a.substr(10)
		elif a.begins_with("--usn-asked="):
			asked_file = a.substr(12)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	root.size = Vector2i(1280, 720)
	TranslationServer.set_locale("en")
	await _frames(3)
	main.folder_picker.chosen.emit(folder)  # the folder picker's own signal
	for _i in 8:  # bounded: the menu row that opens the song list
		if main.app.items()[main.app.focus()] == "songs":
			break
		main.app.input("navigate", "down")
	assert(main.app.items()[main.app.focus()] == "songs", "no songs row: " + str(main.app.items()))
	main.app.input("select", "")
	for _i in 6:  # bounded: the player setup before the list; confirm goes on
		await _frames(2)
		if main.app.screen() != "players":
			break
		await _action("ui_accept")
	var out := {}
	for _i in 600:  # bounded: the question shows with the list
		if main.lyrics_question.visible:
			break
		await process_frame
	# the list is scanned and on show for a while: still no request without an answer
	await create_timer(2.0).timeout
	out["asked"] = _q(asked_file)
	await _shot("genre-question-en")
	TranslationServer.set_locale("de")
	await _frames(3)
	out["asked_de"] = _q(asked_file)
	await _shot("genre-question-de")
	TranslationServer.set_locale("en")
	if answer == "no":
		await _action("ui_down")
	await _action("ui_accept")
	for _i in 100:  # bounded: with a yes the helper is called, with a no it never is
		if FileAccess.file_exists(asked_file):
			break
		await create_timer(0.1).timeout
	out["answered"] = _q(asked_file)
	print("GENRE " + JSON.stringify(out))
	quit()
