---
id: ADR-0044
title: "Scoring honesty: speaker sound is recognised by a linear echo canceller against the played song and scores nothing; the microphone sensitivity is automatic by default, derived from the noise floor"
status: accepted
date: 2026-12-19
authority: cto
reversibility: high
traces: [VIN-F08, VIN-F09, ADR-0043, PFS-44, PFS-47, DR-IF07, DR-IF08, DR-AP03, ADR-0031, ADR-0034]
---

## Context

With loudspeakers, the original vocals reach the microphone and score although nobody sings. The only guard was a fixed level gate (-30 dBFS), which in turn drops a singer far from the microphone or a quiet microphone (issue #797).

## Decision

1. **Reference** = the song as played (instrumental plus vocals at the current level), read at song time (`usn-core` `bleed.rs`). The canceller hears the raw capture, ahead of the level gate and the ADR-0043 score front. The player's own voice on the speakers is not part of it: it is a delayed copy of the singer, and cancelling it cancels the singing.
2. **Linear canceller as a judge.** Partitioned-block NLMS (16 kHz, 256 ms filter, foreground and background filter). A block is speaker sound when the predicted echo holds 1.5 times the energy of the rest (62 Hz – 2 kHz) **and** the block is no more than 6 dB above the learned speaker coupling (25th percentile of microphone over reference energy in the blocks the canceller explains, both held over the reverberation). Frames of speaker sound are unvoiced for the score and the frame log. The detector still reads the unchanged microphone signal: no nonlinear processing, no damage to a singer.
3. **Latency and drift.** A PHAT cross-correlation per 2 s window finds the echo delay (-0.3 s .. +0.7 s against the calibrated latency); the filter follows drift and moves when a new delay is confirmed.
4. **No echo, no judgement.** The canceller judges only after two windows show a correlation peak 18 times above the rest at the same delay. Headphones do not (singing in time with the original stays below it). Until then blocks count as sung; once the delay is found, the song is judged again from the start, so its first seconds do not stay in the score.
5. **Own thread** per capture lane; the result depends only on samples and song time (deterministic replay, DR-IF07). With speakers the live score can show the song's own points for the first seconds and drop them when the delay is found.
6. **Sensitivity** `audio.mic_sensitivity` 0 = automatic, the new default: threshold = noise floor (quietest 10 ms of the last 5 s) + 18 dB, bounded to -44 .. -30 dBFS, hence never stricter than the former default. With two singers automatic stays at -30 dBFS (the other singer's voice). Steps 1..10 are unchanged; a saved step is kept.

## Evidence

- `product/core/crates/usn-core/tests/speaker_bleed.rs` (simulated room: delay, 0.3 s tail, soft clipping, drift; product capture path and score): original vocals at full level and nobody singing score 0 at sensitivity auto, 5 and 10, also when the song starts with vocals, at delays -80..+520 ms, drift ±150 ppm, 16..48 kHz; a singer in unison keeps >= 97 % on headphones and >= 90 % with the speakers about 12 dB below the voice.
- Real songs (9 from a fixed sample of the owner corpus, simulated room, `examples/bleed_eval.rs`): 0..13 of 10000 with nobody singing (49..1315 without the judgement) ([speaker-bleed](../evidence/reports/speaker-bleed.md)).

## Alternatives considered

| Option | Why not |
|---|---|
| Score the echo-cancelled signal | residual of the original vocals is still pitched and scores below a low gate; a cancelled singer is possible (in unison with the reference) |
| Level gate only | cannot separate loud speakers from a quiet singer |
| Speech AEC (WebRTC AEC3, `module-echo-cancel`) | nonlinear suppression hurts singing; its reference is not the played mix of the game. Echo cancellation for the player voice on the speakers stays an owner investigation (#767 item 2) |
| Sensitivity calibrated per microphone | needs an owner step per microphone and room; the noise floor needs none |

## Consequences

- A singer quieter than or close to the speaker level loses points: see the report for the measured cost. Singing close to the microphone avoids it.
- Not measured: a real room, TV and microphone (owner check in PFS-44); level-versus-distance series (#795) may move the bounds of item 6.
- CPU on the development PC: the judge thread of one lane takes 3.2 s per 207 s of song with an echo (1.6 % of a core), 0.6 s without. Not measured in RC-SIM.
- Without a song audio (none today) nothing is judged.
