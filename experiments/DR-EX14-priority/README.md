<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX14 priority: worker priority policies under LC-2/MD2 (WP-M5-08)

Disposable spike (ADR-0022): not imported by product or tools. Harness: `usn-lc2run` (WP-M5-07, `tools/src/usn/lc2run.py`), unchanged rules except the arm and ballast switches. Results: [docs/evidence/reports/dr-ex14-priority.md](../../docs/evidence/reports/dr-ex14-priority.md). This README holds the rules; they were committed before the first counted chunk of the comparison (smoke chunks of the arms, one per arm, only checked that an arm takes effect and are not counted). No threshold is edited, no level is credited, no permanent redirect (KPI-G33 guard).

| Field | Content |
|---|---|
| served capability | TL-P4 / BZ-19 (play stays undisturbed while the product prepares songs in the background; DR-AD11 input) |
| hypothesis | A worker at nice 19 alone can starve behind other load and disturb play; a SCHED_BATCH or cgroup-weighted worker keeps TL-K5 and TL-K7 at the LC-1 level (DR-HW04: never SCHED_IDLE). Competing hypothesis [#749](https://github.com/naturelle137/UltraStar-nova/issues/749): the events come from memory changes, not CPU share; then no arm separates from the shipped one and `paused` does not either |
| metric | deciding: TL-K5 events (per counted exposure hour, and songs with >= 1 event), TL-K7 (drift, late events, display Q window); cost: SP-K8 RTF of the preparations. Diagnostic: SP-K9 CPU shares, worker nice observed |
| decision rule | below, fixed before the run |
| timebox | 2 jobs (this is the first); stage 2 only if stage 1 does not decide |
| stop | ADR-0013 stop criteria; host not quiet for a whole job: report coverage and stop |
| fallback | keep nice 19 as shipped; if none keeps LC-1 level: report what that means for DR-AD11 and ML-A5/ML-A6 (SR-DP09 path) |

## Arms (the worker process; the in-process decode thread of #751 keeps nice 19 in all arms)

| Arm | Switch (`usn-lc2run run --policy`) | Worker |
|---|---|---|
| `nice19` | none (shipped) | `nice(19)`, SCHED_OTHER |
| `batch` | `USN_EXPERIMENT_WORKER_POLICY=batch` (`platform/linux.rs`) | SCHED_BATCH, `nice(19)` |
| `cgroup` | `USN_EXPERIMENT_WORKER_POLICY=cgroup` + `USN_EXPERIMENT_WORKER_CGROUP` (set by `usn-rcsim --worker-weight 10`) | in its own cgroup `worker` beside `product` (and `ballast`), `cpu.weight` 10 against 100 (the ballast keeps its weight of the scope config); the nice value is the 19 every worker inherits from the lowered decode thread that spawns it (#751; an unprivileged process cannot lower it), so this arm is nice 19 plus a group weight |
| `paused` (reference, upper bound of any priority) | harness only | shipped policy; every worker process is SIGSTOPped while the gate song plays and continued at its end |

Switches are read only by `spawn_background`; unset means shipped. Conditions: `--ballast` (LC-2/MD2 as in WP-M5-07) and `--no-ballast` (same scope, no ballast spinner; CPUQuota of the profile applies). The cgroup arm needs a delegated scope with `ctl`, `product`, `worker` split in both conditions (rcsim `split_scope`); the other arms keep the layout of WP-M5-07.

## Design

1. Songs: the DS-GATE-C songs of WP-M5-07 in `gate-c-v1` order. Stage 1: every third song (positions 0, 3, .., 27: 10 songs, `run.sh STAGE=1`); stage 2: the other 20. Background songs of a gate song: the next three in the full list (WP-M5-07 rule).
2. Cells: 4 arms x 2 conditions = 8 cells. Per song and cell one valid chunk (repetition 1; equal in all cells), at most 4 tries per song and cell (invalid host, WP-M5-07 credit rules). Order: song outer, cell inner in fixed order (`nice19`, `batch`, `cgroup`, `paused`; ballast then no ballast) so host drift hits all cells of a song alike. Pairing: by song within the condition.
3. Credit: TL-K5 of every completed pass counts (busy or not); TL-K7, SP-K8, SP-K9 only for eligible chunks (valid RC-SIM record, quiet host, queue worked over >= 95 % of the play window). A song counts in a comparison only when it has a TL-K5-counted chunk in both cells of the pair.
4. Profile `rc-sim/0.2-uncalibrated`, one host, same build of the product for all arms; the commit stamp of each chunk is in the JSON.

## Decision rule

For a condition and arm A against `nice19` over the songs counted in both cells (n pairs; "event songs" = songs with >= 1 TL-K5 event):

1. **LC-1 level** (the policy keeps play undisturbed): 0 TL-K5 events in all counted chunks of A, and in the eligible chunks TL-K7 drift <= 10 ms on every song, no non-isolated late event and the 95 % upper bound of the late rate <= 0.5 % (rule of E41/#655), display (Q window) passed on every song. With 0 events the exposure h and its rule-of-three bound 3/h are stated; "LC-1 level" is read as "no event observed", not as a proven rate.
2. **Better than shipped** (effect): event songs of A are at most event songs of `nice19` minus 40 % of n pairs (stage 1: 4 of 10), and songs where A has more events than `nice19` are at most half of those where it has fewer. Smaller differences are noise at this sample and decide nothing.
3. **Cost**: median SP-K8 RTF of A over eligible preparations that finished in the window, as a ratio to `nice19` of the same condition. Cost is compared only between arms that meet 1 (or 2 when none meets 1).
4. **Verdict**: the policy that meets 1 in both conditions at the lowest cost ratio; if none meets 1 in both: the policy that meets 2 in both, at the lowest cost, stated as improvement without LC-1 level; if none meets 2: "no priority policy separates from the shipped one", `nice19` stays (fallback), and the report names what that means for DR-AD11 (worker priority is not the lever; memory and hand-over moments are the candidates from #749) and ML-A5/ML-A6.
5. `paused` is a reference, never a candidate. If `paused` itself shows events, no priority setting can reach LC-1 level and the verdict is "none" whatever the other arms do. If `paused` is event-free and the others are not, the lever is CPU time during play, and the report states that.
6. Coverage rule: a stage that did not reach 8 of 10 pairs per arm in a condition decides nothing for that condition; it is reported as coverage-limited. A verdict from stage 1 alone is labelled stage 1.

Recorded and not decided: TL-K8 RAM fit, SP-K9 shares, events per queue moment (stream start, hand-over between preparations, other; as in [lc2-md2-tlk5-749](../../docs/evidence/reports/lc2-md2-tlk5-749.md)).

## Run

`run.sh` loops song x cell and calls `usn-lc2run run --run pri-<arm>-<bal|nobal> --policy <arm> --[no-]ballast --songs <id> --max-chunks 1` on the host inside `with-corpus bwrap ...` (RC-SIM scope, host lock queue, per-song outputs under `USN_WORK_DIR/runs/pri-*`). `compare.py` aggregates `chunks.jsonl` of the cells into the lyric-free JSON and the table of the report (`compare.py report`).

| Path | Purpose |
|---|---|
| `run.sh` | song x cell driver (stage, chunk budget, resumable: a cell with an eligible chunk for the song is skipped) |
| `compare.py` | paired aggregation and the decision rule above |
