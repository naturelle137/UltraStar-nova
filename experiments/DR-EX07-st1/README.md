<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX07: ST1 separation baseline and pretrained candidates (L1: WP-M1-47, L2 run: WP-M2-30)

Disposable spike (ADR-0022): not imported by product or tools. Results: L1 [docs/evidence/reports/st1-l1.md](../../docs/evidence/reports/st1-l1.md), L2 run [docs/evidence/reports/st1-l2.md](../../docs/evidence/reports/st1-l2.md).  L2 downstream run: [docs/evidence/reports/st1-downstream-l2.md](../../docs/evidence/reports/st1-downstream-l2.md).

| Field | Content |
|---|---|
| served capability | TL-P3/TL-P4 + BZ-10, BZ-14 (ML-C11) |
| hypothesis | DR-EX07 / ML-F6 (L1 part): at least one admissible pretrained candidate beats the classical SP-A1.3 baseline on SP-K1 (a) VLI, and its CPU profile in RC-SIM is plausible for MD2 (SP-K8 F: p90 RTF <= 15) |
| metric | SP-K1 (a) VLI (paired by song, KPI-G07); SP-K8/SP-K9 indicative in RC-SIM LC-0 |
| decision rule | below (written after a one-song smoke test, committed before the sample was scored) |
| timebox | 1 research job (size M); at most one extension by the cto (ADR-0013) |
| stop | ADR-0013: resource demand above the budget with no reduction path (KPI-G32); two iterations without improvement beyond noise; no admissible candidate |
| fallback | SP-A1.3 baseline as stem source; SP-F2/F3/F4; ML-A2 if no candidate passes DR-TC01 |

## Decision rules

1. SP-K1 baseline method (input to WP-M1-41): of the two SP-A1.3 variants of `usn.vocalcut` (`centre`, `mask`), the one with the lower (better) mean VLI on the sample, i.e. the stricter anchor.
2. Candidate "beats the baseline": paired VLI difference against that variant, margin 0 (SP-K1 F form, KPI-G07), one-sided 95 % bound.
3. Stem source for WP-M1-49/50: among candidates that are admissible (not eval-only, ADR-0023) and pass rule 2, the one with the lowest mean VLI. If none, the baseline of rule 1.
4. Downstream first values (ML-C11 L1: SP-K2..K4 measured, no threshold) come from `downstream.py` with the training-free chain `usn.contour` + `usn.align` on every vocal stem and on the mix. They are not judged (ML-C11 L2) and do not enter rules 1..3.

## L2 run: decision rules (WP-M2-30; written and committed before any L2 song is scored)

Question: on full DS-DEV, does the admissible Spleeter 2stems stem satisfy SP-K1 version 3 F components (1) and (2) against the baseline `centre`? Component (3) (downstream SP-K2..K4) is not judged here. All rules are fixed by metrics.md 0.13 (SP-K1 version 3, KPI-G06, KPI-G07, KPI-G08) and by this section; no value below was seen before the rules were written (the 60-song L1 values of [oq28-30-kpi-versions](../../docs/evidence/reports/oq28-30-kpi-versions.md) §2 exist and are the prior, not a result of this run).

1. Population: every one of the 279 DS-DEV songs of split v2 (`docs/evidence/splits/split-v2.json`); no DS-HO song (KPI-G40, M1-R5); the manifest digest is checked against the split before any song is read.
2. Order and cut: songs run in the seeded permutation of the sorted DS-DEV ids (`random.Random("st1-l2:20261204").shuffle`, `l2_order` in `st1.py`), in batches of 3. A run that stops early leaves an unbiased prefix; the report then states the prefix size and judges nothing as "full DS-DEV".
3. Methods: `centre` (baseline, fixed by metrics.md 0.13) and `spleeter` 2stems (candidate) on every song. `mask` is not run. `htdemucs` and `umxhq` (eval-only, ADR-0023, upper reference only) only on the 60 songs of the L1 sample: their stems come from the stored run `st1-l1-dev60` (same weight hashes, `models.yaml` verified before the run) and are rescored with the version 3 tool into the L2 rows. They enter no rule below.
4. Statistic per song: VLI-L = VLI − ΔL from `usn.metrics` version 3 (vectorised equivalent in `st1.py`, stamped). A song is scored for a method when VLI and ΔL are both defined; the others are counted as not scored with their reason (worker error, no note frame, no off-note sample). No imputation. A comparison uses the songs scored for both methods.
5. F (1) holds iff the one-sided 95 % upper bound of the paired mean difference (`spleeter` − `centre`) of VLI-L is below 0 dB (KPI-G07 margin 0, song-level bootstrap, 2000 resamples, seed 20261204, KPI-G08). The two-sided CI, the median difference and the number of songs where the candidate is better are reported.
6. F (2) holds iff the median over scored songs of ΔL of `spleeter` is ≥ −3 dB (point estimate, KPI-G06 (1)). Songs with ΔL < −3 dB are counted.
7. Both outcomes are reported. The report states F (1) and F (2) as held or not held, F (3) as not judged, and no ML-C11 L2 credit (downstream F, admission, selection ADR stay open).
8. Spread: per KPI-G16 stratum cell the mean paired VLI-L difference, the median ΔL and the count of songs where the candidate is better are reported. Reported, not judged (cells are small).
9. Selection proposal: if F (1) and F (2) hold, propose `spleeter` as the ST1 candidate (provisional, admission and selection ADR open); otherwise propose the baseline `centre` stem for ST1 (f3-shortlist F3S-03 stated gap). The proposal is not an ADR.
10. Not changed after scoring: baseline, limit, bootstrap seed, order, the judged statistic. A different choice is a new run with new rules.

