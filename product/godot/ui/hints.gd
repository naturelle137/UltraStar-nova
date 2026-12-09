# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Button hints at the bottom right of a screen: a glyph per action and a short label. Glyphs follow
# the last used input: controller buttons (A, B, X, Y, LB/RB, Start) or keyboard keys. Labels are
# catalogue ids (DR-IF15).
class_name ControllerHints
extends Control

const PAD := {"accept": "A", "cancel": "B", "search": "X", "sort": "Y", "page": "LB RB", "pause": "Start",
	"rescan": "Select", "dequeue": "Start", "filter": "KEYCAP_R3"}
const KEYS := {"accept": "Enter", "cancel": "Esc", "search": "X", "sort": "Tab", "page": "PgUp PgDn", "pause": "Esc",
	"rescan": "KEYCAP_F5", "dequeue": "KEYCAP_DELETE", "filter": "KEYCAP_F6"}
const HEIGHT := 46.0
const GAP := 40.0
const FONT_SIZE := 30

var hints: Array = []  # [action, catalogue id]
var pad := false


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_process_input(true)


func _input(event: InputEvent) -> void:
	var was := pad
	if event is InputEventJoypadButton or event is InputEventJoypadMotion:
		pad = true
	elif event is InputEventKey:
		pad = false
	if was != pad:
		queue_redraw()


func show_hints(h: Array) -> void:
	if h == hints:
		return
	hints = h
	queue_redraw()


func _draw() -> void:
	var font := Komet.text_font(700)
	var x := size.x
	var y := size.y * 0.5
	for i in range(hints.size() - 1, -1, -1):
		var label := tr(hints[i][1])
		var tw := font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, FONT_SIZE).x
		x -= tw
		Komet.shadow_text(self, font, Vector2(x, y + FONT_SIZE * 0.36), label, FONT_SIZE, Komet.TEXT_FOCUS)
		var g: String = tr((PAD if pad else KEYS).get(hints[i][0], "?"))  # key caps that differ per locale are ids
		var gw := Komet.title_font(800).get_string_size(g, HORIZONTAL_ALIGNMENT_LEFT, -1, int(HEIGHT * 0.5)).x
		x -= 14.0 + maxf(HEIGHT, gw + HEIGHT * 0.6)
		Komet.glyph(self, Vector2(x, y), g, HEIGHT)
		x -= GAP
