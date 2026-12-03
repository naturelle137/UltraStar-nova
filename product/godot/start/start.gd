# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Start screen (UID-S1, UID-L2): brand logo and a wave line that follows the microphone level.
# The line is drawn in code (no imported art besides the logo from assets/brand/, linked as
# logo-stacked-dark.png); without a microphone it idles flat and only the confirm hint shows.
# Owns no logic: the level and the capture come from the Rust core (UsnApp.level).
extends VBoxContainer

const KEY_HINT_SING := "START_HINT_SING"
const KEY_HINT_CONFIRM := "START_HINT_CONFIRM"
const LOGO := "res://start/logo-stacked-dark.png"
const LOGO_WIDTH := 320.0
const POINTS := 96
const WIDTH := 560.0
const HEIGHT := 90.0
const SMOOTH := 0.25  # per-frame share of the new level (fast rise and fall, no flicker)

var level := 0.0
var phase := 0.0
var logo := TextureRect.new()
var wave := Control.new()
var hint := Label.new()


func _ready() -> void:
	alignment = BoxContainer.ALIGNMENT_CENTER
	var tex := load(LOGO) as Texture2D
	logo.texture = tex
	logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	if tex != null:
		logo.custom_minimum_size = Vector2(LOGO_WIDTH, LOGO_WIDTH * tex.get_height() / tex.get_width())
	logo.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	wave.custom_minimum_size = Vector2(WIDTH, HEIGHT)
	wave.draw.connect(_draw_wave)
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	for n in [logo, wave, hint]:
		add_child(n)


## Per rendered frame: `raw` is the RMS of the newest capture samples (0 = silence or no
## microphone), `listening` tells whether a capture is running.
func show_state(raw: float, listening: bool, delta: float) -> void:
	# RMS of speech and singing sits far below 1; the root lifts quiet input into view
	var target := clampf(sqrt(raw) * 1.6, 0.0, 1.0) if listening else 0.0
	level = lerpf(level, target, SMOOTH)
	phase += delta * (2.0 + 6.0 * level)
	hint.text = tr(KEY_HINT_SING if listening else KEY_HINT_CONFIRM)
	wave.queue_redraw()


func _draw_wave() -> void:
	var pts := PackedVector2Array()
	var mid := HEIGHT * 0.5
	for i in POINTS:
		var x := float(i) / (POINTS - 1)
		var envelope := sin(x * PI)  # the line ends flat on both sides
		var y := mid + sin(x * 14.0 - phase) * level * envelope * mid * 0.9
		pts.append(Vector2(x * WIDTH, y))
	# UID-L3: outer glow in the element colour, outline, lit core in the lighter tone
	wave.draw_polyline(pts, Color(Komet.ACCENT, 0.18), 12.0, true)
	wave.draw_polyline(pts, Komet.ACCENT, 4.0, true)
	wave.draw_polyline(pts, Komet.ACCENT_LIGHT, 1.5, true)
