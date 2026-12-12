# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Settings items difficulty, song-folder writes (WP-M2-46), song vocals (WP-M2-47, PFS-47) and song
preview volume (#613): saved in settings.json, shown
again after a restart, hand edits stay valid, and the screen fits at the settings width. Every run
gets its own config directory under tmp_path.
"""

import json
import subprocess

import pytest

from test_headless import PROJECT, built, godot, send  # noqa: F401  (built = fixture)
from test_prefs import run

PROBE = PROJECT.parent / "tests" / "settings_probe.gd"
KEY = "library.write_song_files"
VOCALS = "audio.song_vocals"
PREVIEW = "audio.preview_volume"


def to_item(item):
    """Commands from the first Settings entry to `item`."""
    items = ["locale", "folder", "write-files", "online-lyrics", "difficulty", "microphone", "output", "song-vocals", "preview-volume", "render-scale", "glow", "calibration", "back"]
    return [{"cmd": "navigate", "dir": "down"}] * (items.index(item))


def in_settings(*cmds):
    return [{"cmd": "navigate", "dir": "down"}, {"cmd": "select"}, *cmds]


def settings(tmp_path):
    return json.loads((tmp_path / "cfg" / "settings.json").read_text())


def test_items_sit_in_the_settings_list_and_cycle_by_ui_input(tmp_path):
    ui = in_settings(*to_item("difficulty"), {"cmd": "select"}, {"cmd": "select"},
                     {"cmd": "navigate", "dir": "up"}, {"cmd": "navigate", "dir": "up"}, {"cmd": "select"})
    _, st, _ = run(tmp_path, *ui)
    assert (st["difficulty"], st["write_song_files"]) == ("easy", False)
    assert settings(tmp_path)["difficulty"] == "easy" and settings(tmp_path)[KEY] is False
    _, st, _ = run(tmp_path)  # a restart shows the saved values
    assert (st["difficulty"], st["write_song_files"]) == ("easy", False)


def test_control_commands_write_each_key_and_a_restart_shows_it(tmp_path):
    replies, st, _ = run(tmp_path, {"cmd": "setting", "key": "difficulty", "value": "hard"},
                         {"cmd": "setting", "key": "write-song-files", "value": "off"})
    assert all(r["ok"] for r in replies)
    assert (st["difficulty"], st["write_song_files"]) == ("hard", False)
    saved = settings(tmp_path)
    assert (saved["difficulty"], saved[KEY]) == ("hard", False)
    _, st, _ = run(tmp_path)
    assert (st["difficulty"], st["write_song_files"]) == ("hard", False)
    run(tmp_path, {"cmd": "setting", "key": "write-song-files", "value": "on"})
    assert settings(tmp_path)[KEY] is True and settings(tmp_path)["difficulty"] == "hard"


def test_defaults_and_rejected_values_write_nothing(tmp_path):
    replies, st, _ = run(tmp_path, {"cmd": "setting", "key": "difficulty", "value": "expert"},
                         {"cmd": "setting", "key": "write-song-files", "value": "maybe"})
    assert [r["error"] for r in replies] == ["unsupported-difficulty", "unsupported-value"]
    assert (st["difficulty"], st["write_song_files"]) == ("normal", True)
    assert not (tmp_path / "cfg").exists()


def test_hand_edits_survive_unknown_keys_stay(tmp_path):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "settings.json").write_text(json.dumps({
        "version": 1, "device": None, "calibration": None, "language": "en", "difficulty": "hard", KEY: False, "extra": [1, 2]}))
    _, st, ready = run(tmp_path)
    assert (st["difficulty"], st["write_song_files"], st["locale"]) == ("hard", False, "en")
    assert not any(r.startswith("prefs.") for r in ready)
    run(tmp_path, {"cmd": "setting", "key": "difficulty", "value": "easy"})
    saved = settings(tmp_path)
    assert (saved["difficulty"], saved[KEY], saved["extra"]) == ("easy", False, [1, 2])


def test_online_lyrics_is_off_by_default_toggled_by_ui_written_and_shown_after_a_restart(tmp_path):
    _, st, _ = run(tmp_path)
    assert st["online_lyrics"] is False
    replies, st, _ = run(tmp_path, *in_settings(*to_item("online-lyrics"), {"cmd": "select"}))
    assert all(r["ok"] for r in replies) and st["online_lyrics"] is True
    assert settings(tmp_path)["library.online_lyrics"] is True
    _, st, _ = run(tmp_path)
    assert st["online_lyrics"] is True
    replies, st, _ = run(tmp_path, {"cmd": "setting", "key": "online-lyrics", "value": "maybe"})
    assert [r["error"] for r in replies] == ["unsupported-value"] and st["online_lyrics"] is True
    run(tmp_path, {"cmd": "setting", "key": "online-lyrics", "value": "off"})
    assert settings(tmp_path)["library.online_lyrics"] is False


def test_song_vocals_is_stepped_by_ui_input_written_and_shown_after_a_restart(tmp_path):
    replies, st, _ = run(tmp_path, *in_settings(*to_item("song-vocals"), {"cmd": "select"}, {"cmd": "select"}, {"cmd": "select"}))
    assert all(r["ok"] for r in replies)
    assert st["song_vocals"] == 20  # default 100, then 0, 10, 20
    assert settings(tmp_path)[VOCALS] == 20
    _, st, _ = run(tmp_path)
    assert st["song_vocals"] == 20
    run(tmp_path, {"cmd": "setting", "key": "song-vocals", "value": "65"})
    assert settings(tmp_path)[VOCALS] == 65
    replies, st, _ = run(tmp_path, {"cmd": "setting", "key": "song-vocals", "value": "101"})
    assert [r["error"] for r in replies] == ["unsupported-value"] and st["song_vocals"] == 65


def test_preview_volume_is_stepped_by_ui_input_written_and_shown_after_a_restart(tmp_path):
    replies, st, _ = run(tmp_path, *in_settings(*to_item("preview-volume"), {"cmd": "select"}, {"cmd": "select"}))
    assert all(r["ok"] for r in replies)
    assert st["preview_volume"] == 50  # default 30, then the upstream steps 40, 50
    assert settings(tmp_path)[PREVIEW] == 50
    _, st, _ = run(tmp_path)
    assert st["preview_volume"] == 50
    run(tmp_path, {"cmd": "setting", "key": "preview-volume", "value": "0"})
    assert settings(tmp_path)[PREVIEW] == 0
    replies, st, _ = run(tmp_path, {"cmd": "setting", "key": "preview-volume", "value": "101"})
    assert [r["error"] for r in replies] == ["unsupported-value"] and st["preview_volume"] == 0


@pytest.mark.parametrize("bad", [101, -10, 50.5, "50", None])
def test_invalid_song_vocals_hand_edit_shows_the_default_and_keeps_the_file(tmp_path, bad):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    text = json.dumps({"version": 1, "device": None, "calibration": None, "language": "de", "difficulty": "hard", VOCALS: bad})
    (cfg / "settings.json").write_text(text)
    _, st, ready = run(tmp_path)
    assert (st["song_vocals"], st["difficulty"]) == (100, "hard")
    assert "prefs.settings-damaged" in ready
    run(tmp_path, {"cmd": "setting", "key": "song-vocals", "value": "30"})
    assert (cfg / "settings.json").read_text() == text


@pytest.mark.parametrize("key,bad", [("difficulty", "expert"), (KEY, "no"), ("difficulty", 3)])
def test_invalid_hand_edit_shows_the_default_and_keeps_the_file(tmp_path, key, bad):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    rec = {"version": 1, "device": None, "calibration": None, "language": "de", "difficulty": "hard", KEY: False}
    rec[key] = bad
    text = json.dumps(rec)
    (cfg / "settings.json").write_text(text)
    _, st, ready = run(tmp_path)
    assert (st["difficulty"], st["write_song_files"]) == (("normal", False) if key == "difficulty" else ("hard", True))
    assert "prefs.settings-damaged" in ready
    # a change in the running game applies for this run only; the file stays as the player wrote it
    run(tmp_path, {"cmd": "setting", "key": "difficulty", "value": "easy"})
    assert (cfg / "settings.json").read_text() == text


@pytest.fixture(scope="module")
def probe(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("settings")
    long_name = "A Synthetic Karaoke Microphone With A Very Long Descriptive Device Name"
    (tmp / "devices.json").write_text(json.dumps({
        "inputs": [{"id": "m", "name": long_name, "default": True}], "outputs": [{"id": "o", "name": long_name + " Output", "default": True}]}))
    r = subprocess.run(
        [godot(), "--headless", "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-audio=null", "--usn-skip-start",
         f"--usn-config-dir={tmp / 'cfg'}", f"--usn-devices={tmp / 'devices.json'}"],
        capture_output=True, text=True, timeout=120)
    line = next((x for x in r.stdout.splitlines() if x.startswith("SETTINGS_PROBE ")), None)
    assert line, r.stdout + r.stderr
    return json.loads(line[len("SETTINGS_PROBE "):])


def test_settings_fit_the_real_containers_at_both_window_sizes_and_locales(probe):
    assert {(p["locale"], p["res"]) for p in probe} == {(l, r) for l in ("de", "en") for r in ("1280x800", "1920x1080")}
    for p in probe:
        assert "difficulty" in p["ids"] and "write-files" in p["ids"] and len(p["entries"]) == 13, p
        assert "song-vocals" in p["ids"] and "preview-volume" in p["ids"], p
        assert p["fits"] and p["min_font"] >= 20, p  # minimum font size, longest values
        assert p["width"] >= 1240 and p["left"] >= 0 and p["left"] + p["width"] <= p["view"], p  # no size override
        assert p["bottom"] <= p["hints_top"], p  # the list ends above the button hints
    assert not any(p["narrow_fits"] for p in probe), "the fit check must fail at a broken width"
    texts = {p["locale"]: " ".join(p["entries"]) for p in probe}
    assert "Gesang im Song: 100 %" in texts["de"] and "Song vocals: 100 %" in texts["en"]
    assert "Song-Vorschau: 30 %" in texts["de"] and "Song preview: 30 %" in texts["en"]
    assert "Schwierigkeit" in texts["de"] and "Songordner schreiben" in texts["de"]
    assert "Difficulty" in texts["en"] and "song folder" in texts["en"]
