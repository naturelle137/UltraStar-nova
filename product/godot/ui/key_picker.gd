# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# The key choice before a song starts (#862): "Tonart −6 … +6", left and right change it, confirm
# sings the song in that key, cancel closes. The core holds the state (`songs_json().key_pick`);
# the directions, confirm and cancel reach it as for every list, this only draws it.
class_name KeyPicker
extends Control

const WIDTH := 1240.0
const KEY_TITLE := "KEY_PICK_TITLE"
const KEY_BODY := "KEY_PICK_BODY"
const KEY_VALUE := "KEY_PICK_VALUE"
const KEY_ARROWS := "KEY_PICK_ARROWS"
const KEY_ORIGINAL := "KEY_PICK_ORIGINAL"
const KEY_PATH := "SONG_PATH"
const KEY_ROW := "SONG_ROW"

var title := Label.new()
var song := Label.new()
var value := Label.new()
var body := Label.new()


# "+3", "−2", "0": the key as the sign-carrying text of the semitones.
static func key_text(semitones: int) -> String:
	if semitones == 0:
		return "0"
	return ("+%d" if semitones > 0 else "−%d") % absi(semitones)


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
	value.add_theme_font_override("font", Komet.title_font(860))
	value.add_theme_font_size_override("font_size", 150)
	value.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	value.add_theme_color_override("font_shadow_color", Color(Komet.ACCENT, 0.45))
	value.add_theme_constant_override("shadow_outline_size", 22)
	value.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	body.add_theme_font_size_override("font_size", 32)
	body.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	for n in [title, song, value, body]:
		n.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(n)


# `pick` is the `key_pick` of the song list state, null while the picker is closed.
func show_state(pick) -> void:
	visible = pick != null
	if not visible:
		return
	var name: String = tr(KEY_PATH) % pick["path"]
	if str(pick.get("artist", "")) != "" or str(pick.get("title", "")) != "":
		name = tr(KEY_ROW) % [pick["artist"], pick["title"]]
	var key := int(pick["key"])
	title.text = tr(KEY_TITLE)
	song.text = name
	value.text = tr(KEY_ARROWS) % key_text(key)
	body.text = tr(KEY_ORIGINAL) if key == 0 else tr(KEY_VALUE) % key_text(key)
	body.text += "\n" + tr(KEY_BODY)
	var x := (size.x - WIDTH) * 0.5
	title.position = Vector2(x, 150.0)
	title.size = Vector2(WIDTH, 80.0)
	song.position = Vector2(x, 240.0)
	song.size = Vector2(WIDTH, 50.0)
	value.position = Vector2(x, 360.0)
	value.size = Vector2(WIDTH, 200.0)
	body.position = Vector2(x, 640.0)
	body.size = Vector2(WIDTH, 300.0)
