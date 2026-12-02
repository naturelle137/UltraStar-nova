# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Synthetic DS-REC-I validation checks."""

import hashlib
import json
import random
import struct
import subprocess
import sys
import wave

import pytest

from usn import takes


@pytest.fixture
def take(tmp_path):
    rng = random.Random(42)
    path = tmp_path / "take.wav"
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        w.writeframes(struct.pack("<100h", *(rng.randint(-20000, 20000) for _ in range(100))))
    return {
        "song_id": "song1",
        "singer_id": "singer1",
        "take": 1,
        "quality": "poor",
        "path": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "consent": {"reference": "record1", "scope": "local evaluation only"},
    }


def report(tmp_path, *entries):
    return takes.validate({"takes": list(entries)}, tmp_path)


def test_coverage_and_duplicates(tmp_path, take):
    second = {**take, "take": 2, "quality": "normal", "licence": "licence-id"}
    del second["consent"]
    result = report(tmp_path, take, second)
    assert result["rejected"] == []
    assert result["coverage"]["songs"] == {"count": 1, "target": 20}
    assert result["coverage"]["singers"]["count"] == 1
    assert result["coverage"]["takes_per_singer_song"]["counts"][0]["count"] == 2
    assert result["coverage"]["poor_takes"] == {"count": 1, "target": 4}
    dup = report(tmp_path, take, take)
    assert dup["accepted"] == 0
    assert all("duplicate_take" in x["reasons"] for x in dup["rejected"])


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"consent": None}, "permission_missing"),
        ({"consent": {"reference": "x", "scope": "training"}}, "permission_missing"),
        ({"name": "private"}, "personal_name_field"),
        ({"lyrics": "private"}, "unknown_field"),
        ({"path": "../outside.wav"}, "path_forbidden"),
        ({"path": "/outside.wav"}, "path_invalid"),
        ({"sha256": "0" * 64}, "hash_mismatch"),
        ({"take": True}, "entry_invalid"),
    ],
)
def test_rejections(tmp_path, take, change, reason):
    assert reason in report(tmp_path, {**take, **change})["rejected"][0]["reasons"]


def test_symlink_into_repo_rejected(tmp_path, take):
    (tmp_path / "link").symlink_to(takes.Path(__file__).resolve())
    assert "path_forbidden" in report(tmp_path, {**take, "path": "link"})["rejected"][0]["reasons"]


@pytest.mark.parametrize(
    ("channels", "rate", "samples", "reason"),
    [
        (2, 48000, [1, 2], "wav_format"),
        (1, 44100, [1], "wav_format"),
        (1, 48000, [], "wav_empty"),
        (1, 48000, [-32768], "wav_clipped"),
        (1, 48000, [32767], "wav_clipped"),
    ],
)
def test_wav_checks(tmp_path, take, channels, rate, samples, reason):
    path = tmp_path / take["path"]
    with wave.open(str(path), "wb") as w:
        w.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        w.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    take["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    assert reason in report(tmp_path, take)["rejected"][0]["reasons"]


def test_cli(tmp_path, take, monkeypatch):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"takes": [take]}))
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))
    run = subprocess.run(
        [sys.executable, "-m", "usn.takes", str(manifest)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == 0
    assert json.loads(run.stdout)["accepted"] == 1
