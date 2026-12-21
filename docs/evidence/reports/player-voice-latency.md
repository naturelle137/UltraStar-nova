---
id: player-voice-latency
wp: none (issue 798)
traces: ML-C1, R-19, R-20
date: 2026-12-19
---

# Player voice latency: PSOLA delay, buffers, CPU of two lanes (#798)

Development PC only. **Not measured: the target chain** (NUC → HDMI → TV → ARC → amplifier → speakers, §5). No KPI or maturity credit.

## 1. Switches (both off by default)

| Environment | Effect |
|---|---|
| `USN_VOICE_LATENCY=short` | PSOLA delay floor 1240 → 256 samples; the delay of a voiced sound then follows the sung period (about two periods). Unpitched sound uses 128-sample grains (480 by default) |
| `USN_AUDIO_BUFFER=128` | 128 frames per audio callback, output and capture (64..2048; default 256) |

Checked on the dev PC in the built game (`pw-dump`): output and capture stream request 256/48000 by default, 128/48000 with `USN_AUDIO_BUFFER=128`.

Off by default because the sound of the short delay and the dropout margin of 128 frames are not accepted: owner listening (§4) and the target system decide.

## 2. Delay budget at 48 kHz

| Part | Default | With both switches | Basis |
|---|---|---|---|
| Capture buffer + output buffer | 5.3 + 5.3 ms | 2.7 + 2.7 ms | nominal (requested size); device, driver and graph delay not measured |
| Capture backlog kept by drift control | about 2 ms | about 2 ms | code constant |
| Restoration look-ahead + PSOLA, voiced, median (§3) | 27.7..28.7 ms | 15.8..18.9 ms | measured in the algorithm |
| TV, ARC, amplifier | not measured | not measured | §5 |

The 3 ms look-ahead of the restoration front (ADR-0043) runs inside the PSOLA delay: the PSOLA floor is 144 samples lower, so the default chain is not longer than PSOLA alone (above about 90 Hz). With the short delay the floor hardly ever binds and the 3 ms come on top of two periods.

## 3. Delay and reconstruction on real singing

Three DS-REC-I takes (S1 01, 02, 03, `normal1`), restoration front and unshifted PSOLA, test `voice::tests::delay_on_a_take`. Delay: age of a voiced grain's source when heard, look-ahead included. SNR: per 10 ms block of sound against the restored input at the best constant lag (about 13,000..15,000 blocks per take).

| Take | Delay p10 / p50 / p90 ms, default | short | SNR p10 / p50 dB, default | short |
|---|---|---|---|---|
| 01 | 26.1 / 27.7 / 30.6 | 13.0 / 15.8 / 20.6 | 23.3 / 35.5 | 22.7 / 35.5 |
| 02 | 26.2 / 28.7 / 31.0 | 14.7 / 18.9 / 22.8 | 20.7 / 32.8 | 19.8 / 32.8 |
| 03 | 26.5 / 28.6 / 30.7 | 14.0 / 18.2 / 22.1 | 17.5 / 30.2 | 16.9 / 30.1 |

Reading: the median delay falls by 10..12 ms; unshifted reconstruction is at most 0.1 dB (median) and 0.9 dB (p10) lower. This says nothing about how pitch-corrected singing sounds: with less delay the source is heard closer to the newest pitch estimate, which covers older sound. Low voices gain little (at 80 Hz two periods are 25 ms).

## 4. Listening files (owner)

`$USN_WORK_DIR/runs/voice-latency-798/<take>.long.wav` and `.short.wav`: the same takes through the whole chain at slider 10, no chart. Not in the repository (owner audio).

## 5. Target chain (owner hardware)

1. Game settings on the NUC, Steam launch options of the game: `USN_VOICE_LATENCY=short USN_AUDIO_BUFFER=128 %command%`. Crackling: drop `USN_AUDIO_BUFFER` first.
2. TV (names differ by firmware, unverified): game mode on for the HDMI input of the mini PC; compare the sound output settings (PCM against passthrough) and ARC against eARC.
3. Chain delay: `usn-miclab session --mic <name> --only L1` with the microphone in front of a speaker, once per TV setting (VIN-F12).
4. Our share on top of the L1 figure: §2.

## 6. CPU, two lanes, RC-SIM

Tests `voice::tests::cpu_two_lanes` (whole vocal chain with restoration; two sung tones, one split microphone, both voices per callback, 4 s per preset and buffer) and `voice::tests::cpu_restoration` (one front alone, 30 s of a clipped tone), release build of commit `de4f93c9`, `usn-rcsim run --lc LC-1`, profile `rc-sim/0.2-uncalibrated`. Runs `voice-cpu-798-9`..`13`, all valid (non-scope CPU ≤ 0.9 % of the host and ≤ 1.4 % of the group, limit 10 %; ballast filled). Ranges over the five runs. Wall mean includes the slower core of RC-SIM; thread CPU time excludes the ballast, so on the simulated core allow about twice that.

| Item | Wall mean | Thread CPU |
|---|---|---|
| Two lanes, 256 frames (5.33 ms), presets 0..7 | 11..23 % of the buffer period | p99 ≤ 1.01, max ≤ 1.34 ms per buffer |
| Two lanes, 128 frames (2.67 ms), presets 0..7 | 11..19 % | p99 ≤ 0.69, max ≤ 1.07 ms |
| Restoration, monitor front, one lane | 0.46..0.55 % of a core | 0.25..0.28 % |
| Restoration, score front, one lane | 0.13..0.16 % of a core | 0.08 % |

Long clip runs (#811, extrapolation in the declipper): `cpu_restoration` now runs two 130 Hz tones, clipped at 0.5 (all runs within the look-ahead) and at 0.15 (almost every run longer: the worst case of the extrapolation path). Same test code before (main `0ef53f0c`) and after, release build, `usn-rcsim run --lc LC-1`, runs `declip-811-v4`..`v10`, valid ones only (the host was loaded by another job in `v1`..`v3`; discarded). Thread CPU, three valid runs before, four after, identical within 0.01 point inside each arm:

| Item | Before | After |
|---|---|---|
| Monitor front, runs within the look-ahead | 0.25 % | 0.25..0.27 % |
| Score front, runs within the look-ahead | 0.08 % | 0.08 % |
| Monitor front, every run longer | 0.25 % (plateau left as is) | 0.39 % |
| Score front, every run longer | 0.07..0.08 % | 0.21..0.22 % |

The extrapolation (LPC from the ~5 ms before the run, once per long run) costs at most 0.15 point of a simulated core per lane in this worst case; real takes have 0.17 % of such runs. Inside the VIN-P05 budget (M ≤ 2 %, S ≤ 0.5 %). The first LPC variant (order 32, 384 samples, double precision) took M 1.07 % and S 0.80 % and was replaced.

Reading: VIN-P05 (M ≤ 2 %, S ≤ 0.5 % of a core per lane) is met on the simulated core [HYPOTHESIS until RC-SIM-CAL]. With 128 frames the slowest buffer would take about 2.1 of 2.67 ms (twice the maximum): less margin than with 256 frames.

Measured with the default PSOLA delay. Not included: song mix, capture callback, pitch for scoring, the game itself. Dropouts with 128 frames are not measured (TL-K5 was measured with other buffer sizes).
