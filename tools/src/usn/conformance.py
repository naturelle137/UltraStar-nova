# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-conformance: classic-codec conformance runner and case seeder (WP-M1-09, ADR-0022).

  usn-conformance codec --impl "<command>"   run every case against any implementation of the
                                             CLI contract (tests/conformance/codec/README.md)
  usn-conformance roundtrip --impl "<command>"  KPI-16: parse -> write -> parse on all variants
  usn-conformance seed [--seed N]            (re)write cases/ from the DS-FIX generator
  usn-conformance scoring [--rules N] [--mode contour] --impl "<command>"  scoring golden vectors
  usn-conformance kpi10 [--rules N] [--mode contour]  KPI-10 graded-error monotonicity on DS-SYN
  usn-conformance seed-scoring [--rules N] [--mode contour]  (re)write the scoring golden vectors

Cases: cases/<id>/input.txt plus expected.json (a song model v0; variants) or
expected-reasons.json ({status, reasons[]}; defects). Standard library only.
"""

import argparse
import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from usn import fixtures
from usn.paths import REPO_ROOT
from usn.songmodel import TOLERANCE_S, verify_model

CODEC_DIR = REPO_ROOT / "tests" / "conformance" / "codec"
CASES_DIR = CODEC_DIR / "cases"
TIMEOUT_S = 30


def load_yaml_list(path: Path) -> list[dict]:
    """Loader for the YAML subset used by the catalogues: a list of flat mappings whose values
    are plain scalars, "double-quoted" strings or [flow, lists]; full-line # comments."""
    items: list[dict] = []
    for no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if raw.startswith("- "):
            items.append({})
            raw = "  " + raw[2:]
        if not raw.startswith("  ") or not items:
            raise ValueError(f"{path}:{no}: unsupported YAML")
        key, sep, val = raw.strip().partition(":")
        if not sep:
            raise ValueError(f"{path}:{no}: expected 'key: value'")
        val = val.strip()
        if val.startswith("["):
            inner = val.removeprefix("[").removesuffix("]").strip()
            items[-1][key] = [v.strip() for v in inner.split(",")] if inner else []
        elif len(val) > 1 and val.startswith('"') and val.endswith('"'):
            items[-1][key] = val[1:-1]
        else:
            items[-1][key] = int(val) if val.lstrip("-").isdigit() else val
    return items


def approx_equal(a, b) -> bool:
    """Deep equality; numbers within TOLERANCE_S, everything else exact."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, int | float) and isinstance(b, int | float):
        return abs(a - b) <= TOLERANCE_S
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(approx_equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(approx_equal, a, b))
    return a == b


def _check_case(impl: list[str], case: Path) -> list[str]:
    """Problems found for one case (empty = pass)."""
    exp_model, exp_reasons = case / "expected.json", case / "expected-reasons.json"
    if exp_model.exists() == exp_reasons.exists():
        return ["case needs exactly one of expected.json / expected-reasons.json"]
    try:
        p = subprocess.run(
            [*impl, "parse", str(case / "input.txt")],
            capture_output=True,
            text=True,
            timeout=TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return [f"implementation did not run: {e}"]
    if p.returncode not in (0, 1):
        return [f"exit code {p.returncode} (contract: 0 ok/warning, 1 fatal)"]
    try:
        out = json.loads(p.stdout)
        status = out["status"]
        codes = {r["code"] for r in out["reasons"]}
        model = out["model"]
    except (ValueError, KeyError, TypeError) as e:
        return [f"stdout is not a contract verdict: {e!r}"]
    if (p.returncode == 1) != (status == "fatal"):
        return [f"exit code {p.returncode} contradicts status {status!r}"]
    problems = []
    if exp_reasons.exists():
        want = json.loads(exp_reasons.read_text(encoding="utf-8"))
        if status != want["status"]:
            problems.append(f"status {status!r}, expected {want['status']!r}")
        if codes != set(want["reasons"]):
            problems.append(f"reasons {sorted(codes)}, expected {sorted(want['reasons'])}")
        if status == "fatal" and model is not None:
            problems.append("fatal verdict must carry model null")
        if status == "warning" and not model:
            problems.append("warning verdict must carry a model")
    else:
        if status != "ok" or codes:
            problems.append(f"expected ok without reasons, got {status!r} {sorted(codes)}")
        elif not approx_equal(model, json.loads(exp_model.read_text(encoding="utf-8"))):
            problems.append("model differs from expected.json")
    if model is not None and (errs := verify_model(model)):
        problems.append(f"model violates song-model v0: {errs[:3]}")
    return problems


def run_codec(impl: list[str], cases_dir: Path = CASES_DIR) -> dict:
    cases = sorted(d for d in cases_dir.iterdir() if d.is_dir())
    failures = {c.name: probs for c in cases if (probs := _check_case(impl, c))}
    return {"ok": not failures and bool(cases), "cases": len(cases), "failures": failures}


# --- KPI-16 round trip (write(parse(x)), WP-M1-11) --------------------------------------


def _run(impl: list[str], *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([*impl, *args], capture_output=True, timeout=TIMEOUT_S)


def _comparable(model: dict) -> dict:
    """The writer always emits #VERSION:1.1.0 UTF-8, so provenance.source is not compared."""
    return {**model, "provenance": {**model["provenance"], "source": None}}


