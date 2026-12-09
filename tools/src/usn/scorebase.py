# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-scorebase: the classic scoring baseline (WP-M2-28, VM-09 (a), ML-C3 L2:classic).

  replay   product replays of DS-REC-R takes on AT-02 (resumable; one JSON line per replay)
  report   TL-K6.D (usn.repro), KPI-10, sigma_take and rho_take as lyric-free JSON and Markdown

Each replay starts a fresh product on the take's song (`--usn-song`, read only) with the take WAV
injected into a private null sink that is the product's microphone, waits for the song to end and
reads the score of the product state. The default display renders at 1920x1080@60 (headless
gamescope), as LC-1 requires; every row stamps the display and the engine fps.
`--aligned` injects no second stream: the product plays the take as its song audio and records the
monitor of its own output sink (AT-02), so the stream graph holds the take on the song clock.
RC-DEV: run directly on the host; RC-SIM: run the whole
command under `usn-rcsim run --lc LC-1` (ADR-0018), the replays then hold the host lock together.
Outputs: `$USN_WORK_DIR/runs/<run id>/replays.jsonl`. The report holds ids, seeds, hashes and
numbers only; no song path, text or audio.

Prototype assumptions (choices WP-M2-28 leaves open, not decisions; metrics.md unchanged):
  P-1 A replay is clean when the product reports no xrun and a score of the loaded take; otherwise
      it is excluded with its reason and counted (up to MAX_EXTRA more attempts per recording).
      A take whose AT-02 record shows a discontinuity (WP-M2-19) is excluded with all replays.
  P-2 Take 1 = the WP-M2-19 takes (10 replays, TL-K6); take 2 = the generator with a second seed on
      the same songs and families (one replay). The take-1 score of a pair is the median of its
      clean replays; difference = take 1 minus take 2 in % of max score (usn.repro P-2).
  P-3 sigma_take = SD (n - 1) of those differences; rho_take = Spearman rho of the pair scores
      (average ranks). Both with song-level bootstrap CI (KPI-G08: 2000 resamples, fixed seed).
      They are the DS-REC-R value (synthetic takes carry no human take-to-take variability).
  P-4 The TL-K6 refined Q term needs the DS-REC-I sigma_take: it is passed as not evaluated.
  P-5 An aligned replay counts only when the take sits where it should (`placement`): no step above
      STEP_MS inside the song, and an offset within OFFSET_MS of the median of the recording's
      replays. A violator is excluded, listed, and replayed again (at most as many as replays).
      A recording with one replay (take 2) gets the step check only.
