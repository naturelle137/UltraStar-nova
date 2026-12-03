# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-corpus: lyric-free corpus manifest and frozen gate-list / split selection (WP-M1-12).

manifest  Walk USN_CORPUS_DIR (read-only), parse every .txt with the reference codec and write
          one JSON line per song to USN_WORK_DIR. A record holds only hashes, relative paths,
          durations, stratum metadata and reason codes (code, severity, line); never titles,
          lyrics or codec messages (those can quote song text; M1-R1, SR-LA1). Paths carry
          artist and title, so the committed copy (--commit-copy) drops them.
gate-c    DS-GATE-C: 30 songs stratified by duration, decade, tempo class (metrics.md).
screen    DS-CUR: structural screening (SP-C3) with frozen parameters; see usn.screen.
split     DS-DEV / DS-HO: n_HO = max(100, round(0.3 n)), capped at round(0.5 n); the class shares
          of every KPI-G16 stratum are balanced between both (procedure split/2).

Selection is a pure function of (manifest, seed, procedure version). The ID lists are written to
docs/evidence/splits/ with exclusive creation, so a frozen version is never overwritten.
"""

import argparse
import hashlib
import json
import math
import random
import statistics
import subprocess
import sys
import wave
from collections import Counter
from pathlib import Path

from usn import codec
from usn.paths import REPO_ROOT, PathError, fail_json, resolve

MANIFEST_SCHEMA = "usn.corpus-manifest/0"
PATH_KEYS = ("audio", "txt")  # folder and file names carry artist and title
GATE_PROCEDURE = "gate-c/1"
SPLIT_PROCEDURE = "split/2"
MIN_STRATUM = 10  # KPI-G16: smaller classes of a dimension count as "other"
GATE_SIZE = 30
MANIFEST_DIR = REPO_ROOT / "docs" / "evidence" / "manifests"
SPLIT_DIR = REPO_ROOT / "docs" / "evidence" / "splits"
DURATION_EDGES = (150.0, 240.0, 330.0)  # s [PROPOSAL]; classes d0..d3
TEMPO_EDGES = (90.0, 120.0, 150.0)  # KPI-G16 classes after folding #BPM into 70-180
RAP_SHARE = 0.1  # KPI-G16: share of rap/freestyle notes from which a song counts as rap
REGISTER_EDGE = 67  # KPI-G16 [PROPOSAL]: median MIDI pitch as notated below it = low register
# KPI-G16 genre classes (8 plus "unknown"): the first keyword found in the first #GENRE entry wins.
GENRE_CLASSES = (
    ("hip-hop", ("hip hop", "hip-hop", "rap", "urban")),
    ("schlager", ("schlager", "ballermann")),
    ("rock", ("rock", "metal", "punk", "grunge", "new wave", "britpop")),
    ("soul", ("soul", "r&b", "gospel", "funk")),
    ("folk-country", ("folk", "country", "liedermacher")),
    ("electronic", ("electr", "dance", "disco", "techno", "house", "trance", "synth")),
    ("pop", ("pop",)),
)

# Manifest-level reason codes (codec reasons keep their RC-TXT-* codes).
SEVERITY = {
    "RC-MAN-TXT-UNREADABLE": "fatal",
    "RC-MAN-AUDIO-MISSING": "warning",
    "RC-MAN-AUDIO-UNREADABLE": "warning",
    "RC-MAN-AUDIO-OUTSIDE-CORPUS": "warning",
    "RC-MAN-DURATION-UNKNOWN": "warning",
    "RC-MAN-DUPLICATE-ID": "warning",
}


class CorpusError(Exception):
    pass


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def _wav_duration(path: Path) -> float | None:
    try:
        with wave.open(str(path), "rb") as w:
            return round(w.getnframes() / w.getframerate(), 3)
    except (wave.Error, EOFError, ZeroDivisionError, OSError):
        return None


PROBE_TIMEOUT_S = 30


def _probe_duration(path: Path) -> float | None:
    """Container duration via host ffprobe; None if missing, failing or nonsensical."""
    try:
        p = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=PROBE_TIMEOUT_S,
            check=True,
        )
        d = float(json.loads(p.stdout)["format"]["duration"])
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None
    return round(d, 3) if math.isfinite(d) and d > 0 else None


def _audio_duration(path: Path) -> float | None:
    d = _wav_duration(path)
    return d if d is not None else _probe_duration(path)


def _reason(code: str, line: int | None = None) -> dict:
    return {"code": code, "severity": SEVERITY.get(code) or codec.SEVERITY[code], "line": line}


def _notes_end(model: dict) -> float | None:
    ends = [
        n["start_s"] + n["duration_s"]
        for v in model["voices"]
        for ln in v["lines"]
        for n in ln["notes"]
    ]
    return round(max(ends), 3) if ends else None


def song_record(root: Path, txt: Path) -> dict:
    """Manifest record of one .txt below `root`; unreadable inputs become reason entries."""
    rel = txt.relative_to(root).as_posix()
    rec: dict = {"id": None, "txt": rel, "audio": None, "txt_sha256": None, "audio_sha256": None}
    rec |= {"audio_duration_s": None, "notes_end_s": None, "status": "fatal", "reasons": []}
    rec |= {"bpm": None, "language": None, "year": None, "genre": None, "voices": None}
    rec |= {"encoding": None, "rap_share": None, "median_pitch": None}
    try:
        data = txt.read_bytes()
    except OSError:
        rec["reasons"].append(_reason("RC-MAN-TXT-UNREADABLE"))
        return rec
    rec["txt_sha256"] = hashlib.sha256(data).hexdigest()
    res = codec.parse(data)
    rec["status"] = res.status
    rec["reasons"] = [_reason(r.code, r.line) for r in res.reasons]
    m = res.model
    if m is not None:
        meta, src = m["metadata"], m["provenance"]["source"]
        rec |= {"bpm": m["timing"]["bpm"], "language": meta["language"], "year": meta["year"]}
        rec |= {"genre": meta["genre"], "voices": len(m["voices"]), "encoding": src["encoding"]}
        rec |= note_stats(m) | {"notes_end_s": _notes_end(m)}
        _audio(root, txt.parent, m["media"]["audio"], rec)
    rec["id"] = hashlib.sha256(
        f"{rec['txt_sha256']}\n{rec['audio_sha256'] or ''}".encode()
    ).hexdigest()
    return rec


def note_stats(model: dict) -> dict:
    """Lyric-free note statistics behind the vocal-style and register strata (KPI-G16)."""
    notes = [n for v in model["voices"] for ln in v["lines"] for n in ln["notes"]]
    pitched = [n["pitch"] for n in notes if n["kind"] in ("normal", "golden")]
    return {
        "rap_share": round(1 - len(pitched) / len(notes), 4) if notes else None,
        "median_pitch": statistics.median(pitched) if pitched else None,
    }


def _audio(root: Path, folder: Path, name: str, rec: dict) -> None:
    path = (folder / name).resolve()
    if not path.is_relative_to(root.resolve()):
        rec["reasons"].append(_reason("RC-MAN-AUDIO-OUTSIDE-CORPUS"))
        return
    if not path.is_file():
        rec["reasons"].append(_reason("RC-MAN-AUDIO-MISSING"))
        return
    try:
        rec["audio_sha256"] = _sha256(path)
    except OSError:
        rec["reasons"].append(_reason("RC-MAN-AUDIO-UNREADABLE"))
        return
    rec["audio"] = path.relative_to(root.resolve()).as_posix()
    rec["audio_duration_s"] = _audio_duration(path)
    if rec["audio_duration_s"] is None:
        rec["reasons"].append(_reason("RC-MAN-DURATION-UNKNOWN"))


def build_manifest(root: Path) -> list[dict]:
    """Records sorted by relative path; later duplicates of an id get RC-MAN-DUPLICATE-ID."""
    recs = [song_record(root, p) for p in sorted(root.rglob("*.txt"), key=lambda p: p.as_posix())]
    recs.sort(key=lambda r: r["txt"])
    seen: set[str] = set()
    for r in recs:
        if r["id"] is not None and r["id"] in seen:
            r["reasons"].append(_reason("RC-MAN-DUPLICATE-ID"))
        seen.add(r["id"])
    return recs


def manifest_lines(recs: list[dict], **extra) -> str:
    head = {"kind": "header", "schema": MANIFEST_SCHEMA, "songs": len(recs), **extra}
    lines = [head, *recs]
    return "".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in lines)


def redacted_lines(recs: list[dict]) -> str:
    """The committable form: no paths; the header pins the full manifest it was cut from."""
    full = hashlib.sha256(manifest_lines(recs).encode()).hexdigest()
    bare = [{k: v for k, v in r.items() if k not in PATH_KEYS} for r in recs]
    return manifest_lines(bare, redacted=list(PATH_KEYS), full_manifest_sha256=full)


def load_manifest(path: Path) -> tuple[list[dict], str]:
    """-> (records, sha256 of the file)."""
    text = path.read_text(encoding="utf-8")
    rows = [json.loads(ln) for ln in text.splitlines() if ln]
    if not rows or rows[0].get("schema") != MANIFEST_SCHEMA:
        raise CorpusError(f"{path}: not a {MANIFEST_SCHEMA} file")
    if "redacted" in rows[0]:
        raise CorpusError(f"{path}: redacted copy; use the full manifest in USN_WORK_DIR")
    return rows[1:], hashlib.sha256(text.encode()).hexdigest()


# --- selection ------------------------------------------------------------------------------


def eligible(recs: list[dict]) -> list[dict]:
    """Classic .txt parses (not fatal) with audio present; first record per id."""
    out, seen = [], set()
    for r in recs:
        if r["status"] == "fatal" or r["audio"] is None or r["id"] in seen:
            continue
        seen.add(r["id"])
        out.append(r)
    return sorted(out, key=lambda r: r["id"])


def _bucket(x: float, edges: tuple[float, ...]) -> int:
    return sum(x >= e for e in edges)


def duration_class(r: dict) -> str:
    d = r["audio_duration_s"] if r["audio_duration_s"] is not None else r["notes_end_s"]
    return "unknown" if d is None else f"d{_bucket(d, DURATION_EDGES)}"


def decade(r: dict) -> str:
    return "unknown" if r["year"] is None else str(r["year"] // 10 * 10)


def tempo_class(r: dict) -> str:
    bpm = r["bpm"]
    if not bpm or bpm <= 0:
        return "unknown"
    while bpm < 70:
        bpm *= 2
    while bpm > 180:
        bpm /= 2
    return f"t{_bucket(bpm, TEMPO_EDGES)}"


def language(r: dict) -> str:
    return (r["language"] or "").strip().lower() or "unknown"


def vocal(r: dict) -> str:
    return "duet" if (r["voices"] or 1) > 1 else "solo"


def genre_class(r: dict) -> str:
    first = (r.get("genre") or "").split(",")[0].strip().lower()
    if not first:
        return "unknown"
    return next((c for c, keys in GENRE_CLASSES if any(k in first for k in keys)), "other")


def rap_class(r: dict) -> str:
    share = r.get("rap_share")  # absent in manifests older than these strata
    return "unknown" if share is None else ("rap" if share >= RAP_SHARE else "sung")


def register_class(r: dict) -> str:
    pitch = r.get("median_pitch")
    return "unknown" if pitch is None else ("low" if pitch < REGISTER_EDGE else "high")


SPLIT_DIMS = {
    "language": language,
    "decade": decade,
    "genre": genre_class,
    "tempo": tempo_class,
    "vocal": vocal,
    "rap": rap_class,
    "register": register_class,
}


def _half_up(x: float) -> int:
    return math.floor(x + 0.5)


def allocate(sizes: dict[str, int], n: int) -> dict[str, int]:
    """Proportional allocation of n over cells, largest remainder (ties by key), cap = size."""
    total = sum(sizes.values())
    if n >= total:
        return dict(sizes)
    quota = {k: n * s / total for k, s in sizes.items()}
    out = {k: math.floor(q) for k, q in quota.items()}
    for k in sorted(sizes, key=lambda k: (-(quota[k] - out[k]), k)):
        if sum(out.values()) == n:
            break
        out[k] += 1
    return out


def _cells(recs: list[dict], dims) -> dict[str, list[dict]]:
    cells: dict[str, list[dict]] = {}
    for r in recs:
        cells.setdefault("|".join(f(r) for f in dims), []).append(r)
    return cells


def _draw(cells: dict[str, list[dict]], k: dict[str, int], seed: int, proc: str) -> list[dict]:
    chosen = []
    for key in sorted(cells):
        rng = random.Random(f"{proc}:{seed}:{key}")
        chosen += rng.sample(cells[key], k[key])  # cells are id-sorted: reproducible
    return chosen


def select_gate(
    recs: list[dict], seed: int, size: int = GATE_SIZE, exclude: frozenset[str] = frozenset()
) -> dict:
    """`exclude`: ids with a flagged/unknown GAP/BPM reference (usn.refscreen), never selected."""
    pool = [r for r in eligible(recs) if r["id"] not in exclude]
    cells = _cells(pool, (duration_class, decade, tempo_class))
    k = allocate({c: len(v) for c, v in cells.items()}, size)
    ids = sorted(r["id"] for r in _draw(cells, k, seed, GATE_PROCEDURE))
    return {
        "strata": ["duration", "decade", "tempo"],
        "eligible": len(pool),
        "cells": {c: {"available": len(cells[c]), "selected": k[c]} for c in sorted(cells)},
        "ids": ids,
    }


def ho_size(n: int) -> int:
    return min(max(100, _half_up(0.3 * n)), _half_up(0.5 * n))


def stratum_labels(pool: list[dict]) -> dict[str, list[str]]:
    """Per dimension of SPLIT_DIMS the class of every record, small classes merged."""
    out = {}
    for name, f in SPLIT_DIMS.items():
        labels = [f(r) for r in pool]
        n = Counter(labels)
        out[name] = [x if n[x] >= MIN_STRATUM else "other" for x in labels]
    return out


def balanced_draw(labels: dict[str, list[str]], k: int, rng: random.Random) -> set[int]:
    """k indices whose class counts approach k/n of every class in every dimension at once.

    Joint cells over seven dimensions are mostly single songs, so cell-wise proportional
    allocation cannot work. Start from a random draw and swap pairs while the summed squared
    deviation from the proportional marginal counts falls."""
    n = len(next(iter(labels.values())))
    keys = [tuple((d, v[i]) for d, v in labels.items()) for i in range(n)]
    order = rng.sample(range(n), n)
    inside, outside = order[:k], order[k:]
    diff = {key: -k / n * c for key, c in Counter(x for ks in keys for x in ks).items()}
    for i in inside:
        for key in keys[i]:
            diff[key] += 1
    swapped = True
    while swapped:
        swapped = False
        for a in range(len(inside)):
            for b in range(len(outside)):
                old, new = keys[inside[a]], keys[outside[b]]
                # change of sum(diff^2) when old leaves and new enters
                delta = sum(
                    2 * (diff[y] - diff[x] + 1) for x, y in zip(old, new, strict=True) if x != y
                )
                if delta < -1e-9:
                    for x, y in zip(old, new, strict=True):
                        diff[x] -= 1
                        diff[y] += 1
                    inside[a], outside[b] = outside[b], inside[a]
                    swapped = True
    return set(inside)


def select_balanced_split(recs: list[dict], seed: int, only: set[str] | None = None) -> dict:
    """split/2: DS-DEV / DS-HO balanced over all KPI-G16 strata."""
    pool = [r for r in eligible(recs) if only is None or r["id"] in only]
    if any("rap_share" not in r for r in pool):
        raise CorpusError("manifest lacks the note statistics; rebuild it")
    labels = stratum_labels(pool)
    rng = random.Random(f"{SPLIT_PROCEDURE}:{seed}")
    ho = balanced_draw(labels, ho_size(len(pool)), rng) if pool else set()
    marginals = {}
    for name, values in labels.items():
        total, held = Counter(values), Counter(values[i] for i in ho)
        marginals[name] = {c: {"available": total[c], "ho": held[c]} for c in sorted(total)}
    return {
        "strata": list(SPLIT_DIMS),
        "eligible": len(pool),
        "marginals": marginals,
        "ho_ids": sorted(pool[i]["id"] for i in ho),
        "dev_ids": sorted(r["id"] for i, r in enumerate(pool) if i not in ho),
    }


def select_split(recs: list[dict], seed: int, only: set[str] | None = None) -> dict:
    """split/1, kept only so that the frozen split-v1 stays reproducible."""
    pool = [r for r in eligible(recs) if only is None or r["id"] in only]
    cells = _cells(pool, (language, decade, tempo_class, vocal))
    k = allocate({c: len(v) for c, v in cells.items()}, ho_size(len(pool)))
    ho = {r["id"] for r in _draw(cells, k, seed, "split/1")}
    return {
        "strata": ["language", "decade", "tempo", "vocal"],
        "eligible": len(pool),
        "cells": {c: {"available": len(cells[c]), "ho": k[c]} for c in sorted(cells)},
        "ho_ids": sorted(ho),
        "dev_ids": sorted(r["id"] for r in pool if r["id"] not in ho),
    }


def write_frozen(path: Path, doc: dict) -> None:
    """Exclusive creation: an existing version is immutable."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as f:
            f.write(json.dumps(doc, indent=2, sort_keys=True) + "\n")
    except FileExistsError:
        raise CorpusError(f"{path.name} exists and is frozen; choose a new version") from None


