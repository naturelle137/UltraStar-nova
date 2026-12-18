---
id: speaker-bleed
status: final
date: 2026-12-19
traces: [ADR-0044, PFS-44]
---

# Speaker bleed on real songs (ADR-0044)

Aggregates and anonymous rows only; no song text, ids or audio.

## Method

- Tool: `product/core/crates/usn-core/examples/bleed_eval.rs`, product capture path (speaker judgement, level gate, pitch detector) and product score. Recompute per song: `cargo run --release -p usn-core --example bleed_eval -- SONG.txt AUDIO -22`.
- Sample: owner corpus folders in name order, every 40th from the third, the first 12; 9 have an `.mp3` and were run.
- Room (simulated): delay 137 ms, early reflections and a 0.3 s tail, soft clipping, capture clock +80 ppm. The full original recording (vocals at full level) on the speakers, scaled to the level in column 1 at the microphone.
- Player: synthetic voice on the chart notes, -14 dBFS. Sensitivity 5 (and 10 for "nobody").
- Not covered: real room, TV, microphone, human singer.

## Result (points of 10000)

| Speakers at the mic | singer above speakers | nobody sings, not judged | nobody sings, judged | player + speakers, judged (median) | player + speakers, not judged (median) | judged / not judged: median (range) |
|---|---|---|---|---|---|---|
| -30 dBFS | 16 dB | 33–1252 | 0–13 | 9898 | 10000 | 0.99 (0.94–1.00) |
| -22 dBFS | 8 dB | 33–1252 | 0–13 | 7406 | 8847 | 0.83 (0.65–0.96) |
| -16 dBFS | 2 dB | 33–1252 | 0–13 | 2377 | 3108 | 0.64 (0.42–0.85) |

- Player alone and player on headphones: 10000 on every song at every level; delay found: 137 ms on every run.
- "Not judged" includes points the speakers earn for the player (the original vocals on the same notes), so the ratio overstates the player's loss.
- Cost when the singer is close to the speaker level: blocks where the speakers dominate are dropped. From 16 dB above the speakers the loss is at most 6 %.
- Song 1 and song 9 keep 9 and 13 points with nobody singing (under 0.2 %); the synthetic acceptance test holds exactly 0.

## Per song, speakers at -22 dBFS

| Song | nobody, not judged | nobody, judged | speakers: not judged | speakers: judged |
|---|---|---|---|---|
| 1 | 747 | 9 | 8871 | 7406 |
| 2 | 1093 | 0 | 8682 | 7604 |
| 3 | 343 | 0 | 9478 | 8608 |
| 4 | 566 | 0 | 8798 | 7163 |
| 5 | 947 | 0 | 8972 | 5803 |
| 6 | 485 | 13 | 8433 | 8132 |
| 7 | 55 | 0 | 9261 | 6786 |
| 8 | 33 | 0 | 8847 | 8062 |
| 9 | 1252 | 0 | 8453 | 6796 |
