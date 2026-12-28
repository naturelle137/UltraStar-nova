# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Over the song list it asks a player with an older yes about the genre lookup alone (PFS-59).
# The one-time question after the song folder is set (and from the Settings row while it is not
# answered): look lyrics up online at lrclib.net, no account (PFS-53)? Yes and no are saved; "decide
# later" closes without an answer, so the lookup is never on silently. Operable by controller and
# keyboard alone (KPI-08). The core holds the state (`UsnApp.lyrics_question`); this draws it and
# maps keys.
extends Control

const WIDTH := 1240.0
const KEY_QUESTION := "LYRICS_QUESTION"
const KEY_INFO := "LYRICS_QUESTION_INFO"
const KEY_YES := "LYRICS_YES"
const KEY_NO := "LYRICS_NO"
const KEY_LATER := "LYRICS_LATER"
# a yes to the older question named lrclib.net only: asked once more about the genre alone
const KEY_GENRE_QUESTION := "GENRE_QUESTION"
const KEY_GENRE_INFO := "GENRE_QUESTION_INFO"
const KEY_GENRE_YES := "GENRE_YES"
const KEY_GENRE_NO := "GENRE_NO"
const ANSWERS := [1, 0, -1]  # yes, no, later (UsnApp.answer_lyrics_question)

var focus := 0
var list := FocusList.new()
var title := Label.new()
var body := Label.new()


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false
	title.add_theme_font_override("font", Komet.title_font(820))
	title.add_theme_font_size_override("font_size", 56)
	title.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.add_theme_font_size_override("font_size", 32)
	body.add_theme_color_override("font_color", Komet.ACCENT_SOFT)
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	list.min_width = WIDTH
	list.row_height = 60.0
	list.gap = 10.0
	for n in [title, body, list]:
		add_child(n)


func press(app: UsnApp, action: String) -> void:
	match action:
		"up":
			focus = (focus + ANSWERS.size() - 1) % ANSWERS.size()
		"down":
			focus = (focus + 1) % ANSWERS.size()
		"cancel":
			app.answer_lyrics_question(-1)
		"accept":
			app.answer_lyrics_question(ANSWERS[focus])


func show_state(open: bool, glow: int, genre_only: bool) -> void:
	visible = open
	if not open:
		focus = 0
		return
	title.text = tr(KEY_GENRE_QUESTION if genre_only else KEY_QUESTION)
	body.text = tr(KEY_GENRE_INFO if genre_only else KEY_INFO)
	list.glow = glow
	list.icons = PackedStringArray(["glow", "back", "timer"])
	list.set_entries(PackedStringArray([
		tr(KEY_GENRE_YES if genre_only else KEY_YES), tr(KEY_GENRE_NO if genre_only else KEY_NO), tr(KEY_LATER)]), focus)
	var x := (size.x - WIDTH) * 0.5
	title.position = Vector2(x, 160.0)
	title.size = Vector2(WIDTH, 160)
	body.position = Vector2(x, 360.0)
	body.size = Vector2(WIDTH, 120.0)
	list.position = Vector2(x, 520.0)
	list.size = Vector2(WIDTH, list.custom_minimum_size.y)
