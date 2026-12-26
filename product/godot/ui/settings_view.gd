# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Settings screen (Komet): the topics in a column on the left, the rows of the lit topic on a glass
# panel to its right, joined to it by a short glowing line. With the focus on the topics the rows are
# dimmed (preview); with the focus in the column the focused row carries an accent bar and
# "< value >". Presentation only: topics, rows, focus and values come from the Rust core through
# main.gd, texts are catalogue strings. Long values are ellipsised to fit the panel. Mouse: a click
# on a topic or row is handed on as `picked`.
class_name SettingsView
extends Control

signal picked(in_column: bool, index: int)

const TOPIC_W := 540.0
const TOPIC_H := 118.0
const BACK_H := 84.0
const TOPIC_GAP := 16.0
const LINK_W := 70.0
const ROW_H := 76.0
const PANEL_PAD := 34.0
const TITLE_H := 96.0
const ARROW_ROOM := 36.0
const BAR_W := 260.0
const BAR_H := 9.0
const TEXT_SIZE := 30
const SMALL_SIZE := 22

var topics: Array = []  # [{label, summary, icon}]; the last one is the way back (no summary)
var topic := 0  # lit topic (a topic index, not the way back)
var rows: Array = []  # of the lit topic: [{label, value, subtitle, steps, head, level}]
var column := false
var focus := 0  # topic focus (state 1) or row focus (state 2)
var panel_title := ""
var glow := Komet.Glow.FULL:
	set(v):
		glow = v
		queue_redraw()


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP


func show_state(t: Array, lit: int, in_column: bool, f: int, title: String, r: Array) -> void:
	topics = t
	topic = lit
	column = in_column
	focus = f
	panel_title = title
	rows = r
	queue_redraw()


func topic_rect(i: int) -> Rect2:
	var y := 0.0
	for k in i:
		y += _topic_h(k) + TOPIC_GAP
	return Rect2(0, y, TOPIC_W, _topic_h(i))


func _topic_h(i: int) -> float:
	return BACK_H if i == topics.size() - 1 else TOPIC_H


func list_height() -> float:
	return topic_rect(topics.size() - 1).end.y if not topics.is_empty() else 0.0


func panel_rect() -> Rect2:
	var x := TOPIC_W + LINK_W
	return Rect2(x, 0, maxf(0.0, size.x - x), TITLE_H + rows.size() * ROW_H + PANEL_PAD)


func row_rect(i: int) -> Rect2:
	var p := panel_rect()
	return Rect2(p.position.x + PANEL_PAD * 0.6, TITLE_H + i * ROW_H, p.size.x - PANEL_PAD * 1.2, ROW_H - 8.0)


func _gui_input(event: InputEvent) -> void:
	if not (event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT):
		return
	for i in topics.size():
		if topic_rect(i).has_point(event.position):
			picked.emit(false, i)
			return
	if topic < topics.size() - 1:
		for i in rows.size():
			if row_rect(i).has_point(event.position):
				picked.emit(true, i)
				return


# Text cut to the width with an ellipsis (at the front for paths, so that the end stays readable).
static func fit_text(font: Font, text: String, size_px: int, width: float, head := false) -> String:
	if font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, size_px).x <= width:
		return text
	var s := text
	while s.length() > 1:
		s = s.substr(1) if head else s.substr(0, s.length() - 1)
		var t := "…" + s if head else s + "…"
		if font.get_string_size(t, HORIZONTAL_ALIGNMENT_LEFT, -1, size_px).x <= width:
			return t
	return "…"


# The live level bar of a microphone row (under the singer's name); empty without one.
func bar_rect(i: int) -> Rect2:
	if float(rows[i].get("level", -1.0)) < 0.0:
		return Rect2()
	var m := row_metrics(i)
	var r := row_rect(i)
	return Rect2(m["label_x"], r.end.y - BAR_H - 9.0, minf(BAR_W, m["label_room"]), BAR_H)


