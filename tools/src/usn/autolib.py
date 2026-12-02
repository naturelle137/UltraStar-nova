# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Join library discovery to the preparation queue (ML-C6 auto, ML-C9, RDY-15..23).

Run ``python -m usn.autolib`` with USN_WORK_DIR set for a synthetic self-check.
Tooling only; no maturity credit, product-stack choice, corpus or measured run.

Prototype assumptions: one writer per library; content SHA-256 identifies an unambiguous
rename, while ambiguous identical files are treated as removals and additions. A scan with
errors is rejected without reconciling removals. Duration is supplied by the caller. Queue
records retain tombstones to fence late tickets; list entries use root-relative scanner paths.
The caller repeats a scan or enqueue interrupted before its atomic readiness-store commit.
"""

import hashlib
import tempfile
import uuid
from pathlib import Path

from usn import libindex, prepqueue, readiness
from usn.paths import resolve


class AutoLib:
    def __init__(self, root, chain, hook=None):
        self.root = Path(root).resolve()
        work = resolve("USN_WORK_DIR") / "autolib"
        work.mkdir(parents=True, exist_ok=True)
        store = work / (hashlib.sha256(str(self.root).encode()).hexdigest() + ".json")
        self.queue = prepqueue.PrepQueue(store, chain, hook=hook)

    def scan(self):
        result = libindex.scan(self.root, True)
        if result.get("errors"):
            raise OSError(f"library scan failed: {result['errors']}")
        index, error = libindex._load(self.root)
        if error:
            raise OSError(f"library index failed: {error}")
        found = {}
        for path in index["audio"]:
            found[("audio", path)] = hashlib.sha256((self.root / path).read_bytes()).hexdigest()
        for path, rec in index["songs"].items():
            found[("classic", path)] = rec["verdict"]
        o = self.queue.orch
        active = {s: r for s, r in o.songs.items() if r.get("active")}
        matches = {}
        for key in found:
            matches[key] = next(
                (s for s, r in active.items() if (r["kind"], r["path"]) == key), None
            )
        missing = {s for s in active if s not in matches.values()}
        for key, value in found.items():
            if key[0] != "audio" or matches[key] is not None:
                continue
            candidates = [
                s
                for s in missing
                if active[s]["kind"] == "audio" and active[s]["fingerprint"] == value
            ]
            new = [
                k for k, v in found.items() if k[0] == "audio" and matches[k] is None and v == value
            ]
            if len(candidates) == len(new) == 1:
                matches[key] = candidates[0]
                missing.remove(candidates[0])
        for s in missing:
            r = active[s]
            r["active"] = False
            if r["kind"] == "audio":
                o.cancel(s)
            o._save()
        for (kind, path), value in found.items():
            s = matches[(kind, path)]
            if s is None:
                s = uuid.uuid4().hex
                if kind == "audio":
                    o.discover_audio(s)
                else:
                    o.discover_classic(s, value == "valid")
                r = o.songs[s]
                r.update(active=True, kind=kind, path=path, fingerprint=value)
                o._save()
                continue
            r = o.songs[s]
            changed = r["fingerprint"] != value
            r.update(path=path, fingerprint=value)
            if kind == "audio" and "audio" in r:
                r["audio"] = str(self.root / path)
            if changed and kind == "audio":
                # The queue's pipeline invalidation preserves queued work; source changes do not.
                readiness.Orchestrator._invalidate(o, s)
            elif changed:
                o.discover_classic(s, value == "valid")
            else:
                o._save()
        return self.list()

    def list(self):
        o = self.queue.orch
        return sorted(
            (
                {
                    "path": r["path"],
                    "kind": r["kind"],
                    "state": r["state"],
                    "reason": r["reason"],
                    "offers": r["offers"],
                    "id": s,
                }
                for s, r in o.songs.items()
                if r.get("active")
            ),
            key=lambda r: r["path"],
        )

    def enqueue(self, path, duration_s, on_demand=False):
        row = next((r for r in self.list() if r["path"] == path and r["kind"] == "audio"), None)
        if row is None:
            raise KeyError(path)
        return self.queue.enqueue(row["id"], self.root / path, duration_s, on_demand)


def main():
    work = resolve("USN_WORK_DIR")
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as directory:
        root = Path(directory)
        (root / "example.wav").write_bytes(b"synthetic")
        library = AutoLib(root, [prepqueue.QStage("decode"), prepqueue.QStage("assemble")])
        assert library.scan()[0]["state"] == readiness.NOT_PREPARED
        library.enqueue("example.wav", 10)
        library.queue.drain()
        assert library.scan()[0]["state"] == readiness.PLAYABLE
    print("autolib self-check: ok")


if __name__ == "__main__":
    main()
