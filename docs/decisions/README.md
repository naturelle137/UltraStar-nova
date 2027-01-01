---
id: decisions-index
status: living
---

# Decision records (ADR)

Rules:
- Every `[DECISION]` in a project document has exactly one ADR here. The ADR is the SSOT for that decision; other documents reference `ADR-NNNN`.
- File name `NNNN-kebab-title.md`, numbers are never reused; a new number follows docs/README.md §New IDs. Template: `0000-template.md`.
- Status: `proposed` | `accepted`. One decision = one ADR. A changed decision is edited in place in its ADR (authority per docs/governance/governance.md; a CEO ADR only by the CEO), and all referencing docs are updated in the same PR. An ADR that no longer applies is deleted together with its references. ADRs describe only the valid state: no superseded/rejected ADRs, no history (git is the history). The PR names every changed ADR (CEO-58).
- `authority`: `CEO` (owner decided) | `agent` (decided within delegated authority, see docs/governance/governance.md).
- `reversibility`: `high` (cheap to change) | `medium` | `low` (costly/irreversible).

| ADR | Title | Status | Authority | Reversibility |
|---|---|---|---|---|
| [0001](0001-licensing.md) | Licensing: own code EUPL-1.2, product as a whole AGPL-3.0-or-later, docs CC BY-SA 4.0; GPL/AGPL sources admissible | accepted | CEO | low |
| [0002](0002-language-concept.md) | Language concept (product and development) | accepted | CEO | medium |
| [0003](0003-central-agent-instructions.md) | AGENTS.md as single agent instruction source | accepted | CEO | high |
| [0004](0004-hoshin-two-matrix-structure.md) | Two Hoshin X-matrices (top-level + song preparation) | accepted | CEO | medium |
| [0005](0005-maturity-levels-instead-of-annual-goals.md) | Maturity levels instead of calendar annual goals | accepted | CEO | high |
| [0006](0006-corpus-outside-repository.md) | Song corpus outside the public repository | accepted | CEO | low |
| [0007](0007-brand-kit-cc-by-sa.md) | Brand kit under CC BY-SA 4.0 | accepted | CEO | low |
| [0008](0008-agent-optimized-documentation.md) | Agent-optimized documentation and source artefact | accepted | CEO | high |
| [0009](0009-nuc-simulation-profile.md) | Measure on dev PC with NUC simulation profile; NUC never blocks | accepted | CEO | high |
| [0010](0010-bootstrap-delivery-and-hq-handover.md) | Bootstrap directly on main, then Agent HQ PR flow | accepted | CEO | high |
| [0011](0011-reuse-first-training-as-fallback.md) | Song preparation reuse-first; training only as triggered fallback | accepted | agent | high |
| [0012](0012-owner-corpus-evaluation-first.md) | Owner corpus as evaluation ground truth; curated subset, held-out split | accepted | agent | high |
| [0013](0013-f3-experiment-guardrail.md) | F3 experiment guardrail: capability trace, stop/redirect criteria | accepted | CEO | high |
| [0014](0014-capability-maturity-model.md) | Capability maturity model: ladder L0–L5, processing modes, evidence, crediting | accepted | agent | high |
| [0015](0015-classic-first-product-path.md) | Classic-first product path with parallel song-preparation evidence track | accepted | agent | high |
| [0016](0016-metric-governance-and-acceptance-statistics.md) | Metric governance, threshold classes and acceptance statistics | accepted | agent | high |
| [0017](0017-operational-readings-of-bz-success-criteria.md) | Operational readings of the BZ success criteria | accepted | agent | high |
| [0018](0018-nuc-simulation-profile-v0-1.md) | NUC simulation profile RC-SIM v0.2 (rootless) | accepted | agent | high |
| [0019](0019-integrated-strategic-roadmap-structure.md) | Integrated strategic roadmap: maturity-defined horizons, strand ownership, milestone sync, trade-off order | accepted | agent | high |
| [0020](0020-tooling-language-and-conformance-pattern.md) | Evaluation/experiment tooling in Python (uv); shared logic pinned by conformance suites | accepted | agent | high |
| [0021](0021-dev-environment-and-host-execution.md) | Dev environment (distrobox usn-dev, uv), data dirs by env var, host execution of measured runs | accepted | agent | high |
| [0022](0022-repository-layout-tooling-evidence.md) | Repository layout for tooling, experiments, fixtures and evidence | accepted | agent | high |
| [0023](0023-noncommercial-items-eval-only.md) | Non-commercial / research-only datasets and weights only for local evaluation | accepted | agent | high |
| [0024](0024-governance-model-on-agent-hq.md) | Governance model mapped onto Agent HQ: decision rights, escalation, owner input bundles, feedback loop | accepted | agent | high |
| [0025](0025-validation-and-release-gates.md) | Independent validation inside the single PR review; release-milestone gate process (replaces SR-R0 proposal) | accepted | CEO | high |
| [0026](0026-milestone-1-scope-and-wp-cut.md) | Operational milestone M1 = ML-T1 + product-stack decision + walking skeleton; ML-P1 completion in M2; WP cut and gating conventions | accepted | CEO | high |
| [0027](0027-third-party-register-scope.md) | Third-party register scope: rows for shipped/runtime components, weights, data/media, assets, evidence-relevant programs; tooling via lockfile + licence check | accepted | agent | high |
| [0028](0028-product-stack.md) | Product stack DR-AD01 | accepted | CEO | medium |
| [0029](0029-ui-direction-komet.md) | UI direction Komet: neon look, adjustable view, Hi-Fi as a later theme | accepted | CEO | medium |
| [0030](0030-classic-codec-scope.md) | Classic codec scope DR-AD03: reference-codec variants supported, the rest flagged; conformance suite v1 | accepted | agent | high |
| [0031](0031-live-pitch-method.md) | Live pitch method DR-AD02: McLeod pitch method (MPM), own implementation | accepted | agent | high |
| [0032](0032-song-preparation-architecture.md) | Song preparation in the product: worker process, stages, readiness UI, store, fallbacks | accepted | agent | high |
| [0033](0033-preparation-weights-admission.md) | Admission of Spleeter 2stems, Whisper and Silero VAD weights for the product | accepted | CEO | medium |
| [0034](0034-scoring-rules-v1.md) | Scoring rules v1 DR-AD04: rules v0 plus a per-note timing tolerance of ±40 ms; contour mode for songs prepared from plain audio; versioned highscores | accepted | cto | medium |
| [0035](0035-st1-selection.md) | ST1 selection DR-AD05: Spleeter 2stems, baseline centre as fallback | accepted | cto | high |
| [0036](0036-library-storage.md) | Library storage and search DR-TE14: own file index, search in memory, no database | accepted | cto | medium |
| [0037](0037-packaging-format.md) | Packaging format DR-AD10: relocatable tarball, user-level install, GitHub release | accepted | cto | medium |
| [0038](0038-video-decoder.md) | Video decoder DR-TE04 (video part): FFmpeg LGPL build with dav1d in an own Rust/C layer | accepted | cto | medium |
| [0039](0039-pipeline-composition.md) | Pipeline composition and song-data representation (DR-AD08, DR-AD07): sequential chain on the vocal stem; in-memory model, classic .txt only as import/export | accepted | cto | medium |
| [0040](0040-partial-redirect-contour-scoring.md) | SR-DP03 partial redirect ML-A4: auto-prepared songs are scored by contour scoring (SP-F5) as the reversible default | accepted | cto | high |
| [0041](0041-readiness-contract-v1.md) | Readiness contract v1, state-transition part (DR-AD09): the states, reasons, flags and offers the product supports; the points of RDY-41 decided | accepted | cto | high |
| [0042](0042-cache-eviction-policy.md) | Cache eviction policy DR-HW08: last use recorded, byte budget as a setting (off by default), oldest prepared results first, queued, preparing, in-use and classic songs protected | accepted | cto | high |
| [0043](0043-microphone-input-restoration.md) | Microphone input restoration: chart-blind score front (declipper, DC blocker, 60 Hz high-pass), monitor front (declipper, low-band guard, breath dip) | accepted | cto | high |
| [0044](0044-speaker-bleed-and-automatic-sensitivity.md) | Scoring honesty: speaker sound, recognised by a linear echo canceller against the played song, scores nothing; microphone sensitivity automatic by default from the noise floor | accepted | cto | high |
| [0045](0045-preparation-process-model.md) | Process model of background preparation next to play (DR-AD11): worker process on one CPU while a song plays; no pause, no two-CPU limit | accepted | cto | high |
| [0865](0865-song-mood-from-audio-rules.md) | Mood of a song (OQ-32): fitted weights over the Whisper base embedding, audio features, genre and words; no dedicated tagging model | accepted | agent | high |
