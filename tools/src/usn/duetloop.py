# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.duetloop: sing ONE selected voice of a duet in the headless loop, with per-voice
highscores (ML-C5, ADR-0015, ML-C3, ML-C4; DR-IF08; SR-H1.F2; KPI-02 tooling part).

Run ``python -m usn.duetloop --player NAME --family perfect|detune|shift|silence [--level L]
[--voice ID] [--timestamp T] --out OUTDIR SONG.txt``. OUTDIR must lie under USN_WORK_DIR
(ADR-0021). The song id is the .txt file stem. Writes OUTDIR ``duetloop.json`` (the record: no
lyrics, audio or paths; byte-identical for identical input) and ``highscores.json`` (only after
a stored result). Exit 0 when the voice was sung, 3 when the request was refused (the refusal
is the record), 2 on a path error, 1 on other errors. Tooling only: no maturity credit, no
product-stack choice (DR-AD01), no corpus, no media in the repo, no measured run, no new
dependency; generated files (takes) only under USN_WORK_DIR.

Flow, existing modules reused unchanged: ``usn.codec`` parses the library entry (a classic
.txt) into the song model; ``len(voices) > 1`` is a duet and its voice ids are the choices.
The selected voice alone is rendered as a synthetic take (``usn.fixtures.synth``), written as
WAV, tracked by ``usn.reftrack`` and scored by ``usn.scoring`` (rules v0) for that voice
(``voice=``); the result is submitted to ``usn.highscores``. Nothing is validated lazily:
every refusal happens before the store is opened, so a refused request leaves it untouched
(file neither read nor created).

Refusal reason codes (record ``reason``, ``played`` false): NO_SELECTION (duet, no voice
chosen), UNKNOWN_VOICE (chosen id is not a voice of the song; also for a voice chosen on a
solo song other than its only voice), VOICE_WITHOUT_NOTES (the voice has no singable note:
only normal and golden are sung, as in ``fixtures.synth``), ENTRY_UNREADABLE (the codec
reports a fatal reason; its codes are listed in ``codec_reasons``).

Prototype assumptions (the specs leave these open; none is a decision, no ADR):
- A-1 The library entry is a classic .txt; a duet is a model with more than one voice. A solo
  song lists its one voice and needs no selection (the voice may still be named).
- A-2 Highscore key. ``usn.highscores`` is unchanged and knows no voice, so the voice enters
  through ``song_hash`` (64 hex): solo song = SHA-256 of the .txt bytes; duet voice =
  SHA-256 of the JSON ``["usn.duetloop/0", <SHA-256 of the .txt>, <voice id>]``. Rankings and
  personal bests of two voices of one duet are therefore separate groups of the store.
- A-3 ``performance_id`` = first 32 hex of SHA-256 of song key, player, rule version, take PCM
  hash and family/level; a repeat is a DUPLICATE. ``timestamp`` is an argument (default 0).
- A-4 ``excluded_share`` is computed as in ``usn.autoloop`` (reused, A-3 there).
- A-5 The take sings only the selected voice (other voices silent) and is scored with the
  whole model and ``voice=`` set, so a note of the other voice never counts.
- A-6 A voice id is matched exactly (case-sensitive) against the model's voice ids (P1, P2, ...).
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from usn import autoloop, codec, fixtures, highscores, scoring
from usn.paths import PathError, fail_json, resolve

NO_SELECTION = "NO_SELECTION"
UNKNOWN_VOICE = "UNKNOWN_VOICE"
VOICE_WITHOUT_NOTES = "VOICE_WITHOUT_NOTES"
ENTRY_UNREADABLE = "ENTRY_UNREADABLE"
KEY_SCHEMA = "usn.duetloop/0"


def library_entry(txt: bytes) -> dict:
    """Library view of an entry: ``{ok, duet, voices, model, codec_reasons}``."""
    res = codec.parse(txt)
    reasons = [r.code for r in res.reasons]
    if res.model is None:
        return {"ok": False, "duet": False, "voices": [], "model": None, "codec_reasons": reasons}
    ids = [v["id"] for v in res.model["voices"]]
    return {"ok": True, "duet": len(ids) > 1, "voices": ids, "model": res.model,
            "codec_reasons": reasons}  # fmt: skip


