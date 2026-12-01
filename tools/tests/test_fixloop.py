# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.fixloop: correction and re-import round trip (SP-A4.3, SP-A4.4, KPI-G20 tooling part)."""

import copy
import json

import pytest

from usn import autoplay, correct, degrade, fixloop, fixtures

SEED = fixtures.DEFAULT_SEED
CLEAN = degrade.default_models(SEED, 1)[0]
CASES = [("offset", 200), ("pitch", 60), ("jitter", 25), ("tempo", 1.25)]


def make(name, level, clean=CLEAN):
    return fixloop.prepare(clean, name, level, SEED)


@pytest.mark.parametrize(("name", "level"), CASES)
def test_round_trip_improves_and_counts_manual(name, level):
    prep = make(name, level)
    r0 = prep["record"]
    assert r0["score_before"] < r0["score_clean"] and r0["manual_intervention"] is False
    model, rec = fixloop.fix(prep, *fixloop.fix_for(prep))
    assert rec["score_after"] > rec["score_before"]
    assert rec["score_after"] >= 0.9 * rec["score_clean"]
    assert rec["manual_intervention"] is True and sum(rec["changes"].values()) > 0
    assert prep["record"] == r0  # input record untouched


@pytest.mark.parametrize(("name", "level"), CASES)
def test_undo_restores_bytes_and_record(name, level):
    prep = make(name, level)
    base, record = prep["base"], copy.deepcopy(prep["record"])
    fixloop.fix(prep, *fixloop.fix_for(prep))
    out_base, out_record = fixloop.undo(prep)
    assert out_base == base and out_record == record
    assert out_record["manual_intervention"] is False and out_record["score_after"] is None


def test_corrected_song_never_counts_as_automatic():
    prep = make("offset", 200)
    _, rec = fixloop.fix(prep, *fixloop.fix_for(prep))
    out = autoplay.compute(fixloop.autoplay_line(rec))["variants"]["V0"]
    assert out["lists"]["manual"] == ["synthetic-1"] and out["all"]["total"]["k"] == 0
    same = autoplay.compute(fixloop.autoplay_line({**rec, "manual_intervention": False}))
    assert same["variants"]["V0"]["all"]["total"]["k"] == 1  # only the flag keeps it out


def test_reimport_without_change_is_a_correction():
    prep = make("pitch", 60)
    same = correct.export(json.loads(prep["base"]))
    model, rec = fixloop.fix(prep, "import", edited=same)
    assert rec["manual_intervention"] is True
    assert rec["changes"] == {"notes": 0, "syllables": 0, "timing": 0}
    assert rec["score_after"] == rec["score_before"]


def snapshot(prep):
    return copy.deepcopy(prep)


def test_rejected_stale_base():
    prep, before = make("offset", 200), None
    before = snapshot(prep)
    stale = json.loads(prep["base"])
    stale["provenance"]["stamp"] = "other"
    with pytest.raises(correct.CorrectionError, match="IDENTITY"):
        fixloop.fix(prep, "offset", -0.2, base=json.dumps(stale).encode())
    assert prep == before


def test_rejected_codec_warning():
    prep = make("pitch", 60)
    before = snapshot(prep)
    with pytest.raises(correct.CorrectionError, match="CODEC"):
        fixloop.fix(prep, "import", edited=b"#TITLE:x\n: 0 2 0 la\nnot a line\n")
    assert prep == before


def test_rejected_notes_outside_song():
    clean = copy.deepcopy(CLEAN)
    clean["timing"]["end_s"] = (
        max(
            n["start_s"] + n["duration_s"]
            for v in clean["voices"]
            for ln in v["lines"]
            for n in ln["notes"]
        )
        + 0.1
    )
    prep = make("pitch", 60, clean)
    before = snapshot(prep)
    with pytest.raises(correct.CorrectionError, match="PAST-END"):
        fixloop.fix(prep, "offset", 5.0)
    with pytest.raises(correct.CorrectionError, match="NEGATIVE-TIME"):
        fixloop.fix(prep, "offset", -50.0)
    assert prep == before


def test_unknown_operation_and_injector():
    prep = make("offset", 200)
    with pytest.raises(correct.CorrectionError, match="OPERATION"):
        fixloop.fix(prep, "shift")
    with pytest.raises(correct.CorrectionError, match="INJECTOR"):
        fixloop.inject(CLEAN, "bogus", 1)


def test_cli_writes_under_work_dir_only(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    assert fixloop.main(["offset", "200", str(tmp_path / "rec.json")]) == 0
    rec = json.loads((tmp_path / "rec.json").read_text())
    assert rec["manual_intervention"] is True and rec["autoplay"]["manual"] == ["synthetic-1"]
    assert fixloop.main(["offset", "200", str(tmp_path / "rec.json")]) == 1  # exists
    assert fixloop.main(["offset", "200", "/nonexistent-outside/rec.json"]) == 1
    assert "RC-COR-OUTPUT-PATH" in capsys.readouterr().err
