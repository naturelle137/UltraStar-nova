# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import hashlib
import json
import math
from pathlib import Path

from usn import codec, fixtures, reftrack


def test_frozen_parameters():
    assert hashlib.sha256(reftrack.PARAMS.read_bytes()).hexdigest() == (
        "dd36ff4e9286373ddb06f5de1e67ca69a488b3fe3518ea4d7a42409b243b1fcf"
    )


def test_synthetic_truth_and_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    model = codec.parse(fixtures.txt_fixtures()["version-modern"][0]).model
    notes = model["voices"][0]["lines"][0]["notes"][:2]
    model["voices"][0]["lines"] = [{"notes": notes}]
    for i, note in enumerate(notes):
        note.update(start_s=0.5 + i, duration_s=0.6, pitch=69 + i * 3)
    result = fixtures.write_synth(
        tmp_path, "known", model, "perfect", None, timbre="pure", vibrato_cents=0
    )
    wav = result["wav"]
    truth = json.loads((tmp_path / "known.perfect.truth.json").read_text())
    out = tmp_path / "ref.json"
    assert reftrack.main(["run", "--wav", wav, "--out", str(out)]) == 0
    capsys.readouterr()
    first = out.read_bytes()
    data = json.loads(first)
    for n in truth["notes"]:
        frames = [f for f in data["frames"] if n["start_s"] + 0.1 < f["t_s"] < n["end_s"] - 0.1]
        assert frames
        assert all(abs(1200 * math.log2(f["f0_hz"] / n["f0_hz"])) < 30 for f in frames)
        assert min(abs(t - n["start_s"]) for t in data["onsets_s"]) < 0.08
    assert reftrack.main(["run", "--wav", wav, "--out", str(out)]) == 0
    assert out.read_bytes() == first
    capsys.readouterr()
    cmd = ["spot-check", "--input", str(out), "--seed", "12", "--count", "3"]
    assert reftrack.main(cmd) == 0
    sample = capsys.readouterr().out
    assert len(json.loads(sample)["frames"]) == 3
    assert reftrack.main(cmd) == 0
    assert capsys.readouterr().out == sample
    assert reftrack.main(["run", "--wav", wav, "--out", str(tmp_path.parent / "escape.json")]) == 2
    before = Path(wav).read_bytes()
    alias = tmp_path / "alias.wav"
    alias.hardlink_to(wav)
    for target in (Path(wav), alias):
        assert reftrack.main(["run", "--wav", wav, "--out", str(target)]) == 2
    assert Path(wav).read_bytes() == before
