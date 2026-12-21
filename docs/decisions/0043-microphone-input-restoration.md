---
id: ADR-0043
title: "Microphone input restoration: one restoration crate, a chart-blind score front (declipper, DC blocker, 60 Hz high-pass) and a monitor front (declipper, low-band guard, breath dip) for the player voice"
status: accepted
date: 2026-12-18
authority: cto
reversibility: high
traces: [VIN-01..VIN-04, VIN-F01..VIN-F12, VIN-N01..VIN-N07, VIN-P01..VIN-P09, DR-IF07, DR-AP03, ADR-0031]
---

## Context

The owner's SingStar takes (DS-REC-I, 6 takes, wired USB adapter) clip hard in the hardware: every take hits one ceiling at -5.7 dBFS (hardware clip, then software gain), with drooping plateaus of up to ~6 ms; in the loudest take ~17 % of all samples lie in the clipped region (99 % of the runs < 2.5 ms). Their low band (< 160 Hz) over the voice band (300 Hz - 3 kHz) has a median of -1 dB per 10 ms block, against -14..-25 dB in produced vocal stems (proximity effect, plosives, breath wind). The player voice (#760) put this straight onto the speakers; scoring read the raw capture. The owner wants honest scoring that does not punish bad microphones and a speaker voice of studio/live quality at minimal latency.

## Decision

1. **One crate** `usn-restore` (product/core/crates/restore): causal, sample by sample, no allocation after construction, chunking-independent. Offline tool `usn-restore score|monitor IN.wav OUT.wav` for evaluation and A/B files.
2. **Declipper.** Detection per polarity by a leaky amplitude histogram (0.25 dB bins, ~4 s): the densest 0.5 dB in the top 1.5 dB must hold >= 4x (on) / 2.5x (off) the density of the 1.5 dB below it. While detected, runs above 93 % of the ceiling are replaced by a cubic Hermite curve between the intact neighbours (never below the measured value, cap +9.5 dB). Look-ahead 3 ms (default latency unchanged). A run that reaches the look-ahead is extrapolated instead: a linear predictor (autocorrelation LPC, order 24, from ~5 ms before the run) continues the signal sample by sample, so no sample leaves with the plateau; when the run ends the gap to the first good sample is blended out (raised cosine) over the last samples of the run still in the buffer. Same floor (measured value) and cap as the cubic repair; runs longer than 10 ms stay as they are. Rejected: a longer look-ahead (adds latency to every user; only an opt-in would be allowed).
3. **Score front** (in `capture::Live`, before the MPM detector): declipper, DC blocker, 2nd-order high-pass 60 Hz (below `F0_MIN_HZ` 70 Hz). It never reads the chart. The look-ahead delays frame delivery by 3 ms; time stamps are unchanged (the priming samples are dropped).
4. **Monitor front** (in `voice::Voice`, before pitch correction): declipper, DC blocker, low-band guard (low shelf 200 Hz: plosive/thump cut up to 24 dB for at most 150 ms per burst, detected on the undelayed input = 3 ms ahead; proximity cut of 70 % of the low/voice baseline above -8 dB, max 12 dB). The voice gate dips loud unvoiced sound without sibilant energy (< 35 % above 4 kHz; breath, rubbing) by 9 dB instead of passing it, once it has lasted 60 ms (a note onset is reported voiced 20-40 ms late).
5. **Not now:** thresholds calibrated on the microphone measurement series (`usn-miclab`, #795); mouth clicks, neural denoising (#796); echo cancellation for the player voice (#767); speaker bleed and level-dependent sensitivity in scoring are ADR-0044; target-system latency (VIN-P03, OQ-33).

## Evidence

- Score front on the 6 takes (product MPM, `usn.scoring` product rules, classic chart; declipper active in all 6): score change +0.07..+0.31 points of 100, frames voiced +0.1..+0.4 %, f0 of frames voiced in both arms: median |diff| 0.04-0.72 cents, > 50 cents in 0.05-0.40 % of frames. MPM was already largely robust to the clipping; the front recovers a few frames and does not inflate the score beyond that.
- No detection on 4 clean produced vocal stems (also with the extrapolation: 0 runs); declipper detection in 6 of 6 takes after settling.
- Long runs (#811), 6 takes, both fronts: runs longer than the look-ahead 0.17 % (159 of 92 843 in 01-normal1; 14..431 per take) unrepaired before, 0 after (all extrapolated, none beyond 10 ms). Score change per take 0.00 points (20.97, 29.58, 23.01, 30.74, 32.07, 42.69 unchanged), f0 of frames voiced in both arms: median |diff| <= 0.0001 cents, > 50 cents in 0 % of frames, voiced share +0.00..+0.02 %. The score stays inside the range above. A/B WAVs of the loudest 30 s of the loudest take (01-normal2, from 160.7 s: input, monitor before, monitor after): `$USN_WORK_DIR/declip-811/AB-01-normal2-loudest30s.*.wav`.
- Monitor front on the loudest 30 s of two takes: flat-top share of loud samples 57 % -> 10 % and 27 % -> 0.8 %; energy 3-8 kHz over 0.1-3 kHz -6.3 dB and -2.1 dB (fewer clipping harmonics, despite the low cut).
- Unit tests: natural singing (110-440 Hz, vibrato) untouched by the declipper (< 1 % error), hard clipping at 30-40 % repaired to < 75 % of the clipped error, plateaus of 3-5 ms (110-150 Hz, ceilings 12-20 %) extrapolated to < 75 % of the clipped error (error ratio 0.59, 0.71, 0.68 against 0.64, 0.74, 0.74 with the cubic curve alone; the clean signal is the reference; from 220 Hz on no plateau reaches 3 ms, those tones stay in the cubic repair), the same output for chunks of 1, 3, 7, 317 and the whole buffer, drooping sub-full-scale ceiling found; a 45 Hz plosive cut to < 35 % below 100 Hz with the voice after it unchanged; a bass-heavy voice gets > 5 dB proximity cut.

## Consequences

- The monitor look-ahead runs inside the PSOLA delay: player-voice latency unchanged above about 90 Hz (+3 ms with the opt-in short delay, [player-voice-latency](../evidence/reports/player-voice-latency.md)); scoring frames arrive 3 ms later in real time.
- Thresholds are first values from the takes and synthetic tests, not from a measurement of both microphone types; `usn-miclab` prepares that series.
