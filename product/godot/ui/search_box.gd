# Search field and on-screen keyboard of the song list (UID-S3, Komet UID-L1..L3). The focused
# key carries outline, glow and a thicker stroke, so focus is visible without colour alone.
# Presentation only: query, keys and cursor come from the Rust core.
class_name SearchBox
extends Control

const WIDTH := 1100.0
const FIELD := 34.0
const KEY := Vector2(88, 34)
const GAP := 6.0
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
	if focused and glow == Komet.Glow.FULL:
		for k in range(1, 5):
			draw_rect(r.grow(k * 1.5), Color(Komet.ACCENT, 0.4 / k), false, 1.5)
	draw_rect(r, Komet.FILL if focused else Komet.BACKGROUND, true)
	draw_rect(r, Komet.ACCENT if focused else Color(Komet.ACCENT, 0.25), false, 3.0 if focused else 1.0)


func _draw() -> void:
	var font := ThemeDB.fallback_font
	var width := maxf(size.x, custom_minimum_size.x)
	var cursor := "_" if keyboard != null else ""
	_box(Rect2(0, 0, width, FIELD - 4.0), false)
	draw_string(font, Vector2(18, FIELD * 0.5 + 5.0), tr(KEY_SEARCH) % (query + cursor),
		HORIZONTAL_ALIGNMENT_LEFT, width - 36.0, 20, Komet.TEXT_FOCUS)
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
		var s := 20
		while s > 10 and font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, s).x > KEY.x - 8.0:
			s -= 1
		draw_string(font, Vector2(r.position.x, r.position.y + KEY.y * 0.5 + s * 0.35), text,
			HORIZONTAL_ALIGNMENT_CENTER, KEY.x, s, Komet.TEXT_FOCUS if focused else Komet.TEXT)
