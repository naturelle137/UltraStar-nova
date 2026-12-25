# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Party mode screens (#830): the next Duell, the points table after a round and the podium at the
# end of the evening. Presentation only: the evening state (`party_json`) and the focus come from
# the Rust core; every label is a catalogue id, names are player data (DR-IF15). Komet look.
extends Control

const PANEL_WIDTH := 1500.0
const FONT := 40
const MIN_FONT := 28
const ROW := 52.0  # one line of the table
const BUTTON := 72.0
const KEY_ROUND := "PARTY_ROUND"
const NEXT_KEYS := {"duell": "PARTY_NEXT_DUELL", "staffel": "PARTY_NEXT_STAFFEL", "medley": "PARTY_NEXT_MEDLEY", "blind": "PARTY_NEXT_BLIND"}
const SING_KEYS := {"duell": "PARTY_SING", "staffel": "PARTY_SING_STAFFEL", "medley": "PARTY_SING_MEDLEY", "blind": "PARTY_SING_BLIND"}
const HINT_KEYS := {"duell": "PARTY_HINT_DUELL", "staffel": "PARTY_HINT_STAFFEL", "medley": "PARTY_HINT_MEDLEY", "blind": "PARTY_HINT_BLIND"}
const KEY_RESULT := "PARTY_RESULT"
const KEY_PODIUM := "PARTY_PODIUM"
const KEY_VS := "PARTY_VS"
const KEY_WINNER := "PARTY_WINNER"
const KEY_DRAW := "PARTY_DRAW"
const KEY_SIDE_POINTS := "PARTY_SIDE_POINTS"
const KEY_NAME := "PARTY_COL_NAME"
const KEY_POINTS := "PARTY_COL_POINTS"
const KEY_WINS := "PARTY_COL_WINS"
const KEY_SCORE := "PARTY_COL_SCORE"
const KEY_BEST_LINE := "PARTY_BEST_LINE"
const KEY_BEST_STREAK := "PARTY_BEST_STREAK"
const KEY_AWARD_NONE := "PARTY_AWARD_NONE"
const BUTTON_KEYS := {"party-sing": "PARTY_SING", "party-next": "PARTY_NEXT", "party-end": "PARTY_END", "party-done": "PARTY_DONE"}
const ERROR_KEYS := {"nothing-to-sing": "PARTY_ERR_NOTHING", "song-invalid": "PARTY_ERR_INVALID", "songs-failed": "PARTY_ERR_SONGS"}
const KEY_ERROR_OTHER := "PARTY_ERR_OTHER"
const KEY_LOADING := "PARTY_LOADING"

var state := {}
var items := PackedStringArray()
var focus := 0
var glow := Komet.Glow.FULL


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func show_state(s: Dictionary, button_ids: PackedStringArray, focused: int, level: int) -> void:
	state = s
	items = button_ids
	focus = focused
	glow = level
	queue_redraw()


# Every box and text of the screen laid out in the control's size, in drawing order:
# {kind: text|card|button|avatar|podium, rect, text, room, size, fits, ...}.
func cells() -> Array:
	var out: Array = []
	if state.is_empty():
		return out
	var w := minf(PANEL_WIDTH, size.x - 120.0)
	var x := (size.x - w) * 0.5
	var phase: String = state["phase"]
	var y := 150.0
	if phase == "podium":
		out.append(_text(Rect2(x, y, w, 70.0), tr(KEY_PODIUM), "title", 66, 36, HORIZONTAL_ALIGNMENT_CENTER, Komet.ACCENT_LIGHT))
	else:
		var head := tr(KEY_ROUND) % [int(state["round"]), int(state["rounds"])]
		head += " · " + tr(NEXT_KEYS[state.get("type", "duell")] if phase == "next" else KEY_RESULT)
		out.append(_text(Rect2(x, y, w, 70.0), head, "title", 62, 34, HORIZONTAL_ALIGNMENT_CENTER, Komet.ACCENT_LIGHT))
	y += 100.0
	if phase == "podium":
		y = _podium(out, x, y, w)
	else:
		y = _duell(out, x, y, w, phase)
		y = _table(out, x, y, w)
	var notice := _notice_text()
	if notice != "":
		out.append(_text(Rect2(x, y, w, 40.0), notice, "text", 30, 22, HORIZONTAL_ALIGNMENT_CENTER, Komet.TEXT_DIM))
	_buttons(out, x, size.y - 92.0 - 16.0 - BUTTON, w)
	return out


