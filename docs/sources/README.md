---
id: sources-index
status: living (register and contradiction log only; src-* files are read-only)
---

# Project sources

Rules:
- `src-*.md` files and the PDF are **read-only**. They change only by a new source (new file) or are overridden by an ADR. Never edit entries in place.
- Cite entries by ID in all planning docs. Prefixes: `CEO-` (src-00), `VIS-` (src-01), `ANA-` (src-02), `SYS-` (src-03), `FLD-` (src-04), `BZ-` (src-05), `HKS-` (src-06), `PRV-` (src-07), `PVR-` (src-08).
- Short labels: F1–F4 = FLD-07..10 (strategic fields), BZ1 = BZ-08 (target state BZ-09/10, success criteria BZ-11/12), BZ2 = BZ-13 (target state BZ-14/15, success criteria BZ-16..19), top-level X-matrix = HKS-03, song-preparation detail matrix = HKS-04.
- Precedence when entries conflict: (1) a newer source prevails over an older one (src-08 of 2026-12-09 is newest), (2) binding > recommendation > analysis > hypothesis, (3) more specific > more general. Every applied resolution is listed below. Unresolved conflicts go to docs/registers/open-questions.md.

## Register

| File | Content | Origin | Date | Binding character |
|---|---|---|---|---|
| 2026-11-projektvision-und-strategie.pdf | Original consolidated German source (6 source texts, see src-07) | project owner | 2026-11 | original, authoritative for wording |
| src-00-ceo-brief.md | CEO order of 2026-11-29 and session decisions | project owner | 2026-11-29 | binding |
| src-01-vision-mission.md | Ch. 1 Vision and mission (+ cover-page notes VIS-01..04) | PDF p1–3 | 2026-11 | binding orientation |
| src-02-vision-analysis.md | Ch. 2 Analysis of vision and mission (incl. platform priorities, hardware table p7) | PDF p4–10 | 2026-11 | working analysis |
| src-03-target-systems.md | Ch. 3 Target systems and platform strategy | PDF p11 | 2026-11 | systems fixed; consequences recommended |
| src-04-strategic-fields.md | Ch. 4 Strategic development fields | PDF p12–18 | 2026-11 | recommendation, adopted by CEO-04 |
| src-05-breakthrough-goals.md | Ch. 5 Breakthrough goals of the top-level matrix | PDF p19 | 2026-11 | recommendation, adopted by CEO-04 |
| src-06-hoshin-structure.md | Ch. 6 Hoshin strategy detailing (matrix structure) | PDF p20–22 | 2026-11 | recommendation, adopted by CEO-04, ADR-0004 |
| src-07-provenance.md | Appendix A sources and reading notes (+ p1) | PDF p1, p23 | 2026-11 | provenance |
| src-08-ceo-product-vision-refinement.md | CEO product-vision refinement: songs from plain video/audio files, generated artifacts, covers, search index, settings, highscores, offline | project owner | 2026-12-09 | binding; newest |

Duplicate capture: VIS-01..04 and PRV-01..06 both capture the cover page p1 (VIS-04 = PRV-06). The content is identical; either ID may be cited.

## Contradiction and tension log

