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

Off by default because the sound of the short delay and the dropout margin of 128 frames are not accepted: owner listening (§4) and the target system decide.

## 2. Delay budget at 48 kHz

| Part | Default | With both switches | Basis |
|---|---|---|---|
| Capture buffer + output buffer | 5.3 + 5.3 ms | 2.7 + 2.7 ms | nominal (requested size); device, driver and graph delay not measured |
| Capture backlog kept by drift control | about 2 ms | about 2 ms | code constant |
| PSOLA, voiced, median (§3) | 27.9..28.8 ms | 12.8..16.0 ms | measured in the algorithm |
| TV, ARC, amplifier | not measured | not measured | §5 |

The restoration front of ADR-0043 (3 ms look-ahead) is not on `main`; running it inside the PSOLA delay is open.

## 3. Delay and reconstruction on real singing

Three DS-REC-I takes (S1 01, 02, 03, `normal1`), unshifted PSOLA, test `voice::tests::delay_on_a_take`. Delay: age of a voiced grain's source when heard. SNR: per 10 ms block of sound against the input at the best constant lag (about 13,000..15,000 blocks per take).

| Take | Delay p10 / p50 / p90 ms, default | short | SNR p10 / p50 dB, default | short |
|---|---|---|---|---|
| 01 | 26.3 / 27.9 / 30.6 | 10.0 / 12.8 / 17.9 | 22.0 / 35.1 | 21.1 / 34.8 |
| 02 | 26.2 / 28.6 / 30.8 | 11.6 / 16.0 / 19.7 | 20.7 / 33.3 | 19.8 / 33.2 |
| 03 | 26.4 / 28.8 / 30.9 | 10.8 / 15.0 / 19.8 | 17.9 / 30.8 | 16.7 / 30.4 |

Reading: the median delay falls by 13..15 ms; unshifted reconstruction is at most 0.4 dB (median) and 1.2 dB (p10) lower. This says nothing about how pitch-corrected singing sounds: with less delay the source is heard closer to the newest pitch estimate, which covers older sound. Low voices gain little (at 80 Hz two periods are 25 ms).

## 4. Listening files (owner)

`$USN_WORK_DIR/runs/voice-latency-798/<take>.long.wav` and `.short.wav`: the same takes through the whole chain at slider 10, no chart. Not in the repository (owner audio).

## 5. Target chain (owner hardware)

1. Game settings on the NUC, Steam launch options of the game: `USN_VOICE_LATENCY=short USN_AUDIO_BUFFER=128 %command%`. Crackling: drop `USN_AUDIO_BUFFER` first.
2. TV (names differ by firmware, unverified): game mode on for the HDMI input of the mini PC; compare the sound output settings (PCM against passthrough) and ARC against eARC.
3. Chain delay: `usn-miclab session --only L1` with the microphone in front of a speaker, once per TV setting. The tool is not on `main` yet (ADR-0043 work, #795).
4. Our share on top of the L1 figure: §2.

## 6. CPU of the vocal chain, two lanes, RC-SIM

Test `voice::tests::cpu_two_lanes` (two sung tones, one split microphone, both voices per callback, 4 s per preset and buffer), `usn-rcsim run --lc LC-1`, profile `rc-sim/0.2-uncalibrated`. Run `voice-cpu-798-3`: **invalid for host hygiene** (25.6 % non-scope CPU, limit 10 %), so indicative only. Wall mean includes the slower core of RC-SIM; CPU p99 is thread CPU time without the ballast, so on the simulated core allow about twice that.

| Build | Buffer | Wall mean, % of the buffer period (presets 0..7) | CPU p99 / max per buffer |
|---|---|---|---|
| `main` + this change | 256 (5.33 ms) | 11..20 | ≤ 1.00 / 1.11 ms |
| `main` + this change | 128 (2.67 ms) | 11..18 | ≤ 0.65 / 0.75 ms |
| with restoration (local commit `4b406387`, not on `main`) | 256 | 11..31 | ≤ 1.24 / 1.25 ms |
| with restoration | 128 | 13..21 | ≤ 0.88 / 0.99 ms |

Measured with the default PSOLA delay. Not included: song mix, capture callback, pitch for scoring, the game itself. Dropouts with 128 frames are not measured (TL-K5 was measured with other buffer sizes).
