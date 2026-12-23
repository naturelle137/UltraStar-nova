# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Player setup before the song selection (UID-S5): mode, number of players, per player name, colour
# with its shape and avatar, and the character wheel of the name entry. Presentation only: state and
# cursor come from the Rust core; names are player data, every label is a catalogue id (DR-IF15).
extends Control

const PANEL_WIDTH := 1400.0
const ROW := 76.0
const PLAYER_ROW := 104.0
const GAP := 12.0
const MARK := 110.0  # shape and number in front of a player
const COLOUR := 270.0
const AVATAR := 150.0
const DIFFICULTY := 230.0
const DIFFICULTY_KEYS := {"easy": "DIFFICULTY_EASY", "normal": "DIFFICULTY_NORMAL", "hard": "DIFFICULTY_HARD"}
const AVATAR_PARTY := 100.0
const FONT := 40
const MIN_FONT := 28
const KEY_MODE := "PLAYERS_MODE"
const KEY_MODE_PLAYERS := "MODE_PLAYERS"
const KEY_MODE_OPEN_MIC := "MODE_OPEN_MIC"
const KEY_MODE_PARTY := "MODE_PARTY"
const KEY_COUNT := "PLAYERS_COUNT"
const KEY_PARTY_KIND := "PARTY_KIND"
const KEY_PARTY_COUNT := {"players": "PARTY_COUNT_PLAYERS", "teams": "PARTY_COUNT_TEAMS"}
const KEY_PARTY_KINDS := {"players": "PARTY_KIND_PLAYERS", "teams": "PARTY_KIND_TEAMS"}
const KEY_PARTY_ROUNDS := "PARTY_ROUNDS"
const KEY_PARTY_TYPE := "PARTY_TYPE"
const KEY_PARTY_TYPES := {"duell": "PARTY_TYPE_DUELL", "staffel": "PARTY_TYPE_STAFFEL", "medley": "PARTY_TYPE_MEDLEY", "blind": "PARTY_TYPE_BLIND"}
const KEY_PARTY_SONGS := "PARTY_SONGS"
const KEY_PARTY_SOURCES := {"evening": "PARTY_SOURCE_EVENING", "collection": "PARTY_SOURCE_COLLECTION", "pick": "PARTY_SOURCE_PICK"}
const KEY_PARTY_RESUME := "PARTY_RESUME"
const KEY_PARTY_START := "PARTY_START"
const KEY_PARTY_NO_SPLIT := "PARTY_NO_SPLIT"
const COLLECTION_NAME_MAX := 14
# Party: the evening's rows stand in a column on the left, the entrants in one on the right.
const P_COLOUR := 100.0
const P_DIFFICULTY := 190.0
const P_Y := 170.0
const KEY_CONTINUE := "PLAYERS_CONTINUE"
const KEY_OPEN_MIC_TEXT := "PLAYERS_OPEN_MIC_TEXT"
const KEY_PROMPT := "PLAYERS_NAME_PROMPT"
const KEY_EMPTY := "PLAYERS_NAME_EMPTY"
const COLOUR_KEYS := {"turquoise": "COLOUR_TURQUOISE", "red": "COLOUR_RED", "yellow": "COLOUR_YELLOW", "violet": "COLOUR_VIOLET"}
const WHEEL_IDS := {"del": "NAME_DEL", "done": "NAME_DONE", " ": "NAME_SPACE"}

var state := {}
var glow := Komet.Glow.FULL


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func show_state(s: Dictionary, level: int) -> void:
	state = s
	glow = level
	queue_redraw()


