# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Highscore and personal-best store contract with rule versions (ML-C4 :full, DR-IF08
"highscores keep the rule version", DR-SUB09, DR-M12 tooling part).

Run ``python -m usn.highscores`` for a self-check. Tooling only: no maturity credit, no
product-stack choice (DR-AD01), no corpus, no media, no measured run.

Two parts: ``HighscoreStore`` (reference store: JSON file, atomic commit) and
``check_contract`` (black-box contract check that any store with the same interface, e.g. the
product store, must pass; the mutation tests prove it detects broken stores).

Interface: ``submit(performance_id=, song_hash=, player=, score=, rule_version=,
excluded_share=, timestamp=, aborted=False) -> Result`` (never raises on bad input),
``ranking(song_hash, rule_version) -> list[Entry]`` (best first, position = rank),
``personal_best(song_hash, player, rule_version) -> Entry | None``. Queries raise
``StoreError`` while the store file is damaged.

Reason codes (``Result.code``): STORED, DUPLICATE (both ok), ABORTED, UNKNOWN_RULE_VERSION,
INVALID_SCORE, INVALID_FIELD, ID_CONFLICT, STORE_DAMAGED, WRITE_FAILED (not ok; nothing stored).

Prototype assumptions (choices the specs leave open):
- H-1 Entry: ``performance_id`` (non-empty str, <= 64 chars, idempotency key), ``song_hash``
  (64 lowercase hex, content hash of the song), ``player`` (local name, 1..32 chars after strip,
  no control characters, compared exactly and case-sensitively), ``score`` (int 0..10000, bool
  rejected), ``rule_version`` (str, as stamped by the scoring engine), ``excluded_share``
  (finite number 0..1, share of reduced/excluded parts), ``timestamp`` (int UTC epoch seconds >= 0).
- H-2 Groups are ``(song_hash, rule_version)``. Entries of different rule versions are never
  ranked together and a personal best is never taken across versions. Old rule versions stay
  readable; only submission checks ``known_rules`` (default: the current reference rules).
- H-3 Order inside a group: score descending, then timestamp ascending (earlier performance
  first), then performance_id ascending. Total order, so ranks are positions without shared
  ranks. The excluded share does not change the order; ``Entry.partial`` (share > 0) marks it.
- H-4 Idempotency: same performance_id with identical content is DUPLICATE (ok, nothing
  changes); same id with different content is ID_CONFLICT (rejected, stored one kept).
- H-5 Aborted songs (``aborted=True``) are ABORTED before any other check and never stored.
- H-6 Persistence: one JSON document ``{"schema": "usn.highscores/0", "entries": [...]}``,
  written to ``<store>.tmp``, fsynced, ``os.replace``d over the store, directory fsynced.
  Memory changes only after the commit succeeded; single writer process, no file lock. A stray
  tmp file is ignored and overwritten. ``hook(point)`` runs at the commit points
  (``before``, ``tmp-created``, ``tmp-written``, ``tmp-synced``, ``replaced``, ``done``); a hook
  raising a BaseException simulates a process kill there.
- H-7 A store file that is unreadable, not valid JSON, of unknown schema or holds an invalid or
  duplicate entry is damaged: every operation reports STORE_DAMAGED, the file is never
  modified or deleted. Only an explicit ``quarantine()`` renames it to ``<store>.damaged-N``
  (kept for recovery) and starts an empty store.