# Where a row puts its texts: label from the left, value (ellipsised to its room) from the right,
# room for the arrows of a stepped value always kept so that the layout does not jump with the focus.
func row_metrics(i: int) -> Dictionary:
	var f := Komet.text_font(800)
	var r := row_rect(i)
	var row: Dictionary = rows[i]
	var value: String = row["value"]
	var arrows := 2.0 * ARROW_ROOM  # kept for every row so that the values line up
	var inner_l := r.position.x + 38.0
	var inner_r := r.end.x - 28.0
	var shown := fit_text(f, value, TEXT_SIZE, r.size.x * 0.56 - arrows, row["head"]) if value != "" else ""
	var vw := f.get_string_size(shown, HORIZONTAL_ALIGNMENT_LEFT, -1, TEXT_SIZE).x
	var label_room := inner_r - inner_l - vw - arrows - 28.0
	var label_w := f.get_string_size(row["label"], HORIZONTAL_ALIGNMENT_LEFT, -1, TEXT_SIZE).x
	return {"rect": r, "value": shown, "value_w": vw, "value_x": inner_r - arrows * 0.5 - vw, "value_end": inner_r - arrows * 0.5,
		"label_x": inner_l, "label_room": label_room, "label_fits": label_w <= label_room, "arrows": arrows, "font_size": TEXT_SIZE}


func _arrow(c: Vector2, s: float, dir: int, color: Color) -> void:
	var pts := PackedVector2Array([c + Vector2(dir * s, 0), c + Vector2(-dir * s * 0.7, -s), c + Vector2(-dir * s * 0.7, s)])
	draw_colored_polygon(pts, color)


