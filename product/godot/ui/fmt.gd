# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Numbers the screens show, formatted by the UI language (ML-C22, DR-IF15, KPI-09). The rules are
# those of tests/conformance/i18n-format: thousands grouped by three (de `1.234`, en `1,234`) and
# percent as `85 %` (de) / `85%` (en); test_screens.py compares the output with the reference.
# Whole numbers only: the product shows no fractions and no dates (a song length is m:ss, SongFacts).
class_name Fmt
extends RefCounted


static func _german() -> bool:
	return TranslationServer.get_locale().begins_with("de")


# `9850` as `9.850` (de) or `9,850` (en).
static func integer(n: int) -> String:
	var digits := str(absi(n))
	var out := ""
	for i in digits.length():
		if i > 0 and (digits.length() - i) % 3 == 0:
			out += "." if _german() else ","
		out += digits[i]
	return ("-" if n < 0 else "") + out


# `85` as `85 %` (de) or `85%` (en).
static func percent(n: int) -> String:
	return integer(n) + (" %" if _german() else "%")
