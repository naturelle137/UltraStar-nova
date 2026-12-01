# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from test_pipeline import SONG, _stereo
from usn import cachereal, prepverdict, readiness


@pytest.fixture
def setup(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    wav = work / "song.wav"
    _stereo(SONG, wav)
    store = work / "store.json"
    prep = prepverdict.Prep(store, variant="centre", theta=0.1)
    for song in ("a", "b"):
        prep.submit(song, wav, None, "de")
    prep.drain()
    usage = {s: {"last_use": i, "pinned": False} for i, s in enumerate(("a", "b"))}
    return work, wav, store, prep, usage


def snapshot(work):
    return {str(p.relative_to(work)): p.read_bytes() for p in work.rglob("*") if p.is_file()}


def test_shared_protection_and_recovery(setup):
    work, wav, store, prep, usage = setup
    before = snapshot(work)
    data = json.loads(store.read_text())
    entries, _ = cachereal.manifest(work / "stage-cache", work, data, usage)
    assert all(entry.last_use == 1 for entry in entries)
    usage["b"]["pinned"] = True
    result = cachereal.execute(store, usage, 0)
    assert snapshot(work) == before
    assert not result["attainable"] and not result["evict"]
    usage["b"]["pinned"] = False
    result = cachereal.execute(store, usage, 0, apply=True)
    assert result["attainable"] and result["evict"]
    assert not list((work / "stage-cache").glob("*.json"))
    data = json.loads(store.read_text())
    assert all(data["songs"][s]["state"] == readiness.NOT_PREPARED for s in ("a", "b"))
    assert wav.read_bytes() == before["song.wav"]
    prep = prepverdict.Prep(store, variant="centre", theta=0.1)
    for song in ("a", "b"):
        prep.submit(song, wav, None, "de")
    prep.drain()
    assert all(prep.queue.view(s).playable for s in ("a", "b"))
    after = snapshot(work)
    assert {
        k: json.loads(v)["result"]["artefacts"]
        for k, v in before.items()
        if k.startswith("stage-cache/")
    } == {
        k: json.loads(v)["result"]["artefacts"]
        for k, v in after.items()
        if k.startswith("stage-cache/")
    }


@pytest.mark.parametrize("stop_after", [1, 2, 3])
def test_interruption_resumes(setup, stop_after):
    work, _, store, _, usage = setup
    calls = []

    def interrupt(key):
        calls.append(key)
        if len(calls) == stop_after:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        cachereal.execute(store, usage, 0, apply=True, hook=interrupt)
    data = json.loads(store.read_text())
    assert all(data["songs"][s]["state"] == readiness.NOT_PREPARED for s in ("a", "b"))
    cachereal.execute(store, usage, 0, apply=True)
    assert not list((work / "stage-cache").glob("*.json"))
    assert not (work / "cachereal-journal.json").exists()


def test_queued_and_classic_are_protected(setup):
    work, wav, store, prep, usage = setup
    prep.submit("queued", wav, None, "de")
    prep.queue.orch.discover_classic("classic", True)
    usage["queued"] = {"last_use": 0, "pinned": False}
    before = snapshot(work)
    result = cachereal.execute(store, usage, 0, apply=True)
    assert not result["attainable"] and not result["evict"]
    assert snapshot(work) == before


@pytest.mark.parametrize("legacy", [False, True])
def test_interruption_then_shared_owner_pinned(setup, legacy):
    work, _, store, _, usage = setup

    def interrupt(_key):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        cachereal.execute(store, usage, 0, apply=True, hook=interrupt)
    before = {p.name: p.read_bytes() for p in (work / "stage-cache").glob("*.json")}
    assert before
    if legacy:
        journal = work / "cachereal-journal.json"
        saved = json.loads(journal.read_text())
        del saved["owners"]
        journal.write_text(json.dumps(saved))
    usage["b"]["pinned"] = True
    result = cachereal.execute(store, usage, 0, apply=True)
    assert {p.name: p.read_bytes() for p in (work / "stage-cache").glob("*.json")} == before
    assert not result["attainable"] and result["missing_bytes"] > 0
    assert not (work / "cachereal-journal.json").exists()
