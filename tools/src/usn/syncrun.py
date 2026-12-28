# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-syncrun: resumable RC-SIM chunk driver for TL-K7 Q and TL-K5 Q on DS-GATE-C (WP-M3-02).

One chunk = one `usn-rcsim run --lc LC-1` of one `usn-productrun` (DS-FIX sync song plus one
DS-GATE-C song, `--skip rtl --skip fb`, nested gamescope) under the RC-SIM host lock. Chunks
append to one run directory `$USN_WORK_DIR/runs/<run>/` (`chunks.jsonl`, one line per chunk,
raw product report beside it). Metrics rules: metrics.md section 2.2 (host hygiene), M1-R1..R6.

Credit (per chunk; nothing else is credited):
  TL-K5  exposure, events and their sources of every completed pass count, busy or not (hygiene
         rule (a): foreign load can only add events). Only a chunk whose product run produced a
         TL-K5 result for every pass counts.
  TL-K7  only a chunk whose RC-SIM record is valid (scope valid, hygiene within the limit) and whose
         own 5 s host samples agree (weighted mean of non-scope use, whole host and CPUs 2-5 and
         siblings, within the limit). A busy chunk is kept as a record and repeated.
Host sampling: /proc/stat every `INTERVAL_S` from before the scope starts until it has ended, plus
the final partial interval; scope CPU from the scope's cgroup, own CPU from this process only
(never children time: the scope tree is a child, so subtracting it too would count it twice).
A busy host only stops crediting; chunks already measured stay in the run and are reported.

Order (pre-registered): gate songs in the order of the frozen list until each has one TL-K7
credit, then TL-K5 passes round-robin over the gate songs with the fewest passes, until the
target exposure. Resume = run again with the same `--run`.

Run: `with-corpus usn-syncrun run --run wp-m3-02 [--budget-min M] [--target-h 10]
[--phase k7|k5] [--songs ID,...]`;
`usn-syncrun status --run wp-m3-02`; `usn-syncrun report --run wp-m3-02` (lyric-free JSON).
Traceability: WP-M3-02, TL-K5, TL-K7, DS-GATE-C, RC-SIM, ADR-0018, ADR-0021.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from usn import productrun, rcsim
from usn.paths import REPO_ROOT, PathError, fail_json, resolve

INTERVAL_S = 5.0
TARGET_H = 10.0
GATE_FILE = REPO_ROOT / "docs" / "evidence" / "splits" / "gate-c-v1.json"
CHUNKS = "chunks.jsonl"
STRESS_F_CORE = 0.8


# ---------- host sampling ----------


def read_stat() -> dict[str, int]:
    return rcsim.cpu_ticks(Path("/proc/stat").read_text())


def _pct(busy_s: float, capacity_s: float) -> float:
    return min(100.0, max(0.0, busy_s) / capacity_s * 100)


def sample(
    start: dict, end: dict, t0: float, t1: float, scope_cpu_s: float, own_cpu_s: float,
    group: list[int], hz: int,
) -> dict:  # fmt: skip
    """Non-scope CPU use of the interval [t0, t1] (monotonic s) in percent of the whole host and
    of the group CPUs. Scope and own CPU time are each subtracted once. Both are clamped to
    0..100: the tick counters and the clock are not read at the same instant (and ticks are
    10 ms steps), so a busy host can show slightly more busy time than the interval holds."""
    dt = max(t1 - t0, 1e-9)
    cpus = [k for k in end if k != "cpu"]
    total = (end["cpu"] - start["cpu"]) / hz
    grp = sum(end[f"cpu{c}"] - start[f"cpu{c}"] for c in group) / hz
    return {
        "start_monotonic_s": t0,
        "end_monotonic_s": t1,
        "host_pct": _pct(total - scope_cpu_s - own_cpu_s, len(cpus) * dt),
        "group_pct": _pct(grp - scope_cpu_s, len(group) * dt),
    }


