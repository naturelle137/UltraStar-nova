# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
## DR-EX02 slice B (WP-M1-35), disposable spike (ADR-0022): note highway, song playback,
## microphone capture, simplest classical live pitch (NSDF autocorrelation), controller
## menu with one de/en screen. Everything is built in code; results go to --out as JSON.
## User args (after `--`): --song=WAV --notes=JSON --out=JSON --duration=S --autoplay
## --shots=DIR --mic=SOURCE-NAME
extends Control

const DS := 4  # downsample factor: 48 kHz -> 12 kHz
const WIN := 384  # detection window in downsampled samples (32 ms)
const HOP := 240  # hop in downsampled samples (20 ms)
const LAG_MIN := 12  # 1000 Hz
const LAG_MAX := 120  # 100 Hz
const VOICED_MIN := 0.8
const PX_PER_S := 480.0
const GOAL_X := 480.0

enum State { MENU, PLAY }

var args := {}
var state := State.MENU
var events: Array = []
var t0_ms := Time.get_ticks_msec()
var notes: Array = []  # {s, e, m}
var song_len := 0.0
var player: AudioStreamPlayer
var mic_player: AudioStreamPlayer
var cap: AudioEffectCapture
var deltas := PackedFloat32Array()
var play_start_ms := 0
var shot_taken_play := false
var midi_lo := 52.0
var midi_hi := 72.0
var discarded_base := -1  # discarded frames 1 s after play start (start-up burst excluded)

var thread: Thread
var mutex := Mutex.new()
var stop_flag := false
var results: Array = []  # worker -> main: [ticks_usec, f0, conf, rms]
var det_us := PackedInt32Array()
var cap_frames_total := 0
var pitch_series: Array = []  # [t_song, f0, conf]
var cur_midi := 0.0
var hit_frames := 0
var note_frames := 0

var menu: VBoxContainer
var title: Label
var btn_play: Button
var btn_lang: Button
var btn_quit: Button


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		var kv := a.lstrip("-").split("=", true, 1)
		args[kv[0]] = kv[1] if kv.size() > 1 else "1"
	var joy_default := InputMap.action_get_events("ui_accept").any(func(e: InputEvent) -> bool: return e is InputEventJoypadButton)
	_ev("start", {"locale": TranslationServer.get_locale(), "ui_accept_has_joy_default": joy_default})
	# Explicit gamepad bindings for the menu (A = accept, B = cancel); the dpad needs none.
	for pair: Array in [["ui_accept", JOY_BUTTON_A], ["ui_cancel", JOY_BUTTON_B]]:
		var jb := InputEventJoypadButton.new()
		jb.button_index = pair[1]
		jb.device = -1  # all devices
		InputMap.action_add_event(pair[0], jb)
	_load_notes()
	_build_menu()
	_setup_audio()
	Input.joy_connection_changed.connect(
		func(id: int, ok: bool) -> void:
			_ev("joy_connection", {"id": id, "connected": ok, "name": Input.get_joy_name(id)})
	)
	for id in Input.get_connected_joypads():
		_ev("joy_connection", {"id": id, "connected": true, "name": Input.get_joy_name(id)})
	_set_locale("en" if not args.has("locale") else args["locale"])
	if args.has("autoplay"):
		_start_play()
	else:
		await get_tree().process_frame
		btn_play.grab_focus()
		_shot("menu")


func _ev(name: String, data: Dictionary = {}) -> void:
	data["ev"] = name
	data["t_ms"] = Time.get_ticks_msec() - t0_ms
	events.append(data)
	print(JSON.stringify(data))


func _build_menu() -> void:
	menu = VBoxContainer.new()
	menu.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	menu.add_theme_constant_override("separation", 24)
	add_child(menu)
	title = Label.new()
	title.add_theme_font_size_override("font_size", 64)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	menu.add_child(title)
	btn_play = _button(_on_play)
	btn_lang = _button(_on_lang)
	btn_quit = _button(_finish)
	for b: Button in [btn_play, btn_lang, btn_quit]:
		b.focus_entered.connect(func() -> void: _ev("focus", {"button": b.name}))
	btn_play.name = "play"
	btn_lang.name = "language"
	btn_quit.name = "quit"


func _button(cb: Callable) -> Button:
	var b := Button.new()
	b.custom_minimum_size = Vector2(520, 96)
	b.add_theme_font_size_override("font_size", 40)
	b.pressed.connect(cb)
	menu.add_child(b)
	return b


func _set_locale(loc: String) -> void:
	TranslationServer.set_locale(loc)
	title.text = tr("TITLE")
	btn_play.text = tr("PLAY")
	btn_lang.text = tr("LANGUAGE") + ": " + TranslationServer.get_locale()
	btn_quit.text = tr("QUIT")
	_ev(
		"locale",
		{"locale": TranslationServer.get_locale(), "play": btn_play.text, "language": btn_lang.text}
	)


