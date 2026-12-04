# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-corpus screen: DS-CUR structural screening (WP-M1-21) on DS-FIX fixtures."""

import copy
import json
import wave

import pytest

from test_corpus import make_corpus
from usn import codec, corpus, fixtures, screen

CFG, CFG_SHA = screen.load_config("v1")
# Frozen: a change of screen-v1.toml must be a new screen-vN.toml.
V1_SHA256 = "692bc70b7b6c15f8b70a27e108dde6288ca36593177e7693504d8d310f436f4a"
CFG2, CFG2_SHA = screen.load_config("v2")
V2_SHA256 = "146109097b82887f1326ce037728179ccacab1073b13293abf3fba14a4fc556f"


def verdicts(root, cfg=CFG):
    recs = corpus.build_manifest(root)
    res = screen.screen(recs, screen.corpus_parser(root), cfg)
    by_name = {r["txt"].split("/")[0]: r["id"] for r in recs if r["id"]}
    return res, by_name


def long_song():
    """Realistic-size valid song (DS-FIX generator, 12 lines) and its txt bytes."""
    rng = fixtures._rng(fixtures.DEFAULT_SEED, "long-song")
    song = fixtures.make_song(rng, lines=12, bpm=120.0)
    return fixtures._encode(fixtures.render_txt(song, "long-song"), "utf-8")


