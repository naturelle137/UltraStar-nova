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


## PR 2 (WP-M4-05, issue #695): note-informed alignment, lyric-informed note formation, resource profile

Rules committed before the first scoring of PR 2. Metric, population, minimum effect, bootstrap, baseline arm, fallback and stop rule are those of PR 1 above and are not changed. Timebox: this is job 2 of 2.

### PR 2 arms

Common input: the Spleeter stem, pYIN contour, lead gate and fill (#589), clean-up (#585) of `seq-stem`; the stage `prep` of `compose2.py` caches them once per song, so every arm sees the same notes.

| Arm | Mark | Content |
|---|---|---|
| `seq-stem` | product | baseline, regenerated from the cache; must reproduce the PR 1 value 0.535 |
| `phrase` | product, training-free | note-informed alignment: a monotone DP of the lyric lines against the sections of the notes (pauses of 2.0 s or more split them); a section takes one or more consecutive lines at the cost of the log ratio of its note count to the syllables of those lines (relative to the density of the song); a section no line takes is not sung and its notes are dropped; then pairing as `seq-stem` |
| `rsyl` | product, training-free | lyric-informed note formation (`=rsyl` of st2-iter3, code `usn_prep.evaluate.rsyl`): the syllable onsets of the product pairing are the word anchors, each word's voiced time is divided equally among its syllables, note pitch = median of the voiced frames; the text is placed 1:1, not paired again |
| `phrase-rsyl` | product, training-free | `phrase`, then `rsyl` on the pruned notes |
| `ctc-lines` | **eval-only** | `seq-stem` notes, pairing per lyric line window (P-2 with line starts) where the line starts are the CTC anchors of the first syllable of each line |
| `ctc-gate` | **eval-only** | notes without a CTC-anchored syllable within 0.3 s are dropped (a syllable is held at most 1.0 s past its anchored end; regions closer than 1.0 s join), then `ctc-lines` pairing: the audio-anchored text decides which notes are sung |
| `ctc-rsyl` | **eval-only** | `rsyl` with the CTC syllable onsets as anchors (the st2-iter3 mechanism) |

CTC anchors: forced alignment of the reference text (timing stripped) against the vocal stem with torchaudio `MMS_FA` (`experiments/DR-EX09-st3a/ctc_align.py`, model `mms-fa`, CC BY-NC, eval-only under ADR-0023, third-party register row). The weights never enter the product and no product choice may depend on them at runtime. The three `ctc-*` arms are marked eval-only in every table; they serve as an upper reference and as evidence for the redirect, never as the composition decision of the product. No model is trained or fine-tuned; no weight beyond ADR-0033 enters the product arms.

### PR 2 rules

1. Same 275 songs, same order (`chaingen.population`), same known-lyrics condition, same scoring (`usn.chainscore`, rules v1) and same paired statistic (README rule 3 above) against `seq-stem`.
2. Verdict per arm as in rule 4 above. A product arm with effect is the composition candidate; the ADR records it. If only an eval-only arm has effect, the strand is not reopened for the product: the report names the redirect (SR-DP03) as the admission of an aligner (ADR-0033 / GOV-DR11 process) for the cto. If no arm has effect, the strand stays stopped and the report names the redirect.
3. Constants of `phrase` and the CTC span rules are fixed in `compose2.py` before scoring (`[PROPOSAL]`) and not tuned afterwards. A first draft of `phrase` took phrases split at 0.6 s and at most 3 lines per phrase; a smoke test on 2 songs (run `smoke695b`, not scored) showed 13 and 26 phrases against 65 and 54 lines, so the matching was structurally impossible; sections at 2.0 s with any number of lines replaced it before any scoring.
4. Reporting as in PR 1 rule 5 (aggregates only, no lyrics, song ids or per-song rows in the repo). No L2 credit, no threshold edited.
5. Resource profile (SP-K9): the winner (if no product arm has effect: the fallback `seq-stem`) as one chain in RC-SIM LC-0 under the scope wrapper (ADR-0018, host lock), t_SIM as in the Hotel California evidence, on 3 songs (duration Q1, median, Q3 of DS-DEV as in st3a), summed over the stages separation, contour, lead gate, clean-up, pairing, assembly; peak RSS and CPU time per stage. A measured scope that violates the hygiene rules of the wrapper is reported invalid and no figure is claimed from it. The eval-only aligner is measured as a separate row, never summed into the product profile.
6. Runs on RC-DEV (ADR-0012) through `with-corpus`, host lock per batch as in PR 1; stages `prep` (heavy, cached), `ctc` (eval-only), `arms` (cheap).
7. Compute limit (stated before scoring): the job runs under a 1 GiB memory.high cgroup limit on a shared host, so separation runs 4 songs at a time. The population is walked in the seeded order of rule 1; the stage `prep` ends when the job's time budget ends and the comparison is made on the prefix prepared by then (n stated, rule 1 order unchanged, no song chosen or skipped by content). The eval-only `ctc` stage (a 1.2 GB wav2vec2 model) runs on the first 60 songs of the same order at most; the three `ctc-*` arms are compared with `seq-stem` on those songs only (n stated), and on the same subset `seq-stem` is compared with every product arm as a control for the smaller n. The verdict of a product arm uses the whole prepared prefix.

Files: `compose.py` and `paired.py` (PR 1), `compose2.py` (PR 2 arms; `paired.py` takes the baseline and arm list from the run). Reproduce commands are in the report.
