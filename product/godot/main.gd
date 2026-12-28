# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Presentation only: state and logic live in the Rust core (UsnApp); every user-facing string
# comes from the translation catalogues in i18n/ (DR-IF15). Message ids appear as constants.
# Look: Komet (ADR-0029, docs/development/ui-direction.md). Every screen is laid out by hand in the
# 1920x1080 design space; the window stretch draws it at the native resolution, the render scale
# (UID-F5, RenderScaler) upscales it with FSR 1.0.
extends Control

const NOTICE_ON_PLAY_MS := 8000  # then the highway is free again
const LIST_WIDTH := 640.0
const TOPIC_KEYS := {"general": "SETTINGS_TOPIC_GENERAL", "songs": "SETTINGS_TOPIC_SONGS", "audio": "SETTINGS_TOPIC_AUDIO", "playback": "SETTINGS_TOPIC_PLAYBACK", "display": "SETTINGS_TOPIC_DISPLAY"}
const TOPIC_SUMMARY_KEYS := {"general": "SETTINGS_SUMMARY_GENERAL", "songs": "SETTINGS_SUMMARY_SONGS", "audio": "SETTINGS_SUMMARY_AUDIO", "playback": "SETTINGS_SUMMARY_PLAYBACK", "display": "SETTINGS_SUMMARY_DISPLAY"}
const KEY_CALIBRATION_SUBTITLE := "ITEM_CALIBRATION_SUBTITLE"
const KEY_STEMS_VALUE := "ITEM_STEMS_VALUE"
const KEY_STEMS_SIZE := "ITEM_STEMS_SIZE"
const ROWS_WITHOUT_STEPS := ["folder", "calibration", "calibration-2", "mic-sing", "usdb-account", "free-space", "stems"]  # open something; no "< value >"
const TOPIC_ICONS := {"general": "gear", "songs": "songs", "audio": "speaker", "playback": "tone", "display": "display", "back": "back"}
const MARGIN := 70.0
const SCREEN_KEYS := {"start": "SCREEN_START", "menu": "SCREEN_MENU", "settings": "SCREEN_SETTINGS", "calibration": "SCREEN_CALIBRATION", "players": "SCREEN_PLAYERS", "party": "SCREEN_PARTY", "songs": "SCREEN_SONGS", "voice": "VOICE_TITLE", "play": "SCREEN_PLAY", "result": "SCREEN_RESULT"}
const SCREEN_ICONS := {"settings": "gear", "calibration": "timer", "players": "mic", "party": "trophy", "songs": "mic", "voice": "mic", "play": "tone", "result": "trophy"}
const ITEM_KEYS := {
	"play": "ITEM_PLAY", "settings": "ITEM_SETTINGS", "songs": "ITEM_SONGS", "quit": "ITEM_QUIT",
	"locale": "ITEM_LOCALE", "folder": "ITEM_FOLDER", "microphone": "ITEM_MIC_SINGER", "microphone-2": "ITEM_MIC_SINGER", "mic-sing": "ITEM_MIC_SING", "calibration-2": "ITEM_CALIBRATION_SINGER", "output": "ITEM_OUTPUT", "back": "ITEM_BACK", "calibration": "ITEM_CALIBRATION",
	"render-scale": "ITEM_RENDER_SCALE", "glow": "ITEM_GLOW", "video": "ITEM_VIDEO", "difficulty": "ITEM_DIFFICULTY", "song-wishes": "ITEM_SONG_WISHES", "write-files": "ITEM_WRITE_FILES", "online-lyrics": "ITEM_ONLINE_LYRICS", "online-genre": "ITEM_ONLINE_GENRE", "usdb-account": "ITEM_USDB_ACCOUNT", "storage-budget": "ITEM_STORAGE_BUDGET", "free-space": "ITEM_FREE_SPACE", "stems": "ITEM_STEMS", "song-vocals": "ITEM_SONG_VOCALS", "mic-sensitivity": "ITEM_MIC_SENSITIVITY", "preview-volume": "ITEM_PREVIEW_VOLUME",
	"voice-level": "ITEM_VOICE_LEVEL", "voice-preset": "ITEM_VOICE_PRESET", "output-offset": "ITEM_OUTPUT_OFFSET",
	"calibrate": "ITEM_CALIBRATE", "retry": "ITEM_RETRY", "accept": "ITEM_ACCEPT", "cancel": "ITEM_CANCEL",
	"voice-p1": "VOICE_P1", "voice-p2": "VOICE_P2",
	"resume": "ITEM_RESUME", "restart": "ITEM_RESTART", "abort": "ITEM_ABORT", "evening-next": "ITEM_EVENING_NEXT",
}
const ITEM_ICONS := {"locale": "language", "folder": "folder", "microphone": "mic", "microphone-2": "mic", "mic-sing": "mic", "calibration-2": "timer", "mic-sensitivity": "mic", "output": "speaker", "calibration": "timer",
	"render-scale": "display", "glow": "glow", "video": "display", "difficulty": "tone", "song-wishes": "mic", "write-files": "folder", "online-lyrics": "folder", "online-genre": "folder", "usdb-account": "mic", "storage-budget": "folder", "free-space": "folder", "stems": "folder", "song-vocals": "speaker", "preview-volume": "speaker", "back": "back", "calibrate": "timer", "retry": "timer", "accept": "glow",
	"cancel": "back", "voice-p1": "mic", "voice-p2": "mic", "evening-next": "tone"}
const LOCALE_KEYS := {"de": "LOCALE_DE", "en": "LOCALE_EN"}
const FSR_KEYS := {77: "FSR_ULTRA", 67: "FSR_QUALITY", 59: "FSR_BALANCED", 50: "FSR_PERFORMANCE"}
const HINT_KEYS := {"idle": "HINT_PLAY_IDLE", "playing": "HINT_PLAY_RUNNING"}
const SONG_HINT_KEYS := {"idle": "HINT_SONG_IDLE", "playing": "HINT_SONG_RUNNING", "error": "HINT_SONG_ERROR"}
const Highway := preload("res://highway.gd")
const SongListScene := preload("res://library/songlist.tscn")
const StartScene := preload("res://start/start.tscn")
const MainMenu := preload("res://menu/main_menu.gd")
const SettingsView := preload("res://ui/settings_view.gd")
const ResultView := preload("res://ui/result_view.gd")
const SetupView := preload("res://ui/setup_view.gd")
const PartyView := preload("res://ui/party_view.gd")
const SingerPanel := preload("res://ui/singer_panel.gd")
const LOGO_COMPACT := "res://start/logo-horizontal-compact-dark.png"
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
const FolderPicker := preload("res://ui/folder_picker.gd")
const UsdbAccount := preload("res://ui/usdb_account.gd")
const LyricsQuestion := preload("res://ui/lyrics_question.gd")
const StoragePanel := preload("res://ui/storage_panel.gd")
const USDB_VALUE_KEYS := {"stored": "USDB_VALUE_STORED", "session": "USDB_VALUE_SESSION", "not-stored": "USDB_VALUE_NOT_STORED",
	"no-secret-service": "USDB_VALUE_NO_SERVICE", "unavailable": "USDB_VALUE_UNAVAILABLE"}
# controller buttons the engine does not map to the UI actions by default
const PAD_BUTTONS := {"ui_accept": JOY_BUTTON_A, "ui_cancel": JOY_BUTTON_B, "ui_focus_next": JOY_BUTTON_Y,
	"ui_page_up": JOY_BUTTON_LEFT_SHOULDER, "ui_page_down": JOY_BUTTON_RIGHT_SHOULDER, "usn_search": JOY_BUTTON_X,
	"usn_pause": JOY_BUTTON_START, "usn_rescan": JOY_BUTTON_BACK, "usn_filter": JOY_BUTTON_RIGHT_STICK,
	"usn_dequeue": JOY_BUTTON_START,  # on the song list Start takes a song out of the preparation queue
	"usn_next_singer": JOY_BUTTON_LEFT_STICK}  # song list: the next player sings
