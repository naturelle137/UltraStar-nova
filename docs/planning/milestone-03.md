---
id: milestone-03
title: Operational plan M3 – classic play on the reference platform (toward ML-P2, MVP candidate ML-V1); partial cut
status: approved
version: 0.4
date: 2026-12-14
depends_on: [milestone-02, exit-M2, maturity-levels, metrics, development-roadmap, strategic-roadmap, governance, process, ADR-0013, ADR-0015, ADR-0018, ADR-0021, ADR-0026, ADR-0027, ADR-0029, ADR-0034, ADR-0035]
traces: [CEO-55, ML-P2, ML-V1, AC-P2, SR-H1, SR-R0, SR-R1, SR-DP06, DR-M10..DR-M16, DR-REL1, DR-AD10, DR-EX18, DR-M05, GOV-P2, GOV-P5, GOV-HQ9, GOV-RG1, GOV-RG2, GOV-OB1, GOV-DOR1..5]
prefix: WP-M3-
---

# Operational plan M3

State: closed by the exit PR (WP-M3-17) as release candidate: AC-P2 rows 1–8 and 10 pass, exit conditions §2 in [exit-M3](../evidence/reports/exit-M3.md). ML-P2 is credited after the owner gate (GOV-RG2 steps 3–5), which holds no other work; GOV-RG1 (e) (candidate tag) is a decision request of that report. No WP carried over.

SSOT for M3 scope and cut. Format, field meanings, rules M1-R1..R6 and gating follow [milestone-01.md](milestone-01.md) (PL-1, ADR-0026) and are not restated; WP size per GOV-P5 (an M/L WP lists its milestone PRs; one HQ kind per job). `milestone-03-issues.yaml` = one-time issue-creation input; GitHub issues are the operational copy; [milestone-03-issue-map.md](milestone-03-issue-map.md) = WP → issue mapping.

## 0. Frame and cut rules

