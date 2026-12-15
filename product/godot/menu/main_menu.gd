# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Main menu (UID-S2, UID-L2): entries along the comet tail; the focused entry is large with icon,
# glow and a line of explanation, the comet head sits at its height. On the right the brand
# symbol floats in its light. Presentation only: ids, texts and focus come from the Rust core;
# every string is a catalogue id (DR-IF15). Positions animate towards the focus; drawing follows
# the frame, never the audio clock (UID-F4).
extends Control

const ICONS := {"play": "tone", "settings": "gear", "songs": "mic", "quit": "power"}
const SUBTITLES := {"play": "MENU_SUB_PLAY", "settings": "MENU_SUB_SETTINGS", "songs": "MENU_SUB_SONGS", "quit": "MENU_SUB_QUIT"}
const SYMBOL := "res://start/icon-transparent-dark-1024.png"
const TOP := 250.0
const ROW := 104.0
const FOCUS_ROW := 250.0
const BIG := 112
const SMALL := 50

var ids := PackedStringArray()
var texts := PackedStringArray()
var focus := 0
var glow := Komet.Glow.FULL
var _anim := 0.0  # focus position, animated
var _time := 0.0
var _symbol: Texture2D


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_symbol = load(SYMBOL) as Texture2D


func show_state(item_ids: PackedStringArray, item_texts: PackedStringArray, focused: int, level: int) -> void:
	if not visible:
		_anim = focused
	ids = item_ids
	texts = item_texts
	focus = focused
	glow = level


func _process(delta: float) -> void:
	if not is_visible_in_tree():
		return
	_time += delta
	_anim = lerpf(_anim, focus, minf(1.0, delta * 14.0))
	queue_redraw()


# x of the comet tail at height y: a curve from the bottom left up to the comet head.
func _arc_x(y: float) -> float:
	var t := clampf((size.y - y) / size.y, 0.0, 1.2)
	return 48.0 + 470.0 * t * t


func _weight(i: int) -> float:
	return clampf(1.0 - absf(i - _anim), 0.0, 1.0)


func _draw() -> void:
	_draw_symbol()
	# the tail: from below the screen up to the head beside the focused entry
	var ys: Array[float] = []
	var y := TOP
	for i in ids.size():
		var w := _weight(i)
		var h := lerpf(ROW, FOCUS_ROW, w)
		ys.append(y + h * 0.5)
		y += h
	var head_y := TOP
	for i in ids.size():
		head_y += (ys[i] - (FOCUS_ROW * 0.5 + TOP)) * _weight(i) if i == 0 else 0.0
	head_y = 0.0
	for i in ids.size():
		head_y += ys[i] * _weight(i)
	head_y -= 92.0
	var tail := PackedVector2Array()
	var steps := 48
	for k in steps + 1:
		var yy := lerpf(size.y + 20.0, head_y, float(k) / steps)
		tail.append(Vector2(_arc_x(yy), yy))
	_tail(tail)
	Komet.spark(self, tail[-1], 30.0, Komet.ACCENT, Color.WHITE, glow, sin(_time * 0.8) * 0.15)
	for i in ids.size():
		_entry(i, ys[i])


# Tail of the comet: faint and thin at the bottom, bright and wide at the head.
func _tail(pts: PackedVector2Array) -> void:
	var n := pts.size()
	for k in range(1, n):
		var t := float(k) / (n - 1)
		var c := Color(Komet.ACCENT, 0.15 + 0.85 * t * t)
		var seg := PackedVector2Array([pts[k - 1], pts[k]])
		if glow == Komet.Glow.FULL:
			draw_polyline(seg, Color(Komet.ACCENT, 0.12 * t), 26.0 * t + 4.0, true)
		draw_polyline(seg, c, 2.0 + 5.0 * t, true)
		draw_polyline(seg, Color(1, 1, 1, 0.75 * t * t), 1.0 + 2.0 * t, true)


func _entry(i: int, cy: float) -> void:
	var w := _weight(i)
	var id := ids[i]
	var x := _arc_x(cy) + 70.0 + 70.0 * w
	var fs := int(lerpf(SMALL, BIG, w))
	var font := Komet.title_font(int(lerpf(700, 850, w)))
	var color := Komet.TEXT_DIM.lerp(Komet.TEXT_FOCUS, w)
	var icon_size := lerpf(40.0, 76.0, w)
	var base := cy + fs * 0.32 - 22.0 * w
	Komet.icon(self, ICONS.get(id, ""), Vector2(x + icon_size * 0.5, base - fs * 0.34),
		icon_size, Komet.ACCENT_LIGHT.lerp(Komet.ACCENT, w), maxf(3.0, icon_size * 0.1))
	var tx := x + icon_size + 26.0 + 10.0 * w
	var room := size.x * 0.55 - tx
	fs = Komet.fit_size(font, texts[i], room, fs, 28)
	Komet.glow_text(self, font, Vector2(tx, base), texts[i], fs, color, Color(Komet.ACCENT, w), glow)
	if w > 0.05 and SUBTITLES.has(id):
		var sub := tr(SUBTITLES[id])
		var sf := Komet.text_font(700)
		Komet.draw(self, sf, Vector2(tx + 6.0, base + 48.0), sub, HORIZONTAL_ALIGNMENT_LEFT, room, 34, Color(Komet.ACCENT_SOFT, w))


func _draw_symbol() -> void:
	if _symbol == null:
		return
	var h := size.y * 0.62
	var s := _symbol.get_size()
	var w := h * s.x / s.y
	var c := Vector2(size.x * 0.74, size.y * 0.47 + sin(_time * 0.9) * 10.0)
	Komet.halo(self, c, h * 0.62, Color(Komet.ACCENT, 0.9), glow)
	var r := Rect2(c - Vector2(w, h) * 0.5, Vector2(w, h))
	draw_texture_rect(_symbol, r, false, Color(1, 1, 1, 0.92))
