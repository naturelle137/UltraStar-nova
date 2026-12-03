---
id: rc-sim-v0.1-sanity
evidence: ML-E4 (profile sanity report)
wp: WP-M1-25
profile: rc-sim/0.1-uncalibrated (tools/src/usn/rcsim-v0.1.toml, sha256 prefix 21c9a4f9a91efa73; f_core 0.5, quota 200 %/10 ms, MemoryMax 12G, CPUs 2-5)
tool: usn-rcsim at main 5f75672 (`usn-rcsim check --kpi11 a,d`)
host: dev PC, 20 CPUs, kernel 7.3.4, user systemd (state degraded), UHD 630 renderD128 + AMD dGPU renderD129, measured on the host (M1-R2), no corpus
---

# RC-SIM v0.1 sanity: KPI-11 (a), (d)

Run records: `$USN_WORK_DIR/runs/chk-{a,d}-*` (run ids below). 2026-11-30, ~1 h wall including repeats. Lyric-free.

## Verdict
**Re-check required:** the host-hygiene validity of the counted runs is unconfirmed ([double-subtracted scope CPU](README.md#rc-sim-records-with-double-subtracted-scope-cpu)).

| Item | Result |
|---|---|
| KPI-11 (a) PID-in-scope, CPU quota (<= quota +5 %), affinity | pass on hygiene-valid runs |
| KPI-11 (a) OOM kill at MemoryMax | behaviour correct, but **0 of 52** OOM-check runs hygiene-valid -> not countable (finding F1) |
| KPI-11 (a) dGPU absent from enumeration | not checked by the tool; dGPU render node is visible in scope (finding F3) |
| KPI-11 (d) vs F [0.8, 1.25] x 1/f_core = [1.6, 2.5] | **fails with ballast** (single-thread 2.7-4.7x, multi-thread 2.9-3.9x); without ballast multi-thread 2.0x, single-thread 1.0x (finding F2) |
| Profile version stamp | on every record (`rc-sim/0.1-uncalibrated`) |

So KPI-11 (a) "all checks pass" is **not** established; (d) is reported against its F and misses it. ML-C19 L1 (profile defined from the NUC spec, benchmark runs; maturity-levels.md capability table, L1 column) is met; L2 is not.

## Counting rules applied
A run counts only if `valid` (scope report, no violation, >= 1 membership sample, hygiene <= 10 % host and CPUs 2-5/12-15). Other jobs (cargo builds, a second `usn-rcsim bcal`, `llama-server`) shared the host, so most attempts were invalid: 52 `check` executions started, 1 produced hygiene-valid (a) PID/quota/affinity runs together with all (d) runs; further valid individual runs were taken from the other executions. For (d) the unscoped reference time `t_ref` is not hygiene-covered; sets with t_ref > 2.6 s (host-contended, normal 2.13-2.41 s) are excluded.

## KPI-11 (a)
| Check | Runs counted | Result |
|---|---|---|
| PID-in-scope (`sleep 0.5`) | 11 valid; e.g. chk-a-pid-20261130T065416: 5 membership samples, 0 violations, hygiene 4.3 %/7.2 % | pass |
| CPU time / wall vs quota | 9 valid; measured 198.3-201.6 % vs 200 % (tolerance +5 %); nr_throttled ~320 | pass (chk-a-cpu-20261130T065416: 201.6 %) |
| Affinity | 5 valid; scope reports [2,3,4,5] | pass (chk-a-aff-20261130T065416) |
| OOM | 52 runs: product killed (exit -15), peak 11.7 GiB of 12 GiB, oom_kill counter 0 (scope-wide kill) but hygiene 21-99 % non-scope | not counted |
| iGPU/dGPU enumeration | `scope.drm`: renderD128 vendor 0x8086 dev 0x9bc5 (PCI 0000:00:02.0), renderD129 vendor 0x1002 dev 0x73bf (0000:03:00.0) | iGPU present; dGPU not hidden |

iGPU selection variables recorded and exported to the product: `DRI_PRIME=pci-0000_00_02_0`, `MESA_VK_DEVICE_SELECT=8086:9bc5`. Rendering under these variables was not exercised here (DR-AD01).

## KPI-11 (d): slowdown vs unscoped kernel on CPUs 2-5 (expected 1/f_core = 2.0; F [1.6, 2.5])
| Case | n valid | slowdown (min / median / max) | vs F |
|---|---|---|---|
| single-thread, ballast | 5 | 2.73 / 3.97 / 4.66 | miss in all runs |
| single-thread, no ballast | 7 | 0.95 / 0.97 / 1.01 | (ADR-0018: expected ~1.0) |
| 4-thread, ballast | 11 | 2.92 / 3.05 / 3.91 | miss in all runs |
| 4-thread, no ballast | 6 | 1.91 / 1.98 / 2.03 | in F |

Reading: the quota alone reproduces 1/f_core for a saturating 4-thread load; a single thread is unthrottled (as ADR-0018 predicts). The ballast overcorrects: a single product thread runs 2.7-4.7x slower instead of 2x, and the 4-thread load 3x instead of 2x. Single-thread values also scatter widely (CV ~25 %). Cause not established; hypothesis [HYPOTHESIS]: ballast threads under CFS bandwidth drain per-CPU quota slices early, so the quota is exhausted sooner than the product's share implies, and SCHED_IDLE does not give the product CPU time back during throttle.

## Findings (issues filed: https://github.com/naturelle137/UltraStar-nova/issues/78, https://github.com/naturelle137/UltraStar-nova/issues/79, https://github.com/naturelle137/UltraStar-nova/issues/80)
- F1 OOM check is never hygiene-valid on this host (non-scope CPU 21-99 %; suspected memory reclaim/teardown, e.g. kswapd, when 12 GiB is allocated on a host with ~0 free memory and large page cache; not measured).
- F2 Ballast breaks (d): 2-2.3x over-throttle, F missed. Fixed by the demand-aware ballast of profile 0.1.1, see [rc-sim-v0.1.1-ballast](rc-sim-v0.1.1-ballast.md); the (d) rows above describe the always-on ballast of profile 0.1.
- F3 KPI-11 (a) procedure demands dGPU absent from device enumeration; the tool does not test it and `scope.drm` lists the dGPU node.

## Assumptions of the uncalibrated N250 profile (ADR-0018)
f_core = 0.5 and the 12 GiB RAM reserve are [HYPOTHESIS] until RC-SIM-CAL; N250 is the only CEO-fixed value. Quota throttling is burstier than a slow CPU (R-19); memory bandwidth/cache and iGPU memory are not modelled; no cpuset, so host processes can use CPUs 2-5 (hygiene check covers part); no clock cap (needs root, OQ-21). iGPU variables (ML-F1): vendor 0x8086 only; fallback "profile without iGPU" not needed.

## Reproduce
```
USN_WORK_DIR=<dir outside repo> uv run --project tools usn-rcsim check --kpi11 a,d   # repeat until hygiene-valid; exit 1 unless all pass
```
