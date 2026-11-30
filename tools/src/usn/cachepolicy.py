# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Stage-cache eviction policy with a dry run (DR-HW08, DR-IF04, TL-K8, SP-K9, SP-F4, DR-SUB07f).

Run ``python -m usn.cachepolicy --cache DIR --manifest FILE --budget BYTES [--apply]``
(needs USN_WORK_DIR). Dry run is the default; files are deleted only with ``--apply``. Output is
one JSON object. Tooling only: no maturity credit, no product-stack choice (DR-AD01), no corpus,
no media, no measured run. The byte budget has no default (TL-K8 storage is TH-X).

``plan`` is pure: entries + budget -> ordered eviction list with a reason per entry. Order:
1. ``outdated-version`` (stage_version differs from the current one), 2. ``failed`` or
``unreferenced`` (song state failed / no song), 3. ``lru`` (least recently used first); ties by
key. Entries of queued/preparing songs, classic songs and pinned entries are never evicted. An
unattainable budget is reported as ``missing_bytes``.

Prototype assumptions (choices the specs leave open):
- C-1 Manifest JSON ``{"current_stage_version": str, "entries": [{key, size, last_use,
  stage_version, song, song_state, pinned, path?}]}``; ``path`` is relative to the cache dir
  (default ``key + ".json"``). The real stage cache stores no use metadata; the manifest
  supplies it.
- C-2 ``last_use`` is any comparable number (e.g. epoch seconds); ``song_state`` uses the
  ``usn.readiness`` state names; ``None`` means unreferenced.
- C-3 The budget bounds the sum of all entry sizes, protected entries included. Eviction stops as
  soon as the total fits.
- C-4 Protected: pinned, song_state in queued/preparing, classic-valid/classic-invalid. Source
  audio and user songs are not cache entries and are only reachable through a manifest path inside
  the cache dir, which is checked at deletion time.
- C-5 Deletion only for a path whose symlink-resolved location lies strictly inside the resolved
  cache dir, which itself lies strictly inside the resolved USN_WORK_DIR. A symlink entry or an
  escaping path is refused (``refused``), never followed.
- C-6 After eviction every affected song is reported as ``not-prepared`` (needs preparation).
- C-7 Entries whose file is gone are dropped from the plan input and listed as ``vanished``; a
  file vanishing during apply is ``vanished`` too. Deletions are independent, so an interrupted
  run is resumed by running again: finished work is not redone and the plan shrinks accordingly.
"""

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from usn import readiness as rdy
from usn.paths import PathError, fail_json, resolve

_PROTECTED = {rdy.QUEUED, rdy.PREPARING, rdy.CLASSIC_VALID, rdy.CLASSIC_INVALID}


@dataclass(frozen=True)
class Entry:
    key: str
    size: int
    last_use: float
    stage_version: str
    song: str | None = None
    song_state: str | None = None
    pinned: bool = False
    path: str | None = None

    @property
    def rel(self) -> str:
        return self.path or self.key + ".json"


def protected(e: Entry) -> bool:
    return e.pinned or e.song_state in _PROTECTED


def _rank(e: Entry, current: str) -> tuple[int, str]:
    if e.stage_version != current:
        return 0, "outdated-version"
    if e.song_state == rdy.FAILED:
        return 1, "failed"
    if e.song is None or e.song_state is None:
        return 1, "unreferenced"
    return 2, "lru"


def plan(entries, budget: int, current_stage_version: str) -> dict:
    """Pure: ordered eviction list (key, size, reason) that brings the total under `budget`."""
    if budget < 0:
        raise ValueError("budget must be >= 0")
    total = sum(e.size for e in entries)
    cands = sorted(
        (e for e in entries if not protected(e)),
        key=lambda e: (_rank(e, current_stage_version)[0], e.last_use, e.key),
    )
    evict, left = [], total
    for e in cands:
        if left <= budget:
            break
        evict.append({"key": e.key, "size": e.size, "reason": _rank(e, current_stage_version)[1]})
        left -= e.size
    by_key = {e.key: e for e in entries}
    songs = sorted({by_key[x["key"]].song for x in evict if by_key[x["key"]].song})
    return {
        "budget": budget,
        "total_bytes": total,
        "after_bytes": left,
        "evict": evict,
        "attainable": left <= budget,
        "missing_bytes": max(0, left - budget),
        "songs_needing_preparation": {s: rdy.NOT_PREPARED for s in songs},
    }


def safe_cache_dir(cache: Path, work: Path) -> Path:
    """Resolved cache dir, strictly below the resolved work dir, else ValueError (C-5)."""
    real, root = cache.resolve(), work.resolve()
    if real == root or not real.is_relative_to(root):
        raise ValueError("cache dir is not strictly below USN_WORK_DIR")
    return real


def _target(real_cache: Path, e: Entry) -> Path:
    p = real_cache / e.rel
    if p.is_symlink() or not p.resolve().is_relative_to(real_cache) or p.resolve() == real_cache:
        raise ValueError("path is a symlink or escapes the cache dir")
    return p


def scan(entries, real_cache: Path):
    """Split entries into present ones and keys of vanished ones (C-7)."""
    present, vanished = [], []
    for e in entries:
        p = real_cache / e.rel
        (present if p.is_symlink() or p.exists() else vanished).append(e)
    return present, [e.key for e in vanished]


def apply(result: dict, entries, real_cache: Path, hook=None) -> list[dict]:
    """Delete the planned entries one by one; per-entry status deleted|vanished|refused."""
    by_key = {e.key: e for e in entries}
    out = []
    for item in result["evict"]:
        try:
            p = _target(real_cache, by_key[item["key"]])
            p.unlink()
            status = "deleted"
        except FileNotFoundError:
            status = "vanished"
        except (ValueError, OSError):
            status = "refused"
        out.append({"key": item["key"], "status": status})
        if hook:
            hook(item["key"])
    return out


def load_manifest(path: Path) -> tuple[str, list[Entry]]:
    data = json.loads(path.read_text())
    return data["current_stage_version"], [Entry(**e) for e in data["entries"]]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m usn.cachepolicy", description=__doc__.splitlines()[0]
    )
    ap.add_argument(
        "--cache", required=True, help="cache dir, relative to USN_WORK_DIR or absolute"
    )
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--budget", required=True, type=int, help="byte budget (no default)")
    ap.add_argument("--apply", action="store_true", help="delete (default: dry run)")
    args = ap.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
        real = safe_cache_dir(work / args.cache, work)
        current, entries = load_manifest(args.manifest)
        present, vanished = scan(entries, real)
        result = plan(present, args.budget, current)
    except PathError as e:
        return fail_json(e)
    except (ValueError, KeyError, TypeError, OSError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2
    result |= {"ok": True, "dry_run": not args.apply, "vanished": vanished}
    if args.apply:
        result["applied"] = apply(result, present, real)
    print(json.dumps(result))
    return 0 if result["attainable"] else 1


if __name__ == "__main__":
    sys.exit(main())
