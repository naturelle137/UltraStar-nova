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
| `dr_ex04.py` | harness: `selftest`, `gen`, `eval`, `at02`, `cpu` (see its docstring; under `usn-rcsim` the `cpu` result is also written to `cpu.json` in the run directory); pYIN (librosa, offline only) is called from here |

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
