# Song list view (DR-N25, UID-S3): shows the state of the Rust song list, owns no logic.
# Every string comes from the translation catalogues in i18n/ (DR-IF15); reason codes of songs
# that cannot be sung are catalogue ids themselves.
extends VBoxContainer

const STATUS_KEYS := {
	"scanning": "SONGS_SCANNING", "no-folder": "SONGS_NO_FOLDER", "empty": "SONGS_EMPTY",
}
const SORT_KEYS := {"artist": "SONGS_SORT_ARTIST", "title": "SONGS_SORT_TITLE"}
const KEY_ROW := "SONG_ROW"
const KEY_ROW_FOCUS := "SONG_ROW_FOCUS"
const KEY_PATH := "SONG_PATH"
const KEY_PATH_FOCUS := "SONG_PATH_FOCUS"
const KEY_ROW_INVALID := "SONG_ROW_INVALID"
const KEY_POSITION := "SONGS_POSITION"
const KEY_CHOSEN := "SONGS_CHOSEN"
const COLOR_FOCUS := Color(1.0, 0.85, 0.2)
const COLOR_NORMAL := Color(0.9, 0.9, 0.95)
const COLOR_INVALID := Color(0.65, 0.65, 0.7)

@onready var message: Label = $Message
@onready var rows_box: VBoxContainer = $Rows
@onready var position_label: Label = $Position
@onready var sort_label: Label = $Sort
@onready var chosen_label: Label = $Chosen


func show_state(d: Dictionary) -> void:
	var status: String = d["status"]
	if status == "failed":
		message.text = tr(d["reason"])
	else:
		message.text = tr(STATUS_KEYS[status]) if STATUS_KEYS.has(status) else ""
	message.visible = message.text != ""
	var rows: Array = d["rows"]
	while rows_box.get_child_count() > rows.size():
		var c := rows_box.get_child(rows_box.get_child_count() - 1)
		rows_box.remove_child(c)
		c.queue_free()
	while rows_box.get_child_count() < rows.size():
		var l := Label.new()
		l.add_theme_font_size_override("font_size", 22)
		rows_box.add_child(l)
	for i in rows.size():
		_show_row(rows_box.get_child(i), rows[i])
	var listed: bool = d["total"] > 0
	position_label.text = tr(KEY_POSITION) % [int(d["focus"]) + 1, int(d["total"])] if listed else ""
	sort_label.text = tr(SORT_KEYS[d["sort"]]) if listed else ""
	var c = d["chosen"]
	chosen_label.text = tr(KEY_CHOSEN) % (tr(KEY_ROW) % [c["artist"], c["title"]]) if c != null else ""


func _show_row(l: Label, r: Dictionary) -> void:
	var focus: bool = r["focus"]
	var text: String
	if r["artist"] == "" and r["title"] == "":
		text = tr(KEY_PATH_FOCUS if focus else KEY_PATH) % r["path"]  # no readable metadata
	else:
		text = tr(KEY_ROW_FOCUS if focus else KEY_ROW) % [r["artist"], r["title"]]
	if not r["valid"]:
		text = tr(KEY_ROW_INVALID) % [text, tr(r["reason"])]
	l.text = text
	var color := COLOR_FOCUS if focus else (COLOR_NORMAL if r["valid"] else COLOR_INVALID)
	l.add_theme_color_override("font_color", color)
