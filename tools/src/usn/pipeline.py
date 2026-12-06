# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.pipeline: stereo song + known lyrics -> song model v0 + classic .txt (DR-M05/DR-M21 tooling).

Run: ``python -m usn.pipeline --variant centre|mask --lyrics LYRICS.txt --out OUTDIR [--truth
REF.txt] SONG.wav``. OUTDIR must lie under USN_WORK_DIR (ADR-0021; outputs carry lyrics and
audio-derived data, never the repo). The stage cache is ``usn.stages`` under USN_WORK_DIR.
Each run replaces the previous song and report files in OUTDIR; inputs must not overlap them.
Tooling only: no maturity credit, no product-stack choice (DR-AD01), no threshold verdict.

Chain (each behind the ``usn.stages`` contract and cache, modules reused, not copied; later
stages name their upstream results, so a changed stage version or input reruns that stage and
its dependants only; output is deterministic):
``vocalcut`` (mix -> vocals.wav) -> ``contour`` (vocals -> notes) | ``beatgrid`` (mix -> grid)
-> ``lyricline`` (notes grouped into lines, lyrics placed) -> ``assemble`` (song model + .txt).
The vocalcut variant is an explicit argument without default (#27 chooses, #30 measures).

Inputs: the stereo 16-bit WAV (mix) and the lyrics file; nothing else per song. Lyrics: one
line per song line; whitespace-separated tokens are syllables; a token ending in ``-`` joins
its word to the next syllable (no trailing space in the note text), any other syllable ends a
word (text gets a trailing space). ``--truth`` is an optional classic .txt used only to report
accuracy.

Report (JSON, ``Report.as_dict``): ``status`` "ok" (model and .txt written), "reduced" (a line
could only be placed at line level; lyricline result and notes reported, no model, no .txt:
nothing is invented) or "failed"; ``stage`` and ``reason`` name the failing stage; ``stages``
lists per stage ``ran`` (false = cache hit) and cache key; ``reimport`` is the KPI-16 check
(the written .txt re-parsed with the reference codec against the model, errors in beats);
``accuracy`` against ``--truth`` (counts, pitch/text hits, onset errors in beats).

Reasons (stage: code): vocalcut: VocalCutError codes (unreadable_wav, mono_input, ...);
contour: ``unreadable`` | ``no_notes``; beatgrid: RC-BG-* (``RC-BG-NO-PULSE`` = no grid);
lyricline: ``lyrics_empty`` | ``line_count_mismatch`` | ``unplaceable_lyrics``; assemble: RC-ASM-*;
export: ``reimport_mismatch``; output: ``output_outside_work`` | ``output_overlaps_input``.

Prototype assumptions (the specs leave these open; none is a decision, no ADR):
- P-1 Lines: notes are grouped into lyric lines where the gap between consecutive notes is at
  least ``assemble.LINE_GAP_BEATS`` grid beats; the group count must equal the lyric line count.
- P-2 One voice "P1", note kind "normal", pitch = contour MIDI pitch; the beatgrid is run on the
  mix (not on the accompaniment estimate), its quarter-beat grid is used as is.
- P-3 Title = WAV file stem, audio = WAV file name; no other metadata.
- P-4 Per-stage confidence: contour/assemble per note, lyricline per line, beatgrid one span;
  vocalcut reports its own (0). Resource profile: wall/cpu seconds of the stage, rtf per
  second of audio, peak_rss from getrusage; host measurements, no RC-SIM claim.
- P-5 A reduced line makes the whole result "reduced"; partial songs are not exported.
- P-6 Seed 0, no caps (no stage randomness). Cache entries hold artefacts only.
"""

import argparse
import json
import resource
import statistics
import sys
import tempfile
import time
import wave
from dataclasses import dataclass, field
from pathlib import Path

from usn import assemble, beatgrid, codec, contour, lyricline, songmodel, stages, vocalcut
from usn.paths import PathError, fail_json, resolve


class PipelineError(Exception):
    def __init__(self, stage: str, reason: str, detail: str = ""):
        super().__init__(f"{stage}: {reason}: {detail}" if detail else f"{stage}: {reason}")
        self.stage, self.reason, self.detail = stage, reason, detail


@dataclass
class Report:
    status: str = "failed"
    stage: str | None = None
    reason: str | None = None
    detail: str = ""
    stages: dict[str, dict] = field(default_factory=dict)
    reimport: dict | None = None
    accuracy: dict | None = None
    lyricline: dict | None = None

    def as_dict(self) -> dict:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


def _json(value) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def _stamp_result(stage, inputs, artefacts, conf, t0, seconds, method) -> stages.Result:
    wall, cpu = time.perf_counter() - t0[0], time.process_time() - t0[1]
    return stages.Result(
        artefacts,
        conf or [{"start": 0, "end": seconds, "confidence": 0}],
        {
            "peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "cpu_time": cpu,
            "wall_time": wall,
            "rtf": wall / seconds,
        },
        {
            "stage_id": stage.id,
            "method": method,
            "model_version": stage.version,
            "params_hash": stages.parameters_hash(inputs),
        },
    )


def _seconds(path: Path) -> float:
    try:
        with wave.open(str(path), "rb") as w:
            return max(w.getnframes() / w.getframerate(), 1e-3)
    except (wave.Error, EOFError, OSError):
        return 1.0


class _Stage:
    ran = False

    def _begin(self, inputs):
        inputs.cancel.check()
        self.ran = True
        return time.perf_counter(), time.process_time()


class VocalCutStage(_Stage, vocalcut.VocalCut):
    def run(self, inputs):
        self._begin(inputs)
        return super().run(inputs)


class ContourStage(_Stage):
    id = "contour"
    version = contour.SCHEMA
    # TD-004: line grouping and assembly need the gaps of the former usn.contour voicing gate
    params = {"min_probability": 0.5}

    def run(self, inputs):
        t0 = self._begin(inputs)
        vocals = inputs.upstream["vocalcut"].artefacts["vocals.wav"]
        with tempfile.TemporaryDirectory(dir=resolve("USN_WORK_DIR")) as d:
            wav = Path(d) / "vocals.wav"
            wav.write_bytes(vocals)
            try:
                res = contour.contour(wav, self.params)
            except (ValueError, OSError, RuntimeError) as e:
                raise PipelineError("contour", "unreadable", str(e)) from e
            seconds = _seconds(wav)
        if not res["notes"]:
            raise PipelineError("contour", "no_notes")
        notes = res["notes"]
        data = {"notes": notes, "unreliable_regions": res["unreliable_regions"],
                "stamp": res["stamp"]}  # fmt: skip
        conf = [{"start": n["onset_s"], "end": n["offset_s"], "confidence": n["confidence"]}
                for n in notes]  # fmt: skip
        return _stamp_result(self, inputs, {"contour.json": _json(data)}, conf, t0, seconds, "pyin")


class BeatGridStage(_Stage):
    id = "beatgrid"
    version = "usn.beatgrid/0-prototype"

    def run(self, inputs):
        t0 = self._begin(inputs)
        res = beatgrid.estimate_wav(inputs.audio)
        if res.status != "ok":
            raise PipelineError("beatgrid", res.reasons[0]["code"], res.reasons[0]["message"])
        end = res.beat_times_s[-1] + res.period_s
        conf = [{"start": 0, "end": end, "confidence": res.confidence}]
        return _stamp_result(
            self, inputs, {"beatgrid.json": _json(res.as_dict())}, conf, t0,
            _seconds(inputs.audio), "onset_autocorrelation",
        )  # fmt: skip


def _load(inputs: stages.Inputs, stage: str, name: str) -> dict:
    return json.loads(inputs.upstream[stage].artefacts[name])


class LyricLineStage(_Stage):
    id = "lyricline"
    version = "usn.lyricline-out/0"

    def run(self, inputs):
        t0 = self._begin(inputs)
        lyrics = inputs.params["lyrics"]
        notes = _load(inputs, "contour", "contour.json")["notes"]
        beat_s = 15.0 / _load(inputs, "beatgrid", "beatgrid.json")["beat_grid"]["bpm"]
        groups: list[list[dict]] = []
        for n in notes:
            if not groups or n["onset_s"] - groups[-1][-1]["offset_s"] >= (
                assemble.LINE_GAP_BEATS * beat_s
            ):
                groups.append([])
            groups[-1].append(n)
        if len(groups) != len(lyrics):
            detail = f"{len(groups)} note groups, {len(lyrics)} lyric lines"
            raise PipelineError("lyricline", "line_count_mismatch", detail)
        doc = [{"syllables": s, "notes": g} for s, g in zip(lyrics, groups, strict=True)]
        out = lyricline.place({"lines": doc})
        bad = [ln["line"] for ln in out["lines"] if not ln["placed"]]
        if bad:
            raise PipelineError("lyricline", "unplaceable_lyrics", f"lines {bad}")
        conf = [{"start": ln["onset_s"], "end": ln["offset_s"], "confidence": ln["confidence"]}
                for ln in out["lines"]]  # fmt: skip
        return _stamp_result(self, inputs, {"lyricline.json": _json(out)}, conf, t0,
                             _seconds(inputs.audio), "note_count_mapping")  # fmt: skip


class AssembleStage(_Stage):
    id = "assemble"
    version = assemble.STAMP

    def run(self, inputs):
        t0 = self._begin(inputs)
        notes = _load(inputs, "contour", "contour.json")["notes"]
        grid = _load(inputs, "beatgrid", "beatgrid.json")["beat_grid"]
        aligned = _load(inputs, "lyricline", "lyricline.json")["aligned"]
        strands = {
            "schema": assemble.SCHEMA,
            "metadata": {"title": inputs.params["title"]},
            "audio": inputs.params["audio"],
            "beat_grid": grid,
            "notes": [{"start_s": n["onset_s"], "duration_s": n["duration_s"],
                       "pitch": n["pitch"], "confidence": n["confidence"]} for n in notes],
            "syllables": [{"start_s": a["onset_s"], "end_s": a["offset_s"], "text": a["text"]}
                          for a in aligned],
        }  # fmt: skip
        res = assemble.assemble(strands)
        if res.model is None:
            raise PipelineError("assemble", res.reasons[0].code, res.reasons[0].message)
        txt = assemble.export(res)
        conf = [{"start": c["start_s"], "end": c["start_s"] + 1e-3,
                 "confidence": c["combined"] or 0.0} for c in res.confidence]  # fmt: skip
        art = {"song-model.json": _json(res.model), "song.txt": txt}
        return _stamp_result(self, inputs, art, conf, t0, _seconds(inputs.audio), "assemble_v0")


def parse_lyrics(text: str) -> list[list[str]]:
    """Lyrics file -> lines of syllable texts (see module docstring); blank lines are skipped."""
    lines = []
    for raw in text.splitlines():
        toks = raw.split()
        if toks:
            lines.append([t[:-1] if t.endswith("-") and len(t) > 1 else t + " " for t in toks])
    return lines


def _flat(model: dict) -> list[dict]:
    return [n for v in model["voices"] for ln in v["lines"] for n in ln["notes"]]


def reimport(model: dict, txt: bytes) -> dict:
    """KPI-16: re-parse the written .txt with the reference codec and compare with the model."""
    parsed = codec.parse(txt)
    if parsed.model is None or parsed.status == "fatal":
        return {"ok": False, "reasons": [r.code for r in parsed.reasons]}
    if errs := songmodel.verify_model(parsed.model):  # the product refuses such a song
        return {"ok": False, "invariants": errs[:3]}
    a, b = _flat(model), _flat(parsed.model)
    beat = model["timing"]["beat_s"]
    if len(a) != len(b):
        return {"ok": False, "notes": [len(a), len(b)]}
    ds = [abs(x["start_s"] - y["start_s"]) / beat for x, y in zip(a, b, strict=True)]
    dd = [abs(x["duration_s"] - y["duration_s"]) / beat for x, y in zip(a, b, strict=True)]
    same = all(x["text"] == y["text"] and x["pitch"] == y["pitch"]
               for x, y in zip(a, b, strict=True))  # fmt: skip
    short = [max(0.5, 1 - x["duration_s"] / beat) for x in a]  # durations clamp to >= 1 beat
    ok = (
        same
        and max(ds) <= 0.5 + 1e-6
        and all(d <= s + 1e-6 for d, s in zip(dd, short, strict=True))
    )
    return {
        "ok": ok,
        "notes": len(a),
        "max_start_err_beats": max(ds),
        "max_duration_err_beats": max(dd),
    }


def accuracy(model: dict, truth: dict) -> dict:
    """Report only (no verdict): note-by-note comparison of two models in file order."""
    got, ref = _flat(model), _flat(truth)
    pairs = list(zip(got, ref, strict=False))
    beat = truth["timing"]["beat_s"]
    err = [abs(g["start_s"] - r["start_s"]) / beat for g, r in pairs]
    return {
        "notes_got": len(got),
        "notes_truth": len(ref),
        "pitch_hits": sum(g["pitch"] == r["pitch"] for g, r in pairs),
        "text_hits": sum(g["text"] == r["text"] for g, r in pairs),
        "onset_err_beats_median": statistics.median(err) if err else None,
        "onset_err_beats_max": max(err) if err else None,
    }


def prepare_output(outdir: Path, inputs: tuple[Path, ...] = ()) -> Path:
    out = outdir.resolve()
    if not out.is_relative_to(resolve("USN_WORK_DIR")):
        raise PipelineError("output", "output_outside_work", str(out))
    names = ("song.txt", "song-model.json", "report.json")
    if any((out / name).resolve() == p.resolve() for name in names for p in inputs):
        raise PipelineError("output", "output_overlaps_input", str(out))
    for name in names:
        (out / name).unlink(missing_ok=True)
    return out


def run_pipeline(audio: Path, lyrics: str, *, variant: str, outdir: Path | None = None,
                 truth: bytes | None = None) -> Report:  # fmt: skip
    """Run the chain; ``variant`` has no default. Writes song.txt/song-model.json to outdir."""
    rep = Report()
    cancel = stages.CancelToken()
    lines = parse_lyrics(lyrics)
    chain = [VocalCutStage(), ContourStage(), BeatGridStage(), LyricLineStage(),
             AssembleStage()]  # fmt: skip
    params = {
        "vocalcut": {"variant": variant},
        "contour": {},
        "beatgrid": {},
        "lyricline": {"lyrics": lines},
        "assemble": {"title": audio.stem, "audio": audio.name},
    }
    deps = {"contour": ["vocalcut"], "beatgrid": [], "lyricline": ["contour", "beatgrid"],
            "assemble": ["contour", "beatgrid", "lyricline"], "vocalcut": []}  # fmt: skip
    results: dict[str, stages.Result] = {}
    try:
        if outdir is not None:
            outdir = prepare_output(outdir, (audio,))
        if not lines:
            raise PipelineError("lyricline", "lyrics_empty")
        for st in chain:
            if st.id == "assemble":
                reduced = [
                    ln
                    for ln in json.loads(results["lyricline"].artefacts["lyricline.json"])["lines"]
                    if ln["reduced"]
                ]
                if reduced:
                    rep.status, rep.stage, rep.reason = "reduced", "lyricline", "line_level_only"
                    rep.lyricline = json.loads(results["lyricline"].artefacts["lyricline.json"])
                    return rep
            up = {d: results[d] for d in deps[st.id]}
            inp = stages.Inputs(audio, up, params[st.id], 0, {}, cancel)
            try:
                results[st.id] = stages.run(st, inp)
            except vocalcut.VocalCutError as e:
                raise PipelineError(st.id, e.reason, str(e)) from e
            except OSError as e:
                raise PipelineError(st.id, "unreadable_input", str(e)) from e
            rep.stages[st.id] = {"ran": st.ran, "key": results[st.id].cache_key}
        art = results["assemble"].artefacts
        model = json.loads(art["song-model.json"])
        rep.reimport = reimport(model, art["song.txt"])
        if not rep.reimport["ok"]:
            raise PipelineError("export", "reimport_mismatch")
        if truth is not None:
            ref = codec.parse(truth)
            rep.accuracy = (
                accuracy(model, ref.model) if ref.model else {"error": "truth unreadable"}
            )
        if outdir is not None:
            outdir.mkdir(parents=True, exist_ok=True)
            try:
                (outdir / "song.txt").write_bytes(art["song.txt"])
                (outdir / "song-model.json").write_bytes(art["song-model.json"])
            except OSError:
                prepare_output(outdir)
                raise
        rep.status = "ok"
    except PipelineError as e:
        rep.status, rep.stage, rep.reason, rep.detail = "failed", e.stage, e.reason, e.detail
    return rep


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.pipeline", description=__doc__.split("\n")[0])
    ap.add_argument("--variant", required=True, choices=sorted(vocalcut.VARIANTS))
    ap.add_argument("--lyrics", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--truth", type=Path, help="reference classic .txt (accuracy report only)")
    ap.add_argument("wav", type=Path, help="stereo 16-bit PCM WAV mix")
    a = ap.parse_args(argv)
    try:
        out = prepare_output(a.out, (a.wav, a.lyrics, *((a.truth,) if a.truth else ())))
        try:
            rep = run_pipeline(
                a.wav, a.lyrics.read_text(encoding="utf-8"), variant=a.variant, outdir=out,
                truth=a.truth.read_bytes() if a.truth else None,
            )  # fmt: skip
        except OSError as e:
            rep = Report(stage="input", reason="unreadable_file", detail=str(e))
        out.mkdir(parents=True, exist_ok=True)
        (out / "report.json").write_text(json.dumps(rep.as_dict(), indent=2) + "\n")
    except PathError as e:
        return fail_json(e)
    except PipelineError as e:
        rep = Report(stage=e.stage, reason=e.reason, detail=e.detail)
    except OSError as e:
        rep = Report(stage="input", reason="unreadable_file", detail=str(e))
    print(json.dumps(rep.as_dict(), indent=2))
    return 0 if rep.status == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
