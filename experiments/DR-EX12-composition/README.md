<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX12: composition of the preparation pipeline

Disposable spike (ADR-0022): not imported by product or tools. Result: [dr-ex12](../../docs/evidence/reports/dr-ex12.md). Rules below were committed before any scoring (WP-M4-05, ADR-0013).

## PR 1 (WP-M4-05, issue #695): mix vs stem input, sequential vs joint

| Field | Content |
|---|---|
| served capability | TL-P4 / BZ-10 (ML-C15; ML-F10) |
| hypothesis | DR-EX12: a simple sequential pipeline is within margin of the combined variants; a variant beats the baseline arm by the minimum effect on SP-K6.S |
| metric | SP-K6.S in the metrics.md form (the perfect performance of the hand-made chart, scored against the generated data, rules v1; notes outside the chart enlarge the maximum), `ratio_md` of `usn.chainscore` |
| diagnostics | SP-K6.S issue form (generated notes sung, scored against the chart), SP-K2 match, SP-K3 (i)/(ii) and onset F (values of WP-M4-02 / VM-08 re-derivation, `usn.chainscore` stamps), share of note time outside the chart, recall |
| baseline arm | `seq-stem` = arm `gated` of [sp-k6s-chain-v1](../../docs/evidence/reports/sp-k6s-chain-v1.md) (median 0.535 in the metrics.md form) |
| minimum effect (fixed by the cto before the run) | paired song-level median gain of SP-K6.S (metrics.md form) over the baseline arm >= 0.03 **and** the lower bound of its 95 % song bootstrap CI > 0 |
| timebox | 2 jobs (PR 1: this comparison; PR 2: note-informed alignment, lyric-informed note formation, resource profile); extension only by the cto |
| fallback | simplest sequential pipeline (ML-F10): the chain of ADR-0035 with lead gate and clean-up as shipped (`seq-stem`) |
| stop / redirect | ADR-0013 generic. Below the minimum effect the strand stays stopped and the report names the redirect for the cto (SR-DP03: ML-A2..A4, ML-A8, or continue) |

### Rules

1. Population: the 275 single-voice DS-DEV songs of WP-M4-04 (split v2, same seeded order), known-lyrics condition (reference text without timing, as sp-k6s-chain-v1). No DS-HO song (KPI-G40). Models: Spleeter 2stems ONNX (ADR-0035), pYIN contour `usn.contour/1`; nothing trained, no weights beyond ADR-0033.
2. Arms (2 x 2, input x composition, plus one control):
   - `seq-stem` (baseline): Spleeter vocal stem -> contour -> lead gate and fill (#589) -> glide/octave clean-up (#585) -> pairing -> assembly -> KPI-16 re-import. Sequential: every stage sees only the output of the previous one.
   - `seq-mix`: the same without separation: contour on the mono mix, clean-up (the lead gate needs the stem split and is not available), pairing, assembly.
   - `joint-stem`: `seq-stem`, but the lyric alignment decides which contour notes are sung: align on the gated notes (the DP of `usn.align`, pairing rule P-2), drop every note that no syllable is placed on (no melisma exemption: a note without a syllable is not sung), then pair again on the kept notes. Detection and alignment are one decision instead of two.
   - `joint-mix`: the same on the `seq-mix` notes.
   - `stem-clean` (control, diagnostic only): vocal stem -> contour -> clean-up without the lead gate; separates the effect of input from that of the gate.
3. Comparison: every arm against the baseline arm on the songs both prepared; unit = song; statistic = median over songs of the per-song difference (arm minus baseline) of SP-K6.S metrics.md form; 95 % CI by song bootstrap (2000 resamples, seed 20261214, as KPI-G08). The difference of the two medians, the issue form, SP-K2..K4, the outside share and recall are reported as diagnostics and decide nothing. Mix vs stem is read from `seq-mix` vs `seq-stem` and `joint-mix` vs `joint-stem` with the same statistic.
4. Verdict per arm: **effect** if the minimum effect holds, else **no effect**; an arm that is worse by the same margin is reported as such. One arm with effect makes it the composition candidate for PR 2; with no effect the fallback stays and the report names the redirect. No parameter is tuned after the first scoring; a second scoring run is only allowed for a defect in the generator, stated in the report.
5. Reporting: aggregates only, no lyrics, no per-song rows, no song ids in the repo; generated songs and per-song rows stay under `USN_WORK_DIR/runs/` (ADR-0021). No L2 credit, no threshold edited, no resource claim in PR 1.
6. Runs on RC-DEV (ADR-0012) through the owner wrapper `with-corpus`, host lock per batch of 8 songs as in WP-M4-04.

Smoke test before the first scoring (run `smoke695`, 2 songs, not scored): the first draft of `joint-*` kept a note without a syllable when it started within 0.3 s after a kept note; it dropped no note on stem input (46 and 48 such notes per song were all kept), so it was no joint decision. Consequence: the exemption was removed (rule 2 as written); the metric, minimum effect and arms were not changed.

Files: `compose.py` (generation of the arms), `paired.py` (paired comparison of the scored arms). Reproduce commands are in the report.
