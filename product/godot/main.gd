# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Presentation only: state and logic live in the Rust core (UsnApp); every user-facing string
# comes from the translation catalogues in i18n/ (DR-IF15). Message ids appear as constants.
extends Control

const SCREEN_KEYS := {"menu": "SCREEN_MENU", "settings": "SCREEN_SETTINGS", "play": "SCREEN_PLAY"}
const ITEM_KEYS := {
	"play": "ITEM_PLAY", "settings": "ITEM_SETTINGS", "quit": "ITEM_QUIT",
	"locale": "ITEM_LOCALE", "back": "ITEM_BACK",
}
const LOCALE_KEYS := {"de": "LOCALE_DE", "en": "LOCALE_EN"}
const HINT_KEYS := {"idle": "HINT_PLAY_IDLE", "playing": "HINT_PLAY_RUNNING"}
const KEY_TITLE := "APP_TITLE"
const KEY_CLOCK := "CLOCK_LINE"

var app: UsnApp
var title_label := Label.new()
var screen_label := Label.new()
var items_box := FocusList.new()
var hint_label := Label.new()
var clock_label := Label.new()


func _ready() -> void:
	app = UsnApp.new()
	add_child(app)
	var args := OS.get_cmdline_user_args()
	app.configure(args)
	TranslationServer.set_locale(app.locale())
	RenderingServer.set_default_clear_color(Komet.BACKGROUND)
	theme = Komet.build_theme()
	var backdrop := ColorRect.new()
	backdrop.color = Komet.BACKGROUND
	backdrop.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(backdrop)
	var column := VBoxContainer.new()
	column.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	column.grow_horizontal = Control.GROW_DIRECTION_BOTH
	column.grow_vertical = Control.GROW_DIRECTION_BOTH
	for a in args:
		if a.begins_with("--usn-glow="):
			items_box.glow = Komet.glow_from_name(a.substr(11))  # UID-F2: full | reduced
	title_label.add_theme_font_size_override("font_size", 40)
	title_label.add_theme_color_override("font_color", Komet.ACCENT)
	screen_label.add_theme_font_size_override("font_size", 28)
	for n in [title_label, screen_label, items_box, hint_label, clock_label]:
		column.add_child(n)
	add_child(column)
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
	if event.is_action("ui_down"):
		app.input("navigate", "down")
	elif event.is_action("ui_up"):
		app.input("navigate", "up")
	elif event.is_action("ui_cancel"):
		app.input("abort", "")
	elif event.is_action("ui_accept"):
		if app.screen() == "play":
			app.input("start", "")
		else:
			app.input("select", "")


func _process(_delta: float) -> void:
	var finished: bool = app.tick()
	for effect in app.take_effects():
		if effect.begins_with("locale:"):
			TranslationServer.set_locale(effect.substr(7))
		elif effect == "quit":
			finished = true
	_refresh()
	if DisplayServer.get_name() == "headless":
		app.presented()  # nothing is drawn headless; the refreshed state counts as presented
	if finished:
		app.shutdown()
		get_tree().quit()


func _refresh() -> void:
	var screen: String = app.screen()
	title_label.text = tr(KEY_TITLE)
	screen_label.text = tr(SCREEN_KEYS[screen])
	var items: PackedStringArray = app.items()
	var texts := PackedStringArray()
	for id in items:
		if id == "locale":
			texts.append(tr(ITEM_KEYS[id]) % tr(LOCALE_KEYS[app.locale()]))
		else:
			texts.append(tr(ITEM_KEYS[id]))
	items_box.set_entries(texts, app.focus())
	hint_label.text = tr(HINT_KEYS["playing" if app.playing() else "idle"]) if screen == "play" else ""
	clock_label.text = tr(KEY_CLOCK) % app.clock_ms() if screen == "play" else ""
