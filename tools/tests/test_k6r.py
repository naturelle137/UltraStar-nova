# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.k6r: SP-K6.R runner on synthetic takes (DS-REC-R style) of DS-DEV songs (WP-M4-10)."""

import json

import pytest

from usn import codec, degrade, fixtures, k6r, scoring, scoring_suite

SEED = fixtures.DEFAULT_SEED
START = 2.3


def _frames(model, family, level=None):
    _, truth = fixtures.synth(model, family, level=level, audio=False)
    trk = scoring_suite.render_track(truth, frame_s=0.01)
    return [
        {"t_s": t + START, "f0_hz": f, "confidence": c}
        for t, f, c in trk["frames"]
        if f is not None
    ]


def _setup(tmp_path, auto_shift_ms=0, flag=None):
    models = degrade.default_models(SEED, 2)
    base = tmp_path / "ds-rec-i"
    (base / "takes" / "S1").mkdir(parents=True)
    songs, takes, frames = {}, [], {}
    for i, m in enumerate(models):
        sid = f"{i:02x}" * 32
        m = m | {"voices": m["voices"][:1]}
        (tmp_path / f"c{i}.txt").write_bytes(codec.write(m))
        auto = degrade.global_offset(m, auto_shift_ms) if auto_shift_ms else m
        (tmp_path / f"a{i}.txt").write_bytes(codec.write(auto))
        songs[sid] = {
            "classic_txt": str(tmp_path / f"c{i}.txt"),
            "auto_txt": str(tmp_path / f"a{i}.txt"),
        }
        for n, (fam, lvl) in enumerate([("perfect", None), ("detune", 30)], 1):
            name = f"takes/S1/{i}-{n}.wav"
            frames[str(base / name)] = _frames(m, fam, lvl)
            t = {
                "file": name,
                "singer": "S1",
                "song_id": sid,
                "song_start_s": START,
                "count_in_s": 2.0,
                "take": n,
                "kind": "normal",
            }
            if flag == name:
                t["bleed_suspect"] = True
            takes.append(t)
    (base / "takes.json").write_text(json.dumps({"takes": takes}))
    return songs, frames


def _run(tmp_path, songs, frames, verdicts=None):
    return k6r.run(tmp_path, songs, verdicts or {}, track_fn=lambda p: {"frames": frames[str(p)]})


def test_perfect_auto_data_gives_zero_delta_and_take_difference_is_sigma(tmp_path):
    songs, frames = _setup(tmp_path)
    rows, rep = _run(tmp_path, songs, frames)
    assert len(rows) == 4 and rep["verdict"] is None
    assert all(abs(r["notes"] - r["classic"]) < 1e-6 for r in rows)
    assert rep["modes"]["notes"]["sp_k6_r"]["bias"] == pytest.approx(0.0, abs=1e-6)
    take1 = [r for r in rows if r["take"] == 1]
    assert all(r["classic"] > 95 for r in take1)
    pooled = rep["sigma_rho_take"]["pooled"]
    assert pooled["n"] == 2 and pooled["sigma_take"] is not None
    assert not rep["judged"]["F"] and rep["modes"]["notes"]["sp_k6_r"]["f_holds"] is None


def test_late_auto_data_scores_below_classic(tmp_path):
    songs, frames = _setup(tmp_path, auto_shift_ms=500)
    rows, rep = _run(tmp_path, songs, frames)
    assert all(r["notes"] < r["classic"] - 5 for r in rows)
    assert rep["modes"]["notes"]["sp_k6_r"]["bias"] < -5


def test_take_time_is_shifted_to_song_time(tmp_path):
    songs, frames = _setup(tmp_path)
    rows, _ = _run(tmp_path, songs, frames)
    wrong = {p: [f | {"t_s": f["t_s"] + 1.0} for f in fr] for p, fr in frames.items()}
    bad, _ = _run(tmp_path, songs, wrong)
    assert max(r["classic"] for r in bad) < min(r["classic"] for r in rows if r["take"] == 1)


def test_flagged_take_needs_a_verdict_and_excluded_takes_are_listed(tmp_path):
    songs, frames = _setup(tmp_path, flag="takes/S1/0-2.wav")
    with pytest.raises(k6r.K6rError, match="no verdict"):
        _run(tmp_path, songs, frames)
    rows, rep = _run(tmp_path, songs, frames, {"takes/S1/0-2.wav": "bleed: accompaniment stem"})
    assert len(rows) == 3
    assert rep["excluded"] == {"count": 1, "reasons": {"bleed: accompaniment stem": 1}}
    assert rep["sigma_rho_take"]["pooled"]["n"] == 1  # one complete pair left
    assert (tmp_path / "ds-rec-i" / "takes" / "S1" / "0-2.wav").exists() is False  # never touched
    assert rep["sigma_rho_take"]["pooled"]["sigma_take"] is None


