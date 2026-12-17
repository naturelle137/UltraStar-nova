# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known answers of the corpus-scale import harness (measure_import.py, WP-M3-06): the steps it runs
inside RC-SIM against the headless product on a synthetic library, and the rule that only a valid
run counts. No corpus, media or real lyrics; no timing is judged.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from usn import rcsim
from usn.corpus import build_manifest, manifest_lines

import measure_import
from test_corpus_smoke import song
from test_headless import built  # noqa: F401  (fixture: the extension is built)


def test_the_scope_steps_import_restart_rescan_and_smoke_in_chunks(tmp_path):
    root = tmp_path / "corpus"
    song(root, "s1", "Short")
    song(root, "s2", "Other")
    work = tmp_path / "work"
    (work / "manifests").mkdir(parents=True)
    recs = build_manifest(root)
    (work / "manifests" / "corpus-v2.jsonl").write_text(manifest_lines(recs))
    run = work / "runs" / "t"
    env = os.environ | {"USN_CORPUS_DIR": str(root), "USN_WORK_DIR": str(work)}

    def step(*args):
        p = subprocess.run([sys.executable, "-I", measure_import.__file__, "--run-id", "t", "--display",
                            "headless", "--workers", "1", "--batch", "1", *args],
                           env=env, capture_output=True, text=True, timeout=300)
        assert p.returncode == 0, p.stdout + p.stderr[-3000:]

    step("--step", "library")
    lib = json.loads((run / "library.json").read_text())
    assert (lib["import"]["songs"], lib["import"]["parsed"], lib["restart"]["parsed"], lib["rescan"]["parsed"]) == (2, 2, 0, 0)
    assert lib["restart"]["rows_identical"] and lib["rescan"]["rows_identical"] and lib["index_bytes"] > 0
    step("--step", "smoke", "--chunk", str(run / "chunk-0-0"))
    first = measure_import.jsonl(run / "chunk-0-0" / "results.jsonl")
    (run / "results.jsonl").write_text((run / "chunk-0-0" / "results.jsonl").read_text())  # what accept does
    step("--step", "smoke", "--chunk", str(run / "chunk-1-0"))
    second = measure_import.jsonl(run / "chunk-1-0" / "results.jsonl")
    assert len(first) == len(second) == 1 and {first[0]["id"], second[0]["id"]} == {r["id"] for r in recs}


