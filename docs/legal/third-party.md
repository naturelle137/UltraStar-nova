# Third-party register and admission rules (SSOT)

Licence scopes of project material: docs/legal/licensing.md.

## Register

| Component | Type (library/model weights/dataset/asset/tool) | Version | Licence (SPDX) | Source URL | Use (build/runtime/eval-only/training) | Distribution (bundled/downloaded at runtime/not distributed) | AGPL-3.0-compatible? / v3-bound? | Reviewed by/date |
|---|---|---|---|---|---|---|---|---|
| Bevy (+ transitive crates, SBOM at DR-AD01) | library | =0.20.1 | MIT OR Apache-2.0 | https://github.com/bevyengine/bevy | runtime (DR-EX02 slice A spike only) | not distributed (spike, experiments/DR-EX02-slice-a) | yes / no | agent (WP-M1-33) 2026-11-30; transitive licences not screened |
| cpal | library | =0.18.2 | Apache-2.0 | https://github.com/RustAudio/cpal | runtime (DR-EX02 slice A spike only) | not distributed (spike) | yes / no | agent (WP-M1-33) 2026-11-30 |
| symphonia | library | =0.6.1 | MPL-2.0 | https://github.com/pdeljanov/Symphonia | runtime (DR-EX02 slice A spike only) | not distributed (spike) | yes (file-level copyleft) / no | agent (WP-M1-33) 2026-11-30 |
| fluent-bundle, unic-langid | library | =0.16.0, =0.9.6 | Apache-2.0 OR MIT; MIT OR Apache-2.0 | https://github.com/projectfluent/fluent-rs | runtime (DR-EX02 slice A spike only) | not distributed (spike) | yes / no | agent (WP-M1-33) 2026-11-30 |
| serde, serde_json | library | 1.x | MIT OR Apache-2.0 | https://github.com/serde-rs | runtime (DR-EX02 slice A spike only) | not distributed (spike) | yes / no | agent (WP-M1-33) 2026-11-30 |

Rows above are spike-only (not adopted as product stack; admission decided by DR-AD01, WP-M1-37).

Candidates under evaluation (not admitted, no register rows): docs/development/development-roadmap.md §4.2 (DR-TE*) and §4.3 (DR-DS*). A candidate gets a row only after it passes the checklist below, before any use beyond reading its documentation; named candidates and indicative licences: docs/development/research/technology-candidates.md; licences are indicative until verified (DR-N09).

## Register scope
Rows are required for the item classes of ADR-0027: (a) components shipped or downloaded at runtime (direct deps as rows; transitive runtime deps via generated notices/SBOM checked at the product-stack ADR and release gates); (b) model weights incl. training-data terms; (c) datasets, songs and media for fixtures, calibration, evaluation or training, incl. eval-only; (d) assets; (e) external programs whose output enters evidence if strong copyleft, NC or unknown licence. Dev/build/test/lint tools, their transitive deps and CI actions need no row: committed lockfile + automated licence check in scripts/check.sh/CI (fails on NC, ND, unknown, proprietary; exceptions via committed allowlist with reason). Licence check delivered by WP-M1-02; until then tool dependencies are limited to those added by WP-M1-02 itself.

## Admission checklist
GPL/AGPL libraries and predecessor code (UltraStar Deluxe, Performous, Vocaluxe, aubio, essentia, ...) are admissible in the product (ADR-0001); admission is GOV-DR11. Copied or ported code additionally follows docs/legal/licensing.md §Third-party code.

Every item in the register scope must pass before a register entry is made and the item is used:
1. Licence is known, and OSI/FSF-free or explicitly allowed by an ADR (non-commercial / research-only items for local evaluation only: ADR-0023).
2. Shipped product: AGPL-3.0-compatible (ADR-0001), or used only as a separate program at arm's length (docs/legal/licensing.md §Product as a whole). Note the result in the register.
   - Admissible: AGPL-3.0-or-later, GPL-3.0-or-later, GPL-2.0-or-later (used under GPL-3.0-or-later).
   - Admissible but v3-bound (the build becomes AGPL-3.0-only; prefer an unbound alternative): AGPL-3.0-only, GPL-3.0-only, copied LGPL-3.0-only code, third-party EUPL-1.2 code.
   - Admissible: LGPL-2.1/3.0 (keep relinking possible), MPL-2.0 without Exhibit B, Apache-2.0, MIT, BSD-2/3-Clause, ISC, Zlib, BSL-1.0, Unlicense, CC0-1.0; fonts OFL-1.1; non-code content CC BY 4.0, CC BY-SA 4.0.
   - Not admissible in the product: GPL-2.0-only, AGPL-1.0, EPL without GPL secondary licence, CDDL, OSL, Ms-PL, BSD-4-Clause, SSPL/BUSL/Commons Clause, proprietary or source-available engines, SDKs and codecs.
   - Not listed: check the FSF licence list; still unclear → GOV-DR4. Platform components that fall under the GPL-3.0/AGPL-3.0 "System Libraries" exception (§1) are exempt; state it in the row.
3. Model weights: check the licence of the weights AND the terms of the training data.
4. No non-commercial (NC), no-derivative (ND) or research-only weights/data in the shipped product. Eval-only use is recorded as such.
5. Attribution/notice obligations recorded and satisfied.
6. Register row complete (all columns), reviewer and date set.

## Music and media rule
- Copyrighted songs, lyrics, UltraStar song .txt files, audio, video and covers are NEVER committed.
- The local evaluation corpus (~500 UltraStar songs owned by the project owner) lives outside the repo (env var USN_CORPUS_DIR).
- Only tooling, lyric-free manifests (hashes, durations, metadata without lyrics) and aggregated metrics may be committed.
- .gitignore and scripts/check.sh block media, image (outside assets/brand/) and model-weight extensions; exceptions need a `!` pattern and a register entry. scripts/check.sh also fails on tracked/staged text files with an UltraStar song header (line starting `#BPM:`) outside tests/fixtures/ and tests/conformance/ (generated synthetic cases only).
