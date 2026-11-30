# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""TL-K1 oracle calibration (VM-10 tooling part): python -m usn.oracle LABELS [--seed N].

Derives theta_a and theta_b of the TL-K1 AP oracle (metrics.md TL-K1 oracle_thresholds) from owner
labels once they exist (OQ-20). No label is requested; this is the procedure only. LABELS is JSON
Lines, one lyric-free object per (song, variant): song (nonempty opaque id), variant (V0|V1|V2),
sp_k6s (number >= 0 or null), sp_k4_line (number in [0, 1] or null), artefacts_complete (bool),
label (bool: owner judged the song playable), held_out (bool, optional, default false). Field
names and the oracle itself follow usn.autoplay (AP (a)-(c)); no lyrics, audio or paths.

Procedure: joint search over theta_a x theta_b maximising the Youden index J = sensitivity +
specificity - 1 of AP against the labels. Output: the thresholds, J, a bootstrap interval per
threshold (usn.stats.bootstrap, song-level, the recorded seed, the search repeated per resample
on the fixed candidate grid), the provisional values (0.90 / 0.80, [HYPOTHESIS]) next to the
result, and the counts. The tool prints JSON and changes no file; metrics.md is edited only by
the cto (VM-10 step 3).

undecided (status "undecided", reasons list in order, "reason" = first, no threshold value):
held_out_song (a record is marked held_out; DS-DEV only), duplicate_label (several records for one
(song, variant)), too_few_labels (< 20 distinct labelled songs), single_label_class (all labels
equal). Malformed records are an error, not a silent drop.

Prototype assumptions, not decisions: candidates are the observed sp_k6s values (theta_a) and
the observed sp_k4_line values plus 0 (theta_b); a threshold equals an observed value, values at
the threshold pass (as in autoplay). A null required value makes AP fail (as the unevaluable
case in autoplay would not count). Ties in J are resolved deterministically: smallest L1
distance to the provisional pair, then smaller theta_a, then smaller theta_b. Without any
labelled V1/V2 record theta_b has no effect: it is reported null (not calibrated) and the AP is
evaluated with the provisional value. A song counts once per distinct id for the 20-song minimum.
The bootstrap resamples songs (all variants of a song together). The result is a proposal for
the cto; it credits no maturity level and makes no product-stack choice.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from usn import autoplay, stats

MIN_LABELLED = 20
DEFAULT_SEED = 1
PROVISIONAL = (autoplay.THETA_A, autoplay.THETA_B)


def parse(text: str) -> list[dict]:
    if not text or not text.endswith("\n"):
        raise ValueError("empty or truncated records")
    records = []
    for no, line in enumerate(text.splitlines(), 1):
        try:
            r = json.loads(line)
            if not isinstance(r, dict):
                raise ValueError("record is not an object")
            if not isinstance(r.get("song"), str) or not r["song"]:
                raise ValueError("song must be a nonempty string")
            if r.get("variant") not in autoplay.VARIANTS:
                raise ValueError("variant must be V0, V1 or V2")
            for key in ("artefacts_complete", "label"):
                if not isinstance(r.get(key), bool):
                    raise ValueError(f"{key} must be boolean")
            r["held_out"] = r.get("held_out", False)
            if not isinstance(r["held_out"], bool):
                raise ValueError("held_out must be boolean")
            r["sp_k6s"] = autoplay.number(r.get("sp_k6s"), "sp_k6s")
            r["sp_k4_line"] = autoplay.number(r.get("sp_k4_line"), "sp_k4_line", 1)
        except ValueError as exc:
            raise ValueError(f"line {no}: {exc}") from exc
        records.append(r)
    return records


def undecided_reasons(records: list[dict]) -> list[str]:
    reasons = []
    if any(r["held_out"] for r in records):
        reasons.append("held_out_song")
    keys = [(r["song"], r["variant"]) for r in records]
    if len(set(keys)) != len(keys):
        reasons.append("duplicate_label")
    if len({r["song"] for r in records}) < MIN_LABELLED:
        reasons.append("too_few_labels")
    if len({r["label"] for r in records}) < 2:
        reasons.append("single_label_class")
    return reasons