class Sampler(threading.Thread):
    """5 s samples from start() until stop(); stop() adds the final partial interval."""

    def __init__(self, group: list[int], scope_cpu=lambda: 0.0, interval: float = INTERVAL_S,
                 stat=read_stat, own_cpu=time.process_time, clock=time.monotonic):  # fmt: skip
        super().__init__(daemon=True)
        self.group, self.interval = group, interval
        self.scope_cpu, self.stat, self.own_cpu, self.clock = scope_cpu, stat, own_cpu, clock
        self.hz = os.sysconf("SC_CLK_TCK")
        self.samples: list[dict] = []
        self._halt = threading.Event()
        self._last = (stat(), clock(), own_cpu(), 0.0)  # state of the previous boundary

    def _take(self) -> None:
        s0, t0, c0, k0 = self._last
        s1, t1, c1 = self.stat(), self.clock(), self.own_cpu()
        k1 = max(k0, self.scope_cpu())  # the scope's counter only ever grows
        if t1 > t0:
            self.samples.append(sample(s0, s1, t0, t1, k1 - k0, c1 - c0, self.group, self.hz))
        self._last = (s1, t1, c1, k1)

    def run(self) -> None:
        while not self._halt.wait(self.interval):
            self._take()

    def finish(self) -> list[dict]:
        self._halt.set()
        if self.is_alive():
            self.join()
        self._take()  # final partial interval
        return self.samples


def weighted(samples: list[dict], key: str) -> float | None:
    span = sum(s["end_monotonic_s"] - s["start_monotonic_s"] for s in samples)
    if span <= 0:
        return None
    return sum(s[key] * (s["end_monotonic_s"] - s["start_monotonic_s"]) for s in samples) / span


def coverage_s(samples: list[dict]) -> float:
    return sum(s["end_monotonic_s"] - s["start_monotonic_s"] for s in samples)


def hygiene(samples: list[dict], wall_s: float, max_pct: float) -> dict:
    """Mean and 5 s peak per run (metrics.md section 2.2); the samples must cover the run."""
    host, grp = weighted(samples, "host_pct"), weighted(samples, "group_pct")
    covered = coverage_s(samples) >= wall_s * 0.98 if samples else False
    return {
        "mean_host_pct": host,
        "mean_group_pct": grp,
        "peak_host_pct": max((s["host_pct"] for s in samples), default=None),
        "peak_group_pct": max((s["group_pct"] for s in samples), default=None),
        "covered": covered,
        "ok": covered and host <= max_pct and grp <= max_pct,
        "max_pct": max_pct,
    }


def scope_cpu_reader(unit: str):
    """Reader of the scope's CPU seconds; 0.0 until the scope exists."""
    cache: list[Path] = []

    def read() -> float:
        if not cache:
            out = subprocess.run(
                ["systemctl", "--user", "show", "-p", "ControlGroup", "--value", f"{unit}.scope"],
                capture_output=True, text=True, check=False,
            ).stdout.strip()  # fmt: skip
            if not out:
                return 0.0
            cache.append(Path("/sys/fs/cgroup") / out.lstrip("/") / "cpu.stat")
        try:
            return rcsim._kv(cache[0].read_text()).get("usage_usec", 0) / 1e6
        except OSError:
            return 0.0

    return read


# ---------- plan and store ----------


def gate_ids(path: Path = GATE_FILE) -> list[str]:
    return json.loads(path.read_text(encoding="utf-8"))["ids"]


def select_ids(ids: list[str], prefixes: str | None) -> list[str]:
    """Gate ids (frozen order) starting with one of the comma-separated prefixes; all if None."""
    if not prefixes:
        return ids
    want = [x.strip() for x in prefixes.split(",") if x.strip()]
    got = [i for i in ids if any(i.startswith(w) for w in want)]
    if not got or any(not any(i.startswith(w) for i in ids) for w in want):
        raise RuntimeError(f"--songs names ids outside the gate list: {prefixes}")
    return got


