# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.chunkrun: DR-EX15 spike tooling, chunked vocal reduction + pitch contour with headroom log.

Feeds a synthetic stereo song in chunks with overlap and context through `usn.vocalcut` and
`usn.contour`, compares the stitched result with the whole-file result and writes a chunk and
playback log that `usn.headroom` (SP-K10) accepts. Processing times come from an injected
simulated clock (`SimClock` plus a cost callable), never from the host. Spike tooling only
(SR-PR6, DR-AD13): no incremental stage contract, no orchestrator change, no statement about
real-time capability; existing modules are reused unchanged. Traceability: DR-EX15, ML-F12,
SP-A5.2, SP-K10, DR-IF04.

Run: `python -m usn.chunkrun [--chunk-s S] [--overlap-s S] [--context-s S] [--variant centre|mask]
[--rtf X] [--out DIR]`; DIR under USN_WORK_DIR (default `$USN_WORK_DIR/chunkrun`). Writes
`report.json` and `headroom-log.json` (check with `python -m usn.headroom`), prints the report.

Chunking (arguments, all in seconds, snapped up to whole contour hops): chunk core [a, b) of
`chunk_s`; `overlap_s` is shared with each neighbour (half on each side of a boundary);
`context_s` is extra audio on both sides, processed and then discarded. A chunk processes
[a - overlap/2 - context, b + overlap/2 + context) clipped to the song.

Report (`usn.chunkrun/1`): difference of stitched to whole-file result for `samples` (vocal
estimate), `frames` and `notes`, each with `interior` and `boundary` kept separate.

Prototype assumptions (choices the specs leave open, not decisions):
  P-1 Sample rate must equal the contour analysis rate (22.05 kHz) so that chunk starts, all
      multiples of the contour hop (256), keep the frame grid of the whole file.
  P-2 Samples: the stitched vocal estimate crossfades linearly over each overlap; no overlap is a
      hard cut. Frames: frame g (time g*hop) belongs to the chunk whose core holds it (the last
      chunk also owns the frame at the song end), so every frame exists once: no gap, no duplicate.
      Notes: a note belongs to the chunk that owns its first frame; boundary-crossing notes are
      not merged or cut.
  P-3 Boundary region = within overlap/2 + context (at least one hop) of a chunk boundary.
  P-4 A note matches a whole-file note when pitch is equal and the starts differ by at most
      NOTE_TOL_FRAMES hops; a frame f0 is compared in cents where both are voiced.
  P-5 Contour runs per chunk on the mono vocal estimate of the window (16-bit rounded); a window
      shorter than MIN_WINDOW samples is extended backwards (still hop aligned); a song shorter
      than that is an error.
  P-6 Log: chunk entries are the cores (tile time from 0, as headroom requires), processed one
      after the other on a single simulated worker. Playback starts when chunk 0 is done
      (`play_start_t`, overridable) at position 0 and runs to the song end without pause; no
      dropouts; `rc_stamp` absent and `calibrated` false (so headroom gives no verdict here).
  P-7 Cost model: `cost(index, start_s, end_s)` seconds per chunk; default `rtf * duration`.
  P-8 Synthetic song: sine notes with one overtone panned centre (the "voice") over an anti-phase
      tone (the "accompaniment"); silence between notes; no randomness.
