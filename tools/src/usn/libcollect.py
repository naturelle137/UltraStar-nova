# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Collections, singing-evening lists and filters over the real library index (ML-C8, DR-M23,
DR-SUB06 tooling part; KPI-03, KPI-05, FLD-33, FLD-34, FLD-36).

Run ``python -m usn.libcollect [--seed N]`` (needs USN_WORK_DIR): generates the DS-FIX library
tree of ``usn.libfault`` under USN_WORK_DIR, scans it through ``usn.libindex``, builds one
collection and one evening list, checks filter/group against the ``usn.collect`` oracle, plays
the evening list and prints one JSON verdict (exit 0 = all agree). Library API: ``Library(root)``.
Tooling only: no maturity credit, no product-stack choice (DR-AD01), no corpus, no timing
verdict. State files live under ``$USN_WORK_DIR/libcollect/<sha256 of root>/``.

Flow: ``Library.rescan(incremental=True)`` runs ``usn.libindex.scan``, reads artist, genre,
language, year (and title) of every valid song through ``usn.codec`` and feeds them to a
``usn.collect.FakeStore`` (``lib.store``: lists, members, filter, group, snapshot; its reason
codes apply unchanged). ``lib.entries()`` are the entries the store holds as present, so
``usn.collect.oracle_filter``/``oracle_group`` on them must equal ``lib.store.filter``/``group``.

Song identity: the store id (``S0001``...) belongs to a folder path (NFC, as the index reports
it). A new path whose index signature equals that of a path that vanished in the same rescan is a
rename (the index carries the record over under the same rule): it inherits the id, so list
membership and positions survive. A folder that disappears keeps its id; if it reappears under
the same path (or a vanished path with the same signature) it gets the id back. Duplicates
(LIB-DUPLICATE) are separate folders with separate ids and separate list members.

Playback: ``Player(lib, evening_id)`` walks the list through ``usn.libbrowse.Browse``; its
entries are the list positions (zero-padded, sorted by that key), so the selection is a
position and a song repeated in the list is playable twice. ``start()``/``next()`` return
``(item, skips)``: ``item`` is ``{"pos", "id", "path"}`` or None at the end of the list;
``skips`` has ``{"pos", "id", "path", "code", "reasons"}`` per skipped member, code
``SONG-MISSING`` (folder not in the index) or ``SONG-INVALID`` (index verdict invalid,
``reasons`` = libindex codes). Only evening lists play (else ``CollectError`` KIND_MISMATCH).

Failure safety: the id map is committed (temp file, fsync, ``os.replace``) before the store is
updated, so a kill between the two never reuses an id; a killed index write keeps the old index
and the next rescan repeats the work. A rescan whose index commit failed with an error
(LIB-INDEX-WRITE-FAILED) leaves the catalogue unchanged.

Prototype assumptions (choices the specs leave open):
- L-1 Only songs with index verdict ``valid`` are fed to the store as present; an invalid song
  is missing in the store (not filterable, not addable unless it was valid before) and
  ``SONG-INVALID`` for the player.
- L-2 Rename detection: exact index signature equality, first match in NFC path order, one id
  per old path. A renamed folder whose content changed counts as removed plus added.
