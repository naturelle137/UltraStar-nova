# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Collections of the song list (ML-C8, PFS-48, UID-S3, Komet UID-L2): next to the filter panel, the
# panel lists the collections with their song count and offers new, show, add or remove the focused
# song, the members, rename and delete. The last entry is the singing evening (FLD-36), the second
# kind of list: the songs in the order they are sung, add the focused song, sing the evening, move
# a song up or down, remove it, clear the list. Below the evening, with a focused song, its mood (#865):
# one or two of five, or back to the automatic ones. A name is entered with the character wheel of the player
# screen. Presentation only: the lists live in the Rust core (`UsnApp.collections_json`); every
# change goes out as one control command (`UsnApp.collection_command`). Operated by the directions,
# confirm and cancel only, so keyboard and controller work alike (KPI-08).
class_name CollectionPanel
extends Control

enum Level { LISTS, ACTIONS, MEMBERS, NAME, DELETE, EVENING, ENTRY, CLEAR, MOOD }

const KEY_TITLE := "COLLECTION_TITLE"
const KEY_TITLE_POS := "COLLECTION_TITLE_POS"
const KEY_TITLE_NEW := "COLLECTION_TITLE_NEW"
const KEY_TITLE_RENAME := "COLLECTION_TITLE_RENAME"
const KEY_TITLE_DELETE := "COLLECTION_TITLE_DELETE"
const KEY_ROW := "COLLECTION_ROW"
const KEY_SHOWN := "COLLECTION_SHOWN"
const KEY_NEW := "COLLECTION_NEW"
const KEY_ALL := "COLLECTION_SHOW_ALL"
const KEY_SHOW := "COLLECTION_SHOW"
const KEY_ADD := "COLLECTION_ADD"
const KEY_REMOVE := "COLLECTION_REMOVE"
const KEY_MEMBERS := "COLLECTION_MEMBERS"
const KEY_RENAME := "COLLECTION_RENAME"
const KEY_DELETE := "COLLECTION_DELETE"
const KEY_KEEP := "COLLECTION_KEEP"
const KEY_NO_MEMBERS := "COLLECTION_NO_MEMBERS"
const KEY_MISSING := "COLLECTION_MISSING"
const KEY_NAME_EMPTY := "COLLECTION_NAME_EMPTY"
const KEY_DAMAGED := "COLLECTION_DAMAGED"
const KEY_ERROR := "COLLECTION_ERR_OTHER"
const KEY_EVENING := "EVENING_ROW"
const KEY_EVENING_TITLE := "EVENING_TITLE"
const KEY_EVENING_ADD := "EVENING_ADD"
const KEY_EVENING_SING := "EVENING_SING"
const KEY_EVENING_CLEAR := "EVENING_CLEAR"
const KEY_EVENING_CLEAR_TITLE := "EVENING_CLEAR_TITLE"
const KEY_EVENING_EMPTY := "EVENING_EMPTY"
const KEY_EVENING_ENTRY := "EVENING_ENTRY"
const KEY_EVENING_UP := "EVENING_UP"
const KEY_EVENING_DOWN := "EVENING_DOWN"
const KEY_EVENING_FROM := "EVENING_SING_FROM"
const KEY_EVENING_REMOVE := "EVENING_REMOVE"
const KEY_UNPLAYABLE := "EVENING_UNPLAYABLE"
const EVENING_ACTIONS := 3  # entries before the queue: add, sing, clear
const KEY_MOOD_ROW := "MOOD_ROW"
const KEY_MOOD_UNKNOWN := "MOOD_UNKNOWN"
const KEY_MOOD_AUTO := "MOOD_AUTO"
const KEY_MOOD_TITLE := "MOOD_TITLE"
const KEY_SONG_ROW := "SONG_ROW"
const KEY_SONG_PATH := "SONG_PATH"
const ERRORS := {"name-taken": "COLLECTION_ERR_NAME_TAKEN", "name-empty": "COLLECTION_NAME_EMPTY",
	"store-damaged": "COLLECTION_DAMAGED", "write-failed": "COLLECTION_ERR_WRITE",
	"name-full": "COLLECTION_ERR_NAME_FULL", "nothing-to-sing": "EVENING_ERR_NOTHING",
	"entry-unplayable": "EVENING_ERR_UNPLAYABLE", "mood-damaged": "MOOD_DAMAGED"}
