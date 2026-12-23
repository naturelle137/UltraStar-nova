# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Headless probe for test_settings.py: runs the real main scene (real containers, no size override)
# on the Settings screen with long values in de and en at two window sizes and prints one JSON line.
# Run: godot --headless --path product/godot --script <this> -- --usn-audio=null --usn-skip-start
#   --usn-config-dir=<dir> --usn-devices=<json with long device names>
# With --usn-shots=DIR (a rendering display is needed, e.g. gamescope --backend headless) it saves
# one screenshot per locale and size with the focus on the song preview volume.
extends SceneTree


func _init() -> void:
	call_deferred("_run")


func _run() -> void:
	var out := []
	var shots := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
	var main = load("res://main.tscn").instantiate()
	root.add_child(main)
	main.app.choose_folder("/home/synthetic/a/very/long/path/to/the/synthetic/song/collection/folder/of/the/player")
	main.app.answer_lyrics_question(-1)  # the folder choice asks about the online lyrics (#823): later
	main.app.input("navigate", "down")
	main.app.input("select", "")  # menu: play, settings
	var view: SettingsView = main.settings_view
	for loc in ["de", "en"]:
		TranslationServer.set_locale(loc)
		for res in [Vector2i(1280, 800), Vector2i(1920, 1080)]:
			root.size = res
			for i in 3:
				await process_frame
			var st: Dictionary = main._settings_state()
			var topics := []
			var all_rows := []
			var inside := true
			var rows_inside := true
			var topic_hints: Array = []
			var column_hints: Array = []
			var f := Komet.text_font(800)
			for t in st["topics"].size():
				# the focus goes to topic t, state 1; then the column opens, state 2
				for _i in 64:
					if main.app.focus() == t:
						break
					main.app.input("navigate", "down")
				assert(main.app.focus() == t, "topic %d not reached; focus on %d" % [t, main.app.focus()])
				for i in 3:
					await process_frame
				topic_hints = main.hints.hints.duplicate(true)
				if not shots.is_empty() and t == 2 and res.x == 1920:
					await _shot(main, "%s/settings-topics-%s.png" % [shots, loc])
				main.app.input("select", "")
				for i in 3:
					await process_frame
				column_hints = main.hints.hints.duplicate(true)
				var p := view.panel_rect()
				inside = inside and p.position.x >= view.topic_rect(0).end.x and p.end.x <= view.size.x and p.end.y <= view.size.y
				var ids: Array = st["topics"][t]["rows"]
				for i in view.rows.size():
					var m := view.row_metrics(i)
					var r: Rect2 = m["rect"]
					var row: Dictionary = view.rows[i]
					var label_w := f.get_string_size(row["label"], HORIZONTAL_ALIGNMENT_LEFT, -1, m["font_size"]).x
					rows_inside = rows_inside and p.encloses(r) and (i == 0 or r.position.y >= view.row_rect(i - 1).end.y) \
						and m["value_x"] >= m["label_x"] + label_w and m["value_end"] <= r.end.x
					all_rows.append({"id": ids[i], "text": row["label"] + " " + row["value"] + " " + row["subtitle"], "fits": m["label_fits"],
						"min_font": m["font_size"], "value": row["value"], "shown": m["value"]})
				if not shots.is_empty() and t == 3 and res.x == 1920:
					for i in 30:
						await process_frame
					await _shot(main, "%s/settings-own-voice-%s.png" % [shots, loc])
					for _i in 64:
						if main.app.items()[main.app.focus()] == "preview-volume":
							break
						main.app.input("navigate", "down")
					assert(main.app.items()[main.app.focus()] == "preview-volume", "row preview-volume not reached")
					for i in 30:
						await process_frame
					await _shot(main, "%s/settings-column-%s.png" % [shots, loc])
				main.app.input("abort", "")
				topics.append(st["topics"][t]["id"])
			topics.append("back")
			var narrow := SettingsView.new()
			narrow.size = Vector2(700, 900)
			narrow.show_state(view.topics, 2, true, 0, "x", view.rows)
			var narrow_fits := true
			for i in narrow.rows.size():
				narrow_fits = narrow_fits and narrow.row_metrics(i)["label_fits"]
			narrow.free()
			out.append({"locale": loc, "res": "%dx%d" % [res.x, res.y], "topics": topics, "all_rows": all_rows, "panel_inside": inside,
				"rows_inside": rows_inside, "left": view.position.x, "right": view.position.x + view.size.x, "view": main.column.size.x,
				"bottom": view.position.y + view.list_height(), "hints_top": main.hints.position.y, "narrow_fits": narrow_fits,
				"topic_hints": topic_hints, "column_hints": column_hints})
	# a click on a previewed row while the focus is on Back opens that topic, it does not leave the settings
	for _i in 64:
		if main.app.focus() == view.topics.size() - 1:
			break
		main.app.input("navigate", "down")
	assert(main.app.focus() == view.topics.size() - 1, "last topic not reached; focus on %d" % main.app.focus())
	main._settings_picked(true, 0)
	var click_st: Dictionary = main._settings_state()
	var click_back := {"screen": main.app.screen(), "column": click_st["column"], "topic": click_st["topic"]}
	for o in out:
		o["click_back"] = click_back
	main.app.shutdown()
	print("SETTINGS_PROBE " + JSON.stringify(out))
	quit()


func _shot(main: Node, path: String) -> void:
	for i in 20:
		await process_frame
	root.get_texture().get_image().save_png(path)