func _on_lang() -> void:
	_set_locale("de" if TranslationServer.get_locale().begins_with("en") else "en")
	await get_tree().process_frame
	_shot("locale_" + TranslationServer.get_locale())


func _on_play() -> void:
	_start_play()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventJoypadButton and event.pressed:
		_ev("joy_button", {"button": event.button_index, "device": event.device})
	elif event is InputEventJoypadMotion and absf(event.axis_value) > 0.5:
		_ev("joy_axis", {"axis": event.axis, "value": snappedf(event.axis_value, 0.1)})
	if state == State.PLAY and event.is_action_pressed("ui_cancel"):
		_stop_play()


# ---------- audio ----------


func _load_notes() -> void:
	# pitch range of the highway, computed once
	if args.has("notes"):
		var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args["notes"]))
		for n: Dictionary in d["notes"]:
			notes.append(
				{"s": n["start_s"], "e": n["end_s"], "m": 69.0 + 12.0 * log(n["f0_hz"] / 440.0) / log(2.0)}
			)
		var ms: Array = notes.map(func(n: Dictionary) -> float: return n["m"])
		midi_lo = floorf(ms.min()) - 3.0
		midi_hi = ceilf(ms.max()) + 3.0


func _wav_stream(path: String) -> AudioStreamWAV:
	var b := FileAccess.get_file_as_bytes(path)
	var pos := 12
	var rate := 48000
	var chans := 1
	while pos + 8 <= b.size():
		var id := b.slice(pos, pos + 4).get_string_from_ascii()
		var sz := b.decode_u32(pos + 4)
		if id == "fmt ":
			chans = b.decode_u16(pos + 10)
			rate = b.decode_u32(pos + 12)
		elif id == "data":
			var s := AudioStreamWAV.new()
			s.format = AudioStreamWAV.FORMAT_16_BITS
			s.stereo = chans == 2
			s.mix_rate = rate
			s.data = b.slice(pos + 8, pos + 8 + sz)
			s.loop_mode = AudioStreamWAV.LOOP_FORWARD
			s.loop_begin = 0
			s.loop_end = sz / (2 * chans)
			song_len = float(s.loop_end) / rate
			return s
		pos += 8 + sz + (sz & 1)
	push_error("no data chunk in " + path)
	return null


func _setup_audio() -> void:
	if args.has("mic"):
		if args["mic"] in AudioServer.get_input_device_list():
			AudioServer.input_device = args["mic"]
	AudioServer.add_bus()
	var idx := AudioServer.bus_count - 1
	AudioServer.set_bus_name(idx, "Mic")
	cap = AudioEffectCapture.new()
	cap.buffer_length = 0.5
	AudioServer.add_bus_effect(idx, cap)
	AudioServer.set_bus_mute(idx, true)  # capture only, never monitored
	mic_player = AudioStreamPlayer.new()
	mic_player.stream = AudioStreamMicrophone.new()
	mic_player.bus = "Mic"
	add_child(mic_player)
	player = AudioStreamPlayer.new()
	add_child(player)
	if args.has("song"):
		player.stream = _wav_stream(args["song"])
	var xrun_methods: Array = []
	for c in ["AudioServer", "AudioEffectCapture", "AudioStreamPlayer", "AudioStreamPlayback"]:
		for m in ClassDB.class_get_method_list(c):
			if str(m["name"]).contains("xrun") or str(m["name"]).contains("underrun") or str(m["name"]).contains("overrun") or str(m["name"]).contains("discarded") or str(m["name"]).contains("pushed"):
				xrun_methods.append(c + "." + str(m["name"]))
	_ev(
		"audio",
		{
			"driver": AudioServer.get_driver_name(),
			"mix_rate": AudioServer.get_mix_rate(),
			"input_mix_rate": AudioServer.get_input_mix_rate(),
			"output_latency_s": AudioServer.get_output_latency(),
			"input_device": AudioServer.input_device,
			"input_devices": AudioServer.get_input_device_list(),
			"output_device": AudioServer.output_device,
			"overrun_underrun_api": xrun_methods,
		}
	)


func _start_play() -> void:
	state = State.PLAY
	menu.visible = false
	play_start_ms = Time.get_ticks_msec()
	shot_taken_play = false
	mic_player.play()
	if player.stream:
		player.play()
	if thread == null:
		thread = Thread.new()
		thread.start(_worker)
	_ev("play", {"song_len_s": song_len, "notes": notes.size()})


func _stop_play() -> void:
	state = State.MENU
	menu.visible = true
	player.stop()
	btn_play.grab_focus()
	_ev("back_to_menu")