def _roundtrip_case(impl: list[str], case: Path, tmp: Path) -> list[str]:
    first = json.loads(_run(impl, "parse", str(case / "input.txt")).stdout)["model"]
    (tmp / "m1.json").write_text(json.dumps(first), encoding="utf-8")
    w1 = _run(impl, "write", str(tmp / "m1.json"))
    if w1.returncode != 0:
        return [f"write failed (exit {w1.returncode}): {w1.stderr.decode(errors='replace')[:200]}"]
    (tmp / "w1.txt").write_bytes(w1.stdout)
    p2 = _run(impl, "parse", str(tmp / "w1.txt"))
    out = json.loads(p2.stdout)
    if out["status"] != "ok":
        return [f"written file does not parse ok: {out['status']} {out['reasons'][:2]}"]
    problems = []
    if not approx_equal(_comparable(first), _comparable(out["model"])):
        problems.append("parse(write(model)) differs from model")
    (tmp / "m2.json").write_text(json.dumps(out["model"]), encoding="utf-8")
    if _run(impl, "write", str(tmp / "m2.json")).stdout != w1.stdout:
        problems.append("write(parse(write(model))) is not byte-identical (not idempotent)")
    return problems


def run_roundtrip(impl: list[str], cases_dir: Path = CASES_DIR) -> dict:
    """KPI-16: every case with an expected.json must survive parse -> write -> parse and
    reach a write fixed point; cases with expected-reasons.json are excluded with their reason
    codes (unsupported or defective input has no faithful model)."""
    cases = sorted(d for d in cases_dir.iterdir() if d.is_dir())
    failures: dict[str, list[str]] = {}
    excluded: dict[str, list[str]] = {}
    checked = 0
    with tempfile.TemporaryDirectory() as t:
        for c in cases:
            if (c / "expected-reasons.json").exists():
                excluded[c.name] = json.loads((c / "expected-reasons.json").read_text("utf-8"))[
                    "reasons"
                ]
                continue
            checked += 1
            try:
                problems = _roundtrip_case(impl, c, Path(t))
            except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as e:
                problems = [f"round trip aborted: {e!r}"]
            if problems:
                failures[c.name] = problems
    return {"ok": not failures and checked > 0, "cases": checked, "excluded": excluded,
            "failures": failures}  # fmt: skip


# --- seeding (independent of the parser: derived from the DS-FIX oracle) ----------------

_LEGACY_VERSION = ("header-legacy-mp3", "encoding-legacy-8bit")


def _format_version(fid: str) -> str | None:
    if fid in _LEGACY_VERSION:
        return None
    return "1.1.0" if fid == "library-tags" else "1.0.0"


