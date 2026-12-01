# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.eventloop: product event log v0 from the headless reference loops, and TL-K2 from it
(DR-IF10 (a), DR-AP09 tooling part, DR-SUB15, KPI-15).

Run ``python -m usn.eventloop classic [--song ID] [--take SPEC] [--player NAME] [--rep N]``
(wraps one ``usn.loopref`` run) or ``python -m usn.eventloop auto --theta X --variant centre|mask
--lang de|en --player NAME --family F [--level L] [--lyrics-dir DIR] [--rep N] SONG.wav`` (wraps
one ``usn.autoloop`` run). ``USN_WORK_DIR`` must be set. Each run writes one log
``$USN_WORK_DIR/eventloop/<mode>/events.jsonl`` (``usn.eventlog`` v0, JSON Lines) and prints one
JSON report: ``log`` (file name), ``played``, ``not_emitted`` (kinds without a source in the loop),
``tl_k2`` (``usn.eventlog.tl_k2`` of the session: a number, or ``None`` with the existing reason
code ``RC-EL-NO-T-PLAY`` / ``RC-EL-NO-LINE1``, never a number for a refused song). Exit 0 when the
song was played, 3 when refused or not played, 2 on a path error, 1 on other errors. Tooling only:
no maturity credit, no product-stack choice (DR-AD01), no corpus, no measured run, no new
dependency; generated files only under USN_WORK_DIR. Existing modules are reused unchanged.

The log holds event kinds of the existing schema, ids (song folder / WAV stem, readiness state),
integers only: no lyrics, audio, titles or paths. Time comes from an injected ``SimClock``
(integer ms, advanced only by the loop steps below), never the wall clock; identical input gives a
byte-identical log. Kinds without a source: classic never emits ``readiness``; neither loop emits
``note_shown``, ``onset_detected``, ``xrun``, ``prep_chunk_done``, ``ui_presented`` (no renderer,
no capture device, no UI; the reference preparation is not chunked).

Prototype assumptions (the specs leave these open; none is a decision, no ADR):
- V-1 Simulated step costs, integer ms, constants of the simulation and not measurements:
  ``LOAD_MS`` (select -> play: load song, start playback) = 400 for classic; auto adds
  ``READY_MS`` = 50 (readiness verdict shown before play). They can be overridden by arguments.
- V-2 The session starts at ``t_sel`` = clock start (0). Classic: ``t_sel`` -> ``t_play`` after
  ``LOAD_MS``. Auto: ``t_sel`` -> ``readiness`` (state id of ``View``) after ``READY_MS`` ->
  ``t_play`` after ``LOAD_MS`` when playable or playable-reduced; a refused song ends after
  ``readiness`` (no ``t_play``).
- V-3 ``line_shown`` line 1 is logged at ``t_play`` (the line is on screen when playback starts);
  ``first_note_ms`` = round(start of the first note of line 1 of the first voice in the song
  model x 1000). Line 1 is the first line of the first voice, also for the contour line of a
  lyric-free song. A model without a note gives no ``line_shown`` (RC-EL-NO-LINE1).
- V-4 Classic counts as played when the take was tracked (record has ``take_wav_sha256``); a
  failure before that (unknown or invalid song, missing audio, abort) logs ``t_sel`` only.
- V-5 Hence TL-K2 of a played song = ``LOAD_MS`` (classic) or ``READY_MS + LOAD_MS`` (auto) and
  TL-K2.raw adds ``first_note_ms``; the value describes the simulated chain, not a product.
