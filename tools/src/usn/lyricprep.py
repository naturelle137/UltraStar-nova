# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.lyricprep: plain user lyrics + song WAV + language -> song model + classic .txt
(SP-F6, SP-A3.4, DR-M05 tooling part; ML-C15, KPI-16).

Run ``python -m usn.lyricprep --lang de|en|CODE --variant centre|mask --lyrics PLAIN.txt --out
OUTDIR SONG.wav``. OUTDIR must lie under USN_WORK_DIR (ADR-0021). Chain, existing modules
reused unchanged: ``normalise`` (this module) -> ``usn.syllabify`` (syllable marks) ->
``usn.pipeline`` (vocalcut, contour, beatgrid, lyricline, assemble, KPI-16 re-import) -> OUTDIR
``song.txt``, ``song-model.json``, ``report.json`` (pipeline report plus ``lyrics``). Tooling
only: no maturity credit, no product-stack choice (DR-AD01), no corpus, no media in the repo,
no measured run, no third-party dependency.

Normalisation of the input bytes (``normalise``): UTF-8 decode (a BOM is dropped), CRLF/CR ->
LF, whitespace-only lines and section-mark lines (a line that is only ``[Chorus]``, ``[Verse 2]``
...) are removed, whitespace inside a line is normalised to single spaces. Words are never
dropped or changed: ``prepare`` checks per line that the syllables joined with the join markers
removed equal the words of the line, else reason ``text_changed``.

Reason codes (stage ``lyrics``, in the report): ``lyrics_undecodable`` (not UTF-8),
``lyrics_empty`` (no text left after normalisation), ``text_changed`` (loss check failed, e.g.
a word ending in a hyphen, see syllabify S-2). Pipeline reasons pass through unchanged.

Language other than de/en: words stay unsplit, ``lyrics.flags`` holds ``unsupported_language``,
nothing is guessed (one syllable per word, so notes then map to words). ``lyrics`` in the report
records the input as a fact for KPI-G21/G22 (``input`` "plain", ``lang``, ``lines``,
``syllables``, ``flags``); no counting decision is made (OQ-13 open).

Prototype assumptions (the specs leave these open; none is a decision, no ADR):
- L-1 The language is an explicit argument, never detected; any code other than de/en is
  "unsupported".
- L-2 A section mark is a whole line in square brackets; brackets inside a lyric line stay text.
- L-3 Blank lines are removed, so the lyric line count is the count of text lines; the pipeline
  needs it equal to the sung line count (``line_count_mismatch`` otherwise).
- L-4 The report ``lyrics`` fact is added to the pipeline report only; the pipeline schema and
  metrics.md are untouched.
"""

import argparse
import json
import re
import sys
from pathlib import Path

from usn import pipeline, syllabify, vocalcut
from usn.paths import PathError, fail_json

_SECTION = re.compile(r"^\[[^\[\]]*\]$")


class LyricError(Exception):
    def __init__(self, reason: str, detail: str = ""):
        super().__init__(f"lyrics: {reason}: {detail}" if detail else f"lyrics: {reason}")
        self.reason, self.detail = reason, detail


def normalise(data: bytes) -> list[str]:
    """Bytes -> text lines (words only, single spaces); raises LyricError."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise LyricError("lyrics_undecodable", str(e)) from e
    lines = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = " ".join(raw.replace("﻿", "").split())
        if line and not _SECTION.match(line):
            lines.append(line)
    if not lines:
        raise LyricError("lyrics_empty")
    return lines


def prepare(data: bytes, lang: str) -> tuple[str, dict]:
    """Bytes + language -> (syllable-marked lyrics for usn.pipeline, ``lyrics`` fact)."""
    lines = normalise(data)
    res = syllabify.syllabify_text("\n".join(lines), lang)
    for i, (src, marked) in enumerate(zip(lines, res.lines, strict=True), 1):
        joined = " ".join("".join(pipeline.parse_lyrics(marked)[0]).split()) if marked else ""
        if joined != src:
            raise LyricError("text_changed", f"line {i}")
    fact = {"input": "plain", "lang": lang, "lines": len(lines),
            "syllables": sum(len(m.split()) for m in res.lines), "flags": res.flags}  # fmt: skip
    return "\n".join(res.lines) + "\n", fact


def run(audio: Path, data: bytes, lang: str, *, variant: str, outdir: Path | None = None,
        truth: bytes | None = None) -> dict:  # fmt: skip
    """Whole chain; returns the report dict (``lyrics`` added when the lyrics were prepared)."""
    try:
        marked, fact = prepare(data, lang)
    except LyricError as e:
        return pipeline.Report(stage="lyrics", reason=e.reason, detail=e.detail).as_dict()
    rep = pipeline.run_pipeline(audio, marked, variant=variant, outdir=outdir, truth=truth)
    return {**rep.as_dict(), "lyrics": fact}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.lyricprep", description=__doc__.split("\n")[0])
    ap.add_argument("--lang", required=True, help="de|en; any other code leaves words unsplit")
    ap.add_argument("--variant", required=True, choices=sorted(vocalcut.VARIANTS))
    ap.add_argument("--lyrics", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--truth", type=Path, help="reference classic .txt (accuracy report only)")
    ap.add_argument("wav", type=Path, help="stereo 16-bit PCM WAV mix")
    a = ap.parse_args(argv)
    try:
        out = pipeline.prepare_output(a.out, (a.wav, a.lyrics, *((a.truth,) if a.truth else ())))
        try:
            rep = run(a.wav, a.lyrics.read_bytes(), a.lang, variant=a.variant, outdir=out,
                      truth=a.truth.read_bytes() if a.truth else None)  # fmt: skip
        except OSError as e:
            rep = pipeline.Report(stage="input", reason="unreadable_file", detail=str(e)).as_dict()
        out.mkdir(parents=True, exist_ok=True)
        (out / "report.json").write_text(json.dumps(rep, indent=2) + "\n")
    except PathError as e:
        return fail_json(e)
    except pipeline.PipelineError as e:
        rep = pipeline.Report(stage=e.stage, reason=e.reason, detail=e.detail).as_dict()
    print(json.dumps(rep, indent=2))
    return 0 if rep["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
