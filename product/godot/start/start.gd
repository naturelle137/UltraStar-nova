# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Start screen (UID-S1, UID-L2): the brand logo in its light, a full-width wave line that follows
# the microphone level, the call to sing a note or press confirm, and the microphone state. The
# logo is assets/brand/logo-horizontal-dark.png (linked); everything else is drawn in code. Owns no
# logic: the level and the capture come from the Rust core (UsnApp.level, UsnApp.listening).
extends Control

const KEY_HINT_SING := "START_HINT_SING"
const KEY_HINT_CONFIRM := "START_HINT_CONFIRM"
const KEY_CALL_SING := "START_CALL_SING"
const KEY_CALL_PRESS := "START_CALL_PRESS"
const KEY_OR_PRESS := "START_OR_PRESS"
const KEY_MIC_READY := "START_MIC_READY"
const KEY_MIC_NONE := "START_MIC_NONE"
const LOGO := "res://start/logo-horizontal-dark.png"
const POINTS := 160
const SMOOTH := 0.25  # per-frame share of the new level (fast rise and fall, no flicker)

var level := 0.0
var phase := 0.0
var listening := false
var glow := Komet.Glow.FULL
var logo: Texture2D
var hint := Label.new()  # the full sentence, for screen readers and tests; the view draws its parts
var _time := 0.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	logo = load(LOGO) as Texture2D
	hint.visible = false
	add_child(hint)


## Per rendered frame: `raw` is the RMS of the newest capture samples (0 = silence or no
## microphone), `is_listening` tells whether a capture is running.
func show_state(raw: float, is_listening: bool, delta: float) -> void:
	# RMS of speech and singing sits far below 1; the root lifts quiet input into view
	var target := clampf(sqrt(raw) * 1.6, 0.0, 1.0) if is_listening else 0.0
	level = lerpf(level, target, SMOOTH)
	listening = is_listening
	_time += delta
	phase += delta * (1.6 + 6.0 * level)
	hint.text = tr(KEY_HINT_SING if listening else KEY_HINT_CONFIRM)
	queue_redraw()


func _draw() -> void:
	var w := size.x
	var h := size.y
	if logo != null:
		var lw := minf(w * 0.6, 1160.0)
		var lh := lw * logo.get_height() / logo.get_width()
		var c := Vector2(w * 0.5, h * 0.3)
		Komet.halo(self, c, lw * 0.42, Color(Komet.ACCENT, 0.7), glow)
		draw_texture_rect(logo, Rect2(c - Vector2(lw, lh) * 0.5, Vector2(lw, lh)), false)
	_wave(h * 0.64, w, h * 0.13)
	var title := Komet.title_font(820)
	var call := tr(KEY_CALL_SING if listening else KEY_CALL_PRESS)
	var pulse := 0.5 + 0.5 * sin(_time * 2.4)
	Komet.glow_text(self, title, Vector2(0, h * 0.84), call, 76, Komet.TEXT_FOCUS,
		Color(Komet.ACCENT, 0.4 + 0.4 * pulse), glow, HORIZONTAL_ALIGNMENT_CENTER, w)
	if listening:
		var text := Komet.text_font(700)
		var sub := tr(KEY_OR_PRESS)
		var sw := text.get_string_size(sub, HORIZONTAL_ALIGNMENT_LEFT, -1, 34).x
		var total := sw + 16.0 + 46.0
		var x := (w - total) * 0.5
		Komet.draw(self, text, Vector2(x, h * 0.84 + 62.0), sub, HORIZONTAL_ALIGNMENT_LEFT, -1, 34, Color(Komet.TEXT, 0.85))
		Komet.glyph(self, Vector2(x + sw + 16.0, h * 0.84 + 50.0), "A", 46.0)
	var mic := tr(KEY_MIC_READY if listening else KEY_MIC_NONE)
	var mf := Komet.text_font(700)
	var mw := mf.get_string_size(mic, HORIZONTAL_ALIGNMENT_LEFT, -1, 28).x
	var col := Komet.ACCENT_SOFT if listening else Komet.TEXT_MUTED
	Komet.draw(self, mf, Vector2(w - 60.0 - mw, h - 44.0), mic, HORIZONTAL_ALIGNMENT_LEFT, -1, 28, col)
	Komet.icon(self, "mic", Vector2(w - 60.0 - mw - 26.0, h - 54.0), 30.0, col, 3.0)


# The wave line spans the screen; its swing follows the level, an idle breath keeps it alive.
func _wave(mid: float, w: float, amp: float) -> void:
	var pts := PackedVector2Array()
	var idle := 0.12 + 0.05 * sin(_time * 1.3)
	var swing := maxf(level, idle)
	for i in POINTS:
		var x := float(i) / (POINTS - 1)
		var envelope := pow(sin(x * PI), 3.0)  # flat towards both edges
		var y := mid + sin(x * 26.0 - phase) * swing * envelope * amp + sin(x * 3.0 + _time * 0.5) * 6.0
		pts.append(Vector2(x * w, y))
	Komet.neon_line(self, pts, Komet.ACCENT, Komet.ACCENT_LIGHT, 4.0, glow)
