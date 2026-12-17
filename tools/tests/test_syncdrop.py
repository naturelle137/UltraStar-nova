# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.syncdrop: known-answer tests on generated signals (TL-K5, TL-K7)."""

import pytest

from usn import audio, syncdrop

R = audio.RATE


def zero(x, t0, dur):
    y = list(x)
    a = round(t0 * R)
    y[a : a + round(dur * R)] = [0.0] * round(dur * R)
    return y


def sig():
    return audio.tone(1.0, amp=0.5)


# ---------------------------------------------------------------- TL-K5
def test_clean_signal_no_events():
    x = sig()
    assert syncdrop.output_events(x, x) == []
    assert syncdrop.output_events(x, audio.delayed(x, 0.1), lag_s=0.1) == []


def test_one_ms_silence_in_material_is_event():
    x = sig()
    ev = syncdrop.output_events(x, zero(x, 0.5, 0.0011))
    assert len(syncdrop.merge(ev)) == 1
    assert ev[0] == pytest.approx(0.5, abs=0.002)


def test_sample_discontinuity():
    x = sig()
    y = list(x)
    y[24000] += 0.5  # one-sample glitch: two jumps, one event
    assert syncdrop.merge(syncdrop.output_events(x, y)) == [pytest.approx(24000 / R, abs=1e-4)]


def test_authored_silence_not_an_event():
    x = zero(sig(), 0.3, 0.2)
    assert syncdrop.output_events(x, x) == []


def test_lagged_capture_dropout_time():
    x = sig()
    y = zero(audio.delayed(x, 0.05), 0.6, 0.002)
    ev = syncdrop.output_events(x, y, lag_s=0.05)
    assert syncdrop.merge(ev) == [pytest.approx(0.6, abs=0.002)]


def test_same_event_two_sources_merged():
    res = syncdrop.tl_k5({"xrun": [10.0], "output": [10.05, 20.0], "ts": [10.09]}, 3.0)
    assert res["events"] == 2 and res["event_times_s"] == [10.0, 20.0]
    assert res["per_source"] == {"xrun": 1, "output": 2, "ts": 1}
    assert syncdrop.merge([1.0], [1.2]) == [1.0, 1.2]


def test_capture_timestamps():
    ts = [i * 0.01 for i in range(10)] + [0.2, 0.21]
    assert syncdrop.capture_timestamp_events(ts, 0.01) == [pytest.approx(0.2)]
    assert syncdrop.xrun_events([3.0, 1.0]) == [1.0, 3.0]


def test_zero_events_rule_of_three_and_verdicts():
    res = syncdrop.tl_k5({"xrun": []}, 10.0, "Q")
    assert res["rate_per_h"] == 0 and res["ci"]["rule_of_three_upper"] == pytest.approx(0.3)
    assert res["verdict"] == "pass"
    assert syncdrop.tl_k5({"xrun": []}, 9.9, "Q")["verdict"] == "insufficient_exposure"
    assert syncdrop.tl_k5({"xrun": []}, 1.9)["verdict"] == "insufficient_exposure"
    assert syncdrop.tl_k5({"xrun": [1.0]}, 10.0, "Q")["verdict"] == "fail"
    assert syncdrop.tl_k5({"xrun": [1.0, 500.0, 900.0]}, 2.0)["verdict"] == "fail"
    assert syncdrop.tl_k5({"xrun": [1.0, 500.0]}, 4.0)["verdict"] == "pass"


# ---------------------------------------------------------------- TL-K7
EXP = [1.0 + 2.0 * i for i in range(10)]


def test_marker_onsets_from_clicks():
    on = syncdrop.marker_onsets(audio.clicks(3.0, 1.0))
    assert on == [pytest.approx(0.5), pytest.approx(1.5), pytest.approx(2.5)]


