---
id: ADR-0028
title: Product stack DR-AD01
status: accepted
authority: CEO
reversibility: medium
traces: [DR-AD01, DR-EX02, DR-EX03, OQ-25, WP-M1-37, WP-M1-52, ADR-0001, ADR-0027, R-26]
---

# Product stack

## Decision

[DECISION] The CEO chooses Godot 4 for UI, scenes, effects and controller; Rust via gdext owns audio input/output, the audio clock, pitch, scoring, song format and library. Godot renders against Rust's audio clock; Python song preparation runs as a separate process. This answers OQ-25. This is a new combination, not a winning measured slice. No further veto notice is required for the CEO's own decision.

Product layout: `product/godot/` for the Godot project, scenes, controller and translation catalogues; `product/core/` for the Rust library and gdext boundary, including audio, clock, song model/codec, library, pitch and scoring; `product/tests/` for integration and contract tests. WP-M1-52 establishes the host build and CI; WP-M1-54 extends song model, codec, playback and presentation; WP-M1-56 extends capture and pitch; WP-M1-57 extends scoring and results. The Godot slice `experiments/DR-EX02-slice-b/` and Rust slice `experiments/DR-EX02-slice-a/` are evidence and potential reference material, not imported dependencies. No specific audio backend or decoder is selected without integration evidence and licence admission; choose and document them in the implementing work. Godot's translation catalogues are the initial i18n mechanism.

## Evidence and limits

[Comparison](../development/research/stack-comparison.md) and [slice A](../evidence/reports/dr-ex02-slice-a.md), [slice B](../evidence/reports/dr-ex02-slice-b.md): both were host-runnable and passed their stated TC01/TC09 slice gates, subject to the documented licence screening and synthetic-controller limitations. Their diagnostic workloads differed; both RC-SIM runs were invalid due to host hygiene. The desk ratings B 22/24 and A 18.5/24 are assumptions, not measured maintainability or a rating of this hybrid. No inference about its latency, performance, xrun visibility or NUC suitability follows.

Godot's [GDExtension documentation](https://docs.godotengine.org/en/stable/engine_details/engine_api/gdextension/index.html) describes its native shared-library boundary; [godot-rust](https://godot-rust.github.io/docs/gdext/master/godot/index.html) describes Rust bindings. These establish the mechanism, not this integration's correctness. WP-M1-52 must build and exercise the real boundary, demonstrate Rust audio timing reaching a Godot scene, run deterministic clock/boundary tests and measure the integration on the host in RC-SIM; report method, environment, results and invalid runs. Risks include API/version compatibility, thread ownership and FFI lifetime, audio callback stalls, clock drift and presentation jitter, device and xrun observability, packaging and actual resource use. Physical controller and calibrated hardware remain unproven.

## Runtime obligations

ADR-0001 governs AGPL-3.0-or-later distribution and own EUPL-1.2 code. ADR-0027 requires direct shipped-component register entries and a version-specific transitive runtime SBOM/notices, licence compatibility and obligations verified before use or distribution. Slice inventories are not the product SBOM: the Godot export template, gdext, Rust crates, audio/decoder libraries and dynamically loaded system libraries must be assessed for the actual build, including MPL obligations and applicable notices; system-library exceptions cannot be assumed. No blanket compatibility finding is made for unspecified versions. Resolve unclear licences under GOV-DR4, without distributing them by default.
