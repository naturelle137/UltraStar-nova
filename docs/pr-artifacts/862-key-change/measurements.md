<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: EUPL-1.2
-->

# #862 key change: fairness and cost (numbers only)

Tool: `cargo run --release -p usn-core --example keyshift_eval -- SONG.txt VOCALS [KEYS]`. Three DS-DEV songs, owner corpus, vocal stems separated with htdemucs (`work/runs/st1-rcsim-htdemucs-s{1,2,3}`). The stem is the microphone signal (live pitch, rules v1, difficulty normal); at key k the stem is shifted by `shift::shift_pcm` and scored against `Song::transpose(k)`. Songs are named by a hash of the folder name.

| Song | key 0 points | -3 | +3 | -6 | +6 |
|---|---|---|---|---|---|
| 492dce | 1698 | 83.7 % | 108.5 % | 96.5 % | 111.2 % |
| 2881ff | 5305 | 97.1 % | 97.2 % | 98.9 % | 103.0 % |
| 8dcb9a | 6707 | 99.8 % | 99.6 % | 99.2 % | 100.7 % |

Share of the original-key points. Within 3 % at ±3 st: 5 of 6 runs; 492dce is the outlier. Control, audio only (stem shifted by ±12 st, scored against the original song; the rules fold octaves, so a transparent shifter gives 100 %): 492dce 107.2 / 125.6 %, 2881ff 101.1 / 105.0 %, 8dcb9a 102.4 / 101.7 %. The control already moves by 5-25 % on 492dce, whose original-key score is 17 % of the maximum: its points are dominated by detection noise of the separated stem, not by the shift.

Without the shifted music the same notes score 86-712 points (the post-rc.2 review's 2-semitone figure is the same effect), so the key change is what keeps the score reachable.

Cost (dev PC under heavy shared load, load average 14-50, not the RC-SIM profile): 2.7-2.8 CPU seconds per stereo minute per stream (one channel measured on one thread, doubled), 5.6-6.7 s wall for a 4.4 min stem with two channel threads. A song with two stems costs about twice that once while it loads; the output callback is unchanged (the shifted samples are in memory like any song), so singing costs nothing extra.

Not done: judging the artefacts at ±6 by ear (no listening in an unattended job), the RC-SIM NUC profile run.
