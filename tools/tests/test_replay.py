# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import hashlib
import json
import tomllib

import pytest

from usn import audio, replay


def sample(tmp_path):
    wav = tmp_path / "sample.wav"
    audio.write_wav(wav, [audio.tone(0.1)])
    digest = hashlib.sha256(wav.read_bytes()).hexdigest()
    params = replay.PARAMS.read_bytes()
    version = tomllib.loads(params.decode())["version"]
    truth = {
        "schema": "usn.reftrack/1",
        "wav_sha256": digest,
        "parameter_version": version,
        "parameter_sha256": hashlib.sha256(params).hexdigest(),
        "frames": [],
        "onsets_s": [],
    }
    (tmp_path / "truth.json").write_text(json.dumps(truth))
    manifest = {
        "schema": "usn.replay/0",
        "song_id": "synthetic",
        "wav": "sample.wav",
        "wav_sha256": digest,
        "truth": "truth.json",
        "tracker_version": version,
        "source_kind": "synthetic",
        "realism_note": "pure tone",
        "settings": {"quantum": 1024},
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest))
    return path, manifest


@pytest.mark.parametrize("mutation", ["hash", "truth", "version", "realism"])
def test_reject_invalid(tmp_path, mutation):
    path, data = sample(tmp_path)
    if mutation == "hash":
        data["wav_sha256"] = "0" * 64
    elif mutation == "truth":
        data["truth"] = "missing.json"
    elif mutation == "version":
        data["tracker_version"] = "v999"
    else:
        data["realism_note"] = ""
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        replay.validate(path, tmp_path)


def test_validate_matching_truth(tmp_path):
    path, data = sample(tmp_path)
    assert replay.validate(path, tmp_path)[0] == data


def test_replay_records_capture_and_detects_changes(tmp_path, monkeypatch):
    path, _ = sample(tmp_path)
    monkeypatch.setattr(audio, "setup", lambda channels: {"ok": True})
    monkeypatch.setattr(audio.time, "sleep", lambda _: None)

    class Process:
        def wait(self, timeout=None):
            return 0

        def poll(self):
            return 0

    monkeypatch.setattr(audio, "inject", lambda wav: Process())
    damaged = False

    def record(out, seconds, channels):
        samples, _ = audio.read_wav(tmp_path / "sample.wav")
        signal = samples[0][:]
        if damaged:
            signal[1000:2000] = [0.0] * 1000
        capture = [0.0] * 24000 + signal
        capture += [0.0] * (round(seconds * audio.RATE) - len(capture))
        audio.write_wav(out, [capture])
        return Process()

    monkeypatch.setattr(audio, "record", record)
    out = tmp_path / "record.json"
    assert replay.replay(path, tmp_path, out)["ok"]
    assert json.loads(out.read_text())["discontinuities"] == []
    damaged = True
    out = tmp_path / "damaged.json"
    assert not replay.replay(path, tmp_path, out)["ok"]
    assert json.loads(out.read_text())["discontinuities"]


def test_replay_preserves_existing_output(tmp_path, monkeypatch):
    path, _ = sample(tmp_path)
    out = tmp_path / "other-recording.wav"
    original = b"existing recording"
    out.write_bytes(original)
    with pytest.raises(FileExistsError):
        replay.replay(path, tmp_path, out)
    assert out.read_bytes() == original


def test_replay_preserves_output_created_during_capture(tmp_path, monkeypatch):
    path, _ = sample(tmp_path)
    out = tmp_path / "record.json"
    monkeypatch.setattr(audio, "setup", lambda channels: {"ok": True})
    monkeypatch.setattr(audio.time, "sleep", lambda _: None)

    class Process:
        def wait(self, timeout=None):
            return 0

        def poll(self):
            return 0

    def record(capture, seconds, channels):
        samples, _ = audio.read_wav(tmp_path / "sample.wav")
        signal = [0.0] * 24000 + samples[0]
        signal += [0.0] * (round(seconds * audio.RATE) - len(signal))
        audio.write_wav(capture, [signal])
        out.write_bytes(b"concurrent recording")
        return Process()

    monkeypatch.setattr(audio, "record", record)
    monkeypatch.setattr(audio, "inject", lambda wav: Process())
    with pytest.raises(FileExistsError):
        replay.replay(path, tmp_path, out)
    assert out.read_bytes() == b"concurrent recording"
