---
id: dr-ex04-part1
evidence: ML-E2 (DS-SYN, offline + streaming) + indicative ML-E4 (CPU share; three hygiene-valid RC-SIM LC-1 runs per method, §5)
wp: WP-M1-43 (DR-EX04 part 1; part 2 = DS-REC-R + pitch-method ADR in M2)
kpis: TL-K4.S (F: RPA ≥ 0.98 synthetic, `[HYPOTHESIS]`), TL-K3.S, KPI-01.FB (detector part), CPU share; metrics.md 0.6, KPI blocks TL-K4 v1, TL-K3 v1 (usn.metrics stamps)
tool: experiments/DR-EX04-live-pitch (spike, ADR-0022) + usn.metrics tl_k4s/tl_k3s (WP-M1-42), usn-rcsim (WP-M1-23, profile rc-sim/0.1.1-uncalibrated), usn-audio AT-02 (WP-M1-32)
host: dev PC (i9-10900K, 20 CPUs, kernel 7.3.4; CPU runs yin-202 and v2..v6 kernel 7.3.5), host execution (M1-R2), CPython 3.13.18, numpy 2.3.4, librosa 1.0.1; no corpus (M1-R1 not needed)
---

# DR-EX04 part 1: classical live-pitch methods on DS-SYN

Run records under `$USN_WORK_DIR/runs/` (ids below). Accuracy runs 2026-11-30, RC-SIM CPU runs 2026-12-02 to 2026-12-05. Lyric-free: DS-SYN tones from synthetic DS-FIX songs, song ids `S1..S11`.

## 1. Verdict

