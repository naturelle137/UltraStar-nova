---
id: dr-ex14-priority
evidence: ML-E4 (TL-K5, TL-K7, SP-K8 in RC-SIM LC-2/MD2 for four worker priority arms, with and without the ballast; first stage, coverage-limited)
wp: WP-M5-08
traces: DR-EX14, DR-AD11, DR-HW04, DR-M22, ML-F11, SP-K8, TL-K5, TL-K7, KPI-G33, LC-1, LC-2, BZ-19, ADR-0013, ADR-0018, ADR-0021
date: 2026-12-16
commit: main 084576cf plus the experiment switch of this branch (release build of the extension; `v0.1.0-rc.1-21-g426349a65a8a` in the chunk records)
---

# Worker priority policies under LC-2/MD2: nice, SCHED_BATCH and cgroup weight (first stage)

Rules: [experiments/DR-EX14-priority/README.md](../../../experiments/DR-EX14-priority/README.md), committed before the first counted chunk. Aggregates and song ids (first 8 hex digits of [gate-c-v1](../splits/gate-c-v1.json)) only; no title, artist, lyric or path: [dr-ex14-priority.json](dr-ex14-priority.json) (`experiments/DR-EX14-priority/compare.py`). Raw runs: `$USN_WORK_DIR/runs/pri-<arm>-<bal|nobal>/chunks.jsonl`. Harness, chunk rules and profile (`rc-sim/0.2-uncalibrated`) as in [lc2-md2-baseline](lc2-md2-baseline.md). No threshold is edited, no level is credited, no `passes` is claimed.

## 1. Result: no policy is named; the first stage does not decide

