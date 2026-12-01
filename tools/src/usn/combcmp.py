# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.combcmp: compare contour input and lyric placement combinations on synthetic songs (DR-EX12).

Run: ``python -m usn.combcmp [--seed N] [--songs N] [--out FILE]`` (JSON on stdout). Generated
audio, the stage cache and ``--out`` live under USN_WORK_DIR (ADR-0021); nothing is written
to the repo. Tooling only: no maturity credit, no product-stack choice (DR-AD01), no corpus,
no measured run on the host (resource profiles are not part of the output), no new
dependency. Diagnostic only: the report names no winner and no margin verdict; it is marked
``synthetic`` and not usable as evidence for DR-AD08.

Combinations (6 per song): contour input (``mix`` = the stereo mix, ``centre`` and ``mask`` =
the ``usn.vocalcut`` vocal estimate of that variant) x lyric placement (``lyricline`` =
``usn.lyricline`` on pipeline's note groups, ``align`` = ``usn.align`` note-informed monotone
DP). Every song runs on the ``usn.stages`` contract and cache (stages reused from
``usn.pipeline`` / ``usn.alignprep``, not copied): contour, beatgrid (on the mix, once per
song), placement, assemble. The song model assembled from the placement is scored (SP-K6.S).

Per song and combination (``rows``): SP-K2 match share, SP-K3 onset F-measure (+ median
absolute onset deviation in ms), SP-K4 syllable and line share, all via ``usn.metrics``
against ``usn.gt`` of the synthetic reference model; SP-K6.S ratio via ``usn.scoring`` =
score of the generated model / score of the reference model for the perfect DS-SYN
performance of the reference (as ``usn.degrade``). ``aggregate`` per combination: failure
counts, macro mean and bootstrap interval (``usn.stats.bootstrap``, 2000 resamples, KPI-G08)
of each headline metric, and ``usn.metrics.sp_k6_s`` (median, p10). ``contrasts``: paired
per-song differences (second minus first) with the same bootstrap interval, no pass/fail.
Interval and songs are seeded with ``--seed`` (default ``fixtures.DEFAULT_SEED``, recorded);
the output is deterministic.

Failures: a combination that fails stays a row with ``status`` "failed", the failing
``stage`` and ``reason``, and counts in ``aggregate.failed`` and every denominator. Reasons
are those of pipeline/alignprep (``PipelineError``, ``VocalCutError``) plus ``incomplete_
placement`` (align) / ``line_level_only`` (lyricline) at stage ``lyricline`` (some syllable
not placed on a note: nothing is invented, no model) and ``invalid_model`` at stage ``score``.

Prototype assumptions (the specs leave these open; none is a decision, no ADR):
- C-1 ``mix`` feeds the contour stage the stereo mix as is (the contour stage downmixes to
  mono); it is passed as a pseudo upstream result named like the vocalcut artefact, so the
  cache key follows the audio content.
- C-2 Synthetic mix: centre-panned harmonic tone (the reference song) plus a click pulse on
  every quarter note panned hard left (an antiphase pulse would vanish in the mono downmix
  that beatgrid and contour use, leaving beatgrid without evidence). The vocal estimates
  therefore keep half of the pulse.
- C-3 Lyrics: one line per reference line of voice 1, one syllable per reference note, the
  note text as syllable text; K4 compares syllables by position.
- C-4 A stage failure keeps the metrics of the stages that ran; every metric a combination
  could not produce counts as the empty result of ``usn.metrics`` (a share of 0.0), so
  failures lower the macro mean instead of leaving the denominator. Headline metrics are
  shares in [0, 1] (K2 match, K3 onset F, K4 syllable/line share, K6.S ratio).
- C-5 Contrasts: input effect inside each placement (centre-mix, mask-mix, mask-centre) and
  placement effect inside each input (align-lyricline); K6.S ratio is not capped at 1.
- C-6 Stage seed 0, no caps (no stage randomness); songs come from ``make_song`` here
  (six lines; random ``fixtures.make_song`` songs merge equal-pitch neighbours in the
  contour and never assemble), beatgrid and note grouping as pipeline P-1/P-2.
