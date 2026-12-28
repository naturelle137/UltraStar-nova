# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Filter choice of the song list (PFS-48, UID-S3, Komet UID-L2): first the grouping (WP-M5-04: confirm
# takes the next one), the facets (artist, genre, edition, tag, language, decade, mood) and "clear all",
# then the values present in the index for one facet. Confirm toggles a value, cancel steps back and closes. Presentation only: the active filter and
# the facet values come from the Rust core (state "filter" and "facets"); a change goes out as the
# `changed` signal with the full new filter, which main.gd hands to the core command `filter`.
# Operated by up/down, confirm and cancel only, so keyboard and controller work alike.
class_name FilterPanel
extends Control

signal changed(filter: Dictionary)
signal cleared  # "clear all" was chosen: the facets and the collection go
signal group_cycled  # the grouping row was confirmed: the core takes the next grouping

const FACETS := [["artist", "FILTER_ARTIST"], ["genre", "FILTER_GENRE"], ["edition", "FILTER_EDITION"], ["tag", "FILTER_TAG"],
	["language", "FILTER_LANGUAGE"], ["decade", "FILTER_DECADE_FACET"], ["mood", "FILTER_MOOD"]]
const MOOD_KEYS := {"energetic": "MOOD_ENERGETIC", "calm": "MOOD_CALM", "romantic": "MOOD_ROMANTIC",
	"rebellious": "MOOD_REBELLIOUS", "happy": "MOOD_HAPPY"}
const GROUP_KEYS := {"": "GROUP_NONE", "artist": "FILTER_ARTIST", "genre": "FILTER_GENRE", "language": "FILTER_LANGUAGE",
	"decade": "FILTER_DECADE_FACET"}
const KEY_GROUP := "GROUP_ROW"
const KEY_TITLE := "FILTER_TITLE"
const KEY_TITLE_FACET := "FILTER_TITLE_FACET"
const KEY_CLEAR := "FILTER_CLEAR"
const KEY_ANY := "FILTER_ANY"
const KEY_ON := "FILTER_ON"
const KEY_DERIVED := "FILTER_GENRE_DERIVED"
const KEY_NONE_FOUND := "FILTER_NONE_FOUND"
const KEY_DECADE := "FILTER_DECADE"
const ROWS := 9  # entries shown at once: the grouping, seven facets and "clear all"
const WIDTH := 1000.0
const ROW_HEIGHT := 60.0
const GAP := 8.0
const TITLE_HEIGHT := 70.0
const FONT_SIZE_TITLE := 40

var open := false
var list := FocusList.new()
var title := Label.new()
var glow := Komet.Glow.FULL
var collection_shown := false  # a collection holds songs back too: "clear all" ends it
var group := ""  # id of the grouping of the list, empty without one
var _facets := {}  # facet id -> values present in the index; "genre_derived": genres with derived songs
var _filter := {}  # facet id -> wanted values
var _level := -1  # -1: the facet list; else the index in FACETS
var _cursor := 0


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
	title.position = Vector2.ZERO
	title.size = Vector2(WIDTH, TITLE_HEIGHT - 10.0)
	list.position = Vector2(0, TITLE_HEIGHT)
	add_child(title)
	add_child(list)
	custom_minimum_size = Vector2(WIDTH, TITLE_HEIGHT + ROWS * (ROW_HEIGHT + GAP))
	size = custom_minimum_size


# The top level lists the grouping first, then the facets, then "clear all".
func _facet_at(i: int) -> int:
	return i - 1


func _clear_row() -> int:
	return FACETS.size() + 1


# Display form of a value: decades are numbers and moods are ids in the core.
static func value_text(facet: String, v) -> String:
	if facet == "mood":
		return TranslationServer.translate(MOOD_KEYS.get(str(v), str(v)))
	return TranslationServer.translate(KEY_DECADE) % int(v) if facet == "decade" else str(v)


# "calm, romantic" in the language shown.
static func moods_text(moods: Array) -> String:
	return ", ".join(PackedStringArray(moods.map(func(m) -> String: return value_text("mood", m))))


func _values(facet: String) -> Array:
	return _facets.get(facet, [])


func _wanted(facet: String) -> Array:
	return _filter.get(facet, [])


