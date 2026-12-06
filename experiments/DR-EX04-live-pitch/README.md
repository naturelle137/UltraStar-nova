<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX04 part 1: classical live-pitch methods on DS-SYN (WP-M1-43)

Disposable spike (ADR-0022): not imported by product or tools. Results: [docs/evidence/reports/dr-ex04-part1.md](../../docs/evidence/reports/dr-ex04-part1.md).

| Field | Content |
|---|---|
| served capability | TL-P1/TL-P2 + BZ-14, BZ-16 |
| hypothesis | DR-EX04: a classical f0 method meets TL-K4.S F (RPA ≥ 0.98 synthetic, `[HYPOTHESIS]` metrics.md) with acceptable feedback latency and a small CPU share in RC-SIM; neural models are needed only if the classical family misses F |
| metric | TL-K4.S (RPA at 50 cents with CI; octave errors, voicing recall/false alarm separate), TL-K3.S, KPI-01.FB (detector part), CPU share in RC-SIM LC-1 |
| decision rule | candidate ranking for part 2 (M2, DS-REC-R + ADR); F applies at ML-C2 L2 |
| timebox | 1 research job (size S); at most one extension by the cto (ADR-0013) |
| stop | two iterations below noise, or CPU share prevents LC-1 F → next candidate (small neural f0) |
| fallback | coarser pitch classes (ML-F2 fallback) |

## Contents

| Path | Purpose |
|---|---|
| `detectors.py` | numpy estimators ACF, YIN, MPM (own code, EUPL-1.2) with one per-window path for offline (centred windows, non-causal) and streaming (ring buffer fed in 10 ms blocks, arrival-time stamps); parameters fixed a priori from the papers |
| `part2.py`, `bench.rs` | part 2 (below): AT-02 capture with the product, evaluation, native CPU workload |
| `dr_ex04.py` | harness: `selftest`, `gen`, `eval`, `at02`, `cpu`, `p2-*` (see its docstring; under `usn-rcsim` the `cpu` result is also written to `cpu.json` in the run directory); pYIN (librosa, offline only) is called from here |

## Reproduce (host, not usn-dev; ADR-0021)

```
export USN_WORK_DIR=...                       # outside the repo
uv run --project tools usn-fixtures generate --set ds-fix-txt --seed 1 --out $USN_WORK_DIR/fixtxt
R="uv run --project tools --with numpy==2.3.4 --with librosa==1.0.1 python experiments/DR-EX04-live-pitch/dr_ex04.py"
$R selftest                                   # known-answer checks
$R gen                                        # DS-SYN: 11 songs x 7 conditions -> $USN_WORK_DIR/dr-ex04
$R eval --run-id RUN                          # offline + streaming metrics -> runs/RUN/eval.json
$R at02 --run-id RUN2                         # streaming through the AT-02 virtual microphone
uv run --project tools usn-rcsim run --lc LC-1 --run-id RUN3 -- $R cpu --method yin --audio-s 120
```

Songs: the synthetic DS-FIX `.txt` files (no corpus, M1-R1 not needed), single-voice, distinct note sequences. Conditions: harmonic and pure timbre, ±80 cent vibrato, one octave down/up, white noise at 20 and 10 dB SNR. Reference f0 per 10 ms frame is the synthesiser's exact instantaneous f0. Numpy 2.3.4 and librosa 1.0.1 are supplied per call (not in `uv.lock`); aubio 0.4.9 did not build (see report §Limits).

# DR-EX04 part 2: DS-SYN and DS-REC-R v1 (WP-M2-21)

Sections P2.1–P2.5 are the pre-registration: committed before any method is scored on DS-REC-R. Results: [docs/evidence/reports/dr-ex04-part2.md](../../docs/evidence/reports/dr-ex04-part2.md).

## P2.1 ADR-0013 fields

| Field | Content |
|---|---|
| served capability | TL-P1/TL-P2 + BZ-14, BZ-16 (ML-C2) |
| hypothesis | DR-EX04: a classical method meets TL-K4.S F on DS-SYN and DS-REC-R v1 with acceptable feedback latency and a small CPU share in RC-SIM LC-1 |
| metric | TL-K4.S (judged); TL-K3.S, KPI-01.FB detector part, algorithmic delay, CPU share (reported) |
| decision rule | P2.4 |
| timebox | 1 research job (size S); at most one extension by the cto |
| stop | ADR-0013 stop criteria; CPU share prevents LC-1 F → next candidate. Value `[PROPOSAL]` (metrics.md has no CPU F for pitch): wall share in RC-SIM LC-1 above 25 % of one core |
| fallback | keep the walking-skeleton method (DR-AD02 interim); coarser pitch classes (ML-F2 fallback) |

## P2.2 Methods and parameters (fixed before scoring)

| ID | Method | Parameters | Role |
|---|---|---|---|
| `usn-pitch` | walking skeleton (DR-N18), `product/core/crates/pitch`, 50 frames/s, delay 20 ms, product onset rule | as committed in the crate; no change | live candidate; scored from the product per-frame pitch log |
| `yin`, `mpm`, `acf` | part 1 prototypes (`detectors.py`, unchanged), streaming, W/2 = 21.33 ms compensated, part 1 onset rule | `detectors.PARAMS` as in part 1 | live candidates |
| `pyin` | librosa 1.0.1, offline, as part 1 | as part 1 | reported only: non-causal, never ranked or named |
| tuned variants | `yin` with `voiced_max` 0.3 and 0.5; `mpm` with `voiced_min` 0.6 and 0.4 | chosen on DS-REC-R itself | reported separately as **selection-biased**; never ranked, never named, no F verdict |
| neural (only if triggered) | SwiftF0 (F3S-01 rank 2, eval-only), upstream defaults, no tuning | upstream package | trigger: no live candidate meets TL-K4.S F on DS-REC-R (primary reading) |

