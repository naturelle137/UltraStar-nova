---
id: src-05
title: Breakthrough goals of the overall matrix
source: docs/sources/2026-11-projektvision-und-strategie.pdf
source_chapter: 5
source_pages: 19
source_label: "KAPITEL 05 / STRATEGISCHER ENTWURF · ZWEI LANGFRISTIGE DURCHBRUCHZIELE"
language: en (translated from de)
status: source  # do not edit; supersede only via ADR
---

## Recommendation and classification ("Empfehlung", "Einordnung")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| BZ-01 | Recommendation: one overarching X-matrix with two breakthrough goals. | recommendation | recommendation | p19 |
| BZ-02 | The first breakthrough goal describes the path from the audio file to entry into the game. | breakthrough-goal | recommendation | p19 |
| BZ-03 | The second breakthrough goal describes the requirements during singing. | breakthrough-goal | recommendation | p19 |
| BZ-04 | Proposed planning horizon: three to five years. | horizon | recommendation | p19 |
| BZ-05 | Long-term breakthrough goals form the frame of the annual goals ("Jahresziele"). | consequence | recommendation | p19 |
| BZ-06 | Classification: the draft was originally based on the documented project conversations about direct song start, local processing and platform priority, not on the full wording of vision and mission. | provenance | historical | p19 |
| BZ-07 | The goals are retained in the subsequent detailing decision (chapter 6). | meta | recommendation | p19 |

## Breakthrough goals – BZ1 ("Eigene Songs ohne manuelle Vorbereitung starten")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| BZ-08 | BZ1 = "Eigene Songs ohne manuelle Vorbereitung starten" = Start own songs without manual preparation. | breakthrough-goal | recommendation | p19 |
| BZ-09 | BZ1 target state: on the prioritized Linux system it suffices to place an existing audio file in the song folder, select it in the game and start singing. | target-state | recommendation | p19 |
| BZ-10 | BZ1 target state: the entry works without a manually created UltraStar file or a separately provided instrumental. | target-state | recommendation | p19 |
| BZ-11 | BZ1 success criterion: share of a representative song stock that becomes playable without manual interventions. | success-criterion | recommendation | p19 |
| BZ-12 | BZ1 success criterion: time from song selection to the first singable line, measured also for songs loaded for the first time. | success-criterion | recommendation | p19 |

## Breakthrough goals – BZ2 ("Lokal auf kompakter Hardware zuverlässig singen und punkten")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| BZ-13 | BZ2 = "Lokal auf kompakter Hardware zuverlässig singen und punkten" = Sing and score reliably, locally, on compact hardware. | breakthrough-goal | recommendation | p19 |
| BZ-14 | BZ2 target state: on a defined Linux reference mini-PC, instrumental, vocal display and microphone scoring run synchronously over the whole song. | target-state | recommendation | p19 |
| BZ-15 | BZ2 target state: UltraStar nova generates the required data locally during play. | target-state | recommendation | p19 |
| BZ-16 | BZ2 success criterion: timing and pitch deviation compared to reference data. | success-criterion | recommendation | p19 |
| BZ-17 | BZ2 success criterion: audio dropouts. | success-criterion | recommendation | p19 |
| BZ-18 | BZ2 success criterion: deviation of the point scoring on repeated playback of the same vocal recording. | success-criterion | recommendation | p19 |
| BZ-19 | BZ2 success criterion condition: the measurement takes place under simultaneous model processing, audio playback and microphone recording. | success-criterion | recommendation | p19 |

## Why two goals? ("Warum zwei Ziele?")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| BZ-20 | A song can start quickly and still be poorly playable if the display drifts or the scoring fluctuates for the same vocal performance. | rationale | recommendation | p19 |
| BZ-21 | Conversely, a pre-processed song can be excellently playable although the instant start is still missing. | rationale | recommendation | p19 |
| BZ-22 | The already discussed offline intermediate step allows testing game quality early under controlled conditions, while the direct entry remains visible as an independent goal. | rationale | recommendation | p19 |

## Matrix parameters ("Für die Matrix gelten …")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| BZ-23 | For the matrix the existing cornerstone platform order applies: Linux → Windows → macOS → Mobile → Raspberry Pi. | recommendation | recommendation | p19 |
| BZ-24 | For the matrix the existing cornerstone "local processing" applies. | recommendation | recommendation | p19 |
| BZ-25 | A mini-PC with 8 GB RAM remains the long-term intended reference class. | target-state | recommendation | p19 |
| BZ-26 | The first concrete reference system has 16 GB RAM (see chapter 3). | matrix-structure | binding | p19 |
| BZ-27 | The discussed lead time ("Vorlauf") of about five seconds is a technical working hypothesis. | hypothesis-note | hypothesis | p19 |
| BZ-28 | The waiting time decisive for song start begins at song selection and ends with the first singable line. | success-criterion | recommendation | p19 |

