---
id: dr-ex14-priority
evidence: ML-E4 (TL-K5, TL-K7, SP-K8 in RC-SIM LC-2/MD2 for four worker priority arms, with and without the ballast; stage 1 of 2, coverage reached)
wp: WP-M5-08
traces: DR-EX14, DR-AD11, DR-HW04, DR-M22, ML-F11, SP-K8, TL-K5, TL-K7, KPI-G33, LC-1, LC-2, BZ-19, ADR-0013, ADR-0018, ADR-0021
date: 2026-12-17
commit: release build of the extension at main 4f3b0f5d (`v0.1.0-rc.1-25-g4f3b0f5d456e` in 64 chunk records) and of the first runs of the same experiment switch (`v0.1.0-rc.1-21-g426349a65a8a`, 25 records); worker code identical, see §4
---

# Worker priority policies under LC-2/MD2: nice, SCHED_BATCH and cgroup weight (stage 1)

Rules: [experiments/DR-EX14-priority/README.md](../../../experiments/DR-EX14-priority/README.md), committed before the first counted chunk. Aggregates and song ids (first 8 hex digits of [gate-c-v1](../splits/gate-c-v1.json)) only; no title, artist, lyric or path: [dr-ex14-priority.json](dr-ex14-priority.json) (`experiments/DR-EX14-priority/compare.py`). Raw runs: `$USN_WORK_DIR/runs/pri-<arm>-<bal|nobal>/chunks.jsonl`. Harness, chunk rules and profile (`rc-sim/0.2-uncalibrated`) as in [lc2-md2-baseline](lc2-md2-baseline.md). No threshold is edited, no level is credited, no `passes` is claimed.

## 1. Result: no priority policy separates from the shipped one; nice 19 stays

**Stage 1 of the README, coverage reached (rule 6): 8 to 9 pairs per arm and condition** of the 10 songs of the stage (stage 1 labels the verdict; stage 2 is not run because stage 1 decides "none"). Verdict by rules 1, 2, 4 and 5:

- **No arm meets rule 1 (LC-1 level)** in any condition: every arm has events in both conditions (table below), `paused` included.
- **No candidate meets rule 2 (effect)** in any condition: `batch` is not better than shipped (with ballast 3 songs fewer / 4 more events than `nice19`; without ballast 1 fewer / 5 more), `cgroup` neither (with ballast 5 fewer / 2 more, event songs 5 of 9 against 6 of 9, short of the 40 % of n pairs the rule asks; without ballast 1 / 1).
- Rule 5: `paused` shows events in both conditions, so no priority setting can reach LC-1 level on this profile. Rule 4: **"no priority policy separates from the shipped one"; `nice19` stays (fallback), no product default changes, no permanent redirect (KPI-G33 guard).**

| Arm | Cond | Counted songs | Events | Event songs | Exposure h | vs shipped (n, fewer, more) | RTF p50 (n) | TL-K7 drift / display ok of songs, late events | LC-1 level | Effect |
|---|---|---|---|---|---|---|---|---|---|---|
| nice19 (shipped) | ballast | 9 | 13 | 6 | 0.735 | - | 1.01 (8) | 7 / 7 of 8, 6 (4 non-isolated) | - | - |
| batch | ballast | 10 | 13 | 7 | 0.737 | 9, 3, 4 | 0.98 (8) | 8 / 8 of 8, 3 | no | no |
| cgroup (weight 10) | ballast | 9 | 7 | 5 | 0.553 | 8, 5, 2 | 0.93 (9) | 9 / 9 of 9, 10 | no | no |
| paused (reference) | ballast | 9 | 1 | 1 | 0.851 | 8, 4, 0 | 1.95 (8) | 7 / 8 of 8, 2 | no | yes (reference) |
| nice19 (shipped) | no ballast | 9 | 2 | 2 | 0.581 | - | 0.52 (10) | 8 / 8 of 8, 1 | - | - |
| batch | no ballast | 8 | 6 | 6 | 0.510 | 8, 1, 5 | 0.51 (10) | 8 / 8 of 8, 0 | no | no |
| cgroup (weight 10) | no ballast | 8 | 2 | 2 | 0.569 | 8, 1, 1 | 0.48 (9) | 6 / 7 of 7, 3 | no | no |
| paused (reference) | no ballast | 8 | 4 | 2 | 0.525 | 8, 1, 2 | 1.45 (8) | 8 / 7 of 8, 2 (2 non-isolated) | no | no |

Events per exposure hour: with ballast shipped 17.7, `batch` 17.6, `cgroup` 12.7, `paused` 1.2; without ballast shipped 3.4, `batch` 11.8, `cgroup` 3.5, `paused` 7.6. LC-1 reference (same songs, [ac-p2-sync](ac-p2-sync.md)): 0 events in 8.73 h (rule of three: below 0.34 per h); LC-2/MD2 at the shipped priority before #751: 46 events in 3.84 h ([lc2-md2-baseline](lc2-md2-baseline.md)). Per-pair verdicts and per-song events are in the JSON (`pairs`, `cells`).

## 2. What the figures show

