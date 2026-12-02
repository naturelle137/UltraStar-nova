# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""VM-05 blind listening sheet generator and evaluator (OQ-20 tooling part, stdlib only).

Tooling only. No session is requested, no Q value is set, no threshold exists (OQ-10): the
evaluation reports numbers and never a pass/fail verdict.

generate   seeded, randomised rating sheet (CSV, neutral item ids) + separate key file (JSON)
evaluate   filled sheet + key -> per-candidate and overall results (JSON)

    python -m usn.listening generate --excerpts E1 E2 --candidates c1 c2 --seed 7 --out DIR
    python -m usn.listening evaluate --sheet DIR/sheet.csv --key DIR/key.json

VM-05 attributes per item: residual lead vocal and artefacts (ACR 1..5, ITU-T P.800 labels),
"suitable to sing along" (yes/no). Two hidden anchors: original mix (low) and, if DS-MT is
admitted, a true instrumental (high). The sheet shows only item id and empty rating columns;
excerpt, candidate and anchor identity live only in the key. The sheet's first line carries the
key SHA-256; a swapped key (different hash) or an altered key (hash no longer matches its
content) is rejected. Per-song audio files must be given neutral names matching the item ids
by the caller; rendering audio is out of scope.

Prototype assumptions (the specs leave these open):
- One item per excerpt x (candidate | anchor); both anchors appear for every excerpt.
- Item ids are S001.. in shuffled order (random.Random(seed).shuffle over excerpt-major order).
- The key hash covers seed and item table (canonical JSON, sorted keys).
- Rating direction follows VM-05 literally: for "residual lead vocal" a low-anchor rating >= 3
  fails the anchor and invalidates the session. The high anchor fails with residual >= 3
  (mirror rule, assumed).
- Failed anchors are reported (`session_valid` false, failing items listed); no rating is
  dropped or reweighted because of them.
- Missing (blank), duplicate, out-of-range, unknown and malformed ratings are listed in
  `problems`; affected values are excluded from means and shares, never imputed.
- Means are plain means over valid ratings of non-anchor items; the suitable share carries a
  two-sided 95 % Wilson interval (stats.wilson) pooled over items (the item, not the song, is
  the unit here).
