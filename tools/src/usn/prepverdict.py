# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.prepverdict: real audio-to-song stages -> preparation queue -> readiness verdict -> TL-K1
record (DR-M21, SP-A4.5, ML-C9, KPI-07 tooling part).

Run ``python -m usn.prepverdict --theta X --variant centre|mask --lang de|en --tl-variant
V0|V1|V2 --stratum NAME --out OUTDIR [--lyrics-dir DIR] SONG.wav...``. OUTDIR must lie under
USN_WORK_DIR (ADR-0021). Song id = WAV file stem; plain lyrics of a song are ``DIR/<stem>.txt``
(absent file = no lyrics). Writes OUTDIR ``records.jsonl`` (one ``usn.autoplay`` record per song,
counting input of ``python -m usn.autoplay``) and ``prepverdict.json`` (per song state, reason,
offers, flags, facts; no lyrics, audio or paths). Exit 0 when every song reached a state.
Tooling only: no maturity credit, no product-stack choice (DR-AD01), no corpus, no media in the
repo, no measured run, no new dependency; generated files only under USN_WORK_DIR.

Layering, all existing modules reused unchanged: ``usn.pipeline`` stage classes (vocalcut,
contour, beatgrid, lyricline, assemble) behind ``usn.stages`` (cache, validation);
``usn.prepqueue.PrepQueue`` (queue order, restart recovery, commit hooks) over
``usn.readiness.Orchestrator`` (the only place a state changes); ``usn.verdict.decide`` (verdict
from segment confidences and facts); ``usn.autoplay`` (record format). ``Runner`` replaces the
queue's fake-stage chain and ends every run in an ``Artefacts`` (RDY-20) or a ``StageFault``
(RDY-21); ``usn.readiness`` commits the state. The threshold ``theta`` is an explicit argument
without default (calibration is OQ-20, not decided here).

Verdict inputs: ``segments`` = the validated confidences of the lyric-free stages contour (per
note) and beatgrid (one span), verbatim; nothing is substituted, so no segments = failed
INCOMPLETE (``usn.verdict``). Placeholder confidences (vocalcut 0) and lyric-dependent stages
are not aggregated. ``lyrics_present`` = usable lyrics were supplied; ``complete`` and
``decodable`` are derived below.

Fault mapping (readiness-semantics.md): input WAV unreadable/empty (VocalCutError
unreadable_wav|empty_input, OSError) -> failed DECODE (RDY-27: CLASSIC, RETRY); other pipeline
refusals (no notes, no grid, line mismatch, reduced line, mono input) and invalid stage results
(ValueError) -> failed INCOMPLETE (RDY-36); MemoryError -> failed WORKER_OOM (RDY-30); any other
exception -> STAGE_CRASH (RDY-28, fallback-offered). Missing lyrics -> playable-reduced
MISSING_LYRICS with flag lyrics-free (RDY-38; lyricline and assemble are skipped) because
``usn.readiness`` publishes that flag; low confidence -> fallback-offered LOW_CONFIDENCE (RDY-32:
the contour mode is not published by readiness, so it is not offered as reduced).

Prototype assumptions (the specs leave these open; none is a decision, no ADR):
- V-1 Coverage (the pipeline report has no coverage fact; CTO decision on issue #190):
  ``complete`` = every stage result applicable to the song is present and valid (``usn.stages``
  validated) AND the decoded accompaniment duration equals the decoded input duration within one
  analysis hop. The hop is the contour hop, ``hop_length / sample_rate`` seconds. Not derivable
  (decode error) -> ``complete`` false, never a guess.
- V-2 ``decodable`` = the accompaniment WAV decodes via ``usn.audio.read_wav``; the input is
  decoded the same way. Either decode failing -> false.
- V-3 Usable lyrics = ``usn.lyricprep.prepare`` succeeds; lyrics that cannot be prepared
  (undecodable, empty, text changed) count as absent, never repaired.
- V-4 Song inputs (variant, language, prepared lyrics) are stored in a sidecar JSON per song in
  ``USN_WORK_DIR/prepverdict/inputs`` before the song is enqueued, so a restarted process has
  them. They are part of the stage parameters, hence of the cache key. The stage chain is
  identical for every song (pipeline identity); a song without lyrics skips the last two stages.
- V-5 No stage timeout: a hung stage blocks the single worker (``usn.prepqueue`` offers
  timeouts only for its own chain). ``theta`` is not part of the pipeline identity; a song that
  is already playable keeps its state until invalidated and enqueued again.
- V-6 The record's verdict is the committed readiness state in the TL-K1 vocabulary
  (``usn.verdict.STATE_VERDICT``); ``artefacts_complete`` is the ``complete`` fact (false when
  no fact was derived); ``sp_k6s`` and ``sp_k4_line`` are null (oracle values come from other
  tooling), ``manual_intervention`` false. The variant V0..V2 and the stratum are arguments.
- V-7 The first segment confidence aggregation is ``usn.verdict``'s (minimum, value exactly at
  theta is not low); reduced modes offered to ``usn.verdict`` are only ``lyrics-free``.
