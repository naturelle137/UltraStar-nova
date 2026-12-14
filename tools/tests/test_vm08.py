# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.vm08 on generated DS-FIX songs in a throwaway corpus (WP-M1-40)."""

import json

import pytest

from usn import codec, corpus, degrade, fixtures, report, vm08

SEED = fixtures.DEFAULT_SEED


def test_synth_without_audio_has_the_same_truth():
    model = degrade.default_models(SEED, 1)[0]
    buf, truth = fixtures.synth(model, "perfect")
    none, same = fixtures.synth(model, "perfect", audio=False)
    assert buf and none == [] and same == truth


def test_crossing_interpolates_and_reports_unreached():
    points = [(0, 1.0, 1.0), (10, 0.9, 0.92), (20, 0.8, 0.82)]
    c = vm08.crossing(points, 0.90)
    assert c["reached"] and c["level"] == pytest.approx(12) and c["kpi"] == pytest.approx(0.88)
    assert vm08.crossing(points, 0.5) == {"reached": False, "level": 20, "kpi": 0.8}


@pytest.fixture(scope="module")
def done(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("vm08")
    root, wd, splits = tmp / "corpus", tmp / "work", tmp / "splits"
    for i, model in enumerate(degrade.default_models(SEED, 3)):
        d = root / f"song{i}"
        d.mkdir(parents=True)
        (d / "song.txt").write_bytes(codec.write(model))
    recs = corpus.build_manifest(root)
    (wd / "manifests").mkdir(parents=True)
    manifest = wd / "manifests" / "m.jsonl"
    manifest.write_text(corpus.manifest_lines(recs), encoding="utf-8")
    splits.mkdir()
    _, sha = corpus.load_manifest(manifest)
    ids = [r["id"] for r in recs]
    split = {"manifest_sha256": sha, "dev_ids": ids[:2], "ho_ids": ids[2:]}
    (splits / "split-v1.json").write_text(json.dumps(split))
    (splits / "gate-c-v1.json").write_text("{}")
    res = vm08.run(wd, root, "t1", "v1", manifest, splits, jobs=2)
    assert res["songs_split"] == res["songs_scored"] == 2
    vm08.run(wd, root, "t2", "v1", manifest, splits, jobs=2, rules="1")
    return wd, ids


def test_run_reads_dev_only(done):
    wd, ids = done
    text = (wd / "runs" / "t1" / "results.jsonl").read_text()
    assert ids[0] in text and ids[2] not in text


def test_report_recomputes_byte_for_byte_and_carries_no_song_id(done):
    wd, ids = done
    a = report.canonical(vm08.build(wd, "t1", 50))
    assert a == report.canonical(vm08.build(wd, "t1", 50))
    assert not any(i in a for i in ids)
    out = json.loads(a)
    pitch = out["injectors"]["pitch"]
    assert pitch["curve"][0]["ratio_median"] == 1 and pitch["curve"][0]["kpi_mean"] == 1
    assert pitch["candidates"]["F"]["reached"]
    lyrics = out["injectors"]["shift"]
    assert {c["ratio_median"] for c in lyrics["curve"]} == {1}  # rules v0 ignore text
    assert not lyrics["candidates"]["F"]["reached"]


def test_rules_switch_is_stamped_and_v0_report_has_no_rules_field(done):
    wd, _ = done
    v0, v1 = vm08.build(wd, "t1", 10), vm08.build(wd, "t2", 10)
    assert "rules" not in v0 and v0["stamps"]["methods"]["scoring"] == "usn.scoring-rules/0"
    assert v1["rules"] == "1" and v1["stamps"]["methods"]["scoring"] == "usn.scoring-rules/1"
    assert v1["injectors"]["pitch"]["curve"][0]["ratio_median"] == 1
    assert v1["joint"].keys() == v0["joint"].keys()


def test_report_covers_every_kpi_g16_stratum(done):
    wd, _ = done
    out = vm08.build(wd, "t1", 10)
    assert set(vm08.STRATA) == set(corpus.SPLIT_DIMS)
    for entry in out["injectors"].values():
        assert set(entry["strata"]) == set(corpus.SPLIT_DIMS)
        for classes in entry["strata"].values():  # no song is dropped from any dimension
            assert sum(c["n"] for c in classes.values()) == 2


def test_small_strata_are_merged_into_other_and_listed():
    classes = ["a"] * 10 + ["b"] * 3 + ["other"] * 2
    strata = {str(i): dict.fromkeys(vm08.STRATA, c) for i, c in enumerate(classes)}
    labels, merged = vm08.merge_small(strata)
    assert sorted(labels["genre"].values()) == ["a"] * 10 + ["other"] * 5
    assert merged["genre"] == {"b": 3}


def test_changed_results_are_refused(done):
    wd, _ = done
    vm08.build(wd, "t1", 10)
    p = wd / "runs" / "t1" / "results.jsonl"
    old = p.read_text()
    p.write_text(old + "\n")
    with pytest.raises(ValueError, match="changed"):
        vm08.build(wd, "t1", 10)
    p.write_text(old)
