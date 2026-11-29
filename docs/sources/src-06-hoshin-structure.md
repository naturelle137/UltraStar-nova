---
id: src-06
title: Detailing of the Hoshin Kanri strategy
source: docs/sources/2026-11-projektvision-und-strategie.pdf
source_chapter: 6
source_pages: 20-22
source_label: "KAPITEL 06 / EMPFOHLENE MATRIXSTRUKTUR"
language: en (translated from de)
status: source  # do not edit; supersede only via ADR
---

## Decision ("Entscheidung")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| HKS-01 | Recommendation: initially one additional, subordinate Hoshin X-matrix for automatic song preparation (F3). | recommendation | recommendation | p20 |
| HKS-02 | The overarching overall matrix with its two breakthrough goals remains in place. | matrix-structure | recommendation | p20 |
| HKS-03 | Recommended structure at the current project stage, level 1: overarching Hoshin X-matrix – two long-term breakthrough goals, common alignment and success criteria. | matrix-structure | recommendation | p20 |
| HKS-04 | Recommended structure at the current project stage, level 2 (subordinate to level 1): detail matrix "Automatische Songaufbereitung" (automatic song preparation) – independent technological development path with several solution alternatives and feasibility risks. | matrix-structure | recommendation | p20 |
| HKS-05 | Further detail matrices only upon demonstrated strategic need. | matrix-structure | recommendation | p20 |
| HKS-06 | The four already identified strategic development fields are retained. | matrix-structure | recommendation | p20 |
| HKS-07 | The four fields are, however, no prescription for the number of X-matrices (see chapter 4). | matrix-structure | recommendation | p20 |

## Assessment of the four development fields ("Bewertung der vier Entwicklungsfelder")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| HKS-08 | F1 "Karaoke- und Spielerlebnis" – own detail matrix now: no, for now ("Nein, vorerst"). Reason: playability, scoring and operation are central, but currently still closely linked to the second breakthrough goal. | matrix-structure | recommendation | p20 |
| HKS-09 | F2 "Musikzugang und Songbibliothek" – own detail matrix now: no. Reason: local import, organization and song selection can initially be steered via annual goals and measures. | matrix-structure | recommendation | p20 |
| HKS-10 | F3 "Automatische Songaufbereitung" – own detail matrix now: yes. Reason: several technical solution paths, considerable research uncertainty, different maturity levels and independent success criteria. | matrix-structure | recommendation | p20 |
| HKS-11 | F4 "Technische Zugänglichkeit" – own detail matrix now: no, for now ("Nein, vorerst"). Reason: hardware capability, platform support and runtime behaviour are overarching requirements and should initially be steered in an integrated way. | matrix-structure | recommendation | p20 |
| HKS-12 | The decision follows not the number of individual features but the benefit of an own strategic planning. | rationale | recommendation | p20 |

## Why song preparation in particular? ("Warum gerade die Songaufbereitung?")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| HKS-13 | F3 contains several coupled but technically very different tasks: vocal separation, instrumental generation, melody and pitch recognition, rhythm analysis, lyrics recognition, temporal synchronization and generation of playable scoring data. | rationale | recommendation | p20 |
| HKS-14 | F3 additionally has different operating approaches: precomputed results, partial live processing and, in the long term, the most complete possible real-time analysis. | rationale | recommendation | p21 |
| HKS-15 | In F3, actual strategic decisions are required (questions below). | rationale | recommendation | p21 |
| HKS-16 | Which methods are technically sufficiently accurate and robust? | open-question | open | p21 |
| HKS-17 | Which processing steps can be combined with each other? | open-question | open | p21 |
| HKS-18 | Which functions can be realized offline, which at runtime? | open-question | open | p21 |
| HKS-19 | Which quality losses or resource requirements are acceptable? | open-question | open | p21 |
| HKS-20 | Which development paths remain sensible if full real-time capability is not achieved? | open-question | open | p21 |
| HKS-21 | These are not mere implementation details. | rationale | recommendation | p21 |
| HKS-22 | The answers influence architecture, development focus and the achievable product capabilities over several years. | rationale | recommendation | p21 |

