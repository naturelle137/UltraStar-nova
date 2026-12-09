# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Headless reference of the classic select-sing-result loop on fixtures (ML-C4, DR-N27, KPI-15,
DR-IF08, SP-F1; WP-M1-57 tooling part).

Run ``python -m usn.loopref [--song ID] [--take SPEC] [--player NAME] [--timestamp N] [--abort]
[--library DIR]``; one lyric-free JSON record on stdout, exit 0 when the take was scored and
submitted (STORED or DUPLICATE), 1 with a reason code otherwise, 2 for a missing/forbidden data
path. ``USN_WORK_DIR`` must be set; everything generated lives under ``$USN_WORK_DIR/loopref``
(``library/``, ``takes/``, ``highscores.json``). Without ``--library`` a DS-FIX library is built
there. Tooling only: no maturity credit, no product-stack choice (DR-AD01), no corpus, no measured
run, no new dependency. The product skeleton is compared against this record, never the reverse.

Steps (existing modules reused unchanged): scan the library (``usn.libindex``), select the song
by folder id, load it (``usn.codec``), render a DS-SYN take (``usn.fixtures.synth``), track it
(``usn.reftrack``), score it (``usn.scoring``), submit to the store (``usn.highscores``).

Reason codes (``record["code"]``): OK, UNKNOWN_SONG, INVALID_SONG, MISSING_AUDIO, INVALID_TAKE,
SCORE_FAILED, ABORTED, or the store's own code (UNKNOWN_RULE_VERSION, INVALID_SCORE,
INVALID_FIELD, ID_CONFLICT, STORE_DAMAGED, WRITE_FAILED). Every code except OK leaves the
highscore store file untouched; the next run works as if nothing happened.

Prototype assumptions (choices the specs leave open):
- L-1 Fixture library: ``ok-song`` (DS-FIX ``version-modern``, with a 20 ms silent audio stub),
  ``bad-song`` (DS-FIX ``missing-bpm``, codec-fatal, with stub), ``no-audio-song`` (valid
  text, referenced audio absent). Default song ``ok-song``, default take ``perfect``.
- L-2 The song is selected by library folder id. Judgement order: unknown folder, codec-fatal
  text (INVALID_SONG), library audio missing or empty (MISSING_AUDIO), other library-fatal
  verdict (INVALID_SONG). The audio stub is never played: the take is the sung audio.
- L-3 Take spec ``family[:level]`` over DS-SYN (``perfect``, ``silence``, ``detune:60``,
  ``shift:2``), first voice, seed 1, written as WAV under ``takes/``. ``take_wav`` replaces the
  rendering with an existing file (missing or unreadable: MISSING_AUDIO / INVALID_TAKE).
- L-4 Tracker frames ``{t_s, f0_hz, confidence}`` become scoring frames ``[t, f0, confidence]``
  one to one; the tracker's ``parameter_sha256`` is kept in the record.
- L-5 ``performance_id`` = first 32 hex of SHA-256 over song hash, player, take WAV hash and rule
  version, so repeating a run is a DUPLICATE (ok) and never a second entry. There is no clock:
  the caller supplies ``timestamp`` (default 0).
- L-6 ``excluded_share`` = excluded notes / all notes of the scored voice. ``song_hash`` is the
  library's content hash of the song file.
- L-7 An aborted take (``--abort``) is neither tracked nor scored; the store is asked
  with ``aborted=True`` and answers ABORTED (H-5).
