# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Synthetic RSS execution, including the withheld reference and missing inputs."""

import json
import shutil
import subprocess
import wave

import pytest

from usn import corpus, rss, rssrun


@pytest.mark.skipif(
    not shutil.which("ffprobe") or not shutil.which("ffmpeg"), reason="ffmpeg required"
)
def test_synthetic_run(tmp_path, monkeypatch):
    root, work = tmp_path / "corpus", tmp_path / "work"
    root.mkdir()
    work.mkdir()
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    for i in range(2):
        folder = root / str(i)
        folder.mkdir()
        with wave.open(str(folder / "audio.wav"), "wb") as w:
            w.setparams((2, 2, 8000, 0, "NONE", "not compressed"))
            w.writeframes(bytes(32000))
        (folder / "song.txt").write_text(
            f"#TITLE:Synthetic {i}\n#ARTIST:Test\n#MP3:audio.wav\n#BPM:120\n: 0 4 0 la\nE\n"
        )
    recs = corpus.build_manifest(root)
    manifest, split = tmp_path / "manifest.jsonl", tmp_path / "split.json"
    manifest.write_text(corpus.manifest_lines(recs))
    split.write_text(json.dumps({"ho_ids": [r["id"] for r in recs]}))
    inputs = work / "rss"
    rss.build(manifest, split, inputs, root, work)
    assert not list((inputs / "inputs").rglob("*.txt"))
    assert all(p.read_text() == "la\n" for p in (inputs / "inputs").rglob("*.lyrics"))
    missing = recs[0]["id"]
    shutil.rmtree(inputs / "inputs" / "V2" / missing)
    report = rssrun.run(inputs, manifest, work / "run", root, work, "centre", 0.5, 0.9, 0.8)
    variants = report["reports"]["language"]["variants"]
    assert variants["V0"]["all"]["total"]["n"] == 2
    assert variants["V0"]["all"]["total"]["k"] == 0
    assert variants["V2"]["all"]["total"]["n"] == 2
    assert missing in variants["V2"]["lists"]["missing"]
    assert len(variants["V2"]["lists"]["failed"]) == 1
    assert variants["V1"]["all"]["total"]["n"] == 0
    assert report["bias"] == rss.BIAS


def test_metric_known_answer():
    from test_pipeline import _truth_model_from_song

    model = _truth_model_from_song()
    ratio, line, complete = rssrun.metric_values(model, model)
    assert ratio == 1
    assert line == 1
    assert complete


@pytest.mark.skipif(
    not shutil.which("ffprobe") or not shutil.which("ffmpeg"), reason="ffmpeg required"
)
def test_real_pipeline(tmp_path, monkeypatch):
    from test_pipeline import SONG, _stereo, _truth_model_from_song
    from usn import codec, pipeline

    root, work = tmp_path / "corpus", tmp_path / "work"
    root.mkdir()
    work.mkdir()
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    _stereo(SONG, root / "fix.wav")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(root / "fix.wav"),
            "-metadata",
            "lyrics=la la la la\nla la la",
            str(root / "fix.flac"),
        ],
        check=True,
    )
    model = _truth_model_from_song()
    model["media"]["audio"] = "fix.flac"
    for voice in model["voices"]:
        for line in voice["lines"]:
            for note in line["notes"]:
                note["text"] = "la "
    (root / "song.txt").write_bytes(codec.write(model))
    recs = corpus.build_manifest(root)
    manifest, split = tmp_path / "manifest.jsonl", tmp_path / "split.json"
    manifest.write_text(corpus.manifest_lines(recs))
    split.write_text(json.dumps({"ho_ids": [r["id"] for r in recs]}))
    rss.build(manifest, split, work / "rss", root, work)
    original = pipeline.run_pipeline

    def checked_pipeline(audio, lyrics, **kwargs):
        assert [p.name for p in audio.parent.iterdir()] == ["input.wav"]
        assert lyrics.split() in ([], ["la"] * 7)
        return original(audio, lyrics, **kwargs)

    monkeypatch.setattr(pipeline, "run_pipeline", checked_pipeline)
    result = rssrun.run(work / "rss", manifest, work / "run", root, work, "centre", 0, 0, 0)
    for variant in ("V1", "V2"):
        item = result["reports"]["language"]["variants"][variant]
        assert item["all"]["total"]["n"] == 1
        assert item["all"]["total"]["k"] == 1
