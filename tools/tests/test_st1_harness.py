# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""WP-M2-29: the DR-EX07 harness computes SP-K1 version 3 through a vectorised equivalent of
usn.metrics (synthetic audio only; the stored runs are checked by `st1.py recompute`)."""

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np

from usn import metrics

HERE = Path(__file__).resolve().parents[2] / "experiments/DR-EX07-st1"
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("st1_harness", HERE / "st1.py")
st1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(st1)

RATE = 44100
NOTES = [
    {"onset_s": 0.30, "offset_s": 0.95, "pitch": 69, "kind": "normal"},
    {"onset_s": 1.20, "offset_s": 1.62, "pitch": 62, "kind": "golden"},
    {"onset_s": 1.70, "offset_s": 1.90, "pitch": 70, "kind": "freestyle"},  # no pitch truth
    {"onset_s": 2.40, "offset_s": 2.43, "pitch": 65, "kind": "normal"},  # shorter than a frame
]


def synth(seconds: float = 3.0):
    rng = np.random.default_rng(7)
    t = np.arange(round(seconds * RATE)) / RATE
    vocal = sum(np.sin(2 * math.pi * f * t) / h for h, f in enumerate((440, 880, 1320), 1))
    vocal = vocal * ((t > 0.3) & (t < 0.95))
    bed = 0.2 * rng.standard_normal(len(t)) + 0.3 * np.sin(2 * math.pi * 523.25 * t)
    mix = vocal * 0.5 + bed
    return mix, bed * 0.8 + 0.05 * rng.standard_normal(len(t))


def test_vectorised_k1_equals_usn_metrics_within_001_db():
    mix, acc = synth()
    ref = metrics.sp_k1_vli(NOTES, mix.tolist(), acc.tolist(), RATE)
    got = st1.sp_k1(NOTES, mix, acc)
    assert got["frames"] == ref["frames"] > 10
    assert got["stamp"] == ref["stamp"]
    assert got["stamp"]["kpi_version"] == 3
    for key in ("vli_db", "delta_l_db", "vli_l_db"):
        assert abs(got[key] - ref[key]) < 0.01
    assert np.allclose(st1.vli_diffs_db(NOTES, mix, acc), ref["diffs_db"], atol=0.01)


def test_vectorised_k1_edges_match():
    mix, acc = synth(1.0)  # notes beyond the audio give no frame
    assert (
        st1.sp_k1(NOTES, mix, acc)["frames"]
        == metrics.sp_k1_vli(NOTES, mix.tolist(), acc.tolist(), RATE)["frames"]
    )
    assert st1.level_change_db(NOTES, mix, np.zeros_like(acc)) is None  # silent accompaniment
    assert st1.sp_k1([], mix, acc)["vli_db"] is None
    # whole song inside notes: no off-note sample
    full = [{"onset_s": 0.0, "offset_s": 2.0, "pitch": 69}]
    assert st1.level_change_db(full, mix, acc) is None
    assert metrics.sp_k1_level_change_db(full, mix.tolist(), acc.tolist(), RATE) is None


def test_gain_changes_vli_and_level_alike():
    mix, acc = synth()
    a, b = st1.sp_k1(NOTES, mix, acc), st1.sp_k1(NOTES, mix, acc * 0.5)
    assert abs(b["vli_l_db"] - a["vli_l_db"]) < 0.01
    assert abs((b["delta_l_db"] - a["delta_l_db"]) - 20 * math.log10(0.5)) < 0.01