def test_the_audio_only_step_lists_every_linked_file_once_and_keeps_the_prepared_state(tmp_path):
    """KPI-03 corpus part on plain audio (WP-M4-11): a folder of links to the audio files of a
    synthetic corpus (no .txt beside them) is imported, rescanned and restarted; duplicates are
    listed once per file, a song without audio has no row, the prepared state survives."""
    root = tmp_path / "corpus"
    song(root, "s1", "One")
    song(root, "s2", "Two")  # the same audio bytes as s1: a duplicate in the manifest
    song(root, "s3", "Three", audio=False)  # the manifest has no audio for it
    (song(root, "s4", "Four") / "a.wav").write_bytes(b"not audio" * 100)  # listed; preparing it fails
    work = tmp_path / "work"
    (work / "manifests").mkdir(parents=True)
    recs = build_manifest(root)
    (work / "manifests" / "corpus-v2.jsonl").write_text(manifest_lines(recs))
    env = os.environ | {"USN_CORPUS_DIR": str(root), "USN_WORK_DIR": str(work)}
    p = subprocess.run([sys.executable, "-I", measure_import.__file__, "--run-id", "a", "--step", "audio-only"],
                       env=env, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stdout + p.stderr[-3000:]
    out = json.loads((work / "runs" / "a" / "audio-only.json").read_text())
    ids = {r["folder"] if "folder" in r else r["txt"].split("/")[0]: r["id"] for r in recs}
    assert (out["manifest_songs"], out["links"], out["expected_listed"]) == (4, 3, 3)
    assert out["links_are_symlinks"] and out["bytes_copied"] == 0
    assert out["not_listed_by_cause"] == {"manifest-audio-missing": 1} and out["not_listed_ids"] == [ids["s3"]]
    assert out["manifest_duplicate_audio_groups"] == [sorted([ids["s1"], ids["s2"]])]
    assert out["reference"]["differences"] == [] and out["reference"]["entries"] == 3
    imp = out["product"]["import"]
    assert (imp["rows"], imp["failures"], imp["states"]) == (3, {}, {"not-prepared": 3})
    assert out["product"]["prepared"]["states"].count("playable-reduced") == 2
    assert out["product"]["rescan"]["failures"] == {} and out["product"]["rescan"]["state_changes"] == []
    assert out["product"]["restart"]["prepared_rows"] == 2 and out["product"]["restart"]["state_changes"] == []
    assert out["product"]["worker_runs_after"] == out["product"]["prepared"]["worker_runs"] == 2  # a rescan prepares nothing
    assert (out["failures"], out["crashes"], out["corpus_files_changed"]) == (0, 0, [])
    shown = json.dumps(out)
    assert "One" not in shown and str(root) not in shown and "a.wav" not in shown  # ids and counts only


def record(run_id, valid, exit_code=0, oom=0):
    return {"run_id": run_id, "profile": "p", "lc": "LC-U", "valid": valid, "exit_code": exit_code, "wall_s": 1.0,
            "scope": {"memory_peak": 10, "oom_kill": oom}, "scope_live": {}, "unit_result": "",
            "hygiene": {"host_nonscope_pct": 0.0, "group_nonscope_pct": 0.0}}


@pytest.fixture
def fake(tmp_path, monkeypatch):
    """rcsim.run answering from a list of (valid, exit code) without running anything."""
    outcomes, commands = [], []

    def run(cfg, lc, command, work, *, run_id, **kw):
        commands.append(command)
        (work / "runs" / run_id).mkdir(parents=True)  # as the real one does
        return record(run_id, *outcomes.pop(0))

    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    monkeypatch.setenv(rcsim.LOCK_ENV, "1")  # no host lock in a unit test
    monkeypatch.setattr(rcsim, "run", run)
    monkeypatch.setattr(measure_import.measure_search, "wait_quiet", lambda *a: (0.0, 0.0))
    return outcomes, commands


def test_an_invalid_run_is_discarded_and_repeated(tmp_path, fake):
    outcomes, commands = fake
    outcomes += [(False,), (True,)]
    kept = []
    measure_import.scoped(tmp_path, "id", "smoke-0", ["x", "chunk-{attempt}"], kept.append)
    assert kept == [1] and [c[1] for c in commands] == ["chunk-0", "chunk-1"]
    assert [r["valid"] for r in measure_import.jsonl(tmp_path / "runs.jsonl")] == [False, True]
    measure_import.scoped(tmp_path, "id", "smoke-0", ["x"], kept.append)  # resumed: already measured
    assert len(commands) == 2


def test_a_resume_after_a_killed_run_takes_the_next_attempt_number(tmp_path, fake):
    outcomes, commands = fake
    (tmp_path / "runs" / "id-smoke-0-0").mkdir(parents=True)  # killed: no record in the ledger
    outcomes.append((True,))
    kept = []
    measure_import.scoped(tmp_path, "id", "smoke-0", ["x", "chunk-{attempt}"], kept.append)
    assert kept == [1] and commands[0][1] == "chunk-1"


def test_a_call_starts_no_more_runs_than_its_budget(tmp_path, fake, monkeypatch):
    outcomes, commands = fake
    monkeypatch.setattr(measure_import.Budget, "left", 1)
    outcomes.append((False,))
    with pytest.raises(SystemExit) as stop:
        measure_import.scoped(tmp_path, "id", "smoke-0", ["x"])
    assert stop.value.code == measure_import.EXIT_MORE and len(commands) == 1


@pytest.mark.parametrize("outcome", [(True, 1), (False, 137, 1)], ids=["failed command", "oom kill"])
def test_a_failed_command_or_an_oom_kill_stops_the_measurement(tmp_path, fake, outcome):
    fake[0].extend([outcome, outcome])
    for _ in range(2):  # a resume measures it again instead of taking it as done
        with pytest.raises(SystemExit):
            measure_import.scoped(tmp_path, "id", "library", ["x"])
    assert not fake[0]
