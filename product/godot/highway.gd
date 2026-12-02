# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Play screen (UID-S4): note highway on top, large current line with syllable fill and the next
# line below. Presentation only: everything comes from the timeline frame (Rust, usn-timeline);
# lyrics are song data, the screen carries no other text. Layout follows the control's size.
extends Control

const ROWS := 28  # visible pitch rows (classic row 0 = C4), centred on the song's rows
const COLORS := {
	"normal": Color(0.35, 0.65, 1.0), "golden": Color(1.0, 0.85, 0.2),
	"freestyle": Color(0.6, 0.6, 0.65), "rap": Color(0.75, 0.5, 1.0), "rap-golden": Color(1.0, 0.7, 0.3),
}
const COLOR_ACTIVE := Color(1, 1, 1)
const COLOR_SUNG := Color(1.0, 0.85, 0.2)
const COLOR_DIM := Color(0.75, 0.75, 0.85)
const COLOR_LINE := Color(1, 1, 1, 0.55)
const BAR := Color(1, 1, 1, 0.12)

const COLOR_PITCH := Color(0.3, 1.0, 0.5)

var frame := {}
var pitch := {}
var current := Label.new()
var current_fill := Label.new()
var fill_clip := Control.new()
var next_line := Label.new()
var row_mid := 0.0


func _ready() -> void:
	clip_contents = true
	fill_clip.clip_contents = true
	fill_clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	current_fill.add_theme_color_override("font_color", COLOR_SUNG)
	current.add_theme_color_override("font_color", COLOR_DIM)
	next_line.add_theme_color_override("font_color", COLOR_DIM)
	for l in [current, current_fill, next_line]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(current)
	add_child(fill_clip)
	fill_clip.add_child(current_fill)
	add_child(next_line)
	resized.connect(_layout)
	_layout()


func show_frame(f: Dictionary) -> void:
	frame = f
	var line = f.get("line")
	var nxt = f.get("next_line")
	current.text = line["text"] if line else String()
	current_fill.text = current.text
	next_line.text = nxt["text"] if nxt else String()
	var progress = f.get("line_progress")
	var width := size.x
	fill_clip.size.x = width * (progress if progress != null else 0.0)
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


func _draw() -> void:
	var w := size.x
	var h := size.y
	var top := h * 0.05
	var area := h * 0.5
	draw_rect(Rect2(0, top, w, area), BAR)
	var sing_x := w * 0.18
	draw_line(Vector2(sing_x, top), Vector2(sing_x, top + area), COLOR_LINE, 2.0)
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
		var col: Color = COLOR_ACTIVE if n["active"] else COLORS.get(n["kind"], COLORS["normal"])
		draw_rect(Rect2(x0, y, maxf(x1 - x0, 3.0), row_h * 0.8), col)


func _draw_pitch(sing_x: float, top: float, area: float, row_h: float, no_notes: bool) -> void:
	if pitch.is_empty() or not pitch.get("voiced", false) or pitch.get("midi") == null:
		return
	var row := float(pitch["midi"]) - 60.0
	if not no_notes:
		row -= 12.0 * roundf((row - row_mid) / 12.0)
	var y := top + area / 2.0 - (row - row_mid) * row_h
	y = clampf(y, top, top + area)
	var radius := row_h * (0.4 + 0.6 * float(pitch.get("confidence", 0.0)))
	draw_circle(Vector2(sing_x, y), maxf(radius, 3.0), COLOR_PITCH)