const DEVICE_KINDS := {"output": "output"}
const MIC_ROWS := {"microphone": 0, "microphone-2": 1}
const KEY_MIC_NONE := "MIC_NONE"
const KEY_MIC_CHANNEL := {1: "MIC_CHANNEL_LEFT", 2: "MIC_CHANNEL_RIGHT"}
const KEY_DEVICE_DEFAULT := "DEVICE_DEFAULT"
const KEY_DEVICE_FIXED := "DEVICE_FIXED"
const KEY_DEVICE_MISSING := "DEVICE_MISSING"
const FALLBACK_KEYS := {"input": "NOTICE_MIC_FALLBACK", "output": "NOTICE_OUTPUT_FALLBACK"}
const NONE_KEYS := {"input": "NOTICE_MIC_NONE", "output": "NOTICE_OUTPUT_NONE"}
const KEY_NAME_HINT := "NAME_HINT"
const KEY_PLAYERS_HINT := "PLAYERS_HINT"
const KEY_DEFAULT_NAME := "PLAYER_DEFAULT_NAME"
const KEY_DEFAULT_TEAM_NAME := "PLAYER_DEFAULT_TEAM_NAME"
const KEY_TITLE := "APP_TITLE"
const KEY_FOLDER_NONE := "FOLDER_NONE"
const KEY_CLOCK := "CLOCK_LINE"
const KEY_SONGS_HINT := "SONGS_HINT"
const KEY_SONGS_HINT_PAGING := "SONGS_HINT_PAGING"
const KEY_SONGS_HINT_SEARCH := "SONGS_HINT_SEARCH"
const KEY_SONGS_HINT_KEYBOARD := "SONGS_HINT_KEYBOARD"
const KEY_RENDER_NATIVE := "RENDER_NATIVE"
const KEY_RENDER_FSR := "RENDER_FSR"
const KEY_GLOW_FULL := "GLOW_FULL"
const KEY_GLOW_REDUCED := "GLOW_REDUCED"
const VIDEO_KEYS := {"full": "VIDEO_FULL", "frame": "VIDEO_FRAME", "off": "VIDEO_OFF"}
const DIFFICULTY_KEYS := {"easy": "DIFFICULTY_EASY", "normal": "DIFFICULTY_NORMAL", "hard": "DIFFICULTY_HARD"}
const WISH_FAILURE_KEYS := {"helper-missing": "WISH_FAILED_MISSING", "no-lan": "WISH_FAILED_NO_LAN", "bind-failed": "WISH_FAILED_BIND"}
const KEY_ON := "SWITCH_ON"
const KEY_OFF := "SWITCH_OFF"
const KEY_NOT_ASKED := "LYRICS_NOT_ASKED"
const KEY_SONG_TITLE := "PLAY_SONG_TITLE"
const KEY_EVENING_SKIPPED := "EVENING_SKIPPED"
const KEY_EVENING_SKIPPED_MORE := "EVENING_SKIPPED_MORE"
const KEY_EVENING_END := "EVENING_END"
const EVENING_REASON_KEYS := {"missing": "EVENING_REASON_MISSING", "unplayable": "EVENING_REASON_UNPLAYABLE"}
const EVENING_ITEMS_WIDTH := 880.0  # the result list with the offer names the next song
# button hints per screen: [action, catalogue id]
const HINTS := {
	"menu": [["accept", "HINTS_SELECT"]],
	"settings": [["vertical", "HINTS_CATEGORY"], ["open", "HINTS_OPEN"], ["cancel", "HINTS_BACK_MENU"]],
	"settings-column": [["vertical", "HINTS_SETTING"], ["change", "HINTS_CHANGE"], ["back-column", "HINTS_BACK_CATEGORIES"]],
	"calibration": [["accept", "HINTS_SELECT"], ["cancel", "HINTS_BACK"]],
	"voice": [["accept", "HINTS_SELECT"], ["cancel", "HINTS_BACK"]],
	"folder": [["accept", "HINTS_SELECT"], ["cancel", "HINTS_BACK"]],
	"usdb": [["accept", "HINTS_SELECT"], ["cancel", "HINTS_BACK"]],
	"usdb-entry": [["accept", "HINTS_DONE"]],
	"storage": [["accept", "HINTS_SELECT"], ["cancel", "HINTS_BACK"]],
	"lyrics-question": [["accept", "HINTS_SELECT"], ["cancel", "HINTS_BACK"]],
	"players": [["accept", "HINTS_SELECT"], ["cancel", "HINTS_BACK"]],
	"party": [["accept", "HINTS_SELECT"], ["cancel", "HINTS_BACK"]],
	"wheel": [["accept", "HINTS_TYPE"], ["cancel", "HINTS_CLOSE"]],
	"songs": [["accept", "HINTS_SING"], ["key", "HINTS_KEY"], ["search", "HINTS_SEARCH"], ["sort", "HINTS_SORT"], ["filter", "HINTS_FILTER"], ["collections", "HINTS_COLLECTIONS"], ["cancel", "HINTS_BACK"]],
	"filter": [["accept", "HINTS_TOGGLE"], ["cancel", "HINTS_BACK"]],
	"choice": [["accept", "HINTS_SELECT"], ["cancel", "HINTS_BACK"]],
	"key": [["sideways", "HINTS_KEY"], ["accept", "HINTS_SING"], ["cancel", "HINTS_BACK"]],
	"collections": [["accept", "HINTS_SELECT"], ["cancel", "HINTS_BACK"]],
	"collections-members": [["accept", "HINTS_REMOVE"], ["cancel", "HINTS_BACK"]],
	"collections-name": [["accept", "HINTS_TYPE"], ["cancel", "HINTS_BACK"]],
	"keyboard": [["accept", "HINTS_TYPE"], ["cancel", "HINTS_CLOSE"]],
	"play-idle": [["accept", "HINTS_START"], ["cancel", "HINTS_BACK"]],
	"paused": [["accept", "HINTS_SELECT"], ["cancel", "HINTS_RESUME"]],
	"result": [["accept", "HINTS_CONTINUE"]],
	"result-evening": [["accept", "HINTS_SELECT"], ["cancel", "HINTS_BACK"]],
	"name": [["accept", "HINTS_TYPE"], ["cancel", "HINTS_SKIP"]],
}

var app: UsnApp
var content := Control.new()  # everything drawn; the render scaler may move it offscreen
var backdrop := Backdrop.new()
var title_label := Label.new()
var screen_label := Label.new()
var header := Control.new()
var items_box := FocusList.new()
var hint_label := Label.new()
var clock_label := Label.new()
var result_view := ResultView.new()
var setup_view := SetupView.new()
var party_view := PartyView.new()
var singer_panel := SingerPanel.new()
var players_hint := ControllerHints.new()  # song list: back to the player setup
var highway := Highway.new()
var frame_log: FrameLog  # only with --usn-frame-log
var pause_menu := PauseScene.instantiate()
var column := Control.new()
var highscores := HighscoreView.new()
var notice_label := Label.new()
var wish_toast := Label.new()  # song wishes (#833): "Anna wishes: Artist - Title" for a few seconds
var wish_toast_until := 0
var wish_seen := 0  # wishes taken so far, as `UsnApp.wishes_json` counts them
var wish_qr := QrCode.new()  # the same address as a QR code (#834)
var wish_address := Label.new()  # song wishes (#833): the address guests type, on the song list while the helper serves
var voice_label := Label.new()  # player voice (#760): slider and preset overlay while singing
var voice_label_until := 0
var voice_howl_seen := 0
var evening_label := Label.new()  # result screen: the entries of the evening passed over, or its end
var evening := {}  # `UsnApp.evening_json`, read on the screens of a song
var notice_since := 0
var song_list := SongListScene.instantiate()
var start_view := StartScene.instantiate()
var menu_view := MainMenu.new()
var settings_view := SettingsView.new()
var hints := ControllerHints.new()
var scaler: RenderScaler
var glow_flag := ""  # --usn-glow wins over the stored glow level
var scale_flag := 0  # --usn-render-scale=PERCENT wins over the stored render scale (50..100)

var calibration_view := CalibrationScene.instantiate()
var folder_picker := FolderPicker.new()
var usdb_account := UsdbAccount.new()
var lyrics_question := LyricsQuestion.new()
var storage_panel := StoragePanel.new()
var _logo: Texture2D
var _song := {"title": "", "artist": "", "cover": null}  # the song chosen on the list, for play and result


