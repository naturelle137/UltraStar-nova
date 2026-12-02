# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Headless probe for test_komet.py: builds the focus list for every menu/settings entry in de and
# en and prints one JSON line. Run: godot --headless --path product/godot --script <this>
extends SceneTree


func _init() -> void:
	var out := {"colors": {}, "fit": [], "glow": {}}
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
	print("PROBE " + JSON.stringify(out))
	quit()
