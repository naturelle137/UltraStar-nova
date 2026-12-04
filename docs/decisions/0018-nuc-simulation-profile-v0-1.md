---
id: ADR-0018
title: NUC simulation profile RC-SIM v0.1 (rootless approximation on the dev PC)
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [ADR-0009, CEO-60, CEO-61, SYS-08..SYS-16, C-06, ML-C19, ML-F1, R-18, R-19, R-20, RC-SIM]
---

## Context
ADR-0009 requires measurements in a NUC simulation profile (cores, RAM, clock cap or quota, iGPU if available, no dGPU) and leaves the parameters to metrics/roadmap.

Dev-PC facts checked on 2026-11-29:
- The user systemd delegates the cgroup controllers cpu/io/memory/pids but not cpuset: CPUQuota and MemoryMax are enforced, AllowedCPUs is not.
- CPU frequency limits are root-only.
- The UHD 630 is enabled (PCI 00:02.0, /dev/dri/renderD128, vendor 0x8086).
- Topology: physical cores 0–9, SMT siblings 10–19.

The NUC SKU RNUC14MLK2500002 is not in published listings. The CEO fixed the reference CPU as Intel N250 (4C/4T E-cores, up to 3.8 GHz, 6 W; as in the NUC 14 Essential RNUC14MNK2500002).

## Decision
Reference CPU: Intel N250 [DECISION CEO]; no owner check on the device is requested.

