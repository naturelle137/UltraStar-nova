# Song list view (DR-N25, UID-S3): shows the state of the Rust song list, owns no logic.
# Every string comes from the translation catalogues in i18n/ (DR-IF15); reason codes of songs
# that cannot be sung are catalogue ids themselves.
extends VBoxContainer

const STATUS_KEYS := {
	"scanning": "SONGS_SCANNING", "no-folder": "SONGS_NO_FOLDER", "empty": "SONGS_EMPTY",
}
const SORT_KEYS := {"artist": "SONGS_SORT_ARTIST", "title": "SONGS_SORT_TITLE"}
const KEY_ROW := "SONG_ROW"
const KEY_PATH := "SONG_PATH"
const KEY_ROW_INVALID := "SONG_ROW_INVALID"
const KEY_POSITION := "SONGS_POSITION"
const KEY_CHOSEN := "SONGS_CHOSEN"

@onready var message: Label = $Message
@onready var rows_box: FocusList = $Rows
@onready var position_label: Label = $Position
@onready var sort_label: Label = $Sort
@onready var chosen_label: Label = $Chosen


func _ready() -> void:
	rows_box.row_height = 42.0
	rows_box.gap = 4.0
	rows_box.min_width = 1100.0  # long artist, title and reason stay readable


func show_state(d: Dictionary) -> void:
	var status: String = d["status"]
	if status == "failed":
		message.text = tr(d["reason"])
	else:
		message.text = tr(STATUS_KEYS[status]) if STATUS_KEYS.has(status) else ""
	message.visible = message.text != ""
	var rows: Array = d["rows"]
	var texts := PackedStringArray()
	var dimmed := PackedByteArray()
	var suffixes := PackedStringArray()
	var focused := -1
	for i in rows.size():
		var r: Dictionary = rows[i]
		var text: String
		if r["artist"] == "" and r["title"] == "":
			text = tr(KEY_PATH) % r["path"]
		else:
			text = tr(KEY_ROW) % [r["artist"], r["title"]]
		var suffix := ""
		if not r["valid"]:
			var combined: String = tr(KEY_ROW_INVALID) % [text, tr(r["reason"])]
			suffix = combined.substr(text.length())
		texts.append(text)
		suffixes.append(suffix)
		dimmed.append(0 if r["valid"] else 1)
		if r["focus"]:
			focused = i
	rows_box.dimmed = dimmed
	rows_box.suffixes = suffixes
	rows_box.set_entries(texts, focused)
	var listed: bool = d["total"] > 0
	position_label.text = tr(KEY_POSITION) % [int(d["focus"]) + 1, int(d["total"])] if listed else ""
	sort_label.text = tr(SORT_KEYS[d["sort"]]) if listed else ""
	var c = d["chosen"]
	chosen_label.text = tr(KEY_CHOSEN) % (tr(KEY_ROW) % [c["artist"], c["title"]]) if c != null else ""
