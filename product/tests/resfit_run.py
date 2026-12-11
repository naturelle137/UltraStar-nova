# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""TL-K8 resource fit of the game in RC-SIM LC-1 (WP-M3-05, AC-P2 row 5, DR-HW02). Host only,
owner corpus, not part of check.sh (`test_resfit_run.py` holds the known answers).

  with-corpus bwrap --dev-bind / / --tmpfs /tmp/.X11-unix --tmpfs /dev/input --die-with-parent -- \
      uv run --project tools --locked python -I product/tests/resfit_run.py run --run-id ID
  ... resfit_run.py report --run-id ID

`run` measures in resumable chunks: one `usn-rcsim run --lc LC-1` per chunk holds one product
process (nested gamescope 1920x1080@60, iGPU) that scans the whole corpus as its library and then
plays `--per-chunk` DS-GATE-C songs (longest first) from the song list over their full length,
microphone, live pitch and scoring active (AT-02: tones into a private null sink). The scope's
memory.peak, oom_kill and the hygiene verdict come from the RC-SIM record. This driver adds, per
song, the product cgroup's CPU time (ballast excluded), the DRM fdinfo engine time of the
product's processes and the memory split of the scope, sampled at 10 Hz. A chunk whose record is
invalid (busy host included, metrics.md §2.2 rule b) counts nothing; its songs are run again.

`report` prints and writes `summary.json` (ids and numbers only, M1-R1): the TL-K8 verdicts and
the DR-HW02 ledger of `usn.resfit` over the valid chunks, per song values and the footprint of
the release build. Everything with paths stays under $USN_WORK_DIR/runs/ID.

