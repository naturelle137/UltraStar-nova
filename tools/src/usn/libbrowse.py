# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Reference sort and controller-navigable browse list over `usn.libindex` (ML-C7, DR-M15, ML-C17).

Run `python -m usn.libbrowse check [--sizes 500 5000] [--seed N]`: generates DS-LIB-SCALE metadata
(`usn.libscale.make_library`, in memory, no files), checks `sort_entries` and the `Browse` cursor
against naive oracles in this module, prints one JSON verdict, exit 0 when all agree, 1 otherwise.
No timing is measured or judged. `python -m usn.libbrowse list ROOT [--by FIELD] [--desc]` scans
`ROOT` through `usn.libindex` (needs `USN_WORK_DIR`) and prints the sorted valid songs as JSON.

Entry: dict with `path` (unique id; the `usn.libindex` folder path), `title`, `artist`, `year`
(int), `language`. `load(root)` builds entries from the libindex index (title/artist) and the song
file through `usn.codec` (year/language). Only songs with verdict `valid` are listed; duplicates
(LIB-DUPLICATE) stay listed.

Sort (`sort_entries(entries, field, desc)`, field in title|artist|year|language):
- Text keys compare by `usn.libscale.fold` (case- and diacritics-insensitive, ä=a, ø=o, ß=ss);
  leading articles are NOT stripped ("The Wall" sorts under T). Year compares numerically.
- Stable: entries with equal keys keep their input order, also when descending.
- Missing value (None, blank text, non-int year) sorts last in both directions.

Cursor (`Browse`): the selection is an entry path, not a position.
- `up`/`down` move by one and wrap (first <-> last); `page_up`/`page_down` move by `page` entries
  and clamp at the ends (no wrap). An empty list has no selection; moves do nothing.
- `jump(letter)`: initial letter of the active sort key (text fields: first character of the
  folded value, non-alphanumeric or digit -> `#`; year: first digit). Selects the first entry of
  that group in view order; if the group is absent, the first entry of the next present group in
  view order (greater when ascending, smaller when descending); if there is none, nothing moves.
  Entries with missing values belong to no group.
- `sort(field, desc)` and `update(entries)` (rescan) keep the selection on the same path. If it
  disappeared, the selection moves to the nearest later surviving entry in the old view, else the
  nearest earlier one, else none.