# The one notice line above the buttons: the library is loading, or why nothing started.
func _notice_text() -> String:
	if state.get("loading_songs", false):
		return tr(KEY_LOADING)
	var code = state.get("error")
	if code == null:
		return ""
	return tr(ERROR_KEYS.get(code, KEY_ERROR_OTHER))


func _text(rect: Rect2, text: String, face: String, maximum: int, minimum: int, align: int, color: Color) -> Dictionary:
	var font := Komet.title_font(820) if face == "title" else Komet.text_font(700)
	var s := Komet.fit_size(font, text, rect.size.x, maximum, minimum)
	var fits := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, s).x <= rect.size.x + 0.5
	return {"kind": "text", "rect": rect, "text": text, "face": face, "room": rect.size.x, "size": s, "fits": fits, "align": align, "color": color}


func _look(e: Dictionary) -> Array:
	return Komet.player(str(e["colour"]))


# The two sides of the Duell, with the points of the round after it was sung.
func _duell(out: Array, x: float, y: float, w: float, phase: String) -> float:
	var h := 170.0
	var gap := 190.0
	var cw := (w - gap) * 0.5
	var sides: Array = []
	var points := []
	if phase == "standings":
		sides = state["last"]["sides"]
		points = sides.map(func(s: Dictionary) -> int: return int(s["points"]))
	else:
		sides = state["pair"]
	for i in 2:
		var e: Dictionary = sides[i]
		var r := Rect2(x + i * (cw + gap), y, cw, h)
		out.append({"kind": "card", "rect": r, "entrant": e, "winner": phase == "standings" and state["last"]["winner"] != null and int(state["last"]["winner"]["index"]) == int(e["index"])})
		var tx := r.position.x + 24.0 + 130.0 + 24.0
		var room := r.end.x - tx - 16.0
		out.append(_text(Rect2(tx, r.position.y + 16.0, room, 64.0), str(e["name"]), "title", 52, MIN_FONT, HORIZONTAL_ALIGNMENT_LEFT, _look(e)[0]))
		if phase == "standings":
			out.append(_text(Rect2(tx, r.position.y + 100.0, room, 50.0), tr(KEY_SIDE_POINTS) % [Fmt.integer(points[i]), int(e["streak"]), int(e["line"])],
				"text", 32, 22, HORIZONTAL_ALIGNMENT_LEFT, Komet.TEXT))
	out.append(_text(Rect2(x + cw, y + h * 0.5 - 28.0, gap, 56.0), tr(KEY_VS), "title", 40, 24, HORIZONTAL_ALIGNMENT_CENTER, Komet.ACCENT))
	y += h + 16.0
	if phase == "standings":
		var win = state["last"]["winner"]
		var text := tr(KEY_DRAW) if win == null else tr(KEY_WINNER) % win["name"]
		out.append(_text(Rect2(x, y, w, 56.0), text, "title", 46, 28, HORIZONTAL_ALIGNMENT_CENTER, Komet.GOLD))
		y += 66.0
	elif phase == "next":  # how this round is sung
		out.append(_text(Rect2(x, y, w, 48.0), tr(HINT_KEYS[state.get("type", "duell")]), "text", 32, 20, HORIZONTAL_ALIGNMENT_CENTER, Komet.TEXT_DIM))
		y += 56.0
	return y + 4.0


