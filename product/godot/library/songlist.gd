# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Song list view (DR-N25, UID-S3): shows the state of the Rust song list, owns no logic. The page
# of rows is a cover carousel on the comet path (CoverCarousel); the focused cover is shown large
# (CoverView) and blurred behind the screen (Backdrop, by main.gd). Covers of the visible rows
# load in the background (CoverCache).
# Every string comes from the translation catalogues in i18n/ (DR-IF15); reason codes of songs
# that cannot be sung are catalogue ids themselves.
extends Control

signal filter_changed(filter: Dictionary)  # the full new filter, for the core command `filter`
signal group_cycled  # the grouping row of the filter panel: the core takes the next grouping
signal collection_cleared  # "clear all" of the filter panel also shows all collections' songs

const STATUS_KEYS := {
	"scanning": "SONGS_SCANNING", "no-folder": "SONGS_NO_FOLDER", "empty": "SONGS_EMPTY",
}
const SORT_KEYS := {"artist": "SONGS_SORT_ARTIST", "title": "SONGS_SORT_TITLE", "recent": "SONGS_SORT_RECENT",
	"relevance": "SONGS_SORT_RELEVANCE"}
const KEYBOARD_ROWS := 5  # list rows that stay beside the open on-screen keyboard
# Grouping (WP-M5-04): the header line names the group of the focused song, its size and position.
const KEY_GROUP_LINE := "GROUP_LINE"
const GROUP_MISSING := {"artist": "GROUP_MISSING_ARTIST", "genre": "GROUP_MISSING_GENRE",
	"language": "GROUP_MISSING_LANGUAGE", "decade": "GROUP_MISSING_DECADE"}
const KEY_SURPRISE_NONE := "SONGS_SURPRISE_NONE"
const KEY_NO_MATCH := "SONGS_NO_MATCH"
const KEY_NO_MATCH_FILTER := "SONGS_NO_MATCH_FILTER"
const KEY_FILTER_ACTIVE := "FILTER_ACTIVE"
const KEY_COLLECTION_FACET := "COLLECTION_FACET"
const KEY_COLLECTION_UNAVAILABLE := "COLLECTION_UNAVAILABLE"
const KEY_COLLECTION_CHIP := "COLLECTION_CHIP"
const KEY_COLLECTION_CHIP_MORE := "COLLECTION_CHIP_MORE"
const CHIPS_SHOWN := 2  # collection chips under a title; the others are counted
const FILTER_LINE := 36.0  # the active-filter line pushes search and list down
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
const KEY_AUTO_MONO := "SONG_AUTO_MONO"
const KEY_GENRE_DERIVED := {"artist": "SONG_GENRE_ARTIST", "online": "SONG_GENRE_ONLINE"}  # "Genre: %s (from the artist)" (#861)
const KEY_AUTO_SOURCE := "SONG_AUTO_SOURCE"  # "%s, words: %s" (PFS-53)
const LYRICS_SOURCE_KEYS := {"tag": "SONG_SRC_TAG", "lrc": "SONG_SRC_LRC", "online": "SONG_SRC_ONLINE", "asr": "SONG_SRC_ASR"}
const KEY_AUTO_CONTOUR := "SONG_AUTO_CONTOUR"
const KEY_HAND_MADE := "SONG_HAND_MADE"
# Correction path (ML-A7): export of a prepared song as classic .txt, and the corrected song.
const KEY_EXPORT_HINT := "SONGS_EXPORT_HINT"
const KEY_EXPORTED := "SONGS_EXPORTED"
const KEY_EXPORT_FAILED := "SONGS_EXPORT_FAILED"
const KEY_CORRECTED := "SONG_CORRECTED"
const KEY_ROW_QUEUED := "SONG_ROW_QUEUED"
const KEY_WAITING := "SONGS_PREPARING_WAITING"
const KEY_QUEUE_OFFER := "SONGS_QUEUE_OFFER"
const KEY_DEQUEUE := "SONGS_DEQUEUE_HINT"
const KEY_WAITING_ONLY := "SONGS_WAITING"
const KEY_MODEL_MISSING := "SONGS_MODEL_MISSING"
const KEY_WORDS_MODEL_MISSING := "SONGS_WORDS_MODEL_MISSING"
const KEY_MODELS_MISSING := "SONGS_MODELS_MISSING"
const KEY_NO_WORDS := "SONG_NO_WORDS_MODEL"
const QUEUE_STATES := ["queued", "preparing"]
const OFFER_STATES := ["not-prepared", "failed", "fallback-offered"]
const LIST_WIDTH := 1040.0  # long artist, title and reason stay readable under the large cover
const KEYBOARD_SCALE := 0.56  # the carousel shrinks below the open on-screen keyboard
const TOP := 150.0  # below the screen header
const NOTICE_WIDTH := 1180.0
const HINTS_ROOM := 120.0  # the button hints at the bottom
const CLEARANCE := 8.0  # between the carousel and the line or notice below it