const WHEEL_IDS := {"del": "NAME_DEL", "done": "NAME_DONE", " ": "NAME_SPACE"}
const NAME_MAX := 20  # characters of a collection name on the wheel
const ROWS := 8  # entries shown at once
const WIDTH := 1000.0
const ROW_HEIGHT := 60.0
const GAP := 8.0
const TITLE_HEIGHT := 70.0
const FONT_SIZE_TITLE := 40
const NOTICE_HEIGHT := 40.0
const HEIGHT := TITLE_HEIGHT + ROWS * (ROW_HEIGHT + GAP)

var open := false
var level := Level.LISTS
var app: UsnApp
var list := FocusList.new()
var title := Label.new()
var notice := Label.new()
var glow := Komet.Glow.FULL
var view := {}  # `UsnApp.collections_json`
var cursor := 0
var list_id := ""  # the collection of the levels below the list
var name_text := ""  # the name on the wheel
var choice := 0  # the wheel position
var renaming := false
var entry_pos := 0  # the queue entry of the level ENTRY (0-based)
var mood_song := ""  # the song of the level MOOD: it stays when a mood filter takes it off the list
var error := ""  # catalogue id of the last refusal; gone with the next key


func _init() -> void:
	visible = false
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _ready() -> void:
	list.min_width = WIDTH
	list.row_height = ROW_HEIGHT
	list.gap = GAP
	title.add_theme_font_override("font", Komet.title_font(800))
	title.add_theme_font_size_override("font_size", FONT_SIZE_TITLE)
	title.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	title.size = Vector2(WIDTH, TITLE_HEIGHT - 10.0)
	list.position = Vector2(0, TITLE_HEIGHT)
	notice.add_theme_stylebox_override("normal", Komet.notice_box())
	notice.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	notice.add_theme_font_size_override("font_size", 26)
	notice.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	notice.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	notice.size = Vector2(WIDTH, NOTICE_HEIGHT)
	notice.position = Vector2(0, HEIGHT)
	notice.visible = false
	add_child(title)
	add_child(list)
	add_child(notice)
	custom_minimum_size = Vector2(WIDTH, HEIGHT + NOTICE_HEIGHT)
	size = custom_minimum_size


# Opens on the collections.
func open_panel() -> void:
	open = true
	visible = true
	level = Level.LISTS
	cursor = 0
	error = ""
	_load()
	_refresh()


func close_panel() -> void:
	open = false
	visible = false
	error = ""


# The id of the button hints of the level.
func hint_key() -> String:
	match level:
		Level.NAME:
			return "collections-name"
		Level.MEMBERS:
			return "collections-members"
		_:
			return "collections"


func _load() -> void:
	view = JSON.parse_string(app.collections_json()) if app != null else {}
	if app != null and level == Level.MOOD:
		view["mood"] = JSON.parse_string(app.mood_json(mood_song))


# A list changed behind the panel (a song wished from a phone, #833): show it at once.
func reload() -> void:
	if open:
		_load()
		_refresh()


func _lists() -> Array:
	return view.get("lists", [])


func _current() -> Dictionary:
	for l in _lists():
		if l["id"] == list_id:
			return l
	return {}


func _shown() -> bool:
	return view.get("shown") != null


func _evening() -> Dictionary:
	return view.get("evening", {"id": null, "members": []})


func _queue() -> Array:
	return _evening().get("members", [])


# Index of the singing evening among the entries of the list level.
func _evening_index() -> int:
	return _lists().size() + (2 if _shown() else 1)


