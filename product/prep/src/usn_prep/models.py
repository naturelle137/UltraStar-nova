# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Model manifest and installation (ADR-0033, ADR-0027), outside the game process.

    usn-prep install-models --from DIR|FILE [--model-dir DIR]

Copies every model of `models.toml` from a local source (a model directory with the manifest
paths, or the file of a single-file model) into the model directory, keeps it only when its SHA-256
matches and
writes the licence notice beside it. No download: no published location of the exports exists.
"""

import argparse
import hashlib
import os
import sys
import tomllib
from pathlib import Path

MANIFEST = tomllib.loads(Path(__file__).with_name("models.toml").read_text(encoding="utf-8"))

# REUSE-IgnoreStart
MIT = """Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
associated documentation files (the "Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the
following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial
portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT
LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO
EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER
IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE
USE OR OTHER DEALINGS IN THE SOFTWARE.
"""  # noqa: E501 - the licence text as published
# REUSE-IgnoreEnd
LICENCES = {"MIT": MIT}


def model_dir(arg: Path | None = None) -> Path:
    """`arg`, else `$USN_MODEL_DIR`, else `<data dir>/models`."""
    if arg:
        return arg
    if os.environ.get("USN_MODEL_DIR"):
        return Path(os.environ["USN_MODEL_DIR"])
    data = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")
    return Path(data) / "usn/models"


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def notice(name: str, model: dict) -> str:
    return (
        f"{name}: {Path(model['path']).name} (sha256 {model['sha256']})\n"
        f"Origin: {model['origin']}\nTraining data: {model['training_data']}\n"
        f"Licence: {model['licence']}\n\n{model['copyright']}\n\n{LICENCES[model['licence']]}"
    )


def files(model: dict) -> list[tuple[str, str]]:
    """(path in the model directory, SHA-256) of every file of a manifest entry: `path` and
    the entry's further `files` beside it."""
    folder = Path(model["path"]).parent
    return [(model["path"], model["sha256"])] + [
        ((folder / name).as_posix(), sha) for name, sha in model.get("files", {}).items()
    ]


def _copy(name: str, src: Path, dest: Path, expected: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    sha = hashlib.sha256()
    try:
        # hash what is written, so a source changing under the copy cannot slip through
        with src.open("rb") as i, part.open("wb") as o:
            while chunk := i.read(1 << 20):
                sha.update(chunk)
                o.write(chunk)
        if sha.hexdigest() != expected:
            raise ValueError(
                f"{name}: SHA-256 mismatch: {src} has {sha.hexdigest()}, expected {expected}"
            )
        os.replace(part, dest)
    finally:
        part.unlink(missing_ok=True)


def install(name: str, model: dict, source: Path, target: Path) -> str:
    """Install one model; returns what happened. `ValueError` when it cannot be installed: a file
    that is refused is not written. `source` is a model directory with the manifest paths, a
    folder that holds the files of the model, or (single-file model) the file itself."""
    dest = target / model["path"]
    state = "already installed"
    for rel, sha in files(model):
        if (target / rel).is_file() and digest(target / rel) == sha:
            continue
        src = source / rel if source.is_dir() else source
        if not src.is_file():
            raise ValueError(f"{name}: no file {src}")
        _copy(name, src, target / rel, sha)
        state = "installed"
    dest.with_name("NOTICE").write_text(notice(name, model), encoding="utf-8")
    return f"{name}: {state}: {dest}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-prep install-models", description=__doc__.split("\n")[0])
    ap.add_argument("--from", dest="source", type=Path, required=True)
    ap.add_argument("--model-dir", type=Path)
    a = ap.parse_args(argv)
    target = model_dir(a.model_dir)
    failed = 0
    for name, model in MANIFEST.items():
        try:
            print(install(name, model, a.source, target))
        except (OSError, ValueError) as e:
            print(e, file=sys.stderr)
            failed = 1
    return failed