var glow := Komet.Glow.FULL
var header_room := 0.0:  # right edge of what main.gd draws in the header: the status stays right of it
	set(v):
		if v != header_room:
			header_room = v
			_layout.call_deferred()
var cover_cache := CoverCache.new()
var _scan := -1  # scan the cached covers belong to

@onready var message: Label = $Message
@onready var search_box: SearchBox = $Search
@onready var rows_box: CoverCarousel = $Body/Rows
@onready var preview: CoverView = $Body/Preview
@onready var position_label: Label = $Position
@onready var chosen_label: Label = $Chosen
@onready var notice_label: Label = $Notice


var focused_cover: Texture2D  # for the backdrop
const SingChoice := preload("res://ui/sing_choice.gd")
var sing_choice := SingChoice.new()
var key_picker := KeyPicker.new()
var filter_panel := FilterPanel.new()
var collection_panel := CollectionPanel.new()
var surprise_hint := ControllerHints.new()  # header row: the key of "Überrasch mich"
var filter_label := Label.new()
var group_label := Label.new()
var _listed := false  # a list is on show: the filter can be opened
var _empty := false  # the filter leaves no song
var _choosing := false  # the filter panel, the collections or the sing choice replace the list


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	rows_box.gap = 4.0
	rows_box.min_width = LIST_WIDTH
	notice_label.custom_minimum_size.x = NOTICE_WIDTH
	notice_label.add_theme_stylebox_override("normal", Komet.notice_box())
	notice_label.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	notice_label.add_theme_font_size_override("font_size", 28)
	notice_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	for l in [message, chosen_label]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	message.add_theme_font_size_override("font_size", 40)
	message.add_theme_font_override("font", Komet.title_font(800))
	position_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	position_label.add_theme_color_override("font_color", Komet.TEXT_DIM)
	position_label.add_theme_font_size_override("font_size", 30)
	chosen_label.add_theme_color_override("font_color", Komet.ACCENT_SOFT)
	filter_label.add_theme_color_override("font_color", Komet.ACCENT_SOFT)
	filter_label.add_theme_font_override("font", Komet.text_font(800))
	filter_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	filter_label.clip_text = true
	filter_label.visible = false
	group_label.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	group_label.add_theme_font_override("font", Komet.text_font(800))
	group_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	group_label.clip_text = true
	group_label.visible = false
	surprise_hint.show_hints([["surprise", "HINTS_SURPRISE"]])
	surprise_hint.visible = false
	add_child(surprise_hint)
	add_child(filter_label)
	add_child(group_label)
	add_child(filter_panel)
	add_child(collection_panel)
	add_child(sing_choice)
	add_child(key_picker)
	filter_panel.group_cycled.connect(func() -> void: group_cycled.emit())
	filter_panel.changed.connect(func(f: Dictionary) -> void: filter_changed.emit(f))
	filter_panel.cleared.connect(func() -> void: collection_cleared.emit())
	visibility_changed.connect(func() -> void:
		if not is_visible_in_tree():
			filter_panel.close_panel()
			collection_panel.close_panel())
	resized.connect(_layout)
	_layout()


func filter_open() -> bool:
	return filter_panel.open


func collections_open() -> bool:
	return collection_panel.open


# The key picker (Tonart) of the focused song is on show.
func key_pick_open() -> bool:
	return key_picker.visible


# The choice between singing an unprepared song now and preparing it is on show.
func choice_open() -> bool:
	return sing_choice.visible


# False while there is no list.
func open_collections() -> bool:
	if not _listed or filter_panel.open:
		return false
	collection_panel.open_panel()
	return true


# False while there is no list to filter.
func open_filter() -> bool:
	if not _listed:
		return false
	filter_panel.open_panel(_empty)
	return true


