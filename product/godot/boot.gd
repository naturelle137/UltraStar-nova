# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Bootstrap scene: checks that the Rust extension (usn.gdextension) loaded before the real main
# scene is parsed. main.gd names the extension class UsnApp; without the library that script
# fails to compile and the process would hang with an empty window (#662). Deliberately no
# reference to any extension class here.
extends Control

const MAIN_SCENE := "res://main.tscn"
const EXIT_CODE_EXTENSION := 1
const KEY_MISSING := "BOOT_EXTENSION_MISSING"
const KEY_CLOSE := "BOOT_CLOSE_HINT"
const MESSAGE_PX := 36


func _ready() -> void:
	if ClassDB.class_exists("UsnApp"):
		get_tree().change_scene_to_file.call_deferred(MAIN_SCENE)
		return
	var message := tr(KEY_MISSING)
	printerr("UltraStar nova: ", message)
	if DisplayServer.get_name() == "headless":
		get_tree().quit(EXIT_CODE_EXTENSION)
		return
	var bg := ColorRect.new()
	bg.color = Color(0.05, 0.05, 0.09)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	var label := Label.new()
	label.text = message + "\n\n" + tr(KEY_CLOSE)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.add_theme_font_size_override("font_size", MESSAGE_PX)
	label.set_anchors_preset(Control.PRESET_FULL_RECT)
	label.offset_left = 120
	label.offset_right = -120
	add_child(label)


func _input(event: InputEvent) -> void:
	if not is_inside_tree() or ClassDB.class_exists("UsnApp"):
		return
	if event is InputEventKey or event is InputEventMouseButton or event is InputEventJoypadButton:
		if event.is_pressed():
			get_tree().quit(EXIT_CODE_EXTENSION)