Resource: CPU only, host execution; no timing claim and no SP-K8 value (L4). The run holds the RC-SIM host lock per batch of 3 songs (worker pools end inside the lock). usn-work headroom is checked before the first song (`work.headroom`, R-24).

```
V=<dir outside the repo with the spleeter environment, as above>
R="with-corpus uv run --project tools python experiments/DR-EX07-st1/st1.py"
$R l2 st1-l2-dev279 --venvs $V       # resumable; first the upper-reference rescoring, then the batches
$R judge st1-l2-dev279               # JSON on stdout: judged statistic recomputed from the stored rows
$R recompute st1-l2-dev279           # same statistic from the stored stems (oracle: stored vli_db)
```

## L2 downstream run: decision rules (WP-M2-42; written and committed before any song is scored)

Question: with the product chain, does the Spleeter 2stems stem satisfy ML-C11 L2 component (3) (downstream SP-K2..K4 meet F, metrics.md SP-K1 F (3)), and is it at least as good downstream as the baseline `centre` stem (DR-AD05 selection)? Components (1) and (2) are taken from [st1-l2.json](../../docs/evidence/reports/st1-l2.json) (`judge.f.components_1_and_2_hold`), not re-run. Harness: `downstream_l2.py`. Values of the 12 and 20 song samples of WP-M2-34 MS2/MS3 are the prior, not a result of this run.

1. Population: DS-DEV of split v2 (279 songs, no DS-HO song, KPI-G40, M1-R5), manifest digest checked before any song is read. Excluded by rule: songs with more than one voice (4; the chain prepares one voice, ADR-0032, reference voice merge is ambiguous), counted in the report. Every other song is run (275).
2. Order and cut: seeded permutation of the sorted DS-DEV ids (`random.Random("st1-l2-down:20261204").shuffle`), batches of 4 songs under the RC-SIM host lock. A run that stops early leaves an unbiased prefix; the report then states the prefix size and judges nothing as "full DS-DEV".
3. Arms, identical except for the stem: `spleeter` = product separation (`usn_prep.worker.separate`, ONNX, weights verified by sha256, 2 threads; any fallback is an error, not a result), `centre` = mid channel of `usn.vocalcut.centre_cancel` on the same decoded stereo 44.1 kHz PCM (mono mix of the product input). Then for both: `usn.contour` default parameters, `usn_prep.pair.pair` with the reference text of the song (all timing removed, line breaks kept, text syllables only: the known-lyrics condition of SP-K4 and of MS3), `usn_prep.song.build` with KPI-16 re-import. Song language for the metadata: en/de where the corpus says English/German, else none.
4. Statistics per song and arm, from the exported `song.txt` against the DS-DEV reference of the song (`usn.metrics` versions of metrics.md 0.13, stamped): SP-K2 match (octave-folded, ±1 semitone) with exact and octave-error diagnostics; SP-K3 (i) median |onset deviation| and (ii) |GAP error| of matched notes, onset F (±50 ms, diagnostic); SP-K4 syllable share (±0.3 s) and line share (±0.5 s) from the onsets of the reference syllables in the produced `song.txt` (character-offset projection of `usn_prep.evaluate`, never matched by reference time). A song is scored for an arm when the chain exits without error. Errors are counted per arm with their reason; no imputation. A paired comparison uses the songs scored for both arms.
5. Component (3), judged on the `spleeter` arm over all scored songs (KPI-G06, point estimate, CI reported): SP-K2 holds iff macro mean match ≥ 0.90. SP-K3 holds iff the median over songs of (i) ≤ 36 ms and of (ii) ≤ 25 ms (a song without a matched note ranks above every limit). SP-K4 holds iff the macro mean syllable share is ≥ 0.80 for English and for German, each with n ≥ 10 (K4_MIN_SONGS); other languages are reported, not judged. Component (3) holds iff all three hold; each is reported as held or not held. The same values are reported for the `centre` arm.
6. ML-C11 L2 verdict: credited iff components (1), (2) and (3) hold, the weights are admitted (ADR-0033, accepted) and the selection ADR is accepted; otherwise rejected on this run (rejected = not credited, the item stays open until a chain change and a new run with new rules). A verdict is reported per component.
7. Selection (DR-AD05): `spleeter` is selected iff `judge.f.components_1_and_2_hold` and the paired difference (`spleeter` − `centre`) is non-inferior on each of SP-K2 match, SP-K3 onset F and SP-K4 syllable share (pooled over all songs where the share is defined): one-sided 95 % lower bound ≥ −0.02 (`usn.stats.paired`, margin 0.02, song-level bootstrap, 2000 resamples, seed 20261204, KPI-G07, KPI-G08). Otherwise the baseline `centre` stem is selected. Superiority (lower bound > 0) is reported, it is not required. The per-language paired differences, the median differences and the number of songs where `spleeter` is better are reported, not judged.
8. Spread per language (English, German, other) of the paired differences: reported, not judged.
9. No ML-C12 or ML-C13 L2 credit is claimed, whatever the values: the chain (contour, pairing) is shared by both arms and is not the object of this run. The report names the part of the gap that the stem does not explain (both arms far from F).
10. Not changed after scoring: the arms, the limits, the margin, the seed, the order and the judged statistics. A different choice is a new run with new rules. Stems and per-song rows stay under `$USN_WORK_DIR/runs/` (M1-R1); the report holds aggregates only.

