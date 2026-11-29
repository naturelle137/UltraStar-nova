---
id: risks
status: living
rule: one row per risk; probability/impact H/M/L; review at every milestone close. Escalate to CEO if impact H and no mitigation within agent authority.
---

# Risk register

| ID | Risk | Prob. | Impact | Mitigation / fallback | Owner | Trigger to review | State |
|---|---|---|---|---|---|---|---|
| R-01 | Copyrighted material (songs, lyrics, UltraStar .txt) accidentally committed to the public repo. | M | H | .gitignore protective block, check.sh media guard, ADR-0006, review checklist. | agent | any PR touching data/eval | open |
| R-02 | Third-party models/weights with non-free or non-commercial licences enter the product. | M | H | third-party register + admission checklist (docs/legal/third-party.md); licence is a selection criterion. | agent | technology selection ADRs | open |
| R-03 | Trademark conflict over the name "UltraStar". | M | M | OQ-02; name is provisional; keep branding replaceable. | CEO | before public release | open |
| R-04 | Separation quality of admissible (free-licensed) models insufficient for karaoke accompaniment or as input for transcription/lyrics; BZ-10 depends on it. | M | H | Evaluate several alternatives (SP-A1.*); fallbacks SP-F2/F3/F4; classic songs SP-F1. | agent | SP-M2 exit | open |
| R-05 | Automatic pitch/note transcription of sung vocals not accurate enough for fair scoring. | H | H | Scoring-fit KPI SP-K6 with F1; reduced pitch-contour scoring SP-F5; classic .txt SP-F1; correction path SP-F8. | agent | SP-M2/SP-M3 exit | open |
| R-06 | Lyrics alignment/recognition from sung audio unreliable (languages, residual accompaniment). | H | M | Alignment of known lyrics first (ST3-A); confidence flags; line-level/lyrics-free fallback SP-F6/F7. | agent | SP-M2 exit | open |
| R-07 | Community-authored .txt ground truth has varying timing/pitch quality, biasing evaluation; screening itself can bias the subset (residual bias). | H | M | Curated reference subset with structural screening, any audio-based screening tool frozen and distinct from candidates, held-out split (ADR-0012); tolerance-based metrics; outlier review; report residual bias with each evaluation. | agent | SP-P1 completion | open |
| R-08 | Offline pipeline too slow or too memory-hungry on the reference platform (first-load time BZ-12, 16 GB budget). | M | H | Background preparation (SP-A5.1); lighter variants; NUC simulation profiling SP-P9; performance classes. | agent | SP-M4 | open |
| R-09 | Partial or full live processing infeasible on the reference platform under BZ-19 concurrency. | H | M | Offline-only product SP-F9; live only on stronger class SP-F10; gate-only reassessment SP-P11; HKS-20 path (OQ-11). | agent; CEO informed | SP-M5 checkpoint | open |
| R-10 | Research/metric drift: F3 work optimises isolated AI metrics or becomes detached research (HKS-30, FLD-97). | M | H | ADR-0013 capability trace and stop/redirect; product-level KPIs decide. | agent (cto) | every F3 research job | open |
| R-11 | Lawful lyrics acquisition: external lyrics sources may be legally problematic. | M | M | User-supplied/embedded lyrics only until CEO decides OQ-13; no bundled lyrics service. | CEO | before SP-P5 scope fixed | open |
| R-12 | Weights trained/fine-tuned on the owner corpus may not be distributable under free licences. | M | M | Training only as fallback (ADR-0011); corpus-trained weights stay local without CEO legal clearance (ADR-0012). | CEO | ADR-0011 trigger | open |
| R-13 | Scoring-fit validation (SP-K6, SP-P7) needs a working F1 scoring implementation and recorded independent performances; late F1 delays SP-M3. | M | M | Sequence a minimal F1 scoring early (TL-M1); collect a small set of independent recorded performances; interim use of SP-K2/K3 as proxies. | agent (cto) | SP-M2 exit | open |
| R-14 | No licence-admissible multitrack evaluation set available for objective separation metrics (SP-K1). | M | L | Proxies: downstream accuracy, listening sample at gate; eval-only use recorded per third-party checklist. | agent (researcher) | SP-P2 start | open |
