# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.metrics: SP-K1 (a) VLI, SP-K2..SP-K7 exactly per their KPI blocks (WP-M1-17);
TL-K4.S and TL-K3.S on live-pitch frame streams (WP-M1-42).

Definitions: docs/strategy/metrics.md §6.2 (KPI blocks, common rules for SP-K2..K5).
Notes are dicts as in `usn.gt` annotations: `onset_s`, `offset_s`, `pitch` (MIDI), optional
`kind` (default "normal"), `voice`, `line`. Reference = ground truth (SP-C2), `gen` = candidate.

Per-song functions (`sp_k2_song`, ...) return the diagnostics of one song; the aggregators
(`sp_k2`, `sp_k3`, `sp_k4`) macro-average over songs (KPI-G08: song is the unit; mean with
song-level bootstrap CI, 2000 resamples, fixed seed) and stamp KPI block versions (KPI-G42).
Undefined values (no voiced reference time, no matched note) are None and left out of the macro.
Everything is deterministic: no clock, no unseeded randomness.

Duets: notes of different voices overlap in time, so evaluate one voice per call.

Numeric parameters marked [PROPOSAL] are not in a KPI block; they are stamped with every result.
"""

import cmath
import functools
import math
import random
import statistics
import unicodedata
from collections import Counter
from collections.abc import Sequence
from itertools import accumulate
from operator import sub
from pathlib import Path

from usn import audio, stats

METRICS_MD_VERSION = "0.15"
KPI_VERSIONS = {
    "SP-K1": 3,
    "SP-K2": 3,
    "SP-K3": 3,
    "SP-K4": 3,
    "SP-K5": 1,
    "SP-K6": 1,
    "SP-K7": 1,
    "TL-K3": 1,
    "TL-K4": 2,
}  # block `version` in metrics.md
EPS = 1e-9  # tolerance edges are inclusive; absorbs float noise
PITCHED = ("normal", "golden")  # freestyle/rap carry no pitch truth (as usn.gt)

# KPI-block parameters
OFFSET_BIN_S = 0.01  # global offset estimate before note matching (common rules SP-K2..K5)
OFFSET_KERNEL_BINS = 10  # triangular kernel, zero from +-110 ms on
_MATCHING = f"overlap after onset-histogram offset ({OFFSET_BIN_S} s, +-{OFFSET_KERNEL_BINS} bins)"
K2_TOL_SEMITONES = 1.0
K3_ONSET_TOL_S = 0.05  # mir_eval transcription convention
K4_SYLLABLE_TOL_S = 0.3
K4_LINE_TOL_S = 0.5
K4_MIN_SONGS = 10  # languages with fewer songs are reported, not judged
BOOTSTRAP = {"resamples": 2000, "seed": 1, "confidence": 0.95}  # KPI-G08 (seed recorded)
# TL-K4.S / TL-K3.S: the blocks fix RPA at 50 cents and the error e = detected - true; the frame
# matching and the onset match window are not specified there [PROPOSAL], stamped with results.
TLK4S_CENTS = 50.0
TLK_FRAME_MATCH_S = 0.025  # a truth frame is judged on the nearest detected frame within this
TLK3S_MATCH_WINDOW_S = 0.25  # a detected onset pairs with a true onset within this
# TL-K4 version 2: a tracked reference frame is voiced only if the take sounds at its time
TLK4S_SILENT_DBFS = -50.0
TLK4S_LEVEL_WINDOW_S = 0.01
# SP-K1 (a): the block fixes the median over reference-note frames of the harmonic salience
# difference in dB; the frame analysis is not specified there [PROPOSAL].
VLI_PARAMS = {"frame_s": 0.04, "hop_s": 0.05, "harmonics": 4, "window": "hann", "floor": 1e-12}
LEVEL_GUARD_S = (
    0.1  # SP-K1 version 3: off-note samples lie outside every reference note by this margin
)


def stamp(kpi: str, **params) -> dict:
    return {
        "kpi": kpi,
        "kpi_version": KPI_VERSIONS[kpi],
        "metrics_md": METRICS_MD_VERSION,
        "params": params,
    }


# ---------------------------------------------------------------- statistics (KPI-G08)
def bootstrap_ci(values: Sequence[float]) -> tuple[float, float] | None:
    """Song-level percentile bootstrap of the mean; None for no values."""
    if not values:
        return None
    rng = random.Random(BOOTSTRAP["seed"])
    n = len(values)
    means = sorted(
        sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(BOOTSTRAP["resamples"])
    )
    lo = (1 - BOOTSTRAP["confidence"]) / 2
    last = len(means) - 1
    return means[round(lo * last)], means[round((1 - lo) * last)]


def wilson(successes: int, n: int, z: float = 1.959963984540054) -> tuple[float, float] | None:
    """Wilson score interval of a share (KPI-G08)."""
    if n == 0:
        return None
    p = successes / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def macro(values: Sequence[float | None]) -> dict:
    """n, mean, median, 95 % CI over the songs where the value is defined."""
    vals = [v for v in values if v is not None]
    return {
        "n": len(vals),
        "n_undefined": len(values) - len(vals),
        "mean": sum(vals) / len(vals) if vals else None,
        "median": statistics.median(vals) if vals else None,
        "ci95": bootstrap_ci(vals),
    }


# ---------------------------------------------------------------- matching
def _overlap(a: dict, b: dict) -> float:
    return min(a["offset_s"], b["offset_s"]) - max(a["onset_s"], b["onset_s"])


def match_notes(ref: Sequence[dict], gen: Sequence[dict]) -> list[tuple[int, int]]:
    """One-to-one matching by maximum time overlap (greedy, largest overlap first), on the times
    as given; the SP-K measures use `match_aligned`.

    Ties break on lower reference index, then lower generated index. Returns (ref, gen) index
    pairs sorted by reference index. Notes without positive overlap are never matched.
    """
    cands = []
    for i, r in enumerate(ref):
        for j, g in enumerate(gen):
            if (ov := _overlap(r, g)) > EPS:
                cands.append((-ov, i, j))
    used_r, used_g, pairs = set(), set(), []
    for _, i, j in sorted(cands):
        if i not in used_r and j not in used_g:
            used_r.add(i)
            used_g.add(j)
            pairs.append((i, j))
    return sorted(pairs)


def global_offset_s(ref: Sequence[dict], gen: Sequence[dict]) -> float:
    """Global offset of `gen` against `ref` (s, positive = generated late), independent of any
    note matching: the peak of the histogram of all onset differences (generated minus reference,
    OFFSET_BIN_S bins, smoothed with a triangular kernel). Ties go to the smaller |offset|, then
    the earlier one; 0 if either side has no note."""
    starts = [r["onset_s"] for r in ref]
    votes = Counter(round((g["onset_s"] - r) / OFFSET_BIN_S) for g in gen for r in starts)
    if not votes:
        return 0.0
    # triangular kernel = two box sums of width w (prefix sums over the dense histogram), which
    # moves a vote at bin b to the peak index b - low + 2 * w
    w = OFFSET_KERNEL_BINS + 1
    low = min(votes)
    dense = [0] * (max(votes) - low + 3 * w)
    for b, count in votes.items():
        dense[b - low + w + 1] = count
    for _ in range(2):
        total = list(accumulate(dense))
        dense = total[:w] + list(map(sub, total[w:], total))
    # a sum of triangles peaks on one of their centres, so only occupied bins are candidates
    return min(votes, key=lambda b: (-dense[b - low + 2 * w], abs(b), b)) * OFFSET_BIN_S


def match_aligned(ref: Sequence[dict], gen: Sequence[dict]) -> list[tuple[int, int]]:
    """SP-K note matching: `match_notes` after removing the estimated global offset, so that an
    offset beyond the note spacing does not pair notes with their neighbours. Deviations of the
    returned pairs are to be measured on the unshifted times."""
    return match_notes(ref, _shifted(gen, -global_offset_s(ref, gen)))


def _union_length(intervals: list[tuple[float, float]]) -> float:
    total, end = 0.0, -math.inf
    for lo, hi in sorted(intervals):
        if hi > end:
            total += hi - max(lo, end)
            end = hi
    return total


def fold(semitones: float) -> float:
    """Signed pitch difference folded into [-6, 6) (octave-agnostic)."""
    return (semitones + 6) % 12 - 6


# ---------------------------------------------------------------- SP-K2
def _shifted(notes: Sequence[dict], dt: float) -> list[dict]:
    return [n | {"onset_s": n["onset_s"] + dt, "offset_s": n["offset_s"] + dt} for n in notes]


def _k2_shares(ref: Sequence[dict], gen: Sequence[dict], tol: float) -> dict:
    voiced = [r for r in ref if r.get("kind", "normal") in PITCHED]
    total = sum(r["offset_s"] - r["onset_s"] for r in voiced)
    if total <= 0:
        return {"voiced_s": 0.0, "match": None, "exact": None, "octave_error": None}
    match = exact = octave = 0.0
    for r in voiced:
        m, e, o = [], [], []
        for g in gen:
            if _overlap(r, g) <= EPS:
                continue
            seg = (max(r["onset_s"], g["onset_s"]), min(r["offset_s"], g["offset_s"]))
            raw = g["pitch"] - r["pitch"]
            if abs(fold(raw)) <= tol + EPS:
                m.append(seg)
                if abs(raw) <= EPS:
                    e.append(seg)
                elif abs(raw) > tol + EPS:
                    o.append(seg)  # right pitch class, wrong octave
        match += _union_length(m)
        exact += _union_length(e)
        octave += _union_length(o)
    return {
        "voiced_s": total,
        "match": match / total,
        "exact": exact / total,
        "octave_error": octave / total,
    }


def sp_k2_song(ref: Sequence[dict], gen: Sequence[dict], tol: float = K2_TOL_SEMITONES) -> dict:
    """Note-time pitch match of one song: share of voiced reference time covered by generated
    notes within ±tol semitones (octave-folded). Also: exact (0 semitones) share, octave-error
    share (pitch class right, octave wrong), median signed folded pitch deviation of the
    matched notes (global transposition, semitones), and the match share after the best
    global offset (generated notes moved by minus the SP-K3 GAP error; diagnostic)."""
    out = _k2_shares(ref, gen, tol)
    pairs = match_aligned(ref, gen)
    devs = [fold(gen[j]["pitch"] - ref[i]["pitch"]) for i, j in pairs]
    out["transposition_semitones"] = statistics.median(devs) if devs else None
    onset_devs = [gen[j]["onset_s"] - ref[i]["onset_s"] for i, j in pairs]
    offset = statistics.median(onset_devs) if onset_devs else 0.0
    out["offset_s"] = offset
    out["match_after_offset"] = _k2_shares(ref, _shifted(gen, -offset), tol)["match"]
    return out


def sp_k2(songs: Sequence[dict], tol: float = K2_TOL_SEMITONES) -> dict:
    """Aggregate over songs `{"id", "ref", "gen"}`: macro of every per-song share."""
    per = {s["id"]: sp_k2_song(s["ref"], s["gen"], tol) for s in songs}
    keys = ("match", "exact", "octave_error", "match_after_offset")
    return {
        "stamp": stamp("SP-K2", tolerance_semitones=tol, matching=_MATCHING + ", octave-folded"),
        "per_song": per,
        "macro": {k: macro([p[k] for p in per.values()]) for k in keys},
    }


# ---------------------------------------------------------------- SP-K3
def onset_f_measure(ref_onsets: Sequence[float], gen_onsets: Sequence[float], tol: float) -> dict:
    """Pitch-agnostic onset F-measure, maximum one-to-one matching within ±tol (inclusive)."""
    r, g = sorted(ref_onsets), sorted(gen_onsets)
    i = j = hits = 0
    while i < len(r) and j < len(g):
        if abs(r[i] - g[j]) <= tol + EPS:
            hits += 1
            i += 1
            j += 1
        elif g[j] < r[i]:
            j += 1
        else:
            i += 1
    return {
        "precision": hits / len(g) if g else None,
        "recall": hits / len(r) if r else None,
        "f": 2 * hits / (len(r) + len(g)) if (r or g) else None,
    }


def sp_k3_song(
    ref: Sequence[dict],
    gen: Sequence[dict],
    bpm_ref: float | None = None,
    bpm_gen: float | None = None,
    onset_tol_s: float = K3_ONSET_TOL_S,
) -> dict:
    """Timing of one song, all notes (pitch-agnostic): median |onset deviation| (ms) and signed
    GAP error (ms, generated minus reference, median) of matched notes, onset F-measure
    (±50 ms), tempo ratio error |bpm_gen / bpm_ref - 1| when both BPM are given."""
    pairs = match_aligned(ref, gen)
    devs = [(gen[j]["onset_s"] - ref[i]["onset_s"]) * 1000 for i, j in pairs]
    f = onset_f_measure([n["onset_s"] for n in ref], [n["onset_s"] for n in gen], onset_tol_s)
    gap = statistics.median(devs) if devs else None
    return {
        "n_ref": len(ref),
        "n_gen": len(gen),
        "n_matched": len(pairs),
        "median_abs_onset_ms": statistics.median(abs(d) for d in devs) if devs else None,
        "gap_error_ms": gap,
        "abs_gap_error_ms": abs(gap) if devs else None,
        "onset_f": f["f"],
        "onset_precision": f["precision"],
        "onset_recall": f["recall"],
        "tempo_ratio_error": abs(bpm_gen / bpm_ref - 1) if bpm_ref and bpm_gen else None,
    }


def median_over_songs(values: Sequence[float | None]) -> dict:
    """KPI F/Q value of SP-K3: median over songs. A song without a matched note (None) ranks above
    every limit; `value` is None when the median is such a song."""
    vals = [math.inf if v is None else v for v in values]
    if not vals:
        return {"songs": 0, "value": None, "ci95": None}
    ci = stats.bootstrap(
        [[v] for v in vals], statistics.median, BOOTSTRAP["seed"], BOOTSTRAP["resamples"]
    )
    finite = lambda v: v if math.isfinite(v) else None  # noqa: E731
    return {
        "songs": len(vals),
        "value": finite(statistics.median(vals)),
        "ci95": (finite(ci["lower"]), finite(ci["upper"])),
    }


def sp_k3(songs: Sequence[dict], onset_tol_s: float = K3_ONSET_TOL_S) -> dict:
    """Aggregate over songs `{"id", "ref", "gen", optional "bpm_ref", "bpm_gen"}`."""
    per = {
        s["id"]: sp_k3_song(s["ref"], s["gen"], s.get("bpm_ref"), s.get("bpm_gen"), onset_tol_s)
        for s in songs
    }
    keys = ("median_abs_onset_ms", "abs_gap_error_ms", "onset_f", "tempo_ratio_error")
    return {
        "stamp": stamp("SP-K3", onset_tolerance_s=onset_tol_s, matching=_MATCHING),
        "per_song": per,
        "macro": {k: macro([p[k] for p in per.values()]) for k in keys},
        "median_over_songs": {
            k: median_over_songs([p[k] for p in per.values()])
            for k in ("median_abs_onset_ms", "abs_gap_error_ms")
        },
    }


# ---------------------------------------------------------------- SP-K4
def _line_starts(ref: Sequence[dict]) -> list[int]:
    """Index of the first note of every (voice, line) in reference order."""
    seen, firsts = set(), []
    for i, n in enumerate(ref):
        key = (n.get("voice", 0), n.get("line", 0))
        if key not in seen:
            seen.add(key)
            firsts.append(i)
    return firsts


def _is_text_syllable(note: dict) -> bool:
    """SP-K4 version 3: a reference note counts when its syllable text has a letter or digit.
    Continuation notes (`~`) and punctuation-only notes do not; a note without a text string is
    counted (the text is not known)."""
    text = note.get("syllable")
    return not isinstance(text, str) or any(c.isalnum() for c in text)


def sp_k4_song(
    ref: Sequence[dict],
    aligned: Sequence[dict | None],
    syllable_tol_s: float = K4_SYLLABLE_TOL_S,
    line_tol_s: float = K4_LINE_TOL_S,
) -> dict:
    """Syllable and line share of one song. `aligned` is the aligned lyrics in reference order
    (the text is known, so syllables correspond by position); None = syllable not placed (miss).
    The syllable share counts text syllables only (`n_uncounted` = notes left out)."""
    if len(aligned) != len(ref):
        raise ValueError(f"aligned has {len(aligned)} syllables, reference {len(ref)}")

    def hit(i: int, tol: float) -> bool:
        a = aligned[i]
        return a is not None and abs(a["onset_s"] - ref[i]["onset_s"]) <= tol + EPS

    lines = _line_starts(ref)
    text = [i for i in range(len(ref)) if _is_text_syllable(ref[i])]
    syl = sum(hit(i, syllable_tol_s) for i in text)
    lin = sum(hit(i, line_tol_s) for i in lines)
    return {
        "n_syllables": len(text),
        "n_uncounted": len(ref) - len(text),
        "n_lines": len(lines),
        "syllable_share": syl / len(text) if text else None,
        "line_share": lin / len(lines) if lines else None,
    }


def sp_k4(
    songs: Sequence[dict],
    syllable_tol_s: float = K4_SYLLABLE_TOL_S,
    line_tol_s: float = K4_LINE_TOL_S,
) -> dict:
    """Aggregate over songs `{"id", "language", "ref", "aligned"}`, per language. Languages
    with fewer than K4_MIN_SONGS songs are reported with `judged: false`."""
    per = {}
    for s in songs:
        row = sp_k4_song(s["ref"], s["aligned"], syllable_tol_s, line_tol_s)
        per[s["id"]] = row | {"language": s["language"]}
    by_lang: dict[str, dict] = {}
    for lang in sorted({p["language"] for p in per.values()}):
        rows = [p for p in per.values() if p["language"] == lang]
        by_lang[lang] = {
            "songs": len(rows),
            "judged": len(rows) >= K4_MIN_SONGS,
            "syllable_share": macro([p["syllable_share"] for p in rows]),
            "line_share": macro([p["line_share"] for p in rows]),
        }
    return {
        "stamp": stamp(
            "SP-K4", syllable_tol_s=syllable_tol_s, line_tol_s=line_tol_s, min_songs=K4_MIN_SONGS
        ),
        "per_song": per,
        "per_language": by_lang,
    }


# ---------------------------------------------------------------- TL-K4.S / TL-K3.S (WP-M1-42)
# Frame stream (DR-IF07): dicts {"t_s": song time after latency compensation, "f0_hz": float or
# None (unvoiced), "confidence": optional, "onset": optional bool}, sorted by t_s.
# Truth JSON: {"frames": [{"t_s", "f0_hz" or None}, ...], "onsets_s": [...]} (reference-voiced
# frames carry f0_hz). `latency_s` is subtracted from the detected times first (measured offset).
def cents(f0_hz: float, ref_hz: float) -> float:
    return 1200 * math.log2(f0_hz / ref_hz)


def _nearest_frames(
    truth_t: Sequence[float], det: Sequence[dict], max_gap: float, latency_s: float
):
    """Index of the nearest detected frame (after latency shift) per truth time, or None."""
    times = [f["t_s"] - latency_s for f in det]
    out, j = [], 0
    for t in truth_t:
        while j + 1 < len(times) and abs(times[j + 1] - t) < abs(times[j] - t):
            j += 1
        out.append(j if times and abs(times[j] - t) <= max_gap + EPS else None)
    return out


def sounding_reference(truth: dict, samples: Sequence[float], rate: int) -> dict:
    """The reference of a recorded take without the frames at which the take is silent (RMS of
    `TLK4S_LEVEL_WINDOW_S` around `t_s` below `TLK4S_SILENT_DBFS`): a tracker with a long window
    reports a pitch beyond the ends of a note (TL-K4.S). `samples` are full scale +-1.0."""
    half = round(rate * TLK4S_LEVEL_WINDOW_S / 2)
    floor = 10 ** (TLK4S_SILENT_DBFS / 10)  # mean square

    def sounds(t_s: float) -> bool:
        i = round(t_s * rate)
        window = samples[max(i - half, 0) : i + half]
        return len(window) > 0 and sum(x * x for x in window) / len(window) >= floor

    return truth | {"frames": [f for f in truth["frames"] if sounds(f["t_s"])]}


def tl_k4s_perf(
    truth: dict, frames: Sequence[dict], latency_s: float = 0.0, tol_cents: float = TLK4S_CENTS
) -> dict:
    """Pitch accuracy of one performance. RPA = share of reference-voiced frames whose detected
    f0 is within tol_cents (octave errors are errors); `rpa_folded` ignores octaves;
    `octave_error` = right pitch class, wrong octave; `voicing_recall` = share of voiced truth
    frames detected voiced; `voicing_false_alarm` = share of unvoiced truth frames detected
    voiced. A truth frame without a detected frame nearby counts as unvoiced detection (missing
    output is a miss, not a false alarm). Undefined shares are None."""
    tf = truth["frames"]
    idx = _nearest_frames([f["t_s"] for f in tf], frames, TLK_FRAME_MATCH_S, latency_s)
    voiced = hit = folded = octave = det_voiced = unvoiced = false_alarm = covered = 0
    for t, i in zip(tf, idx, strict=True):
        covered += i is not None
        f0 = frames[i].get("f0_hz") if i is not None else None
        if t.get("f0_hz") is None:
            unvoiced += 1
            false_alarm += f0 is not None
            continue
        voiced += 1
        if f0 is None:
            continue
        det_voiced += 1
        err = cents(f0, t["f0_hz"])
        hit += abs(err) <= tol_cents + EPS
        folded += abs((err + 600) % 1200 - 600) <= tol_cents + EPS
        octave += abs(err) > tol_cents + EPS and abs((err + 600) % 1200 - 600) <= tol_cents + EPS

    def share(x: int, n: int) -> float | None:
        return x / n if n else None

    return {
        "n_voiced": voiced,
        "n_unvoiced": unvoiced,
        "coverage": share(covered, len(tf)),
        "rpa": share(hit, voiced),
        "rpa_folded": share(folded, voiced),
        "octave_error": share(octave, voiced),
        "voicing_recall": share(det_voiced, voiced),
        "voicing_false_alarm": share(false_alarm, unvoiced),
    }


def tl_k4s(performances: Sequence[dict], latency_s: float = 0.0) -> dict:
    """Aggregate over performances `{"id", "group", "truth", "frames"}` (group e.g. "sung" or
    "synthetic": the F/Q values differ per group); macro per group (KPI-G08)."""
    per = {
        p["id"]: tl_k4s_perf(p["truth"], p["frames"], latency_s) | {"group": p["group"]}
        for p in performances
    }
    keys = ("rpa", "rpa_folded", "octave_error", "voicing_recall", "voicing_false_alarm")
    return {
        "stamp": stamp(
            "TL-K4",
            sub="S",
            tolerance_cents=TLK4S_CENTS,
            frame_match_s=TLK_FRAME_MATCH_S,
            latency_s=latency_s,
        ),
        "per_performance": per,
        "per_group": {
            g: {k: macro([p[k] for p in per.values() if p["group"] == g]) for k in keys}
            for g in sorted({p["group"] for p in per.values()})
        },
    }


def _percentile(values: Sequence[float], q: float) -> float | None:
    """Nearest-rank percentile (q in (0, 1])."""
    if not values:
        return None
    s = sorted(values)
    return s[max(0, math.ceil(q * len(s)) - 1)]


def match_onsets(
    true_s: Sequence[float], det_s: Sequence[float], window: float
) -> list[tuple[int, int]]:
    """One-to-one pairing by smallest |difference| within window (greedy; ties to lower indices)."""
    cands = sorted(
        (abs(d - t), i, j)
        for i, t in enumerate(true_s)
        for j, d in enumerate(det_s)
        if abs(d - t) <= window + EPS
    )
    used_t, used_d, pairs = set(), set(), []
    for _, i, j in cands:
        if i not in used_t and j not in used_d:
            used_t.add(i)
            used_d.add(j)
            pairs.append((i, j))
    return sorted(pairs)


def tl_k3s_perf(
    truth: dict,
    frames: Sequence[dict],
    latency_s: float = 0.0,
    window_s: float = TLK3S_MATCH_WINDOW_S,
) -> dict:
    """Onset timing of one performance: e = detected - true (ms, song time) over matched onsets;
    signed median (bias), median |e|, p95 |e| (nearest rank), plus onset recall/precision."""
    true_s = sorted(truth["onsets_s"])
    det_s = [f["t_s"] - latency_s for f in frames if f.get("onset")]
    pairs = match_onsets(true_s, det_s, window_s)
    e = [(det_s[j] - true_s[i]) * 1000 for i, j in pairs]
    return {
        "n_true": len(true_s),
        "n_detected": len(det_s),
        "n_matched": len(pairs),
        "recall": len(pairs) / len(true_s) if true_s else None,
        "precision": len(pairs) / len(det_s) if det_s else None,
        "median_e_ms": statistics.median(e) if e else None,
        "median_abs_e_ms": statistics.median(abs(x) for x in e) if e else None,
        "p95_abs_e_ms": _percentile([abs(x) for x in e], 0.95),
        "errors_ms": e,
    }


def tl_k3s(
    performances: Sequence[dict], latency_s: float = 0.0, window_s: float = TLK3S_MATCH_WINDOW_S
) -> dict:
    """Aggregate over performances `{"id", "song", "truth", "frames"}`: macro over performances
    (KPI-G08) plus the pooled error distribution over all matched onsets (the block's F/Q form
    is a percentile over errors; pooled values are the judged figure, per-performance macro is
    the diagnostic) and the number of distinct songs (block asks for >= 5)."""
    per = {p["id"]: tl_k3s_perf(p["truth"], p["frames"], latency_s, window_s) for p in performances}
    pooled = [x for p in per.values() for x in p["errors_ms"]]
    keys = ("median_e_ms", "median_abs_e_ms", "p95_abs_e_ms", "recall", "precision")
    return {
        "stamp": stamp("TL-K3", sub="S", match_window_s=window_s, latency_s=latency_s),
        "songs": len({p["song"] for p in performances}),
        "per_performance": per,
        "pooled": {
            "n": len(pooled),
            "median_e_ms": statistics.median(pooled) if pooled else None,
            "p95_abs_e_ms": _percentile([abs(x) for x in pooled], 0.95),
        },
        "macro": {k: macro([p[k] for p in per.values()]) for k in keys},
    }


# ---------------------------------------------------------------- SP-K1 (a) VLI
def _hz(pitch: float) -> float:
    return 440.0 * 2 ** ((pitch - 69) / 12)


@functools.cache
def _hann(size: int) -> tuple[list[float], float]:
    win = [0.5 - 0.5 * math.cos(2 * math.pi * k / size) for k in range(size)]
    return win, sum(w * w for w in win)


def _salience_db(x: Sequence[float], start: int, size: int, rate: int, f0: float) -> float:
    """Harmonic salience at f0 in dB: summed Hann-windowed power at harmonics 1..H below Nyquist
    (single-bin DFT, power normalised by the window energy)."""
    win, energy = _hann(size)
    seg = [x[start + k] * win[k] for k in range(size)]
    total = 0.0
    for h in range(1, VLI_PARAMS["harmonics"] + 1):
        f = h * f0
        if f >= rate / 2:
            break
        rot = cmath.exp(-2j * math.pi * f / rate)
        acc, ph = 0j, 1 + 0j
        for v in seg:
            acc += v * ph
            ph *= rot
        total += abs(acc) ** 2 / energy
    return 10 * math.log10(total + VLI_PARAMS["floor"])


def sp_k1_level_change_db(
    ref: Sequence[dict], mix: Sequence[float], accompaniment: Sequence[float], rate: int
) -> float | None:
    """Accompaniment level change ΔL of one song (SP-K1 version 3, dB; 0 = level kept): energy of
    the accompaniment over the energy of the mix at all samples outside every reference note
    (all kinds) widened by LEVEL_GUARD_S. None when no such sample or an energy is zero."""
    n = min(len(mix), len(accompaniment))
    spans = sorted(
        (
            max(0, round((r["onset_s"] - LEVEL_GUARD_S) * rate)),
            min(n, round((r["offset_s"] + LEVEL_GUARD_S) * rate)),
        )
        for r in ref
    )
    em = ea = 0.0
    pos = 0
    for a, b in [*spans, (n, n)]:
        for i in range(pos, min(a, n)):
            em += mix[i] * mix[i]
            ea += accompaniment[i] * accompaniment[i]
        pos = max(pos, b)
    return 10 * math.log10(ea / em) if em > 0 and ea > 0 else None


def sp_k1_vli(
    ref: Sequence[dict], mix: Sequence[float], accompaniment: Sequence[float], rate: int
) -> dict:
    """Vocal leakage index of one song (dB, more negative = better): median over reference-note
    frames of salience(accompaniment) - salience(mix) at the reference pitch. Frames are
    VLI_PARAMS['frame_s'] long every 'hop_s', centred inside a voiced reference note and fully
    inside the audio. No frame -> `vli_db` None (undefined). `diffs_db` are the per-frame
    differences the median is taken over, in note and time order. Version 3 adds the level
    change `delta_l_db` (sp_k1_level_change_db) and `vli_l_db` = VLI - ΔL, which does not change
    when the whole accompaniment is scaled."""
    size = round(VLI_PARAMS["frame_s"] * rate)
    hop = VLI_PARAMS["hop_s"]
    n = min(len(mix), len(accompaniment))
    diffs = []
    for r in (r for r in ref if r.get("kind", "normal") in PITCHED):
        f0, k = _hz(r["pitch"]), math.ceil(r["onset_s"] / hop - EPS)
        while (t := k * hop) < r["offset_s"] - EPS:
            start = round(t * rate) - size // 2
            if start >= 0 and start + size <= n:
                a = _salience_db(accompaniment, start, size, rate, f0)
                m = _salience_db(mix, start, size, rate, f0)
                diffs.append(a - m)
            k += 1
    vli = statistics.median(diffs) if diffs else None
    level = sp_k1_level_change_db(ref, mix, accompaniment, rate)
    return {
        "stamp": stamp("SP-K1", procedure="a", level_guard_s=LEVEL_GUARD_S, **VLI_PARAMS),
        "frames": len(diffs),
        "vli_db": vli,
        "delta_l_db": level,
        "vli_l_db": vli - level if vli is not None and level is not None else None,
        "diffs_db": diffs,
    }


def _mono(path: Path) -> tuple[list[float], int]:
    chans, rate = audio.read_wav(path)
    return [sum(f) / len(chans) for f in zip(*chans, strict=True)], rate


def sp_k1_vli_files(ref: Sequence[dict], mix_wav: Path, accompaniment_wav: Path) -> dict:
    mix, rate = _mono(mix_wav)
    acc, rate2 = _mono(accompaniment_wav)
    if rate != rate2:
        raise ValueError(f"sample rates differ: {rate} vs {rate2}")
    return sp_k1_vli(ref, mix, acc, rate)


# ---------------------------------------------------------------- SP-K5
def normalise_text(text: str) -> str:
    """SP-K5 normalisation: lower case, punctuation and hyphen/syllable separators ("-", "~")
    removed (syllables join), whitespace collapsed; numerals stay as written."""
    kept = "".join(
        c for c in text.lower() if c not in "-~" and not unicodedata.category(c).startswith("P")
    )
    return " ".join(kept.split())


def _edit_distance(a: Sequence, b: Sequence) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def sp_k5_song(ref: str, hyp: str) -> dict:
    """WER (words) and CER (characters incl. single spaces) of one song; None for an empty
    normalised reference (no denominator)."""
    r, h = normalise_text(ref), normalise_text(hyp)
    rw, hw = r.split(), h.split()
    return {
        "ref_words": len(rw),
        "ref_chars": len(r),
        "wer": _edit_distance(rw, hw) / len(rw) if rw else None,
        "cer": _edit_distance(r, h) / len(r) if r else None,
    }


def sp_k5(songs: Sequence[dict]) -> dict:
    """Aggregate over songs `{"id", "language", "ref", "hyp"}` (text), macro per language. The
    F anchor (SP-K4 F on recognised text) and Q (TH-X) are not judged here."""
    per = {s["id"]: sp_k5_song(s["ref"], s["hyp"]) | {"language": s["language"]} for s in songs}
    by_lang = {}
    for lang in sorted({p["language"] for p in per.values()}):
        rows = [p for p in per.values() if p["language"] == lang]
        by_lang[lang] = {
            "songs": len(rows),
            "wer": macro([p["wer"] for p in rows]),
            "cer": macro([p["cer"] for p in rows]),
        }
    return {
        "stamp": stamp("SP-K5", normalisation="lower,-punct,-hyphen/~,collapse-ws"),
        "per_song": per,
        "per_language": by_lang,
        "judged": False,
    }


# ---------------------------------------------------------------- SP-K6
def _ranks(values: Sequence[float]) -> list[float]:
    """Average ranks (ties share the mean of their positions)."""
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(x: Sequence[float], y: Sequence[float]) -> float | None:
    """Spearman rho (Pearson on average ranks); None for n < 2 or a constant series."""
    if len(x) < 2:
        return None
    rx, ry = _ranks(x), _ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    if sxx == 0 or syy == 0:
        return None
    return sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True)) / math.sqrt(sxx * syy)


def _k6r_stats(auto: Sequence[float], classic: Sequence[float]) -> dict:
    delta = [a - c for a, c in zip(auto, classic, strict=True)]
    return {
        "bias": sum(delta) / len(delta) if delta else None,
        "sd": statistics.stdev(delta) if len(delta) > 1 else None,
        "rho": spearman(auto, classic),
    }


def sp_k6_s(ratios: Sequence[float]) -> dict:
    """SP-K6.S: per-song perfect-performance score ratios -> median and 10th percentile."""
    return {
        "stamp": stamp("SP-K6", part="S"),
        "n": len(ratios),
        "median": statistics.median(ratios) if ratios else None,
        "p10": _percentile(ratios, 0.10),
    }


def sp_k6_r(
    auto: Sequence[float],
    classic: Sequence[float],
    sigma_take: float | None = None,
    rho_take: float | None = None,
) -> dict:
    """SP-K6.R on paired scores (% of max score) of the same performances: bias = mean delta
    (auto - classic), SD(delta) (sample), Spearman rho. Bootstrap over performances (seeded;
    resamples where a statistic is undefined are skipped for that statistic).
    F (SD <= 2 sigma, |bias| <= 1 sigma; point estimates) and Q (SD <= 1 sigma, |bias| <= 0.5
    sigma, rho >= rho_take; one-sided 95 % bounds, KPI-G06) are judged only when sigma_take and
    (for Q) rho_take are given; an undefined statistic is never judged (None)."""
    if len(auto) != len(classic):
        raise ValueError("auto and classic scores must pair up")
    n = len(auto)
    point = _k6r_stats(auto, classic)
    rng = random.Random(BOOTSTRAP["seed"])
    draws = []
    for _ in range(BOOTSTRAP["resamples"] if n else 0):
        idx = [rng.randrange(n) for _ in range(n)]
        draws.append(_k6r_stats([auto[i] for i in idx], [classic[i] for i in idx]))

    def bound(key: str, q: float) -> float | None:
        vals = [d[key] for d in draws if d[key] is not None]
        return _percentile(vals, q) if vals else None

    bounds = {
        "bias_lo": bound("bias", 0.05),
        "bias_hi": bound("bias", 0.95),
        "sd_hi": bound("sd", 0.95),
        "rho_lo": bound("rho", 0.05),
    }

    def le(value: float | None, limit: float) -> bool | None:
        return None if value is None else value <= limit + EPS

    def both(*checks: bool | None) -> bool | None:
        return None if None in checks else all(checks)

    f = q = None
    if sigma_take is not None:
        abs_bias = None if point["bias"] is None else abs(point["bias"])
        f = both(le(point["sd"], 2 * sigma_take), le(abs_bias, sigma_take))
        if rho_take is not None:
            worst = (
                None
                if bounds["bias_lo"] is None or bounds["bias_hi"] is None
                else max(abs(bounds["bias_lo"]), abs(bounds["bias_hi"]))
            )
            rho_ok = None if bounds["rho_lo"] is None else bounds["rho_lo"] >= rho_take - EPS
            q = both(le(bounds["sd_hi"], sigma_take), le(worst, 0.5 * sigma_take), rho_ok)
    return {
        "stamp": stamp("SP-K6", part="R", sigma_take=sigma_take, rho_take=rho_take),
        "n": n,
        **point,
        "bounds95_one_sided": bounds,
        "ci95_bias": bootstrap_ci([a - c for a, c in zip(auto, classic, strict=True)]),
        "f_holds": f,
        "q_holds": q,
    }


# ---------------------------------------------------------------- SP-K7
READY_VERDICTS = ("playable", "playable-reduced")
NOT_READY_VERDICTS = ("fallback", "failed")


def _share(k: int, n: int) -> dict:
    return {"k": k, "n": n, "value": k / n if n else None, "ci95": wilson(k, n)}


def sp_k7(songs: Sequence[dict]) -> dict:
    """Songs `{"id", "verdict", "ap"}` (verdict in playable / playable-reduced / fallback /
    failed; ap = oracle bool). FR = P(not AP | ready), MR = P(not ready | AP), B = P(not AP),
    verdict shares, all with Wilson bounds; zero denominators are None. F: upper FR bound < B
    (None if undefined). Q is TH-X: never judged."""
    for s in songs:
        if s["verdict"] not in READY_VERDICTS + NOT_READY_VERDICTS:
            raise ValueError(f"unknown readiness verdict {s['verdict']!r}")
    n = len(songs)
    ready = [s for s in songs if s["verdict"] in READY_VERDICTS]
    ap = [s for s in songs if s["ap"]]
    fr = _share(sum(not s["ap"] for s in ready), len(ready))
    mr = _share(sum(s["verdict"] in NOT_READY_VERDICTS for s in ap), len(ap))
    base = _share(n - len(ap), n)
    f = None
    if fr["ci95"] is not None and base["value"] is not None:
        f = fr["ci95"][1] < base["value"]
    return {
        "stamp": stamp("SP-K7"),
        "n": n,
        "verdict_shares": {
            v: _share(sum(s["verdict"] == v for s in songs), n)
            for v in READY_VERDICTS + NOT_READY_VERDICTS
        },
        "fr": fr,
        "mr": mr,
        "b": base,
        "f_holds": f,
        "q_judged": False,
    }
