---
id: rc-sim-v0.2-gang-ballast
evidence: ML-E4 (profile fidelity for multi-threaded loads, R-19; KPI-11 (a), (b), (d))
wp: RC-SIM ballast fix (#429, follow-up of #416)
profile: rc-sim/0.2-uncalibrated; LC-0
host: dev PC (i9-10900K, 20 CPUs), measured on the host (M1-R2), no corpus
---

# RC-SIM phase-locked ballast (rc-sim/0.2)

## 1. Experiment declaration (ADR-0013; committed before the first counted run)

| Field | Content |
|---|---|
| Capability | ML-C19 (RC-SIM usable for multi-threaded product loads: SP-K8, LC-1); R-19 |
| Hypothesis | Replacing CPUQuota plus the demand-sampled SCHED_IDLE ballast by one spinner per product CPU that occupies the same 5 ms of every 10 ms on all four CPUs (sibling cgroup, higher cpu.weight, 0.1 ms EEVDF slice so that it preempts on wake-up) slows every product thread to f_core, independent of thread count and of thread synchronisation |
| Metrics, decision rule | All on host-valid runs. D1: KPI-11 (d) single-thread and 4-thread kernel slowdown in [1.6, 2.5]. D2: B-CAL v0 workload (`bcal-v0.1.toml` songs, model and decode settings, run with the ballast) `inference_wall_s` mean within [0.8, 1.25] x the quota-only time (B-CAL v0.1, same session). D3: CV of D2 over 5 runs <= 5 %. D4: KPI-11 (a) all checks pass. D5: no spurious `EINTR` from `epoll_wait` or a socket receive with timeout. Adopt only if D1-D5 pass |
| Timebox | iteration 1 until 2026-12-05 08:00 CET (ran out without decision-grade evidence, §3). One extension (cto class, GOV-DR16): iteration 2 until 2026-12-05 22:00 CET. No further iteration or extension |
| Fallback | Keep profile 0.1.2 and set the rule: multi-threaded loads run with `--no-ballast`, single-thread-bound loads with the ballast; record in ADR-0018 and R-19 |

Rejected before the counted runs (exploratory, busy host, not evidence of timing): duty-cycling the whole product with `cgroup.freeze` (5 of 10 ms) slows all thread counts alike, but breaks D5: a probe got `EINTR` from 20/20 `epoll_wait` and 20/20 receive-with-timeout calls of 50 ms (0/20 under the quota alone and under the spinner prototype).

## 2. Counting rules of iteration 2 (committed before its first counted run)

- Attempts run one after another on the host (M1-R2) under the host-wide RC-SIM lock, only through `usn-rcsim`. An attempt starts after a 20 s sample of host CPU use below 8 % (below 2.5 % for Q, whose limit is 3 %; admission only, not a validity criterion). No process of another job or of the desktop is changed.
- D1, D4: the first `usn-rcsim check --kpi11 a,d` whose (d) runs are all valid with unscoped reference time <= 2.3 s (at most 8 attempts; every attempt listed).
- D2, D3: B-CAL attempts alternate between B (the `bcal/0.1` songs, model and decode settings with the ballast) and Q (`usn-rcsim bcal --version v0.1`, quota only). Counted: the first 5 valid attempts with exit 0 of each, in start order; every attempt is listed (at most 14 each). Counted runs share definition, model file, song and transcript hashes. D2 = mean(B) / mean(Q) of `inference_wall_s`; D3 = CV of B (sample SD / mean).
- D5: one valid run of `tools/tests/eintr_probe.py` with the ballast.
- Three attempts of one kind that pass host hygiene but are invalid because the ballast got less than `min_share` fail the iteration.
- An invalid run never counts. Exploratory and iteration 1 runs never count.

## 3. Iteration 1 (2026-12-04, no slice setting): negative result

Spinners with `cpu.weight` alone. Five `check` attempts; every 4-thread (d) run with ballast was invalid because the ballast got 0.38 of the product CPUs (nominal 0.5, `min_share` 0.45), also at 0.7-0.8 % non-scope host load (1-thread runs: 0.46). Cause `[HYPOTHESIS]`: a waking spinner waits for the running product thread's EEVDF slice despite its weight. No D1-D5 verdict.

| Run id suffix (`chk-d-*-ballast-`) | 20261204T180600 | 180646 | 180805 | 183322 | 183409 |
|---|---|---|---|---|---|
| 4 threads: ballast share / kernel s | 0.379 / 3.49 | 0.389 / 4.02 | 0.384 / 3.54 | 0.381 / 3.46 | 0.381 / 3.52 |
| 1 thread: ballast share / kernel s | 0.464 / 3.43 | 0.460 / 3.82 | 0.463 / 3.40 | 0.462 / 3.38 | 0.463 / 3.37 |
| 4 threads: non-scope host / group % | 0.8 / 0.3 | 40.7 / 12.3 | 8.8 / 0.3 | 6.4 / 0.2 | 0.7 / 0.4 |
