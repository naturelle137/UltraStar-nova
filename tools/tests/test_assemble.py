# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.assemble: synthetic strand outputs derived from seeded DS-FIX/DS-SYN songs (DR-M05 part)."""

import copy
import json

import pytest

from usn import assemble, codec, fixtures, songmodel

SEED = fixtures.DEFAULT_SEED


def strands(song: fixtures.Song, conf: float | None = 0.9) -> dict:
    """Ideal strand outputs: note events, beat grid and aligned syllables of a fixture song."""
    notes, syls = [], []
    for vi, voice in enumerate(song.voices):
        for n in (n for line in voice for n in line):
            t0, t1 = song.beat_time(n.start), song.beat_time(n.start + n.duration)
            common = {"voice": f"P{vi + 1}", "confidence": conf}
            notes.append({"start_s": t0, "duration_s": t1 - t0, "pitch": 60 + n.pitch,
                          "kind": n.kind, **common})  # fmt: skip
            syls.append({"start_s": t0, "end_s": t1, "text": n.text, **common})
    return {"schema": assemble.SCHEMA, "audio": "x.wav",
            "metadata": {"title": "T", "artist": "A"},
            "beat_grid": {"bpm": song.bpm, "gap_s": song.gap_ms / 1000},
            "notes": notes, "syllables": syls}  # fmt: skip


def codes(res: assemble.Result) -> set[str]:
    return {r.code for r in res.reasons}


def flat(song: fixtures.Song) -> list[list[tuple]]:
    return [[(n.start, n.duration, n.pitch, n.kind, n.text) for ln in v for n in ln]
            for v in song.voices]  # fmt: skip


def parsed(data: bytes) -> list[list[tuple]]:
    res = codec.parse(data)
    assert res.status == "ok", res.reasons
    t = res.model["timing"]
    return [[(round((n["start_s"] - t["gap_s"]) / t["beat_s"]), n["duration_beat"],
              round(n["pitch"] - 60), n["kind"], n["text"])
             for ln in v["lines"] for n in ln["notes"]] for v in res.model["voices"]]  # fmt: skip


@pytest.mark.parametrize("fid", fixtures.VARIANT_CLASSES)
def test_ideal_strands_reproduce_variant_and_pass_kpi16(fid):
    song, _ = fixtures._variant(fid, SEED)
    res = assemble.assemble(strands(song))
    assert res.status == "ok", res.reasons
    assert songmodel.verify_model(res.model) == []
    txt = assemble.export(res)
    assert parsed(txt) == flat(song)
    p = codec.parse(txt)
    assert (p.model["timing"]["bpm"], p.model["timing"]["gap_s"]) == (song.bpm, song.gap_ms / 1000)
    if fid != "sync-song":  # markers spaced beyond the A-2 gap inside one line: not recoverable
        assert [len(v["lines"]) for v in p.model["voices"]] == [len(v) for v in song.voices]
    # KPI-16: parse -> write -> parse stable, write is a fixed point
    assert codec.write(p.model) == txt
    assert codec.parse(codec.write(p.model)).model == p.model


def test_deterministic_and_confidence_kept_out_of_txt():
    song, _ = fixtures._variant("version-modern", SEED)
    data = strands(song, conf=0.8)
    data["notes"][0]["confidence"] = 0.5
    a, b = assemble.assemble(data), assemble.assemble(copy.deepcopy(data))
    assert a.as_dict() == b.as_dict() and assemble.export(a) == assemble.export(b)
    assert a.confidence[0] == {"voice": "P1", "start_s": data["notes"][0]["start_s"],
                               "note": 0.5, "syllable": 0.8, "combined": 0.5}  # fmt: skip
    assert a.model["voices"][0]["lines"][0]["notes"][0]["confidence"] == 0.5
    assert a.model["provenance"]["origin"] == "auto"
    txt = assemble.export(a).decode()
    assert "0.5" not in txt and "0.8" not in txt and "confidence" not in txt.lower()
    assert all(c["note"] is None for c in assemble.assemble(strands(song, conf=None)).confidence)


def test_unordered_input_is_sorted():
    song, _ = fixtures._variant("version-modern", SEED)
    data = strands(song)
    data["notes"].reverse()
    data["syllables"].reverse()
    assert parsed(assemble.export(assemble.assemble(data))) == flat(song)


def test_jitter_within_overlap_still_aligns():
    song, _ = fixtures._variant("version-modern", SEED)
    data = strands(song)
    for s in data["syllables"]:
        s["start_s"] += 0.01
        s["end_s"] += 0.01
    assert parsed(assemble.export(assemble.assemble(data))) == flat(song)


def mutate(fn) -> assemble.Result:
    song, _ = fixtures._variant("version-modern", SEED)
    data = strands(song)
    fn(data)
    res = assemble.assemble(data)
    assert res.model is None and assemble.export(res) is None
    return res