"""

import argparse
import contextlib
import hashlib
import json
import statistics
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path

from usn import audio, corpus, repro, scoring, stats
from usn.paths import REPO_ROOT, PathError, fail_json, resolve

SCHEMA = "usn.scorebase/0"
SEED = 482  # bootstrap seed, recorded in the report (KPI-G08)
MAX_EXTRA = 3
TAKES = "runs/ds-rec-r-v1"
TAKES2 = "runs/ds-rec-r-v1-take2"
TAKE2_SEED = 20261206
# P-5 bounds. Measured on the loopback path (report §3.4): offsets of one take agree within 4 ms,
# 30 s windows of one replay within 7 ms, a step is 20 ms; rules v0 lose about 3 % of max per 10 ms.
OFFSET_MS = 5.0
STEP_MS = 10.0
WINDOW_S = 30.0
CAPTURE_RS = REPO_ROOT / "product/core/crates/usn-core/src/capture.rs"


class RunError(RuntimeError):
    """A replay that did not complete (excluded, counted)."""


def live_pitch_method() -> str:
    """Live-pitch method of the product source this tool runs against (stamp)."""
    try:
        text = CAPTURE_RS.read_text(encoding="utf-8")
    except OSError:
        return "unknown"
    return "mpm (ADR-0031, usn_pitch::mpm)" if "usn_pitch::mpm::Detector" in text else "unknown"


def commit() -> str | None:
    r = audio._run(["git", "-C", str(REPO_ROOT), "describe", "--always", "--dirty", "--abbrev=12"])
    return r.stdout.strip() or None


# ---------------------------------------------------------------- replay


def song_txt(corpus_dir: Path, records: dict[str, dict], song_id: str) -> Path:
    r = records[song_id]
    txt = corpus_dir / r["txt"]
    if hashlib.sha256(txt.read_bytes()).hexdigest() != r["txt_sha256"]:
        raise RunError("song .txt changed since the manifest")
    return txt


def injection_offset_s(
    frames: list[dict],
    f0_100hz: list[float],
    span_s: float = 1.5,
    window_s: tuple[float, float] | None = None,
) -> dict:
    """Start of the injected take on the song clock: the shift (10 ms grid, -span..span) that
    puts most voiced product frames within 50 cents of the generator's f0 of the take (diagnostic;
    `agree` = share of voiced frames that match at that shift). `window_s`: only frames with
    song time in [from, to) (drift between the two halves of a take, WP-M2-32 rule D)."""
    import numpy as np

    truth = np.asarray(f0_100hz, dtype=float)
    lo, hi = window_s or (-1e9, 1e9)
    voiced = [x for x in frames if x["voiced"] and x["f0_hz"] and lo <= x["t_s"] < hi]
    t = np.array([x["t_s"] for x in voiced])
    f = np.array([x["f0_hz"] for x in voiced])
    best = (0.0, 0.0)
    for k in range(-round(span_s * 100), round(span_s * 100) + 1):
        i = np.round(t * 100).astype(int) - k
        ok = (i >= 0) & (i < len(truth))
        tr = np.where(ok, truth[np.clip(i, 0, len(truth) - 1)], 0.0)
        hit = ok & (tr > 0) & (np.abs(1200 * np.log2(f / np.where(tr > 0, tr, 1.0))) < 50)
        share = float(hit.sum()) / max(len(t), 1)
        if share > best[1]:
            best = (k / 100, share)
    return {"offset_s": best[0], "agree": round(best[1], 3)}


def placement(frames: list[dict], notes: list[dict], near_s: float = 0.15) -> dict:
    """Where the take sits on the song clock: `offset_ms` = mean of (onset frame time - nearest
    note start), `step_ms` = spread of that mean over WINDOW_S windows (windows with fewer than 5
    onsets do not count). Both None without enough onsets."""
    starts = sorted(n["start_s"] for n in notes)
    got, windows = [], {}
    for f in frames:
        if f.get("onset") and starts:
            d = min((f["t_s"] - s for s in starts), key=abs)
            if abs(d) <= near_s:
                got.append(d)
                windows.setdefault(int(f["t_s"] // WINDOW_S), []).append(d)
    means = [statistics.fmean(w) for w in windows.values() if len(w) >= 5]
    if not means:
        return {"offset_ms": None, "step_ms": None}
    return {
        "offset_ms": round(1000 * statistics.fmean(got), 2),
        "step_ms": round(1000 * (max(means) - min(means)), 2),
    }


def misplaced(rows: list[dict]) -> dict[tuple[str, int], str]:
    """(take, replay) -> reason for every scored replay that breaks P-5. Rows without a
    `placement` (unaligned runs) are not judged."""
    out, held = {}, {}
    for r in rows:
        if "total" not in r or "placement" not in r:
            continue
        key, p = (r["take_id"], r["replay"]), r["placement"]
        if p["offset_ms"] is None:
            out[key] = "placement not measured"
        elif p["step_ms"] > STEP_MS:
            out[key] = f"step of {p['step_ms']} ms inside the song"
        else:
            held.setdefault(r["take_id"], []).append((key, p["offset_ms"]))
    for got in held.values():
        mid = statistics.median(o for _, o in got)
        for key, o in got:
            if abs(o - mid) > OFFSET_MS:
                out[key] = f"offset {o} ms against a median of {round(mid, 2)} ms"
    return out


def placed(rows: list[dict]) -> list[dict]:
    """The scored replays that count."""
    bad = misplaced(rows)
    return [r for r in rows if "total" in r and (r["take_id"], r["replay"]) not in bad]


def onset_offset_s(frames: list[dict], notes: list[dict], near_s: float = 0.15) -> float | None:
    """Fine injection offset (report §8.3): mean of (onset frame time - nearest note start)."""
    starts = sorted(n["start_s"] for n in notes)
    got = []
    for f in frames:
        if f.get("onset"):
            d = min((f["t_s"] - s for s in starts), key=abs)
            if abs(d) <= near_s:
                got.append(d)
    return statistics.fmean(got) if got else None


LC1_SIZE = (1920, 1080)  # metrics.md LC-1: lyrics and notes displayed at 1080p60


def replay_once(
    run_dir: Path,
    display: str,
    txt: Path,
    wav: Path,
    duration_s: float,
    pitch_log: bool = False,
    aligned: bool = False,
    latency_ms: float = 0.0,
) -> dict:
    """One product replay of `wav` on `txt`; the score of the product state."""
    from usn import productrun as pr

    pitch_path = run_dir / "pitch.json"
    # aligned: the microphone is the monitor of the sink the product plays the take into
    with (
        pr.NullSink("out") as out,
        contextlib.nullcontext(out) if aligned else pr.NullSink("mic") as mic,
    ):
        flags = [f"--usn-song={txt}", f"--usn-song-audio={wav}", f"--usn-mic=device:{mic.name}"]
        if pitch_log or aligned:
            flags.append(f"--usn-pitch-log={pitch_path}")
        if aligned:
            flags.append(f"--usn-mic-latency-ms={latency_ms}")
        player = None
        try:
            with pr.Product(run_dir, display, out.name, flags, LC1_SIZE) as p:
                p.do(cmd="select")
                p.do(cmd="start")
                st = p.state()
                if st["screen"] == "voice":
                    p.do(cmd="select")
                    st = p.state()
                if st["audio_backend"] != "cpal" or st["mic"] is None:
                    raise RunError("the product has no device output and device microphone")
                if not aligned:
                    player = audio.inject(wav, mic.name)
                first, last = (time.monotonic(), st.get("frames")), []

                def ended(s):
                    if s["playing"]:
                        last[:] = [(time.monotonic(), s.get("frames"))]
                    return not s["playing"]

                p.wait(ended, duration_s + 60)
                time.sleep(0.5)
                st = p.state()
        except pr.RunError as e:
            raise RunError(str(e)) from None
        finally:
            if player is not None and player.poll() is None:
                player.kill()
                player.wait()
    score = st.get("score")
    if not score:
        raise RunError("the product reported no score")
    if st.get("xruns"):
        raise RunError(f"xruns reported: {st['xruns']}")
    extra = {}
    if display != "headless":  # frames the engine drew per second while the song played
        if not last or last[0][0] <= first[0]:
            raise RunError("no frame count of the playing song")
        extra["fps"] = round((last[0][1] - first[1]) / (last[0][0] - first[0]), 1)
    if pitch_log or aligned:
        frames = json.loads(pitch_path.read_text())["frames"]
        synth = json.loads(wav.with_suffix(".synth.json").read_text())
        if pitch_log:
            f0 = synth["f0_100hz"]
            half = len(f0) / 200  # take duration / 2 in s (10 ms grid)
            extra["injection"] = injection_offset_s(frames, f0) | {
                "halves_s": [
                    injection_offset_s(frames, f0, window_s=w)["offset_s"]
                    for w in ((0, half), (half, 1e9))
                ]
            }
            extra["pitch_log"] = str(pitch_path.relative_to(run_dir.parent))
        if aligned:
            extra["placement"] = placement(frames, synth["notes"]) | {"latency_ms": latency_ms}
    return {
        **extra,
        "total": score["points"],
        "max_total": scoring.PARAMS["max_points"],
        "rules": {"id": score["rules"], "version": score["rule"]},
        "pitch_percent": score["pitch_percent"],
    }


def _done(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def replay(a: argparse.Namespace, work: Path, corpus_dir: Path) -> dict:
    """Replay every recording of the take run until it has `a.replays` clean replays."""
    if a.lc == "LC-1" and a.display != "gamescope":
        raise RunError("LC-1 needs the rendering 1920x1080@60 display (--display gamescope)")
    take_run = work / (a.take_run or TAKES)
    index = json.loads((take_run / "index.json").read_text())
    records, _ = corpus.load_manifest(work / "manifests/corpus.jsonl")
    by_id = {r["id"]: r for r in records}
    out = work / "runs" / a.run_id
    out.mkdir(parents=True, exist_ok=True)
    log = out / "replays.jsonl"
    stamp = {"commit": commit(), "live_pitch": live_pitch_method(), "lc": a.lc, "host": a.host}
    stamp["display"] = "gamescope headless 1920x1080@60" if a.display == "gamescope" else a.display
    clean = failed = off = 0
    for take in index["takes"]:
        tid = take["take_id"]
        if a.only and tid not in a.only:
            continue
        wav = take_run / f"{tid}.wav"
        record = take_run / f"{tid}.record.json"
        if record.exists() and json.loads(record.read_text())["discontinuities"]:
            if not any(r["take_id"] == tid and "excluded" in r for r in _done(log)):
                with log.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"take_id": tid, "excluded": "discontinuity"}) + "\n")
            continue
        txt = song_txt(corpus_dir, by_id, take["song_id"])
        while True:
            rows = [r for r in _done(log) if r["take_id"] == tid and "excluded" not in r]
            n_clean = len(placed(rows))
            n_off = len(misplaced(rows))
            n_failed = len(rows) - n_clean - n_off
            if n_clean >= a.replays or n_failed >= MAX_EXTRA or n_off >= a.replays:
                break
            row = {"take_id": tid, "replay": len(rows) + 1, **stamp}
            try:
                rdir = out / f"{tid}.{row['replay']}"
                row |= replay_once(
                    rdir,
                    a.display,
                    txt,
                    wav,
                    take["duration_s"],
                    a.pitch_log,
                    a.aligned,
                    a.latency_ms,
                )
            except (RunError, subprocess.SubprocessError, OSError, KeyError, ValueError) as e:
                row["failed"] = str(e) if isinstance(e, RunError) else type(e).__name__
            with log.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            print(json.dumps({k: row.get(k) for k in ("take_id", "replay", "total", "failed")}),
                  file=sys.stderr, flush=True)  # fmt: skip
        clean += n_clean
        failed += n_failed
        off += n_off
    return {
        "ok": failed == 0,
        "clean_replays": clean,
        "failed_replays": failed,
        "misplaced_replays": off,
        "log": str(log),
    }


# ---------------------------------------------------------------- attribution (WP-M2-32)

TAIL_PCT = 10.0  # a tail take: range of the replay scores at least this (report §8.1)
REMOVED_PCT = 2.0  # a held-fixed source is removed when the range falls to this (F limit)
NOISE_TICKS = 2  # per-note difference below this many ticks is noise


def _track(frames: list[dict], shift_s: float = 0.0) -> tuple[list, list, list]:
    """Pitch track (usn.scoring.load_track form) of product frames shifted by `shift_s`."""
    return (
        [f["t_s"] + shift_s for f in frames],
        [f["f0_hz"] if f["voiced"] else None for f in frames],
        [f["confidence"] if f["confidence"] is not None else 1.0 for f in frames],
    )


def truth_track(f0_100hz: list[float], shift_s: float = 0.0) -> tuple[list, list, list]:
    """Generator f0 of the take as a pitch track (confidence 1) starting at `shift_s`."""
    n = len(f0_100hz)
    return (
        [i / 100 + shift_s for i in range(n)],
        [x if x > 0 else None for x in f0_100hz],
        [1.0] * n,
    )


def per_note(low: dict, high: dict, low_held: dict) -> dict:
    """Per-note hits of the lowest and highest replay, and of the lowest shifted to the highest's
    offset: [note, low, high, low_held] for every note where they are not all equal."""
    cols = [_hits(low), _hits(high), _hits(low_held)]
    rows = [[i, *h] for i, h in enumerate(zip(*cols, strict=True)) if len(set(h)) > 1]
    return {
        "notes_differing": sum(r[1] != r[2] for r in rows),
        "abs_ticks": sum(abs(r[1] - r[2]) for r in rows),
        "notes_differing_held": sum(r[3] != r[2] for r in rows),
        "abs_ticks_held": sum(abs(r[3] - r[2]) for r in rows),
        "notes": rows,
    }


def split_source(delta_ms: list[float], error_ms: list[float]) -> dict:
    """Rule S of report §8.3: does the tool's own start error explain the offset?"""
    spread = lambda v: round(max(v) - min(v), 2)  # noqa: E731
    out = {
        "delta_range_ms": spread(delta_ms),
        "injector_range_ms": spread(error_ms),
        "residual_range_ms": spread([d - e for d, e in zip(delta_ms, error_ms, strict=True)]),
    }
    if out["residual_range_ms"] <= 10:
        out["source"] = "replay injection"
    elif out["injector_range_ms"] <= 10 and out["delta_range_ms"] > 20:
        out["source"] = "timing alignment"
    else:
        out["source"] = "both"
    return out