func _ready() -> void:
	app = UsnApp.new()
	add_child(app)
	settings_view.picked.connect(_settings_picked)
	var args := OS.get_cmdline_user_args()
	# the song preparation launcher (ADR-0032): beside the executable in the packaged game
	# (product/package.sh), else the one build.sh installs in the project's bin/
	var prep := OS.get_executable_path().get_base_dir().path_join("usn-prep")
	if not FileAccess.file_exists(prep):
		prep = ProjectSettings.globalize_path("res://bin/usn-prep")
	args.append("--usn-prep-launcher=" + prep)
	# the LAN helper of the song wishes (#833), found the same way; it only runs while the setting is on
	var wish := OS.get_executable_path().get_base_dir().path_join("usn-wishd")
	if not FileAccess.file_exists(wish):
		wish = ProjectSettings.globalize_path("res://bin/usn-wishd")
	args.append("--usn-wish-helper=" + wish)
	app.configure(args)
	_set_locale(app.locale())
	RenderingServer.set_default_clear_color(Komet.BACKGROUND)
	theme = Komet.build_theme()
	# under Gamescope (gaming mode) the game takes the whole session; on a desktop it stays a window
	if OS.get_environment("GAMESCOPE_WAYLAND_DISPLAY") != "":
		get_window().mode = Window.MODE_FULLSCREEN
	Input.joy_connection_changed.connect(_on_pad_connection)
	for action in PAD_BUTTONS:
		var button := InputEventJoypadButton.new()
		button.button_index = PAD_BUTTONS[action]
		button.device = -1  # every controller, not only the first one the system lists
		if not InputMap.has_action(action):
			InputMap.add_action(action)
		InputMap.action_add_event(action, button)
	var f5 := InputEventKey.new()
	f5.keycode = KEY_F5
	InputMap.action_add_event("usn_rescan", f5)
	var f6 := InputEventKey.new()
	f6.keycode = KEY_F6
	InputMap.action_add_event("usn_filter", f6)
	# F4: the next grouping of the song list (on the controller: the grouping row of the filter, R3)
	var f4 := InputEventKey.new()
	f4.keycode = KEY_F4
	InputMap.add_action("usn_group")
	InputMap.action_add_event("usn_group", f4)
	var del := InputEventKey.new()
	del.keycode = KEY_DELETE
	InputMap.action_add_event("usn_dequeue", del)
	# the right trigger exports the focused prepared song as classic .txt (ML-A7)
	InputMap.add_action("usn_export", 0.5)
	var export_trigger := InputEventJoypadMotion.new()
	export_trigger.axis = JOY_AXIS_TRIGGER_RIGHT
	export_trigger.axis_value = 1.0
	export_trigger.device = -1
	InputMap.action_add_event("usn_export", export_trigger)
	var f7 := InputEventKey.new()
	f7.keycode = KEY_F7
	InputMap.action_add_event("usn_export", f7)
	# F10 or the right stick down: the key (Tonart) of the focused song; every standard pad has the stick
	InputMap.add_action("usn_key", 0.6)
	var f10 := InputEventKey.new()
	f10.keycode = KEY_F10
	InputMap.action_add_event("usn_key", f10)
	var key_stick := InputEventJoypadMotion.new()
	key_stick.axis = JOY_AXIS_RIGHT_Y
	key_stick.axis_value = 1.0
	key_stick.device = -1
	InputMap.action_add_event("usn_key", key_stick)
	var f2 := InputEventKey.new()
	f2.keycode = KEY_F2
	InputMap.action_add_event("usn_next_singer", f2)
	# the left trigger opens the player setup from the song list
	InputMap.add_action("usn_players", 0.5)
	var trigger := InputEventJoypadMotion.new()
	trigger.axis = JOY_AXIS_TRIGGER_LEFT
	trigger.axis_value = 1.0
	trigger.device = -1
	InputMap.action_add_event("usn_players", trigger)
	var f3 := InputEventKey.new()
	f3.keycode = KEY_F3
	InputMap.action_add_event("usn_players", f3)
	# the Guide button opens the collections of the song list
	InputMap.add_action("usn_collections", 0.5)
	var guide := InputEventJoypadButton.new()
	guide.button_index = JOY_BUTTON_GUIDE
	guide.device = -1
	InputMap.action_add_event("usn_collections", guide)
	var f8 := InputEventKey.new()
	f8.keycode = KEY_F8
	InputMap.action_add_event("usn_collections", f8)
	# F9 or the right stick up: focus a random song of the list (#860)
	InputMap.add_action("usn_surprise", 0.6)
	var surprise_stick := InputEventJoypadMotion.new()
	surprise_stick.axis = JOY_AXIS_RIGHT_Y
	surprise_stick.axis_value = -1.0
	surprise_stick.device = -1
	InputMap.action_add_event("usn_surprise", surprise_stick)
	var f9 := InputEventKey.new()
	f9.keycode = KEY_F9
	InputMap.action_add_event("usn_surprise", f9)
	_logo = load(LOGO_COMPACT) as Texture2D
	content.set_anchors_preset(Control.PRESET_FULL_RECT)
	content.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(content)
	backdrop.set_anchors_preset(Control.PRESET_FULL_RECT)
	content.add_child(backdrop)
	column.set_anchors_preset(Control.PRESET_FULL_RECT)
	column.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for a in args:
		if a.begins_with("--usn-glow="):
			glow_flag = a.substr(11)  # UID-F2: full | reduced
		elif a.begins_with("--usn-render-scale="):
			scale_flag = clampi(a.substr(19).to_int(), 50, 100)  # UID-F5
	_apply_glow()
	header.mouse_filter = Control.MOUSE_FILTER_IGNORE
	header.draw.connect(_draw_header)
	title_label.add_theme_font_override("font", Komet.title_font(820))
	title_label.add_theme_font_size_override("font_size", 56)
	title_label.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	screen_label.visible = false
	players_hint.left = true
	hint_label.add_theme_font_size_override("font_size", 26)
	hint_label.add_theme_color_override("font_color", Komet.TEXT_DIM)
	hint_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hint_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	evening_label.add_theme_stylebox_override("normal", Komet.notice_box())
	evening_label.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	evening_label.add_theme_font_size_override("font_size", 26)
	evening_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	evening_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	evening_label.visible = false
	clock_label.add_theme_font_override("font", Komet.title_font(800))
	clock_label.add_theme_font_size_override("font_size", 40)
	clock_label.add_theme_color_override("font_color", Komet.ACCENT_LIGHT)
	clock_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	for n in [start_view, menu_view, song_list]:
		n.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for n in [header, title_label, screen_label, start_view, menu_view, song_list, result_view, highscores,
			items_box, evening_label, settings_view, calibration_view, setup_view, party_view, singer_panel, players_hint, hint_label, clock_label]:
		column.add_child(n)
	song_list.group_cycled.connect(func() -> void: app.input("group", ""))
	song_list.filter_changed.connect(func(f: Dictionary) -> void: app.set_filter(JSON.stringify(f)))
	song_list.collection_panel.app = app
	song_list.collection_cleared.connect(func() -> void: app.collection_command(JSON.stringify({"cmd": "show-collection"})))
	content.add_child(column)
	highway.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	highway.mouse_filter = Control.MOUSE_FILTER_IGNORE
	highway.visible = false
	content.add_child(highway)
	folder_picker.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	folder_picker.chosen.connect(app.choose_folder)
	content.add_child(folder_picker)
	lyrics_question.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	content.add_child(lyrics_question)
	usdb_account.app = app
	usdb_account.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	content.add_child(usdb_account)
	storage_panel.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	content.add_child(storage_panel)
	content.add_child(hints)
	content.add_child(pause_menu)  # above the play screen
	# device notices stay on top of every screen
	notice_label.add_theme_stylebox_override("normal", Komet.notice_box())
	notice_label.add_theme_font_size_override("font_size", 26)
	notice_label.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	notice_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	notice_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	notice_label.set_anchors_preset(Control.PRESET_TOP_WIDE)
	notice_label.offset_left = 360
	notice_label.offset_right = -360
	notice_label.offset_top = 24
	notice_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	content.add_child(notice_label)
	wish_toast.add_theme_stylebox_override("normal", Komet.notice_box())
	wish_toast.add_theme_font_size_override("font_size", 30)
	wish_toast.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	wish_toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	wish_toast.set_anchors_preset(Control.PRESET_CENTER_TOP)
	wish_toast.grow_horizontal = Control.GROW_DIRECTION_BOTH
	wish_toast.offset_top = 110
	wish_toast.mouse_filter = Control.MOUSE_FILTER_IGNORE
	wish_toast.visible = false
	content.add_child(wish_toast)
	wish_address.add_theme_font_size_override("font_size", 26)
	wish_address.add_theme_color_override("font_color", Komet.TEXT_DIM)
	wish_address.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	wish_address.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	wish_address.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	wish_address.grow_vertical = Control.GROW_DIRECTION_BEGIN
	wish_address.offset_right = -40
	wish_address.offset_bottom = -100  # above the button hints
	wish_address.mouse_filter = Control.MOUSE_FILTER_IGNORE
	wish_address.visible = false
	content.add_child(wish_address)
	wish_qr.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	wish_qr.offset_right = -40
	wish_qr.offset_bottom = -150  # above the address
	wish_qr.visible = false
	content.add_child(wish_qr)
	voice_label.add_theme_stylebox_override("normal", Komet.notice_box())
	voice_label.add_theme_font_size_override("font_size", 26)
	voice_label.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	voice_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	voice_label.set_anchors_preset(Control.PRESET_CENTER_TOP)
	voice_label.grow_horizontal = Control.GROW_DIRECTION_BOTH
	voice_label.offset_top = 110
	voice_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	voice_label.visible = false
	content.add_child(voice_label)
	scaler = RenderScaler.new(self, content)
	add_child(scaler)
	scaler.apply(_render_scale())
	for a in args:
		if a.begins_with("--usn-frame-log="):
			frame_log = FrameLog.new(app, scaler, a.substr(16))
			add_child(frame_log)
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


