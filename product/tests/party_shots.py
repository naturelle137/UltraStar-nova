# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshots of the Party flow (#830): setup, the announced Duell, the table after round 1, the
podium and a round waiting for the library, per locale and window size. Synthetic songs, microphones and player names, no corpus.
Channel 1 sings the song perfectly, channel 2 detuned.

Usage: uv run --project tools python product/tests/party_shots.py OUTDIR [--locale de --locale en]
       [--res 1280x800 --res 1920x1080]   (needs gamescope and a built product, see product/build.sh)
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from usn import fixtures  # noqa: E402

from test_gameflow import make_library  # noqa: E402
from test_headless import PROJECT, godot  # noqa: E402

PROBE = HERE / "party_probe.gd"


def shoot(out: Path, tmp: Path, lib: Path, wav: Path, wav2: Path, locale: str, res: str) -> dict:
    w, h = res.split("x")
    cfg = tmp / f"cfg-{locale}-{res}"
    cfg.mkdir(parents=True, exist_ok=True)
    colours = ["turquoise", "red", "yellow", "violet"]
    avatars = ["comet", "rocket", "cat", "robot"]
    players = [{"name": n, "colour": colours[i], "avatar": avatars[i]} for i, n in enumerate(["ANNA", "BEN", "CARLA", "DAVID"])]
    (cfg / "players.json").write_text(json.dumps({"version": 1, "mode": "players", "players": players}))
    data = cfg.with_suffix(".data")
    data.mkdir(parents=True, exist_ok=True)
    cmd = ["gamescope", "--backend", "headless", "-W", w, "-H", h, "-w", w, "-h", h, "--",
           godot(), "--path", str(PROJECT), "--resolution", res, "--script", str(PROBE), "--",
           "--usn-audio=null", "--usn-skip-start", "--usn-scan-delay-ms=4000", f"--usn-config-dir={cfg}", f"--usn-event-log={cfg}.events.jsonl", f"--usn-lib={lib}",
           f"--usn-mic={wav}", f"--usn-mic2={wav2}", f"--usn-locale={locale}", f"--usn-res={res}", f"--usn-shots={out}"]  # fmt: skip
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900, check=False, env={**os.environ, "XDG_DATA_HOME": str(data)})
    line = next((x for x in r.stdout.splitlines() if x.startswith("PARTY ")), None)
    assert line and "SCRIPT ERROR" not in r.stderr, r.stdout[-800:] + r.stderr[-800:]
    out = json.loads(line[6:])
    assert out["loading"]["loading_songs"] and out["cold_screen"] == "play", out["loading"]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--locale", action="append")
    ap.add_argument("--res", action="append")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        lib, wav = make_library(tmp)
        model = fixtures.load_model(tmp / "mic-song.txt")
        wav2 = fixtures.write_synth(tmp, "mic", model, "detune", 40, timbre="pure", vibrato_cents=0.0)["wav"]
        for locale in a.locale or ["de", "en"]:
            for res in a.res or ["1280x800", "1920x1080"]:
                shots = a.out / f"{locale}-{res}"
                shots.mkdir(exist_ok=True)
                shoot(shots, tmp, lib, wav, Path(wav2), locale, res)
    print(len(list(a.out.rglob("*.png"))), "screenshots in", a.out)


if __name__ == "__main__":
    main()