def tracks_scored(model: dict, frames: list[dict], f0: list[float], offset_s: float) -> dict:
    """The four scores of report §8.1 for one replay (reference scoring)."""
    return {
        "log": scoring.score(model, _track(frames)),
        "off0": scoring.score(model, _track(frames, -offset_s)),
        "truth_o": scoring.score(model, truth_track(f0, offset_s)),
        "truth_0": scoring.score(model, truth_track(f0, 0.0)),
    }


def _hits(res: dict) -> list[int]:
    return [n["hits"] for n in res["notes"]]


def note_evidence(low: dict, high: dict) -> dict:
    """Per-note attribution of the score difference between two replays of one take.

    `low`, `high`: `tracks_scored` results. Notes with |hits difference| below NOISE_TICKS are
    noise. offset-driven: the truth tracks at the two offsets differ by the same amount (+-1 tick)
    in the same direction; pitch-driven: the truth tracks agree (+-1 tick) but the logged frames
    differ; the rest is mixed."""
    dl = [a - b for a, b in zip(_hits(low["log"]), _hits(high["log"]), strict=True)]
    dt = [a - b for a, b in zip(_hits(low["truth_o"]), _hits(high["truth_o"]), strict=True)]
    off = pitch = mixed = 0
    rows = []
    for i, (x, y) in enumerate(zip(dl, dt, strict=True)):
        if abs(x) < NOISE_TICKS:
            continue
        kind = "offset" if abs(x - y) <= 1 and x * y > 0 else "pitch" if abs(y) <= 1 else "mixed"
        w = abs(x)
        off += w * (kind == "offset")
        pitch += w * (kind == "pitch")
        mixed += w * (kind == "mixed")
        rows.append({"note": i, "d_log": x, "d_truth": y, "kind": kind})
    total = off + pitch + mixed
    share = (lambda v: round(v / total, 3)) if total else (lambda v: None)
    if not total:
        verdict = "no differing notes"
    elif off / total >= 0.7:
        verdict = "offset"
    elif pitch / total >= 0.7:
        verdict = "pitch"
    else:
        verdict = "mixed"
    return {
        "verdict": verdict,
        "ticks_log": sum(dl),
        "counted_ticks": total,
        "share": {"offset": share(off), "pitch": share(pitch), "mixed": share(mixed)},
        "notes": rows,
    }


