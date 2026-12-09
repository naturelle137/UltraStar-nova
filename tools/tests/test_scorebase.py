# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.scorebase: TL-K6 aggregation, exclusions, take pairs, sigma_take and rho_take."""

import json
import statistics

import pytest

from usn import scorebase as sb


def _row(take, n, total, **kw):
    return {
        "take_id": take,
        "replay": n,
        "total": total,
        "max_total": 10000,
        "rules": {"id": "usn.scoring-rules/0", "version": "0"},
        **kw,
    }


def _index(n_songs=5, seed0=1):
    takes = [
        {
            "take_id": f"s{s}.{f}",
            "song_id": f"s{s}" + "0" * 62,
            "family": f,
            "seed": seed0 + 10 * s + i,
            "wav_sha256": "ab" * 32,
            "duration_s": 1.0,
        }
        for s in range(n_songs)
        for i, f in enumerate(("perfect", "deviating", "poor"))
    ]
    return {"takes": takes}


def _rows(index, replays=10, spread=0):
    return [
        _row(t["take_id"], j + 1, 9000 - 100 * k + (j % 2) * spread)
        for k, t in enumerate(index["takes"])
        for j in range(replays)
    ]


def test_tl_k6_counts_and_verdicts():
    idx = _index()
    out = sb.tl_k6(_rows(idx, spread=150), idx)["repro"]
    assert out["recordings"] == 15 and out["songs"] == 5 and out["sufficient"]
    assert out["max_range_pct"] == pytest.approx(1.5)
    assert out["F"]["verdict"] == "pass" and out["Q"]["verdict"] == "fail"
    assert out["Q"]["refined"] == "not_evaluated"


def test_tl_k6_excludes_failed_replay_and_discontinuity():
    idx = _index()
    rows = _rows(idx)
    rows.append({"take_id": "s0.perfect", "replay": 11, "failed": "xruns reported: 1"})
    rows.append({"take_id": "s1.poor", "excluded": "discontinuity"})
    rows = [r for r in rows if not (r["take_id"] == "s1.poor" and "total" in r)]
    out = sb.tl_k6(rows, idx)
    assert out["failed_replay_count"] == 1
    assert out["excluded_recordings"] == {"s1.poor": "discontinuity"}
    assert out["repro"]["recordings"] == 14


def test_tl_k6_short_run_gives_no_verdict():
    idx = _index()
    out = sb.tl_k6(_rows(idx, replays=3), idx)["repro"]
    assert out["F"]["verdict"] == "insufficient" and not out["sufficient"]


def test_spearman_known_answers():
    assert sb.spearman([(1, 1), (2, 2), (3, 3), (4, 4)]) == pytest.approx(1.0)
    assert sb.spearman([(1, 4), (2, 3), (3, 2), (4, 1)]) == pytest.approx(-1.0)
    assert sb.spearman([(1, 1), (1, 2), (1, 3)]) is None  # constant side
    assert sb.spearman([(1, 1), (2, 2)]) is None  # fewer than 3 pairs
    # ties take average ranks: x ranks 1,2.5,2.5,4 against y ranks 1,2,3,4
    assert sb.spearman([(1, 1), (2, 2), (2, 3), (3, 4)]) == pytest.approx(0.9486833, abs=1e-6)


def test_take_pairs_and_anchor():
    i1, i2 = _index(seed0=1), _index(seed0=500)
    r1 = _rows(i1)
    # take 2 differs from the median of take 1 by +/- 0.5 % (alternating)
    r2 = [
        _row(t["take_id"], 1, 9000 - 100 * k + (50 if k % 2 else -50))
        for k, t in enumerate(i2["takes"])
    ]
    pairs = sb.take_pairs(r1, r2, i1, i2)
    assert len(pairs) == 15
    assert pairs[0]["take1"]["seed"] != pairs[0]["take2"]["seed"]
    assert {p["diff_pct"] for p in pairs} == {0.5, -0.5}
    a = sb.anchor(pairs)
    assert a["pairs"] == 15 and a["songs"] == 5
    assert a["sigma_take_pct"] == pytest.approx(statistics.stdev([p["diff_pct"] for p in pairs]))
    assert a["rho_take"] > 0.99
    assert a["bootstrap"] == {"resamples": 2000, "seed": sb.SEED, "unit": "song"}
    assert json.dumps(a)  # lyric-free, serialisable