On a shared host, `--tmpfs /dev/input` keeps other jobs' virtual pads out of the product, and a
run queues on the lock behind blocking waiters with
`flock -w N $XDG_RUNTIME_DIR/usn-rcsim.lock env USN_RCSIM_LOCK_HELD=flock <the command above>`.
"""

import argparse
import json
import math
import os
import struct
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from corpus_smoke import Dead, Product  # noqa: E402
from usn import audio, productrun, rcsim, resfit  # noqa: E402
from usn.corpus import load_manifest  # noqa: E402
from usn.paths import REPO_ROOT, resolve  # noqa: E402

RATE = 48000
LC = "LC-1"
SIZE = (1920, 1080)
SAMPLE_S = 0.1
FD_RESCAN_S = 2.0
POLL_S = 2.0
END_SLACK_S = 5.0  # a song left this much before its last note is not a full play
VALID_ATTEMPTS_PER_RUN = 3  # invalid chunks of the same songs before `run` gives up
TONE_STEPS = (220.0, 247.0, 262.0, 294.0, 330.0, 349.0, 392.0, 440.0)
TONE_STEP_S = 0.5


def plan(songs: list[dict], done: set[str], per_chunk: int) -> list[list[dict]]:
    """Open songs, longest first (so the longest is covered by the first chunk), in chunks."""
    left = sorted((s for s in songs if s["id"] not in done), key=lambda s: (-s["audio_duration_s"], s["id"]))
    return [left[i : i + per_chunk] for i in range(0, len(left), per_chunk)]


def tone_wav(path: Path, seconds: float) -> Path:
    """A sung-like input for the whole song: a note change every half second."""
    step = round(RATE * TONE_STEP_S)
    notes = [
        struct.pack(f"<{step}h", *(round(9000 * math.sin(2 * math.pi * f * i / RATE)) for i in range(step)))
        for f in TONE_STEPS
    ]
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        for k in range(math.ceil(seconds / TONE_STEP_S)):
            w.writeframes(notes[k % len(notes)])
    return path


def parse_fdinfo(text: str) -> tuple[tuple[str, str], dict[str, int]] | None:
    """((pdev, client id), {engine: busy ns}) of one DRM fdinfo, None for any other file."""
    kv = dict(line.split(":", 1) for line in text.splitlines() if ":" in line)
    if "drm-client-id" not in kv:
        return None
    engines = {
        k.removeprefix("drm-engine-"): int(v.split()[0])
        for k, v in kv.items()
        if k.startswith("drm-engine-") and not k.startswith("drm-engine-capacity-")
    }
    return (kv.get("drm-pdev", "").strip(), kv["drm-client-id"].strip()), engines


class EngineTime:
    """Busy time per engine summed over DRM clients. Each client counts once however many file
    descriptors or processes show it, from its first sample on; a closed client keeps its share."""

    def __init__(self):
        self.last: dict[tuple, int] = {}
        self.total: dict[str, int] = {}
        self.pdevs: set[str] = set()

    def add(self, infos: list[tuple[tuple[str, str], dict[str, int]]]) -> None:
        seen = {}
        for client, engines in infos:
            self.pdevs.add(client[0])
            for engine, ns in engines.items():
                seen[client, engine] = max(ns, seen.get((client, engine), 0))
        for key, ns in seen.items():
            if key in self.last:
                self.total[key[1]] = self.total.get(key[1], 0) + max(0, ns - self.last[key])
            self.last[key] = ns


def kv(path: Path) -> dict[str, int]:
    return {k: int(v) for k, v in (line.split() for line in path.read_text().splitlines())}


def drm_fds(pids: list[int], proc: Path = Path("/proc")) -> list[Path]:
    found = []
    for pid in pids:
        try:
            for fd in (proc / str(pid) / "fd").iterdir():
                if os.readlink(fd).startswith("/dev/dri/"):
                    found.append(proc / str(pid) / "fdinfo" / fd.name)
        except OSError:
            continue  # process or descriptor gone
    return found


class Sampler(threading.Thread):
    """10 Hz samples of the scope: DRM engine time and the memory split at its highest value."""

    def __init__(self, scope: Path):
        super().__init__(daemon=True)
        self.scope, self.stop = scope, threading.Event()
        self.engines = EngineTime()
        self.lock = threading.Lock()
        self.memory = {"current": 0, "anon": 0, "file": 0, "shmem": 0}
        self.unreadable = 0

    def run(self) -> None:
        fds, rescan = [], 0.0
        while not self.stop.is_set():
            try:
                if time.monotonic() >= rescan:
                    pids = [int(p) for p in (self.scope / "product/cgroup.procs").read_text().split()]
                    fds, rescan = drm_fds(pids), time.monotonic() + FD_RESCAN_S
                infos = []
                for f in fds:
                    try:
                        if got := parse_fdinfo(f.read_text()):
                            infos.append(got)
                    except OSError:
                        self.unreadable += 1
                current = int((self.scope / "memory.current").read_text())
                stat = kv(self.scope / "memory.stat")
                with self.lock:
                    self.engines.add(infos)
                    self.memory["current"] = max(self.memory["current"], current)
                    for k in ("anon", "file", "shmem"):
                        self.memory[k] = max(self.memory[k], stat[k])
            except OSError:
                pass  # scope ending
            self.stop.wait(SAMPLE_S)

    def mark(self) -> tuple[dict[str, int], dict[str, int]]:
        """(engine totals so far, memory maxima since the last mark)."""
        with self.lock:
            memory, self.memory = self.memory, dict.fromkeys(self.memory, 0)
            return dict(self.engines.total), memory


def scope_path(unit: str) -> Path:
    got = subprocess.run(["systemctl", "--user", "show", unit, "-p", "ControlGroup", "--value"],
                         capture_output=True, text=True, check=True).stdout.strip()
    if not got:
        raise RuntimeError("the RC-SIM scope has no cgroup")
    return Path("/sys/fs/cgroup") / got.lstrip("/")


def play(p: Product, sampler: Sampler, scope: Path, index: int, tones: Path, mic: str, song: dict) -> dict:
    """Sing the song at list `index` until the product ends it; return to the list afterwards."""
    duration_s = song["audio_duration_s"]
    p.focus(index)
    cpu0 = kv(scope / "product/cpu.stat")["usage_usec"]
    engines0, _ = sampler.mark()
    t0, injector = time.monotonic(), None
    p.ok(cmd="select")
    try:
        started, active = False, {}
        while True:
            st = p.state()
            if st["load_error"]:
                return {"reason": f"load-error:{st['load_error']}"}
            if st["screen"] == "voice":
                p.ok(cmd="select")
                continue
            if st["playing"] and not started:
                started, t_play, frames0 = True, time.monotonic(), st["frames"]
                injector = audio.inject(tones, mic)
            if st["screen"] == "result":
                break
            if st["playing"]:  # microphone and audio output are dropped with the song
                active = {"mic_source": (st["mic"] or {}).get("source"), "mic_frames": (st["mic"] or {}).get("frames"),
                          "audio_backend": st["audio_backend"]}
            if time.monotonic() - t0 > duration_s + 120:
                return {"reason": "song-did-not-end"}
            time.sleep(POLL_S if started else 0.1)
        end = time.monotonic()
        engines1, memory = sampler.mark()
        cpu1 = kv(scope / "product/cpu.stat")["usage_usec"]
    finally:
        if injector is not None:
            injector.kill()
            injector.wait()
    if not started:
        return {"reason": "never-playing"}
    wall = end - t0
    rec = {
        "wall_s": round(wall, 2),
        "played_s": round(end - t_play, 2),
        "full": end - t_play >= song["notes_end_s"] - END_SLACK_S,
        "notes_end_s": song["notes_end_s"],
        "cpu_percent": round((cpu1 - cpu0) / 1e4 / wall, 1),
        "engine_busy": {k: round((v - engines0.get(k, 0)) / 1e9 / wall, 4) for k, v in engines1.items()},
        "fps": round((st["frames"] - frames0) / (end - t_play), 1),
        "scored": st["score"] is not None,
        "xruns": st["xruns"],
        "memory_max_sampled": memory,
    } | active
    for cmd in ("abort", "select", "select", "select"):
        if p.state()["screen"] == "songs":
            break
        p.send(cmd=cmd)
        time.sleep(0.5)
    if p.state()["screen"] != "songs":
        raise RuntimeError("did not return to the song list")
    return rec


def chunk(run_dir: Path, root: Path, songs: list[dict], n: int) -> dict:
    """One RC-SIM run: scan the corpus, play `songs`; returns the chunk record."""
    run_id = f"{run_dir.name}-c{n}"
    work = run_dir / f"chunk-{n}"
    work.mkdir()
    tones = tone_wav(work / "tones.wav", max(s["audio_duration_s"] for s in songs) + 60)
    cfg = rcsim.load_config()
    os.environ.update(rcsim.igpu_env(rcsim.drm_enumerate(), cfg["gpu"]["vendor"]))
    prefix = ["usn-rcsim", "run", "--lc", LC, "--run-id", run_id, "--"]
    gamescope = productrun.command("gamescope", [], SIZE)
    prefix += gamescope[: gamescope.index("--") + 1]
    display = ["--audio-driver", "Dummy", "--display-driver", "x11", "--resolution", f"{SIZE[0]}x{SIZE[1]}"]
    rec = {"chunk": n, "run_id": run_id, "songs": []}
    with productrun.NullSink("out") as out, productrun.NullSink("mic") as mic:
        os.environ.update(USN_AUDIO_DEVICE=out.name, PULSE_SINK=out.name,
                          XDG_DATA_HOME=str(work / "xdg-data"), XDG_STATE_HOME=str(work / "xdg-state"),
                          XDG_CACHE_HOME=str(work / "xdg-cache"))
        p = Product(work / "product", window=(prefix, display), audio="device",
                    extra=(f"--usn-mic=device:{mic.name}",))
        sampler = None
        try:
            t0 = time.monotonic()
            listed = p.open_songs(root)
            rec["library_entries"], rec["scan_s"] = listed["total"], round(time.monotonic() - t0, 1)
            index = {r["path"]: i for i, r in enumerate(p.rows())}
            scope = scope_path(f"usn-rcsim-{run_id}.scope")
            sampler = Sampler(scope)
            sampler.start()
            for s in songs:
                got = play(p, sampler, scope, index[Path(s["txt"]).parent.as_posix()], tones, mic.name, s)
                got |= {"id": s["id"], "audio_duration_s": s["audio_duration_s"]}
                rec["songs"].append(got)
                print(n, s["id"][:8], got.get("played_s"), got.get("cpu_percent"), got.get("fps"),
                      got.get("reason"), flush=True)
                if "reason" in got:
                    break
        except (Dead, RuntimeError, OSError, KeyError) as e:
            rec["error"] = f"{type(e).__name__}"
            print(f"chunk {n}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
        finally:
            if sampler:
                sampler.stop.set()
                sampler.join(timeout=5)
                rec["drm_pdevs"] = sorted(sampler.engines.pdevs)
                rec["fdinfo_unreadable"] = sampler.unreadable
            p.close()
    record = resolve("USN_WORK_DIR") / "runs" / run_id / "rcsim.json"
    r = json.loads(record.read_text()) if record.exists() else {}
    scope_rep = r.get("scope") or {}
    rec |= {
        "record": str(record),
        "valid": r.get("valid") is True and "error" not in rec,
        "busy": r.get("busy"),
        "profile": r.get("profile"),
        "hygiene": r.get("hygiene"),
        "memory_peak": scope_rep.get("memory_peak"),
        "oom_kill": scope_rep.get("oom_kill"),
        "index_bytes": sum(resfit.artifact_bytes(d) for d in (work / "product/cfg", work / "xdg-data") if d.is_dir()),
    }
    return rec


def complete(song: dict) -> bool:
    """Played to the end with the load of LC-1: microphone delivering and a score."""
    return bool(song.get("full") and song.get("scored") and song.get("mic_frames"))


def done_songs(chunks: list[dict]) -> set[str]:
    return {s["id"] for c in chunks if c["valid"] for s in c["songs"] if complete(s)}


def read_chunks(run_dir: Path) -> list[dict]:
    path = run_dir / "chunks.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def host_busy_share(seconds: float = 5.0) -> float:
    def read():
        v = [int(x) for x in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
        return sum(v), v[3] + v[4]

    (t0, i0) = read()
    time.sleep(seconds)
    (t1, i1) = read()
    return 1 - (i1 - i0) / (t1 - t0)


def gate_songs(manifest: Path | None) -> list[dict]:
    recs, _ = load_manifest(manifest or resolve("USN_WORK_DIR") / "manifests/corpus-v2.jsonl")
    by_id = {r["id"]: r for r in recs}
    gate = json.loads((REPO_ROOT / "docs/evidence/splits/gate-c-v1.json").read_text())
    return [by_id[i] for i in gate["ids"]]


def run(a) -> int:
    run_dir = resolve("USN_WORK_DIR") / "runs" / a.run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    root, songs = resolve("USN_CORPUS_DIR"), gate_songs(a.manifest)
    os.sched_setaffinity(0, rcsim.load_config()["scope"]["harness_cpus"])
    commit = subprocess.run(["git", "-C", str(REPO_ROOT), "describe", "--always", "--dirty", "--abbrev=12"],
                            capture_output=True, text=True, check=True).stdout.strip()
    deadline, failures, started = time.monotonic() + a.budget_s, {}, 0
    while a.max_chunks is None or started < a.max_chunks:
        chunks = read_chunks(run_dir)
        todo = [c for c in plan(songs, done_songs(chunks), a.per_chunk)
                if failures.get(c[0]["id"], 0) < VALID_ATTEMPTS_PER_RUN]
        if not todo:
            break
        # a chunk is only worth starting on a quiet host: a busy run counts nothing
        while (busy := host_busy_share()) > a.quiet and time.monotonic() < deadline:
            print(f"waiting for a quiet host (busy {busy:.0%})", flush=True)
            time.sleep(60)
        if time.monotonic() + sum(s["audio_duration_s"] for s in todo[0]) + 120 > deadline:
            print("time budget used up; run again to resume", flush=True)
            break
        n = max((c["chunk"] for c in chunks), default=0) + 1
        while (run_dir / f"chunk-{n}").exists():
            n += 1
        started += 1
        with rcsim.host_lock(a.budget_s):
            rec = chunk(run_dir, root, todo[0], n) | {"commit": commit}
        with (run_dir / "chunks.jsonl").open("a") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
        print(f"chunk {n}: valid={rec['valid']} busy={rec['busy']} peak={rec['memory_peak']}", flush=True)
        if not rec["valid"]:
            failures[todo[0][0]["id"]] = failures.get(todo[0][0]["id"], 0) + 1
    left = len(songs) - len(done_songs(read_chunks(run_dir)))
    print(f"songs left: {left}")
    return 0 if left == 0 else 3


def footprint(godot_dir: Path, engine: Path) -> dict:
    """Bytes of the release build as it exists before packaging (apparent file sizes)."""
    bin_dir = godot_dir / "bin"
    prep = bin_dir / "usn-prep-env"
    parts = {
        "engine_binary": engine.stat().st_size,
        "game_core_library": (bin_dir / "libusn_gdext.so").stat().st_size,
        "game_project": resfit.artifact_bytes(godot_dir) - resfit.artifact_bytes(bin_dir),
        "preparation_environment": resfit.artifact_bytes(prep) + (bin_dir / "usn-prep").stat().st_size,
    }
    return parts | {"total": sum(parts.values())}


def summarize(chunks: list[dict], songs: list[dict]) -> dict:
    valid = [c for c in chunks if c["valid"]]
    memory_max = 12 * 2**30
    items = [
        {"record": c["record"], "memory_max_bytes": memory_max,
         "runtime_cpu_percent": max(s["cpu_percent"] for s in c["songs"] if complete(s))}
        for c in valid if any(complete(s) for s in c["songs"])
    ]
    played = [s | {"chunk": c["chunk"]} for c in valid for s in c["songs"] if complete(s)]
    return {
        "schema": "usn.tlk8-run/0",
        "songs_gate": len(songs),
        "songs_played_full": len({s["id"] for s in played}),
        "longest_played": max(songs, key=lambda s: s["audio_duration_s"])["id"] in {s["id"] for s in played},
        "chunks": len(chunks),
        "chunks_valid": len(valid),
        "commits": sorted({c["commit"] for c in valid}),
        "resfit": resfit.evaluate({"runs": items}),
        "per_chunk": [
            {k: c.get(k) for k in ("chunk", "run_id", "profile", "valid", "busy", "memory_peak", "oom_kill",
                                   "library_entries", "scan_s", "index_bytes", "drm_pdevs")}
            | {k: (c.get("hygiene") or {}).get(k) for k in ("host_nonscope_pct", "group_nonscope_pct")}
            for c in chunks
        ],
        "per_song": played,
    }


def report(a) -> int:
    run_dir = resolve("USN_WORK_DIR") / "runs" / a.run_id
    out = summarize(read_chunks(run_dir), gate_songs(a.manifest))
    out["footprint_bytes"] = footprint(REPO_ROOT / "product/godot", Path(productrun.godot()))
    (run_dir / "summary.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("run", "report"))
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--per-chunk", type=int, default=2)
    ap.add_argument("--max-chunks", type=int, help="stop after this many chunks (resume later)")
    ap.add_argument("--budget-s", type=float, default=6900, help="stop starting chunks after this")
    ap.add_argument("--quiet", type=float, default=0.08, help="max host busy share before a chunk")
    ap.add_argument("--manifest", type=Path, help="default $USN_WORK_DIR/manifests/corpus-v2.jsonl")
    a = ap.parse_args()
    return run(a) if a.cmd == "run" else report(a)


if __name__ == "__main__":
    sys.exit(main())
