# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The installable artefact (WP-M3-10, ADR-0037): `package.sh` builds the relocatable tarball from
the checkout; extracted outside the checkout and run without uv or any build tool on PATH it plays
a DS-FIX song to the result screen and prepares a plain audio file with its own worker bundle. The
engine in it is the export template, notices and SBOM cover the whole release build, and nothing in
it points back into the checkout. Needs the pinned export template (downloaded once, then cached in
~/.cache/usn-godot-templates; see package.sh).
"""

import json
import os
import subprocess
import tarfile
from pathlib import Path

import pytest
from test_headless import MIC_SONG, godot, send
from test_prepare import jobs, library, wait_verdict
from test_scoring import performance
from test_songlist import open_songs, prepare_focused, quit_clean, wait_ready, wait_screen

from usn import fixtures  # noqa: F401  (performance() writes the DS-FIX audio set)

ROOT = Path(__file__).resolve().parents[2]
BARE_PATH = "/usr/bin:/bin"  # no uv, no cargo, no checkout tools


@pytest.fixture(scope="module")
def artefact(tmp_path_factory):
    """The tarball built by package.sh, extracted into a fresh directory outside the checkout."""
    base = tmp_path_factory.mktemp("package")
    out = base / "out"
    p = subprocess.run(
        [ROOT / "product" / "package.sh", out], capture_output=True, text=True, timeout=3600, check=False
    )
    assert p.returncode == 0, p.stdout + p.stderr
    tarball = out / "usn-nova.tar.xz"
    assert tarball.is_file()
    assert (out / "usn-nova.tar.xz.sha256").read_text().split()[0]
    where = base / "elsewhere"
    where.mkdir()
    with tarfile.open(tarball) as t:
        t.extractall(where, filter="data")
    tree = where / "usn-nova"
    assert not tree.is_relative_to(ROOT)
    return tree


def start_packaged(tree: Path, tmp_path: Path, *extra: str):
    """The artefact's launcher in the state a player has it: HOME of its own, no build tools."""
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    env = {"PATH": BARE_PATH, "HOME": str(home)}
    args = [tree / "usn-nova", "--headless", "--", "--usn-audio=null", "--usn-control", "--usn-skip-start"]
    args += [f"--usn-event-log={tmp_path / 'events.jsonl'}", f"--usn-config-dir={tmp_path / 'cfg'}", *extra]
    return subprocess.Popen(
        args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env
    )


def test_the_artefact_plays_a_ds_fix_song_outside_the_checkout(tmp_path, artefact):
    txt = tmp_path / "mic-song.txt"
    txt.write_text(MIC_SONG)
    wav = performance(tmp_path, txt, "perfect")
    p = start_packaged(artefact, tmp_path, f"--usn-song={txt}", f"--usn-mic={wav}")
    assert send(p, cmd="select")["ok"] and send(p, cmd="start")["ok"]
    score = wait_screen(p, "result")["score"]
    assert score["points"] > 0 and score["pitch_percent"] > 90, score
    quit_clean(p)


def test_the_artefact_prepares_a_plain_audio_file_with_its_own_worker(tmp_path, artefact):
    """The worker is found beside the executable (not through USN_PREP_CMD or the project folder)."""
    root = library(tmp_path)
    p = start_packaged(artefact, tmp_path)
    assert send(p, cmd="folder", path=str(root))["ok"]
    open_songs(p)
    wait_ready(p)
    prepare_focused(p)
    r, _stages = wait_verdict(p)
    assert r["state"] == "playable-reduced", r  # no weights are shipped: the fallback separation
    quit_clean(p)
    assert jobs(tmp_path / "cfg") == []


def test_the_engine_is_the_export_template_and_the_tree_is_complete(artefact):
    exe = artefact / "game" / "usn-nova.x86_64"
    assert exe.read_bytes()[:4] == b"\x7fELF"
    editor = Path(godot())
    assert exe.stat().st_size < editor.stat().st_size  # the editor binary is the larger one
    for rel in ("usn-nova", "game/usn-nova.pck", "game/libusn_gdext.so", "game/usn-prep", "game/usn-wishd", "game/usn-prep-env/python/bin/python3"):
        assert (artefact / rel).exists(), rel
    for lib in ("libavformat", "libavcodec", "libavutil", "libswscale"):  # LGPL: shared, soname files kept
        assert list((artefact / "game").glob(f"{lib}.so.*")), lib
    ffmpeg = artefact / "NOTICES" / "ffmpeg"
    for rel in ("COPYING.LGPLv2.1", "LICENSE.md", "COPYING.dav1d", "BUILDINFO", "build-ffmpeg.sh"):
        assert (ffmpeg / rel).is_file(), rel
    assert len(list(ffmpeg.glob("ffmpeg-*.tar.xz"))) == 1 and len(list(ffmpeg.glob("dav1d-*.tar.xz"))) == 1
    # Godot must scan neither the worker environment nor the notices of an installed game; the
    # export has no .gdignore to carry
    assert not list(artefact.rglob(".gdignore"))
    assert os.access(artefact / "usn-nova", os.X_OK) and os.access(artefact / "game" / "usn-prep", os.X_OK)


def test_notices_and_sbom_cover_the_whole_release_build(artefact):
    notices = (artefact / "NOTICES" / "NOTICES.md").read_text()
    for name in ("Godot Engine", "Nunito", "Exo 2", "numpy", "librosa", "usn-core", "FFmpeg", "dav1d"):
        assert name in notices, name
    assert (artefact / "NOTICES" / "LICENSE-AGPL-3.0").is_file()
    sbom = json.loads((artefact / "NOTICES" / "sbom.cdx.json").read_text())
    assert sbom["bomFormat"] == "CycloneDX"
    assert not [c for c in sbom["components"] if c["licenses"][0]["expression"] == "unknown"]
    assert (artefact / "game" / "usn-prep-env" / "notices" / "NOTICES.md").is_file()


def test_nothing_in_the_artefact_points_into_the_checkout(artefact):
    for f in ("usn-nova", "game/usn-prep"):
        text = (artefact / f).read_text()
        assert str(ROOT) not in text and str(artefact) not in text, f
    env = artefact / "game" / "usn-prep-env"
    needle = str(ROOT).encode()
    leaks = [
        f for f in env.rglob("*")
        if f.is_file() and not f.is_symlink() and f.suffix in {".py", ".pth", ".json", ".cfg", ""}
        and f.stat().st_size < 2_000_000 and needle in f.read_bytes()
    ]  # fmt: skip
    assert leaks == []  # compiled code (panic paths) is the business of the reproducibility check (KPI-14)


def test_install_script_in_the_tarball_installs_the_artefact_and_it_starts(tmp_path, artefact):
    """The shipped install.sh on the real tarball: the installed launcher link starts the game."""
    tarball = artefact.parents[1] / "out" / "usn-nova.tar.xz"
    prefix = tmp_path / "local"
    p = subprocess.run([artefact / "install.sh", tarball, prefix], capture_output=True, text=True, check=False)
    assert p.returncode == 0, p.stdout + p.stderr
    launcher = prefix / "bin" / "usn-nova"
    out = subprocess.run(
        [launcher, "--headless", "--quit-after", "2", "--", "--usn-audio=null", "--usn-skip-start"],
        env={"PATH": BARE_PATH, "HOME": str(tmp_path / "home")}, capture_output=True, text=True, timeout=120, check=False,
    )  # fmt: skip
    assert out.returncode == 0, out.stdout + out.stderr
    assert (prefix / "share" / "icons" / "hicolor" / "256x256" / "apps" / "io.github.naturelle137.UltraStarNova.png").is_file()