def song_paths(manifest: Path, root: Path, ids: list[str]) -> dict[str, Path]:
    """Gate song id -> classic .txt below the corpus root (full manifest stays in USN_WORK_DIR)."""
    found = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("id") in ids and r.get("txt"):
            found[r["id"]] = root / r["txt"]
    missing = [i[:8] for i in ids if i not in found]
    if missing:
        raise RuntimeError(f"gate songs not in the manifest: {', '.join(missing)}")
    return found


def load_chunks(rdir: Path) -> list[dict]:
    p = rdir / CHUNKS
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def append_chunk(rdir: Path, rec: dict) -> None:
    with open(rdir / CHUNKS, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
        f.flush()
        os.fsync(f.fileno())


def totals(chunks: list[dict]) -> dict:
    k5 = [c for c in chunks if c["eligible_k5"]]
    per_source: dict[str, int] = {}
    for c in k5:
        for n, v in c["per_source"].items():
            per_source[n] = per_source.get(n, 0) + v
    return {
        "chunks": len(chunks),
        "k5_chunks": len(k5),
        "exposure_h": sum(c["exposure_h"] for c in k5),
        "events": sum(c["events"] for c in k5),
        "per_source": per_source,
        "k7_songs": sorted({c["song_id"] for c in chunks if c["eligible_k7"]}),
        "busy_chunks": sum(1 for c in chunks if not c["hygiene_ok"]),
    }


def next_song(ids: list[str], chunks: list[dict], phase: str | None) -> tuple[str, str] | None:
    """(song id, phase) of the next chunk, or None when the phase is complete."""
    have7 = {c["song_id"] for c in chunks if c["eligible_k7"]}
    if phase in (None, "k7"):
        for i in ids:
            if i not in have7:
                return i, "k7"
        if phase == "k7":
            return None
    passes = {i: sum(1 for c in chunks if c["song_id"] == i and c["eligible_k5"]) for i in ids}
    return min(ids, key=lambda i: (passes[i], ids.index(i))), "k5"


def display_state() -> dict:
    """Whether the session has an active display output (stated in the report)."""
    conn = []
    for st in sorted(Path("/sys/class/drm").glob("card*-*/status")):
        try:
            if st.read_text().strip() == "connected":
                conn.append(st.parent.name)
        except OSError:
            pass
    return {
        "wayland": bool(os.environ.get("WAYLAND_DISPLAY")),
        "x11": bool(os.environ.get("DISPLAY")),
        "connected_outputs": conn,
        "product_display": "nested gamescope",
    }


def command(txt: Path) -> list[str]:
    return [
        "bwrap", "--dev-bind", "/", "/", "--tmpfs", "/tmp/.X11-unix", "--tmpfs", "/dev/input", "--",
        sys.executable, "-m", "usn.productrun", "--song", str(txt),
        "--skip", "rtl", "--skip", "fb",
    ]  # fmt: skip


def stage_video(rdir: Path, song_id: str, txt: Path, video: bool = True) -> Path:
    """Private copy of a gate song (classic .txt and its audio) with a plain 1080p30 H.264 video
    beside it and `#VIDEO`/`#VIDEOGAP:0` in the text, as the preparation writes them for a video
    file (#822). The video is synthetic (test pattern with temporal noise), as long as the audio."""
    from usn import fixtures

    dst = rdir / ("video-lib" if video else "plain-lib") / song_id[:8]
    dst.mkdir(parents=True, exist_ok=True)
    audio = txt.parent / fixtures.load_model(txt)["media"]["audio"]
    shutil.copy(audio, dst / audio.name)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
         str(audio)],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    secs = float(probe.stdout.strip()) + 5.0
    movie = dst / "video.mp4"
    if video and not movie.exists():
        src = "testsrc2=size=1920x1080:rate=30,noise=alls=12:allf=t,format=yuv420p"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", src,
             "-t", f"{secs:.1f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
             "-g", "60", str(movie)],
            check=True,
        )  # fmt: skip
    keep = [ln for ln in txt.read_bytes().decode("utf-8", "replace").splitlines(keepends=True)
            if not ln.upper().startswith(("#VIDEO:", "#VIDEOGAP:"))]  # fmt: skip
    out = dst / txt.name
    head = "#VIDEO:video.mp4\n#VIDEOGAP:0\n" if video else ""
    out.write_text(head + "".join(keep), encoding="utf-8")
    return out


