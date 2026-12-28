# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known answers of the TL-K2.P harness (`tlk2_product.py`, WP-M2-16): onset detection, host busy
share, page-cache eviction and the TL-K2 / aggregation rules it relies on. Synthetic data only."""

import json
import os
import shutil
import subprocess
import sys

import pytest
from usn import eventlog

import tlk2_product as t


def test_onset_is_first_frame_at_threshold():
    assert t.onset_index([0.0, 0.1, -0.29, 0.0, -0.3, 0.9]) == 4
    assert t.onset_index([0.0] * 10) is None


def test_host_busy_share():
    a = [100, 0, 100, 800, 0, 0, 0, 0]
    b = [150, 0, 150, 900, 0, 0, 0, 0]  # +100 busy, +100 idle
    assert t.host_busy(a, b) == pytest.approx(0.5)
    assert t.host_busy(a, a) == 0.0


@pytest.mark.skipif(shutil.which("fincore") is None, reason="fincore not installed")
def test_evict_drops_the_song_files_from_the_page_cache(tmp_path):
    folder = tmp_path / "song"
    folder.mkdir()
    big = folder / "a.bin"
    with big.open("wb") as f:
        f.write(os.urandom(8 << 20))
        f.flush()
        os.fsync(f.fileno())
    big.read_bytes()
    assert t.resident_share(big) > 0.5  # read back: cached
    assert big in t.evict(folder)
    assert t.resident_share(big) < t.RESIDENT_MAX


def _session(sel, play, shown, d_intro):
    return [
        {"kind": "t_sel", "rep": 1, "song": "s", "t_ms": sel},
        {"kind": "t_play", "t_ms": play},
        {"kind": "line_shown", "line": 1, "first_note_ms": d_intro, "t_ms": shown},
    ]


def test_tl_k2_excludes_the_intro_and_reports_raw():
    r = eventlog.tl_k2(_session(1000, 1700, 1750, 5000))
    assert (r["tl_k2_ms"], r["tl_k2_raw_ms"]) == (700, 5700)


def test_aggregate_uses_the_maximum_below_20_samples():
    rs = [{"tl_k2_ms": v * 1000, "tl_k2_raw_ms": v * 1000 + 1000} for v in range(1, 11)]
    a = eventlog.aggregate(rs)["tl_k2"]
    assert (a["median_s"], a["p90_s"], a["p90_is_max"]) == (5.5, 10.0, True)


def test_harness_help_runs_without_a_corpus():
    r = subprocess.run(["python", "-I", t.__file__, "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and "--run-id" in r.stdout


def test_rcsim_prefix_is_a_command_usn_rcsim_accepts():
    p = t.rcsim_prefix("x-round1-1")
    assert p[:3] == [sys.executable, "-m", "usn.rcsim"] and p[-1] == "--"
    assert p[p.index("--lc") + 1] == "LC-1" and p[p.index("--run-id") + 1] == "x-round1-1"
    r = subprocess.run([*p[:3], "run", "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and "--run-id" in r.stdout


def _fake_run(tmp_path, monkeypatch, verdicts):
    """A Run whose product attempts end in the given RC-SIM verdicts (None: no record written)."""
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))  # own host lock, never the real one
    monkeypatch.delenv(t.rcsim.LOCK_ENV, raising=False)
    monkeypatch.setattr(t.time, "sleep", lambda s: None)
    stopped = []
    monkeypatch.setattr(t.subprocess, "run", lambda argv, **kw: stopped.append(argv))
    run = t.Run(tmp_path, {}, [], [], rc_sim="x")
    calls = []

    def body():
        n = len(calls)
        calls.append(n)
        run.rc_run = f"x-{n}"
        d = tmp_path / "runs" / run.rc_run
        d.mkdir(parents=True)
        if verdicts[n] is not None:
            (d / "rcsim.json").write_text(json.dumps({"run_id": run.rc_run, "valid": verdicts[n], "scope": {}}))
        return f"result-{n}"

    return run, body, calls, stopped


def test_discarded_rcsim_runs_are_repeated_and_listed(tmp_path, monkeypatch):
    run, body, calls, stopped = _fake_run(tmp_path, monkeypatch, [False, None, True])
    assert t.measured(run, tmp_path, "round1", 3, body) == ("result-2", "x-2")
    rounds = [json.loads(ln) for ln in (tmp_path / "rounds.jsonl").read_text().splitlines()]
    assert [(r["attempt"], r["valid"]) for r in rounds] == [(1, False), (2, False), (3, True)]
    assert stopped == [["systemctl", "--user", "stop", "usn-rcsim-x-1.scope"]]  # only the run without a record


def test_no_valid_rcsim_run_is_an_error(tmp_path, monkeypatch):
    run, body, calls, _ = _fake_run(tmp_path, monkeypatch, [False, False])
    with pytest.raises(RuntimeError, match="no valid RC-SIM run"):
        t.measured(run, tmp_path, "round1", 2, body)
    assert len(calls) == 2


def test_without_rcsim_the_body_runs_once(tmp_path):
    assert t.measured(t.Run(tmp_path, {}, [], []), tmp_path, "round1", 3, lambda: 7) == (7, None)


def test_drop_stems_removes_the_stems_only_entries_and_keeps_prepared_songs(tmp_path):
    for key, schema in (("aa", "usn.prep-stems/0"), ("bb", "usn.prep/0")):
        (tmp_path / key).mkdir()
        (tmp_path / key / "prep.json").write_text(json.dumps({"schema": schema}))
    assert t.drop_stems(tmp_path) == 1
    assert [p.name for p in tmp_path.iterdir()] == ["bb"]
    with pytest.raises(RuntimeError, match="separation model"):
        t.require_separation({"separation_model_missing": True})
