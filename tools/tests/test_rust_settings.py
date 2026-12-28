# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core settings store (product/core/crates/settings) against usn.settings.SettingsStore
(DR-SUB09, DR-IF10): values, reason codes, save codes and file bytes equal the reference."""

import json
import shutil
import subprocess

import pytest

from usn import settings
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "settings"
MIC = {"device": "mic", "offset_ms": 23}
GOOD = {"version": 1, "device": "mic", "calibration": MIC, "language": "en", "difficulty": "hard"}


@pytest.fixture(scope="module")
def rust_settings(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-settings-target")
    manifest = str(CRATE / "Cargo.toml")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", manifest, "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return str(target / "debug" / "usn-settings")


def rust(binary, request):
    p = subprocess.run([binary], input=json.dumps(request), capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def j(**kw):
    return json.dumps({**GOOD, **kw}).encode()


FILES = {
    "missing": None,
    "empty": b"",
    "brace": b"{",
    "bad_utf8": b"\xff",
    "array": b"[]",
    "nan": b'{"version": NaN}',
    "bom": b"\xef\xbb\xbf" + j(),
    "good": j(),
    "good_ws": b" \n" + j() + b"\n",
    "missing_fields": b'{"version": 1}',
    "missing_version": json.dumps({k: v for k, v in GOOD.items() if k != "version"}).encode(),
    "newer": j(version=2),
    "version_float": b'{"version": 1.0, "device": null, "calibration": null, '
    b'"language": "de", "difficulty": "normal"}',
    "version_bool": j(version=True),
    "invalid_language": j(language="fr"),
    "invalid_difficulty": j(difficulty=7),
    "invalid_device": j(device=""),
    "write_off": j(**{"library.write_song_files": False}),
    "write_invalid": j(**{"library.write_song_files": "yes"}),
    "wishes_on": j(**{"general.song_wishes": True}),
    "wishes_invalid": j(**{"general.song_wishes": "on"}),
    "online_on": j(**{"library.online_lyrics": True}),
    "online_null": j(**{"library.online_lyrics": None}),
    "online_off": j(**{"library.online_lyrics": False}),
    "online_invalid": j(**{"library.online_lyrics": 1}),
    "genre_on": j(**{"library.online_genre": True}),
    "genre_null": j(**{"library.online_genre": None}),
    "genre_invalid": j(**{"library.online_genre": "yes"}),
    "vocals_zero": j(**{"audio.song_vocals": 0}),
    "vocals_over": j(**{"audio.song_vocals": 101}),
    "vocals_negative": j(**{"audio.song_vocals": -1}),
    "vocals_float": j(**{"audio.song_vocals": 50.0}),
    "vocals_bool": j(**{"audio.song_vocals": True}),
    "budget_set": j(**{"library.storage_budget": 5_000_000_000}),
    "budget_zero": j(**{"library.storage_budget": 0}),
    "budget_negative": j(**{"library.storage_budget": -1}),
    "budget_float": j(**{"library.storage_budget": 1.5}),
    "budget_text": j(**{"library.storage_budget": "5GB"}),
    "budget_huge": j(**{"library.storage_budget": 2**53}),
    "preview_off": j(**{"audio.preview_volume": 0}),
    "preview_over": j(**{"audio.preview_volume": 101}),
    "preview_float": j(**{"audio.preview_volume": 30.0}),
    "voice_level_max": j(**{"audio.voice_level": 10}),
    "voice_level_over": j(**{"audio.voice_level": 11}),
    "voice_preset_max": j(**{"audio.voice_preset": 7}),
    "voice_preset_over": j(**{"audio.voice_preset": 8}),
    "output_offset_max": j(**{"audio.output_offset_ms": 500}),
    "output_offset_over": j(**{"audio.output_offset_ms": 501}),
    "output_offset_negative": j(**{"audio.output_offset_ms": -1}),
    "output_offset_float": j(**{"audio.output_offset_ms": 100.0}),
    "device_ctrl": j(device="a\u0001b", calibration=None),
    "device_257": j(device="x" * 257, calibration=None),
    "device_256": j(device="x" * 256, calibration=None),
    "device_unicode": j(device="mikroä\U0001f600", calibration=None),
    "offset_bool": j(calibration={"device": "mic", "offset_ms": True}),
    "offset_range": j(calibration={"device": "mic", "offset_ms": 1000.5}),
    "offset_edge": j(calibration={"device": "mic", "offset_ms": -1000}),
    "offset_inf": b'{"version":1,"device":"mic","calibration":{"device":"mic","offset_ms":1e999},'
    b'"language":"de","difficulty":"normal"}',
    "offset_big_int": b'{"version":1,"device":"mic","calibration":{"device":"mic","offset_ms":'
    + b"9" * 400
    + b'},"language":"de","difficulty":"normal"}',
    "offset_nan": b'{"version":1,"device":"mic","calibration":{"device":"mic","offset_ms":NaN},'
    b'"language":"de","difficulty":"normal"}',
    "calibration_extra": j(calibration={**MIC, "note": [1, 2.50, {"z": 1e20, "a": None}]}),
    "calibration_no_device": j(calibration={"offset_ms": 1}),
    "calibration_list": j(calibration=[]),
    "other_device": j(device="usb", calibration=MIC),
    "calibration_without_device": j(device=None, calibration=MIC),
    "unknown_keys": j(future={"b": 1, "a": [1e-7, 1e16, 12345678901234567890, "ä\u007f"]}),
    "duplicate_keys": b'{"version":1,"language":"de","language":"en","device":null,'
    b'"calibration":null,"difficulty":"normal"}',
    "deep_unknown": b'{"version":1,"device":null,"calibration":null,"language":"de",'
    b'"difficulty":"normal","x":' + b"[" * 200 + b"]" * 200 + b"}",
    "too_deep": b"[" * 5000 + b"]" * 5000,
}

CHANGES = {
    "none": {},
    "language": {"language": "en"},
    "all": {"device": "mic", "calibration": MIC, "language": "de", "difficulty": "easy"},
    "device_other": {"device": "other"},
    "calibration_other": {"calibration": {"device": "x", "offset_ms": 2.5}},
    "calibration_null": {"calibration": None},
    "float_offset": {"device": "mic", "calibration": {"device": "mic", "offset_ms": 0.1}},
    "empty_device": {"device": ""},
    "bad_language": {"language": "fr"},
    "write_off": {"library.write_song_files": False},
    "bad_write": {"library.write_song_files": 0},
    "wishes": {"general.song_wishes": True},
    "bad_wishes": {"general.song_wishes": 1},
    "online": {"library.online_lyrics": True},
    "genre": {"library.online_genre": False},
    "bad_online": {"library.online_lyrics": "yes"},
    "vocals": {"audio.song_vocals": 100},
    "bad_vocals": {"audio.song_vocals": 101},
    "bad_vocals_float": {"audio.song_vocals": 5.0},
    "budget": {"library.storage_budget": 1_000_000},
    "budget_off": {"library.storage_budget": None},
    "bad_budget": {"library.storage_budget": -5},
    "bad_budget_float": {"library.storage_budget": 2.0},
    "preview": {"audio.preview_volume": 100},
    "bad_preview": {"audio.preview_volume": -1},
    "voice_level": {"audio.voice_level": 10},
    "bad_voice_level": {"audio.voice_level": 11},
    "voice_preset": {"audio.voice_preset": 7},
    "bad_voice_preset": {"audio.voice_preset": 8},
    "output_offset": {"audio.output_offset_ms": 250},
    "bad_output_offset": {"audio.output_offset_ms": 501},
    "bad_difficulty": {"difficulty": True},
    "bad_offset_bool": {"calibration": {"device": "mic", "offset_ms": True}},
    "bad_offset_range": {"calibration": {"device": "mic", "offset_ms": 1001}},
    "unknown_key": {"other": 1},
    "not_object": [],
    "null": None,
}


def prepare(directory, blob):
    path = directory / "settings.json"
    if blob is not None:
        path.write_bytes(blob)
    return path


@pytest.mark.parametrize("name", FILES)
def test_load_equals_reference(rust_settings, tmp_path, name):
    path = prepare(tmp_path, FILES[name])
    ref = settings.SettingsStore(path)
    out = rust(rust_settings, {"op": "load", "path": str(path)})
    assert out == {"values": ref.values, "reasons": ref.reasons}
    assert path.exists() == (FILES[name] is not None)
    if FILES[name] is not None:
        assert path.read_bytes() == FILES[name]


@pytest.mark.parametrize("change", CHANGES)
@pytest.mark.parametrize("name", FILES)
def test_save_equals_reference(rust_settings, tmp_path, name, change):
    ref_dir, rs_dir = tmp_path / "ref", tmp_path / "rs"
    ref_dir.mkdir()
    rs_dir.mkdir()
    ref_path, rs_path = prepare(ref_dir, FILES[name]), prepare(rs_dir, FILES[name])
    ref = settings.SettingsStore(ref_path)
    code = ref.save(CHANGES[change])
    out = rust(rust_settings, {"op": "save", "path": str(rs_path), "changes": CHANGES[change]})
    assert out == {"code": code, "values": ref.values, "reasons": ref.reasons}
    assert rs_path.exists() == ref_path.exists()
    if ref_path.exists():
        assert rs_path.read_bytes() == ref_path.read_bytes()
    assert not (rs_dir / "settings.json.tmp").exists()
    if code != "OK" and FILES[name] is not None:
        assert rs_path.read_bytes() == FILES[name]  # byte-identical after a refused save


def test_save_creates_parent_and_roundtrips(rust_settings, tmp_path):
    path = tmp_path / "a" / "b" / "settings.json"
    out = rust(rust_settings, {"op": "save", "path": str(path), "changes": {"language": "en"}})
    assert out["code"] == "OK"
    assert settings.SettingsStore(path).values["language"] == "en"
    assert rust(rust_settings, {"op": "load", "path": str(path)})["values"]["language"] == "en"


def test_failed_write_keeps_old_file(rust_settings, tmp_path):
    path = prepare(tmp_path, j())
    (tmp_path / "settings.json.tmp").mkdir()  # the temporary file cannot be created
    ref = settings.SettingsStore(path)
    assert ref.save({"language": "de"}) == "WRITE_FAILED"
    out = rust(rust_settings, {"op": "save", "path": str(path), "changes": {"language": "de"}})
    assert out["code"] == "WRITE_FAILED"
    assert out["values"] == ref.values and out["reasons"] == ref.reasons
    assert path.read_bytes() == j()


def test_directory_as_file_is_unreadable(rust_settings, tmp_path):
    ref = settings.SettingsStore(tmp_path)
    out = rust(rust_settings, {"op": "save", "path": str(tmp_path), "changes": {}})
    assert ref.reasons == {"file": "UNREADABLE"}
    assert out == {"code": "SOURCE_PRESERVED", "values": ref.values, "reasons": ref.reasons}


@pytest.mark.parametrize(
    "request_text",
    ["", "{", "[]", '{"op": "load"}', '{"op": "x", "path": "p"}', '{"op": 1, "path": "p"}', "\xff"],
)
def test_malformed_requests_exit_2_without_panic(rust_settings, request_text):
    p = subprocess.run([rust_settings], input=request_text, capture_output=True, text=True)
    assert p.returncode == 2 and p.stdout == "" and "panicked" not in p.stderr