## P2.3 Data, injection, frame treatment

| Topic | Rule |
|---|---|
| DS-SYN | the part 1 set (`gen`: 11 songs × 7 conditions). **Judged condition: `clean-pure`** (metrics.md TL-K4.S: pure tone sequences with exact f0, incl. vibrato). Other conditions reported. For injection each segment is peak-normalised to 0.5, preceded by 0.5 s silence, padded to a multiple of 960 samples; one WAV per condition |
| DS-REC-R v1 | 15 takes, WAVs unchanged, each manifest checked with `usn.replay.validate`; reference = `usn-reftrack` truth. Absolute pitch as sung (no octave folding in RPA) |
| Injection | AT-02: private null sink; the product records from it and writes `--usn-pitch-log` while playing a silent synthetic song; a recorder stores the same monitor |
| `usn-pitch` alignment | product frames are mapped to WAV time by the capture sample offset of WAV sample 0, found by matching the product's own frames against the native `usn-pitch` run on the WAV (`p2-capture`). No reference truth enters the alignment. Latency compensation 0 (frames are stamped at the window centre) |
| Prototype alignment | the stored AT-02 capture is cut at the offset of maximum cross-correlation with the WAV (rule of `usn.replay`) and fed to the prototype afterwards. **Deviation** from the TL-K4.S procedure (no product per-frame log): prototype values are marked **diagnostic** |
| Capture check | per stimulus: gain and residual of the aligned capture against the WAV; quantum blocks (1024) with residual RMS > 0.03 counted; a stimulus with any such block is repeated (all attempts counted) |
| Note edges, primary (judged, **A**) | the metric as written: every reference frame of the truth file, none excluded. Reference frames on generator silence (ds-rec-r-v1.md F2) count against a silent method |
| Note edges, sensitivity (**B**) | truth-independent trim: reference frames less than 40 ms from the first or last frame of their reference voiced run (run = frames at most 15 ms apart) are excluded. Reported, never judged |
| Generator truth (**C**) | diagnostic against the synthesiser f0 (all 10 ms frames, unvoiced where f0 = 0): RPA, voicing false alarm (undefined against the reference, which lists voiced frames only) |
| Reference onsets (ds-rec-r-v1.md §4, F5) | TL-K3.S uses the reference onsets as they are (reported, not judged at L2); onset precision against them is not a method property alone. Diagnostic: the same against generator note onsets |
| Aggregation | KPI-G08: per-song value (DS-REC-R: mean of the song's three takes), macro over songs, song-level bootstrap 95 % CI. DS-REC-R has 5 songs |
| KPI-01.FB detector part | as part 1 §3.5: direct streaming on DS-SYN `clean-harm`, arrival = end of the analysis window; no transport, no render path |
| CPU share | `usn-pitch` native (release): `bench.rs`, 10 ms blocks over 120 s of DS-SYN `clean-harm`, CPU time and wall time of the detection loop, three hygiene-valid RC-SIM LC-1 runs plus a no-op loop. Prototypes: part 1 §5 values reused (code unchanged), marked prototype values |

## P2.4 Decision rules

| Step | Rule |
|---|---|
| F per data set | TL-K4.S F as in metrics.md, judged on the point estimate (KPI-G06): RPA ≥ 0.98 on DS-SYN `clean-pure`, RPA ≥ 0.90 on DS-REC-R (reading A). A method **qualifies** iff both pass |
| Ranking 1 | paired difference of DS-REC-R RPA (A) per recording (KPI-G07, margin 0, seeded bootstrap, two-sided 95 %): X ranks above Y iff the interval of X − Y lies above 0 for the 15 recordings **and** for the 5 per-song means (recordings of one song are not independent) |
| Ranking 2 | if not established: lower octave-error share (same paired rule), then lower algorithmic delay, then lower CPU share (native and prototype CPU values are not comparable: this step is skipped between them) |
| ADR draft | names the highest-ranked qualifying live candidate; if none qualifies it states that none qualifies and keeps the DR-AD02 interim |

## P2.5 Reproduce (host)

```
export USN_WORK_DIR=...
R="uv run --project tools --with numpy==2.3.4 --with librosa==1.0.1 python experiments/DR-EX04-live-pitch/dr_ex04.py"
product/build.sh --release && cargo build --release --manifest-path product/Cargo.toml -p usn-pitch   # cargo: usn-dev
$R selftest && $R gen
$R p2-capture --run-id CAP          # AT-02 + product, about 65 min of real time
$R p2-eval --run-id EVAL --capture CAP
$R p2-bench --out $USN_WORK_DIR/dr-ex04/bench                                  # build bench.rs (cargo host: usn-dev)
uv run --project tools usn-rcsim run --lc LC-1 --run-id CPU -- $USN_WORK_DIR/dr-ex04/bench/bench $USN_WORK_DIR/dr-ex04/bench/in.wav detect
$R p2-report --eval EVAL --cpu CPU... --out docs/evidence/reports/dr-ex04-part2.json
```
