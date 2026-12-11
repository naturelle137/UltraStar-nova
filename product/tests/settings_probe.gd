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
	main.app.input("navigate", "down")
	main.app.input("select", "")  # menu: play, settings
	if not shots.is_empty():
		while main.app.items()[main.app.focus()] != "preview-volume":
			main.app.input("navigate", "down")
	for loc in ["de", "en"]:
		TranslationServer.set_locale(loc)
		for res in [Vector2i(1280, 800), Vector2i(1920, 1080)]:
			root.size = res
			for i in 3:
				await process_frame
			if not shots.is_empty():
				for i in 30:
					await process_frame
				root.get_texture().get_image().save_png("%s/settings-%s-%dx%d.png" % [shots, loc, res.x, res.y])
			var box: FocusList = main.items_box
			var ids: PackedStringArray = main.app.items()
			var fonts := []
			var fits := true
			for i in box.entries.size():
				fonts.append(box.fitted_font_size(i))
				fits = fits and box.fits(i)
			var narrow := FocusList.new()
			narrow.split_values = true
			narrow.icons = box.icons
			narrow.min_width = 400.0
			narrow.set_entries(box.entries, 0)
			narrow.size = Vector2(400, 900)
			var narrow_fits := true
			for i in narrow.entries.size():
				narrow_fits = narrow_fits and narrow.fits(i) and narrow.fitted_font_size(i) >= 20
			narrow.free()
			var bottom := box.position.y + box.size.y - box.gap
			out.append({"locale": loc, "res": "%dx%d" % [res.x, res.y], "ids": Array(ids), "entries": Array(box.entries), "fits": fits,
				"min_font": fonts.min(), "width": box.size.x, "view": main.column.size.x, "left": box.position.x,
				"bottom": bottom, "hints_top": main.hints.position.y, "narrow_fits": narrow_fits})
	main.app.shutdown()
	print("SETTINGS_PROBE " + JSON.stringify(out))
	quit()
