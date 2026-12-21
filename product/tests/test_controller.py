# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Input mapping of a controller (KPI-08, ML-C17): any controller works, the song folder is chosen
without a desktop dialog, and a lost controller pauses the song.

Headless runs of the real app with generated songs; no uinput, no Gamescope (those are the local
job kpi08.py).
"""

import json
import os
import shutil
import subprocess

from test_gameflow import make_library
from test_headless import PROJECT, built, godot  # noqa: F401  (built = fixture)

PROBE = PROJECT.parent / "tests" / "controller_probe.gd"


def test_a_second_controller_chooses_the_folder_sings_and_survives_a_disconnect(tmp_path):
    library, wav = make_library(tmp_path / "fixtures")
    home = tmp_path / "home"
    music = shutil.copytree(library, home / "Music" / "Karaoke")
    r = subprocess.run(
        [godot(), "--headless", "--path", str(PROJECT), "--script", str(PROBE), "--",
         "--usn-audio=null", "--usn-skip-start", f"--usn-event-log={tmp_path / 'events.jsonl'}",
         f"--usn-config-dir={tmp_path / 'cfg'}", f"--usn-mic={wav}"],
        capture_output=True, text=True, timeout=180, env={**os.environ, "HOME": str(home), "USN_GODOT": godot()},
    )
    line = next((x for x in r.stdout.splitlines() if x.startswith("CONTROLLER ")), None)
    assert line, r.stdout + r.stderr
    assert "SCRIPT ERROR" not in r.stderr, r.stderr
    out = json.loads(line[11:])
    assert out["opened"] == [True, "~", False]
    assert out["cancelled"] == [False, "settings", ""]
    assert (out["inside"], out["up"]) == ("~/Music/Karaoke", ["~/Music", 2])
    assert out["chosen"] == [False, str(music)]
    assert (out["asked"], out["asked_closed"]) == (True, True)
    assert out["keyboard"] and out["start_pauses"] and out["disconnect_pauses"] and out["resumed"], out