func _process(_delta: float) -> void:
	if is_visible_in_tree():
		_place_preview()


# Everything is placed by hand in the 1920x1080 design space (UID-F5).
func _layout() -> void:
	var w := size.x
	var h := size.y
	var keyboard := search_box.visible and search_box.keyboard != null
	var dy := FILTER_LINE if filter_label.visible else 0.0
	filter_label.position = Vector2(70.0, TOP - 44.0)
	filter_label.size = Vector2(w - 140.0, FILTER_LINE)
	# the group line sits right under the filter line, whatever height its font gives that line
	group_label.position = Vector2(70.0, TOP - 44.0 + (filter_label.size.y if filter_label.visible else 0.0))
	group_label.size = Vector2(w - 140.0, FILTER_LINE)
	if group_label.visible:
		dy += FILTER_LINE
	search_box.position = Vector2((w - SearchBox.WIDTH) * 0.5, TOP - 30.0 + dy)
	search_box.size = search_box.custom_minimum_size
	var top := TOP + dy
	filter_panel.position = Vector2((w - FilterPanel.WIDTH) * 0.5, TOP - 10.0)
	collection_panel.position = Vector2((w - CollectionPanel.WIDTH) * 0.5, TOP - 10.0)
	if search_box.visible:
		top = search_box.position.y + search_box.custom_minimum_size.y + 20.0
	notice_label.size = Vector2(NOTICE_WIDTH, 0)
	notice_label.reset_size()
	notice_label.position = Vector2((w - notice_label.size.x) * 0.5, h - HINTS_ROOM - notice_label.size.y - 10.0)
	chosen_label.size = Vector2(w, 40)
	chosen_label.position = Vector2(0, notice_label.position.y - 48.0 if notice_label.visible else h - HINTS_ROOM - 44.0)
	var floor_y := h - HINTS_ROOM
	if chosen_label.visible:
		floor_y = chosen_label.position.y
	elif notice_label.visible:
		floor_y = notice_label.position.y
	var k := KEYBOARD_SCALE if keyboard else 1.0
	k = minf(k, (floor_y - CLEARANCE - top) / CoverCarousel.CONTENT_HEIGHT)
	rows_box.scale = Vector2(k, k)
	rows_box.size = Vector2(w, h - TOP - dy - HINTS_ROOM - 40.0)
	rows_box.position = Vector2(w * (1.0 - k) * 0.5, top)
	message.size = Vector2(w * 0.8, 0)
	message.position = Vector2(w * 0.1, h * 0.42)
	# the status line keeps to the right of the screen title; long notes (missing model) get a smaller font
	var room := w - 90.0 - header_room if header_room > 0.0 else w * 0.6
	var fs := Komet.fit_size(position_label.get_theme_font("font"), position_label.text, room, 30, 18)
	position_label.add_theme_font_size_override("font_size", fs)
	position_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	position_label.clip_text = true
	position_label.size = Vector2(room, 40)
	position_label.position = Vector2(w - 70.0 - room, 62.0 + (30 - fs) * 0.5)
	_place_surprise_hint(fs)
	_place_preview()


# The hint of the surprise pick sits in the header row between the screen title and the status line; it is
# left out when the status is so long that the two would meet.
func _place_surprise_hint(status_font_size: int) -> void:
	var font := position_label.get_theme_font("font")
	var status_w := minf(font.get_string_size(position_label.text, HORIZONTAL_ALIGNMENT_LEFT, -1, status_font_size).x, position_label.size.x)
	var hint_w := surprise_hint._width(1.0) + 4.0
	var x := size.x - 70.0 - status_w - 40.0 - hint_w
	var from := maxf(header_room, 330.0) + 30.0
	surprise_hint.size = Vector2(hint_w, ControllerHints.HEIGHT + 4.0)
	surprise_hint.position = Vector2(x, 80.0 - surprise_hint.size.y * 0.5)
	surprise_hint.visible = _listed and not _empty and not _choosing and not (search_box.visible and search_box.keyboard != null) and x >= from