@pytest.mark.parametrize(
    ("fn", "code"),
    [
        (lambda d: d.pop("syllables"), "RC-ASM-NO-SYLLABLES"),
        (lambda d: d.update(syllables=[]), "RC-ASM-NO-SYLLABLES"),
        (lambda d: d.update(notes=[]), "RC-ASM-NO-NOTES"),
        (lambda d: d.pop("beat_grid"), "RC-ASM-GRID-MISSING"),
        (lambda d: d.update(beat_grid={}), "RC-ASM-GRID-MISSING"),
        (lambda d: d.update(beat_grid={"bpm": 0, "gap_s": 0}), "RC-ASM-GRID-MISSING"),
        (lambda d: d.update(audio=""), "RC-ASM-AUDIO-MISSING"),
        (lambda d: d.update(schema="x"), "RC-ASM-INPUT-INVALID"),
        (lambda d: d.update(extra=1), "RC-ASM-INPUT-INVALID"),
        (lambda d: d.update(notes=[1]), "RC-ASM-INPUT-INVALID"),
        (lambda d: d["notes"][0].update(duration_s=0), "RC-ASM-NOTE-INVALID"),
        (lambda d: d["notes"][0].update(pitch="C"), "RC-ASM-NOTE-INVALID"),
        (lambda d: d["notes"][0].update(kind="x"), "RC-ASM-NOTE-INVALID"),
        (lambda d: d["syllables"][0].update(end_s=-1), "RC-ASM-SYLLABLE-INVALID"),
        (lambda d: d["syllables"][0].update(text=None), "RC-ASM-SYLLABLE-INVALID"),
        (lambda d: d["notes"][0].update(confidence=1.5), "RC-ASM-CONFIDENCE-INVALID"),
        (lambda d: d["syllables"][0].update(confidence="hi"), "RC-ASM-CONFIDENCE-INVALID"),
        (lambda d: d["syllables"].pop(0), "RC-ASM-NOTE-NO-SYLLABLE"),
        (lambda d: d["notes"].pop(0), "RC-ASM-SYLLABLE-NO-NOTE"),
        (lambda d: d["syllables"][0].update(voice="P9"), "RC-ASM-NOTE-NO-SYLLABLE"),
    ],
)
def test_defects_give_reason_code_not_model(fn, code):
    assert code in codes(mutate(fn))


def test_overlapping_notes():
    def fn(d):
        d["notes"][1]["start_s"] = d["notes"][0]["start_s"] + d["notes"][0]["duration_s"] / 2

    assert "RC-ASM-NOTE-OVERLAP" in codes(mutate(fn))


def test_quantisation_overlap_and_multi_note():
    def fn(d):  # notes closer than half a beat: rounding would collide
        n0, n1 = d["notes"][0], d["notes"][1]
        n0["duration_s"] = 0.001
        n1["start_s"] = n0["start_s"] + 0.002
        n1["duration_s"] = 0.001

    assert "RC-ASM-NOTE-OVERLAP" in codes(mutate(fn))

    def fn2(d):  # one syllable spanning two notes
        d["syllables"][0]["end_s"] = d["syllables"][1]["end_s"]
        d["syllables"].pop(1)

    assert "RC-ASM-SYLLABLE-MULTI-NOTE" in codes(mutate(fn2))


def test_note_tail_rounding_does_not_overlap_next_note():
    # TD-004: a tail ending 0.035 s before the next onset; the rounded duration reached it (start 49, len 5 vs next 53)
    starts = [(6.07, 0.58), (6.66, 0.59)]  # beat_s 0.125, gap 0
    common = {"voice": "P1", "confidence": 0.9}
    data = {"schema": assemble.SCHEMA, "audio": "x.wav", "metadata": {"title": "T", "artist": "A"},
            "beat_grid": {"bpm": 120.0, "gap_s": 0.0},
            "notes": [{"start_s": t, "duration_s": d, "pitch": 60, "kind": "normal", **common}
                      for t, d in starts],
            "syllables": [{"start_s": t, "end_s": t + d, "text": "la", **common}
                          for t, d in starts]}  # fmt: skip
    res = assemble.assemble(data)
    assert not res.reasons, res.reasons
    first, second = res.model["voices"][0]["lines"][0]["notes"]
    assert first["start_s"] + first["duration_s"] < second["start_s"]


def test_non_dict_input_never_crashes():
    for bad in (None, [], "x", 3):
        assert codes(assemble.assemble(bad)) == {"RC-ASM-INPUT-INVALID"}


def test_every_emitted_code_is_catalogued():
    assert all(r.code in assemble.REASONS for r in mutate(lambda d: d.pop("beat_grid")).reasons)


def test_cli_writes_txt(tmp_path, capsys):
    song, _ = fixtures._variant("duet", SEED)
    src, out = tmp_path / "s.json", tmp_path / "o.txt"
    src.write_text(json.dumps(strands(song)), encoding="utf-8")
    assert assemble.main([str(src), "--out", str(out)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ok"
    assert parsed(out.read_bytes()) == flat(song)
    src.write_text("{", encoding="utf-8")
    assert assemble.main([str(src), "--out", str(tmp_path / "n.txt")]) == 1
    assert not (tmp_path / "n.txt").exists()