def test_anchor_with_too_few_pairs_has_no_verdict():
    assert sb.anchor([])["verdict"] == "insufficient"


def test_kpi10_report_is_reference_and_ok():
    k = sb.kpi10()
    assert k["ok"] and k["songs"] >= 10 and k["rules"]["version"] == "0"
    assert k["implementation"].startswith("reference")
    one = next(iter(k["per_song"].values()))
    assert one["detune_monotone"] and one["shift_monotone"] and one["silence_ok"]


def test_kpi10_through_the_batch_contract():
    """The `impl` path runs a command with the `batch` contract; the reference CLI is one."""
    ref = sb.kpi10()
    via = sb.kpi10(["uv", "run", "--project", str(sb.REPO_ROOT / "tools"), "usn-score"])
    assert via["implementation"].startswith("product")
    assert via["per_song"] == ref["per_song"]


def test_injection_offset_finds_the_shift():
    # a take with f0 steps of 1 s; the product hears it 0.34 s after the song start
    f0 = ([220.0] * 100 + [330.0] * 100 + [0.0] * 50 + [262.0] * 100) * 2
    frames = []
    for i in range(0, len(f0) * 2):  # 50 Hz frames on the song clock
        t = i * 0.02
        j = round((t - 0.34) * 100)
        hz = f0[j] if 0 <= j < len(f0) else 0.0
        frames.append({"t_s": t, "voiced": hz > 0, "f0_hz": hz or None})
    got = sb.injection_offset_s(frames, f0)
    assert got["offset_s"] == pytest.approx(0.34, abs=0.011) and got["agree"] > 0.95


def test_build_marks_an_invalid_rcsim_run(tmp_path):
    import argparse

    idx = _index()
    (tmp_path / sb.TAKES).mkdir(parents=True)
    (tmp_path / sb.TAKES / "index.json").write_text(json.dumps(idx))
    for run, rows in (("dev", _rows(idx)), ("sim", _rows(idx))):
        (tmp_path / "runs" / run).mkdir(parents=True)
        text = "".join(json.dumps(r) + "\n" for r in rows)
        (tmp_path / "runs" / run / "replays.jsonl").write_text(text)
    (tmp_path / "runs" / "sim-rc").mkdir()
    rec = {"run_id": "sim-rc", "valid": False, "hygiene": {"ok": False, "host_nonscope_pct": 10.4}}
    (tmp_path / "runs" / "sim-rc" / "rcsim.json").write_text(json.dumps(rec))
    a = argparse.Namespace(
        take_run=None, take2_run=None, dev="dev", sim="sim", extra=[], rcsim=["sim=sim-rc"],
        diag=None, take2=None, score_impl=None,
    )  # fmt: skip
    out = sb.build(a, tmp_path)
    assert out["tl_k6"]["sim"]["run_valid"] is False and "run_valid" not in out["tl_k6"]["dev"]
    assert out["rcsim"][0]["hygiene"]["host_nonscope_pct"] == 10.4
    assert out["credit"] == "none claimed"


def _build_with_rcsim(tmp_path, rec):
    import argparse

    idx = _index()
    (tmp_path / sb.TAKES).mkdir(parents=True, exist_ok=True)
    (tmp_path / sb.TAKES / "index.json").write_text(json.dumps(idx))
    for run in ("dev", "sim"):
        (tmp_path / "runs" / run).mkdir(parents=True, exist_ok=True)
        text = "".join(json.dumps(r) + "\n" for r in _rows(idx))
        (tmp_path / "runs" / run / "replays.jsonl").write_text(text)
    (tmp_path / "runs" / "sim-rc").mkdir(exist_ok=True)
    body = json.dumps({"run_id": "sim-rc", **rec})
    (tmp_path / "runs" / "sim-rc" / "rcsim.json").write_text(body)
    a = argparse.Namespace(
        take_run=None, take2_run=None, dev="dev", sim="sim", extra=[], rcsim=["sim=sim-rc"],
        diag=None, take2=None, score_impl=None,
    )  # fmt: skip
    return sb.build(a, tmp_path)