func _has(facet: String, v) -> bool:
	for w in _wanted(facet):
		if typeof(w) == TYPE_STRING and typeof(v) == TYPE_STRING:
			if str(w).nocasecmp_to(str(v)) == 0:
				return true
		elif w == v:
			return true
	return false


# Opens on the facets; with `on_clear` the cursor starts on "clear all" (the list is empty).
func open_panel(on_clear := false) -> void:
	open = true
	visible = true
	_level = -1
	_cursor = _clear_row() if on_clear else 0
	_refresh()


func close_panel() -> void:
	open = false
	visible = false


func show_state(facets: Dictionary, filter: Dictionary, grouping := "") -> void:
	_facets = facets
	_filter = filter
	group = grouping
	if open:
		_refresh()


func _count() -> int:
	return FACETS.size() + 2 if _level < 0 else _values(FACETS[_level][0]).size()


# up/down move, accept toggles or enters, cancel steps back; anything else is ignored.
func press(action: String) -> void:
	var n := _count()
	match action:
		"down":
			_cursor = (_cursor + 1) % maxi(n, 1)
		"up":
			_cursor = (_cursor - 1 + n) % maxi(n, 1)
		"accept":
			_accept()
		"cancel":
			if _level >= 0:
				_cursor = _level + 1
				_level = -1
			else:
				close_panel()
				return
	_refresh()


func _accept() -> void:
	if _level < 0:
		if _cursor == 0:
			group_cycled.emit()
		elif _cursor == _clear_row():
			if not _filter.is_empty():
				changed.emit({})
			if collection_shown:
				cleared.emit()
		elif not _values(FACETS[_facet_at(_cursor)][0]).is_empty():
			_level = _facet_at(_cursor)
			_cursor = 0
		return
	var facet: String = FACETS[_level][0]
	var v = _values(facet)[_cursor]
	if facet == "decade":
		v = int(v)  # JSON numbers parse as floats; the core reads integers
	var next := {}
	for f in FACETS:
		var kept := []
		for w in _wanted(f[0]):
			if f[0] != facet or not (str(w).nocasecmp_to(str(v)) == 0 if typeof(v) == TYPE_STRING else w == v):
				kept.append(int(w) if f[0] == "decade" else w)
		if f[0] == facet and not _has(facet, v):
			kept.append(v)
		if not kept.is_empty():
			next[f[0]] = kept
	changed.emit(next)


func _refresh() -> void:
	var n := _count()
	_cursor = clampi(_cursor, 0, maxi(n - 1, 0))
	var from := clampi(_cursor - ROWS / 2, 0, maxi(n - ROWS, 0))
	var texts := PackedStringArray()
	var suffixes := PackedStringArray()
	var blocked := PackedByteArray()
	for i in range(from, mini(from + ROWS, n)):
		if _level < 0:
			if i == 0:
				texts.append("%s: %s" % [tr(KEY_GROUP), tr(GROUP_KEYS[group])])
				blocked.append(0)
			elif i == _clear_row():
				texts.append(tr(KEY_CLEAR))
				blocked.append(0 if not _filter.is_empty() or collection_shown else 1)
			else:
				var facet: String = FACETS[_facet_at(i)][0]
				var picked := PackedStringArray()
				for w in _wanted(facet):
					picked.append(value_text(facet, w))
				var shown: String = ", ".join(picked) if not picked.is_empty() else (tr(KEY_ANY) if not _values(facet).is_empty() else tr(KEY_NONE_FOUND))
				texts.append("%s: %s" % [tr(FACETS[_facet_at(i)][1]), shown])
				blocked.append(1 if _values(facet).is_empty() else 0)
			suffixes.append("")
		else:
			var facet: String = FACETS[_level][0]
			var v = _values(facet)[i]
			# a genre some songs have only by derivation (#861, artist or online) says so
			var mark: String = " " + tr(KEY_DERIVED) if facet == "genre" and _facets.get("genre_derived", []).has(v) else ""
			texts.append(value_text(facet, v) + mark)
			suffixes.append(" " + tr(KEY_ON) if _has(facet, v) else "")
			blocked.append(0)
	list.glow = glow
	list.split_values = _level < 0
	list.blocked = blocked
	list.suffixes = suffixes
	list.set_entries(texts, _cursor - from)
	if _level < 0:
		title.text = tr(KEY_TITLE)
	else:
		title.text = tr(KEY_TITLE_FACET) % [tr(FACETS[_level][1]), _cursor + 1, n]
