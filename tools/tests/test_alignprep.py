# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

from test_pipeline import LYRICS, SONG, _stereo, _truth_model_from_song
from usn import alignprep, codec, pipeline


def test_comparison_export_cache_and_missing(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    wav = tmp_path / "song.wav"
    _stereo(SONG, wav)
    truth = codec.write(_truth_model_from_song())
    out = tmp_path / "work" / "out"
    result = alignprep.run(wav, LYRICS, variant="centre", stage="align", outdir=out, truth=truth)
    assert result["status"] == "ok", result
    assert result["reimport"]["ok"] and (out / "song-model.json").exists()
    assert set(result["sp_k4"]) == {"align", "lyricline"}
    assert result["stages"]["align"]["key"] != result["stages"]["lyricline"]["key"]
    again = alignprep.run(wav, LYRICS, variant="centre", stage="lyricline", truth=truth)
    assert again["status"] == "ok", again
    assert not any(
        s["ran"] for s in again["stages"].values() if s is not again["stages"]["assemble"]
    )
    assert again["stages"]["assemble"]["key"] != result["stages"]["assemble"]["key"]
    missing = alignprep.run(wav, LYRICS + "extra\n", variant="centre", stage="align", outdir=out)
    assert missing["status"] == "reduced"
    assert any("no_evidence" in s["flags"] for s in missing["placements"]["align"]["syllables"])
    assert missing["placements"]["lyricline"]["error"] == "line_count_mismatch"
    assert not list(out.iterdir())
    assert pipeline.run_pipeline(wav, LYRICS, variant="centre").status == "ok"


def test_cli_boundaries_and_report(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    wav = tmp_path / "song.wav"
    _stereo(SONG, wav)
    lyrics = tmp_path / "lyrics.txt"
    lyrics.write_text(LYRICS)
    out = tmp_path / "work" / "out"
    args = [
        "--variant",
        "centre",
        "--stage",
        "align",
        "--lyrics",
        str(lyrics),
        "--out",
        str(out),
        str(wav),
    ]
    assert alignprep.main(args) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ok"
    assert json.loads((out / "report.json").read_text())["placements"]["align"]
    args[7] = str(tmp_path / "outside")
    assert alignprep.main(args) == 1
    assert json.loads(capsys.readouterr().out)["reason"] == "output_outside_work"
