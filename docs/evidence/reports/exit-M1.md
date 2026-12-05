---
id: exit-M1
evidence: milestone exit report (GOV-V3, GOV-RP2, GOV-RV3); merge of its PR = ML-T1 reached and plan M1 closed
wp: WP-M1-61
traces: GOV-V3, GOV-RV3, GOV-RP2, GOV-RK1, GOV-TD3, GOV-AD2, ML-R1, ML-R3, ML-R9, AC-T1, M1-X1..M1-X7, M1-V1..M1-V6, SR-U1, SR-SY-T1, ADR-0025
date: 2026-12-05
commit: 8e30e87 (main assessed); product flows and ML-C23 re-evidence run at 1780631
---

# Exit report M1: evidence baseline (ML-T1), product stack, walking skeleton

Lyric-free. Thresholds and values are read in [metrics.md](../../strategy/metrics.md) (version 0.12); level meanings in [maturity-levels.md](../../strategy/maturity-levels.md) §5.

## 1. Verdict

| Item | Result |
|---|---|
| AC-T1 rows 1–5 | pass (§2) |
| ML-T1 | **reached** with the merge of the exit PR (ML-R9) |
| M1-X1..X7 | X1..X6 met (§3); X7 is met by the merge after GOV-RV3 and the CEO notice of the exit job |
| Credit gap found and closed here | ML-C23 L2 rested on a self-consistency run under SP-K2/SP-K3 version 1; both changed afterwards (#425, metrics.md 0.10/0.11; ML-R3). Re-run on 279 DS-DEV songs under the current versions: all pass ([ds-cur-v2](ds-cur-v2.md) §6) |
| Re-evidence for the profile change | `rc-sim/0.2-uncalibrated` (#438) replaced the ballast; ML-C19 L2 is re-evidenced under it from stored records: KPI-11 (a), (b), (d) pass ([rc-sim-v0.2-gang-ballast](rc-sim-v0.2-gang-ballast.md) §8) |
| Defects filed | [#439](https://github.com/naturelle137/UltraStar-nova/issues/439) local gate skips the Rust differential tests; [#440](https://github.com/naturelle137/UltraStar-nova/issues/440) microphone error hard to see. Neither affects an AC-T1 row or a credit |
| Not claimed | ML-P1 / AC-P1; ML-C4; any L3, L4, L5 |

## 2. AC-T1 (metrics.md §9)

| Row | Check | Result | Evidence |
|---|---|---|---|
| 1 | Harness valid; split frozen; ledger; residual-bias note | pass | KPI-12 suite green in `scripts/check.sh`; [split-v2](../splits/split-v2.json), [ledger](../ledger/held-out.jsonl) (no entries); self-consistency and bias note [ds-cur-v2](ds-cur-v2.md) §4, §6, [harness-self-consistency-v2.json](harness-self-consistency-v2.json) |
| 2 | Profile operational, reproducible, stamped, assumptions listed: KPI-11 F (a), (b), (d) | pass | current profile `rc-sim/0.2-uncalibrated`, KPI-11 v5: [rc-sim-v0.2-gang-ballast](rc-sim-v0.2-gang-ballast.md) §6, §8; [ADR-0018](../../decisions/0018-nuc-simulation-profile-v0-1.md). Limits: same report §7. (e) follows ML-C18 ≥ L1 |
| 3 | First values per strand | pass | SP-K1 (a) [st1-l1](st1-l1.md) §3; SP-K2, SP-K3 [st2-l1](st2-l1.md) §3; SP-K4 [st3a-l1](st3a-l1.md) §3 |
| 4 | ML-T2 F thresholds recorded, SP-K1 baseline method fixed | pass | metrics.md change log 0.11 ([#433](https://github.com/naturelle137/UltraStar-nova/pull/433)); [vm-08-sensitivity-v1](vm-08-sensitivity-v1.md); SP-K4 values stay provisional, confirmed by the cto |
| 5 | Classic parse coverage and variant catalogue before DS-CUR screening (ML-F4, ML-D29) | pass | [ml-f4-coverage-v1](ml-f4-coverage-v1.md) (merged before `cur-v1`, #363 before #373) |

ML-T1 required levels (maturity-levels.md §7.2): ML-C23 L2, ML-C19 L2, ML-C11/C12/C13 L1 credited; ML-C15 L0. Exit evidence "ML-E4 profile sanity report": KPI-11 (a), (d) are carried by rc-sim-v0.2-gang-ballast §6.1; [rc-sim-v0.1-sanity](rc-sim-v0.1-sanity.md) is marked re-check ([reports README](README.md#rc-sim-records-with-double-subtracted-scope-cpu)) and carries no current claim.

## 3. Exit conditions (milestone-01.md §1.4)

| ID | State | Evidence / carry-over |
|---|---|---|
| M1-X1 | met | §2; credits §4 |
| M1-X2 | met | [ADR-0028](../../decisions/0028-product-stack.md) accepted (WP-M1-37) |
| M1-X3 | met | credits [walking-skeleton-l1](walking-skeleton-l1.md); DR-IF10 contract tests and CI end-to-end test green on `main` at `1780631` ([CI run, job `product`](https://github.com/naturelle137/UltraStar-nova/actions/runs/47521884094)) |
| M1-X4 | met | [owner-bundle-01](../../planning/owner-bundle-01.md), [#41](https://github.com/naturelle137/UltraStar-nova/issues/41): all five items answered (§6) |
| M1-X5 | met | the other 36 WP issues are closed; P1 WP-M1-40 (#426) and WP-M1-43 (#436) merged; no WP carry-over. Follow-up outside the WP list: [#335](https://github.com/naturelle137/UltraStar-nova/issues/335), app-shell RC-SIM runs ([wp-m1-52-integration](wp-m1-52-integration.md) §3.1) |
| M1-X6 | met | §7 |
| M1-X7 | with merge | this report; GOV-RV3 review of the exit PR; CEO notice in the exit job result |

## 4. Credits since plan start; batch check (M1-V3, GOV-RV3)

Check per row: evidence meets the level meaning (§5) and minimum evidence type; lower levels current (ML-R1, ML-D*); no invalidating change since (ML-R3).

| Credit | PR | Evidence | Batch check |
|---|---|---|---|
| ML-C1 L1 | #356 | [wp-m1-54-playback](wp-m1-54-playback.md), [skeleton](walking-skeleton-l1.md) | holds; TL-K7 first value re-measured (skeleton §2) |
| ML-C2 L1 | #356 | [wp-m1-56-live-pitch](wp-m1-56-live-pitch.md), skeleton | holds; TL-K4.S replay re-measured |
| ML-C3 L1:classic | #356 | [scoring-rules-v0-kpi10](scoring-rules-v0-kpi10.md), skeleton | holds; the product method changed from the placeholder to rules v0 (#409, ML-R3): re-evidenced by the end-to-end test (skeleton §2) |
| ML-C5 L1 | #356 | wp-m1-54-playback, skeleton | holds |
| ML-C21 L1 | #356 | [wp-m1-52-integration](wp-m1-52-integration.md), skeleton | holds; build and headless run on the dev PC in the gate run (§5) |
| ML-C22 L1 | #356 | skeleton | holds; catalogue tests green |
| ML-C11 L1 | #424 | [st1-l1](st1-l1.md) | holds; downstream SP-K2/SP-K3 of §5 there are version 1; values under the version 2 matching for the Spleeter and `mask` stems: st2-l1 §3 |
| ML-C12 L1 | #430 | [st2-l1](st2-l1.md) | holds (SP-K3 version 3 changes the judging form and thresholds; nothing is judged at L1) |
| ML-C13 L1 | #434 | [st3a-l1](st3a-l1.md) | holds; 11 of 106 selected songs not scored; stamp mismatch: the report says computed under metrics.md 0.9, its JSON stamp says 0.10 (SP-K4 computation unchanged) |
| ML-C19 L1 → L2 | #81, #435 | [rc-sim-v0.1-reproducibility](rc-sim-v0.1-reproducibility.md) §8, [rc-sim-v0.2-gang-ballast](rc-sim-v0.2-gang-ballast.md) §8, ADR-0018 | profile changed by #438 (ML-R3): re-evidenced under 0.2, holds; counting rules and the 3 % limit (e9416a1) precede the runs |
| ML-C23 L2 | #373, #377 | [ds-cur-v2](ds-cur-v2.md) | stale for SP-K2/SP-K3 after #425; re-evidenced here (§1); holds |
| ML-C20 L1 | #437 | [dr-ex11-l1](dr-ex11-l1.md) | holds (scripted run and DS-DEV equivalence check on 5 songs); eval-only models; not an ML-T1 requirement |

Credits lost (ML-R3): none after the ML-C23 and ML-C19 re-evidence. KPI-G44 flagged credits: none (no L4/L5 credit exists).

## 5. Verification run of this exit (QA)

| Check | Result |
|---|---|
| `scripts/check.sh` on the dev PC | `OK` at `1780631` (tools tests 1761 passed, 885 skipped: cargo not on the host, #439; product build, Rust tests, 96 headless product tests) and again on the exit branch before #438 was merged; the result on the final branch head is in the exit PR |
| CI at `1780631` | all jobs green; tools tests 2626 passed, 20 skipped |
| Stored-run recomputation (GOV-RV2 style) | `usn-report recompute` and `check` of the harness reports v1, v2: no differences; KPI-11 (b) CV from the five session 5 records (profile 0.1.2): 0.68 % / 0.49 % / 2.56 % as reported, and from the five quota-only records under 0.2: 1.91 % / 0.49 % / 1.81 % as reported; SP-K1 means (st1-l1 §3.1) and SP-K4 en/de shares (st3a-l1 §3) from per-song rows: as reported. SP-K2/SP-K3 aggregates of st2-l1 not recomputed (needs the corpus references) |
| Held-out discipline | ledger empty; no DS-HO evaluation in M1 (M1-R5) |
| Product flows in a window (virtual X display, OpenGL, synthetic songs) | controller-only: list → sing → result → name entry → next song; pause, restart, abort; microphone unavailable. All pass. 1440 px wide: no clipping. 390 px wide: the 16:9 canvas scales as a whole and text is not readable; no product target requires that width |
| Screenshots | [song list](../../pr-artifacts/37-exit-m1/1-song-list-1440.png), [singing](../../pr-artifacts/37-exit-m1/2-singing-1440.png), [pause](../../pr-artifacts/37-exit-m1/3-paused-1440.png), [result](../../pr-artifacts/37-exit-m1/4-result-1440.png), [microphone unavailable](../../pr-artifacts/37-exit-m1/5-mic-unavailable-1440.png); `-390` variants beside them |
| Limits | null audio driver, no physical microphone, controller events injected, no Gamescope, no NUC; the owner corpus was not played in the product here |

## 6. Decisions, defaults, deviations

| Kind | Content |
|---|---|
| New ADRs | ADR-0028 product stack (CEO), ADR-0029 UI direction Komet (CEO), ADR-0030 classic codec scope (agent) |
| Threshold and procedure decisions (cto) | KPI-11 versions 3, 4, 5 and profile `rc-sim/0.2` (ADR-0018); VM-10 values and SP-K1 baseline `mask` (metrics.md 0.11) |
| OB-01 | all answered (#41). OB-01.5 (OQ-26), OB-01.7 (OQ-13), OB-01.9 (GOV-H7): the CEO chose the recorded defaults. None defaulted by timeout |
| Defaulted escalations | HQ E22 (merge of #90 and branch deletion; default: nothing is done without consent): #90 was merged on 2026-12-02 |
| Accepted deviations (KPI-G31) | none |
| Deviations from plan or rules | ST1 stem source for ST2/ST3-A chosen after seeing results (st1-l1 §1, `[PROPOSAL]`). KPI-11 (b) passes only for B-CAL runs under the 3 % host limit, introduced after failed sessions. The runs used for (b) under 0.2 were counted as the quota-only arm of the #429 experiment, at tool commit 33db2c3 of its branch (squashed into #438). This exit WP declares `corpus: none` and `host_execution: none`; the ML-C23 re-evidence needed a read-only DS-DEV run through the owner wrapper (M1-R1), and §5 ran the gate and product on the host |

## 7. Registers and revisit triggers (M1-V4, M1-X6)

### 7.1 Risks (GOV-RK1; rows stay as registered; the cto reviews at this PR)

| Risk | Trigger since plan start | Assessment |
|---|---|---|
| R-01, R-02 | evidence and selection work | media/song guard green; no technology selection ADR for a F3 model; new weights registered eval-only |
| R-04, R-05, R-06 | first strand values (trigger SP-M2 exit not reached) | R-05 is the largest ML-T2 gap: SP-K2 headline match 0.207, best diagnostic 0.671, against SP-K2 F. R-06: ST3-A point estimates for en and de above SP-K4 F, other languages line-level. R-04: pretrained stems help downstream; SP-K1 cannot yet be judged (OQ-28) |
| R-07 | SP-P1 completion: fired | bias recorded (ds-cur-v2 §4) |
| R-10 | each F3 job | ADR-0013 records in st1-l1, st2-l1, st3a-l1; no stop |
| R-13, R-14 | SP-P2 start (R-14): fired | no admissible multitrack, proxies used; owner takes (OQ-16) still needed for SP-K6 |
| R-16 | each planning | both tracks progressed in M1 |
| R-17 | every credit | one stale credit found and re-evidenced (§1) |
| R-19, R-25 | RC-SIM evidence | scope checks pass under 0.2; ballast starvation of multi-threaded loads removed (#429, #438); remaining fidelity limits rc-sim-v0.2-gang-ballast §7; older records marked re-check |
| R-20 | first indicative SP-K8 in RC-SIM (st1-l1 §4, n = 3) | far inside SP-K8 F, uncalibrated; no SP-K8 judgement, so SR-DP02 is not yet due |
| R-23, R-31 | OB-01, escalations | no owner input blocks; E22 listed (§6) |
| R-24 | corpus runs | headroom checked in the strand reports |
| R-27 | codec/scoring changes | differential tests green in CI; local gap #439; debt row TD-003 |
| R-33 | "valid measurement fails": fired | trigger fired; the app shell now has hygiene-valid RC-SIM runs: [wp-m1-52-integration](wp-m1-52-integration.md) §3.1 (null sink, fixture tone) |
| R-03, R-08, R-09, R-11, R-12, R-15, R-18, R-21, R-22, R-26, R-28, R-35, R-36 | no trigger observed in this review | unchanged; R-26 and R-15 are due at the ML-P1 exit, R-36 before a public build |
| R-29, R-30, R-32, R-34 | HQ-operational | not assessed from HQ logs here |

### 7.2 Open questions

| OQ | Needed by | State |
|---|---|---|
| OQ-28, OQ-29, OQ-30 | before ML-C11/C12/C13 L2 evidence | new in M1; cto decisions, due first on the F3 lane |
| OQ-07 (strand part) | ML-T2 | open; first values exist |
| OQ-13 | SP-M3; reminder due at M1 exit / M2 start (M2-D4) | default stands (§9) |
| OQ-18 | ML-C18 L2 (M2) | open; AT-02 fallback, not asked (GOV-HQ4) |
| OQ-20 (b) | ML-T2 / ML-P4 | open, non-blocking |
| OQ-16 | ML-C15 L2 | open |

### 7.3 Technical debt (GOV-TD3, M1-TD2)

TD-001, TD-002 closed. TD-003 added here (reference/product duplication, GOV-TD1); trigger not fired. No fired row is unscheduled.

### 7.4 ADR revisit triggers (GOV-AD2)

| ADR | Trigger | Result |
|---|---|---|
| 0022 | product stack ADR defines layout conventions: **fired** (ADR-0028) | no change of decision: the product-code row delegates layout to the stack ADR. Its context sentence "not yet decided" is outdated (cto edit) |
| 0018 | RC-SIM-CAL, or KPI-11 shows limits not effective | not fired at this review; the 0.1.x ballast limitation was resolved by editing the ADR (#438) |
| 0030 | uncatalogued KPI-02 failure | not fired ([kpi-02-product](kpi-02-product.md): 0 uncatalogued) |
| 0001, 0011, 0014–0017, 0019–0021, 0023–0027, 0029 | as written in each ADR | no trigger observed |

## 8. Critical path (SR-U1)

| Topic | Assessment |
|---|---|
| M1 hypothesis (M1-CP-B) | the strand chain through DS-CUR and ST1 held; the last evidence to land was on the F4 branch (KPI-11 (b) reproducibility, ML-C19 L2). Delays seen: corpus drive not mounted (E26), quiet-host windows for RC-SIM (E27, E28) |
| ML-P1 `[HYPOTHESIS]` | unchanged from milestone-02.md M2-D3; DS-REC-R recordings (WP-M2-19) open the live-pitch method (DR-AD02) and scoring-baseline rows; ML-C18 L2 (WP-M2-08) |
| ML-T2 `[HYPOTHESIS]` | critical strand F3 ST2: SP-K2 far from F; then ST4 assembly (ML-C15 L1) and ST3-R L1 (ML-C14). Before judging: OQ-28..OQ-30, admission decisions for the eval-only Spleeter and CTC weights |
| F4 | measurement capacity: a quiet host; real-time loads under profile 0.2 not yet measured |
| Decision points | none moves to "decided" through ML-T1; no strategic redirect (KPI-G33) |

## 9. Feedback loop and next inputs

| Item | Content |
|---|---|
| Updates in this PR (GOV-FB2) | maturity-levels.md §7.1 ML-T1, §4 evidence links of ML-C3 and ML-C22; TD-003; ds-cur-v2 §6 and walking-skeleton-l1 §2 re-measured |
| For the cto (GOV-FB3, not edited here) | development-roadmap.md §5: DR-EX04 and DR-EX06 rows carry no result link (DR-U1); strategic-roadmap.md critical path (§8); docs/planning/README.md current-milestone pointer (PL-4, M2 planning docs job); ADR-0022 context; ML-C4 L1:loop can be proposed from the current product (`product/tests/test_gameflow.py`) |
| Owner input needed next | nothing blocking. OQ-13 reminder (lyrics policy, non-blocking, accepted default: report V0..V2 without headline claim, no external lyrics service); belongs in the next owner bundle (GOV-OB1) |