def credit(song_id: str, phase: str, rec: dict, report: dict | None, samples: list[dict],
           cfg: dict) -> dict:  # fmt: skip
    """Chunk record from the RC-SIM record, the product report and the host samples."""
    hyg = hygiene(samples, rec["wall_s"], cfg["hygiene"]["max_pct"])
    passes = (report or {}).get("songs", [])
    done = [p for p in passes if "tl_k5" in p and p.get("completed")]
    k5_ok = bool(report) and len(passes) > 0 and len(done) == len(passes) and rec[
        "valid_except_hygiene"
    ]  # fmt: skip
    gate = [p for p in passes if not p.get("sync_song")]
    k7_ok = (
        k5_ok and rec["valid"] and hyg["ok"] and bool(gate) and all("tl_k7" in p for p in passes)
    )
    sources: dict[str, int] = {}
    events = []
    for p in done:
        for n, v in p["tl_k5"]["per_source"].items():
            sources[n] = sources.get(n, 0) + v
        events += [
            {"pass_song": p["song_id"], "sync_song": p["sync_song"], "t_s": t}
            for t in p["tl_k5"]["event_times_s"]
        ]
    return {
        "run_id": rec["run_id"],
        "product_run_id": (report or {}).get("run_id"),
        "commit": (report or {}).get("commit"),
        "song_id": song_id,
        "phase": phase,
        "eligible_k5": k5_ok,
        "eligible_k7": k7_ok,
        "hygiene_ok": bool(rec["valid"] and hyg["ok"]),
        "rcsim_valid": rec["valid"],
        "rcsim_hygiene": rec["hygiene"],
        "host_samples": hyg,
        "exposure_h": sum(p["tl_k5"]["exposure_h"] for p in done) if k5_ok else 0.0,
        "events": sum(p["tl_k5"]["events"] for p in done) if k5_ok else 0,
        "per_source": sources if k5_ok else {},
        "event_list": events if k5_ok else [],
        "k7": {
            p["song_id"]: {
                "display": p["tl_k7"]["display"].get("every_event_within_f_window"),
                "markers": p["tl_k7"]["display"].get("markers"),
                "matched": p["tl_k7"]["display"].get("matched"),
                "max_abs_offset_ms": p["tl_k7"]["display"].get("max_abs_offset_ms"),
                "drift_ms": p["tl_k7"]["scoring"].get("accumulated_drift_ms"),
            }
            for p in passes
            if "tl_k7" in p
        },
        "video": {p["song_id"]: p["video"] for p in passes if p.get("video")},
        "display": display_state(),
        "exit_code": rec["exit_code"],
        "violations": len(rec["violations"]),
        "wall_s": rec["wall_s"],
    }


def parse_report(path: Path) -> dict | None:
    try:
        first = path.read_text(encoding="utf-8").splitlines()[0]
        r = json.loads(first)
    except (OSError, IndexError, ValueError):
        return None
    return r if r.get("schema") == productrun.SCHEMA else None


