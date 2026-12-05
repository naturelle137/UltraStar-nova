---
id: rc-sim-v0.2-gang-ballast
evidence: ML-E4 (profile fidelity for multi-threaded loads, R-19; KPI-11 (a), (b), (d))
wp: RC-SIM ballast fix (#429, follow-up of #416)
profile: rc-sim/0.2-uncalibrated (counted session: tool commit 33db2c3, rcsim-v0.2.toml sha256 prefix 071a020ba83707e7); LC-0
kpis: KPI-11 (a), (d); metrics.md 0.12
workload: bcal/0.1 definition sha256 prefix 94dce020c2edf4a4 (model whisper-base-ct2 revision ebe41f70d5b6, faster-whisper 1.2.1, av 16.1.0, songs FSS-02/04/05, 4 threads), CPython 3.13.18
host: dev PC (i9-10900K, 20 CPUs), measured on the host (M1-R2), no corpus
---

# RC-SIM phase-locked ballast (rc-sim/0.2)

## Verdict (2026-12-05): experiment B passes D1-D5; profile `rc-sim/0.2-uncalibrated` adopted (ADR-0018)

| Rule | Result | Limit |
|---|---|---|
| D1 slowdown, 1 / 4 threads | **2.05 / 2.04** (pass) | [1.6, 2.5] |
| D2 B-CAL v0 `inference_wall_s`, ballast / quota only | **1.04** (39.80 s / 38.25 s; pass) | [0.8, 1.25] |
| D3 CV of the ballast runs | **3.71 %** (quota only 1.91 %; pass) | <= 5 % |
| D4 KPI-11 (a) | all five sub-checks pass | all pass |
| D5 spurious `EINTR` | 0 of 20 `epoll_wait`, 0 of 20 receive (pass) | none |

Under the replaced SCHED_IDLE ballast the same inference took 8-13x its quota-only time ([rc-sim-v0.1-reproducibility](rc-sim-v0.1-reproducibility.md) §4). No maturity level is credited or changed here. KPI-11 (b) passed under profile 0.1.2 with B-CAL v0.1 ([rc-sim-v0.1-reproducibility](rc-sim-v0.1-reproducibility.md) §8), which runs without ballast; that quota-only path is unchanged in 0.2. Re-evidence of ML-C19 L2 under 0.2: §8.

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

## 4. Iteration 2 (2026-12-05, 0.1 ms slice, wall-clock window): negative result, experiment A stopped

Rules of §2. Three attempts passed host hygiene and were invalid because the ballast was starved under 4 threads (1, 2, 4): the iteration fails. No D2, D3 or D5 attempt.

| `check` attempt (`chk-d-*-ballast-20261205T`) | 104107 | 104635 | 104805 | 105717 |
|---|---|---|---|---|
| 4 threads: ballast share / slowdown | 0.407 / 1.70 | 0.407 / 1.72 | 0.407 / 1.56 | 0.407 / 1.74 |
| 4 threads: host / group %, hygiene | 0.6 / 0.2 ok | 5.9 / 0.3 ok | 13.1 / 4.8 fail | 9.4 / 1.7 ok |
| 1 thread: ballast share / slowdown | 0.467 / 1.63 | 0.468 / 1.68 | 0.445 / 1.69 | 0.467 / 1.68 |
| (a) CPU quota, % of 200 expected | 232 | 234 | 230 | 235 |

The slice setting moved the 4-thread share from 0.38 to 0.41 only. A spinner whose busy time is a wall-clock window loses whatever delay it meets on a busy CPU.

## 5. Experiment B declaration (ADR-0013 redirect to the next alternative; committed before its first counted run)

| Field | Content |
|---|---|
| Capability | as §1 |
| Hypothesis | A spinner whose budget is CPU time (from each period start until it has used 5 ms of CPU, instead of until 5 ms of wall time passed) gets 0.5 of every product CPU independent of the product's thread count, and slows 1- and multi-threaded loads to f_core |
| Metrics, decision rule | D1-D5 of §1, unchanged. Adopt only if D1-D5 pass |
| Timebox | until 2026-12-05 22:00 CET (the end of the §1 extension; nothing added). One iteration |
| Fallback | as §1 |
| Counting rules | §2, with new attempt numbering; only runs of this mechanism started after this commit count |

Exploratory, not counted (one run each, `w7709-xb-*`): ballast share 0.501 at 1 and 4 threads; kernel 4.12 s (1 thread) and 4.27 s (4 threads) against an unscoped reference of about 2.1 s.

## 6. Experiment B, counted session (2026-12-05, all counted-session attempts)

Times UTC. Run records under `USN_WORK_DIR/runs/`. Every attempt exit 0, no violation, affinity [2, 3, 4, 5], no OOM kill.

### 6.1 D1, D4: `check --kpi11 a,d`

| Attempt | `chk-*-20261205T` | Counted | Why |
|---|---|---|---|
| 1 | 110219 / 110227 | no | (d) runs invalid on host hygiene (up to 38 % host); t_ref 3.09 s |
| 2 | 110353 / 110401 | yes | all (d) runs valid, t_ref 2.03 / 2.09 s |

| (d), attempt 2 | t_ref s | with ballast s (slowdown) | without ballast s (slowdown) |
|---|---|---|---|
| 1 thread | 2.033 | 4.164 (2.05) | 2.024 (1.00) |
| 4 threads | 2.086 | 4.263 (2.04) | 4.228 (2.03) |

(a), attempt 2: PID in scope ok; product CPU 194.3 % of 200 %; affinity ok; dGPU absent / iGPU present ok; OOM: scope killed (`Result=oom-kill`) at peak 11.61 GiB.

### 6.2 D2, D3: B-CAL v0 workload, B (ballast) and Q (quota only)

Product CPU % = (scope CPU time - ballast CPU time) / product wall time.

| Run id | created | counted | host % | group % | inference_wall_s | kernel 1t s | kernel 4t s | ballast share | product CPU % |
|---|---|---|---|---|---|---|---|---|---|
| `w7709b-B-01` | 11:12:54 | yes | 0.45 | 0.37 | 38.80 | 4.09 | 4.23 | 0.501 | 160.6 |
| `w7709b-Q-01` | 11:16:19 | yes | 1.19 | 2.05 | 38.21 | 2.00 | 4.24 | - | 177.2 |
| `w7709b-B-02` | 11:19:35 | yes | 0.68 | 0.60 | 38.75 | 4.09 | 4.36 | 0.501 | 160.7 |
| `w7709b-Q-02` | 11:27:19 | yes | 1.09 | 1.69 | 37.79 | 2.01 | 4.36 | - | 177.4 |
| `w7709b-B-03` | 11:29:35 | yes | 3.35 | 0.40 | 40.41 | 4.05 | 4.17 | 0.501 | 161.7 |
| `w7709b-Q-03` | 12:36:27 | no (host hygiene, limit 3 %) | 5.32 | 1.69 | 38.39 | 2.08 | 4.58 | - | 173.6 |
| `w7709b-B-04` | 12:39:42 | yes | 3.48 | 1.16 | 38.91 | 4.15 | 4.19 | 0.501 | 160.5 |
| `w7709b-Q-04` | 12:41:25 | yes | 0.95 | 1.41 | 37.80 | 2.02 | 4.24 | - | 174.7 |
| `w7709b-B-05` | 12:43:16 | yes | 5.73 | 0.82 | 42.14 | 4.13 | 4.20 | 0.501 | 161.3 |
| `w7709b-Q-05` | 12:46:18 | yes | 2.76 | 1.76 | 37.92 | 2.01 | 4.40 | - | 176.7 |
| `w7709b-Q-06` | 12:51:45 | yes | 0.92 | 1.49 | 39.52 | 2.00 | 4.39 | - | 174.8 |

Counted runs share definition, model file, song and transcript hashes (one distinct set).

| Timing (5 counted each) | B mean s (CV) | Q mean s (CV) | B / Q (slowdown against quota alone) |
|---|---|---|---|
| `inference_wall_s` | 39.80 (3.71 %) | 38.25 (1.91 %) | 1.04 |
| 1-thread kernel | 4.10 (0.95 %) | 2.01 (0.49 %) | 2.04 |
| 4-thread kernel | 4.23 (1.77 %) | 4.33 (1.81 %) | 0.98 |
| FSS-02 / FSS-04 / FSS-05 | 12.44 / 15.92 / 11.44 (1.4 / 4.5 / 5.8 %) | 12.01 / 15.36 / 10.87 (0.9 / 3.1 / 2.5 %) | 1.04 / 1.04 / 1.05 |

### 6.3 D5

`w7709b-d5-01` (11:06:51, valid, host 0.4 %, ballast share 0.501): `epoll_wait_eintr` 0 of 20, `recv_eintr` 0 of 20.

## 7. Limits

- Shown for the SHA-256 kernel at 1 and 4 threads and for the B-CAL v0 inference; 2 and 3 threads, real-time loads (TL-K5) and the game were not measured.
- B uses the `bcal/0.1` workload with the ballast; it is not a KPI-11 (b) run (that definition runs without ballast).
- Host load inside the 10 % limit still matters: B-05 (5.7 %) was 6 % slower than the mean of the other four B runs.
- Ballast runs show no quota throttling in `cpu.stat`; the ballast also runs while the product is idle.
- The code after the counted session differs from commit 33db2c3 in the form of the starvation limit only (`min_fill` x (1 - f_core) instead of the constant 0.45; equal at f_core 0.5).

## 8. ML-C19 L2 under profile 0.2 (M1 exit, 2026-12-05; metrics.md 0.12, KPI-11 v5)

Assessment of the stored records of §6; no new runs.

| KPI-11 | Records | Result | F |
|---|---|---|---|
| (a) | `chk-a-*-20261205T110353` (§6.1) | all sub-checks pass | all pass |
| (b) | the five counted quota-only B-CAL v0.1 runs `w7709b-Q-01`, `-02`, `-04`, `-05`, `-06` (§6.2): profile 0.2, no ballast, each valid under the 3 % limit, one definition, model, song and transcript hash set; tool commit 33db2c3 | CV `inference_wall_s` 1.91 %, 1-thread kernel 0.49 %, 4-thread kernel 1.81 %: **pass** | CV <= 5 % |
| (c) | profile `rc-sim/0.2-uncalibrated` | recorded | — |
| (d) | `chk-d-*-20261205T110401` (§6.1) | slowdown 2.05 (1 thread), 2.04 (4 threads): **pass** | [1.6, 2.5] |

ML-C19 L2 holds under profile 0.2. (e) follows ML-C18 >= L1.