def song_key(txt: bytes, duet: bool, voice: str) -> str:
    """Highscore ``song_hash`` of a voice (A-2)."""
    txt_hash = hashlib.sha256(txt).hexdigest()
    if not duet:
        return txt_hash
    return hashlib.sha256(json.dumps([KEY_SCHEMA, txt_hash, voice]).encode()).hexdigest()


def _singable(voice: dict) -> bool:
    return any(n["kind"] in fixtures.PITCHED_KINDS for ln in voice["lines"] for n in ln["notes"])


def sing(
    txt: bytes,
    song: str,
    scores_path: Path,
    *,
    player: str,
    family: str,
    level: float | None = None,
    voice: str | None = None,
    timestamp: int = 0,
) -> dict:
    """Refuse or sing one voice of the entry; returns the record (JSON-serialisable)."""
    entry = library_entry(txt)
    rec = {"song": song, "duet": entry["duet"], "voices": entry["voices"], "voice": voice,
           "codec_reasons": entry["codec_reasons"], "played": False, "reason": None,
           "take": None, "score": None, "submitted": None}  # fmt: skip
    if not entry["ok"]:
        return {**rec, "reason": ENTRY_UNREADABLE}
    model = entry["model"]
    if voice is None and entry["duet"]:
        return {**rec, "reason": NO_SELECTION}
    voice = voice if voice is not None else entry["voices"][0]
    if voice not in entry["voices"]:
        return {**rec, "voice": voice, "reason": UNKNOWN_VOICE}
    chosen = model["voices"][entry["voices"].index(voice)]
    rec["voice"] = voice
    if not _singable(chosen):
        return {**rec, "reason": VOICE_WITHOUT_NOTES}
    buf, truth = fixtures.synth({**model, "voices": [chosen]}, family, level)  # A-5
    take_dir = resolve("USN_WORK_DIR") / "duetloop" / "takes"
    take = take_dir / f"{song}.{voice}.{family}{'' if level is None else f'-{level:g}'}.wav"
    pcm_sha = fixtures._write_wav(take, fixtures._pcm_bytes(buf))
    result = scoring.score(model, scoring.load_track(autoloop._pitch_track(take)), voice=voice)
    key = song_key(txt, entry["duet"], voice)
    pid = json.dumps([key, player, scoring.RULE_VERSION, pcm_sha, family, level])
    res = highscores.HighscoreStore(scores_path).submit(
        performance_id=hashlib.sha256(pid.encode()).hexdigest()[:32], song_hash=key,
        player=player, score=result["total"], rule_version=scoring.RULE_VERSION,
        excluded_share=autoloop._excluded_share(result), timestamp=timestamp,
    )  # fmt: skip
    ticks = sum(n["ticks"] for n in result["notes"])
    hits = sum(n["hits"] for n in result["notes"])
    return {
        **rec,
        "played": True,
        "take": {"family": family, "level": level, "pcm_sha256": pcm_sha,
                 "detuned_share": truth["detuned_share"]},
        "score": {"voice": result["voice"], "total": result["total"], "ticks": ticks,
                  "hits": hits, "scorable": result["scorable"]},
        "submitted": {"ok": res.ok, "code": res.code, "song_hash": key,
                      "rule_version": scoring.RULE_VERSION},
    }  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.duetloop", description=__doc__.split("\n")[0])
    ap.add_argument("--player", required=True)
    ap.add_argument("--family", required=True, choices=fixtures.SYN_FAMILIES)
    ap.add_argument("--level", type=float)
    ap.add_argument("--voice")
    ap.add_argument("--timestamp", type=int, default=0)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("txt", type=Path, help="classic UltraStar .txt library entry")
    a = ap.parse_args(argv)
    try:
        out = a.out.resolve()
        if not out.is_relative_to(resolve("USN_WORK_DIR")):
            print(json.dumps({"ok": False, "reason": "output_outside_work", "out": str(out)}))
            return 2
        out.mkdir(parents=True, exist_ok=True)
        rec = sing(
            a.txt.read_bytes(),
            a.txt.stem,
            out / "highscores.json",
            player=a.player,
            family=a.family,
            level=a.level,
            voice=a.voice,
            timestamp=a.timestamp,
        )
        text = json.dumps(rec, indent=2, sort_keys=True, allow_nan=False) + "\n"
        (out / "duetloop.json").write_text(text, encoding="utf-8")
    except PathError as e:
        return fail_json(e)
    except (OSError, ValueError, KeyError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(text, end="")
    return 0 if rec["played"] else 3


if __name__ == "__main__":
    sys.exit(main())
