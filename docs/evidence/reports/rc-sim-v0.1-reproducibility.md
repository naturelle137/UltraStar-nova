---
id: rc-sim-v0.1-reproducibility
evidence: ML-E4 (profile reproducibility, KPI-11 (b)); no counted run yet
wp: WP-M1-27 (DR-EX01 part 2), partial
kpis: KPI-11 v2; metrics.md 0.7; split and gate list n/a
profile: rc-sim/0.1.1-uncalibrated (tools/src/usn/rcsim-v0.1.toml sha256 prefix 1cd9461ec430469f); LC-0
workload: bcal/0 (definition sha256 prefix 1938af0ad5039a7a; model whisper-base-ct2 revision ebe41f70d5b6; faster-whisper 1.2.1, av 16.1.0; songs FSS-02/04/05; seed 0; 4 threads)
tool: usn-rcsim at product commit 94fff27
host: dev PC (i9-10900K, 20 CPUs), measured on the host (M1-R2), 2026-12-04 01:58-03:20 CET, no corpus
---

# RC-SIM reproducibility with B-CAL v0: KPI-11 (b)

## Verdict

| Item | Result |
|---|---|
| KPI-11 (b) CV vs F | **not judged**: 0 of the required 5 counted runs (8 attempts, all invalid on host hygiene) |
| KPI-11 (a) in the same runs | **not established**: no counted run; observed values in §3 |
| KPI-11 (c) | profile version and `uncalibrated` stamp on every record |
| KPI-11 (d) | **not judged**: no `check --kpi11 d` met the rule |
| KPI-11 (e) | follows once ML-C18 >= L1 (not measured here) |
| ML-C19 | **no L2 proposal**; AC-T1 row 2 does not pass on this evidence |

The ADR-0013 stop rule (CV above F after one tuning round) is not triggered: there is no judged CV.

## 1. Counting rules (committed before the first measured run of session 2)