**Coverage-limited, stage 1 of the README: 25 chunks of the 80 planned for stage 1** (8 cells x 10 songs), on 5 of its 10 songs (`018d13ad`, `0800ebc9`, `1d30cb6e`, `4ad31562`, `84b4016a`). 15 further attempts were not started because the shared host was not quiet (the harness's own rule), so the cells have unequal and partly disjoint songs: 2 to 4 counted chunks per cell, 1 to 4 pairs per arm and condition against the 8 pairs the README requires (rule 6). By that rule **nothing is decided for any condition**; the fallback stays: nice 19 as shipped, no product default changed.

| Arm | Cond | Counted chunks (TL-K5) | Events | Event songs | Exposure h | Events at stream start / later | RTF p50 (n) | TL-K7 drift ok / display ok of songs, late events |
|---|---|---|---|---|---|---|---|---|
| nice19 (shipped) | ballast | 4 | 2 | 2 of 4 | 0.237 | 2 / 0 | 1.03 (3) | 3 / 3 of 3, 1 |
| batch | ballast | 2 | 4 | 2 of 2 | 0.125 | 1 / 3 | 1.42 (1) | 1 / 1 of 1, 0 |
| cgroup (weight 10) | ballast | 4 | 5 | 3 of 4 | 0.222 | 0 / 5 | 1.11 (3) | 3 / 3 of 3, 3 |
| paused (reference) | ballast | 4 | 1 | 1 of 4 | 0.237 | 1 / 0 | 2.40 (2) | 2 / 2 of 2, 0 |
| nice19 (shipped) | no ballast | 2 | 1 | 1 of 2 | 0.100 | 1 / 0 | 0.65 (2) | 2 / 2 of 2, 0 |
| batch | no ballast | 3 | 3 | 3 of 3 | 0.150 | 3 / 0 | 0.52 (3) | 3 / 3 of 3, 0 |
| cgroup (weight 10) | no ballast | 3 | 1 | 1 of 3 | 0.175 | 1 / 0 | 0.65 (2) | 1 / 2 of 2, 1 |
| paused (reference) | no ballast | 3 | 1 | 1 of 3 | 0.175 | 1 / 0 | 1.66 (3) | 3 / 2 of 3, 2 |

LC-1 reference (same songs, [ac-p2-sync](ac-p2-sync.md)): 0 events in 8.73 h; baseline LC-2/MD2 at the shipped priority before #751: 46 events in 3.84 h ([lc2-md2-baseline](lc2-md2-baseline.md)). Per-pair verdicts of rules 1 and 2 are in the JSON (`pairs`): no arm meets rule 1 (LC-1 level) or rule 2 (effect) in any condition, and none can count (coverage).

## 2. What the figures show (direction only)

- **No arm reaches zero events**, the shipped arm included (2 events in 0.24 h with ballast, 1 in 0.10 h without). Under the pre-registered rule the verdict "none keeps LC-1 level" is not yet allowed (coverage), but nothing in the sample points to a policy that does.
- **Events at the stream start occur in every arm, `paused` included** (1 of 4 chunks with ballast, 1 of 3 without; `paused` stops the worker only after the stream is playing, within 0.2 s, and does not touch the in-process decode thread of #751). A priority class of the worker process cannot be the lever for these events; it agrees with [lc2-md2-tlk5-749](lc2-md2-tlk5-749.md) (SCHED_BATCH moved nothing there either; #755).
- **Events later in the song** appear only in the two arms that change the worker's scheduling with ballast: `batch` 3 later events in 2 chunks, `cgroup` 5 in 4 chunks, against 0 in 4 chunks of `nice19` and 0 in 4 of `paused`. With 2 to 4 chunks per cell this is a direction, not a result; it is the one pattern worth repeating at full coverage (in the cgroup arm the worker group, weight 10, and the ballast group are siblings of the product group in the scope, so a lighter worker group is not necessarily kinder to the game than nice 19 inside the product group).
- **Cost**: RTF p50 with ballast 1.03 (`nice19`), 1.42 (`batch`, 1 preparation), 1.11 (`cgroup`); without ballast 0.65, 0.52, 0.65; `paused` is slower by construction (2.40 and 1.66; the worker waits for the song's end). Preparation time does not separate the arms on 1 to 3 preparations per cell.
- TL-K7: drift passes on every counted song in the shipped and `batch` arms; late events 1 (shipped) against 3 (`cgroup`, with ballast) on 3 songs each, all within what [lc2-md2-baseline](lc2-md2-baseline.md) reports for the baseline; one drift miss (no-ballast `cgroup`, 1 of 2 songs) and one display miss (no-ballast `paused`, 1 of 3 songs) appear in the table, cause not examined.

## 3. For DR-AD11 and ML-A5/ML-A6

- This stage gives no priority policy for DR-AD11: no candidate is better than nice 19 within the sample, and `paused` still shows events (stream start), so a worker priority alone is unlikely to bring TL-K5 to the LC-1 level on this profile. That is a reading of 25 chunks, not the pre-registered verdict.
- The remaining levers are the ones #749 names (memory changes at the stream start and at the hand-over between preparations, the in-process decode thread), not CPU priority; the decision on DR-AD11 (M5-C01) needs the full stage 1 or stage 2 data of this experiment, or a different experiment. No permanent redirect (KPI-G33 guard) and no ML-A5/ML-A6 change follow from this report; SR-DP09 path unchanged.

## 4. Experiment design and limits

- Arms: shipped (`nice(19)`), `batch` (`SCHED_BATCH` plus `nice(19)`), `cgroup` (worker in its own cgroup `worker`, `cpu.weight` 10 against 100; its nice is the 19 inherited from the spawning thread, so it is nice 19 plus a group weight, not a weight alone: an unprivileged process cannot lower nice), `paused` (worker SIGSTOPped while the song plays; reference). The switch is `USN_EXPERIMENT_WORKER_POLICY` in `platform/linux.rs` (default unchanged; unit-tested for `batch`, observed for `cgroup`: worker seen in cgroup `worker`). Conditions: ballast on (LC-2/MD2 of WP-M5-07) and off (same scope, quota only).
- The `batch` arm was observed through its unit test (child has SCHED_BATCH and nice 19), not through the scope sampler, which records nice only.
- Equal repetitions and full pairing were not reached: 15 attempts were skipped for a busy host, so cells differ in songs; "vs shipped" pairs use only songs present in both cells (1 to 4). One valid chunk per song and cell, no repetition; uncalibrated profile; the in-process decode thread keeps nice 19 in all arms and is not paused in `paused`, so `paused` is not a strict upper bound.
- LC-1 figures come from other days and builds.

## 5. Next

Continue `experiments/DR-EX14-priority/run.sh 1` (resumable) until every cell has its 10 songs, with retry of skipped cells (a stage needs about 45 min per song on a quiet host, 8 chunks of about 5 min), then stage 2 only if stage 1 does not decide; extend `paused` to the in-process decode thread to make it the strict upper bound; repeat the `batch` and `cgroup` later-event pattern with ballast at full coverage.