"""

import json
import math
import os
import random
import re
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from usn import scoring
from usn.paths import resolve

SCHEMA = "usn.highscores/0"
MAX_SCORE = 10000
POINTS = ("before", "tmp-created", "tmp-written", "tmp-synced", "replaced", "done")
_HASH = re.compile(r"[0-9a-f]{64}")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


class StoreError(Exception):
    def __init__(self, code, detail=""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code, self.detail = code, detail


class ContractViolation(AssertionError):
    """A store broke the highscore contract."""


@dataclass(frozen=True)
class Entry:
    performance_id: str
    song_hash: str
    player: str
    score: int
    rule_version: str
    excluded_share: float
    timestamp: int

    @property
    def partial(self):
        return self.excluded_share > 0

    @property
    def order_key(self):  # H-3
        return (-self.score, self.timestamp, self.performance_id)


@dataclass(frozen=True)
class Result:
    ok: bool
    code: str
    detail: str = ""


def _num(v):
    return isinstance(v, int | float) and not isinstance(v, bool)


def _validate(raw, known_rules=None):
    """Entry from a field dict, or StoreError(code). `known_rules` None: persisted data."""
    try:
        score, rule = raw["score"], raw["rule_version"]
        if known_rules is not None and (not isinstance(rule, str) or rule not in known_rules):
            raise StoreError("UNKNOWN_RULE_VERSION", repr(rule))
        if isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= MAX_SCORE:
            raise StoreError("INVALID_SCORE", repr(score))
        pid, song, player = raw["performance_id"], raw["song_hash"], raw["player"]
        share, ts = raw["excluded_share"], raw["timestamp"]
    except KeyError as e:
        raise StoreError("INVALID_FIELD", f"missing {e.args[0]}") from None
    checks = {
        "performance_id": isinstance(pid, str) and 0 < len(pid) <= 64,
        "song_hash": isinstance(song, str) and bool(_HASH.fullmatch(song)),
        "player": isinstance(player, str)
        and 0 < len(player.strip()) <= 32
        and player == player.strip()
        and not _CONTROL.search(player),
        "rule_version": isinstance(rule, str) and bool(rule),
        "excluded_share": _num(share) and math.isfinite(share) and 0 <= share <= 1,
        "timestamp": isinstance(ts, int) and not isinstance(ts, bool) and ts >= 0,
    }
    for name, good in checks.items():
        if not good:
            raise StoreError("INVALID_FIELD", name)
    return Entry(pid, song, player, score, rule, share, ts)


def _fsync_dir(path):
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:  # pragma: no cover - platform without directory fds
        return
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class HighscoreStore:
    def __init__(self, path, known_rules=(scoring.RULE_VERSION,), hook=None):
        self.path, self.known_rules, self.hook = Path(path), frozenset(known_rules), hook
        self.entries, self.damage = {}, None
        self._load()

    def _load(self):
        try:
            if not self.path.exists():
                return
            doc = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
                raise StoreError("STORE_DAMAGED", "unknown schema")
            entries = {}
            for raw in doc["entries"]:
                e = _validate(raw)
                if e.performance_id in entries:
                    raise StoreError("STORE_DAMAGED", f"duplicate id {e.performance_id}")
                entries[e.performance_id] = e
            self.entries = entries
        except (OSError, ValueError, KeyError, TypeError, StoreError) as e:
            detail = e.detail if isinstance(e, StoreError) and e.detail else repr(e)
            self.entries, self.damage = {}, detail

    def _point(self, name):
        if self.hook:
            self.hook(name)

    def _commit(self, entries):  # H-6
        data = json.dumps(
            {"schema": SCHEMA, "entries": [asdict(e) for e in entries.values()]}, sort_keys=True
        ).encode()
        tmp = self.path.with_name(self.path.name + ".tmp")
        self._point("before")
        with open(tmp, "wb") as f:
            self._point("tmp-created")
            f.write(data)
            f.flush()
            self._point("tmp-written")
            os.fsync(f.fileno())
        self._point("tmp-synced")
        os.replace(tmp, self.path)
        self._point("replaced")
        _fsync_dir(self.path.parent)
        self._point("done")

    def submit(self, *, aborted=False, **fields):
        if self.damage is not None:
            return Result(False, "STORE_DAMAGED", self.damage)
        if aborted:  # H-5
            return Result(False, "ABORTED")
        try:
            e = _validate(fields, self.known_rules)
        except StoreError as err:
            return Result(False, err.code, err.detail)
        old = self.entries.get(e.performance_id)
        if old is not None:  # H-4
            return Result(True, "DUPLICATE") if old == e else Result(False, "ID_CONFLICT")
        try:
            self._commit({**self.entries, e.performance_id: e})
        except OSError as err:
            return Result(False, "WRITE_FAILED", repr(err))
        self.entries[e.performance_id] = e
        return Result(True, "STORED")

    def _group(self, song_hash, rule_version):
        if self.damage is not None:
            raise StoreError("STORE_DAMAGED", self.damage)
        group = (
            e
            for e in self.entries.values()
            if e.song_hash == song_hash and e.rule_version == rule_version
        )
        return sorted(group, key=lambda e: e.order_key)

    def ranking(self, song_hash, rule_version):
        return self._group(song_hash, rule_version)

    def personal_best(self, song_hash, player, rule_version):
        return next((e for e in self._group(song_hash, rule_version) if e.player == player), None)

    def quarantine(self):
        """Keep a damaged store file as ``<store>.damaged-N`` and start empty (H-7)."""
        if self.damage is None:
            return Result(False, "INVALID_FIELD", "store is not damaged")
        n = 1
        while (dest := self.path.with_name(f"{self.path.name}.damaged-{n}")).exists():
            n += 1
        os.rename(self.path, dest)
        self.entries, self.damage = {}, None
        return Result(True, dest.name)


# ---- contract check (usable on any store with the same interface) ----

H1, H2 = "a" * 64, "b" * 64


def _entry(i, **kw):
    f = {
        "performance_id": f"p{i}",
        "song_hash": H1,
        "player": "Ann",
        "score": 5000,
        "rule_version": "0",
        "excluded_share": 0,
        "timestamp": 1000 + i,
    }
    return {**f, **kw}


def _need(cond, msg):
    if not cond:
        raise ContractViolation(msg)


def _pids(entries):
    return [e.performance_id for e in entries]


def check_contract(make, workdir):
    """Run the contract against ``make(path, known_rules) -> store`` in fresh files below
    `workdir`; raises ContractViolation naming the first broken rule."""
    workdir = Path(workdir)
    n = [0]

    def fresh():
        n[0] += 1
        return workdir / f"contract-{n[0]}.json"

    def code(store, **kw):
        return store.submit(**kw).code

    path = fresh()
    s = make(path, ("0", "1"))
    _need(code(s, **_entry(1, score=100)) == "STORED", "valid submission not stored")
    _need(_pids(s.ranking(H1, "0")) == ["p1"], "stored entry not ranked")
    # idempotency
    _need(code(s, **_entry(1, score=100)) == "DUPLICATE", "duplicate not reported")
    _need(len(s.ranking(H1, "0")) == 1, "duplicate stored twice")
    _need(code(s, **_entry(1, score=200)) == "ID_CONFLICT", "conflicting id accepted")
    _need(s.ranking(H1, "0")[0].score == 100, "conflicting id overwrote entry")
    # rejects never store
    rejects = [
        ("ABORTED", _entry(2, aborted=True)),
        ("UNKNOWN_RULE_VERSION", _entry(3, rule_version="9")),
        ("INVALID_SCORE", _entry(4, score=-1)),
        ("INVALID_SCORE", _entry(5, score=10001)),
        ("INVALID_SCORE", _entry(6, score=1.5)),
        ("INVALID_SCORE", _entry(7, score=True)),
        ("INVALID_SCORE", _entry(8, score="9")),
        ("INVALID_FIELD", _entry(9, song_hash="xyz")),
        ("INVALID_FIELD", _entry(10, player="  ")),
        ("INVALID_FIELD", _entry(11, excluded_share=1.5)),
    ]
    for want, kw in rejects:
        got = s.submit(**kw)
        _need(got.code == want and not got.ok, f"{want} expected, got {got.code}")
    _need(len(s.ranking(H1, "0")) == 1, "rejected submission was stored")
    # extremes are valid
    for i, sc in ((12, 0), (13, MAX_SCORE)):
        _need(code(s, **_entry(i, score=sc, player="Ext")) == "STORED", f"score {sc} rejected")
    # rule versions never mix
    s.submit(**_entry(14, rule_version="1", score=9999, player="Ann"))
    _need(_pids(s.ranking(H1, "1")) == ["p14"], "rule version 1 ranking mixed")
    _need(_pids(s.ranking(H1, "0")) == ["p13", "p1", "p12"], "rule version 0 ranking mixed")
    _need(s.personal_best(H1, "Ann", "0").performance_id == "p1", "personal best crossed versions")
    _need(s.personal_best(H1, "Ann", "1").performance_id == "p14", "personal best missing")
    _need(s.personal_best(H1, "Nobody", "0") is None, "personal best for unknown player")
    # songs and players are separate
    s.submit(**_entry(15, song_hash=H2, score=10000))
    _need(len(s.ranking(H1, "0")) == 3, "songs mixed")
    s.submit(**_entry(16, player="Ben", score=7000))
    _need(
        s.personal_best(H1, "Ann", "0").performance_id == "p1",
        "personal best taken from other player",
    )
    _need(s.personal_best(H1, "Ben", "0").performance_id == "p16", "player best wrong")
    s.submit(**_entry(17, score=4000))  # a better score replaces the personal best
    _need(s.personal_best(H1, "Ann", "0").performance_id == "p17", "better score not best")
    s.submit(**_entry(19, score=3000))  # a worse one never does
    _need(s.personal_best(H1, "Ann", "0").performance_id == "p17", "worse score became best")
    # excluded share stays marked
    s.submit(**_entry(18, player="Cy", score=6000, excluded_share=0.25))
    e = next(x for x in s.ranking(H1, "0") if x.performance_id == "p18")
    _need(e.partial and e.excluded_share == 0.25, "excluded share lost")
    _need(not s.ranking(H1, "0")[-1].partial, "full entry marked partial")
    # tie order is stable: earlier first, then id
    t = make(fresh(), ("0",))
    for i, ts in ((3, 50), (1, 50), (2, 10), (4, 99)):
        t.submit(**_entry(i, score=777, timestamp=ts, player=f"T{i}"))
    _need(_pids(t.ranking(H1, "0")) == ["p2", "p1", "p3", "p4"], "tie order not stable")
    # restart keeps everything
    before = (s.ranking(H1, "0"), s.ranking(H1, "1"), s.ranking(H2, "0"))
    s2 = make(path, ("0", "1"))
    _need(
        (s2.ranking(H1, "0"), s2.ranking(H1, "1"), s2.ranking(H2, "0")) == before,
        "restart lost data",
    )
    _need(code(s2, **_entry(1, score=100)) == "DUPLICATE", "duplicate after restart stored")
    # damaged file: reason code, never modified
    bad = fresh()
    bad.write_bytes(b'{"schema": "usn.highscores/0", "entries": [')
    d = make(bad, ("0",))
    _need(code(d, **_entry(1)) == "STORE_DAMAGED", "damaged store accepted a submission")
    _need(
        bad.read_bytes() == b'{"schema": "usn.highscores/0", "entries": [', "damaged file touched"
    )


# ---- self-check ----


def main():
    work = resolve("USN_WORK_DIR")
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as d:
        check_contract(lambda p, k: HighscoreStore(p, k), d)
        rng = random.Random(0)
        s = HighscoreStore(Path(d) / "run.json")
        for i in range(20):
            s.submit(**_entry(i, score=rng.randrange(MAX_SCORE + 1)))
        assert len(s.ranking(H1, "0")) == 20
    print("highscores self-check: ok (contract holds)")


if __name__ == "__main__":
    main()
