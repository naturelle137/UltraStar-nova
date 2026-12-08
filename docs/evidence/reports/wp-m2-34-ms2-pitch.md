---
id: wp-m2-34-ms2-pitch
wp: WP-M2-34 MS2
status: final
---

# Product pitch quality: MS2

## Kurzfassung

Die Produkt-Baseline erreicht auf zwölf vorab gezogenen DS-DEV-Songs SP-K2 0,6125 bei
36,75 % Oktavfehlern. Die Phrasen-Oktavkorrektur senkt diese nur um 0,77 Prozentpunkte
auf 35,98 %; SP-K2 bleibt gleich. Die Mindestwirkung von 5 Prozentpunkten beziehungsweise
+0,03 wird verfehlt. Empfehlung: Korrektur verwerfen, unveränderte Produktkette behalten,
Strang gemäß Auftrag stoppen. Die kleine Entwicklungsstichprobe erlaubt keine Aussage
zur allgemeinen Spielqualität oder zu zurückgehaltenen Songs.

## Protocol (fixed before scoring)

Served capability: audio-only song preparation, TL-P4/TL-P2, BZ-11/BZ-16.
Authority: issue [#517](https://github.com/naturelle137/UltraStar-nova/issues/517)
MS2 order; GOV-DR16/17. No maturity credit, milestone exit or release claim.

- Baseline: actual `python -m usn_prep`, original audio decoded to stereo 44.1 kHz PCM;
  verified Spleeter ONNX separation, default `usn.contour`, product lyrics/pair/assembly;
  measure exported `song.txt` against the DS-DEV chart with `usn.metrics.sp_k2_song`.
- Sample: 12 single-voice songs from the existing ST1 DS-DEV sample, fixed `strandrun.draw`
  seed 20261205; intersect `split-v2.json` dev_ids, subtract ho_ids before opening any song.
  This bounded product sample is selected without inspecting outcomes. No held-out run.
- RC-DEV, host, CPU only, owner `with-corpus` wrapper. No runtime/resource claim.
  Per-song outputs stay under `USN_WORK_DIR`; source and manifest hashes checked.
- First hypothesis: duration-weighted phrase register correction reduces octave errors.
  Split phrases at gaps >= 0.6 s; anchor each phrase on its duration-weighted median pitch;
  move notes at least 9 semitones from the anchor by one octave only when closer to it.
  No reference pitch, chart lines, artist/gender labels or chart lyrics enter correction.
- Before **every** iteration: minimum effect versus the last kept chain, same 12 songs,
  mean paired SP-K2 match +0.03 OR octave-error share -0.05 (5 percentage points).
  First miss stops the entire strand, including further parameter searches.
- If correction passes: next `+med+onset` from DR-EX08; if that passes: compare admissible
  f0 estimators. Never run later iterations after a miss. Record unrun alternatives.
- Timebox: this research job; fallback: unchanged last kept product chain (ADR-0013).
  Report mean song shares, paired differences and uncertainty; these are development
  point estimates, not held-out acceptance or SP-K6 evidence.

## Results

### Baseline

Run `wp-m2-34-ms2-baseline`, commit `7698df83eb34ebe67baf74bda86e06f576016c2e`.
Command (repository root, through the owner wrapper):

```sh
/var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus uv run --project product/prep python product/prep/evaluate.py wp-m2-34-ms2-baseline --n 12 --workers 2
```

| Export metric (SP-K2 v3, tolerance ±1 semitone) | Mean song share | 95% song-bootstrap CI |
|---|---|---|
| Match (octave folded) | 0.612514459 | [0.544938268, 0.673494432] |
| Octave error | 0.367505263 | [0.210200771, 0.506729140] |
| Exact semitone (diagnostic) | 0.194527374 | [0.069471504, 0.336203772] |

12/12 exports; 12/12 Spleeter ONNX, no separation fallback; no missing or undefined shares.
Bootstrap: `usn.metrics` seed 1, 2000 song resamples. Split-v2 manifest SHA-256
`2e906d39e336cb9b6867ac07df9d1c9f8075b927f3bebe198e85407cffbb4caa`.
Spleeter ONNX SHA-256 `5e37dba9d1051f50d5259c6fb82c16f79579b0ad4176c26b513fdbb3fdf2179c`.

Frozen song IDs (same order for every iteration):

```text
11a6e57e389ae93f149c36f7e3e3552c9c9699eb27d0a822aef561fe97f1cb4a
128a2ac64205293ce54af69d405e485020fe179e29bed185dfd379a4a595f17a
12f670dbfd56958f68a8d0af0024c77895d94e2fb345cf255dab0df4613e5799
2209ba8ef24dd510a9ccdcaddc5499b5efaa910157c1a4186d74555ffdaa93f7
7a4e47aae21a422e4fa4174632954e90c767dd884f2cce3dfa5611184d6e87a5
b53524b5567de1c8524cb0558398cac1cc8c1f9d1e3847d935bf32e848e09d0d
d86b54376335171677fb15d484e50b5238127fd57832ff17d563e6f645225757
dd2240fd9ee8c6bb5cd78d8aaecf6bf29d6b0060c9a4e284afc885210ca31f91
e4543d4fd02d67fb2655c7b475df22a21f00c40d64d10d590e3612813f182169
e6492b0f09538447f7f08cf7b8e1320eef3de4769968adaeedd375a83b0729ea
e74e85e4c824b61437f27f9096b0a2add3467a996b9789bbeed2335ecec03de0
e91734cdfbad80b877485ab140e68806b17e2dcdac25ff1ac21c6169e4400915
```

### Iteration 1: phrase register

Minimum fixed before the run: match +0.03 OR octave-error share -0.05, paired on the frozen
12 songs. Candidate committed as `e6e9e1bb39a746edcdbd4a9975fabc1311726439` before starting
`wp-m2-34-ms2-register`. Three correction tests plus the sampler/report tests passed.

```sh
/var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus uv run --project product/prep python product/prep/evaluate.py wp-m2-34-ms2-register --n 12 --workers 2
```

| Metric | Baseline | Candidate | Paired candidate minus baseline [95% CI] | Minimum | Result |
|---|---|---|---|---|---|
| SP-K2 match | 0.612514459 | 0.612514459 | 0.000000000 [0, 0] | >= +0.03 | miss |
| Octave error | 0.367505263 | 0.359787722 | -0.007717541 [-0.022381120, +0.004635163] | <= -0.05 | miss |
| Exact semitone (diagnostic) | 0.194527374 | 0.201052560 | +0.006525186 [-0.002544399, +0.017448706] | none | no claim |

12/12 exports, 12/12 Spleeter ONNX, zero undefined shares. Paired bootstrap uses the same
12 song units, 2000 resamples, seed 1. Octave-error reduction = **0.771754 percentage points**;
95% CI for candidate-minus-baseline = [-2.238112, +0.463516] percentage points.
All 5606 exported notes have identical onset/offset times and pitch classes across runs;
663 change octave. This explains the unchanged folded match and rules out a timing or
pitch-class change as the source of the measured difference.

**Stop:** first iteration below both minimum effects. No parameter tuning, second correction,
`+med+onset` run or f0-estimator comparison was performed after this miss. No iteration is
kept. The worker and pipeline version are restored to MS1; the rejected implementation
and its tests remain reproducible at the candidate commit, not in the active product.

| Unrun alternative | Disposition |
|---|---|
| DR-EX08 `+med+onset` | Not run under the mandatory stop rule; no transferred product gain claimed. |
| Classical Praat / WORLD Harvest comparison | Not run under the stop rule; no new library or product admission. |
| SwiftF0 or other unadmitted pretrained weights | Outside the admissible product comparison; no use or admission. |

## Reproduction and retained evidence

Run roots: `$USN_WORK_DIR/runs/wp-m2-34-ms2-baseline/` and
`$USN_WORK_DIR/runs/wp-m2-34-ms2-register/`. Each contains `manifest.json` (start commit,
UTC creation and command), `summary.json`, and per-ID product exports, events, stderr and
`metrics.json`. The register run also holds `comparison.json` and `invariants.json`.
No per-song text, audio, corpus paths or weights are committed.
Source snapshots are retained by tags `evidence/wp-m2-34-ms2-baseline` and
`evidence/wp-m2-34-ms2-register`, including across a rebase onto merged MS1.

Recompute aggregates and the paired decision from stored per-song metrics with the final
harness (no corpus file is opened by report mode):

```sh
/var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus uv run --project product/prep python product/prep/evaluate.py wp-m2-34-ms2-baseline --report
/var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus uv run --project product/prep python product/prep/evaluate.py wp-m2-34-ms2-register --report --against wp-m2-34-ms2-baseline
```

To regenerate audio-derived measurements, use separate checkouts at the two measured commits,
run their recorded commands with fresh run names, and the final harness for paired reporting.
Do not rerun both chains from the restored product head: that would compare MS1 with itself.

Validation: full `scripts/check.sh` is in progress; the RC-SIM host tests currently await the
host-wide measurement lock. The report harness tests and correction-specific tests pass.


## Limits and recommendations

- This is a fixed 12-song development draw from the existing ST1 eligibility set, not the
  entire DS-DEV population and not a new stratified corpus draw. Selection does not depend
  on pitch outcomes. The sample and bootstrap uncertainty limit generalisation.
- Ground truth is the owner-provided chart. Its octave convention can differ from the
  recording's sung register; this experiment does not resolve that ambiguity. No independent
  listening labels or chart-to-chart ceiling were collected.
- SP-K2 match is pitched reference-time coverage within ±1 semitone after octave folding;
  octave error is coverage with the right folded class but a raw deviation >1 semitone.
  `1 - match` also contains missing coverage, so it is not a pure pitch-class error rate.
- The comparison uses the unshifted exported notes, including product pairing and grid
  effects. No reference timing or lyrics are fed into preparation. Original embedded tags
  or sidecar LRC files remain valid product inputs; the reference chart is evaluation-only.
- Input WAVs are decoded with ffmpeg to the worker's stereo 44.1 kHz PCM contract. The
  game's decoder and playback UI are outside this harness; decoder alignment equivalence
  is not measured.
- Shared-host RC-DEV accuracy run, CPU only. No NUC performance, runtime budget, held-out
  acceptance, SP-K6 singing score, maturity or release claim follows from these values.
- The minimum is a paired point-estimate rule fixed by the order, not a significance test.
  Confidence intervals describe uncertainty; they do not relax the minimum or justify
  trying new parameters after a miss.

## Primary sources and applicability

- [librosa 0.11 pYIN API](https://librosa.org/doc/0.11.0/generated/librosa.pyin.html):
  pYIN estimates f0 candidates and probabilities, then uses Viterbi decoding for pitch and
  voicing. This is the pinned product estimator. Existing sequence decoding does not prove
  that an additional phrase-register rule improves exported notes; that needs the paired run.
- [Spleeter upstream usage](https://github.com/deezer/spleeter/wiki/2.-Getting-started):
  the two-stem configuration separates vocals and accompaniment. The measured implementation
  is the product's pinned ONNX export and numpy frontend, not a reused research stem.
- [Praat pitch-analysis FAQ](https://www.fon.hum.uva.nl/praat/manual/FAQ__Pitch_analysis.html):
  documents failures involving pitch floor, fast movement, noise and voicing decisions;
  lowering thresholds can introduce false voicing. It supports explicit voicing/error checks,
  not a claim that Praat is better on these songs.
- [WORLD upstream](https://github.com/mmorise/World): WORLD estimates f0 and includes Harvest;
  upstream identifies its modified BSD licence. Project admission remains governed by the
  [third-party register](../../legal/third-party.md), not by an upstream quality claim.

Sources checked 2026-12-07 UTC. No model or library is added by this experiment.