def test_busy_host_run_counts_fully_and_is_flagged(tmp_path):
    hyg = {"ok": False, "host_nonscope_pct": 10.4}
    rec = {"valid": False, "valid_except_hygiene": True, "busy": True, "hygiene": hyg}
    out = _build_with_rcsim(tmp_path, rec)
    assert "run_valid" not in out["tl_k6"]["sim"]
    assert out["tl_k6"]["sim"]["run_busy"] is True and "run_busy" not in out["tl_k6"]["dev"]
    assert out["rcsim"][0]["busy"] is True


def test_violation_run_stays_invalid(tmp_path):
    rec = {"valid": False, "valid_except_hygiene": False, "busy": False}
    out = _build_with_rcsim(tmp_path, rec)
    assert out["tl_k6"]["sim"]["run_valid"] is False and "run_busy" not in out["tl_k6"]["sim"]


def test_violation_with_hygiene_failure_is_invalid_not_busy(tmp_path):
    hyg = {"ok": False, "host_nonscope_pct": 12.0}
    rec = {"valid": False, "valid_except_hygiene": False, "busy": False, "hygiene": hyg}
    out = _build_with_rcsim(tmp_path, rec)
    assert out["tl_k6"]["sim"]["run_valid"] is False and "run_busy" not in out["tl_k6"]["sim"]


def test_old_record_without_busy_keys_keeps_old_behaviour(tmp_path):
    out = _build_with_rcsim(tmp_path, {"valid": False, "hygiene": {"ok": False}})
    assert out["tl_k6"]["sim"]["run_valid"] is False and "run_busy" not in out["tl_k6"]["sim"]
    out = _build_with_rcsim(tmp_path, {"valid": True, "hygiene": {"ok": True}})
    assert "run_valid" not in out["tl_k6"]["sim"] and "run_busy" not in out["tl_k6"]["sim"]


NOTES = [{"start_s": 1.0 + 0.7 * k} for k in range(250)]  # 175 s of notes


def _onsets(late):
    """Product onset frames: every note, `late(start_s)` seconds after its start."""
    return [{"t_s": n["start_s"] + late(n["start_s"]), "onset": True} for n in NOTES]


def test_placement_measures_offset_and_a_step_inside_the_song():
    flat = sb.placement(_onsets(lambda t: 0.048), NOTES)
    assert flat == {"offset_ms": pytest.approx(48.0), "step_ms": pytest.approx(0.0)}
    stepped = sb.placement(_onsets(lambda t: 0.048 if t < 150 else 0.068), NOTES)
    assert stepped["step_ms"] == pytest.approx(20.0) and stepped["step_ms"] > sb.STEP_MS
    assert sb.placement([], NOTES) == {"offset_ms": None, "step_ms": None}


def _placed(take, n, total, offset, step=1.0):
    return _row(take, n, total, placement={"offset_ms": offset, "step_ms": step})


def test_misplaced_replays_are_excluded_from_the_scores_and_listed():
    idx = _index()
    rows = [r | {"placement": {"offset_ms": 48.0, "step_ms": 1.0}} for r in _rows(idx)]
    rows += [
        _placed("s0.perfect", 11, 5000, 76.0),
        _placed("s0.perfect", 12, 5000, 48.0, step=20.0),
        _placed("s0.perfect", 13, 5000, None, step=None),
    ]
    out = sb.tl_k6(rows, idx)
    assert out["repro"]["max_range_pct"] == 0  # none of the three 50 % scores counts
    assert [(m["take_id"], m["replay"]) for m in out["misplaced_replays"]] == [
        ("s0.perfect", n) for n in (11, 12, 13)
    ]
    assert out["failed_replay_count"] == 0
    # unaligned rows carry no placement and are not judged
    assert sb.tl_k6(_rows(idx), idx)["misplaced_replays"] == []


