# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Fit probe for test_screens.py (WP-M5-05, KPI-09): the real main scene in one locale at one window
# size (real containers, no size override) walks every screen a script can reach and, at each stop,
# reports whether every text fits: texts drawn through Komet.draw (clipped by their width, outside
# the window, smallest font size) and the Label controls (cut off by their width or height, outside
# the window, smallest font size). The song list also shows every row state with its longest string.
# Prints one "SCREENS {json}" line. With --usn-shots=DIR (a rendering display is needed, e.g.
# gamescope --backend headless) it saves one screenshot per stop.
# Run: godot --headless --path product/godot --script <this> -- --usn-audio=null --usn-lib=DIR
#   --usn-locale=de|en --usn-res=1280x800 --usn-config-dir=DIR --usn-mic=WAV
extends "pad_probe.gd"

var locale := "en"
var stops := []


func _key(code: Key, unicode := 0) -> void:
	for down in [true, false]:
		var e := InputEventKey.new()
		e.keycode = code
		e.physical_keycode = code
		e.unicode = unicode
		e.pressed = down
		await _feed(e)


func _songs() -> Dictionary:
	return JSON.parse_string(main.app.songs_json())


# Redraw everything once so that the recorder sees every text of the stop, then collect.
func _redraw(node: Node) -> void:
	if node is CanvasItem:
		node.queue_redraw()
	for c in node.get_children():
		_redraw(c)


