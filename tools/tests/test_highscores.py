# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import random

import pytest

from usn import highscores as hs


class Kill(BaseException):
    """Simulated process kill."""


def make(path, rules=("0",), hook=None):
    return hs.HighscoreStore(path, rules, hook)


def sub(s, i, **kw):
    return s.submit(**hs._entry(i, **kw))


def test_reference_store_passes_contract(tmp_path):
    hs.check_contract(lambda p, k: hs.HighscoreStore(p, k), tmp_path)


def test_restart_keeps_entries_and_idempotency(tmp_path):
    p = tmp_path / "s.json"
    s = make(p)
    assert sub(s, 1, score=900).code == "STORED"
    assert sub(s, 2, score=950, excluded_share=0.5).code == "STORED"
    s2 = make(p)
    assert s2.ranking(hs.H1, "0") == s.ranking(hs.H1, "0")
    assert s2.ranking(hs.H1, "0")[0].partial
    assert sub(s2, 1, score=900).code == "DUPLICATE"
    assert json.loads(p.read_text())["schema"] == hs.SCHEMA


def test_reasons_and_rejects_keep_data(tmp_path):
    s = make(tmp_path / "s.json")
    sub(s, 1)
    before = (tmp_path / "s.json").read_bytes()
    assert s.submit(**hs._entry(2, score=3), aborted=True).code == "ABORTED"
    assert sub(s, 3, rule_version="7").code == "UNKNOWN_RULE_VERSION"
    assert sub(s, 4, score=10001).code == "INVALID_SCORE"
    assert sub(s, 5, timestamp=-1).code == "INVALID_FIELD"
    assert s.submit(performance_id="x").code == "INVALID_FIELD"
    assert (tmp_path / "s.json").read_bytes() == before


def test_old_rule_version_stays_readable_but_not_submittable(tmp_path):
    p = tmp_path / "s.json"
    s = make(p, ("0", "1"))
    sub(s, 1, rule_version="0")
    s2 = make(p, ("1",))
    assert len(s2.ranking(hs.H1, "0")) == 1
    assert sub(s2, 2, rule_version="0").code == "UNKNOWN_RULE_VERSION"


@pytest.mark.parametrize("point", hs.POINTS)
def test_kill_at_every_commit_point(tmp_path, point):
    for k in (1, 2, 3):  # kill during the k-th commit
        p = tmp_path / f"s{k}.json"
        count = [0]

        def hook(name, p=p, count=count, k=k):
            if name == "before":
                count[0] += 1
            if name == point and count[0] == k:
                if point == "tmp-created":  # torn temp file
                    p.with_name(p.name + ".tmp").write_bytes(b'{"schema": "usn.hi')
                raise Kill

        s = make(p, hook=hook)
        for i in range(1, k):
            sub(s, i)
        with pytest.raises(Kill):
            sub(s, k)
        r = make(p)  # restart
        assert r.damage is None
        ids = {e.performance_id for e in r.entries.values()}
        committed = point in ("replaced", "done")
        assert ids == {f"p{i}" for i in range(1, k + (1 if committed else 0))}, (point, k)
        assert sub(r, k).code in ("STORED", "DUPLICATE")  # client retry, idempotent
        assert len(make(p).entries) == k


def test_write_failure_reports_and_leaves_memory_and_file(tmp_path):
    def hook(name):
        if name == "tmp-written":
            raise OSError("disk full")

    p = tmp_path / "s.json"
    s = make(p)
    sub(s, 1)
    s.hook = hook
    assert sub(s, 2).code == "WRITE_FAILED"
    assert len(s.entries) == 1 and len(make(p).entries) == 1


DAMAGED = [
    b"",
    b"not json",
    b'{"schema": "other/1", "entries": []}',
    b'{"schema": "usn.highscores/0"}',
    b"[]",
    b"\xff\xfe",
]


@pytest.mark.parametrize("blob", DAMAGED)
def test_damaged_store_is_preserved_and_recoverable(tmp_path, blob):
    p = tmp_path / "s.json"
    p.write_bytes(blob)
    s = make(p)
    assert sub(s, 1).code == "STORE_DAMAGED"
    with pytest.raises(hs.StoreError) as e:
        s.ranking(hs.H1, "0")
    assert e.value.code == "STORE_DAMAGED"
    assert p.read_bytes() == blob
    assert s.quarantine().ok
    assert (tmp_path / "s.json.damaged-1").read_bytes() == blob and not p.exists()
    assert sub(s, 1).code == "STORED"
    assert s.quarantine().code == "INVALID_FIELD"  # healthy store: nothing to quarantine


def test_damaged_entry_and_duplicate_ids_and_repeated_quarantine(tmp_path):
    p = tmp_path / "s.json"
    e = hs._entry(1)
    for entries in ([{**e, "score": 99999}], [e, e]):
        p.write_text(json.dumps({"schema": hs.SCHEMA, "entries": entries}))
        s = make(p)
        assert s.damage and sub(s, 2).code == "STORE_DAMAGED"
        assert s.quarantine().ok
    assert {f.name for f in tmp_path.glob("s.json.damaged-*")} == {
        "s.json.damaged-1",
        "s.json.damaged-2",
    }


