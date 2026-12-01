# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import numpy as np
import pytest

from usn import chunkrun, headroom

NOTES = [(0.4, 1.2, 60), (1.8, 1.0, 64)]  # second note crosses the 2.0 s boundary


@pytest.fixture(scope="module")
def tone():
    return chunkrun.synth_song(NOTES, 3.3)


@pytest.fixture(scope="module")
def result(tone, tmp_path_factory):
    return chunkrun.run(
        tone, chunk_s=2.0, overlap_s=0.25, context_s=0.25, work=tmp_path_factory.mktemp("w")
    )


def test_no_gap_or_duplicate_frame_and_last_short_chunk(result):
    r, fr = result["report"], result["report"]["difference"]["frames"]
    assert r["params"]["chunks"] == 2  # 3.3 s: 2.0 s core plus a short last chunk
    assert fr["missing"] == fr["extra"] == fr["duplicate"] == 0
    assert fr["chunked"] == fr["whole"]
    ch = result["log"]["songs"][0]["chunks"]
    assert ch[0]["end_s"] == ch[1]["start_s"] and ch[1]["end_s"] == pytest.approx(3.3)


def test_note_across_boundary_found_once(result):
    nt = result["report"]["difference"]["notes"]
    assert nt["whole"] == nt["chunked"] == 2
    assert nt["boundary"]["matched"] == 1 and nt["interior"]["matched"] == 1
    assert nt["boundary"]["whole_only"] == nt["boundary"]["chunked_only"] == 0


def test_centre_samples_identical_and_boundary_separate(result):
    s = result["report"]["difference"]["samples"]
    assert s["interior"]["max_abs"] < 1e-9 and s["boundary"]["max_abs"] < 1e-9
    assert s["boundary"]["n"] > 0 and s["interior"]["n"] > s["boundary"]["n"]


def test_mask_variant_differs_only_with_reported_numbers(tone, tmp_path):
    r = chunkrun.run(tone, 2.0, 0.25, 0.25, variant="mask", work=tmp_path)["report"]
    assert r["difference"]["samples"]["boundary"]["n"] > 0
    assert r["difference"]["frames"]["missing"] == 0


def test_silence(tmp_path):
    x = np.zeros((2, 3 * chunkrun.RATE))
    r = chunkrun.run(x, 1.0, 0.0, 0.0, work=tmp_path)["report"]["difference"]
    assert r["notes"]["whole"] == r["notes"]["chunked"] == 0
    assert r["frames"]["missing"] == 0 and r["samples"]["interior"]["max_abs"] == 0


def test_song_shorter_than_one_chunk(tmp_path):
    x = chunkrun.synth_song([(0.1, 0.6, 62)], 1.0)
    out = chunkrun.run(x, 5.0, 0.5, 0.5, work=tmp_path)
    assert out["report"]["params"]["chunks"] == 1
    assert out["report"]["difference"]["frames"]["missing"] == 0
    assert out["report"]["difference"]["notes"]["boundary"]["matched"] == 0
    assert len(out["log"]["songs"][0]["chunks"]) == 1


def test_too_short_song_is_an_error():
    with pytest.raises(chunkrun.ChunkError):
        chunkrun.run(np.ones((2, 100)))


def test_plan_tiles_and_windows():
    cores = chunkrun.plan(10_000, 4096, 512, 256)
    assert [(c["a"], c["b"]) for c in cores] == [(0, 4096), (4096, 8192), (8192, 10_000)]
    assert cores[1]["ws"] == 4096 - 256 - 256 and cores[-1]["we"] == 10_000


def test_lead_hand_computed_and_log_accepted_by_headroom(tone, tmp_path):
    # 2 s cores, cost 1 s each: done at 1, 2 (chunk 2: 2..3); playback starts at t = 1.
    out = chunkrun.run(tone, 2.0, 0.0, 0.0, cost=lambda i, s, e: 1.0, work=tmp_path)
    song = out["log"]["songs"][0]
    ch = song["chunks"]
    assert [(c["started_t"], c["done_t"]) for c in ch] == [(0.0, 1.0), (1.0, 2.0)]
    assert song["playback"][0] == {"t": 1.0, "event": "start", "pos_s": 0}
    ps = headroom.parse_chunks(ch, "t")
    c = ch[0]["end_s"]  # the 2 s request snaps up to whole 256-sample hops
    assert headroom.lead_at(ps, 1.5, 0.5) == pytest.approx(c - 0.5)  # chunk 1 not yet done
    assert headroom.lead_at(ps, 2.0, 1.0) == pytest.approx(3.3 - 1.0)  # both done
    rep = headroom.evaluate(out["log"])
    assert rep["data_underruns"] == 0 and rep["verdict"] == "no_verdict"


def test_underrun_case(tone, tmp_path):
    # rtf 2: chunk 0 (c s) done at 2c = play start; chunk 1 reached at 3c, done at 2*3.3
    clock = chunkrun.SimClock()
    out = chunkrun.run(tone, 2.0, 0.0, 0.0, rtf=2.0, clock=clock, work=tmp_path)
    ch = out["log"]["songs"][0]["chunks"]
    c = ch[0]["end_s"]
    assert ch[0]["done_t"] == pytest.approx(2 * c)
    assert ch[1]["done_t"] == pytest.approx(2 * 3.3) and ch[1]["done_t"] > 3 * c
    assert clock.now() == ch[1]["done_t"]
    rep = headroom.evaluate(out["log"])
    assert rep["data_underruns"] == 1 and rep["chunk_rtf_p99"] == pytest.approx(2.0)


def test_cli_writes_under_work_dir_only(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    assert chunkrun.main(["--chunk-s", "3", "--out", str(tmp_path / "o")]) == 0
    assert json.loads((tmp_path / "o" / "report.json").read_text())["schema"] == chunkrun.SCHEMA
    log = json.loads((tmp_path / "o" / "headroom-log.json").read_text())
    assert headroom.evaluate(log)["songs"] == 1
    assert chunkrun.main(["--out", "/nonexistent-elsewhere/x"]) == 1
    assert "output_outside_work" in capsys.readouterr().out
