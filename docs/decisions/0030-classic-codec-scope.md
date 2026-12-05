---
id: ADR-0030
title: "Classic codec scope DR-AD03: what the reference codec parses is supported, the rest is flagged"
status: accepted
date: 2026-12-05
authority: agent
reversibility: high
traces: [DR-AD03, DR-EX05, ML-F4, ML-C5, KPI-02, KPI-16, DR-IF02, DR-IF03, ADR-0015, ADR-0020]
---

## Context

DR-AD03 is a cto decision with the default "parse what the reference parser handles; flag the rest". Its evidence DR-EX05 is [ml-f4-coverage-v1](../evidence/reports/ml-f4-coverage-v1.md): KPI-02 structural 522/525, 3/3 failures catalogued. The 2 fatal songs (`RC-TXT-NOTE-ORDER`) are source defects (true positives), not a codec gap.

## Decision

[DECISION] Support the classic `.txt` variants that the reference codec `usn.codec` handles, listed as `supported` in [variants.yaml](../../tests/conformance/codec/variants.yaml). Flag every other variant (`flagged`) with its reason code from [reason-codes.yaml](../../tests/conformance/codec/reason-codes.yaml); a flagged variant is fatal, and its song stays unplayable with the reason shown (DR-IF03). A file with a fatal reason is neither repaired nor edited; warning reasons keep their catalogued in-model repair and the song stays playable. Conformance suite v1 is the existing codec suite [tests/conformance/codec](../../tests/conformance/codec/README.md) (cases and both catalogues, incl. the KPI-16 round trip), run against the reference codec by [test_conformance.py](../../tools/tests/test_conformance.py) and against the product codec by [conformance.rs](../../product/core/crates/codec/tests/conformance.rs), [test_rust_codec.py](../../tools/tests/test_rust_codec.py) and the differential [test_rust_codec_diff.py](../../tools/tests/test_rust_codec_diff.py). No further suite is created.

## Alternatives considered

| Option | Why not |
|---|---|
| Support further variants now (variable BPM, `#VERSION` other than 1.x) | No song of the measured corpus uses them (ml-f4-coverage-v1 §3). |
| Repair fatal files automatically | Which duplicated or out-of-order block is valid needs a human decision (ml-f4-coverage-v1 §2). |

## Consequences

- The catalogues are the SSOT of the variant list; a change of scope edits them, the cases and this ADR.
- For KPI-02 Q, the variants declared unsupported by ADR are the `flagged` entries of variants.yaml (CEO informed, metrics.md KPI-02). Source defects of single files are not variants.
- ML-C5 L2 no longer waits for a decision; its credit is a separate PR (GOV-V1).
- Revisit trigger: a corpus run or KPI-02 run with an uncatalogued failure.
