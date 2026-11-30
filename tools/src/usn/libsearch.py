# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Reference title/artist search and browse over song metadata (ML-C7, DR-M15 tooling part).

Pure functions over entries (dicts with `id`, `title`, `artist`, optional `year`); no I/O in the
library part, standard library only, no import of `usn.libscale` (the DS-Q oracle lives there and
is used by test code only). Checked against KPI-06: every deterministic DS-Q query has an oracle
result in the top 10 on DS-LIB-SCALE 500 and 5,000 (tests/test_libsearch.py). Tooling only: no
product-stack choice (DR-AD01), no maturity credit.

CLI (`python -m usn.libsearch`):
  search LIBRARY.json QUERY [--fuzzy] [--limit N]    ranked hits as JSON lines
  sort LIBRARY.json {title,artist,year} [--desc]     browse order as JSON lines
  check LIBRARY.json QUERIES.json                    per-class top-10 report from the oracle results
                                                     stored in the DS-Q file (fuzzy reported, not
                                                     judged); exit 1 if a deterministic class fails

Ranking (deterministic, `search`): the best tier an entry reaches over its title and artist wins.
  0 exact       query equals title or artist (same characters)
  1 fold-equal  equal after folding (case, diacritics, NFKD, ß/ø/æ/ł/đ mapped)
  2 prefix      title or artist starts with the query (same characters)
  3 fold-prefix folded title or artist starts with the folded query
  4 all-words   every query word equals a word of "artist title" (folded)
  5 word-prefix every query word is the prefix of a word of "artist title" (folded)