def expected_model(fid: str, om: dict) -> dict:
    """Song model v0 for variant `fid` from its DS-FIX oracle model (absolute beats)."""
    gap_s, beat_s = om["gap_ms"] / 1000, 15.0 / om["bpm"]

    def at(beat: float) -> float:
        return round(gap_s + beat * beat_s, 6)

    timing = {"start_s": None, "end_s": None, "video_gap_s": None, "preview_start_s": None}
    media = {"accompaniment": None, "video": None, "cover": None}
    medley = None
    if fid == "timing-tags":
        timing |= {"start_s": 1.5, "end_s": 9.0, "video_gap_s": -0.5}
        media["video"] = "timing-tags.mp4"
    if fid == "medley-preview":
        timing["preview_start_s"] = 2.5
        medley = {"start_s": at(8), "end_s": at(40)}
    meta = {"language": None, "year": None, "genre": None}
    if fid == "library-tags":
        meta = {"language": "German", "year": 1987, "genre": "Pop", "edition": "Synthetic Hits",
                "tags": ["Party", "Ballade", "Café"], "creator": "USN Fixture Generator",
                "provided_by": "usn-tests"}  # fmt: skip
        media["vocals"] = "library-tags.vocals.wav"
    voices = [
        {
            "id": f"P{i + 1}",
            "lines": [
                {
                    "notes": [
                        {
                            "start_s": at(n["start"]),
                            "duration_s": round(n["duration"] * beat_s, 6),
                            "start_beat": n["start"],
                            "duration_beat": n["duration"],
                            "pitch": 60 + n["pitch"],
                            "kind": n["kind"],
                            "text": n["text"],
                            "confidence": None,
                        }
                        for n in line
                    ]
                }
                for line in v["lines"]
            ],
        }
        for i, v in enumerate(om["voices"])
    ]
    return {
        "schema": "usn.song-model/0",
        "metadata": {
            "title": f"Synthetic Song {fid}",
            "artist": "USN Fixture Generator",
            **meta,
        },
        "media": {"audio": f"{fid}.wav", **media},
        "timing": {
            "bpm": om["bpm"],
            "beat_s": beat_s,
            "gap_s": gap_s,
            **timing,
            "medley": medley,
        },
        "voices": voices,
        "segments": [],
        "provenance": {
            "origin": "classic",
            "stamp": None,
            "source": {
                "format": "ultrastar-txt",
                "format_version": _format_version(fid),
                "encoding": "cp1252" if fid == "encoding-legacy-8bit" else "utf-8",
            },
        },
    }


def seed_cases(out: Path = CASES_DIR, seed: int = fixtures.DEFAULT_SEED) -> list[str]:
    ids = []
    for fid, (data, oracle) in fixtures.txt_fixtures(seed).items():
        d = out / fid
        d.mkdir(parents=True, exist_ok=True)
        (d / "input.txt").write_bytes(data)
        exp = oracle["expect"]
        if oracle["class"] == "variant":
            body = expected_model(fid, exp["model"])
            name = "expected.json"
        else:
            body = {"status": exp["status"], "reasons": exp["reasons"]}
            name = "expected-reasons.json"
        (d / name).write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
        ids.append(fid)
    return ids


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-conformance")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("codec", help="run the classic-codec cases against an implementation")
    c.add_argument("--impl", required=True, help="command implementing the CLI contract")
    c.add_argument("--cases", type=Path, default=CASES_DIR)
    r = sub.add_parser("roundtrip", help="KPI-16 round-trip suite against an implementation")
    r.add_argument("--impl", required=True, help="command implementing parse and write")
    r.add_argument("--cases", type=Path, default=CASES_DIR)
    s = sub.add_parser("seed", help="write cases/ from the DS-FIX generator")
    s.add_argument("--seed", type=int, default=fixtures.DEFAULT_SEED)
    sc = sub.add_parser("scoring", help="scoring golden vectors against an implementation")
    sc.add_argument("--impl", required=True, help="command implementing `batch` (SPEC.md)")
    k = sub.add_parser("kpi10", help="KPI-10 suite on DS-SYN families (reference scoring)")
    ss_ = sub.add_parser("seed-scoring", help="write the scoring golden vectors")
    for p in (sc, k, ss_):
        p.add_argument("--rules", choices=("0", "1"), default="0", help="rule version")
        p.add_argument("--mode", choices=("notes", "contour"), default="notes",
                       help="contour: the contour mode of `:auto` songs (rules 1)")  # fmt: skip
    a = ap.parse_args(argv)
    if a.cmd in ("scoring", "kpi10", "seed-scoring"):
        from usn import scoring_suite as ss

        if a.mode == "contour":
            a.rules = ss.CONTOUR_RULES
        if a.cmd == "seed-scoring":
            if a.mode == "contour":
                n = len(ss.seed_contour_cases())
            else:
                n = len(ss.seed_cases(ss.CASES_DIRS[a.rules], a.rules))
            print(json.dumps({"ok": True, "cases": n}))
            return 0
        if a.cmd == "kpi10":
            report = ss.run_kpi10(rules=a.rules, mode=a.mode)
        else:
            cases = ss.CASES_CONTOUR_DIR if a.mode == "contour" else ss.CASES_DIRS[a.rules]
            report = ss.run_scoring(shlex.split(a.impl), cases)
        print(json.dumps(report, indent=2))
        return 0 if report["ok"] else 1
    if a.cmd == "seed":
        print(json.dumps({"ok": True, "cases": len(seed_cases(seed=a.seed))}))
        return 0
    run = run_roundtrip if a.cmd == "roundtrip" else run_codec
    report = run(shlex.split(a.impl), a.cases)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