def _range_pct(vals: list[int]) -> float:
    return float(Fraction(100 * (max(vals) - min(vals)), scoring.PARAMS["max_points"]))


def classify(take: dict) -> str:
    """Source of a tail take by the rules of report §8.1 (O, P, both, unexplained)."""
    r = take["range_pct"]
    if r["off0"] <= REMOVED_PCT and r["truth_o"] > REMOVED_PCT:
        return "offset"
    if r["truth_o"] <= REMOVED_PCT and r["off0"] > REMOVED_PCT:
        return "pitch"
    if r["off0"] <= r["product"] / 2 and r["truth_o"] <= r["product"] / 2:
        return "both"
    return "unexplained"


def attribute_take(
    model: dict, f0: list[float], rows: list[dict], run: Path, notes: list[dict] | None = None
) -> dict:
    """Rule evaluation for the clean replays of one take (rows carry `injection`, `pitch_log`)."""
    per = []
    for r in rows:
        frames = json.loads((run / r["pitch_log"]).read_text())["frames"]
        o = r["injection"]["offset_s"]
        sc = tracks_scored(model, frames, f0, o)
        h = r["injection"]["halves_s"]
        per.append(
            {
                "replay": r["replay"],
                "product": r["total"],
                "offset_s": o,
                "drift_s": round(h[1] - h[0], 3),
                "points": {k: v["total"] for k, v in sc.items()},
                "delta_s": onset_offset_s(frames, notes) if notes else None,
                # only the stored paced-injector runs of report §8 carry `injector`
                "start_error_ms": (r.get("injector") or {}).get("start_error_ms"),
                "_sc": sc,
                "_frames": frames,
            }
        )
    rng = {
        "product": _range_pct([p["product"] for p in per]),
        **{k: _range_pct([p["points"][k] for p in per]) for k in ("log", "off0", "truth_o")},
    }
    if all(p["delta_s"] is not None for p in per):
        mid = statistics.median(p["delta_s"] for p in per)
        for p in per:
            sc = scoring.score(model, _track(p["_frames"], mid - p["delta_s"]))
            p["points"]["off_fine"] = sc["total"]
        rng["off_fine"] = _range_pct([p["points"]["off_fine"] for p in per])
    offs = [p["offset_s"] for p in per]
    lo = min(per, key=lambda p: p["product"])
    hi = max(per, key=lambda p: p["product"])
    out = {
        "replays": len(per),
        "range_pct": rng,
        "tail_take": rng["product"] >= TAIL_PCT,
        "offset_spread_s": round(max(offs) - min(offs), 3),
        "truth_0": per[0]["points"]["truth_0"],
        "timing_path_max_diff": max(abs(p["points"]["log"] - p["product"]) for p in per),
        "drift_ge_20ms": [p["replay"] for p in per if abs(p["drift_s"]) >= 0.02],
        "low": lo["replay"],
        "high": hi["replay"],
        "per_replay": [{k: v for k, v in p.items() if not k.startswith("_")} for p in per],
        "note_evidence": note_evidence(lo["_sc"], hi["_sc"]),
    }
    out["source"] = classify(out) if out["tail_take"] else None
    if "off_fine" in rng:
        held = _track(lo["_frames"], hi["delta_s"] - lo["delta_s"])
        out["per_note"] = per_note(lo["_sc"]["log"], hi["_sc"]["log"], scoring.score(model, held))
    if all(p["delta_s"] is not None and p["start_error_ms"] is not None for p in per):
        out["split"] = split_source(
            [p["delta_s"] * 1000 for p in per], [p["start_error_ms"] for p in per]
        )
    return out


