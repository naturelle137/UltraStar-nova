# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.latcal: known-answer tests on seeded events (ML-C18, DR-M12)."""

import json
import random

import pytest

from usn import latcal

CUES = [1.0 + 1.0 * k for k in range(20)]


def resp(offset, jitter=0.0, seed=1, cues=CUES):
    rng = random.Random(seed)
    return [c + offset + rng.uniform(-jitter, jitter) for c in cues]


def test_constant_offset():
    r = latcal.estimate(CUES, resp(0.120))
    assert r["accepted"] and r["reason"] == "ok"
    assert r["offset_ms"] == pytest.approx(120.0)
    assert r["spread_ms"] == pytest.approx(0.0, abs=1e-6)
    assert (r["n_used"], r["n_rejected"]) == (20, 0)


def test_negative_offset():
    r = latcal.estimate(CUES, resp(-0.080))
    assert r["accepted"] and r["offset_ms"] == pytest.approx(-80.0)


def test_jitter():
    r = latcal.estimate(CUES, resp(0.150, jitter=0.010))
    assert r["accepted"]
    assert abs(r["offset_ms"] - 150.0) < 6
    assert 0 < r["spread_ms"] < 12


def test_outliers_rejected():
    rs = resp(0.100, jitter=0.003)
    rs[3] += 0.300
    rs[11] -= 0.250
    r = latcal.estimate(CUES, rs)
    assert r["accepted"] and abs(r["offset_ms"] - 100.0) < 3
    assert r["n_used"] == 18 and r["n_rejected"] == 2


def test_missing_taps():
    rs = resp(0.100, jitter=0.003)
    del rs[15], rs[8], rs[2]
    r = latcal.estimate(CUES, rs)
    assert r["accepted"] and abs(r["offset_ms"] - 100.0) < 3
    assert r["n_used"] == 17 and r["n_rejected"] == 0


def test_double_taps():
    rs = resp(0.100, jitter=0.003)
    rs += [rs[4] + 0.060, rs[9] + 0.080, rs[12] - 0.200]
    r = latcal.estimate(CUES, rs)
    assert r["accepted"] and abs(r["offset_ms"] - 100.0) < 3
    assert r["n_used"] == 20 and r["n_rejected"] == 3


def test_offset_beyond_half_period_is_ambiguous():
    for off in (0.45, 0.50, 0.60, -0.55):
        r = latcal.estimate(CUES, resp(off))
        assert not r["accepted"] and r["reason"] == "ambiguous_period", off


def test_short_period_is_ambiguous():
    cues = [1.0 + 0.4 * k for k in range(30)]
    r = latcal.estimate(cues, resp(0.05, cues=cues))
    assert r["reason"] == "ambiguous_period"


def test_too_few():
    assert latcal.estimate(CUES[:5], resp(0.1, cues=CUES[:5]))["reason"] == "too_few"
    assert latcal.estimate(CUES, resp(0.1)[:6])["reason"] == "too_few"
    assert latcal.estimate(CUES, [])["reason"] == "too_few"
    assert latcal.estimate([], [])["reason"] == "too_few"


def test_too_scattered():
    r = latcal.estimate(CUES, resp(0.0, jitter=0.200, seed=7))
    assert not r["accepted"] and r["reason"] in ("too_scattered", "too_few")
    r = latcal.estimate(CUES, resp(0.100, jitter=0.090, seed=3))
    assert r["reason"] == "too_scattered"


def test_clock_jump():
    rs = resp(0.100)
    rs = rs[:10] + [x + 0.120 for x in rs[10:]]
    r = latcal.estimate(CUES, rs)
    assert not r["accepted"] and r["reason"] == "clock_jump"


def test_applying_offset_twice_is_idempotent():
    rs = resp(0.137, jitter=0.008, seed=5)
    off = latcal.estimate(CUES, rs)["offset_ms"] / 1000
    once = latcal.apply_offset(rs, off)
    r1 = latcal.estimate(CUES, once)
    assert r1["accepted"] and abs(r1["offset_ms"]) < 1e-6
    twice = latcal.apply_offset(once, r1["offset_ms"] / 1000)
    r2 = latcal.estimate(CUES, twice)
    assert abs(r2["offset_ms"]) < 1e-6 and r2["spread_ms"] == pytest.approx(r1["spread_ms"])


def test_cli(tmp_path, capsys):
    p = tmp_path / "ev.json"
    p.write_text(json.dumps({"cues_s": CUES, "responses_s": resp(0.1)}))
    assert latcal.main([str(p)]) == 0
    assert json.loads(capsys.readouterr().out)["offset_ms"] == pytest.approx(100.0)
    p.write_text(json.dumps({"cues_s": CUES, "responses_s": []}))
    assert latcal.main([str(p)]) == 1
