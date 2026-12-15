# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.chainscore: SP-K6.S of generated songs against the hand-made chart, rules v1 (WP-M4-04)."""

import json

import pytest

from usn import chainscore, codec, corpus, degrade, fixtures, report, scoring, scoring_suite

SEED = fixtures.DEFAULT_SEED


def model():
    return degrade.default_models(SEED, 1)[0]


def test_a_chart_sung_perfectly_earns_the_maximum_and_a_note_free_one_nothing():
    m = model()
    assert chainscore.ratio(m, m) == pytest.approx(1.0, abs=1e-3)
    assert chainscore.ratio(m, m | {"voices": [{**m["voices"][0], "lines": []}]}) == 0.0


def test_octave_is_ignored_but_a_late_or_wrong_note_costs_score():
    m = model()
    octave = degrade.INJECTORS["pitch"](m, 100.0, 1)  # every pitched note moved
    late = degrade.global_offset(m, 400)
    assert chainscore.ratio(m, late) < 0.9
    assert chainscore.ratio(m, octave) < 0.9  # not whole octaves: a different pitch class


def test_rules_v1_forgive_a_short_offset_that_rules_v0_do_not():
    m = model()
    small = degrade.global_offset(m, 60)
    assert chainscore.RULES == "1" == scoring.PRODUCT_RULES
    v1 = chainscore.ratio(m, small)
    track = chainscore.perfect_track(small, 0.01)
    v0 = scoring.score(m, track)["total"] / scoring.PARAMS["max_points"]
    assert v1 == pytest.approx(1.0) and v0 < 0.9


def test_false_positives_count_note_time_outside_the_sung_notes_and_in_gaps():
    ref = [{"onset_s": 10.0, "offset_s": 12.0, "pitch": 60, "kind": "normal"}]
    gen = [
        {"onset_s": 2.0, "offset_s": 3.0, "pitch": 60},  # intro: outside, in a pause
        {"onset_s": 10.0, "offset_s": 11.0, "pitch": 72},  # sung (octave folded)
    ]
    got = chainscore.note_scores(ref, gen, 20.0)
    assert got["outside"] == pytest.approx(0.5)
    assert got["gap"] == pytest.approx(1.0 / (9.0 + 7.5))
    assert got["gap_inner"] is None  # the only pauses are the intro and the outro
    assert got["match"] == pytest.approx(0.5)
    assert got["cover"] == pytest.approx(0.5)
    assert chainscore.note_scores(ref, [], 20.0)["outside"] == 0.0


def test_notes_in_a_pause_between_sung_notes_count_in_gap_inner():
    ref = [
        {"onset_s": 0.0, "offset_s": 2.0, "pitch": 60, "kind": "normal"},
        {"onset_s": 12.0, "offset_s": 14.0, "pitch": 60, "kind": "normal"},
    ]
    gen = [{"onset_s": 6.0, "offset_s": 8.0, "pitch": 60}]  # a solo played as notes
    got = chainscore.note_scores(ref, gen, 14.5)
    assert got["gap_inner"] == pytest.approx(
        2.0 / 9.0
    )  # pause 2.5..11.5: reference gap less the margin
    assert got["gap"] == got["gap_inner"] and got["cover"] == 0.0


def test_the_follows_verdict_names_the_metric_with_the_larger_rank_correlation():
    rows = [
        {"ratio": r, "k2": k2, "onset_f": f, "k3i": 10.0 + i, "id": str(i), "arm": "a"}
        for i, (r, k2, f) in enumerate(
            [(0.2, 0.9, 0.1), (0.4, 0.1, 0.2), (0.6, 0.5, 0.3), (0.8, 0.3, 0.4), (0.9, 0.7, 0.5)]
        )
    ]
    out = chainscore.follows(rows)
    assert out["follows"] == "k3_onset_f"
    assert out["rho_k3_onset_f"]["rho"] == pytest.approx(1.0)
    assert out["rho_neg_k3_i"]["rho"] == pytest.approx(-1.0)


