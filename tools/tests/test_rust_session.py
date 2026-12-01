# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Rust core session (product/core/crates/session) vs usn.pauseloop.Session (ML-C4, DR-AP03)."""

import json
import random
import shutil
import subprocess

import pytest

from usn import loopref, pauseloop, reftrack
from usn.highscores import HighscoreStore
from usn.paths import REPO_ROOT
from usn.pauseloop import Session

CRATE = REPO_ROOT / "product" / "core" / "crates" / "session"
SEEDS = range(220)
COMMANDS = ("pause", "resume", "restart", "abort", "finish")


@pytest.fixture(scope="module")
def rust_session(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-session-target")
    manifest = str(CRATE / "Cargo.toml")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", manifest, "--target-dir", str(target)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    return str(target / "debug" / "usn-session")


@pytest.fixture(scope="module")
def song(tmp_path_factory):
    base = tmp_path_factory.mktemp("rs")
    root = loopref.build_library(base / "library")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("USN_WORK_DIR", str(base))
        _, song_hash, model, _ = loopref._select(root, "ok-song")
    frames = reftrack.track(loopref._take_wav(base, model, "perfect", None))["frames"]
    take = [[f["t_s"], f["f0_hz"], f["confidence"]] for f in frames]
    return model, take, song_hash, pauseloop._song_end_ms(model)


def script(seed, end_ms):
    """Random steps: all commands, invalid steps, commands after the end, input while paused."""
    rng = random.Random(seed)
    steps = []
    for _ in range(rng.randint(1, 40)):
        r = rng.random()
        if r < 0.5:
            ms = rng.choice([10, 10, 20, 50, 100, 250, end_ms // 3, end_ms, 5, 15, -10, 0])
            steps.append({"advance": ms, "junk": rng.randint(0, 3)})
        else:
            steps.append({"command": rng.choice(COMMANDS)})
    return steps


def reference(model, take, song_hash, steps, tmp_path):
    s = Session(model, take, HighscoreStore(tmp_path / "hs.json"), song_hash=song_hash)
    replies = []
    for st in steps:
        if "advance" in st:
            r = s.advance(st["advance"], [[0.0, 440.0, 1.0]] * st["junk"])
        else:
            r = s.command(st["command"])
        replies.append({"ok": r.ok, "code": r.code, "state": r.state})
    rec = s.record()
    return {
        "replies": replies,
        "state": s.state,
        "song_ms": s.song_ms,
        "wall_ms": s.clock.t_ms,
        "dropped": s.dropped,
        "frames": len(s.frames),
        "running_score": s.running_score(),
        "score": rec["score"],
        "log": s.log,
    }


def rust(binary, model, take, steps):
    req = {"model": json.dumps(model), "frames": take, "steps": steps}
    p = subprocess.run([binary], input=json.dumps(req), capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


@pytest.mark.parametrize("seed", SEEDS)
def test_matches_reference_session(rust_session, song, tmp_path, seed):
    model, take, song_hash, end_ms = song
    steps = script(seed, end_ms)
    assert rust(rust_session, model, take, steps) == reference(
        model, take, song_hash, steps, tmp_path
    )


def test_abort_reaches_list_from_every_open_state(rust_session, song):
    model, take, _, _ = song
    for prefix in ([], [{"command": "pause"}], [{"advance": 100}], [{"command": "restart"}]):
        out = rust(rust_session, model, take, [*prefix, {"command": "abort"}])
        assert out["state"] == "LIST" and out["score"] is None


def test_malformed_input_exits_2_without_output(rust_session):
    for bad in ("", "{", "[]", '{"model":"{}","frames":[],"steps":[]}'):
        p = subprocess.run([rust_session], input=bad, capture_output=True, text=True)
        assert p.returncode == 2 and p.stdout == "" and "panicked" not in p.stderr
