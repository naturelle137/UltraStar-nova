# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""TL-K2.P measured with the product on DS-GATE-C (WP-M2-16, VM-02). Host only, owner corpus,
windowed product on the dev PC (RC-DEV), not part of check.sh (the name keeps pytest from
collecting it; `test_tlk2_product.py` holds the known answers).

  with-corpus uv run --project tools --locked python -I product/tests/tlk2_product.py \
      --run-id ID [--reps 3] [--validate 20] [--limit N]

1. t_play validation at AT-02: a synthetic song whose audio starts with a click is played to a
   private null sink; the sink monitor is recorded and the click onset is compared with the
   logged `t_play` (same CLOCK_MONOTONIC). Tolerance 10 ms (metrics.md TL-K2).
2. Per repetition round one product process (window, library loaded and scanned): the 30 songs of
   gate-c/v1 in a seeded order; per song the song files are evicted from the page cache with
   posix_fadvise(POSIX_FADV_DONTNEED) (TL-K2.P), the song is chosen in the list and `t_line1`
   awaited, then chosen again at once with warm files (P-warm, diagnostic).
3. TL-K2 and TL-K2.raw per session with `usn.eventlog`, aggregated per KPI-G09.

Everything with paths stays under USN_WORK_DIR/runs/ID; summary.json holds counts, ids and
numbers only (M1-R1). Per-session records go to sessions.jsonl; an interrupted run continues
with the same --run-id.
"""

import argparse
import json
import math
import os
import random
import struct
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from corpus_smoke import Dead, Product  # noqa: E402
from usn import eventlog  # noqa: E402
from usn.corpus import load_manifest  # noqa: E402
from usn.paths import REPO_ROOT, resolve  # noqa: E402

RATE = 48000
SINK = "usn_tlk2_sink"
TOLERANCE_MS = 10.0
LINE1_TIMEOUT_S = 120.0
RESIDENT_MAX = 0.02  # share of the audio file still in the page cache after eviction
QUIET_BUSY = 0.5  # host CPU busy share above which a session is not on a quiet host
ONSET_THRESHOLD = 0.3
CLICK_TXT = (
    "#VERSION:1.0.0\n#TITLE:Click\n#ARTIST:USN\n#AUDIO:click.wav\n#BPM:240\n#GAP:0\n"
    ": 0 8 0 la\n: 8 8 4 la\n- 16\n: 24 8 -5 la\nE\n"
)


def evict(folder: Path) -> list[Path]:
    """Drop every file of the song folder from the page cache (no root needed)."""
    files = [p for p in folder.iterdir() if p.is_file()]
    for p in files:
        fd = os.open(p, os.O_RDONLY)
        try:
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        finally:
            os.close(fd)
    return files


def resident_share(path: Path) -> float:
    """Share of the file's pages in the page cache (`fincore`)."""
    out = subprocess.run(["fincore", "--bytes", "--noheadings", "--output", "RES,SIZE", str(path)],
                         capture_output=True, text=True, check=True).stdout.split()
    res, size = int(out[0]), int(out[1])
    return res / size if size else 0.0


def host_busy(a: list[int], b: list[int]) -> float:
    """CPU busy share between two /proc/stat `cpu` readings."""
    idle = (b[3] + b[4]) - (a[3] + a[4])
    total = sum(b) - sum(a)
    return 1.0 - idle / total if total else 0.0


def cpu_times() -> list[int]:
    return [int(x) for x in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]


def onset_index(frames: list[float], threshold: float = ONSET_THRESHOLD) -> int | None:
    """First frame whose absolute amplitude reaches the threshold."""
    return next((i for i, v in enumerate(frames) if abs(v) >= threshold), None)


