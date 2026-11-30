# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.headroom: measurement procedure SP-K10 (live headroom) from a chunk/playback log (DR-EX15).

Tooling only: no host run, no corpus, no product-stack choice (DR-AD01). Input is a JSON log
produced elsewhere; definition: docs/strategy/metrics.md (SP-K10 block, KPI-G06/G09, RC-SIM-STRESS
in section 2.1). Deterministic, stdlib plus `usn.stats`.

Run: `python -m usn.headroom LOG.json`; one JSON report on stdout, exit 0 only for `pass`.
LOG (wall-clock times `t` in seconds on one clock; song times `*_s` in seconds of song time):
  {"rc_stamp": "RC-SIM ...", "calibrated": false,
   "songs": [{"id": "s01",
              "chunks": [{"start_s": 0, "end_s": 5, "started_t": 10.0, "done_t": 12.0}, ...],
              "playback": [{"t": 11, "event": "start", "pos_s": 0}, {"t": 15, "event": "pause"},
                           {"t": 16, "event": "resume"}, {"t": 17, "event": "seek", "pos_s": 3},
                           {"t": 30, "event": "end"}],
              "dropouts": [t, ...]}]}   # TL-K5 event times on the same clock

Errors (`HeadroomError`, JSON `ok: false`, exit 1), never dropped or repaired: chunk gaps or
overlaps, chunk with started_t > done_t, non-monotonic playback clock, playback without start or
without end, events after end, illegal pause/resume order, a position outside the chunk range.
Out-of-order chunk completion is normal: chunks are ordered by song time, completion by done_t.

Prototype assumptions (choices the block leaves open, not decisions):
  P-1 chunk RTF = (done_t - started_t) / (end_s - start_s); the p99 pools all chunks of all songs
      (nearest rank, `stats.percentile`, so < 20 chunks gives the maximum, KPI-G09).
  P-2 chunks must tile song time contiguously from 0 (a seek never creates a hole; a region
      nobody processed is a gap error).
  P-3 playback position advances 1 s per wall second only between start/resume/seek and the next
      pause/seek/end; pause freezes it; a seek while paused only moves it.
  P-4 lead time at (t, pos) = end of the run of chunks contiguous from pos that are done by t,
      minus pos (song seconds); a position in a chunk not yet done has lead 0. Median: samples every
      0.1 s of playing time (time weighted). Minimum: those samples plus the instant just before
      each chunk completion and each segment end. Song value min/median; overall = min of minima,
      median of the song medians.
  P-5 data underrun = per playing segment and chunk, the position reaches that chunk's data
      (max(start_s, segment position)) before the segment ends while done_t is later. A seek or
      resume into an unprocessed chunk counts. Exposure = total playing time.
  P-6 processing peak = a chunk with RTF > 0.8 (the F limit) over [started_t, done_t]. A dropout
      (TL-K5 event) within 0.1 s (TL-K5 merge window) of a peak is processing-attributed. It is
      reported separately (`processing_dropouts`) and never added to the underrun count; the F
      verdict looks only at underruns.
  P-7 F: 0 underruns and p99 RTF <= 0.8 (equality passes), >= 20 songs, RC stamp present.
      Fewer songs or an empty `rc_stamp` -> `no_verdict`. Q (zero underruns at >= 10 h exposure)
      is reported as `q_underruns`; the TL-K5 Q and TL-K2.F@MD3 Q parts are not evaluated here.
      Rule of three on the zero count via `stats.poisson_rate`.
  P-8 RC-SIM-STRESS `triggered` iff `calibrated` is not true and the verdict is `pass` with RTF
      margin (0.8 - p99) / 0.8 < 20 %. Lead time has no threshold, so no margin of its own.
