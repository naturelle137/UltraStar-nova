# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import random
import shutil
import subprocess
import sys

import pytest

from usn import collect, libcollect, libfault, libindex, libscale


@pytest.fixture
def work(tmp_path, monkeypatch):
    w = tmp_path / "work"
    w.mkdir()
    monkeypatch.setenv("USN_WORK_DIR", str(w))
    return w


class Kill(BaseException):
    pass


def scale_tree(work, n=12, seed=1):
    out = work / "lib"
    out.mkdir()
    libscale.write_library(out, n, seed)
    (out / "library.json").unlink()
    return out


def members(lib, cid):
    return [(lib.path_of(m["id"]), m["missing"]) for m in lib.store.members(cid)]


def oracle_agrees(lib):
    ents = lib.entries()
    for by in collect.FACETS:
        assert lib.store.group(by) == collect.oracle_group(ents, by)
    for e in ents:
        k = collect.facet_keys(e)
        for q in ({"artist": e["artist"]}, {"genre": k["genre"], "decade": k["decade"]},
                  {"language": k["language"], "artist": k["artist"]}):  # fmt: skip
            assert lib.store.filter(**q) == collect.oracle_filter(ents, **q)


def test_ds_fix_filter_group_and_play(work):
    out = work / "fix"
    libfault.generate(out, 1)
    lib = libcollect.Library(out / "library")
    lib.rescan()
    present = lib.entries()
    assert present and len(present) < len(lib.index)  # DS-FIX holds invalid songs
    oracle_agrees(lib)
    assert all(e["artist"] for e in present)  # DS-FIX songs carry no genre/year: missing key
    valid = [p for p, r in lib.index.items() if r["verdict"] == "valid"]
    assert {e["path"] for e in present} == set(valid)
    invalid = next(p for p, r in lib.index.items() if r["verdict"] != "valid")
    with pytest.raises(collect.CollectError) as err:  # never valid: cannot join a list
        lib.store.add(lib.store.create("collection", "C"), lib.id_of(invalid))
    assert err.value.code == "NO_SUCH_SONG"


def test_play_skips_missing_and_invalid_with_reason(work):
    root = scale_tree(work, 6)
    lib = libcollect.Library(root)
    lib.rescan()
    eve = lib.store.create("evening", "Fri")
    ids = [lib.id_of(f"S{i:05d}") for i in range(6)]
    for sid in ids + [ids[0]]:
        lib.store.add(eve, sid)
    shutil.rmtree(root / "S00001")  # missing
    (root / "S00002" / "song.wav").unlink()  # invalid: LIB-AUDIO-MISSING
    (root / "S00004" / "song.wav").unlink()
    lib.rescan()
    pl = libcollect.Player(lib, eve)
    item, skips = pl.start()
    got, all_skips = [item["pos"]], list(skips)
    assert skips == []
    while True:
        item, skips = pl.next()
        all_skips += skips
        if item is None:
            break
        got.append(item["pos"])
    assert got == [0, 3, 5, 6]
    by = {s["pos"]: s for s in all_skips}
    assert sorted(by) == [1, 2, 4]
    assert by[1]["code"] == "SONG-MISSING" and by[1]["path"] == "S00001"
    assert by[2]["code"] == "SONG-INVALID" and "LIB-AUDIO-MISSING" in by[2]["reasons"]
    assert pl.next() == (None, [])
    with pytest.raises(collect.CollectError):
        libcollect.Player(lib, lib.store.create("collection", "C"))


def test_play_trailing_skips_and_empty(work):
    root = scale_tree(work, 3)
    lib = libcollect.Library(root)
    lib.rescan()
    eve = lib.store.create("evening", "E")
    assert libcollect.Player(lib, eve).start() == (None, [])
    for i in (0, 1):
        lib.store.add(eve, lib.id_of(f"S{i:05d}"))
    shutil.rmtree(root / "S00001")
    lib.rescan()
    item, skips = libcollect.Player(lib, eve).start()
    assert item["pos"] == 0
    pl = libcollect.Player(lib, eve)
    pl.start()
    item, skips = pl.next()
    assert item is None and [s["pos"] for s in skips] == [1]