def one_chunk(work: Path, rdir: Path, run: str, n: int, song_id: str, phase: str, txt: Path,
              cfg: dict, wait_lock: float) -> dict:  # fmt: skip
    chunk_id = f"{run}-{n:04d}-{int(time.time())}"
    unit = f"usn-rcsim-{chunk_id}"
    with rcsim.host_lock(wait_lock):  # re-entrant: rcsim.run does not wait again
        sampler = Sampler(cfg["hygiene"]["group_cpus"], scope_cpu_reader(unit))
        sampler.start()
        try:
            rec = rcsim.run(cfg, "LC-1", command(txt), work, run_id=chunk_id, capture=True,
                            wait_lock=wait_lock)  # fmt: skip
        finally:
            samples = sampler.finish()
    report = parse_report(Path(rec["run_dir"]) / "stdout.txt")
    out = credit(song_id, phase, rec, report, samples, cfg)
    out["f_core"] = cfg["scope"]["f_core"]
    out["samples"] = samples
    return out


def stress_config(cfg: dict) -> dict:
    """RC-SIM-STRESS (metrics.md 2.1): f_core x 0.8; quota and ballast share follow from it."""
    return {**cfg, "scope": {**cfg["scope"], "f_core": cfg["scope"]["f_core"] * STRESS_F_CORE}}


def run_main(a: argparse.Namespace) -> int:
    work = resolve("USN_WORK_DIR")
    root = resolve("USN_CORPUS_DIR")
    rdir = work / "runs" / a.run
    rdir.mkdir(parents=True, exist_ok=True)
    ids = select_ids(gate_ids(), a.songs)
    paths = song_paths(work / "manifests" / "corpus-v2.jsonl", root, ids)
    cfg = rcsim.load_config()
    if a.stress:
        cfg = stress_config(cfg)
    deadline = time.monotonic() + a.budget_min * 60
    while time.monotonic() < deadline:
        chunks = load_chunks(rdir)
        if totals(chunks)["exposure_h"] >= a.target_h and a.phase != "k7":
            print(json.dumps({"done": True, **totals(chunks)}))
            return 0
        nxt = next_song(ids, chunks, a.phase)
        if nxt is None:
            print(json.dumps({"done": True, **totals(chunks)}))
            return 0
        song_id, phase = nxt
        if not a.skip_quiet_check and a.min_quiet and not quiet(cfg, a.min_quiet):
            print(json.dumps({"stopped": "host not quiet", **totals(chunks)}))
            return 3
        try:
            txt = paths[song_id]
            if a.video or a.no_video:
                txt = stage_video(rdir, song_id, txt, video=a.video)
            rec = one_chunk(work, rdir, a.run, len(chunks), song_id, phase, txt, cfg,
                            a.wait_lock)  # fmt: skip
        except rcsim.LockTimeout as e:
            print(json.dumps({"stopped": str(e), **totals(chunks)}))
            return 4
        append_chunk(rdir, rec)
        keys = ("run_id", "song_id", "phase", "eligible_k5", "eligible_k7", "hygiene_ok")
        print(json.dumps({k: rec[k] for k in (*keys, "exposure_h", "events")}), flush=True)
    return 0


def quiet(cfg: dict, seconds: float) -> bool:
    """True if the host's non-scope use stays within the limit over `seconds`."""
    s = Sampler(cfg["hygiene"]["group_cpus"])
    s.start()
    time.sleep(seconds)
    return hygiene(s.finish(), seconds, cfg["hygiene"]["max_pct"])["ok"]


Q_LATE_MS = 45.0  # metrics.md TL-K7 Q, late side (+ = audio ahead): a rate rule, E41/#655
Q_EARLY_MS = -125.0  # early side: zero events
Q_WINDOW_MS = (Q_EARLY_MS, Q_LATE_MS)
Q_DRIFT_MS = 10.0
Q_RATE_MAX = 0.005  # upper bound of the late-event rate over all measured gate songs
Q_CONFIDENCE = 0.95