- L-3 Missing facet values (no GENRE/LANGUAGE/YEAR header) are the ``usn.collect`` missing value.
- L-4 The player does not follow rescans; open a new ``Player`` after one.
"""

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

from usn import codec, collect, libbrowse, libfault, libindex
from usn.paths import PathError, fail_json, resolve

FORMAT = "usn.libcollect/0"


def _write_atomic(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _meta(root, raw_path):
    folder = root / raw_path
    txt = min(e.name for e in folder.iterdir() if e.name.lower().endswith(".txt"))
    md = (codec.parse((folder / txt).read_bytes()).model or {}).get("metadata", {})
    return {k: md.get(k) for k in ("title", "artist", "genre", "language", "year")}


class Library:
    def __init__(self, root, hook=None):
        self.root = Path(root)
        key = hashlib.sha256(str(self.root).encode()).hexdigest()
        self.dir = resolve("USN_WORK_DIR") / "libcollect" / key
        self.dir.mkdir(parents=True, exist_ok=True)
        self.store = collect.FakeStore(self.dir / "store.json", hook)
        self._ids_path = self.dir / "ids.json"
        try:
            self.ids = json.loads(self._ids_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            self.ids = {"format": FORMAT, "next": 1, "paths": {}}
        self.index = {libindex._nfc(p): r for p, r in libindex._load(self.root)[0]["songs"].items()}

    # ---- scanning -------------------------------------------------------------------------

    def rescan(self, incremental=True):
        """Scan, update ids and store. Returns the libindex response plus ``renamed``."""
        resp = libindex.scan(self.root, incremental)
        if any(e["code"] in ("LIB-INDEX-WRITE-FAILED", "LIB-ROOT-MISSING") for e in resp["errors"]):
            return {**resp, "renamed": []}
        raw = libindex._load(self.root)[0]["songs"]
        cur = {libindex._nfc(p): (p, r) for p, r in raw.items()}
        known = self.ids["paths"]
        pool = {p: v for p, v in sorted(known.items(), key=lambda kv: kv[0]) if p not in cur}
        renamed, paths = [], dict(known)
        for p in sorted(cur):
            sig = cur[p][1]["sig"]
            if p in known:
                paths[p] = {"id": known[p]["id"], "sig": sig}
                continue
            old = next((q for q, v in pool.items() if v["sig"] == sig), None)
            if old is not None:
                sid = pool.pop(old)["id"]
                del paths[old]
                renamed.append([old, p])
            else:
                sid = f"S{self.ids['next']:04d}"
                self.ids["next"] += 1
            paths[p] = {"id": sid, "sig": sig}
        self.ids["paths"] = paths
        _write_atomic(self._ids_path, self.ids)  # before the store: ids are never reused
        songs = []
        for p, (rawp, rec) in sorted(cur.items()):
            if rec["verdict"] == "valid":
                songs.append({"id": paths[p]["id"], "path": p, **_meta(self.root, rawp)})
        self.store.rescan(songs)
        self.index = {p: r for p, (_, r) in cur.items()}
        return {**resp, "renamed": renamed}

    # ---- views ----------------------------------------------------------------------------

    def path_of(self, sid):
        return next((p for p, v in self.ids["paths"].items() if v["id"] == sid), None)

    def id_of(self, path):
        return self.ids["paths"][path]["id"]

    def entries(self):
        """Entries the store holds as present (the oracle input)."""
        return [r["meta"] for r in self.store.state["songs"].values() if not r["missing"]]

    def unplayable(self, sid):
        """None if playable, else ``{"code", "reasons"}``."""
        rec = self.index.get(self.path_of(sid))
        if rec is None:
            return {"code": "SONG-MISSING", "reasons": []}
        if rec["verdict"] != "valid":
            return {"code": "SONG-INVALID", "reasons": list(rec["reasons"])}
        if self.store.state["songs"][sid]["missing"]:
            return {"code": "SONG-MISSING", "reasons": []}
        return None


class Player:
    def __init__(self, lib, cid):
        self.lib = lib
        if dict((c, k) for c, k, *_ in lib.store.lists()).get(cid) != "evening":
            lib.store.members(cid)  # NO_SUCH_LIST for an unknown id
            raise collect.CollectError("KIND_MISMATCH")
        self.members = [m["id"] for m in lib.store.members(cid)]
        entries = [{"path": f"{i:06d}", "title": f"{i:06d}"} for i in range(len(self.members))]
        self.browse = libbrowse.Browse(entries, "title")
        self.started = False
        self.done = not entries

    def _settle(self):
        skips = []
        while not self.done:
            pos = int(self.browse.selected)
            sid = self.members[pos]
            why = self.lib.unplayable(sid)
            path = self.lib.path_of(sid)
            if why is None:
                return {"pos": pos, "id": sid, "path": path}, skips
            skips.append({"pos": pos, "id": sid, "path": path, **why})
            if pos == len(self.members) - 1:
                self.done = True
            else:
                self.browse.down()
        return None, skips

    def start(self):
        self.started = True
        return self._settle()

    def next(self):
        if not self.started:
            return self.start()
        if self.done:
            return None, []
        if int(self.browse.selected) == len(self.members) - 1:
            self.done = True
            return None, []
        self.browse.down()
        return self._settle()


# ---- self-check on the DS-FIX tree ----------------------------------------------------------


def check(seed=1):
    work = resolve("USN_WORK_DIR")
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as d:
        out = Path(d) / "fix"
        libfault.generate(out, seed)
        lib = Library(out / "library")
        resp = lib.rescan()
        ents = lib.entries()
        ok = bool(ents)
        for by in collect.FACETS:
            ok &= lib.store.group(by) == collect.oracle_group(ents, by)
        for e in ents:
            q = {"artist": e["artist"], "decade": collect.facet_keys(e)["decade"]}
            ok &= lib.store.filter(**q) == collect.oracle_filter(ents, **q)
        eve = lib.store.create("evening", "Evening")
        col = lib.store.create("collection", "Faves")
        invalid = [lib.id_of(p) for p, r in lib.index.items() if r["verdict"] != "valid"]
        for sid in [e["id"] for e in ents[:3]]:
            lib.store.add(eve, sid)
            lib.store.add(col, sid)
        played, skips, (item, sk) = [], [], (None, [])
        pl = Player(lib, eve)
        item, sk = pl.start()
        while item:
            played.append(item["id"])
            skips += sk
            item, sk = pl.next()
        skips += sk
        ok &= played == [m["id"] for m in lib.store.members(eve)] and not skips
        return {
            "ok": bool(ok),
            "songs": len(lib.index),
            "present": len(ents),
            "invalid": len(invalid),
            "played": len(played),
            "changes": resp["changes"],
        }


def main(argv=None):
    ap = argparse.ArgumentParser(prog="usn.libcollect")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(argv)
    try:
        verdict = check(a.seed)
    except PathError as e:
        return fail_json(e)
    print(json.dumps(verdict, ensure_ascii=True))
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
