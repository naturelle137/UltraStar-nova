#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Markdown table of slice-A run reports: summarize.py RUNS_DIR (reads dr-ex02-a-*/report.json)."""
import json, sys
from pathlib import Path

rows = []
for d in sorted(Path(sys.argv[1]).glob("dr-ex02-a-*")):
    f = d / "report.json"
    if not f.exists():
        continue
    r = json.loads(f.read_text())
    a, p, v = r["audio"], r["pitch"], r["render"]
    rows.append(
        f"| {d.name[10:]} | {a['info'][3].split(': ')[1].split(' ')[0]}→{a['out_frames_per_cb_max']} "
        f"| {a['out_latency_us_last']/1000:.1f}/{a['in_latency_us_last']/1000:.1f} "
        f"| {a['xrun_events_backend']} | {a['out_gap_events']}/{a['in_gap_events']} "
        f"| {a['out_max_gap_us']/1000:.1f}/{a['in_max_gap_us']/1000:.1f} "
        f"| {v['mean_fps']:.1f} | {v['p99_ms']:.1f} | {v['max_ms']:.1f} | {v['frames_over_20ms']}/{v['frames']} "
        f"| {p['median_abs_cents_at_best_lag']:.1f} / {p['within_50_cents_at_best_lag']*100:.0f} % "
        f"| {r['peak_rss'].split()[1]} |"
    )
print("| run | quantum req→cb frames | out/in reported latency ms | backend xruns | gap events out/in | max gap ms out/in | fps | p99 ms | max ms | frames >20 ms | pitch median \\|cents\\| / ≤50 c | peak RSS kB |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
print("\n".join(rows))