- V-6 ``rep`` is an argument (default 1); ``log_start`` is at t_ms 0.
"""

import argparse
import json
import sys
from pathlib import Path

from usn import autoloop, eventlog, fixtures, loopref, prepverdict
from usn.paths import PathError, fail_json, resolve

LOAD_MS, READY_MS = 400, 50
NOT_EMITTED_AUTO = ["note_shown", "onset_detected", "xrun", "prep_chunk_done", "ui_presented"]
NOT_EMITTED_CLASSIC = ["readiness", *NOT_EMITTED_AUTO]


class SimClock:
    """Simulated monotonic clock in integer ms; moves only through ``advance``."""

    def __init__(self, start_ms: int = 0):
        self.t_ms = start_ms

    def advance(self, ms: int) -> int:
        if ms < 0:
            raise ValueError("clock cannot run backwards")
        self.t_ms += ms
        return self.t_ms


class Log:
    """Events stamped by a clock; ``text()`` is canonical JSON Lines."""

    def __init__(self, clock: SimClock):
        self.clock, self.lines = clock, []
        self.emit("log_start", schema="usn.eventlog/0")

    def emit(self, kind: str, **fields) -> None:
        self.lines.append(json.dumps({"t_ms": self.clock.t_ms, "kind": kind, **fields},
                                     sort_keys=True))  # fmt: skip

    def text(self) -> str:
        return "".join(f"{ln}\n" for ln in self.lines)


def first_note_ms(model: dict) -> int | None:
    """V-3: start of the first note of line 1 of the first voice, ms."""
    for voice in model["voices"][:1]:
        for line in voice["lines"][:1]:
            if line["notes"]:
                return round(line["notes"][0]["start_s"] * 1000)
    return None


def _session(log: Log, song: str, rep: int, model: dict | None, load_ms: int, *,
             state: str | None = None, ready_ms: int = 0, play: bool) -> None:  # fmt: skip
    """Log one session on ``log.clock`` (V-2, V-3)."""
    log.emit("t_sel", song=song, rep=rep)
    if state is not None:
        log.clock.advance(ready_ms)
        log.emit("readiness", state=state)
    if not play:
        return
    log.clock.advance(load_ms)
    log.emit("t_play")
    first = first_note_ms(model) if model else None
    if first is not None:
        log.emit("line_shown", line=1, first_note_ms=first)


def _report(log: Log, out: Path, played: bool, not_emitted: list[str]) -> dict:
    text = log.text()
    events, errors = eventlog.read(text)
    if errors:
        raise ValueError("; ".join(errors))
    out.mkdir(parents=True, exist_ok=True)
    (out / "events.jsonl").write_text(text, encoding="utf-8")
    (sess,) = eventlog.sessions(events)
    return {"log": "events.jsonl", "played": played, "not_emitted": not_emitted,
            "tl_k2": eventlog.tl_k2(sess)}  # fmt: skip


def run_classic(work: Path, *, rep: int = 1, load_ms: int = LOAD_MS,
                clock: SimClock | None = None, **loop) -> dict:  # fmt: skip
    """One ``usn.loopref`` run -> log under ``work/eventloop/classic``; report dict."""
    if not eventlog.ID_RE.fullmatch(loop.get("song", loopref.DEFAULT_SONG)):
        raise ValueError("song: not an id")  # before anything is run or written
    rec = loopref.run_loop(work, **loop)
    played = "take_wav_sha256" in rec  # V-4
    model = None
    if played:
        root = loop.get("library") or work / "loopref" / "library"
        model = loopref._select(root, rec["song"])[2]
    log = Log(clock or SimClock())
    _session(log, loop.get("song", loopref.DEFAULT_SONG), rep, model, load_ms, play=played)
    return {
        **_report(log, work / "eventloop" / "classic", played, NOT_EMITTED_CLASSIC),
        "code": rec["code"],
    }


def run_auto(work: Path, wav: Path, lyrics: bytes | None, lang: str, *, variant: str,
             theta: float, player: str, family: str, level: float | None = None,
             rep: int = 1, load_ms: int = LOAD_MS, ready_ms: int = READY_MS,
             clock: SimClock | None = None) -> dict:  # fmt: skip
    """One ``usn.autoloop`` run -> log under ``work/eventloop/auto``; report dict."""
    if not eventlog.ID_RE.fullmatch(wav.stem):
        raise ValueError("song id (WAV stem) is not a log id")
    out = work / "eventloop" / "auto"
    out.mkdir(parents=True, exist_ok=True)
    loop = autoloop.Loop(out, variant=variant, theta=theta, player=player)
    loop.prepare(wav, lyrics, lang)
    rec = loop.play(wav.stem, family, level)
    model = None
    if rec["played"]:
        results = autoloop._results(loop.prep, wav.stem, wav)
        if "assemble" in results:
            model = autoloop._load(results, "assemble", "song-model.json")
        else:
            model = autoloop._reduced_model(results, wav.stem, autoloop._wav_duration(wav))[0]
    log = Log(clock or SimClock())
    _session(log, wav.stem, rep, model, load_ms, state=rec["state"], ready_ms=ready_ms,
             play=rec["played"])  # fmt: skip
    return {**_report(log, out, rec["played"], NOT_EMITTED_AUTO), "state": rec["state"],
            "reason": rec["reason"]}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.eventloop", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    c = sub.add_parser("classic")
    c.add_argument("--song", default=loopref.DEFAULT_SONG)
    c.add_argument("--take", default=loopref.DEFAULT_TAKE)
    c.add_argument("--player", default=loopref.DEFAULT_PLAYER)
    a = sub.add_parser("auto")
    a.add_argument("--theta", type=float, required=True)
    a.add_argument("--variant", required=True, choices=sorted(prepverdict.vocalcut.VARIANTS))
    a.add_argument("--lang", required=True)
    a.add_argument("--player", required=True)
    a.add_argument("--family", required=True, choices=fixtures.SYN_FAMILIES)
    a.add_argument("--level", type=float)
    a.add_argument("--lyrics-dir", type=Path)
    a.add_argument("wav", type=Path)
    for p in (c, a):
        p.add_argument("--rep", type=int, default=1)
    args = ap.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
        if args.mode == "classic":
            rep = run_classic(work, rep=args.rep, song=args.song, take=args.take,
                              player=args.player)  # fmt: skip
        else:
            lyr = args.lyrics_dir / f"{args.wav.stem}.txt" if args.lyrics_dir else None
            rep = run_auto(work, args.wav, lyr.read_bytes() if lyr and lyr.is_file() else None,
                           args.lang, variant=args.variant, theta=args.theta,
                           player=args.player, family=args.family, level=args.level,
                           rep=args.rep)  # fmt: skip
    except PathError as e:
        return fail_json(e)
    except (OSError, ValueError, KeyError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps(rep, sort_keys=True))
    return 0 if rep["played"] else 3


if __name__ == "__main__":
    sys.exit(main())