func _set_locale(locale: String) -> void:
	TranslationServer.set_locale(locale)
	app.set_default_name(tr(KEY_DEFAULT_NAME))
	app.set_default_team_name(tr(KEY_DEFAULT_TEAM_NAME))


func _apply_glow() -> void:
	var level := Komet.glow_from_name(glow_flag if glow_flag != "" else app.glow())
	items_box.glow = level
	highway.glow = level
	backdrop.glow = level
	song_list.get_node("Body/Rows").glow = level


func _render_scale() -> int:
	return scale_flag if scale_flag > 0 else app.render_scale()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_echo() or not event.is_pressed():
		return
	# a held stick reports many motion events: only the one that crosses the deadzone counts
	if event is InputEventJoypadMotion and not (Input.is_action_just_pressed("ui_up") or Input.is_action_just_pressed("ui_down")
			or Input.is_action_just_pressed("ui_left") or Input.is_action_just_pressed("ui_right")
			or Input.is_action_just_pressed("usn_players") or Input.is_action_just_pressed("usn_export")
			or Input.is_action_just_pressed("usn_collections") or Input.is_action_just_pressed("usn_surprise")
			or Input.is_action_just_pressed("usn_key")):
		return
	# the one-time question about the online lyrics takes the directions, confirm and cancel
	if lyrics_question.visible:
		for pair in [["ui_up", "up"], ["ui_down", "down"], ["ui_accept", "accept"], ["ui_cancel", "cancel"]]:
			if event.is_action_pressed(pair[0]):
				lyrics_question.press(app, pair[1])
				break
		return
	# the dialog of "Free space" takes the directions, confirm and cancel while it is open
	if storage_panel.visible:
		for pair in [["ui_up", "up"], ["ui_down", "down"], ["ui_accept", "accept"], ["ui_cancel", "cancel"]]:
			if event.is_action_pressed(pair[0]):
				storage_panel.press(app, pair[1])
				break
		return
	# the USDB account takes keys, directions, confirm and cancel while it is open
	if usdb_account.visible:
		if usdb_account.is_editing() and event is InputEventKey and not (event.ctrl_pressed or event.alt_pressed or event.meta_pressed):
			if event.keycode == KEY_BACKSPACE:
				usdb_account.erase()
				return
			if event.unicode >= 32 and event.unicode != 127:
				usdb_account.type(String.chr(event.unicode))
				return
		for pair in [["ui_up", "up"], ["ui_down", "down"], ["ui_left", "left"], ["ui_right", "right"], ["ui_accept", "accept"], ["ui_cancel", "cancel"]]:
			if event.is_action_pressed(pair[0]):
				usdb_account.press(pair[1])
				break
		return
	# the folder choice takes the directions, confirm and cancel while it is open
	if folder_picker.visible:
		for pair in [["ui_up", "up"], ["ui_down", "down"], ["ui_accept", "accept"], ["ui_cancel", "cancel"]]:
			if event.is_action_pressed(pair[0]):
				folder_picker.press(pair[1])
				break
		return
	# the filter choice takes the directions, confirm and cancel while it is open
	if app.screen() == "songs" and song_list.filter_open():
		for pair in [["ui_up", "up"], ["ui_left", "up"], ["ui_down", "down"], ["ui_right", "down"], ["ui_accept", "accept"],
				["ui_cancel", "cancel"], ["usn_filter", "cancel"]]:
			if event.is_action_pressed(pair[0]):
				song_list.filter_panel.press(pair[1])
				break
		return
	if app.screen() == "songs" and not app.keyboard_open() and event.is_action_pressed("usn_filter"):
		song_list.open_filter()
		return
	# the collections take the directions (also left/right: the name wheel), confirm and cancel while open
	if app.screen() == "songs" and song_list.collections_open():
		for pair in [["ui_up", "up"], ["ui_left", "left"], ["ui_down", "down"], ["ui_right", "right"], ["ui_accept", "accept"],
				["ui_cancel", "cancel"], ["usn_collections", "cancel"]]:
			if event.is_action_pressed(pair[0]):
				song_list.collection_panel.press(pair[1])
				break
		return
	if app.screen() == "songs" and not app.keyboard_open() and event.is_action_pressed("usn_collections"):
		song_list.open_collections()
		return
	# typing on the song list searches; this comes first so that space is text, not confirm
	if app.screen() == "songs" and event is InputEventKey and not (event.ctrl_pressed or event.alt_pressed or event.meta_pressed):
		if event.keycode == KEY_BACKSPACE:
			app.input("erase", "")
			return
		if event.unicode >= 32 and event.unicode != 127:
			app.input("type", String.chr(event.unicode))
			return
	# player voice (#760): while singing, page up/down (shoulder buttons) move the own-voice slider,
	# Home/End switch the effect preset
	if app.screen() == "play" and (app.playing() or app.paused()):
		var moved := false
		if event.is_action_pressed("ui_page_up") or event.is_action_pressed("ui_page_down"):
			# a song without stems (not separated yet, #859): the slider changes nothing, the note says why
			if JSON.parse_string(app.voice_info())["orig_pct"] == null:
				_show_voice(tr("VOICE_FOLLOWS_SEPARATION"))
				return
			app.voice_step(1 if event.is_action_pressed("ui_page_up") else -1)
			moved = true
		elif event is InputEventKey and (event.keycode == KEY_HOME or event.keycode == KEY_END):
			app.voice_preset(-1 if event.keycode == KEY_HOME else 1)
			moved = true
		elif event is InputEventKey and event.pressed and (event.keycode == KEY_INSERT or event.keycode == KEY_DELETE):
			# microphone sensitivity: Insert more, Delete less (the block beside Home/End, no numpad needed)
			app.mic_sensitivity_step(1 if event.keycode == KEY_INSERT else -1)
			_show_voice(tr("MIC_SENSITIVITY_LIVE") % [app.mic_sensitivity(), roundi(app.mic_sensitivity_db())])  # never automatic: the keys leave it
			return
		if moved:
			_show_voice(_voice_text())
			return
	# singing: cancel and the start button open the pause overlay; there they continue the song
	if app.screen() == "play" and (app.playing() or app.paused()) \
			and (event.is_action_pressed("ui_cancel") or event.is_action_pressed("usn_pause")):
		app.input("resume" if app.paused() else "pause", "")
		return
	# the character wheel is horizontal and the on-screen keyboard a grid: both take left/right
	var sideways: bool = app.entering_name() or app.screen() in ["players", "settings"] or (app.screen() == "songs" and (app.keyboard_open() or song_list.key_pick_open()))
	# the carousel runs left to right: left and right move the focus like up and down
	var carousel: bool = app.screen() == "songs" and not app.keyboard_open()
	if sideways and event.is_action_pressed("ui_left"):
		app.input("navigate", "left")
	elif sideways and event.is_action_pressed("ui_right"):
		app.input("navigate", "right")
	elif event.is_action_pressed("ui_down") or (carousel and event.is_action_pressed("ui_right")):
		app.input("navigate", "down")
	elif event.is_action_pressed("ui_up") or (carousel and event.is_action_pressed("ui_left")):
		app.input("navigate", "up")
	elif event.is_action_pressed("ui_page_down"):
		app.input("page", "down")
	elif event.is_action_pressed("ui_page_up"):
		app.input("page", "up")
	elif event.is_action_pressed("ui_focus_next"):
		app.input("sort", "")
	elif app.screen() == "songs" and not app.keyboard_open() and event.is_action_pressed("usn_group"):
		app.input("group", "")
	elif app.screen() == "songs" and not app.keyboard_open() and event.is_action_pressed("usn_key"):
		app.input("key", "")
	elif app.screen() == "songs" and event.is_action_pressed("usn_next_singer"):
		app.input("next-singer", "")
	elif app.screen() == "songs" and event.is_action_pressed("usn_players"):
		app.input("players", "")
	elif app.screen() == "songs" and event.is_action_pressed("usn_search"):
		app.input("keyboard", "")
	elif app.screen() == "songs" and event.is_action_pressed("usn_rescan"):
		app.input("rescan", "")
	elif app.screen() == "songs" and not app.keyboard_open() and event.is_action_pressed("usn_surprise"):
		app.input("surprise", "")
	elif app.screen() == "songs" and event.is_action_pressed("usn_export"):
		app.input("export", "")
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
	if voice_label.visible and (Time.get_ticks_msec() > voice_label_until or app.screen() != "play"):
		voice_label.visible = false
	if app.screen() == "play":
		var hits: int = app.voice_howl_hits()
		if hits > voice_howl_seen:
			_show_voice(tr("VOICE_HOWL") % hits)
		voice_howl_seen = hits
	else:
		voice_howl_seen = 0
	var t0 := Time.get_ticks_usec()
	var finished: bool = app.tick()
	_show_wishes()
	if frame_log != null:
		frame_log.tick_us = Time.get_ticks_usec() - t0
	for effect in app.take_effects():
		if effect.begins_with("locale:"):
			_set_locale(effect.substr(7))
		elif effect == "pick-folder":
			folder_picker.open(app.folder())
		elif effect == "usdb-account":
			usdb_account.open()
		elif effect == "display":
			_apply_glow()
			scaler.apply(_render_scale())
		elif effect == "quit":
			finished = true
	_refresh()
	if app.screen() == "start":
		start_view.glow = items_box.glow
		start_view.show_state(app.level(), app.listening(), delta)
	_song_frame()
	_preview_video()
	_play_video()
	backdrop.eq_level = lerpf(backdrop.eq_level, clampf(sqrt(app.level()) * 1.8, 0.0, 1.0), 0.3)
	if DisplayServer.get_name() == "headless":
		app.presented()  # nothing is drawn headless; the refreshed state counts as presented
	if finished:
		app.shutdown()
		get_tree().quit()