def test_stray_tmp_is_ignored(tmp_path):
    p = tmp_path / "s.json"
    p.with_name("s.json.tmp").write_bytes(b"junk")
    s = make(p)
    assert sub(s, 1).code == "STORED" and len(make(p).entries) == 1


def test_seeded_sequences_against_plain_model(tmp_path):
    songs, rules, players = (hs.H1, hs.H2), ("0", "1"), ("Ann", "Ben", "Cy")
    for seed in range(8):
        rng = random.Random(seed)
        p = tmp_path / f"m{seed}.json"
        s, model = make(p, rules), {}
        for step in range(60):
            op = rng.random()
            if op < 0.1:
                s = make(p, rules)  # restart
                continue
            pid = f"p{rng.randrange(40)}"
            kw = {
                "performance_id": pid,
                "song_hash": rng.choice(songs),
                "player": rng.choice(players),
                "score": rng.choice([0, 1, 500, 500, 10000, rng.randrange(10001)]),
                "rule_version": rng.choice(rules),
                "excluded_share": rng.choice([0, 0, 0.25]),
                "timestamp": rng.randrange(5),
            }
            aborted = op > 0.9
            got = s.submit(aborted=aborted, **kw)
            if aborted:
                want = "ABORTED"
            elif pid in model:
                want = "DUPLICATE" if model[pid] == kw else "ID_CONFLICT"
            else:
                want = "STORED"
                model[pid] = kw
            assert got.code == want, (seed, step)
        for song in songs:
            for rule in rules:
                grp = [
                    m for m in model.values() if (m["song_hash"], m["rule_version"]) == (song, rule)
                ]
                grp.sort(key=lambda m: (-m["score"], m["timestamp"], m["performance_id"]))
                assert [e.performance_id for e in s.ranking(song, rule)] == [
                    m["performance_id"] for m in grp
                ]
                for pl in players:
                    mine = [m for m in grp if m["player"] == pl]
                    pb = s.personal_best(song, pl, rule)
                    assert (pb.performance_id if pb else None) == (
                        mine[0]["performance_id"] if mine else None
                    )


# ---- mutation tests: each broken store must be caught by the contract check ----


class Mutant(hs.HighscoreStore):
    mutation = ""

    def submit(self, *, aborted=False, **f):
        m = self.mutation
        if m == "stores-aborted":
            aborted = False
        if m == "accepts-high-score" and f.get("score") == 10001:
            f["score"] = 10000
        if m == "accepts-unknown-rule" and f.get("rule_version") == "9":
            f["rule_version"] = "0"
        if m == "negative-score" and f.get("score") == -1:
            f["score"] = 0
        if m == "bool-score" and f.get("score") is True:
            f["score"] = 1
        if m == "float-score" and isinstance(f.get("score"), float):
            f["score"] = int(f["score"])
        if m == "overwrite-duplicate" and f.get("performance_id") in self.entries:
            del self.entries[f["performance_id"]]
        if m == "double-store" and f.get("performance_id") in self.entries:
            self.entries[f["performance_id"] + "x"] = self.entries[f["performance_id"]]
            return hs.Result(True, "DUPLICATE")
        if m == "drop-share":
            f["excluded_share"] = 0
        return super().submit(aborted=aborted, **f)

    def _group(self, song, rule):
        m = self.mutation
        g = super()._group(song, "0" if m == "mix-rules" else rule)
        if m == "tie-by-id":
            g.sort(key=lambda e: (-e.score, e.performance_id))
        if m == "tie-late-first":
            g.sort(key=lambda e: (-e.score, -e.timestamp, e.performance_id))
        if m == "ascending":
            g.reverse()
        if m == "mix-songs":
            g = sorted(
                (e for e in self.entries.values() if e.rule_version == rule),
                key=lambda e: e.order_key,
            )
        return g

    def personal_best(self, song, player, rule):
        if self.mutation == "pb-latest":
            mine = [e for e in self._group(song, rule) if e.player == player]
            return max(mine, key=lambda e: e.timestamp, default=None)
        if self.mutation == "pb-any-player":
            return next(iter(self._group(song, rule)), None)
        return super().personal_best(song, player, rule)

    def _load(self):
        super()._load()
        if self.mutation == "forget-restart":
            self.entries = {}
        if self.mutation == "wipe-damaged" and self.damage:
            self.path.write_bytes(b"{}")
            self.damage = None

    def _commit(self, entries):
        if self.mutation == "no-persist":
            return
        super()._commit(entries)


MUTATIONS = [
    "stores-aborted", "accepts-high-score", "accepts-unknown-rule", "negative-score",
    "bool-score", "float-score", "overwrite-duplicate", "double-store", "drop-share",
    "mix-rules", "tie-by-id", "tie-late-first", "ascending", "mix-songs", "pb-latest",
    "pb-any-player", "forget-restart", "wipe-damaged", "no-persist",
]  # fmt: skip


@pytest.mark.parametrize("mutation", MUTATIONS)
def test_contract_check_detects_mutation(tmp_path, mutation):
    cls = type("M", (Mutant,), {"mutation": mutation})
    with pytest.raises(hs.ContractViolation):
        hs.check_contract(lambda p, k: cls(p, k), tmp_path)


def test_module_self_check(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    hs.main()
    assert "ok" in capsys.readouterr().out
