# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.eventlog: validator rejections and TL-K2 known answers (DR-IF10 (a))."""

import json

import pytest

from usn import eventlog

EXAMPLE = eventlog.SCHEMA_PATH.parent / "example-prompt.jsonl"
START = {"t_ms": 0, "kind": "log_start", "schema": "usn.eventlog/0"}


def dump(events: list[dict]) -> str:
    return "".join(json.dumps(e) + "\n" for e in events)


def session(sel=1000, play=1500, shown=1600, d_intro=0, song="S1", rep=1) -> list[dict]:
    ev = [START, {"t_ms": sel, "kind": "t_sel", "song": song, "rep": rep}]
    if play is not None:
        ev.append({"t_ms": play, "kind": "t_play"})
    if shown is not None:
        ev.append({"t_ms": shown, "kind": "line_shown", "line": 1, "first_note_ms": d_intro})
    return ev


def result(**kw) -> dict:
    events, errors = eventlog.read(dump(session(**kw)))
    assert errors == []
    return eventlog.tl_k2(eventlog.sessions(events)[0])


def test_example_log_valid_and_known_answer():
    events, errors = eventlog.read(EXAMPLE.read_text())
    assert errors == []
    assert {e["kind"] for e in events} == eventlog.kinds()
    r = eventlog.tl_k2(eventlog.sessions(events)[0])
    assert (r["tl_k2_ms"], r["tl_k2_raw_ms"]) == (600, 6600)


def test_reject_non_monotonic_clock():
    ev = session()
    ev[2]["t_ms"] = 900
    _, errors = eventlog.read(dump(ev))
    assert any("not monotonic" in e for e in errors)


def test_reject_unknown_kind():
    _, errors = eventlog.read(dump([START, {"t_ms": 1, "kind": "teleport"}]))
    assert any("unknown event kind" in e for e in errors)


def test_reject_missing_required_field():
    _, errors = eventlog.read(dump([START, {"t_ms": 1, "kind": "t_sel", "song": "S1"}]))
    assert any("missing required 'rep'" in e for e in errors)


@pytest.mark.parametrize("cut", [10, -1])
def test_reject_truncated_line(cut):
    text = dump(session())
    # cut inside the last line (invalid JSON) or drop only the final newline
    _, errors = eventlog.read(text[:cut] if cut > 0 else text[:-1])
    assert errors


def test_reject_free_text_and_missing_log_start():
    bad = {"t_ms": 1, "kind": "t_sel", "song": "la la la", "rep": 1}
    assert eventlog.read(dump([START, bad]))[1]
    extra = {"t_ms": 1, "kind": "t_play", "lyric": "x"}
    assert eventlog.read(dump([START, extra]))[1]
    assert eventlog.read(dump([{"t_ms": 1, "kind": "t_play"}]))[1]


def test_prompt_start():
    r = result(sel=1000, play=1500, shown=1600, d_intro=0)
    assert (r["tl_k2_ms"], r["tl_k2_raw_ms"]) == (600, 600)


def test_long_intro_not_counted_as_waiting():
    r = result(sel=1000, play=1500, shown=1600, d_intro=20000)
    assert r["tl_k2_ms"] == 500
    assert r["tl_k2_raw_ms"] == 20500
    assert r["preview_ms"] == 19900


def test_stall_before_line_1_is_counted():
    # line 1 appears 3 s after its first note was due
    r = result(sel=1000, play=1500, shown=1500 + 5000 + 3000, d_intro=5000)
    assert r["tl_k2_ms"] == 3500
    assert r["tl_k2_raw_ms"] == 8500


def test_line_1_shown_after_its_first_note_is_its_appearance():
    r = result(sel=0, play=100, shown=7100, d_intro=2000)
    assert r["tl_k2_raw_ms"] == 7100
    assert r["tl_k2_ms"] == 5100
    assert r["preview_ms"] == 0


def test_missing_t_play_gives_no_value_with_reason():
    r = result(play=None)
    assert r["tl_k2_ms"] is None and r["tl_k2_raw_ms"] is None
    assert r["reason"] == eventlog.REASON_NO_T_PLAY
    assert result(shown=None)["reason"] == eventlog.REASON_NO_LINE1


def test_aggregate_median_p90_over_song_x_repetition():
    ev = [START]
    for i in range(1, 5):  # 4 sessions with TL-K2 = 0.9, 1.9, 2.9, 3.9 s, one without t_play
        t = i * 100000
        ev += [{"t_ms": t, "kind": "t_sel", "song": f"S{i}", "rep": 1},
               {"t_ms": t + i * 1000 - 100, "kind": "t_play"},
               {"t_ms": t + i * 1000, "kind": "line_shown", "line": 1,
                "first_note_ms": 100}]  # fmt: skip
    ev += [{"t_ms": 900000, "kind": "t_sel", "song": "S9", "rep": 1}]
    events, errors = eventlog.read(dump(ev))
    assert errors == []
    res = [eventlog.tl_k2(s) for s in eventlog.sessions(events)]
    agg = eventlog.aggregate(res)
    assert (agg["n_sessions"], agg["n_defined"]) == (5, 4)
    assert agg["tl_k2"] == {"median_s": 2.4, "p90_s": 3.9, "p90_is_max": True}  # n < 20: KPI-G09


def test_cli(tmp_path, capsys):
    assert eventlog.main(["tl-k2", str(EXAMPLE)]) == 0
    assert json.loads(capsys.readouterr().out)["tl_k2"]["median_s"] == 0.6
    bad = tmp_path / "bad.jsonl"
    bad.write_text("{")
    assert eventlog.main(["validate", str(bad)]) == 1
