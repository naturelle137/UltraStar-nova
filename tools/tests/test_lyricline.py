# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.lyricline: known answers on generated placeholder text."""

import json

from usn import lyricline, metrics


def notes(*spans, conf=None):
    return [{"onset_s": a, "offset_s": b, "pitch": 60, "confidence": conf} for a, b in spans]


def one(syl, nts):
    r, a = lyricline.place_line(0, syl, nts)
    return r, a


def test_equal_counts_map_one_to_one():
    r, a = one(["la", "la"], notes((1, 2), (2, 3)))
    assert (r["level"], r["confidence"], r["reduced"], r["flags"]) == ("syllable", 1.0, False, [])
    assert [(e["text"], e["onset_s"], e["offset_s"]) for e in a] == [("la", 1, 2), ("la", 2, 3)]


def test_melisma_falls_back_to_line_level():
    r, a = one(["la"], notes((1, 2), (2, 3), (3, 4)))
    assert (r["level"], r["onset_s"], r["offset_s"], r["reduced"]) == ("line", 1, 4, True)
    assert r["flags"] == ["melisma"] and r["confidence"] == lyricline.LINE_CONFIDENCE
    assert a == [{"onset_s": 1, "offset_s": 4, "text": "la", "line": 0, "level": "line"}]


def test_more_syllables_than_notes_places_only_line_start():
    r, a = one(["a", "b", "c"], notes((5, 6), (6, 7)))
    assert r["flags"] == ["syllables_exceed_notes"] and r["level"] == "line"
    assert a[0]["onset_s"] == 5 and a[1:] == [None, None]


def test_empty_line_and_line_without_notes_are_not_placed():
    for syl, nts, flag in ((([], notes((1, 2)), "empty_line")), ((["la"], [], "no_notes"))):
        r, a = one(syl, nts)
        assert not r["placed"] and r["onset_s"] is None and r["flags"] == [flag]
        assert a == [None] * len(syl)


def test_invalid_notes_not_placed():
    r, _ = one(["a", "b"], notes((2, 3), (1, 2)))
    assert not r["placed"] and r["flags"] == ["invalid_notes"]
    assert one(["a"], notes((1, 1)))[0]["flags"] == ["invalid_notes"]


def test_confidence_follows_min_note_confidence():
    r, _ = one(["a", "b"], notes((1, 2), (2, 3), conf=0.8))
    assert r["confidence"] == 0.8
    r, _ = one(["a"], notes((1, 2), (2, 3), conf=0.8))
    assert r["confidence"] == lyricline.LINE_CONFIDENCE * 0.8


def test_sp_k4_runs_on_output():
    doc = {
        "lines": [
            {"syllables": ["a", "b"], "notes": notes((1, 2), (2, 3))},
            {"syllables": ["c", "d", "e"], "notes": notes((10, 11), (11, 12))},
            {"syllables": ["f"], "notes": []},
        ]
    }
    out = lyricline.place(doc)
    ref = [
        {"onset_s": t, "offset_s": t + 1, "pitch": 60, "line": ln}
        for ln, ts in enumerate(([1, 2], [10, 11, 12], [20]))
        for t in ts
    ]
    row = metrics.sp_k4_song(ref, out["aligned"])
    assert row["n_syllables"] == 6 and row["n_lines"] == 3
    assert row["syllable_share"] == 3 / 6  # a, b, and line start of "c"
    assert row["line_share"] == 2 / 3


def test_cli(tmp_path, capsys):
    p = tmp_path / "in.json"
    p.write_text(json.dumps({"lines": [{"syllables": ["la"], "notes": notes((0, 1))}]}))
    assert lyricline.main([str(p)]) == 0
    assert json.loads(capsys.readouterr().out)["lines"][0]["level"] == "syllable"
    assert lyricline.main([str(tmp_path / "missing.json")]) == 1
