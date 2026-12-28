# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from usn import settings


def test_defaults_roundtrip_and_unknown_keys(tmp_path):
    path = tmp_path / "settings.json"
    store = settings.SettingsStore(path)
    assert store.values == settings.DEFAULTS
    assert (
        store.save(
            {
                "device": "mic",
                "calibration": {"device": "mic", "offset_ms": 23},
                "language": "en",
                "difficulty": "hard",
            }
        )
        == "OK"
    )
    record = json.loads(path.read_text())
    record["future"] = {"value": 3}
    path.write_text(json.dumps(record))
    store = settings.SettingsStore(path)
    assert store.save({"language": "de"}) == "OK"
    assert json.loads(path.read_text())["future"] == {"value": 3}
    assert settings.SettingsStore(path).values["calibration"]["offset_ms"] == 23
    assert store.save({"device": "other"}) == "OK"
    assert store.values["calibration"] is None
    assert store.reasons["calibration"] == "DEVICE_MISMATCH"
    assert settings.SettingsStore(path).values["calibration"] is None
    assert store.save({"device": "mic"}) == "OK"
    assert store.values["calibration"]["offset_ms"] == 23


def test_write_song_files_is_optional_validated_and_kept(tmp_path):
    path = tmp_path / "settings.json"
    full = {
        "version": 1,
        "device": None,
        "calibration": None,
        "language": "de",
        "difficulty": "easy",
    }
    path.write_text(json.dumps(full))
    store = settings.SettingsStore(path)
    assert store.reasons == {} and store.values["library.write_song_files"] is True
    assert store.save({"library.write_song_files": False}) == "OK"
    assert settings.SettingsStore(path).values["library.write_song_files"] is False
    assert store.save({"library.write_song_files": 0}) == "INVALID_VALUE"
    path.write_text(json.dumps({**full, "library.write_song_files": "no"}))
    store = settings.SettingsStore(path)
    assert store.reasons == {"library.write_song_files": "INVALID_VALUE"}
    assert store.values["library.write_song_files"] is True
    assert store.save({}) == "SOURCE_PRESERVED"


@pytest.mark.parametrize("blob", [b"", b"{", b"\xff", b"[]", b'{"version": NaN}'])
def test_damage_preserved(tmp_path, blob):
    path = tmp_path / "settings.json"
    path.write_bytes(blob)
    store = settings.SettingsStore(path)
    assert store.values == settings.DEFAULTS
    assert store.reasons["file"] == "DAMAGED"
    assert store.save({"language": "en"}) == "SOURCE_PRESERVED"
    assert path.read_bytes() == blob


def test_partial_and_newer_preserved_with_valid_values(tmp_path):
    path = tmp_path / "settings.json"
    original = json.dumps({"version": 2, "device": "mic", "language": "en", "difficulty": 7})
    path.write_text(original)
    store = settings.SettingsStore(path)
    assert store.values == {
        "device": "mic",
        "calibration": None,
        "language": "en",
        "difficulty": "normal",
        "general.song_wishes": False,
        "library.write_song_files": True,
        "audio.song_vocals": 100,
        "audio.preview_volume": 30,
        "library.online_lyrics": None,
        "library.online_genre": None,
        "library.storage_budget": None,
        "audio.voice_level": 0,
        "audio.voice_preset": 0,
        "audio.output_offset_ms": 0,
        "audio.mic_left": 1,
        "audio.mic_right": 1,
        "audio.mic_sensitivity": 0,
    }
    assert store.reasons == {
        "version": "UNSUPPORTED_VERSION",
        "calibration": "MISSING",
        "difficulty": "INVALID_VALUE",
    }
    assert store.save({}) == "SOURCE_PRESERVED"
    assert path.read_text() == original


@pytest.mark.parametrize(
    "changes",
    [
        {"device": ""},
        {"language": "fr"},
        {"difficulty": True},
        {"calibration": {"device": "mic", "offset_ms": True}},
        {"calibration": {"device": "mic", "offset_ms": 1001}},
        {"other": 1},
    ],
)
def test_invalid_changes_never_write(tmp_path, changes):
    path = tmp_path / "settings.json"
    store = settings.SettingsStore(path)
    assert store.save({}) == "OK"
    before = path.read_bytes()
    assert store.save(changes) == "INVALID_VALUE"
    assert path.read_bytes() == before


def test_interrupted_atomic_write_keeps_previous_file(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    store = settings.SettingsStore(path)
    assert store.save({"language": "en"}) == "OK"
    before = path.read_bytes()

    def fail(*args):
        raise OSError("simulated interruption")

    monkeypatch.setattr("usn.libcollect.os.replace", fail)
    assert store.save({"language": "de"}) == "WRITE_FAILED"
    assert path.read_bytes() == before
    assert settings.SettingsStore(path).values["language"] == "en"


def test_self_check(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    settings.main()
    assert "ok" in capsys.readouterr().out
