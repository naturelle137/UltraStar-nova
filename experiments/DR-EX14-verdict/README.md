<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX14 verdict: the full preparation pipeline at MD2 on the chain that ships (WP-M5-11)

Disposable spike (ADR-0022): not imported by product or tools. Harnesses: `usn-lc0run` (standalone, LC-0; new, `tools/src/usn/lc0run.py`) and `usn-lc2run` (alongside play, LC-2/MD2; WP-M5-07, unchanged). Product code unchanged. Results: `docs/evidence/reports/dr-ex14-verdict.md` and `.json`. This README holds the rules; they were committed before the first counted chunk (smoke chunks, one per harness, only checked that the harness runs and are not counted). No `TH-X` value is set (OQ-10 stays with the CEO), no threshold is edited, no level is credited, no `passes` claim, no permanent redirect (KPI-G33 guard).

| Field | Content |
|---|---|
| served capability | TL-P4 / BZ-19 (the product prepares songs in the background; play stays undisturbed), AC-P4 rows 5 and 6 (inputs) |
| question | DR-EX14: the full pipeline at MD2 fits RC-SIM standalone (row 5) and alongside play without breaking TL-K5 (row 6) |
| chain | the one that ships: main with ADR-0040 (contour scoring) and ADR-0045 (worker `nice 19`, one CPU while a song plays, `core-limit` reading confirmed by the cto), release build of one commit for all chunks, shipped worker, no experiment switch, no stand-in (`--worker shipped`, `--policy nice19`) |
| songs | the 30 DS-GATE-C songs of `gate-c-v1` (corpus only through `with-corpus`; no DS-HO song is read, M5-R5) |
| profile | `rc-sim/0.2-uncalibrated` (calibration status and profile version are copied from every chunk record into the report; one host, the NUC is not measured) |
| decision rule | below, fixed before the run |
| stop | ADR-0013 stop criteria; host not quiet for a whole job: report coverage and stop (a missing row is "not decided", never "met") |

## Row 5: standalone (LC-0)

`usn-lc0run run --run ver-lc0`: per chunk one RC-SIM LC-0 scope (quota, no ballast), the product idle at the song list, 3 songs as plain audio files put into its own queue (shipped path), sampled at 1 Hz until all are prepared (at most 3600 s). 10 chunks = the 30 gate songs once, in gate order, 3 per chunk. A chunk counts (`eligible`) when the RC-SIM record is valid, the non-scope host load of the chunk is <= 10 % (mean host and group, metrics.md 2.2) and all 3 songs reached the prepared state; otherwise it is repeated, at most 4 tries per chunk, a chunk that ends incomplete on a valid host twice is a finding (failure catalogue) and not repeated.

SP-K8 = wall time from the first sample in which the song's job runs to the first sample that counts it prepared, over the audio duration (1 Hz sampling; the wait in the queue is not part of it).

| Check | Rule (met when) | Source |
|---|---|---|
| SP-K8 F | p90 RTF <= 15 over the preparations of the counted chunks, and all 30 songs prepared | metrics.md SP-K8 F |
| SP-K9 F / TL-K8 F (RAM) | no OOM kill (`memory.events oom_kill` = 0) and `memory.peak` <= MemoryMax (12 GiB) in every counted chunk | metrics.md SP-K9 F, TL-K8 F |
| SP-K9 Q / TL-K8 Q (RAM) | the maximum `memory.peak` of the counted chunks <= 0.85 x MemoryMax (10.2 GiB) | metrics.md SP-K9 Q, TL-K8 Q |
| SP-K8 Q | not evaluated: TH-X, OQ-10; the report gives the distribution (p50, p90, max, songs per hour of preparation) only | metrics.md SP-K8 Q |

Verdict row 5: "fits standalone" when SP-K8 F, SP-K9 F and TL-K8 F are met on all 10 chunk indices. Q lines are stated beside it. Missing chunk indices: "not decided".

## Row 6: alongside play (LC-2/MD2)

`usn-lc2run run --run ver-lc2 --ballast --keep-traces` (WP-M5-07 harness and rules unchanged: one chunk per gate song, the 3 next gate songs in the queue, 20 s settle time, the gate song plays from stems with AT-02 tones into the microphone; shipped worker: `nice 19`, one CPU while a song plays). One eligible chunk per song (valid RC-SIM record, quiet host, queue worked over >= 95 % of the play window), at most 4 tries per song. Exposure is then 30 songs x the song lengths; if the valid exposure is below 2 h (the TL-K5 F exposure), the gate songs are repeated in gate order (run `ver-lc2-r2`, same rules) until the valid exposure is >= 2.0 h.

| Check | Rule (met when) | Source |
|---|---|---|
| TL-K5 F | events <= 1 per hour of exposure and exposure >= 2 h, over all completed chunks (busy runs count, metrics.md 2.2 (a)); the same figure over the eligible chunks alone is stated beside it | metrics.md TL-K5 F |
| TL-K5 Q | not credited by this run: 0 events needs >= 10 h exposure; the report states events, exposure, the rule-of-three bound 3/h and the exact one-sided 95 % upper bound | metrics.md TL-K5 Q |
| TL-K7 F | on every eligible chunk: every display event within the +90 / -185 ms window (`display_ok`) and audio-scoring drift <= 25 ms | metrics.md TL-K7 F |
| TL-K7 Q | stated beside it with the rule of the metrics (non-isolated late events, 95 % bound <= 0.5 %, drift <= 10 ms); not a condition of the verdict | metrics.md TL-K7 Q |
| SP-K8 F | p90 RTF <= 15 over the preparations that finished inside the play window or the tail the harness samples (eligible chunks) | metrics.md SP-K8 F |
| SP-K9 F / TL-K8 F (RAM) | no OOM kill and `memory.peak` <= MemoryMax in every chunk with a completed pass | metrics.md SP-K9 F, TL-K8 F |
| SP-K9 Q / TL-K8 Q (RAM) | maximum `memory.peak` <= 0.85 x MemoryMax | metrics.md SP-K9 Q, TL-K8 Q |

Verdict row 6: "fits alongside play" when TL-K5 F, TL-K7 F, SP-K8 F and SP-K9 F / TL-K8 F are met and every one of the 30 songs has an eligible chunk. Otherwise "not met" with the failed check named, or "not decided" for missing songs. Events are catalogued with song, time after play start, queue job and stage (`tl_k5_events` of the chunk record); a song or chunk that fails is catalogued with the cause the record shows.

## Report

`compare.py` aggregates `chunks.jsonl` of the runs into the lyric-free JSON and the tables of the report (song ids = first 8 hex digits of gate-c-v1; no title, artist, lyric or path). The report states: both verdicts, every check with its figure, calibration status and profile version, the commit stamp of the build, coverage (chunks, tries, invalid chunks and why), the failure catalogue, and the limits (one host, uncalibrated profile, shared host, NUC not measured). It does not set TH-X, edit a threshold or credit a level.

## Run

`run.sh lc0|lc2|lc2-r2` loops chunk by chunk, each under a blocking `flock` on the host lock (the lock queue of the shared host) inside `with-corpus bwrap ...` (RC-SIM scope, per-song outputs under `USN_WORK_DIR/runs/ver-*`), from a frozen checkout and release build. Measured runs execute on the host, never via `distrobox enter` (ADR-0021).

| Path | Purpose |
|---|---|
| `run.sh` | chunk driver (resumable by the harness' own status) |
| `compare.py` | aggregation and the rules above |
