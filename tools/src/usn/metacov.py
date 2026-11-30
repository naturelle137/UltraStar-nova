# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""KPI-05 fixture metadata coverage and preservation, without a Q verdict.

Run: python -m usn.metacov --library LIBRARY --surfaced JSON
LIBRARY is a libscale directory; JSON maps each song id to a metadata object.
Each field maps to {"value": ..., "origin": "source"|"derived"}; omitted fields
are absent. Prototype assumptions: the five codec metadata fields are the source
scope, codec-normalized values are compared exactly (including Unicode), and
empty/null source values are absent. Decade is an integer (year // 10 * 10).
Coverage shares use accepted songs as denominator; preservation uses songs with
that source field. A zero denominator yields null.
Language accuracy uses only derived language on songs with source language;
null means no such comparisons. Codec fatal reasons are counted per song/code.
The report contains identifiers and field names, never metadata values or lyrics.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from usn import codec

FIELDS = ("title", "artist", "genre", "language", "year", "decade")


def check(library: Path, surfaced: dict) -> dict:
    manifest = json.loads((library / "library.json").read_text(encoding="utf-8"))
    songs = manifest["songs"]
    if not isinstance(surfaced, dict) or not isinstance(songs, list) or not songs:
        raise ValueError("expected nonempty library and surfaced object")
    ids = set()
    counts = {f: Counter() for f in FIELDS}
    failures, rejected = [], []
    accuracy = Counter()
    accepted = 0
    for song in songs:
        sid, directory = song["id"], song["dir"]
        if (
            not isinstance(sid, str)
            or not sid
            or sid in ids
            or not isinstance(directory, str)
            or not directory
            or not (library / directory).resolve().is_relative_to(library.resolve())
        ):
            raise ValueError("invalid song id or directory")
        ids.add(sid)
        result = codec.parse((library / directory / "song.txt").read_bytes())
        if result.status == "fatal":
            rejected.append(
                {
                    "id": sid,
                    "reasons": sorted(
                        {r.code for r in result.reasons if codec.SEVERITY[r.code] == "fatal"}
                    ),
                }
            )
            continue
        accepted += 1
        source = result.model["metadata"]
        row = surfaced.get(sid, {})
        if not isinstance(row, dict) or set(row) - set(FIELDS):
            raise ValueError(f"invalid metadata for {sid}")
        for field in FIELDS:
            entry = row.get(field)
            if entry is not None and (
                not isinstance(entry, dict)
                or set(entry) != {"value", "origin"}
                or entry["origin"] not in ("source", "derived")
                or entry["value"] is None
                or isinstance(entry["value"], (dict, list, bool))
                or not isinstance(entry["value"], (str, int))
                or entry["value"] == ""
            ):
                raise ValueError(f"invalid {field} for {sid}")
            value = source.get(field)
            available = value is not None and value != ""
            counts[field]["source_available"] += available
            counts[field]["surfaced"] += entry is not None
            counts[field]["derived"] += entry is not None and entry["origin"] == "derived"
            if available:
                preserved = (
                    entry is not None
                    and entry["origin"] == "source"
                    and type(entry["value"]) is type(value)
                    and entry["value"] == value
                )
                counts[field]["preserved"] += preserved
                if not preserved:
                    failures.append({"id": sid, "field": field})
            if field == "decade" and entry is not None and entry["origin"] == "derived":
                year = source["year"]
                if year is not None and (
                    type(entry["value"]) is not int or entry["value"] != year // 10 * 10
                ):
                    failures.append({"id": sid, "field": field})
            if (
                field == "language"
                and available
                and entry is not None
                and entry["origin"] == "derived"
            ):
                accuracy["compared"] += 1
                accuracy["correct"] += entry["value"] == value
    if set(surfaced) - ids:
        raise ValueError("surfaced metadata contains unknown song ids")
    return {
        "ok": accepted > 0 and not failures,
        "accepted": accepted,
        "rejected": rejected,
        "rejected_by_reason": dict(
            sorted(Counter(code for row in rejected for code in row["reasons"]).items())
        ),
        "fields": {
            f: {
                k: {"count": counts[f][k], "share": counts[f][k] / accepted if accepted else None}
                for k in ("source_available", "surfaced", "derived")
            }
            | {
                "preservation": {
                    "count": counts[f]["preserved"],
                    "share": (
                        counts[f]["preserved"] / counts[f]["source_available"]
                        if counts[f]["source_available"]
                        else None
                    ),
                }
            }
            for f in FIELDS
        },
        "preservation_failures": failures,
        "derived_language_accuracy": {
            "compared": accuracy["compared"],
            "correct": accuracy["correct"],
            "share": accuracy["correct"] / accuracy["compared"] if accuracy["compared"] else None,
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--surfaced", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = check(args.library, json.loads(args.surfaced.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, KeyError) as e:
        print(json.dumps({"ok": False, "error": type(e).__name__}))
        return 2
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
