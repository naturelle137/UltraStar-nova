# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Button hints at the bottom right of a screen: a glyph per action and a short label. Glyphs follow
# the last used input: controller buttons (A, B, X, Y, LB/RB, Start) or keyboard keys. Labels are
# catalogue ids (DR-IF15).
class_name ControllerHints
extends Control

const PAD := {"accept": "A", "cancel": "B", "search": "X", "sort": "Y", "page": "LB RB", "pause": "Start",
	"rescan": "Select", "dequeue": "Start", "filter": "KEYCAP_R3", "collections": "KEYCAP_GUIDE",
	"next-singer": "KEYCAP_L3", "players": "KEYCAP_LT", "surprise": "KEYCAP_RS_UP",
	"vertical": "▲▼", "open": "▶ / A", "change": "◀▶ / A", "back-column": "B / ◀"}
const KEYS := {"accept": "Enter", "cancel": "Esc", "search": "X", "sort": "Tab", "page": "PgUp PgDn", "pause": "Esc",
	"rescan": "KEYCAP_F5", "dequeue": "KEYCAP_DELETE", "filter": "KEYCAP_F6", "collections": "KEYCAP_F8",
	"next-singer": "KEYCAP_F2", "players": "KEYCAP_F3", "surprise": "KEYCAP_F9",
	"vertical": "▲▼", "open": "▶ / Enter", "change": "◀▶ / Enter", "back-column": "Esc / ◀"}
const HEIGHT := 46.0
const GAP := 40.0
const FONT_SIZE := 30
const MIN_SCALE := 0.7

var hints: Array = []  # [action, catalogue id]
var pad := false:
	set(v):
		pad = v
		queue_redraw()
var left := false  # drawn from the left edge instead of the right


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


# Catalogue id or glyph of an action for the last used input.
func key_cap(action: String) -> String:
	return (PAD if pad else KEYS).get(action, "?")


func show_hints(h: Array) -> void:
	if h == hints:
		return
	hints = h
	queue_redraw()


# Width of all hints at scale `k` (glyphs, labels and the gaps between them).
func _width(k: float) -> float:
	var font := Komet.text_font(700)
	var fs := int(FONT_SIZE * k)
	var w := 0.0
	for h in hints:
		var cap := tr(key_cap(h[0]))
		w += font.get_string_size(tr(h[1]), HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x + 14.0 * k + GAP * k \
			+ maxf(HEIGHT * k, Komet.title_font(800).get_string_size(cap, HORIZONTAL_ALIGNMENT_LEFT, -1, int(HEIGHT * k * 0.5)).x + HEIGHT * k * 0.6)
	return w - GAP * k


# The scale at which the hints fit the box (1 when they do, never below MIN_SCALE): a longer row shrinks
# instead of running into the hints on the left.
func fit_scale() -> float:
	var k := 1.0
	while k > MIN_SCALE and _width(k) > size.x:
		k -= 0.02
	return maxf(k, MIN_SCALE)


func _draw() -> void:
	var font := Komet.text_font(700)
	var k := fit_scale()
	var fs := int(FONT_SIZE * k)
	var height := HEIGHT * k
	var x := size.x
	if left:
		x = _width(k)
	var y := size.y * 0.5
	for i in range(hints.size() - 1, -1, -1):
		var label := tr(hints[i][1])
		var tw := font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		x -= tw
		Komet.shadow_text(self, font, Vector2(x, y + fs * 0.36), label, fs, Komet.TEXT_FOCUS)
		var g: String = tr(key_cap(hints[i][0]))  # key caps that differ per locale are ids
		var gw := Komet.title_font(800).get_string_size(g, HORIZONTAL_ALIGNMENT_LEFT, -1, int(height * 0.5)).x
		x -= 14.0 * k + maxf(height, gw + height * 0.6)
		Komet.glyph(self, Vector2(x, y), g, height)
		x -= GAP * k
