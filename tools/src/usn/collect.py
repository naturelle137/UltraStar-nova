# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Collections and singing-evening list contract with a CRUD suite on a fake store
(ML-C8, DR-M23 / DR-SUB06 tooling part; FLD-33, FLD-34, FLD-36, VIS-24).

Run ``python -m usn.collect`` for a self-check (needs USN_WORK_DIR): conformance suite, a seeded
operation sequence against the plain in-memory ``Model``, and filter/group oracle checks on
generated libraries of 500 and 5,000 entries (metadata only, no media, no timing verdict).
Tooling only: no maturity credit, no product-stack choice (DR-AD01), no corpus, no measured run.

Contract: ``Store`` is the adapter a product store must satisfy; ``conformance(factory)`` is the
executable suite (a factory opens a store at a path; opening the same path again is a restart).
``FakeStore`` is the JSON-file reference, ``Model`` the plain in-memory comparison model. The
filter/group oracle (``oracle_filter``, ``oracle_group``) is a naive scan over ``usn.libscale``
metadata. Check order of every operation: list, kind, song, membership/position.

Reason codes (``CollectError.code``, ``REASONS``) each have a conformance scenario
``reason:<CODE>``; the mutation tests prove the suite fails when a single check is removed.

Prototype assumptions (choices the specs leave open):
- C-1 Two list kinds: ``collection`` (unordered set of songs, FLD-34) and ``evening`` (ordered
  singing-evening list that may repeat a song, FLD-36). A song is a member by id.
- C-2 List names are unique across both kinds under ``libscale.fold`` (case/diacritics-blind),
  trimmed; empty after trimming is NAME_EMPTY. Renaming a list to its own name is allowed.
- C-3 Collection ``members`` come sorted by song id; adding a present member is ALREADY_MEMBER.
  Evening ``add`` appends or inserts at ``pos`` (0..len); ``remove`` drops the first occurrence,
  ``remove_at``/``reorder`` address positions (reorder = pop ``src``, insert at ``dst``).
