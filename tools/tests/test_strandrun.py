# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.strandrun (WP-M2-23) on synthetic strand outputs of DS-FIX songs: no corpus, no media."""

import hashlib
import json

import pytest

from usn import codec, corpus, fixtures, strandrun
from usn.corpus import build_manifest, manifest_lines


def note(start, dur, pitch=60, conf=0.5):
    return {"start_s": start, "duration_s": dur, "pitch": pitch, "confidence": conf}


def test_pairing_rule_pairs_nearest_start_and_counts_the_rest():
    onsets = [1.0, 2.0, None, 3.0, 3.0, 5.0]
    notes = [
        note(0.0, 0.5),  # P-3: before every window
        note(0.9, 0.5),  # starts before syllable 0, mostly inside its window
        note(1.6, 0.2),  # P-4: surplus in window 0
        note(2.1, 0.2),  # syllable 1
        note(3.2, 0.3),  # syllable 4 (syllable 3 has an empty window)
    ]
    pairs, counts = strandrun.pair(onsets, notes)
    assert pairs == [(0, 1), (1, 3), (4, 4)]
    assert counts == {
        "notes": 5,
        "syllables": 6,
        "paired": 3,
        "notes_outside_windows": 1,
        "notes_surplus": 1,
        "syllables_no_onset": 1,
        "syllables_empty_window": 2,  # syllable 3 (same onset as 4) and 5 (after the last note)
        "syllables_no_note": 0,
    }


def test_pairing_rule_without_onsets_or_notes():
    assert strandrun.pair([None], [note(0, 1)])[0] == []
    pairs, counts = strandrun.pair([1.0], [])
    assert pairs == [] and counts["syllables_empty_window"] == 1


def test_snap_keeps_notes_ordered_and_at_least_one_step():
    times, pushed = strandrun.snap([note(0.0, 0.16), note(0.14, 0.01), note(1.0, 0.2)], 150, 0.0)
    assert times == [pytest.approx(t) for t in [(0.0, 0.2), (0.2, 0.1), (1.0, 0.2)]]
    assert pushed == 1


def song_inputs(tmp_path, seconds_error=0.013):
    """A DS-FIX song as .txt plus strand outputs derived from it with small timing errors."""
    song, txt = fixtures._variant("version-modern", fixtures.DEFAULT_SEED)
    ref = [n for line in song.voices[0] for n in line]
    onsets = [song.beat_time(n.start) + seconds_error for n in ref]
    notes = [
        note(
            song.beat_time(n.start) - seconds_error,
            song.beat_time(n.start + n.duration) - song.beat_time(n.start),
            60 + n.pitch,
        )
        for n in ref
    ]
    grid = {"bpm": song.bpm, "gap_s": song.gap_ms / 1000}
    st2 = {
        "sources": {"spleeter": {"notes": {"voiced": notes}}},
        "lgrid": {"status": "ok", "beat_grid": grid},
    }
    stem = tmp_path / "stem.flac"
    stem.write_bytes(b"synthetic stem")
    return song, txt, st2, onsets, stem, ref


def test_convert_exports_the_strand_notes_with_the_txt_syllables(tmp_path):
    song, txt, st2, onsets, stem, ref = song_inputs(tmp_path)
    row = strandrun.convert(txt, st2, onsets, stem, tmp_path / "out")
    assert row["outcome"] == "export" and row["kpi16"]["ok"], row
    assert row["counts"]["paired"] == len(ref)
    model = codec.parse((tmp_path / "out" / "song.txt").read_bytes()).model
    got = [n for line in model["voices"][0]["lines"] for n in line["notes"]]
    assert [(n["start_beat"], n["duration_beat"], n["pitch"], n["text"]) for n in got] == [
        (n.start, n.duration, 60 + n.pitch, n.text) for n in ref
    ]
    assert model["media"]["audio"] == "accompaniment.flac"
    assert (tmp_path / "out" / "accompaniment.flac").read_bytes() == b"synthetic stem"


