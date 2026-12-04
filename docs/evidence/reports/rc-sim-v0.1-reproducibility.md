---
id: rc-sim-v0.1-reproducibility
evidence: ML-E4 (profile reproducibility, KPI-11 (a), (b), (d)); 5 counted B-CAL v0 runs; (b) fails F
wp: WP-M1-27 (DR-EX01 part 2)
kpis: KPI-11 v2; metrics.md 0.7; split and gate list n/a
profile: rc-sim/0.1.1-uncalibrated (tools/src/usn/rcsim-v0.1.toml sha256 prefix 1cd9461ec430469f); LC-0
workload: bcal/0 (definition sha256 prefix 1938af0ad5039a7a; model whisper-base-ct2 revision ebe41f70d5b6; faster-whisper 1.2.1, av 16.1.0; songs FSS-02/04/05; seed 0; 4 threads)
tool: usn-rcsim at product commit 3d064b0 (includes the #384 fix); session 1 at 94fff27
host: dev PC (i9-10900K, 20 CPUs), CPython 3.13.18, measured on the host (M1-R2), 2026-12-04 13:26-14:02 CET (session 2), no corpus
---

# RC-SIM reproducibility with B-CAL v0: KPI-11 (b)

## Verdict

| Item | Result |
|---|---|
| KPI-11 (b) CV <= 5 % | **fail**: `inference_wall_s` CV **6.27 %**; 1-thread kernel 1.90 %, 4-thread kernel 0.86 % (5 counted runs) |
| KPI-11 (a) | **pass**: 5 counted runs and `check` of 12:27 UTC (all sub-checks) |
| KPI-11 (c) | profile version and `uncalibrated` stamp on every record |
| KPI-11 (d) | **pass**: single-thread slowdown with ballast 1.90, F [1.6, 2.5] |
| KPI-11 (e) | follows once ML-C18 >= L1 (not measured here) |
| ML-C19 | **no L2 proposal**; AC-T1 row 2 does not pass |

ADR-0013 stop rule (CV above F after one tuning round): **no tuning round has run yet** (§6).

## 1. Counting rules (committed before the first measured run of session 2)

- Session 2 uses a `usn-rcsim` checkout with the [#384](https://github.com/naturelle137/UltraStar-nova/issues/384) fix: the validity verdict and host figure of the record are used as written; no correction is applied. Session 1 records predate the fix and cannot count.
- Attempts run one after another on the host (M1-R2) in an HQ quiet-host window (new agent jobs held; running ones continue; no process of another job or of the desktop is changed). An attempt starts after a 20 s sample of host CPU use below 8 % (admission only, not a validity criterion). No attempt starts after 2026-12-04 14:20 CET.
- Order: first `usn-rcsim check --kpi11 a,d` (at most 3 attempts), then B-CAL v0.
- Counted B-CAL: the first 5 session 2 attempts in start order whose record is valid (scope report, no violation, host hygiene ok) with exit 0. Every attempt is listed.
- CV = sample SD (n - 1) / mean. KPI-11 (b) passes only if CV is within F for all three B-CAL timings used by RC-SIM-CAL (metrics.md §2.3): `inference_wall_s`, 1-thread kernel, 4-thread kernel. Per-song times are reported only.
- The 5 counted runs must share definition hash, model file hashes, song hashes and transcript hashes.
- (a) in the counted runs: no violation, affinity as profiled, CPU time / product wall <= quota + 5 %, no OOM kill; plus one counted `check`, whose (a) sub-checks all pass on valid runs (OOM sub-check: hygiene recorded, not required).
- (d): the first `check` whose (d) runs are all valid with unscoped reference time <= 2.3 s, judged against F (not the tool tolerance). The counted `check` for (a) and for (d) is the first one meeting the respective rule.

## 2. B-CAL v0 attempts of session 2 (all of them)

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

## 4. Why (b) fails

- Host noise does not explain it: the counted runs had at most 3.65 % host and 1.81 % group non-scope use, and both kernels, measured in the same processes, stay below 2 % CV.
- The spread is in the CPU time the inference consumes (CV 6.09 %) at an unchanged quota share and identical transcripts. Per song it is 9-12 %.
- Likely cause `[HYPOTHESIS]`, not tested: the inference runtime's 4 threads wait actively for each other while the quota throttles them, so consumed CPU time depends on scheduling phase. Invalid attempt 02 (12.53 % group non-scope) ran FSS-04 in 83.8 s against 127-159 s in the counted runs.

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

## 6. Counting rules for session 3 (B-CAL v0.1; committed before its first counted run)

- Workload `bcal/0.1` (`tools/src/usn/bcal-v0.1.toml`): B-CAL v0 without the RC-SIM ballast; profile parameters unchanged.
- Attempts run one after another on the host (M1-R2). An attempt starts after a 20 s sample of host CPU use below 8 % (admission only). No process of another job or of the desktop is changed.
- Counted: the first 5 attempts in start order with a valid record (scope report, no violation, host hygiene ok) and exit 0. Every attempt is listed.
- CV and judged timings as in §1; the 5 counted runs must share definition, model file, song and transcript hashes.
- (a) in the counted runs as in §1. One counted `check --kpi11 a,d` is not repeated: the profile is unchanged since §3.

## 7. Remaining work and reproduction

1. One tuning round (ADR-0013, [#416](https://github.com/naturelle137/UltraStar-nova/issues/416)), decided by the cto under GOV-DR12 because B-CAL v0 is frozen and a runtime or profile change alters the measured workload. Candidates `[PROPOSAL]`: (i) pin passive thread waiting for the inference runtime in a new workload definition (`bcal-v1.toml`; B-CAL v1 is already named for ML-C16 >= L1, so the version name needs the same decision); (ii) document the limitation (ML-F1).
2. After the change: 5 counted B-CAL runs and one counted `check` under the rules of §1 (about 36 min on a quiet host).
3. Only if (a), (b) and (d) pass: ML-C19 L2 proposal in maturity-levels.md §4 and the part 2 result link in DR §5.

Run records: `$USN_WORK_DIR/runs/<run id>/` (`rcsim.json`, `bcal.json`).

```
export USN_WORK_DIR=<dir outside repo> USN_MODEL_DIR=<dir outside repo>
uv run --project tools usn-fixtures fetch --set bcal-v0
uv run --project tools --with faster-whisper==1.2.1 --with av==16.1.0 usn-rcsim check --kpi11 a,d
uv run --project tools --with faster-whisper==1.2.1 --with av==16.1.0 usn-rcsim bcal --version v0 --run-id <id>
```
CV = `statistics.stdev(x) / statistics.mean(x)` over `result.inference_wall_s` and `result.kernels[*].wall_s` of the counted `bcal.json` files; scope CPU time = `scope.cpu_usage_s` in `rcsim.json`.
