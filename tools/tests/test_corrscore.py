# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.corrscore: scoring identity keeps corrected and uncorrected highscores apart."""

import copy

import pytest

from usn import correct, corrscore, degrade, fixtures
from usn.corrscore import VersionedScores, identity

AUDIO = b"RIFF-audio"
BASE = degrade.default_models(fixtures.DEFAULT_SEED, 1)[0]


def entry(i, **kw):
    f = dict(
        performance_id=f"p{i}",
        player="Ann",
        score=5000,
        rule_version="0",
        excluded_share=0,
        timestamp=1000 + i,
    )
    return {**f, **kw}


def test_identity_is_hex_and_stable():
    a = identity(AUDIO, BASE)
    assert len(a) == 64 and a == identity(AUDIO, copy.deepcopy(BASE))
    assert a != identity(AUDIO + b"x", BASE)


@pytest.mark.parametrize(("op", "value"), [("offset", 0.1), ("gap", 0.2), ("tempo", 1.25)])
def test_adjustments_change_identity(op, value):
    assert identity(AUDIO, correct.adjust(BASE, op, value)) != identity(AUDIO, BASE)


def test_note_edits_change_identity():
    for key, val in (("pitch", 99), ("kind", "golden"), ("start_s", 9.0), ("duration_s", 3.0)):
        m = copy.deepcopy(BASE)
        m["voices"][0]["lines"][0]["notes"][0][key] = val
        assert identity(AUDIO, m) != identity(AUDIO, BASE), key


def test_metadata_edits_keep_identity():
    m = copy.deepcopy(BASE)
    m["metadata"]["title"], m["metadata"]["artist"] = "Other", "Someone"
    m["media"]["cover"] = "c.jpg"
    m["voices"][0]["lines"][0]["notes"][0]["text"] = "zz"
    assert identity(AUDIO, m) == identity(AUDIO, BASE)


def test_export_reimport_keeps_identity():
    assert identity(AUDIO, correct.imported(correct.export(BASE))) == identity(AUDIO, BASE)


def test_scores_kept_apart_and_undo(tmp_path):
    vs = VersionedScores(tmp_path / "s.json", ("0", "1"))
    fixed = correct.adjust(BASE, "offset", 0.1)
    assert vs.submit(AUDIO, BASE, **entry(1, score=9000)).code == "STORED"
    assert vs.submit(AUDIO, fixed, **entry(2, score=100)).code == "STORED"
    assert vs.submit(AUDIO, BASE, **entry(3, score=10, rule_version="1")).code == "STORED"
    assert [e.performance_id for e in vs.ranking(AUDIO, fixed, "0")] == ["p2"]
    assert vs.personal_best(AUDIO, fixed, "Ann", "0").score == 100
    assert [e.performance_id for e in vs.ranking(AUDIO, BASE, "0")] == ["p1"]  # undo: scores back
    assert [e.performance_id for e in vs.ranking(AUDIO, BASE, "1")] == ["p3"]
    other = vs.other_versions(AUDIO, fixed)
    assert [e.performance_id for es in other.values() for e in es] == ["p1", "p3"]
    assert vs.other_versions(b"other", BASE) == {}
    again = VersionedScores(tmp_path / "s.json", ("0", "1"))  # restart keeps everything
    assert len(again.store.entries) == 3 and again.other_versions(AUDIO, BASE)


def test_damaged_sidecar_raises(tmp_path):
    (tmp_path / "s.json.versions").write_text("{")
    with pytest.raises(corrscore.StoreError):
        VersionedScores(tmp_path / "s.json")


@pytest.mark.parametrize("seed", range(10))
def test_brute_force_reference(seed, tmp_path):
    assert corrscore.check_sequences(seed, 60, tmp_path) >= 1


def test_main(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    assert corrscore.main() == 0
    assert "ok" in capsys.readouterr().out
