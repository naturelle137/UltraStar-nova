# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""VM-12 readiness scenarios RDY-27..39 and RDY-26 fencing on the stub orchestrator."""

import json

import pytest

from usn import readiness as rd

B = ("CLASSIC", "RETRY")


def make(tmp_path=None, **kw):
    o = rd.Orchestrator(tmp_path / "state.json" if tmp_path else None, **kw)
    o.discover_audio("s")
    return o


def prepare(o, song="s"):
    t = o.request(song)
    assert t is not None
    o.run(t)
    return o.view(song)


def expect(v, state, reason, offers):
    assert (v.state, v.reason, v.offers) == (state, reason, offers)
    assert not v.playable or state in (rd.PLAYABLE, rd.REDUCED)


def test_happy_path_playable():
    o = make()
    expect(prepare(o), rd.PLAYABLE, None, ())


def test_rdy27_decode():
    o = make()
    o.stages.inject("s", "decode", "DECODE", ())
    expect(prepare(o), rd.FAILED, "DECODE", B)


CAP = rd.ALL_CONDITIONAL  # an orchestrator whose capabilities supply every conditional offer


def test_rdy28_separation_crash():
    """Contract v1 (ADR-0041 item 1): no capability, so failed with CLASSIC, RETRY (ML-F15 fallback)."""
    o = make()
    o.stages.inject("s", "separate", "STAGE_CRASH")
    expect(prepare(o), rd.FAILED, "STAGE_CRASH", B)


def test_rdy28_with_capabilities_the_recovery_is_offered():
    o = make(conditional=CAP)
    o.stages.inject("s", "separate", "STAGE_CRASH")
    expect(
        prepare(o),
        rd.FALLBACK,
        "STAGE_CRASH",
        B + ("SUPPLY_INSTRUMENTAL", "REDUCED_MIX", "STORED_INSTRUMENTAL"),
    )


def test_rdy28_unexpected_exception_does_not_escape():
    o = make()
    o.stages.run = lambda *a: 1 / 0
    assert prepare(o).reason == "STAGE_CRASH"


@pytest.mark.parametrize("reason,n", [("TIMEOUT", 29), ("WORKER_OOM", 30)])
def test_rdy29_30_timeout_oom(reason, n):
    o = make()
    o.stages.inject("s", "separate", reason)
    expect(prepare(o), rd.FAILED, reason, B)
    o = make(conditional=CAP)
    o.stages.inject("s", "separate", reason)
    expect(prepare(o), rd.FAILED, reason, B + ("PRECOMPUTE",))


def test_rdy31_missing_lyrics():
    o = make()
    o.stages.inject("s", "lyrics", "MISSING_LYRICS")
    expect(prepare(o), rd.FAILED, "MISSING_LYRICS", B)
    o = make(conditional=CAP)
    o.stages.inject("s", "lyrics", "MISSING_LYRICS")
    expect(prepare(o), rd.FALLBACK, "MISSING_LYRICS", B + ("SUPPLY_LYRICS", "LYRICS_FREE"))


def test_rdy32_low_confidence():
    o = make()
    o.stages.inject("s", "assemble", "LOW_CONFIDENCE")
    expect(prepare(o), rd.FAILED, "LOW_CONFIDENCE", B)
    o = make(conditional=CAP)
    o.stages.inject("s", "assemble", "LOW_CONFIDENCE")
    expect(prepare(o), rd.FALLBACK, "LOW_CONFIDENCE", B + ("CONTOUR", "EDIT_REIMPORT"))


def test_rdy33_cancel_queued_and_preparing_reject_late_completion():
    o = make()
    o.request("s", background=True)
    expect(o.cancel("s"), rd.NOT_PREPARED, "CANCELLED", B)
    o.request("s", background=True)
    t = o.claim("s")
    assert o.cancel("s").state == rd.NOT_PREPARED
    assert o.complete(t, rd.Artefacts(10, 10)) is False
    assert o.run(t) is False
    expect(o.view("s"), rd.NOT_PREPARED, "CANCELLED", B)