@pytest.fixture(scope="module")
def done(tmp_path_factory):
    """Three songs; DS-DEV holds two. The `chain` arm re-sings the chart, `gated` is 400 ms late
    for song 0 and failed for song 1."""
    tmp = tmp_path_factory.mktemp("chainscore")
    root, wd, splits = tmp / "corpus", tmp / "work", tmp / "splits"
    models = degrade.default_models(SEED, 3)
    for i, m in enumerate(models):
        (root / f"song{i}").mkdir(parents=True)
        (root / f"song{i}" / "song.txt").write_bytes(codec.write(m))
    recs = corpus.build_manifest(root)
    (wd / "manifests").mkdir(parents=True)
    manifest = wd / "manifests" / "m.jsonl"
    manifest.write_text(corpus.manifest_lines(recs), encoding="utf-8")
    _, sha = corpus.load_manifest(manifest)
    ids = [r["id"] for r in recs]
    splits.mkdir()
    split = {"manifest_sha256": sha, "dev_ids": ids[:2], "ho_ids": ids[2:]}
    (splits / "split-v1.json").write_text(json.dumps(split))
    (splits / "gate-c-v1.json").write_text("{}")
    from usn import work

    gen = work.new_run(wd, "gen", ["fake"])
    (gen / "songs").mkdir()
    by_text = {r["txt"]: r for r in recs}
    rows = []
    for rec in recs[:2]:
        i = int(rec["txt"].split("/")[0].removeprefix("song"))
        src = models[i]
        (gen / "songs" / f"{rec['id']}.chain.txt").write_bytes(codec.write(src))
        # the reference contour of the chain arm (WP-M4-06): the song sung perfectly
        _, truth = fixtures.synth(src | {"voices": src["voices"][:1]}, "perfect", audio=False)
        contour = scoring_suite.as_contour(scoring_suite.render_track(truth, frame_s=0.01))
        (gen / "songs" / f"{rec['id']}.chain.contour.json").write_text(json.dumps(contour))
        row = {"id": rec["id"], "language": rec["language"], "duration_s": 60.0, "arms": {
            "chain": {"status": "ok"}, "gated": {"status": "ok"}}}  # fmt: skip
        if i == 0:
            late = degrade.global_offset(src, 400)
            (gen / "songs" / f"{rec['id']}.gated.txt").write_bytes(codec.write(late))
        else:
            row["arms"]["gated"] = {"status": "error", "reason": "SongError: NO_NOTES"}
        rows.append(row)
    assert by_text
    (gen / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    chain = {"arms": ["chain", "gated"], "separation": "0" * 8, "order_seed": "s", "pipeline": "p"}
    (gen / "chain.json").write_text(json.dumps(chain))
    res = chainscore.run(wd, root, "t1", "gen", "v1", manifest, splits, jobs=2)
    return wd, ids, res


def test_run_scores_dev_only_and_counts_a_failed_arm_as_failure(done):
    wd, ids, res = done
    text = (wd / "runs" / "t1" / "results.jsonl").read_text()
    assert ids[2] not in text and res["rows"] == 3
    out = chainscore.build(wd, "t1")
    chain, gated = out["arms"]["chain"], out["arms"]["gated"]
    assert chain["sp_k6_s"]["median"] == pytest.approx(1.0, abs=1e-3)
    assert chain["sp_k6_s"]["share_at_or_above_margin"] == 1
    assert chain["sp_k6_s_metrics_md_form"]["median"] == pytest.approx(1.0, abs=1e-3)
    assert gated["sp_k6_s_metrics_md_form"]["median"] < 0.9
    # SP-K6.S:c: the chart sung perfectly, the generated contour is that song: the ceiling
    c = chain["sp_k6_s_c"]
    assert c["median"] == pytest.approx(1.0, abs=1e-3) and c["n"] == 2
    assert c["unvoiced_reference_share"]["mean"] == pytest.approx(0.0, abs=1e-6)
    assert c["minus_notes_form"]["mean"] == pytest.approx(0.0, abs=1e-3)
    assert "sp_k6_s_c" not in gated  # no contour of that arm: no claim
    assert chain["oracle"]["min"] == pytest.approx(1.0, abs=1e-3)
    assert chain["oracle"]["songs_below_0_99"] == 0
    assert chain["sp_k6_s_over_oracle"]["median"] == pytest.approx(1.0, abs=1e-3)
    assert gated["songs_prepared"] == 1 and gated["songs_failed"] == 1
    assert gated["failures"] == {"SongError: NO_NOTES": 1}
    assert gated["sp_k6_s"]["median"] < 0.9
    assert gated["sp_k6_s_failures_as_zero"]["median"] < gated["sp_k6_s"]["median"]


def test_report_recomputes_byte_for_byte_and_carries_no_song_id(done):
    wd, ids, _ = done
    a = report.canonical(chainscore.build(wd, "t1"))
    assert a == report.canonical(chainscore.build(wd, "t1"))
    assert not any(i in a for i in ids)
    out = json.loads(a)
    assert out["stamps"]["methods"]["scoring"] == "usn.scoring-rules/1"
    assert out["stamps"]["split_version"] == "split-v1" and out["rules"] == "1"
    assert out["arms"]["chain"]["false_positives"]["all"]["n"] == 2


def test_a_generation_run_with_a_held_out_song_is_refused(done):
    wd, ids, _ = done
    gdir = wd / "runs" / "gen"
    rows = (gdir / "rows.jsonl").read_text()
    bad = rows.replace(ids[0], ids[2])
    (gdir / "rows.jsonl").write_text(bad)
    try:
        with pytest.raises(ValueError, match="outside DS-DEV"):
            chainscore.run(wd, wd.parent / "corpus", "t2", "gen", "v1",
                           wd / "manifests" / "m.jsonl", wd.parent / "splits", jobs=1)  # fmt: skip
    finally:
        (gdir / "rows.jsonl").write_text(rows)


def test_the_contour_form_drops_with_a_contour_off_the_chart_and_counts_unvoiced_ticks(tmp_path):
    m = model()
    one = m | {"voices": m["voices"][:1]}
    track = chainscore.perfect_track(one, 0.01)
    total = scoring.score(one, track, rules="1")["total"]
    _, truth = fixtures.synth(one, "perfect", audio=False)

    def write(shift, **kw):
        _, t = fixtures.synth(one, "perfect", transpose=shift, audio=False)
        path = tmp_path / f"c{shift}{len(kw)}.json"
        track_c = scoring_suite.as_contour(scoring_suite.render_track(t, frame_s=0.01, **kw))
        path.write_text(json.dumps(track_c))
        return path

    on, _, none = chainscore.ratio_contour(track, total, one, write(0))
    assert on == pytest.approx(1.0, abs=1e-3) and none == 0.0
    off, _, _ = chainscore.ratio_contour(track, total, one, write(5))
    assert off < 0.1  # the contour is five semitones from the chart: not sung there
    first = truth["notes"][0]["index"]
    gap, _, share = chainscore.ratio_contour(
        track, total, one, write(0, mute=lambda n: n["index"] == first)
    )
    assert gap == pytest.approx(1.0, abs=1e-3) and 0.0 < share < 1.0  # left out, never penalised
