---
id: ADR-0018
title: NUC simulation profile RC-SIM v0.2 (rootless approximation on the dev PC)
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

Define RC-SIM v0.2 (uncalibrated, stamp `rc-sim/0.2-uncalibrated`) as in metrics.md §2.2:
- `taskset -c 2-5` (4 physical cores, no SMT).
- `systemd-run --user --scope`; product CPU share = 4 × f_core × 100 % (f_core = 0.5 → 200 %), set by the ballast. Runs without ballast set it as CPUQuota with CPUQuotaPeriodSec = 10 ms.
- MemoryMax = 12G and MemorySwapMax = 0 for the whole product.
- iGPU-only rendering; CPU-only compute by default; dGPU hidden.
- Ballast (replaces the quota): one spinner per CPU 2–5 that uses 5 ms (1 − f_core) of CPU time from the start of every 10 ms period of a common clock grid, then sleeps. The scope is delegated and split into the cgroups `ctl`, `product` (cpu.weight 25) and `ballast` (10000); the spinners request a 0.1 ms EEVDF slice. Every product thread runs at f_core independent of thread count and of thread synchronisation, because all product CPUs are taken at about the same time. The budget is CPU time because a wall-clock window loses whatever delay a spinner meets on a busy CPU. A run whose ballast got less than 90 % of its nominal share (0.45 of the product CPUs at f_core 0.5) is invalid. Evidence rc-sim-v0.2-gang-ballast.
- Nested Gamescope 1080p60 for runtime loads; harness on CPUs 6–9.
- No exclusive measurement jobs. A run is valid if non-scope CPU use stays ≤ 10 % (host and CPUs 2–5 / 12–15); B-CAL runs (`usn-rcsim bcal`, KPI-11 (b)) need ≤ 3 % on both. Long exposures may be split across runs and scheduled overnight.
- Benchmark B-CAL v0 (strand-candidate inference plus CPU micro-benchmarks) until ML-C16 ≥ L1, then v1 (product pipeline). B-CAL v0 runs in the scope without the ballast (frozen definition `bcal-v0.1`, quota only), in RC-SIM and in RC-SIM-CAL: its 4-thread inference saturates the quota alone.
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
| Quota plus SCHED_IDLE ballast with a demand-sampled duty | Took about 90 % of the scope CPU from 4-thread inference: 8–13x as long as under the quota alone and irreproducible (evidence rc-sim-v0.1-reproducibility §4). |
| Duty-cycling the product with `cgroup.freeze` | Slows all thread counts alike, but every `epoll_wait` and receive with timeout returned `EINTR` (evidence rc-sim-v0.2-gang-ballast). |
| Ballast spinners busy for a wall-clock window | Starved on busy CPUs: 0.38 of the CPU under 4 threads with cgroup weight alone, 0.41 with the short slice (evidence rc-sim-v0.2-gang-ballast). |
| Static SCHED_IDLE ballast under a quota (one full spinner per CPU, or a fixed count) | Measured: 3.5–6.1x for one thread, 3.0–3.6x for four threads. A count that fits one thread (about 2.5 spinners) overshoots at four threads (2.7x) because the spinners steal quota in the product's gaps; no static count fits 1 and 4 threads together (evidence rc-sim-v0.1.1-ballast). |
| Leave 10 % and record KPI-11 (b) as not establishable on a shared dev PC (ML-F1) | Would keep ML-C19 at L1 and block every L4 credit (ML-D01) while quiet-host runs are obtainable without locking the dev PC. |
| 3 % for all runs | Would invalidate and repeat far more measured runs; the measured need is B-CAL reproducibility only. |
| Exclusive measurement jobs | Would lock the dev PC for agent work; the measured hygiene criterion suffices. |

## Consequences
Known fidelity limits (R-19):
- Throttling in 5 ms blocks (all 4 CPUs lose the same half of every 10 ms) makes real-time behaviour burstier than a slow CPU would, which can produce pessimistic dropout results. A single thread cannot use the other CPUs' budget: the product gets f_core per CPU, also when other product CPUs are idle.
- Product speed in ballast runs depends on the ballast: the ballast runs also while the product is idle (it uses about half of CPUs 2–5 for the whole run), and `cpu.stat` shows no quota throttling (`nr_throttled` 0), so a throttled-time share cannot be read from ballast runs. The spinners are phase-aligned only up to their wake-up delay on busy CPUs. Fidelity was shown with a SHA-256 kernel at 1 and 4 threads and with the B-CAL v0 inference; other thread counts and real-time loads were not measured.
- Host load inside the 10 % hygiene limit also slows ballast runs (B-CAL v0 workload under ballast: +6 % at 5.7 % non-scope host use; rc-sim-v0.2-gang-ballast).
- KPI-11 (b) shows reproducibility for B-CAL runs under ≤ 3 % non-scope use only. Other measured runs stay valid up to 10 %, where the same CPU work was observed about 10 % slower: differences of that size between such runs are not evidence of an effect.
- B-CAL sessions need a quiet host. HQ may pause other agent jobs for the session (CEO order 2026-12): at most 3 attempts or 30 min, whichever is longer; usable measurements are checked before jobs resume; the hygiene limits above stay as the validity test, never stricter.
- Memory bandwidth and cache differences are not modelled.
- iGPU allocations are not charged to MemoryMax.
- Without cpuset, host processes may use CPUs 2–5; the hygiene check partly covers this. The NUC is N-series class: F3 budgets are much tighter than a dev-PC impression suggests (R-20). Revisit: after RC-SIM-CAL, or if KPI-11 shows the limits are not effective.
