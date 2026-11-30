# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.headroom: known-answer tests on synthetic chunk and playback logs (SP-K10)."""

import json

import pytest

from usn import headroom


def chunk(i, started, done, dur=5.0):
    return {"start_s": i * dur, "end_s": (i + 1) * dur, "started_t": started, "done_t": done}


def pb(*events):
    return [{"t": e[0], "event": e[1], **({"pos_s": e[2]} if len(e) > 2 else {})} for e in events]


def song(sid="s", rtf=0.5, lead_chunks=4, **kw):
    """Four 5 s chunks with RTF `rtf`, all done before a 20 s playback starting at t=100."""
    chunks = [chunk(i, 5 * i * rtf, 5 * (i + 1) * rtf) for i in range(lead_chunks)]
    return {
        "id": sid,
        "chunks": chunks,
        "playback": pb((100, "start", 0), (120, "end")),
        **kw,
    }


def log(n=20, **kw):
    return {
        "rc_stamp": "RC-SIM x",
        "calibrated": True,
        "songs": [song(f"s{i}", **kw) for i in range(n)],
    }


def test_known_answers_pass_and_fail_either_side_of_limits():
    ok = headroom.evaluate(log(rtf=0.8))
    assert ok["chunk_rtf_p99"] == pytest.approx(0.8)
    assert ok["data_underruns"] == 0 and ok["verdict"] == "pass"
    assert ok["lead_min_s"] == pytest.approx(0.0)
    bad = headroom.evaluate(log(rtf=0.81))
    assert bad["verdict"] == "fail"


def test_lead_time_known_answer():
    # all chunks done long before playback: lead = 20 - pos; min at end (0), median 10
    r = headroom.evaluate(log())
    assert r["lead_min_s"] == pytest.approx(0.0)
    assert r["lead_median_s"] == pytest.approx(10.05, abs=0.1)
    assert r["data_underruns"] == 0


def test_underrun_counted_and_zero_rule():
    s = song()
    s["chunks"][2]["done_t"] = 100 + 10 + 3  # chunk 2 (10 s) reached at t=110, done 113
    r = headroom.analyse_song(s, 0)
    assert r["underruns"] == 1
    zero = headroom.evaluate(log())
    assert zero["underrun_rate"]["rule_of_three_upper"] == pytest.approx(3 / zero["exposure_h"])
    one = headroom.evaluate({**log(), "songs": [s] + log()["songs"][1:]})
    assert one["data_underruns"] == 1 and one["verdict"] == "fail"
    assert one["q_underruns"] == "fail"


def test_exact_completion_at_arrival_is_no_underrun():
    s = song()
    s["chunks"][2]["done_t"] = 110
    assert headroom.analyse_song(s, 0)["underruns"] == 0


def test_pause_does_not_consume_data():
    s = song()
    s["chunks"][3]["done_t"] = 130  # reached at wall 115 without pause
    s["playback"] = pb((100, "start", 0), (105, "pause"), (125, "resume"), (140, "end"))
    # position 5 at pause; chunk 3 (15 s) reached at 125+10=135 > 130
    assert headroom.analyse_song(s, 0)["underruns"] == 0
    s["playback"] = pb((100, "start", 0), (120, "end"))
    assert headroom.analyse_song(s, 0)["underruns"] == 1


def test_seek_into_unprocessed_chunk_is_underrun():
    s = song()
    s["chunks"][3]["done_t"] = 118
    s["playback"] = pb((100, "start", 0), (101, "seek", 16), (104, "end"))
    assert headroom.analyse_song(s, 0)["underruns"] == 1


def test_out_of_order_completion_orders_by_song_time():
    s = song()
    s["chunks"] = list(reversed(s["chunks"]))
    s["chunks"][0]["done_t"] = 90  # chunk 3 finishes before chunk 0 (done 2.5)
    assert headroom.analyse_song(s, 0)["underruns"] == 0
    # lead stops at the first unfinished chunk: chunk 1 late -> lead limited
    s["chunks"][2]["done_t"] = 104
    assert headroom.lead_at(headroom.parse_chunks(s["chunks"], "x"), 103, 0.0) == 5.0


@pytest.mark.parametrize(
    "mutate,msg",
    [
        (lambda s: s["chunks"].pop(1), "gap"),
        (lambda s: s["chunks"][1].update(start_s=4.0), "overlap"),
        (lambda s: s["chunks"][0].update(start_s=1.0), "gap"),
        (lambda s: s["chunks"][0].update(done_t=-1), "done_t"),
        (lambda s: s.update(playback=pb((100, "start", 0), (99, "end"))), "non-monotonic"),
        (lambda s: s.update(playback=pb((100, "start", 0))), "no end"),
        (lambda s: s.update(playback=pb((100, "end"))), "begin with start"),
        (
            lambda s: s.update(playback=pb((100, "start", 0), (101, "resume"), (102, "end"))),
            "illegal",
        ),
        (
            lambda s: s.update(playback=pb((100, "start", 0), (101, "end"), (102, "end"))),
            "after end",
        ),
        (lambda s: s.update(playback=pb((100, "start", 0), (200, "end"))), "outside"),
        (lambda s: s.update(playback=pb((100, "start", 99))), "outside"),
    ],
)
def test_malformed_logs_are_errors(mutate, msg):
    s = song()
    mutate(s)
    with pytest.raises(headroom.HeadroomError, match=msg):
        headroom.analyse_song(s, 0)


def test_dropout_attribution_separate_from_underruns():
    s = song(rtf=0.9)  # every chunk is a peak: busy 0..18 s
    s["dropouts"] = [4.0, 18.05, 18.2, 500.0]
    r = headroom.analyse_song(s, 0)
    assert r["processing_dropouts"] == 2 and r["dropouts"] == 4
    assert r["underruns"] == 0
    calm = headroom.analyse_song({**song(), "dropouts": [4.0]}, 0)
    assert calm["processing_dropouts"] == 0


def test_no_verdict_cases_and_stress_trigger():
    assert headroom.evaluate(log(n=19))["verdict"] == "no_verdict"
    nostamp = {**log(), "rc_stamp": " "}
    r = headroom.evaluate(nostamp)
    assert r["verdict"] == "no_verdict" and "missing RC stamp" in r["reasons"]
    assert r["rc_sim_stress"]["triggered"] is False
    unc = {**log(rtf=0.7), "calibrated": False}
    assert headroom.evaluate(unc)["rc_sim_stress"]["triggered"] is True  # margin 12.5 %
    low = {**log(rtf=0.5), "calibrated": False}
    assert headroom.evaluate(low)["rc_sim_stress"]["triggered"] is False  # margin 37.5 %
    assert (
        headroom.evaluate({**log(rtf=0.7), "calibrated": True})["rc_sim_stress"]["triggered"]
        is False
    )


def test_cli(tmp_path, capsys):
    p = tmp_path / "log.json"
    p.write_text(json.dumps(log()))
    assert headroom.main([str(p)]) == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "pass"
    p.write_text(json.dumps(log(rtf=0.9)))
    assert headroom.main([str(p)]) == 1
    p.write_text(json.dumps({"songs": [{"chunks": []}]}))
    assert headroom.main([str(p)]) == 1
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["ok"] is False
