# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.autoloop: select -> sing -> result loop on an automatically prepared song, headless
(ML-C3 auto, ML-C4, DR-M21 tooling part; SP-F5, DR-IF08).

Run ``python -m usn.autoloop --theta X --variant centre|mask --lang de|en --player NAME
--family perfect|detune|shift|silence [--level L] --out OUTDIR [--lyrics-dir DIR] SONG.wav``.
OUTDIR must lie under USN_WORK_DIR (ADR-0021). Song id = WAV file stem; plain lyrics are
``DIR/<stem>.txt`` (absent = lyric-free). Writes OUTDIR ``autoloop.json`` (the record, no lyrics,
audio or paths; byte-identical for identical input), ``store.json`` (preparation queue) and
``highscores.json`` (only after a stored result). Exit 0 when the song was played, 3 when it was
refused (the refusal is the record), 2 on a path error, 1 on other errors. Tooling only: no
maturity credit, no product-stack choice (DR-AD01), no corpus, no media in the repo, no measured
run, no new dependency; generated files only under USN_WORK_DIR.

Flow, all existing modules reused unchanged: ``usn.prepverdict.Prep`` prepares the song (stage
chain, preparation queue, readiness verdict). Only the readiness states playable and
playable-reduced are played (``View.playable``); any other state (not-prepared, queued,
preparing, fallback-offered, failed) is refused with its readiness reason and offers, and the
highscore store is neither read nor created. The take is synthetic (``usn.fixtures.synth``
sung against the prepared song), rendered to a WAV under USN_WORK_DIR and tracked by
``usn.reftrack`` into a ``usn.pitch-track/0``. playable: note scoring ``usn.scoring`` (rules
v0), submitted to ``usn.highscores`` with ``scoring.RULE_VERSION``. playable-reduced
(lyric-free): ``usn.contourscore`` over the whole song as one contour-only segment, reported
under ``contour`` and never added to the rules v0 score.

Prototype assumptions (the specs leave these open; none is a decision, no ADR):
- A-1 The scoring model of a playable song is the assembled ``song-model.json`` of the stage
  cache (a cache hit after preparation). Takes are sung against that prepared model, so a
  perfect take measures the loop, not the stages.
- A-2 The model of a lyric-free song has one voice with one line of the contour notes (text
  ``~``, no beat positions, confidence from the contour), the beat grid tempo, and one
  contour-only segment from 0 to the input duration. The reference (the stage keeps notes, not
  frames) is one frame every 10 ms inside each contour note at its unrounded pitch and the
  note confidence.
  Rules v0 then scores nothing (``scorable`` false, total 0): a reduced song is not
  rules-v0-scorable and is not submitted to the highscores (``submitted`` null).
- A-3 ``excluded_share`` of a submission = excluded ticks / (excluded + scored ticks) of the
  rules v0 result; a result without any tick has share 0.
- A-4 ``song_hash`` = SHA-256 of the input WAV bytes; ``performance_id`` = first 32 hex of the
  SHA-256 of song hash, player, rule version, take PCM hash and the family/level. Repeating a run
  with the same arguments is therefore a DUPLICATE; ``timestamp`` is an argument (default 0),
  never the clock, so records are deterministic.
- A-5 Refusals also cover a song unknown to the queue (discovered as not-prepared). Aborted
  songs are not modelled (H-5); the take is always sung to the end.
- A-6 A take WAV that ``usn.reftrack`` cannot track at all (silence) yields an empty frame list;
  an empty track scores 0 and is still submitted (score 0 is valid, INVALID_SCORE is not hit).