- C-7 With few songs the bootstrap interval is wide; it is reported as is.
"""

import argparse
import json
import random
import sys
from pathlib import Path

from usn import (
    alignprep,
    audio,
    fixtures,
    gt,
    metrics,
    pipeline,
    scoring,
    scoring_suite,
    stages,
    stats,
    vocalcut,
)
from usn.conformance import expected_model
from usn.paths import PathError, fail_json, resolve

SCHEMA = "usn.combcmp/0"
INPUTS = ("mix", "centre", "mask")
PLACEMENTS = ("lyricline", "align")
HEADLINE = ("k2_match", "k3_onset_f", "k4_syllable_share", "k4_line_share", "k6s_ratio")
INCOMPLETE = {"lyricline": "line_level_only", "align": "incomplete_placement"}
CONTRASTS = [(("mix", p), ("centre", p)) for p in PLACEMENTS]
CONTRASTS += [(("mix", p), ("mask", p)) for p in PLACEMENTS]
CONTRASTS += [(("centre", p), ("mask", p)) for p in PLACEMENTS]
CONTRASTS += [((i, "lyricline"), (i, "align")) for i in INPUTS]
SR = fixtures.SAMPLE_RATE
PLACERS = {"lyricline": pipeline.LyricLineStage, "align": alignprep.AlignStage}


def _name(combo: tuple[str, str]) -> str:
    return "+".join(combo)


def make_song(rng: random.Random, lines: int = 6) -> fixtures.Song:
    """Segmentable 120 BPM song (C-6): 2-4 notes per line of 4-7 beats, a one-beat gap and a
    non-zero pitch step between notes, a 6-beat pause between lines."""
    beat, pitch, out = rng.randrange(0, 8), rng.randrange(0, 8), []
    for _ in range(lines):
        line = []
        for _ in range(rng.randrange(2, 5)):
            pitch = min(14, max(-4, pitch + rng.choice((-3, -2, 2, 3))))
            dur = rng.randrange(4, 8)
            line.append(fixtures.Note(beat, dur, pitch, "normal", rng.choice(fixtures.SYLLABLES)))
            beat += dur + 1
        line[-1].text += " "
        out.append(line)
        beat += 6
    return fixtures.Song(120.0, rng.randrange(0, 2000, 10), [out])


def make_songs(seed: int, count: int) -> list[tuple[fixtures.Song, dict]]:
    """Seeded synthetic songs and their reference models (no corpus content)."""
    songs = [make_song(fixtures._rng(seed, f"combcmp-song-{i}")) for i in range(count)]
    return [(s, expected_model("scoring", fixtures.song_model(s))) for s in songs]


def write_mix(song: fixtures.Song, path: Path) -> None:
    """Stereo mix of C-2."""
    voice, _ = fixtures.render_tone(song, tail_s=0.5)
    period, first = 60 / song.bpm, song.gap_ms / 1000
    pulse = [0.0] * len(voice)
    for k in range(int((len(voice) / SR - first) / period)):
        s = round((first + k * period) * SR)
        for i in range(240):
            if s + i < len(pulse):
                pulse[s + i] = 0.9 * (1 - i / 240) * (1 if i % 8 < 4 else -1)
    audio.write_wav(path, [[v + p for v, p in zip(voice, pulse, strict=True)], voice], SR)


def _run(stage, wav: Path, upstream: dict, params: dict):
    """-> (result, None) or (None, (stage, reason)); a failed stage is data, not an exception."""
    try:
        inp = stages.Inputs(wav, upstream, params, 0, {}, stages.CancelToken())
        return stages.run(stage, inp), None
    except pipeline.PipelineError as e:
        return None, (e.stage, e.reason)
    except vocalcut.VocalCutError as e:
        return None, (stage.id, e.reason)
    except OSError:
        return None, (stage.id, "unreadable_input")


def _syllables(model: dict) -> list[list[str]]:
    return [[n["text"] for n in ln["notes"]] for ln in model["voices"][0]["lines"]]


def _load(result: stages.Result, name: str) -> dict:
    return json.loads(result.artefacts[name])


def _row(song_id: str, combo: tuple[str, str], model: dict, wav: Path, track: tuple, base: int,
         shared: dict) -> dict:  # fmt: skip
    """One song x combination: run the chain to the first failing stage, then measure."""
    source, placer = combo
    ref = [n for n in gt.derive(model)["notes"] if n["voice"] == 0]
    lines = _syllables(model)
    n_syl = sum(map(len, lines))
    failure, notes, aligned, ratio = None, [], [None] * n_syl, 0.0
    upstream = shared["vocalcut"][source]
    contour = None
    if upstream[1] is not None:
        failure = upstream[1]
    else:
        contour, failure = _run(pipeline.ContourStage(), wav, {"vocalcut": upstream[0]}, {})
    grid, grid_failure = shared["beatgrid"]
    if failure is None:
        notes = _load(contour, "contour.json")["notes"]
        if grid_failure is not None:
            failure = grid_failure
    if failure is None:
        up = {"contour": contour, "beatgrid": grid}
        placed, failure = _run(PLACERS[placer](), wav, up, {"lyrics": lines})
        if placed is not None:
            out = _load(placed, "lyricline.json")
            aligned = out["aligned"]
            complete = len(aligned) == len(notes) and all(
                a is not None and a["level"] == "syllable" for a in aligned
            )
            if not complete:
                failure = ("lyricline", INCOMPLETE[placer])
    if failure is None:
        up = {"contour": contour, "beatgrid": grid, "lyricline": placed}
        asm, failure = _run(
            pipeline.AssembleStage(), wav, up, {"title": wav.stem, "audio": wav.name}
        )
    if failure is None:
        gen_model = _load(asm, "song-model.json")
        try:
            ratio = scoring.score(gen_model, track)["total"] / base if base else 0.0
        except scoring.ScoreError:
            failure = ("score", "invalid_model")
    k3 = metrics.sp_k3_song(ref, notes)
    return {
        "song": song_id,
        "input": source,
        "placement": placer,
        "status": "ok" if failure is None else "failed",
        "stage": failure[0] if failure else None,
        "reason": failure[1] if failure else None,
        "n_notes_ref": len(ref),
        "n_notes_gen": len(notes),
        "k2_match": metrics.sp_k2_song(ref, notes)["match"],
        "k3_onset_f": k3["onset_f"],
        "k3_median_abs_onset_ms": k3["median_abs_onset_ms"],
        "k4_syllable_share": metrics.sp_k4_song(ref, aligned)["syllable_share"],
        "k4_line_share": metrics.sp_k4_song(ref, aligned)["line_share"],
        "k6s_ratio": ratio,
    }


def _interval(values: list[float], seed: int) -> dict:
    b = stats.bootstrap([[v] for v in values], stats.mean, seed)
    return {"n": len(values), "mean": stats.mean(values), "lower": b["lower"], "upper": b["upper"]}


def aggregate(rows: list[dict], seed: int) -> dict:
    """Per combination: failure counts, macro mean + bootstrap interval, SP-K6.S."""
    out = {}
    for src in INPUTS:
        for placer in PLACEMENTS:
            mine = [r for r in rows if (r["input"], r["placement"]) == (src, placer)]
            failed = [r for r in mine if r["status"] == "failed"]
            reasons: dict[str, int] = {}
            for r in failed:
                key = f"{r['stage']}: {r['reason']}"
                reasons[key] = reasons.get(key, 0) + 1
            out[_name((src, placer))] = {
                "songs": len(mine),
                "ok": len(mine) - len(failed),
                "failed": len(failed),
                "failures": dict(sorted(reasons.items())),
                "macro": {k: _interval([r[k] for r in mine], seed) for k in HEADLINE},
                "sp_k6_s": metrics.sp_k6_s([r["k6s_ratio"] for r in mine]),
            }
    return out


def contrasts(rows: list[dict], seed: int) -> list[dict]:
    """Paired per-song differences (second minus first); no pass/fail, no margin."""

    def col(combo, key):
        return {r["song"]: r[key] for r in rows if (r["input"], r["placement"]) == combo}

    table = []
    for first, second in CONTRASTS:
        diffs = {}
        for key in HEADLINE:
            a, b = col(first, key), col(second, key)
            diffs[key] = _interval([b[s] - a[s] for s in sorted(a)], seed)
        table.append({"first": _name(first), "second": _name(second), "difference": diffs})
    return table


def compare(seed: int = fixtures.DEFAULT_SEED, count: int = 3, work: Path | None = None) -> dict:
    """Run all combinations over `count` seeded synthetic songs; deterministic for a seed."""
    if count < 1:
        raise ValueError("need at least one song")
    work = work or resolve("USN_WORK_DIR") / "combcmp" / f"seed-{seed}"
    work.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, (song, model) in enumerate(make_songs(seed, count)):
        song_id = f"synth-{i}"
        wav = work / f"{song_id}.wav"
        write_mix(song, wav)
        mix = stages.Result({"vocals.wav": wav.read_bytes()}, [], {}, {}, cache_key="mix-input")
        shared = {
            "vocalcut": {"mix": (mix, None)},
            "beatgrid": _run(pipeline.BeatGridStage(), wav, {}, {}),
        }
        for variant in ("centre", "mask"):
            cut = _run(pipeline.VocalCutStage(), wav, {}, {"variant": variant})
            shared["vocalcut"][variant] = cut
        track = scoring.load_track(scoring_suite.render_track(fixtures.synth(model, "perfect")[1]))
        base = scoring.score(model, track)["total"]
        for src in INPUTS:
            for placer in PLACEMENTS:
                rows.append(_row(song_id, (src, placer), model, wav, track, base, shared))
    return {
        "schema": SCHEMA,
        "synthetic": True,
        "diagnostic_only": True,
        "winner": None,
        "margin_verdict": None,
        "usable_for_dr_ad08": False,
        "seed": seed,
        "songs": count,
        "bootstrap": {"resamples": stats.RESAMPLES, "seed": seed, "confidence": 0.95},
        "metrics_md_version": metrics.METRICS_MD_VERSION,
        "scoring_rules": scoring.RULES_ID,
        "rows": rows,
        "aggregate": aggregate(rows, seed),
        "contrasts": contrasts(rows, seed),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.combcmp", description=__doc__.split("\n")[0])
    ap.add_argument("--seed", type=int, default=fixtures.DEFAULT_SEED)
    ap.add_argument("--songs", type=int, default=3)
    ap.add_argument("--out", type=Path, help="write the report here (under $USN_WORK_DIR)")
    a = ap.parse_args(argv)
    try:
        work = resolve("USN_WORK_DIR")
        if a.out is not None and not a.out.resolve().is_relative_to(work):
            print(json.dumps({"schema": SCHEMA, "error": "output_outside_work"}))
            return 1
        text = json.dumps(compare(a.seed, a.songs), indent=2) + "\n"
    except PathError as e:
        return fail_json(e)
    except ValueError as e:
        print(json.dumps({"schema": SCHEMA, "error": str(e)}))
        return 1
    if a.out is not None:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