# "Artist – Title" of a member; the path for a song without names (a plain audio file).
func _song_text(m: Dictionary) -> String:
	if m["artist"] == "" and m["title"] == "" or m["audio_only"]:
		return tr(KEY_SONG_PATH) % m["id"]
	return tr(KEY_SONG_ROW) % [m["artist"], m["title"]]


# The entries of the level: [text, suffix, blocked].
func _entries() -> Array:
	var out := []
	match level:
		Level.LISTS:
			for l in _lists():
				out.append([tr(KEY_ROW) % [l["name"], int(l["count"])], " " + tr(KEY_SHOWN) if view.get("shown") == l["id"] else "", false])
			out.append([tr(KEY_NEW), "", view.get("status") != "ok"])
			if _shown():
				out.append([tr(KEY_ALL), "", false])
			out.append([tr(KEY_EVENING) % _queue().size(), "", false])
			if not _mood().is_empty():
				var moods: Array = _mood()["moods"]
				out.append([tr(KEY_MOOD_ROW) % (tr(KEY_MOOD_UNKNOWN) if moods.is_empty() else FilterPanel.moods_text(moods)), "", false])
		Level.ACTIONS:
			var l := _current()
			var has: bool = l.get("has_focused", false)
			out.append([tr(KEY_SHOW), "", false])
			out.append([tr(KEY_REMOVE if has else KEY_ADD), "", view.get("focused") == null])
			out.append([tr(KEY_MEMBERS) % int(l.get("count", 0)), "", false])
			out.append([tr(KEY_RENAME), "", false])
			out.append([tr(KEY_DELETE), "", false])
		Level.MEMBERS:
			var members: Array = _current().get("members", [])
			for m in members:
				var text: String
				if m["artist"] == "" and m["title"] == "" or m["audio_only"]:
					text = tr(KEY_SONG_PATH) % m["id"]
				else:
					text = tr(KEY_SONG_ROW) % [m["artist"], m["title"]]
				out.append([text, " " + tr(KEY_MISSING) if m["missing"] else "", m["missing"]])
			if members.is_empty():
				out.append([tr(KEY_NO_MEMBERS), "", true])
		Level.DELETE:
			out.append([tr(KEY_DELETE), "", false])
			out.append([tr(KEY_KEEP), "", false])
		Level.EVENING:
			var queue := _queue()
			var playable := queue.filter(func(m: Dictionary) -> bool: return m["unplayable"] == null).size()
			out.append([tr(KEY_EVENING_ADD), "", view.get("focused") == null or view.get("status") != "ok"])
			out.append([tr(KEY_EVENING_SING), "", playable == 0])
			out.append([tr(KEY_EVENING_CLEAR), "", queue.is_empty()])
			for i in queue.size():
				out.append([tr(KEY_EVENING_ENTRY) % [i + 1, _song_text(queue[i])], _unplayable_suffix(queue[i]), false])
			if queue.is_empty():
				out.append([tr(KEY_EVENING_EMPTY), "", true])
		Level.ENTRY:
			var queue := _queue()
			out.append([tr(KEY_EVENING_UP), "", entry_pos <= 0])
			out.append([tr(KEY_EVENING_DOWN), "", entry_pos >= queue.size() - 1])
			out.append([tr(KEY_EVENING_FROM), "", entry_pos >= queue.size() or queue[entry_pos]["unplayable"] != null])
			out.append([tr(KEY_EVENING_REMOVE), "", false])
		Level.CLEAR:
			out.append([tr(KEY_EVENING_CLEAR), "", false])
			out.append([tr(KEY_KEEP), "", false])
		Level.MOOD:
			var moods: Array = _mood().get("moods", [])
			for id in _mood().get("all", []):
				var on: bool = moods.has(id)
				# one or two: the last one stays, and a third needs one taken away first
				out.append([FilterPanel.value_text("mood", id), " " + tr(FilterPanel.KEY_ON) if on else "",
					moods.size() == 1 if on else moods.size() >= 2])
			out.append([tr(KEY_MOOD_AUTO), "", not _mood().get("chosen", false)])
	return out


