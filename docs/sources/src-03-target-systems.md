---
id: src-03
title: Target Systems and Platform Strategy
source: docs/sources/2026-11-projektvision-und-strategie.pdf
source_chapter: 3
source_pages: 11
source_label: "KAPITEL 03 / REFERENZSYSTEME · EMPFEHLUNGEN FÜR DIE ENTWICKLUNG" (chapter 03 / reference systems · recommendations for development)
language: en (translated from de)
status: source  # do not edit; supersede only via ADR
---

# Target Systems and Platform Strategy ("Zielsysteme und Plattformstrategie")

## Reference systems ("Referenzsysteme")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| SYS-01 | For the first development phase, two concrete reference systems are defined ("festgelegt"): the development system ("Entwicklungssystem") and the first target system ("Erstes Zielsystem"). | meta | binding | p11 |
| SYS-02 | Development system – CPU: Intel Core i9-10900K. | reference-system | binding | p11 |
| SYS-03 | Development system – RAM: 32 GB. | reference-system | binding | p11 |
| SYS-04 | Development system – GPU: AMD Radeon RX 6900 XT, 16 GB VRAM. | reference-system | binding | p11 |
| SYS-05 | Development system – operating system: Bazzite-DX. | reference-system | binding | p11 |
| SYS-06 | Development system – interface ("Oberfläche"): Linux desktop. | reference-system | binding | p11 |
| SYS-07 | Development system – role: development, debugging, AI experiments. | reference-system | binding | p11 |
| SYS-08 | First target system – CPU: Intel processor in the ASUS NUC14MLK. | reference-system | binding | p11 |
| SYS-09 | First target system – RAM: 16 GB. | reference-system | binding | p11 |
| SYS-10 | First target system – GPU: Intel graphics (integrated). | reference-system | binding | p11 |
| SYS-11 | First target system – operating system: Bazzite. | reference-system | binding | p11 |
| SYS-12 | First target system – interface: Steam Deck interface (Gamescope). | reference-system | binding | p11 |
| SYS-13 | First target system – role: primary optimization and real-world test system ("Primäres Optimierungs- und Praxistestsystem"). | reference-system | binding | p11 |
| SYS-14 | Open ("Offen"): the exact CPU/GPU configuration of the ASUS NUC RNUC14MLK2500002 is still to be verified based on the model number. | open-question | open | p11 |

## Consequences for development ("Konsequenzen für die Entwicklung")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| SYS-15 | Consequence 1: the NUC defines the initial performance budget ("Leistungsbudget"). | consequence | recommendation | p11 |
| SYS-16 | The RX 6900 XT is interesting for AI experiments but must not become a tacit minimum requirement. | consequence | recommendation | p11 |
| SYS-17 | In particular, the AI functions must be evaluated on the NUC. | consequence | recommendation | p11 |
| SYS-18 | Consequence 2: Intel and AMD graphics must be considered early. | consequence | recommendation | p11 |
| SYS-19 | For AI inference, vendor-independent interfaces should be investigated where possible. | recommendation | recommendation | p11 |
| SYS-20 | Hardware acceleration should be treated as an optional capability. | recommendation | recommendation | p11 |
| SYS-21 | Consequence 3: Gamescope is a relevant target from the start. | consequence | recommendation | p11 |
| SYS-22 | Full-screen display, controller operation, audio input/output and latency should be tested on the NUC under the Steam Deck interface, not only after completion of the desktop application. | recommendation | recommendation | p11 |
| SYS-23 | Consequence 4: the architecture should consider different performance classes ("Leistungsklassen"). | consequence | recommendation | p11 |
| SYS-24 | Example: automatic song analysis can take place on weak hardware in the background or in advance, while more powerful systems later enable additional real-time functions. | recommendation | recommendation | p11 |
| SYS-25 | Consequence 5: "Linux-first, aber nicht Bazzite-only" (Linux-first, but not Bazzite-only). | consequence | recommendation | p11 |
| SYS-26 | Bazzite is the first reference distribution. | platform | binding | p11 |
| SYS-27 | Operating-system- and distribution-specific functions should be encapsulated so that other Linux distributions and, later, Windows are not unnecessarily made harder. | recommendation | recommendation | p11 |