def test_rdy34_restart_during_preparation(tmp_path):
    o = make(tmp_path)
    o.request("s", background=True)
    old = o.claim("s")
    for _ in range(2):  # repeated restart is deterministic
        o = rd.Orchestrator(tmp_path / "state.json")
        v = o.view("s")
        expect(v, rd.PREPARING, "INTERRUPTED", B)
    assert o.complete(old, rd.Artefacts(10, 10)) is False  # lost worker fenced
    t = rd.Ticket("s", o.songs["s"]["generation"], o.songs["s"]["attempt"])
    assert o.run(t)
    expect(o.view("s"), rd.PLAYABLE, None, ())
    assert [h["reason"] for h in o.history("s")] == ["INTERRUPTED", "INTERRUPTED"]
    assert rd.Orchestrator(tmp_path / "state.json").view("s").state == rd.PLAYABLE


def test_rdy34_restart_from_queued_is_deterministic(tmp_path):
    o = make(tmp_path)
    o.request("s", background=True)
    assert rd.Orchestrator(tmp_path / "state.json").view("s") == rd.View(
        rd.PREPARING, "INTERRUPTED", B
    )


def test_rdy34_recovery_failure_applies_rdy21(tmp_path):
    o = make(tmp_path)
    o.request("s")
    o = rd.Orchestrator(tmp_path / "state.json", resume=False)
    expect(o.view("s"), rd.FAILED, "INTERRUPTED", B)


def test_rdy34_cancel_persisted_wins_over_stale_completion(tmp_path):
    o = make(tmp_path)
    t = o.request("s")
    o.cancel("s")
    o = rd.Orchestrator(tmp_path / "state.json")
    expect(o.view("s"), rd.NOT_PREPARED, "CANCELLED", B)
    assert o.complete(t, rd.Artefacts(10, 10)) is False


def test_rdy35_cache_corrupt():
    o = make()
    o.stages.inject("s", "separate", "CACHE_CORRUPT", extras=())
    expect(prepare(o), rd.FALLBACK, "CACHE_CORRUPT", B)
    o.stages.inject("s", "separate", "CACHE_CORRUPT", extras=("STORED_INSTRUMENTAL",))
    expect(prepare(o), rd.FALLBACK, "CACHE_CORRUPT", B + ("STORED_INSTRUMENTAL",))


@pytest.mark.parametrize("attr,val", [("truncate_to", 90.0), ("undecodable", True)])
def test_rdy36_incomplete_or_undecodable_never_playable(attr, val):
    o = make()
    setattr(o.stages, attr, val)
    v = prepare(o)
    expect(v, rd.FAILED, "INCOMPLETE", B)
    assert not v.playable


def test_rdy36_unsupported_reduced_flag_rejected():
    o = make()
    t = o.request("s")
    assert o.complete(t, rd.Artefacts(10, 10, flags=("mystery",)))
    assert o.view("s").state == rd.FAILED


def test_rdy37_pipeline_change_during_preparation(tmp_path):
    o = make(tmp_path)
    t = o.request("s")
    o.set_pipeline("p2")
    expect(o.view("s"), rd.NOT_PREPARED, "INVALIDATED", B)
    assert o.complete(t, rd.Artefacts(10, 10)) is False
    t2 = o.request("s")  # revalidation before play: new attempt, new generation
    assert t2.generation == t.generation + 1
    assert o.complete(t, rd.Artefacts(10, 10)) is False
    # through a restart with a different pipeline version the request stands (ADR-0041 item 5)
    o2 = rd.Orchestrator(tmp_path / "state.json", pipeline="p3")
    expect(o2.view("s"), rd.PREPARING, None, ())
    assert o2.songs["s"]["generation"] == t2.generation + 1
    assert [h["reason"] for h in o2.history("s")] == ["INVALIDATED", "INVALIDATED"]
    assert o2.complete(t2, rd.Artefacts(10, 10)) is False  # the old attempt is fenced
    # without a worker that can resume, the request waits queued
    o3 = rd.Orchestrator(tmp_path / "state.json", pipeline="p4", resume=False)
    expect(o3.view("s"), rd.QUEUED, None, ())


