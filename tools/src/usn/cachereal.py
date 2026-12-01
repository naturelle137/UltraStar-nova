# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Evict real preparation stage cache entries (DR-HW08, DR-IF04, RDY-35).

Run ``python -m usn.cachereal --store STORE --usage JSON --budget BYTES [--apply]``.
USAGE maps song IDs to {"last_use": number, "pinned": boolean}. All paths and the
readiness store must be under USN_WORK_DIR. Dry run is the default.

Prototype assumptions: preparation and eviction are mutually exclusive; one readiness
store accounts for the whole stage cache. A cache entry with unknown ownership is
protected. Missing or invalid stage chains are protected conservatively. A journal
is resumed before planning a new apply, with its original budget and selection; current
pins and protected states retain entries. Older journals conservatively protect all
selected entries if any selected owner is protected.
"""

import argparse
import json
import os
import sys
from pathlib import Path

from usn import cachepolicy, prepverdict, readiness, stages
from usn.paths import PathError, fail_json, resolve


class _Done(Exception):
    pass


class _Reader(prepverdict.Runner):
    """Use the real runner's inputs and dependencies without running or writing stages."""

    def __init__(self, songs, inputs_dir):
        super().__init__(prepverdict.new_chain(), inputs_dir, variant="centre", theta=0)
        self.songs = songs
        self.keys = []
        self.last = None

    def _songs(self):
        return self.songs

    def _stage(self, stage, inputs):
        params = stages.parameters_hash(inputs)
        key = stages._hash(
            stages._json([stages._hash(inputs.audio.read_bytes()), stage.id, stage.version, params])
        )
        self.keys.append(key)
        path = resolve("USN_WORK_DIR") / "stage-cache" / (key + ".json")
        envelope = json.loads(path.read_bytes())
        if envelope["key"] != key or envelope["checksum"] != stages._hash(
            stages._json(envelope["result"])
        ):
            raise ValueError("invalid cache entry")
        result = stages._decode(envelope["result"])
        stages._validate(result, stage, params)
        result.cache_key = key
        if stage.id == self.last:
            raise _Done
        return result

    def keys_for(self, song):
        self.keys = []
        side = self.sidecar(song)
        self.last = "assemble" if side["lyrics"] else "beatgrid"
        try:
            self.run(song, lambda *_: None)
        except _Done:
            return self.keys, True
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return self.keys, False
        return self.keys, False


def _store(path, work):
    path = path.resolve()
    if path == work or not path.is_relative_to(work):
        raise ValueError("store must be inside USN_WORK_DIR")
    data = json.loads(path.read_text())
    if data["format"] != readiness.FORMAT:
        raise ValueError("unknown store format")
    return path, data


def manifest(cache, work, data, usage):
    """Build policy entries from existing files and reconstructed real stage keys."""
    reader = _Reader(data["songs"], work / "prepverdict" / "inputs")
    owners = {}
    uncertain = False
    for song, rec in data["songs"].items():
        if rec["state"] in (readiness.CLASSIC_VALID, readiness.CLASSIC_INVALID):
            continue
        if "audio" not in rec:
            continue
        if Path(rec["audio"]).resolve().is_relative_to(cache):
            raise ValueError("source audio must be outside the cache")
        keys, complete = reader.keys_for(song)
        uncertain |= not complete
        for key in keys:
            owners.setdefault(key, []).append(song)
    entries = []
    for path in sorted(cache.glob("*.json")):
        if path.is_symlink() or not path.is_file():
            raise ValueError("cache contains unsafe entry")
        key = path.stem
        songs = owners.get(key, [])
        protected = (
            uncertain
            or not songs
            or any(
                usage[s]["pinned"] or data["songs"][s]["state"] in cachepolicy._PROTECTED
                for s in songs
            )
        )
        last = max((usage[s]["last_use"] for s in songs), default=0)
        state = data["songs"][songs[0]]["state"] if songs else None
        entries.append(
            cachepolicy.Entry(
                key,
                path.stat().st_size,
                last,
                "current",
                songs[0] if songs else None,
                state,
                protected,
            )
        )
    return entries, owners


def execute(store, usage, budget, apply=False, hook=None):
    work = resolve("USN_WORK_DIR")
    store, data = _store(Path(store), work)
    cache = cachepolicy.safe_cache_dir(work / "stage-cache", work)
    journal = work / "cachereal-journal.json"
    if journal.exists():
        if not apply:
            raise ValueError("unfinished eviction; resume with --apply")
        saved = json.loads(journal.read_text())
        if saved["store"] != str(store):
            raise ValueError("unfinished eviction belongs to another store")
        result, selected, songs = saved["result"], saved["entries"], saved["songs"]
        entries = [cachepolicy.Entry(**e) for e in selected]
        owners = saved.get("owners", {e.key: songs for e in entries})
        protected = {
            e.key
            for e in entries
            if any(
                usage[s]["pinned"] or data["songs"][s]["state"] in cachepolicy._PROTECTED
                for s in owners[e.key]
            )
        }
        retained = [e for e in entries if e.key in protected and (cache / e.rel).exists()]
        result["evict"] = [e for e in result["evict"] if e["key"] not in protected]
        result["after_bytes"] += sum(e.size for e in retained)
        result["missing_bytes"] = max(0, result["after_bytes"] - result["budget"])
        result["attainable"] = result["missing_bytes"] == 0
        songs = sorted({s for e in entries if e.key not in protected for s in owners[e.key]})
    else:
        entries, owners = manifest(cache, work, data, usage)
        result = cachepolicy.plan(entries, budget, "current")
        songs = sorted({s for e in result["evict"] for s in owners.get(e["key"], [])})
        result["songs_needing_preparation"] = {s: readiness.NOT_PREPARED for s in songs}
        if not apply or not result["evict"]:
            return result
        keys = {e["key"] for e in result["evict"]}
        entries = [e for e in entries if e.key in keys]
        payload = {
            "store": str(store),
            "result": result,
            "songs": songs,
            "entries": [vars(e) for e in entries],
            "owners": {e.key: owners[e.key] for e in entries},
        }
        tmp = journal.with_suffix(".tmp")
        with tmp.open("w") as f:
            json.dump(payload, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, journal)
    orch = readiness.Orchestrator.__new__(readiness.Orchestrator)
    orch.path, orch.songs, orch.pipeline = store, data["songs"], data["pipeline"]
    for song in songs:
        if orch.songs[song]["state"] != readiness.NOT_PREPARED:
            if orch.songs[song]["state"] in cachepolicy._PROTECTED:
                raise ValueError("selected song became protected")
            orch.invalidate_source(song)
    result["applied"] = cachepolicy.apply(result, entries, cache, hook=hook)
    if all(x["status"] in ("deleted", "vanished") for x in result["applied"]):
        journal.unlink()
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--store", required=True, type=Path)
    ap.add_argument("--usage", required=True, type=Path)
    ap.add_argument("--budget", required=True, type=int)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)
    try:
        result = execute(args.store, json.loads(args.usage.read_text()), args.budget, args.apply)
        print(json.dumps(result))
        return 0 if result["attainable"] else 1
    except PathError as e:
        return fail_json(e)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
