# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-degrade: VM-08 degradation injectors and sensitivity table (DR-EX06 tooling part).

Seeded injectors put controlled errors into song models v0 (`pitch`, `jitter`, `offset`,
`shift`); the driver scores DS-SYN perfect performances of the clean song against clean and
degraded data (SP-K6.S, metrics.md SP-K6) and reports the measured SP-K2/K3/K4 next to the
injected level. Tooling only: no threshold is proposed (F values stay with WP-M1-40), the output
is marked synthetic and is not usable for VM-10. A non-monotone SP-K6.S curve is reported, not
corrected. Level 0 of every injector returns an identical copy of the model.

Prototype assumptions (not decisions; listed in tools/README.md): P-1 pitch error = +3 semitones
on a seeded share of the pitched notes; P-2 onset jitter = Gaussian onset shift per note, a
note boundary shared with the previous note moves with it, clamped to 25 % of the adjacent
durations and to the free gap before the note; P-3 global offset moves the grid gap and every
note alike; P-4 syllable shift = the texts of a voice rotated by k notes; P-5 first voice only,
all songs equally weighted.
"""

import argparse
import copy
import json
import random
import statistics
import sys
from pathlib import Path

from usn import fixtures, gt, metrics, scoring, scoring_suite, songmodel
from usn.conformance import expected_model

SCHEMA = "usn.degrade-report/0"
STAMP = "usn.degrade/0-prototype synthetic"
PITCH_ERROR_SEMITONES = 3.0  # P-1: outside the +-1 semitone tolerance, not an octave
JITTER_CLAMP = 0.25  # P-2
CONTIGUOUS_S = 1e-5
K2_TOL = 0.15  # |measured error share - injected share|: count-based level vs time-weighted share
TIMING_TOL_MS = 1.0
SHARE_TOL = 1e-9
LEVELS = {
    "pitch": [0, 10, 30, 60, 100],  # % of pitched notes
    "jitter": [0, 25, 50, 100, 200],  # sigma in ms
    "offset": [0, 50, 100, 200],  # ms (overlap matching of SP-K3 fails beyond a note length)
    "shift": [0, 1, 2, 3],  # notes
}
UNITS = {"pitch": "% of pitched notes", "jitter": "ms sigma", "offset": "ms", "shift": "notes"}


def _rng(seed: int, name: str) -> random.Random:
    return random.Random(f"usn-degrade:{seed}:{name}")


def _finish(m: dict, origin: str | None = None) -> dict:
    m["provenance"]["stamp"] = STAMP
    if origin:
        m["provenance"]["origin"] = origin
    if problems := songmodel.verify_model(m):
        raise ValueError("degraded model invalid: " + "; ".join(problems[:3]))
    return m


def _voice_notes(m: dict) -> list[list[dict]]:
    return [[n for ln in v["lines"] for n in ln["notes"]] for v in m["voices"]]


def pitch_errors(model: dict, percent: float, seed: int = 1) -> dict:
    """+3 semitones on `percent` of the pitched notes (seeded nested selection)."""
    if not 0 <= percent <= 100:
        raise ValueError("percent must be within 0..100")
    m = copy.deepcopy(model)
    if not percent:
        return m
    pitched = [n for _, n in songmodel._notes(m) if n["kind"] in fixtures.PITCHED_KINDS]
    order = list(range(len(pitched)))
    _rng(seed, "pitch").shuffle(order)
    for i in order[: fixtures._share_count(len(pitched), percent)]:
        pitched[i]["pitch"] += PITCH_ERROR_SEMITONES
    return _finish(m)


def onset_jitter(model: dict, sigma_ms: float, seed: int = 1) -> dict:
    """Gaussian onset shift per note; durations follow the moved boundaries (P-2)."""
    if sigma_ms < 0:
        raise ValueError("sigma must be >= 0")
    m = copy.deepcopy(model)
    if not sigma_ms:
        return m
    rng = _rng(seed, "jitter")
    for notes in _voice_notes(m):
        s0 = [n["start_s"] for n in notes]
        d0 = [n["duration_s"] for n in notes]
        d = []
        for i in range(len(notes)):
            prev_end = s0[i - 1] + d0[i - 1] if i else 0.0
            gap = s0[i] - prev_end
            joined = i > 0 and gap <= CONTIGUOUS_S
            span = min(d0[i], d0[i - 1]) if joined else d0[i]
            lo = -JITTER_CLAMP * span if joined else -gap
            d.append(min(max(rng.gauss(0, sigma_ms / 1000), lo), JITTER_CLAMP * span))
        for i, n in enumerate(notes):
            end = s0[i] + d0[i]
            joined_next = i + 1 < len(notes) and s0[i + 1] - end <= CONTIGUOUS_S
            if joined_next:
                end += d[i + 1]
            n["start_s"] = s0[i] + d[i]
            n["duration_s"] = end - n["start_s"]
            if n["start_beat"] is not None:  # no longer on the classic grid
                n["start_beat"] = n["duration_beat"] = None
    return _finish(m, "auto")


def global_offset(model: dict, offset_ms: float, seed: int = 1) -> dict:
    """Grid gap and every note moved by `offset_ms` (beat fields stay valid)."""
    m = copy.deepcopy(model)
    if not offset_ms:
        return m
    m["timing"]["gap_s"] += offset_ms / 1000
    for notes in _voice_notes(m):
        for n in notes:
            n["start_s"] += offset_ms / 1000
    return _finish(m)


def syllable_shift(model: dict, k: int, seed: int = 1) -> dict:
    """Texts of every voice rotated by k notes: note i carries the syllable of note i+k."""
    m = copy.deepcopy(model)
    for notes in _voice_notes(m):
        if not k or not notes:
            continue
        texts = [n["text"] for n in notes]
        for i, n in enumerate(notes):
            n["text"] = texts[(i + k) % len(notes)]
    return m if not k else _finish(m)


INJECTORS = {
    "pitch": pitch_errors,
    "jitter": onset_jitter,
    "offset": global_offset,
    "shift": syllable_shift,
}


def untouched_ok(name: str, clean: dict, degraded: dict) -> bool:
    """Everything except the fields the injector targets (and the stamp) is unchanged."""

    def strip(model: dict) -> dict:
        m = copy.deepcopy(model)
        m["provenance"] = None
        field = {"pitch": "pitch", "shift": "text"}.get(name)
        for notes in _voice_notes(m):
            for n in notes:
                if field:
                    n[field] = None
                else:
                    n["start_s"] = n["duration_s"] = n["start_beat"] = n["duration_beat"] = None
        if name == "offset":
            m["timing"]["gap_s"] = None
        return m

    return strip(clean) == strip(degraded)


def _ref(model: dict) -> list[dict]:
    return [n for n in gt.derive(model)["notes"] if n["voice"] == 0]


def _mean(values: list) -> float | None:
    vals = [v for v in values if v is not None]
    return statistics.fmean(vals) if vals else None


def _song_row(name: str, level: float, clean: dict, bad: dict, track: tuple, base: int) -> dict:
    ref, gen = _ref(clean), _ref(bad)
    aligned = gen
    if name == "shift":  # syllable i sits on the note that now carries its text
        aligned = [gen[(i - int(level)) % len(gen)] for i in range(len(ref))]
    k3, k4 = metrics.sp_k3_song(ref, gen), metrics.sp_k4_song(ref, aligned)
    total = scoring.score(bad, track)["total"]
    pitched = [r for r in ref if r["kind"] in metrics.PITCHED]
    pitched_s = sum(r["duration_s"] for r in pitched)
    wrong_s = sum(
        r["duration_s"] for r, g in zip(ref, gen, strict=True) if r["pitch"] != g["pitch"]
    )
    moves = [abs(g["onset_s"] - r["onset_s"]) * 1000 for r, g in zip(ref, gen, strict=True)]
    near = [abs(aligned[i]["onset_s"] - r["onset_s"]) <= metrics.K4_SYLLABLE_TOL_S + metrics.EPS
            for i, r in enumerate(ref)]  # fmt: skip
    return {
        "ratio": total / base if base else None,
        "k2_match": metrics.sp_k2_song(ref, gen)["match"],
        "k2_wrong_time_share": wrong_s / pitched_s if pitched_s else None,
        "k3_median_abs_onset_ms": k3["median_abs_onset_ms"],
        "k3_gap_error_ms": k3["gap_error_ms"],
        "k3_onset_f": k3["onset_f"],
        "k4_syllable_share": k4["syllable_share"],
        "k4_line_share": k4["line_share"],
        "injected_median_abs_move_ms": statistics.median(moves),
        "injected_syllable_share": sum(near) / len(near),
        "untouched_ok": untouched_ok(name, clean, bad),
    }


def _level_row(name: str, level: float, rows: list[dict]) -> dict:
    mean = {k: _mean([r[k] for r in rows]) for k in rows[0] if k not in ("untouched_ok",)}
    if name == "pitch":
        injected, measured = level / 100, 1 - mean["k2_match"]
        ok = abs(measured - injected) <= K2_TOL
        note = {"injected_error_share": injected, "time_weighted_error_share":
                mean["k2_wrong_time_share"], "measured_error_share": measured}  # fmt: skip
    elif name == "jitter":
        injected, measured = mean["injected_median_abs_move_ms"], mean["k3_median_abs_onset_ms"]
        ok = abs(measured - injected) <= TIMING_TOL_MS
        note = {"sigma_ms": level, "nominal_median_abs_ms": 0.6745 * level,
                "realised_median_abs_ms": injected, "measured_median_abs_ms": measured}  # fmt: skip
    elif name == "offset":
        measured = mean["k3_gap_error_ms"]
        ok = abs(measured - level) <= TIMING_TOL_MS
        note = {"injected_gap_error_ms": level, "measured_gap_error_ms": measured}
    else:
        injected, measured = mean["injected_syllable_share"], mean["k4_syllable_share"]
        ok = abs(measured - injected) <= SHARE_TOL
        note = {"shift_notes": level, "expected_syllable_share": injected,
                "measured_syllable_share": measured}  # fmt: skip
    return {
        "level": level,
        "injected_vs_measured": note,
        "within_tolerance": ok,
        "untouched_ok": all(r["untouched_ok"] for r in rows),
        "measured": {k: v for k, v in mean.items() if k.startswith("k")},
        "k6s": metrics.sp_k6_s([r["ratio"] for r in rows if r["ratio"] is not None]),
        "ratio_mean": mean["ratio"],
    }


def sensitivity(models: list[dict], seed: int = fixtures.DEFAULT_SEED, levels=None) -> dict:
    """Sensitivity table over `models` (first voice of each, equal weight)."""
    levels = levels or LEVELS
    tracks = []
    for m in models:
        track = scoring.load_track(scoring_suite.render_track(fixtures.synth(m, "perfect")[1]))
        tracks.append((track, scoring.score(m, track)["total"]))
    table = {}
    for name, fn in INJECTORS.items():
        out = []
        for level in levels[name]:
            rows = []
            for m, (track, base) in zip(models, tracks, strict=True):
                bad = fn(m, level, seed)
                rows.append(_song_row(name, level, m, bad, track, base))
            out.append(_level_row(name, level, rows))
        means = [r["ratio_mean"] for r in out]
        rises = [out[i]["level"] for i in range(1, len(out)) if means[i] > means[i - 1] + 1e-12]
        table[name] = {"unit": UNITS[name], "levels": out, "monotone": not rises,
                       "non_monotone_at": rises}  # fmt: skip
    return {
        "schema": SCHEMA,
        "stamp": STAMP,
        "synthetic": True,
        "usable_for_vm10": False,
        "threshold_proposed": None,
        "seed": seed,
        "songs": len(models),
        "scoring_rules": scoring.RULES_ID,
        "tolerances": {
            "pitch_error_share": K2_TOL,
            "timing_ms": TIMING_TOL_MS,
            "syllable_share": SHARE_TOL,
        },  # fmt: skip
        "injectors": table,
    }


def default_models(seed: int, count: int = 3) -> list[dict]:
    """Seeded DS-FIX songs (classic origin, English syllables, no corpus content)."""
    return [
        expected_model("scoring", fixtures.song_model(
            fixtures.make_song(fixtures._rng(seed, f"degrade-song-{i}"), lines=4)))
        for i in range(count)
    ]  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-degrade", description=__doc__.split("\n")[0])
    ap.add_argument(
        "--song", type=Path, action="append", help="classic .txt or song-model JSON (repeatable)"
    )
    ap.add_argument("--seed", type=int, default=fixtures.DEFAULT_SEED)
    ap.add_argument("--out", type=Path, help="write the report here (under $USN_WORK_DIR)")
    a = ap.parse_args(argv)
    try:
        models = [fixtures.load_model(p) for p in a.song] if a.song else default_models(a.seed)
        text = json.dumps(sensitivity(models, a.seed), indent=2) + "\n"
    except (OSError, ValueError, scoring.ScoreError) as e:
        print(json.dumps({"schema": SCHEMA, "error": str(e)}))
        return 1
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