func _labels(node: Node, out: Array) -> void:
	if node is Label and node.is_visible_in_tree() and not node.text.is_empty():
		var l: Label = node
		var font := l.get_theme_font("font")
		var fs := l.get_theme_font_size("font_size")
		var need := font.get_string_size(l.text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		var r := l.get_global_rect()
		var win := root.get_visible_rect().size
		var wraps := l.autowrap_mode != TextServer.AUTOWRAP_OFF
		var cut := false
		if wraps:
			cut = l.get_line_count() > l.get_visible_line_count()
		elif l.clip_text or l.text_overrun_behavior != TextServer.OVERRUN_NO_TRIMMING:
			cut = need > r.size.x - l.get_theme_stylebox("normal").get_minimum_size().x + 0.5
		out.append({"owner": str(l.name), "text": l.text, "size": fs, "need": need, "room": r.size.x, "clipped": cut,
			"outside": r.position.x < -0.5 or r.position.y < -0.5 or r.end.x > win.x + 0.5 or r.end.y > win.y + 0.5})
	for c in node.get_children():
		_labels(c, out)


func _stop(id: String, wait := 4) -> void:
	printerr("STOP ", id, " ", main.app.screen())
	main._refresh()
	await _frames(wait)
	await _measure(id)


# Redraw once, then record the fit of every text on screen.
func _measure(id: String) -> void:
	var c: Dictionary = await _collect()
	stops.append({"id": id, "locale": locale, "res": "%dx%d" % [root.size.x, root.size.y], "screen": main.app.screen(),
		"texts": c.texts, "min_font": c.min_font, "fits": c.bad.is_empty(), "bad": c.bad, "strings": c.strings})
	await _shot("%s-%s-%d" % [id, locale, root.size.x])


func _collect() -> Dictionary:
	Komet.audit = []
	_redraw(main)
	await _frames(3)
	var drawn: Array = Komet.audit
	Komet.audit = null
	var labels := []
	_labels(main, labels)
	var texts: Array = drawn + labels
	var min_font := 999
	var bad := []
	var strings := []
	for t in texts:
		min_font = mini(min_font, int(t["size"]))
		if not strings.has(t["text"]):
			strings.append(t["text"])
		if t["clipped"] or t["outside"]:
			bad.append({"owner": t["owner"], "text": t["text"], "size": t["size"], "need": snappedf(t["need"], 0.1), "room": snappedf(t["room"], 0.1),
				"clipped": t["clipped"], "outside": t["outside"]})
	return {"texts": texts.size(), "min_font": min_font if not texts.is_empty() else 0, "bad": bad, "strings": strings}


# Every variant of a song list state in turn (each with the focused row replaced); one stop reports the
# worst of them: all the strings that can appear there.
func _sweep(id: String, variants: Array) -> void:
	var base: Dictionary = _songs()
	var sum := {"texts": 0, "min_font": 999, "bad": [], "strings": []}
	main.set_process(false)
	for v in variants:
		var d: Dictionary = base.duplicate(true)
		d.merge(v[0], true)
		if v[1] != null:
			d.rows[0].merge(v[1], true)
		main.song_list.show_state(d, v[2])
		await _frames(3)
		var c: Dictionary = await _collect()
		sum.texts += c.texts
		sum.min_font = mini(sum.min_font, c.min_font)
		for b in c.bad:
			b["variant"] = v[3]
			sum.bad.append(b)
		for t in c.strings:
			if not sum.strings.has(t):
				sum.strings.append(t)
	main.set_process(true)
	stops.append({"id": id, "locale": locale, "res": "%dx%d" % [root.size.x, root.size.y], "screen": "songs", "texts": sum.texts,
		"min_font": sum.min_font, "fits": sum.bad.is_empty(), "bad": sum.bad, "strings": sum.strings, "variants": variants.size()})
	await _shot("%s-%s-%d" % [id, locale, root.size.x])


# Rows of the song list in every state a row can show, each focused in turn (the chip and the
# notice of the focused row take the longest strings).
func _row_states() -> Array:
	var base: Dictionary = _songs()
	var row: Dictionary = base.rows[0].duplicate(true)
	var states := []
	var prep := {"stage": "separate", "progress": 0.42, "waiting": 3, "path": "A Very Long Artist Name - An Even Longer Synthetic Title.flac"}
	var with := func(extra: Dictionary) -> Dictionary:
		var r: Dictionary = row.duplicate(true)
		r.merge(extra, true)
		return r
	states.append(["row-preparing", with.call({"preparation": prep, "audio_only": true}), {"preparation": prep}])
	states.append(["row-queued", with.call({"queued": 12, "audio_only": true}), {}])
	states.append(["row-invalid", with.call({"valid": false, "reason": "RC-TXT-HDR-AUDIO-MISSING"}), {}])
	states.append(["row-invalid-long", with.call({"valid": false, "reason": "RC-TXT-BPM-CHANGE-UNSUPPORTED"}), {}])
	states.append(["row-auto", with.call({"prepared": true, "audio_only": true, "tagged": true}), {}])
	states.append(["row-auto-reduced", with.call({"prepared": true, "audio_only": true, "tagged": true, "contour": true,
		"simple_separation": true, "mono_source": true, "flags": ["lyrics-free"]}), {}])
	states.append(["row-auto-wordless", with.call({"prepared": true, "audio_only": true, "tagged": true, "contour": true, "wordless": true}),
		{"recognition_model_missing": true, "separation_model_missing": true}])
	return states


func _run() -> void:
	var library := ""
	var res := Vector2i(1280, 800)
	var flow := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--usn-shots="):
			shots = a.substr(12)
		elif a.begins_with("--usn-lib="):
			library = a.substr(10)
		elif a.begins_with("--usn-locale="):
			locale = a.substr(13)
		elif a.begins_with("--usn-flow="):
			flow = a.substr(11)
		elif a.begins_with("--usn-res="):
			var parts := a.substr(10).split("x")
			res = Vector2i(int(parts[0]), int(parts[1]))
	root.size = res
	if flow == "unscaled":  # the broken size of the fit check: real pixels, no scaling of the 1920 px layout
		root.content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _frames(3)
	main._set_locale(locale)
	if flow == "start":  # no microphone file: the start screen stays until confirm
		await _stop("start")
		out.stops = stops
		print("SCREENS " + JSON.stringify(out))
		main.app.shutdown()
		quit()
		return
	await _wait_for("menu")  # the sung note of the microphone file leads from the start to the menu
	if flow == "dialogs":  # --usn-lib holds one classic song and one plain audio file
		await _dialogs(library)
		out.stops = stops
		print("SCREENS " + JSON.stringify(out))
		main.app.shutdown()
		quit()
		return
	await _stop("menu")
	await _settings()
	main.app.choose_folder(library)
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # menu: songs
	await _button(JOY_BUTTON_A)
	await _stop("players")
	await _songlist()
	await _play_and_result()
	# the formatter of the numbers the screens show, for the i18n-format comparison of test_screens.py
	out.fmt = {"integer": {}, "percent": {}}
	for n in [0, 7, 999, 1000, 1234, 9850, 10000, 123456, 1234567, -5, -1234]:
		out.fmt.integer[str(n)] = Fmt.integer(n)
	for n in [0, 5, 30, 85, 100]:
		out.fmt.percent[str(n)] = Fmt.percent(n)
	out.stops = stops
	print("SCREENS " + JSON.stringify(out))
	main.app.shutdown()
	quit()


func _goto(item: String) -> void:
	for i in 12:
		if main.app.items()[main.app.focus()] == item:
			return
		await _button(JOY_BUTTON_DPAD_DOWN)
	assert(false, "row %s not reached: %s focus %d" % [item, main.app.items(), main.app.focus()])
	print("GOTO FAILED ", item, main.app.items(), main.app.focus(), " picker ", main.folder_picker.visible)


func _settings() -> void:
	await _button(JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_A)  # menu: settings
	await _stop("settings")
	var st: Dictionary = main._settings_state()
	var names := ["general", "songs", "audio", "playback", "display"]
	for t in st["topics"].size():
		for _i in 64:
			if main.app.focus() == t:
				break
			await _button(JOY_BUTTON_DPAD_DOWN)
		assert(main.app.focus() == t, "topic %d not reached; focus on %d" % [t, main.app.focus()])
		await _button(JOY_BUTTON_A)
		await _stop("settings-" + names[t])
		if names[t] == "songs":
			await _button(JOY_BUTTON_A)  # song folder: the folder choice
			await _stop("folder-picker")
			await _button(JOY_BUTTON_B)
			await _goto("usdb-account")
			await _button(JOY_BUTTON_A)
			await _stop("usdb-account")
			await _button(JOY_BUTTON_B)
			await _goto("free-space")
			await _button(JOY_BUTTON_A)  # the free-space dialog (WP-M5-06)
			await _stop("storage-free-space")
			await _button(JOY_BUTTON_B)
		if names[t] == "audio":
			await _goto("calibration")
			await _button(JOY_BUTTON_A)
			await _stop("calibration")
			var view = main.calibration_view
			for phase in [["running", ""], ["proposed", ""], ["failed", "too_few"], ["failed", "ambiguous_period"], ["failed", "clock_jump"],
					["failed", "too_scattered"], ["failed", "no-microphone"], ["failed", "no-audio"], ["failed", "out-of-range"]]:
				main.set_process(false)  # the main scene would show the real state again in the next frame
				view.show_state({"phase": phase[0], "reason": phase[1], "offset_ms": 1234.0, "proposed_ms": 1234.0, "spread_ms": 999.0})
				await _frames(3)
				await _measure("calibration-%s%s" % [phase[0], "" if phase[1] == "" else "-" + phase[1]])
				main.set_process(true)
			await _button(JOY_BUTTON_B)
		await _button(JOY_BUTTON_B)  # the column
	await _button(JOY_BUTTON_B)  # settings -> menu


func _songlist() -> void:
	await _button(JOY_BUTTON_A)  # player setup: continue
	var deadline := Time.get_ticks_msec() + 60000
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(5)
	await _stop("songs")
	var base: Dictionary = _songs()
	for s in _row_states():
		var d: Dictionary = base.duplicate(true)
		d.rows[0] = s[1]
		d.merge(s[2], true)
		main.set_process(false)
		main.song_list.show_state(d)
		await _frames(3)
		await _measure(s[0])
		main.set_process(true)
	await _sweeps()
	main._refresh()
	await _button(JOY_BUTTON_RIGHT_STICK)  # R3 opens the filter choice
	await _stop("filter-facets")
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # past the grouping row and the artist: genre
	await _button(JOY_BUTTON_A)
	await _stop("filter-values")
	await _button(JOY_BUTTON_A)  # one value on
	await _stop("filter-value-on")
	await _button(JOY_BUTTON_B)
	await _button(JOY_BUTTON_B)
	await _wait_for("songs")
	await _stop("songs-filtered")
	main.app.set_filter(JSON.stringify({"genre": ["no such genre"]}))
	await _stop("songs-no-match-filter")
	main.app.set_filter("{}")
	await _frames(3)
	for c in "zzzz":
		await _key(KEY_Z, c.unicode_at(0))
	await _stop("songs-no-match-search")
	await _key(KEY_ESCAPE)


# The two dialogs over a narrowed list (#893): search typed, grouping and filter on. Each dialog must
# fit, and none of the lines above the list may lie under it; after cancel they are back.
func _dialogs(library: String) -> void:
	main.app.choose_folder(library)
	await _button(JOY_BUTTON_DPAD_DOWN, 2)  # menu: songs
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_A)  # player setup: continue
	var deadline := Time.get_ticks_msec() + 60000
	while _songs().status == "scanning" and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(5)
	await _button(JOY_BUTTON_RIGHT_STICK)  # filter choice: confirm on the first row groups the list
	await _button(JOY_BUTTON_A)
	await _button(JOY_BUTTON_B)
	for c in "aurora":
		await _key(KEY_A, c.unicode_at(0))
	main.app.set_filter(JSON.stringify({"language": ["English"]}))
	await _stop("dialogs-list")
	out.above = {"list": _above()}
	await _focus_row("Aurora Tune")
	for v in [1.0, 0.0]:  # right stick down: the key picker
		var e := InputEventJoypadMotion.new()
		e.axis = JOY_AXIS_RIGHT_Y
		e.axis_value = v
		await _feed(e)
	await _dialog("key-picker-search", main.song_list.key_picker)
	await _button(JOY_BUTTON_B)
	main.app.set_filter("{}")  # the plain file has no language: the filter would leave it out
	await _frames(3)
	await _focus_row(".wav")
	await _button(JOY_BUTTON_A)
	await _dialog("sing-choice-search", main.song_list.sing_choice)
	await _button(JOY_BUTTON_B)
	await _frames(3)
	out.above["closed"] = _above()  # search and grouping are back