# The timeline frame for this render frame comes from the Rust core at the audio clock time.
# The focused song's preview video behind the song selection (issue #614): a new frame, its opacity.
func _preview_video() -> void:
	var data: PackedByteArray = app.preview_video_frame()
	if not data.is_empty():
		var size: Vector2i = app.preview_video_size()
		backdrop.set_video_frame(Image.create_from_data(size.x, size.y, false, Image.FORMAT_RGB8, data))
	backdrop.set_video_alpha(app.preview_video_alpha() if app.screen() == "songs" else 0.0)


# The song's video behind the play screen (issue #821): a new frame, its opacity and placement.
func _play_video() -> void:
	var data: PackedByteArray = app.play_video_frame()
	if not data.is_empty():
		var size: Vector2i = app.play_video_size()
		backdrop.set_stage_frame(Image.create_from_data(size.x, size.y, false, Image.FORMAT_RGB8, data))
	backdrop.set_stage(app.play_video_alpha() if app.screen() == "play" else 0.0, app.video_placement())


func _song_frame() -> void:
	highway.show_points(app.live_points())
	highway.show_points2(app.live_points2())
	var pj: String = app.pitch_json()
	if not pj.is_empty():
		highway.show_pitch(JSON.parse_string(pj))
	var pj2: String = app.pitch2_json()
	if not pj2.is_empty():
		highway.show_pitch2(JSON.parse_string(pj2))
	var f: String = app.frame_json()
	if f.is_empty():
		if not (app.song_loaded() and app.screen() == "play"):
			highway.clear()  # on the play screen the last frame stays after the end of the song
		return
	highway.show_frame(JSON.parse_string(f))


func _item_text(id: String, devices: Dictionary) -> String:
	if id == "locale":
		return tr(ITEM_KEYS[id]) % tr(LOCALE_KEYS[app.locale()])
	if id == "evening-next":
		var next: Dictionary = evening["offer"]["next"]
		return tr(ITEM_KEYS[id]) % [int(next["pos"]) + 1, int(evening["count"]), _entry_text(next)]
	if id == "calibration" and app.two_devices():
		var c: Dictionary = JSON.parse_string(app.calibration_json())
		return tr("ITEM_CALIBRATION_SINGER") % [app.singer_name(0), Fmt.integer(roundi(c["offset_ms"]))]
	if id == "calibration":
		var c: Dictionary = JSON.parse_string(app.calibration_json())
		return tr(ITEM_KEYS[id]) % Fmt.integer(roundi(c["offset_ms"]))
	if id == "calibration-2":
		return tr(ITEM_KEYS[id]) % [app.singer_name(1), Fmt.integer(roundi(app.offset2_ms()))]
	if id in MIC_ROWS:
		return tr(ITEM_KEYS[id]) % [app.singer_name(MIC_ROWS[id]), _mic_text(MIC_ROWS[id], devices)]
	if id in DEVICE_KINDS:
		return tr(ITEM_KEYS[id]) % _device_text(devices[DEVICE_KINDS[id]])
	if id == "folder":
		var f: String = app.folder()
		return tr(ITEM_KEYS[id]) % (f if f != "" else tr(KEY_FOLDER_NONE))
	if id == "render-scale":
		return tr(ITEM_KEYS[id]) % render_scale_text(app.render_scale())
	if id == "difficulty":
		return tr(ITEM_KEYS[id]) % tr(DIFFICULTY_KEYS[app.difficulty()])
	if id == "song-wishes":
		return tr(ITEM_KEYS[id]) % _wishes_value()
	if id == "write-files":
		return tr(ITEM_KEYS[id]) % tr(KEY_ON if app.write_song_files() else KEY_OFF)
	if id == "online-lyrics":
		if not app.online_lyrics_asked():
			return tr(ITEM_KEYS[id]) % tr(KEY_NOT_ASKED)
		return tr(ITEM_KEYS[id]) % tr(KEY_ON if app.online_lyrics() else KEY_OFF)
	if id == "online-genre":
		if not app.online_genre_asked() and (not app.online_lyrics_asked() or app.genre_question()):
			return tr(ITEM_KEYS[id]) % tr(KEY_NOT_ASKED)
		return tr(ITEM_KEYS[id]) % tr(KEY_ON if app.online_genre() else KEY_OFF)
	if id == "usdb-account":
		return tr(ITEM_KEYS[id]) % tr(USDB_VALUE_KEYS[usdb_account.current()["status"]])
	if id == "storage-budget":
		var b: int = app.storage_budget()
		return tr(ITEM_KEYS[id]) % (tr(KEY_OFF) if b < 0 else StoragePanel.format_bytes(b))
	if id == "stems":
		var c = _settings_state().get("stems")
		return tr(ITEM_KEYS[id]) % ("–" if c == null else tr(KEY_STEMS_VALUE) % [Fmt.integer(int(c["done"])), Fmt.integer(int(c["total"]))])
	if id == "song-vocals":
		return tr(ITEM_KEYS[id]) % Fmt.percent(app.song_vocals())
	if id == "mic-sensitivity":
		var step: int = app.mic_sensitivity()
		return tr(ITEM_KEYS[id]) % (tr("MIC_SENSITIVITY_AUTO") if step == 0 else "%d / 10" % step)
	if id == "preview-volume":
		var v: int = app.preview_volume()
		return tr(ITEM_KEYS[id]) % (tr(KEY_OFF) if v == 0 else Fmt.percent(v))
	if id == "voice-level":
		var l: int = app.voice_level()
		return tr(ITEM_KEYS[id]) % (tr(KEY_OFF) if l == 0 else "%d / 10" % l)
	if id == "voice-preset":
		return tr(ITEM_KEYS[id]) % tr(VOICE_PRESETS[app.voice_preset_saved()])
	if id == "output-offset":
		return tr(ITEM_KEYS[id]) % ("%d ms" % app.output_offset_ms())
	if id == "video":
		return tr(ITEM_KEYS[id]) % tr(VIDEO_KEYS[app.video_placement()])
	if id == "glow":
		return tr(ITEM_KEYS[id]) % tr(KEY_GLOW_REDUCED if app.glow() == "reduced" else KEY_GLOW_FULL)
	return tr(ITEM_KEYS[id])