func _place_preview() -> void:
	var r := rows_box.focused_rect()
	var k := rows_box.scale.x
	preview.position = rows_box.position + r.position * k
	preview.size = Vector2(CoverCarousel.FOCUS_SIDE, CoverCarousel.FOCUS_SIDE)
	preview.scale = Vector2(r.size.x * k / CoverCarousel.FOCUS_SIDE, r.size.y * k / CoverCarousel.FOCUS_SIDE)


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
	var active = d.get("filter")  # null without a filter
	var collection = d.get("collection")  # the collection shown, null without one
	var narrowed: bool = active != null or collection != null
	_listed = status == "ready" and d.has("facets")
	_empty = status == "ready" and d["total"] == 0 and narrowed
	if status == "ready" and d["total"] == 0:
		message.text = tr(KEY_NO_MATCH_FILTER if narrowed else KEY_NO_MATCH)
	filter_label.text = _filter_line(active if active != null else {}, collection) if narrowed else ""
	filter_label.visible = narrowed
	filter_label.add_theme_font_size_override("font_size", Komet.fit_size(filter_label.get_theme_font("font"),
		filter_label.text, w_filter(), 28, 18))
	filter_panel.glow = glow
	filter_panel.collection_shown = collection != null
	var group = d.get("group")  # the grouping of the list, null without one
	filter_panel.show_state(d.get("facets", {}), active if active != null else {}, group["by"] if group != null else "")
	group_label.text = _group_line(group) if group != null and d["total"] > 0 else ""
	group_label.visible = group_label.text != ""
	group_label.add_theme_font_size_override("font_size", Komet.fit_size(group_label.get_theme_font("font"),
		group_label.text, w_filter(), 28, 18))
	collection_panel.glow = glow
	if not _listed:
		filter_panel.close_panel()
		collection_panel.close_panel()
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
	var titles := PackedStringArray()
	var subtitles := PackedStringArray()
	var chips := []
	var facts := []
	var tz_s := SongFacts.local_offset_s()
	var focused := -1
	for i in rows.size():
		var r: Dictionary = rows[i]
		var text: String
		if (r["audio_only"] and not r.get("tagged", false)) or (r["artist"] == "" and r["title"] == ""):
			text = tr(KEY_PATH) % r["path"]
		else:
			text = tr(KEY_ROW) % [r["artist"], r["title"]]
		var suffix := ""
		if r.get("preparation") != null:
			suffix = (tr(KEY_ROW_PREPARING) % [text, _progress(r["preparation"])]).substr(text.length())
		elif r.get("queued") != null:
			suffix = (tr(KEY_ROW_QUEUED) % [text, Fmt.integer(int(r["queued"]))]).substr(text.length())
		elif not r["valid"]:
			var combined: String = tr(KEY_ROW_INVALID) % [text, tr(r["reason"])]
			suffix = combined.substr(text.length())
		elif r.get("wordless", false) and d.get("recognition_model_missing", false):
			# never a silent `la`: the song says why it has no words (also as a song folder)
			var note: String = tr(KEY_NO_WORDS)
			if r.get("contour", false):
				note = tr(KEY_AUTO_CONTOUR) % note
			suffix = (tr(KEY_ROW_NOTE) % [text, note]).substr(text.length())
		elif r.get("hand_made", false):
			# the player's own chart, fitted to the file's audio: a classic song, scored by its notes
			suffix = (tr(KEY_ROW_NOTE) % [text, tr(KEY_HAND_MADE)]).substr(text.length())
		elif r.get("prepared", false):
			var auto: String = tr(KEY_AUTO_LYRICS_FREE if r.get("flags", []).has("lyrics-free") else KEY_AUTO)
			if LYRICS_SOURCE_KEYS.has(r.get("lyrics_source", "")):
				auto = tr(KEY_AUTO_SOURCE) % [auto, tr(LYRICS_SOURCE_KEYS[r["lyrics_source"]])]
			if r.get("simple_separation", false):
				auto = tr(KEY_AUTO_SIMPLE) % auto
			if r.get("mono_source", false):
				auto = tr(KEY_AUTO_MONO) % auto
			if r.get("contour", false):  # the reduced scoring mode, ADR-0034
				auto = tr(KEY_AUTO_CONTOUR) % auto
			suffix = (tr(KEY_ROW_NOTE) % [text, auto]).substr(text.length())
		elif r.get("contour", false):
			# the `.txt` the game wrote into the song folder: still scored by the contour while unedited
			suffix = (tr(KEY_ROW_NOTE) % [text, tr(KEY_AUTO_CONTOUR) % tr(KEY_AUTO)]).substr(text.length())
		elif r.get("manual_intervention", false):
			# an exported prepared song that was edited: a classic song, scored by its notes
			suffix = (tr(KEY_ROW_NOTE) % [text, tr(KEY_CORRECTED)]).substr(text.length())
		texts.append(text)
		suffixes.append(suffix)
		var plain: bool = (r["audio_only"] and not r.get("tagged", false)) or (r["artist"] == "" and r["title"] == "")
		titles.append(text if plain else (r["title"] if r["title"] != "" else text))
		subtitles.append("" if plain else r["artist"])
		chips.append(_chips(suffix, r))
		facts.append(SongFacts.line(r, tz_s) if r["focus"] else {})
		blocked.append(0 if r["valid"] else 1)
		if r["focus"]:
			focused = i
	rows_box.rows = rows
	rows_box.titles = titles
	rows_box.subtitles = subtitles
	rows_box.chips = chips
	rows_box.facts = facts
	rows_box.blocked = blocked
	_show_covers(rows, focused)
	rows_box.suffixes = suffixes
	rows_box.set_entries(texts, focused)
	var listed: bool = d["total"] > 0
	var position: String = tr(KEY_POSITION) % [Fmt.integer(int(d["focus"]) + 1), Fmt.integer(int(d["total"]))] if listed else ""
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
		var waiting := int(prep["waiting"])
		# the chip of the focused song already shows its progress: the notice does not repeat it
		if rows.any(func(r: Dictionary) -> bool: return r["focus"] and r.get("preparation") != null):
			if waiting > 0:
				lines.append(tr(KEY_WAITING_ONLY) % Fmt.integer(waiting))
		else:
			var running: String = tr(KEY_PREPARING)
			var progress := _progress(prep)
			if waiting > 0:
				running = tr(KEY_WAITING) % [running, Fmt.integer(waiting)]
			var name := _fit_name(running % ["", progress], tr(KEY_PATH) % prep["path"])
			lines.append(running % [name, progress])
	var export = d.get("export")
	if export != null:
		if export["ok"]:
			var done: String = tr(KEY_EXPORTED)
			lines.append(done % _fit_name(done % "", export["file"]))
		else:
			lines.append(tr(KEY_EXPORT_FAILED) % tr(export["reason"]))
	elif error != "":
		lines.append(error)
	elif d.get("no_surprise", false):
		lines.append(tr(KEY_SURPRISE_NONE))
	elif keyboard == null:
		if rows.any(func(r: Dictionary) -> bool: return r["focus"] and r.get("exportable", false)):
			lines.append(tr(KEY_EXPORT_HINT))
		elif QUEUE_STATES.has(focused_state):
			lines.append(tr(KEY_DEQUEUE))
		elif OFFER_STATES.has(focused_state):
			lines.append(tr(KEY_PREPARE_OFFER if prep == null else KEY_QUEUE_OFFER))
		# without a model the result is weaker: say so before and while preparing, in the status
		# line, so the notice stays two lines and the page fits
		var missing := ""
		if d.get("recognition_model_missing", false):
			missing = KEY_MODELS_MISSING if d.get("separation_model_missing", false) else KEY_WORDS_MODEL_MISSING
		elif d.get("separation_model_missing", false):
			missing = KEY_MODEL_MISSING
		if missing != "" and (OFFER_STATES.has(focused_state) or QUEUE_STATES.has(focused_state)):
			position_label.text = tr(KEY_STATUS) % [position_label.text, tr(missing)]
	var joined := "\n".join(lines)
	notice_label.text = joined
	if refused != null:
		var name: String = tr(KEY_PATH) % refused["path"]
		if not refused["audio_only"] and (refused["artist"] != "" or refused["title"] != ""):
			name = tr(KEY_ROW) % [refused["artist"], refused["title"]]
		var reason := tr(refused["reason"])
		notice_label.text = tr(KEY_REFUSED) % [_fit_name(tr(KEY_REFUSED) % ["", reason], name), reason]
	notice_label.visible = notice_label.text != ""
	if prep != null:
		chosen_label.visible = false  # the preparation notice takes its place
	# the filter choice takes the place of the list
	sing_choice.show_state(d.get("choice"), glow)
	key_picker.show_state(d.get("key_pick"))
	var choosing := filter_panel.open or collection_panel.open or sing_choice.visible or key_picker.visible
	_choosing = choosing
	rows_box.visible = not choosing
	preview.visible = preview.visible and not choosing
	message.visible = message.visible and not choosing
	chosen_label.visible = chosen_label.visible and not choosing
	notice_label.visible = notice_label.visible and not choosing
	# what sits above the list goes with it: the panels and dialogs start where the search field is (#893),
	# and the dialog titles also where the filter and grouping lines are
	search_box.visible = search_box.visible and not choosing
	var dialog := sing_choice.visible or key_picker.visible
	filter_label.visible = filter_label.visible and not dialog
	group_label.visible = group_label.visible and not dialog
	_layout()


