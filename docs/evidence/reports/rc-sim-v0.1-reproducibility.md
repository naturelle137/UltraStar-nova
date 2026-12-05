---
id: rc-sim-v0.1-reproducibility
evidence: ML-E4 (profile reproducibility, KPI-11 (a), (b), (d)); KPI-11 F (a), (b), (d) pass in the credit session (§8)
wp: WP-M1-27 (DR-EX01 part 2), #416, #420
kpis: KPI-11 v4 (metrics.md 0.11) in §8; §2-§5 under KPI-11 v2 (metrics.md 0.7), §6-§7 under v3 or before it reached main; split and gate list n/a
profile: rc-sim/0.1.2-uncalibrated (§8; tools/src/usn/rcsim-v0.1.toml sha256 prefix 93b7096e00e9cb2a), rc-sim/0.1.1-uncalibrated (§2-§7); LC-0
workload: bcal/0.1 (definition sha256 prefix 94dce020c2edf4a4; no ballast; model whisper-base-ct2 revision ebe41f70d5b6; faster-whisper 1.2.1, av 16.1.0; songs FSS-02/04/05; seed 0; 4 threads). Sessions 1-2: bcal/0 (prefix 1938af0ad5039a7a; the same with ballast)
tool: usn-rcsim with tool code of main 816ecc4 (session 5, run at c700747); 95109c9 (session 4, run at fd2d55b); 322e8d7 (session 3); 3d064b0 (session 2, includes the #384 fix); 94fff27 (session 1)
host: dev PC (i9-10900K, 20 CPUs), CPython 3.13.18, measured on the host (M1-R2), 2026-12-04 and 2026-12-05, no corpus
---

# RC-SIM reproducibility with B-CAL v0: KPI-11 (b)

## Verdict

Judged under KPI-11 v4: session 5 (§8). Sections 2-7 are earlier sessions and diagnostics; none of their runs counts for it.

| Item | Result |
|---|---|
| KPI-11 (a) | **pass**: counted `check` and the 5 counted B-CAL runs |
| KPI-11 (b) CV <= 5 % | **pass**: `inference_wall_s` CV **0.68 %**; 1-thread kernel 0.49 %, 4-thread kernel 2.56 % (5 counted runs, 5 attempts) |
| KPI-11 (c) | profile version and `uncalibrated` stamp on every record |
| KPI-11 (d) | **pass**: single-thread slowdown with ballast 1.91, 4 threads 2.17, F [1.6, 2.5] |
| KPI-11 (e) | follows once ML-C18 >= L1 (not measured here) |
| ML-C19 | **L2 proposed** (maturity-levels.md §4); evidence for AC-T1 row 2 |
| Limitation | (b) holds for B-CAL runs under <= 3 % non-scope use only. It does not cover multi-threaded loads under the ballast of profiles 0.1.x (§4); profile 0.2 replaces that ballast ([rc-sim-v0.2-gang-ballast](rc-sim-v0.2-gang-ballast.md)). All NUC-derived values except the CPU model are uncalibrated assumptions (metrics.md §2.2, ADR-0018) |

ADR-0013: the one tuning round (passive thread waiting, §4) did not remove the cause of the §2 failure; the follow-up B-CAL change of ADR-0018 (cto class, GOV-DR12) removed it. The host-load failure of §7 led to the B-CAL hygiene limit of 3 % (#420, ADR-0018).

## 1. Counting rules (committed before the first measured run of session 2)

- Session 2 uses a `usn-rcsim` checkout with the [#384](https://github.com/naturelle137/UltraStar-nova/issues/384) fix: the validity verdict and host figure of the record are used as written; no correction is applied. Session 1 records predate the fix and cannot count.
- Attempts run one after another on the host (M1-R2) in an HQ quiet-host window (new agent jobs held; running ones continue; no process of another job or of the desktop is changed). An attempt starts after a 20 s sample of host CPU use below 8 % (admission only, not a validity criterion). No attempt starts after 2026-12-04 14:20 CET.
- Order: first `usn-rcsim check --kpi11 a,d` (at most 3 attempts), then B-CAL v0.
- Counted B-CAL: the first 5 session 2 attempts in start order whose record is valid (scope report, no violation, host hygiene ok) with exit 0. Every attempt is listed.
- CV = sample SD (n - 1) / mean. KPI-11 (b) passes only if CV is within F for all three B-CAL timings used by RC-SIM-CAL (metrics.md §2.3): `inference_wall_s`, 1-thread kernel, 4-thread kernel. Per-song times are reported only.
- The 5 counted runs must share definition hash, model file hashes, song hashes and transcript hashes.
- (a) in the counted runs: no violation, affinity as profiled, CPU time / product wall <= quota + 5 %, no OOM kill; plus one counted `check`, whose (a) sub-checks all pass on valid runs (OOM sub-check: hygiene recorded, not required).
- (d): the first `check` whose (d) runs are all valid with unscoped reference time <= 2.3 s, judged against F (not the tool tolerance). The counted `check` for (a) and for (d) is the first one meeting the respective rule.

## 2. B-CAL v0 attempts of session 2 (all of them; with ballast)

Limit: host and group non-scope use <= 10 %. CPU % = scope CPU time / product wall time (quota 200 %). All attempts: exit 0, no violation, affinity [2, 3, 4, 5], no OOM kill.

| Run id | created (UTC) | counted | host % | group % | inference_wall_s | kernel 1t s | kernel 4t s | CPU % | scope CPU s | peak GiB |
|---|---|---|---|---|---|---|---|---|---|---|
| `wp27b-bcal-v0-01` | 12:33:43 | yes | 3.65 | 1.81 | 309.6 | 3.60 | 4.26 | 197.1 | 629 | 0.67 |
| `wp27b-bcal-v0-02` | 12:38:21 | no (host hygiene) | 16.05 | 12.53 | 248.0 | 3.78 | 4.30 | 188.2 | 485 | 0.54 |
| `wp27b-bcal-v0-03` | 12:44:15 | yes | 1.03 | 0.16 | 323.6 | 3.60 | 4.31 | 198.2 | 660 | 0.55 |
| `wp27b-bcal-v0-04` | 12:49:32 | yes | 0.51 | 0.61 | 287.4 | 3.70 | 4.24 | 198.0 | 588 | 0.55 |
| `wp27b-bcal-v0-05` | 12:55:43 | yes | 1.45 | 1.71 | 340.4 | 3.64 | 4.22 | 197.9 | 692 | 0.54 |
| `wp27b-bcal-v0-06` | 13:01:37 | yes | 0.13 | 0.0 | 324.7 | 3.52 | 4.28 | 198.1 | 661 | 0.55 |

Counted runs share definition, model file, song and transcript hashes (one distinct set); attempt 02 (invalid) gave the same transcript hashes.

| Timing (5 counted runs) | mean s | sample SD s | CV | F (<= 5 %) |
|---|---|---|---|---|
| `inference_wall_s` (judged) | 317.15 | 19.87 | 6.27 % | fail |
| 1-thread kernel (judged) | 3.613 | 0.069 | 1.90 % | pass |
| 4-thread kernel (judged) | 4.263 | 0.037 | 0.86 % | pass |
| FSS-02 / FSS-04 / FSS-05 (reported) | 91.2 / 141.1 / 84.9 | 10.5 / 13.3 / 9.9 | 11.5 / 9.4 / 11.7 % | n/a |
| scope CPU time (reported) | 646.0 (CPU s) | 39.3 | 6.09 % | n/a |

## 3. KPI-11 (a) and (d): `check --kpi11 a,d`

Counted for (d): attempt 1 (first with all (d) runs valid and t_ref <= 2.3 s). Counted for (a): attempt 2; it also meets the (d) rule. Attempt 1 does not count for (a): `aff` and `gpu` runs invalid on host hygiene (12.0 %, 11.5 % host).

| (a) sub-check | attempt 2 (counted) | run id |
|---|---|---|
| PID in scope | ok, 0 violations | `chk-a-pid-20261204T122736` |
| CPU quota | ok, 201.2 % of 200 % | `chk-a-cpu-20261204T122736` |
| Affinity | ok, CPUs 2-5 | `chk-a-aff-20261204T122736` |
| dGPU absent / iGPU present | ok, Vulkan enumerates only the integrated Intel GPU | `chk-a-gpu-20261204T122736` |
| OOM kill at MemoryMax | ok, scope killed at peak 11.94 GiB (hygiene recorded: ok) | `chk-a-oom-20261204T122736` |

Attempt 1 run ids: `chk-a-pid-20261204T122609`, `chk-a-cpu-20261204T122609`, `chk-a-aff-20261204T122609`, `chk-a-gpu-20261204T122609`, `chk-a-oom-20261204T122609`.

In the counted B-CAL runs (a) holds too: CPU % 197.1-198.2 (<= 210), affinity as profiled, no violation, no OOM kill.

| (d) | t_ref s | slowdown with ballast | without ballast | run ids (ballast; no ballast) |
|---|---|---|---|---|
| attempt 1 (counted), 1 thread | 2.123 | **1.90** | 1.01 | `chk-d-single_thread-ballast-20261204T122616`; `chk-d-single_thread-no_ballast-20261204T122616` |
| attempt 1 (counted), 4 threads | 2.109 | 2.02 | 1.99 | `chk-d-multi_thread-ballast-20261204T122616`; `chk-d-multi_thread-no_ballast-20261204T122616` |
| attempt 2, 1 thread | 2.108 | 1.84 | 0.97 | `chk-d-single_thread-ballast-20261204T122744`; `chk-d-single_thread-no_ballast-20261204T122744` |
| attempt 2, 4 threads | 2.107 | 2.05 | 2.02 | `chk-d-multi_thread-ballast-20261204T122744`; `chk-d-multi_thread-no_ballast-20261204T122744` |

## 4. Why B-CAL v0 failed (b): the ballast takes the quota

Tuning round (hypothesis: the inference runtime's threads wait actively while the quota throttles them): `OMP_WAIT_POLICY=PASSIVE` (libgomp spin count 300000 -> 0, read with `OMP_DISPLAY_ENV=VERBOSE`) on B-CAL v0. **Rejected.** Diagnostic runs, not counted for (b):

| Run id | ballast | waiting | host valid | host % / group % | inference_wall_s | scope CPU s |
|---|---|---|---|---|---|---|
| `diag416-passive-01` | yes | passive | yes | 7.4 / 6.58 | 425.7 | 850 |
| `diag416-passive-02` | yes | passive | no | 66.33 / 60.2 | 162.6 | 234 |

Decomposition on one song (FSS-02), same model and decode settings, a script outside the repository that also reads the process CPU time of the transcription; the four variants ran interleaved. Rows list the hygiene-valid runs.

| Variant | run ids | transcription wall s | process CPU s (transcription) | scope CPU s |
|---|---|---|---|---|
| ballast, default waiting | `diag416-1500-active-2` | 95.5 | 22.2 | 191.7 |
| ballast, passive | `diag416-1500-passive-1`, `-passive-2` | 146.5, 153.8 | 21.3, 21.2 | 292.5, 306.3 |
| no ballast, default | `diag416-1500-active-nob-1`, `-active-nob-2` | 12.1, 12.4 | 21.9, 22.0 | 23.4, 23.6 |
| no ballast, passive | `diag416-1500-passive-nob-1`, `-passive-nob-2` | 11.5, 11.5 | 21.0, 21.0 | 21.8, 21.9 |

- The inference itself needs a steady 21-22 CPU s on a quiet host. With ballast, the rest of the scope CPU (about 88-93 %) is not inference; without ballast, the scope holds nothing else of weight.
- With ballast the song takes 8-13x as long as without. Without ballast the inference is already held at the quota (about 1.9 of 2 CPUs; throttled in most periods), the slowdown f_core intends.
- The ballast sampler saw 1.4-1.6 runnable product threads with ballast and 2.3-2.6 without, so it adds ballast to a load that saturates the quota alone `[HYPOTHESIS]` on the feedback: a throttled or ballast-delayed thread leaves its team partners waiting, they leave state R, and the ballast duty rises. Passive waiting makes them leave sooner and made the run slower.
- On a busy host the SCHED_IDLE ballast gets less CPU and the same work finishes faster (invalid runs `diag416-passive-02`, `diag416-1500-passive-0`: 162.6 s, 47.4 s). Consumed CPU time and wall time therefore follow ballast scheduling, not the workload.
- The CPU-bound kernels do not show this: the 4-thread kernel takes the same time with and without ballast (§3 (d)).

## 5. Session 1 (2026-12-04 01:58-03:20 CET): no counted run

Records written without the [#384](https://github.com/naturelle137/UltraStar-nova/issues/384) fix: reported host figures are lower bounds ([re-check rule](README.md#rc-sim-records-with-double-subtracted-scope-cpu)). All 8 attempts are invalid (group non-scope > 10 %), exit 0, with identical transcript hashes.

| Run id | host % reported | group % | inference_wall_s | kernel 1t s | kernel 4t s |
|---|---|---|---|---|---|
| `wp27-bcal-v0-01` | 8.33 | 20.29 | 240.2 | 3.73 | 5.27 |
| `wp27-bcal-v0-02` | 0.0 | 12.47 | 321.2 | 3.28 | 5.17 |
| `wp27-bcal-v0-03` | 0.0 | 12.3 | 306.4 | 3.92 | 4.90 |
| `wp27-bcal-v0-04` | 0.0 | 12.7 | 303.7 | 3.33 | 5.10 |
| `wp27-bcal-v0-05` | 0.0 | 12.11 | 335.5 | 3.99 | 5.38 |
| `wp27-bcal-v0-06` | 0.0 | 12.44 | 285.8 | 4.05 | 5.42 |
| `wp27-bcal-v0-07` | 0.0 | 12.9 | 335.4 | 3.71 | 5.03 |
| `wp27-bcal-v0-08` | 19.76 | 26.85 | 199.0 | 3.62 | 5.24 |

`check` runs of session 1 (not countable): `chk-a-aff-20261204T012104`, `chk-a-aff-20261204T021416`, `chk-a-cpu-20261204T012104`, `chk-a-cpu-20261204T021416`, `chk-a-gpu-20261204T012104`, `chk-a-gpu-20261204T021416`, `chk-a-oom-20261204T012104`, `chk-a-oom-20261204T021416`, `chk-a-pid-20261204T012104`, `chk-a-pid-20261204T021416`, `chk-d-multi_thread-ballast-20261204T010910`, `chk-d-multi_thread-ballast-20261204T013258`, `chk-d-multi_thread-no_ballast-20261204T010910`, `chk-d-multi_thread-no_ballast-20261204T013258`, `chk-d-single_thread-ballast-20261204T010910`, `chk-d-single_thread-ballast-20261204T013258`, `chk-d-single_thread-no_ballast-20261204T010910`, `chk-d-single_thread-no_ballast-20261204T013258`.

## 6. Session 3: B-CAL v0.1 (15:56-16:05 CET)

### Counting rules (committed in 8254446, before the first counted run)

- Workload `bcal/0.1` (`tools/src/usn/bcal-v0.1.toml`): B-CAL v0 without the RC-SIM ballast; profile parameters unchanged.
- Attempts run one after another on the host (M1-R2). An attempt starts after a 20 s sample of host CPU use below 8 % (admission only). No process of another job or of the desktop is changed.
- Counted: the first 5 attempts in start order with a valid record (scope report, no violation, host hygiene ok) and exit 0. Every attempt is listed.
- CV and judged timings as in §1; the 5 counted runs must share definition, model file, song and transcript hashes.
- (a) in the counted runs as in §1. One counted `check --kpi11 a,d` is not repeated: the profile is unchanged since §3.

### Runs (all attempts)

All 5: valid, exit 0, no violation, no ballast process, affinity [2, 3, 4, 5], no OOM kill, peak 0.54 GiB.

| Run id | created (UTC) | host % | group % | inference_wall_s | kernel 1t s | kernel 4t s | CPU % | scope CPU s |
|---|---|---|---|---|---|---|---|---|
| `wp416-bcal-v01-01` | 14:57:06 | 1.18 | 1.51 | 37.8 | 2.04 | 4.36 | 177.7 | 80.7 |
| `wp416-bcal-v01-02` | 14:58:13 | 0.75 | 0.88 | 38.5 | 2.00 | 4.18 | 175.5 | 80.6 |
| `wp416-bcal-v01-03` | 14:59:17 | 1.07 | 1.58 | 37.1 | 1.99 | 4.26 | 177.9 | 78.9 |
| `wp416-bcal-v01-04` | 15:00:23 | 1.38 | 1.67 | 37.4 | 2.09 | 4.30 | 176.2 | 79.0 |
| `wp416-bcal-v01-05` | 15:04:36 | 1.02 | 0.95 | 38.9 | 2.01 | 4.32 | 175.6 | 81.4 |

The counted runs share one set of definition, model file, song and transcript hashes; the transcript hashes equal those of sessions 1 and 2.

| Timing (5 counted runs) | mean s | sample SD s | CV | F (<= 5 %) |
|---|---|---|---|---|
| `inference_wall_s` (judged) | 37.94 | 0.76 | 2.00 % | pass |
| 1-thread kernel (judged) | 2.026 | 0.038 | 1.90 % | pass |
| 4-thread kernel (judged) | 4.284 | 0.066 | 1.54 % | pass |
| FSS-02 / FSS-04 / FSS-05 (reported) | 12.0 / 15.1 / 10.8 | 0.31 / 0.25 / 0.36 | 2.6 / 1.7 / 3.3 % | n/a |
| scope CPU time (reported) | 80.1 (CPU s) | 1.1 | 1.42 % | n/a |

Without ballast the 1-thread kernel runs at dev-PC speed (compare §3 (d)); in RC-SIM-CAL its ratio is informative only, c uses `inference_wall_s`.

## 7. Session 4: credit runs for ML-C19 L2

### Counting rules (committed before the first run of session 4)

- Purpose: judged evidence with KPI-11 v3 (metrics.md 0.8) on `main` before the run (GOV-RV2); session 3 ran before that version reached `main`. Tool code and definitions equal `main` at 95109c9.
- Attempts run one after another on the host (M1-R2) under the host-wide RC-SIM lock. An attempt starts after a 20 s sample of host CPU use below 8 % with the lock free (admission only). No process of another job or of the desktop is changed.
- Order: first `usn-rcsim check --kpi11 a,d` (at most 5 attempts), then `usn-rcsim bcal --version v0.1` (at most 12 attempts). No attempt starts after 2026-12-04 23:00 CET. Every attempt is listed.
- Counted `check`: the first attempt whose (d) runs are all valid with unscoped reference time <= 2.3 s and whose (a) runs are valid (OOM sub-check: hygiene recorded, not required). (a): all sub-checks pass. (d): judged against F.
- Counted B-CAL: the first 5 attempts in start order with a valid record (scope report, no violation, host hygiene ok) and exit 0. CV, judged timings, shared hashes and (a) in these runs as in §1.
- Decision rule: ML-C19 L2 is proposed only if (a), (b) and (d) all pass in session 4.

Rules committed in fd2d55b; attempts 19:36-19:44 CET under the lock. Result: (a) pass, (b) **fail**, (d) pass.

### `check --kpi11 a,d` (all attempts)

| Attempt | UTC tag | counted | why not | (a) | (d) 1 thread: ballast / none | (d) 4 threads: ballast / none | t_ref 1t / 4t s |
|---|---|---|---|---|---|---|---|
| 1 | `20261204T183604` (d: `T183612`) | no | `gpu` run invalid (host 13.35 %) | not counted; `oom` missed the kill ([#419](https://github.com/naturelle137/UltraStar-nova/issues/419)) | 1.83 / 1.00 | 2.20 / 2.09 | 2.160 / 2.136 |
| 2 | `20261204T183652` (d: `T183700`) | no | `pid` run invalid (group 11.84 %); t_ref > 2.3 s | not counted; `oom` missed the kill (#419) | 1.80 / 1.00 | 1.90 / 1.82 | 2.130 / 2.403 |
| 3 | `20261204T183808` (d: `T183815`) | **yes** | | **all pass** | **1.89** / 1.01 | **2.11** / 2.05 | 2.113 / 2.129 |

Counted (a): `chk-a-pid-20261204T183808` 0 violations; `chk-a-cpu-20261204T183808` 200.9 % of 200 %; `chk-a-aff-20261204T183808` CPUs 2-5; `chk-a-gpu-20261204T183808` only the integrated Intel GPU; `chk-a-oom-20261204T183808` OOM kill at peak 12.0 GiB (hygiene ok). Counted (d): `chk-d-single_thread-ballast-20261204T183815`, `chk-d-single_thread-no_ballast-20261204T183815`, `chk-d-multi_thread-ballast-20261204T183815`, `chk-d-multi_thread-no_ballast-20261204T183815`.

Uncounted run ids: `chk-a-pid-20261204T183604`, `chk-a-cpu-20261204T183604`, `chk-a-aff-20261204T183604`, `chk-a-gpu-20261204T183604`, `chk-a-oom-20261204T183604`, `chk-d-single_thread-ballast-20261204T183612`, `chk-d-single_thread-no_ballast-20261204T183612`, `chk-d-multi_thread-ballast-20261204T183612`, `chk-d-multi_thread-no_ballast-20261204T183612`, `chk-a-pid-20261204T183652`, `chk-a-cpu-20261204T183652`, `chk-a-aff-20261204T183652`, `chk-a-gpu-20261204T183652`, `chk-a-oom-20261204T183652`, `chk-d-single_thread-ballast-20261204T183700`, `chk-d-single_thread-no_ballast-20261204T183700`, `chk-d-multi_thread-ballast-20261204T183700`, `chk-d-multi_thread-no_ballast-20261204T183700`.

### B-CAL v0.1 runs (all attempts)

All 5: valid, exit 0, no violation, affinity [2, 3, 4, 5], no OOM kill, peak 0.54-0.73 GiB. CPU % = scope CPU time / product wall time.

| Run id | created (UTC) | host % | group % | inference_wall_s | kernel 1t s | kernel 4t s | CPU % | scope CPU s |
|---|---|---|---|---|---|---|---|---|
| `wp27c-bcal-v01-01` | 18:39:47 | 8.34 | 6.17 | 42.8 | 2.11 | 4.41 | 173.7 | 87.9 |
| `wp27c-bcal-v01-02` | 18:40:56 | 7.84 | 6.29 | 41.5 | 2.14 | 4.34 | 176.5 | 86.6 |
| `wp27c-bcal-v01-03` | 18:42:02 | 0.96 | 1.20 | 37.7 | 2.01 | 4.15 | 176.3 | 79.4 |
| `wp27c-bcal-v01-04` | 18:43:08 | 0.53 | 0.40 | 38.8 | 2.01 | 4.15 | 175.0 | 80.5 |
| `wp27c-bcal-v01-05` | 18:44:15 | 0.87 | 1.33 | 38.4 | 1.99 | 4.37 | 175.6 | 80.4 |

The counted runs share one set of definition, model file, song and transcript hashes; the transcript hashes equal those of sessions 1-3.

| Timing (5 counted runs) | mean s | sample SD s | CV | F (<= 5 %) |
|---|---|---|---|---|
| `inference_wall_s` (judged) | 39.85 | 2.20 | **5.52 %** | **fail** |
| 1-thread kernel (judged) | 2.051 | 0.067 | 3.26 % | pass |
| 4-thread kernel (judged) | 4.282 | 0.124 | 2.89 % | pass |
| FSS-02 / FSS-04 / FSS-05 (reported) | 12.6 / 16.1 / 11.1 | 0.61 / 1.00 / 0.70 | 4.8 / 6.2 / 6.3 % | n/a |
| scope CPU time (reported) | 83.0 (CPU s) | 4.0 | 4.79 % | n/a |

Cause `[HYPOTHESIS]` (5 runs): host load inside the 10 % limit slows the same work (runs 01-02: about 10 % longer and more CPU time than runs 03-05); without cpuset, host processes can share CPUs 2-5 and their siblings (R-19).

## 8. Session 5: credit runs under KPI-11 v4

### Counting rules (committed and pushed before the first run of session 5)

- Purpose: judged evidence for ML-C19 L2 with KPI-11 v4 (B-CAL hygiene limit 3 %, #420; on `main` in e9416a1). Profile `rc-sim/0.1.2-uncalibrated`, workload `bcal/0.1`; tool code and definitions equal `main` at 816ecc4.
- Attempts run one after another on the host (M1-R2), each under the host-wide RC-SIM lock, only through `usn-rcsim`. No process of another job or of the desktop is changed.
- Admission (not a validity criterion): a 20 s sample of host CPU use with the lock held, below 8 % before a `check`, below 2.5 % before a B-CAL attempt.
- Order: first `usn-rcsim check --kpi11 a,d` (at most 5 attempts), then `usn-rcsim bcal --version v0.1` (at most 12 attempts). No attempt starts after 2026-12-06 08:00 CET. Every attempt is listed.
- Counted `check`: the first attempt whose (d) runs are all valid with unscoped reference time <= 2.3 s and whose (a) runs are valid (OOM sub-check: hygiene recorded, not required). (a): all sub-checks pass. (d): judged against F.
- Counted B-CAL: the first 5 attempts in start order with a valid record (scope report, no violation, host and group non-scope use <= 3 %) and exit 0. Counted runs share definition, model file, song and transcript hashes.
- (b): CV = sample SD (n - 1) / mean, within F for all three judged timings of §1. (a) in the counted runs as in §1.
- Decision rule: ML-C19 L2 is proposed only if (a), (b) and (d) all pass in session 5. A failed or incomplete session is reported and not repeated.

Rules committed in c700747 (2026-12-05 11:32:38 +0100); KPI-11 v4 limit on `main` in e9416a1 (2026-12-04 21:53 +0100). Attempts 11:42-12:31 CET. Result: (a) **pass**, (b) **pass**, (d) **pass**. The waiting time between attempts is host load of other jobs (admission).

### `check --kpi11 a,d` (1 attempt, counted)

All runs valid. Admission sample 1.55 %. t_ref 2.064 s (1 thread), 2.117 s (4 threads).

| (a) sub-check | result | run id | host % / group % |
|---|---|---|---|
| PID in scope | ok, 0 violations | `chk-a-pid-20261205T104230` | 0.22 / 0.0 |
| CPU quota | ok, 200.9 % of 200 % | `chk-a-cpu-20261205T104230` | 2.11 / 3.69 |
| Affinity | ok, CPUs 2-5 | `chk-a-aff-20261205T104230` | 1.29 / 0.0 |
| dGPU absent / iGPU present | ok, Vulkan enumerates only the integrated Intel GPU | `chk-a-gpu-20261205T104230` | 3.71 / 3.59 |
| OOM kill at MemoryMax | ok, unit result `oom-kill` at peak 11.83 GiB | `chk-a-oom-20261205T104230` | 1.23 / 1.55 |

| (d) | slowdown with ballast (F [1.6, 2.5]) | without ballast | run ids (ballast; no ballast) |
|---|---|---|---|
| 1 thread | **1.91** | 1.00 | `chk-d-single_thread-ballast-20261205T104239`; `chk-d-single_thread-no_ballast-20261205T104239` |
| 4 threads | **2.17** | 2.02 | `chk-d-multi_thread-ballast-20261205T104239`; `chk-d-multi_thread-no_ballast-20261205T104239` |

### B-CAL v0.1 runs (all attempts)

All 5: valid under the 3 % limit, exit 0, no violation, no ballast, affinity [2, 3, 4, 5], no OOM kill, peak 0.54-0.70 GiB. CPU % = scope CPU time / product wall time.

| Run id | created (UTC) | admission % | host % | group % | inference_wall_s | kernel 1t s | kernel 4t s | CPU % | scope CPU s |
|---|---|---|---|---|---|---|---|---|---|
| `wp27d-bcal-v01-01` | 11:06:29 | 0.91 | 0.87 | 1.37 | 37.8 | 2.01 | 4.25 | 175.4 | 79.4 |
| `wp27d-bcal-v01-02` | 11:07:57 | 0.68 | 0.66 | 0.69 | 38.4 | 2.01 | 4.27 | 175.3 | 80.3 |
| `wp27d-bcal-v01-03` | 11:21:18 | 2.22 | 0.79 | 0.53 | 38.0 | 2.02 | 4.50 | 173.9 | 79.6 |
| `wp27d-bcal-v01-04` | 11:28:25 | 0.67 | 0.62 | 0.32 | 38.3 | 2.00 | 4.46 | 173.9 | 79.7 |
| `wp27d-bcal-v01-05` | 11:30:41 | 1.05 | 1.83 | 2.25 | 37.8 | 2.00 | 4.38 | 177.3 | 80.0 |

The counted runs share one set of definition, model file, song and transcript hashes; the transcript hashes equal those of session 4.

| Timing (5 counted runs) | mean s | sample SD s | CV | F (<= 5 %) |
|---|---|---|---|---|
| `inference_wall_s` (judged) | 38.05 | 0.26 | **0.68 %** | pass |
| 1-thread kernel (judged) | 2.009 | 0.010 | 0.49 % | pass |
| 4-thread kernel (judged) | 4.371 | 0.112 | 2.56 % | pass |
| FSS-02 / FSS-04 / FSS-05 (reported) | 12.1 / 15.1 / 10.8 | 0.13 / 0.09 / 0.16 | 1.1 / 0.6 / 1.5 % | n/a |
| scope CPU time (reported) | 79.8 (CPU s) | 0.39 | 0.49 % | n/a |

CV recomputed from the stored `bcal.json` and `rcsim.json` files with the formula of §9 (no harness report command exists for it).

Residual bias: one session of 5 runs within 25 minutes on one day; (b) does not show day-to-day reproducibility. Quiet-host admission selects the times of low load. R-07 (corpus ground truth) does not apply: no corpus.

## 9. Remaining work and reproduction

1. KPI-11 (e): follows once ML-C18 >= L1.
2. The ballast mechanism for multi-threaded product loads (R-19): until fixed, RC-SIM times of such loads under ballast are not decision-grade. A change of the profile mechanism needs new ML-C19 evidence (ML-R3).

Run records: `$USN_WORK_DIR/runs/<run id>/` (`rcsim.json`, `bcal.json`).

```
export USN_WORK_DIR=<dir outside repo> USN_MODEL_DIR=<dir outside repo>
uv run --project tools usn-fixtures fetch --set bcal-v0
uv run --project tools --with faster-whisper==1.2.1 --with av==16.1.0 usn-rcsim check --kpi11 a,d
uv run --project tools --with faster-whisper==1.2.1 --with av==16.1.0 usn-rcsim bcal --version v0.1 --run-id <id>
```
CV = `statistics.stdev(x) / statistics.mean(x)` over `result.inference_wall_s` and `result.kernels[*].wall_s` of the counted `bcal.json` files; scope CPU time = `scope.cpu_usage_s` in `rcsim.json`.
