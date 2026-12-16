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
                found -= {"ALREADY_PAUSED", "NOT_PAUSED", "USN_AUDIO_DEVICE", "USN_MIC_DEVICE",
                          "PC-NOTE-MISSING", "SCORING_CONTOUR", "USNOVA-GENERATED", "USNOVA-EXPORT", "DEVICE_MISMATCH", "INVALID_CLASSIC",
                          "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_DATA_HOME",
                          "USN_EXPERIMENT_WORKER_POLICY", "USN_EXPERIMENT_WORKER_CGROUP", "USN_SEPARATE_READY", "SCHED_OTHER", "SCHED_BATCH",
                          # environment of the manual player-voice runs (voice.rs, ignored tests)
                          "USN_VOICE_WAV", "USN_VOICE_TXT", "USN_VOICE_OUT", "USN_VOICE_START", "USN_VOICE_PRESET", "USN_FB_GAIN", "USN_FB_HZ"}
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