def test_constant_offset_sign():
    a = [e + 0.1 for e in EXP]  # latency of audio path
    d = [x + 0.03 for x in a]  # picture later than audio: audio ahead, positive
    res = syncdrop.timeline(EXP, a, d)
    assert res["offsets_ms"] == pytest.approx([30.0] * 10)
    assert res["slope_ms_per_min"] == pytest.approx(0, abs=1e-6)
    assert res["max_abs_offset_ms"] == pytest.approx(30.0)
    assert res["presentation_uncertainty_ms"] == 16.7
    assert syncdrop.judge_display(res)["verdict"] == "pass"
    late = syncdrop.timeline(EXP, a, [x + 0.1 for x in a])
    assert syncdrop.judge_display(late, "F")["verdict"] == "fail"  # > +90 ms
    early = syncdrop.timeline(EXP, a, [x - 0.13 for x in a])
    assert early["offsets_ms"][0] == pytest.approx(-130.0)
    assert syncdrop.judge_display(early, "F")["verdict"] == "pass"
    assert syncdrop.judge_display(early, "Q")["verdict"] == "fail"  # below -125 ms


def test_paired_late_display_is_offset_not_missing():
    # a presentation 450 ms late (outside the 400 ms match window) must not vanish as `missing`,
    # nor take the time of a neighbouring marker (#750)
    a = [e + 0.1 for e in EXP]
    d = list(a)
    d[4] += 0.45
    res = syncdrop.timeline(EXP, a, d, paired=True)
    assert res["missing"] == [] and res["matched"] == len(EXP)
    assert res["offsets_ms"][4] == pytest.approx(450.0)
    assert [v for i, v in enumerate(res["offsets_ms"]) if i != 4] == pytest.approx([0.0] * 9)
    assert syncdrop.judge_display(res, "F")["verdict"] == "fail"
    with pytest.raises(ValueError):
        syncdrop.timeline(EXP, a, d[:-1], paired=True)


def test_linear_drift():
    a = [e + 0.1 for e in EXP]
    d = [x + 0.001 * (e - EXP[0]) / 2 for e, x in zip(EXP, a, strict=True)]  # 0.5 ms per s
    res = syncdrop.timeline(EXP, a, d)
    assert res["slope_ms_per_min"] == pytest.approx(30.0, rel=1e-6)
    assert res["accumulated_drift_ms"] == pytest.approx(0.5 * 18)
    assert res["jitter_ms"] == pytest.approx(0, abs=1e-6)
    assert syncdrop.judge_scoring(res, "F")["verdict"] == "pass"
    assert syncdrop.judge_scoring(res, "Q")["verdict"] == "pass"
    big = syncdrop.timeline(EXP, a, [x + 0.002 * (e - EXP[0]) for e, x in zip(EXP, a, strict=True)])
    assert big["accumulated_drift_ms"] == pytest.approx(36.0)
    assert syncdrop.judge_scoring(big, "F")["verdict"] == "fail"


def test_jitter():
    a = [e + 0.1 for e in EXP]
    d = [x + (0.005 if i % 2 else -0.005) for i, x in enumerate(a)]
    res = syncdrop.timeline(EXP, a, d)
    assert res["jitter_ms"] == pytest.approx(5.0, rel=0.1)
    assert res["max_abs_offset_ms"] == pytest.approx(5.0)


def test_one_outlier_decides_max():
    a = [e + 0.1 for e in EXP]
    d = [x + 0.01 for x in a]
    d[4] = a[4] + 0.2
    res = syncdrop.timeline(EXP, a, d)
    assert res["max_abs_offset_ms"] == pytest.approx(200.0)
    assert syncdrop.judge_display(res)["verdict"] == "fail"


def test_missing_marker_reported():
    a = [e + 0.1 for e in EXP]
    d = [x + 0.01 for x in a]
    del d[3]
    res = syncdrop.timeline(EXP, a, d)
    assert res["matched"] == 9
    assert res["missing"] == [{"marker": 3, "t_s": EXP[3], "audio": False, "other": True}]
    assert syncdrop.judge_display(res)["verdict"] == "incomplete"
    assert syncdrop.judge_scoring(res)["verdict"] == "incomplete"
