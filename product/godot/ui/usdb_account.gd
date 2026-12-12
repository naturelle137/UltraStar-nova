# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# The user's own USDB account (#612, PFS-51): enter user and password (masked), store or replace
# it, forget it, and see where it stands. The game stores nothing itself: the worker keeps the
# account in the OS secret store (`usn-prep usdb-account`), the password reaches it on standard
# input and is dropped here when the dialog closes. Operable by controller and keyboard alone
# (KPI-08): a confirm on user or password starts the entry, up and down change the last character
# (right adds one, left removes one), typed keys work too, confirm ends the entry.
extends Control

const VISIBLE_ROWS := 5
const WIDTH := 1240.0
const CHARSET := "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.@+!#$%&*?"
const MASK := "•"
const ROWS := ["user", "password", "save", "forget", "close"]
const ICONS := ["mic", "gear", "folder", "tone", "back"]
const KEY_TITLE := "USDB_TITLE"
const KEY_STATUS := {"stored": "USDB_STATUS_STORED", "session": "USDB_STATUS_SESSION", "not-stored": "USDB_STATUS_NOT_STORED",
	"no-secret-service": "USDB_STATUS_NO_SERVICE", "unavailable": "USDB_STATUS_UNAVAILABLE"}
const KEY_ROWS := {"user": "USDB_USER", "password": "USDB_PASSWORD", "save": "USDB_SAVE", "forget": "USDB_FORGET", "close": "USDB_CLOSE"}
const KEY_RESULT := {"saved": "USDB_SAVED", "forgotten": "USDB_FORGOTTEN", "save-failed": "USDB_SAVE_FAILED",
	"forget-failed": "USDB_FORGET_FAILED", "incomplete": "USDB_INCOMPLETE"}

var app: UsnApp
var user := ""
var password := ""
var editing := -1  # row being typed into, or -1
var focus := 0
var status := {"status": "unavailable", "user": ""}
var _loaded := false
var result := ""  # key of KEY_RESULT, or ""
var list := FocusList.new()
var title := Label.new()
var state_label := Label.new()
var result_label := Label.new()


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false
	title.add_theme_font_override("font", Komet.title_font(820))
	title.add_theme_font_size_override("font_size", 56)
	title.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	for l in [state_label, result_label]:
		l.add_theme_font_size_override("font_size", 30)
		l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		l.clip_text = true
	state_label.add_theme_color_override("font_color", Komet.ACCENT_SOFT)
	result_label.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	list.min_width = WIDTH
	list.row_height = 60.0
	list.gap = 10.0
	list.split_values = true
	for n in [title, state_label, result_label, list]:
		add_child(n)


func open() -> void:
	user = ""
	password = ""
	editing = -1
	focus = 0
	result = ""
	refresh_status()
	visible = true


func refresh_status() -> void:
	status = JSON.parse_string(app.usdb_account_status())
	_loaded = true


# The state for the settings row: asked of the worker once, then after every change.
func current() -> Dictionary:
	if not _loaded:
		refresh_status()
	return status


func close() -> void:
	password = ""  # the password lives only while the dialog is open
	editing = -1
	visible = false
	refresh_status()


func is_editing() -> bool:
	return editing >= 0


func press(action: String) -> void:
	if editing >= 0:
		_press_editing(action)
		return
	match action:
		"up":
			focus = (focus + ROWS.size() - 1) % ROWS.size()
		"down":
			focus = (focus + 1) % ROWS.size()
		"cancel":
			close()
		"accept":
			match ROWS[focus]:
				"user", "password":
					editing = focus
					result = ""
				"save":
					_save()
				"forget":
					result = "forgotten" if app.usdb_account_forget() else "forget-failed"
					refresh_status()
				"close":
					close()


func _press_editing(action: String) -> void:
	var text := user if editing == 0 else password
	match action:
		"accept", "cancel":
			editing = -1
			return
		"right":
			text += CHARSET[0]
		"left":
			text = text.substr(0, text.length() - 1)
		"up", "down":
			var i := CHARSET.find(text.right(1)) if text != "" else -1
			var n := CHARSET.length()
			if text == "":
				text = CHARSET[0]
			elif i < 0:
				text = text.left(-1) + CHARSET[0]
			else:
				text = text.left(-1) + CHARSET[(i + (n - 1 if action == "up" else 1)) % n]
	_set_text(text)


# A character typed on a keyboard while an entry is open.
func type(s: String) -> void:
	if editing >= 0:
		_set_text((user if editing == 0 else password) + s)


func erase() -> void:
	if editing >= 0:
		_set_text((user if editing == 0 else password).left(-1))


func _set_text(text: String) -> void:
	if editing == 0:
		user = text
	else:
		password = text


func _save() -> void:
	if user == "" or password == "":
		result = "incomplete"
		return
	result = "saved" if app.usdb_account_set(user, password) else "save-failed"
	if result == "saved":
		password = ""
	refresh_status()


func masked() -> String:
	if password == "":
		return ""
	var n := password.length()
	# while typing the last character stays visible, so a character picked with the stick can be seen
	return MASK.repeat(n - 1) + password.right(1) if editing == 1 else MASK.repeat(n)


func status_text() -> String:
	var key: String = KEY_STATUS[status["status"]]
	return tr(key) % status["user"] if "%s" in tr(key) else tr(key)


func row_texts() -> PackedStringArray:
	var cursor := "_"
	var u := user + (cursor if editing == 0 else "")
	var p := masked() + (cursor if editing == 1 else "")
	return PackedStringArray([tr(KEY_ROWS["user"]) % u, tr(KEY_ROWS["password"]) % p, tr(KEY_ROWS["save"]),
		tr(KEY_ROWS["forget"]), tr(KEY_ROWS["close"])])


func show_state(glow: int) -> void:
	title.text = tr(KEY_TITLE)
	state_label.text = status_text()
	result_label.text = tr(KEY_RESULT[result]) if result != "" else ""
	list.glow = glow
	list.icons = PackedStringArray(ICONS)
	list.set_entries(row_texts(), focus)
	var x := (size.x - WIDTH) * 0.5
	title.position = Vector2(x, 50.0)
	title.size = Vector2(WIDTH, 80)
	state_label.position = Vector2(x, 140.0)
	state_label.size = Vector2(WIDTH, 44)
	result_label.position = Vector2(x, 188.0)
	result_label.size = Vector2(WIDTH, 44)
	list.position = Vector2(x, 250.0)
	list.size = Vector2(WIDTH, list.custom_minimum_size.y)
