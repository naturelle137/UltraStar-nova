# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Neon focus list (UID-L2, UID-L3, UID-F2): entries are rounded glass rows; the focused entry
# carries a turquoise outline, outer glow, brighter text and a four-point spark. Outline, stroke
# and spark make focus visible without colour alone. A blocked entry (not ready, DR-IF03) is
# dimmed and carries a struck ring at its right end. With `split_values` an entry "Label: value"
# shows the value right-aligned in the accent; `icons` puts a line icon in front. A list with
# `covers` shows one in front of each entry (null: placeholder, UID-S3). Drawn in code.
class_name FocusList
extends Control

const ROW_HEIGHT := 68.0
const GAP := 12.0
const PAD := 26.0
const SPARK_R := 15.0
const MARK_R := 11.0
const MAX_FONT := 34
const MIN_FONT := 14

var entries := PackedStringArray()
var focus := 0
var row_height := ROW_HEIGHT
var gap := GAP
var min_width := 520.0
var blocked := PackedByteArray()
var suffixes := PackedStringArray()
var icons := PackedStringArray()  # one line icon id (Komet.icon) per entry, or empty
var split_values := false
var covers: Array = []  # one Texture2D or null per entry; empty for a list without covers
var glow := Komet.Glow.FULL:
	set(v):
		glow = v
		queue_redraw()
var _anim := -1.0  # focus position, animated


func _init() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS


func _process(delta: float) -> void:
	if not is_visible_in_tree() or _anim == focus:
		return
	_anim = focus if _anim < 0.0 or absf(_anim - focus) < 0.01 else lerpf(_anim, focus, minf(1.0, delta * 18.0))
	queue_redraw()


func font() -> Font:
	return Komet.text_font(800)


func set_entries(texts: PackedStringArray, focused: int) -> void:
	if not is_visible_in_tree() or _anim < 0.0:
		_anim = focused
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
	return 0.0 if covers.is_empty() else row_height - 8.0 + PAD * 0.6


func icon_room(i: int) -> float:
	return row_height * 0.5 + PAD * 0.6 if i < icons.size() and icons[i] != "" else 0.0


func text_room(i: int) -> float:
	var mark := 2.0 * MARK_R + PAD if is_blocked(i) else 0.0
	return maxf(size.x, custom_minimum_size.x) - 2.0 * PAD - 2.0 * SPARK_R - PAD * 0.6 - mark - cover_room() - icon_room(i)


func _full(i: int) -> String:
	return entries[i] + (suffixes[i] if i < suffixes.size() else "")


# Largest font size (<= MAX_FONT) at which the entry fits its box; MIN_FONT if none does.
func fitted_font_size(i: int) -> int:
	var f := font()
	var top := mini(MAX_FONT, int(row_height * 0.5))
	for s in range(top, MIN_FONT - 1, -1):
		if f.get_string_size(_full(i), HORIZONTAL_ALIGNMENT_LEFT, -1, s).x <= text_room(i):
			return s
	return MIN_FONT


func fits(i: int) -> bool:
	var s := fitted_font_size(i)
	return font().get_string_size(_full(i), HORIZONTAL_ALIGNMENT_LEFT, -1, s).x <= text_room(i)


func _draw() -> void:
	var f := font()
	for i in entries.size():
		var r := entry_rect(i)
		var w := clampf(1.0 - absf(i - _anim), 0.0, 1.0)
		var focused := i == focus
		Komet.box(self, r, Color(Komet.ACCENT, 0.18 + 0.82 * w), r.size.y * 0.5, 1.5 + 2.0 * w,
			glow if w > 0.5 else Komet.Glow.REDUCED, Color(Komet.FILL, 0.55 + 0.4 * w), 20.0)
		var s := fitted_font_size(i)
		var base := r.position.y + r.size.y * 0.5 + f.get_ascent(s) * 0.36
		var x := r.position.x + PAD
		if w > 0.02:
			Komet.spark(self, Vector2(x + SPARK_R, r.position.y + r.size.y * 0.5), SPARK_R * (0.5 + 0.5 * w),
				Color(Komet.ACCENT, w), Color(1, 1, 1, w), glow)
		x += 2.0 * SPARK_R + PAD * 0.6
		if i < covers.size():
			CoverView.paint(self, Rect2(x, r.position.y + 4.0, r.size.y - 8.0, r.size.y - 8.0), covers[i])
			x += cover_room()
		var color := Komet.TEXT.lerp(Komet.TEXT_FOCUS, w)
		if i < icons.size() and icons[i] != "":
			Komet.icon(self, icons[i], Vector2(x + row_height * 0.25, r.position.y + r.size.y * 0.5), row_height * 0.42,
				Komet.ACCENT_LIGHT.lerp(Komet.ACCENT, w), 3.0)
			x += icon_room(i)
		if is_blocked(i):
			_blocked_mark(Vector2(r.end.x - PAD - MARK_R, r.position.y + r.size.y * 0.5))
			color = Color(Komet.ACCENT_LIGHT, 0.75)
		var room := text_room(i)
		var at := entries[i].find(": ")
		if split_values and at > 0:
			var label := entries[i].substr(0, at)
			var value := entries[i].substr(at + 2)
			var vw := minf(room * 0.62, f.get_string_size(value, HORIZONTAL_ALIGNMENT_LEFT, -1, s).x)
			Komet.draw(self, f, Vector2(x, base), label, HORIZONTAL_ALIGNMENT_LEFT, room - vw - 16.0, s, color)
			Komet.draw(self, f, Vector2(x + room - vw, base), value, HORIZONTAL_ALIGNMENT_RIGHT, vw, s,
				Komet.ACCENT_SOFT.lerp(Komet.ACCENT_LIGHT, w))
			continue
		var suffix := suffixes[i] if i < suffixes.size() else ""
		var suffix_width := minf(room, f.get_string_size(suffix, HORIZONTAL_ALIGNMENT_LEFT, -1, s).x)
		var name_width := room - suffix_width
		Komet.draw(self, f, Vector2(x, base), entries[i], HORIZONTAL_ALIGNMENT_LEFT, name_width, s, color)
		if not suffix.is_empty():
			Komet.draw(self, f, Vector2(x + name_width, base), suffix, HORIZONTAL_ALIGNMENT_LEFT, suffix_width, s, Komet.ACCENT_SOFT)


# Struck ring: the shape marks a song that cannot be played, without relying on colour.
func _blocked_mark(c: Vector2) -> void:
	var d := Vector2(1, -1).normalized() * MARK_R
	draw_arc(c, MARK_R, 0.0, TAU, 32, Komet.ACCENT_LIGHT, 2.5, true)
	draw_line(c - d, c + d, Komet.ACCENT_LIGHT, 2.5, true)