Tooling only: no maturity credit, no product-stack choice (DR-AD01), no corpus, no measured run.
"""

import argparse
import json
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

import numpy as np

from usn import contour, vocalcut
from usn.paths import PathError, fail_json, resolve

SCHEMA = "usn.chunkrun/1"
RATE = contour.PARAMS["sample_rate"]
HOP = contour.PARAMS["hop_length"]
MIN_WINDOW = contour.PARAMS["frame_length"]
NOTE_TOL_FRAMES = 2
CENT_LIMIT = 50.0


class ChunkError(ValueError):
    pass


class SimClock:
    """Injected simulated clock (seconds); only `advance` moves it."""

    def __init__(self, t: float = 0.0):
        self.t = float(t)

    def now(self) -> float:
        return self.t

    def advance(self, dt: float) -> None:
        if dt < 0:
            raise ChunkError("clock cannot run backwards")
        self.t += dt


def _snap(seconds: float) -> int:
    if seconds < 0:
        raise ChunkError("durations must not be negative")
    return -(-round(seconds * RATE) // HOP) * HOP


def synth_song(notes: list[tuple[float, float, int]], total_s: float) -> np.ndarray:
    """(start_s, duration_s, midi) notes -> 2 x frames float in [-1, 1] at RATE (P-8)."""
    n = round(total_s * RATE)
    t = np.arange(n) / RATE
    voice, acc = np.zeros(n), 0.2 * np.sin(2 * np.pi * 110.0 * t)
    for start, dur, midi in notes:
        i, j = round(start * RATE), min(n, round((start + dur) * RATE))
        f = 440.0 * 2 ** ((midi - 69) / 12)
        tt = t[i:j]
        env = np.minimum(1.0, np.minimum(tt - tt[0], tt[-1] - tt) / 0.02) if j > i else 0
        voice[i:j] = env * (0.4 * np.sin(2 * np.pi * f * tt) + 0.1 * np.sin(4 * np.pi * f * tt))
    return np.stack([voice + acc, voice - acc])


def plan(total: int, chunk: int, overlap: int, context: int) -> list[dict]:
    """Chunk cores and processing windows in samples; cores tile [0, total)."""
    if chunk <= 0:
        raise ChunkError("chunk_s must be positive")
    if total < MIN_WINDOW:
        raise ChunkError(f"song shorter than {MIN_WINDOW} samples")
    h, out = overlap // 2, []
    for a in range(0, total, chunk):
        b = min(a + chunk, total)
        ws = max(0, a - h - context)
        we = min(total, b + h + context)
        ws = min(ws, (total - MIN_WINDOW) // HOP * HOP) if we - ws < MIN_WINDOW else ws
        out.append({"a": a, "b": b, "ws": ws, "we": we, "last": b == total})
    return out


def _weights(c: dict, h: int, first: bool) -> np.ndarray:
    w = np.ones(c["we"] - c["ws"])
    ramp = (np.arange(2 * h) + 0.5) / (2 * h) if h else np.zeros(0)
    if h and not first:
        w[: c["a"] - h - c["ws"]] = 0.0
        w[c["a"] - h - c["ws"] : c["a"] + h - c["ws"]] = ramp
    elif not first:
        w[: c["a"] - c["ws"]] = 0.0
    if not c["last"]:
        r = c["b"] - h - c["ws"]
        w[r + 2 * h :] = 0.0
        if h:
            w[r : r + 2 * h] = 1 - ramp
    return w


def _mono_wav(path: Path, voc: np.ndarray) -> Path:
    path.write_bytes(vocalcut.wav_bytes(voc[:1], RATE))
    return path


def _clock_log(cores, clock: SimClock, cost: Callable, play_start_t: float | None) -> dict:
    chunks = []
    for i, c in enumerate(cores):
        s, e = c["a"] / RATE, c["b"] / RATE
        t0 = clock.now()
        clock.advance(cost(i, s, e))
        chunks.append({"start_s": s, "end_s": e, "started_t": t0, "done_t": clock.now()})
    total = cores[-1]["b"] / RATE
    t0 = chunks[0]["done_t"] if play_start_t is None else play_start_t
    playback = [
        {"t": t0, "event": "start", "pos_s": 0},
        {"t": t0 + total, "event": "end"},
    ]
    return {
        "calibrated": False,
        "songs": [{"id": "synthetic", "chunks": chunks, "playback": playback, "dropouts": []}],
    }


def process(x: np.ndarray, variant: str, cores: list[dict], work: Path) -> tuple[dict, np.ndarray]:
    """Run every chunk window; -> (frames/notes by owner, stitched vocal estimate)."""
    n = x.shape[1]
    h = (cores[0].get("overlap", 0)) // 2
    acc, wsum = np.zeros(n), np.zeros(n)
    frames: dict[int, dict] = {}
    notes: list[dict] = []
    for i, c in enumerate(cores):
        _, voc = vocalcut.separate(x[:, c["ws"] : c["we"]], variant)
        w = _weights(c, h, c["a"] == 0)
        acc[c["ws"] : c["we"]] += w * voc[0]
        wsum[c["ws"] : c["we"]] += w
        res = contour.contour(_mono_wav(work / f"chunk{i}.wav", voc))
        base = c["ws"] // HOP
        hi = c["b"] + 1 if c["last"] else c["b"]
        for k, f in enumerate(res["frames"]):
            if c["a"] <= (base + k) * HOP < hi:
                frames[base + k] = f
        for nt in res["notes"]:
            first = round((c["ws"] / RATE + nt["start_s"]) * RATE / HOP)
            if c["a"] <= first * HOP < hi:
                notes.append({**nt, "start_s": first * HOP / RATE})
    return {"frames": frames, "notes": notes}, acc / np.maximum(wsum, 1e-12)


def _pitch_cents(a, b) -> float:
    return abs(1200 * float(np.log2(a / b)))


def compare(
    whole: dict,
    vocals_whole: np.ndarray,
    got: dict,
    vocals: np.ndarray,
    cores: list[dict],
    radius: int,
) -> dict:
    """Difference stitched vs whole file, interior and boundary separate (P-3, P-4)."""
    bounds = [c["a"] for c in cores[1:]]
    zone = np.zeros(len(vocals), bool)
    for b in bounds:
        zone[max(0, b - radius) : b + radius] = True
    d = np.abs(vocals - vocals_whole)

    def sdiff(m):
        return {
            "n": int(m.sum()),
            "max_abs": float(d[m].max()) if m.any() else 0.0,
            "rms": float(np.sqrt(np.mean(d[m] ** 2))) if m.any() else 0.0,
        }

    fw = whole["frames"]
    gf = got["frames"]
    missing = [g for g in range(len(fw)) if g not in gf]
    extra = [g for g in gf if g >= len(fw)]

    def in_zone(g):
        return bool(zone[min(g * HOP, len(zone) - 1)])

    fr = {"whole": len(fw), "chunked": len(gf), "missing": len(missing), "extra": len(extra)}
    fr["duplicate"] = 0  # owner dict holds each frame index once (P-2)
    for name, sel in (("interior", False), ("boundary", True)):
        idx = [g for g in range(len(fw)) if g in gf and in_zone(g) == sel]
        bad = [g for g in idx if fw[g]["voiced"] != gf[g]["voiced"]]
        cents = [
            _pitch_cents(fw[g]["f0_hz"], gf[g]["f0_hz"])
            for g in idx
            if fw[g]["voiced"] and gf[g]["voiced"]
        ]
        fr[name] = {
            "n": len(idx),
            "voiced_mismatch": len(bad),
            "f0_max_cents": max(cents, default=0.0),
            "f0_over_limit": sum(c > CENT_LIMIT for c in cents),
        }

    def key(nt):
        return nt["pitch"], round(nt["start_s"] * RATE / HOP)

    nt = {"whole": len(whole["notes"]), "chunked": len(got["notes"])}
    left = list(got["notes"])
    stats = {"interior": [0, 0, 0], "boundary": [0, 0, 0]}  # matched, whole only, chunked only
    for w in whole["notes"]:
        pw, sw = key(w)
        sel = "boundary" if in_zone(sw) else "interior"
        hit = next(
            (c for c in left if key(c)[0] == pw and abs(key(c)[1] - sw) <= NOTE_TOL_FRAMES), None
        )
        if hit is None:
            stats[sel][1] += 1
        else:
            left.remove(hit)
            stats[sel][0] += 1
    for c in left:
        stats["boundary" if in_zone(key(c)[1]) else "interior"][2] += 1
    for name, (m, wo, co) in stats.items():
        nt[name] = {"matched": m, "whole_only": wo, "chunked_only": co}
    return {
        "samples": {"interior": sdiff(~zone), "boundary": sdiff(zone)},
        "frames": fr,
        "notes": nt,
    }


def run(
    x: np.ndarray,
    chunk_s: float = 3.0,
    overlap_s: float = 0.5,
    context_s: float = 0.5,
    variant: str = "centre",
    cost: Callable[[int, float, float], float] | None = None,
    clock: SimClock | None = None,
    play_start_t: float | None = None,
    work: Path | None = None,
    rtf: float = 0.5,
) -> dict:
    """Chunked run of stereo `x` (2 x frames at RATE) -> {report, log} (P-1..P-8)."""
    if variant not in vocalcut.VARIANTS:
        raise ChunkError(f"variant must be one of {sorted(vocalcut.VARIANTS)}")
    chunk, overlap, context = _snap(chunk_s), _snap(overlap_s), _snap(context_s)
    cores = plan(x.shape[1], chunk, overlap, context)
    for c in cores:
        c["overlap"] = overlap
    cost = cost or (lambda i, s, e: rtf * (e - s))
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        tmp = Path(tmp)
        got, vocals = process(x, variant, cores, tmp)
        _, voc = vocalcut.separate(x, variant)
        whole = contour.contour(_mono_wav(tmp / "whole.wav", voc))
    radius = max(overlap // 2 + context, HOP)
    report = {
        "schema": SCHEMA,
        "synthetic": True,
        "params": {
            "chunk_s": chunk / RATE,
            "overlap_s": overlap / RATE,
            "context_s": context / RATE,
            "variant": variant,
            "chunks": len(cores),
        },
        "difference": compare(whole, voc[0], got, vocals, cores, radius),
    }
    return {"report": report, "log": _clock_log(cores, clock or SimClock(), cost, play_start_t)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.chunkrun", description=__doc__.split("\n")[0])
    ap.add_argument("--chunk-s", type=float, default=3.0)
    ap.add_argument("--overlap-s", type=float, default=0.5)
    ap.add_argument("--context-s", type=float, default=0.5)
    ap.add_argument("--variant", default="centre", choices=sorted(vocalcut.VARIANTS))
    ap.add_argument("--rtf", type=float, default=0.5, help="simulated cost per audio second")
    ap.add_argument("--out", type=Path, help="output directory under $USN_WORK_DIR")
    a = ap.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
        out = (a.out or work / "chunkrun").resolve()
        if not out.is_relative_to(work):
            print(json.dumps({"schema": SCHEMA, "error": "output_outside_work"}))
            return 1
        out.mkdir(parents=True, exist_ok=True)
        song = synth_song([(0.4, 1.5, 60), (2.2, 1.8, 64), (4.6, 1.0, 67)], 6.5)
        res = run(song, a.chunk_s, a.overlap_s, a.context_s, a.variant, work=out, rtf=a.rtf)
    except PathError as e:
        return fail_json(e)
    except (ChunkError, OSError) as e:
        print(json.dumps({"schema": SCHEMA, "error": str(e)}))
        return 1
    (out / "headroom-log.json").write_text(json.dumps(res["log"], indent=2) + "\n")
    text = json.dumps(res["report"], indent=2) + "\n"
    (out / "report.json").write_text(text)
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
