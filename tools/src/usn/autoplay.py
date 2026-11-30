# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""TL-K1 prototype: python -m usn.autoplay RECORDS [--expected FILE] [--theta-a X] [--theta-b X].

Counting part of TL-K1 (metrics.md 3.1, 3.2, 6.1) on lyric-free records. RECORDS is JSON Lines,
one object per (song, variant): song (nonempty opaque id), variant (V0|V1|V2), stratum (nonempty
string), verdict (playable|playable-reduced|fallback|failed), artefacts_complete (bool),
manual_intervention (bool, KPI-G20..G22), sp_k6s (SP-K6.S perfect-performance score ratio, number
>= 0 or null), sp_k4_line (SP-K4 line-level share within +-0.5 s, number in [0, 1] or null).
No lyrics, audio or paths. --expected FILE: JSON object {variant: {song: stratum}} naming the
songs each variant must contain; it makes missing songs visible.

AP oracle: (a) sp_k6s >= theta_a, (b) for V1 and V2 sp_k4_line >= theta_b, (c) artefacts_complete.
A song counts iff verdict in {playable, playable-reduced} AND AP AND no manual intervention.
Thresholds default to the provisional metrics.md values (theta_a 0.90, theta_b 0.80,
[HYPOTHESIS]); values exactly at a threshold pass. Output per variant and stratum: n, k,
Wilson 95 % interval via stats.py, and the same for full (playable) and reduced
(playable-reduced) counts. Variants are never pooled; no variant is preferred (OQ-13 open).

Prototype assumptions, not decisions: (b) is skipped for V0 ("variants with lyrics" read as
V1/V2); a required value that is null makes AP fail and the song is listed under
"unevaluable"; a (song, variant) with several records is counted once in the denominator, never
as playable, and listed under "duplicates" (stratum of the first record); expected songs
without a record are never playable and listed under "missing"; strata with n < 10 within a
variant are merged into "other" (KPI-G16); songs with verdict fallback/failed are listed
under "failed"; malformed records are an error, not a silent drop. Without --expected the
denominator is the songs present in the records.

