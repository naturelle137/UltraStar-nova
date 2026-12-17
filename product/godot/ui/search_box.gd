# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Search field and on-screen keyboard of the song list (UID-S3, Komet UID-L1..L3). The focused
# key carries outline, glow and a thicker stroke, so focus is visible without colour alone.
# Presentation only: query, keys and cursor come from the Rust core.
class_name SearchBox
extends Control

const WIDTH := 1100.0
const FIELD := 72.0
const KEY := Vector2(94, 62)
const GAP := 10.0
const KEY_IDS := {" ": "NAME_SPACE", "del": "NAME_DEL", "done": "NAME_DONE"}
const KEY_SEARCH := "SONGS_SEARCH"

var query := ""
var keyboard = null  # {keys, columns, cursor} while the keyboard is open
var glow := Komet.Glow.FULL


func show_state(text: String, keys, level: int) -> void:
	query = text
	keyboard = keys
	glow = level
	var height := FIELD
	if keyboard != null:
		height += ceilf(keyboard["keys"].size() / float(keyboard["columns"])) * (KEY.y + GAP) + GAP
	custom_minimum_size = Vector2(WIDTH, height)
	queue_redraw()


func key_text(id: String) -> String:
	return tr(KEY_IDS[id]) if KEY_IDS.has(id) else id.to_upper()


func _box(r: Rect2, focused: bool) -> void:
	Komet.box(self, r, Komet.ACCENT if focused else Color(Komet.ACCENT, 0.22), minf(r.size.y * 0.35, 20.0),
		3.0 if focused else 1.5, glow if focused else Komet.Glow.REDUCED, Color(Komet.FILL, 0.95 if focused else 0.8), 16.0)


func _draw() -> void:
	var font := Komet.text_font(800)
	var width := maxf(size.x, custom_minimum_size.x)
	var cursor := "_" if keyboard != null else ""
	var field := Rect2(0, 0, width, FIELD - 12.0)
	Komet.box(self, field, Komet.ACCENT if keyboard != null else Color(Komet.ACCENT, 0.5), field.size.y * 0.5, 3.0, glow,
		Color(Komet.FILL, 0.92), 18.0)
	Komet.icon(self, "search", Vector2(40, field.size.y * 0.5), 30.0, Komet.ACCENT, 3.5)
	Komet.draw(self, font, Vector2(72, field.size.y * 0.5 + 11.0), tr(KEY_SEARCH) % (query + cursor),
		HORIZONTAL_ALIGNMENT_LEFT, width - 100.0, 30, Komet.TEXT_FOCUS)
	if keyboard == null:
		return
	var columns := int(keyboard["columns"])
	var left := (width - columns * (KEY.x + GAP) + GAP) * 0.5
	var keys: Array = keyboard["keys"]
	for i in keys.size():
		var r := Rect2(Vector2(left + (i % columns) * (KEY.x + GAP), FIELD + GAP + (i / columns) * (KEY.y + GAP)), KEY)
		var focused := i == int(keyboard["cursor"])
		_box(r, focused)
		var text := key_text(keys[i])
		var s := Komet.fit_size(font, text, KEY.x - 12.0, 30, 12)
		Komet.draw(self, font, Vector2(r.position.x, r.position.y + KEY.y * 0.5 + s * 0.36), text,
			HORIZONTAL_ALIGNMENT_CENTER, KEY.x, s, Komet.TEXT_FOCUS if focused else Komet.TEXT)
