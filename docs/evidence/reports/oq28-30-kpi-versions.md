---
id: oq28-30-kpi-versions
evidence: ML-E1 (recomputation from stored run outputs; no new measurement)
wp: #478 (M2-RP8; research and plan)
kpis: SP-K1 v2 → v3, SP-K3 v3 (kept), SP-K4 v2 → v3; metrics.md 0.12 → 0.13
tool: experiments/OQ28-30-kpi-versions (disposable, ADR-0022) + usn.metrics, usn.stats, st2.py reference loader
host: dev PC, host execution (M1-R2), CPU only, no timing claim
stamps: split v2 (manifest sha256 2e906d39…); gate list n/a; RC-DEV; runs st1-l1-dev60, st2-l1-dev, st3a-l1 (frozen rows under USN_WORK_DIR, produced at the commits of their reports); bootstrap seeds as the source reports (SP-K1 seed 1, SP-K4 seed 20261204); product commit n/a
data: DS-DEV only (M1-R5); corpus read-only through the owner wrapper; aggregates only, no lyrics, ids or per-song rows
---

# OQ-28, OQ-29, OQ-30: SP-K1, SP-K3, SP-K4 KPI versions

Aggregates: [oq28-30-kpi-versions.json](oq28-30-kpi-versions.json). Scripts: [experiments/OQ28-30-kpi-versions](../../../experiments/OQ28-30-kpi-versions/README.md). The numbers come from the stored per-song rows of [st1-l1](st1-l1.md), [st2-l1](st2-l1.md) and [st3a-l1](st3a-l1.md); the cto decisions are in [metrics.md](../../strategy/metrics.md) 0.13 (KPI-G43). No thresholds change except the SP-K1 F form; no judged L2 evidence exists yet, so ML-R5 holds.

## Zusammenfassung (Deutsch)

| OQ | Vorschlag (Researcher) und Entscheidung (cto) | Wirkung |
|---|---|---|
| OQ-28 (SP-K1) | **Neue KPI-Version 3.** VLI wird um die Pegeländerung der Begleitung außerhalb der Noten bereinigt (VLI-L = VLI − ΔL); F verlangt zusätzlich ΔL (Median) ≥ −3 dB. Baseline-Methode neu: `centre` (stärkerer Anker unter VLI-L; Unterschied zu `mask` nicht aufgelöst). | Stummschalten zählt nicht mehr als geringes Leck: alle drei vortrainierten Kandidaten schlagen beide klassischen Baselines auf 55 von 60 Songs. |
| OQ-29 (SP-K3) | **Version 3 bleibt**, keine Abdeckungsgrenze in SP-K3. Die Abdeckung prüft SP-K2 (Zeitanteil, F ≥ 0,90) auf denselben Noten; ML-C12 L2 braucht beide. Onset-Recall wird berichtet, ohne Grenze. | Ein Song mit wenigen exakten Noten besteht SP-K3, fällt aber bei SP-K2 durch (Prüfung unten). |
| OQ-30 (SP-K4) | **Neue KPI-Version 3.** Silbenanteil zählt nur Textsilben (Noten mit mindestens einem Buchstaben oder einer Ziffer); `~`-Fortsetzungen werden gezählt und gemeldet, nicht bewertet. Werte und Klasse H unverändert. | en 0,851 statt 0,831, de 0,928 statt 0,923; die einseitige Untergrenze für en liegt damit über F 0,80 (vorher darunter). Das bleibt eine L1-Beobachtung; entscheidend ist der L2-Lauf auf ganz DS-DEV. |

Offene Unsicherheiten: (1) Die −3 dB sind eine Hypothese bis zum Hörtest (OQ-10/OQ-20); jede Grenze von 2 bis 6 dB liefert auf der Stichprobe dieselben Urteile. (2) Alle Werte stammen aus den L1-Stichproben (60 Songs ST1, 59 ST2, 47 en/47 de ST3-A) und sind nicht gegen DS-HO bestätigt (KPI-G40). (3) Die Definitionsänderung von SP-K4 wurde aus Produktgründen (Klartext-Lyrics ohne `~`, SP-F6) entschieden, nicht wegen des Ergebnisses; sie hebt aber den englischen Wert über die Grenze und muss im L2-Lauf neu geprüft werden. (4) VM-08 hat keine fehlenden Noten eingespeist; eine Abdeckungsgrenze für SP-K3 ließe sich daraus nicht ableiten. (5) Die Kreisabhängigkeit ML-D12/ML-C11-L2-Kriterium „Downstream ≥ F“ bleibt (§5).