| ID | Tension | Entries | Resolution | Ref |
|---|---|---|---|---|
| C-01 | Recommendations in ch. 4–6 vs. their treatment as existing decisions | FLD-07..10, BZ-08, BZ-13, HKS-03/04 vs PRV-06 | CEO-04 adopts the four fields, BZ1/BZ2 and the two-matrix structure, so they are binding from 2026-11-29. | CEO-04, ADR-0004 |
| C-02 | "Annual goals" are referenced but never defined; the CEO now requires maturity levels instead of calendar goals | BZ-05, BZ-29, BZ-31, HKS-09, HKS-48, PRV-23 vs CEO-11 | The newer source prevails: maturity objectives replace annual objectives. | ADR-0005 |
| C-03 | RAM classes: first system 16 GB vs long-term 8 GB "reference class" vs "ambition, not verified minimum" | SYS-09, ANA-75, BZ-25, BZ-26, HKS-37, HKS-38, PRV-20/21, ANA-77/78 | 16 GB (NUC) is the binding first reference system. 8 GB is a long-term [HYPOTHESIS] target class with no requirement status until it is measured. | metrics/maturity docs |
| C-04 | BZ1 names a "prioritized Linux system", BZ2 a "defined Linux reference mini-PC" without naming it; ch5 names the 8 GB mini-PC as long-term reference class and the 16 GB NUC as first concrete system | BZ-09, BZ-14, BZ-25, BZ-26, FLD-73/74, SYS-29/30 | [DERIVED] Staged reading: both goals are judged on the reference platform, first the 16 GB NUC class (SYS-08..13, SYS-30); the 8 GB class is a later, still hypothetical target class (C-03). Evidence via NUC simulation profile on dev PC + manual owner acceptance on the real NUC only where not simulatable (CEO-60/61). | ADR-0009 |
| C-05 | The NUC is the system on which AI functions must be evaluated, vs the owner rule that the NUC never blocks development | SYS-15, SYS-16, SYS-22 vs CEO-60, CEO-61 | The newer source prevails: measurements run on the dev PC in the NUC simulation profile, and the real NUC is used only for checks that cannot be simulated. | ADR-0009 |
| C-06 | The sources leave the NUC CPU/GPU configuration unverified, yet it defines the performance budget; model naming varies (NUC14MLK vs RNUC14MLK2500002) | SYS-08, SYS-14, SYS-15, ANA-75 | The reference CPU is Intel N250 [DECISION CEO]. | ADR-0018 |
| C-07 | The ch. 2 analysis and the ch. 5 draft were made without the full vision text; ch. 2 rejects "Karaoke für alle" and "revolutionieren" | ANA-02/03, ANA-14/15, ANA-130/131, BZ-06, PRV-17/18 vs VIS-05, VIS-34, VIS-37 | Ch. 1 (binding, complete) prevails over the ch. 2 analysis. Ch. 4 already supplemented the analysis (music access, lyrics, video, online sources). | src-04 |
| C-08 | Ch. 2 covers only audio files and thin library features; the vision includes video, lawful online sources and rich library organisation | ANA-18, ANA-32 vs VIS-23..26, VIS-29, FLD (F2 scope) | Same as C-07: the vision and F2 scope prevail. Video and online sources are long-term and their feasibility is open (VIS-52). | src-04 |
| C-09 | Legal wording: "in compliance with the respective rights" vs "preferably legally" | VIS-43 vs ANA-79 | Ch. 1 prevails: users must respect the rights. The project ships no songs (CEO-34, ADR-0006). | ADR-0006 |
| C-10 | Song-preparation strands are cut differently | HKS-25, HKS-13, FLD-47, FLD-57, FLD-136 vs CEO-10 | CEO-10 (newest) defines the five strands used in the detail matrix: separation & instrumental; transcription; lyrics & sync; integration into song data; offline → live. | hoshin-song-processing |
| C-11 | Guardrail lists differ between ch. 4 and ch. 6 | FLD-11 vs HKS-42 | No conflict. The union applies: free/open source, free of charge, local processing, lawful music use, technology openness, evolutionary development, resource realism. | — |
| C-12 | Decoupling preparation and playback is "not binding", yet the ch. 3 performance-class recommendation presupposes it | ANA-35/40 vs SYS-23/24 | Both stay non-binding. Architecture is decided via ADR after the feasibility work in the development roadmap. | development roadmap |
| C-13 | "One click / near real-time" (vision) vs ~5 s lead time as an idea only and real-time as a long-term vision | VIS-14, VIS-19, VIS-31, VIS-52 vs ANA-24, ANA-82/85, BZ-27 | Vision = end state. The 5 s lead is a [HYPOTHESIS], and the time-to-first-singable-line target comes from metrics.md. | metrics |
| C-14 | Platform independence vs ranked platform order and "Linux-first" | VIS-15, VIS-27 vs ANA-67..72, ANA-93, SYS-25 | No conflict: the priority order governs sequencing and independence governs architecture (avoid lock-in). | — |
| C-15 | "für alle zugänglich" vs accessibility (Barrierefreiheit) explicitly not specified | VIS-05 vs ANA-56 | VIS-05 means general access (free, no hurdles). Accessibility requirements are not a project requirement unless decided later. | — |
| C-16 | "Reference system" is used for both machines vs "reference platform" = usage scenario (NUC only) | SYS-01 vs SYS-30 | Terminology: "reference platform" = NUC class, "development platform" = dev PC. | glossary in docs/README.md |
| C-17 | Licence: "no licence decision" vs CEO decision | ANA-118 vs CEO-30 | The newer source prevails: own code EUPL-1.2, product as a whole AGPL-3.0-or-later, docs CC BY-SA 4.0. | ADR-0001 |
| C-18 | "Responsibilities" in matrices vs a solo project | FLD-132 vs FLD-102 | Responsibilities map to agent roles (Agent HQ) plus the CEO. | governance |
| C-19 | HQ directive "never ask the CEO for manual tests or technical work" vs owner tasks in the planning docs | agent-hq ceo-directives §1 vs CEO-05, CEO-34, CEO-61, OQ-18, OQ-20, OQ-21 | CEO-ordered owner tasks prevail for this project: corpus provision (CEO-05, CEO-34; OQ-03) and NUC operation/acceptance (CEO-61; ML-E6). Agent-derived owner tasks default to no: owner recordings (OQ-16) only if SP-K6 cannot be judged without them; OQ-18, OQ-20 and OQ-21 are asked only when work is stalled without them. A directive exception (GOV-H7) is presented in the first owner bundle as a CEO decision. | governance GOV-HQ4, ADR-0024 |
| C-20 | "UltraStar nova" is a provisional working title (analysis) and trademark clearance is open (CEO brief) vs the CEO decision to use and brand the name | ANA-84, CEO-33 vs ADR-0007 | The newer CEO decision prevails: the name and the brand assets are used on the assumption that this is permitted; no clearance has been carried out (R-03). | ADR-0007 |
| C-21 | The song folder is never written (store in the data dir) vs generated artifacts (.txt, stems, extracted audio) created at runtime for compatibility | ADR-0032 vs PVR-10, PVR-12, PVR-13 | The newer source prevails: generated files go into the song folder when it is writable, never overwriting a file the game did not write; otherwise the data-dir store. ADR-0032 edited accordingly; implementation plain-file-songs.md PFS-45. | ADR-0032 |
| C-22 | Music videos as karaoke source have no target level (long-term) vs a video file alone as the simplest song input | ML-06, ML-C10, OQ-24 vs PVR-02, PVR-03 | The newer source prevails for local files: a local video file is an audio container and a library input now (ML-C6, PFS-30). ML-C10 keeps online sources and video-derived content (e.g. lyrics from the picture). | maturity-levels ML-C10, OQ-24 |
| C-23 | The product opens no network socket (contract test) vs fetching covers from usdb.animux.de | product contract test vs PVR-20 | No conflict for play: online sources stay optional and off by default (PVR-50, PVR-51). The CEO allows an opt-in background path (PVR-52, PVR-53); its research part is OQ-31. | OQ-31 |