def test_convert_takes_text_only_from_the_txt(tmp_path):
    """Other pitches and timing in the .txt change nothing but the text source."""
    _, txt, st2, onsets, stem, _ = song_inputs(tmp_path)
    moved = []
    for line in txt.decode().splitlines():
        parts = line.split(" ", 4)
        if parts[0] in (":", "*", "F", "R", "G"):
            parts[3] = str(int(parts[3]) + 5)
        moved.append(" ".join(parts))
    out = []
    for data, name in ((txt, "a"), (("\n".join(moved) + "\n").encode(), "b")):
        assert strandrun.convert(data, st2, onsets, stem, tmp_path / name)["outcome"] == "export"
        out.append((tmp_path / name / "song.txt").read_bytes())
    assert out[0] == out[1]


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"st2": None}, "RC-RUN-NOTES-MISSING"),
        ({"onsets": None}, "RC-RUN-ONSETS-MISSING"),
        ({"onsets": [1.0]}, "RC-RUN-ONSET-COUNT"),
        ({"stem": "gone.flac"}, "RC-RUN-STEM-MISSING"),
        ({"txt": b"nothing"}, "RC-RUN-TXT-INVALID"),
        ({"nogrid": True}, "RC-ASM-GRID-MISSING"),
        ({"nopairs": True}, "RC-RUN-NO-PAIRS"),
    ],
)
def test_every_failing_song_ends_in_a_reason_code(tmp_path, change, code):
    _, txt, st2, onsets, stem, _ = song_inputs(tmp_path)
    if change.get("nogrid"):
        st2["lgrid"] = {"status": "no-grid", "beat_grid": None}
    if change.get("nopairs"):
        onsets = [None] * len(onsets)
    row = strandrun.convert(
        change.get("txt", txt),
        change.get("st2", st2),
        change.get("onsets", onsets),
        tmp_path / change.get("stem", stem.name),
        tmp_path / "out",
    )
    assert row["outcome"] == "reason" and code in row["reasons"], row
    assert code in strandrun.REASONS | strandrun.assemble.REASONS
    assert not (tmp_path / "out").exists()


def test_run_draws_ds_dev_songs_with_all_strands_and_writes_under_work(tmp_path, monkeypatch):
    root, wd = tmp_path / "corpus", tmp_path / "work"
    song, txt, st2, onsets, stem, _ = song_inputs(tmp_path)
    for i in range(8):
        d = root / f"s{i}"
        d.mkdir(parents=True)
        (d / "a.txt").write_bytes(txt.replace(b"#TITLE:", f"#TITLE:{i} ".encode()))
    (wd / "manifests").mkdir(parents=True)
    recs = build_manifest(root)
    text = manifest_lines(recs)
    (wd / "manifests" / "corpus-v2.jsonl").write_text(text)
    ids = sorted(r["id"] for r in recs)
    split = tmp_path / "split.json"
    digest = corpus.load_manifest(wd / "manifests" / "corpus-v2.jsonl")[1]
    assert digest == hashlib.sha256(text.encode()).hexdigest()
    split.write_text(json.dumps({"manifest_sha256": digest, "dev_ids": ids[:7], "ho_ids": ids[7:]}))
    monkeypatch.setattr(strandrun, "SPLIT", split)
    monkeypatch.setenv("USN_WORK_DIR", str(wd))
    monkeypatch.setenv("USN_CORPUS_DIR", str(root))
    rows = []
    for sid in ids:
        (wd / "runs/st2-l1-dev/songs").mkdir(parents=True, exist_ok=True)
        (wd / "runs/st2-l1-dev/songs" / f"{sid}.json").write_text(json.dumps(st2))
        s = strandrun.stem_path(wd, "st1-l1-dev60", sid)
        s.parent.mkdir(parents=True)
        s.write_bytes(b"synthetic stem")
        rows.append({"id": sid, "methods": {"ctc/spleeter": {"onsets": onsets}}})
    strandrun.stem_path(wd, "st1-l1-dev60", ids[0]).unlink()  # lacks a strand: not in the pool
    (wd / "runs/st3a-l1").mkdir(parents=True)
    (wd / "runs/st3a-l1/results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert strandrun.main(["st4", "--n", "5"]) == 0
    out = json.loads((wd / "runs/st4/summary.json").read_text())
    assert (out["songs_with_all_strands"], out["drawn"], out["exported"]) == (6, 5, 5)
    assert out["kpi16"] == {"checked": 5, "passed": 5}
    drawn = [r["id"] for r in out["songs"]]
    assert drawn == strandrun.draw(ids[1:7], 5, strandrun.SEED)
    assert ids[0] not in drawn and ids[7] not in drawn
    # the aggregate is lyric-free
    word = song.voices[0][0][0].text.strip()
    assert word not in json.dumps(out)
    assert all((wd / "runs/st4/export" / i / "song.txt").is_file() for i in drawn)
