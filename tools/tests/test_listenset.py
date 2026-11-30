# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Synthetic end-to-end checks for DS-LISTEN selection and cutting."""

import json
import wave

import pytest

from usn import corpus, evalrun, gt, listening, listenset


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    records, inputs = [], {}
    for i in range(22):
        sid = f"song{i:02}"
        records.append(
            {"id": sid, "language": "en" if i < 11 else "de", "year": 2000, "bpm": 120, "voices": 1}
        )
        notes = [
            {"voice": 0, "onset_s": float(t), "offset_s": t + 0.5, "pitch": 60 + t % 3}
            for t in (3, 4, 5, 15, 16, 17)
        ]
        (tmp_path / f"{sid}.json").write_text(json.dumps({"schema": gt.SCHEMA, "notes": notes}))
        sources = {}
        for name in ("candidate", listening.LOW):
            wav = tmp_path / f"{sid}-{name}.wav"
            with wave.open(str(wav), "wb") as w:
                w.setparams((1, 2, 10, 0, "NONE", "not compressed"))
                w.writeframes(b"".join(n.to_bytes(2, "little") for n in range(400)))
            sources[name] = wav.name
        inputs[sid] = {"notes": f"{sid}.json", "sources": sources}
    manifest = tmp_path / "manifest.jsonl"
    manifest.write_text(corpus.manifest_lines(records))
    split = tmp_path / "split-v1.json"
    split.write_text(
        json.dumps(
            {
                "manifest_sha256": corpus.load_manifest(manifest)[1],
                "dev_ids": [r["id"] for r in records],
                "ho_ids": [r["id"] for r in records],
            }
        )
    )
    inp = tmp_path / "inputs.json"
    inp.write_text(json.dumps(inputs))
    return tmp_path, manifest, split, inp


def test_select_cut_and_reproduce(setup):
    work, manifest, split, inputs = setup
    a = listenset.run(manifest, split, "dev", inputs, 7, "out1")
    b = listenset.run(manifest, split, "dev", inputs, 7, "out2")
    assert a == b and len(a["selected"]) == 20
    assert all(v["selected"] == 10 for v in a["strata"].values())
    key = listening.load_key(work / "out1/key.json")
    for item, _meta in key["items"].items():
        with wave.open(str(work / "out1" / f"{item}.wav"), "rb") as wav:
            assert wav.getnframes() == 300
            assert int.from_bytes(wav.readframes(1), "little") == 30
    assert len(key["items"]) == 40
    with pytest.raises(ValueError, match="already exists"):
        listenset.run(manifest, split, "dev", inputs, 7, "out1")


def test_reasons_and_no_fill(setup):
    work, manifest, split, inputs = setup
    for i in range(3):
        path = work / f"song{i:02}.json"
        path.write_text(json.dumps({"schema": gt.SCHEMA, "notes": []}))
    result = listenset.run(manifest, split, "dev", inputs, 1, "out")
    assert result["reason"] == "TOO_FEW_SONGS" and result["eligible"] == 19
    assert set(result["rejected"].values()) == {"NO_NOTES"}
    assert not (work / "out").exists()


def test_held_out_requires_matching_unused_entry_before_songs(setup, monkeypatch):
    work, manifest, split, inputs = setup
    ledger = work / "ledger.jsonl"
    monkeypatch.setattr(evalrun, "LEDGER", ledger)
    with pytest.raises(ValueError, match="purpose"):
        listenset.run(manifest, split, "ho", inputs, 7, "out")
    with pytest.raises(evalrun.EvalError, match="ledger entry"):
        listenset.run(manifest, split, "ho", inputs, 7, "out", "gate")
    from usn import report

    metrics = report.parse_metrics()
    entry = evalrun.ledger_add(
        kpi="SP-K1",
        strand="F3",
        milestone="M1",
        method=listenset.METHOD,
        purpose="gate",
        split_version=split.stem,
        metrics=metrics,
        path=ledger,
    )
    assert listenset.run(manifest, split, "ho", inputs, 7, "out", "gate", entry["id"])["ok"]
    with pytest.raises(evalrun.EvalError, match="already used"):
        listenset.run(manifest, split, "ho", inputs, 7, "other", "gate", entry["id"])


def test_short_audio_and_cli(setup, capsys):
    work, manifest, split, inputs = setup
    data = json.loads(inputs.read_text())
    for path in data["song00"]["sources"].values():
        with wave.open(str(work / path), "wb") as w:
            w.setparams((1, 2, 10, 0, "NONE", "not compressed"))
            w.writeframes(bytes(200))
    assert (
        listenset.main(
            [
                "--manifest",
                str(manifest),
                "--split-file",
                str(split),
                "--split",
                "dev",
                "--inputs",
                str(inputs),
                "--seed",
                "4",
                "--out",
                "cli",
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["rejected"] == {"song00": "SHORT_AUDIO"}
