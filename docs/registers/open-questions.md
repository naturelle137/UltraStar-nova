---
id: open-questions
status: living
rule: one row per open question; close by linking the ADR/doc that answers it (keep row, set state=closed). Owner CEO = needs human input.
---

# Open questions

| ID | Question | Owner | Blocks | Needed by | State | Answer/Ref |
|---|---|---|---|---|---|---|
| OQ-01 | Exact CPU/GPU configuration of ASUS NUC RNUC14MLK2500002 (source SYS: to be verified). | agent (research), CEO confirms on device | NUC simulation profile calibration | M1 | open | |
| OQ-02 | Trademark clearance: may the name "UltraStar" / the logo similarity be used? Final product name ("UltraStar nova" is a provisional working title). | CEO | public release branding | before first public release | open | |
| OQ-03 | Local path of the ~500-song corpus (USN_CORPUS_DIR) and permission scope (analysis, training, which subsets). | CEO | corpus-based evaluation | M1 start | open | ADR-0006 |
| OQ-04 | Is the i9-10900K iGPU (UHD 630) enabled in BIOS on the development PC (needed for iGPU-based NUC simulation)? | agent checks, CEO toggles BIOS if wanted | iGPU part of simulation profile | M1 | open | ADR-0009 |
| OQ-05 | Specify maturity objectives TL-M1..M6 and SP-M1..M6 and the strand ladders (hoshin-top-level §2, hoshin-song-processing §2.1, §10.2) as verifiable levels. | agent (Task 2) | maturity-levels.md, roadmap | Task 2 | open | |
| OQ-06 | Numeric targets, tolerances, procedures and reference conditions for TL-K1..K8 and SP-K1..K10, incl. definition of "representative song stock" (BZ-11) and interpretation of BZ-16 (generated data vs reference and/or sung input vs reference). | agent (Task 3); CEO confirms product-quality thresholds | metrics.md, SP-M2+ exits | Task 3 | open | |
| OQ-07 | HKS-16 + FLD-85: which F3 methods are accurate/robust enough, and which reference data/accuracy does playable scoring need? | agent (researcher, with F1) | technology selection ADRs, SP-M2 exit | SP-M2 | open | hoshin-song-processing §12 |
| OQ-08 | HKS-17: which processing steps can be combined (stem vs mix input, joint vs sequential, note-informed alignment)? | agent (researcher) | pipeline architecture ADR, OQ-14 | SP-M2 | open | hoshin-song-processing §12 |
| OQ-09 | HKS-18 + FLD-91: which functions offline vs at runtime on which hardware class (NUC simulation, dev-PC class)? | agent (researcher, qa) | ST5 path, decoupling ADR (C-12), performance classes | SP-M4 | open | hoshin-song-processing §12 |
| OQ-10 | HKS-19: which quality losses and resource demands are acceptable? | agent proposes; CEO decides at gate | metrics.md thresholds, release gate acceptance | SP-M3 | open | hoshin-song-processing §12 |
| OQ-11 | HKS-20: which development paths remain sensible if full real-time is not achieved? | agent (cto); CEO informed | roadmap alternative path (Task 4) | SP-M5 checkpoint | open | hoshin-song-processing §12, SP-F9/F10 |
| OQ-12 | FLD-87: when is a source ready to play, and what happens when analysis data are missing (readiness states, fallback behaviour)? | agent (cto, F2+F3) | SP-I2 contract, SP-P6/P8 | SP-M3 | open | hoshin-song-processing §1.2 |
| OQ-13 | Lyrics input under BZ1: (a) does user-supplied plain lyrics text or a lyrics tag embedded in the audio file count as manual intervention for BZ-11? (b) is any automated acquisition of lyrics from external services in scope (legal)? | CEO | TL-K1 definition, SP-P5 scope, SP-M3 | SP-M3 | open | hoshin-song-processing §5, R-11 |
| OQ-14 | Song data representation: classic UltraStar .txt as native model vs own model with .txt import/export (ANA-38, ANA-113, ANA-115). | agent (cto, ADR after ST4 L1 evidence) | SP-P6, F1 data consumption | SP-M2 | open | hoshin-song-processing §6 |
