# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Headless probe for test_eviction.py (WP-M5-06): the real main scene (real containers) shows the
# dialog of "Free space" in its longest state (the longest plan with many names, the budget not
# reached, in de and en) at two window sizes; prints one "STORAGE {json}" line with, per case, the
# lines of the text, the height they need, the height of the text area, the bottom of the text and
# the top of the entries, and the font size.
# Run: godot --headless --path product/godot --script <this> -- --usn-audio=null --usn-skip-start --usn-config-dir=<dir>
extends SceneTree

const WORST := {
	"budget": 4500379, "error": null, "done": null,
	"names": ["A very long artist name - and a very long song title (live in Berlin)", "b", "c", "d", "e", "f", "g", "h", "i", "j"],
	"items": [{"name": "A very long artist name - and a very long song title (live in Berlin)", "size": 99999999999, "stems": true}, {"name": "b", "size": 1, "stems": true},
		{"name": "c", "size": 1, "stems": false}, {"name": "d", "size": 1, "stems": false}, {"name": "e", "size": 1, "stems": false}, {"name": "f", "size": 1, "stems": false},
		{"name": "g", "size": 1, "stems": false}, {"name": "h", "size": 1, "stems": false}, {"name": "i", "size": 1, "stems": false}, {"name": "j", "size": 1, "stems": false}],
	"plan": {"budget": 4500379, "total_bytes": 99999999999, "after_bytes": 4500379, "freed_bytes": 95499619620, "attainable": false, "missing_bytes": 1234567890,
		"stems": {"count": 2, "bytes": 99999999999},
		"evict": [{"key": "0", "size": 1, "reason": "lru"}, {"key": "1", "size": 1, "reason": "lru"}, {"key": "2", "size": 1, "reason": "lru"}, {"key": "3", "size": 1, "reason": "lru"},
			{"key": "4", "size": 1, "reason": "lru"}, {"key": "5", "size": 1, "reason": "lru"}, {"key": "6", "size": 1, "reason": "lru"}, {"key": "7", "size": 1, "reason": "lru"},
			{"key": "8", "size": 1, "reason": "lru"}, {"key": "9", "size": 1, "reason": "lru"}]},
}


func _init() -> void:
	call_deferred("_run")


func _run() -> void:
	var out := []
	var main = load("res://main.tscn").instantiate()
	root.add_child(main)
	main.set_process(false)  # the scene would redraw the panel from the (closed) state of the game
	var panel = main.storage_panel
	panel.visible = true
	for loc in ["de", "en"]:
		TranslationServer.set_locale(loc)
		for res in [Vector2i(1280, 800), Vector2i(1920, 1080)]:
			root.size = res
			for i in 3:
				await process_frame
			panel.show_state(JSON.stringify(WORST), 0)
			panel.visible = true
			for i in 3:
				await process_frame
			var b: Label = panel.body
			var lines := b.get_line_count()
			var need := lines * (b.get_line_height() + b.get_theme_constant("line_spacing"))
			out.append({"locale": loc, "res": [res.x, res.y], "lines": lines, "need": need, "area": b.size.y,
				"bottom": b.position.y + need, "list_top": panel.list.position.y, "font": b.get_theme_font_size("font_size"),
				"width": b.size.x, "panel_width": panel.size.x, "visible": panel.visible})
	print("STORAGE " + JSON.stringify(out))
	quit()
