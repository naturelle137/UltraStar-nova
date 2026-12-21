# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Release bundle of the song preparation worker (WP-M2-38, ADR-0032, ADR-0027 (a)): the bundle
`build.sh --release` makes (bundle-prep.sh), moved to a fresh directory outside the checkout and run
without uv on PATH, prepares a synthetic song with the fallback separation (no weights are shipped)
and the game's list reports the fallback; notices and SBOM ship with it, no weights, no reference
back into the checkout.
"""

import json
import os
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
from test_headless import PROJECT, ROOT, start, send
from test_prepare import jobs, library, wait_verdict
from test_songlist import open_songs, prepare_focused, quit_clean, wait_ready

BUNDLE = ROOT / "product" / "bundle-prep.sh"
BARE_PATH = "/usr/bin:/bin"  # no uv, no checkout tools


@pytest.fixture(scope="module")
def moved(tmp_path_factory):
    """The bundle built, then moved to a fresh directory; the build directory is gone."""
    base = tmp_path_factory.mktemp("bundle")
    built, fresh = base / "built", base / "elsewhere" / "game" / "bin"
    p = subprocess.run([BUNDLE, built], capture_output=True, text=True, timeout=900, check=False)
    assert p.returncode == 0, p.stderr
    fresh.parent.mkdir(parents=True)
    shutil.move(built, fresh)
    assert not fresh.is_relative_to(ROOT)
    assert shutil.which("uv", path=BARE_PATH) is None
    return fresh


@pytest.fixture
def no_uv(monkeypatch):
    monkeypatch.setenv("PATH", BARE_PATH)
    monkeypatch.delenv("USN_MODEL_DIR", raising=False)


def test_moved_bundle_prepares_a_song_with_the_fallback_separation(tmp_path, moved, no_uv):
    from test_prepare import tune_wav

    src = tmp_path / "Testers - Plain Tune.wav"
    tune_wav(src)
    out = tmp_path / "out"
    out.mkdir()
    env = {"PATH": BARE_PATH, "HOME": str(tmp_path / "home")}
    p = subprocess.run(
        [moved / "usn-prep", "--wav", src, "--source", src, "--out", out,
         "--model-dir", tmp_path / "no-models"],
        capture_output=True, text=True, env=env, timeout=600, check=False,
    )  # fmt: skip
    assert p.returncode == 0, p.stderr
    events = [json.loads(ln) for ln in p.stdout.splitlines() if ln.startswith("{")]
    assert events[-1]["event"] == "done" and events[-1]["method"] in {"mask", "mix"}, events
    record = json.loads((out / "prep.json").read_text())
    assert record["stages"]["separate"]["fallback"] == "model_missing"
    assert "#TITLE:Plain Tune" in (out / "song.txt").read_text()


def test_moved_bundle_prepares_in_the_game_and_the_row_reports_the_fallback(tmp_path, moved, no_uv, monkeypatch):
    monkeypatch.setenv("USN_PREP_CMD", str(moved / "usn-prep"))  # wins over res://bin/usn-prep
    root = library(tmp_path)
    p, _log = start(tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    prepare_focused(p)
    r, _stages = wait_verdict(p)
    assert r["state"] == "playable-reduced", r
    s = send(p, cmd="state")["state"]["songs"]
    assert s["rows"][0]["prepared"] and s["rows"][0]["simple_separation"], s["rows"][0]
    quit_clean(p)
    assert jobs(tmp_path / "cfg") == []


def test_bundle_content(moved):
    env = moved / "usn-prep-env"
    assert (env / ".gdignore").is_file()  # Godot must not scan the environment (#546)
    launcher = (moved / "usn-prep").read_text()
    assert str(ROOT) not in launcher and str(moved) not in launcher  # relative to itself
    # nothing in the bundle points into the checkout or the build directory
    leaks = [
        f for f in env.rglob("*")
        if f.is_file() and not f.is_symlink() and f.suffix in {".py", ".pth", ".json", ".cfg", ""}
        and f.stat().st_size < 2_000_000 and str(ROOT).encode() in f.read_bytes()
    ]  # fmt: skip
    assert leaks == []
    assert not list(env.rglob("_editable*")) and not list(env.glob("python/bin/usn-*"))
    # the song model schema ships as package data of the installed (non-editable) usn
    assert list(env.rglob("usn/data/song-model-schema-v0.json"))
    # no dev tools, no weights
    names = {d.name.split("-")[0].lower() for d in env.rglob("*.dist-info")}
    assert not names & {"pytest", "ruff"}
    models = tomllib.loads((ROOT / "product/prep/src/usn_prep/models.toml").read_text())
    wanted = {Path(m["path"]).name for m in models.values()}
    assert wanted and not [f for f in env.rglob("*") if f.name in wanted]
    assert not [f for f in env.rglob("*.onnx") if f.stat().st_size > 100_000]


def test_notices_and_sbom_ship_with_the_bundle(moved):
    n = moved / "usn-prep-env" / "notices"
    text = (n / "NOTICES.md").read_text()
    for pkg in ("numpy", "librosa", "onnxruntime", "cpython", "usn-prep"):
        assert f"| {pkg} |" in text, pkg
    sbom = json.loads((n / "sbom.cdx.json").read_text())
    assert sbom["bomFormat"] == "CycloneDX"
    assert {c["name"].lower() for c in sbom["components"]} >= {"numpy", "librosa", "onnxruntime"}
    assert list((n / "licenses").glob("numpy-*/LICENSE*")) and (n / "licenses/cpython/LICENSE.txt").is_file()
    assert not [c for c in sbom["components"] if c["licenses"][0]["expression"] == "unknown"]
