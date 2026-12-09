# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Headless sing loop with pause, resume, restart and abort (ML-C4 full, KPI-15, DR-AP03 tooling
part, DR-N27, DR-IF08, SP-K6; reference behaviour for song time, score and event log).

Run ``python -m usn.pauseloop [--song ID] [--take SPEC] [--player NAME] [--timestamp N]
[--script STEPS] [--library DIR]``; one lyric-free JSON record on stdout, exit 0 when the session
ended in RESULT with the take stored (STORED or DUPLICATE), 1 for any other end (abort, store
refusal, unfinished script) or unknown/invalid song, 2 for a missing/forbidden data path.
``USN_WORK_DIR`` must be set; everything generated lives under ``$USN_WORK_DIR/pauseloop``
(``library/``, ``takes/``, ``highscores.json``). Tooling only: no maturity credit, no
product-stack choice (DR-AD01), no corpus, no measured run, no new dependency. The product
skeleton is compared against this behaviour, never the reverse.

``--script`` is a comma-separated list of steps run in order: ``play:MS`` (advance wall time; while
playing the take is sung along, while paused the junk input below is offered), ``pause``,
``resume``, ``restart``, ``abort``, ``finish``. Default: ``play:<song length>,finish``. A rejected
step is listed in ``rejected`` and changes nothing.

Existing modules are reused unchanged: song selection and take rendering (``usn.loopref``),
tracking (``usn.reftrack``), scoring (``usn.scoring``), the store (``usn.highscores``), the clock
(``usn.eventloop.SimClock``).

States: PLAYING, PAUSED, then the ends LIST (aborted, back to the song list) and RESULT (finished,
result shown). Commands and codes (``Reply.code``; OK or a rejection that leaves state, score and
log unchanged): ``pause`` (ALREADY_PAUSED), ``resume`` (NOT_PAUSED), ``finish`` (PAUSED_NO_FINISH),
``restart`` and ``advance`` never reject while a session is open; once a session has ended every
command and ``advance`` answers SESSION_ABORTED (state LIST) or SESSION_FINISHED (state RESULT).
``abort`` and, from PLAYING, ``finish`` always succeed, so no state is a dead end: from any open
state ``abort`` reaches the list and (``resume`` then) ``finish`` reaches the result.

Prototype assumptions (choices the specs leave open; none is a decision, no ADR, no product
requirement):
- P-1 Song time is integer ms. ``advance(ms)`` takes multiples of ``STEP_MS`` (10), else
  INVALID_STEP (nothing changes). Wall time and song time start at 0 with the session.
- P-2 Playing: song time follows wall time. Paused: song time stands still and continues from the
  same value on resume, without a jump. The take is a function of song time (the player sings
  along): frames with ``t_s*1000`` in the half-open window (song_prev, song_now] are accepted.
- P-3 Input offered while paused (``advance(ms, junk=frames)``) is dropped and only counted
  (``dropped``); it never reaches the score. A pause in mid-note or after the last note is
  therefore neutral: the same take scores identically with any number of pauses.
- P-4 Restart discards frames, running score and dropped count, sets song time to 0 and state to
  PLAYING (also from PAUSED); wall time continues. Nothing is stored.
- P-5 Abort stores nothing: the store is asked with ``aborted=True`` and answers ABORTED (H-5);
  state LIST. Finish from PLAYING scores the frames accepted so far (unsung rest counts as
  missed), submits like ``usn.loopref`` (L-5 ``performance_id``, L-6 ``excluded_share``) and
  ends in RESULT, also when the store refuses (``submit`` carries its code).
- P-6 ``running_score`` is the total of ``usn.scoring`` over the frames so far: 0 at the start
  and after a restart.
- P-7 Event log: the event-log schema v0 has no pause kinds and is not edited; this loop keeps
  its own lyric-free log ``usn.pauseloop.log/0`` of ``{wall_ms, song_ms, kind[, ...]}``, kinds
  start, pause, resume, restart, abort, finish. Whether and how a product log carries them is open.
