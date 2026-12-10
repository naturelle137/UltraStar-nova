# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Compute indicative TL-K8, SP-K8 and SP-K9 from existing records, never run workloads.

Run `python -m usn.resfit INPUT.json`. Input is an object with `runs`, each containing
`record` (path to rcsim.json), `memory_max_bytes` (actual scope limit), and optional
`song_id`, `audio_s`, `source_bytes`, `artifact_dir`, `ballast_cpu_s`, `throttled_s`,
`runtime_cpu_percent`, `fdinfo` and `install_bytes`. Paths are relative to INPUT.json.
`fdinfo` is a list of
{time_s, engines_ns: {engine: cumulative_ns}} snapshots summed across product processes; supply per-process totals already deduplicated by DRM client. Samples are
external because rcsim does not collect them. Missing diagnostics stay null.

Prototype assumptions: each record represents one song/repetition; product wall time
is preparation time; distinct song IDs determine sample sufficiency; nearest-rank
percentiles use KPI-G09. Runs are grouped by LC and profile, with identical limits
required per group. The runtime ledger uses LC-1 peak and CPU usage (the highest
`runtime_cpu_percent`, product CPU time over playback only, when every run supplies it;
else the whole-run average), a 15% memory
headroom, and zero CPU headroom (no CPU headroom threshold is specified). CPU scope
usage includes ballast; product CPU needs its CPU time (record or input); throttling is
only reported if supplied. DRM busy is delta cumulative engine time / sample interval;
multiple engines may exceed 100%. Storage counts regular files without following
symlinks. SP-K9 LC-2 F additionally requires TL-K5 evidence, so remains undetermined
when RAM passes. TH-X storage and SP-K8 Q have no verdict. These calculations do not
establish measurement validity, calibration, maturity or release credit.
"""

import argparse
import json
import math
from pathlib import Path

from usn.stats import percentile


def number(value, name, *, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if value < 0 or (positive and value == 0):
        raise ValueError(f"{name} must be {'positive' if positive else 'nonnegative'}")
    return value


def artifact_bytes(path):
    if not path.is_dir() or path.is_symlink():
        raise ValueError(f"not an artifact directory: {path}")
    return sum(p.stat().st_size for p in path.rglob("*") if not p.is_symlink() and p.is_file())


def gpu_busy(samples):
    if samples is None:
        return None
    if len(samples) < 2:
        raise ValueError("fdinfo requires at least two samples")
    totals = {}
    elapsed = 0
    for a, b in zip(samples, samples[1:], strict=False):
        dt = number(b["time_s"], "time_s") - number(a["time_s"], "time_s")
        if dt <= 0 or a["engines_ns"].keys() != b["engines_ns"].keys():
            raise ValueError("fdinfo timestamps or engines inconsistent")
        elapsed += dt
        for engine, start in a["engines_ns"].items():
            delta = number(b["engines_ns"][engine], engine) - number(start, engine)
            if delta < 0:
                raise ValueError("fdinfo counters decreased")
            totals[engine] = totals.get(engine, 0) + delta
    return {k: v / 1e9 / elapsed for k, v in totals.items()}


def evaluate(data, base=Path(".")):
    groups, excluded = {}, []
    for item in data["runs"]:
        path = base / item["record"]
        rec = json.loads(path.read_text())
        reasons = []
        if rec.get("hygiene", {}).get("ok") is not True:
            reasons.append("hygiene invalid")
        if rec.get("violations"):
            reasons.extend(f"PID {v.get('pid')}: {v.get('reason')}" for v in rec["violations"])
        if rec.get("valid") is not True:
            reasons.append("record invalid")
        if not rec.get("scope_samples"):
            reasons.append("no scope samples")
        if reasons:
            excluded.append({"record": str(path), "reasons": reasons})
            continue
        limit = number(item["memory_max_bytes"], "memory_max_bytes", positive=True)
        quota = number(rec["quota_percent"], "quota_percent", positive=True)
        scope, live = rec["scope"], rec["scope_live"]
        peak = max(number(s.get("memory_peak", 0), "memory_peak") for s in (scope, live))
        kills = max(number(s.get("oom_kill", 0), "oom_kill") for s in (scope, live))
        if rec.get("unit_result") == "oom-kill":  # kill that fell between polls (counter stays 0)
            kills = max(kills, 1)
        if not any("memory_peak" in s and "oom_kill" in s for s in (scope, live)):
            raise ValueError(f"{path}: missing memory measurements")
        key = (rec["profile"], rec["lc"], limit, quota)
        groups.setdefault(key, []).append((item, rec, peak, kills))
    results = []
    for (profile, lc, limit, quota), runs in groups.items():
        peak = max(r[2] for r in runs)
        kills = sum(r[3] for r in runs)
        ram_f = kills == 0 and peak <= limit
        ram_q = ram_f and peak <= 0.85 * limit  # the last polled peak can predate a kill
        rtfs, songs, storage, cpus, gpus = [], set(), [], [], []
        runtime = [
            number(i["runtime_cpu_percent"], "runtime_cpu_percent")
            for i, *_ in runs
            if "runtime_cpu_percent" in i
        ]
        for item, rec, _, _ in runs:
            scope = rec["scope"]
            wall = scope.get("product_wall_s")
            if "audio_s" in item:
                duration = number(item["audio_s"], "audio_s", positive=True)
                if wall is None or not item.get("song_id"):
                    raise ValueError("RTF requires product_wall_s and song_id")
                rtfs.append(number(wall, "product_wall_s") / duration)
                songs.add(item["song_id"])
            if "artifact_dir" in item:
                size = artifact_bytes(base / item["artifact_dir"])
                duration = number(item["audio_s"], "audio_s", positive=True)
                source = number(item["source_bytes"], "source_bytes", positive=True)
                storage.append(
                    {
                        "song_id": item.get("song_id"),
                        "bytes": size,
                        "bytes_per_audio_minute": size * 60 / duration,
                        "source_ratio": size / source,
                    }
                )
            if wall and "cpu_usage_s" in scope:
                usage = number(scope["cpu_usage_s"], "cpu_usage_s")
                known = item.get("ballast_cpu_s", scope.get("ballast_cpu_s"))
                ballast = number(0 if known is None else known, "ballast_cpu_s")
                if ballast > usage:
                    raise ValueError("ballast exceeds scope CPU usage")
                cpu = {
                    "scope_percent": 100 * usage / wall,
                    "product_percent": 100 * (usage - ballast) / wall
                    if known is not None
                    else None,
                    "nr_throttled": scope.get("nr_throttled"),
                    "throttled_time_share": number(item["throttled_s"], "throttled_s") / wall
                    if "throttled_s" in item
                    else None,
                }
                cpus.append(cpu)
            gpus.append(gpu_busy(item.get("fdinfo")))
        p50 = percentile(rtfs, 50)[0] if rtfs else None
        p90, fallback = percentile(rtfs, 90) if rtfs else (None, False)
        sp_f = None if len(songs) < 20 else p90 <= 15
        results.append(
            {
                "profile": profile,
                "lc": lc,
                "runs": len(runs),
                "memory_max_bytes": limit,
                "quota_percent": quota,
                "memory_peak_bytes": peak,
                "memory_peak_share": peak / limit,
                "oom_kills": kills,
                "tl_k8": {"ram_f": ram_f, "ram_q": ram_q, "storage_q": None},
                "sp_k9": {
                    "f": (False if not ram_f else None)
                    if lc.startswith("LC-2")
                    else ram_f
                    if lc == "LC-0"
                    else None,
                    "ram_q": ram_q,
                },
                "sp_k8": {
                    "songs": len(songs),
                    "samples": len(rtfs),
                    "p50": p50,
                    "p90": p90,
                    "p90_max_fallback": fallback,
                    "f": sp_f,
                    "f_reason": "insufficient songs" if len(songs) < 20 else None,
                    "q": None,
                },
                "cpu": cpus,
                "runtime_cpu_measured_percent": max(runtime) if len(runtime) == len(runs) else None,
                "igpu_engine_busy_share": gpus,
                "storage": storage,
                "install_bytes": [
                    number(i["install_bytes"], "install_bytes")
                    for i, *_ in runs
                    if "install_bytes" in i
                ],
            }
        )
    ledger = []
    for g in results:
        if g["lc"] == "LC-1":
            product = [c["product_percent"] for c in g["cpu"] if c["product_percent"] is not None]
            runtime_cpu = max(product) if len(product) == g["runs"] else None
            if g["runtime_cpu_measured_percent"] is not None:  # playback only, ballast excluded
                runtime_cpu = g["runtime_cpu_measured_percent"]
            ledger.append(
                {
                    "profile": g["profile"],
                    "memory_limit_bytes": g["memory_max_bytes"],
                    "runtime_peak_bytes": g["memory_peak_bytes"],
                    "memory_headroom_bytes": 0.15 * g["memory_max_bytes"],
                    "preparation_bytes": 0.85 * g["memory_max_bytes"] - g["memory_peak_bytes"],
                    "cpu_quota_percent": g["quota_percent"],
                    "runtime_cpu_percent": runtime_cpu,
                    "cpu_headroom_percent": 0,
                    "preparation_cpu_percent": g["quota_percent"] - runtime_cpu
                    if runtime_cpu is not None
                    else None,
                }
            )
    return {"groups": results, "excluded": excluded, "budget_ledger": ledger}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path)
    args = ap.parse_args()
    try:
        print(
            json.dumps(
                evaluate(json.loads(args.input.read_text()), args.input.parent),
                indent=2,
                allow_nan=False,
            )
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        ap.exit(2, f"usn.resfit: {exc}\n")


if __name__ == "__main__":
    main()
