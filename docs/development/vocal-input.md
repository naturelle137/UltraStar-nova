---
id: vocal-input
status: approved
date: 2026-12-18
traces: [ADR-0043, ADR-0044, ADR-0031, DR-IF07, DR-AP03, ADR-0018]
prefix: VIN-
---

# Vocal input: requirements for the microphone signal (scoring path, player-voice path)

SSOT for what the product does with the microphone signal before scoring and before the speakers. It covers functional (F), non-functional (N) and performance (P) requirements: each has an ID, a threshold, the method that verifies it, and its state on main. The design is in ADR-0043. The player-voice chain after the restoration (PSOLA, presets, howl suppressor) is #760/#765. Follow-ups are #795, #796 and #767.

Paths: **S** = scoring (`capture::Live` → MPM → scoring). **M** = player voice / monitor (`voice::Voice`, output callback). **T** = tooling (`usn-miclab`, `usn-restore`).

## 1. Principles

| ID | Principle | Marker |
|---|---|---|
| VIN-01 | S measures what was sung. Restoration on S never reads the chart, the target notes or the song audio; it only removes what is not the voice and undoes damage done by the microphone hardware. The speaker-bleed judgement (ADR-0044) is not restoration: it reads the song audio, changes no sample and only decides which moments count. | [DECISION] ADR-0043 |
| VIN-02 | A worse microphone (clipping, rumble, handling) must not cost points; a worse singer must. | [SOURCE] owner 2026-12-18 |
| VIN-03 | M aims at studio/live quality, dry by default (reverb only by preset), with minimal latency. Dev PC first; target system after the owner accepts the concept there. | [SOURCE] owner 2026-12-18 |
| VIN-04 | The raw capture stays available for diagnosis (`--usn-record-wav` records before gate and restoration). | [DERIVED] |

## 2. Functional requirements