Resource: CPU only, host execution, no timing claim and no SP-K8 value. Per-song outputs are numbers only; the scratch audio of a song is deleted after the song.

```
V=product/prep
R="with-corpus uv run --project $V python experiments/DR-EX07-st1/downstream_l2.py"
$R run st1-down-l2-dev275            # resumable, host lock per batch of 4 songs
$R judge st1-down-l2-dev275          # JSON on stdout, pure function of the stored rows
```

## Contents

| Path | Purpose |
|---|---|
| `st1.py` | harness: `run` (sample, separate, score SP-K1 (a) version 3: VLI, ΔL, VLI-L, vectorised equivalent of `usn.metrics.sp_k1_vli`), `rcsim`, `report`, `recompute` (SP-K1 version 3 from the stored stems), `l2` (WP-M2-30 run), `judge` (WP-M2-30 judgement from the stored rows) |
| `downstream_l2.py` | WP-M2-42 run: product chain with `spleeter` and `centre` stem on DS-DEV (`run`), judgement from the stored rows (`judge`) |
| `downstream.py` | SP-K2..K4 first values per vocal source (first 20 single-voice songs of the sample in id order) |
| `separate.py` | one-song preparation worker (decode, separate, FLAC stems), CPU only |
| `models.yaml`, `yaml_lite.py` | model manifest (DR-DX07), verified before every run |
| `requirements-*.txt` | pinned per-method environments (not part of `tools/uv.lock`) |

Methods: `centre`, `mask` (SP-A1.3, numpy via tools environment); `spleeter` (2stems, F3S-03 rank 1); `htdemucs` (rank 2, eval-only); `umxhq` (rank 3, eval-only; vocals model plus residual accompaniment, one Wiener iteration).

Sample: n = 60 of the 279 DS-DEV songs of split v2, balanced over all KPI-G16 strata with `usn.corpus.balanced_draw`, seed `st1:20261204`. Per voice-merged reference notes (normal and golden) of the curated .txt.

## Reproduce (host, not usn-dev; ADR-0021)

```
# model files per models.yaml below $USN_MODEL_DIR/<dir>/ (the spleeter archive is unpacked there plus an empty .probe file)
V=<dir outside the repo>
uv venv --python 3.10 $V/spleeter && VIRTUAL_ENV=$V/spleeter uv pip install -r requirements-spleeter.txt
for m in htdemucs umxhq; do uv venv --python 3.11 $V/$m && VIRTUAL_ENV=$V/$m uv pip install -r requirements-$m.txt \
  --extra-index-url https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match; done
# from the repository root, through the owner's read-only corpus wrapper:
R="with-corpus uv run --project tools python experiments/DR-EX07-st1/st1.py"
$R rcsim st1-rcsim --venvs $V          # RC-SIM LC-0, 3 songs x 5 methods, waits for a quiet host
$R run st1-l1-dev60 --venvs $V         # DS-DEV sample; resumable; holds the RC-SIM host lock per song
$R report st1-l1-dev60 st1-rcsim
$R recompute st1-l1-dev60              # SP-K1 version 3 from the stored stems; reproduces oq28-30-kpi-versions §2.1 (VLI deviation < 0.01 dB)
D="with-corpus uv run --project tools python experiments/DR-EX07-st1/downstream.py"
$D run st1-l1-dev60 && $D report st1-l1-dev60
```

Per-song outputs (stems as FLAC, per-song rows) stay under `$USN_WORK_DIR/runs/`; nothing per-song is committed (M1-R1).