func _unplayable_suffix(m: Dictionary) -> String:
	if m["unplayable"] == null:
		return ""
	return " " + tr(KEY_MISSING if m["unplayable"] == "missing" else KEY_UNPLAYABLE)


# The song of the mood row (the focused one) or of the open picker (`mood_song`):
# {id, artist, title, audio_only, moods, chosen, all}; empty without a song that has moods.
func _mood() -> Dictionary:
	var m = view.get("mood")
	return m if m != null else {}


func _count() -> int:
	return _entries().size()


# up/down/left/right move or turn the wheel, accept chooses, cancel steps back; anything else is ignored.
func press(action: String) -> void:
	error = ""
	if app == null:
		return
	_load()
	if level == Level.NAME:
		_press_wheel(action)
		_refresh()
		return
	var n := _count()
	match action:
		"down", "right":
			cursor = (cursor + 1) % maxi(n, 1)
		"up", "left":
			cursor = (cursor - 1 + n) % maxi(n, 1)
		"accept":
			_accept()
		"cancel":
			_back()
			if not open:
				return
	_refresh()


func _back() -> void:
	match level:
		Level.LISTS:
			close_panel()
		Level.ACTIONS:
			level = Level.LISTS
			cursor = _index_of(list_id)
		Level.MEMBERS:
			level = Level.ACTIONS
			cursor = 2
		Level.DELETE:
			level = Level.ACTIONS
			cursor = 4
		Level.NAME:
			level = Level.ACTIONS if renaming else Level.LISTS
			cursor = 3 if renaming else _lists().size()
		Level.EVENING:
			level = Level.LISTS
			cursor = _evening_index()
		Level.ENTRY:
			level = Level.EVENING
			cursor = EVENING_ACTIONS + entry_pos
		Level.CLEAR:
			level = Level.EVENING
			cursor = 2
		Level.MOOD:
			level = Level.LISTS
			cursor = _evening_index() + 1
			_load()  # the mood row is the focused song's again


func _index_of(id: String) -> int:
	for i in _lists().size():
		if _lists()[i]["id"] == id:
			return i
	return 0


func _run(cmd: Dictionary) -> Dictionary:
	var reply: Dictionary = JSON.parse_string(app.collection_command(JSON.stringify(cmd)))
	if not reply.get("ok", false):
		error = ERRORS.get(reply.get("error", ""), KEY_ERROR)
	_load()
	return reply


func _accept() -> void:
	var entries := _entries()
	if cursor < entries.size() and entries[cursor][2]:
		return  # a blocked entry does nothing
	match level:
		Level.LISTS:
			var lists := _lists()
			if cursor < lists.size():
				list_id = lists[cursor]["id"]
				level = Level.ACTIONS
				cursor = 0
			elif cursor == lists.size():  # new collection
				renaming = false
				name_text = ""
				choice = 0
				level = Level.NAME
			elif cursor == _evening_index():
				level = Level.EVENING
				cursor = 0
			elif cursor == _evening_index() + 1:
				mood_song = view["focused"]
				level = Level.MOOD
				cursor = 0
			else:  # show all songs
				_run({"cmd": "show-collection"})
				close_panel()
		Level.ACTIONS:
			_accept_action()
		Level.MEMBERS:
			var members: Array = _current().get("members", [])
			if cursor < members.size():
				_run({"cmd": "list-remove", "list": list_id, "song": members[cursor]["id"]})
				cursor = mini(cursor, maxi(_current().get("members", []).size() - 1, 0))
		Level.DELETE:
			if cursor == 0:
				if _run({"cmd": "list-delete", "list": list_id}).get("ok", false):
					level = Level.LISTS
					cursor = 0
			else:
				_back()
		Level.EVENING:
			_accept_evening()
		Level.ENTRY:
			_accept_entry()
		Level.MOOD:
			_accept_mood()
		Level.CLEAR:
			if cursor == 0:
				if _run({"cmd": "list-delete", "list": _evening()["id"]}).get("ok", false):
					level = Level.EVENING
					cursor = 0
			else:
				_back()


