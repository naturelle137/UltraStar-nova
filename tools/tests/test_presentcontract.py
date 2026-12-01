# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import subprocess
import sys

import pytest

from usn import presentcontract as pc


def _good():
    return pc.fake_trace()


def _edit(text, fn):
    rows = [json.loads(x) for x in text.splitlines()]
    rows = fn(rows)
    return "".join(json.dumps(r) + "\n" for r in rows)


def _codes(text):
    return {c for c, _, _ in pc.validate(text)}


def test_fake_producer_is_valid():
    text, audio = _good()
    assert pc.validate(text) == []
    assert "lyric" not in text and "/" not in text
    kinds = {json.loads(x)["kind"] for x in text.splitlines()}
    assert kinds == set(pc.KINDS)


def test_code_clock():
    text, _ = _good()

    def f(rows):
        i = next(k for k, r in enumerate(rows) if r["kind"] == "note_start" and r["note"] == 5)
        rows[i]["t_ms"] -= 10 * rows[0]["frame_period_ms"] * 100  # far back, still on a frame
        return rows

    assert "PC-CLOCK" in _codes(_edit(text, f))


def test_code_note_missing():
    text, _ = _good()
    bad = _edit(
        text, lambda r: [x for x in r if not (x["kind"] == "note_start" and x["note"] == 3)]
    )
    assert _codes(bad) == {"PC-NOTE-MISSING"}


def test_code_note_dup():
    text, _ = _good()

    def f(rows):
        i = next(k for k, r in enumerate(rows) if r["kind"] == "note_start" and r["note"] == 3)
        rows.insert(i + 1, dict(rows[i]))
        return rows

    assert _codes(_edit(text, f)) == {"PC-NOTE-DUP"}


def test_code_kind():
    text, _ = _good()
    bad = _edit(text, lambda r: [*r[:2], {"kind": "vsync", "t_ms": r[1]["t_ms"]}, *r[2:]])
    assert _codes(bad) == {"PC-KIND"}


def test_code_end():
    text, _ = _good()
    assert _codes(_edit(text, lambda r: r[:-1])) == {"PC-END"}
    assert _codes(_edit(text, lambda r: [*r, dict(r[-1])])) == {"PC-END"}


def test_code_frame_and_tolerance():
    text, _ = _good()

    def f(rows):
        i = next(k for k, r in enumerate(rows) if r["kind"] == "note_start")
        rows[i]["t_ms"] += 4.0
        return rows

    bad = _edit(text, f)
    assert "PC-FRAME" in _codes(bad)
    assert not [e for e in pc.validate(bad, tolerance_ms=5.0) if e[0] == "PC-FRAME"]


def test_code_json_and_missing_header():
    assert _codes("{not json}\n") >= {"PC-JSON"}
    text, _ = _good()
    assert "PC-JSON" in _codes("".join(text.splitlines(True)[1:]))


def _synth(offset_s=0.0, scale=1.0):
    """Hand-built trace on a 100 Hz frame grid; notes at song 1,2,3,4 s, origin 0."""
    head = {"kind": "header", "version": 0, "clock": pc.CLOCK, "frame_period_ms": 10.0,
            "frame_origin_ms": 0.0, "song_origin_ms": 0.0, "notes": 4, "lines": 0}  # fmt: skip
    ev = [{"kind": "note_start", "note": i, "song_ms": 1000 * (i + 1), "t_ms": 1000.0 * (i + 1)}
          for i in range(4)]  # fmt: skip
    ev.append({"kind": "end", "t_ms": 4000.0})
    return "".join(json.dumps(r) + "\n" for r in [head, *ev])


def test_tl_k7_zero_offset():
    r = pc.tl_k7(_synth(), [1.0, 2.0, 3.0, 4.0])
    assert r["offsets_ms"] == [0.0] * 4 and r["verdict"] == "pass"
    assert r["accumulated_drift_ms"] == 0.0 and r["presentation_uncertainty_ms"] == 10.0
    assert "one frame" in r["uncertainty"]


def test_tl_k7_constant_offset():
    r = pc.tl_k7(_synth(), [0.96, 1.96, 2.96, 3.96])  # audio 40 ms early = picture late
    assert r["offsets_ms"] == [40.0] * 4
    assert r["slope_ms_per_min"] == pytest.approx(0, abs=1e-6) and r["jitter_ms"] == pytest.approx(
        0, abs=1e-6
    )


def test_tl_k7_drift():
    r = pc.tl_k7(_synth(), [1.0, 1.99, 2.98, 3.97])  # offsets 0,10,20,30 ms
    assert r["offsets_ms"] == [0.0, 10.0, 20.0, 30.0]
    assert r["slope_ms_per_min"] == pytest.approx(600.0)
    assert r["accumulated_drift_ms"] == pytest.approx(30.0)
    assert r["max_abs_offset_ms"] == 30.0


def test_tl_k7_missing_marker():
    r = pc.tl_k7(_synth(), [1.0, 2.0, 4.0])
    assert r["verdict"] == "incomplete"
    assert [m["marker"] for m in r["missing"]] == [2] and r["missing"][0]["audio"]


def test_tl_k7_fail_outside_window_and_invalid_trace():
    assert pc.tl_k7(_synth(), [0.7, 1.7, 2.7, 3.7])["verdict"] == "fail"  # +300 ms > +90
    assert pc.tl_k7(_synth()[:-30], [1.0])["verdict"] == "invalid"


def test_fake_offset_within_one_frame():
    text, audio = pc.fake_trace(display_offset_ms=40.0)
    r = pc.tl_k7(text, audio)
    assert r["verdict"] == "pass"
    assert all(40.0 <= o <= 40.0 + 1000 / 60 for o in r["offsets_ms"])


def test_cli(tmp_path):
    env = {"USN_WORK_DIR": str(tmp_path / "w"), "PATH": "/usr/bin:/bin"}
    (tmp_path / "w").mkdir()
    p = subprocess.run([sys.executable, "-m", "usn.presentcontract"], capture_output=True,
                       text=True, env=env)  # fmt: skip
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    assert (
        out["tl_k7"]["verdict"] == "pass"
        and (tmp_path / "w/presentcontract/fake-trace.jsonl").is_file()
    )
    bare = {"PATH": "/usr/bin:/bin"}
    cmd = [sys.executable, "-m", "usn.presentcontract"]
    assert subprocess.run(cmd, env=bare, capture_output=True).returncode == 2