def test_rdy37_result_does_not_survive_a_version_change_across_a_restart(tmp_path):
    o = make(tmp_path)
    prepare(o)
    o2 = rd.Orchestrator(tmp_path / "state.json", pipeline="p2")
    expect(o2.view("s"), rd.NOT_PREPARED, "INVALIDATED", B)


def test_rdy37_playable_is_invalidated():
    o = make()
    prepare(o)
    expect(o.invalidate_source("s"), rd.NOT_PREPARED, "INVALIDATED", B)


def test_rdy38_lyrics_free_reduced():
    o = make()
    o.stages.lyrics_free_validated = True
    o.stages.inject("s", "lyrics", "MISSING_LYRICS")
    v = prepare(o)
    expect(v, rd.REDUCED, "MISSING_LYRICS", B)
    assert v.flags == ("lyrics-free",)
    o = make(conditional=CAP)
    o.stages.lyrics_free_validated = True
    o.stages.inject("s", "lyrics", "MISSING_LYRICS")
    expect(prepare(o), rd.REDUCED, "MISSING_LYRICS", B + ("SUPPLY_LYRICS",))


def test_rdy39_invalid_classic():
    o = rd.Orchestrator()
    expect(o.discover_classic("c", False), rd.CLASSIC_INVALID, "INVALID_CLASSIC", ("CLASSIC",))
    with pytest.raises(rd.TransitionError):
        o.request("c")  # no auto verdict for classic entries
    expect(o.discover_classic("c", True), rd.CLASSIC_VALID, None, ())  # change revalidated


def test_rdy25_offer_selection_starts_attempt_inputs_alone_are_no_verdict():
    o = make(conditional=CAP)
    o.stages.inject("s", "separate", "STAGE_CRASH")
    prepare(o)
    with pytest.raises(rd.TransitionError):
        o.select_offer("s", "PRECOMPUTE")  # not offered
    t = o.select_offer("s", "SUPPLY_INSTRUMENTAL")
    assert o.view("s").state == rd.PREPARING
    o.run(t)
    assert o.view("s").state == rd.PLAYABLE


def test_rdy18_duplicate_requests_single_attempt():
    o = make()
    o.request("s", background=True)
    assert o.request("s") is None and o.request("s", background=True) is None
    t = o.claim("s")
    assert o.request("s") is None and o.songs["s"]["attempt"] == t.attempt == 1


def test_rdy19_progress_only_for_current_attempt():
    o = make()
    t = o.request("s")
    assert o.progress(t, "separate", 0.5) and o.songs["s"]["stage"] == "separate"
    o.cancel("s")
    assert o.progress(t, "separate", 0.9) is False


def test_newer_attempt_fences_older():
    o = make()
    t1 = o.request("s")
    o.cancel("s")
    t2 = o.request("s")
    assert o.complete(t1, rd.Artefacts(10, 10)) is False
    assert o.complete(t2, rd.Artefacts(10, 10)) is True


def test_transition_outside_table_rejected():
    o = make()
    with pytest.raises(rd.TransitionError):
        o._commit("s", rd.PLAYABLE)  # not-prepared -> playable
    assert o.view("s").state == rd.NOT_PREPARED


def test_unknown_state_is_non_playable_and_unknown_format_rejected(tmp_path):
    assert not rd.View("playable-v2", None, ()).playable
    p = tmp_path / "state.json"
    p.write_text(json.dumps({"format": "other/9", "songs": {}}))
    with pytest.raises(rd.ReadinessError):
        rd.Orchestrator(p)


def test_state_file_is_replaced_atomically(tmp_path):
    o = make(tmp_path)
    prepare(o)
    assert not (tmp_path / "state.json.tmp").exists()
    d = json.loads((tmp_path / "state.json").read_text())
    assert d["songs"]["s"]["state"] == rd.PLAYABLE
