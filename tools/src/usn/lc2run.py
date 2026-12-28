# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-lc2run: background preparation against play in RC-SIM LC-2/MD2 (WP-M5-07, DR-EX14).

One chunk = one `usn-rcsim run --lc LC-2/MD2` (host lock, ballast, quota) of one product process
(nested gamescope) on a private library of one gate song (classic, the marker-bearing reference
audio of `usn.productrun` as its audio) and N further songs as plain audio files. The harness
puts the N audio files into the product's own preparation queue through the song list (the
shipped path, worker at the product's default priority, nothing suppressed), waits until the
queue is working, then plays the gate song from the list with AT-02 tones into the microphone
and measures what `usn-productrun` measures (TL-K5, TL-K7) while the queue keeps preparing.
No threshold is evaluated here; the report states figures and differences to LC-1.

Chunk record (`chunks.jsonl`): the RC-SIM record fields and calibration status (`profile`), host
samples (metrics.md 2.2), TL-K5/TL-K7 of the pass (`usn.syncrun.credit` rules), the queue timeline
(`queue_summary`), per-preparation SP-K8 (`rtf`, only for a preparation that finished inside the
play window; the rest is `in_flight`), the summed SP-K9 profile (scope memory, CPU of game and
worker, nice of the worker) and the worker priority as shipped.

Credit rules: TL-K5 of a chunk counts when its pass completed (busy or not, metrics.md 2.2 (a)).
TL-K7, SP-K8, SP-K9 count only for a chunk with a valid RC-SIM record, quiet host samples and a
queue that worked over at least `COVERED_MIN` of the play window; any other chunk stays as a
record and the song is run again (at most `ATTEMPTS` valid-or-not tries per song and run).

Order (pre-registered): the gate songs in the order of `gate-c-v1` (the songs and count of the
LC-1 run of WP-M3-02); the background songs of gate song i are the next `BG_COUNT` gate songs
in that order (wrapping).

