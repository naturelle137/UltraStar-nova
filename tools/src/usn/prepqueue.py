# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Restart-safe preparation job queue over fake stages (DR-SUB07f, DR-IF03/IF04, RDY-04..40,
DR-HW04, KPI-07, VM-12; MD1 on-demand / MD2 background tooling part).

Run ``python -m usn.prepqueue`` for a self-check (needs USN_WORK_DIR). Tooling only: no
maturity credit, no product-stack choice (DR-AD01), no corpus, no media, no measured run.

Layering: states, transitions, reason codes and offers come from ``usn.readiness`` (the
``Orchestrator`` guards every transition); stages run through ``usn.stages.run`` (cache,
validation, stamps). This module adds queue order, a worker step and restart recovery.

Prototype assumptions (choices the specs leave open):
- Q-1 One JSON store (the readiness store); priority ``prio`` (0 on-demand MD1, 1 background MD2),
  ``seq``, ``audio`` and ``duration_s`` are extra keys of the song record, so state, attempt and
  queue position change in the same atomic commit. Single writer process, no file lock.
- Q-2 Every entry is ``queued``; the next job is the minimum ``(prio, seq)``. On-demand overtakes
  queued background work; a running job is not pre-empted (single sequential worker).
- Q-3 Duplicate enqueue is idempotent: queued/preparing/playable songs keep their record; an
  on-demand enqueue of a queued background song only promotes it. Enqueue of a failed,
  fallback-offered or not-prepared song starts a new attempt (retry, RDY-25).
- Q-4 Restart (RDY-24): every queued/preparing record returns to ``queued`` (reason INTERRUPTED,
  attempt + 1, position kept) and is re-run from the first stage; stage results already
  committed to the stage cache are loaded, never recomputed, so no stage completes twice.
- Q-5 Pipeline identity = ``id@version`` of every stage. A change invalidates automatic
  results (RDY-23); queued/preparing entries stay queued under a new generation (INVALIDATED)
  so no job is lost. Finished songs become ``not-prepared`` and must be enqueued again.
- Q-6 Playable requires the last stage's confidence segments to cover the song duration
  (``Artefacts.covered_s``); every stage result is validated by ``usn.stages``.
- Q-7 Fault mapping: stage timeout (per stage, ``timeout_s``) -> TIMEOUT; MemoryError ->
  WORKER_OOM; invalid stage result (ValueError) or short coverage -> INCOMPLETE; other
  exceptions -> STAGE_CRASH. A hung stage is cancelled via its CancelToken; a stage that ignores
  the token leaks a daemon thread but never blocks the queue.
- Q-8 Commit-point fault injection: ``hook("before"|"after")`` runs around every store write;
  a hook raising a BaseException simulates a process kill at that point.
