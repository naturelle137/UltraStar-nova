# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Pause overlay of the play screen (UID-S4, ML-C4): a scrim over the frozen play screen with
# resume, restart and abort in the neon focus list (ADR-0029). Presentation only: the session
# state and the focus live in the Rust core; every string comes from i18n/ (DR-IF15).
extends Control

const KEY_TITLE := "PAUSE_TITLE"
const KEY_HINT := "PAUSE_HINT"
const SCRIM := 0.95  # share of the background colour laid over the play screen

var title := Label.new()
var rows := FocusList.new()
var hint := Label.new()


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var scrim := ColorRect.new()
	scrim.color = Color(Komet.BACKGROUND, SCRIM)
	scrim.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(scrim)
	var column := VBoxContainer.new()
	column.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	column.grow_horizontal = Control.GROW_DIRECTION_BOTH
	column.grow_vertical = Control.GROW_DIRECTION_BOTH
	column.add_theme_constant_override("separation", 20)
	title.add_theme_font_size_override("font_size", 40)
	title.add_theme_color_override("font_color", Komet.ACCENT)
	for l in [title, hint]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	for n in [title, rows, hint]:
		column.add_child(n)
	add_child(column)


func show_state(texts: PackedStringArray, focused: int, glow: int) -> void:
	title.text = tr(KEY_TITLE)
	hint.text = tr(KEY_HINT)
	rows.glow = glow
	rows.set_entries(texts, focused)