| ID | Path | Requirement | Verification | State |
|---|---|---|---|---|
| VIN-F01 | S | DC offset and content below 60 Hz removed (2nd-order high-pass, below `F0_MIN_HZ` 70 Hz) | `the_score_front_removes_offset_and_rumble_but_keeps_the_singing_range` (20 Hz < -16 dB, 82 Hz > -3 dB) | done |
| VIN-F02 | S, M | Hardware clipping detected per polarity at any ceiling level (also below full scale, drooping plateau) and repaired while detected | `hard_clipping_is_found_and_repaired_closer_to_the_original`, `a_ceiling_below_full_scale_with_droop_is_found`; 6/6 DS-REC-I takes detected | done |
| VIN-F03 | M | Plosive/handling thump in the low band cut (detected 3 ms ahead), max 150 ms per burst; a sustained low note is no burst | `a_plosive_thump_is_cut_and_the_voice_after_it_is_not` | done |
| VIN-F04 | M | Proximity effect: low band above the reference reduced (70 % of excess, ≤ 12 dB, τ ≈ 0.4 s) | `a_bass_heavy_close_voice_gets_a_proximity_cut` | done; reference value to calibrate (#795) |
| VIN-F05 | M | Loud unvoiced sound without sibilant energy (breath, rubbing) dipped by 9 dB, not muted, after 60 ms (note onsets before the pitch tracker reports them keep their level); sibilants (≥ 35 % energy > 4 kHz) and the 150 ms after voicing pass | code review (`voice.rs` gate) | done; no unit test, calibrate on miclab S5/S6 (#795) |
| VIN-F06 | M | Mouth clicks / lip smacks repaired | — | open #796 |
| VIN-F07 | S, M | Clip runs longer than the look-ahead (up to 10 ms) extrapolated and blended into the signal after the run, default latency unchanged | `runs_longer_than_the_lookahead_are_extrapolated_and_closer_to_the_original` (110-150 Hz, runs 3-5 ms: error < 75 % of the clipped), `long_runs_are_chunking_independent` (1, 3, 7, 317), `a_run_beyond_the_extrapolation_limit_is_left_as_measured`; 6/6 takes: 0 unrepaired runs | done |
| VIN-F08 | S | Speaker bleed (original vocals, player voice) does not score when nobody sings | `the_original_vocals_on_the_speakers_score_nothing`, `the_song_itself_in_the_microphone_scores_nothing` (ADR-0044) | done in simulation; owner check on real speakers (PFS-44) |
| VIN-F09 | S | Level gate threshold follows microphone and distance (noise floor or calibration) | `the_automatic_gate_follows_the_noise_floor_within_its_bounds` (ADR-0044: noise floor) | done; bounds to check against the level-versus-distance data (#795) |
| VIN-F10 | T | `usn-restore score\|monitor IN OUT`: offline run of either front, aligned output, stats as JSON | used for the ADR-0043 evidence | done |
| VIN-F11 | T | `usn-miclab tuner`: live note, cents, bar ±200 c, green ±50 c, yellow ±100 c, hold timer, CLIP warning, `--any-octave` | `tools/tests/test_miclab.py` (pure functions); not yet with a real mic | done |
| VIN-F12 | T | `usn-miclab session/analyze/devices/guide`: guided series S0–S9 + L1 (distance, loudness, plosives, sibilants, breath, handling, clicks, singing, loopback latency), report per mic and compared | `test_miclab.py`; virtual devices only | done; owner run #795 |

## 3. Non-functional requirements

| ID | Requirement | Threshold | Verification | State |
|---|---|---|---|---|
| VIN-N01 | Real-time safety on M | no allocation, lock, I/O or unbounded loop per sample after construction | code review; `usn-restore` has no dependency on I/O in the lib | met |
| VIN-N02 | Determinism (DR-IF07) | output identical for any chunking; same samples → same frames | `the_score_front_is_chunking_independent_…`, `replay_frames_equal_offline_analysis_whatever_the_chunking` | met |
| VIN-N03 | Scoring honesty of S restoration (VIN-01/02) | on recorded takes: score change ≤ 0.5 points of 100 per take; f0 of frames voiced in both arms: median change ≤ 1 cent, > 50 cents in ≤ 0.5 % of frames | `usn-restore score` + `usn-pitch` + `usn.scoring` on DS-REC-I (ADR-0043 §Evidence): ≤ 0.31 points, ≤ 0.72 cents, ≤ 0.40 % | met (n = 6 takes, 1 singer, 1 mic type) |
| VIN-N04 | No false declip | clean produced vocals: detection share 0; synthetic natural singing 110–440 Hz: ≤ 2 % of samples, error ≤ 1 % RMS | 4 stems → 0; `natural_singing_is_left_alone` | met |
| VIN-N05 | Transparency of M without defects | normal-distance voice through the low-band guard: error ≤ 2 % RMS, bursts ≤ 10 ms per 4 s | `a_voice_at_normal_distance_passes_unchanged` | met |
| VIN-N06 | Robustness | any rate 8–192 kHz (detection counts scale with the rate); non-finite input → 0, input clamped to ±16; silence → exact zeros (no subnormal floats in the callback); an offset is no bass | `silence_after_sound_ends_in_exact_zeros_and_corrupt_input_is_harmless`, `an_offset_is_no_bass` | met (8/192 kHz not unit-tested) |
| VIN-N07 | Licence | own code EUPL-1.2; algorithm from literature (Laguna & Lerch 2016 short-gap case), no copied code | REUSE lint | met |

## 4. Performance requirements

| ID | Requirement | Threshold | Measured | State |
|---|---|---|---|---|
| VIN-P01 | Latency added to M by restoration | ≤ 3 ms | 3.0 ms fixed look-ahead (144 samples at 48 kHz), inside the PSOLA delay above about 90 Hz; on top of it with the short delay ([player-voice-latency](../evidence/reports/player-voice-latency.md) §2) | met |
| VIN-P02 | Monitoring latency end to end, dev PC | no increase beyond VIN-P01 over the state the owner accepted (#765) | not measured acoustically; `usn-miclab session --only L1` | [OPEN] #795 |
| VIN-P03 | Monitoring latency, target system (NUC → HDMI → TV → ARC → amp) | owner acceptance [OPEN]; `usn-miclab session --only L1` in front of a speaker ([player-voice-latency](../evidence/reports/player-voice-latency.md) §5) | — | [OPEN] OQ-33, owner check in PFS-44 |
| VIN-P04 | Delivery delay of S frames added by restoration | ≤ 5 ms, time stamps unchanged | 3 ms; stamps unchanged (`Live` drops the priming) | met |
| VIN-P05 | CPU of restoration | M ≤ 2 % and S ≤ 0.5 % of one N250 core per lane | dev PC i9-10900K, offline incl. WAV I/O: M 0.24 %, S 0.07 % of one core (266 s take); RC-SIM (five valid runs): M ≤ 0.55 %, S ≤ 0.16 % of a simulated core; with the extrapolation, worst case (every run longer than the look-ahead) M 0.39 %, S 0.22 % thread CPU ([player-voice-latency](../evidence/reports/player-voice-latency.md) §6) | [HYPOTHESIS] met on N250 (RC-SIM uncalibrated) |
| VIN-P06 | Declip coverage | ≥ 99 % of clip runs repaired on loud takes (within the look-ahead by the cubic curve, longer ones up to 10 ms by extrapolation, VIN-F07) | 100 % on 6 takes; 99.83 % within the look-ahead (01-normal1: 159 longer of 92 843, 0.17 %, now extrapolated) | met |
| VIN-P07 | Declip effect | flat-top share of loud samples reduced ≥ 70 % on the loudest 30 s | −82 %, −97 % (two takes) | met |
| VIN-P08 | Plosive suppression | thump below 100 Hz ≥ 9 dB down, voice 0.5 s later within 5 % RMS | unit test (< 0.35 ⇒ ≥ 9.1 dB) | met |
| VIN-P09 | Tuner response (T) | display update ≥ 15 Hz, window ≤ 50 ms | 20 Hz, 43 ms | met |

## 5. Measurement data and re-run

- Takes: `$USN_WORK_DIR/ds-rec-i/takes/` (consent: local evaluation only). Stems for VIN-N04: the owner's proto songs (outside the repo).
- Re-run VIN-N03: for each take, run `usn-restore score TAKE OUT`, then `usn-pitch` on raw and on OUT, then `usn.scoring.score(classic, track, rules=PRODUCT_RULES)`, shifted by `song_start_s` (as in `usn.k6r`).
- A change to a threshold in `usn-restore` re-runs VIN-N03, N04, P06 and P07 and updates the measured column in the same PR.