def _version(s: str) -> str:
    if not (s.startswith("v") and s[1:].isdigit()):
        raise argparse.ArgumentTypeError("version must look like v1")
    return s


# --- CLI ------------------------------------------------------------------------------------


def _manifest_path(a) -> Path:
    return a.manifest or resolve("USN_WORK_DIR") / "manifests" / "corpus.jsonl"


def _cmd_manifest(a) -> dict:
    root = resolve("USN_CORPUS_DIR")
    if not root.is_dir():
        raise CorpusError("USN_CORPUS_DIR is not a directory")
    out = a.out or resolve("USN_WORK_DIR") / "manifests" / "corpus.jsonl"
    recs = build_manifest(root)
    if a.commit_copy:
        dest = MANIFEST_DIR / f"{a.commit_copy}.jsonl"
        if dest.exists():
            raise CorpusError(f"{dest.name} exists and is frozen")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(manifest_lines(recs), encoding="utf-8")
    if a.commit_copy:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(redacted_lines(recs), encoding="utf-8")
    by_status = {s: sum(r["status"] == s for r in recs) for s in ("ok", "warning", "fatal")}
    return {"songs": len(recs), "by_status": by_status, "out": str(out)}


def _cmd_select(a) -> dict:
    recs, sha = load_manifest(_manifest_path(a))
    if a.cmd == "gate-c":
        bad = frozenset()
        if a.refscreen:
            from usn import refscreen  # noqa: PLC0415  (refscreen imports this module)

            bad = frozenset(refscreen.not_ok_ids(a.refscreen))
        sel, proc, name = (
            select_gate(recs, a.seed, exclude=bad),
            GATE_PROCEDURE,
            f"gate-c-{a.version}",
        )
        if len(sel["ids"]) < GATE_SIZE:
            raise CorpusError(f"only {len(sel['ids'])} eligible songs, need {GATE_SIZE}")
    else:
        only = None
        if a.ids:
            only = set(a.ids.read_text(encoding="utf-8").split())
        sel = select_balanced_split(recs, a.seed, only)
        proc, name = SPLIT_PROCEDURE, f"split-{a.version}"
        if not sel["ho_ids"]:
            raise CorpusError("no eligible songs")
    doc = {"version": a.version, "procedure": proc, "seed": a.seed, "manifest_sha256": sha} | sel
    write_frozen(SPLIT_DIR / f"{name}.json", doc)
    return {"written": f"docs/evidence/splits/{name}.json", "eligible": sel["eligible"]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-corpus", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("manifest", help="write the lyric-free manifest (JSON lines)")
    m.add_argument("--out", type=Path, help="default $USN_WORK_DIR/manifests/corpus.jsonl")
    m.add_argument(
        "--commit-copy",
        metavar="NAME",
        help="also write a path-free copy to docs/evidence/manifests/",
    )
    for name in ("gate-c", "split"):
        s = sub.add_parser(name, help=f"freeze a {name} list")
        s.add_argument("--version", type=_version, required=True)
        s.add_argument("--seed", type=int, required=True)
        s.add_argument("--manifest", type=Path, help="default $USN_WORK_DIR/manifests/corpus.jsonl")
        if name == "gate-c":
            s.add_argument("--refscreen", type=Path, help="refscreen-vN.json; flagged/unknown out")
        if name == "split":
            s.add_argument("--ids", type=Path, help="DS-CUR id list (whitespace separated)")
    sc = sub.add_parser("screen", help="DS-CUR structural screening (SP-C3); freezes cur-vN.json")
    sc.add_argument("--version", type=_version, required=True, help="frozen screen-vN.toml")
    sc.add_argument("--manifest", type=Path, help="default $USN_WORK_DIR/manifests/corpus.jsonl")
    sc.add_argument("--refscreen", type=Path, help="refscreen-vN.json; flagged/unknown excluded")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "screen":
            from usn import screen  # noqa: PLC0415  (screen imports this module)

            out = screen.run(a.version, _manifest_path(a), a.refscreen)
        else:
            out = _cmd_manifest(a) if a.cmd == "manifest" else _cmd_select(a)
    except PathError as e:
        return fail_json(e)
    except (CorpusError, OSError, ValueError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps({"ok": True, **out}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
