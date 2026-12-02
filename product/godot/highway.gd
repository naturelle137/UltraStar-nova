# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Play screen (UID-S4): note highway on top, large current line with syllable fill and the next
# line below. Presentation only: everything comes from the timeline frame (Rust, usn-timeline);
# lyrics are song data, the screen carries no other text. Layout follows the control's size.
extends Control

const ROWS := 28  # visible pitch rows (classic row 0 = C4), centred on the song's rows
var glow := Komet.Glow.FULL
var singers: Array = []

var frame := {}
var pitch := {}
var current := Label.new()
var current_fill := Label.new()
var fill_clip := Control.new()
var next_line := Label.new()
var score := Label.new()
var row_mid := 0.0


func _ready() -> void:
	clip_contents = true
	fill_clip.clip_contents = true
	fill_clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	current_fill.add_theme_color_override("font_color", Komet.SINGER_LIGHT)
	current.add_theme_color_override("font_color", Komet.TEXT)
	next_line.add_theme_color_override("font_color", Komet.TEXT)
	for l in [current, current_fill, next_line]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(current)
	add_child(fill_clip)
	fill_clip.add_child(current_fill)
	add_child(next_line)
	score.text = tr("PLAY_SCORE_UNAVAILABLE")
	score.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	add_child(score)
	resized.connect(_layout)
	_layout()