class Model:
    """Plain model: tokens with a current path (None = gone), lists of tokens."""

    def __init__(self, names):
        self.path = {n: n for n in names}  # token -> path
        self.last = dict(self.path)
        self.lists = {}

    def move(self, tok, new):
        self.path[tok] = self.last[tok] = new

    def gone(self, tok):
        self.path[tok] = None

    def view(self, cid):
        return [(self.last[t], self.path[t] is None) for t in self.lists[cid]]


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_seeded_add_rename_remove_rescan_sequence(work, monkeypatch, seed):
    rng = random.Random(f"libcollect:{seed}")
    root = scale_tree(work, 12, seed)
    backup = work / "backup"
    backup.mkdir()
    lib = libcollect.Library(root)
    lib.rescan()
    model = Model(sorted(p.name for p in root.iterdir()))
    sids = {t: lib.id_of(t) for t in model.path}
    for kind, name in (("evening", "E"), ("collection", "C")):
        cid = lib.store.create(kind, name)
        model.lists[cid] = []
        for t in rng.sample(sorted(model.path), 6):
            lib.store.add(cid, sids[t])
            model.lists[cid].append(t)
    fresh = 0

    def kill_next_index_write():
        real = libindex._commit

        def boom(*a, **k):
            raise Kill

        monkeypatch.setattr(libindex, "_commit", boom)
        before = lib.store.snapshot()
        with pytest.raises(Kill):
            lib.rescan()
        assert lib.store.snapshot() == before
        monkeypatch.setattr(libindex, "_commit", real)

    for step in range(25):
        live = sorted(t for t, p in model.path.items() if p is not None)
        gone = sorted(t for t, p in model.path.items() if p is None)
        r = rng.random()
        if r < 0.25 and live:  # rename
            t = rng.choice(live)
            fresh += 1
            new = f"R{fresh}"
            (root / model.path[t]).rename(root / new)
            model.move(t, new)
        elif r < 0.5 and len(live) > 2:  # remove (back up for a later return)
            t = rng.choice(live)
            shutil.copytree(root / model.path[t], backup / t)
            shutil.rmtree(root / model.path[t])
            model.gone(t)
        elif r < 0.7 and gone:  # reappear at the old path
            t = rng.choice(gone)
            shutil.copytree(backup / t, root / model.last[t])
            shutil.rmtree(backup / t)
            model.path[t] = model.last[t]
        elif r < 0.85 and live:  # add a duplicate folder
            t = rng.choice(live)
            fresh += 1
            new = f"D{fresh}"
            shutil.copytree(root / model.path[t], root / new)
            model.path[new] = model.last[new] = new
            lib.rescan(rng.random() < 0.5)
            sid = lib.id_of(new)
            assert sid != lib.id_of(model.path[t]) and sid not in sids.values()
            sids[new] = sid
            cid = rng.choice(sorted(model.lists))
            if model.lists[cid].count(new) == 0 and (
                lib.store.members(cid) is not None
            ):
                kind = dict((c, k) for c, k, *_ in lib.store.lists())[cid]
                if kind == "evening" or new not in model.lists[cid]:
                    lib.store.add(cid, sid)
                    model.lists[cid].append(new)
        if rng.random() < 0.15:
            kill_next_index_write()
        if rng.random() < 0.2:
            lib = libcollect.Library(root)  # restart
        lib.rescan(rng.random() < 0.7)
        for cid in model.lists:
            exp = model.view(cid)
            if dict((c, k) for c, k, *_ in lib.store.lists())[cid] == "collection":
                exp = sorted(exp, key=lambda e: lib.id_of(e[0]))
            assert members(lib, cid) == exp, (step, cid)
        oracle_agrees(lib)
    assert lib.rescan(False)["changes"]["unchanged"] == 0
    for cid in model.lists:
        assert len(lib.store.members(cid)) == len(model.lists[cid])


def test_rename_and_return_keep_position_and_duplicates_separate(work):
    root = scale_tree(work, 4)
    shutil.copytree(root / "S00000", root / "copy")
    lib = libcollect.Library(root)
    lib.rescan()
    a, b, c = (lib.id_of(p) for p in ("S00000", "copy", "S00002"))
    assert len({a, b}) == 2
    eve = lib.store.create("evening", "E")
    for s in (c, a, b, a):
        lib.store.add(eve, s)
    (root / "S00002").rename(root / "moved")
    resp = lib.rescan()
    assert resp["renamed"] == [["S00002", "moved"]] and lib.id_of("moved") == c
    saved = shutil.copytree(root / "S00000", work / "keep")
    shutil.rmtree(root / "S00000")
    lib.rescan()
    assert members(lib, eve) == [("moved", False), ("S00000", True), ("copy", False),
                                 ("S00000", True)]  # fmt: skip
    shutil.copytree(saved, root / "S00000")
    lib.rescan()
    assert lib.id_of("S00000") == a
    assert [m["id"] for m in lib.store.members(eve)] == [c, a, b, a]
    assert all(not m["missing"] for m in lib.store.members(eve))


def test_killed_writes_keep_state_and_ids(work, monkeypatch):
    root = scale_tree(work, 5)
    lib = libcollect.Library(root)
    lib.rescan()
    col = lib.store.create("collection", "C")
    s1 = lib.id_of("S00001")
    lib.store.add(col, s1)
    (root / "S00001").rename(root / "n1")
    shutil.copytree(root / "S00003", root / "extra")

    phases = []

    def hook(p):
        phases.append(p)
        if p == "mid-write" and len(phases) > 0:
            raise Kill

    lib.store.hook = hook  # kill the store write after the id map was committed
    with pytest.raises(Kill):
        lib.rescan()
    again = libcollect.Library(root)  # restart: ids committed, store still old
    assert again.id_of("extra") == "S0006"
    again.rescan()
    assert again.id_of("n1") == s1 and again.id_of("extra") == "S0006"
    assert members(again, col) == [("n1", False)]

    def os_error(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(libindex, "_commit", os_error)
    shutil.rmtree(root / "extra")
    before = again.store.snapshot()
    resp = again.rescan()
    assert {"path": ".", "code": "LIB-INDEX-WRITE-FAILED"} in resp["errors"]
    assert again.store.snapshot() == before


def test_cli_check(work, tmp_path):
    import os

    env = {**os.environ, "USN_WORK_DIR": str(work)}
    p = subprocess.run([sys.executable, "-m", "usn.libcollect"], capture_output=True, text=True,
                       env=env, check=False)  # fmt: skip
    assert p.returncode == 0, p.stderr
    v = json.loads(p.stdout)
    assert v["ok"] and v["invalid"] > 0 and v["played"] == 3