# Every box of the screen with its text, laid out in the control's size: {row, index, field,
# rect, text, room, size, fits}. `room` is the width left for the text.
func cells() -> Array:
	var out: Array = []
	if state.is_empty():
		return out
	if state["mode"] == "party":
		return _party_cells()
	var w := minf(PANEL_WIDTH, size.x - 140.0)
	var x := (size.x - w) * 0.5
	var y := 170.0
	var open_mic: bool = state["mode"] == "open-mic"
	out.append(_cell("mode", 0, "", Rect2(x, y, w, ROW), tr(KEY_MODE) % tr(KEY_MODE_OPEN_MIC if open_mic else KEY_MODE_PLAYERS), w - 160.0))
	y += ROW + GAP
	var players: Array = state["players"]
	if not open_mic:
		out.append(_cell("count", 0, "", Rect2(x, y, w, ROW), tr(KEY_COUNT) % players.size(), w - 160.0))
		y += ROW + GAP
		var name_w := w - MARK - COLOUR - AVATAR - DIFFICULTY - 3.0 * GAP
		for i in players.size():
			var p: Dictionary = players[i]
			var nx := x + MARK
			out.append(_cell("player", i, "name", Rect2(nx, y, name_w, PLAYER_ROW), p["label"], name_w - 60.0))
			nx += name_w + GAP
			out.append(_cell("player", i, "colour", Rect2(nx, y, COLOUR, PLAYER_ROW), tr(COLOUR_KEYS[p["colour"]]), COLOUR - 100.0))
			nx += COLOUR + GAP
			out.append(_cell("player", i, "avatar", Rect2(nx, y, AVATAR, PLAYER_ROW), "", AVATAR))
			nx += AVATAR + GAP
			out.append(_cell("player", i, "difficulty", Rect2(nx, y, DIFFICULTY, PLAYER_ROW), tr(DIFFICULTY_KEYS[p.get("difficulty", "normal")]), DIFFICULTY - 30.0))
			y += PLAYER_ROW + GAP
	else:
		y += ROW
	out.append(_cell("continue", 0, "", Rect2(x + w * 0.25, y, w * 0.5, ROW), tr(KEY_CONTINUE), w * 0.5 - 80.0))
	return out


func _party_text(party: Dictionary) -> Dictionary:
	var source: String = party["source"]
	var songs := tr(KEY_PARTY_SOURCES[source])
	if source == "collection":
		var name := str(party.get("collection_name", ""))
		songs = songs % (name if name.length() <= COLLECTION_NAME_MAX else name.left(COLLECTION_NAME_MAX - 1) + "…")
	return {"kind": tr(KEY_PARTY_KIND) % tr(KEY_PARTY_KINDS[party["kind"]]), "rounds": tr(KEY_PARTY_ROUNDS) % int(party["rounds"]), "type": tr(KEY_PARTY_TYPE) % tr(KEY_PARTY_TYPES[party["type"]]), "songs": tr(KEY_PARTY_SONGS) % songs}


# Party setup (#830): mode, kind, number, rounds, songs, [resume] and start on the left; the
# entrants with name, colour and avatar on the right.
func _party_cells() -> Array:
	var out: Array = []
	var party: Dictionary = state["party"]
	var w := minf(PANEL_WIDTH + 160.0, size.x - 100.0)
	var x := (size.x - w) * 0.5
	var left_w := w * 0.42
	var y := P_Y
	var players: Array = state["players"]
	var texts := _party_text(party)
	var room := left_w - 160.0
	var rows := [["mode", tr(KEY_MODE) % tr(KEY_MODE_PARTY)], ["kind", texts["kind"]],
		["count", tr(KEY_PARTY_COUNT[party["kind"]]) % players.size()], ["rounds", texts["rounds"]], ["type", texts["type"]], ["songs", texts["songs"]]]
	if party["resumable"]:
		rows.append(["resume", tr(KEY_PARTY_RESUME)])
	rows.append(["continue", tr(KEY_PARTY_START)])
	for r in rows:
		out.append(_cell(r[0], 0, "", Rect2(x, y, left_w, ROW), r[1], room))
		y += ROW + GAP
	var rx := x + left_w + 30.0 + MARK
	var name_w := w - left_w - 30.0 - MARK - P_COLOUR - AVATAR_PARTY - P_DIFFICULTY - 3.0 * GAP
	y = P_Y
	for i in players.size():
		var p: Dictionary = players[i]
		var nx := rx
		out.append(_cell("player", i, "name", Rect2(nx, y, name_w, PLAYER_ROW), p["label"], name_w - 50.0))
		nx += name_w + GAP
		out.append(_cell("player", i, "colour", Rect2(nx, y, P_COLOUR, PLAYER_ROW), "", P_COLOUR))
		nx += P_COLOUR + GAP
		out.append(_cell("player", i, "avatar", Rect2(nx, y, AVATAR_PARTY, PLAYER_ROW), "", AVATAR_PARTY))
		nx += AVATAR_PARTY + GAP
		out.append(_cell("player", i, "difficulty", Rect2(nx, y, P_DIFFICULTY, PLAYER_ROW), tr(DIFFICULTY_KEYS[p.get("difficulty", "normal")]), P_DIFFICULTY - 30.0))
		y += PLAYER_ROW + GAP
	return out


