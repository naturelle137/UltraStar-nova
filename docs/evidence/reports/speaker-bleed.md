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
| -30 dBFS | 16 dB | 49–1315 | 0–13 | 10000 | 10000 | 1.00 (1.00–1.00) |
| -22 dBFS | 8 dB | 49–1315 | 0–13 | 8138 | 9241 | 0.88 (0.66–0.98) |
| -16 dBFS | 2 dB | 49–1315 | 0–13 | 2666 | 3169 | 0.68 (0.45–0.87) |

- Player alone and player on headphones: 10000 on every song at every level; delay found: 137 ms on every run.
- "Not judged" includes points the speakers earn for the player (the original vocals on the same notes), so the ratio overstates the player's loss.
- Cost when the singer is close to the speaker level: blocks where the speakers dominate are dropped. With the singer 16 dB above the speakers the loss is under 1 %.
- Points left with nobody singing: song 1: 9, song 6: 13 (at most 0.15 %); the synthetic acceptance tests hold exactly 0.

## Per song, speakers at -22 dBFS

| Song | nobody, not judged | nobody, judged | speakers: not judged | speakers: judged |
|---|---|---|---|---|
| 1 | 763 | 9 | 8993 | 8030 |
| 2 | 1105 | 0 | 9241 | 8138 |
| 3 | 375 | 0 | 9548 | 8987 |
| 4 | 536 | 0 | 9575 | 8087 |
| 5 | 1099 | 0 | 9682 | 6373 |
| 6 | 564 | 13 | 8587 | 8401 |
| 7 | 78 | 0 | 9692 | 8521 |
| 8 | 49 | 0 | 9067 | 8544 |
| 9 | 1315 | 0 | 8726 | 7438 |