func show_frame(f: Dictionary) -> void:
	frame = f
	var line = f.get("line")
	var nxt = f.get("next_line")
	current.text = line["text"] if line else String()
	_fit(current, int(clampf(size.y * 0.085, 18.0, 64.0)))
	current_fill.text = current.text
	next_line.text = nxt["text"] if nxt else String()
	_fit(next_line, int(clampf(size.y * 0.05, 12.0, 36.0)))
	current_fill.add_theme_font_size_override("font_size", current.get_theme_font_size("font_size"))
	var syllable = f.get("syllable")
	var font := current.get_theme_font("font")
	var font_size := current.get_theme_font_size("font_size")
	var total := font.get_string_size(current.text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
	var filled := font.get_string_size(str(f.get("sung_prefix", "")), HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
	if syllable:
		var prefix: String = syllable.get("prefix", "")
		filled = font.get_string_size(prefix, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
		filled += font.get_string_size(syllable["text"], HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x * float(f.get("sung_fraction", 0.0))
	fill_clip.size.x = clampf((size.x - total) / 2.0 + filled, 0.0, size.x) if line else 0.0
	queue_redraw()


# Live pitch (DR-IF07 frame from the Rust core): drawn on the sing line at its note row, folded
# by whole octaves to the closest row of the notes, since voices sing in their own octave.
func show_pitch(p: Dictionary) -> void:
	pitch = p
	queue_redraw()


func clear() -> void:
	frame = {}
	pitch = {}
	current.text = String()
	current_fill.text = String()
	next_line.text = String()
	queue_redraw()


func _layout() -> void:
	var h := size.y
	score.position = Vector2(size.x * 0.65, h * 0.86)
	score.size = Vector2(size.x * 0.3, h * 0.05)
	var big := int(clampf(h * 0.085, 18.0, 64.0))
	var small := int(clampf(h * 0.05, 12.0, 36.0))
	for l in [current, current_fill]:
		l.add_theme_font_size_override("font_size", big)
		l.position = Vector2.ZERO
		l.size = Vector2(size.x, big * 1.5)
	current.position = Vector2(0, h * 0.62)
	fill_clip.position = current.position
	fill_clip.size = Vector2(0, big * 1.5)
	next_line.add_theme_font_size_override("font_size", small)
	next_line.position = Vector2(0, h * 0.62 + big * 1.6)
	next_line.size = Vector2(size.x, small * 1.5)


func _fit(label: Label, maximum: int) -> void:
	var font := label.get_theme_font("font")
	var n := maximum
	while n > 12 and font.get_string_size(label.text, HORIZONTAL_ALIGNMENT_LEFT, -1, n).x > size.x * 0.94:
		n -= 1
	label.add_theme_font_size_override("font_size", n)


func _draw() -> void:
	var w := size.x
	var h := size.y
	var top := h * 0.05
	var area := h * 0.5
	draw_rect(Rect2(0, top, w, area), Komet.FILL)
	if not frame.is_empty():
		var duration := float(frame.get("song_duration_s", 0.0))
		var progress := clampf(float(frame.get("time_s", 0.0)) / duration, 0.0, 1.0) if duration > 0.0 else 0.0
		draw_rect(Rect2(w * 0.05, h * 0.94, w * 0.9, 3.0), Komet.FILL)
		draw_rect(Rect2(w * 0.05, h * 0.94, w * 0.9 * progress, 3.0), Komet.ACCENT)
	var sing_x := w * 0.18
	draw_line(Vector2(sing_x, top), Vector2(sing_x, top + area), Komet.TEXT, 2.0)
	if frame.is_empty():
		return
	var notes: Array = frame.get("notes", [])
	var lo := 0
	var hi := 0
	if not notes.is_empty():
		lo = notes[0]["row"]
		hi = lo
		for n in notes:
			lo = mini(lo, int(n["row"]))
			hi = maxi(hi, int(n["row"]))
		row_mid = (lo + hi) / 2.0
	var row_h := area / ROWS
	var span := w - sing_x - 8.0
	_draw_pitch(sing_x, top, area, row_h, notes.is_empty())
	for n in notes:
		var x0 := sing_x + float(n["x"]) * span
		var x1 := x0 + float(n["width"]) * span
		x0 = maxf(x0, sing_x)  # a note being sung is cut at the sing line
		if x1 <= x0:
			continue
		var y := top + area / 2.0 - (float(n["row"]) - row_mid) * row_h - row_h / 2.0
		var singer: Dictionary = singers[0] if not singers.is_empty() else {"track": 0, "color": Komet.ACCENT, "light": Komet.SINGER_LIGHT}
		for candidate in singers:
			if candidate.get("track") == frame.get("voice", 0):
				singer = candidate
				break
		var kind: String = n["kind"]
		var col: Color = singer["color"]
		if kind == "golden": col = Komet.GOLD
		elif kind == "freestyle": col = Komet.FREESTYLE
		elif kind == "rap": col = Komet.RAP
		elif kind == "rap-golden": col = Komet.RAP_GOLD
		var r := Rect2(x0, y, maxf(x1 - x0, 3.0), row_h * 0.8)
		if glow == Komet.Glow.FULL:
			for k in range(1, 5):
				draw_rect(r.grow(k * 2.0), Color(col, 0.2 / k), false, 2.0)
		var tube := StyleBoxFlat.new()
		tube.bg_color = singer["light"] if n["active"] and kind == "normal" else (col if n["active"] else Komet.FILL)
		tube.border_color = col
		tube.set_border_width_all(2)
		tube.set_corner_radius_all(int(r.size.y / 2.0))
		draw_style_box(tube, r)
		if kind == "golden" or kind == "rap-golden":
			_spark(r.get_center(), col)


func _draw_pitch(sing_x: float, top: float, area: float, row_h: float, no_notes: bool) -> void:
	if pitch.is_empty() or not pitch.get("voiced", false) or pitch.get("midi") == null:
		return
	var row := float(pitch["midi"]) - 60.0
	if not no_notes:
		row -= 12.0 * roundf((row - row_mid) / 12.0)
	var y := top + area / 2.0 - (row - row_mid) * row_h
	y = clampf(y, top, top + area)
	var radius := row_h * (0.4 + 0.6 * float(pitch.get("confidence", 0.0)))
	var center := Vector2(sing_x, y)
	if glow == Komet.Glow.FULL:
		draw_circle(center, maxf(radius, 3.0) * 2.0, Color(Komet.ACCENT, 0.25))
	draw_circle(center, maxf(radius, 3.0), Komet.ACCENT)
	draw_circle(center, maxf(radius * 0.5, 1.5), Komet.TEXT_FOCUS)


func _spark(center: Vector2, color: Color) -> void:
	var points := PackedVector2Array()
	for k in 8:
		var angle := k * PI / 4.0
		var radius := 7.0 if k % 2 == 0 else 2.0
		points.append(center + Vector2(cos(angle), sin(angle)) * radius)
	draw_colored_polygon(points, color)
