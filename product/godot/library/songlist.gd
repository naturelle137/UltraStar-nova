# Song list view (DR-N25, UID-S3): shows the state of the Rust song list, owns no logic.
# Covers of the visible rows load in the background (CoverCache); the focused one is shown large.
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
const KEY_RESCANNING := "SONGS_RESCANNING"
# Song preparation (ADR-0032): stage names, the progress of the row and panel, the offer.
const STAGE_KEYS := {"decode": "PREP_STAGE_DECODE", "separate": "PREP_STAGE_SEPARATE", "pitch": "PREP_STAGE_PITCH",
	"lyrics": "PREP_STAGE_LYRICS", "assemble": "PREP_STAGE_ASSEMBLE"}
const KEY_PROGRESS := "PREP_PROGRESS"
const KEY_PREPARING := "SONGS_PREPARING"
const KEY_PREPARE_OFFER := "SONGS_PREPARE_OFFER"
const KEY_ROW_NOTE := "SONG_ROW_NOTE"
const KEY_ROW_PREPARING := "SONG_ROW_PREPARING"
const KEY_AUTO := "SONG_AUTO"
const KEY_AUTO_LYRICS_FREE := "SONG_AUTO_LYRICS_FREE"
const KEY_AUTO_SIMPLE := "SONG_AUTO_SIMPLE"
const KEY_ROW_QUEUED := "SONG_ROW_QUEUED"
const KEY_WAITING := "SONGS_PREPARING_WAITING"
const KEY_QUEUE_OFFER := "SONGS_QUEUE_OFFER"
const KEY_DEQUEUE := "SONGS_DEQUEUE_HINT"
const KEY_MODEL_MISSING := "SONGS_MODEL_MISSING"
const QUEUE_STATES := ["queued", "preparing"]
const OFFER_STATES := ["not-prepared", "failed", "fallback-offered"]
const LIST_WIDTH := 1040.0  # long artist, title and reason stay readable beside the large cover

var glow := Komet.Glow.FULL
var cover_cache := CoverCache.new()
var _scan := -1  # scan the cached covers belong to

@onready var message: Label = $Message
@onready var search_box: SearchBox = $Search
@onready var rows_box: FocusList = $Body/Rows
@onready var preview: CoverView = $Body/Preview
@onready var position_label: Label = $Position
@onready var chosen_label: Label = $Chosen
@onready var notice_label: Label = $Notice


func _ready() -> void:
	rows_box.gap = 4.0
	rows_box.min_width = LIST_WIDTH
	notice_label.custom_minimum_size.x = rows_box.min_width
	notice_label.add_theme_stylebox_override("normal", Komet.notice_box())
	notice_label.add_theme_color_override("font_color", Komet.TEXT_FOCUS)


func _exit_tree() -> void:
	cover_cache.clear()  # no decode may outlive the view