func song_time() -> float:
	if not player.playing:
		return 0.0
	var t := (
		player.get_playback_position()
		+ AudioServer.get_time_since_last_mix()
		- AudioServer.get_output_latency()
	)
	return fposmod(t, song_len) if song_len > 0.0 else t


# ---------- live pitch (worker thread) ----------


func _worker() -> void:
	var ring := PackedFloat32Array()
	var acc := 0.0
	var n_acc := 0
	var since_hop := 0
	while not stop_flag:
		var avail := cap.get_frames_available()
		if avail == 0:
			OS.delay_msec(4)
			continue
		var buf := cap.get_buffer(avail)
		mutex.lock()
		cap_frames_total += avail
		mutex.unlock()
		for v in buf:
			acc += (v.x + v.y) * 0.5
			n_acc += 1
			if n_acc < DS:
				continue
			ring.append(acc / DS)
			acc = 0.0
			n_acc = 0
			since_hop += 1
			if ring.size() >= WIN and since_hop >= HOP:
				since_hop = 0
				var t0 := Time.get_ticks_usec()
				var r := _detect(ring.slice(ring.size() - WIN))
				var dt := Time.get_ticks_usec() - t0
				mutex.lock()
				results.append([t0, r[0], r[1], r[2]])
				det_us.append(dt)
				mutex.unlock()
				if ring.size() > WIN * 4:
					ring = ring.slice(ring.size() - WIN)


## Normalised square-difference autocorrelation with parabolic interpolation.
## Returns [f0_hz (0 = unvoiced), confidence, rms].
func _detect(x: PackedFloat32Array) -> Array:
	var n := x.size()
	var pre := PackedFloat64Array()
	pre.resize(n + 1)
	for i in n:
		pre[i + 1] = pre[i] + x[i] * x[i]
	var rms := sqrt(pre[n] / n)
	if rms < 0.01:
		return [0.0, 0.0, rms]
	var nsdf := PackedFloat32Array()
	nsdf.resize(LAG_MAX + 2)
	var best := 0.0
	for tau in range(LAG_MIN - 1, LAG_MAX + 2):
		var m := 0.0
		for i in n - tau:
			m += x[i] * x[i + tau]
		var e := pre[n - tau] + (pre[n] - pre[tau])
		nsdf[tau] = 2.0 * m / e if e > 0.0 else 0.0
		if tau >= LAG_MIN and tau <= LAG_MAX:
			best = maxf(best, nsdf[tau])
	if best < VOICED_MIN:
		return [0.0, best, rms]
	for tau in range(LAG_MIN, LAG_MAX + 1):
		if nsdf[tau] >= 0.9 * best and nsdf[tau] >= nsdf[tau - 1] and nsdf[tau] > nsdf[tau + 1]:
			var a := nsdf[tau - 1]
			var b := nsdf[tau]
			var c := nsdf[tau + 1]
			var d := a - 2.0 * b + c
			var tau_f := tau + (0.5 * (a - c) / d if absf(d) > 1e-9 else 0.0)
			return [float(48000 / DS) / tau_f, best, rms]
	return [0.0, best, rms]


# ---------- frame loop, drawing ----------


func _process(delta: float) -> void:
	if state != State.PLAY:
		return
	deltas.append(delta)
	var t := song_time()
	var now_us := Time.get_ticks_usec()
	mutex.lock()
	var fresh := results
	results = []
	mutex.unlock()
	for r in fresh:
		var f0: float = r[1]
		var t_det := t - float(now_us - int(r[0])) / 1e6
		pitch_series.append([snappedf(fposmod(t_det, song_len) if song_len > 0.0 else t_det, 0.001), snappedf(f0, 0.01), snappedf(r[2], 0.001)])
		cur_midi = 69.0 + 12.0 * log(f0 / 440.0) / log(2.0) if f0 > 0.0 else 0.0
	_score(t)
	queue_redraw()
	var elapsed := (Time.get_ticks_msec() - play_start_ms) / 1000.0
	if discarded_base < 0 and elapsed > 1.0:
		discarded_base = cap.get_discarded_frames()
	if not shot_taken_play and elapsed > 2.0:
		shot_taken_play = true
		_shot("highway")
	if args.has("duration") and elapsed >= float(args["duration"]):
		_finish()


func _score(t: float) -> void:
	for n in notes:
		if t >= n["s"] and t <= n["e"]:
			note_frames += 1
			if cur_midi > 0.0 and absf(cur_midi - n["m"]) < 0.5:
				hit_frames += 1


