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


TOPICS = [("general", ["locale", "difficulty", "song-wishes"]), ("songs", ["folder", "write-files", "online-lyrics", "online-genre", "usdb-account", "storage-budget", "free-space", "stems"]),
          ("audio", ["microphone", "microphone-2", "mic-sing", "output", "calibration", "mic-sensitivity", "output-offset"]), ("playback", ["song-vocals", "voice-level", "voice-preset", "preview-volume"]), ("display", ["render-scale", "glow", "video"])]


def to_item(item):
    """Commands from the first Settings topic to the row `item`: down to its topic, open the column, down to the row."""
    for at, (_, rows) in enumerate(TOPICS):
        if item in rows:
            return [{"cmd": "navigate", "dir": "down"}] * at + [{"cmd": "select"}] + [{"cmd": "navigate", "dir": "down"}] * rows.index(item)
    raise KeyError(item)


def in_settings(*cmds):
    return [{"cmd": "navigate", "dir": "down"}, {"cmd": "select"}, *cmds]


def settings(tmp_path):
    return json.loads((tmp_path / "cfg" / "settings.json").read_text())


def test_items_sit_in_the_settings_list_and_cycle_by_ui_input(tmp_path):
    nav = lambda d: {"cmd": "navigate", "dir": d}  # noqa: E731
    # difficulty twice, back to the topics (B), topic Songs, its second row (write files)
    ui = in_settings(*to_item("difficulty"), {"cmd": "select"}, {"cmd": "select"},
                     {"cmd": "abort"}, nav("down"), {"cmd": "select"}, nav("down"), {"cmd": "select"})
    _, st, _ = run(tmp_path, *ui)
    assert (st["difficulty"], st["write_song_files"]) == ("easy", False)
    assert settings(tmp_path)["difficulty"] == "easy" and settings(tmp_path)[KEY] is False
    _, st, _ = run(tmp_path)  # a restart shows the saved values
    assert (st["difficulty"], st["write_song_files"]) == ("easy", False)


def test_topics_and_the_column_follow_the_controller_in_the_state(tmp_path):
    nav = lambda d: {"cmd": "navigate", "dir": d}  # noqa: E731
    replies, st, _ = run(tmp_path, *in_settings(nav("down"), nav("down")))
    assert all(r["ok"] for r in replies)
    assert st["screen"] == "settings" and st["focus"] == "audio"
    assert (st["settings"]["topic"], st["settings"]["column"]) == (2, False)
    assert [t["id"] for t in st["settings"]["topics"]] == [t for t, _ in TOPICS]
    # right opens the column; right changes the row value, left steps back, left on the delay row leaves
    replies, st, _ = run(tmp_path, *in_settings(*to_item("preview-volume"), nav("right"), nav("left"), nav("left")))
    assert st["preview_volume"] == 20 and st["focus"] == "preview-volume"
    assert st["settings"]["column"] is True
    replies, st, _ = run(tmp_path, *in_settings(*to_item("calibration"), nav("left")))
    assert (st["focus"], st["settings"]["column"], st["settings"]["topic"]) == ("audio", False, 2)
    # B leaves the column first and the screen second
    replies, st, _ = run(tmp_path, *in_settings(*to_item("glow"), {"cmd": "abort"}))
    assert st["screen"] == "settings" and st["settings"]["column"] is False
    replies, st, _ = run(tmp_path, *in_settings(*to_item("glow"), {"cmd": "abort"}, {"cmd": "abort"}))
    assert st["screen"] == "menu"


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


@pytest.mark.parametrize("row,key,state,top,step", [("voice-level", "audio.voice_level", "voice_level", 10, 1),
                                                   ("voice-preset", "audio.voice_preset", "voice_preset", 7, 1),
                                                   ("output-offset", "audio.output_offset_ms", "output_offset_ms", 500, 10)])
def test_player_voice_and_output_offset_rows_step_wrap_persist_and_reject_out_of_range(tmp_path, row, key, state, top, step):
    """#767: default 0, one step per select, past the top back to 0, written at once and shown after a restart."""
    replies, st, _ = run(tmp_path, *in_settings(*to_item(row), {"cmd": "select"}, {"cmd": "select"}))
    assert all(r["ok"] for r in replies)
    assert st[state] == 2 * step and settings(tmp_path)[key] == 2 * step
    _, st, _ = run(tmp_path)
    assert st[state] == 2 * step
    run(tmp_path, {"cmd": "setting", "key": row, "value": str(top)})
    assert settings(tmp_path)[key] == top
    replies, st, _ = run(tmp_path, *in_settings(*to_item(row), {"cmd": "select"}))
    assert st[state] == 0 and settings(tmp_path)[key] == 0  # wraps past the top
    replies, st, _ = run(tmp_path, {"cmd": "setting", "key": row, "value": str(top + 1)})
    assert [r["error"] for r in replies] == ["unsupported-value"] and st[state] == 0
    (tmp_path / "cfg" / "settings.json").write_text(json.dumps({**settings(tmp_path), key: -1}))
    _, st, _ = run(tmp_path)
    assert st[state] == 0  # a damaged value shows the default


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
        assert p["topics"] == ["general", "songs", "audio", "playback", "display", "back"], p
        assert [r["id"] for r in p["all_rows"]] == [i for _, rows in TOPICS for i in rows], p  # every setting, none twice
        for r in p["all_rows"]:
            assert r["fits"] and r["min_font"] >= 22, (r, p["locale"])  # minimum font size, longest values
        assert p["left"] >= 0 and p["right"] <= p["view"], p  # no size override: the width the container gives
        assert p["bottom"] <= p["hints_top"], p  # the topics end above the button hints
        assert p["panel_inside"] and p["rows_inside"], p  # rows sit inside the glass panel, never overlap
        assert p["column_hints"] != p["topic_hints"] and p["column_hints"] and p["topic_hints"], p
    assert not any(p["narrow_fits"] for p in probe), "the fit check must fail at a broken width"
    texts = {p["locale"]: " ".join(r["text"] for r in p["all_rows"]) for p in probe}
    assert "Gesang im Song" in texts["de"] and "Song vocals" in texts["en"]
    assert "Song-Vorschau" in texts["de"] and "Song preview" in texts["en"]
    assert "Schwierigkeit" in texts["de"] and "Songordner schreiben" in texts["de"]
    assert "Difficulty" in texts["en"] and "song folder" in texts["en"]
    assert "Öffnet die Kalibrierung" in texts["de"] and "Opens the calibration" in texts["en"]


def test_a_click_on_a_previewed_row_with_the_focus_on_back_opens_the_topic(probe):
    for p in probe:
        assert p["click_back"]["screen"] == "settings" and p["click_back"]["column"] is True, p["click_back"]