def test_clean_verdict_keeps_a_flagged_take(tmp_path):
    songs, frames = _setup(tmp_path, flag="takes/S1/0-2.wav")
    rows, rep = _run(tmp_path, songs, frames, {"takes/S1/0-2.wav": None})
    assert len(rows) == 4 and rep["excluded"]["count"] == 0


def test_sigma_and_rho_from_take_pairs():
    r = k6r.sigma_rho([(90.0, 88.0), (70.0, 73.0), (50.0, 50.0)])
    assert r["n"] == 3 and r["rho_take"] == pytest.approx(1.0)
    assert r["sigma_take"] == pytest.approx(2.5166, abs=1e-3)
    assert k6r.sigma_rho([(1.0, 2.0)])["sigma_take"] is None


def test_false_positives_count_generated_notes_where_the_take_is_silent():
    times = [i * 0.05 for i in range(181)]  # sung 0..9 s
    track = (times, [220.0] * len(times), [1.0] * len(times))
    notes = [{"onset_s": 1.0, "offset_s": 3.0, "pitch": 60}]
    inside = k6r.false_positives(notes, [], track, 40.0)
    assert inside["outside"] == pytest.approx(0.0)
    far = [{"onset_s": 20.0, "offset_s": 25.0, "pitch": 60}]
    out = k6r.false_positives(
        notes + far,
        [
            {"t_s": 22.0, "f0_hz": 200.0, "confidence": 1.0},
            {"t_s": 5.0, "f0_hz": 200.0, "confidence": 1.0},
        ],
        track,
        40.0,
    )
    assert out["outside"] == pytest.approx(5 / 7)
    assert out["contour_outside"] == pytest.approx(0.5)
    assert out["gap"] is not None and out["gap"] > 0.0


def test_cli_writes_report_without_titles_or_paths(tmp_path, monkeypatch):
    songs, frames = _setup(tmp_path)
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    monkeypatch.setattr("usn.reftrack.track", lambda p: {"frames": frames[str(p)]})
    (tmp_path / "songs.json").write_text(json.dumps(songs))
    (tmp_path / "v.json").write_text("{}")
    rc = k6r.main(
        [
            "--songs",
            str(tmp_path / "songs.json"),
            "--bleed-verdicts",
            str(tmp_path / "v.json"),
            "--rows-out",
            str(tmp_path / "rows.json"),
            "--report-out",
            str(tmp_path / "rep.json"),
        ]
    )
    assert rc == 0
    text = (tmp_path / "rep.json").read_text()
    assert str(tmp_path) not in text and "0000000000000000000000000000000000" not in text
    assert json.loads(text)["songs"] == ["00000000", "01010101"]


def test_candidate_identity_and_per_song_rows_aggregate(tmp_path):
    assert (k6r.NAME, k6r.VERSION) == ("k6r", "2")  # ledger method k6r@2
    songs, frames = _setup(tmp_path)
    sid = sorted(songs)[0]
    rows, _ = k6r.run(tmp_path, songs, {}, track_fn=lambda p: {"frames": frames[str(p)]}, only=sid)
    assert {r["song"] for r in rows} == {sid}
    rdir = k6r.rows_dir(tmp_path)
    rdir.mkdir()
    for s in songs:
        part, _ = k6r.run(
            tmp_path, songs, {}, track_fn=lambda p: {"frames": frames[str(p)]}, only=s
        )
        (rdir / f"{k6r.song_key(s)}.json").write_text(json.dumps(part))
    rep = k6r.aggregate_dir(tmp_path)
    assert rep["takes_scored"] == 4 and rep["verdict"] is None
    (rdir / f"{k6r.song_key(sid)}.json").unlink()
    with pytest.raises(k6r.K6rError, match="expected"):
        k6r.aggregate_dir(tmp_path)


def test_evaluate_skips_songs_without_takes(tmp_path):
    songs, _ = _setup(tmp_path)
    assert k6r.evaluate({"id": "ff" * 32}, {"work_dir": tmp_path}) is None


def test_contour_mode_reads_the_persisted_contour_format(tmp_path):
    songs, frames = _setup(tmp_path)
    for i, s in enumerate(v for _, v in sorted(songs.items())):
        m = fixtures.load_model(tmp_path / f"a{i}.txt")
        _, truth = fixtures.synth(m, "perfect", audio=False)
        trk = scoring_suite.render_track(truth, frame_s=0.01)
        rows = [[round(t, 4), f, None] for t, f, _ in trk["frames"] if f is not None]
        (tmp_path / f"k{i}.json").write_text(
            json.dumps({"schema": scoring.CONTOUR_SCHEMA, "frames": rows})
        )
        s["auto_contour"] = str(tmp_path / f"k{i}.json")
    rows, rep = _run(tmp_path, songs, frames)
    assert all("contour" in r for r in rows)
    assert all(r["fp"]["contour_outside"] is not None for r in rows)
    assert len(rep["modes"]["contour"]["delta_pct_of_max"]) == 4