func _row_y(midi: float, lo: float, row_h: float) -> float:
	return size.y - 100.0 - (midi - lo) * row_h


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.06, 0.07, 0.10))
	if state != State.PLAY:
		return
	var lo := midi_lo
	var hi := midi_hi
	var row_h := (size.y - 200.0) / (hi - lo)
	for r in int(hi - lo) + 1:
		var y := _row_y(lo + r, lo, row_h)
		draw_line(Vector2(0, y), Vector2(size.x, y), Color(1, 1, 1, 0.06), 1.0)
	var t := song_time()
	for ep in 2:
		for n in notes:
			var x: float = GOAL_X + (n["s"] + ep * song_len - t) * PX_PER_S
			var w: float = (n["e"] - n["s"]) * PX_PER_S
			if x + w < 0.0 or x > size.x:
				continue
			var y := _row_y(n["m"], lo, row_h) - row_h * 0.5
			for g in 3:
				draw_rect(Rect2(x - g * 4, y - g * 4, w + g * 8, row_h + g * 8), Color(0.3, 0.6, 1.0, 0.12))
			draw_rect(Rect2(x, y, w, row_h), Color(0.35, 0.65, 1.0))
	draw_line(Vector2(GOAL_X, 0), Vector2(GOAL_X, size.y), Color(1, 1, 1, 0.5), 3.0)
	if cur_midi > 0.0:
		draw_circle(Vector2(GOAL_X, _row_y(clampf(cur_midi, lo, hi), lo, row_h)), 18.0, Color(1.0, 0.8, 0.2))
	var txt := tr("SCORE_LINE") % ["%.1f" % cur_midi, hit_frames]
	draw_string(ThemeDB.fallback_font, Vector2(40, 70), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 48)


# ---------- evidence ----------


func _shot(tag: String) -> void:
	if not args.has("shots"):
		return
	# frame_post_draw never fired in this setup; two process frames guarantee a drawn frame
	await get_tree().process_frame
	await get_tree().process_frame
	DirAccess.make_dir_recursive_absolute(args["shots"])
	var path: String = args["shots"] + "/" + tag + ".png"
	get_viewport().get_texture().get_image().save_png(path)
	_ev("shot", {"path": path})


func _proc_kb(key: String) -> int:
	# procfs files report length 0, so read line by line instead of get_file_as_string
	var f := FileAccess.open("/proc/self/status", FileAccess.READ)
	while f != null and not f.eof_reached():
		var line := f.get_line()
		if line.begins_with(key):
			return int(line.split(":")[1].strip_edges().split(" ")[0])
	return -1


func _cpu_s() -> float:
	var f := FileAccess.open("/proc/self/stat", FileAccess.READ)
	var line := f.get_line()
	var p := line.substr(line.rfind(")") + 2).split(" ")
	return (int(p[11]) + int(p[12])) / 100.0


func _pct(sorted: PackedFloat32Array, q: float) -> float:
	return sorted[mini(int(q * sorted.size()), sorted.size() - 1)] * 1000.0 if sorted.size() > 0 else -1.0


func _finish() -> void:
	stop_flag = true
	if thread != null:
		thread.wait_to_finish()
	var s := deltas.duplicate()
	s.sort()
	var mean := 0.0
	var over20 := 0
	for d in deltas:
		mean += d
		if d > 0.020:
			over20 += 1
	var dets := det_us.duplicate()
	dets.sort()
	var out := {
		"godot": Engine.get_version_info()["string"],
		"adapter": RenderingServer.get_video_adapter_name(),
		"adapter_vendor": RenderingServer.get_video_adapter_vendor(),
		"rendering_method": RenderingServer.get_current_rendering_method(),
		"display_driver": DisplayServer.get_name(),
		"window_size": [get_window().size.x, get_window().size.y],
		"frames":
		{
			"n": deltas.size(),
			"mean_ms": mean / maxi(deltas.size(), 1) * 1000.0,
			"p50_ms": _pct(s, 0.5),
			"p95_ms": _pct(s, 0.95),
			"p99_ms": _pct(s, 0.99),
			"max_ms": _pct(s, 1.0),
			"over_20ms": over20,
		},
		"capture":
		{
			"frames_total": cap_frames_total,
			"discarded_frames": cap.get_discarded_frames(),
			"discarded_after_1s": cap.get_discarded_frames() - maxi(discarded_base, 0),
			"buffer_length_frames": cap.get_buffer_length_frames(),
		},
		"pitch":
		{
			"detections": det_us.size(),
			"detect_us_p50": dets[dets.size() / 2] if dets.size() > 0 else -1,
			"detect_us_max": dets[dets.size() - 1] if dets.size() > 0 else -1,
			"hit_frames": hit_frames,
			"note_frames": note_frames,
			"song_len_s": song_len,
			"series": pitch_series,
		},
		"rss_peak_kb": _proc_kb("VmHWM"),
		"cpu_s": _cpu_s(),
		"events": events,
	}
	if args.has("out"):
		var f := FileAccess.open(args["out"], FileAccess.WRITE)
		f.store_string(JSON.stringify(out))
		f.close()
	get_tree().quit()
