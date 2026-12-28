# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-lc2run and its report: plan, queue timeline, SP-K8 per preparation, credit and the
LC-1 comparison on recorded-shape fixtures (WP-M5-07). The measured run (host lock, scope, product,
corpus) is not run here; the one step that needs no host, the private library, is built for real."""

import json
import os

import pytest

from usn import lc2report, lc2run, productrun, syncrun

IDS = [f"{i:02d}" + "a" * 62 for i in range(6)]


def test_background_songs_are_the_next_gate_songs_wrapping_and_never_the_song_itself():
    assert lc2run.background_ids(IDS, 0) == [IDS[1], IDS[2], IDS[3]]
    assert lc2run.background_ids(IDS, 4) == [IDS[5], IDS[0], IDS[1]]
    assert IDS[2] not in lc2run.background_ids(IDS, 2)
    assert lc2run.background_ids(IDS, 3, 0) == []  # control chunk without a queue (#749)
    assert len(lc2run.background_ids(IDS[:3], 0)) == 2  # fewer songs than the count
    assert lc2run.BG_COUNT >= lc2run.BG_MIN >= 2  # the plan: a queue of at least two songs


def chunk(song_id, eligible):
    return {"song_id": song_id, "eligible": eligible}


def test_order_is_the_gate_list_with_repeats_of_chunks_that_did_not_count():
    assert lc2run.next_song(IDS, []) == IDS[0]
    assert lc2run.next_song(IDS, [chunk(IDS[0], True)]) == IDS[1]
    assert lc2run.next_song(IDS, [chunk(IDS[0], False)]) == IDS[0]  # repeated
    three = [chunk(IDS[0], False)] * lc2run.ATTEMPTS
    assert lc2run.next_song(IDS, three) == IDS[1]  # attempts used up: the run goes on
    done = [chunk(i, True) for i in IDS]
    assert lc2run.next_song(IDS, done) is None


def s(t, running=None, stage=None, progress=None, waiting=0, prepared=()):
    return {
        "t": t,
        "running": running,
        "stage": stage,
        "progress": progress,
        "waiting": waiting,
        "prepared": list(prepared),
    }


def timeline():
    """bg-1 runs 100..160 s (separate, then lyrics), bg-2 from 160 on; play 105..245."""
    out = []
    for t in range(100, 250):
        if t < 130:
            out.append(s(t, "bg-1", "separate", (t - 100) / 30, 2))
        elif t < 160:
            out.append(s(t, "bg-1", "lyrics", (t - 130) / 30, 2))
        else:
            out.append(s(t, "bg-2", "separate", 0.1, 1, prepared=["bg-1"]))
    return out


def test_queue_summary_covers_the_play_window_and_dates_stages_and_finish():
    q = lc2run.queue_summary(timeline(), 105.0, 245.0)
    assert q["covered"] == 1.0 and q["max_waiting"] == 2
    j1, j2 = q["jobs"]["bg-1"], q["jobs"]["bg-2"]
    assert (j1["first_s"], j1["finished_s"]) == (-5.0, 55.0)  # first sample before the play start
    assert j1["stages"] == {"separate": -5.0, "lyrics": 25.0}
    assert j2["finished_s"] is None and j2["stage"] == "separate"


def test_a_queue_that_idles_is_not_covered():
    smp = [s(t, "bg-1", "separate", 0.1) for t in range(0, 50)] + [s(t) for t in range(50, 100)]
    assert lc2run.queue_summary(smp, 0.0, 99.0)["covered"] == pytest.approx(50 / 99, abs=0.01)


def test_rtf_is_measured_for_a_finished_job_with_its_share_inside_the_play_window():
    q = lc2run.queue_summary(timeline(), 105.0, 245.0)
    prep = {p["label"]: p for p in lc2run.preparations(q, {"bg-1": 120.0, "bg-2": 200.0}, 140.0)}
    assert prep["bg-1"]["finished"] and prep["bg-1"]["wall_s"] == 60.0
    assert prep["bg-1"]["rtf"] == pytest.approx(0.5, abs=1e-3)
    assert prep["bg-1"]["overlap"] == pytest.approx(
        55 / 60, abs=1e-3
    )  # its first 5 s ran before the song
    assert prep["bg-2"]["in_flight"] and "rtf" not in prep["bg-2"]  # no RTF from an extrapolation


def test_a_job_that_outlasts_the_song_has_a_small_overlap_and_the_report_can_tell():
    q = lc2run.queue_summary(timeline(), 105.0, 245.0)
    short = {p["label"]: p for p in lc2run.preparations(q, {"bg-1": 120.0}, 30.0)}
    assert short["bg-1"]["overlap"] == pytest.approx(30 / 60, abs=1e-3)  # song ends at 30 s of 55


def test_events_get_time_after_play_start_and_the_job_running_then():
    ev = lc2run.catalogue_events([130.5, 230.0], 105.0, timeline())
    assert ev[0] == {
        "t_s": 25.5,
        "job": "bg-1",
        "stage": "lyrics",
        "progress": pytest.approx(0.0, abs=0.02),
    }
    assert ev[1]["job"] == "bg-2" and ev[1]["t_s"] == 125.0


def test_compaction_counts_are_read_from_vmstat_and_a_kernel_without_them_gives_none():
    text = "nr_free_pages 5\ncompact_stall 7\ncompact_fail 1\npgmigrate_success 4096\n"
    assert lc2run.compaction_counts(text) == {"compact_stall": 7, "pgmigrate_success": 4096}
    assert lc2run.compaction_counts("nr_free_pages 5\n") == {}


def test_queue_labels_name_only_background_entries():
    assert lc2run.queue_label("bg-2.mp3") == "bg-2"
    assert lc2run.queue_label("sub/bg-10.flac") == "bg-10"
    assert lc2run.queue_label("gate") is None and lc2run.queue_label(None) is None


def test_reference_audio_replaces_every_audio_tag_and_drops_separate_tracks_bytewise():
    head = b"#TITLE:T\xe4st\r\n#MP3:a.mp3\r\n#AUDIO:b.ogg\n#VOCALS:v.mp3\n#INSTRUMENTAL:i.mp3\n"
    txt = head + b"#BPM:120\n: 0 4 5 la\nE\n"
    out = lc2run.with_reference_audio(txt, "lc2-ref.wav")
    assert b"#MP3:lc2-ref.wav\r\n" in out and b"#AUDIO:lc2-ref.wav\n" in out
    assert b"VOCALS" not in out and b"INSTRUMENTAL" not in out and b"T\xe4st" in out
    assert out.endswith(b": 0 4 5 la\nE\n")


def test_the_private_library_holds_the_gate_song_and_the_background_files(tmp_path):
    src = tmp_path / "corpus" / "x"
    src.mkdir(parents=True)
    (src / "s.txt").write_bytes(b"#MP3:s.mp3\n#BPM:120\n: 0 4 5 la\nE\n")
    (src / "s.mp3").write_bytes(b"audio")
    bg = tmp_path / "other.FLAC"
    bg.write_bytes(b"x")
    marked = tmp_path / "marked.wav"
    marked.write_bytes(b"ref")
    lib = tmp_path / "lib"
    labels = lc2run.build_library(lib, src / "s.txt", [bg, bg], marked)
    assert labels == ["bg-1", "bg-2"]
    assert (lib / "bg-1.flac").exists() and (lib / "bg-2.flac").exists()
    assert (lib / "gate" / "lc2-ref.wav").read_bytes() == b"ref"
    assert b"#MP3:lc2-ref.wav" in (lib / "gate" / "s.txt").read_bytes()
    assert (src / "s.txt").read_bytes().startswith(b"#MP3:s.mp3")  # the corpus copy is untouched


def test_the_state_sample_names_the_running_job_and_the_prepared_entries():
    st = {"preparation": {"path": "bg-2.mp3", "stage": "lyrics", "progress": 0.4, "waiting": 1},
          "rows": [{"path": "gate", "prepared": False}, {"path": "bg-1.mp3", "prepared": True},
                   {"path": "bg-2.mp3", "prepared": False}]}  # fmt: skip
    got = lc2run.queue_sample(st, 5.0)
    assert (got["running"], got["stage"], got["waiting"], got["prepared"]) == (
        "bg-2",
        "lyrics",
        1,
        ["bg-1"],
    )
    assert lc2run.queue_sample({"preparation": None, "rows": []}, 1.0)["running"] is None


# ---- credit and report on a recorded-shape chunk ----

CFG = {"hygiene": {"max_pct": 10.0, "group_cpus": [2, 3]}}
QUIET = [{"start_monotonic_s": 0.0, "end_monotonic_s": 100.0, "host_pct": 1.0, "group_pct": 1.0}]


def pass_record(late=(), events=0):
    offs = [10.0] * 40
    for i in late:
        offs[i] = 80.0
    sources = {"backend_xruns": events, "captured_output": 0, "capture_timestamps": 0}
    display = {
        "markers": 40, "matched": 40, "min_offset_ms": 10.0, "max_offset_ms": max(offs),
        "offsets_ms": offs, "max_abs_offset_ms": max(offs), "every_event_within_f_window": True,
    }  # fmt: skip
    return {
        "song_id": "song-x",
        "completed": True,
        "sync_song": False,
        "tl_k5": {
            "exposure_h": 0.07,
            "events": events,
            "per_source": sources,
            "event_times_s": [110.0] * events,
        },  # fmt: skip
        "tl_k7": {"display": display, "scoring": {"accumulated_drift_ms": 2.0}},
    }


def inner_result(covered=1.0, bg=3, late=(), events=0):
    q = lc2run.queue_summary(timeline(), 105.0, 245.0)
    q["covered"] = covered
    sampler = {
        "memory_max_sampled": {"current": 2 * 2**30, "anon": 1, "file": 1, "shmem": 0},
        "memory_max_with_worker": 3 * 2**30,
        "cpu_s": {"game": 70.0, "worker": 90.0},
        "rss_peak_kib": {"game": 900000, "worker": 2500000},
        "worker_nice": [19],
    }
    return {
        "pass": pass_record(late, events),
        "play_s": 140.0,
        "gate_audio_s": 150.0,
        "queue": q,
        "bg_count": bg,
        "preparations": lc2run.preparations(q, {"bg-1": 120.0, "bg-2": 200.0}, 140.0),
        "tl_k5_events": lc2run.catalogue_events([110.0] * events, 105.0, timeline()),
        "scope_sampler": sampler,
        "worker_nice_shipped": 19,
    }


def rcsim_record(valid=True, tmp=None):
    mem = 3 * 2**30
    rec = {
        "run_id": "r-0000", "profile": "rc-sim/0.2-uncalibrated", "lc": "LC-2/MD2",
        "valid": valid, "valid_except_hygiene": True, "hygiene": {"ok": valid},
        "wall_s": 100.0, "exit_code": 0, "violations": [], "run_dir": str(tmp or "/x"),
        "scope": {"memory_peak": mem, "oom_kill": 0, "cpu_usage_s": 200.0,
                  "ballast_cpu_s": 100.0, "product_wall_s": 100.0},
        "scope_live": {"memory_peak": mem, "oom_kill": 0},
        "scope_samples": 100, "quota_percent": 200,
    }  # fmt: skip
    if tmp is not None:
        (tmp / "rcsim.json").write_text(json.dumps(rec))
    return rec


def test_a_chunk_counts_for_lc2_only_with_a_valid_record_a_quiet_host_and_a_covering_queue():
    good = lc2run.credit(IDS[0], ["a", "b", "c"], rcsim_record(), inner_result(), QUIET, CFG)
    assert good["eligible"] and good["eligible_k7"] and good["eligible_k5_lc2"]
    assert good["lc"] == "LC-2/MD2" and good["profile"] == "rc-sim/0.2-uncalibrated"
    idle = lc2run.credit(IDS[0], ["a"], rcsim_record(), inner_result(covered=0.5), QUIET, CFG)
    assert not idle["eligible"] and not idle["eligible_k5_lc2"]  # the load was not there
    two = lc2run.credit(IDS[0], ["a", "b"], rcsim_record(), inner_result(bg=1), QUIET, CFG)
    assert not two["eligible"]  # fewer than the two songs of the condition
    busy = lc2run.credit(IDS[0], ["a"], rcsim_record(valid=False), inner_result(), QUIET, CFG)
    assert (
        not busy["eligible"] and busy["eligible_k5"]
    )  # TL-K5 of a busy chunk still counts (metrics 2.2 (a))
    failed = lc2run.credit(IDS[0], ["a"], rcsim_record(), None, QUIET, CFG)
    assert not failed["eligible"] and not failed["eligible_k5_lc2"]


def test_a_non_isolated_late_pair_is_a_tl_k7_miss_like_in_lc1():
    c = lc2run.credit(
        IDS[0], ["a", "b", "c"], rcsim_record(), inner_result(late=(5, 6)), QUIET, CFG
    )
    assert c["k7_q"]["late_non_isolated"] == 2 and not c["k7_q"]["display_ok"]
    iso = lc2run.credit(
        IDS[0], ["a", "b", "c"], rcsim_record(), inner_result(late=(5,)), QUIET, CFG
    )
    assert iso["k7_q"]["display_ok"] and iso["k7_q"]["late_events"] == 1


def lc1_doc(events=0):
    q = {
        "markers": 40,
        "matched": 40,
        "offset_ms": [-20.0, 25.0],
        "scoring_drift_ms": 1.0,
        "late_events": 0,
        "late_non_isolated": 0,
        "early_events": 0,
        "display_ok": True,
        "drift_ok": True,
        "chunk": "c",
    }
    rec = {
        "song_id": IDS[0],
        "eligible_k5": True,
        "exposure_h": 0.1,
        "events": events,
        "event_list": [{"pass_song": "g", "sync_song": False, "t_s": 1.0}] * events
        + [{"pass_song": "s", "sync_song": True, "t_s": 2.0}],
    }
    return {
        "tl_k7_q": {"songs": {IDS[0]: q}},
        "tl_k5_final": {"chunk_records": [rec, {**rec, "eligible_k5": False}]},
    }


def test_lc1_reference_takes_the_verdict_chunk_and_the_gate_pass_events_of_eligible_chunks():
    ref = lc2report.lc1_reference(lc1_doc(events=2))
    assert ref[IDS[0]]["k5"] == {
        "chunks": 1,
        "exposure_h": 0.1,
        "events": 2,
    }  # the sync song's event is not the gate song's
    assert ref[IDS[0]]["k7"]["offset_ms"] == [-20.0, 25.0]


def test_a_miss_that_lc1_does_not_show_is_a_disturbance_and_listed_with_song_time_and_cause(
    tmp_path,
):
    ref = lc2report.lc1_reference(lc1_doc())
    c = lc2run.credit(
        IDS[0],
        ["a", "b", "c"],
        rcsim_record(tmp=tmp_path),
        inner_result(late=(5, 6), events=1),
        QUIET,
        CFG,
    ) | {"run_id": "r-0000"}
    c["commit"] = "abc"
    doc = lc2report.report_doc([c], IDS[:1], ref)
    row = doc["per_song"][0]
    assert set(row["disturbance"]) == {"TL-K5 event", "TL-K7 display (Q window)"}
    assert row["diff"]["k5_events"] == 1 and row["diff"]["late_events"] == 2
    kinds = {f["kind"]: f for f in doc["failures"]}
    assert (
        kinds["TL-K5 event"]["song"] == IDS[0][:8]
        and kinds["TL-K5 event"]["job"] == "bg-1"
        and kinds["TL-K5 event"]["stage"] == "separate"
    )
    assert kinds["TL-K7 miss"]["late_non_isolated"] == 2
    assert doc["calibration"] == "uncalibrated" and doc["profile"] == ["rc-sim/0.2-uncalibrated"]
    assert "passes" not in json.dumps(doc) and "verdict" not in json.dumps(
        doc
    )  # figures and differences only


def test_the_same_figures_as_lc1_are_no_disturbance(tmp_path):
    ref = lc2report.lc1_reference(lc1_doc())
    rec = rcsim_record(tmp=tmp_path)
    c = lc2run.credit(IDS[0], ["a", "b", "c"], rec, inner_result(), QUIET, CFG) | {
        "run_id": "r-0000",
        "commit": "abc",
    }
    row = lc2report.report_doc([c], IDS[:1], ref)["per_song"][0]
    assert row["disturbance"] == [] and row["diff"]["k5_events"] == 0


def test_sp_k8_lists_finished_preparations_and_counts_those_still_in_flight():
    c = lc2run.credit(IDS[0], ["a", "b", "c"], rcsim_record(), inner_result(), QUIET, CFG)
    got = lc2report.sp_k8([c | {"run_id": "r"}] * 2)
    assert got["preparations_finished"] == 2 and got["preparations_in_flight"] == 2
    assert got["all"]["p50"] == pytest.approx(0.5, abs=1e-3) and got["all"]["p90_is_max"]  # KPI-G09
    assert got["during_play"]["n"] == 2  # overlap 0.92 of 0.9
    assert got["rows"][0]["bg"] == "a" and got["rows"][0]["overlap"] > 0.9


def test_the_report_of_a_run_with_no_counted_chunk_names_why():
    c = lc2run.credit(IDS[0], ["a"], rcsim_record(valid=False), inner_result(), QUIET, CFG) | {
        "run_id": "r"
    }
    doc = lc2report.report_doc([c], IDS[:1], {})
    assert doc["songs_measured"] == 0 and doc["per_song"][0]["status"] == "not measured"
    assert (
        doc["not_counted"][0]["reasons"] == ["RC-SIM record invalid (host busy)"]
        or "RC-SIM record invalid" in doc["not_counted"][0]["reasons"][0]
    )


def test_the_judging_helpers_of_the_lc1_run_are_the_ones_used():
    assert lc2run.syncrun is syncrun and lc2report.syncrun is syncrun


def test_an_incomplete_pass_without_late_counts_is_still_listed_as_a_tl_k7_miss():
    c = {"eligible_k5_lc2": False, "lc2": None, "eligible": True, "song_id": "ab" * 32,
         "run_id": "r-0", "k7_q": {"markers": 10, "matched": 9, "offset_ms": [-250.0, 380.0],
                                   "scoring_drift_ms": 2.0, "late_index": [], "display_ok": False,
                                   "drift_ok": True, "complete": False}}  # fmt: skip
    (miss,) = lc2report.failures([c])
    assert miss["kind"] == "TL-K7 miss" and miss["complete"] is False
    assert miss["late_events"] is None and miss["offset_ms"] == [-250.0, 380.0]


def test_the_arms_of_the_priority_experiment_are_named_and_the_default_is_the_shipped_one():
    assert lc2run.POLICIES[0] == "nice19" and "paused" in lc2run.POLICIES
    assert lc2run.WORKER_WEIGHT < 100  # lighter than the product cgroup (default weight 100)


def test_the_pauser_stops_only_worker_processes(tmp_path, monkeypatch):
    (tmp_path / "product").mkdir()
    (tmp_path / "product/cgroup.procs").write_text("11\n12\n")
    roles = {11: ("worker", []), 12: ("game", [])}
    monkeypatch.setattr(lc2run.ScopeSampler, "role", staticmethod(lambda pid: roles.get(pid)))
    p = lc2run.Pauser(tmp_path)
    assert p.workers() == [11]


def test_a_stand_in_worker_arm_needs_no_worker_coverage_of_the_play(tmp_path):
    shipped = lc2run.credit(
        IDS[0], ["a"], rcsim_record(), inner_result(covered=0.0), QUIET, CFG, {"worker": "shipped"}
    )
    assert not shipped["queue_ok"]
    for arm in ("late", "idle", "decode"):
        c = lc2run.credit(
            IDS[0], ["a", "b", "c"], rcsim_record(), inner_result(covered=0.0), QUIET, CFG,
            {"worker": arm},
        )  # fmt: skip
        assert c["queue_ok"] and c["worker"] == arm
    two = lc2run.credit(
        IDS[0],
        ["a"],
        rcsim_record(),
        inner_result(bg=1, covered=0.0),
        QUIET,
        CFG,
        {"worker": "idle"},
    )
    assert not two["queue_ok"]  # the queue still needs its two songs


def test_the_worker_stand_ins_do_what_the_arms_say(tmp_path):
    import subprocess

    assert lc2run.WORKER_ARMS[0] == "shipped" and set(lc2run.WORKER_STUBS) == {
        "late",
        "idle",
        "decode",
        "threads1",
    }
    assert {"late", "idle", "decode"} == lc2run.NO_WORK_ARMS
    launcher = tmp_path / "launcher"
    launcher.write_text('#!/bin/sh\necho started "$@" > "$0.out"\n')
    launcher.chmod(0o755)
    release = tmp_path / "release"
    stub = tmp_path / "late.sh"
    stub.write_text(lc2run.WORKER_STUBS["late"].format(release=release, launcher=launcher))
    p = subprocess.Popen(["sh", str(stub), "--job", "x"])
    try:
        with pytest.raises(subprocess.TimeoutExpired):
            p.wait(timeout=1)  # waits for the song to end
        assert not (tmp_path / "launcher.out").exists()
        release.touch()
        assert p.wait(timeout=10) == 0
    finally:
        p.kill()
    assert (
        tmp_path / "launcher.out"
    ).read_text() == "started --job x\n"  # the real worker, args kept
    dec = tmp_path / "decode.sh"
    dec.write_text(lc2run.WORKER_STUBS["decode"])
    assert subprocess.run(["sh", str(dec)], check=False).returncode != 0
    idle = tmp_path / "idle.sh"
    idle.write_text(lc2run.WORKER_STUBS["idle"].replace("86400", "30"))
    q = subprocess.Popen(["sh", str(idle)])
    try:
        with pytest.raises(subprocess.TimeoutExpired):
            q.wait(timeout=1)  # present, does nothing
    finally:
        q.kill()


def test_the_threads1_arm_runs_the_real_worker_with_one_thread(tmp_path):
    import subprocess

    launcher = tmp_path / "launcher"
    launcher.write_text('#!/bin/sh\necho "$@" > "$0.out"\n')
    launcher.chmod(0o755)
    stub = tmp_path / "t1.sh"
    stub.write_text(lc2run.WORKER_STUBS["threads1"].format(release="x", launcher=launcher))
    assert subprocess.run(["sh", str(stub), "--job", "x", "--threads", "4"]).returncode == 0
    assert (tmp_path / "launcher.out").read_text() == "--job x --threads 4 --threads 1\n"
    c = lc2run.credit(
        IDS[0], ["a"], rcsim_record(), inner_result(covered=0.0), QUIET, CFG, {"worker": "threads1"}
    )
    assert not c["queue_ok"]  # a real worker: it has to cover the play


def test_the_capped_arm_is_the_shipped_worker_and_real_is_its_uncapped_pair():
    # #749: `capped` keeps the product's one-CPU limit during play;
    # `real` and `threads1` run without it
    assert "capped" in lc2run.WORKER_ARMS and "capped" not in lc2run.WORKER_STUBS
    assert {"real", "threads1"} == lc2run.UNCAPPED_ARMS
    assert "capped" not in lc2run.NO_WORK_ARMS


def test_the_shipped_defaults_drop_every_bypass_switch(monkeypatch):
    for name in productrun.BYPASS_ENV:
        monkeypatch.setenv(name, "off")
    productrun.shipped_defaults()
    assert not set(productrun.BYPASS_ENV) & set(os.environ)
    assert {"USN_SEPARATE_BACKGROUND", "USN_SEPARATE_READY"} <= set(productrun.BYPASS_ENV)


def test_a_separation_is_a_worker_process_with_separate_only(tmp_path):
    for pid, argv in (
        (1, ["python", "-m", "usn_prep", "--separate-only", "--wav", "x"]),
        (2, ["python", "-m", "usn_prep", "--wav", "x"]),  # a preparation
        (3, ["other", "--separate-only"]),
    ):
        (tmp_path / str(pid)).mkdir()
        (tmp_path / str(pid) / "cmdline").write_bytes("\0".join(argv).encode() + b"\0")
    assert lc2run.separating([2, 3, 9, 1], tmp_path)
    assert not lc2run.separating([2, 3, 9], tmp_path)


def test_stem_entries_counts_stems_only_entries(tmp_path):
    for key, schema in (("aa", productrun.STEMS_SCHEMA), ("bb", "usn.prep/0")):
        (tmp_path / key).mkdir()
        (tmp_path / key / "prep.json").write_text(json.dumps({"schema": schema}))
    assert lc2run.stem_entries(tmp_path) == 1
    assert lc2run.stem_entries(tmp_path / "missing") == 0


def sep(t, on, stems=0):
    return {"t": t, "unix_s": 1000.0 + t, "separating": on, "stems": stems}


def test_separation_summary_states_what_ran_at_the_choice_and_during_play():
    got = lc2run.separation_summary(
        [sep(0, False), sep(1, True), sep(2, True, 1), sep(3, True), sep(4, False)], 2.5, 4.0
    )
    assert got == {
        "running_at_choose": True,
        "running_share_before": round(2 / 3, 4),
        "during_play_samples": 1,
        "play_samples": 2,
        "stems_at_choose": 1,
    }
    assert lc2run.separation_summary([sep(0, False)], 1.0, 2.0)["running_at_choose"] is False


def test_menu_frames_are_split_by_a_running_separation():
    log = {
        "songs": {
            "epoch_unix_s": 1000,
            "t_ms": [100, 1100, 2100, 9000],
            "interval_ms": [16.0, 40.0, 17.0, 99.0],
            "tick_ms": [1.0, 2.0, 1.0, 9.0],
            "gpu_ms": [3.0, 4.0, 3.0, 9.0],
            "cpu_ms": [1.0, 1.0, 1.0, 9.0],
        }
    }
    got = lc2run.menu_frames(log, [sep(0, True), sep(1, True), sep(2, False)])
    assert got["separating"]["interval_ms"]["n"] == 2 and got["separating"]["late"] == 1
    assert got["separating"]["interval_ms"]["max"] == 40.0
    assert got["idle"]["interval_ms"]["n"] == 1  # the frame far from any sample is left out
    assert lc2run.menu_frames({}, [sep(0, True)]) == {"separating": None, "idle": None}


def separation_result(running=True, play_path="file"):
    return inner_result(covered=0.0) | {
        "load": "separation",
        "play_path": play_path,
        "separation": {"running_at_choose": running},
    }


def test_a_separation_chunk_counts_when_it_ran_at_the_choice_and_the_song_had_no_stems():
    def got(res):
        return lc2run.credit(IDS[0], ["a", "b", "c"], rcsim_record(), res, QUIET, CFG)

    good = got(separation_result())
    assert good["eligible"] and good["eligible_k5_lc2"]  # no preparation covers anything here
    assert not got(separation_result(running=False))["eligible"]
    assert not got(separation_result(play_path="stems"))["eligible"]
    doc = lc2report.separation_doc(
        [good | {"song_id": IDS[0], "load": "separation", "commit": "c"}]
    )
    assert doc["chunks_counted"] == 1 and doc["per_chunk"][0]["play_path"] == "file"


def test_the_separation_library_has_no_stem_tags_and_lists_the_gate_song_last(tmp_path):
    src = tmp_path / "src"
    for name in ("g", "b"):
        (src / name).mkdir(parents=True)
        (src / name / "a.wav").write_bytes(b"audio")
        (src / name / "s.txt").write_bytes(
            b"#TITLE:T\r\n#ARTIST:Alpha\r\n#BPM:120\r\n#AUDIO:a.wav\r\n"
            b"#vocals:v.wav\r\n#INSTRUMENTAL:i.wav\r\n: 0 4 0 la\r\nE\r\n"
        )
    (tmp_path / "marked.wav").write_bytes(b"marked")
    lib = tmp_path / "lib"
    lib.mkdir()
    labels = lc2run.build_separation_library(
        lib, src / "g" / "s.txt", [src / "b" / "s.txt"], tmp_path / "marked.wav"
    )
    assert labels == ["bg-1"]
    bg = (lib / "bg-1" / "s.txt").read_bytes()
    assert b"ocals" not in bg.lower() and b"INSTRUMENTAL" not in bg and b"#ARTIST:Alpha" in bg
    assert sorted(f.name for f in (lib / "bg-1").iterdir()) == ["a.wav", "s.txt"]
    assert b"#ARTIST:zzzz" in (lib / lc2run.GATE_NAME / "s.txt").read_bytes()


def test_a_separation_run_takes_the_shipped_worker_only(capsys):
    for extra in (["--worker", "idle"], ["--policy", "batch"], ["--background", "1"]):
        with pytest.raises(SystemExit):
            lc2run.main(["run", "--run", "x", "--load", "separation", *extra])
