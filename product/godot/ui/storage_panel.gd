# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Free space for prepared songs (DR-HW08, ADR-0042): the dialog of the Settings row "Free space".
# It shows what the storage budget removes (number of songs, bytes, their names) before anything
# is removed; confirm removes it, cancel closes. Operable by controller and keyboard alone
# (KPI-08). The core holds the state (`UsnApp.storage_json`); this only draws it and maps keys.
extends Control

const WIDTH := 1240.0
const NAMES_SHOWN := 3
const KEY_TITLE := "STORAGE_TITLE"
const KEY_FREE := "STORAGE_FREE"
const KEY_CANCEL := "STORAGE_CANCEL"
const KEY_CLOSE := "STORAGE_CLOSE"
const KEY_NO_BUDGET := "STORAGE_NO_BUDGET"
const KEY_WITHIN := "STORAGE_WITHIN"
const KEY_PLAN := "STORAGE_PLAN"
const KEY_MORE := "STORAGE_MORE"
const KEY_STEMS := "STORAGE_STEMS"
const KEY_ITEM := "STORAGE_ITEM"
const KEY_ITEM_STEMS := "STORAGE_ITEM_STEMS"
const KEY_AGAIN := "STORAGE_AGAIN"
const KEY_SHORT := "STORAGE_SHORT"
const KEY_NOTHING := "STORAGE_NOTHING"
const KEY_DONE := "STORAGE_DONE"
const KEY_FAILED := "STORAGE_FAILED"
const KEY_ERRORS := {"no-store": "STORAGE_ERR_STORE"}

var focus := 0
var state := {}
var list := FocusList.new()
var title := Label.new()
var body := Label.new()


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false
	title.add_theme_font_override("font", Komet.title_font(820))
	title.add_theme_font_size_override("font_size", 56)
	title.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	body.add_theme_font_size_override("font_size", 32)
	body.add_theme_color_override("font_color", Komet.ACCENT_SOFT)
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.clip_text = true
	list.min_width = WIDTH
	list.row_height = 60.0
	list.gap = 10.0
	for n in [title, body, list]:
		add_child(n)


# Bytes as a short text in the decimal system, with the decimal mark of the language.
static func format_bytes(b: int) -> String:
	var value := float(b)
	var unit := "B"
	for u in ["kB", "MB", "GB", "TB"]:
		if value < 1000.0:
			break
		value /= 1000.0
		unit = u
	var number := "%d" % roundi(value) if unit == "B" or value >= 10.0 else String.num(value, 1)
	if number.ends_with(".0"):
		number = number.trim_suffix(".0")
	if TranslationServer.get_locale().begins_with("de"):
		number = number.replace(".", ",")
	return "%s %s" % [number, unit]


# True when the confirm entry is offered: the budget removes something and nothing was removed yet.
func confirmable() -> bool:
	var plan = state.get("plan")
	return state.get("done") == null and plan != null and not plan["evict"].is_empty()


func press(app: UsnApp, action: String) -> void:
	var count := 2 if confirmable() else 1
	match action:
		"up":
			focus = (focus + count - 1) % count
		"down":
			focus = (focus + 1) % count
		"cancel":
			app.input("abort", "")
		"accept":
			app.input("select" if focus == 0 else "abort", "")
			focus = 0


func message() -> String:
	var parts := PackedStringArray()
	var plan = state.get("plan")
	var done = state.get("done")
	if done != null:
		parts.append(tr(KEY_DONE) % [int(done["removed"]), format_bytes(int(done["freed_bytes"]))])
		if int(done["failed"]) > 0:
			parts.append(tr(KEY_FAILED) % int(done["failed"]))
	elif state.get("budget") == null:
		parts.append(tr(KEY_NO_BUDGET))
	elif state.get("error") != null:
		parts.append(tr(KEY_ERRORS.get(state["error"], "STORAGE_ERR_STORE")))
	elif plan != null:
		var evict: Array = plan["evict"]
		if evict.is_empty() and plan["attainable"]:
			parts.append(tr(KEY_WITHIN) % [format_bytes(int(plan["total_bytes"])), format_bytes(int(state["budget"]))])
		elif evict.is_empty():
			parts.append(tr(KEY_NOTHING) % [format_bytes(int(plan["total_bytes"])), format_bytes(int(state["budget"]))])
		else:
			parts.append(tr(KEY_PLAN) % [evict.size(), format_bytes(int(plan["freed_bytes"])), format_bytes(int(state["budget"]))])
			var stems: Dictionary = plan["stems"]
			if int(stems["count"]) > 0:
				parts.append(tr(KEY_STEMS) % [int(stems["count"]), format_bytes(int(stems["bytes"]))])
			var items: Array = state["items"]
			for i in mini(items.size(), NAMES_SHOWN):
				var it: Dictionary = items[i]
				parts.append(tr(KEY_ITEM_STEMS if it["stems"] else KEY_ITEM) % [str(it["name"]), format_bytes(int(it["size"]))])
			if items.size() > NAMES_SHOWN:
				parts.append(tr(KEY_MORE) % (items.size() - NAMES_SHOWN))
			if not plan["attainable"]:
				parts.append(tr(KEY_SHORT) % format_bytes(int(plan["missing_bytes"])))
			parts.append(tr(KEY_AGAIN))
	return "\n".join(parts)


func show_state(json: String, glow: int) -> void:
	state = JSON.parse_string(json) if json != "" else {}
	visible = not state.is_empty()
	if not visible:
		focus = 0
		return
	var texts := PackedStringArray([tr(KEY_FREE), tr(KEY_CANCEL)] if confirmable() else [tr(KEY_CLOSE)])
	var icons := PackedStringArray(["folder", "back"] if confirmable() else ["back"])
	focus = mini(focus, texts.size() - 1)
	title.text = tr(KEY_TITLE)
	body.text = message()
	list.glow = glow
	list.icons = icons
	list.set_entries(texts, focus)
	var x := (size.x - WIDTH) * 0.5
	title.position = Vector2(x, 60.0)
	title.size = Vector2(WIDTH, 80)
	body.position = Vector2(x, 170.0)
	body.size = Vector2(WIDTH, 610.0)
	list.position = Vector2(x, 800.0)
	list.size = Vector2(WIDTH, list.custom_minimum_size.y)