"""

import argparse
import csv
import hashlib
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

from usn.stats import mean, wilson

ACR = range(1, 6)
LOW, HIGH = "anchor-low-original-mix", "anchor-high-true-instrumental"
COLUMNS = ["item", "residual", "artefact", "suitable"]
HASH_PREFIX = "# key-sha256: "
NO_THRESHOLD = "no threshold exists (OQ-10): numbers only, no pass/fail verdict"


def _digest(seed: int, items: dict) -> str:
    raw = json.dumps({"seed": seed, "items": items}, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def generate(excerpts: list[str], candidates: list[str], seed: int, high_anchor: bool = True):
    """-> (item ids in sheet order, key dict). Same seed and inputs give the same order."""
    if not excerpts or not candidates:
        raise ValueError("need at least one excerpt and one candidate")
    if len(set(excerpts)) != len(excerpts) or len(set(candidates)) != len(candidates):
        raise ValueError("excerpts and candidates must be unique")
    pairs = [
        (e, s, s in (LOW, HIGH))
        for e in excerpts
        for s in [*candidates, LOW, *([HIGH] if high_anchor else [])]
    ]
    random.Random(seed).shuffle(pairs)
    items = {
        f"S{i:03d}": {"excerpt": e, "source": s, "anchor": a}
        for i, (e, s, a) in enumerate(pairs, 1)
    }
    return list(items), {"seed": seed, "items": items, "sha256": _digest(seed, items)}


def write_sheet(item_ids: list[str], key: dict, sheet_path: Path, key_path: Path) -> None:
    with sheet_path.open("w", newline="", encoding="utf-8") as f:
        f.write(HASH_PREFIX + key["sha256"] + "\n")
        w = csv.writer(f)
        w.writerow(COLUMNS)
        w.writerows([i, "", "", ""] for i in item_ids)
    key_path.write_text(json.dumps(key, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def load_key(key_path: Path) -> dict:
    key = json.loads(key_path.read_text(encoding="utf-8"))
    if key["sha256"] != _digest(key["seed"], key["items"]):
        raise ValueError("key altered: hash does not match its content")
    return key


def _read_sheet(sheet_path: Path) -> tuple[str, list[dict]]:
    lines = sheet_path.read_text(encoding="utf-8").splitlines()
    if not lines or not lines[0].startswith(HASH_PREFIX):
        raise ValueError("sheet has no key hash line")
    rows = list(csv.DictReader(lines[1:]))
    if not rows or list(rows[0]) != COLUMNS:
        raise ValueError(f"sheet columns must be {COLUMNS}")
    return lines[0][len(HASH_PREFIX) :].strip(), rows


def evaluate(sheet_path: Path, key_path: Path) -> dict:
    key = load_key(key_path)
    sheet_hash, rows = _read_sheet(sheet_path)
    if sheet_hash != key["sha256"]:
        raise ValueError("key swapped: sheet hash differs from key hash")
    items = key["items"]
    problems: list[str] = []
    seen: defaultdict[str, int] = defaultdict(int)
    valid: dict[str, dict] = {}  # item -> {attr: value}
    for row in rows:
        item = (row["item"] or "").strip()
        if item not in items:
            problems.append(f"{item or '<blank>'}: unknown item")
            continue
        seen[item] += 1
        if seen[item] > 1:
            problems.append(f"{item}: duplicate row")
            valid.pop(item, None)
            continue
        got: dict = {}
        for attr in ("residual", "artefact"):
            text = (row[attr] or "").strip()
            if not text:
                problems.append(f"{item}: {attr} missing")
            elif not text.isdigit() or int(text) not in ACR:
                problems.append(f"{item}: {attr} out of range ({text!r}, need 1..5)")
            else:
                got[attr] = int(text)
        text = (row["suitable"] or "").strip().lower()
        if not text:
            problems.append(f"{item}: suitable missing")
        elif text not in ("yes", "no"):
            problems.append(f"{item}: suitable invalid ({text!r}, need yes/no)")
        else:
            got["suitable"] = text == "yes"
        valid[item] = got
    for item in items:
        if item not in seen:
            problems.append(f"{item}: row missing")
    dup = {i for i, n in seen.items() if n > 1}
    valid = {i: v for i, v in valid.items() if i not in dup}

    anchors = {LOW: [], HIGH: []}
    for item, meta in items.items():
        r = valid.get(item, {}).get("residual")
        if meta["anchor"] and r is not None and r >= 3:
            anchors[meta["source"]].append(item)
    anchor_report = {
        name: {
            "present": any(m["source"] == name for m in items.values()),
            "failed_items": sorted(failed),
        }
        for name, failed in anchors.items()
    }
    session_valid = not anchors[LOW]

    by_cand: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for item, got in valid.items():
        if items[item]["anchor"]:
            continue
        for attr, v in got.items():
            by_cand[items[item]["source"]][attr].append(v)
            by_cand["*all*"][attr].append(v)

    def summary(vals: dict) -> dict:
        s = vals.get("suitable", [])
        out = {
            "n_residual": len(vals.get("residual", [])),
            "mean_residual": mean(vals["residual"]) if vals.get("residual") else None,
            "n_artefact": len(vals.get("artefact", [])),
            "mean_artefact": mean(vals["artefact"]) if vals.get("artefact") else None,
            "n_suitable": len(s),
            "suitable_yes": sum(s),
            "suitable_share": sum(s) / len(s) if s else None,
        }
        lo, hi = wilson(sum(s), len(s)) if s else (None, None)
        return {**out, "suitable_wilson95": [lo, hi]}

    return {
        "threshold": NO_THRESHOLD,
        "session_valid": session_valid,
        "anchors": anchor_report,
        "problems": sorted(problems),
        "overall": summary(by_cand.pop("*all*", {})),
        "per_candidate": {c: summary(v) for c, v in sorted(by_cand.items())},
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--excerpts", nargs="+", required=True)
    g.add_argument("--candidates", nargs="+", required=True)
    g.add_argument("--seed", type=int, required=True)
    g.add_argument("--no-high-anchor", action="store_true")
    g.add_argument("--out", type=Path, required=True)
    e = sub.add_parser("evaluate")
    e.add_argument("--sheet", type=Path, required=True)
    e.add_argument("--key", type=Path, required=True)
    args = ap.parse_args()
    try:
        if args.cmd == "generate":
            ids, key = generate(args.excerpts, args.candidates, args.seed, not args.no_high_anchor)
            args.out.mkdir(parents=True, exist_ok=True)
            write_sheet(ids, key, args.out / "sheet.csv", args.out / "key.json")
            print(f"wrote {len(ids)} items to {args.out}; key sha256 {key['sha256']}")
        else:
            print(json.dumps(evaluate(args.sheet, args.key), indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