"""

import tempfile
from pathlib import Path
from threading import Thread

from usn import readiness as rdy
from usn import stages
from usn.paths import resolve

ON_DEMAND, BACKGROUND = 0, 1


class _Orch(rdy.Orchestrator):
    """Readiness orchestrator with a fault hook per commit and queue-preserving recovery. A research
    tool: it models every conditional offer (ADR-0041 item 1 leaves them out of contract v1)."""

    conditional = rdy.ALL_CONDITIONAL

    def __init__(self, *args, hook=None, **kwargs):
        self.hook = hook
        super().__init__(*args, **kwargs)

    def _save(self):
        if self.hook:
            self.hook("before")
        super()._save()
        if self.hook:
            self.hook("after")

    def _restart(self, song, resume):  # Q-4
        r = self.songs[song]
        r["attempt"] += 1
        self._commit(
            song, rdy.QUEUED, "INTERRUPTED", rdy._offers("INTERRUPTED"), attempt=r["attempt"]
        )

    def _invalidate(self, song):  # Q-5
        r = self.songs[song]
        if r["state"] not in (rdy.QUEUED, rdy.PREPARING):
            return super()._invalidate(song)
        r["generation"] += 1
        r["attempt"] += 1
        self._commit(
            song, rdy.QUEUED, "INVALIDATED", rdy._offers("INVALIDATED"), attempt=r["attempt"]
        )


class _Chain:
    """Adapter: readiness ``stages.run(song, progress)`` over a chain of usn.stages stages."""

    def __init__(self, chain, songs, timeout_s):
        self.chain, self.songs, self.timeout_s = chain, songs, timeout_s
        self.inputs = {}  # offers select no inputs here; kept for Orchestrator.select_offer

    def run(self, song, progress):
        rec = self.songs()[song]
        audio, duration = Path(rec["audio"]), rec["duration_s"]
        cancel, upstream = stages.CancelToken(), {}
        for i, stage in enumerate(self.chain):
            progress(stage.id, i / len(self.chain))  # commit point; kill hooks propagate
            out = {}
            inputs = stages.Inputs(audio, dict(upstream), {"duration_s": duration}, 0, {}, cancel)

            def work(stage=stage, inputs=inputs, out=out):
                try:
                    out["result"] = stages.run(stage, inputs)
                except Exception as e:  # noqa: BLE001 - mapped below
                    out["error"] = e

            t = Thread(target=work, daemon=True)
            t.start()
            t.join(self.timeout_s)
            if t.is_alive():
                cancel.cancel()
                raise rdy.StageFault("TIMEOUT")
            err = out.get("error")
            if isinstance(err, MemoryError):
                raise rdy.StageFault("WORKER_OOM")
            if isinstance(err, ValueError):
                raise rdy.StageFault("INCOMPLETE", ())
            if err:
                raise err  # -> STAGE_CRASH
            upstream[stage.id] = out["result"]
        covered = max(s["end"] for s in upstream[self.chain[-1].id].confidence)
        return rdy.Artefacts(duration, covered)


class PrepQueue:
    def __init__(self, path, chain, timeout_s=30.0, hook=None):
        pipeline = ",".join(f"{s.id}@{s.version}" for s in chain)
        self.orch = _Orch(path, pipeline=pipeline, hook=hook)
        self.orch.stages = _Chain(chain, lambda: self.orch.songs, timeout_s)

    def view(self, song):
        return self.orch.view(song)

    def state(self, song):
        return self.orch.songs[song]["state"]

    def enqueue(self, song, audio, duration_s, on_demand=False):
        """Queue `song` (idempotent, Q-3); returns the readiness view."""
        o = self.orch
        prio = ON_DEMAND if on_demand else BACKGROUND
        r = o.songs.get(song)
        if r is None:
            o.discover_audio(song)
            r = o.songs[song]
        if r["state"] in (rdy.CLASSIC_VALID, rdy.CLASSIC_INVALID):
            raise rdy.TransitionError(f"{r['state']} is not a preparable song")
        if r["state"] == rdy.QUEUED and prio < r["prio"]:
            r["prio"] = prio
            o._commit(song, rdy.QUEUED, r["reason"], r["offers"], attempt=r["attempt"])
        elif r["state"] in (rdy.NOT_PREPARED, rdy.FAILED, rdy.FALLBACK):
            r.update(
                audio=str(audio),
                duration_s=duration_s,
                prio=prio,
                seq=1 + max((x.get("seq", 0) for x in o.songs.values()), default=0),
            )
            o.request(song, background=True)
        return o.view(song)

    def retry(self, song, on_demand=True):
        if self.state(song) not in (rdy.FAILED, rdy.FALLBACK):
            raise rdy.TransitionError(f"retry not available in {self.state(song)}")
        r = self.orch.songs[song]
        return self.enqueue(song, r["audio"], r["duration_s"], on_demand)

    def cancel(self, song):
        return self.orch.cancel(song)

    def invalidate(self, song):
        return self.orch.invalidate_source(song)

    def pending(self):
        """Queued songs in run order (Q-2)."""
        q = [
            (r["prio"], r["seq"], s) for s, r in self.orch.songs.items() if r["state"] == rdy.QUEUED
        ]
        return [s for _, _, s in sorted(q)]

    def run_next(self):
        """Run the next queued job to a defined state; returns the song or None. Faults never
        escape: they end in failed/fallback-offered with a reason code."""
        order = self.pending()
        if not order:
            return None
        ticket = self.orch.claim(order[0])
        self.orch.run(ticket)
        return order[0]

    def drain(self):
        done = []
        while (song := self.run_next()) is not None:
            done.append(song)
        return done


class QStage(stages.FakeStage):
    """Fake stage; behaviour per audio file name: ok, hang, oom, crash, invalid, short,
    corrupt-cache (garbles every stage-cache entry before running)."""

    def __init__(self, id, behaviour=None, version=stages.VERSION, log=None):
        self.id, self.version = id, version
        self.behaviour = behaviour or {}
        self.log = log if log is not None else []

    def run(self, inputs):
        mode = self.behaviour.get(inputs.audio.name, "ok")
        self.log.append((inputs.audio.name, self.id))
        if mode == "hang":
            while True:
                inputs.cancel.check()
                __import__("time").sleep(0.005)
        if mode == "oom":
            raise MemoryError
        if mode == "crash":
            raise RuntimeError("fake crash")
        if mode == "corrupt-cache":
            for f in (resolve("USN_WORK_DIR") / "stage-cache").glob("*.json"):
                f.write_bytes(b"garbage")
        result = super().run(inputs)
        duration = inputs.params["duration_s"]
        end = duration / 2 if mode == "short" else duration
        result.confidence = [{"start": 0, "end": end, "confidence": 1}]
        if mode == "invalid":
            result.artefacts = {}
        return result


def main():
    work = resolve("USN_WORK_DIR")
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as d:
        d = Path(d)
        for n in ("a", "b", "c"):
            (d / n).write_bytes(n.encode())
        q = PrepQueue(d / "store.json", [QStage("decode"), QStage("assemble")])
        q.enqueue("a", d / "a", 10.0)
        q.enqueue("b", d / "b", 10.0)
        q.enqueue("c", d / "c", 10.0, on_demand=True)
        order = q.drain()
        assert order == ["c", "a", "b"], order
        assert all(q.view(s).playable for s in order)
    print("prepqueue self-check: ok (order c, a, b)")


if __name__ == "__main__":
    main()
