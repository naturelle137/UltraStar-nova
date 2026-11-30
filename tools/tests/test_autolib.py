# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import random

import pytest

from usn import autolib, prepqueue, readiness


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    root = tmp_path / "library"
    root.mkdir()
    log = []
    chain = [prepqueue.QStage("decode", log=log), prepqueue.QStage("assemble", log=log)]
    return root, chain, log


def test_rescan_restart_and_fencing(setup):
    root, chain, log = setup
    a = root / "a.wav"
    a.write_bytes(b"a")
    lib = autolib.AutoLib(root, chain)
    row = lib.scan()[0]
    assert row["state"] == readiness.NOT_PREPARED
    lib.enqueue("a.wav", 10)
    lib = autolib.AutoLib(root, chain)
    ticket = lib.queue.orch.claim(row["id"])
    a.write_bytes(b"changed")
    row = lib.scan()[0]
    assert (row["state"], row["reason"]) == (readiness.NOT_PREPARED, "INVALIDATED")
    assert not lib.queue.orch.complete(ticket, readiness.Artefacts(10, 10))
    lib.enqueue("a.wav", 10, True)
    lib.queue.drain()
    a.rename(root / "renamed.wav")
    assert lib.scan()[0]["state"] == readiness.PLAYABLE
    lib.enqueue("renamed.wav", 10)
    assert lib.queue.drain() == [] and len(log) == 2
    (root / "renamed.wav").unlink()
    assert lib.scan() == []


def test_seeded_operations_against_model(setup):
    root, chain, log = setup
    rng = random.Random(205)
    model = {}
    lib = autolib.AutoLib(root, chain)
    for _ in range(80):
        name = f"{rng.randrange(5)}.wav"
        op = rng.choice(("add", "remove", "enqueue", "run", "restart"))
        if op == "add" and name not in model:
            (root / name).write_bytes(name.encode())
            model[name] = readiness.NOT_PREPARED
        elif op == "remove" and name in model:
            (root / name).unlink()
            del model[name]
        lib.scan()
        if op == "enqueue" and name in model:
            lib.enqueue(name, 10, bool(rng.randrange(2)))
            if model[name] == readiness.NOT_PREPARED:
                model[name] = readiness.QUEUED
        elif op == "run":
            pending = lib.queue.pending()
            if pending:
                target = next(r["path"] for r in lib.list() if r["id"] == pending[0])
                lib.queue.run_next()
                model[target] = readiness.PLAYABLE
        elif op == "restart":
            lib = autolib.AutoLib(root, chain)
        assert {r["path"]: r["state"] for r in lib.list()} == model
    assert len(log) >= len(set(log))


def test_removed_queue_and_classic(setup):
    root, chain, _ = setup
    (root / "x.wav").write_bytes(b"x")
    classic = root / "classic"
    classic.mkdir()
    (classic / "bad.txt").write_text("invalid")
    lib = autolib.AutoLib(root, chain)
    rows = {r["path"]: r for r in lib.scan()}
    assert (rows["classic"]["state"], rows["classic"]["reason"], rows["classic"]["offers"]) == (
        readiness.CLASSIC_INVALID,
        "INVALID_CLASSIC",
        ["CLASSIC"],
    )
    lib.enqueue("x.wav", 10)
    (root / "x.wav").unlink()
    lib.scan()
    assert not lib.queue.pending()


@pytest.mark.parametrize("when", ["before", "after"])
def test_restart_at_commit_points(setup, monkeypatch, when):
    root, chain, _ = setup
    (root / "a.wav").write_bytes(b"a")
    work = root.parent / "work"

    class Kill(BaseException):
        pass

    def scenario(library):
        library.scan()
        library.enqueue("a.wav", 10)
        library.queue.drain()

    count = [0]

    def hook(phase):
        if phase == when:
            count[0] += 1

    scenario(autolib.AutoLib(root, chain, hook=hook))
    total = count[0]
    for number in range(1, total + 1):
        monkeypatch.setenv("USN_WORK_DIR", str(work / str(number)))
        log = []
        stages = [prepqueue.QStage("decode", log=log), prepqueue.QStage("assemble", log=log)]
        calls = [0]

        def kill(phase, calls=calls, number=number):
            if phase == when:
                calls[0] += 1
                if calls[0] == number:
                    raise Kill

        with pytest.raises(Kill):
            scenario(autolib.AutoLib(root, stages, hook=kill))
        library = autolib.AutoLib(root, stages)
        scenario(library)
        assert library.list()[0]["state"] == readiness.PLAYABLE
        assert len(log) == len(set(log)) == 2
