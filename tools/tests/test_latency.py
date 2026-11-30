# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.latency: known-answer tests on generated signals (KPI-01.RTL, KPI-01.FB)."""

import json

from usn import audio, latency

CLICKS = audio.clicks(12.0)  # 24 clicks


def sess(delay_ms):
    return latency.rtl_session(CLICKS, audio.delayed(CLICKS, delay_ms / 1000))


def rtl(delays, level="F"):
    return latency.rtl_report([sess(d) for d in delays], level)


def fb(offsets_ms, n=20, sessions=10, level="F", drop=None):
    out = []
    for si in range(sessions):
        on = [1.0 + k for k in range(n)]
        pres = [t + offsets_ms(si, k) / 1000 for k, t in enumerate(on)]
        if drop and si == drop[0]:
            del pres[drop[1]]
        out.append((on, pres))
    return latency.fb_report(out, level)


def test_constant_latency_sd_zero_and_value():
    r = rtl([100.0] * 10)
    assert r["latency_ms"] == [100.0] * 10
    assert r["sd_ms"] == 0.0 and r["verdict"] == "pass"
    assert "software path only" in r["path"]


def test_drift_across_sessions_around_limit():
    # sessions 100 -/+ 1 ms: sample SD ~1.05 ms passes; 100 -/+ 6 ms: SD ~6.3 ms fails
    assert rtl([99.0, 101.0] * 5)["verdict"] == "pass"
    r = rtl([94.0, 106.0] * 5)
    assert r["sd_ms"] > 5.0 and r["verdict"] == "fail"


def test_rtl_q_has_no_threshold():
    assert rtl([94.0, 106.0] * 5, "Q")["verdict"] == "reported"


def test_rtl_unpaired_session_incomplete():
    bad = latency.rtl_session(CLICKS, CLICKS[: len(CLICKS) // 2])
    r = latency.rtl_report([sess(100.0)] * 9 + [bad])
    assert r["failed_sessions"] == [9] and r["verdict"] == "incomplete"


def test_rtl_insufficient_sessions_and_stimuli():
    assert rtl([100.0] * 9)["verdict"] == "insufficient"
    short = audio.clicks(5.0)  # 10 clicks
    s = latency.rtl_session(short, audio.delayed(short, 0.1))
    assert latency.rtl_report([s] * 10)["verdict"] == "insufficient"


def test_fb_p95_either_side_of_limits():
    # 50 of 200 stimuli slow: nearest-rank p95 (rank 190) is a slow one
    below = fb(lambda s, k: 240.0 if k < 5 else 50.0)  # 50 of 200 slow -> p95 = 240
    above = fb(lambda s, k: 260.0 if k < 5 else 50.0)
    assert below["p95_ms"] == 240.0 and below["verdict"] == "pass"
    assert above["p95_ms"] == 260.0 and above["verdict"] == "fail"
    q_ok = fb(lambda s, k: 99.0, level="Q")
    q_bad = fb(lambda s, k: 101.0, level="Q")
    assert q_ok["verdict"] == "pass" and q_bad["verdict"] == "fail"
    assert fb(lambda s, k: 100.0, level="Q")["verdict"] == "pass"


def test_fb_median_and_uncertainty_stated():
    r = fb(lambda s, k: 80.0)
    assert r["median_ms"] == 80.0 and r["presentation_uncertainty_ms"] == 16.7


def test_fb_missing_is_listed_and_incomplete():
    r = fb(lambda s, k: 50.0, drop=(3, 7))
    assert r["missing"] == [{"session": 3, "stimulus": 7, "onset_s": 8.0}]
    assert r["matched"] == 199
    assert r["stimuli"] == 200 and r["verdict"] == "incomplete"


def test_fb_insufficient():
    assert fb(lambda s, k: 50.0, sessions=9)["verdict"] == "insufficient"
    assert fb(lambda s, k: 50.0, n=19)["verdict"] == "insufficient"


def test_overall_worst_verdict():
    good_rtl, good_fb = rtl([100.0] * 10), fb(lambda s, k: 50.0)
    assert latency.kpi01(good_rtl, good_fb)["verdict"] == "pass"
    assert latency.kpi01(rtl([100.0] * 9), good_fb)["verdict"] == "insufficient"
    assert latency.kpi01(rtl([94.0, 106.0] * 5), good_fb)["verdict"] == "fail"


def test_cli_manifest(tmp_path, capsys):
    audio.write_wav(tmp_path / "ref.wav", [CLICKS])
    audio.write_wav(tmp_path / "cap.wav", [audio.delayed(CLICKS, 0.1)])
    on = [1.0 + k for k in range(20)]
    s = {
        "ref": "ref.wav",
        "cap": "cap.wav",
        "tone_onsets_s": on,
        "presented_s": [t + 0.05 for t in on],
    }
    (tmp_path / "m.json").write_text(json.dumps({"sessions": [s] * 10}))
    assert latency.main([str(tmp_path / "m.json")]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "pass" and out["rtl"]["sd_ms"] == 0.0