## Proposed cut of the detail matrix ("Vorgeschlagener Zuschnitt der Detailmatrix")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| HKS-23 | Detail matrix strategic mandate ("Strategischer Auftrag"): enable the automatic extraction, from a suitable music source, of the information and audio accompaniment necessary for a playable karaoke experience. | matrix-structure | recommendation | p21 |
| HKS-24 | Detail matrix long-term direction ("Langfristige Ausrichtung"): from precomputed automatic processing to the most immediate possible, local processing during play. | matrix-structure | recommendation | p21 |
| HKS-25 | Detail matrix strategic development strands ("Strategische Entwicklungsstränge"): instrumental generation; musical transcription; lyrics and synchronization; integration into playable song data; offline/live processing. | matrix-structure | recommendation | p21 |
| HKS-26 | Detail matrix success evidence ("Erfolgsnachweise"): share of automatically playable test songs; quality of the resulting scoring data; required processing time; resource demand; suitability for the reference hardware. | success-criterion | recommendation | p21 |
| HKS-27 | The detail matrix would be assigned to both existing breakthrough goals. | matrix-structure | recommendation | p21 |
| HKS-28 | On the one hand, the detail matrix enables the automatic playability of own songs. | matrix-structure | recommendation | p21 |
| HKS-29 | On the other hand, the detail matrix must take into account the requirements of synchronicity and local processing on compact hardware. | matrix-structure | recommendation | p21 |
| HKS-30 | The detail matrix must not become a detached AI research project. | delimitation | recommendation | p21 |

## When would further detail matrices be sensible? ("Wann wären weitere Detailmatrizen sinnvoll?")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| HKS-31 | For the remaining fields (F1, F2, F4), a further detail matrix should only be created upon a concrete strategic trigger. | trigger | recommendation | p21 |
| HKS-32 | Trigger F1 "Karaoke- und Spielerlebnis": when different scoring models, game concepts or interaction forms require independent, longer-term strategic decisions. | trigger | recommendation | p21 |
| HKS-33 | Trigger F2 "Musikzugang und Songbibliothek": when local library, videos and lawfully usable online sources form an independent integration programme with several strategic alternatives. | trigger | recommendation | p21 |
| HKS-34 | Trigger F4 "Technische Zugänglichkeit": when hardware optimization and porting to further platforms make several independent development programmes with competing priorities necessary. | trigger | recommendation | p22 |
| HKS-35 | These triggers are not yet additionally decided development goals. | delimitation | not-specified | p22 |
| HKS-36 | Especially for technical accessibility (F4), the decision should be reviewed as soon as robust results on the ASUS NUC reference system are available. | trigger | recommendation | p22 |
| HKS-37 | The current first target system has 16 GB RAM. | matrix-structure | binding | p22 |
| HKS-38 | 8 GB remain a longer-term ambition, not an already verified minimum requirement (see chapter 3). | delimitation | recommendation | p22 |

## What explicitly needs no own X-matrices ("Was ausdrücklich keine eigenen X-Matrizen benötigt")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| HKS-39 | Toolchain, developer experience, software architecture, individual AI models, audio engine or UX should initially be handled at measure and work-package level. | delimitation | recommendation | p22 |
| HKS-40 | Offline and real-time processing should also not be prematurely split into separate matrices. | delimitation | recommendation | p22 |
| HKS-41 | Offline and real-time processing pursue the same strategic effect, and their technical interlinking is high. | rationale | recommendation | p22 |
| HKS-42 | The basic principles of the vision – free software, open source, free-of-charge provision, local processing and lawful music use – apply across the board. | delimitation | recommendation | p22 |
| HKS-43 | The basic principles must be taken into account in strategic decisions without each needing its own X-matrix (see chapter 1). | delimitation | recommendation | p22 |

