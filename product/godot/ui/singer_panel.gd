# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Who sings next, in the header of the song selection (UID-S5): avatar, shape and name in the
# player colour, with the button that passes the turn. Only shown when players take turns.
extends Control

const KEY_NEXT := "SINGER_NEXT"
const KEY_CHANGE := "HINTS_CHANGE"

var singer := {}
var glyph := ""
var glow := Komet.Glow.FULL


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func show_state(s: Dictionary, button: String, level: int) -> void:
	singer = s
	glyph = button
	glow = level
	queue_redraw()


func _draw() -> void:
	if singer.is_empty():
		return
	var look: Array = Komet.player(str(singer["colour"]))
	Komet.box(self, Rect2(Vector2.ZERO, size), Color(look[0], 0.8), size.y * 0.5, 2.5, glow, Komet.PANEL, 18.0)
	var font := Komet.text_font(700)
	var label := tr(KEY_CHANGE)
	var lw := font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, 26).x
	var gw := maxf(40.0, Komet.title_font(800).get_string_size(glyph, HORIZONTAL_ALIGNMENT_LEFT, -1, 20).x + 24.0)
	var hint_x := size.x - lw - gw - 48.0
	Komet.singer(self, singer, Rect2(10.0, 8.0, hint_x - 30.0, size.y - 16.0), glow, tr(KEY_NEXT))
	Komet.glyph(self, Vector2(hint_x, size.y * 0.5), glyph, 40.0)
	Komet.shadow_text(self, font, Vector2(hint_x + gw + 12.0, size.y * 0.5 + 9.0), label, 26, Komet.TEXT_FOCUS)
