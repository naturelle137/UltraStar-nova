# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-corpus screen: DS-CUR structural screening procedure (SP-C3, ADR-0012, WP-M1-21).

A song is kept iff no check below fires. The structural checks read only the song's own .txt
(re-parsed with the reference codec; its hash must match the manifest) and the lyric-free manifest
record; `--refscreen` adds the verdicts of the audio-based reference screen (usn.refscreen). No
check looks at any candidate's output, so the selection is result-independent. Parameters live in
the frozen `screen-vN.toml`; the result `docs/evidence/splits/cur-vN.json` is created exclusively
and holds ids, reason codes and counts only (no titles, lyrics, paths).
"""

import hashlib
import tomllib
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from usn import codec, corpus
from usn.corpus import CorpusError, decade, language, tempo_class, vocal
from usn.paths import resolve

CONFIG_DIR = Path(__file__).parent
PITCHED = ("normal", "golden")

# Exclusion-reason catalogue (every code a song can be excluded with).
REASONS = {
    "RC-SCR-PARSE-FATAL": "the .txt does not parse (any fatal codec reason or unreadable file)",
    "RC-SCR-AUDIO-MISSING": "declared audio file missing, unreadable or outside the corpus",
    "RC-SCR-PARSE-WARNING": "a codec warning occurs more often than [warnings] allows",
    "RC-SCR-BPM-IMPLAUSIBLE": "#BPM outside [bpm] min..max",
    "RC-SCR-GAP-IMPLAUSIBLE": "#GAP outside [gap] range or not before the end of the audio",
    "RC-SCR-NOTES-FEW": "fewer usable notes than [notes] min_count",
    "RC-SCR-PITCH-RANGE": "normal/golden pitch outside [notes] range or span too wide",
    "RC-SCR-DURATION-LONGER": "last note ends later than the audio plus [duration] tolerance_s",
    "RC-SCR-DURATION-SHORT": "last note ends before [duration] min_coverage of the audio",
    "RC-SCR-REF-FLAGGED": "usn.refscreen flagged the reference GAP/BPM as wrong (unresolved)",
    "RC-SCR-REF-UNKNOWN": "usn.refscreen could not verify the reference GAP/BPM (unresolved)",
}


def load_config(version: str, directory: Path = CONFIG_DIR) -> tuple[dict, str]:
    """-> (parameters, sha256 of the config file)."""
    path = directory / f"screen-{version}.toml"
    try:
        raw = path.read_bytes()
    except OSError:
        raise CorpusError(f"no frozen screening config {path.name}") from None
    return tomllib.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


def screen_song(rec: dict, model: dict | None, reasons: list[codec.Reason], cfg: dict) -> list[str]:
    """Exclusion codes of one song (empty = keep). Pure function of its arguments."""
    codes = []
    if rec["status"] == "fatal" or model is None:
        return ["RC-SCR-PARSE-FATAL"]
    if rec["audio"] is None:
        codes.append("RC-SCR-AUDIO-MISSING")
    allowed = cfg["warnings"]
    counts = Counter(r.code for r in reasons if codec.SEVERITY[r.code] == "warning")
    if any(n > allowed.get(c, 0) >= 0 for c, n in counts.items()):
        codes.append("RC-SCR-PARSE-WARNING")
    t, audio = model["timing"], rec["audio_duration_s"]
    if not cfg["bpm"]["min"] <= t["bpm"] <= cfg["bpm"]["max"]:
        codes.append("RC-SCR-BPM-IMPLAUSIBLE")
    if not cfg["gap"]["min_s"] <= t["gap_s"] <= cfg["gap"]["max_s"] or (
        audio is not None and t["gap_s"] >= audio
    ):
        codes.append("RC-SCR-GAP-IMPLAUSIBLE")
    notes = [n for v in model["voices"] for ln in v["lines"] for n in ln["notes"]]
    if len(notes) < cfg["notes"]["min_count"]:
        codes.append("RC-SCR-NOTES-FEW")
    pitches = [n["pitch"] for n in notes if n["kind"] in PITCHED]
    if pitches and (
        min(pitches) < cfg["notes"]["pitch_min"]
        or max(pitches) > cfg["notes"]["pitch_max"]
        or max(pitches) - min(pitches) > cfg["notes"]["max_span"]
    ):
        codes.append("RC-SCR-PITCH-RANGE")
    end = rec["notes_end_s"]
    if audio and end is not None:
        if end > audio + cfg["duration"]["tolerance_s"]:
            codes.append("RC-SCR-DURATION-LONGER")
        elif end < audio * cfg["duration"]["min_coverage"]:
            codes.append("RC-SCR-DURATION-SHORT")
    return codes


def screen(
    recs: list[dict],
    parse: Callable[[dict], codec.Result | None],
    cfg: dict,
    refs: dict[str, dict] | None = None,
) -> dict:
    """Screen manifest records; `parse(rec)` re-parses the song's .txt (None = unreadable).

    `refs` (usn.refscreen verdicts by id): flagged/unknown/missing references are excluded."""
    kept, excluded, dups = [], {}, 0
    for rec in sorted(recs, key=lambda r: (r["id"] or "", r["txt"])):
        if rec["id"] is None:  # unreadable .txt: no id, cannot be listed; counted below
            continue
        if any(r["code"] == "RC-MAN-DUPLICATE-ID" for r in rec["reasons"]):
            dups += 1  # byte-identical to an earlier record: that record decides
            continue
        res = parse(rec)
        codes = screen_song(rec, res and res.model, res.reasons if res else [], cfg)
        if refs is not None and "RC-SCR-PARSE-FATAL" not in codes:
            v = refs.get(rec["id"], {}).get("verdict")
            if v != "ok":
                codes.append("RC-SCR-REF-FLAGGED" if v == "flagged" else "RC-SCR-REF-UNKNOWN")
        if codes:
            excluded[rec["id"]] = codes
        else:
            kept.append(rec)
    unreadable = sum(r["id"] is None for r in recs)
    by_reason = Counter(c for codes in excluded.values() for c in codes)
    strata = {
        name: dict(sorted(Counter(f(r) for r in kept).items()))
        for name, f in (
            ("language", language),
            ("decade", decade),
            ("tempo", tempo_class),
            ("vocal", vocal),
        )
    }
    return {
        "refscreen_applied": refs is not None,
        "kept_duration_unknown": sum(r["audio_duration_s"] is None for r in kept),
        "songs": len(recs),
        "unreadable": unreadable,
        "duplicates": dups,
        "kept": len(kept),
        "excluded_count": len(excluded),
        "by_reason": dict(sorted(by_reason.items())),
        "strata": strata,
        "ids": sorted({r["id"] for r in kept}),
        "excluded": dict(sorted(excluded.items())),
    }


def bias_note(result: dict, version: str) -> str:
    """Residual-bias note template for R-07; the analyst completes the bracketed parts."""
    reasons = result["by_reason"]
    if result["refscreen_applied"]:
        checks = (
            "Checks: structural (.txt and manifest record) and the audio-based reference screen "
            "(usn.refscreen, GAP/BPM against the song's own audio): songs whose .txt is malformed, "
            "implausibly timed or pitched, or does not fit its audio length, or whose reference "
            "that screen flagged or could not verify, are absent from DS-CUR."
        )
    else:
        checks = (
            "Checks are structural only (no audio-based reference screen applied): songs whose "
            ".txt is malformed, implausibly timed or pitched, or does not fit its audio length "
            "are absent from DS-CUR."
        )
    lines = [
        f"DS-CUR screen/{version}: {result['kept']} of {result['songs']} songs kept; "
        f"{result['excluded_count']} excluded, {result['unreadable']} unreadable, "
        f"{result['duplicates']} duplicate records skipped.",
        "Exclusions by reason: "
        + (", ".join(f"{c} {n}" for c, n in reasons.items()) or "none")
        + ".",
        checks,
        f"Kept songs without a measurable audio duration (duration checks skipped): "
        f"{result['kept_duration_unknown']}.",
        "Residual bias to assess: [compare strata of kept vs all songs in the manifest; name "
        "strata losing > 20 % of their songs]; "
        "[community timing errors passing all applied checks remain].",
    ]
    return "\n".join(lines)


def corpus_parser(root: Path) -> Callable[[dict], codec.Result | None]:
    """Re-parse a manifest record's .txt below `root`; a changed file means a stale manifest."""

    def parse(rec: dict) -> codec.Result | None:
        data = (root / rec["txt"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != rec["txt_sha256"]:
            raise CorpusError("corpus changed since the manifest was written; rebuild the manifest")
        return codec.parse(data)

    return parse


def run(version: str, manifest: Path, refscreen_file: Path | None = None) -> dict:
    """Screen the corpus and freeze docs/evidence/splits/cur-<version>.json."""
    cfg, cfg_sha = load_config(version)
    recs, man_sha = corpus.load_manifest(manifest)
    root = resolve("USN_CORPUS_DIR")
    if not root.is_dir():
        raise CorpusError("USN_CORPUS_DIR is not a directory")
    refs = None
    if refscreen_file:
        from usn import refscreen  # noqa: PLC0415  (refscreen imports corpus)

        refs = refscreen.load_verdicts(refscreen_file)
    result = screen(recs, corpus_parser(root), cfg, refs)
    if not result["ids"]:
        raise CorpusError("no song passes the screening")
    doc = {"version": version, "procedure": cfg["procedure"], "config_sha256": cfg_sha}
    doc |= {"manifest_sha256": man_sha, "reasons": REASONS} | result
    doc["residual_bias_note_template"] = bias_note(result, version)
    name = f"cur-{version}.json"
    corpus.write_frozen(corpus.SPLIT_DIR / name, doc)
    return {"written": f"docs/evidence/splits/{name}", "kept": result["kept"]}
