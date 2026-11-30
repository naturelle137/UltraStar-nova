# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.metrics: SP-K1 (a) VLI, SP-K2, SP-K3, SP-K4 exactly per their KPI blocks (WP-M1-17).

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
from collections.abc import Sequence
from pathlib import Path

from usn import audio

METRICS_MD_VERSION = "0.6"
KPI_VERSIONS = {"SP-K1": 1, "SP-K2": 1, "SP-K3": 1, "SP-K4": 1}  # block `version` in metrics.md
EPS = 1e-9  # tolerance edges are inclusive; absorbs float noise
PITCHED = ("normal", "golden")  # freestyle/rap carry no pitch truth (as usn.gt)

# KPI-block parameters
K2_TOL_SEMITONES = 1.0
K3_ONSET_TOL_S = 0.05  # mir_eval transcription convention
K4_SYLLABLE_TOL_S = 0.3
K4_LINE_TOL_S = 0.5
K4_MIN_SONGS = 10  # languages with fewer songs are reported, not judged
BOOTSTRAP = {"resamples": 2000, "seed": 1, "confidence": 0.95}  # KPI-G08 (seed recorded)
# SP-K1 (a): the block fixes the median over reference-note frames of the harmonic salience
# difference in dB; the frame analysis is not specified there [PROPOSAL].
VLI_PARAMS = {"frame_s": 0.04, "hop_s": 0.05, "harmonics": 4, "window": "hann", "floor": 1e-12}


class MetricNotImplementedError(NotImplementedError):
    """SP-K5..SP-K7 are hooks: they fail loudly rather than return a number."""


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
    """One-to-one matching by maximum time overlap (greedy, largest overlap first).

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
    overlap-matched notes (global transposition, semitones), and the match share after the best
    global offset (generated notes moved by minus the SP-K3 GAP error; diagnostic)."""
    out = _k2_shares(ref, gen, tol)
    pairs = match_notes(ref, gen)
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
        "stamp": stamp("SP-K2", tolerance_semitones=tol, matching="overlap, octave-folded"),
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
    GAP error (ms, generated minus reference, median) of overlap-matched notes, onset F-measure
    (±50 ms), tempo ratio error |bpm_gen / bpm_ref - 1| when both BPM are given."""
    pairs = match_notes(ref, gen)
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


def share_within(per_song: Sequence[dict], limit_ms: float) -> dict:
    """KPI F/Q form: share of songs with (i) and (ii) both <= limit_ms, Wilson CI. A song
    without a matched note fails (no timing was produced)."""
    ok = sum(
        1
        for p in per_song
        if p["n_matched"]
        and p["median_abs_onset_ms"] <= limit_ms + EPS
        and p["abs_gap_error_ms"] <= limit_ms + EPS
    )
    n = len(per_song)
    return {
        "limit_ms": limit_ms,
        "songs": n,
        "ok": ok,
        "share": ok / n if n else None,
        "ci95": wilson(ok, n),
    }


def sp_k3(songs: Sequence[dict], onset_tol_s: float = K3_ONSET_TOL_S) -> dict:
    """Aggregate over songs `{"id", "ref", "gen", optional "bpm_ref", "bpm_gen"}`."""
    per = {
        s["id"]: sp_k3_song(s["ref"], s["gen"], s.get("bpm_ref"), s.get("bpm_gen"), onset_tol_s)
        for s in songs
    }
    keys = ("median_abs_onset_ms", "abs_gap_error_ms", "onset_f", "tempo_ratio_error")
    return {
        "stamp": stamp("SP-K3", onset_tolerance_s=onset_tol_s, matching="overlap"),
        "per_song": per,
        "macro": {k: macro([p[k] for p in per.values()]) for k in keys},
        "share_within": {str(ms): share_within(list(per.values()), ms) for ms in (100, 50)},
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


def sp_k4_song(
    ref: Sequence[dict],
    aligned: Sequence[dict | None],
    syllable_tol_s: float = K4_SYLLABLE_TOL_S,
    line_tol_s: float = K4_LINE_TOL_S,
) -> dict:
    """Syllable and line share of one song. `aligned` is the aligned lyrics in reference order
    (the text is known, so syllables correspond by position); None = syllable not placed (miss)."""
    if len(aligned) != len(ref):
        raise ValueError(f"aligned has {len(aligned)} syllables, reference {len(ref)}")

    def hit(i: int, tol: float) -> bool:
        a = aligned[i]
        return a is not None and abs(a["onset_s"] - ref[i]["onset_s"]) <= tol + EPS

    lines = _line_starts(ref)
    syl = sum(hit(i, syllable_tol_s) for i in range(len(ref)))
    lin = sum(hit(i, line_tol_s) for i in lines)
    return {
        "n_syllables": len(ref),
        "n_lines": len(lines),
        "syllable_share": syl / len(ref) if ref else None,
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


def sp_k1_vli(
    ref: Sequence[dict], mix: Sequence[float], accompaniment: Sequence[float], rate: int
) -> dict:
    """Vocal leakage index of one song (dB, more negative = better): median over reference-note
    frames of salience(accompaniment) - salience(mix) at the reference pitch. Frames are
    VLI_PARAMS['frame_s'] long every 'hop_s', centred inside a voiced reference note and fully
    inside the audio. No frame -> `vli_db` None (undefined)."""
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
    return {
        "stamp": stamp("SP-K1", procedure="a", **VLI_PARAMS),
        "frames": len(diffs),
        "vli_db": statistics.median(diffs) if diffs else None,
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


# ---------------------------------------------------------------- hooks
def _hook(kpi: str):
    def fail(*_a, **_k):
        raise MetricNotImplementedError(f"{kpi} is not implemented (hook, WP-M1-17)")

    fail.__name__ = kpi.lower().replace("-", "_")
    return fail


sp_k5 = _hook("SP-K5")
sp_k6 = _hook("SP-K6")
sp_k7 = _hook("SP-K7")