class Recorder:
    """Records the sink monitor and keeps the arrival time of every read, so a frame index maps
    to a CLOCK_MONOTONIC time: `t(frame) = t_read - (frames_after_read - frame) / RATE`."""

    def __init__(self, sink: str):
        self.p = subprocess.Popen(
            ["parec", "-d", f"{sink}.monitor", "--raw", "--format=float32le", f"--rate={RATE}",
             "--channels=1", "--latency-msec=2"], stdout=subprocess.PIPE)
        self.reads: list[tuple[int, int]] = []  # (t_ns after the read, frames so far)
        self.data = bytearray()
        self.lock = threading.Lock()
        self.t = threading.Thread(target=self._pump, daemon=True)
        self.t.start()

    def _pump(self) -> None:
        while chunk := os.read(self.p.stdout.fileno(), 1 << 14):
            t = time.monotonic_ns()
            with self.lock:
                self.data += chunk
                self.reads.append((t, len(self.data) // 4))

    def mark(self) -> int:
        with self.lock:
            return len(self.data) // 4

    def onset_ns(self, since_frame: int, until_frame: int | None = None) -> int | None:
        with self.lock:
            end = (len(self.data) // 4) if until_frame is None else until_frame
            n = end - since_frame
            frames = struct.unpack(f"<{n}f", bytes(self.data[since_frame * 4 : end * 4]))
            i = onset_index(frames)
            if i is None:
                return None
            f = since_frame + i
            t_read, after = next((t, a) for t, a in self.reads if a > f)
            return t_read - round((after - f) / RATE * 1e9)

    def close(self) -> None:
        self.p.terminate()
        self.p.wait()


def read_events(path: Path, offset: int) -> tuple[list[dict], int]:
    """New complete event lines since byte offset."""
    with path.open("rb") as f:
        f.seek(offset)
        raw = f.read()
    cut = raw.rfind(b"\n") + 1
    return [json.loads(ln) for ln in raw[:cut].splitlines() if ln.startswith(b"{")], offset + cut


class Run:
    def __init__(self, work: Path, env: dict, display: list[str], prefix: list[str]):
        self.work, self.env, self.display, self.prefix = work, env, display, prefix

    def product(self, name: str) -> Product:
        for k, v in self.env.items():
            os.environ[k] = v
        return Product(self.work / name, window=(self.prefix, self.display), audio="device",
                       extra=(f"--usn-mic={self.silence()}",))

    def silence(self) -> Path:
        """Microphone input of every run: a silent WAV replayed (AT-02 injection; the wait for
        the first singable line does not depend on what is sung)."""
        path = self.work / "silence.wav"
        if not path.exists():
            with wave.open(str(path), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(RATE)
                w.writeframes(bytes(2 * RATE * 5))
        return path


def session(p: Product, index: int, path: str, offset: int, voices: bool = True) -> tuple[dict, int, bool]:
    """Choose the focused song and wait for line 1; return (TL-K2 record, new offset, duet)."""
    row = p.focus(index)
    if row["path"] != path:
        raise RuntimeError("list order changed")
    p.ok(cmd="select")
    duet, events, deadline = False, [], time.monotonic() + LINE1_TIMEOUT_S
    while True:
        st = p.state()
        if st["load_error"]:
            return {"reason": f"load-error:{st['load_error']}"}, offset, duet
        if st["screen"] == "voice" and not duet:
            p.ok(cmd="voice", voice="P1" if st["focus"] == "voice-p1" else "P2")
            duet = True
        new, offset = read_events(p.log, offset)
        events += new
        # t_play follows line 1 within a frame or two; leaving earlier would drop it from the log
        if any(e["kind"] == "line_shown" and e["line"] == 1 for e in events) and any(e["kind"] == "t_play" for e in events):
            break
        if time.monotonic() > deadline:
            p.send(cmd="abort")
            return {"reason": "line1-timeout"}, offset, duet
        time.sleep(0.02)
    for _ in range(3):
        if p.state()["screen"] == "songs":
            break
        p.send(cmd="abort")
        time.sleep(0.2)
    if p.state()["screen"] != "songs":
        raise RuntimeError("did not return to the song list")
    new, offset = read_events(p.log, offset)
    events += new
    sel = [e for e in events if e["kind"] == "t_sel"]
    if len(sel) != 1:
        return {"reason": f"t_sel-count-{len(sel)}"}, offset, duet
    rec = eventlog.tl_k2(eventlog.sessions(events)[0])
    rec["xruns"] = sum(e["kind"] == "xrun" for e in events)
    return rec, offset, duet


def validate_t_play(run: Run, n: int, rec: Recorder, out: Path) -> dict:
    """AT-02: logged t_play against the click onset recorded at the sink monitor."""
    library = run.work / "click-library"
    folder = library / "click"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "click.txt").write_text(CLICK_TXT)
    with wave.open(str(folder / "click.wav"), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        click = [int(32767 * 0.9 * (0.5 - 0.5 * math.cos(2 * math.pi * i / 240)) * math.sin(2 * math.pi * 2000 * i / RATE))
                 for i in range(240)]
        frames = click + [0] * (RATE * 3)
        w.writeframes(b"".join(struct.pack("<hh", v, v) for v in frames))
    p = run.product("validate")
    try:
        p.open_songs(library)
        deltas, invalid = [], []
        offset = 0
        for k in range(n):
            time.sleep(1.0)
            mark = rec.mark()
            row = p.focus(0)
            p.ok(cmd="select")
            events, deadline = [], time.monotonic() + 60
            while time.monotonic() < deadline:
                new, offset = read_events(p.log, offset)
                events += new
                if any(e["kind"] == "line_shown" for e in events):
                    break
                time.sleep(0.02)
            time.sleep(3.0)  # the click must have left the output before the song is left
            new, offset = read_events(p.log, offset)
            events += new
            play = next((e for e in events if e["kind"] == "t_play"), None)
            onset = rec.onset_ns(mark)
            for _ in range(3):
                if p.state()["screen"] == "songs":
                    break
                p.send(cmd="abort")
                time.sleep(0.3)
            if play is None or onset is None:
                invalid.append({"k": k, "reason": "no t_play" if play is None else "no onset recorded"})
                continue
            deltas.append(onset / 1e6 - play["t_ms"])
        p.close()
    except Exception:
        p.close()
        raise
    res = {"n": n, "valid": len(deltas), "invalid": invalid}
    if deltas:
        s = sorted(deltas)
        res |= {"onset_minus_t_play_ms": [round(v, 1) for v in deltas], "median_ms": round(s[len(s) // 2], 1),
                "min_ms": round(s[0], 1), "max_ms": round(s[-1], 1),
                "max_abs_ms": round(max(abs(v) for v in deltas), 1),
                "within_tolerance": len(deltas) == n and all(abs(v) <= TOLERANCE_MS for v in deltas)}
    out.write_text(json.dumps(res, indent=1) + "\n")
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--validate", type=int, default=20)
    ap.add_argument("--limit", type=int, help="first N gate songs only (trial; not a measurement)")
    ap.add_argument("--display", choices=("wayland", "x11", "gamescope"), default="wayland")
    ap.add_argument("--manifest", type=Path, help="default $USN_WORK_DIR/manifests/corpus-v2.jsonl")
    a = ap.parse_args()
    root, work = resolve("USN_CORPUS_DIR"), resolve("USN_WORK_DIR")
    run_dir = work / "runs" / a.run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    recs, manifest_sha = load_manifest(a.manifest or work / "manifests" / "corpus-v2.jsonl")
    gate = json.loads((REPO_ROOT / "docs/evidence/splits/gate-c-v1.json").read_text())
    by_id = {r["id"]: r for r in recs}
    songs = [by_id[i] for i in gate["ids"]][: a.limit]
    commit = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    mod = subprocess.run(["pactl", "load-module", "module-null-sink", f"sink_name={SINK}"],
                         capture_output=True, text=True, check=True).stdout.strip()
    display = ["--audio-driver", "Dummy"]
    prefix: list[str] = []
    if a.display == "gamescope":  # offscreen 1280x720 at 60 Hz, as the RC-SIM runs (measure.py)
        prefix = ["bwrap", "--dev-bind", "/", "/", "--tmpfs", "/tmp", "--die-with-parent", "--", "gamescope", "--backend", "headless", "-W", "1280", "-H", "720", "-r", "60", "--"]
        display += ["--display-driver", "x11"]
    else:
        display += ["--display-driver", a.display]
    run = Run(run_dir, {"USN_AUDIO_DEVICE": SINK, "PULSE_SINK": SINK}, display, prefix)
    rec = Recorder(SINK)
    try:
        val_path = run_dir / "validation.json"
        validation = json.loads(val_path.read_text()) if val_path.exists() else validate_t_play(run, a.validate, rec, val_path)
        print("t_play validation:", {k: validation.get(k) for k in ("n", "valid", "median_ms", "max_abs_ms", "within_tolerance")}, flush=True)
        results = run_dir / "sessions.jsonl"
        done = {(r["id"], r["rep"], r["variant"]) for r in map(json.loads, results.read_text().splitlines())} if results.exists() else set()
        rng = random.Random(20261206)
        orders = []
        for _ in range(a.reps):
            o = list(songs)
            rng.shuffle(o)
            orders.append(o)
        for rep, order in enumerate(orders, 1):
            if all((s["id"], rep, v) in done for s in order for v in ("P", "P-warm")):
                continue
            p = run.product(f"round{rep}")
            try:
                p.open_songs(root)
                rows = p.rows()
                index = {r["path"]: i for i, r in enumerate(rows)}
                time.sleep(2.0)  # settle: scan finished, list on show
                offset = p.log.stat().st_size if p.log.exists() else 0
                for s in order:
                    folder = Path(s["txt"]).parent
                    if folder.as_posix() not in index:
                        raise RuntimeError("gate song not listed")
                    for variant in ("P", "P-warm"):
                        if (s["id"], rep, variant) in done:
                            continue
                        resident = None
                        if variant == "P":
                            files = evict(root / folder)
                            audio = root / s["audio"]
                            resident = round(resident_share(audio), 4)
                            if resident > RESIDENT_MAX:
                                time.sleep(0.5)
                                evict(root / folder)
                                resident = round(resident_share(audio), 4)
                        c0, la = cpu_times(), os.getloadavg()[0]
                        r, offset, duet = session(p, index[folder.as_posix()], folder.as_posix(), offset)
                        busy = host_busy(c0, cpu_times())
                        r |= {"id": s["id"], "rep": rep, "variant": variant, "duet": duet,
                              "resident_after_evict": resident, "host_busy": round(busy, 3),
                              "loadavg1": round(la, 2), "quiet": busy <= QUIET_BUSY,
                              "audio_duration_s": s["audio_duration_s"]}
                        with results.open("a") as f:
                            f.write(json.dumps(r, sort_keys=True) + "\n")
                        print(rep, s["id"][:8], variant, r.get("tl_k2_ms"), r.get("tl_k2_raw_ms"), r.get("reason"), flush=True)
                p.close()
            except (Dead, RuntimeError):
                p.close()
                raise
    finally:
        rec.close()
        subprocess.run(["pactl", "unload-module", mod], check=False)
    allr = [json.loads(ln) for ln in results.read_text().splitlines()]
    summary = {"schema": "usn.tlk2-product/0", "run_id": a.run_id, "product_commit": commit,
               "manifest_sha256": manifest_sha, "gate_manifest_sha256": gate["manifest_sha256"],
               "songs": len(songs), "reps": a.reps, "limit": a.limit, "validation": validation,
               "sessions": len(allr)}
    for v in ("P", "P-warm"):
        sel = [r for r in allr if r["variant"] == v]
        summary[v] = eventlog.aggregate([r for r in sel if "tl_k2_ms" in r] + [r | {"tl_k2_ms": None, "tl_k2_raw_ms": None} for r in sel if "tl_k2_ms" not in r]) | {"quiet_sessions": sum(r.get("quiet", False) for r in sel)}
        summary[v + "_quiet"] = eventlog.aggregate([r for r in sel if r.get("quiet")])
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: summary[k] for k in ("P", "P-warm")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