# The assignment of one singer (0, 1): from the core; empty when none.
func _mic_of(singer: int) -> Dictionary:
	for m in JSON.parse_string(app.mics_json()):
		if int(m["singer"]) == singer:
			return m
	return {}


# A singer's microphone: the device and, of a stereo device, the channel.
func _mic_text(singer: int, devices: Dictionary) -> String:
	var d: Dictionary = devices["input"]
	if d["fixed"]:
		return tr(KEY_DEVICE_FIXED)
	var m := _mic_of(singer)
	if m.is_empty():
		return tr(KEY_MIC_NONE)
	var text: String
	if singer == 0 and d["fallback"]:
		text = tr(KEY_DEVICE_MISSING) % d["chosen_name"]
	elif m["device"] == null:
		text = tr(KEY_DEVICE_DEFAULT)
	else:
		text = str(m["device"]) if m["present"] else tr(KEY_DEVICE_MISSING) % m["device"]
	var channel := int(m["channel"])
	return text if channel == 0 else "%s · %s" % [text, tr(KEY_MIC_CHANNEL[channel])]


# The value of the song wishes row: off, the address while the helper serves, or why it does not.
func _wishes_value() -> String:
	var w: Dictionary = JSON.parse_string(app.wishes_json())
	match w["status"]:
		"ready":
			return tr("WISH_VALUE_ON") % _short_address(w["url"])
		"starting":
			return tr("WISH_VALUE_STARTING")
		"failed":
			return tr(WISH_FAILURE_KEYS.get(w["reason"], "WISH_FAILED_OTHER"))
	return tr(KEY_OFF)


# The address without the scheme: what a guest types.
func _short_address(url: String) -> String:
	return url.trim_prefix("http://")


# Song wishes (#833): the address on the song list while the helper serves, a toast for each new wish
# (not while a song is sung), and the evening panel follows the evening list.
func _show_wishes() -> void:
	var w: Dictionary = JSON.parse_string(app.wishes_json())
	var on_songs: bool = app.screen() == "songs"
	# the address and its QR code stay while the evening panel is open: that is where guests' wishes land
	wish_address.visible = on_songs and w["status"] == "ready"
	if wish_address.visible:
		wish_address.text = tr("WISH_ADDRESS") % _short_address(w["url"])
	wish_qr.visible = wish_address.visible
	if wish_qr.visible:
		wish_qr.show_rows(app.wish_qr())
	var count: int = w["count"]
	if count != wish_seen:
		wish_seen = count
		var last = w["last"]
		if last != null and app.screen() not in ["play", "voice"] and not song_list.collections_open():
			var who: String = str(last["name"])
			var what: String = tr("SONG_ROW") % [last["artist"], last["title"]] if str(last["artist"]) != "" else str(last["title"])
			wish_toast.text = (tr("WISH_TOAST") % [who, what]) if who != "" else (tr("WISH_TOAST_ANON") % what)
			wish_toast.visible = true
			wish_toast_until = Time.get_ticks_msec() + 5000
		song_list.collection_panel.reload()
	if wish_toast.visible and (Time.get_ticks_msec() > wish_toast_until or app.screen() in ["play", "voice"] or song_list.collections_open()):
		wish_toast.visible = false


# "Artist – Title" of an evening entry; the file name of a plain audio file or a song without names.
func _entry_text(m: Dictionary) -> String:
	if m["artist"] == "" and m["title"] == "" or m["audio_only"]:
		return str(m["id"]).get_file()
	return tr("SONG_ROW") % [m["artist"], m["title"]]


# What the result screen says of the evening: the entries passed over to reach the next, or its end.
func _evening_notice() -> String:
	var offer = evening.get("offer")
	if offer == null:
		return ""
	var lines := PackedStringArray()
	var skipped: Array = offer["skipped"]
	if not skipped.is_empty():
		var first: Dictionary = skipped[0]
		var reason := tr(EVENING_REASON_KEYS[first["reason"]])
		if skipped.size() == 1:
			lines.append(tr(KEY_EVENING_SKIPPED) % [_entry_text(first), reason])
		else:
			lines.append(tr(KEY_EVENING_SKIPPED_MORE) % [_entry_text(first), reason, skipped.size() - 1])
	if offer["next"] == null:
		lines.append(tr(KEY_EVENING_END))
	return "\n".join(lines)


# The second line of a row: what the calibration row does, how much room the separated vocals use.
func _row_subtitle(id: String) -> String:
	if id == "calibration":
		return tr(KEY_CALIBRATION_SUBTITLE)
	if id == "mic-sing":
		return tr("ITEM_MIC_SING_CANCEL" if app.mic_assign() >= 0 else "ITEM_MIC_SING_SUBTITLE")
	if id == "stems":
		var c = _settings_state().get("stems")
		return tr(KEY_STEMS_SIZE) % StoragePanel.format_bytes(int(c["bytes"])) if c != null else ""
	return ""


func _settings_state() -> Dictionary:
	return JSON.parse_string(app.settings_json())


func _show_settings(devices: Dictionary) -> void:
	var st := _settings_state()
	var topics := []
	for t in st["topics"]:
		topics.append({"label": tr(TOPIC_KEYS[t["id"]]), "summary": tr(TOPIC_SUMMARY_KEYS[t["id"]]), "icon": TOPIC_ICONS[t["id"]]})
	topics.append({"label": tr(ITEM_KEYS["back"]), "summary": "", "icon": TOPIC_ICONS["back"]})
	var topic: int = st["topic"]
	var rows := []
	for id in st["topics"][topic]["rows"]:
		var text := _item_text(id, devices)
		var at := text.find(": ")
		var mic := _mic_of(MIC_ROWS[id]) if id in MIC_ROWS else {}
		rows.append({"label": text.substr(0, at) if at > 0 else text, "value": text.substr(at + 2) if at > 0 else "",
			"subtitle": _row_subtitle(id), "steps": not id in ROWS_WITHOUT_STEPS,
			"head": id == "folder", "level": float(mic["level"]) if not mic.is_empty() else -1.0})
	settings_view.glow = items_box.glow
	var asked: int = app.mic_assign()
	var title: String = topics[topic]["label"] if asked < 0 else tr("MIC_ASK") % app.singer_name(asked)
	settings_view.show_state(topics, topic, st["column"], app.focus(), title, rows)


