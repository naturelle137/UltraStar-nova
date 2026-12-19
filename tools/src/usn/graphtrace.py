# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""PipeWire graph trace of a chunk (#749): where an audio cycle is lost.

`record` runs `pw-profiler` for the length of a block and reduces its output to one JSON line per
graph cycle of a driver that has followers. Times are CLOCK_MONOTONIC like the product's audio
trace: `t` is the cycle's scheduled time in ns; every other time is in microseconds after `t`.
`d` driver node, `q` quantum in frames, `x` the driver's xrun counter, `s`/`a`/`f` signal, awake
and finish of the driver, `n` one `[name, signal, awake, finish, status, xruns]` per follower
(a follower is signalled when its inputs are ready, awake when its process runs, finished when it
has delivered). Node names only; no audio.

`python -m usn.graphtrace TRACES_DIR` prints, for every gap and xrun of the product's audio trace,
the graph cycles around it.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import shutil
import signal
import subprocess
from collections.abc import Iterable, Iterator
from pathlib import Path

RAW_NAME = "graph-raw.jsonl"
NAME = "graph.jsonl"
AUDIO_NAME = "audio-trace.jsonl"
FAULTS = ("gap", "stamp", "server")
BEFORE_NS, AFTER_NS = 40_000_000, 10_000_000


def _us(ns: int, t: int) -> int:
    return (ns - t) // 1000


def cycles(lines: Iterable[str]) -> Iterator[dict]:
    """The cycles in the JSON that `pw-profiler -J` writes (one object per line, `info` first).
    A line cut off by the end of the recording and cycles without a follower are dropped."""
    cur: dict | None = None
    for line in lines:
        line = line.strip().removeprefix("[").rstrip(",")
        try:
            o = json.loads(line)
            kind = o["type"]
            if kind == "info":
                if cur and cur.get("n"):
                    yield cur
                cur = None
            elif kind == "clock":
                cur = {"t": o["nsec"], "d": "", "q": o["duration"], "x": o["xrun"], "n": []}
            elif cur is not None and kind == "driver":
                t = cur["t"]
                cur["d"] = o["name"]
                cur |= {k: _us(o[key], t) for k, key in
                        (("s", "signal"), ("a", "awake"), ("f", "finish"))}  # fmt: skip
            elif cur is not None and kind == "follower":
                t = cur["t"]
                times = [_us(o[key], t) for key in ("signal", "awake", "finish")]
                cur["n"].append([o["name"], *times, o["status"], o["xrun_count"]])
        except (ValueError, KeyError, TypeError):
            continue
    if cur and cur.get("n"):
        yield cur


def reduce(raw: Path, out: Path) -> int:
    count = 0
    with raw.open(encoding="utf-8", errors="replace") as src, out.open("w") as dst:
        for c in cycles(src):
            dst.write(json.dumps(c, separators=(",", ":")) + "\n")
            count += 1
    return count


def available() -> bool:
    return shutil.which("pw-profiler") is not None


@contextlib.contextmanager
def record(out_dir: Path) -> Iterator[None]:
    """Trace the graph while the block runs; writes `out_dir/graph.jsonl`. Raises when the
    profiler delivered no cycle: a chunk that asked for a graph trace does not run without one."""
    raw = out_dir / RAW_NAME
    with raw.open("wb") as f:
        p = subprocess.Popen(["pw-profiler", "-J"], stdout=f, stderr=subprocess.DEVNULL)
        try:
            yield
        finally:
            p.send_signal(signal.SIGINT)  # ends cleanly: the buffered output is written
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
    count = reduce(raw, out_dir / NAME)
    raw.unlink()
    if not count:
        raise RuntimeError("pw-profiler recorded no graph cycle")


def around(graph: Iterable[dict], times_ns: list[int]) -> list[list[dict]]:
    """Per time the cycles from `BEFORE_NS` before it to `AFTER_NS` after it."""
    found: list[list[dict]] = [[] for _ in times_ns]
    for c in graph:
        for i, t in enumerate(times_ns):
            if t - BEFORE_NS <= c["t"] <= t + AFTER_NS:
                found[i].append(c)
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.graphtrace")
    ap.add_argument("traces", type=Path, help="directory with graph.jsonl and audio-trace.jsonl")
    d = ap.parse_args(argv).traces
    rows = [json.loads(x) for x in (d / AUDIO_NAME).read_text().splitlines()]
    faults = [r for r in rows if r["kind"] in FAULTS]
    opened = min((r["t_ns"] for r in rows if r["kind"] == "open"), default=0)
    with (d / NAME).open() as f:
        near = around((json.loads(x) for x in f), [r["t_ns"] for r in faults])
    for r, cs in zip(faults, near, strict=True):
        side = "capture" if r["input"] else "output"
        print(f"## {r['kind']} {side} at {(r['t_ns'] - opened) / 1e9:.3f} s")
        for c in cs:
            print(json.dumps({"dt_us": (c["t"] - r["t_ns"]) // 1000} | c, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