func _focus_row(suffix: String) -> void:
	for i in 4:
		var s := _songs()
		var row: Dictionary = s.rows[int(s.focus) - int(s.first)]
		if str(row.path).ends_with(suffix):
			return
		await _button(JOY_BUTTON_DPAD_DOWN if i < 2 else JOY_BUTTON_DPAD_UP)
	assert(false, "no %s row in reach" % suffix)


# The names of the shown lines above the list.
func _above() -> Array:
	var view = main.song_list
	return ["search_box", "filter_label", "group_label"].filter(func(n): return view.get(n).is_visible_in_tree())


func _dialog(id: String, dialog: Control) -> void:
	await _stop(id)
	var stop: Dictionary = stops[-1]
	stop["open"] = dialog.visible
	stop["above"] = _above()
	var covered := []
	for n in _above():
		var line: Rect2 = main.song_list.get(n).get_global_rect()
		for c in dialog.get_children():
			if c.is_visible_in_tree() and c.get_global_rect().intersects(line):
				covered.append([n, str(c.get("text"))])
	stop["covered"] = covered


# The count-up of the result points has ended.
func _sweeps() -> void:
	var reasons := ["RC-TXT-FILE-EMPTY", "RC-TXT-ENC-INVALID-UTF8", "RC-TXT-ENC-UNSUPPORTED", "RC-TXT-VERSION-UNSUPPORTED", "RC-TXT-HDR-BPM-MISSING",
		"RC-TXT-HDR-BPM-INVALID", "RC-TXT-HDR-AUDIO-MISSING", "RC-TXT-HDR-TITLE-MISSING", "RC-TXT-BODY-NO-NOTES", "RC-TXT-BODY-END-MISSING",
		"RC-TXT-BPM-CHANGE-UNSUPPORTED", "RC-TXT-NOTE-MALFORMED", "RC-TXT-NOTE-ORDER", "LIB-AUDIO-EMPTY", "LIB-AUDIO-MISSING", "LIB-DUPLICATE",
		"LIB-FILE-UNREADABLE", "LIB-REF-MISSING", "LIB-VIDEO-UNSUPPORTED", "CACHE_CORRUPT", "STAGE_CRASH", "INPUT_INVALID", "DECODE", "INCOMPLETE",
		"LOW_CONFIDENCE", "MISSING_LYRICS", "TIMEOUT", "WORKER_OOM", "INTERRUPTED", "PREP_UNAVAILABLE"]
	var rows := []
	for r in reasons:  # a song that cannot be sung or whose preparation failed: the chip of the focused row
		rows.append([{}, {"valid": false, "reason": r}, "", r])
	await _sweep("sweep-row-reasons", rows)
	var errors := []
	for k in ["SONG_ERR_UNREADABLE", "SONG_ERR_AUDIO_UNREADABLE", "SONG_ERR_AUDIO_FORMAT", "SONG_ERR_AUDIO_TRUNCATED", "SONG_ERR_AUDIO_TOO_LONG",
			"SONG_ERR_MODEL_INVALID", "SONG_ERR_VOICE_UNSUPPORTED", "SONG_ERR_MIC"]:
		errors.append([{}, null, TranslationServer.translate(k), k])
	for st in ["not-prepared", "failed", "fallback-offered", "queued", "preparing"]:  # the offer line of the focused song
		errors.append([{"readiness": {"state": st}, "preparation": {"stage": "pitch", "progress": 0.5, "waiting": 12, "path": "A Very Long Artist Name - An Even Longer Synthetic Title.flac"},
			"separation_model_missing": true, "recognition_model_missing": true}, null, "", "offer-" + st])
	errors.append([{"separation_model_missing": true}, null, "", "model-separation"])
	errors.append([{"recognition_model_missing": true}, null, "", "model-words"])
	await _sweep("sweep-notices", errors)
	var states := []
	for st in ["scanning", "no-folder", "empty"]:
		states.append([{"status": st, "total": 0, "rows": []}, null, "", st])
	for r in ["LIB-ROOT-MISSING", "LIB-DIR-UNREADABLE", "LIB-INDEX-CORRUPT", "LIB-INDEX-UNREADABLE", "LIB-INDEX-WRITE-FAILED", "LIB-REQUEST-INVALID"]:
		states.append([{"status": "failed", "reason": r, "total": 0, "rows": []}, null, "", r])
	states.append([{"rescanning": true}, null, "", "rescanning"])
	for r in ["RC-TXT-HDR-AUDIO-MISSING", "RC-TXT-BPM-CHANGE-UNSUPPORTED", "LIB-VIDEO-UNSUPPORTED"]:
		states.append([{"refused": {"path": "A/Very/Long/Artist - An Even Longer Synthetic Title/song.txt", "audio_only": false, "artist": "A Very Long Artist Name",
			"title": "An Even Longer Synthetic Title Of A Song That Cannot Be Played", "reason": r}}, null, "", "refused-" + r])
	await _sweep("sweep-list-states", states)