- **With ballast, CPU time of the worker during play is the lever for events later in the song, but no priority setting delivers it.** `paused` has 0 later events (1 event at the stream start); shipped 8 later events, `batch` 12, `cgroup` 7. SCHED_BATCH and a cgroup weight of 10 (the latter on top of nice 19) leave the later events where nice 19 has them: a lowered priority still lets a worker run whenever a core is free of the game, and in the ballast scope there is none to spare. Only taking the worker off the CPU removes them, which is the design change of DR-AD11 (decoupling), not a priority class.
- **Without ballast events are few and sit at the stream start**: shipped 2 (both start), `batch` 5 start of 6, `paused` 4 start of 4, `cgroup` 2 start of 2. `paused` does not remove them (it does not stop the in-process decode thread of #751 and acts after the stream has begun), and `batch` has more than shipped. Agrees with [lc2-md2-tlk5-749](lc2-md2-tlk5-749.md): the start events are not a CPU-share effect of the worker process.
- **Shipped nice 19 is not worse than the alternatives anywhere**, so nothing argues for changing it. `batch` is worse without ballast (events on 6 of 8 songs against 2 of 9) and equal with ballast.
- **Cost does not decide**: RTF p50 ratio to shipped 0.97 and 0.98 (`batch`), 0.92 and 0.93 (`cgroup`), within the spread of the host (the host was shared, see §4); `paused` is slower by construction (1.9 and 2.8 times).
- TL-K7: drift and display pass for nearly all counted songs in all arms; one drift miss (`cgroup`, no ballast, 1 of 7 songs), one drift miss and one display miss for `paused` (with and without ballast), none for `batch`. The 95 % upper bound of the late rate is at most 0.41 % (`cgroup`, ballast; 10 late events, none non-isolated), below 0.5 %; shipped with ballast has 4 non-isolated late events (upper bound 0.32 %), `paused` without ballast 2. These figures do not separate the arms.

## 3. For DR-AD11 and ML-A5/ML-A6

- **DR-AD11 (M5-C01)**: worker priority (nice, SCHED_BATCH, cgroup weight) is not the lever and is not a way to LC-1 level at MD2 on this profile. The candidates are what takes the worker off the CPU during play (preparation paused or limited while a song plays; fewer cores for preparation) and what #749 names for the stream start (memory changes, hand-over between preparations, the decode thread). The `paused` result with ballast (1 event against 13 in 0.85 h) shows what pausing is worth in the LC-2/MD2 condition; it costs preparation time (RTF ratio 1.9 to 2.8 while a song plays, by construction) and is a design input, not a measured policy.
- **ML-A5/ML-A6, SR-DP09**: no change; this experiment gives no ground to move the permanent decision. KPI-G33 guard unchanged. DR-HW04 (never SCHED_IDLE) stands as the roadmap row says; no state pointer is added because no policy is decided.

## 4. Experiment design and limits

- Arms: shipped (`nice(19)`), `batch` (`SCHED_BATCH` plus `nice(19)`), `cgroup` (worker in its own cgroup `worker`, `cpu.weight` 10 against 100: nice 19 inherited from the spawning thread plus a group weight; an unprivileged process cannot lower nice), `paused` (worker SIGSTOPped while the song plays; reference). Switch `USN_EXPERIMENT_WORKER_POLICY` in `platform/linux.rs` (default unchanged). Observed: `cgroup` worker seen in cgroup `worker`, nice 19 in all arms; `batch` through its unit test (SCHED_BATCH and nice 19), not through the scope sampler, which records nice only.
- One valid chunk per song and cell, no repetition; songs of the stage: 10 of the 30 DS-GATE-C songs; 8 to 9 pairs, not 10, because the shared host was not quiet for some attempts (chunks with a failed host hygiene are not counted, the harness rule). Cells differ by 1 to 2 songs; "vs shipped" uses only songs in both cells. Uncalibrated profile (`rc-sim/0.2-uncalibrated`), one host, other agent jobs ran on it between chunks.
- Two builds, same worker code: the first 25 records come from the build of the first run (`g426349a65a8a`), the other 64 from main 4f3b0f5d (`g4f3b0f5d456e`, same experiment switch, #751 decode thread). Main after that commit does not run in RC-SIM: with a silent virtual microphone `voicefx.rs:761` panics (`kp - half` underflows for an all-zero spectrum) and the game aborts; a fix is queued separately. Runs of this experiment therefore use the checkout of 4f3b0f5d.
- `paused` is not a strict upper bound: the in-process decode thread of #751 keeps nice 19 and runs. Extending `paused` to it was not done: the verdict "none" does not depend on it (rule 5 holds already when `paused` shows events, and events at the stream start are covered by #749), and a pause in the decode thread would need a product switch beyond the experiment's scope.
- LC-1 figures come from other days and builds. Events at the stream start and later are classified by the harness (`event_moments`); recorded, not decided: TL-K8, SP-K9.

## 5. Next

No further run of this experiment is needed for the DR-HW04 question. Input to the DR-AD11 decision (M5-C01): the process-model options that take the worker off the CPU while a song plays or limit its cores, measured with the same harness; and the stream-start events of #749. Stage 2 stays unused unless the DR-AD11 design needs the other 20 songs.
