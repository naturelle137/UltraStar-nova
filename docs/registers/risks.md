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
