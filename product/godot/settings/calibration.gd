# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Microphone calibration view (ML-C18, DR-INT07, UID-S6): shows the state of the Rust calibration,
# owns no logic. Every string comes from the translation catalogues in i18n/ (DR-IF15).
extends VBoxContainer

const KEY_INSTRUCTIONS := "CAL_INSTRUCTIONS"
const KEY_CURRENT := "CAL_CURRENT"
const KEY_RUNNING := "CAL_RUNNING"
const KEY_PROPOSED := "CAL_PROPOSED"
const KEY_FAILED := "CAL_FAILED"
const REASON_KEYS := {
	"too_few": "CAL_TOO_FEW", "ambiguous_period": "CAL_AMBIGUOUS", "clock_jump": "CAL_CLOCK_JUMP",
	"too_scattered": "CAL_TOO_SCATTERED", "no-microphone": "CAL_NO_MICROPHONE",
	"no-audio": "CAL_NO_AUDIO", "out-of-range": "CAL_OUT_OF_RANGE",
}

@onready var instructions: Label = $Instructions
@onready var current: Label = $Current
@onready var status: Label = $Status


func show_state(d: Dictionary) -> void:
	var who: String = d.get("singer", "")
	instructions.text = tr(KEY_INSTRUCTIONS) if who == "" else "%s\n%s" % [tr("CAL_SINGER") % who, tr(KEY_INSTRUCTIONS)]
	current.text = tr(KEY_CURRENT) % Fmt.integer(roundi(d["offset_ms"]))
	match d["phase"]:
		"running":
			status.text = tr(KEY_RUNNING)
		"proposed":
			status.text = tr(KEY_PROPOSED) % [Fmt.integer(roundi(d["proposed_ms"])), Fmt.integer(roundi(d["spread_ms"]))]
		"failed":
			status.text = tr(KEY_FAILED) % tr(REASON_KEYS[d["reason"]])
		_:
			status.text = String()
