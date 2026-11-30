# Third-party register and admission rules (SSOT)

Licence scopes of project material: docs/legal/licensing.md.

## Register

| Component | Type (library/model weights/dataset/asset/tool) | Version | Licence (SPDX) | Source URL | Use (build/runtime/eval-only/training) | Distribution (bundled/downloaded at runtime/not distributed) | EUPL-compatible? | Reviewed by/date |
|---|---|---|---|---|---|---|---|---|

(empty: no third-party components admitted yet)

Candidates under evaluation (not admitted, no register rows): docs/development/development-roadmap.md §4.2 (DR-TE*) and §4.3 (DR-DS*). A candidate gets a row only after it passes the checklist below, before any use beyond reading its documentation; named candidates and indicative licences: docs/development/research/technology-candidates.md; licences are indicative until verified (DR-N09).

## Register scope
Rows are required for the item classes of ADR-0027: (a) components shipped or downloaded at runtime (direct deps as rows; transitive runtime deps via generated notices/SBOM checked at the product-stack ADR and release gates); (b) model weights incl. training-data terms; (c) datasets, songs and media for fixtures, calibration, evaluation or training, incl. eval-only; (d) assets; (e) external programs whose output enters evidence if strong copyleft, NC or unknown licence. Dev/build/test/lint tools, their transitive deps and CI actions need no row: committed lockfile + automated licence check in scripts/check.sh/CI (fails on NC, ND, unknown, proprietary; exceptions via committed allowlist with reason). Licence check delivered by WP-M1-02; until then tool dependencies are limited to those added by WP-M1-02 itself.

## Admission checklist
Every item in the register scope must pass before a register entry is made and the item is used:
1. Licence is known, and OSI/FSF-free or explicitly allowed by an ADR (non-commercial / research-only items for local evaluation only: ADR-0023).
2. EUPL-1.2 compatible (Appendix of EUPL-1.2 compatibility list: GPL-2.0/3.0, AGPL-3.0, LGPL, MPL-2.0, EPL-1.0/2.0, CeCILL, OSL-2.1/3.0, LiLiQ-R/R+, CC-BY-SA-3.0 for content) or only used as separate tool/process; note the result in the register.
3. Model weights: check the licence of the weights AND the terms of the training data.
4. No non-commercial (NC), no-derivative (ND) or research-only weights/data in the shipped product. Eval-only use is recorded as such.
5. Attribution/notice obligations recorded and satisfied.
6. Register row complete (all columns), reviewer and date set.

## Music and media rule
- Copyrighted songs, lyrics, UltraStar song .txt files, audio, video and covers are NEVER committed.
- The local evaluation corpus (~500 UltraStar songs owned by the project owner) lives outside the repo (env var USN_CORPUS_DIR).
- Only tooling, lyric-free manifests (hashes, durations, metadata without lyrics) and aggregated metrics may be committed.
- .gitignore and scripts/check.sh block media, image (outside assets/brand/) and model-weight extensions; exceptions need a `!` pattern and a register entry. scripts/check.sh also fails on tracked/staged text files with an UltraStar song header (line starting `#BPM:`) outside tests/fixtures/.