def _fake_product(monkeypatch, seen):
    from usn import audio
    from usn import productrun as pr

    class Sink:
        def __init__(self, role):
            self.name = f"sink-{role}"

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

    class Product:
        def __init__(self, run_dir, display, out_sink, flags, size):
            run_dir.mkdir(parents=True)
            (run_dir / "pitch.json").write_text(json.dumps({"frames": _onsets(lambda t: 0.003)}))
            seen.update(out=out_sink, flags=flags)

        __enter__, __exit__ = Sink.__enter__, Sink.__exit__

        def do(self, **cmd):
            pass

        def state(self):
            score = {"points": 9000, "rules": "r", "rule": "0", "pitch_percent": 90}
            return {"screen": "play", "audio_backend": "cpal", "mic": "m", "score": score}

        def wait(self, done, timeout):
            pass

    def no_injection(*a):
        raise AssertionError("an aligned replay starts no second stream")

    monkeypatch.setattr(pr, "NullSink", Sink)
    monkeypatch.setattr(pr, "Product", Product)
    monkeypatch.setattr(audio, "inject", no_injection)


def test_aligned_replay_records_the_products_own_output(tmp_path, monkeypatch):
    seen = {}
    _fake_product(monkeypatch, seen)
    wav = tmp_path / "take.wav"
    wav.with_suffix(".synth.json").write_text(json.dumps({"notes": NOTES, "f0_100hz": []}))
    got = sb.replay_once(
        tmp_path / "r", "headless", tmp_path / "s.txt", wav, 1.0, aligned=True, latency_ms=48.0
    )
    assert f"--usn-mic=device:{seen['out']}" in seen["flags"]
    assert "--usn-mic-latency-ms=48.0" in seen["flags"]
    assert got["placement"] == {"offset_ms": 3.0, "step_ms": 0.0, "latency_ms": 48.0}


def test_pitch_log_replay_records_what_attribute_reads(tmp_path, monkeypatch):
    from usn import audio

    _fake_product(monkeypatch, {})
    monkeypatch.setattr(audio, "inject", lambda *a: None)
    monkeypatch.setattr(sb, "injection_offset_s", lambda *a, **k: {"offset_s": 0.1, "agree": 1.0})
    wav = tmp_path / "take.wav"
    wav.with_suffix(".synth.json").write_text(json.dumps({"notes": NOTES, "f0_100hz": [220.0]}))
    got = sb.replay_once(tmp_path / "r", "headless", tmp_path / "s.txt", wav, 1.0, pitch_log=True)
    assert got["pitch_log"] == "r/pitch.json"
    assert got["injection"]["halves_s"] == [0.1, 0.1]
    assert "placement" not in got


def test_replay_repeats_until_enough_replays_are_placed(tmp_path, monkeypatch):
    import argparse

    from usn import corpus

    take_run = tmp_path / "takes"
    take_run.mkdir()
    idx = _index(n_songs=1)
    idx["takes"] = idx["takes"][:1]
    (take_run / "index.json").write_text(json.dumps(idx))
    monkeypatch.setattr(corpus, "load_manifest", lambda p: ([], None))
    monkeypatch.setattr(sb, "song_txt", lambda *a: tmp_path / "s.txt")
    offsets = iter([48.0, 48.5, 76.0, 47.5, 48.0])
    monkeypatch.setattr(
        sb,
        "replay_once",
        lambda *a: {"total": 1, "placement": {"offset_ms": next(offsets), "step_ms": 0.0}},
    )
    a = argparse.Namespace(
        take_run="takes", run_id="x", only=None, replays=4, lc="LC-1", host="RC-DEV",
        display="gamescope", pitch_log=False, aligned=True, latency_ms=48.0,
    )  # fmt: skip
    got = sb.replay(a, tmp_path, tmp_path)
    assert got["clean_replays"] == 4 and got["misplaced_replays"] == 1 and got["ok"]


