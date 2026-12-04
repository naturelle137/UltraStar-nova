---
id: rc-sim-v0.1-reproducibility
evidence: ML-E4 (profile reproducibility, KPI-11 (b))
wp: WP-M1-27
---

# RC-SIM reproducibility with B-CAL v0: KPI-11 (b)

## Counting rules (committed before the first measured run)

- Attempts run one after another on the host (M1-R2). An attempt starts after a 20 s sample of host CPU use below 8 % (admission only, not a validity criterion).
- Counted: the first 5 attempts in start order whose record is valid (scope report, no violation, host hygiene ok) with exit 0. Every attempt is listed.
- CV = sample SD (n - 1) / mean. KPI-11 (b) passes only if CV is within F for all three B-CAL timings used by RC-SIM-CAL (metrics.md §2.3): `inference_wall_s`, 1-thread kernel, 4-thread kernel. Per-song times are reported only.
- The 5 counted runs must share definition hash, model file hashes, song hashes and transcript hashes.
- (a) in the counted runs: no violation, affinity as profiled, CPU time / product wall <= quota + 5 %, no OOM kill; plus one `usn-rcsim check --kpi11 a` in the same session (all sub-checks).
- (d) in the same session: the first `check --kpi11 d` whose runs are all valid with unscoped reference time <= 2.3 s, judged against F (not the tool tolerance).

Status: measurement in progress.