"""

import argparse
import hashlib
import json
import sys
import wave
from pathlib import Path

from usn import contourscore, fixtures, highscores, pipeline, prepverdict, reftrack, scoring, stages
from usn import readiness as rdy
from usn.paths import PathError, fail_json, resolve

CONTOUR_SEGMENT = "contour-only"
REF_HOP_S = 0.01


def _results(prep: prepverdict.Prep, song: str, wav: Path) -> dict:
    """Stage results of a prepared song (cache hits; same parameters as ``prepverdict.Runner``)."""
    side = prep.runner.sidecar(song)
    lyrics = side["lyrics"]
    params = {
        "vocalcut": {"variant": side["variant"]},
        "contour": {},
        "beatgrid": {},
        "lyricline": {"lyrics": pipeline.parse_lyrics(lyrics or "")},
        "assemble": {"title": wav.stem, "audio": wav.name},
    }
    cancel, results = stages.CancelToken(), {}
    for st in prep.runner.chain:
        if lyrics or st.id not in prepverdict.LYRIC_STAGES:
            up = {d: results[d] for d in prepverdict.DEPS[st.id]}
            results[st.id] = stages.run(st, stages.Inputs(wav, up, params[st.id], 0, {}, cancel))
    return results


def _load(results: dict, stage: str, name: str) -> dict:
    return json.loads(results[stage].artefacts[name])


def _reduced_model(results: dict, title: str, duration_s: float) -> tuple[dict, dict]:
    """(song model, contour reference) of a lyric-free song (A-2)."""
    contour = _load(results, "contour", "contour.json")
    grid = _load(results, "beatgrid", "beatgrid.json")
    notes = [
        {"start_s": n["onset_s"], "duration_s": n["duration_s"], "start_beat": None,
         "duration_beat": None, "pitch": n["pitch"], "kind": "normal", "text": "~",
         "confidence": n["confidence"]}
        for n in contour["notes"]
    ]  # fmt: skip
    model = {
        "schema": "usn.song-model/0",
        "metadata": {"title": title, "artist": None, "language": None, "year": None,
                     "genre": None},
        "media": {"audio": f"{title}.wav", "accompaniment": None, "video": None, "cover": None},
        "timing": {"bpm": grid["tempo_bpm"], "beat_s": None, "gap_s": 0.0, "start_s": None,
                   "end_s": None, "video_gap_s": None, "preview_start_s": None, "medley": None},
        "voices": [{"id": "P1", "lines": [{"notes": notes}]}],
        "segments": [{"start_s": 0.0, "end_s": duration_s, "reduction": CONTOUR_SEGMENT}],
        "provenance": {"origin": "auto", "stamp": "autoloop/0", "source": None},
    }  # fmt: skip
    frames = [
        {"t_s": n["onset_s"] + k * REF_HOP_S, "f0_hz": 440.0 * 2 ** ((n["pitch_midi"] - 69) / 12),
         "confidence": n["confidence"]}
        for n in contour["notes"]
        for k in range(int(n["duration_s"] / REF_HOP_S))
    ]  # fmt: skip
    return model, {"schema": "usn.contour/1", "frames": frames}


def _pitch_track(wav: Path) -> dict:
    frames = reftrack.track(wav)["frames"]
    return {
        "schema": scoring.PITCH_TRACK_SCHEMA,
        "frames": [[f["t_s"], f["f0_hz"], f["confidence"]] for f in frames],
    }


def _excluded_share(result: dict) -> float:
    ex = result["excluded"]["ticks"]
    scored = sum(n["ticks"] for n in result["notes"])
    return ex / (ex + scored) if ex + scored else 0.0  # A-3


def _wav_duration(wav: Path) -> float:
    with wave.open(str(wav), "rb") as w:
        return w.getnframes() / w.getframerate()


class Loop:
    """Headless select-sing-result loop over a ``prepverdict.Prep`` and a highscore store."""

    def __init__(self, out: Path, *, variant: str, theta: float, player: str, timestamp: int = 0):
        self.out, self.player, self.timestamp = out, player, timestamp
        self.prep = prepverdict.Prep(out / "store.json", variant=variant, theta=theta)
        self.scores_path = out / "highscores.json"
        self.wavs = {}

    def prepare(self, wav: Path, lyrics: bytes | None, lang: str) -> None:
        self.wavs[wav.stem] = wav
        self.prep.submit(wav.stem, wav, lyrics, lang)
        self.prep.drain()

    def play(self, song: str, family: str, level: float | None = None) -> dict:
        """Refuse or play ``song``; returns the record (JSON-serialisable, lyric-free)."""
        orch = self.prep.queue.orch
        if song not in orch.songs:
            orch.discover_audio(song)  # A-5
        view = self.prep.queue.view(song)
        rec = {"song": song, "state": view.state, "reason": view.reason,
               "offers": list(view.offers), "flags": list(view.flags)}  # fmt: skip
        if not view.playable:
            return {**rec, "played": False}
        wav = self.wavs[song]
        results = _results(self.prep, song, wav)
        duration = _wav_duration(wav)
        if "assemble" in results:
            model, ref = _load(results, "assemble", "song-model.json"), None
        else:
            model, ref = _reduced_model(results, song, duration)
        buf, truth = fixtures.synth(model, family, level)
        take_dir = resolve("USN_WORK_DIR") / "autoloop" / "takes"
        take = take_dir / f"{song}.{family}{'' if level is None else f'-{level:g}'}.wav"
        pcm = fixtures._pcm_bytes(buf)
        pcm_sha = fixtures._write_wav(take, pcm)
        track = _pitch_track(take)
        result = scoring.score(model, scoring.load_track(track))
        rec |= {
            "played": True,
            "take": {"family": family, "level": level, "pcm_sha256": pcm_sha,
                     "detuned_share": truth["detuned_share"]},
            "rules": result["rules"],
            "score": {k: result[k] for k in ("scorable", "total", "max_total", "note_points",
                                             "line_bonus", "earned_weight", "max_weight")},
            "excluded": result["excluded"],
            "contour": contourscore.score(model, ref, track) if ref else None,
            "submitted": None,
        }  # fmt: skip
        if ref is not None:  # reduced: nothing rules-v0-scorable to submit (A-2)
            return rec
        song_hash = hashlib.sha256(wav.read_bytes()).hexdigest()
        key = json.dumps([song_hash, self.player, scoring.RULE_VERSION, pcm_sha, family, level])
        res = highscores.HighscoreStore(self.scores_path).submit(
            performance_id=hashlib.sha256(key.encode()).hexdigest()[:32],
            song_hash=song_hash, player=self.player, score=result["total"],
            rule_version=scoring.RULE_VERSION, excluded_share=_excluded_share(result),
            timestamp=self.timestamp,
        )  # fmt: skip
        rec["submitted"] = {"ok": res.ok, "code": res.code, "rule_version": scoring.RULE_VERSION}
        return rec


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.autoloop", description=__doc__.split("\n")[0])
    ap.add_argument("--theta", type=float, required=True, help="confidence threshold, no default")
    ap.add_argument("--variant", required=True, choices=sorted(prepverdict.vocalcut.VARIANTS))
    ap.add_argument("--lang", required=True)
    ap.add_argument("--player", required=True)
    ap.add_argument("--family", required=True, choices=fixtures.SYN_FAMILIES)
    ap.add_argument("--level", type=float)
    ap.add_argument("--timestamp", type=int, default=0)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--lyrics-dir", type=Path)
    ap.add_argument("wav", type=Path, help="stereo 16-bit PCM WAV mix")
    a = ap.parse_args(argv)
    try:
        out = a.out.resolve()
        if not out.is_relative_to(resolve("USN_WORK_DIR")):
            print(json.dumps({"ok": False, "reason": "output_outside_work", "out": str(out)}))
            return 2
        out.mkdir(parents=True, exist_ok=True)
        loop = Loop(out, variant=a.variant, theta=a.theta, player=a.player, timestamp=a.timestamp)
        lyr = a.lyrics_dir / f"{a.wav.stem}.txt" if a.lyrics_dir else None
        loop.prepare(a.wav, lyr.read_bytes() if lyr and lyr.is_file() else None, a.lang)
        rec = loop.play(a.wav.stem, a.family, a.level)
        text = json.dumps(rec, indent=2, sort_keys=True, allow_nan=False) + "\n"
        (out / "autoloop.json").write_text(text, encoding="utf-8")
    except PathError as e:
        return fail_json(e)
    except (OSError, rdy.ReadinessError, ValueError, KeyError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(text, end="")
    return 0 if rec["played"] else 3


if __name__ == "__main__":
    sys.exit(main())
