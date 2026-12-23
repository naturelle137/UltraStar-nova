# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""KPI-09: catalogue integrity and keys used by the implemented UI."""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GODOT = ROOT / "product/godot"
CORE = ROOT / "product/core/crates"
KEY = re.compile(r'(?<!get_environment\()"([A-Z][A-Z0-9_]*(?:[_-][A-Z0-9]+)+)"')
LITERAL = re.compile(r"""\b(?:text|tooltip_text|placeholder_text|title)\s*(?:\+?=|:=)\s*((?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'))""")


def catalogue(path):
    entries = {}
    fields = {}
    flags = set()
    field = None

    def finish():
        if "msgid" not in fields:
            return
        key = fields["msgid"]
        if not key:  # gettext header
            return
        assert key not in entries, f"{path}: duplicate {key}"
        assert "fuzzy" not in flags, f"{path}: fuzzy {key}"
        assert fields.get("msgstr", "").strip(), f"{path}: empty {key}"
        entries[key] = fields["msgstr"]

    for line in path.read_text(encoding="utf-8").splitlines() + [""]:
        line = line.strip()
        if not line:
            finish()
            fields, flags, field = {}, set(), None
        elif line.startswith("#,"):
            flags.update(x.strip() for x in line[2:].split(","))
        elif line.startswith(("msgid ", "msgstr ")):
            field, value = line.split(None, 1)
            fields[field] = ast.literal_eval(value)
        elif line.startswith('"') and field:
            fields[field] += ast.literal_eval(line)
        elif not line.startswith("#"):
            raise AssertionError(f"{path}: unsupported PO syntax: {line}")
    return entries


def source_keys(paths=None):
    keys = set()
    for path in paths if paths is not None else list(GODOT.rglob("*.gd")) + list(GODOT.rglob("*.tscn")):
        source = path.read_text(encoding="utf-8")
        keys.update(KEY.findall(source))
        keys.update(ast.literal_eval(m) for m in re.findall(r"""\btr\(\s*((?:"[^"\n]+"|'[^'\n]+'))""", source))
        for literal in LITERAL.findall(source):
            value = ast.literal_eval(literal)
            if path.suffix == ".tscn" and KEY.fullmatch('"' + value + '"'):
                keys.add(value)
            else:
                assert not any(c.isalpha() for c in value), f"{path}: hard-coded text {value!r}"
    # Library and codec reasons are passed through usn-core to tr(reason).
    for crate in ("usn-core", "library", "codec"):
        for path in (CORE / crate / "src").rglob("*.rs"):
            found = set(KEY.findall(path.read_text(encoding="utf-8")))
            if crate == "usn-core":
                found -= {"ALREADY_PAUSED", "NOT_PAUSED", "USN_AUDIO_DEVICE", "USN_MIC_DEVICE", "USN_AUDIO_BUFFER", "USN_VOICE_LATENCY", "USN_AUDIO_TRACE", "USN_PARENT_PID",
                          "PC-NOTE-MISSING", "SCORING_CONTOUR", "USNOVA-GENERATED", "USNOVA-EXPORT", "DEVICE_MISMATCH", "INVALID_CLASSIC",
                          "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_DATA_HOME",
                          "USN_EXPERIMENT_WORKER_POLICY", "USN_EXPERIMENT_WORKER_CGROUP", "USN_SEPARATE_BACKGROUND", "USN_WORKER_PLAY_CPUS", "SCHED_OTHER", "SCHED_BATCH",
                          # environment of the manual player-voice runs (voice.rs, ignored tests)
                          "USN_VOICE_WAV", "USN_VOICE_TXT", "USN_VOICE_OUT", "USN_VOICE_START", "USN_VOICE_PRESET", "USN_FB_GAIN", "USN_FB_HZ", "USN_LOOKUP_ARTIST", "USN_LOOKUP_TITLE"}
                keys.update(found)
            else:
                keys.update(k for k in found if k.startswith(("LIB-", "RC-TXT-")))
    return keys


def test_catalogues_cover_product():
    catalogues = {locale: catalogue(GODOT / "i18n" / f"{locale}.po") for locale in ("de", "en")}
    assert catalogues["de"].keys() == catalogues["en"].keys(), "German and English msgid sets differ"
    missing = source_keys() - catalogues["de"].keys()
    assert not missing, f"missing catalogue keys: {sorted(missing)}"


def test_catalogue_rejects_bad_entries(tmp_path):
    import pytest

    path = tmp_path / "bad.po"
    for entry in ('msgid "KEY"\nmsgstr ""', '#, fuzzy\nmsgid "KEY"\nmsgstr "value"',
                  'msgid "KEY"\nmsgstr "a"\n\nmsgid "KEY"\nmsgstr "b"'):
        path.write_text(entry, encoding="utf-8")
        with pytest.raises(AssertionError):
            catalogue(path)


