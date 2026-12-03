---
id: rc-sim-v0.1.1-ballast
evidence: ML-E4 (profile fidelity, KPI-11 (d))
wp: issue #79 (fix of finding F2 in rc-sim-v0.1-sanity)
profile: rc-sim/0.1.1-uncalibrated (tools/src/usn/rcsim-v0.1.toml sha256 prefix 1cd9461ec430469f; f_core 0.5, quota 200 %/10 ms, ballast demand_target 3.8)
tool: usn-rcsim `check --kpi11 d` on the branch of issue #79 (base main 8d196b3)
host: dev PC, 20 CPUs, kernel 7.3.4, user systemd, measured on the host (M1-R2), no corpus
---

# RC-SIM ballast fix: KPI-11 (d) before/after

Measured 2026-11-30. Lyric-free; individual run records are unavailable.

## Verdict
**Re-check required:** the host-hygiene validity of the counted runs is unconfirmed ([double-subtracted scope CPU](README.md#rc-sim-records-with-double-subtracted-scope-cpu)).

KPI-11 (d) F = [0.8, 1.25] x 1/f_core = [1.6, 2.5]. Before (profile 0.1, always-on ballast) single thread and 4 threads miss F in every valid run. After (profile 0.1.1, demand-aware ballast) both lie in F in every counted run. KPI-11 (a) was not re-measured (this change touches the ballast only). Calibration (f_core) is unchanged [HYPOTHESIS].

## Counting rules
The before batch came from alternating before/after `check --kpi11 d` runs; the counted after batch comprises seven subsequent consecutive runs. The batches are not paired, so host-state drift is not controlled by alternation. A value counts only if its run is `valid` (scope report, no violation, >= 1 membership sample, hygiene <= 10 % host and CPUs 2-5/12-15; maximum counted 9.4 % host / 9.7 % group) and its unscoped reference time `t_ref` <= 2.3 s (normal 2.0-2.2 s; t_ref is not hygiene-covered). Invalid runs and runs with t_ref > 2.3 s are not counted. "Before" = main at 8d196b3. The original per-run records and selected run IDs are unavailable; the retained execution log contains the aggregate before results and the seven after values and reference times, but cannot independently verify individual before selections.

## Result (slowdown vs unscoped kernel on CPUs 2-5; expected 2.0)
| Case | Before: n, min / median / max | After: n, min / median / max |
|---|---|---|
| single thread, ballast | 7: 3.53 / 4.88 / 6.08 (miss) | 7: 1.89 / 1.97 / 2.04 (in F) |
| 4 threads, ballast | 7: 2.97 / 3.05 / 3.58 (miss) | 6: 2.04 / 2.08 / 2.11 (in F) |
| single thread, no ballast | 6: 0.99 / 0.99 / 1.01 | 5: 1.00 / 1.02 / 1.03 |
| 4 threads, no ballast | 7: 1.98 / 2.05 / 2.08 | 6: 1.95 / 2.08 / 2.12 |

## Cause (measured, exploratory runs not counted as evidence)
- Quota throttling gives every group thread the same duty only if the group is over-subscribed. The always-on ballast over-subscribes it but the product keeps only about 37 % of wall time (quota 200 % exhausted every period; `nr_throttled` ~ number of periods), the ballast the rest, although it runs at SCHED_IDLE.
- With a saturating 4-thread product the ballast still takes about a third of the quota in the gaps of the product (GIL hand-overs), so 4 threads run 3x slower instead of 2x.
- A fixed number of spinners cannot fit both: about 2.5 spinners fit one thread (1.65x) but give 2.7-2.9x at 4 threads. The ballast must follow the product's demand.

## Fix and parameter choice
Harness samples runnable product threads r (state R, ballast excluded); ballast duty = max(0, demand_target - r) CPUs. Sweep of `demand_target` (hygiene-valid, t_ref <= 2.3 s, ad-hoc sweep script, values 1 thread / 2 threads / 4 threads): 3.0: n/a / 1.58-1.59 / 2.02-2.12; 3.6: 1.89-1.93 / 1.72-1.77 / 2.04-2.09; 4.0: 1.87-2.14 / n/a / n/a (host busy). 3.8 was fixed for the counted batch above.

## Limits
- 2-thread loads sit at 1.7-1.8x (demand_target 3.6 sweep; inside F, below 2.0); 3 threads and demand_target 3.8 at 2 threads not measured.
- Ballast follows the product with 0.1 s latency (mean of 3 samples); load that changes faster is throttled with a stale estimate.
- Product threads that are partly idle lose quota to the ballast in their gaps.
- Quota-throttling burstiness (R-19), memory bandwidth, iGPU memory are not modelled; f_core and `demand_target` stay uncalibrated until RC-SIM-CAL.

## Reproduce
```
USN_WORK_DIR=<dir outside repo> uv run --project tools usn-rcsim check --kpi11 d   # repeat until hygiene-valid and t_ref <= 2.3 s
```
