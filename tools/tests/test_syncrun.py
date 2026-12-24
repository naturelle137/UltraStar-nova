# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-syncrun: sampling, credit, order and resume on synthetic input (WP-M3-02).
The measured run itself (host lock, scope, product, corpus) is not run here."""

import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from usn import syncrun

HZ = os.sysconf("SC_CLK_TCK")
GROUP = [2, 3]
CFG = {"hygiene": {"max_pct": 10.0, "group_cpus": GROUP}}


def stat(total, per_cpu):
    d = {"cpu": total}
    d.update({f"cpu{i}": v for i, v in enumerate(per_cpu)})
    return d


def test_sample_subtracts_scope_and_own_once():
    # 4 CPUs, 10 s: 20 s of host busy time, 6 s scope, 1 s own -> 13 s foreign of 40 CPU-s
    a, b = stat(0, [0] * 4), stat(20 * HZ, [3 * HZ, 3 * HZ, 7 * HZ, 7 * HZ])
    s = syncrun.sample(a, b, 100.0, 110.0, 6.0, 1.0, GROUP, HZ)
    assert abs(s["host_pct"] - 13 / 40 * 100) < 1e-6
    assert abs(s["group_pct"] - (14 - 6) / 20 * 100) < 1e-6


class Fake:
    def __init__(self):
        self.t, self.busy, self.scope, self.own = 0.0, 0, 0.0, 0.0

    def stat(self):
        return stat(self.busy, [self.busy // 4] * 4)

    def advance(self, dt, busy_s, scope_s):
        self.t += dt
        self.busy += int(busy_s * HZ)
        self.scope += scope_s


def test_sampler_includes_final_partial_interval():
    f = Fake()
    sm = syncrun.Sampler(GROUP, lambda: f.scope, 1000.0, f.stat, lambda: 0.0, lambda: f.t)
    f.advance(5.0, 5.0, 5.0)
    sm._take()
    f.advance(2.0, 2.0, 2.0)  # the run ends 2 s into the next interval
    samples = sm.finish()
    assert [round(s["end_monotonic_s"] - s["start_monotonic_s"], 3) for s in samples] == [5.0, 2.0]
    assert syncrun.coverage_s(samples) == 7.0
    assert syncrun.hygiene(samples, 7.0, 10.0)["ok"]  # all busy time is the scope's own


def test_hygiene_needs_coverage_of_the_whole_run():
    f = Fake()
    sm = syncrun.Sampler(GROUP, lambda: f.scope, 1000.0, f.stat, lambda: 0.0, lambda: f.t)
    f.advance(5.0, 0.0, 0.0)
    sm._take()
    samples = sm.samples
    assert not syncrun.hygiene(samples, 8.0, 10.0)["covered"]  # 3 s without a sample
    assert syncrun.hygiene(samples, 5.0, 10.0)["ok"]


def test_busy_host_fails_hygiene_and_reports_peak():
    f = Fake()
    sm = syncrun.Sampler(GROUP, lambda: f.scope, 1000.0, f.stat, lambda: 0.0, lambda: f.t)
    f.advance(5.0, 6.0, 0.0)  # 6 CPU-s over 4 CPUs x 5 s: 30 % in the first sample, 15 % mean
    sm._take()
    f.advance(5.0, 0.0, 0.0)
    sm._take()
    h = syncrun.hygiene(sm.samples, 10.0, 10.0)
    assert not h["ok"] and h["peak_host_pct"] > h["mean_host_pct"] > 10.0


def test_share_of_a_saturated_host_is_at_most_100():
    """Issue #882: the counters hold more ticks than the clock interval (read skew, 10 ms steps)."""
    a, b = stat(0, [0] * 4), stat(81, [21, 20, 20, 20])  # 0.81 CPU-s in 4 CPUs x 0.2 s
    s = syncrun.sample(a, b, 0.0, 0.2, 0.0, 0.0, GROUP, 100)
    assert s["host_pct"] == 100.0 and s["group_pct"] == 100.0


