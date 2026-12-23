# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Input probe for test_lyrics_question.py (#823, PFS-53): the real main scene on Settings. The
# folder choice asks once whether to look lyrics up online (lrclib.net, no account); "later" leaves
# it unanswered, the Settings row asks again, yes and no are saved. Prints one "LYRICS {json}" line.
# With --usn-shots=DIR (a rendering display is needed) it saves a screenshot per step.
# Run: godot --path product/godot --script <this> -- --usn-audio=null --usn-skip-start <app flags>
extends "account_probe.gd"


func _q() -> Dictionary:
	var d = main.lyrics_question
	var bottom: float = d.list.position.y + d.list.custom_minimum_size.y
	return {"visible": d.visible, "title": d.title.text, "rows": Array(d.list.entries), "focus": d.focus,
		"column_visible": main.column.visible, "asked": main.app.online_lyrics_asked(), "on": main.app.online_lyrics(),
		"bottom": bottom, "window": d.size.y, "hints": main.hints.hints.duplicate(true), "row_value": _row_value()}


func _row_value() -> String:
	for r in main.settings_view.rows:
		if r["label"].begins_with(tr("ITEM_ONLINE_LYRICS").split(":")[0]):
			return r["value"]
	return ""


func _to_row() -> void:
	main.app.input("navigate", "down")  # topic Songs
	main.app.input("select", "")
	for _i in 64:  # bounded: a row that never shows must fail below, not hang the CI job (#849)
		if main.app.items()[main.app.focus()] == "online-lyrics":
			break
		main.app.input("navigate", "down")
	assert(main.app.items()[main.app.focus()] == "online-lyrics", "row online-lyrics not reached; focus on " + str(main.app.items()[main.app.focus()]))
	await _frames(3)


func _run() -> void:
	var folder := ""
	var cfg := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			folder = a.substr(10)
		elif a.begins_with("--usn-config-dir="):
			cfg = a.substr(17)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	root.size = Vector2i(1280, 720)
	main.app.input("navigate", "down")
	main.app.input("select", "")  # menu: settings
	var out := {}
	TranslationServer.set_locale("en")
	await _frames(3)
	await _to_row()
	out["before"] = _q()
	await _shot("1-row-not-asked")
	# the folder choice (the picker's own signal) asks the question
	main.folder_picker.chosen.emit(folder)
	await _frames(3)
	out["after_folder"] = _q()
	await _shot("2-question-en")
	TranslationServer.set_locale("de")
	await _frames(3)
	out["after_folder_de"] = _q()
	await _shot("3-question-de")
	TranslationServer.set_locale("en")
	# later (third entry): closes, no answer, still off
	await _action("ui_down")
	await _action("ui_down")
	await _action("ui_accept")
	await _frames(3)
	out["later"] = _q()
	# the row asks again, cancel is "later" as well
	await _action("ui_accept")
	await _frames(3)
	out["row_asks"] = _q()
	await _action("ui_cancel")
	await _frames(3)
	out["cancelled"] = _q()
	# the next folder choice asks again; yes is the first entry
	main.folder_picker.chosen.emit(folder)
	await _frames(3)
	await _action("ui_accept")
	await _frames(3)
	out["yes"] = _q()
	out["yes"]["saved"] = JSON.parse_string(FileAccess.get_file_as_string(cfg.path_join("settings.json"))).get("library.online_lyrics")
	await _shot("4-row-on")
	# answered: the folder choice asks nothing, the row switches
	main.folder_picker.chosen.emit(folder)
	await _frames(3)
	out["answered_folder"] = _q()
	await _action("ui_accept")
	await _frames(3)
	out["switched"] = _q()
	out["switched"]["saved"] = JSON.parse_string(FileAccess.get_file_as_string(cfg.path_join("settings.json"))).get("library.online_lyrics")
	print("LYRICS " + JSON.stringify(out))
	quit()
