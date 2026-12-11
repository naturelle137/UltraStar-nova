# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-framecost: frame cost of the play screen over a full song in RC-SIM LC-1 (WP-M3-01).

One RC-SIM run per song and view setting (glow, render scale). The product runs on the host in a
nested headless gamescope at 1920x1080 / 60 Hz: the song is chosen on the song list (cover
backdrop as in play), a sine that follows the notes is injected into the microphone (AT-02: pitch
trace and live score are drawn), and `--usn-frame-log` records every drawn frame. A run that
already has a valid result is skipped, so a measurement resumes where it stopped.

  uv run --project tools --locked usn-framecost run --out DIR --song TXT ... [--glow full reduced]
      [--scale 100 77]
  uv run --project tools --locked usn-framecost report --out DIR

DIR must be below USN_WORK_DIR: it holds copies of the song folders while a run lasts. Results
hold ids and numbers, no path and no song text.
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from usn import audio, fixtures, productrun, rcsim
from usn.paths import PathError, fail_json, resolve

RATE = audio.RATE
SIZE = (1920, 1080)
HZ = 60
LATE_MS = 1.5 * 1000 / HZ  # a frame that missed at least one refresh
START_S = 2.0  # frames of the first seconds of play are also counted on their own
VIDEO = (".mp4", ".mkv", ".avi", ".webm", ".flv", ".mpg", ".mpeg", ".mov", ".wmv", ".divx")


def song_id(txt: Path) -> str:
    return hashlib.sha256(txt.read_bytes()).hexdigest()[:12]


def run_name(txt: Path, glow: str, scale: int) -> str:
    return f"{song_id(txt)}-{glow}-{scale}"


def note_tones(notes: list[dict], rate: int = RATE) -> np.ndarray:
    """A sine at every note's pitch for its duration: what a singer who hits every note sends."""
    end = max(n["start_s"] + n["duration_s"] for n in notes)
    out = np.zeros(round((end + 0.5) * rate))
    for n in notes:
        a = round(max(n["start_s"], 0.0) * rate)
        b = round((n["start_s"] + n["duration_s"]) * rate)
        if b > a:
            hz = 440.0 * 2 ** ((n["pitch"] - 69) / 12)
            out[a:b] = 0.4 * np.sin(2 * np.pi * hz * np.arange(b - a) / rate)
    return out


def quantiles(values: list[float]) -> dict:
    v = np.asarray(values, dtype=float)
    q = {f"p{p}": round(float(np.percentile(v, p)), 2) for p in (50, 95, 99)}
    return {**q, "max": round(float(v.max()), 2)}


def summarise(logs: list[dict]) -> dict:
    """Pooled frame figures of the frame logs of one setting."""
    interval = [x for g in logs for x in g["interval_ms"]]
    if not interval:
        raise ValueError("no frame was logged while the song played")
    start = late_start = 0
    for g in logs:
        t = 0.0
        for x in g["interval_ms"]:
            t += x
            if t > START_S * 1000:
                break
            start += 1
            late_start += x > LATE_MS
    late = sum(x > LATE_MS for x in interval)
    return {
        "frames": len(interval),
        "seconds": round(sum(interval) / 1000, 1),
        "interval_ms": quantiles(interval),
        "gpu_ms": quantiles([x for g in logs for x in g["gpu_ms"]]),
        "cpu_render_ms": quantiles([x for g in logs for x in g["cpu_ms"]]),
        "tick_ms": quantiles([x for g in logs for x in g["tick_ms"]]),
        "late": late,
        "late_share": round(late / len(interval), 5),
        "late_in_start": late_start,
        "late_after_start": late - late_start,
        "frames_after_start": len(interval) - start,
    }


def one(txt: Path, glow: str, scale: int, out: Path) -> dict:
    """One song pass, called inside the RC-SIM scope."""
    gpus = rcsim.vulkan_gpus(
        subprocess.run(["vulkaninfo", "--summary"], capture_output=True, text=True).stdout
    )
    run_dir = out / "product"
    shutil.rmtree(run_dir, ignore_errors=True)
    library = out / "library"
    shutil.rmtree(library, ignore_errors=True)
    notes = [n for ln in fixtures.load_model(txt)["voices"][0]["lines"] for n in ln["notes"]]
    tones = note_tones(notes)
    tone_wav = out / "tones.wav"
    productrun.write_wav(tone_wav, tones)
    log = out / "frames.json"
    log.unlink(missing_ok=True)
    player = None
    try:
        shutil.copytree(txt.parent, library / "song", ignore=_other_files(txt))
        with productrun.NullSink("out") as sink, productrun.NullSink("mic") as mic:
            flags = [
                f"--usn-mic=device:{mic.name}",
                f"--usn-glow={glow}",
                f"--usn-render-scale={scale}",
                f"--usn-frame-log={log}",
            ]
            with productrun.Product(run_dir, "gamescope", sink.name, flags, SIZE) as p:
                p.do(cmd="folder", path=str(library))
                for _ in range(2):  # menu: play, settings, songs
                    p.do(cmd="navigate", dir="down")
                p.do(cmd="select")  # songs -> player setup
                p.wait(lambda s: s["screen"] == "players", 30)
                p.do(cmd="select")  # the default player -> song list
                p.wait(lambda s: s["screen"] == "songs", 30)
                p.wait(lambda s: any(r.get("focus") for r in s["songs"].get("rows", [])), 60)
                p.do(cmd="select")
                p.wait(lambda s: s["screen"] in ("play", "voice"), 60)
                if p.state()["screen"] == "voice":
                    p.do(cmd="select")
                st = p.wait(lambda s: s["playing"], 60)  # choosing a song starts it
                if st["audio_backend"] != "cpal" or st["mic"] is None:
                    raise productrun.RunError("no device output and device microphone")
                player = audio.inject(tone_wav, mic.name)
                # no state requests for most of the song: each one costs the product work
                time.sleep(max(len(tones) / RATE - 3.0, 0.0))
                p.wait(lambda s: not s["playing"], 600)
    finally:
        if player is not None and player.poll() is None:
            player.kill()
            player.wait()
        shutil.rmtree(library, ignore_errors=True)
        tone_wav.unlink(missing_ok=True)
    # a shader or script that fails to load draws something else than the product's look
    if "ERROR:" in (run_dir / "stderr.log").read_text(errors="replace"):
        raise productrun.RunError("the product logged an engine error, see product/stderr.log")
    got = json.loads(log.read_text())
    return {"song": song_id(txt), "glow": glow, "scale": scale, "vulkan_gpus": gpus, "log": got}


