# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Presentation only: state and logic live in the Rust core (UsnApp); every user-facing string
# comes from the translation catalogues in i18n/ (DR-IF15). Message ids appear as constants.
extends Control

const NOTICE_ON_PLAY_MS := 8000  # then the highway is free again
const LIST_WIDTH := 520.0
const SETTINGS_WIDTH := 900.0
const SCREEN_KEYS := {"start": "SCREEN_START", "menu": "SCREEN_MENU", "settings": "SCREEN_SETTINGS", "calibration": "SCREEN_CALIBRATION", "songs": "SCREEN_SONGS", "voice": "VOICE_TITLE", "play": "SCREEN_PLAY", "result": "SCREEN_RESULT"}
const ITEM_KEYS := {
	"play": "ITEM_PLAY", "settings": "ITEM_SETTINGS", "songs": "ITEM_SONGS", "quit": "ITEM_QUIT",
	"locale": "ITEM_LOCALE", "folder": "ITEM_FOLDER", "microphone": "ITEM_MICROPHONE", "output": "ITEM_OUTPUT", "back": "ITEM_BACK", "calibration": "ITEM_CALIBRATION",
	"calibrate": "ITEM_CALIBRATE", "retry": "ITEM_RETRY", "accept": "ITEM_ACCEPT", "cancel": "ITEM_CANCEL",
	"voice-p1": "VOICE_P1", "voice-p2": "VOICE_P2",
	"resume": "ITEM_RESUME", "restart": "ITEM_RESTART", "abort": "ITEM_ABORT",
}
const LOCALE_KEYS := {"de": "LOCALE_DE", "en": "LOCALE_EN"}
const HINT_KEYS := {"idle": "HINT_PLAY_IDLE", "playing": "HINT_PLAY_RUNNING"}
const SONG_HINT_KEYS := {"idle": "HINT_SONG_IDLE", "playing": "HINT_SONG_RUNNING", "error": "HINT_SONG_ERROR"}
const Highway := preload("res://highway.gd")
const SongListScene := preload("res://library/songlist.tscn")
const StartScene := preload("res://start/start.tscn")
const LOAD_ERROR_KEYS := {
	"song-unreadable": "SONG_ERR_UNREADABLE", "audio-unreadable": "SONG_ERR_AUDIO_UNREADABLE",
	"audio-format-unsupported": "SONG_ERR_AUDIO_FORMAT", "audio-truncated": "SONG_ERR_AUDIO_TRUNCATED",
	"audio-too-long": "SONG_ERR_AUDIO_TOO_LONG",
	"model-invalid": "SONG_ERR_MODEL_INVALID", "voice-unsupported": "SONG_ERR_VOICE_UNSUPPORTED",
	"mic-unavailable": "SONG_ERR_MIC",
}
const CalibrationScene := preload("res://settings/calibration.tscn")
const PauseScene := preload("res://play/pause_menu.tscn")
const HighscoreView := preload("res://ui/highscores.gd")
# controller buttons the engine does not map to the UI actions by default
const PAD_BUTTONS := {"ui_accept": JOY_BUTTON_A, "ui_cancel": JOY_BUTTON_B, "ui_focus_next": JOY_BUTTON_Y,
	"ui_page_up": JOY_BUTTON_LEFT_SHOULDER, "ui_page_down": JOY_BUTTON_RIGHT_SHOULDER, "usn_search": JOY_BUTTON_X,
	"usn_pause": JOY_BUTTON_START, "usn_rescan": JOY_BUTTON_BACK,
	"usn_dequeue": JOY_BUTTON_START}  # on the song list Start takes a song out of the preparation queue
const DEVICE_KINDS := {"microphone": "input", "output": "output"}
const KEY_DEVICE_DEFAULT := "DEVICE_DEFAULT"
const KEY_DEVICE_FIXED := "DEVICE_FIXED"
const KEY_DEVICE_MISSING := "DEVICE_MISSING"
const FALLBACK_KEYS := {"input": "NOTICE_MIC_FALLBACK", "output": "NOTICE_OUTPUT_FALLBACK"}
const NONE_KEYS := {"input": "NOTICE_MIC_NONE", "output": "NOTICE_OUTPUT_NONE"}
const KEY_NAME_HINT := "NAME_HINT"
const KEY_TITLE := "APP_TITLE"
const KEY_FOLDER_NONE := "FOLDER_NONE"
const KEY_FOLDER_DIALOG := "FOLDER_DIALOG_TITLE"
const KEY_RESULT := "RESULT_TEXT"
const KEY_CLOCK := "CLOCK_LINE"
const KEY_SONGS_HINT := "SONGS_HINT"
const KEY_SONGS_HINT_PAGING := "SONGS_HINT_PAGING"
const KEY_SONGS_HINT_SEARCH := "SONGS_HINT_SEARCH"
const KEY_SONGS_HINT_KEYBOARD := "SONGS_HINT_KEYBOARD"