| Question | Result |
|---|---|
| Does a classical method reach TL-K4.S F (RPA ≥ 0.98, synthetic) on DS-SYN? | **Yes for YIN and McLeod (MPM) in the clean conditions** (clean-harm, clean-pure, vibrato-80; offline and compensated streaming; point estimates 0.982–0.992); at 20 dB SNR 0.973–0.990 (YIN offline 0.973 and MPM offline 0.979 just miss). The CI lies wholly above 0.98 only for MPM compensated streaming in clean-harm, clean-pure, vibrato-80 and noise-20dB. **No at one octave down (0.955–0.958), one octave up (0.965–0.974) and at 10 dB SNR (0.944–0.951)**: the low-octave and noise loss is voicing recall at note boundaries (RPA inside notes = 1.000, §3.2), the high-octave loss is boundary voicing plus octave errors (1.8–2.6 %). Plain autocorrelation (ACF, 0.42–0.88) and pYIN (0.90–0.97) do not reach F in any condition (pYIN's best is 0.966, high octave). |
| Octave errors | 0.000 for YIN, MPM, pYIN except at one octave up (YIN 0.018, MPM 0.026 of voiced frames, pYIN 0.026); ACF 0.11–0.33 (the textbook failure of picking the highest ACF peak). Reported separately (§3.2). |
| Algorithmic delay | Window 2048 samples (42.7 ms): offline needs 21.3 ms look-ahead; streaming frames are stamped at window end, so uncompensated onset error is +27–29 ms and RPA falls to 0.90–0.91. Subtracting the known W/2 gives offline-equivalent accuracy (§3.4). Onset-to-first-correct-frame (KPI-01.FB detector part, no render path): MPM 25.2 ms median, YIN 27.7 ms, ACF 55.6 ms (§3.5). |
| CPU share | Python/numpy prototype in RC-SIM LC-1, 10 ms hop, % of one core, median of three hygiene-valid runs per method, CPU time (wall time): ACF 1.41 (2.66), YIN 1.64 (3.10), MPM 2.79 (5.26), pYIN offline 3.77 (7.14). Indicative: the RC-SIM profile is uncalibrated and no product-stack implementation is measured (§5). |
| Candidate ranking for part 2 `[PROPOSAL]` | 1. MPM and YIN (tied on accuracy at n = 11 songs except streaming-clean, where MPM leads by 0.7 pt; YIN needs about 40 % less CPU than MPM in the prototype, both below 3 % of one core, so CPU share excludes neither); 2. pYIN only if a later offline use needs it (no streaming path, highest CPU, lower RPA, onset recall 0.64–0.85); 3. ACF excluded despite the lowest CPU share (octave errors). Neural f0 models stay out: the classical family met F in the headline conditions, and every named neural candidate is eval-only or unverified (technology-candidates.md TCN-05). |
| ML-F2 / ML-C2 | Evidence for ML-F2 on synthetic input only; **no maturity level is credited** (ML-C2 L1/L2 need the product path and DS-REC-R; F is judged at L2). |

## 2. Method

**Input (DS-SYN).** 11 single-voice songs from `usn-fixtures generate --set ds-fix-txt --seed 1` (valid, distinct note sequences; duets and overlapping notes excluded because their truth is polyphonic); `usn.fixtures.synth` family `perfect`, seed 1, 48 kHz mono. Seven conditions per song (77 performances, 75.8 s of audio per condition, 531 s in total): `clean-harm` (4 partials, ±20 cent vibrato), `clean-pure` (sine), `vibrato-80` (±80 cent vibrato), `low-oct` / `high-oct` (−12 / +12 semitones; f0 about 104–165 Hz / 415–660 Hz), `noise-20dB` / `noise-10dB` (white Gaussian noise at that SNR relative to the sung-sample RMS, seeded per song and condition). Reference f0 per 10 ms frame = the synthesiser's exact instantaneous f0 (nominal pitch × 5.5 Hz vibrato with 150 ms fade-in), unvoiced where no pitched note sounds. Voice proxy limits: harmonic synthetic tones have no formants, breath, jitter or consonants (§6).

**Candidates** (`experiments/DR-EX04-live-pitch/detectors.py`, parameters fixed a priori from the papers, not tuned; window 2048, hop 480, 70–1000 Hz, RMS gate −60 dBFS): `acf` plain autocorrelation (global maximum); `yin` (de Cheveigné and Kawahara 2002; threshold 0.15, parabolic interpolation); `mpm` (McLeod and Wyvill 2005; k = 0.93); `pyin` (librosa 1.0.1 `pyin`, offline only, default HMM). All three own detectors run one per-window code path in both modes (`selftest` checks that streaming frame k equals the estimate of window k).

**Modes.** *offline*: windows centred on the frame time (non-causal, 21.3 ms look-ahead). *stream*: samples pushed in 10 ms blocks into a ring buffer, frames stamped at window end (arrival time). Streaming is reported *raw* (stamp = arrival) and *comp* (latency_s = W/2 = 21.33 ms subtracted, the delay the product would configure per DR-IF07). One shared onset rule for all candidates (voiced start after ≥ 3 unvoiced frames, or ≥ 100 cent jump from the median of the last ≤ 3 frames, confirmed by one more consistent frame), so TL-K3.S differences come from the f0 tracks.

**Metrics.** `usn.metrics.tl_k4s` / `tl_k3s` (WP-M1-42; frame match 25 ms, onset window 250 ms `[PROPOSAL]` parameters stamped in the run manifest): RPA at 50 cents (octave errors count as errors), octave-folded RPA, octave-error share, voicing recall, voicing false-alarm; macro over the 11 songs with seeded song-level bootstrap 95 % CI (KPI-G08). TL-K3.S: pooled error e = detected − true. Diagnostic RPA-interior: frames at least 40 ms from every note boundary (own code, not a KPI).

## 3. Results (eval run `dr-ex04-p1-eval-b`)

### 3.1 RPA at 50 cents, mean over 11 songs [95 % CI]

| Candidate / mode | clean-harm | clean-pure | vibrato-80 | low-oct | high-oct | noise-20dB | noise-10dB |
|---|---|---|---|---|---|---|---|
| acf / offline | 0.748 [0.688, 0.787] | 0.664 [0.616, 0.699] | 0.851 [0.779, 0.896] | 0.870 [0.816, 0.920] | 0.563 [0.495, 0.622] | 0.572 [0.547, 0.594] | 0.417 [0.405, 0.428] |
| acf / stream, comp | 0.761 [0.717, 0.797] | 0.686 [0.642, 0.717] | 0.867 [0.803, 0.906] | 0.882 [0.833, 0.930] | 0.563 [0.496, 0.620] | 0.558 [0.537, 0.579] | 0.415 [0.402, 0.428] |
| yin / offline | 0.982 [0.972, 0.989] | 0.982 [0.971, 0.989] | 0.982 [0.972, 0.989] | 0.956 [0.931, 0.973] | 0.973 [0.935, 0.993] | 0.973 [0.955, 0.984] | 0.944 [0.912, 0.963] |
| yin / stream, comp | 0.985 [0.974, 0.991] | 0.985 [0.974, 0.991] | 0.984 [0.973, 0.992] | 0.957 [0.931, 0.973] | 0.974 [0.938, 0.994] | 0.982 [0.972, 0.988] | 0.950 [0.923, 0.967] |
| mpm / offline | 0.983 [0.972, 0.990] | 0.984 [0.973, 0.991] | 0.984 [0.973, 0.991] | 0.958 [0.932, 0.974] | 0.965 [0.912, 0.993] | 0.979 [0.969, 0.985] | 0.948 [0.922, 0.964] |
| mpm / stream, comp | 0.992 [0.990, 0.995] | 0.992 [0.990, 0.995] | 0.992 [0.988, 0.995] | 0.955 [0.917, 0.977] | 0.966 [0.913, 0.994] | 0.990 [0.987, 0.993] | 0.951 [0.924, 0.968] |
| pyin / offline | 0.923 [0.781, 0.995] | 0.919 [0.777, 0.991] | 0.921 [0.779, 0.994] | 0.903 [0.722, 0.995] | 0.966 [0.913, 0.994] | 0.903 [0.721, 0.995] | 0.901 [0.719, 0.992] |

Streaming raw (stamp = window end, no compensation), clean-harm: ACF 0.680 [0.585, 0.745], YIN 0.904 [0.844, 0.940], MPM 0.912 [0.862, 0.942].

### 3.2 Octave errors, voicing, interior RPA (means over songs; octave error = right pitch class, wrong octave, share of reference-voiced frames)

| Candidate / mode | Condition | octave error | RPA folded | RPA interior | voicing recall | voicing false alarm |
|---|---|---|---|---|---|---|
| acf / offline | clean-harm | 0.120 | 0.868 | 0.831 | 1.000 | 0.042 |
| acf / offline | high-oct | 0.244 | 0.807 | 0.616 | 1.000 | 0.054 |
| acf / offline | noise-10dB | 0.330 | 0.747 | 0.412 | 1.000 | 0.024 |
| yin / offline | clean-harm | 0.000 | 0.982 | 1.000 | 0.987 | 0.034 |
| yin / offline | low-oct | 0.000 | 0.956 | 1.000 | 0.956 | 0.013 |
| yin / offline | high-oct | 0.018 | 0.990 | 0.981 | 0.997 | 0.048 |
| yin / offline | noise-10dB | 0.000 | 0.944 | 1.000 | 0.944 | 0.005 |
| mpm / offline | clean-harm | 0.000 | 0.983 | 1.000 | 0.989 | 0.032 |
| mpm / offline | low-oct | 0.000 | 0.958 | 1.000 | 0.958 | 0.009 |
| mpm / offline | high-oct | 0.026 | 0.991 | 0.971 | 0.997 | 0.047 |
| mpm / offline | noise-10dB | 0.000 | 0.948 | 1.000 | 0.948 | 0.004 |
| mpm / stream, comp | clean-harm | 0.000 | 0.992 | 1.000 | 0.996 | 0.028 |
| pyin / offline | clean-harm | 0.000 | 0.923 | 1.000 | 0.928 | 0.036 |
| pyin / offline | noise-20dB | 0.000 | 0.903 | 1.000 | 0.908 | 0.080 |

All 70 cells (7 conditions × 10 candidate variants) are in `docs/evidence/reports/dr-ex04-part1.json`. Reading: for YIN, MPM and pYIN the RPA loss is *not* wrong pitch (RPA interior = 1.000; octave errors ≈ 0) but frames the detector calls unvoiced next to note boundaries and onsets (voicing recall = RPA). The 2048-sample window straddles the change and the periodicity measure drops below the voicing threshold; this is worst for long periods (low-oct) and under noise. Voicing false alarms are 0.001–0.05 for YIN/MPM (Q wants ≤ 0.05), 0.04–0.09 for streaming-raw; pYIN has 0.07–0.08 in noise.

### 3.3 TL-K3.S onset timing (pooled over performances, e = detected − true, ms)

| Candidate / mode | clean-harm | clean-pure | noise-10dB |
|---|---|---|---|
| yin / offline | median 8.8, p95 \|e\| 26.7, n 104; recall 0.93, precision 0.93 | 10.0, 20.0, n 105; 0.94, 0.87 | 17.6, 25.0, n 83; 0.74, 1.00 |
| yin / stream, comp | 8.0, 26.3, n 102; 0.91, 0.95 | 8.0, 18.0, n 104; 0.93, 0.89 | 16.3, 24.7, n 80; 0.72, 1.00 |
| mpm / offline | 6.7, 26.7, n 104; 0.93, 0.92 | 6.7, 20.0, n 104; 0.93, 0.87 | 16.7, 25.0, n 82; 0.74, 1.00 |
| mpm / stream, comp | 6.3, 26.3, n 103; 0.92, 0.94 | 5.5, 18.0, n 103; 0.92, 0.90 | 15.5, 26.3, n 81; 0.73, 1.00 |
| pyin / offline | −10.0, 16.7, n 81; 0.72, 0.89 | −7.6, 16.7, n 71; 0.64, 0.88 | −6.7, 15.0, n 83; 0.75, 0.77 |
| yin / stream, raw | 29.3, 47.7, n 102; 0.91, 0.95 | 29.3, 39.3, n 104; 0.93, 0.89 | 37.7, 46.0, n 80; 0.72, 1.00 |
| mpm / stream, raw | 27.7, 47.7, n 103; 0.92, 0.94 | 26.8, 39.3, n 103; 0.92, 0.90 | 36.8, 47.7, n 81; 0.73, 1.00 |
| acf / offline | 1.5, 55.0, n 110; 0.98, 0.22 | 0.0, 75.0, n 112; 1.00, 0.20 | 6.7, 53.3, n 112; 1.00, 0.13 |

TL-K3.S is reported, not judged (F applies from ML-C2 L4). ACF's precision of 0.13–0.24 comes from octave jumps counted as note onsets by the shared rule. Same-pitch repeated notes without a gap are invisible to the shared rule; recall 0.72–0.74 at 10 dB and low-oct was not investigated further. The signed bias of the compensated streaming path (+6–8 ms) is the onset-confirmation delay of the shared rule plus 10 ms frame quantisation, not a property of the f0 estimators.

### 3.4 Algorithmic delay and latency compensation

Window 2048 at 48 kHz: look-ahead 21.33 ms (offline) or, for streaming, the stamp-at-window-end offset of 21.33 ms. Applying the known W/2 compensation lifts streaming RPA clean-harm from 0.904 to 0.985 (YIN) and 0.912 to 0.992 (MPM) and moves the pooled onset median from +29.3 / +27.7 ms to +8.0 / +6.3 ms. Part 2 and DR-IF07 should treat W/2 as a configured constant of the method, separate from the measured capture latency.

### 3.5 KPI-01.FB detector part (indicative)

Time from a true onset (preceded by ≥ 100 ms of reference silence, 60 onsets over 11 songs, clean-harm) to the arrival of the first output frame within 50 cents of the reference, streaming path, direct (no loopback): MPM median 25.2 ms (CI 22.7–26.0), p95 30.2, max 32.7; YIN 27.7 (26.0–27.7), p95 32.7; ACF 55.6 (52.7–57.2), p95 119.3 (octave errors delay the first correct frame). 0 of 60 missed. This is the detector's share only; render path, capture and output buffers add to the KPI-01.FB definition (tone onset to pitch-indicator presentation).

## 4. Streaming through AT-02 (ML-E2 path VM-04, clean-harm, 11 songs)

Each song (peak-normalised to 0.5, preceded by a click at 0.25 s and 1.0 s of lead-in) is played with `pw-cat` into the AT-02 virtual microphone `usn_at02_mic`, recorded from its monitor, and the streaming trackers run on the capture. The click gives the per-capture offset (capture start lead 500 ms + PipeWire stream start); frames are shifted by it before scoring and by W/2 for *comp*. The tracker is fed the stored capture afterwards (not live), so tracker CPU is not part of this measurement.

| Run | loopback offset incl. 500 ms recorder lead, ms (min / median / max) | Candidate | RPA raw | RPA comp | octave error | voicing recall / FA (comp) | onset e median / p95 \|e\| ms (comp), n | detector latency median ms [CI], p95 |
|---|---|---|---|---|---|---|---|---|
| `dr-ex04-p1-at02-a` (recorded while RC-SIM CPU attempts and other jobs ran) | 554.7 / 576.0 / 597.3 | yin | 0.887 [0.807, 0.937] | 0.957 [0.927, 0.979] | 0.000 | 0.966 / 0.042 | 7.0 / 36.0, 100 | 27.9 [26.0, 28.6], 32.1 |
| | | mpm | 0.889 [0.808, 0.938] | 0.957 [0.928, 0.979] | 0.000 | 0.966 / 0.042 | 6.7 / 36.0, 101 | 26.7 [25.3, 28.0], 31.7 |
| | | acf | 0.670 [0.558, 0.735] | 0.747 [0.687, 0.784] | 0.108 | 0.990 / 0.051 | 0.3 / 56.7, 111 | 55.3 [53.0, 56.7], 75.3 |
| `dr-ex04-p1-at02-b` (re-recorded, host quieter on my side) | 597.3 / 597.3 / 640.0 | yin | 0.861 [0.788, 0.922] | 0.956 [0.880, 0.996] | 0.000 | 0.976 / 0.051 | 7.7 / 30.7, 99 | 25.9 [25.3, 27.7], 32.8 (1 of 60 missed) |
| | | mpm | 0.862 [0.788, 0.923] | 0.956 [0.880, 0.996] | 0.000 | 0.976 / 0.049 | 6.4 / 30.7, 98 | 25.9 [25.3, 27.3], 30.3 (1 missed) |
| | | acf | 0.631 [0.526, 0.710] | 0.728 [0.660, 0.785] | 0.114 | 0.981 / 0.068 | 1.3 / 69.0, 112 | 55.3 [55.3, 57.7], 115.3 (1 missed) |

Direct streaming (§3.1, no loopback) gave YIN 0.985 and MPM 0.992 RPA comp, so the loopback path costs about 3 points of RPA at identical detector settings; ranking, octave errors (0.000), detector latency (25.9–27.9 ms) and the onset bias after compensation (+6–8 ms) are unchanged. The loss is **not explained**: the offset estimate is per capture and quantised in PipeWire steps (21.3 ms; spread 42.7 ms in run b), so a sub-quantum offset error or drift between the click at the start and the song later in the capture is the leading `[HYPOTHESIS]`; capture-discontinuity checks (`usn-audio discontinuity`) were not run on these captures. Offsets that move by whole quanta between captures are the reason the product needs per-session latency calibration (KPI-01.RTL, AT-02 gives the software path only).


## 5. CPU share in RC-SIM LC-1

Workload: stream 120 s of clean-harm DS-SYN through the candidate (10 ms hop, one thread, `OMP/OPENBLAS/MKL/NUMBA_NUM_THREADS=1`; pYIN offline), inside `usn-rcsim run --lc LC-1` (PID-in-scope, CPUs 2–5, quota 200 %, demand-aware SCHED_IDLE ballast). *CPU share* = process CPU seconds of the detection loop (`time.process_time()`, excludes interpreter start and imports) per audio second, in % of one core. *Wall share* = loop wall time per audio second; unlike CPU time it includes the time the scope is throttled, so it is the figure that reflects the profile's slowdown ([rc-sim-v0.1.1-ballast](rc-sim-v0.1.1-ballast.md)). `noop` = same block loop without detection. The scope's own `cpu_usage_s` counts the ballast spin and is not used.

### 5.1 Hygiene-valid runs (`v6`, 2026-12-05)

Profile rc-sim/0.1.2-uncalibrated, `usn-rcsim` with the [#384](https://github.com/naturelle137/UltraStar-nova/issues/384) accounting fix, commits 080c10c (yin-3) and 816ecc4 (all others; same experiment and `usn-rcsim` code). Nothing was paused or frozen: a run was started only after a 3 s window with host and CPU-group busy share at most 8 %, then took the RC-SIM host lock. All 15 runs that executed are valid, none has a scope violation.

| Method | Run ids `dr-ex04-cpu-v6-…` | CPU share % per run | median | wall share % per run | median | non-scope CPU, host / group % max (limit 10) |
|---|---|---|---|---|---|---|
| acf (stream) | acf-11, -15, -19 | 1.31, 1.42, 1.41 | 1.41 | 2.42, 2.66, 2.73 | 2.66 | 2.1 / 2.8 |
| yin (stream) | yin-3, -12, -16 | 1.64, 1.62, 1.64 | 1.64 | 3.10, 3.07, 3.22 | 3.10 | 6.0 / 6.1 |
| mpm (stream) | mpm-13, -17, -20 | 2.80, 2.79, 2.78 | 2.79 | 5.34, 5.26, 5.25 | 5.26 | 6.5 / 3.3 |
| pyin (offline, librosa) | pyin-18, -21, -23 | 3.91, 3.77, 3.75 | 3.77 | 8.21, 7.14, 6.92 | 7.14 | 4.0 / 3.2 |
| noop (baseline) | noop-22, -24, -25 | 0.002, 0.002, 0.002 | 0.002 | 0.005, 0.002, 0.005 | 0.005 | 5.6 / 1.4 |

Run records: `dr-ex04-cpu-v6-acf-11`, `dr-ex04-cpu-v6-acf-15`, `dr-ex04-cpu-v6-acf-19`, `dr-ex04-cpu-v6-yin-3`, `dr-ex04-cpu-v6-yin-12`, `dr-ex04-cpu-v6-yin-16`, `dr-ex04-cpu-v6-mpm-13`, `dr-ex04-cpu-v6-mpm-17`, `dr-ex04-cpu-v6-mpm-20`, `dr-ex04-cpu-v6-pyin-18`, `dr-ex04-cpu-v6-pyin-21`, `dr-ex04-cpu-v6-pyin-23`, `dr-ex04-cpu-v6-noop-22`, `dr-ex04-cpu-v6-noop-24`, `dr-ex04-cpu-v6-noop-25`.

**Repeat window `v4` (2026-12-03, corroboration).** Agent scheduler paused, other agent jobs and containers frozen; profile rc-sim/0.1.1-uncalibrated, commit ee5b55a (same measurement loop), `usn-rcsim` without the #384 fix. 15 runs (three per method incl. noop) stay valid after the correction in §5.3, one (mpm-13) is invalid (group 10.5 %). CPU share medians: ACF 1.40, YIN 1.63, MPM 2.79, pYIN 3.82 (wall 2.40, 2.86, 5.28, 7.33), within 0.05 points of `v6` in CPU share.

Run records: `dr-ex04-cpu-v4-acf-1`, `dr-ex04-cpu-v4-acf-6`, `dr-ex04-cpu-v4-acf-11`, `dr-ex04-cpu-v4-yin-2`, `dr-ex04-cpu-v4-yin-7`, `dr-ex04-cpu-v4-yin-12`, `dr-ex04-cpu-v4-mpm-3`, `dr-ex04-cpu-v4-mpm-8`, `dr-ex04-cpu-v4-mpm-13`, `dr-ex04-cpu-v4-mpm-16`, `dr-ex04-cpu-v4-pyin-4`, `dr-ex04-cpu-v4-pyin-9`, `dr-ex04-cpu-v4-pyin-14`, `dr-ex04-cpu-v4-noop-5`, `dr-ex04-cpu-v4-noop-10`, `dr-ex04-cpu-v4-noop-15`.

### 5.2 All attempts with a CPU value (invalid values are not evidence)

| Method | attempts | tool-valid | CPU share % (min / median / max) | wall share % (min / median / max) | non-scope CPU, host % (min–max) |
|---|---|---|---|---|---|
| acf (stream) | 34 | 7 | 1.31 / 2.22 / 2.56 | 2.13 / 2.61 / 3.82 | 0.0–90.0 |
| yin (stream) | 37 | 7 | 1.62 / 2.60 / 3.01 | 2.59 / 3.05 / 3.91 | 0.0–88.9 |
| mpm (stream) | 36 | 6 | 2.76 / 5.10 / 5.80 | 4.65 / 5.63 / 7.69 | 0.0–88.9 |
| pyin (offline, librosa) | 34 | 6 | 3.75 / 8.27 / 18.63 | 6.91 / 10.70 / 20.34 | 0.0–89.3 |
| noop | 34 | 7 | 0.00 / 0.00 / 0.00 | 0.00 / 0.00 / 0.01 | 0.0–94.6 |

Every recorded attempt (200: 175 with a CPU value, 25 without) is in `dr-ex04-part1.json` (`cpu_runs_rcsim_lc1`); attempts that timed out waiting for the host lock executed nothing and are not listed. No attempt had a scope violation. Host figures of runs without the #384 fix (all but `v6`) are subject to §5.3. Run selection:

| Runs | How attempts were started | Attempts / tool-valid | Harness commit |
|---|---|---|---|
| `v1` | back to back; from run number 201 only after a 2 s whole-host busy share of at most 8 % | 118 / 3 | yin-202 61513fe, acf-113 and noop-115 ec3c97d |
| `v2` | window with the agent scheduler paused and other agent jobs, their containers and the file indexer frozen; **no CPU value** stored | 25 / 15 | 4724a13 |
| `v3` | second such window; other load stayed on the host | 25 / 0 | 4724a13 |
| `v4` | third such window (§5.1) | 16 / 15 | ee5b55a |
| `v5` | 3 s whole-host busy share at most 8 %, nothing paused | 1 / 0 | 4724a13 |
| `v6` | §5.1 | 15 / 15 | 080c10c, 816ecc4 |

### 5.3 Host-wide hygiene figure of runs without the #384 fix

In the `v1`..`v5` records the scope CPU is subtracted twice, so `hygiene.host_nonscope_pct` reads too low by up to the scope's share of host CPU and clamps at 0.0. The group figure is unaffected. Correction and re-check rule: [double-subtracted scope CPU](README.md#rc-sim-records-with-double-subtracted-scope-cpu).

| Runs | Effect |
|---|---|
| `v1` tool-valid (3) | **unconfirmed** (records and scope CPU not preserved); not used for any result |
| `v2` tool-valid (15), `v4` tool-valid (15) | hold: corrected host figure at most 9.95 % (`v2`) and 9.91 % (`v4`), within the limit |
| invalid runs | stay invalid (recorded host figures are lower bounds) |

Assessment `[PROPOSAL]`, `v6` runs: every candidate costs below 4 % of one core as CPU time and below 8.5 % as wall time in a numpy prototype, so CPU share gives no sign of stopping any of them at LC-1 (stop criterion "CPU share prevents LC-1 F" not triggered). Order by cost: ACF < YIN < MPM < pYIN; the per-method CPU ranges of the three runs do not overlap. The result is indicative: RC-SIM is uncalibrated (f_core `[HYPOTHESIS]`, until WP-M1-25 L2), a native/product-stack implementation is unmeasured, and n = 3 gives no interval beyond the listed range. Outside RC-SIM, Python CPU per audio second over the whole evaluation was ACF 1.4 %, YIN 1.7 %, MPM 2.8 %, pYIN 4.7 % (clean-harm, tracking only; context, not acceptance evidence).


## 6. Limits, validity, residual bias (R-07)

- **Synthetic input only.** Harmonic tones are not a singing voice (no formants, breathiness, glides, vibrato irregularity, consonants, reverberation); real voices lower RPA for every method. The F value for sung input (RPA ≥ 0.90) needs DS-REC-R (part 2, M2). Results here rank methods, they do not prove the product meets F.
- **Reference.** Exact synthesiser f0 per 10 ms; note boundaries are hard steps (a voice glides), which inflates boundary errors for all methods equally. RPA interior is a diagnostic, not a KPI.
- **n = 11 songs, 4–9 s each**, from synthetic DS-FIX melodies (narrow pitch range before transposition: MIDI 56–64); song-level CIs are wide for YIN/MPM differences and pYIN (few songs dominate). No paired comparison between MPM and YIN was run; the ranking between them is not statistically supported except in the cells named in §1.
- **Parameters fixed a priori** (no tuning iteration was run: the first full run met F in the headline cells, so ADR-0013 "two iterations below noise" did not trigger). Thresholds (YIN 0.15/0.2, MPM 0.93/0.8, ACF 0.5, RMS gate −60 dBFS) and the shared onset rule are `[PROPOSAL]`; part 2 should tune on DS-REC-R dev data only.
- **CPU** (§5): three runs per method on one development PC under an uncalibrated profile; Python/numpy prototype cost, not product cost; pYIN is measured offline and is not comparable as a live path. **AT-02 loopback** offset resolution = PipeWire quantum (1024 samples, 21.3 ms steps).
- **Not run.** aubio 0.4.9 (GPL-3.0, admissible per ADR-0001): `uv run --with aubio` failed to build against numpy 2.3.4 / CPython 3.13 (C extension `ufuncs.c` compile error); not retried with a system package because host uv only (ADR-0021). Neural f0 (CREPE, torchcrepe, PESTO, SwiftF0): eval-only because of research-only/NC training data (technology-candidates.md TCN-05), not needed because the classical family met F in the headline conditions; FCPE and SPICE unverified; RMVPE excluded (no licence). The WP's stop rule (CPU share prevents LC-1 F → small neural f0) was not triggered.
- **Register (ADR-0027).** No new register row is required: used items are own code (EUPL-1.2), numpy (BSD-3-Clause) and librosa (ISC) as dev/eval tooling whose output enters evidence (ADR-0027 (e) covers only strong copyleft/NC/unknown), per-call `uv --with` packages outside `uv.lock`; no weights, no corpus audio, no media committed. aubio (GPL-3.0) was not used, so no row. A product adoption of any candidate needs its row at DR-AD02.
- **Maturity.** No level credited (GOV-V2). This report is ML-E2 tooling evidence on DS-SYN for ML-F2; ML-C2 L1 needs the product's live contour, L2 needs DS-REC-R and the method ADR.

## 7. Hand-off to part 2 (M2, DS-REC-R + ADR)

1. Re-run `dr_ex04.py eval` with the DS-REC-R reference tracker output as truth; same candidates, same parameters first, then one tuning iteration on dev data.
2. Add the two near-ties MPM and YIN to a paired per-song comparison (KPI-G07) and, for voicing at boundaries, test a hangover/lookahead hysteresis (voicing recall is the only gap to F).
3. Measure a native implementation in RC-SIM LC-1 once the stack (DR-AD01) is fixed (workload as in §5, `dr_ex04.py cpu`).
4. Streaming path through the product's real capture (AT-02 with the product binary) to replace the harness's post-hoc analysis of the loopback capture.

## 8. Reproduce

`experiments/DR-EX04-live-pitch/README.md`. Run ids: `dr-ex04-p1-eval-b` (offline + streaming, 77 performances × 10 candidate variants), `dr-ex04-p1-at02-a`, `dr-ex04-p1-at02-b` (AT-02), `dr-ex04-cpu-v1-*` to `-v6-*` (RC-SIM attempts). The aggregated machine-readable results are in `dr-ex04-part1.json` next to this file (no per-song truth, audio or text).
