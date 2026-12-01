# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Differential test: Rust library index vs. `usn.libindex` on seeded rescans (DR-N25, R-27).

Every seeded sequence builds a small synthetic library from the `usn.libfault` entries (no corpus,
media or lyrics), scans it with both implementations, then applies random add / remove / modify /
rename mutations and rescans after each step (reference: incremental `rescan`, Rust: `rescan`).
After every step the entries (path, verdict, reasons), the change sets derived from consecutive
states (added, removed, modified, renamed) must agree; reason order is immaterial
(conformance README). A failure names its seed and step. Search ranking is not compared
(open point, see the PR).
"""

import json
import os
import random
import shutil
import subprocess
import time

import pytest

from usn import libfault, libindex
from usn.paths import REPO_ROOT

CRATE = REPO_ROOT / "product" / "core" / "crates" / "library"
SEQUENCES = 120
STEPS = 6
BUDGET_S = 60


@pytest.fixture(scope="module")
def rust_bin(tmp_path_factory):
    if shutil.which("cargo") is None:
        pytest.skip("cargo not found (build in the usn-dev toolbox: ADR-0028)")
    target = tmp_path_factory.mktemp("rust-library-diff-target")
    build = subprocess.run(
        [
            "cargo", "build", "--locked",
            "--manifest-path", str(CRATE / "Cargo.toml"),
            "--target-dir", str(target),
        ],
        capture_output=True,
        text=True,
    )  # fmt: skip
    assert build.returncode == 0, build.stderr[-2000:]
    return str(target / "debug" / "usn-library")


def rust_call(binary, index_dir, request):
    env = {**os.environ, "USN_INDEX_DIR": str(index_dir)}
    p = subprocess.run(
        [binary], input=json.dumps(request), capture_output=True, text=True, env=env, check=False
    )
    assert p.returncode == 0, f"usn-library exit {p.returncode}: {p.stderr[-500:]}"
    return json.loads(p.stdout)


def _state(rows):
    return {r["path"]: (r["verdict"], sorted(r["reasons"])) for r in rows}  # order is immaterial


def change_set(before, after):
    """Path-level change set between two states; a renamed song keeps verdict and reasons."""
    gone = {p: v for p, v in before.items() if p not in after}
    new = {p: v for p, v in after.items() if p not in before}
    renamed = sorted(p for p, v in new.items() if v in gone.values())
    return {
        "added": sorted(p for p in new if p not in renamed),
        "removed": sorted(p for p in gone if gone[p] not in new.values()),
        "modified": sorted(p for p in after if p in before and before[p] != after[p]),
        "renamed": renamed,
    }


def compare(seed, step, label, ref_rows, rust_rows, ref_prev, rust_prev):
    """Assertion message naming seed and step, or None when entries and change sets agree."""
    ref, rust = _state(ref_rows), _state(rust_rows)
    if ref != rust:
        diff = {
            p: {"reference": ref.get(p), "rust": rust.get(p)}
            for p in sorted(ref.keys() | rust.keys())
            if ref.get(p) != rust.get(p)
        }
        return f"seed {seed} step {step} ({label}): entries differ: {json.dumps(diff, indent=1)}"
    if ref_prev is not None and change_set(ref_prev, ref) != change_set(rust_prev, rust):
        return f"seed {seed} step {step} ({label}): change sets differ"
    return None


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() or path.is_symlink():
        if not path.is_symlink():
            path.chmod(0o600)
        path.unlink()
    path.write_bytes(data)


def build_library(lib, seed, rng):
    entries = [e for e in libfault.build(seed) if e.path.count("/") == 0]
    pick = [e for e in entries if e.id == "ok-basic" or rng.random() < 0.35]
    for e in pick:
        libfault._write_entry(lib, e)
    return pick


def _folders(lib):
    return sorted(
        p.relative_to(lib).as_posix() for p in lib.iterdir() if p.is_dir() and not p.is_symlink()
    )


def _copy(src, dst):
    """copy2, but a file without read bits is recreated empty with the same mode."""
    try:
        return shutil.copy2(src, dst)
    except PermissionError:
        mode = os.stat(src).st_mode & 0o777
        open(dst, "wb").close()
        os.chmod(dst, mode)
        return dst


def mutate(lib, staging, rng, counter):
    """One random mutation; returns its label."""
    folders = _folders(lib)
    kind = rng.choice(["add", "copy", "remove", "rename", "txt", "audio", "extra", "unaudio"])
    if not folders and kind not in ("add",):
        kind = "add"
    pick = rng.choice(folders) if folders else None
    counter[0] += 1
    n = counter[0]
    if kind == "add":
        shutil.copytree(staging / "added-song", lib / f"added-{n}")
    elif kind == "copy":
        shutil.copytree(lib / pick, lib / f"copy-{n}", symlinks=True, copy_function=_copy)
        kind += f" {pick}"
    elif kind == "remove":
        libfault.cleanup(lib / pick)
        kind += f" {pick}"
    elif kind == "rename":
        (lib / pick).rename(lib / f"renamed-{n}")
        kind += f" {pick}"
    else:
        txts = sorted(p for p in (lib / pick).iterdir() if p.name.lower().endswith(".txt"))
        wavs = sorted(p for p in (lib / pick).iterdir() if p.suffix == ".wav" and p.is_file())
        if kind == "txt" and txts and not txts[0].is_symlink():
            src = rng.choice(["fixed-malformed-note.txt", "broken.txt"])
            _write(txts[0], (staging / src).read_bytes())
        elif kind == "audio" and wavs:
            _write(wavs[0], rng.choice([b"", (staging / "valid-audio.wav").read_bytes()]))
        elif kind == "unaudio" and wavs:
            wavs[0].chmod(0o600)
            wavs[0].unlink()
        else:
            kind = "extra"
            _write(lib / pick / f"extra-{n}.dat", b"x")
        kind += f" {pick}"
    return kind


def run_sequence(seed, binary, tmp):
    rng = random.Random(seed)
    base = tmp / f"seq-{seed}"
    lib, idx = base / "library", base / "index"
    staging = base / "staging"
    for name, body in libfault.staging(seed).items():
        _write(staging / name, body)
    lib.mkdir(parents=True)
    build_library(lib, seed, rng)
    counter = [0]
    prev_ref = prev_rust = None
    failure = None
    try:
        for step in range(STEPS + 1):
            label = "initial" if step == 0 else mutate(lib, staging, rng, counter)
            req = {"op": "scan" if step == 0 else "rescan", "root": str(lib)}
            ref = libindex.scan(lib, incremental=step > 0)
            rust = rust_call(binary, idx, req)
            ref_state = _state(ref["entries"])
            failure = compare(
                seed, step, label, ref["entries"], rust["entries"], prev_ref, prev_rust
            )
            if failure:
                break
            prev_ref, prev_rust = ref_state, _state(rust["entries"])
    finally:
        libfault.cleanup(base)
    return failure


def test_rust_library_matches_reference(rust_bin, tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    (tmp_path / "work").mkdir()
    start = time.monotonic()
    for seed in range(SEQUENCES):
        failure = run_sequence(seed, rust_bin, tmp_path)
        assert failure is None, failure
    assert time.monotonic() - start < BUDGET_S


def test_mutated_comparison_fails():
    rows = [{"path": "a", "verdict": "valid", "reasons": []}]
    bad = [{"path": "a", "verdict": "invalid", "reasons": ["LIB-AUDIO-MISSING"]}]
    assert compare(7, 3, "x", rows, rows, None, None) is None
    msg = compare(7, 3, "x", rows, bad, None, None)
    assert msg and "seed 7 step 3" in msg
    other = [{"path": "b", "verdict": "valid", "reasons": []}]
    msg = compare(7, 4, "x", other, other, _state(rows), _state(bad))
    assert msg and "change sets differ" in msg
