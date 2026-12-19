---
id: dr-ex14-process
evidence: ML-E4 (TL-K5, TL-K7, SP-K8 in RC-SIM LC-2/MD2 for three process models of background preparation and the unlimited worker, with and without the ballast, 30 DS-GATE-C songs)
wp: WP-M5-10
traces: DR-EX14, DR-AD11, DR-HW04, DR-M22, ML-F11, ML-A5, ML-A6, SP-K8, SP-K9, TL-P4, TL-K5, TL-K7, TL-K8, KPI-G33, LC-1, LC-2, BZ-19, ADR-0013, ADR-0018, ADR-0021, ADR-0045
date: 2026-12-19
commit: fresh arms one release build of main b76b9c1d (`v0.1.0-rc.1-48-gb76b9c1d6e67`); `real` with ballast from the runs of #749 §7 (builds a95ff7aa-dirty, b1284d43, 89dfe96a, some records without stamp)
---

# Process models for background preparation next to play under LC-2/MD2

Rules: [experiments/DR-EX14-process/README.md](../../../experiments/DR-EX14-process/README.md). Aggregates and song ids (first 8 hex digits of [gate-c-v1](../splits/gate-c-v1.json)) only: [dr-ex14-process.json](dr-ex14-process.json) (`compare.py`). Raw runs: `$USN_WORK_DIR/runs/proc-<arm>-<bal|nobal>[-r2]/chunks.jsonl`, `lc2u-*`, `lc2v-*`. Profile `rc-sim/0.2-uncalibrated`. No threshold is edited, no level is credited, no `passes` is claimed. Decision: [ADR-0045](../../decisions/0045-preparation-process-model.md).

## 1. Result

**No tested process model separates from the shipped one (rule 4); `capped` stays.** Coverage is complete (rule 6): 30 of 30 songs per arm and condition, each paired and with an eligible chunk.