- L-8 The record holds ids, hashes, counts and scores only, never title, artist or lyric text.
"""

import argparse
import hashlib
import json
import sys
import wave
from pathlib import Path

from usn import codec, fixtures, libindex, reftrack, scoring
from usn.highscores import HighscoreStore, StoreError
from usn.paths import PathError, fail_json, resolve

SCHEMA = "usn.loopref/0"
DEFAULT_SONG, DEFAULT_TAKE, DEFAULT_PLAYER = "ok-song", "perfect", "player"
AUDIO_CODES = {"LIB-AUDIO-MISSING", "LIB-AUDIO-EMPTY"}


def build_library(root: Path, seed: int = fixtures.DEFAULT_SEED) -> Path:
    """Write the L-1 fixture library into ``root`` (generated media, outside the repo)."""
    txt = fixtures.txt_fixtures(seed)
    for folder, fid, stub in (
        ("ok-song", "version-modern", True),
        ("bad-song", "missing-bpm", True),
        ("no-audio-song", "version-modern", False),
    ):
        d = root / folder
        d.mkdir(parents=True, exist_ok=True)
        (d / "song.txt").write_bytes(txt[fid][0])
        if stub:
            with wave.open(str(d / f"{fid}.wav"), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(8000)
                w.writeframes(b"\x00\x00" * 160)
    return root


def _fail(code: str, detail: str | None = None, **rec) -> dict:
    return {"schema": SCHEMA, "ok": False, "code": code, "detail": detail, **rec}


def _select(root: Path, song: str):
    """(entry, song_hash, model, None) or (None, None, None, failure record)."""
    scan = libindex.scan(root, True)
    entry = next((e for e in scan["entries"] if e["path"] == song), None)
    if entry is None:
        return None, None, None, _fail("UNKNOWN_SONG", song)
    folder = root / song
    txt = next((p for p in sorted(folder.iterdir()) if p.name.lower().endswith(".txt")), None)
    res = codec.parse(txt.read_bytes()) if txt else None
    if res is None or res.status == "fatal":
        codes = [r.code for r in res.reasons] if res else ["NO-TXT"]
        return None, None, None, _fail("INVALID_SONG", ",".join(codes), song=song)
    if entry["verdict"] != "valid":
        audio = AUDIO_CODES & set(entry["reasons"])
        code = "MISSING_AUDIO" if audio else "INVALID_SONG"
        return None, None, None, _fail(code, ",".join(entry["reasons"]), song=song)
    return entry, hashlib.sha256(txt.read_bytes()).hexdigest(), res.model, None


def _take_wav(work: Path, model: dict, spec: str, take_wav: Path | None) -> Path:
    if take_wav is not None:
        return take_wav
    family, _, level = spec.partition(":")
    out = work / "takes"
    out.mkdir(parents=True, exist_ok=True)
    return Path(
        fixtures.write_synth(out, "take", model, family, float(level) if level else None)["wav"]
    )


def run_loop(
    work: Path,
    *,
    song: str = DEFAULT_SONG,
    take: str = DEFAULT_TAKE,
    player: str = DEFAULT_PLAYER,
    timestamp: int = 0,
    abort: bool = False,
    library: Path | None = None,
    take_wav: Path | None = None,
) -> dict:
    """One pass through the loop; returns the lyric-free record. Never raises on bad input."""
    base = work / "loopref"
    root = library or build_library(base / "library")
    store = HighscoreStore(base / "highscores.json", known_rules=("0", "1"))
    entry, song_hash, model, failure = _select(root, song)
    if failure:
        return failure
    rec = {"song": song, "song_hash": song_hash, "player": player, "take": take}
    if abort:
        res = store.submit(aborted=True)
        return _fail(res.code, **rec)
    try:
        wav = _take_wav(base, model, take, take_wav)
        if not wav.is_file():
            return _fail("MISSING_AUDIO", f"take {wav.name}", **rec)
        tracked = reftrack.track(wav)
        track = scoring.load_track(
            {
                "schema": scoring.PITCH_TRACK_SCHEMA,
                "frames": [[f["t_s"], f["f0_hz"], f["confidence"]] for f in tracked["frames"]],
            }
        )
    except (OSError, ValueError, EOFError, wave.Error) as e:
        return _fail("INVALID_TAKE", repr(e), **rec)
    try:
        result = scoring.score(model, track, rules=scoring.PRODUCT_RULES)
    except scoring.ScoreError as e:
        return _fail("SCORE_FAILED", str(e), **rec)
    rule = result["rules"]["version"]
    pid = hashlib.sha256(
        "\n".join((song_hash, player, tracked["wav_sha256"], rule)).encode()
    ).hexdigest()[:32]
    share = result["excluded"]["notes"] / len(result["notes"]) if result["notes"] else 0
    sub = store.submit(
        performance_id=pid,
        song_hash=song_hash,
        player=player,
        score=result["total"],
        rule_version=rule,
        excluded_share=share,
        timestamp=timestamp,
    )
    rec |= {
        "take_wav_sha256": tracked["wav_sha256"],
        "parameter_sha256": tracked["parameter_sha256"],
        "rule_version": rule,
        "score": {k: result[k] for k in ("total", "max_total", "note_points", "line_bonus")},
        "scorable": result["scorable"],
        "performance_id": pid,
    }
    if not sub.ok:
        return _fail(sub.code, sub.detail, **rec)
    try:
        ranking = store.ranking(song_hash, rule)
        best = store.personal_best(song_hash, player, rule)
    except StoreError as e:
        return _fail(e.code, e.detail, **rec)
    return {
        "schema": SCHEMA,
        "ok": True,
        "code": "OK",
        "detail": None,
        **rec,
        "submit": sub.code,
        "rank": 1 + [e.performance_id for e in ranking].index(pid),
        "personal_best": best.score,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="usn.loopref", description="Headless classic loop reference")
    ap.add_argument("--song", default=DEFAULT_SONG, help="library folder id")
    ap.add_argument("--take", default=DEFAULT_TAKE, help="DS-SYN spec: family[:level]")
    ap.add_argument("--player", default=DEFAULT_PLAYER)
    ap.add_argument("--timestamp", type=int, default=0)
    ap.add_argument("--abort", action="store_true", help="abort the take")
    ap.add_argument("--library", type=Path, help="library root (default: fixture library)")
    a = ap.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
    except PathError as e:
        return fail_json(e)
    rec = run_loop(
        work,
        song=a.song,
        take=a.take,
        player=a.player,
        timestamp=a.timestamp,
        abort=a.abort,
        library=a.library,
    )
    print(json.dumps(rec, sort_keys=True))
    return 0 if rec["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