Define RC-SIM v0.1 (uncalibrated) as in metrics.md §2.2:
- `taskset -c 2-5` (4 physical cores, no SMT).
- `systemd-run --user --scope` with CPUQuota = 4 × f_core × 100 % (f_core = 0.5 → 200 %) and CPUQuotaPeriodSec = 10 ms.
- MemoryMax = 12G and MemorySwapMax = 0 for the whole product.
- iGPU-only rendering; CPU-only compute by default; dGPU hidden.
- Ballast: 4 SCHED_IDLE busy-loop processes (one per CPU 2–5) inside the scope, with a harness-controlled duty. A quota alone does not slow a single thread until the group quota is exhausted; the ballast keeps the group over-subscribed so quota throttling hits every product thread. The harness samples the runnable product threads r (state R in /proc, ballast excluded, mean of the last 3 samples at 0.1 s) and sets the total ballast duty to max(0, `demand_target` − r) CPUs (`demand_target` = 3.8, profile stamp `rc-sim/0.1.2-uncalibrated`). A saturating product gets no ballast. Always-on ballast (one full spinner per CPU) over-throttled: it takes quota in every gap of the product (even at SCHED_IDLE) and the throttle windows then cost the product more than its quota share (single thread 3.5–6.1x, 4 threads 3.0–3.6x instead of 2x; evidence rc-sim-v0.1.1-ballast). `demand_target` was chosen by measurement (3.6 lies in F for 1 and 4 threads; 4.0 was measured only at 1 thread) and stays a calibration parameter. Effect measured in KPI-11 (d).
- Nested Gamescope 1080p60 for runtime loads; harness on CPUs 6–9.
- No exclusive measurement jobs. A run is valid if non-scope CPU use stays ≤ 10 % (host and CPUs 2–5 / 12–15); B-CAL runs (`usn-rcsim bcal`, KPI-11 (b)) need ≤ 3 % on both. Long exposures may be split across runs and scheduled overnight.
- Benchmark B-CAL v0 (strand-candidate inference plus CPU micro-benchmarks) until ML-C16 ≥ L1, then v1 (product pipeline). B-CAL v0 runs in the scope without the ballast (definition `bcal-v0.1`), in RC-SIM and in RC-SIM-CAL: its inference saturates the quota alone, while the ballast took about 90 % of the scope CPU from it, made it take 8–13x as long and spread its time beyond KPI-11 (b) (CV 6.3 %; without ballast 2.0 %; evidence rc-sim-v0.1-reproducibility). 
- B-CAL hygiene limit 3 % (`[hygiene] bcal_max_pct`): in 5 runs valid under 10 %, the two at 7.8–8.3 % host load (group 6.2–6.3 %) took about 10 % longer and more CPU time than the three at 0.5–1.0 % (group 0.4–1.3 %), giving a B-CAL v0 inference CV of 5.5 % against F 5 % (#420; cause [HYPOTHESIS]). 3 % admits the quiet-host runs seen so far (host ≤ 1.4 %, group ≤ 1.7 %) and rejects the slowed ones. It was chosen after seeing these runs, so none of them, and no run made before this limit was on `main`, counts for (b).
- Optional, non-blocking: a one-time owner sudo rule for a per-CPU scaling_max_freq cap on CPUs 2–5 (OQ-21).
- Guard (KPI-G33): strategic or irreversible redirects based on RC-SIM evidence (ML-A5 permanent, ML-A6 performance-class split, dropping ML-P5/P6) require RC-SIM-CAL done or an explicit CEO decision. The N250 decision alone does not satisfy the guard, because f_core and the RAM reserve stay uncalibrated.

All NUC-derived values except the CPU model are [HYPOTHESIS] until RC-SIM-CAL. Add an RC-SIM-STRESS variant (f_core × 0.8) as a sensitivity check while uncalibrated, run only when triggered. Add an RC-SIM-iGPU variant only next to CPU-only results. dGPU-accelerated accuracy runs on RC-DEV count only for reference-platform-executable variants. Calibration stays optional (ADR-0009) via owner script RC-SIM-CAL; it adjusts f_core and the RAM reserve.

## Alternatives considered
| Option | Why not |
|---|---|
| Clock cap via cpupower / scaling_max_freq | Needs root on the dev PC; would require an owner sudo rule; a quota gives comparable throughput approximation without it. |
| A VM with 4 vCPUs and 12 GB | Heavier, distorts audio/GPU access, still no clock cap; harder for agents to automate. |
| Wait for the owner to confirm the NUC spec before defining the profile | Would block ML-C19/ML-T1, contradicting CEO-61 and ADR-0009 (the CPU model suffices). |
| AllowedCPUs in the scope | Not enforced without cpuset delegation (checked). |
| Quota without ballast | Single threads would run at full dev-PC speed while the group quota is not exhausted, so single-thread work would be optimistic. |
| Passive thread waiting in B-CAL, keeping the ballast (`OMP_WAIT_POLICY=PASSIVE`) | Measured: slower and with a larger ballast share; the inference's own CPU time barely depends on it. |
| Static ballast (one full spinner per CPU, or a fixed count) | Measured: 3.5–6.1x for one thread, 3.0–3.6x for four threads. A count that fits one thread (about 2.5 spinners) overshoots at four threads (2.7x) because the spinners steal quota in the product's gaps; no static count fits 1 and 4 threads together. |
| Leave 10 % and record KPI-11 (b) as not establishable on a shared dev PC (ML-F1) | Would keep ML-C19 at L1 and block every L4 credit (ML-D01) while quiet-host runs are obtainable without locking the dev PC. |
| 3 % for all runs | Would invalidate and repeat far more measured runs; the measured need is B-CAL reproducibility only. |
| Exclusive measurement jobs | Would lock the dev PC for agent work; the measured hygiene criterion suffices. |

## Consequences
Known fidelity limits (R-19):
- Quota throttling makes real-time behaviour burstier than a slow CPU would, which can produce pessimistic dropout results.
- Single-thread speed depends on the ballast. The ballast follows the product's runnable-thread count with 0.1 s latency, so bursty or short-lived (< 0.3 s) parallelism is throttled with the previous demand estimate; product threads that are idle part of the time still lose quota to the ballast in their gaps; 2-thread loads were measured only exploratorily (1.7–1.8x at demand_target 3.6, under F's centre 2.0 but inside F); 3-thread loads were not measured.
- Multi-threaded loads with fine-grained synchronisation (the B-CAL inference) are badly distorted under ballast: far slower than 1/f_core and not reproducible. Their times under ballast are not decision-grade until the ballast mechanism is changed. B-CAL v0 therefore says nothing about the ballast, and its single-thread kernel runs unthrottled; single-thread fidelity stays with KPI-11 (d).
- KPI-11 (b) shows reproducibility for B-CAL runs under ≤ 3 % non-scope use only. Other measured runs stay valid up to 10 %, where the same CPU work was observed about 10 % slower: differences of that size between such runs are not evidence of an effect.
- B-CAL sessions need a quiet host and may take several attempts.
- Memory bandwidth and cache differences are not modelled.
- iGPU allocations are not charged to MemoryMax.
- Without cpuset, host processes may use CPUs 2–5; the hygiene check partly covers this. The NUC is N-series class: F3 budgets are much tighter than a dev-PC impression suggests (R-20). Revisit: after RC-SIM-CAL, or if KPI-11 shows the limits are not effective.