def test_real_child_cpu_is_counted_in_one_source_only():
    """A real child burns CPU: it is the 'scope'; this process's own time excludes it. The host
    counter is built from both plus a known foreign load, so other load on the machine does not
    reach the result, and CPU time subtracted twice shows as missing foreign time. One interval
    over the whole run, so that the floor at 0 cannot hide it."""
    foreign = 2.0  # CPUs kept busy by others, more than the child's one
    child, child_s, marks = None, 0.0, []

    def scope():
        nonlocal child_s
        if child is not None and child.returncode is None:
            f = Path(f"/proc/{child.pid}/stat").read_text().rsplit(")", 1)[1].split()
            child_s = (int(f[11]) + int(f[12])) / HZ
        return child_s

    def host():
        marks.append(time.monotonic())
        busy = scope() + time.process_time() + foreign * marks[-1]
        return stat(round(busy * HZ), [0] * 4)

    sm = syncrun.Sampler([0], scope, stat=host)  # not started: finish() takes the one interval
    child = subprocess.Popen([sys.executable, "-c", "import time\nt=time.process_time()\n"
                              "while time.process_time()-t<1.2: pass"])  # fmt: skip
    os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOWAIT)
    scope()  # the child's final CPU time, readable until it is reaped
    child.wait()
    (x,) = sm.finish()
    assert child_s >= 1.1
    others = x["host_pct"] / 100 * 4 * (x["end_monotonic_s"] - x["start_monotonic_s"])
    assert abs(others - foreign * (marks[-1] - marks[0])) < 0.2


def report(done=True, sync=True):
    def p(i, sync_song):
        return {"pass": 0, "song": i, "sync_song": sync_song, "song_id": f"song-{i}",
                "completed": done,
                "tl_k5": {"exposure_h": 0.05, "events": 1 if i else 0,
                          "event_times_s": [3.5] * (1 if i else 0),
                          "per_source": {"backend_xruns": 0, "captured_output": 1 if i else 0}},
                "tl_k7": {"display": {"every_event_within_f_window": True, "markers": 10,
                                      "matched": 10, "max_abs_offset_ms": 12.0},
                          "scoring": {"accumulated_drift_ms": 1.0}}}  # fmt: skip

    return {"run_id": "pr", "commit": "abc", "songs": [p(0, True), p(1, False)]}


def rec(valid=True):
    return {"run_id": "c-1", "valid": valid, "valid_except_hygiene": True, "wall_s": 10.0,
            "hygiene": {"ok": valid}, "exit_code": 0, "violations": []}  # fmt: skip


def quiet_samples(pct):
    return [{"start_monotonic_s": 0.0, "end_monotonic_s": 10.0, "host_pct": pct, "group_pct": pct}]


def test_credit_k7_only_on_a_quiet_valid_chunk():
    ok = syncrun.credit("g", "k7", rec(), report(), quiet_samples(2.0), CFG)
    assert ok["eligible_k5"] and ok["eligible_k7"] and ok["events"] == 1
    assert ok["per_source"] == {"backend_xruns": 0, "captured_output": 1}
    assert ok["event_list"][0]["sync_song"] is False
    busy = syncrun.credit("g", "k7", rec(False), report(), quiet_samples(2.0), CFG)
    assert busy["eligible_k5"] and not busy["eligible_k7"] and not busy["hygiene_ok"]
    own = syncrun.credit("g", "k7", rec(), report(), quiet_samples(40.0), CFG)
    assert own["eligible_k5"] and not own["eligible_k7"]  # own samples disagree


def test_credit_k5_needs_every_pass_completed():
    c = syncrun.credit("g", "k5", rec(), report(done=False), quiet_samples(2.0), CFG)
    assert not c["eligible_k5"] and c["exposure_h"] == 0.0
    c = syncrun.credit("g", "k5", rec(), None, quiet_samples(2.0), CFG)
    assert not c["eligible_k5"] and not c["eligible_k7"]


def test_order_and_resume(tmp_path):
    ids = ["a", "b", "c"]
    chunks = []
    assert syncrun.next_song(ids, chunks, None) == ("a", "k7")
    chunks.append({"song_id": "a", "eligible_k5": True, "eligible_k7": True})
    chunks.append({"song_id": "b", "eligible_k5": True, "eligible_k7": False})  # busy: repeated
    assert syncrun.next_song(ids, chunks, None) == ("b", "k7")
    chunks.append({"song_id": "b", "eligible_k5": True, "eligible_k7": True})
    chunks.append({"song_id": "c", "eligible_k5": True, "eligible_k7": True})
    assert syncrun.next_song(ids, chunks, "k7") is None
    assert syncrun.next_song(ids, chunks, None) == ("a", "k5")  # fewest passes, list order
    chunks.append({"song_id": "a", "eligible_k5": True, "eligible_k7": False})
    assert syncrun.next_song(ids, chunks, None) == ("c", "k5")


def test_store_appends_and_totals(tmp_path):
    c1 = syncrun.credit("g", "k7", rec(), report(), quiet_samples(2.0), CFG)
    c2 = syncrun.credit("h", "k7", rec(False), report(), quiet_samples(2.0), CFG)
    syncrun.append_chunk(tmp_path, c1)
    syncrun.append_chunk(tmp_path, c2)
    got = syncrun.load_chunks(tmp_path)
    assert len(got) == 2
    t = syncrun.totals(got)
    assert t["k7_songs"] == ["g"] and t["busy_chunks"] == 1
    assert abs(t["exposure_h"] - 0.2) < 1e-9 and t["events"] == 2  # busy chunk counts for TL-K5
    doc = syncrun.report_doc(tmp_path, ["g", "h"])
    assert doc["k7_missing"] == ["h"]
    assert all("samples" not in c for c in doc["chunks"])


