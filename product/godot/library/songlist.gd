# Song list view (DR-N25, UID-S3): shows the state of the Rust song list, owns no logic.
# Every string comes from the translation catalogues in i18n/ (DR-IF15); reason codes of songs
# that cannot be sung are catalogue ids themselves.
extends VBoxContainer

const STATUS_KEYS := {
	"scanning": "SONGS_SCANNING", "no-folder": "SONGS_NO_FOLDER", "empty": "SONGS_EMPTY",
}
const SORT_KEYS := {"artist": "SONGS_SORT_ARTIST", "title": "SONGS_SORT_TITLE", "recent": "SONGS_SORT_RECENT",
	"relevance": "SONGS_SORT_RELEVANCE"}
const KEYBOARD_ROWS := 5  # list rows that stay beside the open on-screen keyboard
const KEY_NO_MATCH := "SONGS_NO_MATCH"
const KEY_STATUS := "SONGS_STATUS"
const KEY_ROW := "SONG_ROW"
const KEY_PATH := "SONG_PATH"
const KEY_ROW_INVALID := "SONG_ROW_INVALID"
const KEY_POSITION := "SONGS_POSITION"
const KEY_CHOSEN := "SONGS_CHOSEN"
const KEY_REFUSED := "SONGS_REFUSED"

var glow := Komet.Glow.FULL

@onready var message: Label = $Message
@onready var search_box: SearchBox = $Search
@onready var rows_box: FocusList = $Rows
@onready var position_label: Label = $Position
@onready var chosen_label: Label = $Chosen
@onready var notice_label: Label = $Notice


func _ready() -> void:
	rows_box.gap = 4.0
	rows_box.min_width = 1100.0  # long artist, title and reason stay readable
	notice_label.custom_minimum_size.x = rows_box.min_width
	notice_label.add_theme_stylebox_override("normal", Komet.notice_box())


func show_state(d: Dictionary) -> void:
	var status: String = d["status"]
	if status == "failed":
		message.text = tr(d["reason"])
	else:
		message.text = tr(STATUS_KEYS[status]) if STATUS_KEYS.has(status) else ""
	var query: String = d["query"]
	if status == "ready" and d["total"] == 0:
		message.text = tr(KEY_NO_MATCH)
	message.visible = message.text != ""
	var keyboard = d["keyboard"]
	search_box.visible = keyboard != null or query != ""
	if search_box.visible:
		search_box.show_state(query, keyboard, glow)
	var refused = d["refused"]
	# a full page fits with the chosen song or the reason of a refused one, also beside the search field
	rows_box.row_height = 36.0 if search_box.visible else 40.0
	var rows: Array = d["rows"]
	if keyboard != null:
		var at := 0
		for i in rows.size():
			if rows[i]["focus"]:
				at = i
		var from := clampi(at - KEYBOARD_ROWS / 2, 0, maxi(rows.size() - KEYBOARD_ROWS, 0))
		rows = rows.slice(from, from + KEYBOARD_ROWS)
	var texts := PackedStringArray()
	var blocked := PackedByteArray()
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
		blocked.append(0 if r["valid"] else 1)
		if r["focus"]:
			focused = i
	rows_box.blocked = blocked
	rows_box.suffixes = suffixes
	rows_box.set_entries(texts, focused)
	var listed: bool = d["total"] > 0
	var position: String = tr(KEY_POSITION) % [int(d["focus"]) + 1, int(d["total"])] if listed else ""
	position_label.text = tr(KEY_STATUS) % [position, tr(SORT_KEYS[d["sort"]])] if listed else ""
	var c = d["chosen"]
	chosen_label.text = tr(KEY_CHOSEN) % (tr(KEY_ROW) % [c["artist"], c["title"]]) if c != null else ""
	chosen_label.visible = keyboard == null and c != null and refused == null
	notice_label.visible = refused != null
	if refused != null:
		var name: String = tr(KEY_PATH) % refused["path"]
		if refused["artist"] != "" or refused["title"] != "":
			name = tr(KEY_ROW) % [refused["artist"], refused["title"]]
		notice_label.text = tr(KEY_REFUSED) % [name, tr(refused["reason"])]
