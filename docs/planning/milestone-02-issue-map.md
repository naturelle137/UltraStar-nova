---
id: milestone-02-issue-map
status: living
date: 2026-12-09
source: docs/planning/milestone-02-issues.yaml (consumed 2026-12-04; WP-M2-20..25 2026-12-05; WP-M2-26..30 2026-12-06); WP-M2-31..33 cut directly in milestone-02.md 0.9; WP-M2-34 cut directly in milestone-02.md 0.11; WP-M2-40/41 cut directly in milestone-02.md 0.13; WP-M2-42..46 cut directly in milestone-02.md 0.15; WP-M2-47/48 in 0.16
---

# Milestone 2 – WP → GitHub issue map

Fully cut WPs only (milestone-02.md §3); coarse parts (§5) have no issue. All WP issues carry `work-package`; none carries `hq:hold` (backlog `issue_kind` per M2-R2). Blocked-by links follow depends_on; the issues created from the input are also blocked by the plan issue that cut them (#388; WP-M2-20: #428; WP-M2-21..25: #451; WP-M2-26/27: #461; WP-M2-28: #468; WP-M2-29..30: #478; WP-M2-31..34: none, cut by the plan PR itself; WP-M2-47: #552; WP-M2-48: #565). Links to closed issues do not block.

| WP | Issue | REST id | Title | Blocked by | Created |
|---|---|---|---|---|---|
| WP-M2-01 | [#61](https://github.com/naturelle137/UltraStar-nova/issues/61) | 6690553215 | Generate the DS-LIB-FAULT fault-injection library with oracle verdicts | #4, #6 | 2026-11-30 |
| WP-M2-02 | [#62](https://github.com/naturelle137/UltraStar-nova/issues/62) | 6690553841 | Generate DS-LIB-SCALE synthetic libraries and DS-Q query sets with oracle results | #4, #6 | 2026-11-30 |
| WP-M2-03 | [#63](https://github.com/naturelle137/UltraStar-nova/issues/63) | 6690554368 | Implement the frozen offline reference tracker for DS-REC-R | #5, #20 | 2026-11-30 |
| WP-M2-04 | [#64](https://github.com/naturelle137/UltraStar-nova/issues/64) | 6690554981 | Define the DS-REC-R replay manifest and replay driver on AT-02 | #63, #21 | 2026-11-30 |
| WP-M2-05 | [#65](https://github.com/naturelle137/UltraStar-nova/issues/65) | 6690555573 | Draft the readiness semantics: DR-IF03 states, transitions, fallback offers, VM-12 scenarios | — | 2026-11-30 |
| WP-M2-06 | [#66](https://github.com/naturelle137/UltraStar-nova/issues/66) | 6690556209 | Test headless Gamescope and uinput automation on a hosted runner (DR-EX17) | — | 2026-11-30 |
| WP-M2-07 | [#391](https://github.com/naturelle137/UltraStar-nova/issues/391) | 6783242317 | Build the product audio measurement tooling for dropouts, latency and synchronicity on AT-02 | #388 | 2026-12-04 |
| WP-M2-08 | [#392](https://github.com/naturelle137/UltraStar-nova/issues/392) | 6783243932 | Measure dropouts, synchronicity and latency on DS-GATE-C songs and propose ML-C18 L2 | #388, #391, #393 | 2026-12-04 |
| WP-M2-09 | [#393](https://github.com/naturelle137/UltraStar-nova/issues/393) | 6783247648 | Product: decode and resample the song audio formats of the corpus | #388 | 2026-12-04 |
| WP-M2-10 | [#394](https://github.com/naturelle137/UltraStar-nova/issues/394) | 6783248654 | Measure KPI-02 and the corpus part of KPI-03 with the product | #388, #393, #397 | 2026-12-04 |
| WP-M2-11 | [#395](https://github.com/naturelle137/UltraStar-nova/issues/395) | 6783249857 | Product: choose microphone and output device in the settings | #388 | 2026-12-04 |
| WP-M2-12 | [#396](https://github.com/naturelle137/UltraStar-nova/issues/396) | 6783250850 | Product: score with scoring rules v0 in place of naive-0 | #388 | 2026-12-04 |
| WP-M2-13 | [#397](https://github.com/naturelle137/UltraStar-nova/issues/397) | 6783251823 | Product: persistent library with rescan and audio-only entries, passing KPI-03 | #388 | 2026-12-04 |
| WP-M2-14 | [#385](https://github.com/naturelle137/UltraStar-nova/issues/385) | 6783013995 | Product: song covers in the song list (UID-S3, DR-N25) | — | existing issue |
| WP-M2-15 | [#398](https://github.com/naturelle137/UltraStar-nova/issues/398) | 6783252854 | Product: sing, see the result and continue with the next song from the list, passing KPI-15 | #388, #396 | 2026-12-04 |
| WP-M2-16 | [#399](https://github.com/naturelle137/UltraStar-nova/issues/399) | 6783253870 | Measure TL-K2.P on DS-GATE-C songs | #388, #391, #393, #398 | 2026-12-04 |
| WP-M2-17 | [#386](https://github.com/naturelle137/UltraStar-nova/issues/386) | 6783014257 | Product: German and English catalogues complete and checked in the gate (DR-N28, ML-C22, KPI-09) | — | existing issue |
| WP-M2-18 | [#401](https://github.com/naturelle137/UltraStar-nova/issues/401) | 6783254964 | Measure search correctness (KPI-06) and responsiveness (KPI-04) with the product | #388, #397 | 2026-12-04 |
| WP-M2-19 | [#402](https://github.com/naturelle137/UltraStar-nova/issues/402) | 6783256125 | Create the DS-REC-R v1 recordings on DS-GATE-C songs | #388, #63, #64 | 2026-12-04 |
| WP-M2-20 | [#431](https://github.com/naturelle137/UltraStar-nova/issues/431) | 6809044204 | Export the pretrained ST1 models to an ONNX-class CPU runtime and check equivalence (DR-EX11 runtime L1) | #428, #30 | 2026-12-05 |
| WP-M2-21 | [#452](https://github.com/naturelle137/UltraStar-nova/issues/452) | 6817787345 | Compare the live-pitch methods on DS-REC-R v1 and DS-SYN and draft the pitch-method ADR (DR-EX04 part 2) | #451, #29, #35, #402 | 2026-12-05 |
| WP-M2-22 | [#453](https://github.com/naturelle137/UltraStar-nova/issues/453) | 6817789156 | Measure lyrics recognition on DS-DEV stems and propose ML-C14 L1 (DR-EX10 L1) | #451, #30, #32 | 2026-12-05 |
| WP-M2-23 | [#454](https://github.com/naturelle137/UltraStar-nova/issues/454) | 6817790644 | Assemble auto-prepared DS-DEV songs from the L1 strand outputs, export classic .txt, spot-check play and propose ML-C15 L1 | #451, #30, #31, #32, #34 | 2026-12-05 |
| WP-M2-24 | [#455](https://github.com/naturelle137/UltraStar-nova/issues/455) | 6817792606 | Iterate on the ST2 pitch estimate and note segmentation on DS-DEV stems (DR-EX08, no L2 judgement) | #451, #30, #31 | 2026-12-05 |
| WP-M2-25 | [#456](https://github.com/naturelle137/UltraStar-nova/issues/456) | 6817794032 | Measure note-informed placement and the plain-lyrics variant of ST3-A on DS-DEV (DR-EX09, no L2 judgement) | #451, #31, #32 | 2026-12-05 |
| WP-M2-26 | [#463](https://github.com/naturelle137/UltraStar-nova/issues/463) | 6821536755 | Product: implement MPM live pitch and feedback | #461, #395, #396, #452 | 2026-12-06 |
| WP-M2-27 | [#464](https://github.com/naturelle137/UltraStar-nova/issues/464) | 6821537392 | Measure native MPM pitch and feedback in RC-SIM | #461, #391, #402, #463 | 2026-12-06 |
| WP-M2-28 | [#482](https://github.com/naturelle137/UltraStar-nova/issues/482) | 6824735634 | Measure the classic scoring baseline (VM-09 (a)): KPI-10, TL-K6, sigma_take, rho_take on DS-SYN and DS-REC-R v1 | #468, #396, #391, #402 | 2026-12-06 |
| WP-M2-29 | [#479](https://github.com/naturelle137/UltraStar-nova/issues/479) | 6824232635 | Harness: compute SP-K1 version 3 and SP-K4 version 3 on the stored DS-DEV runs through usn.metrics and reproduce the report values | #478, #30, #32 | 2026-12-06 |
| WP-M2-30 | [#480](https://github.com/naturelle137/UltraStar-nova/issues/480) | 6824232847 | Judge SP-K1 version 3 on full DS-DEV and propose the ST1 selection (DR-EX07, SP-K1 part of ML-C11 L2) | #478, #479, #30 | 2026-12-06 |
| WP-M2-31 | [#500](https://github.com/naturelle137/UltraStar-nova/issues/500) | 6838528082 | Confirm TL-K5 on DS-GATE-C after the capture start-burst fix | #392 (closed) | 2026-12-07 |
| WP-M2-32 | [#501](https://github.com/naturelle137/UltraStar-nova/issues/501) | 6838528350 | Find the cause of the TL-K6.D low score tail on the perfect DS-REC-R takes | — | 2026-12-07 |
| WP-M2-33 | [#502](https://github.com/naturelle137/UltraStar-nova/issues/502) | 6838528680 | Test segmentation variants and measure the VM-09 ground-truth ceiling for ST2 on DS-DEV stems | — (#455 closed) | 2026-12-07 |
| WP-M2-34 | [#517](https://github.com/naturelle137/UltraStar-nova/issues/517) | 6857781391 | Product: prepare a playable, scored song from a bare audio file | — | 2026-12-07 |
| WP-M2-35 | [#518](https://github.com/naturelle137/UltraStar-nova/issues/518) | 6857846445 | Re-measure TL-K5 on DS-GATE-C with the realtime audio threads | — | 2026-12-07 |
| WP-M2-36 | [#525](https://github.com/naturelle137/UltraStar-nova/issues/525) | 6862995216 | Decide scoring rules v1 (DR-AD04) from the classic baseline values | — | 2026-12-08 |
| WP-M2-37 | [#526](https://github.com/naturelle137/UltraStar-nova/issues/526) | 6862995577 | Product: score with scoring rules v1 and stamp the rule version | #525 | 2026-12-08 |
| WP-M2-38 | [#527](https://github.com/naturelle137/UltraStar-nova/issues/527) | 6862995896 | Product: bundle the song preparation worker environment beside the game | #517 | 2026-12-08 |
| WP-M2-39 | [#528](https://github.com/naturelle137/UltraStar-nova/issues/528) | 6862996171 | Product: song preparation leaves no stale job directory, names the fallback separation and keeps failure verdicts per file | #517 | 2026-12-08 |
| WP-M2-40 | [#535](https://github.com/naturelle137/UltraStar-nova/issues/535) | 6888585075 | Re-measure TL-K5 on DS-GATE-C with the stream-start stamp fix | — | 2026-12-09 |
| WP-M2-41 | [#536](https://github.com/naturelle137/UltraStar-nova/issues/536) | 6888585534 | Re-measure TL-K6.D with scoring rules v1 on the product | #526 | 2026-12-09 |
| WP-M2-42 | [#549](https://github.com/naturelle137/UltraStar-nova/issues/549) | 6894833639 | Judge the downstream F of the provisional ST1 stem on full DS-DEV and decide the ST1 selection (DR-AD05) | — | 2026-12-09 |
| WP-M2-43 | [#550](https://github.com/naturelle137/UltraStar-nova/issues/550) | 6894834133 | Product: write the prepared UltraStar .txt into the song folder | — | 2026-12-09 |
| WP-M2-44 | [#551](https://github.com/naturelle137/UltraStar-nova/issues/551) | 6894834615 | Product: filter the song list by genre, edition, tag, language and decade | — | 2026-12-09 |
| WP-M2-45 | [#552](https://github.com/naturelle137/UltraStar-nova/issues/552) | 6894835055 | Product: keep the separated instrumental and vocals stems of a prepared song | #550 | 2026-12-09 |
| WP-M2-46 | [#561](https://github.com/naturelle137/UltraStar-nova/issues/561) | 6899519999 | Product: Settings screen sets difficulty and song-folder writes | — | 2026-12-09 |
| WP-M2-47 | [#572](https://github.com/naturelle137/UltraStar-nova/issues/572) | 6904739119 | Product: play a prepared song from its stems with a song vocals level | #552 | 2026-12-09 |
| WP-M2-48 | [#573](https://github.com/naturelle137/UltraStar-nova/issues/573) | 6904739607 | Exit pack M2: ML-P1 user-flow demo, CI end-to-end test and exit report (DR-N29) | #565 | 2026-12-09 |