# The points table: place, name, points, wins and the sum of the scores.
func _table(out: Array, x: float, y: float, w: float) -> float:
	var rows: Array = state["standings"]
	var tw := minf(w, 1300.0)
	var tx := x + (w - tw) * 0.5
	var cols := [tx + 90.0, tx + tw * 0.55, tx + tw * 0.70, tx + tw * 0.85, tx + tw]
	var heads := [KEY_NAME, KEY_POINTS, KEY_WINS, KEY_SCORE]
	for k in heads.size():
		var left: float = cols[k]
		var right: float = cols[k + 1] - 12.0
		out.append(_text(Rect2(left, y, right - left, ROW - 6.0), tr(heads[k]), "text", 30, 22,
			HORIZONTAL_ALIGNMENT_LEFT if k == 0 else HORIZONTAL_ALIGNMENT_RIGHT, Komet.TEXT_MUTED))
	y += ROW - 4.0
	for row in rows:
		var look := _look(row)
		out.append({"kind": "row", "rect": Rect2(tx, y, tw, ROW - 6.0), "entrant": row})
		out.append(_text(Rect2(tx + 16.0, y, 60.0, ROW - 6.0), str(int(row["rank"])), "title", 40, 24, HORIZONTAL_ALIGNMENT_LEFT, look[0]))
		var name_left: float = cols[0] + 70.0
		out.append(_text(Rect2(name_left, y, cols[1] - 12.0 - name_left, ROW - 6.0), str(row["name"]), "title", 38, MIN_FONT, HORIZONTAL_ALIGNMENT_LEFT, look[0]))
		var values := [int(row["points"]), int(row["wins"]), int(row["total"])]
		for k in values.size():
			out.append(_text(Rect2(cols[k + 1], y, cols[k + 2] - 12.0 - cols[k + 1], ROW - 6.0), Fmt.integer(values[k]), "text", 36, 24,
				HORIZONTAL_ALIGNMENT_RIGHT, Komet.TEXT_FOCUS))
		y += ROW
	return y + 6.0


# The podium with the first three places, the others as lines, and the two awards of the evening.
func _podium(out: Array, x: float, y: float, w: float) -> float:
	var rows: Array = state["standings"]
	var heights := [230.0, 180.0, 140.0]
	var order := [1, 0, 2]  # second, first, third
	var slot := 420.0
	var cx := x + w * 0.5
	var floor_y := y + 380.0
	for pos in order:
		if pos >= rows.size():
			continue
		var e: Dictionary = rows[pos]
		var look := _look(e)
		var px := cx + (order.find(pos) - 1) * (slot + 20.0)
		var block := Rect2(px - slot * 0.5, floor_y - heights[pos], slot, heights[pos])
		out.append({"kind": "podium", "rect": block, "entrant": e, "place": pos})
		out.append(_text(Rect2(block.position.x + 14.0, block.position.y + 14.0, slot - 28.0, 60.0), "%d. %s" % [int(e["rank"]), e["name"]], "title", 48, MIN_FONT,
			HORIZONTAL_ALIGNMENT_CENTER, look[0]))
		out.append(_text(Rect2(block.position.x + 14.0, block.position.y + 82.0, slot - 28.0, 44.0), tr(KEY_POINTS) + ": " + Fmt.integer(int(e["points"])),
			"text", 34, 22, HORIZONTAL_ALIGNMENT_CENTER, Komet.TEXT))
		out.append({"kind": "avatar", "center": Vector2(px, block.position.y - 62.0), "radius": 52.0, "entrant": e})
	y = floor_y + 16.0
	if rows.size() > 3:
		var e: Dictionary = rows[3]
		out.append(_text(Rect2(x, y, w, 48.0), "%d. %s  ·  %s" % [int(e["rank"]), e["name"], tr(KEY_POINTS) + ": " + Fmt.integer(int(e["points"]))], "text", 36, 24,
			HORIZONTAL_ALIGNMENT_CENTER, Komet.TEXT_DIM))
		y += 52.0
	for award in [["best_line", KEY_BEST_LINE], ["best_streak", KEY_BEST_STREAK]]:
		var a = state[award[0]]
		var text := tr(KEY_AWARD_NONE) if a == null else tr(award[1]) % [a["name"], int(a["value"]), int(a["round"])]
		out.append(_text(Rect2(x, y, w, 52.0), text, "text", 40, 24, HORIZONTAL_ALIGNMENT_CENTER, Komet.GOLD if a != null else Komet.TEXT_MUTED))
		y += 58.0
	return y


