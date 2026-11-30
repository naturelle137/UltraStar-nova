# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Compare known-lyrics alignment with line placement (SP-A3.1, SP-F7, DR-EX09).

Run ``python -m usn.alignprep --variant centre|mask --stage align|lyricline
--lyrics LYRICS.txt --out OUTDIR [--truth REF.txt] SONG.wav``. Inputs, output
boundary, replacement behaviour and song-model export follow usn.pipeline. The
report contains both placements and, when truth is supplied, per-song SP-K4
side by side; these are diagnostics, not a verdict or a winner.

Prototype assumptions: truth is a classic song with one reference note per
input syllable in voice/line order; mismatched counts are reported as an error.
Line placement uses pipeline's note grouping and returns all syllables unplaced
when the group count differs. A partial alignment remains in the song record
(report.json) with no_evidence flags; a model is exported only when every note
and syllable can be assembled without guessing. Skipped notes are not invented.
No maturity credit, product-stack choice, corpus or performance claim is made.
"""

import argparse
import json
import sys
from pathlib import Path

from usn import align, codec, metrics, pipeline, stages, vocalcut
from usn.paths import PathError, fail_json


class AlignStage(pipeline._Stage):
    id = "lyricline"
    version = "usn.align-out/0"

    def run(self, inputs):
        t0 = self._begin(inputs)
        notes = pipeline._load(inputs, "contour", "contour.json")["notes"]
        result = align.align(inputs.params["lyrics"], notes)
        return pipeline._stamp_result(
            self,
            inputs,
            {"lyricline.json": pipeline._json(result)},
            [],
            t0,
            pipeline._seconds(inputs.audio),
            "monotone_dp",
        )


def run(
    audio: Path,
    lyrics: str,
    *,
    variant: str,
    stage: str,
    outdir: Path | None = None,
    truth: bytes | None = None,
) -> dict:
    """Run both lyric stages on the same input; export the selected placement if complete."""
    rep = {
        "status": "failed",
        "stage": None,
        "reason": None,
        "detail": "",
        "stages": {},
        "placements": {},
        "sp_k4": None,
        "reimport": None,
    }
    try:
        if stage not in ("align", "lyricline"):
            raise pipeline.PipelineError("input", "unknown_stage", stage)
        if outdir is not None:
            outdir = pipeline.prepare_output(outdir, (audio,))
        lines = pipeline.parse_lyrics(lyrics)
        if not lines:
            raise pipeline.PipelineError("lyricline", "lyrics_empty")
        cancel = stages.CancelToken()
        results = {}
        for st, params, deps in (
            (pipeline.VocalCutStage(), {"variant": variant}, []),
            (pipeline.ContourStage(), {}, ["vocalcut"]),
            (pipeline.BeatGridStage(), {}, []),
        ):
            inp = stages.Inputs(audio, {k: results[k] for k in deps}, params, 0, {}, cancel)
            try:
                results[st.id] = stages.run(st, inp)
            except vocalcut.VocalCutError as e:
                raise pipeline.PipelineError(st.id, e.reason, str(e)) from e
            except OSError as e:
                raise pipeline.PipelineError(st.id, "unreadable_input", str(e)) from e
            rep["stages"][st.id] = {"ran": st.ran, "key": results[st.id].cache_key}
        lyric_results = {}
        for name, st in (("align", AlignStage()), ("lyricline", pipeline.LyricLineStage())):
            inp = stages.Inputs(
                audio,
                {k: results[k] for k in ("contour", "beatgrid")},
                {"lyrics": lines},
                0,
                {},
                cancel,
            )
            try:
                lyric_results[name] = stages.run(st, inp)
                placement = json.loads(lyric_results[name].artefacts["lyricline.json"])
                rep["stages"][name] = {"ran": st.ran, "key": lyric_results[name].cache_key}
            except pipeline.PipelineError as e:
                placement = {
                    "error": e.reason,
                    "detail": e.detail,
                    "aligned": [None for line in lines for _ in line],
                }
            rep["placements"][name] = placement
        if truth is not None:
            ref = codec.parse(truth)
            if ref.model is None or ref.status == "fatal":
                raise pipeline.PipelineError("truth", "unreadable_truth")
            reference = [
                {"onset_s": n["start_s"], "line": i}
                for v in ref.model["voices"]
                for i, line in enumerate(v["lines"])
                for n in line["notes"]
            ]
            if len(reference) != sum(map(len, lines)):
                raise pipeline.PipelineError("truth", "syllable_count_mismatch")
            rep["sp_k4"] = {
                name: metrics.sp_k4_song(reference, placement["aligned"])
                for name, placement in rep["placements"].items()
            }
        selected = rep["placements"][stage]
        if "error" in selected:
            raise pipeline.PipelineError(stage, selected["error"], selected["detail"])
        aligned = selected["aligned"]
        notes = json.loads(results["contour"].artefacts["contour.json"])["notes"]
        if any(a is None or a["level"] != "syllable" for a in aligned) or len(aligned) != len(
            notes
        ):
            rep.update(status="reduced", stage=stage, reason="incomplete_placement")
            return rep
        results["lyricline"] = lyric_results[stage]
        st = pipeline.AssembleStage()
        inp = stages.Inputs(
            audio,
            {k: results[k] for k in ("contour", "beatgrid", "lyricline")},
            {"title": audio.stem, "audio": audio.name},
            0,
            {},
            cancel,
        )
        result = stages.run(st, inp)
        rep["stages"]["assemble"] = {"ran": st.ran, "key": result.cache_key}
        art = result.artefacts
        rep["reimport"] = pipeline.reimport(json.loads(art["song-model.json"]), art["song.txt"])
        if not rep["reimport"]["ok"]:
            raise pipeline.PipelineError("export", "reimport_mismatch")
        if outdir is not None:
            outdir.mkdir(parents=True, exist_ok=True)
            try:
                (outdir / "song.txt").write_bytes(art["song.txt"])
                (outdir / "song-model.json").write_bytes(art["song-model.json"])
            except OSError:
                pipeline.prepare_output(outdir)
                raise
        rep["status"] = "ok"
    except pipeline.PipelineError as e:
        rep.update(status="failed", stage=e.stage, reason=e.reason, detail=e.detail)
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--variant", required=True, choices=sorted(vocalcut.VARIANTS))
    ap.add_argument("--stage", required=True, choices=("align", "lyricline"))
    ap.add_argument("--lyrics", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--truth", type=Path)
    ap.add_argument("wav", type=Path)
    a = ap.parse_args(argv)
    try:
        out = pipeline.prepare_output(a.out, (a.wav, a.lyrics, *((a.truth,) if a.truth else ())))
        try:
            rep = run(
                a.wav,
                a.lyrics.read_text(encoding="utf-8"),
                variant=a.variant,
                stage=a.stage,
                outdir=out,
                truth=a.truth.read_bytes() if a.truth else None,
            )
        except OSError as e:
            rep = {
                "status": "failed",
                "stage": "input",
                "reason": "unreadable_file",
                "detail": str(e),
            }
        out.mkdir(parents=True, exist_ok=True)
        (out / "report.json").write_text(json.dumps(rep, indent=2) + "\n")
    except PathError as e:
        return fail_json(e)
    except pipeline.PipelineError as e:
        rep = {"status": "failed", "stage": e.stage, "reason": e.reason, "detail": e.detail}
    except OSError as e:
        rep = {"status": "failed", "stage": "input", "reason": "unreadable_file", "detail": str(e)}
    print(json.dumps(rep, indent=2))
    return 0 if rep["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