# A click on a topic or row: the same commands as the controller (leave the column, move the focus,
# confirm), so the core stays the only place that knows the state.
func _settings_picked(in_column: bool, index: int) -> void:
	var st := _settings_state()
	if in_column and not st["column"]:
		# the focus may be on Back while the last topic is only previewed: light the shown topic first
		while app.focus() != st["topic"]:
			app.input("navigate", "up" if app.focus() > st["topic"] else "down")
		app.input("select", "")
	elif not in_column and st["column"]:
		app.input("abort", "")
	var n: int = app.items().size()
	for i in (index - app.focus() + n) % n:
		app.input("navigate", "down")
	app.input("select", "")


func render_scale_text(p: int) -> String:
	if p == 100:
		return tr(KEY_RENDER_NATIVE) % Fmt.percent(p)
	return tr(KEY_RENDER_FSR) % [Fmt.percent(p), tr(FSR_KEYS.get(p, "FSR_QUALITY"))]


func _refresh() -> void:
	var screen: String = app.screen()
	evening = JSON.parse_string(app.evening_json()) if screen in ["voice", "play", "result"] else {}
	_show_evening(screen)
	title_label.text = tr(SCREEN_KEYS[screen])
	screen_label.text = tr(KEY_TITLE)
	var items: PackedStringArray = app.items()
	var texts := PackedStringArray()
	var icons := PackedStringArray()
	var devices: Dictionary = JSON.parse_string(app.devices_json())
	_show_notices(devices)
	for id in items if screen != "settings" and screen != "party" else PackedStringArray():  # these views build their own
		texts.append(_item_text(id, devices))
		icons.append(ITEM_ICONS.get(id, ""))
	var paused: bool = app.paused()
	pause_menu.visible = paused
	if paused:
		pause_menu.show_state(texts, app.focus(), items_box.glow)
		texts = PackedStringArray()  # the overlay carries the focus list
	if screen != "settings":
		folder_picker.visible = false
		usdb_account.visible = false
	storage_panel.show_state(app.storage_json() if screen == "settings" else "", items_box.glow)
	if folder_picker.visible:
		folder_picker.show_state(items_box.glow)
	if usdb_account.visible:
		usdb_account.show_state(items_box.glow)
	# the genre question also comes up over the song list, before the first genre lookup (PFS-59)
	lyrics_question.show_state(app.lyrics_question() and screen in ["settings", "songs"] and not folder_picker.visible, items_box.glow, app.genre_question())
	column.visible = not paused and not folder_picker.visible and not usdb_account.visible and not storage_panel.visible and not lyrics_question.visible
	var on_menu := screen == "menu"
	menu_view.visible = on_menu
	if on_menu:
		menu_view.show_state(items, texts, app.focus(), items_box.glow)
		texts = PackedStringArray()  # the menu draws its own entries
	var on_settings := screen == "settings"
	settings_view.visible = on_settings
	if on_settings:
		_show_settings(devices)
		texts = PackedStringArray()  # the settings view draws its own topics and rows
	items_box.min_width = EVENING_ITEMS_WIDTH if "evening-next" in items else LIST_WIDTH
	items_box.icons = icons
	items_box.set_entries(texts, app.focus())
	var on_start := screen == "start"
	start_view.visible = on_start
	items_box.visible = not texts.is_empty()
	var hs: String = app.highscores_json() if screen == "result" else ""
	highscores.visible = not hs.is_empty()
	if highscores.visible:
		highscores.show_state(JSON.parse_string(hs), items_box.glow)
	var players: Dictionary = JSON.parse_string(app.players_json())
	setup_view.visible = screen == "players"
	if setup_view.visible:
		setup_view.show_state(players, items_box.glow)
	_show_singer(screen, players)
	var party_text: String = app.party_json() if screen == "party" else ""
	party_view.visible = not party_text.is_empty()
	if party_view.visible:
		party_view.show_state(JSON.parse_string(party_text), items, app.focus(), items_box.glow)
	var on_songs := screen == "songs"
	song_list.visible = on_songs
	if on_songs:
		song_list.glow = items_box.glow
		var code: String = app.load_error()
		var sj: Dictionary = JSON.parse_string(app.songs_json())
		song_list.show_state(sj, tr(LOAD_ERROR_KEYS.get(code, code)) if code != "" else "")
		_remember_song(sj)
	var on_calibration := screen == "calibration"
	calibration_view.visible = on_calibration
	if on_calibration:
		var calibration: Dictionary = JSON.parse_string(app.calibration_json())
		calibration["singer"] = app.calib_singer_name()
		calibration_view.show_state(calibration)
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
	if screen == "players" and players["wheel"] == null:
		hint_label.text = tr(KEY_PLAYERS_HINT)
	if app.entering_name():
		hint_label.text = tr(KEY_NAME_HINT)
	clock_label.text = tr(KEY_CLOCK) % Fmt.integer(app.clock_ms()) if screen == "play" else ""
	var sc: String = app.score_json() if screen == "result" else ""
	result_view.visible = not sc.is_empty()
	if not sc.is_empty():
		var r: Dictionary = JSON.parse_string(sc)
		result_view.glow = items_box.glow
		var s2: String = app.score2_json()
		var partner: Dictionary = {} if players.get("partner") == null else players["partner"]
		result_view.show_state(r, _song["title"], _song["artist"], _song["cover"], items_box.glow, _singer(players),
			partner, {} if s2.is_empty() else JSON.parse_string(s2))
	var sing_along: String = app.sing_along_json() if screen == "play" else ""
	highway.sing_along = JSON.parse_string(sing_along) if not sing_along.is_empty() else {}
	var round_plan: String = app.round_json() if screen == "play" else ""
	highway.party_round = JSON.parse_string(round_plan) if not round_plan.is_empty() else {}
	# on the play screen with a song the menu column gives way to the highway
	highway.visible = screen == "play" and app.song_loaded()
	highway.song_title = tr(KEY_SONG_TITLE) % [_song["title"], _song["artist"]] if _song["title"] != "" else ""
	if highway.party_round.get("type") == "medley":
		highway.song_title = tr("PARTY_MEDLEY_TITLE")
	elif highway.song_title != "" and app.song_key() != 0:
		highway.song_title += " · " + tr("PLAY_KEY") % KeyPicker.key_text(app.song_key())
	var titled: bool = not (on_start or on_menu or highway.visible)
	title_label.visible = titled
	header.visible = true
	clock_label.visible = screen == "play" and not highway.visible
	# the prose help stays for the screens without button hints of their own
	hint_label.visible = screen == "play" and not highway.visible or app.entering_name() \
		or (screen == "players" and players["wheel"] == null)
	_show_hints(screen, paused, players)
	_backdrop(screen)
	_layout(screen)


# The song of the evening that is sung or whose result is on show gives the title; the evening label
# says what was passed over.
func _show_evening(screen: String) -> void:
	var current = evening.get("current")
	if current != null:
		var title: String = current["title"] if current["title"] != "" else str(current["id"]).get_file()
		_song = {"title": title, "artist": current["artist"], "cover": null}
	var notice := _evening_notice() if screen == "result" else ""
	evening_label.text = notice
	evening_label.visible = notice != ""


# Who sings: {label, colour, avatar}, empty in Open Mic.
func _singer(players: Dictionary) -> Dictionary:
	return {} if players["singer"] == null else players["singer"]


# The singer on the play screen and, when players take turns, in the song list header.
func _show_singer(screen: String, players: Dictionary) -> void:
	var singer := _singer(players)
	highway.singer = singer
	highway.partner = players["partner"] if app.duet() and players.get("partner") != null else {}
	var turns: bool = screen == "songs" and players["takes_turns"] and not app.keyboard_open()
	singer_panel.visible = turns
	if turns:
		singer_panel.show_state(singer, tr(hints.key_cap("next-singer")), items_box.glow)
	song_list.header_room = singer_panel.position.x + singer_panel.size.x if turns else 0.0
	players_hint.visible = screen == "songs" and not app.keyboard_open() and not song_list.filter_open() and not song_list.collections_open()
	players_hint.pad = hints.pad
	song_list.surprise_hint.pad = hints.pad
	players_hint.show_hints([["players", "HINTS_PLAYERS"]])