func _accept_mood() -> void:
	var all: Array = _mood()["all"]
	var cmd := {"cmd": "mood", "song": mood_song}
	if cursor < all.size():
		var moods: Array = _mood()["moods"].duplicate()
		if moods.has(all[cursor]):
			moods.erase(all[cursor])
		else:
			moods.append(all[cursor])
		cmd["moods"] = moods
	_run(cmd)


func _accept_evening() -> void:
	match cursor:
		0:  # add the focused song at the end; the first one makes the list
			var id = _evening()["id"]
			if id == null:
				var made := _run({"cmd": "list-create", "kind": "evening", "name": "evening"})
				if not made.get("ok", false):
					return
				id = made["result"]["id"]
			_run({"cmd": "list-add", "list": id, "song": view["focused"]})
		1:  # sing the evening from its first song that can be sung
			if _run({"cmd": "evening-start"}).get("ok", false):
				close_panel()
		2:
			level = Level.CLEAR
			cursor = 1  # the safe entry
		_:
			entry_pos = cursor - EVENING_ACTIONS
			level = Level.ENTRY
			cursor = 0


func _accept_entry() -> void:
	var id: String = _evening()["id"]
	match cursor:
		0, 1:  # one place up or down; the cursor stays so that it can be repeated
			var to := entry_pos + (-1 if cursor == 0 else 1)
			if _run({"cmd": "list-reorder", "list": id, "src": entry_pos, "dst": to}).get("ok", false):
				entry_pos = to
		2:
			if _run({"cmd": "evening-start", "pos": entry_pos}).get("ok", false):
				close_panel()
		3:
			if _run({"cmd": "list-remove-at", "list": id, "pos": entry_pos}).get("ok", false):
				level = Level.EVENING
				cursor = EVENING_ACTIONS + mini(entry_pos, maxi(_queue().size() - 1, 0))


func _accept_action() -> void:
	match cursor:
		0:  # show
			if _run({"cmd": "show-collection", "list": list_id}).get("ok", false):
				close_panel()
		1:  # add or remove the focused song
			var song: String = view["focused"]
			var has: bool = _current().get("has_focused", false)
			_run({"cmd": "list-remove" if has else "list-add", "list": list_id, "song": song})
		2:
			level = Level.MEMBERS
			cursor = 0
		3:
			renaming = true
			name_text = str(_current().get("name", ""))
			choice = 0
			level = Level.NAME
		4:
			level = Level.DELETE
			cursor = 1  # the safe entry


func _press_wheel(action: String) -> void:
	match action:
		"down", "right":
			choice = app.wheel_turn(name_text, choice, NAME_MAX, true)
		"up", "left":
			choice = app.wheel_turn(name_text, choice, NAME_MAX, false)
		"cancel":
			_back()
			if not open:
				return
		"accept":
			var r: Dictionary = JSON.parse_string(app.wheel_confirm(name_text, choice, NAME_MAX))
			if r["error"] != null:
				error = ERRORS.get(r["error"], KEY_ERROR)
				return
			name_text = r["name"]
			if r["done"]:
				_finish_name()


func _finish_name() -> void:
	if renaming:
		if _run({"cmd": "list-rename", "list": list_id, "name": name_text}).get("ok", false):
			level = Level.ACTIONS
			cursor = 3
	else:
		var reply := _run({"cmd": "list-create", "kind": "collection", "name": name_text})
		if reply.get("ok", false):
			list_id = reply["result"]["id"]
			level = Level.ACTIONS
			cursor = 0


