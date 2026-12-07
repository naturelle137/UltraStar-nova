# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-audio dropouts: known answers on synthetic captures (TL-K5, WP-M2-07)."""

import json

import numpy as np
import pytest

from usn import audio, dropouts, fixtures
from usn.productrun import write_wav

RATE = 48000
LEAD = 17_000  # capture started this many samples before the playback
TOL_S = 0.001  # stated recovery tolerance of an event time


@pytest.fixture(scope="module")
def sync_ref():
    """The DS-FIX sync song audio (periodic quiet bed and clicks: the hard case to align)."""
    buf, _ = fixtures.render_clicks(fixtures.sync_song())
    return np.round(np.asarray(buf) * 32767) / 32768


@pytest.fixture(scope="module")
def noise_ref():
    """Non-periodic material with an authored silence from 3 s to 3.5 s."""
    x = np.random.default_rng(7).uniform(-0.4, 0.4, 8 * RATE)
    x[3 * RATE : 7 * RATE // 2] = 0.0
    return np.round(x * 32767) / 32768


def captured(ref, gain=1.0):
    quantised = np.round(ref * gain * 32767) / 32767
    return np.concatenate((np.zeros(LEAD), quantised, np.zeros(RATE)))


@pytest.mark.parametrize("gain", [1.0, 0.5])
def test_clean_capture_yields_zero_events(sync_ref, noise_ref, gain):
    for ref in (sync_ref, noise_ref):
        res = dropouts.align(ref, captured(ref, gain), RATE)
        assert res["events"] == [] and not res["truncated"]
        assert res["segments"] == [(0, LEAD)] and res["gain"] == pytest.approx(gain, abs=0.01)


@pytest.mark.parametrize("material", ["sync_ref", "noise_ref"])
def test_inserted_gap_is_one_dropout_at_its_time(material, request):
    ref = request.getfixturevalue(material)
    at = 5 * RATE + 123
    cap = captured(np.concatenate((ref[:at], np.zeros(480), ref[at:])))
    res = dropouts.align(ref, cap, RATE)
    (e,) = res["events"]
    assert e["kind"] == "dropout" and e["ref_s"] == pytest.approx(at / RATE, abs=TOL_S)
    assert e["lag_change_ms"] == pytest.approx(10.0, abs=0.05) and not res["truncated"]
    assert dropouts.capture_position_s(res["segments"], 6.0, RATE) == pytest.approx(
        6.0 + (LEAD + 480) / RATE
    )


@pytest.fixture(scope="module")
def long_sync_ref():
    buf, _ = fixtures.render_clicks(fixtures.sync_song(markers=70))
    assert len(buf) >= 60 * RATE
    return np.round(np.asarray(buf) * 32767) / 32768


@pytest.fixture(scope="module")
def long_noise_ref():
    x = np.random.default_rng(11).uniform(-0.4, 0.4, 62 * RATE)
    return np.round(x * 32767) / 32768


def assert_one_early_event(ref, at_s, change, gain):
    """One 256-sample gap inserted (change = +256) or removed (-256) at at_s."""
    at = round(at_s * RATE)
    tail = (np.zeros(change), ref[at:]) if change > 0 else (ref[at - change :],)
    cap = captured(np.concatenate((ref[:at], *tail)), gain)
    res = dropouts.align(ref, cap, RATE)
    assert len(res["events"]) == 1, res["events"][:5]
    (e,) = res["events"]
    assert e["kind"] == ("dropout" if change > 0 else "discontinuity")
    assert e["ref_s"] == pytest.approx(at_s, abs=TOL_S)
    assert e["lag_change_ms"] == pytest.approx(change * 1000 / RATE, abs=0.05)
    assert res["gain"] == pytest.approx(gain, abs=0.01) and not res["truncated"]
    assert res["segments"][0][1] == LEAD and res["segments"][-1][1] == LEAD + change
    assert "captured_output" not in dropouts.analyse(ref, cap, RATE)["missing_sources"]


EARLY_S = [0.05, 0.2, 0.5, 1.0, 1.3, 1.5, 1.7]


@pytest.mark.parametrize("change", [256, -256])
@pytest.mark.parametrize("at_s", EARLY_S)
@pytest.mark.parametrize("material", ["sync_ref", "noise_ref", "long_sync_ref", "long_noise_ref"])
def test_event_near_the_playback_start_is_counted_once(material, at_s, change, request):
    assert_one_early_event(request.getfixturevalue(material), at_s, change, 1.0)


@pytest.mark.parametrize("change", [256, -256])
@pytest.mark.parametrize("at_s", [0.05, 1.5])
@pytest.mark.parametrize("material", ["sync_ref", "noise_ref"])
def test_early_event_with_half_gain(material, at_s, change, request):
    assert_one_early_event(request.getfixturevalue(material), at_s, change, 0.5)


@pytest.mark.parametrize("material", ["sync_ref", "noise_ref"])
def test_lost_samples_are_one_discontinuity(material, request):
    ref = request.getfixturevalue(material)
    at = 4 * RATE + 77
    res = dropouts.align(ref, captured(np.concatenate((ref[:at], ref[at + 300 :]))), RATE)
    (e,) = res["events"]
    assert e["kind"] == "discontinuity" and e["ref_s"] == pytest.approx(at / RATE, abs=TOL_S)
    assert e["lag_change_ms"] == pytest.approx(-6.25, abs=0.05)


def test_single_wrong_sample_and_overwritten_block(noise_ref):
    cap = captured(noise_ref)
    cap[LEAD + 2 * RATE] += 0.3
    cap[LEAD + 6 * RATE : LEAD + 6 * RATE + 96] = 0.0  # 2 ms, nothing shifts
    first, second = dropouts.align(noise_ref, cap, RATE)["events"]
    assert (first["kind"], second["kind"]) == ("discontinuity", "dropout")
    assert first["ref_s"] == pytest.approx(2.0, abs=TOL_S)
    assert second["ref_s"] == pytest.approx(6.0, abs=TOL_S)
    assert second["silence_ms"] == pytest.approx(2.0, abs=0.1) and second["lag_change_ms"] == 0


def test_two_gaps_half_a_second_apart_are_two_events(noise_ref):
    a, b = 5 * RATE, 11 * RATE // 2
    shifted = np.concatenate(
        (noise_ref[:a], np.zeros(200), noise_ref[a:b], np.zeros(200), noise_ref[b:])
    )
    events = dropouts.align(noise_ref, captured(shifted), RATE)["events"]
    assert [e["ref_s"] for e in events] == pytest.approx([5.0, 5.5], abs=TOL_S)


def test_clustered_gaps_on_periodic_material_never_invent_a_lag(sync_ref):
    """Several underruns within 0.1 s of the sine bed: no short window may settle on an alias."""
    cuts = [5 * RATE + k * 2400 for k in range(4)]
    parts = [sync_ref[a:b] for a, b in zip([0, *cuts], [*cuts, len(sync_ref)], strict=True)]
    shifted = parts[0]
    for part in parts[1:]:
        shifted = np.concatenate((shifted, np.zeros(256), part))
    res = dropouts.align(sync_ref, captured(shifted), RATE)
    assert res["events"] and res["events"][0]["ref_s"] == pytest.approx(5.0, abs=TOL_S)
    changes = [e.get("lag_change_ms", 0.0) * 48 for e in res["events"]]
    assert all(c % 256 == pytest.approx(0, abs=1) or c % 256 == pytest.approx(256, abs=1)
               for c in changes), changes  # fmt: skip
    assert res["segments"][-1][1] == LEAD + 4 * 256 and not res["truncated"]


def test_underrun_storm_never_settles_on_a_wrong_lag(sync_ref):
    """No full window is unchanged: the last click, with the reference cut 0.36 s after it, fits
    other clicks exactly and must not decide the lag."""
    last = 273_040  # a click onset at 5.688 s
    ref = sync_ref[: last + round(0.36 * RATE)]
    cuts = list(range(RATE // 2 + 3000, last - 3000, RATE // 5))
    parts = [ref[a:b] for a, b in zip([0, *cuts], [*cuts, len(ref)], strict=True)]
    storm = np.concatenate([x for part in parts for x in (part, np.zeros(256))])
    try:
        res = dropouts.align(ref, captured(storm), RATE)
    except dropouts.AlignError:
        return  # source (2) missing
    assert all(LEAD <= lag <= LEAD + 256 * len(parts) for _, lag in res["segments"])


def test_truncated_and_foreign_captures_are_missing_never_clean(noise_ref):
    short = dropouts.analyse(noise_ref, captured(noise_ref)[: 4 * RATE], RATE)
    assert short["missing_sources"]["captured_output"] == "capture ends before the reference does"
    other = dropouts.analyse(noise_ref, np.zeros(10 * RATE), RATE)
    assert "not found" in other["missing_sources"]["captured_output"]
    assert other["verdict"] == "insufficient_exposure" and other["gain"] is None


def event_log(*rows):
    head = {"t_ms": 0, "kind": "log_start", "schema": "usn.eventlog/0"}
    return "".join(json.dumps(r) + "\n" for r in (head, *rows))


def capture_log(times_ms, frames=480, lost=0):
    head = {"schema": dropouts.CAPTURE_LOG, "rate": RATE, "lost": lost}
    rows = [{"capture_ns": round(t * 1e6), "frames": frames} for t in times_ms]
    return "".join(json.dumps(r) + "\n" for r in (head, *rows))


def test_union_of_the_three_sources_inside_the_playback(noise_ref):
    t0 = 100.0  # clock time of capture sample 0
    start_ms = round((t0 + LEAD / RATE) * 1000)
    at = 5 * RATE
    cap = captured(np.concatenate((noise_ref[:at], np.zeros(480), noise_ref[at:])))
    log = event_log(
        {"t_ms": 90_000, "kind": "xrun", "source": "playback"},  # before t_play: not playback
        {"t_ms": start_ms, "kind": "t_play"},
        {"t_ms": start_ms + 2000, "kind": "xrun", "source": "capture"},
        {"t_ms": start_ms + 5030, "kind": "xrun", "source": "playback"},  # same as the gap
        {"t_ms": start_ms + 8100, "kind": "readiness", "state": "song.end"},
        {"t_ms": start_ms + 8200, "kind": "xrun", "source": "playback"},  # after the song
    )
    stamps = [start_ms + 10 * i for i in range(700) if i != 650]  # one buffer stamp missing
    res = dropouts.analyse(noise_ref, cap, RATE, t0, log, capture_log(stamps))
    assert res["per_source"] == {"backend_xruns": 2, "captured_output": 1, "capture_timestamps": 1}
    assert res["events"] == 3 and res["missing_sources"] == {}
    assert res["exposure_h"] == pytest.approx(8 / 3600)
    lost = dropouts.analyse(noise_ref, cap, RATE, t0, log, capture_log(stamps, lost=2))
    assert lost["missing_sources"] == {"capture_timestamps": "2 buffer stamps lost"}
    with pytest.raises(ValueError, match="capture-t0-ms"):
        dropouts.analyse(noise_ref, cap, RATE, None, log)


@pytest.mark.parametrize(
    "steps",  # stamp intervals in buffer periods at stream start
    [
        (0, 1, 1),  # first stamp repeated (#471)
        (1, 0, 0, 1, 1),  # advancing, then the burst (#507)
        (1, 0, 1, 1),
        (1, 0, 1, 0, 1, 0, 1),  # last repeat is the 8th buffer
    ],
)
def test_stamp_events_skip_start_burst_only(steps):
    def stamps(steps):
        t, out = -15_000_000, []
        for step in (0, *steps):
            t += step * 256 * 1_000_000_000 // RATE
            out.append((t, 256))
        return out

    assert dropouts.stamp_events(stamps(steps), RATE) == []
    # the same repeat after the clock steadied: still an event
    again = stamps((*steps, 1, 0))
    assert dropouts.stamp_events(again, RATE) == [again[-1][0] / 1e9]


def test_stamp_events_start_burst_is_bounded_and_only_repeats():
    ms = 1_000_000
    # never steady: the repeat reaching the 9th buffer counts
    never = [(10 * ms * ((i + 1) // 2), 480) for i in range(9)]
    assert dropouts.stamp_events(never, RATE) == [never[8][0] / 1e9]
    # a skipped stamp during startup is not part of the burst
    gap = [(0, 480), (30 * ms, 480), (40 * ms, 480)]
    assert dropouts.stamp_events(gap, RATE) == [0.03]


def test_cli_reports_one_line_without_paths(tmp_path, capsys, noise_ref):
    write_wav(tmp_path / "ref.wav", noise_ref)
    write_wav(tmp_path / "cap.wav", captured(noise_ref))
    assert audio.main(["dropouts", str(tmp_path / "ref.wav"), str(tmp_path / "cap.wav")]) == 0
    out = capsys.readouterr().out
    assert str(tmp_path) not in out and out.count("\n") == 1
    res = json.loads(out)
    assert res["events"] == 0 and set(res["missing_sources"]) == {
        "backend_xruns",
        "capture_timestamps",
    }