## Annual goals and tactics ("In die Jahresziele und Taktik gehören …")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| BZ-29 | The steps from offline instrumental and automatically generated UltraStar file, via live instrumental, to the full live game belong in the annual goals and tactics. | consequence | recommendation | p19 |
| BZ-30 | In-game categorization belongs to song selection. | delimitation | recommendation | p19 |
| BZ-31 | Technology, toolchain, UX, ethics, DX and karaoke culture are taken into account in annual goals and tactics where they contribute to one of the two goals or concretize an agreed guardrail. | consequence | recommendation | p19 |

## Relations

| From | Relation | To | Note |
|---|---|---|---|
| BZ-02 | is | BZ-08 | first goal = BZ1 |
| BZ-03 | is | BZ-13 | second goal = BZ2 |
| BZ-09 | target state of | BZ-08 |  |
| BZ-10 | target state of | BZ-08 |  |
| BZ-11 | success criterion of | BZ-08 |  |
| BZ-12 | success criterion of | BZ-08 |  |
| BZ-28 | defines measurement of | BZ-12 | waiting time from song selection to first singable line |
| BZ-14 | target state of | BZ-13 |  |
| BZ-15 | target state of | BZ-13 |  |
| BZ-16 | success criterion of | BZ-13 |  |
| BZ-17 | success criterion of | BZ-13 |  |
| BZ-18 | success criterion of | BZ-13 |  |
| BZ-19 | measurement condition for | BZ-16 |  |
| BZ-19 | measurement condition for | BZ-17 |  |
| BZ-19 | measurement condition for | BZ-18 |  |
| BZ-20 | justifies separation of | BZ-08 | quick start (BZ1) does not imply playability |
| BZ-20 | justifies separation of | BZ-13 | playability (BZ2) needed beyond quick start |
| BZ-21 | justifies separation of | BZ-13 | playability (BZ2) possible without instant start |
| BZ-21 | justifies separation of | BZ-08 | instant start (BZ1) stays a separate goal |
| BZ-22 | links | BZ-13 | offline step tests game quality early |
| BZ-22 | links | BZ-08 | direct entry stays an independent goal |
| BZ-04 | horizon of | BZ-08 | 3–5 years |
| BZ-04 | horizon of | BZ-13 | 3–5 years |
| BZ-05 | frames | BZ-29 | breakthrough goals frame annual goals |
| BZ-23 | restates | ANA-67 | platform order ANA-67..72; also FLD-62 |
| BZ-24 | restates | ANA-88 | local processing principle |
| BZ-25 | contrasts with | BZ-26 | long-term reference class vs first concrete reference system |
| BZ-25 | restates | ANA-77 |  |
| BZ-26 | restates | SYS-09 |  |
| BZ-27 | relates to | FLD-53 | short lead time during play; hypothesis only |
| BZ-27 | restates | ANA-82 |  |
| BZ-27 | restates | ANA-85 |  |
| BZ-14 | reference system not named in source | BZ-25 | ch5 names 8 GB class long-term |
| BZ-14 | reference system not named in source | BZ-26 | 16 GB first concrete system; which one BZ2 targets is open |
| FLD-134 | example resembles | BZ-08 | ch4 example "immediate playability of any suitable music file"; identity with BZ1 not stated in source |
| BZ-31 | consistent with | FLD-99 | ch4 non-field topic handled within goals/tactics |
| BZ-31 | consistent with | FLD-101 | ch4 non-field topic handled within goals/tactics |
| BZ-31 | consistent with | FLD-102 | ch4 non-field topic handled within goals/tactics |
| BZ-31 | consistent with | FLD-103 | ch4 non-field topic handled within goals/tactics |
| BZ-31 | consistent with | FLD-104 | ch4 non-field topic handled within goals/tactics |
| BZ-31 | consistent with | FLD-105 | ch4 non-field topic handled within goals/tactics |
| BZ-31 | consistent with | FLD-106 | ch4 non-field topic handled within goals/tactics |
| BZ-31 | consistent with | FLD-107 | ch4 non-field topic handled within goals/tactics |
| BZ-31 | consistent with | FLD-108 | ch4 non-field topic handled within goals/tactics |
| BZ-01 | defines | HKS-03 | overall X-matrix detailed in ch6 |

## Translation notes

- "Songbestand" translated as "song stock" (= collection/inventory of songs).
- "punkten" (BZ2 title) = to score points.
- "Vorlauf" = lead time / pre-roll (processing ahead of playback position).