def _other_files(txt: Path):
    """Leave out other song files (one entry in the list) and videos (not played)."""

    def ignore(_dir, names):
        return [
            n
            for n in names
            if n.lower().endswith(VIDEO) or (n.lower().endswith(".txt") and n != txt.name)
        ]

    return ignore


def valid_result(path: Path) -> bool:
    if not path.exists():
        return False
    res = json.loads(path.read_text())
    return bool(res["rcsim"]["valid"] and res["rcsim"]["exit_code"] == 0)


def run(a, out: Path) -> int:
    failed = 0
    # settings are interleaved per song, so that slow drift of the host hits all of them alike
    for txt in a.song:
        for scale in a.scale:
            for glow in a.glow:
                name = run_name(txt, glow, scale)
                rdir = out / name
                if valid_result(rdir / "result.json"):
                    continue
                rdir.mkdir(parents=True, exist_ok=True)
                (rdir / "pass.json").unlink(missing_ok=True)
                cmd = [sys.executable, "-m", "usn.framecost", "one", "--song", str(txt)]
                cmd += ["--glow", glow, "--scale", str(scale), "--out", str(rdir)]
                rec = rcsim.run(rcsim.load_config(), a.lc, cmd, resolve("USN_WORK_DIR"),
                                capture=True, wait_lock=a.wait_lock)  # fmt: skip
                passed = rdir / "pass.json"
                res = json.loads(passed.read_text()) if passed.exists() else {}
                res["rcsim"] = {
                    k: rec.get(k)
                    for k in (
                        "run_id",
                        "profile",
                        "lc",
                        "valid",
                        "exit_code",
                        "wall_s",
                        "violations",
                        "hygiene",
                    )  # fmt: skip
                }
                (rdir / "result.json").write_text(json.dumps(res) + "\n")
                ok = valid_result(rdir / "result.json")
                failed += not ok
                print(json.dumps({"run": name, "valid": ok}), flush=True)
    return 1 if failed else 0


def report(out: Path) -> dict:
    runs = [json.loads(p.read_text()) for p in sorted(out.glob("*/result.json"))]
    good = [r for r in runs if r["rcsim"]["valid"] and r["rcsim"]["exit_code"] == 0]
    settings = {}
    for r in good:
        settings.setdefault(f"{r['glow']}-{r['scale']}", []).append(r)
    return {
        "schema": "usn.framecost/0",
        "runs": len(runs),
        "invalid_runs": len(runs) - len(good),
        "late_ms": round(LATE_MS, 2),
        "adapters": sorted({r["log"]["adapter"] for r in good}),
        "vulkan_gpus": sorted({tuple(g) for r in good for g in r["vulkan_gpus"]}),
        "windows": sorted({(r["log"]["width"], r["log"]["height"]) for r in good}),
        "settings": {
            k: {**summarise([r["log"] for r in v]), "songs": sorted(r["song"] for r in v)}
            for k, v in sorted(settings.items())
        },
        "per_run": [
            {
                "song": r["song"],
                "glow": r["glow"],
                "scale": r["scale"],
                "run_id": r["rcsim"]["run_id"],
                **summarise([r["log"]]),
            }
            for r in good
        ],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-framecost", description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("run", "one", "report"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--song", type=Path, action="append", default=[])
    ap.add_argument("--glow", nargs="+", choices=("full", "reduced"), default=["full", "reduced"])
    ap.add_argument("--scale", type=int, nargs="+", default=[100, 77])
    ap.add_argument("--lc", default="LC-1")
    ap.add_argument("--wait-lock", type=float, default=3600)
    a = ap.parse_args(argv)
    try:
        out = a.out.resolve()
        if not out.is_relative_to(resolve("USN_WORK_DIR").resolve()):
            ap.error("--out must be below USN_WORK_DIR")
        if a.cmd == "report":
            print(json.dumps(report(out), indent=1))
            return 0
        if not a.song:
            ap.error("--song is required")
        if a.cmd == "run":
            return run(a, out)
        res = one(a.song[0], a.glow[0], a.scale[0], out)
        (out / "pass.json").write_text(json.dumps(res))
        return 0
    except PathError as e:
        return fail_json(e)


if __name__ == "__main__":
    sys.exit(main())