## 1. Method

Recomputation only; the new definitions are applied to the frozen rows.

- SP-K1: per-song `vli_db` and `off_note_level_db` of the 5 methods × 60 songs of `st1-l1-dev60` (the off-note level is computed by the run's harness with the guard ±0.1 s). Means with song-level bootstrap (2000 resamples, KPI-G08), paired by song, margin 0 (KPI-G07). Differences from the st1-l1 report in the last digit come from a re-seeded bootstrap of the same data; the report's values are quoted where they exist.
- SP-K3: frozen generated notes of `st2-l1-dev` (Spleeter stem, variants `voiced`, `base`; `mask` and mix as controls) against the corpus reference notes; `usn.metrics.sp_k3_song` (version 3 matching) gives per-song deviations and onset recall. A synthetic generator (every k-th reference note, exact) tests the guard.
- SP-K4: per-song `syllable_share` and `text_syllable_share` of `ctc/spleeter` in `st3a-l1` (en 47, de 47 songs); bootstrap seed 20261204.

## 2. OQ-28: SP-K1 (a) level independence

Researcher proposal: subtract the off-note level change (st1-l1 §7.1, first option), keep the median level of the accompaniment as a separate limit (second option) so that a method cannot be rewarded for removing the accompaniment partially.

### 2.1 Raw VLI against level-adjusted VLI-L (n = 60, dB, mean [95 % CI]; more negative = better)

| Method | VLI (v2) | ΔL, mean / median | VLI-L (v3) | VLI-L median | songs with ΔL < −3 dB |
|---|---|---|---|---|---|
| centre | −16.83 [−24.2, −11.0] | −11.77 / −8.18 | −5.05 [−9.5, −1.8] | −1.37 | 59 |
| mask | −18.16 [−25.9, −12.1] | −13.58 / −9.61 | −4.58 [−8.8, −1.4] | −0.83 | 60 |
| spleeter | −10.43 [−11.5, −9.5] | −0.46 / −0.33 | −9.98 [−11.0, −9.0] | −9.32 | 0 |
| htdemucs | −11.47 [−12.5, −10.6] | −0.58 / −0.38 | −10.90 [−11.8, −10.0] | −10.98 | 1 |
| umxhq | −13.76 [−15.0, −12.5] | −0.75 / −0.52 | −13.01 [−14.2, −11.8] | −12.83 | 1 |

### 2.2 Paired VLI-L differences (negative = first better; one-sided 95 % upper bound)

| Candidate − reference | mean [95 % CI] | upper bound | median | songs better |
|---|---|---|---|---|
| spleeter − centre | −4.92 [−8.5, −0.5] | −1.20 | −8.21 | 55 |
| spleeter − mask | −5.40 [−8.9, −1.1] | −1.69 | −8.39 | 55 |
| htdemucs − centre | −5.84 [−9.4, −1.4] | −2.21 | −9.13 | 55 |
| umxhq − centre | −7.96 [−11.6, −3.5] | −4.13 | −10.89 | 55 |
| centre − mask | −0.47 [−1.5, 0.2] | 0.14 | −0.58 | 41 |

### 2.3 Findings

- With VLI (version 2) no pretrained candidate beats a classical baseline; with VLI-L all three beat both on 55 of 60 songs, with the one-sided upper bound below 0 (rule form of KPI-G07). The 5 near-centred songs where the classical methods nearly silence the output (ΔL below −30 dB) decide the raw mean: without them Spleeter − `mask` is −9.45 dB on VLI-L, in the same direction.
- A gain `g` on the whole accompaniment shifts VLI and ΔL by the same `g` dB (both are ratios of salience or energy of the accompaniment to the mix, the mix terms unchanged), so VLI-L is invariant under gain. That is the property OQ-28 asks for; the known-answer test is `test_k1_level_adjusted_vli_ignores_gain_and_sees_leakage` in `tools/tests/test_metrics.py`.
- VLI-L still varies strongly on the muted songs (−14 to −74 dB for `mask`): the classical methods remove the centred vocal and also the centred accompaniment, and VLI-L measures that as selective leakage removal. The F form uses the mean paired difference against the baseline as before; the stricter baseline absorbs this.
- Baseline method: rule 1 of the DR-EX07 README (lower mean on the sample) now selects `centre` (−5.05 against −4.58 dB, median −1.37 against −0.83). The paired difference is not resolved (CI includes 0, 41 of 60 songs); the rule is applied as pre-registered, as the stricter anchor. Every pretrained candidate beats both baselines, so the choice does not change a verdict on this sample.
- ΔL limit −3 dB: pretrained candidates keep median ΔL ≥ −0.52 dB and at most 1 of 60 songs below −3 dB; classical methods lose 8–10 dB (median). Limits from 2 to 6 dB give identical verdicts (§2.1; JSON `level_loss_gt_3dB_songs`, `…6dB…`). The audible meaning is unknown until DS-LISTEN: class H, hypothesis.

### 2.4 Decision (cto, metrics.md 0.13): new KPI version

SP-K1 version 3: (a) VLI-L and ΔL as defined in the block; F = (1) VLI-L better than the `centre` baseline (paired, margin 0), (2) median ΔL ≥ −3 dB, (3) downstream SP-K2..K4 F as before; Q unchanged (OQ-10, listening). Baseline method `mask` → `centre`. The functions are in `usn.metrics`; harness integration and the full DS-DEV judgement are cut as WPs (§5).

## 3. OQ-29: SP-K3 note coverage

Researcher proposal considered: add onset recall (50 ms, `onset_recall` of `sp_k3_song`) as a per-song coverage condition (a song below ρ ranks above every limit, like a song without a matched note).

### 3.1 What the frozen ST2 rows show (n = 59 single-voice songs, SP-K3 version 3 matching)

| Source / variant | onset recall: mean / median / Q1–Q3 | matched notes ÷ reference notes (median) | SP-K3 (i) / (ii) median over songs (ms) | songs within F (i ≤ 36 ms and (ii) ≤ 25 ms) | of these with recall < 0.5 |
|---|---|---|---|---|---|
| Spleeter / voiced | 0.40 / 0.40 / 0.30–0.48 | 0.78 | 62.1 / 34.7 | 2 | 0 |
| Spleeter / base | 0.11 / 0.10 / 0.06–0.16 | 0.32 | 138 / 135 | 0 | 0 |
| mask / voiced | 0.24 / 0.24 / 0.17–0.29 | 0.62 | 5083 / 5083 | 0 | 0 |
| mix / voiced | 0.22 / 0.23 / 0.16–0.27 | 0.60 | 3293 / 3293 | 0 | 0 |

- The coverage gap named in st2-l1 §6 (`base`: 22 of 59 songs within 100 ms at recall 0.11) is an artefact of SP-K3 block version 1 matching (raw times, #425). With the current version no song of any variant passes the F form with recall below 0.5. Candidate recall conditions ρ = 0.3, 0.5, 0.7, 0.8 change no verdict on these rows (all variants already fail F; JSON `rho…`).
- The two songs that pass SP-K3 F have onset recall 0.64 and 0.57 and SP-K2 match 0.75 and 0.80.

### 3.2 Guard check: SP-K2 already covers coverage

SP-K2 match is the share of reference voiced-note time covered by a pitch-correct generated note (F ≥ 0.90). A generator that emits every k-th reference note exactly, the case OQ-29 is about, has SP-K3 (i) = (ii) = 0 ms and:

| k | SP-K3 (i), (ii) median | onset recall (median) | SP-K2 match (macro) | SP-K2 F ≥ 0.90 |
|---|---|---|---|---|
| 1 | 0 / 0 ms | 1.00 | 1.000 | yes |
| 2 | 0 / 0 ms | 0.50 | 0.499 | no |
| 4 | 0 / 0 ms | 0.25 | 0.252 | no |
| 10 | 0 / 0 ms | 0.10 | 0.103 | no |

SP-K2 match tracks onset recall for such a generator, so SP-K2 F ≥ 0.90 already demands near-full coverage. ML-C12 L2 requires SP-K2 and SP-K3 F together on the same notes ([maturity-levels.md](../../strategy/maturity-levels.md) §4 ML-C12 L2). A recall limit inside SP-K3 would repeat SP-K2 without a derivation: VM-08 injected pitch errors, onset jitter, offsets and syllable shifts, no deleted notes ([vm-08-sensitivity-v1](vm-08-sensitivity-v1.md) §1), so no value of ρ has a basis; deriving one is an optional VM-08 extension, not a gate.

### 3.3 Decision (cto): keep version 3

SP-K3 stays at version 3. The block states that coverage is judged by SP-K2 on the same notes and that onset recall is reported without a limit. The F/Q values stay (VM-10). Re-open if SP-K2 is ever judged on a different note set than SP-K3 (for example SP-K3 on a coverage-repaired subset), or if a VM-08 run with deleted notes shows SP-K6.S loss that SP-K2 does not predict.

## 4. OQ-30: SP-K4 text syllables only

Researcher proposal: count only reference syllables that carry lyric text. Evidence: placed by rule, continuation notes hit 0.51 (en) and 0.58 (de) against 0.86 / 0.94 for text syllables ([st3a-l1](st3a-l1.md) §3.2); they are 6.5 % (en) and 1.7 % (de) of all reference syllables; plain lyrics have none ([st3a-iter2](st3a-iter2.md) §3.2–3.4, plain variant loses −0.076 en against −0.050 on text syllables).

### 4.1 CTC on the Spleeter stem, syllable share per song, mean [95 % CI] (one-sided 95 % lower bound; songs ≥ 0.80)

| Language | n | all notes (v2) | text syllables only (v3) | mean difference | songs changing side of 0.80 |
|---|---|---|---|---|---|
| en | 47 | 0.831 [0.783, 0.868] (0.793; 33) | 0.851 [0.804, 0.887] (0.814; 39) | +0.020 | 6 |
| de | 47 | 0.923 [0.890, 0.950] (0.895; 43) | 0.928 [0.896, 0.955] (0.901; 43) | +0.005 | 0 |

### 4.2 Findings

- The change removes a part of the denominator that no text-based method can place except by rule and that the product does not display as text. It is the product-relevant quantity for SP-F6 plain lyrics.
- Effect on the L1 values is small (+0.020 en, +0.005 de) but changes the reading for English: the one-sided lower bound moves from 0.793 to 0.814, above F 0.80. This is not the reason for the decision (the definitional reason stands without it) and it is not an L2 judgement: the sample is 47 of 216 English DS-DEV songs.
- Line share is unchanged (line starts over all notes); the line start of a line whose first note is a continuation note is rare and stays counted.

### 4.3 Decision (cto, metrics.md 0.13): new KPI version

SP-K4 version 3: syllable share over text syllables (letter or digit in the syllable text); the count of notes not counted is reported per language; F/Q values and class H unchanged and still provisional. `usn.metrics.sp_k4_song` counts text syllables since this change; `n_uncounted` is reported.

## 5. Gates of M2-C14 after the decisions

| Gate | State | Consequence |
|---|---|---|
| OQ-28, OQ-29, OQ-30 | answered here | KPI versions on `main` before any judged run (ML-R5) once this PR merges |
| ML-D12, ML-D13 (ML-C12/C13 L2 need ML-C11 L2) | **open**: ML-C11 L2 is not credited; its criteria include licence admission, the selection ADR and downstream F, which today is far from met (SP-K2 match 0.67 against F 0.90, [st2-l1](st2-l1.md)) | DR-M02 and DR-M03 L2 parts stay coarse |
| Admission of the aligner weights (GOV-DR11) | **open**: en LibriSpeech/CC BY 4.0 read; German model: BABEL terms not read (st3a-l1 §6); Spleeter weights terms implicit (f3-shortlist U2) | DR-M03 L2 and ML-C11 L2 admission stay open; the DR-M01 WP prepares the register rows |
| Spec cycle | ML-D12 needs ML-C11 L2 for ML-C12 L2, while ML-C11 L2 lists "downstream ≥ F with this stem" as a criterion | the SP-K1 part of ML-C11 L2 can be judged now; credit needs the joint L2 evidence of C11..C13; ordering decision before the C12/C13 L2 cut |

Cut: harness integration of SP-K1 v3 and SP-K4 v3 (implement; the functions are in `usn.metrics` since this change) and the SP-K1 v3 judgement on full DS-DEV with the ST1 selection proposal (research). Not cut: DR-M02 and DR-M03 L2 parts, DR-M04 L2 (OQ-13).

## 6. Residual bias (R-07) and limits

- DS-DEV only, one owner's corpus, English-heavy; per-song rows come from L1 samples chosen for run time, not for results (as the source reports).
- VLI-L is defined on the notated reference pitch and `.txt` timing errors compress it (st1-l1 §6); ΔL depends on how many off-note samples exist (songs without long gaps give a weak estimate).
- Several definitions were compared on data seen before (selection effect, KPI-G40); only a held-out run confirms. The decisions here fix definitions, not thresholds, except the −3 dB hypothesis.
- Evidence reports st1-l1, st2-l1, st3a-l1 and exit-M1 still name OQ-28..OQ-30 as open: they are records of their runs and are not edited.