def upper_bound(k: int, n: int, confidence: float = Q_CONFIDENCE) -> float:
    """One-sided exact binomial (Clopper-Pearson) upper bound of the rate after k of n events."""
    if n <= 0:
        return 1.0
    if k >= n:
        return 1.0
    alpha = 1.0 - confidence
    lg = math.lgamma

    def cdf(p: float) -> float:  # P(X <= k | n, p), decreasing in p
        return sum(math.exp(lg(n + 1) - lg(i + 1) - lg(n - i + 1) + i * math.log(p)
                            + (n - i) * math.log1p(-p)) for i in range(k + 1))  # fmt: skip

    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if mid <= 0.0 or cdf(mid) > alpha:
            lo = mid
        else:
            hi = mid
    return hi


def offset_events(offsets: list[float]) -> dict:
    """Late and early events of one song. A late event (> +45 ms) is isolated when every
    neighbouring event of the song is within +45 ms; a song fails on a non-isolated late event
    or on any event below -125 ms."""
    late = [i for i, o in enumerate(offsets) if o > Q_LATE_MS]
    lateset = set(late)
    consecutive = [i for i in late if {i - 1, i + 1} & lateset]
    return {
        "late_events": len(late),
        "late_non_isolated": len(consecutive),
        "early_events": sum(o < Q_EARLY_MS for o in offsets),
        "late_index": late,
    }


def k7_q_pass(p: dict) -> dict:
    """TL-K7 Q of one pass: every marker matched, early side without event, late events isolated,
    scoring drift <= Q."""
    d, sc = p["tl_k7"]["display"], p["tl_k7"]["scoring"]
    lo, hi = d.get("min_offset_ms"), d.get("max_offset_ms")
    offs = d.get("offsets_ms")
    drift = sc.get("accumulated_drift_ms")
    complete = (d.get("matched") == d.get("markers") and None not in (lo, hi, drift)
                and isinstance(offs, list) and len(offs) == d.get("matched"))  # fmt: skip
    ev = offset_events(offs) if complete else {}
    return {
        "markers": d.get("markers"),
        "matched": d.get("matched"),
        "offset_ms": [lo, hi],
        "scoring_drift_ms": drift,
        **{k: v for k, v in ev.items() if k != "late_index"},
        "late_index": ev.get("late_index", []),
        "display_ok": complete and not ev["early_events"] and not ev["late_non_isolated"],
        "drift_ok": drift is not None and abs(drift) <= Q_DRIFT_MS,
        "complete": complete,
    }


def k7_q(work: Path, chunks: list[dict], ids: list[str]) -> dict:
    """TL-K7 Q per gate song, for the sync song and over all measured gate songs, from the raw
    reports of credited chunks. A song's verdict is its latest credited chunk (chunks of a later
    run come last); the sync song counts over the chunks that supply the song verdicts."""
    songs: dict[str, dict] = {}
    sync: dict[str, list[dict]] = {}
    for c in chunks:
        if not c["eligible_k7"]:
            continue
        rep = parse_report(work / "runs" / c["run_id"] / "stdout.txt")
        if rep is None:
            continue
        for p in rep["songs"]:
            q = k7_q_pass(p)
            if p["sync_song"]:
                sync.setdefault(c["run_id"], []).append(q)
            else:
                songs[c["song_id"]] = {**q, "chunk": c["run_id"]}
    sel = {i: songs[i] for i in ids if i in songs}
    final = {v["chunk"] for v in sel.values()}
    sy = [q for r, qs in sync.items() if r in final for q in qs]
    events = sum(v["markers"] or 0 for v in sel.values())
    late = sum(v["late_events"] or 0 for v in sel.values())
    bound = upper_bound(late, events)
    return {
        "window_ms": list(Q_WINDOW_MS),
        "drift_limit_ms": Q_DRIFT_MS,
        "presentation_uncertainty_ms": 16.678,
        "songs": sel,
        "rate": {
            "events": events,
            "late_events": late,
            "rate": late / events if events else None,
            "upper_bound_95": bound,
            "limit": Q_RATE_MAX,
            "ok": bool(events) and bound <= Q_RATE_MAX,
        },
        "sync_song": {
            "passes": len(sy),
            "display_ok": sum(q["display_ok"] for q in sy),
            "drift_ok": sum(q["drift_ok"] for q in sy),
            "offset_ms": [
                min((q["offset_ms"][0] for q in sy), default=None),
                max((q["offset_ms"][1] for q in sy), default=None),
            ],  # fmt: skip
        },
    }