Tiers 0-3 (name matches) come before 4, 4 before 5. Name matches are split by matched field
(an entry matching both counts as the better tier's field, title on a tie), each field list sorted
by (tier, folded matched text, id), then interleaved by position, title first: a query that is an
exact artist and a title prefix at once cannot let one field crowd the other out of the top 10.
Tiers 4 and 5 sort by (folded title, id).
The fuzzy class (`fuzzy_search`, <= 1 edit of the folded title or artist, folded query >= 4 chars)
is separate, never mixed into `search`, ordered by (edit distance, folded title, id).

Browse (`sort_entries`): by title, artist or year; stable (ties keep input order); entries with a
missing value (absent, None, empty/blank text, non-integer year) come last, also when descending.
Title/artist order compares the folded text.

Prototype assumptions (specs leave these open): the query is not trimmed for tiers 0-3 (a trailing
space ends the prefix at a word boundary); empty/blank query returns no hits (the full list
is browse, not search); no minimum query length; words split on every non-alphanumeric folded
character; no substring (infix) matching; no stemming or phonetics; ties beyond the rules above
are broken by id; fuzzy uses Levenshtein distance 1 on whole folded fields.
"""

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

TIERS = ("exact", "fold-equal", "prefix", "fold-prefix", "all-words", "word-prefix")
TOP = 10
SORT_KEYS = ("title", "artist", "year")
_MAP = str.maketrans({"ø": "o", "ł": "l", "đ": "d", "æ": "ae", "œ": "oe", "ß": "ss"})
_WORD = re.compile(r"[^\W_]+")


def fold(s: str) -> str:
    """Case- and diacritics-insensitive form, independent of input normalisation (NFC/NFD)."""
    s = unicodedata.normalize("NFKD", s).casefold().translate(_MAP)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return unicodedata.normalize("NFC", s)


def words(s: str) -> list[str]:
    return _WORD.findall(fold(s))


def _text(e: dict, field: str) -> str:
    v = e.get(field)
    return v if isinstance(v, str) else ""


def _tier(q: str, fq: str, qw: list[str], e: dict) -> tuple[int, str] | None:
    """Best (tier, matched field) of entry e for query, or None."""
    best: tuple[int, str] | None = None
    for field in ("title", "artist"):
        t = _text(e, field)
        if not t:
            continue
        ft = fold(t)
        if t == q:
            tier = 0
        elif ft == fq:
            tier = 1
        elif t.startswith(q):
            tier = 2
        elif ft.startswith(fq):
            tier = 3
        else:
            continue
        if best is None or tier < best[0]:
            best = (tier, field)
    if best is not None:
        return best
    ew = words(_text(e, "artist") + " " + _text(e, "title"))
    if all(w in ew for w in qw):
        return 4, "title"
    if all(any(x.startswith(w) for x in ew) for w in qw):
        return 5, "title"
    return None


def search(entries: list[dict], query: str) -> list[dict]:
    """Deterministic ranked hits (see module docstring); [] for an empty query."""
    q = query  # trailing space is significant: "Fjord " is a prefix ending at a word boundary
    fq = fold(q)
    qw = words(q)
    if not qw:
        return []
    hits: dict[tuple[int, str], list[tuple[int, dict]]] = {}
    for e in entries:
        m = _tier(q, fq, qw, e)
        if m:
            tier, field = m
            hits.setdefault((max(tier - 3, 0), field), []).append((tier, e))
    keyed = []
    for (cls, field), group in hits.items():
        group.sort(key=lambda p: (p[0], fold(_text(p[1], field)), str(p[1].get("id", ""))))
        keyed += [((cls, i, field == "artist"), e) for i, (_, e) in enumerate(group)]
    keyed.sort(key=lambda p: p[0])  # stable
    return [e for _, e in keyed]


def edit_distance_le1(a: str, b: str) -> int | None:
    """0 or 1 if Levenshtein distance <= 1, else None."""
    if a == b:
        return 0
    if abs(len(a) - len(b)) > 1:
        return None
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    if len(a) == len(b):
        return 1 if a[i + 1 :] == b[i + 1 :] else None
    s, t = (a, b) if len(a) < len(b) else (b, a)
    return 1 if s[i:] == t[i + 1 :] else None


def fuzzy_search(entries: list[dict], query: str) -> list[dict]:
    """Separate fuzzy class: entries whose folded title or artist is within one edit."""
    fq = " ".join(words(query))
    if len(fq) < 4:
        return []
    out = []
    for e in entries:
        ds = [
            d
            for f in ("title", "artist")
            if (d := edit_distance_le1(fq, " ".join(words(_text(e, f))))) is not None
        ]
        if ds:
            out.append((min(ds), fold(_text(e, "title")), str(e.get("id", "")), e))
    out.sort(key=lambda p: p[:3])
    return [p[3] for p in out]


def _year(e: dict) -> int | None:
    v = e.get("year")
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip().lstrip("-").isdigit():
        return int(v)
    return None


def sort_entries(entries: list[dict], key: str, descending: bool = False) -> list[dict]:
    """Stable browse order by title, artist or year; missing values last."""
    if key not in SORT_KEYS:
        raise ValueError(f"unknown sort key {key!r}; expected one of {SORT_KEYS}")

    def value(e):
        if key == "year":
            return _year(e)
        t = _text(e, key).strip()
        return fold(t) if t else None

    present = [e for e in entries if value(e) is not None]
    missing = [e for e in entries if value(e) is None]
    present.sort(key=value, reverse=descending)  # reverse keeps ties in input order
    return present + missing


def check(entries: list[dict], queries: dict) -> dict:
    """Per-class report against stored oracle results; fuzzy is reported, not judged."""
    classes: dict[str, dict] = {}
    for q in queries["queries"]:
        fuzzy = q["class"] == "fuzzy"
        hits = fuzzy_search(entries, q["query"]) if fuzzy else search(entries, q["query"])
        ok = bool(set(h["id"] for h in hits[:TOP]) & set(q["oracle"]))
        c = classes.setdefault(q["class"], {"total": 0, "pass": 0, "judged": not fuzzy})
        c["total"] += 1
        c["pass"] += ok
    return {
        "classes": classes,
        "ok": all(c["pass"] == c["total"] for c in classes.values() if c["judged"]),
    }


def _load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn.libsearch", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("library")
    s.add_argument("query")
    s.add_argument("--fuzzy", action="store_true")
    s.add_argument("--limit", type=int, default=TOP)
    o = sub.add_parser("sort")
    o.add_argument("library")
    o.add_argument("key", choices=SORT_KEYS)
    o.add_argument("--desc", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("library")
    c.add_argument("queries")
    a = ap.parse_args(argv)
    songs = _load(a.library)["songs"]
    if a.cmd == "check":
        rep = check(songs, _load(a.queries))
        print(json.dumps(rep, indent=1))
        return 0 if rep["ok"] else 1
    if a.cmd == "search":
        res = (fuzzy_search if a.fuzzy else search)(songs, a.query)[: a.limit]
    else:
        res = sort_entries(songs, a.key, a.desc)
    for e in res:
        print(json.dumps(e, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