func _buttons(out: Array, x: float, y: float, w: float) -> void:
	var n := items.size()
	if n == 0:
		return
	var bw := minf(520.0, (w - 40.0 * (n - 1)) / n)
	var total := bw * n + 40.0 * (n - 1)
	var bx := x + (w - total) * 0.5
	for i in n:
		var r := Rect2(bx + i * (bw + 40.0), y, bw, BUTTON)
		var id := items[i]
		var key: String = SING_KEYS[state.get("type", "duell")] if id == "party-sing" else BUTTON_KEYS[id]
		var label := tr(key)
		if id == "party-next" and int(state["round"]) >= int(state["rounds"]):
			label = tr("PARTY_NEXT_PODIUM")
		var t := _text(Rect2(r.position.x + 30.0, r.position.y, r.size.x - 60.0, r.size.y), label, "title", FONT, MIN_FONT, HORIZONTAL_ALIGNMENT_CENTER,
			Komet.TEXT_FOCUS if i == focus else Komet.TEXT)
		out.append({"kind": "button", "rect": r, "index": i})
		out.append(t)


func _draw() -> void:
	var cell_list := cells()
	for c in cell_list:
		var r: Rect2 = c.get("rect", Rect2())
		match c["kind"]:
			"card":
				var e: Dictionary = c["entrant"]
				var look := _look(e)
				Komet.box(self, r, Color(look[0], 0.9 if c["winner"] else 0.55), 30.0, 4.0 if c["winner"] else 2.0, glow if c["winner"] else Komet.Glow.REDUCED, Color(Komet.FILL, 0.9), 22.0)
				Avatars.paint(self, str(e["avatar"]), Vector2(r.position.x + 24.0 + 65.0, r.get_center().y), 62.0, look[0], look[1], glow)
				Komet.player_shape(self, look[2], Vector2(r.end.x - 34.0, r.position.y + 34.0), 20.0, look[0], look[1])
			"row":
				var look := _look(c["entrant"])
				Komet.box(self, r, Color(look[0], 0.3), 18.0, 1.5, Komet.Glow.REDUCED, Color(Komet.FILL, 0.55), 10.0)
				Komet.player_shape(self, look[2], Vector2(r.position.x + 112.0, r.get_center().y), 16.0, look[0], look[1])
			"podium":
				var look := _look(c["entrant"])
				Komet.box(self, r, look[0], 22.0, 3.0 if int(c["place"]) == 0 else 2.0, glow, Color(Komet.FILL, 0.92), 18.0)
			"avatar":
				var e: Dictionary = c["entrant"]
				var look := _look(e)
				Avatars.paint(self, str(e["avatar"]), c["center"], c["radius"], look[0], look[1], glow)
			"button":
				var focused: bool = int(c["index"]) == focus
				Komet.box(self, r, Komet.ACCENT if focused else Color(Komet.ACCENT, 0.25), 28.0, 3.5 if focused else 1.5,
					glow if focused else Komet.Glow.REDUCED, Color(Komet.FILL, 0.95 if focused else 0.6), 20.0)
				if focused:
					Komet.spark(self, Vector2(r.position.x + 28.0, r.position.y + 6.0), 18.0, Komet.ACCENT, Color.WHITE, glow)
			"text":
				var font := Komet.title_font(820) if c["face"] == "title" else Komet.text_font(700)
				var base: float = r.get_center().y + c["size"] * 0.36
				Komet.draw(self, font, Vector2(r.position.x, base), c["text"], c["align"], r.size.x, c["size"], c["color"])