# ---------------------------------------------------------------- report


def pct(res: dict) -> Fraction:
    return Fraction(100 * res["total"], res["max_total"])


def tl_k6(rows: list[dict], index: dict, sub: str = "D") -> dict:
    """`usn.repro` analysis of the clean replays; exclusions listed with reason and count."""
    song_of = {t["take_id"]: t["song_id"][:12] for t in index["takes"]}
    excluded = {r["take_id"]: r["excluded"] for r in rows if "excluded" in r}
    failed = [
        {"take_id": r["take_id"], "replay": r["replay"], "reason": r["failed"]}
        for r in rows
        if "failed" in r
    ]
    bad = misplaced(rows)
    scores: dict[str, list[dict]] = {}
    for r in placed(rows):
        if r["take_id"] not in excluded:
            scores.setdefault(r["take_id"], []).append(r)
    doc = {
        "schema": repro.SCHEMA,
        "sub": sub,
        "sigma_take": None,
        "recordings": [
            {"id": t, "song": song_of[t], "scores": s} for t, s in sorted(scores.items())
        ],
    }
    report = repro.analyse(doc) if len(doc["recordings"]) else None
    return {
        "repro": report,
        "excluded_recordings": excluded,
        "failed_replays": failed,
        "failed_replay_count": len(failed),
        "misplaced_replays": [
            {"take_id": t, "replay": n, "reason": why} for (t, n), why in sorted(bad.items())
        ],
    }


