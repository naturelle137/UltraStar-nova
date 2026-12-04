# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Neon focus list (UID-L2, UID-L3, UID-F2): entries are dark-filled rounded boxes; the focused
# entry carries a turquoise outline, outer glow and a four-point spark. Outline, thick stroke
# and spark make focus visible without colour alone. A blocked entry (not ready, DR-IF03) is
# dimmed and carries a struck ring at its right end. A list with `covers` shows one in front of
# each entry (null: placeholder, UID-S3). Drawn in code, no imported art.
class_name FocusList
extends Control

const ROW_HEIGHT := 52.0
const GAP := 10.0
const PAD := 18.0
const SPARK_R := 13.0
const MARK_R := 9.0
const MAX_FONT := 24
const MIN_FONT := 12

var entries := PackedStringArray()
var focus := 0
var row_height := ROW_HEIGHT
var gap := GAP
var min_width := 520.0
var blocked := PackedByteArray()
var suffixes := PackedStringArray()
var covers: Array = []  # one Texture2D or null per entry; empty for a list without covers
var glow := Komet.Glow.FULL:
	set(v):
		glow = v
		queue_redraw()


func _init() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS


func set_entries(texts: PackedStringArray, focused: int) -> void:
	entries = texts
	focus = focused
	custom_minimum_size = Vector2(min_width, texts.size() * (row_height + gap))
	queue_redraw()


func entry_rect(i: int) -> Rect2:
	return Rect2(0, i * (row_height + gap), maxf(size.x, custom_minimum_size.x), row_height)


func is_blocked(i: int) -> bool:
	return i < blocked.size() and blocked[i] == 1


# Width taken by the cover in front of an entry.
func cover_room() -> float:
	return 0.0 if covers.is_empty() else row_height - 4.0 + PAD


func text_room(i: int) -> float:
	var mark := 2.0 * MARK_R + PAD if is_blocked(i) else 0.0
	return maxf(size.x, custom_minimum_size.x) - 2.0 * PAD - 2.0 * SPARK_R - PAD - mark - cover_room()


# Largest font size (<= MAX_FONT) at which the entry fits its box; MIN_FONT if none does.
func fitted_font_size(i: int) -> int:
	var font := ThemeDB.fallback_font
	for s in range(MAX_FONT, MIN_FONT - 1, -1):
		if font.get_string_size(entries[i] + (suffixes[i] if i < suffixes.size() else ""), HORIZONTAL_ALIGNMENT_LEFT, -1, s).x <= text_room(i):
			return s
	return MIN_FONT


func fits(i: int) -> bool:
	var s := fitted_font_size(i)
	return ThemeDB.fallback_font.get_string_size(entries[i] + (suffixes[i] if i < suffixes.size() else ""), HORIZONTAL_ALIGNMENT_LEFT, -1, s).x <= text_room(i)


func _draw() -> void:
	var font := ThemeDB.fallback_font
	for i in entries.size():
		var r := entry_rect(i)
		var focused := i == focus
		if focused and glow == Komet.Glow.FULL:
			for k in range(1, 8):
				var c := Komet.ACCENT
				c.a = 0.45 / k
				draw_rect(r.grow(k * 2.0), c, false, 2.0)
		draw_rect(r, Komet.FILL if focused else Komet.BACKGROUND, true)
		var edge := Komet.ACCENT if focused else Color(Komet.ACCENT, 0.25)
		draw_rect(r, edge, false, 3.0 if focused else 1.0)
		var s := fitted_font_size(i)
		var base := r.position.y + r.size.y * 0.5 + font.get_ascent(s) * 0.35
		var x := r.position.x + PAD
		if focused:
			_spark(Vector2(x + SPARK_R, r.position.y + r.size.y * 0.5))
		x += 2.0 * SPARK_R + PAD
		if i < covers.size():
			CoverView.paint(self, Rect2(x, r.position.y + 2.0, r.size.y - 4.0, r.size.y - 4.0), covers[i])
			x += cover_room()
		var color := Komet.TEXT_FOCUS if focused else Komet.TEXT
		if is_blocked(i):
			_blocked_mark(Vector2(r.end.x - PAD - MARK_R, r.position.y + r.size.y * 0.5))
			color = Color(Komet.ACCENT_LIGHT, 0.8)
		var suffix := suffixes[i] if i < suffixes.size() else ""
		var suffix_width := minf(text_room(i), font.get_string_size(suffix, HORIZONTAL_ALIGNMENT_LEFT, -1, s).x)
		var name_width := text_room(i) - suffix_width
		draw_string(font, Vector2(x, base), entries[i], HORIZONTAL_ALIGNMENT_LEFT, name_width, s, color)
		if not suffix.is_empty():
			draw_string(font, Vector2(x + name_width, base), suffix, HORIZONTAL_ALIGNMENT_LEFT, suffix_width, s, color)


# Struck ring: the shape marks a song that cannot be played, without relying on colour.
func _blocked_mark(c: Vector2) -> void:
	var d := Vector2(1, -1).normalized() * MARK_R
	draw_arc(c, MARK_R, 0.0, TAU, 32, Komet.ACCENT_LIGHT, 2.0, true)
	draw_line(c - d, c + d, Komet.ACCENT_LIGHT, 2.0, true)


func _spark(c: Vector2) -> void:
	var pts := PackedVector2Array()
	for k in 8:
		var a := k * PI / 4.0 - PI / 2.0
		var rad := SPARK_R if k % 2 == 0 else SPARK_R * 0.25
		pts.append(c + Vector2(cos(a), sin(a)) * rad)
	draw_colored_polygon(pts, Komet.ACCENT_LIGHT)
	pts.append(pts[0])
	draw_polyline(pts, Komet.ACCENT, 1.5)
