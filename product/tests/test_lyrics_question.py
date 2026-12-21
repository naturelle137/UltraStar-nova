# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Online lyrics are asked once (#823, PFS-53): the folder choice and the Settings row ask
"Look up lyrics online (lrclib.net, no account)?"; the answer is saved in settings.json; without an
answer the lookup is never on; Settings changes it afterwards. Real main scene, controller actions."""

import json
import subprocess

from test_headless import PROJECT, built, godot  # noqa: F401  (built = fixture)

PROBE = PROJECT.parent / "tests" / "lyrics_question_probe.gd"


def probe(tmp_path, *extra, window=False):
    folder = tmp_path / "songs"
    folder.mkdir(exist_ok=True)
    args = [godot(), "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-audio=null", "--usn-skip-start",
            f"--usn-event-log={tmp_path / 'events.jsonl'}", f"--usn-config-dir={tmp_path / 'cfg'}",
            f"--usn-data-dir={tmp_path / 'data'}", f"--usn-lib={folder}", *extra]
    if not window:
        args.insert(1, "--headless")
    r = subprocess.run(args, capture_output=True, text=True, timeout=180)
    line = next((x for x in r.stdout.splitlines() if x.startswith("LYRICS ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    return json.loads(line[7:])


def test_the_folder_choice_asks_once_and_the_answer_is_saved(tmp_path):
    out = probe(tmp_path)
    q = "Look up lyrics online (lrclib.net, no account)?"
    # nothing asked yet: the row says so, the lookup is off
    assert (out["before"]["visible"], out["before"]["asked"], out["before"]["on"]) == (False, False, False)
    assert out["before"]["row_value"] == "not asked yet"
    # the folder choice asks, in both languages; the settings column gives way to the question
    a = out["after_folder"]
    assert a["visible"] and a["title"] == q and not a["column_visible"] and not a["on"]
    assert a["rows"] == ["Yes, look them up online", "No, stay offline", "Decide later"]
    assert out["after_folder_de"]["title"] == "Liedtexte online suchen (lrclib.net, ohne Konto)?"
    assert a["bottom"] <= a["window"]
    # later: no answer, never silently on
    assert (out["later"]["visible"], out["later"]["asked"], out["later"]["on"]) == (False, False, False)
    # the row asks instead of switching; cancel is "later" too
    assert out["row_asks"]["visible"] and not out["row_asks"]["asked"]
    assert (out["cancelled"]["visible"], out["cancelled"]["asked"]) == (False, False)
    # yes: saved and on, the row shows it
    assert (out["yes"]["asked"], out["yes"]["on"], out["yes"]["row_value"]) == (True, True, "on")
    assert out["yes"]["saved"] is True
    # answered: the folder choice does not ask again, the row switches
    assert not out["answered_folder"]["visible"]
    assert (out["switched"]["visible"], out["switched"]["on"], out["switched"]["row_value"]) == (False, False, "off")
    assert out["switched"]["saved"] is False
