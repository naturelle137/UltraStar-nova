# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
extends SceneTree

const Highway = preload("res://highway.gd")

func _init() -> void:
	call_deferred("probe")

func probe() -> void:
	var results := []
	for locale in ["de", "en"]:
		TranslationServer.set_locale(locale)
		var words := ["Synthetische Silbenzeile", "Nächste künstliche Zeile", "Synthetische ", "Silbenzeile"] if locale == "de" else ["Synthetic syllable line", "Next synthetic line", "Synthetic ", "syllable"]
		for res in [Vector2(1280, 800), Vector2(1920, 1080)]:
			for level in [Komet.Glow.FULL, Komet.Glow.REDUCED]:
				var h = Highway.new()
				root.add_child(h)
				h.size = res
				h.glow = level
				h.singers = [{"track": 0, "color": Komet.ACCENT, "light": Komet.SINGER_LIGHT}]
				h.show_frame({"voice": 0, "time_s": 1.0, "song_duration_s": 10.0,
					"line": {"text": words[0]}, "next_line": {"text": words[1]},
					"syllable": {"text": words[3], "prefix": words[2]}, "sung_fraction": 0.5,
					"notes": [{"x": 0.0, "width": 0.3, "row": 0, "kind": "golden", "active": true}]})
				h.show_pitch({"voiced": true, "midi": 60.0, "confidence": 0.8})
				var font = h.current.get_theme_font("font")
				var width = font.get_string_size(h.current.text, HORIZONTAL_ALIGNMENT_LEFT, -1, h.current.get_theme_font_size("font_size")).x
				results.append({"locale": locale, "resolution": res.x, "glow": level,
					"fits": width <= h.size.x and h.next_line.position.y + h.next_line.size.y <= h.size.y
						and not h.score.get_rect().intersects(h.next_line.get_rect()) and not h.score.get_rect().intersects(h.current.get_rect()),
					"fill": h.fill_clip.size.x, "pitch": h.pitch.voiced})
				h.queue_free()
	print("PLAY_PROBE " + JSON.stringify(results))
	quit()