- C-4 Facets are artist, genre, language (``fold`` of the trimmed value) and decade (year//10*10).
  A blank/absent value, or a non-integer year, is the missing value: group key ``None``, and
  ``filter(artist=None)`` selects it. Omitted facets do not filter; several facets intersect.
  Results are sorted song ids; only songs present in the last scan take part.
- C-5 ``rescan(songs)`` upserts the given songs (metadata replaced, present again) and marks every
  catalogue song not in the scan as missing. List membership is never touched, so a song that
  returns with a later rescan is back in all its lists, in its old positions. ``members``
  reports ``missing`` per entry. Songs are never removed from the catalogue.
- C-6 Persistence: one JSON file, rewritten as a whole by temp file + fsync + ``os.replace``;
  a failed commit leaves memory and file in the old state. A stale temp file is ignored. Single
  writer process, no lock.
- C-7 Fault injection: ``hook(phase)`` runs at ``mid-write`` (half of the temp file written),
  ``before-replace`` and ``after-replace``; a hook raising BaseException simulates a process kill.
"""

import copy
import json
import os
import random
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path

from usn import libscale
from usn.paths import resolve

KINDS = ("collection", "evening")
FACETS = ("artist", "genre", "language", "decade")
SIZES = (500, 5000)
REASONS = {
    "BAD_KIND": "unknown list kind",
    "NAME_EMPTY": "name empty after trimming",
    "NAME_TAKEN": "another list has this name (folded)",
    "NO_SUCH_LIST": "unknown list id",
    "NO_SUCH_SONG": "song id never seen in a scan",
    "ALREADY_MEMBER": "song already in the collection",
    "NOT_MEMBER": "song not in the list",
    "BAD_POSITION": "position outside the list",
    "KIND_MISMATCH": "operation not defined for this list kind",
    "BAD_FACET": "unknown facet name",
}


class CollectError(Exception):
    def __init__(self, code):
        assert code in REASONS, code
        super().__init__(code)
        self.code = code


# ---- facets and oracle --------------------------------------------------------------------


def facet_keys(meta):
    """Facet key per C-4 for one song's metadata."""
    out = {}
    for f in ("artist", "genre", "language"):
        v = str(meta.get(f) or "").strip()
        out[f] = libscale.fold(v) if v else None
    y = meta.get("year")
    if isinstance(y, str) and y.strip().isdigit():
        y = int(y)
    out["decade"] = y // 10 * 10 if isinstance(y, int) and not isinstance(y, bool) else None
    return out


def _check_facets(names):
    for n in names:
        if n not in FACETS:
            raise CollectError("BAD_FACET")


def _norm(facet, value):
    if value is None or facet == "decade":
        return value
    v = str(value).strip()
    return libscale.fold(v) if v else None


def oracle_filter(entries, **facets):
    """Naive reference: ids of entries matching all facets (C-4), sorted."""
    _check_facets(facets)
    want = {f: _norm(f, v) for f, v in facets.items()}
    return sorted(e["id"] for e in entries if all(facet_keys(e)[f] == v for f, v in want.items()))


def oracle_group(entries, by):
    _check_facets([by])
    out = {}
    for e in entries:
        out.setdefault(facet_keys(e)[by], []).append(e["id"])
    return {k: sorted(v) for k, v in out.items()}


def with_missing(entries, seed, share=0.1):
    """Copy of libscale entries with fields randomly blanked/dropped (seeded)."""
    rng = random.Random(f"collect-missing:{seed}")
    out = []
    for e in entries:
        e = dict(e)
        for f in ("artist", "genre", "language", "year"):
            if rng.random() < share:
                e[f] = rng.choice([None, "", "  "]) if f != "year" else rng.choice([None, "n/a"])
        out.append(e)
    return out


# ---- adapter contract ---------------------------------------------------------------------


class Store(ABC):
    """Adapter a product store must satisfy (reason codes and semantics: module docstring)."""

    @abstractmethod
    def create(self, kind, name): ...
    @abstractmethod
    def rename(self, cid, name): ...
    @abstractmethod
    def delete(self, cid): ...
    @abstractmethod
    def add(self, cid, song_id, pos=None): ...
    @abstractmethod
    def remove(self, cid, song_id): ...
    @abstractmethod
    def remove_at(self, cid, pos): ...
    @abstractmethod
    def reorder(self, cid, src, dst): ...
    @abstractmethod
    def members(self, cid):
        """List of ``{"id", "missing"}``."""

    @abstractmethod
    def lists(self):
        """Sorted ``(cid, kind, name, count)``."""

    @abstractmethod
    def rescan(self, songs): ...
    @abstractmethod
    def filter(self, **facets): ...
    @abstractmethod
    def group(self, by): ...
    @abstractmethod
    def snapshot(self):
        """Canonical comparable state."""


def _snap(songs, lists):
    return {
        "songs": sorted(songs),
        "missing": sorted(i for i, s in songs.items() if s["missing"]),
        "lists": {
            c: {"kind": v["kind"], "name": v["name"],
                "items": sorted(v["items"]) if v["kind"] == "collection" else list(v["items"])}
            for c, v in sorted(lists.items())
        },
    }  # fmt: skip


class _Base(Store):
    """Shared operation logic over ``self.state`` (songs, lists, next); subclasses persist."""

    state: dict

    def _need(self, code, ok):
        if not ok:
            raise CollectError(code)

    def _apply(self, fn):
        """Run ``fn(state)`` on the live state (Model) or a copy committed afterwards."""
        return fn(self.state)

    def _list(self, st, cid):
        self._need("NO_SUCH_LIST", cid in st["lists"])
        return st["lists"][cid]

    def _name(self, st, name, own=None):
        name = str(name).strip()
        self._need("NAME_EMPTY", bool(name))
        key = libscale.fold(name)
        self._need(
            "NAME_TAKEN",
            all(libscale.fold(v["name"]) != key for c, v in st["lists"].items() if c != own),
        )
        return name

    def create(self, kind, name):
        def op(st):
            self._need("BAD_KIND", kind in KINDS)
            name_ = self._name(st, name)
            cid = f"L{st['next']:04d}"
            st["next"] += 1
            st["lists"][cid] = {"kind": kind, "name": name_, "items": []}
            return cid

        return self._apply(op)

    def rename(self, cid, name):
        def op(st):
            lst = self._list(st, cid)
            lst["name"] = self._name(st, name, cid)

        return self._apply(op)

    def delete(self, cid):
        def op(st):
            self._list(st, cid)
            del st["lists"][cid]

        return self._apply(op)

    def add(self, cid, song_id, pos=None):
        def op(st):
            lst = self._list(st, cid)
            self._need("KIND_MISMATCH", lst["kind"] == "evening" or pos is None)
            self._need("NO_SUCH_SONG", song_id in st["songs"])
            if lst["kind"] == "collection":
                self._need("ALREADY_MEMBER", song_id not in lst["items"])
                lst["items"].append(song_id)
            else:
                n = len(lst["items"])
                at = n if pos is None else pos
                self._need("BAD_POSITION", isinstance(at, int) and 0 <= at <= n)
                lst["items"].insert(at, song_id)

        return self._apply(op)

    def remove(self, cid, song_id):
        def op(st):
            lst = self._list(st, cid)
            self._need("NOT_MEMBER", song_id in lst["items"])
            lst["items"].remove(song_id)

        return self._apply(op)

    def remove_at(self, cid, pos):
        def op(st):
            lst = self._list(st, cid)
            self._need("KIND_MISMATCH", lst["kind"] == "evening")
            self._need("BAD_POSITION", isinstance(pos, int) and 0 <= pos < len(lst["items"]))
            del lst["items"][pos]

        return self._apply(op)

    def reorder(self, cid, src, dst):
        def op(st):
            lst = self._list(st, cid)
            self._need("KIND_MISMATCH", lst["kind"] == "evening")
            n = len(lst["items"])
            ok = all(isinstance(p, int) and 0 <= p < n for p in (src, dst))
            self._need("BAD_POSITION", ok)
            lst["items"].insert(dst, lst["items"].pop(src))

        return self._apply(op)

    def members(self, cid):
        lst = self._list(self.state, cid)
        items = sorted(lst["items"]) if lst["kind"] == "collection" else lst["items"]
        return [{"id": i, "missing": self.state["songs"][i]["missing"]} for i in items]

    def lists(self):
        return [
            (c, v["kind"], v["name"], len(v["items"]))
            for c, v in sorted(self.state["lists"].items())
        ]

    def rescan(self, songs):
        def op(st):
            seen = {s["id"] for s in songs}
            for sid, rec in st["songs"].items():
                if sid not in seen:
                    rec["missing"] = True
            for s in songs:
                st["songs"][s["id"]] = {"meta": dict(s), "missing": False}

        return self._apply(op)

    def snapshot(self):
        return _snap(self.state["songs"], self.state["lists"])


class Model(_Base):
    """Plain in-memory comparison model; filter/group are the naive oracle scans."""

    def __init__(self):
        self.state = {"songs": {}, "lists": {}, "next": 1}

    def _present(self):
        return [r["meta"] for r in self.state["songs"].values() if not r["missing"]]

    def filter(self, **facets):
        return oracle_filter(self._present(), **facets)

    def group(self, by):
        return oracle_group(self._present(), by)


class FakeStore(_Base):
    """JSON-file reference store (C-6, C-7); filter/group through lazily built facet indexes."""

    def __init__(self, path, hook=None):
        self.path, self.hook = Path(path), hook
        self.state = {"songs": {}, "lists": {}, "next": 1}
        if self.path.exists():
            self.state = json.loads(self.path.read_text(encoding="utf-8"))
        self._index = None

    def _hook(self, phase):
        if self.hook:
            self.hook(phase)

    def _apply(self, fn):
        new = copy.deepcopy(self.state)
        result = fn(new)
        self._commit(new)
        self.state, self._index = new, None
        return result

    def _commit(self, state):
        data = json.dumps(state, ensure_ascii=False, sort_keys=True).encode("utf-8")
        tmp = self.path.with_name(self.path.name + ".tmp")
        with open(tmp, "wb") as f:
            f.write(data[: len(data) // 2])
            self._hook("mid-write")
            f.write(data[len(data) // 2 :])
            f.flush()
            os.fsync(f.fileno())
        self._hook("before-replace")
        os.replace(tmp, self.path)
        fd = os.open(self.path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        self._hook("after-replace")

    def _idx(self):
        if self._index is None:
            idx = {f: {} for f in FACETS}
            for sid, rec in self.state["songs"].items():
                if not rec["missing"]:
                    for f, k in facet_keys(rec["meta"]).items():
                        idx[f].setdefault(k, set()).add(sid)
            self._index = idx
        return self._index

    def filter(self, **facets):
        self._need("BAD_FACET", all(f in FACETS for f in facets))
        idx = self._idx()
        sets = [idx[f].get(_norm(f, v), set()) for f, v in facets.items()]
        if not sets:
            return sorted(i for i, r in self.state["songs"].items() if not r["missing"])
        return sorted(set.intersection(*sets))

    def group(self, by):
        self._need("BAD_FACET", by in FACETS)
        return {k: sorted(v) for k, v in self._idx()[by].items()}


# ---- conformance suite --------------------------------------------------------------------


def _songs(n=6):
    return [
        {"id": f"S{i}", "artist": "A", "title": f"t{i}", "genre": "Pop", "language": "German",
         "year": 1980 + i}
        for i in range(n)
    ]  # fmt: skip


def _expect(code, fn, *args, **kw):
    try:
        fn(*args, **kw)
    except CollectError as e:
        assert e.code == code, (code, e.code)
        return
    raise AssertionError(f"{code} not raised")


def _ids(s, cid):
    return [m["id"] for m in s.members(cid)]


def _fresh(open_store):
    s = open_store()
    s.rescan(_songs())
    return s


def _crud(open_store):
    s = _fresh(open_store)
    c = s.create("collection", "Faves")
    e = s.create("evening", "Friday")
    s.rename(c, "Best")
    s.rename(c, "best")  # own name, other case
    assert [x[2] for x in s.lists()] == ["best", "Friday"]
    for i in ("S2", "S1"):
        s.add(c, i)
    assert _ids(s, c) == ["S1", "S2"]
    for i in ("S1", "S2", "S1"):
        s.add(e, i)  # repeats allowed
    s.add(e, "S3", 0)
    assert _ids(s, e) == ["S3", "S1", "S2", "S1"]
    s.reorder(e, 0, 3)
    assert _ids(s, e) == ["S1", "S2", "S1", "S3"]
    s.remove(e, "S1")
    assert _ids(s, e) == ["S2", "S1", "S3"]
    s.remove_at(e, 0)
    s.remove(c, "S1")
    assert _ids(s, e) == ["S1", "S3"] and _ids(s, c) == ["S2"]
    s.delete(e)
    assert [x[0] for x in s.lists()] == [c]
    assert s.create("evening", "Friday") != e  # ids never reused


def _persist(open_store):
    s = _fresh(open_store)
    c = s.create("collection", "Ä")
    e = s.create("evening", "E")
    s.add(c, "S1")
    s.add(e, "S2")
    s.add(e, "S2")
    before = s.snapshot()
    again = open_store()  # restart
    assert again.snapshot() == before
    assert again.create("collection", "Next") != c


def _missing(open_store):
    s = _fresh(open_store)
    c, e = s.create("collection", "C"), s.create("evening", "E")
    for cid in (c, e):
        s.add(cid, "S1")
    s.add(e, "S0")
    s.rescan([x for x in _songs() if x["id"] != "S1"])
    assert s.snapshot()["missing"] == ["S1"]
    assert s.members(e) == [{"id": "S1", "missing": True}, {"id": "S0", "missing": False}]
    assert _ids(s, c) == ["S1"] and "S1" not in s.filter(genre="pop")
    s.rescan([])
    assert len(s.snapshot()["missing"]) == 6 and _ids(s, e) == ["S1", "S0"]
    s.rescan(_songs())
    assert s.members(e) == [{"id": "S1", "missing": False}, {"id": "S0", "missing": False}]
    assert _ids(s, c) == ["S1"] and s.filter(genre="pop") == [f"S{i}" for i in range(6)]
    assert open_store().snapshot() == s.snapshot()


def _facets(open_store):
    s = open_store()
    songs = with_missing(libscale.make_library(80, 3), 3, 0.2)
    s.rescan(songs)
    for by in FACETS:
        assert s.group(by) == oracle_group(songs, by), by
    for e in songs[:20]:
        k = facet_keys(e)
        assert s.filter(artist=e["artist"], decade=k["decade"]) == oracle_filter(
            songs, artist=e["artist"], decade=k["decade"]
        )
    assert s.filter(genre=None) == oracle_filter(songs, genre=None)
    assert s.filter() == sorted(e["id"] for e in songs)


def _reason(code):
    def scenario(open_store):
        s = _fresh(open_store)
        c, e = s.create("collection", "C"), s.create("evening", "E")
        s.add(c, "S0")
        s.add(e, "S0")
        cases = {
            "BAD_KIND": (s.create, "set", "X"),
            "NAME_EMPTY": (s.create, "collection", "  "),
            "NAME_TAKEN": (s.create, "evening", "c"),
            "NO_SUCH_LIST": (s.delete, "L9999"),
            "NO_SUCH_SONG": (s.add, c, "nope"),
            "ALREADY_MEMBER": (s.add, c, "S0"),
            "NOT_MEMBER": (s.remove, c, "S5"),
            "BAD_POSITION": (s.add, e, "S1", 5),
            "KIND_MISMATCH": (s.reorder, c, 0, 0),
            "BAD_FACET": (s.filter, {"mood": "x"}),
        }
        fn, *args = cases[code]
        kw = args.pop() if isinstance(args[-1], dict) else {}
        _expect(code, fn, *args, **kw)
        assert s.snapshot()["lists"][c]["items"] == ["S0"]  # failed call changed nothing

    return scenario


def _atomic(open_store_hooked):
    """Kill at every commit phase: file holds the old or the new state, never a partial one."""

    class Kill(BaseException):
        pass

    for phase, new in (("mid-write", False), ("before-replace", False), ("after-replace", True)):
        armed = []

        def hook(p, phase=phase, armed=armed):
            if armed and p == phase:
                raise Kill

        s = open_store_hooked(hook)
        s.rescan(_songs())
        c = s.create("collection", f"C-{phase}")
        old = s.snapshot()
        armed.append(1)
        try:
            s.add(c, "S1")
        except Kill:
            pass
        else:
            raise AssertionError("kill hook not reached")
        got = open_store_hooked(None).snapshot()
        want = copy.deepcopy(old)
        if new:
            want["lists"][c]["items"].append("S1")
        assert got == want, phase
        assert s.snapshot() == old  # in-memory state rolled back too
    s = open_store_hooked(None)  # leftover temp file from the kill does not disturb the next commit
    s.add(c, "S2")
    assert open_store_hooked(None).snapshot()["lists"][c]["items"] == ["S1", "S2"]


def conformance(factory):
    """Run all scenarios; ``factory(path, hook=None)`` opens a store. Returns failing names."""
    scenarios = {
        "crud": _crud, "persist": _persist, "missing": _missing, "facets": _facets,
        **{f"reason:{c}": _reason(c) for c in REASONS},
    }  # fmt: skip
    failed = []
    for name, sc in scenarios.items():
        with tempfile.TemporaryDirectory(dir=resolve("USN_WORK_DIR")) as d:
            p = Path(d) / "store.json"
            try:
                sc(lambda p=p: factory(p))
            except Exception:
                failed.append(name)
    with tempfile.TemporaryDirectory(dir=resolve("USN_WORK_DIR")) as d:
        p = Path(d) / "store.json"
        try:
            _atomic(lambda hook: factory(p, hook))
        except Exception:
            failed.append("atomic")
    return failed


# ---- seeded sequences against the model ---------------------------------------------------


def run_sequence(open_store, seed, steps=300):
    """Apply one seeded operation sequence to the store and a Model; compare every outcome.

    ``open_store()`` opens the store at a fixed path (restart = call again). Returns the number
    of operations that raised a reason code, per code."""
    rng = random.Random(f"collect-seq:{seed}")
    store, model = open_store(), Model()
    songs = with_missing(libscale.make_library(30, seed), seed, 0.1)
    names = ["Rock", "rock", "Café", "cafe", "Ä", "", " "]
    seen = {}

    def both(op, *args, **kw):
        out = []
        for t in (store, model):
            try:
                out.append(("ok", getattr(t, op)(*args, **kw)))
            except CollectError as e:
                out.append(("err", e.code))
        if op == "create" and out[0][0] == "ok":  # ids come from the same counter
            assert out[0] == out[1], (op, out)
        assert out[0] == out[1], (op, args, out)
        if out[0][0] == "err":
            seen[out[0][1]] = seen.get(out[0][1], 0) + 1
        return out[0]

    both("rescan", songs)
    for _ in range(steps):
        cids = [c for c, *_ in model.lists()] + ["L9999"]
        cid = rng.choice(cids)
        sid = rng.choice([s["id"] for s in songs] + ["nope"])
        pos = rng.choice([None, -1, 0, 1, 2, 3, 50, "x"])
        r = rng.random()
        if r < 0.1:
            both("create", rng.choice(KINDS + ("set",)), rng.choice(names))
        elif r < 0.15:
            both("rename", cid, rng.choice(names))
        elif r < 0.2:
            both("delete", cid)
        elif r < 0.5:
            both("add", cid, sid, pos)
        elif r < 0.6:
            both("remove", cid, sid)
        elif r < 0.7:
            both("remove_at", cid, pos)
        elif r < 0.8:
            both("reorder", cid, pos, rng.choice([0, 1, 2]))
        elif r < 0.85:
            keep = [s for s in songs if rng.random() < 0.7]
            both("rescan", keep if rng.random() < 0.8 else songs)
        elif r < 0.9:
            store = open_store()
        else:
            facet = rng.choice(FACETS + ("mood",))
            both("group", facet)
            e = rng.choice(songs)
            both("filter", **{facet: facet_keys(e).get(facet)})
        assert store.snapshot() == model.snapshot()
        if cid in model.state["lists"]:
            assert store.members(cid) == model.members(cid)
    return seen


# ---- generated libraries ------------------------------------------------------------------


def check_size(open_store, size, seed=1):
    """Filter/group against the oracle on a generated library (500 / 5,000), no timing."""
    entries = with_missing(libscale.make_library(size, seed), seed, 0.05)
    s = open_store()
    s.rescan(entries)
    for by in FACETS:
        assert s.group(by) == oracle_group(entries, by), (size, by)
    for e in entries[:: max(1, size // 25)]:
        k = facet_keys(e)
        for combo in (("artist",), ("genre", "decade"), ("language", "artist", "decade")):
            q = {f: k[f] for f in combo}
            assert s.filter(**q) == oracle_filter(entries, **q), (size, q)
    assert len(s.group("decade")) >= 5


def main():
    work = resolve("USN_WORK_DIR")
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as d:
        d = Path(d)

        def factory(p, hook=None):
            return FakeStore(p, hook)

        failed = conformance(factory)
        assert not failed, failed
        seen = run_sequence(lambda: FakeStore(d / "seq.json"), 1)
        assert set(seen) <= set(REASONS), seen
        for n in SIZES:
            check_size(lambda n=n: FakeStore(d / f"size-{n}.json"), n)
    print(f"collect self-check: ok (sequence reasons {sorted(seen)}; sizes {list(SIZES)})")


if __name__ == "__main__":
    main()