| ID | Statement | Marker |
|---|---|---|
| M3-00 | Partial cut: consumes [exit-M2](../evidence/reports/exit-M2.md) §8, §9 and the DR rows DR-M10..M15. DR-M16 is delivered ([dr-ex17](../evidence/reports/dr-ex17.md): local job path); its use is WP-M3-08. Highscores, search and browse, latency calibration UI (DR-M12, DR-M15) are in the product from M2; M3 evidences them. | [DERIVED GOV-P2, GOV-DR15] |
| M3-R1 | Cut rule M2-R1 applies: a row or separable part is cut only when every input exists or is a WP or open issue linked as blocked-by; an open gate keeps it coarse (§5) with the gate named. | [DECISION ADR-0026 cut rules, applied] |
| M3-R2 | M1-R1..R6 apply to every WP. WPs carry no `hq:hold` (GOV-HQ9) and are sequenced by blocked-by links. Backlog `issue_kind`: qa for qa WPs, research for research WPs. | [DERIVED GOV-HQ9, M1-R4] |
| M3-R3 | `priority`: P0 = output needed by an M3 exit condition; P1 = needed by the release candidate but not on the critical path; P2 = optional, carried over without blocking exit. | [DECISION ADR-0026, adapted] |
| M3-R4 | Open product issues [#588](https://github.com/naturelle137/UltraStar-nova/issues/588) (player setup, MVP scope, ADR-0015), [#585](https://github.com/naturelle137/UltraStar-nova/issues/585) and [#589](https://github.com/naturelle137/UltraStar-nova/issues/589) (prepared-song quality) run outside the cut. WPs that touch or measure the screens of #588 are blocked by it. | [DERIVED M3-R1] |
| M3-R5 | Evidence names its commit. A later change of the measured path re-measures only the affected rows (ML-R3); the release-candidate check of M3-C02 verifies this per row. | [DERIVED ML-R3, GOV-RG1] |

## 1. Milestone definition

### 1.1 Identity

| ID | Item | Content | Marker |
|---|---|---|---|
| M3-D1 | Name / target | M3 – classic play on the reference platform: release candidate for ML-V1 per GOV-RG1 and the ML-P2 gate package handed to the CEO. ML-P2 is credited after the owner gate (GOV-RG2); release go stays a CEO decision (GOV-DR2/DR6). The release v0.1.0 (SR-R5) is published as a GitHub release by the artefact workflow after the CEO go (GOV-RG2 (6)), not by M3 planning. | [DERIVED ML-P2, SR-R0, GOV-RG1] |
| M3-D2 | Scope (DR rows) | DR-M10..M15 (ML-P2); DR-M05 debt (TD-004) as F3 lookahead. Cut: §3. Coarse: §5. | [DERIVED DR §13] |
| M3-D3 | Critical path | F4: packaging decision → artefact → KPI-14; frame cost → TL-K5/K7 Q (≥ 10 h exposure); controller operation (KPI-08) → gate package → owner session. | [HYPOTHESIS exit-M2 §8, SR-SY-P2] |
| M3-D4 | Owner inputs | [owner-bundle-03.md](owner-bundle-03.md): nothing blocks an agent; the owner session blocks the release only. | [DERIVED GOV-OB1, GOV-HQ4] |
| M3-D5 | Player-visible increments | Player setup and Open Mic (#588), controller-only full-screen play (WP-M3-08), install and start from gaming mode (WP-M3-10), view defaults that stay smooth on the iGPU (WP-M3-01). | [DERIVED ML-P2] |

### 1.2 ML-P2 levels and carriers

Current levels: [exit-M2](../evidence/reports/exit-M2.md) §4 and maturity-levels.md §4. Credits are proposed by the named report and merged under GOV-RV3; levels are cumulative (ML-R1).

| Capability: now → ML-P2 | Carrier | Open beyond the WPs |
|---|---|---|
| ML-C1 L3 → L5[P2] | WP-M3-01, 02 | owner acceptance |
| ML-C2 L3 → L5[P2] | WP-M3-03 | owner acceptance (real microphone) |
| ML-C3 L3:classic → L5[P2]:classic | WP-M3-03 | owner acceptance; ML-D24 (C18 L5) |
| ML-C4 L3:loop → L5[P2]:full | WP-M3-04, 08 | owner acceptance |
| ML-C5 L3 → L4 | WP-M3-06 | — |
| ML-C6 L3:classic → L4:classic | WP-M3-06 | — |
| ML-C7 L2 → L5[P2] | WP-M3-07, 08 | L4/L5 merge after L3; owner acceptance |
| ML-C17 L0 → L5[P2] | WP-M3-08 | owner acceptance in gaming mode |
| ML-C18 L2 → L5[P2] | WP-M3-02, 03 | real device latency (OQ-18, AT-02 until then) |
| ML-C19 L2 → L3 | WP-M3-05 | — |
| ML-C21 L1 → L5[P2] | WP-M3-09, 10, 11, 05, 14 | owner install |
| ML-C22 L3:de → L5[P2]:de | KPI-09 suite (green) | owner acceptance |
| ML-C23 ≥ L1 with frozen gate list | met | — |

### 1.3 Shortfall (named, not filled)

| ID | Statement | Marker |
|---|---|---|
| M3-S1 | ML-P2 is not reachable with the WPs of §3 alone: AC-P2 row 9 is the owner's run on the NUC, and the gate package and release-candidate PR stay coarse (§5) until rows 1–8 are evidenced. | [DERIVED GOV-RG1, ML-R7] |
| M3-S2 | Device latency is not measured: no electrical loopback (OQ-18). The registered fallback AT-02 applies, marked as such; the owner judges latency feel in OA-05/OA-06. | [SOURCE metrics.md AT-02, AT-03] |
| M3-S3 | The F3 lane gets one debt WP. MS2/MS3 of WP-M2-34 stay stopped (M2-RP8); ML-C11 L2 is rejected (ADR-0035, [st1-downstream-l2](../evidence/reports/st1-downstream-l2.md)), so DR-M02/M03 L2 stay coarse (M2-RP10 outcome); OQ-13 gates DR-M04 L2. ML-T2 is not a goal of M3. Prepared-song quality is carried by #585 and #589, not by a WP. | [DERIVED ADR-0013, ML-D12, ML-D13] |

## 2. Exit conditions

| ID | Condition | Carrier | Marker |
|---|---|---|---|
| M3-X1 | Release candidate per GOV-RG1: AC-P2 rows 1–8 and 10 pass in RC-SIM, required levels except those needing ML-E6 credited, no open blocker/critical issue, CI build from a candidate tag. | WP-M3-01..11, 14, M3-C02 | [SOURCE GOV-RG1] |
| M3-X2 | Gate package (VM-06) and gate decision bundle (KPI-G31, SR-DP06) handed to the CEO (GOV-RG2 steps 1, 2). | M3-C01 | [SOURCE GOV-RG2, DR-M14] |
| M3-X3 | All P0 WPs merged or superseded by a recorded re-plan; open P1/P2 WPs carried over with reason; registers, TD rows and ADR triggers reviewed (GOV-RK1, GOV-TD3, GOV-AD2). | M3-C02 | [DERIVED GOV-AC4] |
| M3-X4 | RC exit PR (GOV-V3 with GOV-RV4) with `docs/evidence/reports/exit-M3.md`. The owner gate (GOV-RG2 steps 3–5) follows and does not hold other work (GOV-RG3). | M3-C02 | [DERIVED PL-4] |

## 3. Work packages (cut in full)

### 3.1 Summary (authoritative for ID, kind, priority, strand and dependencies)

`#588` = open product issue (M3-R4); WP-M3-NN = this plan. Issues: [milestone-03-issue-map.md](milestone-03-issue-map.md). Without an open dependency at the cut: WP-M3-03, 05, 06, 07, 09, 12, 13, 14.

| WP | Title | Size | Kind | Prio | Crit | Strand | DR row | Depends on |
|---|---|---|---|---|---|---|---|---|
| WP-M3-01 | Product: measure frame cost of the play screen on the iGPU in RC-SIM and set the glow level that fits | S | implement | P0 | yes | F4 | DR-M12 (display), ADR-0029 revisit | #588 |
| WP-M3-02 | Measure TL-K7 and TL-K5 against Q on DS-GATE-C in RC-SIM LC-1 | M | qa | P0 | yes | F4 | DR-M10 (AC-P2 row 1) | WP-M3-01 |
| WP-M3-03 | Measure live input and scoring reproducibility against Q in RC-SIM LC-1 | S | qa | P0 | yes | F1 | DR-M10 (AC-P2 rows 2, 3) | — |
| WP-M3-04 | Measure TL-K2.P against Q on DS-GATE-C in RC-SIM LC-1 | S | qa | P0 | yes | F1 | DR-M10 (AC-P2 row 4) | #588 |
| WP-M3-05 | Measure TL-K8 resource fit of the game in RC-SIM LC-1 | S | qa | P0 | yes | F4 | DR-M10 (AC-P2 row 5), DR-HW02 | — |
| WP-M3-06 | Measure corpus-scale import and rescan in RC-SIM | S | qa | P0 | yes | F2 | DR-M11 (AC-P2 row 6) | — |
| WP-M3-07 | Measure search and browse at 5,000 entries in RC-SIM and credit ML-C7 | S | qa | P0 | yes | F2 | DR-M11, DR-M15 (AC-P2 row 7) | — |
| WP-M3-08 | Product: complete every flow by controller alone in nested Gamescope (KPI-08) | M | implement | P0 | yes | F4 | DR-M12 (AC-P2 row 8) | #588 |
| WP-M3-09 | Spike three package formats and decide the packaging ADR (DR-EX18, DR-AD10) | M | research | P0 | yes | F4 | DR-M13 (DR-EX18, DR-AD10) | — |
| WP-M3-10 | Product: build an installable artefact in CI with install guide and gaming-mode launch entry | M | implement | P0 | yes | F4 | DR-M13 | WP-M3-09, WP-M3-14 |
| WP-M3-11 | Verify the packaged game with KPI-14 on Bazzite and a non-Bazzite Linux | S | qa | P0 | yes | F4 | DR-M13 (AC-P2 row 8) | WP-M3-10 |
| WP-M3-12 | Package the RC-SIM-CAL calibration so the owner can run it on the NUC | S | implement | P2 | no | F4 | DR-M14 (RC-SIM-CAL part) | — |
| WP-M3-13 | Pay TD-004: the auto-prep chain uses the current voicing gate | S | implement | P2 | no | F3 | DR-M05 (TD-004) | — |
| WP-M3-14 | Product: generate third-party notices and SBOM for the whole release build | S | implement | P0 | yes | F4 | DR-M13, DR-REL-R3 | — |
| WP-M3-15 | Gate package for the ML-P2 owner session: checklist file, install guide, songs, CI build | S | implement | P0 | yes | F4 | DR-M14 (M3-C01) | — |
| WP-M3-16 | Gate decision bundle for ML-P2 in plain German | S | docs | P0 | yes | F4 | DR-M14 (M3-C01) | WP-M3-02, #671 |
| WP-M3-17 | RC exit pack and exit-M3 report | M | qa | P0 | yes | all | M3-C02 | WP-M3-02, #671, WP-M3-15, WP-M3-16 |

### 3.2 WP details

Measuring WPs share the RC-SIM host lock: they are independent in content, but their measured runs queue.

#### WP-M3-01 Product: measure frame cost of the play screen on the iGPU in RC-SIM and set the glow level that fits

```yaml
id: WP-M3-01
size: S
kind: implement
priority: P0
traces: ADR-0029, UID-F2, UID-F5, TL-K7, TL-K5, TL-K8, LC-1, ML-C1, ML-C19, DR-HW01
goal: 'The play screen runs at 60 Hz on the RC-SIM iGPU with the default view settings of the release, chosen from frame-time evidence.'
files:
- 'product/godot/ui/komet.gd, ui/render_scaler.gd, highway.gd: only if the evidence asks for a change; product/core/crates/usn-core/src/prefs.rs (default of glow / render scale in display.json)'
- 'product/tests/measure.py or tools/src/usn/productrun.py: frame-time capture of a full song in LC-1'
- 'docs/evidence/reports/frame-cost-rcsim.md (new); docs/development/ui-direction.md UID-F2; docs/development/config-files.md if a default changes'
acceptance:
- 'Frame-time distribution and late-frame share at 1920x1080 / 60 Hz, iGPU only, LC-1, over at least 3 DS-GATE-C songs, for glow full and reduced and for render scale 100 % and the best FSR step; the enumeration shows the dGPU absent (KPI-11 (a))'
- 'The default is the best-looking setting without late frames in play; notes and lyrics are never dropped (UID-F2); a default change carries before/after screenshots in the PR'
- 'ADR-0029 revisit trigger answered in the report; no reference-platform claim beyond RC-SIM (R-19: UHD 630 is not the NUC iGPU)'
validation: 'GOV-RV1/RV2; ML-E4; scripts/check.sh.'
host_execution: 'Measured runs on the host inside the RC-SIM scope wrapper (ADR-0018, ADR-0021), under the RC-SIM host lock, in resumable chunks; rules M1-R1..R6.'
```

#### WP-M3-02 Measure TL-K7 and TL-K5 against Q on DS-GATE-C in RC-SIM LC-1

```yaml
id: WP-M3-02
size: M
kind: qa
priority: P0
traces: AC-P2 row 1, TL-K5, TL-K7, ML-C1, ML-C18, ML-D23, LC-1, DS-GATE-C, RC-SIM-STRESS
goal: 'AC-P2 row 1 has a verdict: TL-K5 Q and TL-K7 Q in RC-SIM, with ML-C1 and ML-C18 L4/L5 proposed only where met.'
files:
- 'tools/src/usn/productrun.py, dropouts.py (reuse; fix tool defects found)'
- 'docs/evidence/reports/ac-p2-sync.md (+ .json) (new)'
acceptance:
- 'Milestone PR 1: TL-K7 Q on all 30 gate songs plus the DS-FIX sync song; whether the dev-PC session had an active display output is stated (else nested headless gamescope, recorded as a deviation)'
- 'Milestone PR 2: TL-K5 Q with the exposure of metrics.md, stream start included; every event listed with its source; ML-C18 L4/L5 proposed only within AT-02 and marked so (OQ-18)'
- 'RC-SIM-STRESS run if metrics.md section 2.1 triggers it (AC-P2 row 10); a miss opens a fix issue with severity and the report names the cause'
validation: 'GOV-RV3; ML-E4; scripts/check.sh.'
host_execution: 'Measured runs on the host inside the RC-SIM scope wrapper (ADR-0018, ADR-0021), under the RC-SIM host lock, in resumable chunks; rules M1-R1..R6.'
```

#### WP-M3-03 Measure live input and scoring reproducibility against Q in RC-SIM LC-1

```yaml
id: WP-M3-03
size: S
kind: qa
priority: P0
traces: AC-P2 rows 2 and 3, TL-K4.S, TL-K3.S, KPI-01.FB, TL-K6.D, KPI-10, ML-C2, ML-C3, ML-C18, DS-SYN, DS-REC-R, LC-1
goal: 'AC-P2 rows 2 and 3 have verdicts with RC-SIM evidence of the current product.'
files:
- 'tools/src/usn (productrun, audio, replay: reuse; run them inside usn-rcsim)'
- 'docs/evidence/reports/ac-p2-input-scoring.md (new)'
acceptance:
- 'TL-K4.S, TL-K3.S, KPI-01.FB (procedures and sample sizes of metrics.md) and TL-K6.D with rules v1 are reported against F and Q with the stamps of KPI-G42'
- 'Existing evidence is linked instead of re-measured only where it is RC-SIM, rules v1 and unaffected by later product changes (ML-R3), with the commit named'
- 'Device latency stays marked as AT-02 fallback (OQ-18); credits proposed only for met levels; a miss opens an issue'
validation: 'GOV-RV3; ML-E4; scripts/check.sh.'
host_execution: 'Measured runs on the host inside the RC-SIM scope wrapper (ADR-0018, ADR-0021), under the RC-SIM host lock, in resumable chunks; rules M1-R1..R6.'
```

#### WP-M3-04 Measure TL-K2.P against Q on DS-GATE-C in RC-SIM LC-1

```yaml
id: WP-M3-04
size: S
kind: qa
priority: P0
traces: AC-P2 row 4, TL-K2.P, ML-C4, DS-GATE-C, LC-1
goal: 'AC-P2 row 4 has a verdict: time to the first singable line of a prepared song on the reference profile.'
files:
- 'product/tests/tlk2_product.py (RC-SIM run mode; player setup flow of #588)'
- 'docs/evidence/reports/ac-p2-start.md (new)'
acceptance:
- 'Procedure of metrics.md TL-K2.P (page cache evicted, sessions as defined) in RC-SIM LC-1; median and p90 against F and Q; t_play validation at AT-02'
- 'The display used is stated (active output or nested headless gamescope as deviation); a miss opens an issue with the start-time breakdown'
validation: 'GOV-RV3; ML-E4; scripts/check.sh.'
host_execution: 'Measured runs on the host inside the RC-SIM scope wrapper (ADR-0018, ADR-0021), under the RC-SIM host lock, in resumable chunks; rules M1-R1..R6.'
```

#### WP-M3-05 Measure TL-K8 resource fit of the game in RC-SIM LC-1

```yaml
id: WP-M3-05
size: S
kind: qa
priority: P0
traces: AC-P2 row 5, TL-K8, DR-HW02, ML-C19, ML-C21, ML-D02, LC-1
goal: 'AC-P2 row 5 has a verdict and the runtime share of the budget ledger exists.'
files:
- 'tools/src/usn/rcsim.py, resfit.py (reuse; product runner)'
- 'docs/evidence/reports/ac-p2-resources.md (new)'
acceptance:
- 'Whole-scope memory.peak and oom_kill over full gate songs including the longest, library of corpus size loaded: TL-K8 F and Q'
- 'Budget ledger table (DR-HW02): runtime share of memory and CPU; storage footprint of the release build and its bundled preparation environment reported'
- 'ML-C19 L3 proposed if the run is an automated job that stamps the profile version'
validation: 'GOV-RV3; ML-E4; scripts/check.sh.'
host_execution: 'Measured runs on the host inside the RC-SIM scope wrapper (ADR-0018, ADR-0021), under the RC-SIM host lock, in resumable chunks; rules M1-R1..R6.'
```

#### WP-M3-06 Measure corpus-scale import and rescan in RC-SIM

```yaml
id: WP-M3-06
size: S
kind: qa
priority: P0
traces: AC-P2 row 6, KPI-02, KPI-03, KPI-04.IMP, TL-K8, ML-C5, ML-C6, LC-U
goal: 'AC-P2 row 6 has a verdict: the owner collection imports and rescans correctly within the budget.'
files:
- 'product/tests/corpus_smoke.py, measure_search.py (reuse inside usn-rcsim)'
- 'docs/evidence/reports/ac-p2-import.md (new)'
acceptance:
- 'KPI-02 F on the corpus, KPI-03 suite green and corpus part, KPI-04.IMP completes, TL-K8 F, all in RC-SIM LC-U; lyric-free aggregates only'
- 'ML-C5 L4 and ML-C6 L4:classic proposed only if met; a failure opens an issue'
validation: 'GOV-RV3; ML-E4; scripts/check.sh.'
host_execution: 'Measured runs on the host inside the RC-SIM scope wrapper (ADR-0018, ADR-0021), under the RC-SIM host lock, in resumable chunks; rules M1-R1..R6.'
```

#### WP-M3-07 Measure search and browse at 5,000 entries in RC-SIM and credit ML-C7

```yaml
id: WP-M3-07
size: S
kind: qa
priority: P0
traces: AC-P2 row 7, KPI-04.SRCH, KPI-04.NAV, KPI-06, DS-LIB-SCALE, DS-Q, ML-C7, LC-U
goal: 'AC-P2 row 7 has a verdict, and ML-C7 has the L1, L2 and L4 evidence its later levels build on.'
files:
- 'product/tests/measure_search.py (reuse inside usn-rcsim)'
- 'docs/evidence/reports/ac-p2-search.md (new)'
acceptance:
- 'KPI-04.SRCH/NAV Q at DS-LIB-SCALE 5,000 and KPI-06 suite green in RC-SIM LC-U, with rendering on the iGPU'
- 'ML-C7 L1 and L2 proposed per met threshold; L4 and L5 evidence is recorded and credited only after L3 (WP-M3-08, ML-R1; credit batch M3-C02)'
validation: 'GOV-RV3; ML-E4; scripts/check.sh.'
host_execution: 'Measured runs on the host inside the RC-SIM scope wrapper (ADR-0018, ADR-0021), under the RC-SIM host lock, in resumable chunks; rules M1-R1..R6.'
```

#### WP-M3-08 Product: complete every flow by controller alone in nested Gamescope (KPI-08)

```yaml
id: WP-M3-08
size: M
kind: implement
priority: P0
traces: AC-P2 row 8, KPI-08, KPI-15, ML-C17, ML-C7, ML-C4, ML-D25, DR-EX17, DR-TE16, R-18, R-28
goal: 'A player starts the game full-screen under Gamescope and reaches and leaves every screen with a controller only.'
files:
- 'product/tests: KPI-08 suite driving the product under gamescope with a uinput pad (new; flow catalogue of tools/src/usn/padsuite.py, mechanisms of docs/evidence/reports/dr-ex17.md)'
- 'product/godot/main.gd and screen scripts: fixes the suite finds (focus, text entry, full-screen, controller disconnect)'
- 'docs/evidence/reports/kpi-08-gamescope.md (new, with the Gamescope issue catalogue)'
acceptance:
- 'Milestone PR 1: the suite covers every flow (start, setup, library, search, filter, sing, pause, abort, result, name entry, highscores, settings, calibration, devices, exit) and lists the failing ones'
- 'Milestone PR 2: all flows pass full-screen in nested gamescope at 1920x1080 with real uinput events; the local job command is documented (DR-TE16); scripts/check.sh stays runnable without uinput'
- 'Report proposes ML-C17 L1..L3, ML-C7 L3 and ML-C4 L3:full with their evidence'
validation: 'GOV-RV1/RV3; ML-E5, ML-E1; scripts/check.sh plus the local KPI-08 job.'
```

#### WP-M3-09 Spike three package formats and decide the packaging ADR (DR-EX18, DR-AD10)

```yaml
id: WP-M3-09
size: M
kind: research
priority: P0
traces: DR-EX18, DR-AD10, DR-TE13, DR-IF17, KPI-14, KPI-11, TL-K8, ML-C21, R-25, SYS-25
goal: 'One packaging format is chosen from evidence for the owner install on Bazzite and one non-Bazzite Linux.'
files:
- 'docs/decisions/00NN-packaging-format.md (new ADR, next free number)'
- 'docs/evidence/reports/dr-ex18.md (new)'
- 'prototype scripts under experiments/ (ADR-0022)'
acceptance:
- 'At most 3 formats; per format: install and launch on Bazzite desktop and gamescope, one non-Bazzite container, microphone and iGPU access, all PIDs in the RC-SIM scope, footprint, bundled preparation environment'
- 'ADR names format, install path, update path and gaming-mode launch entry; GitHub release as the channel (ADR-0037)'
- 'Timebox 2 jobs; fallback: relocatable tarball (DR-AD10 default)'
validation: 'GOV-RV1; ML-E1; scripts/check.sh.'
notes: 'ADR-0013 fields: serves TL-P5 / BZ-17; hypothesis DR-EX18; decision rule above; no SP-K metric.'
```

#### WP-M3-10 Product: build an installable artefact in CI with install guide and gaming-mode launch entry

```yaml
id: WP-M3-10
size: M
kind: implement
priority: P0
traces: DR-M13, DR-IF17, DR-REL-R1, DR-REL-R3, KPI-14, ML-C21, ML-C17, OA-01, OA-02
goal: 'The owner downloads one artefact, installs it by a short guide and starts the game from Bazzite gaming mode.'
files:
- 'product packaging scripts per the ADR of WP-M3-09; product/build.sh, bundle-prep.sh'
- '.github/workflows (artefact job; tag build)'
- 'docs/development/install.md (new, German-speaking owner can follow it; project doc in English with the exact commands)'
acceptance:
- 'Milestone PR 1: one command builds the artefact from a clean checkout, including notices and SBOM of WP-M3-14; it runs outside the checkout and plays a DS-FIX song'
- 'Milestone PR 2: CI builds the artefact from a tag; install guide and gaming-mode launch entry; GitHub release on a `v*` tag with the CHANGELOG section as notes, dry-run by workflow_dispatch; no store'
- 'OS-specific code stays behind the platform layer (SYS-27 check green); config and data follow XDG paths'
validation: 'GOV-RV1; ML-E5; scripts/check.sh.'
```

#### WP-M3-11 Verify the packaged game with KPI-14 on Bazzite and a non-Bazzite Linux

```yaml
id: WP-M3-11
size: S
kind: qa
priority: P0
traces: AC-P2 row 8, KPI-14, ML-C21, TL-K8, SYS-25
goal: 'AC-P2 row 8 (install part) has a verdict on the CI artefact.'
files:
- 'tools/src/usn/installsuite.py (real artefact adapter)'
- 'docs/evidence/reports/kpi-14.md (new)'
acceptance:
- 'KPI-14: clean install from the CI artefact plus smoke run on Bazzite and one non-Bazzite Linux; two builds of one commit both pass; songs and settings survive reinstall and uninstall'
- 'ML-C21 L2 and L3 proposed; footprint reported (L4 input)'
validation: 'GOV-RV3; ML-E5; scripts/check.sh.'
host_execution: 'Measured runs on the host inside the RC-SIM scope wrapper (ADR-0018, ADR-0021), under the RC-SIM host lock, in resumable chunks; rules M1-R1..R6.'
```

#### WP-M3-12 Package the RC-SIM-CAL calibration so the owner can run it on the NUC

```yaml
id: WP-M3-12
size: S
kind: implement
priority: P2
traces: DR-M14, OA-19, VM-06, ML-C19, KPI-G33, R-19, R-20, GOV-HQ4
goal: 'OA-19 is a single command on a plain Bazzite NUC, without a developer checkout, and it has been tested in RC-SIM against itself.'
files:
- 'tools/src/usn/rcsim_cal.py (reuse); one self-contained runner'
- 'tools/README.md section usn-rcsim-cal; docs/evidence/reports/rcsim-cal-selftest.md (new)'
acceptance:
- 'The runner works from a copied folder on a fresh container without repo, distrobox or developer tools beyond what it brings; model and package licences admitted'
- 'Self-comparison in RC-SIM gives c = 1 and is flagged as no calibration evidence; owner instructions fit on one page'
- 'Nothing is asked of the owner by this WP'
validation: 'GOV-RV1; scripts/check.sh.'
```

#### WP-M3-13 Pay TD-004: the auto-prep chain uses the current voicing gate

```yaml
id: WP-M3-13
size: S
kind: implement
priority: P2
traces: TD-004, DR-M05, ML-C15, ML-C12, SP-K2, SP-K3, KPI-16
goal: 'usn.pipeline groups and quantises notes without the former voicing gaps, so the next F3 chain measurement is not biased by it.'
files:
- 'tools/src/usn/pipeline.py (ContourStage.params), line grouping and quantisation in tools/src/usn/assemble.py; tools/tests'
- 'docs/registers/technical-debt.md'
acceptance:
- 'ContourStage uses the usn.contour default; synthetic known-answer songs keep their lines and notes; KPI-16 round trip green'
- 'TD-004 row closed; no quality claim (no DS-DEV judgement in this WP)'
validation: 'GOV-RV1; scripts/check.sh.'
```

#### WP-M3-14 Product: generate third-party notices and SBOM for the whole release build

```yaml
id: WP-M3-14
size: S
kind: implement
priority: P0
traces: DR-REL-R3, GOV-RV4, ADR-0027, ML-C21, R-36
goal: 'A build lists every shipped third-party component with licence text, and fails on an unlisted or incompatible one.'
files:
- 'tools/src/usn/bundle_notices.py (extend to Rust crates, Godot, fonts, ported code, brand assets) or a sibling module'
- 'product/build.sh --release; docs/legal/licensing.md, third-party.md'
acceptance:
- 'The release build writes NOTICES and an SBOM covering product core, engine, fonts and the preparation environment; the AGPL-3.0-or-later mark and the corresponding-source pointer are included'
- 'A test with an injected unlisted component fails the build; R-36 (AAC) is named in the notices review and stays open for the public-build decision'
validation: 'GOV-RV1; scripts/check.sh.'
```

#### WP-M3-15 Gate package for the ML-P2 owner session
Issue [#672](https://github.com/naturelle137/UltraStar-nova/issues/672) carries goal, files and acceptance (VM-06, ML-E6, metrics.md §8 OA items marked for ML-P2, GOV-RG2 (1), DR-REL-R1). Free-licence songs only.

#### WP-M3-16 Gate decision bundle for ML-P2 in plain German
Issue [#673](https://github.com/naturelle137/UltraStar-nova/issues/673) (GOV-OB1 (c), GOV-RG2 (2), KPI-G31, SR-DP06, OQ-10, OQ-19, ML-A9). Every AC-P2 Q miss is fixed or a deviation request.

#### WP-M3-17 RC exit pack and exit-M3 report
Issue [#674](https://github.com/naturelle137/UltraStar-nova/issues/674) (GOV-RG1 (a)–(e), GOV-RV4, M3-R5 re-measurement, credit batch, register review; PL-4).

## 4. Dependency graph

`Depends on` of §3.1 is authoritative; edges are GitHub blocked-by links. Chains: #588 → 01 → 02; #588 → 04, 08; 09 + 14 → 10 → 11; 02 + #671 → 16; 02 + #671 + 15 + 16 → 17. #671 = TL-K5 fix issue of AC-P2 row 1 (M3-RP2).

## 5. Coarse rows

No WP, no issue, no named files; cut by plan PR (GOV-DR15) when the gate opens, taking the next free WP-M3 number.

| ID | DR row: content | Gate |
|---|---|---|
| M3-C01 | DR-M14: gate package (CI build, install guide, checklist file, songs; VM-06, ML-E6) and the one gate bundle (GOV-OB1 (c): CEO-marked Q values and accepted deviations KPI-G31, latency status OQ-19, desktop-mode fallback ML-A9; recommendation "no release; continue other work", GOV-RG2) | cut (M3-RP1, M3-R1 with blocked-by links): WP-M3-15, WP-M3-16; the gate bundle is drafted in [owner-bundle-03](owner-bundle-03.md) §5 (sent by the cto, GOV-RG2 (2)) |
| M3-C02 | RC exit pack and exit report `exit-M3.md` (qa; GOV-RG1 (a)–(e), GOV-RV4), re-measurement of rows affected by later changes (M3-R5), credit batch | delivered: WP-M3-17 ([exit-M3](../evidence/reports/exit-M3.md)) |
| M3-C03 | carried by [M4-C01](milestone-04.md) (AT-03 device-level evidence) | gate there |
| M3-C04 | carried by [M4-C02](milestone-04.md) (DR-M02, DR-M03) | gate there |
| M3-C05 | carried by [M4-C03](milestone-04.md) (DR-M04 L2) | gate there |
| M3-C06 | carried by [M4-C04](milestone-04.md) (lead-vocal isolation, remainder of #589) | gate there |

## 6. Re-planning triggers

| ID | Trigger (detectable) | Action | Authority | Marker |
|---|---|---|---|---|
| M3-RP1 | All of WP-M3-01..11 and 14 merged | Cut M3-C01, M3-C02 | cto (GOV-DR15) | [DERIVED GOV-RG1] |
| M3-RP2 | An AC-P2 row misses Q | Fix WP or issue with severity; if the miss is not fixable in budget, put it in the gate bundle as a deviation request (KPI-G31) | cto; CEO accepts a deviation | [SOURCE KPI-G31] |
| M3-RP3 | WP-M3-08 or the gate shows Gamescope unusable (ML-F3 fails) | ML-A9: desktop mode on the NUC | cto; CEO at the gate | [SOURCE ML-A9, SR-B4] |
| M3-RP4 | Fewer executable WPs than HQ `issue_buffer` and none can be cut | Next plan or re-cut (PL-3) | cto | [SOURCE PL-3] |

## 7. Registers touched

| Item | Reference |
|---|---|
| Decisions | DR-AD10 packaging ADR (WP-M3-09); ADR-0029 revisit (WP-M3-01) |
| Open questions | OQ-19 (gate bundle); OQ-18 and OQ-13 gates carried by M4-C01, M4-C03; none added |
| Risks | R-18, R-28 (WP-M3-08), R-19 (WP-M3-01, 02, 12), R-25 (WP-M3-09), R-36 (WP-M3-14, [owner-bundle-03](owner-bundle-03.md)) |
| Technical debt | TD-004 → WP-M3-13 (scheduled, GOV-TD3); TD-003 open, trigger not fired |
| Note for the next F3 chain WP | carried by WP-M4-02 ([milestone-04.md](milestone-04.md)) |
