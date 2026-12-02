# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""RSS-0 on generated audio and synthetic references."""

import json
import shutil
import subprocess
import wave

import pytest

from usn import autoplay, corpus, rss


def test_boundaries(monkeypatch, tmp_path):
    monkeypatch.setattr(rss, "tempo", lambda r, a: corpus.tempo_class(r))
    rec = {"language": " EN ", "year": 1999, "genre": "Pop", "voices": 1, "bpm": 90}

    def model(pitch, rap):
        notes = [
            {"pitch": pitch, "kind": "rap" if i < rap else "normal", "text": "la"}
            for i in range(10)
        ]
        return {"voices": [{"lines": [{"notes": notes}]}]}

    s = rss.strata(rec, model(59, 1), tmp_path, {})
    assert s == {
        "language": "en",
        "decade": "1990",
        "genre": "pop",
        "tempo": "t1",
        "vocal": "solo-rap",
        "register": "low",
    }
    rec.update(year=2000, genre="unmapped", voices=2)
    s = rss.strata(rec, model(60, 0), tmp_path, {})
    assert (s["decade"], s["genre"], s["vocal"], s["register"]) == (
        "2000",
        "unknown",
        "duet",
        "high",
    )
    assert [corpus.tempo_class({"bpm": n}) for n in (89, 90, 119, 120, 149, 150)] == [
        "t0",
        "t1",
        "t1",
        "t2",
        "t2",
        "t3",
    ]


@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="needs ffprobe")
def test_generated_library(tmp_path):
    root, work = tmp_path / "corpus", tmp_path / "work"
    root.mkdir()
    work.mkdir()
    for i in range(11):
        folder = root / str(i)
        folder.mkdir()
        with wave.open(str(folder / "audio.wav"), "wb") as w:
            w.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            w.writeframes(bytes(1600))
        (folder / "song.txt").write_text(
            f"#TITLE:Synthetic {i}\n#ARTIST:Test\n#MP3:audio.wav\n#BPM:120\n"
            "#LANGUAGE:English\n#YEAR:2000\n#GENRE:Pop\n: 0 4 0 la\nE\n"
        )
    recs = corpus.build_manifest(root)
    manifest, split = tmp_path / "manifest.jsonl", tmp_path / "split.json"
    manifest.write_text(corpus.manifest_lines(recs))
    split.write_text(json.dumps({"ho_ids": [r["id"] for r in recs]}))
    out = work / "rss"
    doc = rss.build(manifest, split, out, root, work)
    assert len(doc["songs"]) == 11 and doc["v1_n"] == 0 and rss.BIAS in doc["bias"]
    assert all(e["strata"]["language"] == "english" for e in doc["songs"])
    assert rss.build(manifest, split, work / "again", root, work) == doc
    assert not list((out / "inputs").rglob("*.txt"))
    assert len(list((out / "inputs" / "V2").rglob("*.lyrics"))) == 11
    assert all(p.read_text() == "la\n" for p in (out / "inputs" / "V2").rglob("*.lyrics"))
    expected = json.loads((out / "expected-language.json").read_text())
    report = autoplay.compute(
        json.dumps(
            {
                "song": "other",
                "variant": "V0",
                "stratum": "other",
                "verdict": "failed",
                "artefacts_complete": False,
                "manual_intervention": False,
                "sp_k6s": None,
                "sp_k4_line": None,
            }
        )
        + "\n",
        expected,
    )
    assert len(report["variants"]["V0"]["lists"]["missing"]) == 11
    with pytest.raises(FileExistsError):
        rss.build(manifest, split, out, root, work)
    with pytest.raises(ValueError):
        rss.build(manifest, split, root / "bad", root, work)
    shutil.rmtree(out)
    # Add a real embedded lyrics tag; V1 must preserve the tagged bytes.
    source = root / "0" / "audio.wav"
    tagged = root / "0" / "tagged.flac"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(source), "-metadata", "lyrics=la", str(tagged)],
        check=True,
    )
    (root / "0" / "song.txt").write_text(
        (root / "0" / "song.txt").read_text().replace("audio.wav", "tagged.flac")
    )
    recs = corpus.build_manifest(root)
    manifest.write_text(corpus.manifest_lines(recs))
    split.write_text(json.dumps({"ho_ids": [r["id"] for r in recs[:9]]}))
    doc = rss.build(manifest, split, out, root, work)
    assert doc["v1_n"] == 1
    assert next((out / "inputs" / "V1").rglob("*.flac")).read_bytes() == tagged.read_bytes()
    assert all(e["strata"]["language"] == "other" for e in doc["songs"])
