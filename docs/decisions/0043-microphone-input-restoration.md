---
id: ADR-0043
title: "Microphone input restoration: one restoration crate, a chart-blind score front (declipper, DC blocker, 60 Hz high-pass) and a monitor front (declipper, low-band guard, breath dip) for the player voice"
status: accepted
date: 2026-12-18
authority: cto
reversibility: high
traces: [DR-IF07, DR-AP03, ADR-0031]
---

## Context

The owner's SingStar takes (DS-REC-I, 6 takes, wired USB adapter) clip hard in the hardware: every take hits one ceiling at -5.7 dBFS (hardware clip, then software gain), with drooping plateaus of up to ~6 ms; in the loudest take ~17 % of all samples lie in the clipped region (99 % of the runs < 2.5 ms). Their low band (< 160 Hz) over the voice band (300 Hz - 3 kHz) has a median of -1 dB per 10 ms block, against -14..-25 dB in produced vocal stems (proximity effect, plosives, breath wind). The player voice (#760) put this straight onto the speakers; scoring read the raw capture. The owner wants honest scoring that does not punish bad microphones and a speaker voice of studio/live quality at minimal latency.

## Decision

1. **One crate** `usn-restore` (product/core/crates/restore): causal, sample by sample, no allocation after construction, chunking-independent. Offline tool `usn-restore score|monitor IN.wav OUT.wav` for evaluation and A/B files.
2. **Declipper.** Detection per polarity by a leaky amplitude histogram (0.25 dB bins, ~4 s): the densest 0.5 dB in the top 1.5 dB must hold >= 4x (on) / 2.5x (off) the density of the 1.5 dB below it. While detected, runs above 93 % of the ceiling are replaced by a cubic Hermite curve between the intact neighbours (never below the measured value, cap +9.5 dB). Look-ahead 3 ms; longer runs stay as they are.
3. **Score front** (in `capture::Live`, before the MPM detector): declipper, DC blocker, 2nd-order high-pass 60 Hz (below `F0_MIN_HZ` 70 Hz). It never reads the chart. The look-ahead delays frame delivery by 3 ms; time stamps are unchanged (the priming samples are dropped).
4. **Monitor front** (in `voice::Voice`, before pitch correction): declipper, DC blocker, low-band guard (low shelf 200 Hz: plosive/thump cut up to 24 dB for at most 150 ms per burst, detected on the undelayed input = 3 ms ahead; proximity cut of 70 % of the low/voice baseline above -8 dB, max 12 dB). The voice gate dips loud unvoiced sound without sibilant energy (< 35 % above 4 kHz; breath, rubbing) by 9 dB instead of passing it.
5. **Not now** (issues): acoustic echo cancellation, mouth-click repair, neural denoising, thresholds calibrated on the microphone measurement series (`usn-miclab`).

## Evidence

- Score front on the 6 takes (product MPM, `usn.scoring` product rules, classic chart): score change +0.00..+0.16 points of 100, frames voiced +0.1..+0.3 %, f0 of frames voiced in both arms: median |diff| 0.03-0.08 cents, > 50 cents in <= 0.06 % of frames. Scoring was already robust to the clipping; the front does not inflate it.
- No detection on 4 clean produced vocal stems; declipper detection in 6 of 6 takes after settling.
- Monitor front on the loudest 30 s of two takes: flat-top share of loud samples 57 % -> 10 % and 27 % -> 0.8 %; energy 3-8 kHz over 0.1-3 kHz -6.3 dB and -2.1 dB (fewer clipping harmonics, despite the low cut).
- Unit tests: natural singing (110-440 Hz, vibrato) untouched by the declipper (< 1 % error), hard clipping at 30-40 % repaired to < 75 % of the clipped error, drooping sub-full-scale ceiling found; a 45 Hz plosive cut to < 35 % below 100 Hz with the voice after it unchanged; a bass-heavy voice gets > 5 dB proximity cut.

## Consequences

- Player-voice latency +3 ms (look-ahead); scoring frames arrive 3 ms later in real time.
- Thresholds are first values from the takes and synthetic tests, not from a measurement of both microphone types; `usn-miclab` prepares that series.