def _ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(pairs: list[tuple[float, float]]) -> float | None:
    """Spearman rho with average ranks; None when a side is constant or fewer than 3 pairs."""
    if len(pairs) < 3:
        return None
    rx, ry = _ranks([p[0] for p in pairs]), _ranks([p[1] for p in pairs])
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    sxx = sum((x - mx) ** 2 for x in rx)
    syy = sum((y - my) ** 2 for y in ry)
    if sxx == 0 or syy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(rx, ry, strict=True)) / (sxx * syy) ** 0.5


def take_pairs(rows1: list[dict], rows2: list[dict], index1: dict, index2: dict) -> list[dict]:
    """Per song and family: take-1 median score, take-2 score, difference (% of max)."""
    t2 = {t["take_id"]: t for t in index2["takes"]}
    clean1: dict[str, list[Fraction]] = {}
    for r in placed(rows1):
        clean1.setdefault(r["take_id"], []).append(pct(r))
    clean2 = {r["take_id"]: pct(r) for r in placed(rows2)}
    out = []
    for t in index1["takes"]:
        tid = t["take_id"]
        if tid not in clean1 or tid not in clean2 or tid not in t2:
            continue
        s1 = float(statistics.median(clean1[tid]))
        s2 = float(clean2[tid])
        out.append(
            {
                "song": t["song_id"][:12],
                "family": t["family"],
                "take1": {"id": tid, "seed": t["seed"], "wav_sha256": t["wav_sha256"]},
                "take2": {"id": tid, "seed": t2[tid]["seed"], "wav_sha256": t2[tid]["wav_sha256"]},
                "score1_pct": s1,
                "score2_pct": s2,
                "diff_pct": s1 - s2,
            }
        )
    return out


def anchor(pairs: list[dict]) -> dict:
    """sigma_take and rho_take of the pairs with song-level bootstrap CI (P-3)."""
    if len(pairs) < 3:
        return {"verdict": "insufficient", "pairs": len(pairs)}
    songs: dict[str, list[dict]] = {}
    for p in pairs:
        songs.setdefault(p["song"], []).append(p)
    sd = stats.bootstrap(
        [[p["diff_pct"] for p in g] for g in songs.values()], statistics.stdev, SEED
    )
    rho = stats.bootstrap(
        [[(p["score1_pct"], p["score2_pct"]) for p in g] for g in songs.values()],
        lambda v: spearman(list(v)) or 0.0,
        SEED,
    )
    return {
        "pairs": len(pairs),
        "songs": len(songs),
        "sigma_take_pct": statistics.stdev([p["diff_pct"] for p in pairs]),
        "mean_diff_pct": statistics.fmean([p["diff_pct"] for p in pairs]),
        "sigma_take_ci95": [sd["lower"], sd["upper"]],
        "rho_take": spearman([(p["score1_pct"], p["score2_pct"]) for p in pairs]),
        "rho_take_ci95": [rho["lower"], rho["upper"]],
        "bootstrap": {"resamples": stats.RESAMPLES, "seed": SEED, "unit": "song"},
    }


