# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Result screen highscores (UID-S4, Komet): top list of the sung song and voice, the new entry
# marked by outline, glow and spark (not by colour alone), and the character wheel of the name
# entry. Presentation only: the state comes from the Rust core; names are player data.
extends Control

const WIDTH := 720.0
const DIFFICULTY_KEYS := {"easy": "DIFFICULTY_EASY", "normal": "DIFFICULTY_NORMAL", "hard": "DIFFICULTY_HARD"}
const ROW := 50.0
const LINE := 60.0
const SLOT := Komet.WHEEL_SLOT
const HINT := 44.0  # the line below the wheel of an empty name
const PAD := 34.0
const WHEEL_IDS := {"del": "NAME_DEL", "done": "NAME_DONE", " ": "NAME_SPACE"}
const NOTICE_KEYS := {"replaced": "HS_NOTICE_REPLACED", "unavailable": "HS_NOTICE_UNAVAILABLE", "write-failed": "HS_NOTICE_WRITE_FAILED"}
const KEY_TITLE := "HS_TITLE"
const KEY_OLDER := "HS_OLDER"
const KEY_EMPTY := "HS_EMPTY"
const KEY_UNAVAILABLE := "HS_UNAVAILABLE"
const KEY_CONTOUR := "HS_CONTOUR_NOTE"  # a contour list is its own list, not ranked with note scores (ADR-0034)
const KEY_PROMPT := "NAME_PROMPT"
const KEY_OPEN_MIC := "NAME_OPEN_MIC_HINT"

var state := {}
var glow := Komet.Glow.FULL


func show_state(s: Dictionary, level: int) -> void:
	state = s
	glow = level
	var height := PAD + LINE + 4.0 + ROW * maxi(rows().size(), 1)
	for l in state.get("older", []):
		height += LINE + ROW * l["top"].size()
	if state.get("notice") != null:
		height += LINE
	if contour():
		height += LINE
	if state.get("entry") != null:
		height += LINE + SLOT.y + HINT + 12.0 + PAD
	else:
		height += PAD * 0.5
	custom_minimum_size = Vector2(WIDTH, height)
	queue_redraw()


# Font size of the note under the title (an own list, ADR-0034): the largest that fits, at least 14.
func contour_note_size() -> int:
	return Komet.fit_size(Komet.text_font(800), tr(KEY_CONTOUR), size.x - 2.0 * PAD, 22, 14)


func contour() -> bool:
	return bool(state.get("contour", false))


# The stored list; while a name is entered the new entry is previewed at its rank.
func rows() -> Array:
	var out: Array = state.get("top", []).duplicate(true)
	var entry = state.get("entry")
	if entry != null:
		out.insert(int(entry["rank"]) - 1, {"name": entry["name"] + "_", "points": entry["points"], "difficulty": entry.get("difficulty"), "new": true})
		out = out.slice(0, 10)
		for i in out.size():
			out[i]["rank"] = i + 1
	return out


func wheel_text(id: String) -> String:
	return tr(WHEEL_IDS[id]) if WHEEL_IDS.has(id) else id


func _rows(list: Array, y: float) -> float:
	var font := Komet.text_font(800)
	var num := Komet.title_font(850)
	for row in list:
		var r := Rect2(PAD * 0.5, y + 3.0, size.x - PAD, ROW - 6.0)
		var color := Komet.TEXT
		if row["new"]:
			_lit(r)
			_spark(Vector2(PAD + 14.0, y + ROW * 0.5), 13.0)
			color = Komet.TEXT_FOCUS
		var base := y + ROW * 0.5 + 11.0
		Komet.draw(self, num, Vector2(PAD + 30.0, base), str(int(row["rank"])), HORIZONTAL_ALIGNMENT_RIGHT, 48, 32,
			Komet.ACCENT_LIGHT if row["new"] else Komet.ACCENT_SOFT)
		Komet.draw(self, font, Vector2(PAD + 104.0, base), row["name"], HORIZONTAL_ALIGNMENT_LEFT, 180.0, 26, color)
		if row.get("difficulty") != null:
			Komet.draw(self, font, Vector2(PAD + 290.0, base), _difficulty(row["difficulty"]), HORIZONTAL_ALIGNMENT_LEFT, 150.0, 22, Komet.TEXT_DIM)
		Komet.draw(self, num, Vector2(size.x - PAD - 200.0, base), Fmt.integer(int(row["points"])), HORIZONTAL_ALIGNMENT_RIGHT, 190, 32, color)
		y += ROW
	return y


func _line(y: float, text: String, color: Color, font_size := 30) -> void:
	var font := Komet.text_font(800)
	var s := Komet.fit_size(font, text, size.x - 2.0 * PAD, font_size, 14)
	Komet.draw(self, font, Vector2(PAD, y + LINE * 0.62), text, HORIZONTAL_ALIGNMENT_CENTER, size.x - 2.0 * PAD, s, color)


func _lit(r: Rect2) -> void:
	Komet.box(self, r, Komet.ACCENT, r.size.y * 0.5, 3.0, glow, Color(Komet.FILL, 0.95), 18.0)


func _spark(c: Vector2, radius: float) -> void:
	Komet.spark(self, c, radius, Komet.ACCENT, Color.WHITE, glow)


func _draw() -> void:
	if state.is_empty():
		return
	Komet.box(self, Rect2(Vector2.ZERO, size), Color(Komet.ACCENT, 0.9), 40.0, 3.0, glow, Komet.PANEL, 26.0)
	var num := Komet.title_font(850)
	var y := PAD * 0.5
	var entry = state.get("entry")
	if state.get("notice") != null:
		_line(y, tr(NOTICE_KEYS[state["notice"]]), Komet.TEXT_FOCUS, 26)
		y += LINE
	var tf := Komet.title_font(820)
	var title := tr(KEY_TITLE)
	Komet.icon(self, "trophy", Vector2(PAD + 22.0, y + LINE * 0.5), 40.0, Komet.ACCENT, 3.5)
	Komet.draw(self, tf, Vector2(PAD + 58.0, y + LINE * 0.66), title, HORIZONTAL_ALIGNMENT_LEFT, size.x - 2.0 * PAD - 58.0,
		Komet.fit_size(tf, title, size.x - 2.0 * PAD - 58.0, 40, 18), Komet.TEXT_FOCUS)
	y += LINE + 4.0
	if contour():
		_line(y - 6.0, tr(KEY_CONTOUR), Komet.TEXT_DIM, 22)
		y += LINE
	var list := rows()
	if list.is_empty():
		_line(y, tr(KEY_UNAVAILABLE if state["status"] != "ok" else KEY_EMPTY), Komet.TEXT_DIM)
		y += ROW
	y = _rows(list, y)
	# lists of earlier rule versions (DR-IF08): kept under their own heading, never ranked with the current one
	for l in state.get("older", []):
		_line(y, tr(KEY_OLDER), Komet.ACCENT, 26)
		y = _rows(l["top"], y + LINE)
	if entry == null:
		return
	_line(y + 4.0, tr(KEY_PROMPT), Komet.ACCENT_LIGHT)
	y += LINE + 8.0
	Komet.wheel(self, PackedStringArray(entry["wheel"].map(wheel_text)), size.x * 0.5, y, glow)
	if str(entry["name"]).strip_edges().is_empty():
		_line(y + SLOT.y - 6.0, tr(KEY_OPEN_MIC), Komet.TEXT_DIM, 26)

func _difficulty(id) -> String:
	return tr(DIFFICULTY_KEYS.get(str(id), "DIFFICULTY_NORMAL"))