"""

import argparse
import json
import math
import sys
from pathlib import Path

from usn import stats

MIN_SONGS = 20
RTF_F = 0.8
STRESS_MARGIN = 0.2
GRID_S = 0.1
ATTRIB_S = 0.1
Q_EXPOSURE_H = 10.0
EPS = 1e-9


class HeadroomError(ValueError):
    pass


def _num(obj: dict, key: str, where: str) -> float:
    v = obj.get(key) if isinstance(obj, dict) else None
    if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v):
        raise HeadroomError(f"{where}: {key} must be a finite number")
    return float(v)


def parse_chunks(raw: list, where: str) -> list[dict]:
    """Validate and order chunks by song time; gaps and overlaps are errors (P-2)."""
    chunks = []
    for i, c in enumerate(raw or []):
        w = f"{where} chunk {i}"
        ch = {k: _num(c, k, w) for k in ("start_s", "end_s", "started_t", "done_t")}
        if ch["end_s"] <= ch["start_s"]:
            raise HeadroomError(f"{w}: end_s must exceed start_s")
        if ch["done_t"] < ch["started_t"]:
            raise HeadroomError(f"{w}: done_t before started_t")
        chunks.append(ch)
    if not chunks:
        raise HeadroomError(f"{where}: no chunks")
    chunks.sort(key=lambda c: c["start_s"])
    if abs(chunks[0]["start_s"]) > EPS:
        raise HeadroomError(f"{where}: first chunk must start at 0 (gap)")
    for a, b in zip(chunks, chunks[1:], strict=False):
        if b["start_s"] > a["end_s"] + EPS:
            raise HeadroomError(f"{where}: gap {a['end_s']}..{b['start_s']} s")
        if b["start_s"] < a["end_s"] - EPS:
            raise HeadroomError(f"{where}: overlapping chunks at {b['start_s']} s")
    return chunks


def parse_playback(raw: list, total_s: float, where: str) -> list[tuple[float, float, float]]:
    """-> playing segments (t0, t1, pos0); the position runs at 1 s/s inside a segment (P-3)."""
    segs, last_t, state, t0, pos = [], None, "new", 0.0, 0.0

    def close(t: float) -> None:
        segs.append((t0, t, pos))

    def at(p: float) -> float:
        if p < -EPS or p > total_s + EPS:
            raise HeadroomError(f"{where}: position {p} s outside chunk range 0..{total_s} s")
        return p

    for i, e in enumerate(raw or []):
        w = f"{where} playback {i}"
        t, kind = _num(e, "t", w), e.get("event")
        if last_t is not None and t < last_t:
            raise HeadroomError(f"{w}: non-monotonic clock ({t} < {last_t})")
        last_t = t
        if state == "ended":
            raise HeadroomError(f"{w}: event after end")
        if kind == "start" and state == "new":
            pos, t0, state = at(_num(e, "pos_s", w)), t, "playing"
        elif state == "new":
            raise HeadroomError(f"{w}: playback must begin with start")
        elif kind == "pause" and state == "playing":
            close(t)
            pos, state = pos + (t - t0), "paused"
        elif kind == "resume" and state == "paused":
            t0, state = t, "playing"
        elif kind == "seek":
            new = at(_num(e, "pos_s", w))
            if state == "playing":
                close(t)
                t0 = t
            pos = new
        elif kind == "end":
            if state == "playing":
                close(t)
                at(pos + (t - t0))
            state = "ended"
        else:
            raise HeadroomError(f"{w}: illegal event {kind!r} while {state}")
        if kind == "pause" and state == "paused":
            at(pos)
    if state != "ended":
        raise HeadroomError(f"{where}: playback has no end event")
    return segs


def lead_at(chunks: list[dict], t: float, pos: float, strict: bool = False) -> float:
    """P-4: processed-ahead song time at wall time t for position pos (0 if not processed)."""

    def done(c: dict) -> bool:
        return c["done_t"] < t if strict else c["done_t"] <= t

    end = pos
    for c in chunks:
        if c["end_s"] <= pos + EPS or c["start_s"] > end + EPS:
            continue
        if not done(c):
            break
        end = c["end_s"]
    return max(0.0, end - pos)


def underruns(chunks: list[dict], segs: list) -> int:
    """P-5: (segment, chunk) pairs whose data is reached before it is done."""
    n = 0
    for t0, t1, p0 in segs:
        for c in chunks:
            if c["end_s"] <= p0 + EPS:
                continue
            reach = t0 + max(c["start_s"] - p0, 0.0)
            if reach < t1 - EPS and c["done_t"] > reach + EPS:
                n += 1
    return n


def lead_samples(chunks: list[dict], segs: list) -> tuple[list[float], list[float]]:
    """-> (grid samples for the median, all samples for the minimum), P-4."""
    grid, extra = [], []
    for t0, t1, p0 in segs:
        k = 0
        while t0 + k * GRID_S < t1 - EPS:
            t = t0 + k * GRID_S
            grid.append(lead_at(chunks, t, p0 + (t - t0)))
            k += 1
        extra.append(lead_at(chunks, t1, p0 + (t1 - t0)))
        extra += [
            lead_at(chunks, c["done_t"], p0 + (c["done_t"] - t0), strict=True)
            for c in chunks
            if t0 < c["done_t"] < t1
        ]
    return grid, grid + extra


def processing_dropouts(chunks: list[dict], dropouts: list[float]) -> int:
    """P-6: dropouts within ATTRIB_S of a chunk interval whose RTF exceeds the F limit."""
    peaks = [
        (c["started_t"], c["done_t"])
        for c in chunks
        if (c["done_t"] - c["started_t"]) / (c["end_s"] - c["start_s"]) > RTF_F
    ]
    return sum(any(a - ATTRIB_S <= d <= b + ATTRIB_S for a, b in peaks) for d in dropouts)


def analyse_song(song: dict, idx: int) -> dict:
    where = f"song {song.get('id', idx)}"
    chunks = parse_chunks(song.get("chunks"), where)
    segs = parse_playback(song.get("playback"), chunks[-1]["end_s"], where)
    drops = [_num({"t": d}, "t", f"{where} dropout") for d in song.get("dropouts", [])]
    grid, allv = lead_samples(chunks, segs)
    return {
        "id": str(song.get("id", idx)),
        "rtf": [(c["done_t"] - c["started_t"]) / (c["end_s"] - c["start_s"]) for c in chunks],
        "lead_min_s": min(allv, default=None),
        "lead_median_s": stats.median(grid) if grid else None,
        "underruns": underruns(chunks, segs),
        "playing_s": math.fsum(t1 - t0 for t0, t1, _ in segs),
        "dropouts": len(drops),
        "processing_dropouts": processing_dropouts(chunks, drops),
    }


def evaluate(log: dict) -> dict:
    """Pool the songs of one log and judge SP-K10 F (P-7); -> report dict."""
    songs = [analyse_song(s, i) for i, s in enumerate(log.get("songs") or [])]
    stamp = log.get("rc_stamp")
    rtf = [v for s in songs for v in s["rtf"]]
    n_under = sum(s["underruns"] for s in songs)
    exposure_h = math.fsum(s["playing_s"] for s in songs) / 3600
    mins = [s["lead_min_s"] for s in songs if s["lead_min_s"] is not None]
    meds = [s["lead_median_s"] for s in songs if s["lead_median_s"] is not None]
    p99, replaced = stats.percentile(rtf, 99) if rtf else (None, False)
    out = {
        "songs": len(songs),
        "rc_stamp": stamp if isinstance(stamp, str) and stamp.strip() else None,
        "calibrated": log.get("calibrated") is True,
        "chunk_rtf_p99": p99,
        "chunk_rtf_p99_is_max": replaced,
        "rtf_limit": RTF_F,
        "lead_min_s": min(mins, default=None),
        "lead_median_s": stats.median(meds) if meds else None,
        "data_underruns": n_under,
        "exposure_h": exposure_h,
        "underrun_rate": stats.poisson_rate(n_under, exposure_h) if exposure_h > 0 else None,
        "processing_dropouts": sum(s["processing_dropouts"] for s in songs),
        "dropouts": sum(s["dropouts"] for s in songs),
        "q_underruns": "pass"
        if n_under == 0 and exposure_h >= Q_EXPOSURE_H
        else ("insufficient_exposure" if n_under == 0 else "fail"),
        "per_song": [{k: v for k, v in s.items() if k != "rtf"} for s in songs],
    }
    reasons = []
    if len(songs) < MIN_SONGS:
        reasons.append(f"fewer than {MIN_SONGS} songs")
    if out["rc_stamp"] is None:
        reasons.append("missing RC stamp")
    margin = None if p99 is None else (RTF_F - p99) / RTF_F
    if reasons:
        out["verdict"], out["reasons"] = "no_verdict", reasons
    else:
        out["verdict"] = "pass" if n_under == 0 and p99 <= RTF_F else "fail"
    out["rtf_margin"] = margin
    out["rc_sim_stress"] = {
        "triggered": out["verdict"] == "pass" and not out["calibrated"] and margin < STRESS_MARGIN,
        "rule": "uncalibrated profile and a pass with < 20 % margin to the RTF limit",
    }
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-headroom")
    ap.add_argument("log", type=Path)
    a = ap.parse_args(argv)
    try:
        res = evaluate(json.loads(a.log.read_text()))
    except (HeadroomError, OSError, ValueError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps(res))
    return 0 if res["verdict"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