def _impl_score(impl: list[str]):
    """Score function of a command implementing `batch --song --perf` (scoring SPEC.md)."""

    def score(model: dict, track: dict) -> dict:
        with tempfile.TemporaryDirectory() as td:
            song, perf = Path(td, "song.json"), Path(td, "perf.json")
            song.write_text(json.dumps(model), encoding="utf-8")
            perf.write_text(json.dumps(track), encoding="utf-8")
            p = subprocess.run(
                [*impl, "batch", "--song", str(song), "--perf", str(perf)],
                capture_output=True, text=True, timeout=60, check=True,
            )  # fmt: skip
        return json.loads(p.stdout)

    return score


def kpi10(impl: list[str] | None = None, rules: str = "0") -> dict:
    """KPI-10 F check on DS-SYN families; `impl`: product binary, else the reference."""
    from usn import scoring_suite

    rep = scoring_suite.run_kpi10(score_fn=_impl_score(impl) if impl else None, rules=rules)
    per = {}
    for sid, fam in rep["results"].items():
        per[sid] = {
            "detune_totals": fam["detune"]["totals"],
            "detune_monotone": fam["detune"]["monotone"],
            "shift_totals": fam["shift"]["totals"],
            "shift_monotone": fam["shift"]["monotone"],
            "silence_total": fam["silence"]["total"],
            "silence_ok": fam["silence"]["ok"],
        }
    return {
        "kpi": "KPI-10",
        "implementation": "product (usn-scoring)" if impl else "reference (usn.scoring)",
        "rules": rep["rules"],
        "ok": rep["ok"],
        "songs": rep["songs"],
        "per_song": per,
    }


def rcsim_record(work: Path, run_id: str) -> dict:
    """Validity and host hygiene of one RC-SIM run (the tool's own record)."""
    rec = json.loads((work / "runs" / run_id / "rcsim.json").read_text())
    keys = ("run_id", "profile", "lc", "valid", "wall_s", "violations", "hygiene")
    return {
        **{k: rec.get(k) for k in keys},
        # records before the busy rule carry no hygiene-only split: an invalid one stays invalid
        "valid_except_hygiene": rec.get("valid_except_hygiene", rec.get("valid")),
        "busy": bool(rec.get("busy")),
        "quota_percent": rec.get("quota_percent"),
        "nr_throttled": rec.get("scope", {}).get("nr_throttled"),
        "scope_cpu_s": rec.get("scope", {}).get("cpu_usage_s"),
    }


def diagnostic(rows: list[dict]) -> dict:
    """Injection start on the song clock per replay of the sequential diagnostic run."""
    got = [
        (r["total"], r["injection"]["offset_s"], r["injection"]["agree"])
        for r in rows
        if "injection" in r
    ]
    return {
        "replays": len(got),
        "totals": [g[0] for g in got],
        "injection_offset_s": [g[1] for g in got],
        "agree": [g[2] for g in got],
    }


def attribute(a: argparse.Namespace, work: Path, corpus_dir: Path) -> dict:
    """Per perfect take of a `--pitch-log` run: the rules of report §8.1 (WP-M2-32)."""
    from usn import codec

    take_run = work / (a.take_run or TAKES)
    index = json.loads((take_run / "index.json").read_text())
    records, _ = corpus.load_manifest(work / "manifests/corpus.jsonl")
    by_id = {r["id"]: r for r in records}
    run = work / "runs" / a.run_id
    log = _done(run / "replays.jsonl")
    takes = {}
    for t in index["takes"]:
        tid = t["take_id"]
        rows = [r for r in log if r["take_id"] == tid and "total" in r and "pitch_log" in r]
        if t["family"] != "perfect" or not rows:
            continue
        model = codec.parse(song_txt(corpus_dir, by_id, t["song_id"]).read_bytes()).model
        synth = json.loads((take_run / f"{tid}.synth.json").read_text())
        takes[tid] = attribute_take(model, synth["f0_100hz"], rows, run, synth["notes"])
    tails = [t for t in takes.values() if t["tail_take"]]
    sources = sorted({t["source"] for t in tails})
    return {
        "ok": True,
        "schema": "usn.scorebase-attribution/0",
        "wp": "WP-M2-32",
        "run": a.run_id,
        "takes": takes,
        "tail_takes": len(tails),
        "sources": sources,
    }


