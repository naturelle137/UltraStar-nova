# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-report: evidence report builder, template validator and recompute (WP-M1-15).

build      Aggregate evaluation runs (usn-eval, VM-02) into one lyric-free report with every KPI-G42
           stamp and, per KPI, the KPI-G12 elements: n, point estimate, 95 % CI (KPI-G06..G09),
           strata, residual-bias note. Stamps come from the run manifests; metrics.md and KPI
           block versions are checked against docs/strategy/metrics.md. Any missing stamp fails.
check      Template validator: exit 1 unless every KPI-G12 / KPI-G42 element is present and no
           per-song identifier or free per-song field is in the report.
recompute  Rebuild a report from its runs under USN_WORK_DIR and compare byte for byte
           (GOV-RV2 precondition).

A report is canonical JSON (sorted keys, 2-space indent, floats rounded to 12 places, no clock).
"""

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

from usn import stats
from usn.paths import REPO_ROOT, PathError, fail_json, resolve

SCHEMA = "usn.evidence-report/0"
REPORT_DIR = REPO_ROOT / "docs" / "evidence" / "reports"
METRICS_MD = REPO_ROOT / "docs" / "strategy" / "metrics.md"
FORMS = ("share", "mean", "median", "p90", "p95", "max", "count")
LABEL = re.compile(r"^[a-z0-9][a-z0-9_.+-]{0,23}$")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
HEX64 = re.compile(r"(?i)(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
PLACEHOLDERS = {"", "todo", "tbd", "n/a", "none", "-"}
ROW_KEYS = {"id", "rep", "value", "strata"}
STAMP_KEYS = (
    "metrics_md_version",
    "kpi_block_versions",
    "split_version",
    "gate_list_version",
    "rc",
    "lc",
    "product_commit",
    "methods",
    "models",
    "seeds",
)
KPI_KEYS = ("kpi", "run_id", "split", "form", "n", "n_excluded", "estimate", "ci", "strata")


class ReportError(Exception):
    pass


# --- metrics.md ----------------------------------------------------------------------------


def parse_metrics(path: Path = METRICS_MD) -> dict:
    """-> {"version": "0.6", "kpis": {"TL-K1": 1, ...}} from the front matter and YAML blocks."""
    text = path.read_text(encoding="utf-8")
    m = re.search(r"\A---\n.*?^version: (\S+)$", text, re.S | re.M)
    if not m:
        raise ReportError(f"{path}: no front-matter version")
    kpis = {k: int(v) for k, v in re.findall(r"^```yaml\nid: (\S+)\nversion: (\d+)$", text, re.M)}
    return {"version": m.group(1), "kpis": kpis}


# --- run loading ---------------------------------------------------------------------------


def run_dir(work: Path, run_id: str) -> Path:
    if not ID_RE.fullmatch(run_id):
        raise ReportError(f"invalid run id {run_id!r}")
    return work / "runs" / run_id


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_run(work: Path, run_id: str) -> tuple[dict, dict[str, dict]]:
    """-> (manifest, {song id: {"values": [...], "strata": {...}}}); null values are excluded."""
    d = run_dir(work, run_id)
    try:
        man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ReportError(f"run {run_id}: manifest unreadable ({e})") from None
    if man.get("kind") != "eval":
        raise ReportError(f"run {run_id}: not an evaluation run")
    res = d / "results.jsonl"
    if not res.is_file() or sha256_file(res) != man.get("results_sha256"):
        raise ReportError(f"run {run_id}: results.jsonl missing or changed since the run")
    songs: dict[str, dict] = {}
    for ln in res.read_text(encoding="utf-8").splitlines():
        row = json.loads(ln)
        if set(row) - ROW_KEYS:
            # a result row carries only id, rep, value, strata: no title, lyrics or other text
            raise ReportError(
                f"run {run_id}: result row has forbidden keys {sorted(set(row) - ROW_KEYS)}"
            )
        s = songs.setdefault(row["id"], {"values": [], "strata": row.get("strata") or {}})
        if row["value"] is not None:
            s["values"].append(float(row["value"]))
    return man, songs


# --- statistics ----------------------------------------------------------------------------


def _r(x):
    if isinstance(x, float):
        return round(x, 12) + 0.0
    if isinstance(x, dict):
        return {k: _r(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_r(v) for v in x]
    return x


def summarize(values_by_song: dict[str, list[float]], form: str, seed: int) -> dict:
    """n, estimate and 95 % interval of one KPI over songs (KPI-G06, G08, G09)."""
    if form not in FORMS:
        raise ReportError(f"unknown form {form!r}")
    ids = sorted(values_by_song)
    groups = [values_by_song[i] for i in ids]
    if not groups:
        raise ReportError("no songs with values")
    macro = [[stats.mean(g)] for g in groups]  # per-song value first, then aggregate (KPI-G08)
    n = len(groups)
    if form == "share":
        if any(v[0] not in (0.0, 1.0) for v in macro):
            raise ReportError("share form needs per-song values 0 or 1")
        k = round(sum(v[0] for v in macro))
        lo, hi = stats.wilson(k, n)
        lo1, _ = stats.wilson(k, n, stats.Z_ONE)
        _, hi1 = stats.wilson(k, n, stats.Z_ONE)
        ci = {"method": "wilson", "lower": lo, "upper": hi}
        ci |= {"one_sided_lower": lo1, "one_sided_upper": hi1}
        est = k / n
    elif form in ("mean", "median"):
        stat = stats.mean if form == "mean" else stats.median
        est = stat([v[0] for v in macro])
        ci = {"method": "bootstrap"} | stats.bootstrap(macro, stat, seed)
        ci |= {"resamples": stats.RESAMPLES}
    elif form in ("p90", "p95"):
        q = int(form[1:])
        pooled = [v for g in groups for v in g]
        est, replaced = stats.percentile(pooled, q)
        ci = {"method": "bootstrap", "replaced_by_max": replaced, "samples": len(pooled)}
        ci |= stats.bootstrap(groups, lambda v: stats.percentile(v, q)[0], seed)
        ci |= {"resamples": stats.RESAMPLES}
    elif form == "max":
        est, ci = max(v for g in groups for v in g), {"method": "observed"}
    else:  # count: values are event counts per exposure unit (one row per unit)
        k = round(sum(v[0] for v in macro))
        est = k / n
        ci = {"method": "poisson", "events": k, "exposure": n} | stats.poisson_rate(k, n)
    ci["level"] = 0.95
    return {"n": n, "estimate": est, "ci": ci}


def _stratify(songs: dict[str, dict], form: str, seed: int) -> dict:
    out: dict[str, dict] = {}
    dims = sorted({d for s in songs.values() for d in s["strata"]})
    for dim in dims:
        labels = sorted({s["strata"].get(dim, "unknown") for s in songs.values()})
        for lab in labels:
            if not LABEL.fullmatch(str(lab)):
                raise ReportError(f"stratum label {lab!r} is not a plain label")
        out[dim] = {
            lab: summarize(
                {
                    i: s["values"]
                    for i, s in songs.items()
                    if s["values"] and s["strata"].get(dim, "unknown") == lab
                },
                form,
                seed,
            )
            for lab in labels
            if any(s["values"] for s in songs.values() if s["strata"].get(dim, "unknown") == lab)
        }
    return out


# --- stamps --------------------------------------------------------------------------------


def _empty(v) -> bool:
    return v is None or v == "" or v == [] or v == {}


def missing_stamps(stamps: dict) -> list[str]:
    """Paths of absent or empty KPI-G42 stamps."""
    bad = [k for k in STAMP_KEYS if _empty(stamps.get(k))]
    for k in ("id", "version", "calibration"):
        if _empty((stamps.get("rc") or {}).get(k)):
            bad.append(f"rc.{k}")
    for kpi, v in (stamps.get("methods") or {}).items():
        if not isinstance(v, dict) or _empty(v.get("name")) or _empty(v.get("version")):
            bad.append(f"methods.{kpi}")
    bad += [f"seeds.{k}" for k, v in (stamps.get("seeds") or {}).items() if v is None]
    return sorted(set(bad))


def _stamps(mans: dict[str, dict], metrics: dict | None) -> dict:
    """Combine run stamps; runs of one report must agree on the shared ones."""
    shared = {}
    for key in (
        "metrics_md_version",
        "split_version",
        "gate_list_version",
        "rc",
        "lc",
        "product_commit",
    ):
        vals = {json.dumps(m.get(key), sort_keys=True) for m in mans.values()}
        if len(vals) != 1:
            raise ReportError(f"runs disagree on stamp {key}")
        shared[key] = next(iter(mans.values())).get(key)
    kpi_versions = {m["kpi"]: m.get("kpi_version") for m in mans.values()}
    if metrics is not None:
        if shared["metrics_md_version"] != metrics["version"]:
            raise ReportError(
                f"stale runs: metrics.md is {metrics['version']}, "
                f"runs used {shared['metrics_md_version']}"
            )
        for kpi, v in kpi_versions.items():
            if metrics["kpis"].get(kpi) != v:
                raise ReportError(
                    f"stale runs: KPI block {kpi} version {metrics['kpis'].get(kpi)} != {v}"
                )
    methods = {m["kpi"]: m.get("candidate") or {} for m in mans.values()}
    st = shared | {
        "kpi_block_versions": dict(sorted(kpi_versions.items())),
        "methods": {
            k: {"name": v.get("name"), "version": v.get("version")}
            for k, v in sorted(methods.items())
        },
        # model-free candidates stamp an explicit empty list
        "models": {k: list(v.get("models") or []) for k, v in sorted(methods.items())},
        "seeds": {m["kpi"]: m.get("seed") for m in sorted(mans.values(), key=lambda m: m["kpi"])},
    }
    if missing := missing_stamps(st):
        raise ReportError("missing stamps: " + ", ".join(missing))
    return st


# --- build / recompute ---------------------------------------------------------------------


def canonical(report: dict) -> str:
    return json.dumps(_r(report), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def assert_lyric_free(report: dict, song_ids: set[str]) -> None:
    """No song id, no 64-hex string and no unexpected free text may appear in a report."""

    def walk(x, path=""):
        if isinstance(x, dict):
            for k, v in x.items():
                walk(k, path + "/key")
                walk(v, f"{path}/{k}")
        elif isinstance(x, list):
            for v in x:
                walk(v, path)
        elif isinstance(x, str) and (x in song_ids or HEX64.search(x)):
            raise ReportError(f"per-song identifier in report at {path}")

    walk(report)


def build(
    work: Path,
    run_ids: list[str],
    report_id: str,
    residual_bias: dict[str, str],
    baselines: dict[str, tuple[str, float]] | None = None,
    metrics: dict | None = None,
) -> dict:
    """Report dict for the given runs. `metrics=None` skips the staleness check (recompute)."""
    if not ID_RE.fullmatch(report_id):
        raise ReportError(f"invalid report id {report_id!r}")
    loaded = {rid: load_run(work, rid) for rid in run_ids}
    mans = {rid: m for rid, (m, _) in loaded.items()}
    if len({m["kpi"] for m in mans.values()}) != len(mans):
        raise ReportError("one run per KPI in a report")
    stamps = _stamps(mans, metrics)
    entries, all_ids = [], set()
    for rid in sorted(loaded, key=lambda r: mans[r]["kpi"]):
        man, songs = loaded[rid]
        kpi, form, seed = man["kpi"], man["form"], man["seed"]
        all_ids |= set(songs)
        note = (residual_bias.get(kpi) or "").strip()
        if note.lower() in PLACEHOLDERS:
            raise ReportError(f"{kpi}: residual-bias note missing (KPI-G12)")
        valued = {i: s["values"] for i, s in songs.items() if s["values"]}
        e = {"kpi": kpi, "run_id": rid, "split": man["split_kind"], "form": form}
        e |= summarize(valued, form, seed)
        e["n_excluded"] = len(songs) - len(valued)
        e["strata"] = _stratify(songs, form, seed)
        e["residual_bias"] = note
        if baselines and kpi in baselines:
            base_id, margin = baselines[kpi]
            _, base = load_run(work, base_id)
            cmp = stats.paired(
                {i: stats.mean(s["values"]) for i, s in songs.items() if s["values"]},
                {i: stats.mean(s["values"]) for i, s in base.items() if s["values"]},
                margin,
                seed,
            )
            e["comparison"] = {"baseline_run": base_id} | cmp
        entries.append(e)
    report = {"schema": SCHEMA, "report_id": report_id, "stamps": stamps, "kpis": entries}
    assert_lyric_free(report, all_ids)
    problems = check(report)
    if problems:
        raise ReportError("built report fails check: " + "; ".join(problems))
    return report


def recompute(work: Path, path: Path) -> dict:
    """Rebuild `path` from its runs; -> {"ok", "differences"}."""
    old_text = path.read_text(encoding="utf-8")
    old = json.loads(old_text)
    kpis = old.get("kpis") or []
    new = build(
        work,
        [e["run_id"] for e in kpis],
        old["report_id"],
        {e["kpi"]: e.get("residual_bias", "") for e in kpis},
        {
            e["kpi"]: (e["comparison"]["baseline_run"], e["comparison"]["margin"])
            for e in kpis
            if "comparison" in e
        },
    )
    diffs = _diff(json.loads(canonical(new)), old)
    return {"ok": canonical(new) == old_text and not diffs, "differences": diffs}


def _diff(a, b, path="") -> list[str]:
    if isinstance(a, dict) and isinstance(b, dict):
        return [
            d
            for k in sorted(set(a) | set(b))
            for d in (
                _diff(a.get(k), b.get(k), f"{path}/{k}") if k in a and k in b else [f"{path}/{k}"]
            )
        ]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [
            d
            for i, (x, y) in enumerate(zip(a, b, strict=True))
            for d in _diff(x, y, f"{path}[{i}]")
        ]
    return [] if a == b else [path or "/"]


# --- check ---------------------------------------------------------------------------------


def _num(x) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool) and math.isfinite(x)


def _ci_ok(ci) -> bool:
    if not isinstance(ci, dict) or not ci.get("method") or ci.get("level") != 0.95:
        return False
    return ci["method"] == "observed" or (_num(ci.get("lower")) and _num(ci.get("upper")))


def check(report: dict) -> list[str]:
    """Template validator: problems as short codes (empty = valid)."""
    bad: list[str] = []
    if report.get("schema") != SCHEMA:
        bad.append("RC-RPT-SCHEMA")
    if not ID_RE.fullmatch(str(report.get("report_id", ""))):
        bad.append("RC-RPT-ID")
    stamps = report.get("stamps") or {}
    bad += [f"RC-RPT-STAMP:{s}" for s in missing_stamps(stamps)]
    kpis = report.get("kpis")
    if not isinstance(kpis, list) or not kpis:
        return bad + ["RC-RPT-NO-KPI"]
    for e in kpis:
        k = e.get("kpi", "?")
        bad += [f"RC-RPT-KPI-ELEMENT:{k}.{x}" for x in KPI_KEYS if x not in e]
        if not (isinstance(e.get("n"), int) and e["n"] > 0):
            bad.append(f"RC-RPT-N:{k}")
        if not _num(e.get("estimate")):
            bad.append(f"RC-RPT-ESTIMATE:{k}")
        ci = e.get("ci")
        if not _ci_ok(ci):
            bad.append(f"RC-RPT-CI:{k}")
        if not isinstance(e.get("strata"), dict):
            bad.append(f"RC-RPT-STRATA:{k}")
        else:
            labels = [lab for dim in e["strata"].values() for lab in dim]
            bad += [f"RC-RPT-LABEL:{k}" for lab in labels if not LABEL.fullmatch(str(lab))]
        if str(e.get("residual_bias", "")).strip().lower() in PLACEHOLDERS:
            bad.append(f"RC-RPT-RESIDUAL-BIAS:{k}")
    if HEX64.search(json.dumps(report)):
        bad.append("RC-RPT-PER-SONG-ID")
    return sorted(set(bad))


# --- CLI -----------------------------------------------------------------------------------


def _baseline(s: str) -> tuple[str, tuple[str, float]]:
    try:
        kpi, rest = s.split("=", 1)
        run, margin = rest.rsplit(":", 1)
        return kpi, (run, float(margin))
    except ValueError:
        raise argparse.ArgumentTypeError("use KPI=RUN_ID:MARGIN") from None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usn-report", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="aggregate runs into a report")
    b.add_argument("--id", required=True, help="report id (file name stem)")
    b.add_argument("--run", action="append", required=True, help="run id (one per KPI)")
    b.add_argument("--residual-bias", required=True, help="R-07 note, applied to every KPI")
    b.add_argument("--baseline", action="append", type=_baseline, default=[], metavar="KPI=RUN:M")
    b.add_argument("--out", type=Path, help="default docs/evidence/reports/<id>.json")
    c = sub.add_parser("check", help="validate a report against the template")
    c.add_argument("report", type=Path)
    r = sub.add_parser("recompute", help="rebuild a report from its runs and compare exactly")
    r.add_argument("report", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "check":
            problems = check(json.loads(a.report.read_text(encoding="utf-8")))
            print(json.dumps({"ok": not problems, "problems": problems}))
            return 1 if problems else 0
        work = resolve("USN_WORK_DIR")
        if a.cmd == "recompute":
            res = recompute(work, a.report)
            print(json.dumps(res))
            return 0 if res["ok"] else 1
        notes = {k: a.residual_bias for k in {x for x in _kpis_of(work, a.run)}}
        rep = build(work, a.run, a.id, notes, dict(a.baseline), parse_metrics())
        out = a.out or REPORT_DIR / f"{a.id}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("x", encoding="utf-8") as f:
            f.write(canonical(rep))
        print(json.dumps({"ok": True, "written": str(out)}))
        return 0
    except PathError as e:
        return fail_json(e)
    except (ReportError, OSError, ValueError, KeyError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1


def _kpis_of(work: Path, run_ids: list[str]) -> list[str]:
    return [load_run(work, r)[0]["kpi"] for r in run_ids]


if __name__ == "__main__":
    sys.exit(main())