# Title, artist and cover of the focused song: the play and result screens show the chosen one.
func _remember_song(sj: Dictionary) -> void:
	for r in sj.get("rows", []):
		if r.get("focus", false):
			_song = {"title": str(r.get("title", "")), "artist": str(r.get("artist", "")), "cover": song_list.focused_cover}
			if _song["title"] == "":
				_song["title"] = str(r.get("path", "")).get_file()


func _show_hints(screen: String, paused: bool, players: Dictionary) -> void:
	var key := "folder" if folder_picker.visible else screen
	if screen == "result" and app.items().size() > 1:
		key = "result-evening"

	if screen == "players" and players["wheel"] != null:
		key = "wheel"
	if paused:
		key = "paused"
	elif screen == "songs" and app.keyboard_open():
		key = "keyboard"
	elif screen == "songs" and song_list.key_pick_open():
		key = "key"
	elif screen == "songs" and song_list.choice_open():
		key = "choice"
	elif screen == "songs" and song_list.filter_open():
		key = "filter"
	elif screen == "songs" and song_list.collections_open():
		key = song_list.collection_panel.hint_key()
	elif app.entering_name():
		key = "name"
	elif screen == "settings" and _settings_state()["column"]:
		key = "settings-column"
	elif screen == "play":
		key = "" if app.playing() or highway.visible else "play-idle"
	if usdb_account.visible:
		key = "usdb-entry" if usdb_account.is_editing() else "usdb"
	if storage_panel.visible:
		key = "storage"
	if lyrics_question.visible:
		key = "lyrics-question"
	hints.show_hints(HINTS.get(key, []))


func _backdrop(screen: String) -> void:
	match screen:
		"start":
			backdrop.set_preset("start")
			backdrop.set_cover(null)
		"menu":
			backdrop.set_preset("menu")
			backdrop.set_cover(null)
		"songs":
			backdrop.set_preset("songs")
			backdrop.set_cover(song_list.focused_cover)
		"play", "result", "voice":
			backdrop.set_preset("play" if screen == "play" else "songs")
			backdrop.set_cover(_song["cover"] if app.song_loaded() or screen == "result" else null)
		_:
			backdrop.set_preset("panel")
			backdrop.set_cover(null)
	backdrop.show_eq = screen == "play" and highway.visible and app.playing()


func _layout(screen: String) -> void:
	var view := column.size
	var w := view.x
	var h := view.y
	header.position = Vector2.ZERO
	header.size = Vector2(w, 150)
	title_label.position = Vector2(MARGIN + 66.0, 36.0)
	title_label.size = Vector2(w * 0.6, 80)
	hints.position = Vector2(w * 0.3, h - 92.0)
	hints.size = Vector2(w * 0.7 - 60.0, 50)
	setup_view.position = Vector2.ZERO
	setup_view.size = view
	party_view.position = Vector2.ZERO
	party_view.size = view
	singer_panel.position = Vector2(w * 0.5 - 350.0, 34.0)
	singer_panel.size = Vector2(700.0, 76.0)
	players_hint.position = Vector2(MARGIN, h - 92.0)
	players_hint.size = Vector2(320.0, 50)
	hint_label.size = Vector2(w * 0.7, 0)
	hint_label.position = Vector2(w * 0.15, h * 0.5 + 90.0 if screen == "play" else h - 156.0)
	clock_label.position = Vector2(0, h * 0.5)
	clock_label.size = Vector2(w, 60)
	var list_h := items_box.custom_minimum_size.y
	items_box.size = Vector2(items_box.min_width, list_h)
	match screen:
		"settings":
			settings_view.position = Vector2(MARGIN + 30.0, 190.0)
			settings_view.size = Vector2(w - 2.0 * (MARGIN + 30.0), settings_view.list_height())
		"result":
			var card_h := 590.0 if result_view.singer.is_empty() else 672.0 + (ResultView.DUET_ROW if result_view.duet() else 0.0)
			var panel_h := minf(h - 330.0, card_h)  # ends below tiles or singers
			result_view.position = Vector2(MARGIN + 30.0, 170.0)
			result_view.size = Vector2(w * 0.5 - MARGIN, panel_h)
			highscores.size = highscores.custom_minimum_size
			highscores.position = Vector2(w - MARGIN - 30.0 - highscores.size.x,
				maxf(150.0, minf(170.0, h - 120.0 - highscores.size.y)))
			items_box.position = Vector2(MARGIN + 30.0, result_view.position.y + panel_h + 28.0)
			if not result_view.visible:
				items_box.position = Vector2((w - items_box.min_width) * 0.5, h - 260.0)
			# the notice about the evening sits under the highscores, in the free right column
			evening_label.size = Vector2(highscores.size.x, 0)
			evening_label.size.y = evening_label.get_combined_minimum_size().y
			evening_label.position = Vector2(highscores.position.x, minf(highscores.position.y + highscores.size.y + 24.0, h - 60.0 - evening_label.size.y))
		"players", "party":
			items_box.position = Vector2.ZERO
		"calibration":
			calibration_view.position = Vector2((w - 1180.0) * 0.5, 200.0)
			calibration_view.size = Vector2(1180.0, 0)
			items_box.position = Vector2((w - items_box.min_width) * 0.5, calibration_view.position.y + calibration_view.size.y + 40.0)
		_:
			items_box.position = Vector2((w - items_box.min_width) * 0.5, maxf(200.0, (h - list_h) * 0.5))
	header.queue_redraw()


# Screen header: the compact logo on the menu, else the screen icon in front of the title.
func _draw_header() -> void:
	var screen: String = app.screen()
	if screen == "menu" and _logo != null:
		var lw := 430.0
		header.draw_texture_rect(_logo, Rect2(MARGIN, 40.0, lw, lw * _logo.get_height() / _logo.get_width()), false)
	elif title_label.visible:
		Komet.icon(header, SCREEN_ICONS.get(screen, ""), Vector2(MARGIN + 24.0, 76.0), 44.0, Komet.ACCENT, 4.0)
	if screen == "calibration":  # the instructions sit on a glass panel
		var r := Rect2(calibration_view.position, calibration_view.size).grow(36.0)
		Komet.box(header, r, Komet.EDGE, 36.0, 2.0, items_box.glow, Komet.PANEL, 20.0)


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
	for m in JSON.parse_string(app.mics_json()):
		if not m["present"]:
			lines.append(tr("NOTICE_SINGER_MIC") % m["name"])
	var joined := "\n".join(lines)
	if joined != notice_label.text:
		notice_label.text = joined
		notice_since = Time.get_ticks_msec()
	var in_the_way: bool = app.playing() and Time.get_ticks_msec() - notice_since > NOTICE_ON_PLAY_MS
	notice_label.visible = not lines.is_empty() and not in_the_way


# A controller that drops out while singing pauses the song; any controller resumes it.
func _on_pad_connection(_device: int, connected: bool) -> void:
	if not connected and app.playing():
		app.input("pause", "")


# player voice (#760): preset names in switching order (usn_core::voicefx::PRESETS)
const VOICE_PRESETS := ["VOICE_PRESET_NATURAL", "VOICE_PRESET_STUDIO_DRY", "VOICE_PRESET_STUDIO_SPACE", "VOICE_PRESET_TINA_MATCH",
	"VOICE_PRESET_DENSE", "VOICE_PRESET_DOUBLER", "VOICE_PRESET_RADIO_LEAD", "VOICE_PRESET_LIVE_LEAN"]


func _voice_text() -> String:
	var v: Dictionary = JSON.parse_string(app.voice_info())
	var orig: String = tr("VOICE_NOT_SEPARATED") if v["orig_pct"] == null else "%d %%" % int(v["orig_pct"])
	var own: String = tr("VOICE_OFF") if v["own_db"] == null else "%+.1f dB" % float(v["own_db"])
	var p: int = int(v["preset"])
	return tr("VOICE_SLIDER") % [int(v["step"]), int(v["steps"]), orig, own] + "\n" \
		+ tr("VOICE_PRESET") % [p + 1, int(v["presets"]), tr(VOICE_PRESETS[p])]


# player voice (#760): overlay for 2.5 s
func _show_voice(text: String) -> void:
	voice_label.text = text
	voice_label.visible = true
	voice_label_until = Time.get_ticks_msec() + 2500
