---
id: rc-sim-v0.2-gang-ballast
evidence: ML-E4 (profile fidelity for multi-threaded loads, R-19; KPI-11 (a), (b), (d))
wp: RC-SIM ballast fix (follow-up of #416)
profile: rc-sim/0.2-uncalibrated; LC-0
host: dev PC (i9-10900K, 20 CPUs), measured on the host (M1-R2), no corpus
---

# RC-SIM phase-locked ballast (rc-sim/0.2)

## 1. Experiment declaration (ADR-0013; committed before the first counted run)

| Field | Content |
|---|---|
| Capability | ML-C19 (RC-SIM usable for multi-threaded product loads: SP-K8, LC-1); R-19 |
| Hypothesis | Replacing CPUQuota plus the demand-sampled SCHED_IDLE ballast by one spinner per product CPU that occupies the same 5 ms of every 10 ms on all four CPUs (sibling cgroup, higher cpu.weight) slows every product thread to f_core, independent of thread count and of thread synchronisation |
| Metrics, decision rule | All on host-valid runs. D1: KPI-11 (d) single-thread and 4-thread kernel slowdown in [1.6, 2.5]. D2: B-CAL v0 workload (`bcal-v0.toml` definition, run with the ballast) `inference_wall_s` mean within [0.8, 1.25] x the quota-only time (B-CAL v0.1, same session). D3: CV of D2 over 5 runs <= 5 %. D4: KPI-11 (a) all checks pass. D5: no spurious `EINTR` from `epoll_wait` or a socket receive with timeout. Adopt only if D1-D5 pass |
| Timebox | until 2026-12-05 08:00 CET; at most one parameter iteration (cgroup weights) |
| Fallback | Keep profile 0.1.1 and set the rule: multi-threaded loads run with `--no-ballast`, single-thread-bound loads with the ballast; record in ADR-0018 and R-19 |

Rejected before the counted runs (exploratory, busy host, not evidence of timing): duty-cycling the whole product with `cgroup.freeze` (5 of 10 ms) slows all thread counts alike, but breaks D5: a probe got `EINTR` from 20/20 `epoll_wait` and 20/20 receive-with-timeout calls of 50 ms (0/20 under the quota alone and under the spinner prototype).

## 2. Counting rules (committed before the first counted run)

- Attempts run one after another on the host (M1-R2) under the host-wide RC-SIM lock. An attempt starts after a 20 s sample of host CPU use below 8 % (admission only, not a validity criterion). No process of another job or of the desktop is changed.
- D1, D4: the first `usn-rcsim check --kpi11 a,d` whose (d) runs are all valid with unscoped reference time <= 2.3 s (at most 5 attempts; every attempt listed).
- D2, D3: B-CAL attempts alternate between B (the `bcal/0.1` songs, model and decode settings with the ballast) and Q (`usn-rcsim bcal --version v0.1`, quota only). Counted: the first 5 valid attempts with exit 0 of each, in start order; every attempt is listed. Counted runs share definition, model file, song and transcript hashes. D2 = mean(B) / mean(Q) of `inference_wall_s`; D3 = CV of B (sample SD / mean).
- D5: one valid run of the probe (20 `epoll_wait` and 20 receive-with-timeout calls of 50 ms on idle descriptors, counting `EINTR`) with the ballast.
- An invalid run never counts. Prototype and earlier runs never count.
