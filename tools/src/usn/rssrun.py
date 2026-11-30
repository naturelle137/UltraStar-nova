# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Run synthetic RSS tooling: python -m usn.rssrun RSS CORPUS_MANIFEST OUTPUT
--variant centre|mask --theta X --theta-a X --theta-b X.

RSS is an existing usn.rss output; CORPUS_MANIFEST maps its IDs to reference files in
USN_CORPUS_DIR. OUTPUT must be a new directory under USN_WORK_DIR, separate from RSS.
Reports per stratum dimension use the RSS expected files and retain missing/failed songs.
Generated files stay under USN_WORK_DIR. No corpus run, maturity credit or stack choice.

Prototype assumptions: V0 has no recognizer and therefore fails with missing lyrics; V1
uses the existing lyrics tag, V2 the plain lyrics file. ffmpeg decodes audio to stereo PCM.
Readiness uses generated note confidences (missing confidence is zero), and a successful
pipeline output as a provisional completeness proxy, not proof of whole-song coverage.
The oracle uses first-voice synthetic perfect performance and positional line alignment;
unequal note counts or texts make alignment unevaluable. Completeness requires all reference
notes to overlap distinct generated notes; this is a proxy, not proof of whole-song coverage. References are read only after preparation,
for metrics. No reduced modes are presumed validated. No variant is preferred.
"""

import argparse
import contextlib
import json
import math
import subprocess
import sys
from pathlib import Path

from usn import (
    autoplay,
    codec,
    corpus,
    fixtures,
    gt,
    metrics,
    pipeline,
    rss,
    scoring,
    scoring_suite,
    verdict,
)
from usn.paths import PathError, resolve


def metric_values(reference, generated):
    track = scoring.load_track(scoring_suite.render_track(fixtures.synth(reference, "perfect")[1]))
    base = scoring.score(reference, track)["total"]
    ratio = scoring.score(generated, track)["total"] / base if base else None
    ref = [n for n in gt.derive(reference)["notes"] if n["voice"] == 0]
    gen = [n for n in gt.derive(generated)["notes"] if n["voice"] == 0]
    aligned = len(ref) == len(gen) and all(
        a["syllable"].strip() == b["syllable"].strip() for a, b in zip(ref, gen, strict=True)
    )
    line = metrics.sp_k4_song(ref, gen)["line_share"] if aligned else None
    complete = bool(ref) and len(reference["voices"]) == len(generated["voices"]) == 1
    complete = complete and len(metrics.match_notes(ref, gen)) == len(ref)
    return ratio, line, complete


def run(rss_dir, manifest, output, root, work, variant, theta, theta_a, theta_b):
    rss_dir, output, root, work = (p.resolve() for p in (rss_dir, output, root, work))
    if (
        not rss_dir.is_relative_to(work)
        or not output.is_relative_to(work)
        or output == work
        or output.is_relative_to(rss_dir)
        or rss_dir.is_relative_to(output)
        or output.is_relative_to(root)
        or root.is_relative_to(output)
    ):
        raise ValueError("RSS and output must be separate directories under USN_WORK_DIR")
    for value, name in ((theta, "theta"), (theta_a, "theta-a"), (theta_b, "theta-b")):
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError(f"{name} must be in [0, 1]")
    doc = json.loads((rss_dir / "manifest.json").read_text())
    if doc.get("schema") != "usn.rss/0":
        raise ValueError("invalid RSS manifest")
    records, digest = corpus.load_manifest(manifest)
    if digest != doc["manifest_sha256"]:
        raise ValueError("corpus manifest differs from RSS manifest")
    refs = {r["id"]: r for r in corpus.eligible(records)}
    expected = {d: json.loads((rss_dir / f"expected-{d}.json").read_text()) for d in rss.DIMS}
    output.mkdir(parents=True, exist_ok=False)
    rows = {d: [] for d in rss.DIMS}
    for entry in doc["songs"]:
        song = entry["song"]
        if song not in refs or len(song) != 64 or any(c not in "0123456789abcdef" for c in song):
            raise ValueError("invalid song ID")
        for v in autoplay.VARIANTS:
            if song not in expected[rss.DIMS[0]].get(v, {}):
                continue
            inp = rss_dir / "inputs" / v / song
            files = list(inp.glob("audio.*"))
            if (
                len(files) != 1
                or not files[0].is_file()
                or files[0].is_symlink()
                or files[0].suffix.lower() == ".txt"
                or not inp.resolve().is_relative_to(rss_dir / "inputs")
            ):
                continue
            audio = files[0]
            out = output / v / song
            out.mkdir(parents=True)
            try:
                lyrics = (
                    (inp / "lyrics.lyrics").read_text()
                    if v == "V2"
                    else next(
                        (
                            val
                            for key, val in rss.tags(audio).items()
                            if "lyric" in key and isinstance(val, str) and val.strip()
                        ),
                        "",
                    )
                    if v == "V1"
                    else ""
                )
                wav = out / "input.wav"
                subprocess.run(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-i",
                        str(audio),
                        "-ac",
                        "2",
                        "-c:a",
                        "pcm_s16le",
                        "-y",
                        str(wav),
                    ],
                    check=True,
                    capture_output=True,
                )
                rep = pipeline.run_pipeline(wav, lyrics, variant=variant, outdir=out / "prepared")
                model_path = out / "prepared" / "song-model.json"
                model = json.loads(model_path.read_text()) if rep.status == "ok" else None
                confidence = (
                    [
                        n["confidence"] or 0
                        for voice in model["voices"]
                        for line in voice["lines"]
                        for n in line["notes"]
                    ]
                    if model
                    else []
                )
                decision = verdict.decide(
                    confidence,
                    complete=bool(model),
                    decodable=True,
                    lyrics_present=bool(lyrics.strip()),
                    theta=theta,
                )
                k6 = k4 = None
                complete = False
                if model:
                    r = refs[song]
                    ref_path = rss.source(root, r["txt"], r["txt_sha256"])
                    reference = codec.parse(ref_path.read_bytes()).model
                    if reference is not None:
                        with contextlib.suppress(ValueError, KeyError, gt.GtError):
                            k6, k4, complete = metric_values(reference, model)
            except (OSError, ValueError, KeyError, subprocess.SubprocessError, gt.GtError):
                decision = verdict.decide([], complete=False, decodable=False, theta=theta)
                model, k6, k4, complete = None, None, None, False
            for d in rss.DIMS:
                if song in expected[d].get(v, {}):
                    rows[d].append(
                        verdict.autoplay_record(
                            decision,
                            song=song,
                            variant=v,
                            stratum=expected[d][v][song],
                            artefacts_complete=complete,
                            sp_k6s=k6,
                            sp_k4_line=k4,
                        )
                    )
    reports = {}
    for d in rss.DIMS:
        text = "".join(json.dumps(row) + "\n" for row in rows[d])
        if text:
            report = autoplay.compute(text, expected[d], theta_a, theta_b)
        else:
            # Use a record in another variant to let autoplay count all expected IDs as missing.
            report = None
            variants = {}
            for v in autoplay.VARIANTS:
                dummy = "V1" if v == "V0" else "V0"
                text = (
                    json.dumps(
                        verdict.autoplay_record(
                            {"verdict": "failed"},
                            song="sentinel",
                            variant=dummy,
                            stratum="other",
                            artefacts_complete=False,
                        )
                    )
                    + "\n"
                )
                report = autoplay.compute(text, {v: expected[d].get(v, {})}, theta_a, theta_b)
                variants[v] = report["variants"][v]
            report["variants"] = variants
        reports[d] = report
    result = {"bias": doc["bias"], "v1_n": doc["v1_n"], "theta": theta, "reports": reports}
    (output / "report.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("rss", type=Path)
    p.add_argument("manifest", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--variant", choices=("centre", "mask"), required=True)
    for name in ("theta", "theta-a", "theta-b"):
        p.add_argument("--" + name, type=float, required=True)
    a = p.parse_args(argv)
    try:
        result = run(
            a.rss,
            a.manifest,
            a.output,
            resolve("USN_CORPUS_DIR"),
            resolve("USN_WORK_DIR"),
            a.variant,
            a.theta,
            a.theta_a,
            a.theta_b,
        )
    except (OSError, ValueError, KeyError, TypeError, PathError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
