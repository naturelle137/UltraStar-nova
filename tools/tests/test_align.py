# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Known-answer tests for usn.align (SP-A3.1, DR-EX09) on synthetic notes."""

import json
import time

from usn import align, metrics

LINES = [["a", "b", "c"], ["d", "e"], ["f", "g", "h"], ["i", "j"]]


def song(lines=LINES, step=0.5, pause=1.5):
    """Notes one per syllable, step apart, `pause` extra seconds between lines."""
    ref, t = [], 0.0
    for li, line in enumerate(lines):
        for si, _ in enumerate(line):
            ref.append({"onset_s": t, "offset_s": t + step - 0.1, "line": li, "syllable": si})
            t += step
        t += pause
    return ref


def run(notes, lines=LINES):
    return align.align(lines, notes)


def k4(ref, out):
    return metrics.sp_k4_song(ref, out["aligned"])


def test_exact_is_perfect():
    ref = song()
    out = run(ref)
    r = k4(ref, out)
    assert r["syllable_share"] == 1.0 and r["line_share"] == 1.0
    assert [s["note"] for s in out["syllables"]] == list(range(10))
    assert out["flags"] == [] and out["invalid_notes"] == 0
    assert out["aligned"][3]["text"] == "d" and out["aligned"][3]["line"] == 1


def test_extra_stray_notes():
    ref = song()
    stray = [{"onset_s": 2.0, "offset_s": 2.05}, {"onset_s": 7.2, "offset_s": 7.25}]
    out = run(sorted(ref + stray, key=lambda n: n["onset_s"]))
    assert k4(ref, out)["syllable_share"] == 1.0
    assert "notes_exceed_syllables" in out["flags"]


def test_missing_notes_leave_unplaced_with_flag():
    ref = song()
    for gone in (1, 4, 7):
        notes = [n for k, n in enumerate(ref) if k != gone]
        out = run(notes)
        assert out["aligned"][gone] is None
        assert out["syllables"][gone]["flags"] == ["no_evidence"]
        assert sum(a is None for a in out["aligned"]) == 1
        assert k4(ref, out)["syllable_share"] == 0.9
        assert "syllables_exceed_notes" in out["flags"]


def test_melisma_continuation_notes_skipped():
    ref = song()
    # syllable 1 held over two contiguous notes
    first = ref[1] | {"offset_s": 0.7}
    extra = {"onset_s": 0.7, "offset_s": ref[1]["offset_s"]}
    notes = ref[:1] + [first, extra] + ref[2:]
    out = run(notes)
    assert k4(ref, out)["syllable_share"] == 1.0
    assert out["syllables"][1]["note"] == 1 and out["syllables"][2]["note"] == 3


def test_instrumental_gap():
    ref = song(pause=30.0)
    out = run(ref)
    assert k4(ref, out)["syllable_share"] == 1.0


def test_line_count_differs_from_note_groups():
    ref = song()
    for n in ref:  # note groups of the caller: all in one group, ignored
        n["line"] = 0
    out = run(ref)
    assert k4(ref, out)["line_share"] == 1.0


def test_k4_does_not_increase_with_deletions():
    ref = song()
    order = [4, 1, 7, 2, 8, 5, 0, 9, 3, 6]
    shares = []
    for d in range(len(order) + 1):
        gone = set(order[:d])
        out = run([n for k, n in enumerate(ref) if k not in gone])
        shares.append(k4(ref, out)["syllable_share"])
    assert shares[0] == 1.0 and shares[-1] == 0.0
    assert all(b <= a for a, b in zip(shares, shares[1:], strict=False))


def test_edges_and_determinism():
    assert run([])["flags"] == ["no_notes"] and all(a is None for a in run([])["aligned"])
    assert run(song(), lines=[])["flags"] == ["no_lyrics"]
    bad = song() + [{"onset_s": 50.0, "offset_s": 50.0}]
    assert run(bad)["invalid_notes"] == 1
    assert run(song()) == run(list(reversed(song())))


def test_runtime_five_minute_song():
    lines = [[f"s{i}{k}" for k in range(4)] for i in range(225)]  # 900 syllables
    ref = song(lines, step=0.25, pause=0.3)  # about 5 minutes
    notes = ref + [
        {"onset_s": n["onset_s"] - 0.2, "offset_s": n["onset_s"] - 0.15} for n in ref[8::40]
    ]
    t0 = time.perf_counter()
    out = run(sorted(notes, key=lambda n: n["onset_s"]), lines)
    elapsed = time.perf_counter() - t0
    assert ref[-1]["offset_s"] > 280
    assert k4(ref, out)["syllable_share"] > 0.9
    assert elapsed < 30.0  # stated bound; typically a few seconds on the dev PC


def test_cli(tmp_path, capsys):
    p = tmp_path / "in.json"
    p.write_text(json.dumps({"lines": [{"syllables": ["a", "b"]}], "notes": song([["a", "b"]])}))
    assert align.main([str(p)]) == 0
    assert json.loads(capsys.readouterr().out)["schema"] == "usn.align-out/0"
    assert align.main([str(tmp_path / "missing.json")]) == 1
