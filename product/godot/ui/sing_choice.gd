# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# The choice for a song that is not prepared yet: sing it now with its lyrics line by line, no notes
# and no score (default), or prepare it first. It says plainly what the player gets before the song
# starts. The core holds the state (`songs_json().choice`); the directions, confirm and cancel reach
# it as for every list, this only draws it.
extends Control

const WIDTH := 1240.0
const KEY_TITLE := "SING_CHOICE_TITLE"
const KEY_BODY := "SING_CHOICE_BODY"
const KEY_OPTIONS := {"sing-now": "SING_CHOICE_NOW", "prepare": "SING_CHOICE_PREPARE"}
const ICONS := {"sing-now": "mic", "prepare": "timer"}
const KEY_PATH := "SONG_PATH"
const KEY_ROW := "SONG_ROW"

var list := FocusList.new()
var song := Label.new()
var title := Label.new()
var body := Label.new()


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false
	title.add_theme_font_override("font", Komet.title_font(820))
	title.add_theme_font_size_override("font_size", 56)
	title.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	song.add_theme_font_size_override("font_size", 36)
	song.add_theme_color_override("font_color", Komet.ACCENT_SOFT)
	song.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	song.clip_text = true
	body.add_theme_font_size_override("font_size", 32)
	body.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	list.min_width = WIDTH
	list.row_height = 64.0
	list.gap = 10.0
	for n in [title, song, body, list]:
		n.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(n)


# `choice` is the `choice` of the song list state, null while none is open.
func show_state(choice, glow: int) -> void:
	visible = choice != null
	if not visible:
		return
	var texts := PackedStringArray()
	var icons := PackedStringArray()
	for id in choice["options"]:
		texts.append(tr(KEY_OPTIONS[id]))
		icons.append(ICONS[id])
	var name: String = tr(KEY_PATH) % choice["path"]
	if choice.get("tagged", false) or not choice["audio_only"]:
		name = tr(KEY_ROW) % [choice["artist"], choice["title"]]
	title.text = tr(KEY_TITLE)
	song.text = name
	body.text = tr(KEY_BODY)
	list.glow = glow
	list.icons = icons
	list.set_entries(texts, int(choice["focus"]))
	var x := (size.x - WIDTH) * 0.5
	title.position = Vector2(x, 150.0)
	title.size = Vector2(WIDTH, 80.0)
	song.position = Vector2(x, 240.0)
	song.size = Vector2(WIDTH, 50.0)
	body.position = Vector2(x, 320.0)
	body.size = Vector2(WIDTH, 300.0)
	list.position = Vector2(x, 680.0)
	list.size = Vector2(WIDTH, list.custom_minimum_size.y)
