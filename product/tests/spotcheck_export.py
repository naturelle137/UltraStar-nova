# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Spot-check play of exported classic .txt songs with their accompaniment stem in the product,
through the control interface (WP-M2-23, ML-C15 L1). The name keeps pytest from collecting it; its
headless test on a synthetic export is test_spotcheck_export.py.

  uv run --project tools --locked python -I product/tests/spotcheck_export.py EXPORT_ROOT \
      --run-id ID [--window | --gamescope] [--seconds 30] [--only NAME]

EXPORT_ROOT holds one folder per song (`song.txt` + the stem it names, as usn.strandrun writes it).
Each song is chosen in the song list and played from the start until --seconds after its first
note (or its end) with the null audio driver; it fails with the smoke reason codes of
corpus_smoke.py, or `spotcheck-notes-missing` when a note due in the played time was not
presented. Product state and spotcheck.json (folder names, counts, reason codes) stay in
$USN_WORK_DIR/runs/ID.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from corpus_smoke import Dead, Product, smoke  # noqa: E402
from usn import codec  # noqa: E402
from usn.corpus import _probe_duration  # noqa: E402
from usn.paths import REPO_ROOT, resolve  # noqa: E402

SECONDS = 30.0
PRESENT_SLACK_MS = 250.0  # notes starting this close to the last sampled clock are not demanded
WINDOWS = {
    "headless": None,
    "window": ([], []),  # the session's display
    # a window rendered off screen, for a host whose session has no output
    "gamescope": (
        ["gamescope", "--backend", "headless", "-W", "1280", "-H", "720", "-r", "60", "--"],
        ["--display-driver", "x11"],
    ),
}


def record(folder: Path) -> tuple[dict, list[float]]:
    """The smoke record of one export and the start times of the notes the product has to show."""
    res = codec.parse((folder / "song.txt").read_bytes())
    if res.model is None or res.status == "fatal":
        raise SystemExit(f"{folder.name}: export does not parse")
    notes = [n for ln in res.model["voices"][0]["lines"] for n in ln["notes"]]
    end = max(n["start_s"] + n["duration_s"] for n in notes)
    stem = folder / res.model["media"]["audio"]
    rec = {"id": folder.name, "txt": f"{folder.name}/song.txt", "notes_end_s": end}
    rec["audio_duration_s"] = _probe_duration(stem)  # the stem's own length, independent of the product
    return rec, [n["start_s"] for n in notes]


def spotcheck(p: Product, root: Path, names: list[str], seconds: float) -> list[dict]:
    p.open_songs(root)
    order = [r["path"] for r in p.rows()]
    p.focus(0)
    out = []
    for name in names:
        rec, starts = record(root / name)
        if name not in order:
            out.append({"id": name, "failures": ["smoke-not-listed"]})
            continue
        r = smoke(p, order.index(name), name, rec, root, seconds)
        if "clock_ms" in r:
            r["notes_due"] = sum(s * 1000 <= r["clock_ms"] - PRESENT_SLACK_MS for s in starts)
            if r["notes_presented"] < r["notes_due"] or not r["notes_due"]:
                r["failures"].append("spotcheck-notes-missing")
        out.append(r)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("export_root", type=Path)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--seconds", type=float, default=SECONDS, help="played after the first note")
    ap.add_argument("--only", action="append", help="song folder; default all")
    mode = ap.add_mutually_exclusive_group()
    for name in ("window", "gamescope"):
        mode.add_argument(f"--{name}", dest="mode", action="store_const", const=name)
    a = ap.parse_args()
    root = a.export_root.resolve()
    names = a.only or sorted(d.name for d in root.iterdir() if (d / "song.txt").is_file())
    if not names:
        raise SystemExit("no exports")
    run = resolve("USN_WORK_DIR") / "runs" / a.run_id
    run.mkdir(parents=True, exist_ok=False)
    mode_name = a.mode or "headless"
    p = Product(run / "product", WINDOWS[mode_name])
    try:
        songs = spotcheck(p, root, names, a.seconds)
    except (Dead, RuntimeError, OSError) as e:
        songs = [{"id": n, "failures": ["smoke-crash" if isinstance(e, Dead) else "smoke-harness"]} for n in names]
        (run / "harness.log").write_text(f"{e}\n")
    finally:
        exit_code = p.close()
    commit = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    out = {
        "schema": "usn.spotcheck-export/0", "run_id": a.run_id, "product_commit": commit,
        "display": mode_name, "audio_driver": "null", "seconds_after_first_note": a.seconds,
        "product_exit": exit_code, "songs": songs,
        "passed": sum(not s["failures"] for s in songs), "total": len(songs),
    }  # fmt: skip
    (run / "spotcheck.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return 0 if out["passed"] == out["total"] and exit_code == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