def add_long_song(root, extra_s=1.0):
    d = root / "long-song"
    d.mkdir()
    data = long_song()
    (d / "song.txt").write_bytes(data)
    end = corpus.song_record(root, d / "song.txt")["notes_end_s"]
    with wave.open(str(d / "long-song.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\0\0" * int((end + extra_s) * 8000))


@pytest.fixture
def synth(tmp_path, ds_fix_audio):
    root = make_corpus(tmp_path / "corpus", ds_fix_audio)
    add_long_song(root)
    return root


def test_config_frozen():
    assert CFG_SHA == V1_SHA256
    assert CFG["procedure"] == "screen/1"


def test_config_v2_frozen():
    assert CFG2_SHA == V2_SHA256
    assert CFG2["procedure"] == "screen/2"


def shift_to_max(model, top):
    """Move all notes so that the highest one is at MIDI `top` (span unchanged)."""
    notes = [n for v in model["voices"] for ln in v["lines"] for n in ln["notes"]]
    shift = top - max(n["pitch"] for n in notes)
    for n in notes:
        n["pitch"] += shift


@pytest.mark.parametrize(
    "edit",
    [
        lambda m: m["timing"].update(gap_s=175.0),  # long intro
        lambda m: shift_to_max(m, 127),  # high-octave notation: pitch scoring folds octaves
    ],
)
def test_v2_keeps_well_formed_songs_v1_removed(edit):
    rec, model, reasons = song({"audio_duration_s": 240.0, "notes_end_s": 230.0})
    edit(model)
    assert codes(rec, model, reasons)
    assert codes(rec, model, reasons, CFG2) == []


@pytest.mark.parametrize(
    ("edit", "code"),
    [
        (lambda m: m["timing"].update(gap_s=-1.0), "RC-SCR-GAP-IMPLAUSIBLE"),
        (lambda m: m["timing"].update(gap_s=60.0), "RC-SCR-GAP-IMPLAUSIBLE"),  # >= audio 60 s
        (lambda m: shift_to_max(m, 128), "RC-SCR-PITCH-RANGE"),  # beyond MIDI
        (lambda m: m["voices"][0]["lines"][0]["notes"][0].update(pitch=20), "RC-SCR-PITCH-RANGE"),
    ],
)
def test_v2_still_excludes_implausible(edit, code):
    rec, model, reasons = song()
    edit(model)
    assert codes(rec, model, reasons, CFG2) == [code]


def test_missing_config_version():
    with pytest.raises(corpus.CorpusError):
        screen.load_config("v99")


def test_defect_fixtures_fatal_excluded(synth):
    res, ids = verdicts(synth)
    fatal = [f for f, (status, _) in fixtures.DEFECTS.items() if status == "fatal"]
    for fid in fatal:
        # empty-file and similar fixtures may share content/id with nothing else; unreadable = no id
        assert ids.get(fid) not in res["ids"]
    for fid in ("missing-audio", "no-notes", "malformed-note", "non-monotonic-start"):
        assert res["excluded"].get(ids[fid]) == ["RC-SCR-PARSE-FATAL"]


def test_defect_fixtures_warning_policy(synth):
    res, ids = verdicts(synth)
    for fid in ("invalid-gap", "unknown-note-kind", "overlapping-notes", "zero-duration"):
        assert "RC-SCR-PARSE-WARNING" in res["excluded"][ids[fid]], fid
    for fid in ("missing-title", "duplicate-header", "missing-end-marker", "invalid-header-value"):
        assert "RC-SCR-PARSE-WARNING" not in res["excluded"].get(ids[fid], []), fid  # tolerated


def test_all_exclusions_catalogued(synth):
    res, _ = verdicts(synth)
    used = {c for codes in res["excluded"].values() for c in codes}
    assert used and used <= set(screen.REASONS)
    assert set(res["by_reason"]) <= set(screen.REASONS)
    assert (
        res["kept"] + res["excluded_count"] + res["unreadable"] + res["duplicates"] == res["songs"]
    )


def test_long_song_kept(synth):
    res, ids = verdicts(synth)
    assert ids["long-song"] in res["ids"] and res["kept"] >= 1
    assert set(res["strata"]) == set(corpus.SPLIT_DIMS)
    assert res["strata"]["vocal"]["solo"] >= 1


@pytest.mark.parametrize("applied", [False, True])
def test_bias_note_states_applied_checks(synth, applied):
    recs = corpus.build_manifest(synth)
    parse = screen.corpus_parser(synth)
    kept = screen.screen(recs, parse, CFG)["ids"]
    refs = {i: {"verdict": "ok"} for i in kept} if applied else None
    for r in recs:  # one kept song without a measurable duration
        if r["id"] == kept[0]:
            r["audio_duration_s"] = None
    res = screen.screen(recs, parse, CFG, refs)
    note = screen.bias_note(res, "v1")
    assert res["refscreen_applied"] is applied and res["kept_duration_unknown"] == 1
    assert ("and the audio-based reference screen" in note) is applied
    assert ("structural only (no audio-based reference screen applied)" in note) is not applied
    assert "duration checks skipped): 1." in note
    assert "WAV" not in note


def test_variants_without_audio_are_excluded_missing(synth):
    res, ids = verdicts(synth)
    # DS-FIX audio exists only for some variants: those without are excluded, never kept
    for fid in fixtures.VARIANT_CLASSES:
        kept = ids[fid] in res["ids"]
        assert kept != (ids[fid] in res["excluded"]), fid


def test_deterministic_and_order_independent(synth):
    recs = corpus.build_manifest(synth)
    parse = screen.corpus_parser(synth)
    a = screen.screen(recs, parse, CFG)
    assert screen.screen(list(reversed(recs)), parse, CFG) == a
    assert screen.screen(recs, parse, CFG) == a


def test_duplicate_records_skipped(synth):
    import shutil

    shutil.copytree(synth / "version-modern", synth / "zz-copy")
    res, ids = verdicts(synth)
    assert res["duplicates"] == 1
    assert len(res["ids"]) == len(set(res["ids"]))


def song(rec_over=None, **mut):
    """Valid kept song (record, model, reasons) with optional record overrides / model mutations."""
    r = codec.parse(long_song())
    rec = {"status": "ok", "audio": "a.wav", "audio_duration_s": 60.0, "notes_end_s": 50.0}
    rec |= {"reasons": []} | (rec_over or {})
    model = copy.deepcopy(r.model)
    return rec, model, r.reasons


def codes(rec, model, reasons, cfg=CFG):
    return screen.screen_song(rec, model, reasons, cfg)


def test_valid_song_kept():
    rec, model, reasons = song()
    assert len(model["voices"][0]["lines"]) and codes(rec, model, reasons) == []


@pytest.mark.parametrize(
    ("edit", "code"),
    [
        (lambda m: m["timing"].update(bpm=10.0), "RC-SCR-BPM-IMPLAUSIBLE"),
        (lambda m: m["timing"].update(bpm=5000.0), "RC-SCR-BPM-IMPLAUSIBLE"),
        (lambda m: m["timing"].update(gap_s=-1.0), "RC-SCR-GAP-IMPLAUSIBLE"),
        (lambda m: m["timing"].update(gap_s=61.0), "RC-SCR-GAP-IMPLAUSIBLE"),
        (lambda m: m["timing"].update(gap_s=60.0), "RC-SCR-GAP-IMPLAUSIBLE"),  # >= audio 60 s
        (lambda m: m["voices"][0]["lines"][0].update(notes=[]), None),
        (lambda m: m["voices"][0]["lines"][0]["notes"][0].update(pitch=99), "RC-SCR-PITCH-RANGE"),
        (lambda m: m["voices"][0]["lines"][0]["notes"][0].update(pitch=-40), "RC-SCR-PITCH-RANGE"),
    ],
)
def test_model_checks(edit, code):
    rec, model, reasons = song()
    edit(model)
    got = codes(rec, model, reasons)
    assert (code in got) if code else True
    if code:
        assert got == [code] or code in got


def test_note_count_and_span():
    rec, model, reasons = song()
    cfg = copy.deepcopy(CFG)
    cfg["notes"]["min_count"] = 10_000
    assert "RC-SCR-NOTES-FEW" in codes(rec, model, reasons, cfg)
    cfg = copy.deepcopy(CFG)
    cfg["notes"]["max_span"] = 0
    notes = model["voices"][0]["lines"][0]["notes"]
    notes[0]["pitch"], notes[1]["pitch"] = 0, 5
    assert "RC-SCR-PITCH-RANGE" in codes(rec, model, reasons, cfg)


def test_freestyle_pitch_ignored():
    rec, model, reasons = song()
    n = model["voices"][0]["lines"][0]["notes"][0]
    n.update(pitch=99, kind="freestyle")
    assert "RC-SCR-PITCH-RANGE" not in codes(rec, model, reasons)


@pytest.mark.parametrize(
    ("end", "audio", "code"),
    [
        (60.2, 60.0, None),  # within tolerance
        (61.0, 60.0, "RC-SCR-DURATION-LONGER"),
        (20.0, 60.0, "RC-SCR-DURATION-SHORT"),
        (50.0, None, None),  # audio length unmeasured: duration checks skipped
    ],
)
def test_duration_checks(end, audio, code):
    rec, model, reasons = song({"notes_end_s": end, "audio_duration_s": audio})
    got = codes(rec, model, reasons)
    assert got == ([code] if code else [])


def test_audio_missing_and_fatal():
    rec, model, reasons = song({"audio": None})
    assert codes(rec, model, reasons) == ["RC-SCR-AUDIO-MISSING"]
    rec, _, _ = song({"status": "fatal"})
    assert codes(rec, None, []) == ["RC-SCR-PARSE-FATAL"]


def test_warning_tolerance_values():
    rec, model, reasons = song()
    one = [codec.Reason("RC-TXT-NOTE-OVERLAP", 3, "x")]
    assert codes(rec, model, one) == ["RC-SCR-PARSE-WARNING"]
    cfg = copy.deepcopy(CFG)
    cfg["warnings"]["RC-TXT-NOTE-OVERLAP"] = 1
    assert codes(rec, model, one, cfg) == []
    assert codes(rec, model, one * 2, cfg) == ["RC-SCR-PARSE-WARNING"]
    cfg["warnings"]["RC-TXT-NOTE-OVERLAP"] = -1
    assert codes(rec, model, one * 9, cfg) == []


def test_stale_manifest_detected(synth):
    recs = corpus.build_manifest(synth)
    (synth / "version-modern" / "song.txt").write_bytes(b"#BPM:100\n")
    with pytest.raises(corpus.CorpusError, match="manifest"):
        screen.screen(recs, screen.corpus_parser(synth), CFG)


def test_cli_freeze_and_privacy(monkeypatch, tmp_path, synth, capsys):
    work = tmp_path / "work"
    (work / "manifests").mkdir(parents=True)
    (work / "manifests" / "corpus.jsonl").write_text(
        corpus.manifest_lines(corpus.build_manifest(synth))
    )
    monkeypatch.setenv("USN_CORPUS_DIR", str(synth))
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    monkeypatch.setattr(corpus, "SPLIT_DIR", tmp_path / "splits")
    assert corpus.main(["screen", "--version", "v1"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["written"] == "docs/evidence/splits/cur-v1.json"
    text = (tmp_path / "splits" / "cur-v1.json").read_text()
    doc = json.loads(text)
    assert doc["config_sha256"] == CFG_SHA and doc["procedure"] == "screen/1"
    assert doc["residual_bias_note_template"].startswith("DS-CUR screen/v1")
    assert not set(fixtures.SYLLABLES + fixtures.UMLAUT_SYLLABLES) & set(
        json.loads(text).get("strata", {}).get("language", {})
    )
    for lyric in ("Synthetic Song", str(synth), "song.txt"):
        assert lyric not in text
    assert corpus.main(["screen", "--version", "v1"]) == 1  # frozen
    assert "frozen" in json.loads(capsys.readouterr().out)["error"]
    # the id list feeds `split --ids` unchanged
    ids = tmp_path / "ids.txt"
    ids.write_text("\n".join(doc["ids"]))
    assert corpus.main(["split", "--version", "v1", "--seed", "1", "--ids", str(ids)]) == 0


def test_cli_unknown_version_and_empty(monkeypatch, tmp_path, synth, capsys):
    work = tmp_path / "work"
    (work / "manifests").mkdir(parents=True)
    (work / "manifests" / "corpus.jsonl").write_text(corpus.manifest_lines([]))
    monkeypatch.setenv("USN_CORPUS_DIR", str(synth))
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    monkeypatch.setattr(corpus, "SPLIT_DIR", tmp_path / "splits")
    assert corpus.main(["screen", "--version", "v99"]) == 1
    assert corpus.main(["screen", "--version", "v1"]) == 1  # nothing passes
    assert not (tmp_path / "splits").exists()
