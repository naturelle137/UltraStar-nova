<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX14 process: process models for background preparation next to play under LC-2/MD2 (WP-M5-10)

Disposable spike (ADR-0022): not imported by product or tools. Harness: `usn-lc2run` (WP-M5-07, `tools/src/usn/lc2run.py`), unchanged rules except the two new worker arms below. Results (milestone PR 2): `docs/evidence/reports/dr-ex14-process.md` and `.json`; decision: ADR "process model" (DR-AD11, authority cto). This README holds the rules; they are committed before the first counted chunk (smoke chunks, one per new arm, only check that an arm takes effect and are not counted). No threshold is edited, no level is credited, no `passes` claim, no permanent redirect (KPI-G33 guard).

| Field | Content |
|---|---|
| served capability | TL-P4 / BZ-19 (play stays undisturbed while the product prepares songs in the background; DR-AD11 input) |
| hypothesis | Preparation that is paused while a song plays (the product holds the queue and stops the worker and its in-process decode), or a worker limited to cores the game does not use, keeps TL-K5 and TL-K7 at the LC-1 level (0 events in 8.73 h, [ac-p2-sync](../../docs/evidence/reports/ac-p2-sync.md)) where nice 19, SCHED_BATCH and cgroup weight do not ([dr-ex14-priority](../../docs/evidence/reports/dr-ex14-priority.md)). Competing hypothesis ([#749](https://github.com/naturelle137/UltraStar-nova/issues/749), [lc2-md2-tlk5-749](../../docs/evidence/reports/lc2-md2-tlk5-749.md)): the events that remain with the one-CPU limit sit at the opening of the stream and come from memory changes, not from CPU time; then no process model separates from the shipped one at that moment |
| metric | deciding: TL-K5 events (per counted exposure hour, songs with >= 1 event, moments `start` <= 1 s after play start and `later`), TL-K7 (drift, late events, display Q window). Cost: SP-K8 RTF of the preparations, the share of preparation time lost to play, songs prepared per hour of play. Diagnostic: SP-K9 CPU shares |
| decision rule | below, fixed before the run |
| timebox | 2 jobs: stage 1 (with ballast) and stage 2 (without), both mandatory before the verdict, in the job of milestone PR 2; unfinished cells go to a further job |
| stop | ADR-0013 stop criteria; host not quiet for a whole job: report coverage and stop |
| fallback | the ADR records that no tested model reaches the LC-1 level: `capped` (shipped since #789) stays, M5-C02 stays gated, the open events are carried by #749; what that means for ML-A5/ML-A6 is stated for the cto (no edit here) |

## Arms (the worker process and the product; `usn-lc2run run --worker ARM`)

| Arm | Switch | What runs |
|---|---|---|
| `real` | `USN_WORKER_PLAY_CPUS=all` | the shipped worker without the CPU limit during play (the worker of WP-M5-07/08); nice 19; reference for the cost |
| `capped` (shipped since #789) | none | nice 19, the worker's threads on one CPU (the last of its set) while a song plays; the reference of every pair |
| `pause-in-product` | `USN_EXPERIMENT_PLAY_PAUSE=1` (`usn-core` `prepare.rs`, `queue.rs`, `platform::signal_process`) | while a song plays the queue starts no job, the running worker process is stopped (SIGSTOP) and the in-process decode waits; both continue when the play ends (the product reads `playing` per frame, so at the result screen); the time budget of a job does not run while it is stopped; the CPU limit of `capped` stays in force for a worker that is running |
| `core-limit` | `USN_WORKER_PLAY_CPUS=2` | like `capped` but the worker keeps two CPUs (the last two of its set) during play; the worker is at nice 19 and runs on all CPUs outside play |

`core-limit` reading (assumption, stated for the cto): the RC-SIM profile has four product CPUs (2-5) and gives the game, the audio threads and the ballast all of them, so no core is free of the game; "the cores the profile leaves free" is read as the half of the product CPUs that the game's own threads load least (low CPUs first: interrupts, main and audio threads, as in #789). The arm is the width sweep of `capped` (1 CPU) and tests whether one CPU is needed or two suffice; a static partition of the game's threads is not part of the arm (not in the product, and it would change the game's own CPU time, not the worker's). The switches are read only inside the product (`prepare.rs`); unset means shipped. The product has `USN_WORKER_PLAY_CPUS=all` alone: the switches of `pause-in-product` and `core-limit` existed for this run (main b76b9c1d) and are removed ([#749](https://github.com/naturelle137/UltraStar-nova/issues/749)), so these two arms need that commit to run again. Every non-shipped arm runs with `USN_SEPARATE_READY=off` as in #749 §5 (the gate song is not separated before it plays; the arms differ in the process model only).

Conditions: `--ballast` (LC-2/MD2 as in WP-M5-07) and `--no-ballast` (same scope, no ballast; CPUQuota of the profile applies).

## Design

1. Songs: all 30 DS-GATE-C songs of WP-M5-08 in `gate-c-v1` order. Background songs of a gate song: the next three in the full list (WP-M5-07 rule).
2. Both conditions are mandatory before any verdict (WP-M5-10 acceptance); stage order is free. Stage 1 = condition with ballast. Fresh runs `proc-<arm>-bal` for `capped`, `pause-in-product`, `core-limit` (song outer, arm inner, arm order rotated by song index so the host drift hits the arms alike). `real` with ballast is taken from the runs of [#749 §7](../../docs/evidence/reports/lc2-md2-tlk5-749.md) (`lc2u-real`, `lc2v-real`: TL-K5 from every counted chunk, TL-K7 and RTF from the first eligible chunk per song; not interleaved with the others, so it only serves as the unlimited reference of the cost and of the `real`/`capped` pair of #749); the `capped` chunks of the same runs (`lc2u-capped`, `lc2v-capped`) are the repeat check of the fresh `capped` (differences of the pair are reported, not merged).
3. Stage 2 = condition without ballast, all four arms fresh (`proc-<arm>-nobal`), run whatever stage 1 shows.
4. One valid chunk per song and cell (repetition 1; equal in all cells), at most 4 tries per song and cell in one job (invalid host, WP-M5-07 credit rules); a cell still without an eligible chunk is run in a further job. A further round has its own run names (`proc-<arm>-<cond>-r2`, read by `compare.py`); the one of 2026-12-19 ran in the same job after its host became quiet. Pairing: by song within the condition.
5. Credit: TL-K5 of every completed pass counts (busy or not); TL-K7, SP-K8, SP-K9 only for eligible chunks (valid RC-SIM record, quiet host, queue worked over >= 95 % of the play window). `pause-in-product` is exempt from the coverage part by design (no job runs during play; `PAUSE_ARMS`); its cost shows in the RTF. A song counts in a comparison only when it has a TL-K5-counted chunk in both cells of the pair. A retry can leave a song with several TL-K5-counted chunks: all count (rule 1, event moments, exposure); in a pair (rules 2, 5, 7) the value of a song is its events per counted chunk, so cells with unequal chunk counts compare as rates per pass (equal length: same song).
6. Profile `rc-sim/0.2-uncalibrated`, one host, one release build of the product for all fresh arms; the commit stamp of each chunk is in the JSON. Runs on the host inside the RC-SIM scope wrapper (ADR-0018, never `distrobox enter`, ADR-0021), under the host lock queue, in short chunks; per-song outputs only under `USN_WORK_DIR`, models only through `USN_MODEL_DIR`.

## Decision rule

For a condition and a candidate A (`pause-in-product`, `core-limit`) against `capped` (the shipped model) over the songs counted in both cells (n pairs; "event songs" = songs with >= 1 TL-K5 event):

1. **LC-1 level**: 0 TL-K5 events in all counted chunks of A (repeats of a song included), and in the eligible chunks TL-K7 drift <= 10 ms on every song, no non-isolated late event and the 95 % upper bound of the late rate <= 0.5 % (rule of E41/#655), display (Q window) passed on every song. With 0 events the exposure h and its rule-of-three bound 3/h are stated; "LC-1 level" is read as "no event observed", not as a proven rate.
2. **Better than shipped** (effect): `capped` has at least 4 events on the n pairs (events and "more/fewer" per counted chunk, Design 5) (else the shipped model is at the floor of what 30 songs can resolve and nothing separates), the events of A on the pairs are at most half of those of `capped`, and the songs where A has more events than `capped` are at most half of those where it has fewer. Smaller differences are noise at this sample and decide nothing.
3. **Cost** (a decision aid for the cto, [PROPOSAL], no threshold of the project): (a) median RTF of A over eligible preparations that finished in the window, as a ratio to `capped` of the same condition; (b) share of preparation time lost to play = 1 - RTF(`real`) / RTF(A) (median over preparations with the same definition; `real` is the unlimited reference); (c) songs prepared per hour of play at a play share phi of 0.5 and 0.8 of the evening: 3600 x ((1 - phi) / (RTF_out x L) + phi / (RTF_in x L)) with RTF_in the median RTF of preparations that ran mostly inside the play window (overlap >= 0.5; for `pause-in-product` the preparation does not advance in play: its term is 0), RTF_out, one value per condition for all arms, the median over the `pause-in-product` preparations of wall time outside the play window / audio length (RTF x (1 - overlap): the worker is stopped in play, and outside play every arm runs the same worker), L the median audio length of those preparations. (The harness samples only until the first job has finished, so no preparation runs wholly after a song; this definition of RTF_out was set after the first 5 chunks of stage 1 and before any comparison was computed.) A candidate is affordable when (a) <= 2.0 and (c) at phi = 0.5 is at least half of `capped`'s; cost is compared only between affordable arms that meet 1 (or 2 when none meets 1).
4. **Verdict** (one, from both conditions; rules 1-3 are evaluated and reported per condition): the arm that meets 1 in both conditions and is affordable in both, at the lowest (worst-condition) RTF ratio; if none does: the arm that is affordable in both and meets 2 in every condition where `capped` has at least 4 events (at least one such), with no more events than `capped` in the others, stated as improvement without LC-1 level; if none does: "no tested process model separates from the shipped one", `capped` stays (fallback), and the report names what that means for DR-AD11 and ML-A5/ML-A6 for the cto. If A removes the later events (0 events later than 1 s after play start) but start events remain, the report states that as its own class (`event_moments`); it does not change the verdict.
5. **Sanity of the pair**: the fresh `capped` with ballast against the `capped` of #749 §7 on the same songs: event songs and events differ by at most 3 and 3; larger differences are reported as host spread and the verdict is labelled with it.
6. Coverage rule: no verdict until every arm has all 30 songs, paired with `capped` and with an eligible chunk, in both conditions (`compare.py`: `complete`). Short of that the result is "not decided" (not "none"): the report states the coverage and #778 stays open.
7. The `real`/`capped` pair over the 30 songs (events, event songs, moments, RTF) is reported as the remaining pairing of #749; it is not part of the verdict.

Recorded and not decided: TL-K8 RAM fit, SP-K9 shares, events per queue moment (stream start, hand-over between preparations, other; as in lc2-md2-tlk5-749).

## Run

`run.sh` loops song x arm and calls `usn-lc2run run --run proc-<arm>-<bal|nobal> --worker <arm> --[no-]ballast --songs <id> --max-chunks 1` on the host inside `with-corpus bwrap ...` (RC-SIM scope, host lock queue, per-song outputs under `USN_WORK_DIR/runs/proc-*`). `compare.py` aggregates the `chunks.jsonl` files into the lyric-free JSON and the table of the report (`--table`).

| Path | Purpose |
|---|---|
| `run.sh` | song x arm driver (stage, chunk budget, resumable: a cell with an eligible chunk for the song is skipped) |
| `compare.py` | paired aggregation and the decision rule above |