- Session 2 uses a `usn-rcsim` checkout with the [#384](https://github.com/naturelle137/UltraStar-nova/issues/384) fix: the validity verdict and host figure of the record are used as written; no correction is applied. Session 1 records predate the fix and cannot count.
- Attempts run one after another on the host (M1-R2) in an HQ quiet-host window (new agent jobs held; running ones continue; no process of another job or of the desktop is changed). An attempt starts after a 20 s sample of host CPU use below 8 % (admission only, not a validity criterion). No attempt starts after 2026-12-04 14:20 CET.
- Order: first `usn-rcsim check --kpi11 a,d` (at most 3 attempts), then B-CAL v0.
- Counted B-CAL: the first 5 session 2 attempts in start order whose record is valid (scope report, no violation, host hygiene ok) with exit 0. Every attempt is listed.
- CV = sample SD (n - 1) / mean. KPI-11 (b) passes only if CV is within F for all three B-CAL timings used by RC-SIM-CAL (metrics.md §2.3): `inference_wall_s`, 1-thread kernel, 4-thread kernel. Per-song times are reported only.
- The 5 counted runs must share definition hash, model file hashes, song hashes and transcript hashes.
- (a) in the counted runs: no violation, affinity as profiled, CPU time / product wall <= quota + 5 %, no OOM kill; plus one counted `check`, whose (a) sub-checks all pass on valid runs (OOM sub-check: hygiene recorded, not required).
- (d): the first `check` whose (d) runs are all valid with unscoped reference time <= 2.3 s, judged against F (not the tool tolerance). The counted `check` for (a) and for (d) is the first one meeting the respective rule.

## 2. Attempts (all of them)

Limit: host and group non-scope use <= 10 %. "Corr." = corrected host figure of the rule above. CPU % = scope CPU time / product wall time (quota 200 %). Violations = processes outside the scope or container launchers.

| Run id | created (UTC) | valid | host % reported / corr. | group % | inference_wall_s | kernel 1t s | kernel 4t s | CPU % | violations | affinity | OOM kills |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `wp27-bcal-v0-01` | 01:02:58 | no | 8.33 / 17.7 | 20.29 | 240.2 | 3.73 | 5.27 | 188.3 | 0 | [2, 3, 4, 5] | 0 |
| `wp27-bcal-v0-02` | 01:08:50 | no | 0.0 / 9.7 | 12.47 | 321.2 | 3.28 | 5.17 | 194.9 | 0 | [2, 3, 4, 5] | 0 |
| `wp27-bcal-v0-03` | 01:15:10 | no | 0.0 / 9.7 | 12.3 | 306.4 | 3.92 | 4.90 | 195.0 | 0 | [2, 3, 4, 5] | 0 |
| `wp27-bcal-v0-04` | 01:20:44 | no | 0.0 / 9.7 | 12.7 | 303.7 | 3.33 | 5.10 | 194.5 | 0 | [2, 3, 4, 5] | 0 |
| `wp27-bcal-v0-05` | 01:27:20 | no | 0.0 / 9.7 | 12.11 | 335.5 | 3.99 | 5.38 | 194.7 | 0 | [2, 3, 4, 5] | 0 |
| `wp27-bcal-v0-06` | 01:32:38 | no | 0.0 / 9.6 | 12.44 | 285.8 | 4.05 | 5.42 | 192.7 | 0 | [2, 3, 4, 5] | 0 |
| `wp27-bcal-v0-07` | 01:39:26 | no | 0.0 / 9.7 | 12.9 | 335.4 | 3.71 | 5.03 | 194.4 | 0 | [2, 3, 4, 5] | 0 |
| `wp27-bcal-v0-08` | 01:43:15 | no | 19.76 / 28.7 | 26.85 | 199.0 | 3.62 | 5.24 | 179.2 | 0 | [2, 3, 4, 5] | 0 |

All 8 attempts exited 0 and gave identical per-song transcript hashes with identical definition, model and song hashes.

Indicative spread, **not evidence** (invalid runs; attempts 02-07, those with reported host figure 0): CV of `inference_wall_s` 6.2 %, kernel 1 thread 9.1 %, kernel 4 threads 4.0 %. Per song 11-14 %. Host load may cause this spread; if counted runs show a similar one, (b) misses F for two of the three judged timings `[HYPOTHESIS]`.

## 3. KPI-11 (a) and (d) observations (not countable)

| Check | Observed (2 `check --kpi11 a` executions) |
|---|---|
| PID in scope | 0 violations; runs invalid on hygiene |
| CPU quota | 200.5 % and 200.9 % of 200 % |
| Affinity | CPUs 2-5 |
| dGPU absent / iGPU present | Vulkan enumerates only the integrated Intel GPU |
| OOM kill at MemoryMax | sub-check ok in both (peak 11.91 and 11.69 GiB; hygiene recorded, not required) |

| `check --kpi11 d` (invalid unless stated) | t_ref s (1t / 4t) | slowdown with ballast (1t / 4t) | F |
|---|---|---|---|
| `chk-d-*-20261204T010910` | 2.53 / 3.08 | 1.37 / 1.66 | [1.6, 2.5] |
| `chk-d-*-20261204T013258` | 2.13 / 2.87 | 1.81 / 1.69 | [1.6, 2.5] |

## 4. Why no run counted

- Attempts 02-07: group non-scope 12.1-12.9 %, corrected host 9.6-9.7 % (upper bound). Attempts 01 and 08 ran beside other jobs (group 20.3 % and 26.9 %).
- One 30 s per-thread sample during attempt 06: about 0.9 CPUs of non-scope use on the 8 group CPUs (limit 0.8). Largest threads last seen on group CPUs: `kwin_wayland` 0.62 CPUs and a thread named `QThread` 0.28 CPUs (owning process not resolved). This points to the desktop session as a floor above the limit `[HYPOTHESIS]` (one sample).
- The DR-EX04 CPU window (WP-M1-43) reached group figures within the limit only with agent jobs, containers and the file indexer frozen and the desktop shell moved off the group CPUs, under a CEO order for that window. This job had no such order and changed no process outside its own runs.
- All records of this report were written without the [#384](https://github.com/naturelle137/UltraStar-nova/issues/384) fix; the reported host figure reads too low.

## 5. Remaining work and reproduction

1. In a controlled quiet window of about 45 min (an attempt takes 5-6 min): five counted B-CAL runs and one counted `check --kpi11 a,d` under the rules of §1.
2. Only if (a), (b) and (d) pass: ML-C19 L2 proposal in maturity-levels.md §4 and the part 2 result link in DR §5.

Run records: `$USN_WORK_DIR/runs/<run id>/` (`rcsim.json`, `bcal.json`); `check` run ids `chk-a-*-20261204T012104`, `chk-a-*-20261204T021416`.

```
export USN_WORK_DIR=<dir outside repo> USN_MODEL_DIR=<dir outside repo>
uv run --project tools usn-fixtures fetch --set bcal-v0
uv run --project tools --with faster-whisper==1.2.1 --with av==16.1.0 usn-rcsim bcal --version v0 --run-id <id>
uv run --project tools usn-rcsim check --kpi11 a,d
```
CV = `statistics.stdev(x) / statistics.mean(x)` over `result.inference_wall_s` and `result.kernels[*].wall_s` of the counted `bcal.json` files. Corrected host figure = `hygiene.host_nonscope_pct + scope.cpu_usage_s / (hygiene.host_cpus * wall_s) * 100` from `rcsim.json`.