"""

import argparse
import json
import sys
import tempfile
import wave
from pathlib import Path

from usn import audio, autoplay, contour, lyricprep, pipeline, prepqueue, stages, verdict, vocalcut
from usn import readiness as rdy
from usn.paths import PathError, fail_json, resolve

CHAIN = (
    pipeline.VocalCutStage,
    pipeline.ContourStage,
    pipeline.BeatGridStage,
    pipeline.LyricLineStage,
    pipeline.AssembleStage,
)
DEPS = {
    "vocalcut": [],
    "contour": ["vocalcut"],
    "beatgrid": [],
    "lyricline": ["contour", "beatgrid"],
    "assemble": ["contour", "beatgrid", "lyricline"],
}
LYRIC_STAGES = ("lyricline", "assemble")
HOP_S = contour.PARAMS["hop_length"] / contour.PARAMS["sample_rate"]  # V-1
DECODE_REASONS = ("unreadable_wav", "empty_input")


def new_chain() -> list:
    return [cls() for cls in CHAIN]


def _decoded_s(path: Path) -> float | None:
    """Decoded duration via usn.audio; None when it does not decode (V-2)."""
    try:
        chans, rate = audio.read_wav(path)
    except Exception:  # noqa: BLE001 - wave.Error, struct.error, OSError: any decode failure
        return None
    return len(chans[0]) / rate if chans and rate else None


def _facts(audio_path: Path, results: dict, lyrics_present: bool, applicable) -> dict:
    """Segments and whole-song facts for usn.verdict from the stage results (V-1, V-2)."""
    segments = [s["confidence"] for sid in ("contour", "beatgrid") for s in results[sid].confidence]
    present = all(st in results for st in applicable)
    in_s = _decoded_s(audio_path)
    with tempfile.TemporaryDirectory(dir=resolve("USN_WORK_DIR")) as d:
        acc = Path(d) / "accompaniment.wav"
        acc.write_bytes(results["vocalcut"].artefacts["accompaniment.wav"])
        acc_s = _decoded_s(acc)
    decodable = acc_s is not None
    complete = bool(
        present and decodable and in_s is not None and in_s > 0 and abs(acc_s - in_s) <= HOP_S
    )
    return {"segments": segments, "complete": complete, "decodable": decodable,
            "lyrics_present": lyrics_present, "input_s": in_s}  # fmt: skip


class Runner:
    """Stage runner of ``rdy.Orchestrator`` (``run(song, progress)``) over the real stages."""

    def __init__(self, chain, inputs_dir: Path, *, variant: str, theta: float):
        if variant not in vocalcut.VARIANTS:
            raise ValueError(f"variant must be one of {sorted(vocalcut.VARIANTS)}")
        self.chain, self.inputs_dir, self.variant, self.theta = chain, inputs_dir, variant, theta
        self.inputs = {}  # offers select no inputs; kept for Orchestrator.select_offer
        self.facts = {}  # song -> facts of the last run

    def sidecar(self, song: str) -> dict:
        return json.loads((self.inputs_dir / f"{song}.json").read_text(encoding="utf-8"))

    def _stage(self, st, inputs):
        try:
            return stages.run(st, inputs)
        except vocalcut.VocalCutError as e:
            raise rdy.StageFault(
                "DECODE" if e.reason in DECODE_REASONS else "INCOMPLETE", ()
            ) from e
        except OSError as e:
            raise rdy.StageFault("DECODE", ()) from e
        except pipeline.PipelineError as e:
            raise rdy.StageFault("INCOMPLETE", ()) from e
        except stages.Cancelled as e:
            raise rdy.StageFault("INCOMPLETE", ()) from e
        except MemoryError as e:
            raise rdy.StageFault("WORKER_OOM") from e
        except ValueError as e:  # invalid stage result
            raise rdy.StageFault("INCOMPLETE", ()) from e

    def run(self, song, progress):
        rec = self._songs()[song]
        audio_path, side = Path(rec["audio"]), self.sidecar(song)
        lyrics = side["lyrics"]
        params = {
            "vocalcut": {"variant": side["variant"]},
            "contour": {},
            "beatgrid": {},
            "lyricline": {"lyrics": pipeline.parse_lyrics(lyrics or "")},
            "assemble": {"title": audio_path.stem, "audio": audio_path.name},
        }
        applicable = [s.id for s in self.chain if lyrics or s.id not in LYRIC_STAGES]
        cancel, results = stages.CancelToken(), {}
        for i, st in enumerate(self.chain):
            if st.id not in applicable:
                continue
            progress(st.id, i / len(self.chain))  # commit point; kill hooks propagate
            up = {d: results[d] for d in DEPS[st.id]}
            results[st.id] = self._stage(
                st, stages.Inputs(audio_path, up, params[st.id], 0, {}, cancel)
            )
            if st.id == "lyricline" and any(
                ln["reduced"]
                for ln in json.loads(results[st.id].artefacts["lyricline.json"])["lines"]
            ):
                raise rdy.StageFault("INCOMPLETE", ())  # line level only: nothing is invented
        facts = self.facts[song] = _facts(audio_path, results, bool(lyrics), applicable)
        res = verdict.decide(
            facts["segments"], complete=facts["complete"], decodable=facts["decodable"],
            theta=self.theta, lyrics_present=facts["lyrics_present"],
            reduced_modes=("lyrics-free",),
        )  # fmt: skip
        facts["verdict"] = res
        dur = facts["input_s"] or 0.0
        if res["state"] == rdy.PLAYABLE:
            return rdy.Artefacts(dur, dur)
        if res["state"] == rdy.REDUCED:  # RDY-38; offers come from usn.readiness
            return rdy.Artefacts(dur, dur, flags=tuple(res["flags"]), reason=res["reason"])
        raise rdy.StageFault(res["reason"], None if res["reason"] != "INCOMPLETE" else ())

    def _songs(self):
        return self.queue.orch.songs


class Prep:
    """Preparation queue with real stages; ``submit`` then ``drain``, ``record`` per song."""

    def __init__(self, store: Path, *, variant: str, theta: float, hook=None):
        self.inputs_dir = resolve("USN_WORK_DIR") / "prepverdict" / "inputs"
        self.inputs_dir.mkdir(parents=True, exist_ok=True)
        chain = new_chain()
        self.queue = prepqueue.PrepQueue(store, chain, hook=hook)
        self.runner = Runner(chain, self.inputs_dir, variant=variant, theta=theta)
        self.runner.queue = self.queue
        self.queue.orch.stages = self.runner
        self.variant = variant

    def submit(self, song: str, wav: Path, lyrics: bytes | None, lang: str, on_demand=False):
        """Store the song inputs (V-4), then enqueue; returns the readiness view."""
        marked = None
        if lyrics is not None:
            try:
                marked, _ = lyricprep.prepare(lyrics, lang)  # V-3
            except lyricprep.LyricError:
                marked = None
        side = self.inputs_dir / f"{song}.json"
        tmp = side.with_name(side.name + ".tmp")
        tmp.write_text(json.dumps({"variant": self.variant, "lang": lang, "lyrics": marked}))
        tmp.replace(side)
        return self.queue.enqueue(song, wav, _header_s(wav), on_demand)

    def drain(self):
        return self.queue.drain()

    def record(self, song: str, *, tl_variant: str, stratum: str) -> dict:
        """One usn.autoplay record from the committed state (V-6)."""
        view = self.queue.view(song)
        facts = self.runner.facts.get(song)
        res = {"verdict": verdict.STATE_VERDICT.get(view.state, "failed")}
        return verdict.autoplay_record(
            res, song=song, variant=tl_variant, stratum=stratum,
            artefacts_complete=bool(facts and facts["complete"]),
        )  # fmt: skip

    def summary(self, song: str) -> dict:
        v = self.queue.view(song)
        facts = self.runner.facts.get(song)
        keep = {k: facts[k] for k in ("complete", "decodable", "lyrics_present")} if facts else None
        n = len(facts["segments"]) if facts else None
        return {"state": v.state, "reason": v.reason, "offers": list(v.offers),
                "flags": list(v.flags), "facts": keep, "segments": n}  # fmt: skip


def _header_s(wav: Path) -> float | None:
    try:
        with wave.open(str(wav), "rb") as w:
            return w.getnframes() / w.getframerate()
    except (wave.Error, EOFError, OSError, ZeroDivisionError):
        return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m usn.prepverdict", description=__doc__.split("\n")[0]
    )
    ap.add_argument("--theta", type=float, required=True, help="confidence threshold, no default")
    ap.add_argument("--variant", required=True, choices=sorted(vocalcut.VARIANTS))
    ap.add_argument("--lang", required=True, help="de|en; any other code leaves words unsplit")
    ap.add_argument("--tl-variant", required=True, choices=autoplay.VARIANTS)
    ap.add_argument("--stratum", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--lyrics-dir", type=Path)
    ap.add_argument("wav", type=Path, nargs="+", help="stereo 16-bit PCM WAV mixes")
    a = ap.parse_args(argv)
    try:
        out = a.out.resolve()
        if not out.is_relative_to(resolve("USN_WORK_DIR")):
            print(json.dumps({"ok": False, "reason": "output_outside_work", "out": str(out)}))
            return 2
        out.mkdir(parents=True, exist_ok=True)
        prep = Prep(out / "store.json", variant=a.variant, theta=a.theta)
        for wav in a.wav:
            lyr = a.lyrics_dir / f"{wav.stem}.txt" if a.lyrics_dir else None
            data = lyr.read_bytes() if lyr and lyr.is_file() else None
            prep.submit(wav.stem, wav, data, a.lang)
        prep.drain()
        songs = [w.stem for w in a.wav]
        recs = [prep.record(s, tl_variant=a.tl_variant, stratum=a.stratum) for s in songs]
        text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in recs)
        autoplay.parse(text)  # the record must be valid TL-K1 input
        (out / "records.jsonl").write_text(text, encoding="utf-8")
        summary = {s: prep.summary(s) for s in songs}
        (out / "prepverdict.json").write_text(json.dumps(summary, indent=2) + "\n")
    except PathError as e:
        return fail_json(e)
    except (OSError, rdy.ReadinessError, ValueError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
