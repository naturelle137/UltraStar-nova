# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Result screen highscores (UID-S4, Komet): top list of the sung song and voice, the new entry
# marked by outline, glow and spark (not by colour alone), and the character wheel of the name
# entry. Presentation only: the state comes from the Rust core; names are player data.
extends Control

const WIDTH := 640.0
const ROW := 27.0
const LINE := 30.0
const SLOT := Vector2(76, 46)
const WHEEL_IDS := {"del": "NAME_DEL", "done": "NAME_DONE", " ": "NAME_SPACE"}
const NOTICE_KEYS := {"replaced": "HS_NOTICE_REPLACED", "unavailable": "HS_NOTICE_UNAVAILABLE", "write-failed": "HS_NOTICE_WRITE_FAILED"}
const KEY_TITLE := "HS_TITLE"
const KEY_EMPTY := "HS_EMPTY"
const KEY_UNAVAILABLE := "HS_UNAVAILABLE"
const KEY_PROMPT := "NAME_PROMPT"

var state := {}
var glow := Komet.Glow.FULL


func show_state(s: Dictionary, level: int) -> void:
	state = s
	glow = level
	var height := LINE + ROW * maxi(rows().size(), 1)
	for l in state.get("older", []):
		height += LINE + ROW * l["top"].size()
	if state.get("notice") != null:
		height += LINE
	if state.get("entry") != null:
		height += LINE + SLOT.y + 12.0
	else:
		height += 10.0  # room for the glow of the last row and of the focused entry below
	custom_minimum_size = Vector2(WIDTH, height)
	queue_redraw()


# The stored list; while a name is entered the new entry is previewed at its rank.
func rows() -> Array:
	var out: Array = state.get("top", []).duplicate(true)
	var entry = state.get("entry")
	if entry != null:
		out.insert(int(entry["rank"]) - 1, {"name": entry["name"] + "_", "points": entry["points"], "new": true})
		out = out.slice(0, 10)
		for i in out.size():
			out[i]["rank"] = i + 1
	return out


func wheel_text(id: String) -> String:
	return tr(WHEEL_IDS[id]) if WHEEL_IDS.has(id) else id


# Scores are only comparable within one rule version (DR-IF08), so the list names its own.
func title_text(rule: String = "") -> String:
	return tr(KEY_TITLE) % (rule if rule != "" else state["rule"])


func _rows(list: Array, y: float) -> float:
	var font := ThemeDB.fallback_font
	for row in list:
		var r := Rect2(0, y + 2.0, size.x, ROW - 4.0)
		var color := Komet.TEXT
		if row["new"]:
			_lit(r)
			_spark(Vector2(22, y + ROW * 0.5), 10.0)
			color = Komet.TEXT_FOCUS
		var base := y + ROW * 0.5 + 6.0
		draw_string(font, Vector2(40, base), str(int(row["rank"])), HORIZONTAL_ALIGNMENT_RIGHT, 36, 18, color)
		draw_string(font, Vector2(100, base), row["name"], HORIZONTAL_ALIGNMENT_LEFT, size.x - 260, 18, color)
		draw_string(font, Vector2(size.x - 160, base), str(int(row["points"])), HORIZONTAL_ALIGNMENT_RIGHT, 140, 18, color)
		y += ROW
	return y


func _line(y: float, text: String, color: Color, font_size := 20) -> void:
	var font := ThemeDB.fallback_font
	var s := font_size
	while s > 12 and font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, s).x > size.x:
		s -= 1
	draw_string(font, Vector2(0, y + LINE * 0.7), text, HORIZONTAL_ALIGNMENT_CENTER, size.x, s, color)


func _lit(r: Rect2) -> void:
	if glow == Komet.Glow.FULL:
		for k in range(1, 5):
			draw_rect(r.grow(k * 1.5), Color(Komet.ACCENT, 0.4 / k), false, 1.5)
	draw_rect(r, Komet.FILL, true)
	draw_rect(r, Komet.ACCENT, false, 2.0)


func _spark(c: Vector2, radius: float) -> void:
	var pts := PackedVector2Array()
	for k in 8:
		var a := k * PI / 4.0 - PI / 2.0
		pts.append(c + Vector2(cos(a), sin(a)) * (radius if k % 2 == 0 else radius * 0.25))
	draw_colored_polygon(pts, Komet.ACCENT_LIGHT)


func _draw() -> void:
	if state.is_empty():
		return
	var font := ThemeDB.fallback_font
	var y := 0.0
	var entry = state.get("entry")
	if state.get("notice") != null:
		_line(y, tr(NOTICE_KEYS[state["notice"]]), Komet.TEXT_FOCUS, 18)
		y += LINE
	_line(y, title_text(), Komet.ACCENT, 22)
	y += LINE
	var list := rows()
	if list.is_empty():
		_line(y, tr(KEY_UNAVAILABLE if state["status"] != "ok" else KEY_EMPTY), Komet.TEXT)
		y += ROW
	y = _rows(list, y)
	# lists of earlier rule versions: kept, labelled, never ranked with the current one
	for l in state.get("older", []):
		_line(y, title_text(l["rule"]), Komet.ACCENT, 22)
		y = _rows(l["top"], y + LINE)
	if entry == null:
		return
	_line(y + 4.0, tr(KEY_PROMPT), Komet.ACCENT_LIGHT)
	y += LINE + 8.0
	var wheel: Array = entry["wheel"]
	var x := (size.x - wheel.size() * (SLOT.x + 8.0) + 8.0) * 0.5
	for i in wheel.size():
		var r := Rect2(Vector2(x + i * (SLOT.x + 8.0), y), SLOT)
		var chosen := i == wheel.size() / 2
		if chosen:
			_lit(r)
		else:
			draw_rect(r, Color(Komet.ACCENT, 0.25), false, 1.0)
		var text := wheel_text(wheel[i])
		var s := 28 if chosen else 22
		while s > 10 and font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, s).x > SLOT.x - 8.0:
			s -= 1
		draw_string(font, Vector2(r.position.x, r.position.y + SLOT.y * 0.5 + s * 0.35), text,
			HORIZONTAL_ALIGNMENT_CENTER, SLOT.x, s, Komet.TEXT_FOCUS if chosen else Komet.TEXT)