def test_song_paths(tmp_path):
    m = tmp_path / "m.jsonl"
    m.write_text(
        json.dumps({"kind": "header"}) + "\n" + json.dumps({"id": "x", "txt": "a/b.txt"}) + "\n"
    )
    assert syncrun.song_paths(m, tmp_path, ["x"]) == {"x": tmp_path / "a/b.txt"}
    try:
        syncrun.song_paths(m, tmp_path, ["x", "y"])
    except RuntimeError as e:
        assert "y" in str(e)
    else:
        raise AssertionError


def _k7(offsets, drift=1.0, matched=None, markers=None):
    n = len(offsets)
    return {"tl_k7": {"display": {"min_offset_ms": min(offsets), "max_offset_ms": max(offsets),
                                  "matched": n if matched is None else matched,
                                  "markers": n if markers is None else markers,
                                  "offsets_ms": offsets},
                      "scoring": {"accumulated_drift_ms": drift}}}  # fmt: skip


def test_k7_q_early_side_and_drift():
    assert syncrun.k7_q_pass(_k7([0.0, -125.0, 5.0], 10.0))["display_ok"]
    assert not syncrun.k7_q_pass(_k7([0.0, -125.1, 5.0]))["display_ok"]  # early: zero events
    assert not syncrun.k7_q_pass(_k7([0.0, 5.0], 10.1))["drift_ok"]
    q = syncrun.k7_q_pass(_k7([0.0, 5.0, 1.0], matched=2))
    assert not q["display_ok"] and not q["complete"]  # a missing marker is never a pass


def test_k7_q_isolated_late_event_is_tolerated():
    q = syncrun.k7_q_pass(_k7([45.0, 2.0, 90.0, 3.0, 45.1]))  # first, middle and last event
    assert q["late_events"] == 2 and q["late_non_isolated"] == 0 and q["display_ok"]
    assert q["late_index"] == [2, 4]
    at = syncrun.k7_q_pass(_k7([1.0, 45.0, 44.0]))
    assert at["late_events"] == 0  # +45.0 is within the window


def test_k7_q_consecutive_late_events_fail():
    q = syncrun.k7_q_pass(_k7([1.0, 46.0, 50.0, 2.0, 3.0]))
    assert q["late_events"] == 2 and q["late_non_isolated"] == 2 and not q["display_ok"]
    assert not syncrun.k7_q_pass(_k7([60.0, 61.0]))["display_ok"]  # at the song start
    assert not syncrun.k7_q_pass(_k7([1.0, 60.0, 61.0]))["display_ok"]  # at the song end
    assert syncrun.k7_q_pass(_k7([60.0, 1.0, 61.0]))["display_ok"]  # not neighbours


def test_upper_bound_matches_known_values():
    assert syncrun.upper_bound(0, 3) == pytest.approx(1 - 0.05 ** (1 / 3), abs=1e-9)
    assert syncrun.upper_bound(0, 598) == pytest.approx(1 - 0.05 ** (1 / 598), abs=1e-9)
    # defining equation: P(X <= k | n, bound) = 0.05 (hand-checked: 1 of 10 -> 0.39416)
    assert syncrun.upper_bound(1, 10) == pytest.approx(0.3941633, abs=1e-6)
    for k, n in ((1, 10), (3, 20), (6, 7000)):
        p = syncrun.upper_bound(k, n)
        cdf = sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))
        assert cdf == pytest.approx(0.05, abs=1e-9)
    assert syncrun.upper_bound(10, 10) == 1.0 and syncrun.upper_bound(0, 0) == 1.0
    big = syncrun.upper_bound(6, 7000)
    assert 0.0015 < big < 0.002 and big > syncrun.upper_bound(5, 7000)


def test_select_ids_keeps_gate_order_and_rejects_unknown():
    ids = ["aa11", "bb22", "cc33"]
    assert syncrun.select_ids(ids, None) == ids
    assert syncrun.select_ids(ids, "cc,aa11") == ["aa11", "cc33"]
    with pytest.raises(RuntimeError):
        syncrun.select_ids(ids, "aa,zz")


def test_stress_config_scales_f_core_and_leaves_the_base_untouched():
    from usn import rcsim

    base = rcsim.load_config()
    st = syncrun.stress_config(base)
    assert st["scope"]["f_core"] == pytest.approx(base["scope"]["f_core"] * 0.8)
    assert rcsim.quota_percent(st) < rcsim.quota_percent(base)
    assert base["scope"]["f_core"] == 0.5
