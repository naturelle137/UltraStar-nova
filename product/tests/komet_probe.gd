# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Headless probe for test_komet.py: builds the focus list for every menu/settings entry in de and
# en and prints one JSON line. Run: godot --headless --path product/godot --script <this>
extends SceneTree


func _init() -> void:
	call_deferred("_run")


func _run() -> void:
	var out := {"colors": {}, "fit": [], "glow": {}, "songs": []}
	out.colors = {"bg": Komet.BACKGROUND.to_html(false), "accent": Komet.ACCENT.to_html(false)}
	out.glow = {"full": Komet.glow_from_name("full"), "reduced": Komet.glow_from_name("reduced"),
		"default": Komet.glow_from_name("")}
	var ids := ["ITEM_PLAY", "ITEM_SETTINGS", "ITEM_QUIT", "ITEM_LOCALE", "ITEM_BACK"]
	for loc in ["de", "en"]:
		TranslationServer.set_locale(loc)
		var texts := PackedStringArray()
		for id in ids:
			var t: String = TranslationServer.translate(id)
			if "%s" in t:
				t = t % TranslationServer.translate("LOCALE_DE")
			texts.append(t)
		for res in [Vector2i(1280, 800), Vector2i(1920, 1080)]:
			var list := FocusList.new()
			list.set_entries(texts, 1)
			list.size = Vector2(res.x * 0.5, res.y)  # list column is at least 520 wide
			var ok := true
			for i in texts.size():
				ok = ok and list.fits(i) and list.fitted_font_size(i) >= 20
			out.fit.append({"locale": loc, "res": "%dx%d" % [res.x, res.y], "ok": ok})
	for loc in ["de", "en"]:
		TranslationServer.set_locale(loc)
		for res in [Vector2i(1280, 800), Vector2i(1920, 1080)]:
			root.size = res
			var scene = load("res://library/songlist.tscn").instantiate()
			root.add_child(scene)
			scene.visible = true  # as main.gd does; hidden containers are not laid out
			var rows := []
			for i in 10:
				rows.append({"artist": "A long synthetic artist", "title": "A long synthetic title", "path": "", "valid": i != 3, "reason": "LIB-AUDIO-MISSING", "focus": i == 3, "audio_only": false})
			# a plain audio file shows its path and why it cannot be sung yet
			rows[6].merge({"prepared": true, "simple_separation": true, "flags": ["lyrics-free"]}, true)
			rows[7].merge({"prepared": true, "simple_separation": true, "flags": []}, true)
			rows[5].merge({"audio_only": true, "valid": false, "reason": "SONG_NOT_PREPARED", "path": "A long synthetic folder/A long synthetic file.flac"}, true)
			scene.show_state({"status": "ready", "rows": rows, "total": 10, "focus": 3, "sort": "artist", "query": "", "keyboard": null, "chosen": null,
				"refused": null, "rescanning": true, "index_error": null})
			var list: FocusList = scene.get_node("Body/Rows")
			await process_frame  # the containers lay the list out; no size override
			var ok := list.entries.size() == 10 and list.focus == 3 and list.blocked[3] == 1 and list.custom_minimum_size.y <= 500
			for i in 10:
				ok = ok and list.fits(i) and list.fitted_font_size(i) >= 20
			ok = ok and list.size.x >= list.custom_minimum_size.x and list.size.x <= root.get_visible_rect().size.x
			out.songs.append({"locale": loc, "res": "%dx%d" % [res.x, res.y], "ok": ok, "reason": list.suffixes[3], "audio_only": list.entries[5] + list.suffixes[5],
				"fallback": list.suffixes[6], "fallback_font": list.fitted_font_size(6), "fallback_fits": list.fits(6),
				"width": list.size.x, "view": root.get_visible_rect().size.x, "font": list.fitted_font_size(3)})
			scene.free()
	print("PROBE " + JSON.stringify(out))
	quit()