func _cell(row: String, index: int, field: String, rect: Rect2, text: String, room: float) -> Dictionary:
	var font := Komet.title_font(820)
	var s := Komet.fit_size(font, text, room, FONT, MIN_FONT)
	var fits := room > 0.0 and font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, s).x <= room
	return {"row": row, "index": index, "field": field, "rect": rect, "text": text, "room": room, "size": s, "fits": fits}


func _focused(c: Dictionary) -> bool:
	return c["row"] == state["row"] and (c["row"] != "player" or (c["index"] == int(state["index"]) and c["field"] == state["field"]))


func _draw() -> void:
	var font := Komet.title_font(820)
	for c in cells():
		var r: Rect2 = c["rect"]
		var focused := _focused(c)
		var p: Dictionary = state["players"][c["index"]] if c["row"] == "player" else {}
		var look: Array = Komet.player(str(p.get("colour", "turquoise")))
		Komet.box(self, r, Komet.ACCENT if focused else Color(Komet.ACCENT, 0.25), 28.0, 3.5 if focused else 1.5,
			glow if focused else Komet.Glow.REDUCED, Color(Komet.FILL, 0.95 if focused else 0.6), 20.0)
		if focused:
			Komet.spark(self, Vector2(r.position.x + 28.0, r.position.y + 6.0), 18.0, Komet.ACCENT, Color.WHITE, glow)
		var color := Komet.TEXT_FOCUS if focused else Komet.TEXT
		var base: float = r.get_center().y + c["size"] * 0.36
		if c["field"] == "colour":
			if c["text"] == "":  # the party setup shows the shape alone
				Komet.player_shape(self, look[2], r.get_center(), 30.0, look[0], look[1])
			else:
				Komet.player_shape(self, look[2], Vector2(r.position.x + 60.0, r.get_center().y), 30.0, look[0], look[1])
				Komet.draw(self, font, Vector2(r.position.x + 110.0, base), c["text"], HORIZONTAL_ALIGNMENT_LEFT, c["room"], c["size"], look[0])
		elif c["field"] == "avatar":
			Avatars.paint(self, p["avatar"], r.get_center(), 42.0, look[0], look[1], glow)
		elif c["field"] == "difficulty":
			Komet.draw(self, font, Vector2(r.position.x + 15.0, base), c["text"], HORIZONTAL_ALIGNMENT_CENTER, c["room"], c["size"], color)
		elif c["field"] == "name":
			# the player's mark stands in front of the name
			var mx := r.position.x - MARK
			Komet.player_shape(self, look[2], Vector2(mx + 30.0, r.get_center().y), 24.0, look[0], look[1])
			Komet.draw(self, font, Vector2(mx + 62.0, r.get_center().y + 13.0), str(c["index"] + 1), HORIZONTAL_ALIGNMENT_LEFT, -1, 36, look[0])
			Komet.draw(self, font, Vector2(r.position.x + 30.0, base), c["text"], HORIZONTAL_ALIGNMENT_LEFT, c["room"], c["size"],
				color if str(p["name"]) != "" else Komet.TEXT_MUTED)
		else:
			Komet.draw(self, font, Vector2(r.position.x + 80.0, base), c["text"], HORIZONTAL_ALIGNMENT_CENTER, r.size.x - 160.0, c["size"], color)
			if c["row"] != "continue" and c["row"] != "resume":  # left and right change the value
				for side in [[r.position.x + 44.0, "‹"], [r.end.x - 60.0, "›"]]:
					Komet.draw(self, font, Vector2(side[0], base), side[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 44, Komet.ACCENT)
	if state.get("mode") == "open-mic":
		var tf := Komet.text_font(700)
		var text := tr(KEY_OPEN_MIC_TEXT)
		Komet.draw(self, tf, Vector2(70.0, 170.0 + ROW + GAP + 40.0), text, HORIZONTAL_ALIGNMENT_CENTER, size.x - 140.0,
			Komet.fit_size(tf, text, size.x - 140.0, 32, 18), Komet.TEXT_DIM)
	var notice := _notice()
	if not notice.is_empty():
		var nf := Komet.text_font(700)
		for k in notice["lines"].size():
			Komet.draw(self, nf, Vector2(notice["rect"].position.x, notice["rect"].position.y + 30.0 + k * notice["size"] * 1.35), notice["lines"][k],
				HORIZONTAL_ALIGNMENT_LEFT, notice["rect"].size.x, notice["size"], Komet.TEXT_DIM)
	if state.get("wheel") != null:
		_draw_wheel(state["wheel"])


# One microphone channel for both: the second side of every round scores nothing (a Staffel passes one
# microphone). The notice stands in the entrants' column under the last entrant: the evening's rows on
# the left can be eight. {lines, size, rect}, empty when it is not shown.
func _notice() -> Dictionary:
	if state.get("mode") != "party" or state["party"]["split"] or state["party"]["type"] == "staffel" or state.get("wheel") != null:
		return {}
	var pw := minf(PANEL_WIDTH + 160.0, size.x - 100.0)
	var left_w := pw * 0.42
	var nx := (size.x - pw) * 0.5 + left_w + 30.0 + MARK
	var room := pw - left_w - 30.0 - MARK
	var fit := Komet.fit_lines(Komet.text_font(700), tr(KEY_PARTY_NO_SPLIT), room, 30, 24, 4)
	var ny: float = P_Y + state["players"].size() * (PLAYER_ROW + GAP) + 24.0
	return {"lines": fit["lines"], "size": fit["size"], "rect": Rect2(nx, ny, room, 30.0 + fit["lines"].size() * fit["size"] * 1.35)}


# The rect of the microphone notice (empty when it is not shown); the screen probes check it stays clear.
func notice_rect() -> Rect2:
	var n := _notice()
	return n["rect"] if not n.is_empty() else Rect2()


func _draw_wheel(entry: Dictionary) -> void:
	var i := int(state["index"])
	var look: Array = Komet.player(str(state["players"][i]["colour"]))
	draw_rect(Rect2(Vector2.ZERO, size), Color(Komet.BACKGROUND, 0.82))
	var r := Rect2((size.x - 800.0) * 0.5, size.y * 0.5 - 220.0, 800.0, 440.0)
	Komet.box(self, r, look[0], 40.0, 3.0, glow, Komet.BACKGROUND, 26.0)
	var tf := Komet.text_font(800)
	var cx := r.get_center().x
	Komet.draw(self, tf, Vector2(r.position.x, r.position.y + 70.0), tr(KEY_PROMPT) % (i + 1), HORIZONTAL_ALIGNMENT_CENTER, r.size.x, 36, look[1])
	Komet.player_shape(self, look[2], Vector2(r.position.x + 60.0, r.position.y + 58.0), 24.0, look[0], look[1])
	Komet.draw(self, Komet.title_font(850), Vector2(r.position.x, r.position.y + 170.0), str(entry["name"]) + "_",
		HORIZONTAL_ALIGNMENT_CENTER, r.size.x, 64, Komet.TEXT_FOCUS)
	var texts := PackedStringArray(entry["wheel"].map(func(id: String) -> String: return tr(WHEEL_IDS[id]) if WHEEL_IDS.has(id) else id))
	Komet.wheel(self, texts, cx, r.position.y + 230.0, glow)
	var empty := tr(KEY_EMPTY) % (i + 1)
	Komet.draw(self, tf, Vector2(r.position.x, r.position.y + 370.0), empty, HORIZONTAL_ALIGNMENT_CENTER, r.size.x,
		Komet.fit_size(tf, empty, r.size.x - 40.0, 28, 16), Komet.TEXT_DIM)