var app: UsnApp
var title_label := Label.new()
var screen_label := Label.new()
var items_box := FocusList.new()
var hint_label := Label.new()
var clock_label := Label.new()
var result_label := Label.new()
var highway := Highway.new()
var pause_menu := PauseScene.instantiate()
var column := VBoxContainer.new()
var highscores := HighscoreView.new()
var notice_label := Label.new()
var notice_since := 0
var song_list := SongListScene.instantiate()
var start_view := StartScene.instantiate()

var calibration_view := CalibrationScene.instantiate()
var folder_dialog: FileDialog


func _ready() -> void:
	app = UsnApp.new()
	add_child(app)
	var args := OS.get_cmdline_user_args()
	# the song preparation launcher that build.sh installs beside the extension (ADR-0032)
	args.append("--usn-prep-launcher=" + ProjectSettings.globalize_path("res://bin/usn-prep"))
	app.configure(args)
	TranslationServer.set_locale(app.locale())
	RenderingServer.set_default_clear_color(Komet.BACKGROUND)
	theme = Komet.build_theme()
	for action in PAD_BUTTONS:
		var button := InputEventJoypadButton.new()
		button.button_index = PAD_BUTTONS[action]
		if not InputMap.has_action(action):
			InputMap.add_action(action)
		InputMap.action_add_event(action, button)
	var f5 := InputEventKey.new()
	f5.keycode = KEY_F5
	InputMap.action_add_event("usn_rescan", f5)
	var del := InputEventKey.new()
	del.keycode = KEY_DELETE
	InputMap.action_add_event("usn_dequeue", del)
	var backdrop := ColorRect.new()
	backdrop.color = Komet.BACKGROUND
	backdrop.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(backdrop)
	column.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	column.grow_horizontal = Control.GROW_DIRECTION_BOTH
	column.grow_vertical = Control.GROW_DIRECTION_BOTH
	for a in args:
		if a.begins_with("--usn-glow="):
			items_box.glow = Komet.glow_from_name(a.substr(11))  # UID-F2: full | reduced
			highway.glow = items_box.glow
			song_list.get_node("Body/Rows").glow = items_box.glow
	title_label.add_theme_font_size_override("font_size", 40)
	title_label.add_theme_color_override("font_color", Komet.ACCENT)
	screen_label.add_theme_font_size_override("font_size", 28)
	result_label.add_theme_font_size_override("font_size", 24)
	for n in [title_label, screen_label, result_label, highscores, items_box, song_list, start_view, calibration_view, hint_label, clock_label]:
		column.add_child(n)
	add_child(column)
	highway.singers = [{"track": 0, "color": Komet.ACCENT, "light": Komet.SINGER_LIGHT}]
	highway.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	highway.mouse_filter = Control.MOUSE_FILTER_IGNORE
	highway.visible = false
	add_child(highway)
	add_child(pause_menu)  # above the play screen
	# device notices stay on top of every screen
	notice_label.add_theme_stylebox_override("normal", Komet.notice_box())
	notice_label.add_theme_font_size_override("font_size", 20)
	notice_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	notice_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	notice_label.set_anchors_preset(Control.PRESET_TOP_WIDE)
	notice_label.offset_left = 40
	notice_label.offset_right = -40
	notice_label.offset_top = 12
	notice_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(notice_label)
	var hz := DisplayServer.screen_get_refresh_rate()
	if hz > 0.0:
		app.set_refresh_hz(hz)
	RenderingServer.frame_post_draw.connect(app.presented)
	for a in args:
		if a.begins_with("--usn-measure="):
			# the measurement run walks the normal user flow: select "play", then start
			app.input("select", "")
			app.input("start", "")
	_refresh()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_echo() or not event.is_pressed():
		return
	# a held stick reports many motion events: only the one that crosses the deadzone counts
	if event is InputEventJoypadMotion and not (Input.is_action_just_pressed("ui_up") or Input.is_action_just_pressed("ui_down")
			or Input.is_action_just_pressed("ui_left") or Input.is_action_just_pressed("ui_right")):
		return
	# typing on the song list searches; this comes first so that space is text, not confirm
	if app.screen() == "songs" and event is InputEventKey and not (event.ctrl_pressed or event.alt_pressed or event.meta_pressed):
		if event.keycode == KEY_BACKSPACE:
			app.input("erase", "")
			return
		if event.unicode >= 32 and event.unicode != 127:
			app.input("type", String.chr(event.unicode))
			return
	# singing: cancel and the start button open the pause overlay; there they continue the song
	if app.screen() == "play" and (app.playing() or app.paused()) \
			and (event.is_action_pressed("ui_cancel") or event.is_action_pressed("usn_pause")):
		app.input("resume" if app.paused() else "pause", "")
		return
	# the character wheel is horizontal and the on-screen keyboard a grid: both take left/right
	var sideways: bool = app.entering_name() or (app.screen() == "songs" and app.keyboard_open())
	if sideways and event.is_action_pressed("ui_left"):
		app.input("navigate", "left")
	elif sideways and event.is_action_pressed("ui_right"):
		app.input("navigate", "right")
	elif event.is_action_pressed("ui_down"):
		app.input("navigate", "down")
	elif event.is_action_pressed("ui_up"):
		app.input("navigate", "up")
	elif event.is_action_pressed("ui_page_down"):
		app.input("page", "down")
	elif event.is_action_pressed("ui_page_up"):
		app.input("page", "up")
	elif event.is_action_pressed("ui_focus_next"):
		app.input("sort", "")
	elif app.screen() == "songs" and event.is_action_pressed("usn_search"):
		app.input("keyboard", "")
	elif app.screen() == "songs" and event.is_action_pressed("usn_rescan"):
		app.input("rescan", "")
	elif app.screen() == "songs" and event.is_action_pressed("usn_dequeue"):
		app.input("cancel", "")
	elif event.is_action_pressed("ui_cancel"):
		app.input("abort", "")
	elif event.is_action_pressed("ui_accept"):
		if app.screen() == "play" and not app.paused():
			app.input("start", "")
		else:
			app.input("select", "")