# `name`, cut with an ellipsis where it would wrap the notice line that holds the text `rest`.
func _fit_name(rest: String, name: String) -> String:
	var font := notice_label.get_theme_font("font")
	var size_px := notice_label.get_theme_font_size("font_size")
	var width := func(t: String) -> float: return font.get_string_size(t, HORIZONTAL_ALIGNMENT_LEFT, -1, size_px).x
	var room: float = NOTICE_WIDTH - notice_label.get_theme_stylebox("normal").get_minimum_size().x - width.call(rest)
	if width.call(name) <= room:
		return name
	var n := name.length()
	while n > 8 and width.call(name.left(n) + "…") > room:
		n -= 1
	return name.left(n).strip_edges() + "…"


func w_filter() -> float:
	return size.x - 140.0


# "Grouped by Genre – Pop (12) · group 2 of 14" for the group of the focused song.
func _group_line(g: Dictionary) -> String:
	if g["index"] == null:
		return ""
	var by: String = g["by"]
	var label = g["label"]
	var shown: String = tr(GROUP_MISSING[by]) if label == null else (FilterPanel.value_text(by, int(label)) if by == "decade" else str(label))
	return tr(KEY_GROUP_LINE) % [tr(FilterPanel.GROUP_KEYS[by]), shown, int(g["count"]), int(g["index"]) + 1, int(g["groups"])]


