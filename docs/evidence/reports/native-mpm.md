---
id: native-mpm
evidence: ML-E2 (DS-SYN and DS-REC-R v1 through AT-02 with the product, RC-DEV host) + ML-E4 (CPU share, RC-SIM LC-1, uncalibrated profile)
wp: WP-M2-27 (#464; absorbs M2-C04 measurement; ADR-0031 adoption check)
kpis: TL-K4.S (F: RPA ≥ 0.98 synthetic, ≥ 0.90 sung), TL-K3.S, KPI-01.FB, CPU share; metrics.md TL-K4 v1, TL-K3 v1 (usn.metrics stamps)
tool: experiments/DR-EX04-live-pitch (part2.py, bench.rs, mpm_wav.rs; spike ADR-0022), usn.productrun, usn-audio AT-02, usn-rcsim
stamps: product commit 641e0ae0a95c (release build); capture run nm-cap (22 stimuli); eval run nm-eval; productrun productrun-20261206T171747-01f0c9; CPU runs nm-cpu-2, nm-cpu-3, nm-cpu-4, nm-cpu-noop
data: DS-SYN (11 songs, conditions of DR-EX04 part 1) and DS-REC-R v1 (15 takes, 5 songs); no corpus copy, recordings, captures and per-frame logs stay under USN_WORK_DIR
---

# Native MPM pitch and feedback in RC-SIM (WP-M2-27)

Machine-readable: [native-mpm.json](native-mpm.json). Rules, alignment and decision rules: [DR-EX04 README P2.1–P2.4](../../../experiments/DR-EX04-live-pitch/README.md), unchanged except the native frame grid (100 frames/s, 2048-sample window, delay W/2 = 21.33 ms). Method name `native-mpm` = harness id `usn-pitch` in the stored files.

## 1. Verdict

ADR-0031 adoption conditions (judged on the point estimate, KPI-G06):

| Condition | Value | Limit | Result |
|---|---|---|---|
| TL-K4.S DS-SYN `clean-pure`, RPA | 0.9946 [0.992, 0.997] | ≥ 0.98 | pass |
| TL-K4.S DS-REC-R v1, reading A, RPA | 0.9180 [0.904, 0.935] | ≥ 0.90 | pass |
| CPU share LC-1 (wall share of the detection loop, one core) | 8.6 % (CPU time 4.33 %) | below 25 % (DR-EX04 stop value `[PROPOSAL]`) | pass |

**All ADR-0031 adoption conditions are met by the native implementation.** Native MPM stays the live detector. No failed condition to report.

Not measured and not claimed: ML-C2 credit. The PR does not credit a maturity level and declares no milestone exit. For the CTO: this report is ML-E2/ML-E4 input for ML-C2 L2 (TL-P1/TL-P2), together with the KPI-01.FB result below; the F values above are `[HYPOTHESIS]` in metrics.md, so credit remains a CTO decision (GOV-DR).

## 2. TL-K4.S

Product per-frame pitch log captured through AT-02 (private null sink, product records and writes `--usn-pitch-log`). Alignment by the product's own frames against the native tool on the WAV, no reference truth in the alignment. All 22 stimuli passed the capture check (gain 1.0, residual 0.0, no bad blocks, no capture xruns, no event-log errors, no repeated attempt).

DS-SYN, RPA mean over 11 songs [song-level bootstrap 95 % CI]:

| Condition | RPA | Octave-error share |
|---|---|---|
| `clean-pure` (judged) | 0.9946 [0.992, 0.997] | 0 |
| `vibrato-80` | 0.9946 [0.992, 0.997] | 0 |
| `noise-20dB` | 0.9934 [0.991, 0.996] | 0 |
| `high-oct` | 0.9691 [0.916, 0.997] | 0.026 |
| `clean-harm` | 0.9668 [0.949, 0.978] | 0 |
| `low-oct` | 0.9625 [0.932, 0.982] | 0 |
| `noise-10dB` | 0.9491 [0.922, 0.966] | 0 |

DS-REC-R v1 (5 songs, mean of 3 takes): reading A 0.9180 [0.904, 0.935] (judged); octave-error share 0.0039; voicing recall 0.923. Reading B (edges trimmed, never judged) 0.9983. Generator truth C RPA 0.977. By family (A): perfect 0.927, deviating 0.931, poor 0.896. The `poor` family on its own is below 0.90; F is judged over the dataset.

Paired against the diagnostic prototypes on DS-REC-R (A, per recording n = 15 and per song n = 5): native vs `mpm` prototype +0.0007 (interval above 0 at both levels, practically equal), vs `yin` +0.0083, vs `acf` higher. Prototype values are diagnostic (capture cut at the maximum cross-correlation offset, not the product log).

## 3. TL-K3.S and KPI-01.FB

| Measure | Value |
|---|---|
| TL-K3.S on DS-REC-R reference onsets | n = 6242 matched, median error −2.9 ms, p95 \|error\| 19.0 ms, recall 0.905, precision 0.974 (reported, not judged at L2; reference onsets are not a method property alone) |
| KPI-01.FB detector part (direct streaming, DS-SYN `clean-harm`) | 60 onsets, 0 missed, median 25.0 ms [24.6, 27.1], p95 30.0 ms |
| KPI-01.FB product path (`usn-productrun --skip rtl`, AT-02, 10 sessions × 20 stimuli, first `pitch_update` of the trace) | 200 of 200 matched, median 32.8 ms, p95 40.4 ms; level F limit p95 ≤ 250 ms: **pass** |

Presentation uncertainty 16.7 ms; display `headless`, so no rendered frame exists and the value is not a render timestamp (productrun P-6). The device round trip needs AT-03.

## 4. CPU share, RC-SIM LC-1

`bench` (native `usn_pitch::mpm::Detector`, 10 ms blocks, 120 s DS-SYN `clean-harm`, 12000 frames), profile `rc-sim/0.2-uncalibrated`, ADR-0018 wrapper:

| Run | CPU share of one core | Wall share | Host non-scope CPU | Valid |
|---|---|---|---|---|
| nm-cpu-2 | 4.34 % | 8.65 % | 0.54 % | yes |
| nm-cpu-3 | 4.33 % | 8.60 % | 0.12 % | yes |
| nm-cpu-4 | 4.33 % | 8.57 % | 0.15 % | yes |
| nm-cpu-noop | 0 % | 0 % | 0.64 % | yes |

Spread 0.01 percentage points of CPU. The prototype MPM measured 2.79 % in part 1 (not comparable; different code). nm-cpu-1 did not run: its run directory existed from an earlier killed attempt (`File exists`); nm-cpu-4 replaces it. The share is of the detection loop alone, not of the whole process or the audio thread.

## 5. Host hygiene

| Item | Value |
|---|---|
| Host | dev PC, 20 CPUs, host execution (ADR-0021), RC-SIM wrapper for CPU runs, `max_pct` 10 % |
| Lock holders met | job 7872 (`st1.py l2`, DR-EX07) held `usn-rcsim.lock` when this job started (observed 15:29, 47 min into its run); capture started 15:44 once free |
| Waits | first attempt: capture and the FB/CPU driver queued together; the FB step timed out after 3600 s because the capture re-took the lock per stimulus. After an interruption the steps were rerun in sequence (FB lock wait 0 s at 17:17). CPU runs waited on the lock for about 13 min |
| Capture | AT-02 accuracy only; capture is not a timing measurement and ran per stimulus under the host lock |
| Gate |  `scripts/check.sh` at the end: 1802 tests passed, 2 failed and 881 errors, all from the Rust-in-usn-dev steps (podman could not start usn-dev, missing conmon pid file of another container); the docs and lint steps passed. Not a result of this change (documents only) |
| Builds | product release build in usn-dev. `mpm_wav` and `bench` could not be rebuilt in this job (podman in usn-dev failed after a conmon pid-file loss); the binaries of job 7819 (built 11:15 from the sources of commit 641e0ae, identical diff to 38746a8) were used and passed `selftest` |

## 6. Uncertainty and limits (R-35)

- DS-SYN is synthetic and DS-REC-R v1 is generator output derived from DS-GATE-C songs: no real singers, no real microphone, no room (R-35). F holds on these data only; DS-REC-I and the AT-03 device path are not evaluated.
- DS-REC-R has 5 songs; the CI is wide. The judged point estimate 0.918 is 0.018 above F; its CI lower bound is 0.904, still above F.
- CPU share is uncalibrated-profile LC-1 on a 20-CPU dev PC; no real NUC claim (M1-R4 owner acceptance at release gates).
- KPI-01.FB is headless: present time is not a render timestamp.
- Scoring replay determinism is not re-measured here; no product code changed in this job.

## 7. Finding: `usn-pitch` replay and conformance still run the walking-skeleton YIN

The product command `usn-pitch` (`product/core/crates/pitch/src/main.rs`; replay and conformance path) runs the walking-skeleton method, while live capture and feedback use the native MPM (`mpm.rs`). Consequences: a recorded take replayed through `usn-pitch` is scored from a different detector than the live session; TL-K4.S for the YIN path (earlier DR-EX04 part 2: 0.950 / 0.878) is below F.

Recommendation (CTO decision, not made here): switch `usn-pitch` replay to the native MPM so live and replay use one detector, and re-run the replay determinism check (two replays bit-identical) and the TL-K6 baseline of WP-M2-28 afterwards, because the scoring baseline of rules v0 was measured with the pitch values then in use. Until then label every replay-based evidence with its detector. No product code is changed in this job.

## 8. Reproduce

README P2.5 with `USN_MPM_WAV` set to the built `mpm_wav`: `p2-capture --run-id nm-cap`, `p2-eval --run-id nm-eval --capture nm-cap`, `usn-rcsim run --lc LC-1 -- bench in.wav detect` three times plus `noop`, `p2-report`, and `usn-productrun --display headless --skip rtl --sessions 10 --stimuli 20` under the host lock.