def test_lc1_replay_refuses_a_display_that_renders_nothing(tmp_path):
    import argparse

    a = argparse.Namespace(lc="LC-1", display="headless")
    with pytest.raises(sb.RunError, match="1080p60|1920x1080"):
        sb.replay(a, tmp_path, tmp_path)


def test_lc1_display_renders_1080p60(monkeypatch):
    from usn import productrun as pr

    monkeypatch.setattr(pr, "godot", lambda: "godot")
    monkeypatch.setattr(pr.shutil, "which", lambda _: "/usr/bin/gamescope")
    monkeypatch.delenv("MESA_VK_DEVICE_SELECT", raising=False)
    cmd = pr.command("gamescope", [], sb.LC1_SIZE)
    wrap, engine = cmd[: cmd.index("--")], cmd[cmd.index("--") :]
    assert wrap[-2:] == ["-r", "60"] and wrap[wrap.index("-H") + 1] == "1080"
    assert "--headless" not in engine and "1920x1080" in engine


def test_rendered_replay_records_the_frame_rate(tmp_path, monkeypatch):
    from usn import productrun as pr

    _fake_product(monkeypatch, {})
    clock = iter([0.0, 10.0])
    monkeypatch.setattr(sb.time, "monotonic", lambda: next(clock))
    states = iter([(True, 0), (True, 600), (False, 600)])
    base = pr.Product.state

    def state(self):
        playing, frames = next(states, (False, 600))
        return base(self) | {"playing": playing, "frames": frames}

    def wait(self, done, timeout):
        while not done(self.state()):
            pass

    monkeypatch.setattr(pr.Product, "state", state)
    monkeypatch.setattr(pr.Product, "wait", wait)
    wav = tmp_path / "t.wav"
    wav.with_suffix(".synth.json").write_text(json.dumps({"notes": NOTES, "f0_100hz": []}))
    got = sb.replay_once(tmp_path / "r", "gamescope", tmp_path / "s.txt", wav, 1.0, aligned=True)
    assert got["fps"] == 60.0


def _attr_fixture(tmp_path, replays):
    """Replays of a synthetic take: (offset_s, semitones added to the f0 of the logged frames)."""
    from usn import scoring, scoring_suite

    model = scoring_suite.make_model(scoring_suite.CLASSIC_ROWS)
    notes = [n for ln in model["voices"][0]["lines"] for n in ln["notes"] if n["kind"] == "normal"]
    end = max(n["start_s"] + n["duration_s"] for n in notes)
    f0 = [0.0] * round((end + 0.5) * 100)
    for n in notes:
        for i in range(round(n["start_s"] * 100), round((n["start_s"] + n["duration_s"]) * 100)):
            f0[i] = 440 * 2 ** ((n["pitch"] - 69) / 12)
    rows = []
    for k, (o, bend) in enumerate(replays, 1):
        frames = [
            {"t_s": i / 100 + o, "voiced": x > 0, "f0_hz": x * 2 ** (bend / 12) or None,
             "confidence": 1.0}
            for i, x in enumerate(f0)
        ]  # fmt: skip
        (tmp_path / f"r{k}.json").write_text(json.dumps({"frames": frames}))
        total = scoring.score(model, sb._track(frames))["total"]
        rows.append(
            {"replay": k, "total": total, "pitch_log": f"r{k}.json",
             "injection": {"offset_s": o, "halves_s": [o, o]}}
        )  # fmt: skip
    return model, f0, rows


def test_attribution_names_a_replay_offset(tmp_path):
    model, f0, rows = _attr_fixture(tmp_path, [(0.0, 0), (0.0, 0), (0.3, 0), (0.0, 0)])
    got = sb.attribute_take(model, f0, rows, tmp_path)
    assert got["tail_take"] and got["source"] == "offset"
    assert got["timing_path_max_diff"] == 0
    assert got["offset_spread_s"] == pytest.approx(0.3)
    assert got["range_pct"]["off0"] == 0 and got["range_pct"]["truth_o"] > 10
    assert got["note_evidence"]["verdict"] == "offset"
    assert got["note_evidence"]["notes"]


