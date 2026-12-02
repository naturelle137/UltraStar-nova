# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Live pitch frame stream v0: validator, replay runner, scoring hand-off (DR-IF07)."""

import copy
import json
import sys
from pathlib import Path

import pytest

from usn import audio, frames, scoring
from usn import scoring_suite as ss

STUB = [sys.executable, str(Path(__file__).with_name("stub_frames.py"))]
EXAMPLE = ss.SCORING_DIR.parent / "frames" / "example.json"


@pytest.fixture
def wav(tmp_path):
    # 1 s: 0.4 s silence, 0.4 s loud tone, 0.2 s silence
    sr = audio.RATE
    tone = [0.5 if (i // 100) % 2 else -0.5 for i in range(int(0.4 * sr))]
    ch = [0.0] * int(0.4 * sr) + tone + [0.0] * int(0.2 * sr)
    p = tmp_path / "in.wav"
    audio.write_wav(p, [ch])
    return p


def _stream():
    return json.loads(EXAMPLE.read_text())


def _codes(s):
    return {r["code"] for r in frames.validate(s)}


def test_example_valid():
    assert frames.validate(_stream()) == []


@pytest.mark.parametrize(
    ("edit", "code"),
    [
        (lambda s: s["frames"][2].update(t_s=0.01), "RC-FR-TIME-ORDER"),
        (lambda s: s["frames"][1].pop("onset"), "RC-FR-FIELDS"),
        (lambda s: s["frames"][1].update(extra=1), "RC-FR-FIELDS"),
        (lambda s: s.update(extra=1), "RC-FR-FIELDS"),
        (lambda s: s["frames"][1].update(confidence=1.5), "RC-FR-CONFIDENCE"),
        (lambda s: s["frames"][1].update(confidence=-0.1), "RC-FR-CONFIDENCE"),
        (lambda s: s["frames"][0].update(f0_hz=200.0), "RC-FR-UNVOICED-F0"),
        (lambda s: s["frames"][1].update(f0_hz=None), "RC-FR-VOICED-NO-F0"),
        (lambda s: s.update(frame_rate_hz=0), "RC-FR-RATE"),
        (lambda s: s.update(algorithmic_delay_s=0.05), "RC-FR-DELAY"),
        (lambda s: s["frames"][2].update(t_s=0.045), "RC-FR-JITTER"),
        (lambda s: s["frames"].pop(2), "RC-FR-DROPPED"),
        (lambda s: s.update(schema="x"), "RC-FR-SCHEMA"),
    ],
)
def test_validator_rejects_with_named_reason(edit, code):
    s = copy.deepcopy(_stream())
    edit(s)
    assert code in _codes(s)


def test_rate_and_delay_required():
    for key in ("frame_rate_hz", "algorithmic_delay_s"):
        s = _stream()
        del s[key]
        assert _codes(s) == {"RC-FR-FIELDS"}


def test_stub_passes_and_is_deterministic(wav):
    res = frames.run(STUB, wav)
    assert res["ok"], res
    assert res["frames"] == 50


@pytest.mark.parametrize(
    ("mode", "code"),
    [
        ("jitter", "RC-FR-JITTER"),
        ("drop", "RC-FR-DROPPED"),
        ("reorder", "RC-FR-TIME-ORDER"),
        ("crash", "RC-FR-CRASH"),
        ("garbage", "RC-FR-OUTPUT"),
        ("random", "RC-FR-NONDETERMINISTIC"),
    ],
)
def test_mutants_fail_with_named_reason(wav, mode, code):
    res = frames.run([*STUB, "--mode", mode], wav)
    assert not res["ok"]
    assert code in {r["code"] for r in res["reasons"]}


def test_hanging_command_times_out(wav):
    res = frames.run([*STUB, "--mode", "hang"], wav, timeout_s=1.0)
    assert [r["code"] for r in res["reasons"]] == ["RC-FR-TIMEOUT"]


def test_missing_command_and_count(wav, tmp_path):
    assert frames.run(["/nonexistent/cmd"], wav)["reasons"][0]["code"] == "RC-FR-CRASH"
    s = _stream()
    assert "RC-FR-COUNT" in {r["code"] for r in frames.validate(s, 1.0)}


def test_cli(tmp_path, wav, capsys):
    assert frames.main(["validate", str(EXAMPLE)]) == 0
    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    assert frames.main(["validate", str(bad)]) == 1
    assert frames.main(["run", "--wav", str(wav), "--", *STUB]) == 0
    assert frames.main(["to-track", str(EXAMPLE)]) == 0
    assert frames.main(["to-track", str(bad)]) == 1
    capsys.readouterr()


def test_ds_syn_performance_scores_via_frames():
    """A DS-SYN performance as a frame stream scores identically to its direct pitch track."""
    model = ss.make_model(ss.CLASSIC_ROWS)
    direct = ss.syn_track(model, "perfect")
    period = 0.02
    stream = {
        "schema": frames.SCHEMA,
        "frame_rate_hz": 50,
        "algorithmic_delay_s": 0.0,
        "frames": [
            {
                "t_s": round((i + 1) * period, 6),
                "voiced": f0 is not None,
                "f0_hz": f0,
                "confidence": conf,
                "onset": False,
            }
            for i, (_, f0, conf) in enumerate(direct["frames"][1:])
        ],
    }
    assert frames.validate(stream) == []
    got = scoring.score(model, scoring.load_track(frames.to_track(stream)))
    want = scoring.score(model, scoring.load_track(direct))
    assert got == want
    assert got["total"] > 0