func _process(delta: float) -> void:
	var finished: bool = app.tick()
	for effect in app.take_effects():
		if effect.begins_with("locale:"):
			TranslationServer.set_locale(effect.substr(7))
		elif effect == "pick-folder":
			_pick_folder()
		elif effect == "quit":
			finished = true
	_refresh()
	if app.screen() == "start":
		start_view.show_state(app.level(), app.listening(), delta)
	_song_frame()
	if DisplayServer.get_name() == "headless":
		app.presented()  # nothing is drawn headless; the refreshed state counts as presented
	if finished:
		app.shutdown()
		get_tree().quit()


# The timeline frame for this render frame comes from the Rust core at the audio clock time.
func _song_frame() -> void:
	var pj: String = app.pitch_json()
	if not pj.is_empty():
		highway.show_pitch(JSON.parse_string(pj))
	var f: String = app.frame_json()
	if f.is_empty():
		if not (app.song_loaded() and app.screen() == "play"):
			highway.clear()  # on the play screen the last frame stays after the end of the song
		return
	highway.show_frame(JSON.parse_string(f))


func _refresh() -> void:
	var screen: String = app.screen()
	title_label.text = tr(KEY_TITLE)
	screen_label.text = tr(SCREEN_KEYS[screen])
	var items: PackedStringArray = app.items()
	var texts := PackedStringArray()
	var devices: Dictionary = JSON.parse_string(app.devices_json())
	_show_notices(devices)
	for id in items:
		if id == "locale":
			texts.append(tr(ITEM_KEYS[id]) % tr(LOCALE_KEYS[app.locale()]))
		elif id == "calibration":
			var c: Dictionary = JSON.parse_string(app.calibration_json())
			texts.append(tr(ITEM_KEYS[id]) % roundi(c["offset_ms"]))
		elif id in DEVICE_KINDS:
			texts.append(tr(ITEM_KEYS[id]) % _device_text(devices[DEVICE_KINDS[id]]))
		elif id == "folder":
			var f: String = app.folder()
			texts.append(tr(ITEM_KEYS[id]) % (f if f != "" else tr(KEY_FOLDER_NONE)))
		else:
			texts.append(tr(ITEM_KEYS[id]))
	var paused: bool = app.paused()
	pause_menu.visible = paused
	if paused:
		pause_menu.show_state(texts, app.focus(), items_box.glow)
		texts = PackedStringArray()  # the overlay carries the focus list
	column.visible = not paused
	items_box.min_width = SETTINGS_WIDTH if screen == "settings" else LIST_WIDTH  # device names are long
	items_box.set_entries(texts, app.focus())
	var on_start := screen == "start"
	start_view.visible = on_start

	items_box.visible = not texts.is_empty()
	var hs: String = app.highscores_json() if screen == "result" else ""
	highscores.visible = not hs.is_empty()
	if highscores.visible:
		highscores.show_state(JSON.parse_string(hs), items_box.glow)
	var on_songs := screen == "songs"
	song_list.visible = on_songs
	if on_songs:
		song_list.glow = items_box.glow
		var code: String = app.load_error()
		song_list.show_state(JSON.parse_string(app.songs_json()), tr(LOAD_ERROR_KEYS.get(code, code)) if code != "" else "")
	var on_calibration := screen == "calibration"
	calibration_view.visible = on_calibration
	if on_calibration:
		calibration_view.show_state(JSON.parse_string(app.calibration_json()))
	var has_song: bool = app.song_loaded() or app.song_error() != ""
	var state := "playing" if app.playing() else "idle"
	if app.song_error() != "":
		state = "error"
	var hint_key: String = SONG_HINT_KEYS[state] if has_song else HINT_KEYS[state]
	hint_label.text = tr(hint_key) if screen == "play" else ""
	if on_songs:
		if app.keyboard_open():
			hint_label.text = tr(KEY_SONGS_HINT_KEYBOARD)
		else:
			hint_label.text = tr(KEY_SONGS_HINT) + "\n" + tr(KEY_SONGS_HINT_PAGING) + "\n" + tr(KEY_SONGS_HINT_SEARCH)
	if app.entering_name():
		hint_label.text = tr(KEY_NAME_HINT)
	clock_label.text = tr(KEY_CLOCK) % app.clock_ms() if screen == "play" else ""
	result_label.visible = screen == "result"
	var sc: String = app.score_json() if screen == "result" else ""
	if sc.is_empty():
		result_label.text = String()
	else:
		var r: Dictionary = JSON.parse_string(sc)
		result_label.text = tr(KEY_RESULT) % [r["points"], r["note_points"], r["line_bonus"], r["pitch_percent"], r["rules"], r["rule"]]
	# on the play screen with a song the menu column gives way to the highway
	highway.visible = screen == "play" and app.song_loaded()
	for n in [title_label, screen_label, hint_label, clock_label]:
		n.visible = not highway.visible
	title_label.visible = title_label.visible and not on_start
	screen_label.visible = screen_label.visible and not on_start


