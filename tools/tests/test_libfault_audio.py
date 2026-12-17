# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""KPI-03 on plain audio entries (WP-M4-11, ML-C6 L2:auto): the audio-only fault tree of
`usn.libfault` reaches its oracle in the reference scanner and in the Rust library adapter, in the
initial scan and after every add/remove/modify/rename step, with a full scan and with an
incremental rescan, and a prepared state follows the file (kept while the bytes are unchanged,
reset when they change). No corpus, media or lyrics: the files are byte stubs under tmp_path.
"""

import json
import os
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

from usn import libfault, libindex, readiness
from usn.paths import REPO_ROOT

SEED = 3
CRATE = REPO_ROOT / "product" / "core" / "crates" / "library"


@pytest.fixture
def tree(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    out = tmp_path / "audio"
    libfault.write_audio(out, SEED)
    try:
        yield (
            out,
            json.loads((out / "oracle.json").read_text()),
            json.loads((out / "mutations.json").read_text()),
        )
    finally:
        libfault.cleanup(out)


def reference_state(root, incremental):
    res = libindex.scan(root, incremental)
    assert res["errors"] == []
    return {
        "songs": [
            {"path": e["path"], "verdict": e["verdict"], "reasons": sorted(e["reasons"])}
            for e in res["entries"]
        ],
        "audio_only": [r["path"] for r in res["audio_only"]],
    }, res


def want(state):
    return {
        "songs": [{**s, "reasons": sorted(s["reasons"])} for s in state["songs"]],
        "audio_only": state["audio_only"],
    }


def test_the_oracle_is_complete_and_matches_the_tree(tree):
    out, oracle, script = tree
    assert set(oracle["catalogue"]) == set(libfault.AUDIO_CATALOGUE)
    assert all(ids for ids in oracle["catalogue"].values())
    assert [s["step"] for s in script["steps"]] == [s["step"] for s in oracle["steps"]]
    lib = out / "library"
    for e in oracle["entries"]:
        for path in e["files"]:
            assert os.path.lexists(lib / path), path
        assert {unicodedata.normalize("NFC", f) for f in e["files"]} == set(e["listed"]) | {
            unicodedata.normalize("NFC", f) for f in e["unlisted"]
        }
        assert not set(e["prepare"]) - set(e["listed"])
    # every listed file has a supported extension or is a link to one; every unlisted one is none
    for e in oracle["entries"]:
        for path in e["unlisted"]:
            f = lib / path
            assert (
                not (f.name.lower().endswith(libfault.AUDIO_EXT) and f.is_file())
                or e["id"] == "audio-beside-txt"
            ), path
    # same seed, same bytes
    again = out.parent / "again"
    libfault.write_audio(again, SEED)
    try:
        assert (again / "oracle.json").read_bytes() == (out / "oracle.json").read_bytes()
    finally:
        libfault.cleanup(again)


def test_the_cases_are_the_issue_cases(tree):
    _, oracle, _ = tree
    items = oracle["catalogue"]
    # unreadable and zero-byte audio, unsupported extension, audio beside a .txt of another name,
    # the same audio twice, odd tags and names, a file renamed, modified and removed between scans
    for item in (
        "unreadable-audio",
        "zero-byte-audio",
        "unsupported-extension",
        "audio-beside-txt",
        "same-audio-twice",
        "odd-tags",
        "odd-names",
        "scan-rename",
        "scan-modify",
        "scan-remove",
        "scan-add",
    ):
        assert items[item], item
    entry = {e["id"]: e for e in oracle["entries"]}
    assert entry["unsupported-extension"]["listed"] == []
    assert entry["audio-beside-txt"]["listed"] == []  # the folder is a song folder
    assert len(entry["same-audio-twice"]["listed"]) == 4  # every file once, no merge
    assert entry["zero-byte-audio"]["prepare"]["zero/empty.wav"] == {
        "state": "failed",
        "reason": "DECODE",
    }


def test_reference_reaches_the_oracle_on_every_step(tree):
    out, oracle, script = tree
    lib = out / "library"
    full, _ = reference_state(lib, False)
    assert full == want(oracle["initial_state"])
    inc, res = reference_state(lib, True)
    assert inc == full and res["changes"]["unchanged"] == len(full["songs"])
    assert {r["readiness"] for r in res["audio_only"]} == {readiness.NOT_PREPARED}
    for step, expect in zip(script["steps"], oracle["steps"], strict=True):
        libfault.apply_step(out, step)
        got, _ = reference_state(lib, True)
        assert got == want(expect["state"]), step
        again, _ = reference_state(lib, False)  # a full scan agrees with the incremental one
        assert again == got, step


def mark_prepared(root, paths):
    """Set the readiness of the given audio entries in the reference index (what a preparation
    run records) without touching the files."""
    idx, status = libindex._load(root)
    assert status is None
    for p in paths:
        idx["audio"][p]["readiness"] = readiness.PLAYABLE
    libindex._commit(root, idx["songs"], idx["audio"], idx["kept"])


def test_prepared_state_follows_the_file_in_the_reference(tree):
    out, oracle, script = tree
    lib = out / "library"
    libindex.scan(lib, False)
    prepared = {"plain/First.mp3", "plain/Second.WAV", "zero/empty.wav", "Root Song.mp3"}
    mark_prepared(lib, prepared)
    changed: set[str] = set()
    for step, expect in zip(script["steps"], oracle["steps"], strict=True):
        libfault.apply_step(out, step)
        res = libindex.scan(lib, True)
        state = {r["path"]: r["readiness"] for r in res["audio_only"]}
        changed |= set(expect["changed"])
        # the state belongs to the file: kept while path and bytes are unchanged, also while the
        # file is out of the library (step 10 and 11: a `.txt` beside it); a renamed file is new
        for path in prepared & set(state):
            assert state[path] == (
                readiness.NOT_PREPARED if path in changed else readiness.PLAYABLE
            ), (step, path)
        for path in set(state) - prepared:
            assert state[path] == readiness.NOT_PREPARED, (step, path)
    assert changed == {"plain/First.mp3", "zero/empty.wav"}
    assert state["plain/Second.WAV"] == readiness.PLAYABLE  # back after the `.txt` was removed


def test_a_broken_scanner_fails_the_oracle(tree, monkeypatch):
    """The comparison is not vacuous: a scanner that ignores `.m4a` files
    differs from the oracle."""
    out, oracle, _ = tree
    lib = out / "library"
    monkeypatch.setattr(libindex, "AUDIO_EXT", (".mp3", ".wav", ".flac"))
    got, _ = reference_state(lib, False)
    assert got != want(oracle["initial_state"])


@pytest.fixture(scope="module")
def rust_bin(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-audio-target")
    build = subprocess.run(
        ["cargo", "build", "--locked", "--manifest-path", str(CRATE / "Cargo.toml"),
         "--target-dir", str(target)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert build.returncode == 0, build.stderr[-2000:]
    return str(target / "debug" / "usn-library")


def rust(binary, index_dir, op, root):
    p = subprocess.run(
        [binary],
        input=json.dumps({"op": op, "root": str(root)}),
        capture_output=True,
        text=True,
        env={**os.environ, "USN_INDEX_DIR": str(index_dir)},
        check=False,
    )
    assert p.returncode == 0, p.stderr[-500:]
    out = json.loads(p.stdout)
    return {
        "songs": [
            {"path": e["path"], "verdict": e["verdict"], "reasons": sorted(e["reasons"])}
            for e in out["entries"]
        ],
        # the product keeps the on-disk spelling (it must open the file); equality is by NFC
        "audio_only": sorted(unicodedata.normalize("NFC", r["path"]) for r in out["audio_only"]),
    }


def test_rust_library_reaches_the_oracle_on_every_step(tree, rust_bin, tmp_path):
    out, oracle, script = tree
    lib = out / "library"
    index = tmp_path / "index"
    assert rust(rust_bin, index, "scan", lib) == want(oracle["initial_state"])
    assert rust(rust_bin, index, "rescan", lib) == want(oracle["initial_state"])
    for step, expect in zip(script["steps"], oracle["steps"], strict=True):
        libfault.apply_step(out, step)
        assert rust(rust_bin, index, "rescan", lib) == want(expect["state"]), step
    assert rust(rust_bin, tmp_path / "fresh", "scan", lib) == want(oracle["steps"][-1]["state"])


def test_cli_generates_the_audio_tree(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    out = work / "audio-fault"
    p = subprocess.run(
        [sys.executable, "-m", "usn.fixtures", "library-fault", "--audio-only", "--seed", "2",
         "--out", str(out)],
        capture_output=True, text=True, check=False, env={**os.environ, "USN_WORK_DIR": str(work)},
    )  # fmt: skip
    try:
        assert p.returncode == 0, p.stdout + p.stderr
        assert json.loads(p.stdout)["ok"]
        assert json.loads((out / "oracle.json").read_text())["format"] == libfault.AUDIO_FORMAT
        assert Path(out / "library").is_dir()
    finally:
        libfault.cleanup(out)
