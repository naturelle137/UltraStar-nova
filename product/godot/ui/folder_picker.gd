# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Choice of the song folder, operable by controller and keyboard alone (KPI-08): a desktop file
# dialog is not under Gamescope. The first entry takes the folder shown, the second leads up, the
# others open a subfolder; cancel closes without a change. Hidden folders are not listed.
extends Control

signal chosen(path: String)

const VISIBLE := 8
const WIDTH := 1240.0
const KEY_TITLE := "FOLDER_DIALOG_TITLE"
const KEY_USE := "FOLDER_USE"
const KEY_UP := "FOLDER_UP"

var path := "/"
var names := PackedStringArray()  # subfolders of `path`
var focus := 0
var list := FocusList.new()
var title := Label.new()
var where := Label.new()


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false
	title.add_theme_font_override("font", Komet.title_font(820))
	title.add_theme_font_size_override("font_size", 56)
	title.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	where.add_theme_font_size_override("font_size", 30)
	where.add_theme_color_override("font_color", Komet.ACCENT_SOFT)
	where.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	where.clip_text = true
	list.min_width = WIDTH
	list.row_height = 60.0
	list.gap = 10.0
	for n in [title, where, list]:
		add_child(n)


# Starts at the chosen folder, else at the home folder.
func open(current: String) -> void:
	var start := current
	if start == "" or not DirAccess.dir_exists_absolute(start):
		start = OS.get_environment("HOME")
	_enter(start if start != "" else "/")
	visible = true


func press(action: String) -> void:
	var count := names.size() + 2
	match action:
		"up":
			focus = (focus + count - 1) % count
		"down":
			focus = (focus + 1) % count
		"cancel":
			visible = false
		"accept":
			if focus == 0:
				visible = false
				chosen.emit(path)
			elif focus == 1:
				var from := path.get_file()
				_enter(path.get_base_dir())
				focus = maxi(names.find(from) + 2, 0)
			else:
				_enter(path.path_join(names[focus - 2]))


func _enter(folder: String) -> void:
	path = folder.simplify_path()
	focus = 0
	var dir := DirAccess.open(path)
	names = dir.get_directories() if dir != null else PackedStringArray()
	names.sort()


# The home folder is shown as "~": shorter, and no account name on the screen.
func shown_path() -> String:
	var home := OS.get_environment("HOME")
	if home != "" and (path == home or path.begins_with(home + "/")):
		return "~" + path.substr(home.length())
	return path


func show_state(glow: int) -> void:
	var texts := PackedStringArray([tr(KEY_USE), tr(KEY_UP)])
	var icons := PackedStringArray(["folder", "back"])
	for n in names:
		texts.append(n)
		icons.append("folder")
	var from := clampi(focus - VISIBLE / 2, 0, maxi(texts.size() - VISIBLE, 0))
	title.text = tr(KEY_TITLE)
	where.text = shown_path()
	list.glow = glow
	list.icons = icons.slice(from, from + VISIBLE)
	list.set_entries(texts.slice(from, from + VISIBLE), focus - from)
	var x := (size.x - WIDTH) * 0.5
	title.position = Vector2(x, 60.0)
	title.size = Vector2(WIDTH, 80)
	where.position = Vector2(x, 160.0)
	where.size = Vector2(WIDTH, 44)
	list.position = Vector2(x, 230.0)
	list.size = Vector2(WIDTH, list.custom_minimum_size.y)