## Development platform vs. reference platform (roadmap distinction)

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| SYS-28 | For the roadmap this results in an important distinction between development platform and reference platform. | meta | recommendation | p11 |
| SYS-29 | Development platform ("Entwicklungsplattform"): UltraStar nova must be developable and testable here. | definition | recommendation | p11 |
| SYS-30 | Reference platform ("Referenzplattform"): UltraStar nova must function reliably and with acceptable performance in the intended usage scenario here. | definition | recommendation | p11 |
| SYS-31 | This separation is relevant for the Hoshin Kanri strategy. | rationale | recommendation | p11 |
| SYS-32 | "Die technische Machbarkeit auf dem leistungsfähigen Entwicklungsrechner ist noch kein Nachweis für die Erreichung der Produktziele." – Technical feasibility on the powerful development computer is not yet proof of achieving the product goals. (emphasized in source) | principle | recommendation | p11 |

## Relations

| From | Relation | To | Note |
|---|---|---|---|
| SYS-02 | restates | ANA-74 |  |
| SYS-03 | restates | ANA-74 |  |
| SYS-04 | restates | ANA-74 | ch2 omits 16 GB VRAM |
| SYS-05 | restates | ANA-74 |  |
| SYS-08 | restates | ANA-75 | ch2 gives model number RNUC14MLK2500002 |
| SYS-09 | restates | ANA-75 |  |
| SYS-11 | restates | ANA-75 |  |
| SYS-12 | restates | ANA-75 | ch2 omits "Gamescope" |
| SYS-09 | restated-by | BZ-26 |  |
| SYS-09 | restated-by | HKS-37 |  |
| SYS-09 | restated-by | PRV-20 |  |
| SYS-14 | qualifies | SYS-08 | NUC CPU unverified |
| SYS-14 | qualifies | SYS-10 | NUC GPU unverified |
| SYS-14 | qualifies | SYS-15 | budget-defining NUC config still unverified (inferred) |
| SYS-16 | qualifies | SYS-04 | dev GPU is not a minimum requirement |
| SYS-17 | consequence-of | SYS-15 | |
| SYS-19 | elaborates | SYS-18 | |
| SYS-20 | elaborates | SYS-18 | |
| SYS-22 | elaborates | SYS-21 | |
| SYS-21 | derived-from | SYS-12 | Gamescope = interface of first target system |
| SYS-24 | elaborates | SYS-23 | example only ("Beispielsweise") |
| SYS-24 | relates | ANA-35 | background/advance analysis vs later real-time = decoupling of preparation and playback |
| SYS-24 | relates | ANA-40 | decoupling is not yet a binding architecture decision |
| SYS-26 | elaborates | SYS-25 | |
| SYS-26 | restates | SYS-11 | |
| SYS-27 | elaborates | SYS-25 | |
| SYS-25 | refines | ANA-93 | "Linux-first, aber nicht Linux-only" -> "... nicht Bazzite-only" |
| SYS-27 | relates | ANA-69 | Windows = priority 2, "later" |
| SYS-29 | applies-to (inferred) | SYS-02 | development computer as development platform (implied by SYS-32 wording, not stated as mapping) |
| SYS-30 | applies-to (inferred) | SYS-08 | first target system as reference platform (implied by SYS-13 role, not stated as mapping) |
| SYS-32 | consequence-of | SYS-29 | development vs reference platform separation |
| SYS-32 | consequence-of | SYS-30 | development vs reference platform separation |

## Translation notes

- "Oberfläche" → "interface" (desktop/shell UI: Linux desktop vs. Steam Deck interface/Gamescope).
- "Praxistestsystem" → "real-world test system".
- "Leistungsbudget" → "performance budget"; "Leistungsklassen" → "performance classes".
- "festgelegt" → "defined" (fixed decision).