- **LC-1 level (rule 1): no arm reaches it** in either condition (LC-1: 0 events in 8.73 h, [ac-p2-sync](ac-p2-sync.md)).
- **`pause-in-product`**: effect with ballast (5 events against 13), strongly worse without ballast (745 against 17; 26 of 30 songs with events), and not affordable there (RTF ratio 2.37 > 2.0).
- **`core-limit`** (two CPUs): no effect (with ballast 19 against 13; without ballast 20 against 17).
- **Label (rule 5): host spread.** The fresh `capped` with ballast differs from the `capped` of [#749](lc2-md2-tlk5-749.md) §7 on the same songs by 6 events (13 against 7) and 5 event songs (11 against 6); the rule allows 3 and 3. The with-ballast effect of the pause (13 to 5) is of the size of this spread.

| Arm | Cond | Counted songs | Events | Event songs | Exposure h | Start / later | vs shipped (n, fewer, more) | RTF p50 (n) | TL-K7 drift / display ok of songs, late events | LC-1 level | Effect | Cost ratio (RTF; songs/h at 0.5) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| real | ballast | 30 | 24 | 18 | 2.072 | 3 / 21 | 30, 6, 12 | 0.94 (30) | 28 / 29 of 30, 6 | - | - | - |
| capped (shipped) | ballast | 30 | 13 | 11 | 1.834 | 7 / 6 | - | 1.21 (30) | 30 / 30 of 30, 3 | no | - | - |
| pause-in-product | ballast | 30 | 5 | 5 | 1.834 | 3 / 2 | 30, 10, 4 | 1.85 (29) | 30 / 30 of 30, 5 | no | yes | 1.53; 0.58 |
| core-limit | ballast | 30 | 19 | 16 | 1.834 | 3 / 16 | 30, 5, 11 | 1.00 (30) | 28 / 30 of 30, 5 | no | no | 0.83; 1.09 |
| real | no ballast | 30 | 29 | 15 | 3.551 | 8 / 21 | 30, 9, 10 | 0.54 (39) | 30 / 30 of 30, 11 | - | - | - |
| capped (shipped) | no ballast | 30 | 17 | 14 | 2.694 | 4 / 13 | - | 0.64 (32) | 30 / 30 of 30, 0 | no | - | - |
| pause-in-product | no ballast | 30 | 745 | 26 | 3.151 | 3 / 742 | 30, 3, 25 | 1.52 (30) | 19 / 24 of 30, 0 | no | no | 2.37; 0.54 |
| core-limit | no ballast | 30 | 20 | 11 | 3.162 | 2 / 18 | 30, 11, 8 | 0.55 (35) | 29 / 30 of 30, 0 | no | no | 0.85; 1.08 |

Events and exposure are sums over all TL-K5-counted chunks (repeats and chunks of a busy host included); pairs compare events per counted chunk of a song. Start = at most 1 s after play start. Late events are never non-isolated; the 95 % upper bound of the late rate is at most 0.15 %.

**Sensitivity, eligible chunks only** (not the rule): the with-ballast figures do not change. Without ballast `core-limit` has 5 events against 13 and would meet rule 2 there, `pause-in-product` 719 against 13. The verdict is the same: `core-limit` fails with ballast, `pause-in-product` without.

## 2. Events per queue moment

Recorded, not decided. `handover` = within -1 .. +2 s of the finish of a queue job; `start` as above.

| Arm | ballast: start / handover / other | no ballast: start / handover / other |
|---|---|---|
| real | 3 / 17 / 4 | 8 / 17 / 4 |
| capped | 7 / 2 / 4 | 4 / 11 / 2 |
| pause-in-product | 3 / 0 / 2 | 3 / 0 / 742 |
| core-limit | 3 / 14 / 2 | 2 / 11 / 7 |

- With ballast, one CPU removes most hand-over events (2 against 17 unlimited); two CPUs do not (14).
- Start events (2 .. 8 per cell) remain in every arm, the paused one included: the competing hypothesis of the README is not refuted for this moment, and no arm separates there.

## 3. Without ballast, the paused arm drops single audio quanta

- Sources of its 745 events: captured output 741, backend xruns 5, capture timestamps 2 (sources can fall on one event). 34 of 52 counted chunks have events, 15 of them 10 or more (up to 108).
- Uncounted diagnostic chunks (`diag-pause-nobal*`, work directory and recording kept): songs `0800`, `7495`, `84b4` reproduce 71, 75 and 49 events, `7495` a second time 9, `018d` (63 in the counted chunk) 0. In the analysed recording (the 9-event one) 9 events are 256 frames (5.33 ms) of digital silence with unchanged alignment, plus one truncation at the end: the output misses a cycle, it is not a comparison artefact.
- Control without a queue (`diag-ctl-nobal`, `capped`, `--background 0`): `7495` 0, `0800` 0, `84b4` 1 events (the first two on a busy host). An idle host alone does not give these counts.
- **Cause not established.** The dropouts need the paused state (a stopped worker, held queue, waiting decode) on a host without the ballast. The diagnostic wrapper is not part of the repository.

## 4. Preparation time cost

Songs prepared per hour of play at a play share phi of the evening (rule 3 (c); songs of about 233 s). RTF outside play, one value per condition: 0.88 (ballast), 0.54 (no ballast).

| Arm | ballast phi 0.5 / 0.8 | no ballast phi 0.5 / 0.8 | Share of preparation time lost to play, ballast / no ballast |
|---|---|---|---|
| real | 16.9 / 16.6 | 28.5 / 28.6 | 0 (reference) |
| capped | 15.1 / 13.7 | 26.3 / 25.0 | 22 % / 16 % |
| core-limit | 16.4 / 15.8 | 28.3 / 28.3 | 6 % / 1 % |
| pause-in-product | 8.7 / 3.5 | 14.2 / 5.7 | 49 % / 65 % |

For an evening with play half of the time: the shipped model prepares about 15 songs per hour under the ballast, a paused model about 9, and at 80 % play about 3 to 6.

Also recorded (eligible chunks): scope memory peak median 3.0 .. 3.7 GiB, maximum 4.73 GiB (`real`, no ballast); worker share of the CPU time of game plus worker, median 0.60 .. 0.80 (SP-K9, TL-K8; not decided).

## 5. Verdicts

- **ADR-0013**: hypothesis (a paused or core-limited preparation keeps TL-K5 and TL-K7 at the LC-1 level) **rejected** for both candidates. Fallback as fixed in the README: `capped` stays, M5-C02 stays gated, the open events are carried by #749.
- **For the cto (ML-A5 / ML-A6, SR-DP09)**: no tested model reaches the LC-1 level at MD2 on this uncalibrated profile. No permanent redirect follows from this report (KPI-G33 guard); ML-A5/ML-A6 are not edited.
- **Reading of `core-limit` (assumption, to be confirmed by the cto)**: no CPU of the profile is free of the game, so the arm is the worker on two of the four product CPUs. A static partition of the game's own threads was not tested.
- **Remaining pairing of #749**: `real` against `capped` over 30 songs, per counted chunk: with ballast 21 against 13 events, without 12.7 against 12.4. The with-ballast pair of #749 §7 (20 against 7) is not reproduced in size by the fresh `capped`; without ballast the limit changes nothing.

## 6. Follow-up WP (cut at M5-RP6)

"Audio dropouts next to background preparation: find the missed cycle": trace the audio thread and the PipeWire graph (quantum misses) for the start events of the shipped model and for the paused-arm dropouts without ballast; compare on the shipped play path with stems (output comparison: [lc2-md2-tlk5-749](lc2-md2-tlk5-749.md) §8); remove the experiment switches `USN_EXPERIMENT_PLAY_PAUSE` and the numeric `USN_WORKER_PLAY_CPUS` from the product when the diagnosis no longer needs them. It does not change the process model before new evidence.

## 7. Deviations and limits

- **Rule 3 (c) changed during the run**: the registered RTF_out (preparations wholly after a song) cannot occur, because the harness samples only until the first job finishes; no arm could have been affordable. Changed after the first 5 chunks of stage 1, before any comparison was computed (README).
- **Second round**: four cells (`cf6c` `real` and `core-limit`, `8ae8` `capped`, `4ad3` `pause-in-product`, all no ballast) used their 4 tries on a busy host; they ran in runs `-r2` in the same job once the host was quiet.
- `real` with ballast is not interleaved with the other arms and mixes builds, some with a `-dirty` or missing commit stamp.
- Shared host: other agent jobs ran at times; without ballast many chunks were ineligible (their TL-K5 counts, their TL-K7 and RTF do not) and were repeated.
- The gate song is not separated before play (`USN_SEPARATE_READY=off` in every arm, `capped` included): the shipped play path with stems is not measured.
- One eligible chunk per song and cell, uncalibrated profile, one host; the NUC is not measured.
- Measured on main b76b9c1d; the player-voice and microphone changes merged afterwards (#799, #800, #801) are not in these figures.