Prototype assumptions (the specs leave these open): all rules above (wrap vs clamp, `#` group,
neighbour choice, article handling, missing-last, stability), default page size 10, default sort
title ascending, paths as ids.
"""

import argparse
import json
import sys
import unicodedata
from functools import cmp_to_key
from pathlib import Path

from usn import codec, libindex, libscale
from usn.paths import PathError, fail_json

FIELDS = ("title", "artist", "year", "language")
_TEXT = ("title", "artist", "language")


def _value(e, field):
    v = e.get(field)
    if field == "year":
        return v if isinstance(v, int) and not isinstance(v, bool) else None
    return libscale.fold(v.strip()) if isinstance(v, str) and v.strip() else None


def sort_entries(entries, field="title", desc=False):
    if field not in FIELDS:
        raise ValueError(f"unknown sort field: {field}")
    keyed = [(_value(e, field), e) for e in entries]
    have = sorted((p for p in keyed if p[0] is not None), key=lambda p: p[0], reverse=desc)
    return [e for _, e in have] + [e for v, e in keyed if v is None]


def group(e, field):
    """Initial-letter group of an entry for `field`, None if the value is missing."""
    v = _value(e, field)
    if v is None:
        return None
    c = str(v)[0]
    return c if field == "year" else (c if c.isalpha() else "#")


def paths_of(view):
    return [e["path"] for e in view]


class Browse:
    def __init__(self, entries, field="title", desc=False, page=10):
        if page < 1:
            raise ValueError("page must be >= 1")
        self.page, self.field, self.desc = page, field, desc
        self._set(entries)
        self.selected = self.view[0]["path"] if self.view else None

    def _set(self, entries):
        paths = [e["path"] for e in entries]
        if len(set(paths)) != len(paths):
            raise ValueError("duplicate entry path")
        self.entries = list(entries)
        self.view = sort_entries(self.entries, self.field, self.desc)

    def _pos(self):
        return paths_of(self.view).index(self.selected)

    def _go(self, i):
        self.selected = self.view[i]["path"]

    def down(self):
        if self.view:
            self._go((self._pos() + 1) % len(self.view))

    def up(self):
        if self.view:
            self._go((self._pos() - 1) % len(self.view))

    def page_down(self):
        if self.view:
            self._go(min(self._pos() + self.page, len(self.view) - 1))

    def page_up(self):
        if self.view:
            self._go(max(self._pos() - self.page, 0))

    def jump(self, letter):
        letter = unicodedata.normalize("NFC", letter)[:1]
        letter = libscale.fold(letter) if letter.isalpha() else letter
        letter = letter if letter.isalnum() and not letter.isdigit() else "#"
        if self.field == "year":
            letter = letter if letter.isdigit() else "#"
        for e in self.view:
            g = group(e, self.field)
            if g is not None and (g == letter or self._beyond(g, letter)):
                self.selected = e["path"]
                return

    def _beyond(self, g, letter):
        return g != "#" and letter != "#" and ((g > letter) != self.desc)

    def sort(self, field, desc=False):
        self.field, self.desc = field, desc
        self._set(self.entries)

    def update(self, entries):
        old = [e["path"] for e in self.view]
        i = None if self.selected is None else old.index(self.selected)
        self._set(entries)
        alive = {e["path"] for e in self.entries}
        if self.selected in alive:
            return
        order = (old[i + 1 :] + old[:i][::-1]) if i is not None else []
        self.selected = next((p for p in order if p in alive), None)
        if self.selected is None and self.view and i is None:
            self.selected = self.view[0]["path"]


def load(root):
    """Entries for the valid songs under `root` (rescan through usn.libindex first)."""
    root = Path(root)
    libindex.scan(root, True)
    songs, out = libindex._load(root)[0]["songs"], []
    for p, r in sorted(songs.items()):
        if r["verdict"] != "valid":
            continue
        folder = root / p
        txt = min(n for n in (x.name for x in folder.iterdir()) if n.lower().endswith(".txt"))
        md = ((codec.parse((folder / txt).read_bytes()).model) or {}).get("metadata", {})
        out.append(
            {
                "path": libindex._nfc(p),
                "title": r["title"],
                "artist": r["artist"],
                "year": md.get("year"),
                "language": md.get("language"),
            }
        )
    return out


# --- naive oracles (independent of the implementation above) ---


def _naive_fold(s):
    out = ""
    for ch in s:
        ch = {"ø": "o", "Ø": "O", "ł": "l", "Ł": "L"}.get(ch, ch)
        out += unicodedata.normalize("NFD", ch)[0]
    return out.lower().replace("ß", "ss")


def oracle_sort(entries, field, desc):
    def key(e):
        v = e.get(field)
        if field == "year":
            return v if type(v) is int else None
        return _naive_fold(v.strip()) if isinstance(v, str) and v.strip() else None

    def cmp(a, b):
        (ia, ea), (ib, eb) = a, b
        ka, kb = key(ea), key(eb)
        if ka is None or kb is None:
            r = (ka is None) - (kb is None)
        elif ka == kb:
            r = 0
        else:
            r = -1 if (ka < kb) != desc else 1
        return r or ia - ib

    return [e for _, e in sorted(enumerate(entries), key=cmp_to_key(cmp))]


def oracle_move(paths, sel, op, page):
    """Selection after up/down/page_up/page_down on the view `paths` (list index arithmetic)."""
    n = len(paths)
    if n == 0:
        return None
    i = paths.index(sel)
    j = {
        "down": i + 1 if i + 1 < n else 0,
        "up": i - 1 if i > 0 else n - 1,
        "page_down": min(i + page, n - 1),
        "page_up": max(i - page, 0),
    }[op]
    return paths[j]


def oracle_neighbour(old_paths, sel, alive):
    """Selection after the selected entry vanished: next surviving later, else earlier."""
    i = old_paths.index(sel)
    for p in old_paths[i + 1 :]:
        if p in alive:
            return p
    for p in reversed(old_paths[:i]):
        if p in alive:
            return p
    return None


def _check(size, seed):
    import random

    rng = random.Random(seed * 100003 + size)
    ents = [{**e, "path": e["id"]} for e in libscale.make_library(size, seed)]
    for e in ents:  # exercise missing values and non-letter initials
        for f in ("year", "language", "artist"):
            if rng.random() < 0.03:
                e[f] = None
        if rng.random() < 0.02:
            e["title"] = rng.choice(["  ", "", "1999", "(Intro)", "The Wall", "Äpfel", "Ärger"])
    bad = []
    for f in FIELDS:
        for d in (False, True):
            if [e["path"] for e in sort_entries(ents, f, d)] != [
                e["path"] for e in oracle_sort(ents, f, d)
            ]:
                bad.append(f"sort {f} desc={d}")
    b = Browse(ents, page=7)
    for _ in range(300):
        op = rng.choice(["up", "down", "page_up", "page_down"])
        paths = [e["path"] for e in b.view]
        want = oracle_move(paths, b.selected, op, 7)
        getattr(b, op)()
        if b.selected != want:
            bad.append(f"move {op}")
        if rng.random() < 0.1:
            keep = b.selected
            b.sort(rng.choice(FIELDS), rng.random() < 0.5)
            if b.selected != keep:
                bad.append("sort moved selection")
        if rng.random() < 0.1:
            old = [e["path"] for e in b.view]
            sel = b.selected
            drop = set(rng.sample(old, k=min(len(old) // 5, 40)))
            keep = [e for e in b.entries if e["path"] not in drop]
            alive = {e["path"] for e in keep}
            want = sel if sel in alive else oracle_neighbour(old, sel, alive)
            b.update(keep)
            if b.selected != want:
                bad.append("update neighbour")
            b.update(ents)
    return {"size": size, "ok": not bad, "mismatches": sorted(set(bad))}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="usn.libbrowse")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--sizes", type=int, nargs="+", default=[500, 5000])
    c.add_argument("--seed", type=int, default=1)
    ls = sub.add_parser("list")
    ls.add_argument("root")
    ls.add_argument("--by", choices=FIELDS, default="title")
    ls.add_argument("--desc", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        runs = [_check(n, a.seed) for n in a.sizes]
        print(json.dumps({"runs": runs}, ensure_ascii=True))
        return 0 if all(r["ok"] for r in runs) else 1
    try:
        rows = sort_entries(load(a.root), a.by, a.desc)
    except PathError as e:
        return fail_json(e)
    print(json.dumps(rows, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