The output states: oracle uncalibrated, thresholds provisional, no milestone verdict, no
maturity credit, no comparison against F or Q.
"""

import argparse
import json
import math
import sys
from pathlib import Path

from usn import stats

VARIANTS = ("V0", "V1", "V2")
VERDICTS = ("playable", "playable-reduced", "fallback", "failed")
LYRICS_VARIANTS = ("V1", "V2")
THETA_A = 0.90  # provisional, metrics.md TL-K1 oracle_thresholds
THETA_B = 0.80  # provisional
MIN_STRATUM = 10
NOTICE = (
    "oracle uncalibrated (OQ-20); thresholds provisional [HYPOTHESIS]; counting only, "
    "no milestone verdict, no maturity credit; variants not pooled, none preferred (OQ-13)"
)


def number(value, name, upper=None):
    if value is None:
        return None
    ok = isinstance(value, (int, float)) and not isinstance(value, bool)
    if not ok or not math.isfinite(value) or value < 0 or (upper is not None and value > upper):
        raise ValueError(f"{name} must be null or a number in [0, {upper if upper else 'inf'}]")
    return float(value)


def parse(text: str) -> list[dict]:
    if not text or not text.endswith("\n"):
        raise ValueError("empty or truncated records")
    records = []
    for no, line in enumerate(text.splitlines(), 1):
        try:
            r = json.loads(line)
            if not isinstance(r, dict):
                raise ValueError("record is not an object")
            for key in ("song", "stratum"):
                if not isinstance(r.get(key), str) or not r[key]:
                    raise ValueError(f"{key} must be a nonempty string")
            if r.get("variant") not in VARIANTS:
                raise ValueError("variant must be V0, V1 or V2")
            if r.get("verdict") not in VERDICTS:
                raise ValueError("unknown verdict")
            for key in ("artefacts_complete", "manual_intervention"):
                if not isinstance(r.get(key), bool):
                    raise ValueError(f"{key} must be boolean")
            r["sp_k6s"] = number(r.get("sp_k6s"), "sp_k6s")
            r["sp_k4_line"] = number(r.get("sp_k4_line"), "sp_k4_line", 1)
        except ValueError as exc:
            raise ValueError(f"line {no}: {exc}") from exc
        records.append(r)
    return records


def oracle(r: dict, theta_a: float, theta_b: float) -> bool | None:
    """AP (a)-(c); None when a required value is missing and no other criterion already fails."""
    if not r["artefacts_complete"]:
        return False
    needs_b = r["variant"] in LYRICS_VARIANTS
    if r["sp_k6s"] is not None and r["sp_k6s"] < theta_a:
        return False
    if needs_b and r["sp_k4_line"] is not None and r["sp_k4_line"] < theta_b:
        return False
    if r["sp_k6s"] is None or (needs_b and r["sp_k4_line"] is None):
        return None
    return True


def share(k: int, n: int) -> dict:
    if n == 0:
        return {"k": 0, "n": 0, "share": None, "wilson95": None}
    lo, hi = stats.wilson(k, n)
    return {"k": k, "n": n, "share": k / n, "wilson95": [lo, hi]}


def summarise(items: list[tuple[str, bool]]) -> dict:
    """items: (verdict, counted) per denominator song -> full/reduced/total shares."""
    n = len(items)
    full = sum(1 for v, c in items if c and v == "playable")
    reduced = sum(1 for v, c in items if c and v == "playable-reduced")
    return {
        "total": share(full + reduced, n),
        "full": share(full, n),
        "reduced": share(reduced, n),
    }


def compute(
    text: str,
    expected: dict | None = None,
    theta_a: float = THETA_A,
    theta_b: float = THETA_B,
) -> dict:
    records = parse(text)
    expected = expected or {}
    for variant, songs in expected.items():
        if variant not in VARIANTS or not isinstance(songs, dict):
            raise ValueError("expected must map V0..V2 to {song: stratum}")
        if not all(isinstance(k, str) and k and isinstance(s, str) and s for k, s in songs.items()):
            raise ValueError("expected songs and strata must be nonempty strings")
    out = {}
    for variant in VARIANTS:
        recs = [r for r in records if r["variant"] == variant]
        if not recs and variant not in expected:
            continue
        groups: dict[str, list[dict]] = {}
        for r in recs:
            groups.setdefault(r["song"], []).append(r)
        entries = {}  # song -> (stratum, verdict, counted)
        lists = {
            "duplicates": [],
            "missing": [],
            "failed": [],
            "unevaluable": [],
            "manual": [],
            "incomplete": [],
            "oracle_failed": [],
        }
        for song, rs in groups.items():
            r = rs[0]
            counted = False
            if len(rs) > 1:
                lists["duplicates"].append(song)
            else:
                ap = oracle(r, theta_a, theta_b)
                counted = (
                    r["verdict"] in ("playable", "playable-reduced")
                    and ap is True
                    and not r["manual_intervention"]
                )
                if r["verdict"] in ("fallback", "failed"):
                    lists["failed"].append(song)
                elif not r["artefacts_complete"]:
                    lists["incomplete"].append(song)
                elif r["manual_intervention"]:
                    lists["manual"].append(song)
                elif ap is None:
                    lists["unevaluable"].append(song)
                elif ap is False:
                    lists["oracle_failed"].append(song)
            entries[song] = (r["stratum"], r["verdict"], counted)
        for song, stratum in expected.get(variant, {}).items():
            if song not in entries:
                lists["missing"].append(song)
                entries[song] = (stratum, "failed", False)
        by_stratum: dict[str, list[tuple[str, bool]]] = {}
        for stratum, verdict, counted in entries.values():
            by_stratum.setdefault(stratum, []).append((verdict, counted))
        merged: dict[str, list[tuple[str, bool]]] = {}
        for stratum, items in sorted(by_stratum.items()):
            merged.setdefault(stratum if len(items) >= MIN_STRATUM else "other", []).extend(items)
        out[variant] = {
            "all": summarise([(v, c) for _, v, c in entries.values()]),
            "strata": {s: summarise(i) for s, i in merged.items()},
            "lists": {k: sorted(v) for k, v in lists.items()},
        }
    return {
        "theta_a": theta_a,
        "theta_b": theta_b,
        "thresholds": "provisional" if (theta_a, theta_b) == (THETA_A, THETA_B) else "supplied",
        "notice": NOTICE,
        "variants": out,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("records", type=Path)
    parser.add_argument("--expected", type=Path)
    parser.add_argument("--theta-a", type=float, default=THETA_A)
    parser.add_argument("--theta-b", type=float, default=THETA_B)
    args = parser.parse_args(argv)
    try:
        expected = json.loads(args.expected.read_text(encoding="utf-8")) if args.expected else None
        report = compute(
            args.records.read_text(encoding="utf-8"), expected, args.theta_a, args.theta_b
        )
    except (ValueError, OSError) as exc:
        print(f"{args.records}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