func _device_text(d: Dictionary) -> String:
	if d["fixed"]:
		return tr(KEY_DEVICE_FIXED)
	if d["chosen"] == null:
		return tr(KEY_DEVICE_DEFAULT)
	return tr(KEY_DEVICE_MISSING) % d["chosen_name"] if d["fallback"] else str(d["chosen_name"])


func _show_notices(devices: Dictionary) -> void:
	if app.screen() != "play":
		notice_since = Time.get_ticks_msec()
	var lines := PackedStringArray()
	for kind in FALLBACK_KEYS:
		var d: Dictionary = devices[kind]
		if d["unavailable"]:
			lines.append(tr(NONE_KEYS[kind]))
		elif d["fallback"]:
			lines.append(tr(FALLBACK_KEYS[kind]) % d["chosen_name"])
	var joined := "\n".join(lines)
	if joined != notice_label.text:
		notice_label.text = joined
		notice_since = Time.get_ticks_msec()
	var in_the_way: bool = app.playing() and Time.get_ticks_msec() - notice_since > NOTICE_ON_PLAY_MS
	notice_label.visible = not lines.is_empty() and not in_the_way


func _pick_folder() -> void:
	if folder_dialog == null:
		folder_dialog = FileDialog.new()
		folder_dialog.file_mode = FileDialog.FILE_MODE_OPEN_DIR
		folder_dialog.access = FileDialog.ACCESS_FILESYSTEM
		folder_dialog.use_native_dialog = true
		folder_dialog.dir_selected.connect(app.choose_folder)
		add_child(folder_dialog)
	folder_dialog.title = tr(KEY_FOLDER_DIALOG)
	folder_dialog.popup_centered_ratio(0.6)