class Search:
    """Fixed candidate grid, ordered by the tie rule; best() works on any resample of records."""

    def __init__(self, records: list[dict]):
        self.lyrics = any(r["variant"] in autoplay.LYRICS_VARIANTS for r in records)
        cand_a = sorted({r["sp_k6s"] for r in records if r["sp_k6s"] is not None})
        if self.lyrics:
            cand_b = sorted(
                {0.0} | {r["sp_k4_line"] for r in records if r["sp_k4_line"] is not None}
            )
        else:
            cand_b = [PROVISIONAL[1]]
        pairs = [(a, b) for a in cand_a for b in cand_b]
        if not pairs:  # no sp_k6s at all: AP can never hold; the provisional pair stands
            pairs = [PROVISIONAL]
        pairs.sort(key=lambda p: (abs(p[0] - PROVISIONAL[0]) + abs(p[1] - PROVISIONAL[1]), *p))
        self.pairs = pairs
        self.a = np.array([p[0] for p in pairs])
        self.b = np.array([p[1] for p in pairs])

    def best(self, records) -> tuple[float, float, float]:
        """(theta_a, theta_b, J) of the first maximum in tie-rule order."""
        nan = float("nan")
        k6 = np.array([nan if r["sp_k6s"] is None else r["sp_k6s"] for r in records])
        k4 = np.array([nan if r["sp_k4_line"] is None else r["sp_k4_line"] for r in records])
        lyr = np.array([r["variant"] in autoplay.LYRICS_VARIANTS for r in records])
        ok = np.array([r["artefacts_complete"] for r in records])
        y = np.array([r["label"] for r in records])
        # NaN comparisons are False: a null required value fails AP.
        ap = ok & (k6[None, :] >= self.a[:, None]) & (~lyr | (k4[None, :] >= self.b[:, None]))
        pos, neg = int(y.sum()), int((~y).sum())
        tp = (ap & y).sum(axis=1)
        tn = (~ap & ~y).sum(axis=1)
        if pos == 0 or neg == 0:
            score = np.zeros(len(self.pairs), dtype=np.int64)
        else:
            score = tp * neg + tn * pos  # integer J numerator, exact tie detection
        i = int(np.argmax(score))
        j = 0.0 if pos == 0 or neg == 0 else score[i] / (pos * neg) - 1
        return float(self.a[i]), float(self.b[i]), float(j)


def calibrate(text: str, seed: int = DEFAULT_SEED) -> dict:
    records = parse(text)
    base = {
        "provisional": {"theta_a": PROVISIONAL[0], "theta_b": PROVISIONAL[1]},
        "marker": "[HYPOTHESIS] provisional; proposal for the cto (VM-10), no file changed",
    }
    reasons = undecided_reasons(records)
    songs = sorted({r["song"] for r in records})
    base["n_songs"] = len(songs)
    base["n_records"] = len(records)
    if reasons:
        return {**base, "status": "undecided", "reason": reasons[0], "reasons": reasons}
    search = Search(records)
    theta_a, theta_b, j = search.best(records)
    by_song: dict[str, list[dict]] = {}
    for r in records:
        by_song.setdefault(r["song"], []).append(r)
    groups = [by_song[s] for s in songs]
    ci = {
        "theta_a": stats.bootstrap(groups, lambda rs: search.best(rs)[0], seed),
        "theta_b": stats.bootstrap(groups, lambda rs: search.best(rs)[1], seed),
    }
    if not search.lyrics:
        theta_b, ci["theta_b"] = None, None
    pos = sum(r["label"] for r in records)
    return {
        **base,
        "status": "decided",
        "theta_a": theta_a,
        "theta_b": theta_b,
        "youden": j,
        "bootstrap95": ci,
        "seed": seed,
        "resamples": stats.RESAMPLES,
        "labels": {"playable": pos, "not_playable": len(records) - pos},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("labels", type=Path)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args(argv)
    try:
        report = calibrate(args.labels.read_text(encoding="utf-8"), args.seed)
    except (ValueError, OSError) as exc:
        print(f"{args.labels}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