Run (one chunk per blocking `flock` on the host lock, see the memory of the host queue):
`--load separation` (#864): the private library holds the gate song, listed last, and N classic
songs without stems instead of plain files; nothing is queued by the harness, the product starts
its own background separation on the song list (#859). `queue_ok` then means: it ran when the
gate song was chosen and that song had no stems (played from its file). `--menu-frames` records
the frame cost on the song list while the separation runs (a diagnosis option). Every chunk runs
the shipped defaults (`productrun.BYPASS_ENV` removed; a `--worker` or `--policy` arm is
diagnostic).

`with-corpus bwrap --dev-bind / / --tmpfs /tmp/.X11-unix --tmpfs /dev/input --die-with-parent --
usn-lc2run run --run NAME [--songs ID,...] [--max-chunks N]`; `usn-lc2run report --run NAME`
(lyric-free JSON). Traceability: WP-M5-07, DR-EX14, DR-AD11, DR-HW04, SP-K8, SP-K9, TL-K5, TL-K7,
TL-K8, LC-2, ADR-0018, ADR-0021, ADR-0040.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from usn import audio, dropouts, graphtrace, productrun, rcsim, syncrun
from usn.paths import PathError, fail_json, resolve

LC = "LC-2/MD2"
CONTROL_ATTEMPTS = 1  # chunks per song of a control run without a queue (#749)
BG_COUNT = 3  # the plan asks for >= 2 songs; the third keeps the queue busy over the longest song
BG_MIN = 2
COVERED_MIN = 0.95  # share of the play window in which the worker ran
ATTEMPTS = 4
POLL_S = 1.0
SETTLE_S = 20.0  # the worker has been running this long when the gate song is chosen (steady state)
TAIL_MAX_S = 420.0  # after the song: sample on until the first job is finished, at most this long
GATE_NAME = "gate"
REF_NAME = "lc2-ref.wav"
SCHEMA = "usn.lc2run/0"
CHUNKS = syncrun.CHUNKS
WORKER_NICE_SHIPPED = 19  # platform/linux.rs: nice(19) between fork and exec
# DR-EX14-priority arms (WP-M5-08): product env switch of platform/linux.rs; `cgroup` also needs
# the worker cgroup of the scope (rcsim `--worker-weight`)
POLICIES = ("nice19", "batch", "cgroup", "paused")  # paused: reference arm, upper bound
# #749 arms between "no worker" (--background 0) and "worker present" (shipped): the worker
# command (USN_PREP_CMD) is a stand-in, the queue and the in-process decode are the product's
WORKER_ARMS = (
    "shipped", "real", "late", "idle", "decode", "threads1", "capped",
)  # fmt: skip
WORKER_STUBS = {
    # queue filled, the real worker starts only when the song has ended (marker file)
    "late": 'while [ ! -e "{release}" ]; do sleep 0.2; done\nexec "{launcher}" "$@"\n',
    # a worker process that exists and does nothing (no model, no inference, no events)
    "idle": "exec sleep 86400\n",
    # the worker ends at once: only the in-process decode of each queued song runs
    "decode": "exit 1\n",
    # the shipped worker limited to one thread (its last --threads wins), the play as in `real`
    "threads1": 'exec "{launcher}" "$@" --threads 1\n',
}
# stub arms in which no worker computes the queue's songs: the queue has no result to wait for
# and the worker covers no part of the play
# arms run without the product's one-CPU limit of the worker during play (#749); `capped` is the
# shipped worker with it (the product default) and the pair of `real`
UNCAPPED_ARMS = frozenset({"real", "threads1"})
NO_WORK_ARMS = frozenset(WORKER_STUBS) - {"threads1"}
LOADS = ("prepare", "separation")
WORKER_WEIGHT = 10  # cpu.weight of the worker cgroup (default 100: ~9 % of a contended CPU)


# ---------- plan ----------


def background_ids(ids: list[str], index: int, count: int = BG_COUNT) -> list[str]:
    """The next `count` gate songs after `ids[index]`, in list order, wrapping (never itself);
    `count` 0 is the control without a queue."""
    n = len(ids)
    return [ids[(index + k) % n] for k in range(1, min(count, n - 1) + 1)]


def next_song(ids: list[str], chunks: list[dict], attempts: int = ATTEMPTS) -> str | None:
    """First gate song without an eligible chunk and with attempts left; None when done."""
    for i in ids:
        mine = [c for c in chunks if c["song_id"] == i]
        if not any(c["eligible"] for c in mine) and len(mine) < attempts:
            return i
    return None


# ---------- queue timeline ----------


def queue_label(path: str | None) -> str | None:
    """`bg-N` for a background entry of the private library (the file is `bg-N.<ext>`)."""
    m = re.match(r"bg-(\d+)(\.|$)", Path(path).name) if path else None
    return f"bg-{m.group(1)}" if m else None


def queue_summary(samples: list[dict], t0: float, t1: float) -> dict:
    """What the queue did between `t0` and `t1` (monotonic s) from 1 Hz samples
    {t, running: label|None, stage, progress, waiting, prepared: [labels]}.
    `covered`: share of the window in which a job was running; `jobs`: per label first and last
    time running (s after t0, None if before it), stage first-seen times, finish time (first
    sample where the label counts as prepared) and the progress at the window's end."""
    win = [s for s in samples if t0 <= s["t"] <= t1]
    span = max(t1 - t0, 1e-9)
    covered = 0.0
    for a, b in zip(win, win[1:], strict=False):
        if a["running"]:
            covered += b["t"] - a["t"]
    jobs: dict[str, dict] = {}
    for s in samples:
        lab = s["running"]
        if lab:
            j = jobs.setdefault(lab, {"first_s": s["t"] - t0, "stages": {}, "finished_s": None})
            j["last_s"] = s["t"] - t0
            if s["stage"]:
                j["stages"].setdefault(s["stage"], round(s["t"] - t0, 1))
            j["progress"], j["stage"] = s["progress"], s["stage"]
        for p in s["prepared"]:
            j = jobs.setdefault(p, {"first_s": None, "stages": {}, "finished_s": None})
            if j["finished_s"] is None:
                j["finished_s"] = s["t"] - t0
    for j in jobs.values():
        for k in ("first_s", "last_s", "finished_s"):
            if j.get(k) is not None:
                j[k] = round(j[k], 1)
    return {
        "window_s": round(span, 1),
        "covered": round(covered / span, 4),
        "samples": len(win),
        "max_waiting": max((s["waiting"] or 0 for s in win), default=0),
        "jobs": jobs,
    }


def stage_at(samples: list[dict], t: float) -> dict:
    """The queue's job at time `t` (last sample not after it): label, stage, progress."""
    got = [x for x in samples if x["t"] <= t]
    x = got[-1] if got else None
    return {"job": x and x["running"], "stage": x and x["stage"], "progress": x and x["progress"]}


def catalogue_events(times: list[float], t_play: float, samples: list[dict]) -> list[dict]:
    """TL-K5 events with time after play start and the queue's state then (failure catalogue)."""
    return [{"t_s": round(t - t_play, 2)} | stage_at(samples, t) for t in sorted(times)]


def preparations(summary: dict, audio_s: dict[str, float], play_s: float) -> list[dict]:
    """SP-K8 per preparation: wall time from the job's first running sample to its finish over the
    audio length. The harness samples on until the first job is finished (`TAIL_MAX_S`), so a job
    that outlasts the song is still measured; `overlap` is the share of its wall time inside the
    play window (1.0: the whole preparation ran during play). A job not finished when sampling
    ended is `in_flight` with its last stage and no RTF. 1 Hz sampling: wall is good to 1 s."""
    out = []
    for lab, j in sorted(summary["jobs"].items()):
        dur = audio_s.get(lab)
        done = j["finished_s"] is not None and j["first_s"] is not None
        rec = {"label": lab, "audio_s": dur, "finished": done, "started_s": j["first_s"],
               "stage_start_s": j["stages"]}  # fmt: skip
        if done and dur:
            wall = j["finished_s"] - j["first_s"]
            inside = min(j["finished_s"], play_s) - max(j["first_s"], 0.0)
            rec |= {"wall_s": round(wall, 1), "rtf": round(wall / dur, 3),
                    "overlap": round(max(0.0, inside) / wall, 3) if wall > 0 else None}  # fmt: skip
        else:
            rec |= {"in_flight": True, "stage": j.get("stage"), "progress": j.get("progress")}
        out.append(rec)
    return out


# ---------- host sampling of the scope ----------


class ScopeSampler(threading.Thread):
    """Memory of the scope at 10 Hz (maxima) and per process at 1 Hz: CPU ticks, RSS and nice of the
    game and of the preparation worker (the processes whose command line holds `usn_prep`)."""

    def __init__(self, scope: Path):
        super().__init__(daemon=True)
        self.scope, self.halt = scope, threading.Event()
        self.hz = os.sysconf("SC_CLK_TCK")
        self.memory = {"current": 0, "anon": 0, "file": 0, "shmem": 0}
        self.max_with_worker = 0
        self.ticks: dict[int, tuple[str, int]] = {}  # pid -> (role, cumulative ticks)
        self.rss_peak = {"game": 0, "worker": 0}
        self.nice: set[int] = set()
        self.cgroups: set[str] = (
            set()
        )  # cgroups (below the scope) the worker processes were seen in
        self.worker_seen = False
        self._next_proc = 0.0

    @staticmethod
    def role(pid: int) -> tuple[str, list[str]] | None:
        try:
            argv = (Path("/proc") / str(pid) / "cmdline").read_bytes().split(b"\0")
            stat = (Path("/proc") / str(pid) / "stat").read_text()
        except OSError:
            return None
        f = stat[stat.rindex(")") + 2 :].split()
        # f[0] state ... f[11] utime, f[12] stime, f[16] nice (fields after the command name)
        if any(b"usn_prep" in a for a in argv):
            return "worker", f
        if b"godot" in argv[0].lower() or b"Godot" in argv[0]:
            return "game", f
        return None

    def run(self) -> None:
        while not self.halt.is_set():
            try:
                cur = int((self.scope / "memory.current").read_text())
                st = rcsim._kv((self.scope / "memory.stat").read_text())
                self.memory["current"] = max(self.memory["current"], cur)
                for k in ("anon", "file", "shmem"):
                    self.memory[k] = max(self.memory[k], st.get(k, 0))
                if self.worker_seen_now:
                    self.max_with_worker = max(self.max_with_worker, cur)
                if time.monotonic() >= self._next_proc:
                    self._next_proc = time.monotonic() + 1.0
                    self._procs()
            except (OSError, ValueError):
                pass  # scope ending
            self.halt.wait(0.1)

    worker_seen_now = False

    def _procs(self) -> None:
        pids, where = [], {}
        for name in ("product", "worker", "."):  # the worker cgroup only in the cgroup arm
            try:
                got = [int(p) for p in (self.scope / name / "cgroup.procs").read_text().split()]
            except OSError:
                continue
            pids += got
            where |= dict.fromkeys(got, name)
        sums = {"game": 0, "worker": 0}
        for pid in pids:
            got = self.role(pid)
            if got is None:
                continue
            role, f = got
            self.ticks[pid] = (
                role,
                max(self.ticks.get(pid, (role, 0))[1], int(f[11]) + int(f[12])),
            )
            try:
                status = (Path("/proc") / str(pid) / "status").read_text().splitlines()
                rss = int(next(x for x in status if x.startswith("VmRSS:")).split()[1])
            except (OSError, StopIteration):
                rss = 0
            sums[role] += rss
            if role == "worker":
                self.nice.add(int(f[16]))
                self.cgroups.add(where[pid])
        self.worker_seen_now = sums["worker"] > 0
        self.worker_seen = self.worker_seen or self.worker_seen_now
        for k, v in sums.items():
            self.rss_peak[k] = max(self.rss_peak[k], v)

    def result(self) -> dict:
        cpu = {"game": 0.0, "worker": 0.0}
        for role, ticks in self.ticks.values():
            cpu[role] += ticks / self.hz
        return {
            "memory_max_sampled": dict(self.memory),
            "memory_max_with_worker": self.max_with_worker,
            "cpu_s": {k: round(v, 2) for k, v in cpu.items()},
            "rss_peak_kib": dict(self.rss_peak),
            "worker_nice": sorted(self.nice),
            "worker_cgroups": sorted(self.cgroups),
        }


class Pauser(threading.Thread):
    """Reference arm `paused`: every preparation worker process of the scope is stopped (SIGSTOP)
    while the song plays, also one that starts in between, and continued at the end (the upper
    bound of what any priority can achieve)."""

    def __init__(self, scope: Path):
        super().__init__(daemon=True)
        self.scope, self.halt, self.stopped = scope, threading.Event(), set()

    def workers(self) -> list[int]:
        return [p for p in scope_pids(self.scope) if (ScopeSampler.role(p) or ("",))[0] == "worker"]

    def run(self) -> None:
        while not self.halt.is_set():
            for pid in self.workers():
                if pid not in self.stopped:
                    try:
                        os.kill(pid, signal.SIGSTOP)
                        self.stopped.add(pid)
                    except OSError:
                        pass
            self.halt.wait(0.2)

    def release(self) -> None:
        self.halt.set()
        self.join(2)
        for pid in self.stopped:
            with contextlib.suppress(OSError):
                os.kill(pid, signal.SIGCONT)


def compaction_counts(vmstat: str) -> dict[str, int]:
    """The host's counters of `/proc/vmstat` text that show memory compaction: stalls of a thread
    that compacted for its own allocation, and pages moved. Empty where the kernel has none."""
    rows = dict(line.split() for line in vmstat.splitlines())
    keys = ("compact_stall", "pgmigrate_success")
    return {k: int(rows[k]) for k in keys if k in rows}


def read_compaction(vmstat: Path = Path("/proc/vmstat")) -> dict[str, int]:
    return compaction_counts(vmstat.read_text()) if vmstat.exists() else {}


def scope_path(unit: str) -> Path:
    cmd = ["systemctl", "--user", "show", f"{unit}.scope", "-p", "ControlGroup", "--value"]
    got = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()
    if not got:
        raise productrun.RunError("the RC-SIM scope has no cgroup")
    return Path("/sys/fs/cgroup") / got.lstrip("/")


# ---------- the chunk (inside the RC-SIM scope) ----------


def with_reference_audio(txt_bytes: bytes, audio_name: str) -> bytes:
    """The song file with every audio tag pointing to `audio_name`; separate vocals and
    instrumental tracks are dropped (the pass plays the marker reference as the whole song)."""
    out = []
    for line in txt_bytes.splitlines(keepends=True):
        tag = re.match(rb"#([A-Za-z0-9]+):", line)
        name = tag.group(1).upper() if tag else b""
        eol = line[len(line.rstrip(b"\r\n")) :] or b"\n"
        if name in (b"MP3", b"AUDIO"):
            out.append(b"#" + name + b":" + audio_name.encode() + eol)
        elif name in (b"VOCALS", b"INSTRUMENTAL"):
            continue
        else:
            out.append(line)
    return b"".join(out)


def build_library(lib: Path, gate_txt: Path, bg_audio: list[Path], marked: Path) -> list[str]:
    """Private library: the gate song's folder (txt with the marked reference audio) and the
    background songs as plain audio files `bg-N.<ext>`; returns the labels in queue order."""
    gate = lib / GATE_NAME
    shutil.copytree(gate_txt.parent, gate)
    shutil.copy(marked, gate / REF_NAME)
    copied = gate / gate_txt.name
    copied.write_bytes(with_reference_audio(gate_txt.read_bytes(), REF_NAME))
    labels = []
    for n, src in enumerate(bg_audio, 1):
        shutil.copy(src, lib / f"bg-{n}{src.suffix.lower()}")
        labels.append(f"bg-{n}")
    return labels


def songs_state(p: productrun.Product) -> dict:
    return p.state()["songs"]


def queue_sample(st: dict, now: float) -> dict:
    prep = st.get("preparation") or {}
    return {
        "t": now,
        "running": queue_label(prep.get("path")) if prep else None,
        "stage": prep.get("stage"),
        "progress": prep.get("progress"),
        "waiting": prep.get("waiting"),
        "prepared": [
            queue_label(r["path"])
            for r in st.get("rows", [])
            if r.get("prepared") and queue_label(r["path"])
        ],
    }


def open_songs(p: productrun.Product, lib: Path) -> dict:
    p.do(cmd="folder", path=str(lib))
    for c in (
        {"cmd": "navigate", "dir": "down"},
        {"cmd": "navigate", "dir": "down"},
        {"cmd": "select"},
        {"cmd": "select"},
    ):
        p.do(**c)
    deadline = time.monotonic() + 120
    while (s := songs_state(p))["status"] == "scanning" or s["rescanning"]:
        if time.monotonic() > deadline:
            raise productrun.RunError("the library scan did not finish")
        time.sleep(0.1)
    if s["status"] != "ready":
        raise productrun.RunError(f"songs: {s['status']}")
    return s


def focus(p: productrun.Product, label_or_gate: str) -> None:
    for _ in range(40):
        s = songs_state(p)
        names = [queue_label(r["path"]) or r["path"] for r in s["rows"]]
        if label_or_gate not in names:
            raise productrun.RunError("the song is not listed")
        idx = names.index(label_or_gate)
        cur = next(i for i, r in enumerate(s["rows"]) if r["focus"])
        if idx == cur:
            return
        p.do(cmd="navigate", dir="down" if idx > cur else "up")
    raise productrun.RunError("cannot focus the song")


def queue_songs(p: productrun.Product, labels: list[str]) -> None:
    """Put the plain audio files into the product's preparation queue through the song list:
    confirm opens the choice "sing now / prepare" (#828), "prepare" queues the file."""
    for lab in labels:
        focus(p, lab)
        p.do(cmd="select")
        choice = songs_state(p)["choice"]
        if not choice or choice["options"][-1] != "prepare":
            raise productrun.RunError("no prepare choice for a background song")
        p.do(cmd="navigate", dir="down")
        p.do(cmd="select")


def scope_pids(scope: Path) -> list[int]:
    out = []
    for name in ("product", "worker", "."):  # the worker cgroup only in the cgroup arm
        try:
            out += [int(p) for p in (scope / name / "cgroup.procs").read_text().split()]
        except OSError:
            continue
    return out


def separating(pids: list[int], proc: Path = Path("/proc")) -> bool:
    """A background separation of a classic song runs: a worker process with `--separate-only`
    (usn-core `stems.rs`)."""
    for pid in pids:
        try:
            argv = (proc / str(pid) / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        if b"--separate-only" in argv and any(b"usn_prep" in a or b"usn-prep" in a for a in argv):
            return True
    return False


def stem_entries(store: Path) -> int:
    """Songs whose stems the product's store holds (stems-only entries)."""
    n = 0
    for f in store.glob("[0-9a-f]*/prep.json"):
        try:
            n += json.loads(f.read_text()).get("schema") == productrun.STEMS_SCHEMA
        except (OSError, ValueError):
            continue
    return n


def separation_summary(samples: list[dict], t_play: float, t_end: float) -> dict:
    """What the background separation did, from samples {t, separating, stems}: whether it ran
    when the song was chosen, its share of the time at the song list before, how long it still
    ran during play (it must not) and how many songs got stems before the choice."""
    before = [s for s in samples if s["t"] < t_play]
    during = [s for s in samples if t_play <= s["t"] <= t_end]
    return {
        "running_at_choose": bool(before and before[-1]["separating"]),
        "running_share_before": round(sum(s["separating"] for s in before) / len(before), 4)
        if before
        else 0.0,
        "during_play_samples": sum(s["separating"] for s in during),
        "play_samples": len(during),
        "stems_at_choose": before[-1]["stems"] if before else None,
    }


def _stats(values: list[float]) -> dict:
    v = sorted(values)
    at = lambda q: round(v[min(len(v) - 1, int(q * len(v)))], 2)  # noqa: E731
    return {"n": len(v), "p50": at(0.5), "p95": at(0.95), "p99": at(0.99), "max": round(v[-1], 2)}


def menu_frames(log: dict, samples: list[dict]) -> dict:
    """Frame cost on the song list (`--usn-frame-log`), split by whether a background separation
    ran at the frame's time (`samples`: {unix_s, separating}, one per second; a frame takes the
    nearest one, frames further than 2 s from any sample are left out)."""
    songs = log.get("songs") or {}
    groups: dict[bool, list[int]] = {True: [], False: []}
    for i, t_ms in enumerate(songs.get("t_ms", [])):
        t = songs["epoch_unix_s"] + t_ms / 1000
        near = min(samples, key=lambda s: abs(s["unix_s"] - t), default=None)
        if near is not None and abs(near["unix_s"] - t) <= 2.0:
            groups[bool(near["separating"])].append(i)
    out = {}
    for name, key in (("separating", True), ("idle", False)):
        idx = groups[key]
        out[name] = (
            {
                k: _stats([songs[k][i] for i in idx])
                for k in ("interval_ms", "tick_ms", "gpu_ms", "cpu_ms")
            }
            | {"late": sum(songs["interval_ms"][i] > 1.5 * 1000 / 60 for i in idx)}
            if idx
            else None
        )
    return out


def inner(spec: dict) -> dict:
    """Runs inside the RC-SIM scope: the whole chunk; returns the lc2 part of the chunk record."""
    work = Path(spec["work"])
    work.mkdir(parents=True, exist_ok=True)
    txt = Path(spec["txt"])
    notes = productrun.song_notes(txt)
    music = productrun.song_music(
        txt.parent / productrun.fixtures.load_model(txt)["media"]["audio"]
    )
    marked = work / "marked.wav"
    productrun.write_wav(marked, productrun.add_markers(music, [s for s, _ in notes]))
    ref, _ = dropouts.read_mono(marked)
    duration = len(ref) / productrun.RATE
    lib = work / "lib"
    load = spec.get("load", "prepare")
    if load == "separation":
        labels = build_separation_library(lib, txt, [Path(p) for p in spec["bg_txts"]], marked)
    else:
        labels = build_library(lib, txt, [Path(p) for p in spec["bg_audio"]], marked)
    count = max(1, int((duration - productrun.LEAD_S) / productrun.SCORE_PERIOD_S))
    tones = work / "tones.wav"
    productrun.write_wav(
        tones, productrun.with_tail(productrun.tone_bursts(count, productrun.SCORE_PERIOD_S))
    )
    productrun.shipped_defaults()
    release = work / "worker-release"
    if (arm := spec.get("worker", "shipped")) != "shipped":
        if arm in WORKER_STUBS:
            stub = work / "worker-stub.sh"
            stub.write_text(
                WORKER_STUBS[arm].format(
                    release=release, launcher=productrun.PROJECT / "bin/usn-prep"
                )
            )
            os.environ["USN_PREP_CMD"] = f"sh {stub}"
        if arm in UNCAPPED_ARMS:
            os.environ["USN_WORKER_PLAY_CPUS"] = "all"
    if spec.get("policy", "nice19") != "nice19":
        os.environ["USN_EXPERIMENT_WORKER_POLICY"] = spec["policy"]
    os.environ["USN_MODEL_DIR"] = spec["model_dir"]
    os.environ["USN_AUDIO_TRACE"] = str(work / "audio-trace.jsonl")
    play_state = None
    scope = scope_path(spec["unit"])
    sampler = ScopeSampler(scope)
    samples: list[dict] = []
    sep: list[dict] = []  # separation load: {t, unix_s, separating, stems}, 1 Hz
    store = work / "product" / "cfg" / "prepared"
    frames_path = work / "frames.json"

    def sample_separation() -> bool:
        on = separating(scope_pids(scope))
        sep.append({"t": time.monotonic(), "unix_s": time.time(), "separating": on,
                    "stems": stem_entries(store)})  # fmt: skip
        return on

    rec_out = rec_mic = injector = None
    t_play = t_end = None
    pauser: Pauser | None = None
    with productrun.NullSink("out") as out, productrun.NullSink("mic") as mic:
        try:
            rec_out, rec_mic = productrun.Recorder(out.name), productrun.Recorder(mic.name)
            flags = [
                f"--usn-mic=device:{mic.name}",
                f"--usn-present-trace={work / 'product-trace.jsonl'}",
                f"--usn-capture-log={work / 'capture.jsonl'}",
            ]
            if spec.get("menu_frames"):
                flags.append(f"--usn-frame-log={frames_path}")
            with productrun.Product(work / "product", "gamescope", out.name, flags) as p:
                listed = open_songs(p, lib)
                sampler.start()
                if load == "separation":
                    # the product queues the separations itself once the list is on show (#859)
                    if listed["separation_model_missing"]:
                        raise productrun.RunError("the separation model is missing")
                    deadline = time.monotonic() + 120
                    while not sample_separation():
                        if time.monotonic() > deadline:
                            raise productrun.RunError("the background separation did not start")
                        time.sleep(0.2)
                else:
                    # the queue: the first is prepared at once, the rest wait
                    queue_songs(p, labels)
                deadline = time.monotonic() + 120
                # no background song (control chunk, #749): nothing to wait for, same settle time
                while (
                    load == "prepare"
                    and labels
                    and arm != "decode"
                    and not songs_state(p).get("preparation")
                ):
                    if time.monotonic() > deadline:
                        raise productrun.RunError("the queue did not start working")
                    time.sleep(0.2)
                t_work = time.monotonic()
                samples.append(queue_sample(songs_state(p), t_work))
                while time.monotonic() - t_work < spec["settle_s"]:  # the worker settles
                    time.sleep(POLL_S)
                    samples.append(queue_sample(songs_state(p), time.monotonic()))
                    sample_separation()
                sample_separation()
                focus(p, GATE_NAME)
                t_sel = time.monotonic()
                p.do(cmd="select")
                while True:
                    st = p.state()
                    now = time.monotonic()
                    if st["load_error"]:
                        raise productrun.RunError(f"load-error:{st['load_error']}")
                    if st["screen"] == "voice":
                        p.do(cmd="select")
                    if st["playing"] and t_play is None:
                        t_play = now
                        play_state = {
                            "stems": bool(st["song"] and st["song"]["stems"]),
                            "song_vocals": st["song_vocals"],
                            "voice_level": st["voice_level"],
                        }
                        if spec.get("policy") == "paused":
                            pauser = Pauser(scope)
                            pauser.start()
                        injector = audio.inject(tones, mic.name)
                    if t_play is not None:
                        samples.append(queue_sample(st["songs"], now))
                        sample_separation()
                    if t_play is not None and not st["playing"]:
                        t_end = now
                        if pauser is not None:
                            pauser.release()
                        release.touch()  # arm `late`: the worker may start now
                        break
                    if now - t_sel > duration + 120:
                        raise productrun.RunError("the song did not end")
                    time.sleep(POLL_S if t_play else 0.2)
                if injector is not None and injector.poll() is None:
                    injector.kill()
                    injector.wait()
                for r in (rec_out, rec_mic):
                    r.halt()  # the recordings end with the song; the queue is sampled on
                while True:
                    final = queue_sample(songs_state(p), time.monotonic())
                    samples.append(final)
                    # arms with a stand-in worker prepare nothing: no wait for a result
                    done = (
                        load == "separation"  # nothing is queued to wait for
                        or not labels
                        or arm in NO_WORK_ARMS
                        or labels[0] in final["prepared"]
                    )
                    if done or time.monotonic() - t_end > TAIL_MAX_S:
                        break
                    time.sleep(POLL_S)
                prepared = prepared_records(work / "product" / "cfg" / "prepared")
        finally:
            if pauser is not None:
                pauser.release()  # never leave a stopped worker behind
            sampler.halt.set()
            if injector is not None and injector.poll() is None:
                injector.kill()
                injector.wait()
            for r in (rec_out, rec_mic):
                if r is not None:
                    r.halt()
    got_out, got_mic = rec_out.result(), rec_mic.result()
    capture = work / "capture.jsonl"
    played_ref = None
    if play_state["stems"]:
        played_ref = productrun.stem_reference(
            work / "product" / "cfg" / "prepared",
            play_state["song_vocals"],
            play_state["voice_level"],
        )
    res = productrun.analyse_song(
        ref, notes, *got_out, *got_mic,
        (work / "product" / "events.jsonl").read_text(),
        (work / "product-trace.jsonl").read_text(),
        capture.read_text() if capture.exists() else None,
        played_ref=played_ref,
    )  # fmt: skip
    res |= {"sync_song": False, "recorder_realtime": rec_out.realtime and rec_mic.realtime}
    summary = queue_summary(samples, t_play, t_end)
    audio_s = {lab: spec["bg_audio_s"][i] for i, lab in enumerate(labels)}
    extra = {}
    if load == "separation":
        extra["separation"] = separation_summary(sep, t_play, t_end) | {
            "stems_at_end": stem_entries(store)
        }
    if spec.get("menu_frames"):
        if not frames_path.exists():
            raise productrun.RunError("the product wrote no frame log")
        extra["menu_frames"] = menu_frames(json.loads(frames_path.read_text()), sep)
    return extra | {
        "load": load,
        "pass": res,
        "play_s": round(t_end - t_play, 2),
        "gate_audio_s": round(duration, 2),
        "queue": summary,
        "preparations": preparations(summary, audio_s, t_end - t_play),
        "tl_k5_events": catalogue_events(res["tl_k5"]["event_times_s"], t_play, samples),
        "prepared_records": prepared,
        "scope_sampler": sampler.result(),
        "bg_count": len(labels),
        "worker_nice_shipped": WORKER_NICE_SHIPPED,
        "policy": spec.get("policy", "nice19"),
        "play_path": "stems" if play_state["stems"] else "file",
        "worker": arm,
        "settle_s": spec["settle_s"],
    }


def classic_only(txt_bytes: bytes) -> bytes:
    """The song file without its own stem tags: the product has to make the stems itself."""
    return b"".join(
        ln
        for ln in txt_bytes.splitlines(keepends=True)
        if not re.match(rb"#(VOCALS|INSTRUMENTAL):", ln, re.IGNORECASE)
    )


def build_separation_library(
    lib: Path, gate_txt: Path, bg_txts: list[Path], marked: Path
) -> list[str]:
    """Private library of the separation load: the gate song as `build_library` makes it, but
    listed last (artist `zzzz`, so no separation takes it first), and classic songs `bg-N/`
    without stems (chart and audio only)."""
    build_library(lib, gate_txt, [], marked)
    gate = lib / GATE_NAME / gate_txt.name
    lines = [
        b"#ARTIST:zzzz\n" if ln.upper().startswith(b"#ARTIST:") else ln
        for ln in gate.read_bytes().splitlines(keepends=True)
    ]
    gate.write_bytes(b"".join(lines))
    labels = []
    for n, txt in enumerate(bg_txts, 1):
        folder = lib / f"bg-{n}"
        folder.mkdir()
        (folder / txt.name).write_bytes(classic_only(txt.read_bytes()))
        audio_name = productrun.fixtures.load_model(txt)["media"]["audio"]
        (folder / audio_name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(txt.parent / audio_name, folder / audio_name)
        labels.append(f"bg-{n}")
    return labels


def prepared_records(root: Path) -> list[dict]:
    """Per prepared result: duration and the separation stage as the worker recorded them."""
    out = []
    for f in sorted(root.glob("*/prep.json")) if root.is_dir() else []:
        try:
            rec = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        stages = rec.get("stages", {})
        out.append({"audio_s": rec.get("duration_s"), "separation": stages.get("separate", {}),
                    "lyrics_source": stages.get("lyrics", {}).get("source")})  # fmt: skip
    return out


# ---------- the run (outside the scope) ----------


def command(spec_path: Path) -> list[str]:
    return [
        "bwrap", "--dev-bind", "/", "/", "--tmpfs", "/tmp/.X11-unix", "--tmpfs", "/dev/input", "--",
        sys.executable, "-m", "usn.lc2run", "inner", "--spec", str(spec_path),
    ]  # fmt: skip


def credit(
    song_id: str,
    bg_ids: list[str],
    rec: dict,
    lc2: dict | None,
    samples: list[dict],
    cfg: dict,
    arm: dict | None = None,
) -> dict:
    """Chunk record from the RC-SIM record, the inner result and the host samples."""
    report = (
        {"run_id": rec["run_id"], "commit": productrun.commit(), "songs": [lc2["pass"]]}
        if lc2
        else None
    )
    base = syncrun.credit(song_id, "lc2", rec, report, samples, cfg)
    covered = lc2["queue"]["covered"] if lc2 else 0.0
    worker = (arm or {}).get("worker", "shipped")
    stand_in = worker in NO_WORK_ARMS  # no worker covers the play (by design)
    queue_ok = bool(lc2) and (stand_in or covered >= COVERED_MIN) and lc2["bg_count"] >= BG_MIN
    if lc2 and lc2.get("load") == "separation":
        # queued and running when the song was chosen, and the song itself had no stems
        queue_ok = lc2["separation"]["running_at_choose"] and lc2["play_path"] == "file"
    eligible = bool(base["eligible_k7"]) and queue_ok
    nice = (lc2 or {}).get("scope_sampler", {}).get("worker_nice", [])
    return (
        base
        | (arm or {})
        | {
            "schema": SCHEMA,
            "lc": LC,
            "profile": rec["profile"],
            "bg_ids": bg_ids,
            "k7_q": syncrun.k7_q_pass(lc2["pass"]) if lc2 and "tl_k7" in lc2["pass"] else None,
            "queue_ok": queue_ok,
            "eligible": eligible,
            "eligible_k5_lc2": bool(base["eligible_k5"]) and queue_ok,
            "worker_nice_observed": nice,
            "record": str(Path(rec["run_dir"]) / "rcsim.json"),
            "scope": {
                k: (rec.get("scope") or {}).get(k)
                for k in (
                    "memory_peak",
                    "oom_kill",
                    "cpu_usage_s",
                    "ballast_cpu_s",
                    "nr_throttled",
                    "product_wall_s",
                )
            },
            "lc2": lc2 and {k: v for k, v in lc2.items() if k != "pass"},
            "pass_summary": lc2
            and {k: lc2["pass"].get(k) for k in ("completed", "recorder_realtime")},
        }
    )


def one_chunk(
    work: Path,
    rdir: Path,
    run: str,
    n: int,
    song_id: str,
    spec_in: dict,
    cfg: dict,
    wait_lock: float,
    keep_traces: bool = False,
    arm: dict | None = None,
    graph_trace: bool = False,
) -> dict:
    arm = arm or {"policy": "nice19", "ballast": True}
    chunk_id = f"{run}-{n:04d}-{int(time.time())}"
    unit = f"usn-rcsim-{chunk_id}"
    cdir = rdir / chunk_id
    cdir.mkdir()
    spec = spec_in | {
        "work": str(cdir / "work"),
        "unit": unit,
        "policy": arm["policy"],
        "worker": arm.get("worker", "shipped"),
    }
    spec_path = cdir / "spec.json"
    spec_path.write_text(json.dumps(spec))
    with rcsim.host_lock(wait_lock):
        sampler = syncrun.Sampler(cfg["hygiene"]["group_cpus"], syncrun.scope_cpu_reader(unit))
        sampler.start()
        graph = graphtrace.record(cdir) if graph_trace else contextlib.nullcontext()
        # the profiler runs outside the scope (it is not part of the product); the host samples
        # end before its trace is reduced
        with graph:
            before = read_compaction()
            try:
                rec = rcsim.run(
                    cfg,
                    LC,
                    command(spec_path),
                    work,
                    run_id=chunk_id,
                    capture=True,
                    ballast=arm["ballast"],
                    worker_weight=WORKER_WEIGHT if arm["policy"] == "cgroup" else None,
                    wait_lock=wait_lock,
                )
            finally:
                samples = sampler.finish()
                after = read_compaction()
    out = Path(rec["run_dir"]) / "stdout.txt"
    lc2 = parse_inner(out)
    c = credit(song_id, spec_in["bg_ids"], rec, lc2, samples, cfg, arm)
    c["run_id"] = chunk_id
    c["samples"] = samples
    # host-wide over the chunk: a compaction moves the game's pages whoever asks for it (#749)
    c["compaction"] = {k: after[k] - before[k] for k in before if k in after}
    if lc2 is not None:  # lib copies and recordings are not kept; the logs of a failed chunk are
        if keep_traces:  # timing records only (no lyrics, no audio); display analysis can be redone
            keep = cdir / "traces"
            keep.mkdir()
            for src in (
                cdir / "work" / "product-trace.jsonl",
                cdir / "work" / "product" / "events.jsonl",
                cdir / "work" / "audio-trace.jsonl",
                cdir / "work" / "capture.jsonl",
                cdir / graphtrace.NAME,
            ):
                if src.exists():
                    shutil.copy2(src, keep / src.name)
        (cdir / graphtrace.NAME).unlink(missing_ok=True)  # the copy in traces/ is the kept one
        shutil.rmtree(cdir / "work", ignore_errors=True)
    return c


def parse_inner(path: Path, schema: str = "usn.lc2run-inner/0") -> dict | None:
    """The result line of the inner process in the scope's stdout; None without one or on error."""
    try:
        for line in reversed(path.read_text(encoding="utf-8").splitlines()):
            if line.startswith("{"):
                r = json.loads(line)
                if r.get("schema") == schema:
                    return r.get("result")
    except (OSError, ValueError):
        pass
    return None


def inner_main(a: argparse.Namespace) -> int:
    spec = json.loads(Path(a.spec).read_text())
    try:
        res = inner(spec)
        print(json.dumps({"schema": "usn.lc2run-inner/0", "result": res}))
        return 0
    except (
        productrun.RunError,
        subprocess.SubprocessError,
        ValueError,
        OSError,
        StopIteration,
    ) as e:
        why = str(e) if isinstance(e, productrun.RunError) else type(e).__name__
        print(json.dumps({"schema": "usn.lc2run-inner/0", "error": why}))
        return 1


def model_dir(rdir: Path) -> Path:
    """Preparation models installed once per run from USN_MODEL_DIR (hash-checked), as for LC-0."""
    dst = rdir / "models"
    if not dst.is_dir():
        prep = str(productrun.PROJECT / "bin" / "usn-prep")
        src = str(resolve("USN_MODEL_DIR"))
        subprocess.run([prep, "install-models", "--from", src, "--model-dir", str(dst)], check=True)
    return dst


def load_manifest_rows(manifest: Path, ids: list[str]) -> dict[str, dict]:
    from usn.corpus import load_manifest

    recs, _ = load_manifest(manifest)
    by = {r["id"]: r for r in recs}
    return {i: by[i] for i in ids}


def run_main(a: argparse.Namespace) -> int:
    work = resolve("USN_WORK_DIR")
    root = resolve("USN_CORPUS_DIR")
    rdir = work / "runs" / a.run
    rdir.mkdir(parents=True, exist_ok=True)
    all_ids = syncrun.gate_ids()
    ids = syncrun.select_ids(all_ids, a.songs)
    rows = load_manifest_rows(work / "manifests" / "corpus-v2.jsonl", all_ids)
    if a.graph_trace and not (a.keep_traces and graphtrace.available()):
        print(json.dumps({"stopped": "--graph-trace needs --keep-traces and pw-profiler"}))
        return 2
    cfg = rcsim.load_config()
    models = model_dir(rdir)
    deadline = time.monotonic() + a.budget_min * 60
    started = 0
    while time.monotonic() < deadline and (a.max_chunks is None or started < a.max_chunks):
        chunks = syncrun.load_chunks(rdir)
        if any(c.get("load", "prepare") != a.load for c in chunks):
            print(json.dumps({"stopped": "this run holds chunks of the other --load"}))
            return 2
        # a control chunk never has queue credit: its tries are the counted passes, not eligibility
        song_id = next_song(ids, chunks, CONTROL_ATTEMPTS if a.background == 0 else ATTEMPTS)
        if song_id is None:
            print(json.dumps({"done": True, "chunks": len(chunks)}))
            return 0
        if not a.skip_quiet_check and a.min_quiet and not syncrun.quiet(cfg, a.min_quiet):
            print(json.dumps({"stopped": "host not quiet", "chunks": len(chunks)}))
            return 3
        bg = background_ids(all_ids, all_ids.index(song_id), a.background)
        spec = {
            "txt": str(root / rows[song_id]["txt"]),
            "bg_ids": [b[:8] for b in bg],
            "bg_audio": [str(root / rows[b]["audio"]) for b in bg],
            "bg_audio_s": [rows[b]["audio_duration_s"] for b in bg],
            "bg_txts": [str(root / rows[b]["txt"]) for b in bg],
            "load": a.load,
            "menu_frames": a.menu_frames,
            "model_dir": str(models),
            "settle_s": a.settle_s,
        }
        try:
            arm = {"policy": a.policy, "ballast": a.ballast, "worker": a.worker, "load": a.load}
            rec = one_chunk(
                work,
                rdir,
                a.run,
                len(chunks),
                song_id,
                spec,
                cfg,
                a.wait_lock,
                a.keep_traces,
                arm,
                a.graph_trace,
            )
        except rcsim.LockTimeout as e:
            print(json.dumps({"stopped": str(e), "chunks": len(chunks)}))
            return 4
        started += 1
        syncrun.append_chunk(rdir, rec)
        print(
            json.dumps(
                {
                    k: rec[k]
                    for k in (
                        "run_id",
                        "song_id",
                        "eligible",
                        "eligible_k5_lc2",
                        "queue_ok",
                        "hygiene_ok",
                        "events",
                    )
                }
            ),
            flush=True,
        )
    return 0


def status_main(a: argparse.Namespace) -> int:
    chunks = syncrun.load_chunks(resolve("USN_WORK_DIR") / "runs" / a.run)
    print(
        json.dumps(
            {
                "chunks": len(chunks),
                "songs_eligible": sorted({c["song_id"][:8] for c in chunks if c["eligible"]}),
            }
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-lc2run", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--run", required=True)
    r.add_argument("--songs", help="comma-separated id prefixes of the gate list (default all)")
    r.add_argument("--budget-min", type=float, default=100.0)
    r.add_argument(
        "--max-chunks",
        type=int,
        help="stop after this many chunks (a caller that holds the host lock per chunk)",
    )
    r.add_argument(
        "--settle-s",
        type=float,
        default=SETTLE_S,
        help="s the worker runs before the song is chosen",
    )
    r.add_argument("--policy", choices=POLICIES, default="nice19", help="worker priority arm")
    r.add_argument(
        "--ballast", action=argparse.BooleanOptionalAction, default=True, help="RC-SIM ballast"
    )
    r.add_argument(
        "--worker",
        choices=WORKER_ARMS,
        default="shipped",
        help="worker stand-in (#749): late = starts after the song, idle = does nothing, "
        "decode = ends at once (only the in-process decode runs); "
        "threads1 = the shipped worker with --threads 1; capped = the shipped worker with the "
        "one-CPU limit during play (the product default), real = the shipped worker "
        "without the limit (the pair of the other arms)",
    )
    r.add_argument(
        "--graph-trace",
        action="store_true",
        help="record the PipeWire graph of each chunk (pw-profiler, outside the scope; #749) "
        "as traces/graph.jsonl; needs --keep-traces",
    )
    r.add_argument(
        "--load",
        choices=LOADS,
        default="prepare",
        help="what runs in the background: prepare = the queued plain files; separation = the "
        "product's own stem separation of classic songs without stems (#864)",
    )
    r.add_argument(
        "--menu-frames",
        action="store_true",
        help="record the frame cost on the song list (--usn-frame-log: diagnosis run)",
    )
    r.add_argument("--wait-lock", type=float, default=3600.0)
    r.add_argument(
        "--min-quiet", type=float, default=10.0, help="s of host sampling before a chunk (0: off)"
    )
    r.add_argument("--skip-quiet-check", action="store_true")
    r.add_argument(
        "--background",
        type=int,
        default=BG_COUNT,
        help="background songs per chunk; 0 = control chunk without a queue (TL-K5 cause, #749)",
    )
    r.add_argument(
        "--keep-traces",
        action="store_true",
        help="keep product-trace.jsonl and events.jsonl of each chunk (TL-K7 display, #750)",
    )
    s = sub.add_parser("status")
    s.add_argument("--run", required=True)
    i = sub.add_parser("inner")
    i.add_argument("--spec", required=True)
    rep = sub.add_parser("report")
    rep.add_argument("--run", required=True, action="append")
    rep.add_argument("--lc1", type=Path, help="ac-p2-sync.json (default: the file of the repo)")
    rep.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "run" and a.load == "separation":
        if a.worker != "shipped" or a.policy != "nice19":
            ap.error("--load separation runs the shipped worker (--worker, --policy not allowed)")
        if a.background < BG_MIN:
            ap.error(f"--load separation needs --background {BG_MIN} or more")
    try:
        if a.cmd == "inner":
            return inner_main(a)
        if a.cmd == "run":
            return run_main(a)
        if a.cmd == "status":
            return status_main(a)
        from usn import lc2report

        return lc2report.main_report(a)
    except PathError as e:
        return fail_json(e)


if __name__ == "__main__":
    sys.exit(main())
