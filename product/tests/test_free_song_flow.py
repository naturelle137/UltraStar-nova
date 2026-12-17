# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""AC-P3 row 7 (WP-M4-12, ML-E1, ML-E5): the user flow of ML-P3 on a real, freely licensed song.
One audio file (FSS-02, fetched by URL and SHA-256 into the cache, never committed; an excerpt as
FLAC, the product decodes no Vorbis) is dropped into an empty song folder; the game scans it, shows
it as not prepared, prepares it through the product queue (preparing -> prepared, verdict and flag
SCORING_CONTOUR), and the player plays it with a synthetic take as the microphone: an in-tune take
(the contour of the prepared song rendered at test time) scores above 0, silence scores 0, both
result screens carry the contour label; the same flow on a classic fixture shows none. Every step
is a controller event (free_song_probe.gd).

Worker: the stub of this file by default (CI); `USN_FLOW_WORKER=installed` runs the installed worker
with the models of USN_MODEL_DIR (host run, no stub). Without the file in the cache and without a
network the test is skipped with that reason; in CI that is a failure.
"""

import json
import os
import subprocess

import pytest
from free_song import (
    SECONDS,
    SONG_ID,
    Unavailable,
    drop_song,
    fetch_song,
    have_ffmpeg,
    prepared_contour,
    render_take,
    stub_worker,
)
from test_gameflow import make_library
from test_headless import PROJECT, godot

PROBE = PROJECT.parent / "tests" / "free_song_probe.gd"
STATES = ["not-prepared", "preparing", "playable-reduced"]  # prepared, reduced: scored by contour (ADR-0034)
CI = bool(os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"))
WORKERS = ["stub", pytest.param("installed", marks=pytest.mark.skipif(
    os.environ.get("USN_FLOW_WORKER") != "installed",
    reason="host run only: USN_FLOW_WORKER=installed and USN_MODEL_DIR (the installed worker, no stub)"))]


@pytest.fixture(scope="module")
def free_song(tmp_path_factory):
    assert have_ffmpeg(), "ffmpeg is required for the audio of the flow"
    try:
        return fetch_song(tmp_path_factory.mktemp("work"))
    except Unavailable as e:
        if CI:
            pytest.fail(f"CI must have the song (cache key = SHA-256) or the network: {e}")
        pytest.skip(str(e))


def run_probe(tmp, root, mic, *extra, timeout=600):
    r = subprocess.run(
        [godot(), "--headless", "--path", str(PROJECT), "--script", str(PROBE), "--",
         "--usn-audio=null", "--usn-skip-start", f"--usn-event-log={tmp / 'events.jsonl'}",
         f"--usn-config-dir={tmp / 'cfg'}", f"--usn-lib={root}", f"--usn-mic={mic}", *extra],
        capture_output=True, text=True, timeout=timeout)  # fmt: skip
    line = next((x for x in r.stdout.splitlines() if x.startswith("FREESONG ")), None)
    assert line, r.stdout[-1500:] + r.stderr[-1500:]
    assert "SCRIPT ERROR" not in r.stderr and "ERROR:" not in r.stderr, r.stderr[-1500:]
    return json.loads(line[len("FREESONG ") :])


@pytest.mark.parametrize("worker", WORKERS)
def test_dropped_free_song_is_prepared_played_and_scored(tmp_path, monkeypatch, free_song, worker):
    monkeypatch.delenv("USN_PREP_CMD", raising=False)
    root = tmp_path / "songs"
    dropped = drop_song(root, free_song)
    assert [p.name for p in root.iterdir()] == [dropped.name]
    if worker == "stub":
        monkeypatch.delenv("USN_MODEL_DIR", raising=False)
        monkeypatch.setenv("USN_PREP_CMD", stub_worker(tmp_path, dropped))
    else:
        assert os.environ.get("USN_MODEL_DIR"), "the installed worker needs USN_MODEL_DIR (ADR-0021)"
        assert (PROJECT / "bin" / "usn-prep").is_file(), "build.sh installs the worker launcher"
    silence = render_take({"frames": []}, tmp_path / "silence.wav", "silence")

    # 1. silence: the entry is not prepared, is prepared on confirm, and its result scores 0
    quiet = run_probe(tmp_path, root, silence)
    assert quiet["states"] == STATES, (quiet["states"], quiet["readiness"])  # not prepared, preparing, prepared: in this order
    row = quiet["row"]
    assert row["audio_only"] and row["valid"] and row["contour"], row
    assert row["flags"][-1] == "SCORING_CONTOUR", row  # the flag shown on the song
    assert quiet["readiness"]["state"] == "playable-reduced", quiet["readiness"]
    assert (quiet["playing"], quiet["screen"]) == (True, "result"), quiet
    assert quiet["score"]["mode"] == "contour" and quiet["score"]["points"] == 0, quiet["score"]
    assert quiet["card"]["contour_label"], quiet["card"]

    # 2. the in-tune take: the contour the product stored, sung back; kept result, no second preparation
    take = render_take(prepared_contour(tmp_path / "cfg"), tmp_path / "in-tune.wav", "in-tune")
    sung = run_probe(tmp_path, root, take)
    assert sung["states"] == ["playable-reduced"], sung["states"]  # the stored result, nothing prepared again
    assert (sung["playing"], sung["screen"]) == (True, "result"), sung
    assert sung["score"]["mode"] == "contour" and sung["score"]["points"] > 0, sung["score"]
    assert sung["score"]["points"] > quiet["score"]["points"]
    assert sung["card"]["contour_label"], sung["card"]
    assert sung["sung_s"] > 5, sung["sung_s"]  # the song was played in real time, not skipped

    # 3. the same flow on a classic fixture: no label, scored by notes
    lib, wav = make_library(tmp_path / "classic")
    (tmp_path / "classic-run").mkdir()
    classic = run_probe(tmp_path / "classic-run", lib, wav)
    assert classic["states"] == ["classic-valid"], classic["states"]
    assert classic["score"]["mode"] == "notes" and classic["score"]["points"] > 0, classic["score"]
    assert classic["card"]["contour_label"] is False and not classic["row"]["contour"], classic
    print(f"{SONG_ID} {worker}: silence {quiet['score']['points']}, in-tune {sung['score']['points']}")
