# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Global settings reference store (DR-SUB09, DR-IF10, KPI-G22 tooling part).

``SettingsStore(path)`` exposes ``values`` and ``reasons`` after loading. ``save(changes)``
returns ``OK``, ``INVALID_VALUE``, ``SOURCE_PRESERVED`` or ``WRITE_FAILED``. Invalid
changes never write. A damaged, incompatible or partly invalid source is never overwritten;
its usable values can be inspected and explicitly saved to a different, new store. Unknown
keys survive valid round trips. Single writer; external concurrent edits are not supported.

Prototype assumptions, not product requirements: schema version 1; device is None or a
nonempty identifier up to 256 characters; language is de or en (default de); difficulty is
easy, normal or hard (default normal); calibration is None or an object containing device and
finite offset_ms in [-1000, 1000]. Defaults for device and calibration are None. A calibration
for another device is retained on disk but exposed as None with DEVICE_MISMATCH. A file with
missing fields uses defaults with MISSING codes. Newer or unknown versions retain individually
valid fields but cannot be written by this implementation. Run ``python -m usn.settings``
for a self-check under USN_WORK_DIR. No product stack or maturity credit is claimed.
"""

import copy
import json
import math
import tempfile
from pathlib import Path

from usn.libcollect import _write_atomic
from usn.paths import resolve

VERSION = 1
SONG_WISHES = "general.song_wishes"  # optional bool, default false: song wishes LAN helper (#833)
WRITE_SONG_FILES = "library.write_song_files"  # optional: absent means the default, no reason code
SONG_VOCALS = "audio.song_vocals"  # optional like WRITE_SONG_FILES, integer 0..100
PREVIEW_VOLUME = "audio.preview_volume"  # optional, integer 0..100 (0 = off), song preview
# optional bool or null: LRCLIB lookup (#612); null = not asked yet, never on (PFS-53)
ONLINE_LYRICS = "library.online_lyrics"
# optional bool or null: genre lookup at musicbrainz.org (PFS-59), asked like ONLINE_LYRICS
ONLINE_GENRE = "library.online_genre"
STORAGE_BUDGET = "library.storage_budget"  # optional, null (no budget) or integer bytes (DR-HW08)
VOICE_LEVEL = "audio.voice_level"  # optional, integer 0..10: player voice slider step (#767)
VOICE_PRESET = "audio.voice_preset"  # optional, integer 0..7: player voice effect preset (#767)
OUTPUT_OFFSET = "audio.output_offset_ms"  # optional, integer 0..500: manual output offset (#767)
MIC_LEFT = "audio.mic_left"  # optional, integer 0..2: player of the left microphone channel
MIC_RIGHT = "audio.mic_right"  # optional, integer 0..2: player of the right microphone channel
MIC_SENSITIVITY = "audio.mic_sensitivity"  # optional, integer 0..10 (0 = auto): scoring level gate
MAX_BUDGET = (1 << 53) - 1
OPTIONAL = (
    SONG_WISHES,
    WRITE_SONG_FILES,
    SONG_VOCALS,
    PREVIEW_VOLUME,
    ONLINE_LYRICS,
    ONLINE_GENRE,
    STORAGE_BUDGET,
    VOICE_LEVEL,
    VOICE_PRESET,
    OUTPUT_OFFSET,
    MIC_LEFT,
    MIC_RIGHT,
    MIC_SENSITIVITY,
)
DEFAULTS = {
    "device": None,
    "calibration": None,
    "language": "de",
    "difficulty": "normal",
    SONG_WISHES: False,
    WRITE_SONG_FILES: True,
    SONG_VOCALS: 100,
    PREVIEW_VOLUME: 30,
    ONLINE_LYRICS: None,
    ONLINE_GENRE: None,
    STORAGE_BUDGET: None,
    VOICE_LEVEL: 0,
    VOICE_PRESET: 0,
    OUTPUT_OFFSET: 0,
    MIC_LEFT: 1,
    MIC_RIGHT: 1,
    MIC_SENSITIVITY: 0,
}


def _device(value):
    return (
        isinstance(value, str)
        and 0 < len(value) <= 256
        and not any(ord(c) < 32 or ord(c) == 127 for c in value)
    )


def _valid(key, value):
    if key == "device":
        return value is None or _device(value)
    if key == "calibration":
        if value is None:
            return True
        if not isinstance(value, dict) or not _device(value.get("device")):
            return False
        offset = value.get("offset_ms")
        return type(offset) in (int, float) and -1000 <= offset <= 1000 and math.isfinite(offset)
    if key == "language":
        return isinstance(value, str) and value in ("de", "en")
    if key in (WRITE_SONG_FILES, SONG_WISHES):
        return type(value) is bool
    if key in (ONLINE_LYRICS, ONLINE_GENRE):
        return value is None or type(value) is bool
    if key == STORAGE_BUDGET:
        return value is None or (type(value) is int and 0 <= value <= MAX_BUDGET)
    if key in (SONG_VOCALS, PREVIEW_VOLUME):
        return type(value) is int and 0 <= value <= 100
    if key in (VOICE_LEVEL, VOICE_PRESET, OUTPUT_OFFSET):
        top = {VOICE_LEVEL: 10, VOICE_PRESET: 7, OUTPUT_OFFSET: 500}[key]
        return type(value) is int and 0 <= value <= top
    if key in (MIC_LEFT, MIC_RIGHT):
        return type(value) is int and 0 <= value <= 2
    if key == MIC_SENSITIVITY:
        return type(value) is int and 0 <= value <= 10
    return isinstance(value, str) and value in ("easy", "normal", "hard")


class SettingsStore:
    def __init__(self, path):
        self.path = Path(path)
        self.values = DEFAULTS.copy()
        self.reasons = {}
        self.record = {"version": VERSION, **DEFAULTS}
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        except UnicodeError:
            self.reasons["file"] = "DAMAGED"
            return
        except OSError:
            self.reasons["file"] = "UNREADABLE"
            return
        try:
            record = json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
            if not isinstance(record, dict):
                raise ValueError("record must be an object")
        except (ValueError, UnicodeError, RecursionError):
            self.reasons["file"] = "DAMAGED"
            return
        self.record = record
        if type(record.get("version")) is not int or record["version"] != VERSION:
            self.reasons["version"] = "UNSUPPORTED_VERSION"
        for key in DEFAULTS:
            if key not in record:
                if key not in OPTIONAL:
                    self.reasons[key] = "MISSING"
            elif not _valid(key, record[key]):
                self.reasons[key] = "INVALID_VALUE"
            else:
                self.values[key] = copy.deepcopy(record[key])
        self._bind()

    def _bind(self):
        calibration = self.values["calibration"]
        if calibration is not None and calibration["device"] != self.values["device"]:
            self.values["calibration"] = None
            self.reasons["calibration"] = "DEVICE_MISMATCH"

    def save(self, changes):
        if not isinstance(changes, dict) or any(
            key not in DEFAULTS or not _valid(key, value) for key, value in changes.items()
        ):
            return "INVALID_VALUE"
        if any(reason != "DEVICE_MISMATCH" for reason in self.reasons.values()):
            return "SOURCE_PRESERVED"
        record = {**self.record, **changes}
        try:
            _write_atomic(self.path, record)
        except (OSError, ValueError, TypeError, RecursionError):
            return "WRITE_FAILED"
        self.record = record
        self.values = {key: copy.deepcopy(record.get(key, DEFAULTS[key])) for key in DEFAULTS}
        self.reasons = {}
        self._bind()
        return "OK"


def main():
    work = resolve("USN_WORK_DIR")
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as directory:
        path = Path(directory) / "settings.json"
        assert SettingsStore(path).save({"language": "en"}) == "OK"
        assert SettingsStore(path).values["language"] == "en"
    print("settings self-check: ok")


if __name__ == "__main__":
    main()