func _draw() -> void:
	if topics.is_empty():
		return
	var f := Komet.text_font(800)
	var back := topics.size() - 1
	for i in topics.size():
		var r := topic_rect(i)
		var on := (i == focus and not column) or (i == topic and column and i < back)
		var strong := i == focus and not column
		var edge := Color(Komet.ACCENT, 1.0 if strong else (0.55 if on else 0.18))
		Komet.box(self, r, edge, 28.0, 3.5 if strong else (2.0 if on else 1.5), glow if on else Komet.Glow.REDUCED,
			Color(Komet.FILL, 0.95 if on else 0.55), 20.0)
		if on:  # accent edge on the left
			Komet.pill(self, Rect2(r.position.x + 6.0, r.position.y + 18.0, 7.0, r.size.y - 36.0), Komet.ACCENT)
		var c := Komet.TEXT_FOCUS if on else Komet.TEXT
		var t: Dictionary = topics[i]
		Komet.icon(self, t["icon"], Vector2(r.position.x + 58.0, r.position.y + r.size.y * 0.5), 46.0,
			Komet.ACCENT if on else Komet.ACCENT_LIGHT, 3.5)
		var tx := r.position.x + 112.0
		var room := r.size.x - 112.0 - 26.0
		var summary: String = t.get("summary", "")
		var name_y := r.position.y + (r.size.y * 0.5 + 11.0 if summary == "" else 48.0)
		Komet.draw(self, f, Vector2(tx, name_y), fit_text(f, t["label"], 34, room), HORIZONTAL_ALIGNMENT_LEFT, room, 34, c)
		if summary != "":
			var sf := Komet.text_font(600)
			Komet.draw(self, sf, Vector2(tx, r.position.y + 88.0), fit_text(sf, summary, SMALL_SIZE, room), HORIZONTAL_ALIGNMENT_LEFT,
				room, SMALL_SIZE, Komet.ACCENT_SOFT if on else Komet.TEXT_MUTED)
	if topic >= back:
		return
	# the panel of the lit topic and the glowing line that joins it to its topic
	var p := panel_rect()
	var tr_ := topic_rect(topic)
	var ly := clampf(tr_.position.y + tr_.size.y * 0.5, p.position.y + 40.0, p.end.y - 40.0)
	Komet.neon_line(self, PackedVector2Array([Vector2(tr_.end.x + 4.0, tr_.position.y + tr_.size.y * 0.5),
		Vector2(tr_.end.x + LINK_W * 0.4, tr_.position.y + tr_.size.y * 0.5), Vector2(p.position.x - 4.0, ly)]),
		Color(Komet.ACCENT, 0.9 if column else 0.6), Komet.ACCENT_LIGHT, 3.0, glow)
	Komet.box(self, p, Color(Komet.EDGE, 0.9 if column else 0.5), 32.0, 2.5, glow if column else Komet.Glow.REDUCED, Komet.PANEL, 24.0)
	var title_font := Komet.title_font(800)
	Komet.draw(self, title_font, Vector2(p.position.x + PANEL_PAD, 62.0), panel_title, HORIZONTAL_ALIGNMENT_LEFT,
		p.size.x - 2.0 * PANEL_PAD, 40, Komet.ACCENT_LIGHT if column else Komet.TEXT_DIM)
	var dim := 1.0 if column else 0.5
	for i in rows.size():
		var r := row_rect(i)
		var row: Dictionary = rows[i]
		var focused := column and i == focus
		if focused:
			Komet.box(self, r, Color(Komet.ACCENT, 0.9), 20.0, 2.5, glow, Color(Komet.FILL, 0.95), 18.0)
			Komet.pill(self, Rect2(r.position.x + 7.0, r.position.y + 12.0, 8.0, r.size.y - 24.0), Komet.ACCENT)
		var m := row_metrics(i)
		var label: String = row["label"]
		var has_value: bool = m["value"] != ""
		var shown: String = m["value"]
		var vw: float = m["value_w"]
		var vx: float = m["value_x"]
		var inner_l: float = m["label_x"]
		var label_room: float = m["label_room"]
		var y_mid := r.position.y + r.size.y * 0.5
		var sub: String = row.get("subtitle", "")
		var bar := bar_rect(i)
		var label_y := y_mid + 10.0 if sub == "" and bar.size.x <= 0.0 else y_mid - 2.0
		var lc := (Komet.TEXT_FOCUS if focused else Komet.TEXT).darkened(0.0 if dim == 1.0 else 0.35)
		Komet.draw(self, f, Vector2(inner_l, label_y), fit_text(f, label, TEXT_SIZE, label_room), HORIZONTAL_ALIGNMENT_LEFT, label_room, TEXT_SIZE, lc)
		if sub != "":
			var sf := Komet.text_font(600)
			Komet.draw(self, sf, Vector2(inner_l, y_mid + 26.0), fit_text(sf, sub, SMALL_SIZE, label_room), HORIZONTAL_ALIGNMENT_LEFT,
				label_room, SMALL_SIZE, Color(Komet.TEXT_MUTED, dim))
		if bar.size.x > 0.0:
			Komet.pill(self, bar, Color(Komet.ACCENT, 0.18 * dim))
			var level: float = row["level"]
			if level > 0.0:
				Komet.pill(self, Rect2(bar.position, Vector2(maxf(BAR_H, bar.size.x * level), bar.size.y)), Color(Komet.ACCENT, 0.5 + 0.5 * dim))
		if has_value:
			var vc := (Komet.ACCENT_LIGHT if focused else Komet.ACCENT_SOFT)
			vc = Color(vc, dim if column else 0.55)
			Komet.draw(self, f, Vector2(vx, y_mid + 10.0), shown, HORIZONTAL_ALIGNMENT_LEFT, vw + 2.0, TEXT_SIZE, vc)
			if focused and row["steps"]:
				_arrow(Vector2(vx - 22.0, y_mid), 9.0, -1, Komet.ACCENT)
				_arrow(Vector2(vx + vw + 22.0, y_mid), 9.0, 1, Komet.ACCENT)