func _settle() -> void:
	var deadline := Time.get_ticks_msec() + 20000
	while absf(main.result_view._shown - float(main.result_view.score.get("points", 0))) > 0.5 and Time.get_ticks_msec() < deadline:
		await process_frame
	await _frames(3)


func _play_and_result() -> void:
	await _frames(3)
	await _button(JOY_BUTTON_A)  # the first song: the one with the long title and artist
	await _wait_for("play")
	var deadline := Time.get_ticks_msec() + 20000
	while main.app.live_points() <= 0 and Time.get_ticks_msec() < deadline:
		await process_frame
	await _stop("play")
	await _duet_play()
	await _button(JOY_BUTTON_START)
	await _stop("pause")
	await _button(JOY_BUTTON_B)
	await _wait_for("result")
	await _settle()
	await _stop("result")
	out.score = main.result_view.score
	await _duet_result()
	await _button(JOY_BUTTON_A)  # back to the song list
	await _trigger()  # the player setup
	for i in 8:
		if JSON.parse_string(main.app.players_json())["row"] == "mode":
			break
		await _button(JOY_BUTTON_DPAD_UP)
	await _button(JOY_BUTTON_DPAD_RIGHT)  # mode: Open Mic
	await _stop("players-open-mic")
	for i in 8:
		if JSON.parse_string(main.app.players_json())["row"] == "continue":
			break
		await _button(JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_A)  # continue
	await _wait_for("songs")
	await _button(JOY_BUTTON_A)
	await _wait_for("play")
	await _wait_for("result")
	await _settle()
	await _stop("result-name-entry")
	out.entry = JSON.parse_string(main.app.highscores_json())
	await _button(JOY_BUTTON_A)  # a letter
	await _stop("result-name-typed")
	await _party_walk()


