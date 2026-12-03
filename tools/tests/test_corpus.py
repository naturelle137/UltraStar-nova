# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-corpus: manifest on a synthetic corpus (DS-FIX txt + generated audio) and selection."""

import json
import os
import shutil
import subprocess

import pytest

from usn import corpus, fixtures

LYRIC_SYLLABLES = set(fixtures.SYLLABLES + fixtures.UMLAUT_SYLLABLES)


def make_corpus(root, ds_fix_audio, layout="a"):
    """DS-FIX txt per folder; audio copied beside it for the songs that have a generated WAV."""
    audio_dir, _ = ds_fix_audio
    for fid, (data, _) in fixtures.txt_fixtures().items():
        d = root / (f"{layout}-{fid}" if layout != "a" else fid)
        d.mkdir(parents=True)
        (d / "song.txt").write_bytes(data)
        for wav in audio_dir.glob("*.wav"):
            shutil.copy(wav, d / wav.name)
    return root


@pytest.fixture
def synth(tmp_path, ds_fix_audio):
    return make_corpus(tmp_path / "corpus", ds_fix_audio)


def test_manifest_deterministic_and_path_independent(tmp_path, ds_fix_audio, synth):
    other = make_corpus(tmp_path / "elsewhere" / "deep", ds_fix_audio)
    a, b = corpus.build_manifest(synth), corpus.build_manifest(other)
    assert [r["id"] for r in a] == [r["id"] for r in b]
    assert a == b  # relative paths only
    assert corpus.manifest_lines(a) == corpus.manifest_lines(corpus.build_manifest(synth))
    assert str(tmp_path) not in corpus.manifest_lines(a)
    ids = [r["id"] for r in a]
    assert all(len(i) == 64 for i in ids)


def test_manifest_content_and_no_lyrics(synth):
    recs = {r["txt"].split("/")[0]: r for r in corpus.build_manifest(synth)}
    ok = recs["version-modern"]
    assert ok["status"] == "ok" and ok["audio"].endswith(".wav")
    assert ok["audio_duration_s"] > 0 and ok["notes_end_s"] > 0
    text = corpus.manifest_lines(list(recs.values()))
    for line in text.splitlines()[1:]:
        rec = json.loads(line)
        assert set(rec) == {
            *("id", "txt", "audio", "txt_sha256", "audio_sha256", "audio_duration_s"),
            *("notes_end_s", "status", "reasons", "bpm", "language", "year", "genre"),
            *("voices", "encoding", "rap_share", "median_pitch"),
        }
        assert all(set(r) == {"code", "severity", "line"} for r in rec["reasons"])
    # no lyric syllable of the fixtures appears as a JSON string value
    values = {v for ln in text.splitlines() for v in json.loads(ln).values() if isinstance(v, str)}
    assert not values & LYRIC_SYLLABLES
    assert "Synthetic Song" not in text


def test_unreadable_and_defects_yield_reasons(synth):
    recs = {r["txt"].split("/")[0]: r for r in corpus.build_manifest(synth)}
    assert recs["empty-file"]["status"] == "fatal"
    assert [r["code"] for r in recs["empty-file"]["reasons"]] == ["RC-TXT-FILE-EMPTY"]
    assert recs["invalid-bpm"]["audio"] is None
    # parseable song whose audio file is not in the folder
    (synth / "version-modern" / "version-modern.wav").unlink(missing_ok=True)
    (synth / "no-audio").mkdir()
    shutil.copy(synth / "version-modern" / "song.txt", synth / "no-audio" / "song.txt")
    r = next(x for x in corpus.build_manifest(synth) if x["txt"].startswith("no-audio"))
    assert "RC-MAN-AUDIO-MISSING" in {x["code"] for x in r["reasons"]}


def test_unreadable_txt_file(synth):
    p = synth / "version-modern" / "song.txt"
    p.chmod(0)
    try:
        if os.access(p, os.R_OK):
            pytest.skip("permissions not enforced")
        r = corpus.song_record(synth, p)
    finally:
        p.chmod(0o644)
    assert r["status"] == "fatal" and r["id"] is None
    assert r["reasons"][0]["code"] == "RC-MAN-TXT-UNREADABLE"


def test_audio_outside_corpus_rejected(tmp_path, ds_fix_audio):
    root = tmp_path / "c"
    (root / "s").mkdir(parents=True)
    shutil.copy(ds_fix_audio[0] / "duet.wav", tmp_path / "outside.wav")
    data, _ = fixtures.txt_fixtures()["version-modern"]
    (root / "s" / "x.txt").write_bytes(data.replace(b"#AUDIO:", b"#AUDIO:../../outside.wav\n#X:"))
    r = corpus.song_record(root, root / "s" / "x.txt")
    assert "RC-MAN-AUDIO-OUTSIDE-CORPUS" in {x["code"] for x in r["reasons"]}
    assert r["audio_sha256"] is None