## Consequence for further strategy development ("Konsequenz für die weitere Strategieentwicklung")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| HKS-44 | This results in a deliberately lean hierarchy (levels below). | matrix-structure | recommendation | p22 |
| HKS-45 | Level "Vision und Mission": instrument = overarching frame; task = purpose, target picture and basic principles. | matrix-structure | recommendation | p22 |
| HKS-46 | Level "Gesamtstrategie" (overall strategy): instrument = one Hoshin X-matrix; task = coordinate the two existing breakthrough goals. | matrix-structure | recommendation | p22 |
| HKS-47 | Level "Vertiefte Strategie" (deepened strategy): instrument = one additional X-matrix; task = steer the development path of automatic song preparation. | matrix-structure | recommendation | p22 |
| HKS-48 | Level "Operative Planung" (operational planning): instrument = annual goals, roadmap, measures and work packages; task = practically implement the four development fields. | matrix-structure | recommendation | p22 |
| HKS-49 | A detail matrix need not repeat all goals of the overall matrix. | matrix-structure | recommendation | p22 |
| HKS-50 | A detail matrix concretizes those strategic decisions that would be too complex at the overarching level. | matrix-structure | recommendation | p22 |
| HKS-51 | Result: for the current project stage, two Hoshin X-matrices in total are appropriate: one overall matrix and one subordinate matrix for automatic song preparation. | recommendation | recommendation | p22 |
| HKS-52 | Thus the technologically most uncertain part of the project receives the required strategic depth without unnecessarily inflating the project with additional planning levels. | rationale | recommendation | p22 |

## Relations

| From | Relation | To | Note |
|---|---|---|---|
| HKS-04 | subordinate to | HKS-03 |  |
| HKS-03 | contains | BZ-08 |  |
| HKS-03 | contains | BZ-13 |  |
| HKS-04 | covers field | FLD-09 |  |
| HKS-27 | assigns detail matrix to | BZ-08 | automatic playability of own songs |
| HKS-27 | assigns detail matrix to | BZ-13 | synchronicity, local processing, compact hardware |
| HKS-28 | contributes to | BZ-08 |  |
| HKS-29 | contributes to | BZ-13 |  |
| HKS-07 | not congruent with | HKS-03 | fields ≠ matrices |
| HKS-07 | restates | FLD-130 |  |
| HKS-08 | linked to | BZ-13 | F1 currently closely linked to second breakthrough goal |
| HKS-08 | assesses | FLD-07 | no detail matrix for now |
| HKS-09 | assesses | FLD-08 | no detail matrix |
| HKS-10 | assesses | FLD-09 | detail matrix yes |
| HKS-10 | leads to | HKS-04 |  |
| HKS-11 | assesses | FLD-10 | no detail matrix for now |
| HKS-32 | trigger for | FLD-07 |  |
| HKS-33 | trigger for | FLD-08 |  |
| HKS-34 | trigger for | FLD-10 |  |
| HKS-36 | review condition for | HKS-11 | ASUS NUC results |
| HKS-35 | qualifies | HKS-32 |  |
| HKS-35 | qualifies | HKS-33 |  |
| HKS-35 | qualifies | HKS-34 |  |
| HKS-46 | implemented by | HKS-03 |  |
| HKS-47 | implemented by | HKS-04 |  |
| HKS-48 | implements | FLD-07 | operational planning |
| HKS-48 | implements | FLD-08 | operational planning |
| HKS-48 | implements | FLD-09 | operational planning |
| HKS-48 | implements | FLD-10 | operational planning |
| HKS-40 | consistent with | FLD-55 | ch4: offline/real-time not separate fields |
| HKS-25 | differs from | FLD-136 | ch4 example strands: vocal separation, musical transcription, real-time capability |
| HKS-25 | compare | FLD-57 | ch6 strands name instrumental generation (incl. vocal separation per HKS-13) |
| HKS-37 | consistent with | BZ-26 | 16 GB first target system, same in ch5 |
| HKS-37 | restates | SYS-09 |  |
| HKS-38 | rewords | BZ-25 | ch5 "long-term intended reference class" vs ch6 "longer-term ambition, not verified minimum requirement" |
| HKS-38 | restates | ANA-78 |  |
| HKS-42 | differs from | FLD-11 | ch6 principle list vs ch4 guardrail list |

## Translation notes

- "Detailmatrix" = detail matrix (subordinate X-matrix); "Gesamtmatrix" = overall matrix.
- "Instrumentalerzeugung" (p20, p21) = instrumental generation; ch4 uses "Gesangstrennung und Erzeugung der Instrumentalbegleitung" (vocal separation and generation of the instrumental accompaniment).