# A second singer with a four-digit score (#893): the screens the walk sang alone, redrawn as a duet by
# the views themselves; the next refresh shows the real state again.
const DUET := [{"label": "Ana", "colour": "red", "avatar": "cat"}, {"label": "Ben", "colour": "blue", "avatar": "robot"}]


func _duet_play() -> void:
	main.set_process(false)
	main.highway.partner = DUET[1]
	main.highway.show_points2(2034)
	await _frames(3)
	await _measure("play-duet")
	main.highway.partner = {}
	main.set_process(true)


func _duet_result() -> void:
	main.set_process(false)
	var view = main.result_view
	var second: Dictionary = view.score.duplicate(true)
	second["points"] = 2034
	view.show_state(view.score, view.title, view.artist, view.cover, view.glow, DUET[0], DUET[1], second)
	main._layout("result")  # the card grows by the second row
	await _frames(3)
	await _measure("result-duet")
	main.set_process(true)
	main._refresh()


# Party (#830): the setup with four entrants, the announced Duell, the table after a round (a draw: the
# test microphone is one channel) and the podium after three rounds.
func _party_walk() -> void:
	await _button(JOY_BUTTON_B)  # skip the name entry
	await _button(JOY_BUTTON_A)  # back to the song list
	await _trigger()  # the player setup
	await _to_row("mode", JOY_BUTTON_DPAD_UP)
	await _button(JOY_BUTTON_DPAD_RIGHT)  # mode: Party
	await _to_row("songs", JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_DPAD_RIGHT)  # the songs are picked in the list
	await _to_row("count", JOY_BUTTON_DPAD_UP)
	await _button(JOY_BUTTON_DPAD_RIGHT, 2)  # four entrants
	await _stop("party-setup")
	await _to_row("continue", JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_A)
	await _wait_for("party")
	await _stop("party-next")
	# with the evening in progress the setup has its eighth row: the microphone notice stays clear of the rows and the hint
	await _button(JOY_BUTTON_B)
	await _to_row("type", JOY_BUTTON_DPAD_UP)
	await _stop("party-setup-resume")
	var notice: Rect2 = main.setup_view.notice_rect().abs()
	var clear: bool = notice.size != Vector2.ZERO and not (main.hint_label.visible and notice.intersects(main.hint_label.get_global_rect()))
	for c in main.setup_view.cells():
		clear = clear and not notice.intersects(c["rect"].abs())
	stops[-1]["notice_clear"] = clear
	await _to_row("resume", JOY_BUTTON_DPAD_DOWN)
	await _button(JOY_BUTTON_A)
	await _wait_for("party")
	for round in 3:
		await _button(JOY_BUTTON_A)  # sing the Duell: the song list
		await _wait_for("songs")
		await _button(JOY_BUTTON_A)
		await _wait_for("play")
		await _wait_for("party")
		await _settle()
		if round == 0:
			await _stop("party-standings")
		await _button(JOY_BUTTON_A)
	await _stop("party-podium")


func _to_row(row: String, button: JoyButton) -> void:
	for i in 12:
		if JSON.parse_string(main.app.players_json())["row"] == row:
			break
		await _button(button)


func _trigger() -> void:
	for value in [1.0, 0.0]:
		var e := InputEventJoypadMotion.new()
		e.axis = JOY_AXIS_TRIGGER_LEFT
		e.axis_value = value
		await _feed(e)