# `error` is the translated reason why the last choice did not start, empty without one; it is
# newer than the offer. A running preparation stays on show above it.
func show_state(d: Dictionary, error := "") -> void:
	if d.get("scan", 0) != _scan:  # a new scan may find other files
		_scan = d.get("scan", 0)
		cover_cache.clear()
	var status: String = d["status"]
	if status == "failed":
		message.text = tr(d["reason"])
	else:
		message.text = tr(STATUS_KEYS[status]) if STATUS_KEYS.has(status) else ""
	var query: String = d["query"]
	if status == "ready" and d["total"] == 0:
		message.text = tr(KEY_NO_MATCH)
	if message.text == "" and d["index_error"] != null:
		message.text = tr(d["index_error"])
	message.visible = message.text != ""
	var keyboard = d["keyboard"]
	search_box.visible = keyboard != null or query != ""
	if search_box.visible:
		search_box.show_state(query, keyboard, glow)
	var refused = d["refused"]
	# a full page fits with the chosen song or the reason of a refused one, also beside the search field
	# and the two-line notice of a running preparation
	rows_box.row_height = 36.0 if search_box.visible else 40.0
	if d.get("preparation") != null:
		rows_box.row_height -= 4.0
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
		if r["audio_only"] or (r["artist"] == "" and r["title"] == ""):
			text = tr(KEY_PATH) % r["path"]
		else:
			text = tr(KEY_ROW) % [r["artist"], r["title"]]
		var suffix := ""
		if r.get("preparation") != null:
			suffix = (tr(KEY_ROW_PREPARING) % [text, _progress(r["preparation"])]).substr(text.length())
		elif r.get("queued") != null:
			suffix = (tr(KEY_ROW_QUEUED) % [text, int(r["queued"])]).substr(text.length())
		elif not r["valid"]:
			var combined: String = tr(KEY_ROW_INVALID) % [text, tr(r["reason"])]
			suffix = combined.substr(text.length())
		elif r.get("prepared", false):
			var auto: String = tr(KEY_AUTO_LYRICS_FREE if r.get("flags", []).has("lyrics-free") else KEY_AUTO)
			if r.get("simple_separation", false):
				auto = tr(KEY_AUTO_SIMPLE) % auto
			suffix = (tr(KEY_ROW_NOTE) % [text, auto]).substr(text.length())
		texts.append(text)
		suffixes.append(suffix)
		blocked.append(0 if r["valid"] else 1)
		if r["focus"]:
			focused = i
	rows_box.blocked = blocked
	_show_covers(rows, focused)
	rows_box.suffixes = suffixes
	rows_box.set_entries(texts, focused)
	var listed: bool = d["total"] > 0
	var position: String = tr(KEY_POSITION) % [int(d["focus"]) + 1, int(d["total"])] if listed else ""
	position_label.text = tr(KEY_STATUS) % [position, tr(SORT_KEYS[d["sort"]])] if listed else ""
	if d["rescanning"]:
		var scanning: String = tr(KEY_RESCANNING)
		position_label.text = tr(KEY_STATUS) % [position_label.text, scanning] if listed else scanning
	var c = d["chosen"]
	chosen_label.text = tr(KEY_CHOSEN) % (tr(KEY_ROW) % [c["artist"], c["title"]]) if c != null else ""
	chosen_label.visible = keyboard == null and c != null and refused == null
	var prep = d.get("preparation")
	var focused_state = d["readiness"]["state"] if d.get("readiness") != null else ""
	var lines := PackedStringArray()
	if prep != null:
		var running: String = tr(KEY_PREPARING) % [tr(KEY_PATH) % prep["path"], _progress(prep)]
		if prep["waiting"] > 0:
			running = tr(KEY_WAITING) % [running, int(prep["waiting"])]
		lines.append(running)
	if error != "":
		lines.append(error)
	elif keyboard == null:
		if QUEUE_STATES.has(focused_state):
			lines.append(tr(KEY_DEQUEUE))
		elif OFFER_STATES.has(focused_state):
			lines.append(tr(KEY_PREPARE_OFFER if prep == null else KEY_QUEUE_OFFER))
		# without the model the result is weaker: say so before and while preparing, in the status
		# line, so the notice stays two lines and the page fits
		if d.get("separation_model_missing", false) and (OFFER_STATES.has(focused_state) or QUEUE_STATES.has(focused_state)):
			position_label.text = tr(KEY_STATUS) % [position_label.text, tr(KEY_MODEL_MISSING)]
	var joined := "\n".join(lines)
	notice_label.text = joined
	if refused != null:
		var name: String = tr(KEY_PATH) % refused["path"]
		if not refused["audio_only"] and (refused["artist"] != "" or refused["title"] != ""):
			name = tr(KEY_ROW) % [refused["artist"], refused["title"]]
		notice_label.text = tr(KEY_REFUSED) % [name, tr(refused["reason"])]
	notice_label.visible = notice_label.text != ""
	if prep != null:
		chosen_label.visible = false  # the preparation notice takes its place


# "separate 42 %": the stage of a preparation and its overall progress.
func _progress(p: Dictionary) -> String:
	var stage = p.get("stage")
	var name: String = tr(STAGE_KEYS[stage]) if stage != null and STAGE_KEYS.has(stage) else ""
	var fraction = p.get("progress")
	return tr(KEY_PROGRESS) % [name, int(round(100.0 * (fraction if fraction != null else 0.0)))]


# Textures of the rows on screen and the large cover of the focused one; the focused cover loads
# first.
func _show_covers(rows: Array, focused: int) -> void:
	var paths := PackedStringArray()
	for r in rows:
		var path = r.get("cover")
		paths.append("" if path == null else path)
	var wanted := PackedStringArray()
	if focused >= 0 and paths[focused] != "":
		wanted.append(paths[focused])
	for path in paths:
		if path != "" and not wanted.has(path):
			wanted.append(path)
	cover_cache.update(wanted)
	var textures := []
	for path in paths:
		textures.append(cover_cache.texture(path))
	rows_box.covers = textures
	preview.visible = focused >= 0
	preview.show_cover(textures[focused] if focused >= 0 else null, glow)
