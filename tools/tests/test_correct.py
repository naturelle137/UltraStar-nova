# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from usn import autoplay, codec, correct, songmodel


@pytest.fixture
def base():
    model = codec.parse(
        b"#VERSION:1.0.0\n#TITLE:T\n#AUDIO:a.wav\n#BPM:120\n#GAP:1000\n: 0 2 0 la\n: 4 2 2 la\nE\n"
    ).model
    model["provenance"]["stamp"] = "prep-v1"
    model["timing"]["end_s"] = 3
    return (json.dumps(model, indent=2) + "\n").encode()


def test_operations_identity_and_exact_undo(base, tmp_path, monkeypatch):
    song = b"content"
    model = json.loads(base)
    for op, value, start in [
        ("offset", 0.25, 1.25),
        ("gap", 1.5, 1.5),
        ("tempo", 2, 1),
        ("tempo", 0.5, 1),
    ]:
        c = correct.create(base, song, op, value)
        out = correct.apply(base, song, c)
        assert songmodel.verify_model(out) == []
        assert out["voices"][0]["lines"][0]["notes"][0]["start_s"] == start
        assert c["manual_intervention"] is True
        with pytest.raises(correct.CorrectionError, match="IDENTITY"):
            correct.apply(base, b"other", c)
        other = json.loads(base)
        other["provenance"]["stamp"] = "other"
        with pytest.raises(correct.CorrectionError, match="IDENTITY"):
            correct.apply(json.dumps(other).encode(), song, c)
    record = {
        "song": "s",
        "variant": "V0",
        "stratum": "x",
        "verdict": "playable",
        "artefacts_complete": True,
        "manual_intervention": c["manual_intervention"],
        "sp_k6s": 1,
        "sp_k4_line": None,
    }
    assert autoplay.compute(json.dumps(record) + "\n")["variants"]["V0"]["lists"]["manual"] == ["s"]
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    (tmp_path / "base").write_bytes(base)
    (tmp_path / "song").write_bytes(song)
    (tmp_path / "correction").write_text(json.dumps(c))
    assert (
        correct.main(
            [
                "undo",
                str(tmp_path / "base"),
                str(tmp_path / "song"),
                str(tmp_path / "undo"),
                "--input",
                str(tmp_path / "correction"),
            ]
        )
        == 0
    )
    assert (tmp_path / "undo").read_bytes() == base
    assert model == json.loads(base)


def test_bounds_and_invalid_values(base):
    for op, value, code in [
        ("offset", -2, "NEGATIVE-TIME"),
        ("offset", 3, "PAST-END"),
        ("tempo", 0, "TEMPO"),
        ("tempo", float("nan"), "VALUE"),
    ]:
        with pytest.raises(correct.CorrectionError, match=code):
            correct.create(base, b"song", op, value)


def test_round_trip_and_quantisation(base):
    model = json.loads(base)
    model["provenance"]["origin"] = "auto"
    note = model["voices"][0]["lines"][0]["notes"][0]
    note.update(start_s=1.03, start_beat=None, duration_beat=None, confidence=0.9)
    base = json.dumps(model).encode()
    exported = correct.export(model)
    same = correct.create(base, b"song", "import", edited=exported)
    assert same["changes"] == {"notes": 0, "syllables": 0, "timing": 0}
    edited = exported.replace(b": 0 2 0 la", b": 1 2 3 new")
    changed = correct.create(base, b"song", "import", edited=edited)
    assert changed["changes"] == {"notes": 1, "syllables": 1, "timing": 1}
    assert "new" not in json.dumps(changed["changes"])
    with pytest.raises(correct.CorrectionError, match="CODEC"):
        correct.create(base, b"song", "import", edited=b"invalid")
