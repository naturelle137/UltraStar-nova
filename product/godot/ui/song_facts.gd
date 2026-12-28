# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# The facts line under title and artist of the focused song (#860): duet badge, length, decade, language,
# record holder and when it was last sung. A value the song does not have is left out, never shown as "?".
# The row of the song list and the clock (`facts.now_ms`, else the system clock) go in, the texts come out (unit-tested by facts_probe.gd).
class_name SongFacts
extends RefCounted

const KEY_DUET := "FACT_DUET"
const KEY_RECORD := "FACT_RECORD"  # "Record: %s %s" (name, points)
const KEY_TODAY := "FACT_LAST_TODAY"
const KEY_YESTERDAY := "FACT_LAST_YESTERDAY"
const KEY_DAYS := "FACT_LAST_DAYS"  # "last sung: %d days ago"
const DAY_S := 86400


# Seconds east of UTC of the local time zone: the day a song was last sung is a calendar day of the player's clock.
static func local_offset_s() -> int:
	return int(Time.get_time_zone_from_system().get("bias", 0)) * 60


# "3:42" for whole seconds.
static func duration(seconds: int) -> String:
	return "%d:%02d" % [seconds / 60, seconds % 60]


# Calendar days between `then_ms` and `now_ms` in the time zone `tz_s` seconds east of UTC; never negative.
static func days_since(then_ms: int, now_ms: int, tz_s: int) -> int:
	var day_then := floori((then_ms / 1000.0 + tz_s) / DAY_S)
	var day_now := floori((now_ms / 1000.0 + tz_s) / DAY_S)
	return maxi(int(day_now - day_then), 0)


# `{"duet": bool, "text": String}` for a row of the song list; `text` is the rest of the line after the badge.
static func line(row: Dictionary, tz_s: int) -> Dictionary:
	var parts := PackedStringArray()
	var moods: Array = row.get("mood", [])
	if not moods.is_empty():
		parts.append(FilterPanel.moods_text(moods))
	var length = row.get("length_s")
	if length != null and int(length) > 0:
		parts.append(duration(int(length)))
	var decade = row.get("decade")
	if decade != null:
		parts.append(FilterPanel.value_text("decade", decade))
	var language = row.get("language")
	if language != null and str(language) != "":
		parts.append(str(language))
	var facts = row.get("facts")
	if facts != null:
		var record = facts.get("record")
		if record != null:
			parts.append(TranslationServer.translate(KEY_RECORD) % [record["name"], Fmt.integer(int(record["points"]))])
		var last = facts.get("last_sung_ms")
		if last != null:
			var days := days_since(int(last), int(facts.get("now_ms", int(Time.get_unix_time_from_system() * 1000.0))), tz_s)
			if days == 0:
				parts.append(TranslationServer.translate(KEY_TODAY))
			elif days == 1:
				parts.append(TranslationServer.translate(KEY_YESTERDAY))
			else:
				parts.append(TranslationServer.translate(KEY_DAYS) % days)
	return {"duet": bool(row.get("duet", false)), "text": " · ".join(parts)}
