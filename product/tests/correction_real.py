# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""One real DS-DEV song through the correction path (WP-M4-08): prepare with the installed worker,
export, check the export against the prepared song and the hand-made chart (range, octave jumps,
lines, text), change one note, re-import by scan, sing it and read the score. Host run on the owner
corpus copy, not part of check.sh. Everything stays under $USN_WORK_DIR/runs/ (never committed);
the printed JSON holds counts and verdicts only, no title, no lyrics.

  product/build.sh                 # once
  with-corpus uv run --project tools --locked python -I product/tests/correction_real.py \\
      --audio FILE --chart REFERENCE.txt [--keep]
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from test_headless import send, start  # noqa: E402
from test_prepare import wait_verdict  # noqa: E402
from test_songlist import open_songs, quit_clean, songs, wait_ready, wait_screen  # noqa: E402
from usn import codec  # noqa: E402


def facts(model):
    """Range, octave jumps, jumps over a fifth, syllables, lines and the notes of voice 1."""
    lines = model["voices"][0]["lines"]
    notes = [n for line in lines for n in line["notes"]]
    pitches = [n["pitch"] for n in notes if n["kind"] != "rap"]
    jumps = [abs(b - a) for a, b in zip(pitches, pitches[1:])]
    return {
        "range": max(pitches) - min(pitches),
        "octave_jumps": sum(j >= 12 for j in jumps),
        "fifth_jumps": sum(j > 7 for j in jumps),
        "syllables": len(notes),
        "lines": len(lines),
    }, notes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True)
    ap.add_argument("--chart", required=True, help="the hand-made chart of the song (evaluation only)")
    ap.add_argument("--timeout", type=int, default=3600)
    a = ap.parse_args()
    work = Path(os.environ["USN_WORK_DIR"]) / "runs" / f"correction-{int(time.time())}"
    root = work / "songs" / "song"
    root.mkdir(parents=True)
    audio = root / ("song" + Path(a.audio).suffix)
    shutil.copyfile(a.audio, audio)
    for k in ("USN_PREP_CMD",):
        os.environ.pop(k, None)
    out = {}
    mic = work / "mic.wav"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i", "sine=frequency=261.626:duration=2", str(mic)], check=True)
    (work / "cfg").mkdir()  # the game writes no song file itself: the export is the only write
    (work / "cfg" / "settings.json").write_text(json.dumps({"library.write_song_files": False}))
    p, _ = start(work, "--usn-audio=null", f"--usn-mic={mic}")
    assert send(p, cmd="folder", path=str(work / "songs"))["ok"]
    open_songs(p)
    wait_ready(p)
    t0 = time.time()
    assert send(p, cmd="select")["ok"]
    verdict = wait_verdict(p, timeout=a.timeout)[0]
    out["prepared"] = {"state": verdict["state"], "seconds": round(time.time() - t0, 1)}
    row = next(r for r in songs(p)["rows"] if r["audio_only"])
    assert row["exportable"], row
    reply = send(p, cmd="export")
    assert reply["ok"], (reply, songs(p)["export"])
    txt = root / "song.txt"
    text = txt.read_bytes()
    parsed = codec.parse(text)
    out["export"] = {"status": parsed.status, "reasons": [r.code for r in parsed.reasons], "files": sorted(f.suffix for f in root.iterdir())}
    chart = codec.parse(Path(a.chart).read_bytes())
    stored = next((work / "cfg" / "prepared").glob("*/song.txt"))
    out["prepared_notes"] = facts(codec.parse(stored.read_bytes()).model)[0]
    exported, notes = facts(parsed.model)
    out["exported"] = exported
    out["chart"] = facts(chart.model)[0]
    out["export_equals_prepared"] = exported == out["prepared_notes"]
    # change one note (the middle one, one tone up) in the text, as an external editor would
    target = notes[len(notes) // 2]
    lines = text.decode("utf-8").split("\n")
    changed = False
    seen = -1
    for i, line in enumerate(lines):
        if line[:1] in (":", "*", "F", "R", "G"):
            seen += 1
            if seen == len(notes) // 2:
                f = line.split(" ")
                f[3] = str(int(f[3]) + 1)
                lines[i] = " ".join(f)
                changed = True
                break
    assert changed
    txt.write_bytes("\n".join(lines).encode("utf-8"))
    assert send(p, cmd="rescan")["ok"]
    wait_ready(p)
    rows = songs(p)["rows"]
    out["list"] = [{"audio_only": r["audio_only"], "valid": r["valid"], "contour": r["contour"], "manual_intervention": r["manual_intervention"], "correction": r["correction"]} for r in rows]
    again, _ = facts(codec.parse(txt.read_bytes()).model)
    out["after_edit"] = again
    # sing it (a synthetic tone, so the points say nothing): the song plays to its end and is scored by its notes
    assert send(p, cmd="select")["ok"]
    wait_screen(p, "play")
    deadline = time.time() + 900
    while (st := send(p, cmd="state")["state"])["screen"] != "result":
        assert time.time() < deadline, "the song did not end"
        time.sleep(1)
    out["result"] = {"mode": st["score"]["mode"], "rule": st["score"]["rule"], "notes_scored": st["score"]["notes"]}
    assert send(p, cmd="abort")["ok"]
    wait_screen(p, "songs")
    quit_clean(p)
    out["changed_note"] = {"pitch_before": target["pitch"], "pitch_after_expected": target["pitch"] + 1}
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