def build(a: argparse.Namespace, work: Path) -> dict:
    take_run, take2_run = work / (a.take_run or TAKES), work / (a.take2_run or TAKES2)
    index1 = json.loads((take_run / "index.json").read_text())
    runs = {"dev": a.dev, "sim": a.sim, **dict(x.split("=", 1) for x in a.extra)}
    logs = {k: _done(work / "runs" / v / "replays.jsonl") for k, v in runs.items() if v}
    report = {
        "schema": SCHEMA,
        "wp": "WP-M2-28",
        "credit": "none claimed",
        "kpi10": {
            "reference": kpi10(),
            **({"product": kpi10(a.score_impl.split())} if a.score_impl else {}),
        },
        "tl_k6": {k: tl_k6(rows, index1) for k, rows in logs.items()},
        "stamps": {
            k: sorted(
                {
                    (r["commit"], r["live_pitch"], r["lc"], r["host"], r.get("display", "?"))
                    for r in rows
                    if "lc" in r
                }
            )
            for k, rows in logs.items()
        },
    }
    report["rcsim"] = []
    for item in a.rcsim:
        label, run = item.split("=", 1)
        rec = rcsim_record(work, run)
        report["rcsim"].append({"label": label, **rec})
        if label in report["tl_k6"]:
            # a run with a violation or starved ballast credits no verdict (ADR-0018); a busy
            # host (hygiene only, metrics.md 0.14 §2.2 (a)) counts fully and is only flagged
            if not rec["valid_except_hygiene"]:
                report["tl_k6"][label]["run_valid"] = False
            if rec["busy"]:
                report["tl_k6"][label]["run_busy"] = True
    if a.diag:
        report["diagnostic"] = diagnostic(_done(work / "runs" / a.diag / "replays.jsonl"))
    if a.take2:
        index2 = json.loads((take2_run / "index.json").read_text())
        rows2 = _done(work / "runs" / a.take2 / "replays.jsonl")
        report["take_pairs"] = take_pairs(logs.get("dev", []), rows2, index1, index2)
        report["anchor"] = anchor(report["take_pairs"])
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-scorebase", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("replay")
    r.add_argument("--run-id", required=True)
    r.add_argument("--take-run", help=f"take run under USN_WORK_DIR (default {TAKES})")
    r.add_argument("--replays", type=int, default=repro.MIN_REPLAYS)
    r.add_argument("--only", action="append", help="only this take id (repeatable)")
    r.add_argument(
        "--pitch-log", action="store_true", help="diagnostic: injection start per replay"
    )
    r.add_argument(
        "--aligned",
        action="store_true",
        help="the product records its own output (sample-locked); misplaced replays are excluded",
    )
    r.add_argument("--latency-ms", type=float, default=0.0, help="aligned: loopback latency")
    r.add_argument("--lc", default="LC-1")
    r.add_argument("--host", default="RC-DEV", help="RC-DEV or RC-SIM (stamp only)")
    r.add_argument("--display", choices=("gamescope", "window", "headless"), default="gamescope")
    at = sub.add_parser("attribute", help="WP-M2-32: source of the low tail of a --pitch-log run")
    at.add_argument("--run-id", required=True)
    at.add_argument("--take-run")
    at.add_argument("--out", type=Path, required=True)
    rp = sub.add_parser("report")
    rp.add_argument("--dev", required=True, help="run id of the RC-DEV replays")
    rp.add_argument("--sim", help="run id of the RC-SIM repeat")
    rp.add_argument("--take2", help="run id of the take-2 replays")
    rp.add_argument("--score-impl", help="product scoring binary for the KPI-10 cross-check")
    rp.add_argument("--extra", action="append", default=[], help="LABEL=RUN_ID, e.g. sim_invalid")
    rp.add_argument(
        "--rcsim",
        action="append",
        default=[],
        help="LABEL=RC-SIM run id (record), LABEL as in --sim/--extra",
    )
    rp.add_argument("--diag", help="run id of the sequential injection diagnostic")
    rp.add_argument("--take-run")
    rp.add_argument("--take2-run")
    rp.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
        if a.cmd == "report":
            result = build(a, work)
        else:
            result = (replay if a.cmd == "replay" else attribute)(
                a, work, resolve("USN_CORPUS_DIR")
            )
        if a.cmd in ("report", "attribute"):
            a.out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            result = {"ok": True, "out": str(a.out)}
    except PathError as e:
        return fail_json(e)
    except (OSError, ValueError, KeyError, RuntimeError, corpus.CorpusError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2
    print(json.dumps(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
