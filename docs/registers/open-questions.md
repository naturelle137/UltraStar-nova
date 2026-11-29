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