func _refresh() -> void:
	if not open:
		return
	if level == Level.ACTIONS or level == Level.MEMBERS or level == Level.DELETE:
		if _current().is_empty():  # deleted meanwhile
			level = Level.LISTS
			cursor = 0
	if level == Level.ENTRY and entry_pos >= _queue().size():  # the queue changed meanwhile
		level = Level.EVENING
		cursor = 0
	if level == Level.MOOD and _mood().is_empty():
		level = Level.LISTS
		cursor = 0
	if level == Level.CLEAR and _evening()["id"] == null:
		level = Level.EVENING
		cursor = 0
	var entries := _entries()
	var n := entries.size()
	cursor = clampi(cursor, 0, maxi(n - 1, 0))
	var from := clampi(cursor - ROWS / 2, 0, maxi(n - ROWS, 0))
	var texts := PackedStringArray()
	var suffixes := PackedStringArray()
	var blocked := PackedByteArray()
	for i in range(from, mini(from + ROWS, n)):
		texts.append(entries[i][0])
		suffixes.append(entries[i][1])
		blocked.append(1 if entries[i][2] else 0)
	list.glow = glow
	list.blocked = blocked
	list.suffixes = suffixes
	list.set_entries(texts, cursor - from)
	list.visible = level != Level.NAME
	match level:
		Level.LISTS:
			title.text = tr(KEY_TITLE) if _lists().size() <= ROWS else tr(KEY_TITLE_POS) % [tr(KEY_TITLE), cursor + 1, n]
		Level.ACTIONS, Level.DELETE:
			title.text = str(_current().get("name", ""))
		Level.MEMBERS:
			title.text = tr(KEY_TITLE_POS) % [str(_current().get("name", "")), mini(cursor + 1, n), n]
		Level.NAME:
			title.text = tr(KEY_TITLE_RENAME if renaming else KEY_TITLE_NEW)
	if level == Level.DELETE:
		title.text = tr(KEY_TITLE_DELETE) % str(_current().get("name", ""))
	match level:
		Level.EVENING:
			title.text = tr(KEY_EVENING_TITLE) if n <= ROWS else tr(KEY_TITLE_POS) % [tr(KEY_EVENING_TITLE), cursor + 1, n]
		Level.ENTRY:
			title.text = tr(KEY_EVENING_ENTRY) % [entry_pos + 1, _song_text(_queue()[entry_pos])]
		Level.CLEAR:
			title.text = tr(KEY_EVENING_CLEAR_TITLE)
		Level.MOOD:
			title.text = tr(KEY_MOOD_TITLE) % _song_text(_mood())
	var damaged: bool = view.get("status") == "damaged"
	notice.text = tr(error) if error != "" else (tr(KEY_DAMAGED) if damaged else "")
	notice.visible = notice.text != ""
	queue_redraw()


func _draw() -> void:
	if not open or level != Level.NAME:
		return
	var entry: Dictionary = JSON.parse_string(app.wheel_json(name_text, choice, NAME_MAX))
	var r := Rect2(Vector2(0.0, TITLE_HEIGHT), Vector2(WIDTH, 440.0))
	Komet.box(self, r, Komet.ACCENT, 40.0, 3.0, glow, Komet.BACKGROUND, 26.0)
	var cx := r.get_center().x
	var shown: String = str(entry["name"]) + "_"
	var tf := Komet.title_font(850)
	draw_string(tf, Vector2(r.position.x + 20.0, r.position.y + 140.0), shown, HORIZONTAL_ALIGNMENT_CENTER, r.size.x - 40.0,
		Komet.fit_size(tf, shown, r.size.x - 40.0, 64, 24), Komet.TEXT_FOCUS)
	var texts := PackedStringArray(entry["wheel"].map(func(id: String) -> String: return tr(WHEEL_IDS[id]) if WHEEL_IDS.has(id) else id))
	Komet.wheel(self, texts, cx, r.position.y + 200.0, glow)
	var hint := tr(KEY_NAME_EMPTY) if name_text.strip_edges() == "" else ""
	var font := Komet.text_font(800)
	draw_string(font, Vector2(r.position.x + 20.0, r.position.y + 350.0), hint, HORIZONTAL_ALIGNMENT_CENTER, r.size.x - 40.0,
		Komet.fit_size(font, hint, r.size.x - 40.0, 28, 16), Komet.TEXT_DIM)
