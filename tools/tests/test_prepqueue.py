# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from usn import prepqueue as pq
from usn import readiness as rdy
from usn import stages


class Kill(BaseException):
    """Simulated process kill."""


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    for n in ("a", "b", "c", "d"):
        (tmp_path / n).write_bytes(n.encode())
    return tmp_path


def chain(behaviour=None, log=None, version=stages.VERSION):
    return [
        pq.QStage("decode", behaviour, version, log),
        pq.QStage("assemble", behaviour, version, log),
    ]


def enq(q, env, name, **kw):
    return q.enqueue(name, env / name, 10.0, **kw)


def test_on_demand_overtakes_background(env):
    q = pq.PrepQueue(env / "s.json", chain())
    for n in "abc":
        enq(q, env, n)
    enq(q, env, "d", on_demand=True)
    assert q.pending() == ["d", "a", "b", "c"]
    enq(q, env, "c", on_demand=True)  # promotion, not a second entry
    assert q.pending() == ["c", "d", "a", "b"]
    assert q.drain() == ["c", "d", "a", "b"]
    assert all(q.view(s).playable and q.state(s) == rdy.PLAYABLE for s in "abcd")


def test_duplicate_enqueue_idempotent(env):
    log = []
    q = pq.PrepQueue(env / "s.json", chain(log=log))
    enq(q, env, "a")
    attempt = q.orch.songs["a"]["attempt"]
    enq(q, env, "a")
    assert q.orch.songs["a"]["attempt"] == attempt and q.pending() == ["a"]
    q.drain()
    enq(q, env, "a", on_demand=True)
    assert q.state("a") == rdy.PLAYABLE and q.pending() == [] and len(log) == 2


@pytest.mark.parametrize("when", ["before", "after"])
def test_kill_at_every_commit_point(env, when, monkeypatch):
    def scenario(store, log, kill_at):
        count = [0]

        def hook(w):
            if w == when:
                count[0] += 1
                if count[0] == kill_at:
                    raise Kill

        q = pq.PrepQueue(store, chain(log=log), hook=hook)
        enq(q, env, "a")
        enq(q, env, "b")
        enq(q, env, "c", on_demand=True)
        q.drain()
        return count[0]

    monkeypatch.setenv("USN_WORK_DIR", str(env / "work-dry"))
    total = scenario(env / "dry.json", [], 0)
    assert total > 6
    for k in range(1, total + 1):
        monkeypatch.setenv("USN_WORK_DIR", str(env / f"work{k}"))  # own stage cache per run
        store, log = env / f"s{k}.json", []
        with pytest.raises(Kill):
            scenario(store, log, k)
        q = pq.PrepQueue(store, chain(log=log))  # restart; client re-enqueues, idempotent
        for n, od in (("a", False), ("b", False), ("c", True)):
            enq(q, env, n, on_demand=od)
        q.drain()
        assert all(q.state(s) == rdy.PLAYABLE for s in "abc"), k
        assert len(log) == len(set(log)) == 6, (k, log)  # no stage completed twice, none lost


def test_restart_requeues_in_order_and_marks_interrupted(env):
    store = env / "s.json"
    q = pq.PrepQueue(store, chain())
    enq(q, env, "a")
    enq(q, env, "b", on_demand=True)
    q.orch.claim("b")  # killed while preparing
    q2 = pq.PrepQueue(store, chain())
    assert q2.pending() == ["b", "a"]
    assert q2.view("b").reason == "INTERRUPTED" and q2.state("b") == rdy.QUEUED
    assert q2.drain() == ["b", "a"]


def test_cancel_retry_and_transitions(env):
    q = pq.PrepQueue(env / "s.json", chain({"a": "crash"}))
    enq(q, env, "a")
    enq(q, env, "b")
    v = q.cancel("b")
    assert (v.state, v.reason) == (rdy.NOT_PREPARED, "CANCELLED") and q.pending() == ["a"]
    q.drain()
    assert q.state("a") in (rdy.FAILED, rdy.FALLBACK) and q.view("a").reason == "STAGE_CRASH"
    with pytest.raises(rdy.TransitionError):
        q.retry("b")
    q.orch.stages.chain = chain()  # fault gone
    q.retry("a")
    q.drain()
    assert q.state("a") == rdy.PLAYABLE
    enq(q, env, "b")  # re-enqueue after cancel
    assert q.drain() == ["b"]


def test_stage_version_change_invalidates_but_keeps_queue(env):
    store = env / "s.json"
    q = pq.PrepQueue(store, chain())
    enq(q, env, "a")
    enq(q, env, "b")
    q.run_next()
    q2 = pq.PrepQueue(store, chain(version="v2"))
    assert q2.state("a") == rdy.NOT_PREPARED and q2.view("a").reason == "INVALIDATED"
    assert q2.state("b") == rdy.QUEUED and q2.orch.songs["b"]["generation"] == 1
    assert q2.drain() == ["b"] and q2.state("b") == rdy.PLAYABLE
    enq(q2, env, "a")
    q2.drain()
    assert q2.state("a") == rdy.PLAYABLE
    q2.invalidate("a")
    assert q2.state("a") == rdy.NOT_PREPARED


@pytest.mark.parametrize(
    "mode,reason",
    [
        ("crash", "STAGE_CRASH"),
        ("oom", "WORKER_OOM"),
        ("hang", "TIMEOUT"),
        ("invalid", "INCOMPLETE"),
        ("short", "INCOMPLETE"),
    ],
)
def test_faulty_stage_does_not_block_next_job(env, mode, reason):
    q = pq.PrepQueue(env / "s.json", chain({"a": mode}), timeout_s=0.3)
    enq(q, env, "a")
    enq(q, env, "b")
    assert q.drain() == ["a", "b"]
    v = q.view("a")
    assert not v.playable and v.reason == reason and "CLASSIC" in v.offers
    assert q.state("b") == rdy.PLAYABLE


def test_cache_corrupting_stage_does_not_block_or_poison(env):
    q = pq.PrepQueue(env / "s.json", chain({"b": "corrupt-cache"}))
    enq(q, env, "a")
    q.drain()
    enq(q, env, "b")
    enq(q, env, "c")
    q.drain()
    assert all(q.state(s) == rdy.PLAYABLE for s in "abc")
    q.invalidate("a")
    enq(q, env, "a")  # its cache entries were garbled: recomputed, still playable
    q.drain()
    assert q.state("a") == rdy.PLAYABLE


def test_store_is_valid_json_and_classic_rejected(env):
    q = pq.PrepQueue(env / "s.json", chain())
    enq(q, env, "a")
    assert json.loads((env / "s.json").read_text())["songs"]["a"]["state"] == rdy.QUEUED
    q.orch.discover_classic("x", True)
    with pytest.raises(rdy.TransitionError):
        enq(q, env, "x")


def test_module_self_check(env, capsys):
    pq.main()
    assert "ok" in capsys.readouterr().out