def test_per_note_difference_vanishes_when_the_offset_is_held(tmp_path):
    model, f0, rows = _attr_fixture(tmp_path, [(0.0, 0), (0.12, 0)])
    notes = [n for ln in model["voices"][0]["lines"] for n in ln["notes"] if n["kind"] == "normal"]
    for r, late in zip(rows, (0.0, 0.12), strict=True):
        log = json.loads((tmp_path / r["pitch_log"]).read_text())
        for f in log["frames"]:
            f["onset"] = any(abs(f["t_s"] - n["start_s"] - late) < 0.005 for n in notes)
        (tmp_path / r["pitch_log"]).write_text(json.dumps(log))
    got = sb.attribute_take(model, f0, rows, tmp_path, [{"start_s": n["start_s"]} for n in notes])
    assert got["range_pct"]["off_fine"] <= 2 < got["range_pct"]["product"]
    assert got["per_note"]["abs_ticks"] > got["per_note"]["abs_ticks_held"] == 0


def test_attribution_names_live_pitch(tmp_path):
    # equal offsets, one replay whose logged frames are 3 semitones off: the truth track cannot
    # tell the replays apart, the logged frames can
    model, f0, rows = _attr_fixture(tmp_path, [(0.0, 0), (0.0, 0), (0.0, 3), (0.0, 0)])
    got = sb.attribute_take(model, f0, rows, tmp_path)
    assert got["tail_take"] and got["source"] == "pitch"
    assert got["range_pct"]["truth_o"] == 0 and got["range_pct"]["off0"] > 10
    assert got["note_evidence"]["verdict"] == "pitch"


def test_attribution_leaves_a_flat_take_without_source(tmp_path):
    model, f0, rows = _attr_fixture(tmp_path, [(0.0, 0), (0.0, 0)])
    got = sb.attribute_take(model, f0, rows, tmp_path)
    assert not got["tail_take"] and got["source"] is None
    assert got["note_evidence"]["verdict"] == "no differing notes"


def test_injection_offset_windows_show_drift_inside_a_take():
    # first half heard 0.10 s late, second half 0.20 s late (clock drift inside one replay)
    f0 = ([220.0] * 70 + [330.0] * 70 + [262.0] * 60 + [440.0] * 80) * 3
    n = len(f0)
    frames = []
    for i in range(n + 40):
        t = i / 100
        late = 0.10 if t < n / 200 else 0.20
        j = round((t - late) * 100)
        frames.append({"t_s": t, "voiced": 0 <= j < n, "f0_hz": f0[j] if 0 <= j < n else None})
    a = sb.injection_offset_s(frames, f0, window_s=(0.5, n / 200 - 0.5))
    b = sb.injection_offset_s(frames, f0, window_s=(n / 200 + 0.5, 1e9))
    assert a["offset_s"] == pytest.approx(0.10, abs=0.011)
    assert b["offset_s"] == pytest.approx(0.20, abs=0.011)


def test_onset_offset_resolves_below_the_frame_grid():
    notes = [{"start_s": 1.0 + 0.4137 * k} for k in range(200)]
    for late in (0.013, 0.027):
        grid = [0.0042 + i * 0.01 for i in range(9000)]  # frame phase of one replay
        onsets = {next(t for t in grid if t >= n["start_s"] + late) for n in notes}
        frames = [{"t_s": t, "onset": t in onsets} for t in grid]
        got = sb.onset_offset_s(frames, notes)
        assert got == pytest.approx(late + 0.005, abs=0.001)  # constant half-hop bias


def test_split_names_the_side_that_moves():
    moved = [0.0, 30.0, 10.0]
    assert sb.split_source([d + 5 for d in moved], moved)["source"] == "replay injection"
    assert sb.split_source(moved, [1.0, 2.0, 1.0])["source"] == "timing alignment"
    assert sb.split_source(moved, [20.0, 0.0, 0.0])["source"] == "both"
