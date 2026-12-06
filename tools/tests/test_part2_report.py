# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
from pathlib import Path
from types import SimpleNamespace


def test_report_excludes_individual_results(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(
        str(Path(__file__).resolve().parents[2] / "experiments/DR-EX04-live-pitch")
    )
    import part2

    run = tmp_path / "runs" / "eval"
    run.mkdir(parents=True)
    aggregate = {"n": 2, "mean": 0.5, "ci95": [0.2, 0.8]}
    evaluation = {
        "per_recording_A": {"song-id": 0.5},
        "capture": {"song-id": {"gain": 1}},
        "paired_ds_rec_r_A": {
            "a - b": {"rpa": {"per_recording": aggregate, "per_song": aggregate}}
        },
    }
    (run / "eval.json").write_text(json.dumps(evaluation))
    (run / "manifest.json").write_text(json.dumps({"git_commit": "abc"}))
    monkeypatch.setattr(part2.p1, "work_dir", lambda: tmp_path)
    out = tmp_path / "report.json"
    assert part2.cmd_report(SimpleNamespace(eval="eval", cpu=[], out=out)) == 0
    report = json.loads(out.read_text())
    assert "per_recording" not in out.read_text()
    assert "per_song" not in out.read_text()
    assert "song-id" not in out.read_text()
    assert report["paired_ds_rec_r_A"]["a - b"]["rpa"] == {
        f"{level}_{key}": value
        for level in ("recording", "song")
        for key, value in aggregate.items()
    }