def test_source_checks(tmp_path):
    import pytest

    path = tmp_path / "example.gd"
    path.write_text("label.text = 'Hello'", encoding="utf-8")
    with pytest.raises(AssertionError, match="hard-coded"):
        source_keys([path])
    path.write_text('label.text = tr("MISSING_KEY")', encoding="utf-8")
    assert "MISSING_KEY" in source_keys([path])


# KPI-09, WP-M5-05: the English catalogue holds English text. The German words are generated from the
# German values; the words below also belong to the English text (loanwords, names, technical terms)
# and are the only German words an English value may contain. `IDENTICAL` are the keys whose value is the
# same in both languages (names, key caps, formats of arguments).
WORD = re.compile(r"[A-Za-zÄÖÜäöüß]{3,}")
SHARED_WORDS = {
    "audio", "budget", "edition", "export", "filter", "fsr", "gdext", "genre", "glibc", "hand", "highscore", "install",
    "libusn", "lrclib", "mic", "models", "mono", "name", "normal", "note", "nova", "online", "open", "prep", "secret",
    "select", "service", "sing", "song", "songs", "start", "status", "system", "tab", "tag", "tempo", "text", "trigger",
    "txt", "ultra", "ultrastar", "usdb", "usn", "version", "guide", "delay", "stereo", "original", "studio", "doubler",
    "radio", "lead", "live", "video", "net", "org", "musicbrainz", "lrc", "chart", "party", "team", "teams", "medley",
    "blind",
}
IDENTICAL = {
    "APP_TITLE", "SONG_ROW", "SONG_PATH", "SCREEN_START", "SONGS_STATUS", "VOICE_P1", "VOICE_P2", "PREP_PROGRESS",
    "SONG_ROW_NOTE", "RENDER_FSR", "PLAY_SONG_TITLE", "KEYCAP_F5", "KEYCAP_F6", "FILTER_ACTIVE", "FILTER_GENRE",
    "FILTER_EDITION", "FILTER_TAG", "KEYCAP_R3", "DIFFICULTY_NORMAL", "MODE_OPEN_MIC", "KEYCAP_L3", "KEYCAP_LT",
    "KEYCAP_F2", "KEYCAP_F3", "KEYCAP_F9", "KEYCAP_F10", "KEYCAP_RS_UP", "KEYCAP_RS_DOWN", "SETTINGS_TOPIC_SONGS", "SETTINGS_TOPIC_AUDIO", "KEYCAP_GUIDE", "KEYCAP_F8", "KEY_PICK_ARROWS",
    "ITEM_VIDEO", "SONG_SRC_LRC", "SONG_SRC_ONLINE", "COLLECTION_TITLE_POS", "COLLECTION_ROW", "COLLECTION_CHIP_MORE", "EVENING_ENTRY", "VOICE_PRESET_DOUBLER",
    "SCREEN_PARTY", "MODE_PARTY", "PARTY_KIND_TEAMS", "PLAYER_DEFAULT_TEAM_NAME", "PARTY_COL_NAME", "PARTY_TYPE_MEDLEY", "PARTY_TYPE_BLIND",
    "PARTY_NEXT_MEDLEY", "PARTY_MEDLEY_TITLE",
}


def german_words(de, en):
    """The words of the German values, minus the shared ones."""
    return {w.lower() for v in de.values() for w in WORD.findall(v)} - SHARED_WORDS


def english_leftovers(de, en):
    """(key, word) of every German word in an English value, and every key with the German value."""
    german = german_words(de, en)
    found = [(k, w) for k, v in en.items() for w in WORD.findall(v) if w.lower() in german]
    found += [(k, "<same as German>") for k, v in en.items() if v == de[k] and k not in IDENTICAL]
    found += [(k, "<umlaut>") for k, v in en.items() if re.search("[äöüÄÖÜß]", v)]
    return found


def test_english_catalogue_has_no_german_word_and_no_untranslated_key():
    de, en = catalogue(GODOT / "i18n" / "de.po"), catalogue(GODOT / "i18n" / "en.po")
    assert english_leftovers(de, en) == []
    # the allowlists hold no stale entry: each shared word is used in an English value, each identical key is identical
    used = {w.lower() for v in en.values() for w in WORD.findall(v)}
    assert SHARED_WORDS <= used, sorted(SHARED_WORDS - used)
    assert all(de[k] == en[k] for k in IDENTICAL), [k for k in IDENTICAL if de[k] != en[k]]


def test_the_leftover_check_finds_a_german_word_and_an_untranslated_key():
    de = {"A": "Zurück zum Hauptmenü", "B": "Auswählen", "C": "Start"}
    en = {"A": "Back zum menu", "B": "Auswählen", "C": "Start"}
    found = english_leftovers(de, en)
    assert ("A", "zum") in found and ("B", "Auswählen") in found and ("B", "<same as German>") in found
    assert ("B", "<umlaut>") in found and all(k != "C" or w == "<same as German>" for k, w in found)
