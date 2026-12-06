# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known answers of the TL-K2.P harness (`tlk2_product.py`, WP-M2-16): onset detection, host busy
share, page-cache eviction and the TL-K2 / aggregation rules it relies on. Synthetic data only."""

import os
import shutil
import subprocess

import pytest
from usn import eventlog

import tlk2_product as t


def test_onset_is_first_frame_at_threshold():
    assert t.onset_index([0.0, 0.1, -0.29, 0.0, -0.3, 0.9]) == 4
    assert t.onset_index([0.0] * 10) is None


def test_host_busy_share():
    a = [100, 0, 100, 800, 0, 0, 0, 0]
    b = [150, 0, 150, 900, 0, 0, 0, 0]  # +100 busy, +100 idle
    assert t.host_busy(a, b) == pytest.approx(0.5)
    assert t.host_busy(a, a) == 0.0


@pytest.mark.skipif(shutil.which("fincore") is None, reason="fincore not installed")
def test_evict_drops_the_song_files_from_the_page_cache(tmp_path):
    folder = tmp_path / "song"
    folder.mkdir()
    big = folder / "a.bin"
    with big.open("wb") as f:
        f.write(os.urandom(8 << 20))
        f.flush()
        os.fsync(f.fileno())
    big.read_bytes()
    assert t.resident_share(big) > 0.5  # read back: cached
    assert big in t.evict(folder)
    assert t.resident_share(big) < t.RESIDENT_MAX


def _session(sel, play, shown, d_intro):
    return [
        {"kind": "t_sel", "rep": 1, "song": "s", "t_ms": sel},
        {"kind": "t_play", "t_ms": play},
        {"kind": "line_shown", "line": 1, "first_note_ms": d_intro, "t_ms": shown},
    ]


def test_tl_k2_excludes_the_intro_and_reports_raw():
    r = eventlog.tl_k2(_session(1000, 1700, 1750, 5000))
    assert (r["tl_k2_ms"], r["tl_k2_raw_ms"]) == (700, 5700)


def test_aggregate_uses_the_maximum_below_20_samples():
    rs = [{"tl_k2_ms": v * 1000, "tl_k2_raw_ms": v * 1000 + 1000} for v in range(1, 11)]
    a = eventlog.aggregate(rs)["tl_k2"]
    assert (a["median_s"], a["p90_s"], a["p90_is_max"]) == (5.5, 10.0, True)


def test_harness_help_runs_without_a_corpus():
    r = subprocess.run(["python", "-I", t.__file__, "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and "--run-id" in r.stdout