# "Filter: Collection: Favourites (1 unavailable) · Genre: Pop, Rock · Decade: 1990s" for the active filter.
func _filter_line(active: Dictionary, collection = null) -> String:
	var parts := PackedStringArray()
	if collection != null:
		var named: String = collection["name"]
		if int(collection["missing"]) > 0:
			named = tr(KEY_COLLECTION_UNAVAILABLE) % [named, int(collection["missing"])]
		parts.append("%s: %s" % [tr(KEY_COLLECTION_FACET), named])
	for f in FilterPanel.FACETS:
		var picked := PackedStringArray()
		for v in active.get(f[0], []):
			picked.append(FilterPanel.value_text(f[0], v))
		if not picked.is_empty():
			parts.append("%s: %s" % [tr(f[1]), ", ".join(picked)])
	return tr(KEY_FILTER_ACTIVE) % " · ".join(parts)


# State chips under the focused title: the bracketed row note (reason, preparation, queue, auto).
func _chips(suffix: String, r: Dictionary) -> Array:
	var out := []
	var note := suffix.strip_edges()
	if note.begins_with("(") and note.ends_with(")"):
		note = note.substr(1, note.length() - 2)
	if note != "":
		out.append([note, r.get("preparation") != null or r.get("prepared", false)])
	# the genre of the focused song when the library derived it (#861); the song file says nothing
	if r.get("focus", false) and r.get("genre_derived") != null and r.get("genre") != null:
		out.append([tr(KEY_GENRE_DERIVED[r["genre_derived"]]) % r["genre"], false])
	var names: Array = r.get("collections", [])
	for i in mini(names.size(), CHIPS_SHOWN):
		out.append([tr(KEY_COLLECTION_CHIP) % names[i], false])
	if names.size() > CHIPS_SHOWN:
		out.append([tr(KEY_COLLECTION_CHIP_MORE) % (names.size() - CHIPS_SHOWN), false])
	return out


# "separate 42 %": the stage of a preparation and its overall progress.
func _progress(p: Dictionary) -> String:
	var stage = p.get("stage")
	var name: String = tr(STAGE_KEYS[stage]) if stage != null and STAGE_KEYS.has(stage) else ""
	var fraction = p.get("progress")
	return tr(KEY_PROGRESS) % [name, Fmt.percent(int(round(100.0 * (fraction if fraction != null else 0.0))))]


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
	focused_cover = textures[focused] if focused >= 0 else null
	preview.show_cover(focused_cover, glow)
