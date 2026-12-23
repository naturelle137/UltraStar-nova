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
		var words := ["Synthetische Sil~benzeile", "Nächste künstliche~ Zeile", "Synthetische Sil~", "benzeile"] if locale == "de" else ["Synthetic syl~lable line", "Next synthetic~ line", "Synthetic syl~", "lable"]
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
					"fits": not "~" in h.current.text and not "~" in h.next_line.text and width <= h.size.x and h.next_line.position.y + h.next_line.size.y <= h.size.y
						and not h.score.get_rect().intersects(h.next_line.get_rect()) and not h.score.get_rect().intersects(h.current.get_rect()),
					"fill": h.fill_clip.size.x, "pitch": h.pitch.voiced})
				h.queue_free()
	print("PLAY_PROBE " + JSON.stringify(results))
	await octaves()
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--usn-shot="):
			var background := ColorRect.new()
			background.color = Color("#07161a")
			background.size = Vector2(1920, 1080)
			root.add_child(background)
			var h = Highway.new()
			root.add_child(h)
			h.size = Vector2(1920, 1080)
			h.show_frame({"voice": 0, "time_s": 1.0, "song_duration_s": 10.0,
				"line": {"text": "Syn~thetic held~ syllable"}, "next_line": {"text": "Next~ line"},
				"syllable": {"text": "thetic", "prefix": "Syn~"}, "sung_fraction": 0.5,
				"notes": [{"x": 0.0, "width": 0.3, "row": 0, "kind": "normal", "active": true}]})
			await process_frame
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png(arg.trim_prefix("--usn-shot="))
	quit()


# Live pitch against notes 18 rows apart: where the star lands, in rows, per frame.
func octaves() -> void:
	var h = Highway.new()
	root.add_child(h)
	h.size = Vector2(1280, 800)
	var lane: Rect2 = h._lane()
	var row_h := lane.size.y / Highway.ROWS
	var t := [1.0]
	# `target` = [x, row] of the target note; the other note is further right
	var sing := func(target: Array, other: int, midi: float) -> float:
		t[0] += 1.0
		h.show_frame({"voice": 0, "time_s": t[0], "song_duration_s": 100.0, "notes": [
			{"x": 0.6, "width": 0.1, "row": other, "kind": "normal", "active": false},
			{"x": target[0], "width": 0.1, "row": target[1], "kind": "normal", "active": false}]})
		h.show_pitch({"voiced": true, "midi": midi, "confidence": 0.8})
		await process_frame
		await process_frame
		return (lane.get_center().y - h._trail[-1][1]) / row_h
	var hits := []
	for x in [-0.05, 0.3]:  # under the sing line, next note
		for row in [-9, 9]:  # 18 rows apart
			for k in [-2, -1, 0, 1, 2]:
				hits.append([row, await sing.call([x, row], -row, 60.0 + row + 12 * k)])
	h.clear()
	var held := []
	for midi in [65.8, 66.3, 65.8, 66.3, 67.5]:
		held.append(await sing.call([-0.05, 0], 0, midi))
	print("OCTAVE_PROBE " + JSON.stringify({"hits": hits, "held": held}))
	h.queue_free()