def report_doc(rdir: Path, ids: list[str], later: tuple[Path, ...] = ()) -> dict:
    """`later`: run directories whose credited chunks replace the TL-K7 verdict of a song
    measured again (e.g. after a fix); TL-K5 totals come from `rdir` only."""
    chunks = load_chunks(rdir)
    t = totals(chunks)
    k7_chunks = chunks + [c for r in later for c in load_chunks(r)]
    q = k7_q(rdir.parent.parent, k7_chunks, ids)
    credited = {c["song_id"] for c in k7_chunks if c["eligible_k7"]}
    missing = [i for i in ids if i not in q["songs"]]
    ok = [i for i, v in q["songs"].items() if v["display_ok"] and v["drift_ok"]]
    return {
        "schema": "usn.syncrun/0",
        "run": rdir.name,
        "gate_songs": len(ids),
        "totals": t,
        "k7_missing": [i for i in ids if i not in credited],
        "tl_k7_q": q,
        "tl_k7_q_songs_pass": len(ok),
        "tl_k7_q_rate_ok": q["rate"]["ok"],
        "tl_k7_q_songs_fail": [i for i in q["songs"] if i not in ok],
        "tl_k7_q_songs_unmeasured": missing,
        "chunks": [{k: v for k, v in c.items() if k != "samples"} for c in chunks],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-syncrun", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--run", required=True)
    r.add_argument("--budget-min", type=float, default=60.0)
    r.add_argument("--target-h", type=float, default=TARGET_H)
    r.add_argument("--phase", choices=("k7", "k5"))
    r.add_argument("--wait-lock", type=float, default=rcsim.WAIT_LOCK_S)
    r.add_argument("--min-quiet", type=float, default=0.0, metavar="SECONDS",
                   help="start a chunk only after this many seconds of quiet host")  # fmt: skip
    r.add_argument("--songs", metavar="IDS",
                   help="only these gate songs (comma-separated id prefixes), e.g. to re-measure "
                        "failed ones after a fix; use a new --run")  # fmt: skip
    r.add_argument("--skip-quiet-check", action="store_true")
    r.add_argument("--video", action="store_true",
                   help="play each gate song with a synthetic 1080p30 video beside it (#822); "
                        "the chunk record lists the decode rung and every step down")  # fmt: skip
    r.add_argument("--no-video", action="store_true",
                   help="control for --video: the same private copy without a #VIDEO")  # fmt: skip
    r.add_argument("--stress", action="store_true",
                   help="RC-SIM-STRESS: f_core x 0.8 (metrics.md 2.1)")  # fmt: skip
    for n in ("status", "report"):
        sp = sub.add_parser(n)
        sp.add_argument("--run", required=True)
        sp.add_argument("--later-run", action="append", default=[], metavar="RUN",
                        help="run whose credited chunks supersede song verdicts")  # fmt: skip
    a = ap.parse_args(argv)
    try:
        if a.cmd == "run":
            return run_main(a)
        rdir = resolve("USN_WORK_DIR") / "runs" / a.run
        later = tuple(resolve("USN_WORK_DIR") / "runs" / r for r in a.later_run)
        doc = report_doc(rdir, gate_ids(), later)
        print(json.dumps(doc["totals"] if a.cmd == "status" else doc, indent=1))
        return 0
    except PathError as e:
        return fail_json(e)
    except (RuntimeError, OSError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
