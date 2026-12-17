# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Hash-pinned fetch of freely licensed songs and model weights (DR-DX06, DR-DX07; WP-M1-26).

Manifests live in tools/fixtures/*.yaml. Media and weights are downloaded into
$USN_WORK_DIR/cache/<sha256>/<file> and $USN_MODEL_DIR/<model>/<revision>/<file>, never in the repo.
Fail closed: a file whose SHA-256 differs from the manifest is deleted and reported, never kept.
"""

import hashlib
import os
import urllib.request
from pathlib import Path

from usn.paths import REPO_ROOT

# A packed folder without a checkout (usn-rcsim-cal pack) carries the manifests inside the package.
_PACKED = Path(__file__).parent / "data" / "fixtures"
MANIFEST_DIR = _PACKED if _PACKED.is_dir() else REPO_ROOT / "tools" / "fixtures"
USER_AGENT = "usn-fixtures"
CHUNK = 1 << 20


class FetchError(Exception):
    """Manifest, transport or hash failure; the offending file is not left on disk."""


class NetworkError(FetchError):
    """The download itself failed (no network, HTTP error); nothing was received to verify."""


def parse_yaml(text: str) -> dict:
    """Restricted YAML: top-level `key: value`, and `key:` followed by `  - k: v` flat mappings."""
    out: dict = {}
    items: list[dict] | None = None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        body = line.lstrip()
        if line.startswith("  - "):
            if items is None:
                raise FetchError(f"line {n}: list item outside a list")
            items.append({})
            body = body[2:]
        elif line.startswith("    "):
            if not items:
                raise FetchError(f"line {n}: continuation outside a list item")
        elif line[0] == " ":
            raise FetchError(f"line {n}: unsupported indentation")
        key, sep, val = body.partition(":")
        val = val.strip()
        if not sep or not key.strip():
            raise FetchError(f"line {n}: expected 'key: value'")
        if line.startswith("  ") and items:
            items[-1][key.strip()] = val
        elif not val:
            items = out[key.strip()] = []
        else:
            out[key.strip()] = val
            items = None
    return out


def load_manifest(name: str, root: Path = MANIFEST_DIR) -> dict:
    return parse_yaml((root / name).read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


def fetch_file(url: str, sha256: str, dest: Path, opener=urllib.request.urlopen) -> dict:
    """Ensure `dest` holds the file with `sha256`; re-verify a cached copy, else download."""
    if dest.is_file():
        if sha256_file(dest) == sha256:
            return {"path": str(dest), "cached": True, "sha256": sha256}
        dest.unlink()  # corrupt cache entry: never trusted
    if not url.startswith("https://"):
        raise FetchError(f"refusing non-https URL: {url}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + f".part{os.getpid()}")
    h = hashlib.sha256()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with opener(req, timeout=60) as r, part.open("wb") as f:
            while chunk := r.read(CHUNK):
                h.update(chunk)
                f.write(chunk)
        if h.hexdigest() != sha256:
            raise FetchError(f"sha256 mismatch for {url}: expected {sha256}, got {h.hexdigest()}")
        part.replace(dest)
    except OSError as e:
        raise NetworkError(f"download failed for {url}: {e}") from e
    finally:
        part.unlink(missing_ok=True)
    return {"path": str(dest), "cached": False, "sha256": sha256}


def song_path(work: Path, song: dict) -> Path:
    return work / "cache" / song["sha256"] / song["file"]


def model_dir(models: Path, manifest: dict) -> Path:
    return models / manifest["model"] / manifest["revision"]


def songs_by_id(manifest: dict) -> dict[str, dict]:
    return {s["id"]: s for s in manifest["songs"]}


def fetch_songs(work: Path, ids: list[str] | None = None, opener=urllib.request.urlopen) -> list:
    songs = songs_by_id(load_manifest("free-songs.yaml"))
    unknown = [i for i in ids or [] if i not in songs]
    if unknown:
        raise FetchError(f"unknown song id(s): {', '.join(unknown)}")
    res = []
    for i in ids or list(songs):
        s = songs[i]
        res.append({"id": i, **fetch_file(s["url"], s["sha256"], song_path(work, s), opener)})
    return res


def fetch_model(models: Path, manifest_name: str, opener=urllib.request.urlopen) -> list:
    m = load_manifest(manifest_name)
    d = model_dir(models, m)
    return [
        {"file": f["file"], **fetch_file(f["url"], f["sha256"], d / f["file"], opener)}
        for f in m["files"]
    ]