- P-8 Junk for the CLI while paused: one voiced frame per step at 440 Hz, confidence 1.
"""

import argparse
import bisect
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from usn import loopref, reftrack, scoring
from usn.eventloop import SimClock
from usn.highscores import HighscoreStore
from usn.paths import PathError, fail_json, resolve

SCHEMA = "usn.pauseloop/0"
LOG_SCHEMA = "usn.pauseloop.log/0"
STEP_MS = 10
PLAYING, PAUSED, LIST, RESULT = "PLAYING", "PAUSED", "LIST", "RESULT"
ENDED = {LIST: "SESSION_ABORTED", RESULT: "SESSION_FINISHED"}
COMMANDS = ("pause", "resume", "restart", "abort", "finish")


@dataclass(frozen=True)
class Reply:
    ok: bool
    code: str
    state: str


class Session:
    """One sing session over a song model and a take (``frames``: ``[t_s, f0_hz, confidence]``)."""

    def __init__(self, model: dict, frames: list, store: HighscoreStore, *, song_hash: str,
                 player: str = loopref.DEFAULT_PLAYER, take_sha256: str = "",
                 timestamp: int = 0):  # fmt: skip
        self.model, self.take, self.store = model, sorted(frames, key=lambda f: f[0]), store
        self.song_hash, self.player, self.take_sha256 = song_hash, player, take_sha256
        self.timestamp = timestamp
        self.clock, self.state, self.song_ms = SimClock(), PLAYING, 0
        self.frames, self.dropped, self.result, self.submit = [], 0, None, None
        self.log: list[dict] = []
        self._emit("start")

    def _emit(self, kind: str, **fields) -> None:
        self.log.append({"wall_ms": self.clock.t_ms, "song_ms": self.song_ms, "kind": kind,
                         **fields})  # fmt: skip

    def _closed(self) -> Reply | None:
        return Reply(False, ENDED[self.state], self.state) if self.state in ENDED else None

    def advance(self, ms: int, junk: list | tuple = ()) -> Reply:
        """Let ``ms`` of wall time pass (P-1..P-3); ``junk`` is input offered while paused."""
        if (r := self._closed()) is not None:
            return r
        if ms < 0 or ms % STEP_MS:
            return Reply(False, "INVALID_STEP", self.state)
        self.clock.advance(ms)
        if self.state == PAUSED:
            self.dropped += len(junk)
            return Reply(True, "OK", self.state)
        times = [f[0] for f in self.take]
        lo = bisect.bisect_right(times, self.song_ms / 1000)
        self.song_ms += ms
        hi = bisect.bisect_right(times, self.song_ms / 1000)
        self.frames += self.take[lo:hi]
        return Reply(True, "OK", self.state)

    def running_score(self) -> int:
        """P-6: total of the frames accepted so far (0 without frames)."""
        return self._score()["total"]

    def _score(self) -> dict:
        track = (
            [f[0] for f in self.frames],
            [f[1] for f in self.frames],
            [f[2] for f in self.frames],
        )
        return scoring.score(self.model, track, rules=scoring.PRODUCT_RULES)

    def command(self, name: str) -> Reply:
        if (r := self._closed()) is not None:
            return r
        if name == "pause":
            if self.state == PAUSED:
                return Reply(False, "ALREADY_PAUSED", self.state)
            self.state = PAUSED
        elif name == "resume":
            if self.state != PAUSED:
                return Reply(False, "NOT_PAUSED", self.state)
            self.state = PLAYING
        elif name == "restart":
            self.state, self.song_ms, self.frames, self.dropped = PLAYING, 0, [], 0
        elif name == "abort":
            self.store.submit(aborted=True)  # H-5: ABORTED, nothing stored
            self.state = LIST
        elif name == "finish":
            if self.state == PAUSED:
                return Reply(False, "PAUSED_NO_FINISH", self.state)
            self._finish()
        else:
            raise ValueError(f"unknown command {name!r}")
        self._emit(name)
        return Reply(True, "OK", self.state)

    def _finish(self) -> None:
        self.result = res = self._score()
        rule = res["rules"]["version"]
        pid = hashlib.sha256("\n".join((self.song_hash, self.player, self.take_sha256, rule,
                                        str(self.song_ms), str(len(self.frames))))
                             .encode()).hexdigest()[:32]  # fmt: skip
        share = res["excluded"]["notes"] / len(res["notes"]) if res["notes"] else 0
        sub = self.store.submit(performance_id=pid, song_hash=self.song_hash,
                                player=self.player, score=res["total"], rule_version=rule,
                                excluded_share=share, timestamp=self.timestamp)  # fmt: skip
        self.submit = sub.code
        self.state = RESULT

    def record(self) -> dict:
        res = self.result
        return {
            "schema": SCHEMA,
            "state": self.state,
            "song_ms": self.song_ms,
            "wall_ms": self.clock.t_ms,
            "dropped": self.dropped,
            "frames": len(self.frames),
            "score": None if res is None else {k: res[k] for k in ("total", "max_total")},
            "submit": self.submit,
            "log": {"schema": LOG_SCHEMA, "events": self.log},
        }


def run_script(session: Session, steps: list[str]) -> list[dict]:
    """Run CLI steps (see module docstring); returns the rejected ones as ``{step, code}``."""
    rejected = []
    junk = [[0.0, 440.0, 1.0]]
    for step in steps:
        name, _, arg = step.partition(":")
        if name == "play":
            n = int(arg) // STEP_MS
            for _ in range(n):  # one step at a time: the state may change
                r = session.advance(STEP_MS, junk if session.state == PAUSED else ())
                if not r.ok:
                    break
            if int(arg) % STEP_MS:
                r = session.advance(int(arg) % STEP_MS)  # INVALID_STEP, reported
        elif name in COMMANDS:
            r = session.command(name)
        else:
            raise ValueError(f"unknown step {step!r}")
        if not r.ok:
            rejected.append({"step": step, "code": r.code})
    return rejected


def _song_end_ms(model: dict) -> int:
    notes = [n for v in model["voices"][:1] for ln in v["lines"] for n in ln["notes"]]
    return STEP_MS * -(-round(max(n["start_s"] + n["duration_s"] for n in notes) * 1000) // STEP_MS)


def run_loop(work: Path, *, song: str = loopref.DEFAULT_SONG, take: str = loopref.DEFAULT_TAKE,
             player: str = loopref.DEFAULT_PLAYER, timestamp: int = 0, script: str | None = None,
             library: Path | None = None) -> dict:  # fmt: skip
    """Select, track and run the script; lyric-free record. Never raises on bad input."""
    base = work / "pauseloop"
    root = library or loopref.build_library(base / "library")
    _, song_hash, model, failure = loopref._select(root, song)
    if failure:
        return {**failure, "schema": SCHEMA, "ok": False}
    try:
        tracked = reftrack.track(loopref._take_wav(base, model, take, None))
    except (OSError, ValueError, EOFError) as e:
        return {"schema": SCHEMA, "ok": False, "code": "INVALID_TAKE", "detail": repr(e)}
    frames = [[f["t_s"], f["f0_hz"], f["confidence"]] for f in tracked["frames"]]
    sess = Session(
        model,
        frames,
        HighscoreStore(base / "highscores.json", known_rules=("0", scoring.PRODUCT_RULES)),
        song_hash=song_hash,
        player=player,
        take_sha256=tracked["wav_sha256"],
        timestamp=timestamp,
    )
    steps = script.split(",") if script else [f"play:{_song_end_ms(model)}", "finish"]
    try:
        rejected = run_script(sess, steps)
    except ValueError as e:
        return {"schema": SCHEMA, "ok": False, "code": "INVALID_SCRIPT", "detail": str(e)}
    ok = sess.state == RESULT and sess.submit in ("STORED", "DUPLICATE")
    code = "OK" if ok else "ABORTED" if sess.state == LIST else sess.submit or sess.state
    return {**sess.record(), "ok": ok, "code": code, "song": song, "player": player,
            "rejected": rejected}  # fmt: skip


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="usn.pauseloop", description="Headless pause/abort loop")
    ap.add_argument("--song", default=loopref.DEFAULT_SONG, help="library folder id")
    ap.add_argument("--take", default=loopref.DEFAULT_TAKE, help="DS-SYN spec: family[:level]")
    ap.add_argument("--player", default=loopref.DEFAULT_PLAYER)
    ap.add_argument("--timestamp", type=int, default=0)
    ap.add_argument("--script", help="steps, e.g. play:500,pause,play:300,resume,finish")
    ap.add_argument("--library", type=Path, help="library root (default: fixture library)")
    a = ap.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
    except PathError as e:
        return fail_json(e)
    rec = run_loop(work, song=a.song, take=a.take, player=a.player, timestamp=a.timestamp,
                   script=a.script, library=a.library)  # fmt: skip
    print(json.dumps(rec, sort_keys=True))
    return 0 if rec["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