def test_duplicate_id_flagged(synth):
    shutil.copytree(synth / "version-modern", synth / "zz-copy")
    recs = corpus.build_manifest(synth)
    dup = [r for r in recs if "RC-MAN-DUPLICATE-ID" in {x["code"] for x in r["reasons"]}]
    assert [r["txt"] for r in dup] == ["zz-copy/song.txt"]


def test_cli_fails_fast_without_corpus_dir(monkeypatch, capsys):
    monkeypatch.delenv("USN_CORPUS_DIR", raising=False)
    assert corpus.main(["manifest"]) == 2
    assert json.loads(capsys.readouterr().out)["var"] == "USN_CORPUS_DIR"


def test_cli_manifest_and_commit_copy(monkeypatch, tmp_path, synth, capsys):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setenv("USN_CORPUS_DIR", str(synth))
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    monkeypatch.setattr(corpus, "MANIFEST_DIR", tmp_path / "evidence")
    assert corpus.main(["manifest", "--commit-copy", "corpus-t"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["songs"] == len(corpus.build_manifest(synth))
    copy = tmp_path / "evidence" / "corpus-t.jsonl"
    recs, full_sha = corpus.load_manifest(work / "manifests" / "corpus.jsonl")
    head, *rows = [json.loads(ln) for ln in copy.read_text().splitlines()]
    assert head == {
        "kind": "header",
        "schema": corpus.MANIFEST_SCHEMA,
        "songs": len(recs),
        "redacted": ["audio", "txt"],
        "full_manifest_sha256": full_sha,
    }
    assert rows == [{k: v for k, v in r.items() if k not in ("audio", "txt")} for r in recs]
    # no folder name, file name or path of the corpus survives
    names = {part for p in synth.rglob("*") for part in (p.name, p.relative_to(synth).as_posix())}
    assert not [n for n in names if n in copy.read_text()]
    with pytest.raises(corpus.CorpusError, match="redacted"):
        corpus.load_manifest(copy)
    assert corpus.main(["manifest", "--commit-copy", "corpus-t"]) == 1  # frozen


# --- selection on a generated manifest ------------------------------------------------------


def fake_manifest(n=400):
    recs = []
    for i in range(n):
        recs.append(
            {
                "id": f"{i:064x}",
                "txt": f"s{i}/a.txt",
                "audio": f"s{i}/a.mp3",
                "audio_duration_s": 100.0 + (i * 37) % 300,
                "notes_end_s": 90.0,
                "status": "ok" if i % 7 else "warning",
                "bpm": 60.0 + (i * 13) % 300,
                "language": ["German", "english", None][i % 3],
                "year": [None, 1985, 1994, 2003, 2011][i % 5],
                "voices": 1 + (i % 11 == 0),
                "genre": None,
                "rap_share": 0.0,
                "median_pitch": 67,
            }
        )
    recs.append({**recs[0], "id": "f" * 64, "status": "fatal"})
    recs.append({**recs[1], "id": "e" * 64, "audio": None})
    return recs


def test_allocate_sums_and_caps():
    k = corpus.allocate({"a": 1, "b": 50, "c": 49}, 30)
    assert sum(k.values()) == 30 and k["a"] <= 1
    assert corpus.allocate({"a": 2, "b": 3}, 10) == {"a": 2, "b": 3}


def test_gate_deterministic_size_and_strata():
    recs = fake_manifest()
    g1, g2 = corpus.select_gate(recs, 7), corpus.select_gate(recs, 7)
    assert g1 == g2 and len(g1["ids"]) == 30 == len(set(g1["ids"]))
    assert "f" * 64 not in g1["ids"] and "e" * 64 not in g1["ids"]  # fatal / no audio
    assert corpus.select_gate(recs, 8)["ids"] != g1["ids"]
    assert sum(c["selected"] for c in g1["cells"].values()) == 30
    assert all(c["selected"] <= c["available"] for c in g1["cells"].values())
    shuffled = list(reversed(recs))
    assert corpus.select_gate(shuffled, 7) == g1  # input order irrelevant


def test_split_sizes_and_disjoint():
    recs = fake_manifest(400)
    s = corpus.select_split(recs, 3)
    n = s["eligible"]
    assert n == 400 and len(s["ho_ids"]) == corpus.ho_size(400) == 120
    assert not set(s["ho_ids"]) & set(s["dev_ids"])
    assert len(s["ho_ids"]) + len(s["dev_ids"]) == n
    assert corpus.select_split(recs, 3) == s
    assert corpus.select_split(recs, 4)["ho_ids"] != s["ho_ids"]


@pytest.mark.parametrize(("n", "ho"), [(100, 50), (150, 75), (200, 100), (400, 120), (1000, 300)])
def test_ho_size_rule(n, ho):
    assert corpus.ho_size(n) == ho


def test_split_restricted_to_cur_ids():
    recs = fake_manifest(400)
    cur = {r["id"] for r in recs[:200]}
    s = corpus.select_split(recs, 1, only=cur)
    assert set(s["ho_ids"]) | set(s["dev_ids"]) == cur


@pytest.mark.parametrize(
    ("genre", "cls"),
    [
        (None, "unknown"),
        (" ", "unknown"),
        ("Pop", "pop"),
        ("Hip-Hop, Rap", "hip-hop"),
        ("Pop-Rock", "rock"),
        ("Wiking Metal", "rock"),
        ("Neo Soul, Pop", "soul"),
        ("alternative folk", "folk-country"),
        ("Eurodance", "electronic"),
        ("Ballermann", "schlager"),
        ("Soundtrack", "other"),
    ],
)
def test_genre_class(genre, cls):
    assert corpus.genre_class({"genre": genre}) == cls


def test_genre_classes_within_kpi_g16_limit():
    assert len({c for c, _ in corpus.GENRE_CLASSES} | {"other"}) <= 8


def test_note_stats_and_classes():
    def model(*notes):
        return {"voices": [{"lines": [{"notes": [{"kind": k, "pitch": p} for k, p in notes]}]}]}

    plain = [("normal", 66)] * 9
    st = corpus.note_stats(model(*plain, ("rap", 0)))  # exactly 10 %; rap pitch is ignored
    assert (corpus.rap_class(st), corpus.register_class(st)) == ("rap", "low")
    st = corpus.note_stats(model(*[("golden", 67)] * 11, ("freestyle", 0)))
    assert (corpus.rap_class(st), corpus.register_class(st)) == ("sung", "high")
    st = corpus.note_stats(model(("rap", 0)))
    assert (corpus.rap_class(st), corpus.register_class(st)) == ("rap", "unknown")
    assert corpus.rap_class({}) == corpus.register_class({}) == "unknown"  # older manifest


def strata_manifest(n=400):
    """Songs whose genre, rap share and register are uneven and cross the other strata."""
    return [
        r
        | {"genre": ("pop", "pop", "pop", "rock", "schlager")[i % 5] if i % 3 else None}
        | {"rap_share": 0.5 if i % 7 == 0 else 0.0, "median_pitch": 60 if i % 11 < 4 else 72}
        for i, r in enumerate(fake_manifest(n))
    ]


def test_balanced_split_marginals_follow_every_stratum():
    recs = strata_manifest()
    s = corpus.select_balanced_split(recs, 3)
    n, k = s["eligible"], len(s["ho_ids"])
    assert k == corpus.ho_size(n) and not set(s["ho_ids"]) & set(s["dev_ids"])
    assert k + len(s["dev_ids"]) == n
    assert s["strata"] == list(corpus.SPLIT_DIMS) == list(s["marginals"])
    for dim, classes in s["marginals"].items():
        assert sum(c["ho"] for c in classes.values()) == k, dim
        for name, c in classes.items():
            assert abs(c["ho"] - k * c["available"] / n) <= 1.5, (dim, name, c)
    assert corpus.select_balanced_split(list(reversed(recs)), 3) == s
    assert corpus.select_balanced_split(recs, 4)["ho_ids"] != s["ho_ids"]


def test_balanced_split_merges_small_classes_and_restricts_to_ids():
    recs = strata_manifest()
    recs[0]["genre"] = "soul"  # a class of one
    cur = {r["id"] for r in recs[:200]}
    s = corpus.select_balanced_split(recs, 1, only=cur)
    assert set(s["ho_ids"]) | set(s["dev_ids"]) == cur
    assert "soul" not in s["marginals"]["genre"]
    assert s["marginals"]["genre"]["other"]["available"] >= 1


def test_balanced_split_needs_note_statistics():
    with pytest.raises(corpus.CorpusError, match="rebuild"):
        old = [{k: v for k, v in r.items() if k != "rap_share"} for r in fake_manifest()]
        corpus.select_balanced_split(old, 1)


def test_cli_freeze_is_immutable(monkeypatch, tmp_path, capsys):
    work = tmp_path / "work"
    (work / "manifests").mkdir(parents=True)
    (work / "manifests" / "corpus.jsonl").write_text(corpus.manifest_lines(fake_manifest()))
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    monkeypatch.setattr(corpus, "SPLIT_DIR", tmp_path / "splits")
    for cmd in ("gate-c", "split"):
        assert corpus.main([cmd, "--version", "v1", "--seed", "5"]) == 0
        capsys.readouterr()
        assert corpus.main([cmd, "--version", "v1", "--seed", "6"]) == 1
        assert "frozen" in json.loads(capsys.readouterr().out)["error"]
    doc = json.loads((tmp_path / "splits" / "gate-c-v1.json").read_text())
    assert doc["seed"] == 5 and doc["procedure"] == "gate-c/1" and len(doc["manifest_sha256"]) == 64
    assert len(doc["ids"]) == 30


def test_gate_needs_enough_songs(monkeypatch, tmp_path, capsys):
    work = tmp_path / "work"
    (work / "manifests").mkdir(parents=True)
    (work / "manifests" / "corpus.jsonl").write_text(corpus.manifest_lines(fake_manifest()[:10]))
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    monkeypatch.setattr(corpus, "SPLIT_DIR", tmp_path / "splits")
    assert corpus.main(["gate-c", "--version", "v1", "--seed", "1"]) == 1
    assert not (tmp_path / "splits").exists() or not list((tmp_path / "splits").iterdir())


def _song_dir(tmp_path):
    d = tmp_path / "corpus" / "s"
    d.mkdir(parents=True)
    return d


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
@pytest.mark.parametrize("ext", ["mp3", "flac", "m4a"])
def test_compressed_duration_via_ffprobe(tmp_path, ext):
    out = _song_dir(tmp_path) / f"a.{ext}"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=2", str(out)], check=True)
    d = corpus._audio_duration(out)
    assert d is not None and 1.9 < d < 2.2


def test_probe_failures_give_unknown(tmp_path, monkeypatch):
    bad = _song_dir(tmp_path) / "bad.mp3"
    bad.write_bytes(b"not audio")
    if shutil.which("ffprobe"):
        assert corpus._audio_duration(bad) is None  # malformed
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert corpus._audio_duration(bad) is None  # ffprobe unavailable

    def run(out):
        return lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=out, stderr="")

    for out in (
        '{"format": {}}',
        "garbage",
        '{"format": {"duration": "nan"}}',
        '{"format": {"duration": "0.0"}}',
        '{"format": {"duration": "N/A"}}',
    ):
        monkeypatch.setattr(corpus.subprocess, "run", run(out))
        assert corpus._probe_duration(bad) is None

    def boom(*a, **k):
        raise subprocess.TimeoutExpired("ffprobe", 1)

    monkeypatch.setattr(corpus.subprocess, "run", boom)
    assert corpus._probe_duration(bad) is None


def test_manifest_flags_unknown_compressed_duration(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    root = tmp_path / "corpus"
    d = root / "s"
    d.mkdir(parents=True)
    (d / "a.mp3").write_bytes(b"x")
    corpus._audio(root, d, "a.mp3", rec := {"reasons": [], "audio": None})
    assert rec["audio_duration_s"] is None
    assert [r["code"] for r in rec["reasons"]] == ["RC-MAN-DURATION-UNKNOWN"]


def test_gate_excludes_refscreen_not_ok(monkeypatch, tmp_path, capsys):
    recs = fake_manifest()
    bad = {r["id"] for r in corpus.eligible(recs)[:5]}
    songs = {r["id"]: {"verdict": "flagged" if r["id"] in bad else "ok"} for r in recs}
    ref = tmp_path / "ref.json"
    ref.write_text(json.dumps({"procedure": "refscreen/1", "songs": songs}))
    work = tmp_path / "work"
    (work / "manifests").mkdir(parents=True)
    (work / "manifests" / "corpus.jsonl").write_text(corpus.manifest_lines(recs))
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    monkeypatch.setattr(corpus, "SPLIT_DIR", tmp_path / "splits")
    assert corpus.main(["gate-c", "--version", "v1", "--seed", "5", "--refscreen", str(ref)]) == 0
    doc = json.loads((tmp_path / "splits" / "gate-c-v1.json").read_text())
    assert not bad & set(doc["ids"]) and doc["eligible"] == len(corpus.eligible(recs)) - 5
