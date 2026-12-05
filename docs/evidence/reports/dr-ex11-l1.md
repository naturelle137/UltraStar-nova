---
id: dr-ex11-l1
evidence: ML-E1 (scripted run) + ML-E2 (DS-DEV songs, RC-DEV)
wp: WP-M2-20 (DR-N17, DR-EX11 L1 part)
kpis: SP-K1 (a) VLI as equivalence measure, stamped v1 with metrics.md 0.10 at run time (version 2 of metrics.md 0.11 names the baseline method; procedure (a) unchanged); no threshold judged; RC-DEV time and peak RSS diagnostic (no SP-K8 or SP-K9 judgement)
tool: experiments/DR-EX11-runtime (spike, ADR-0022) + experiments/DR-EX07-st1 (framework worker, sample) + usn.metrics, usn.gt, usn.corpus, usn.rcsim (host lock only)
host: dev PC (i9-10900K, 20 CPUs, 32 GB, kernel 7.3.5), host execution (ADR-0021), CPU only, shared host (load per timing cell in §4), FFmpeg 9.0.2; CPython 3.11 environments; tools CPython 3.13
stamps: split v2 (manifest sha256 2e906d39…); gate list n/a; RC-DEV; RC-SIM and LC n/a; run ids ex11-l1b (reported; commit cfe6bf5) and ex11-l1 (first run; commit 069caf3, equivalence rule committed there before scoring); onnxruntime 1.32.0, opset 17, torch 2.5.1; model hashes experiments/DR-EX07-st1/models.yaml and experiments/DR-EX11-runtime/models.yaml; seed 20261205 (song draw, frame bootstrap)
data: DS-DEV only (M1-R5); corpus read-only through the owner wrapper
---

# DR-EX11 L1: pretrained ST1 models on an ONNX-class CPU runtime (WP-M2-20)

Aggregates: [dr-ex11-l1.json](dr-ex11-l1.json). Stems and per-song rows: `$USN_WORK_DIR/runs/ex11-l1b/` and `ex11-l1/`; exports: `$USN_MODEL_DIR/ex11-onnx/`. Rules: [experiment README](../../../experiments/DR-EX11-runtime/README.md#decision-rules-equivalence).

## 1. Verdict

| Question | Result |
|---|---|
| ML-C20 L1 | **Proposed: met.** htdemucs and umxhq run end to end on CPU through ONNX Runtime and pass the spot check. Both are **eval-only** (ADR-0023): never in CI, git or the product; the proposal shows the runtime path, not a product model. Credit applies with the merge (GOV-V2). |
| DR-EX11 L1 hypothesis (>= 1 of 2 exports and is equivalent) | Supported: 2 of 2. |
| Equivalence htdemucs | 5 of 5 songs within the framework CI: equivalent. |
| Equivalence umxhq | 5 of 5 songs within: equivalent. Requires the Wiener filter in float64 (§3.2); the framework run itself is defective on one near-mono song. |
| ADR-0013 record | First iteration, no stop criterion met. No runtime choice (DR-AD06); no iGPU path and no RC-SIM run (ML-C20 L2 scope). |

## 2. Export notes

Runtime: [ONNX Runtime](https://github.com/microsoft/onnxruntime) 1.32.0, `CPUExecutionProvider` only. Exporter: TorchScript-based `torch.onnx.export` of torch 2.5.1, opset 17. The runtime environment holds numpy and onnxruntime; **no step needs the model framework**. Decode and FLAC encoding use host FFmpeg as in DR-EX07. Re-exporting produced identical file hashes on this host.

| Item | htdemucs | umxhq (vocals) |
|---|---|---|
| exported file | 185 MB | 36 MB |
| in the graph | hybrid network: (mixture segment, its spectrogram) → (spectrogram estimate, time-branch estimate); fixed 7.8 s segment | vocals spectrogram model: magnitude → magnitude; free frame count |
| outside, in numpy | input normalisation, STFT, iSTFT, segment overlap-add (`demucs_np.py`, `dsp.py`) | STFT, one-iteration multichannel Wiener filter with residual, iSTFT (`openunmix_np.py`, `dsp.py`) |
| export changes needed | the four spectral methods of `HTDemucs` replaced by graph inputs and outputs (complex tensors kept out of the graph; an export of the unchanged `forward` was not attempted); fused attention fast path disabled | model scripted instead of traced; numpy integer layer sizes cast to `int` |
| failures met on the way | none | traced export: inference at another length failed (`Reshape_1`: input shape {991,512}, requested {100,1,512}); scripted export before the cast: `TypeError`, `numpy.int64` not a valid constant in `Linear.in_features` |
| runtime settings | CPU memory arena and memory pattern off (one segment of random input: peak process RSS 5.0 GB with defaults, 2.5 GB with both off) | same |

Parity on 23 s of synthetic audio (before any corpus scoring): largest 16-bit sample difference to the framework stems 4 LSB (htdemucs), 1 LSB (umxhq).

## 3. Equivalence

Rule: per song, SP-K1 (a) VLI of the runtime accompaniment within the 95 % bootstrap CI of the median over the reference-note frames of the framework run; 5 songs drawn from the WP-M1-47 sample; 8 threads.

### 3.1 Reported run `ex11-l1b`

| Model | within CI | runtime − framework VLI per song (dB), min / median / max | CI width (dB), min / median / max | stem SNR runtime vs framework (dB), min / median |
|---|---|---|---|---|
| htdemucs | 5/5 | −0.0004 / −0.0002 / 0.0019 | 0.98 / 1.18 / 1.74 | 80.6 / 83.5 |
| umxhq | 5/5 | −0.0003 / −0.0000 / 0.0000 | 1.33 / 1.51 / 1.83 | 20.9 / 89.6 |

Framework VLI of the five songs: htdemucs −15.4 to −4.7 dB, umxhq −21.4 to −5.8 dB; 1162 to 2584 reference-note frames per song. Stem SNR and sample differences are diagnostics (mono mixdown of the accompaniment).

### 3.2 umxhq: float32 Wiener filter on near-mono audio

One of the five songs is close to mono (mix power 47 dB above the left−right power). There the 2×2 mixture covariance of the Wiener filter is close to singular.

| Observation | Value |
|---|---|
| First run `ex11-l1` (port in float32, as upstream) | spot check 5/5 within for both models; on this song the runtime accompaniment is grossly wrong: SNR 7.5 dB against the framework stem, 35 468 clipped samples (framework: 0), VLI difference only −0.014 dB |
| Framework (torch float32) on this song, STFT domain | NaN in 9 time-frequency bins (9 of 8137 frames); accompaniment relative error 0.045 against torch float64 outside the NaN bins (vocals 0.0005) |
| Framework stem on this song | 6 gaps of exact zeros under audible mix, 0.65 s in total, in both stems (NaN samples become 0 in the 16-bit encoding) |
| numpy port in float64 | no NaN; relative error against torch float64 2.5e-8 (both stems) |
| Change after the first run | the port computes the filter in float64; the runtime worker fails on non-finite samples; rule unchanged, whole spot check repeated (`ex11-l1b`) |
| Remaining difference on this song (stem SNR 20.9 dB) | the runtime follows float64; the framework stem carries its gaps and float32 error |

Consequences:
- **SP-K1 (a) and this CI rule do not detect gross stem defects.** The CI is about 1 to 2 dB wide, and the median over frames ignores short gaps and errors away from the reference pitches. A runtime admission (DR-AD06, ML-C20 L2) needs a sample- or spectrum-level criterion in addition. [PROPOSAL]
- "Equivalent" for umxhq means within the rule; on near-mono input the runtime stem is closer to the float64 result than the framework stem is.
- DR-EX07 L1 ([st1-l1](st1-l1.md)) scored umxhq with the float32 framework worker; how many of its 60 songs carry such gaps was not measured. umxhq is eval-only and not the selected stem source. Reproduce: `ex11.py diag`.

## 4. RC-DEV cost (diagnostic)

One song (235 s, median duration of the five), 3 repetitions per cell in interleaved order, run `ex11-l1b`; 48 of 48 runs succeeded. Median (min–max). "CPU/wall" = user + system time of the worker and its FFmpeg children per wall second. "Host busy" = share of all CPUs busy in the 5 s before the run; 1-minute load from the same moment.

| Model | impl. | thread cap | wall s | RTF | peak RSS MiB | CPU/wall | host busy % | load1 |
|---|---|---|---|---|---|---|---|---|
| htdemucs | framework | 1 | 249 (226–305) | 1.06 | 2294 | 1.00 | 1–6 | 2.6–3.9 |
| htdemucs | runtime | 1 | 186 (180–244) | 0.79 | 3126 | 1.00 | 2–18 | 2.5–13.0 |
| htdemucs | framework | 2 | 144 (138–147) | 0.61 | 2065 | 1.94 | 5–18 | 1.9–7.3 |
| htdemucs | runtime | 2 | 115 (106–139) | 0.49 | 3129 | 1.92 | 2–29 | 2.0–4.7 |
| htdemucs | framework | 4 | 111 (89–207) | 0.47 | 1871 | 3.46 | 5–42 | 1.9–14.3 |
| htdemucs | runtime | 4 | 81 (75–83) | 0.34 | 3131 | 3.69 | 2–11 | 3.4–21.7 |
| htdemucs | framework | 8 | 62 (61–65) | 0.26 | 1860 | 7.39 | 3–9 | 2.0–3.9 |
| htdemucs | runtime | 8 | 68 (65–75) | 0.29 | 3130 | 7.09 | 1–13 | 2.6–6.0 |
| umxhq | framework | 1 | 42 (41–45) | 0.18 | 3583 | 1.01 | 9–14 | 3.6–8.3 |
| umxhq | runtime | 1 | 26 (25–29) | 0.11 | 1878 | 1.01 | 2–14 | 2.2–7.5 |
| umxhq | framework | 2 | 23 (23–51) | 0.10 | 3579 | 1.91 | 1–97 | 1.9–21.0 |
| umxhq | runtime | 2 | 24 (22–28) | 0.10 | 1898 | 1.14 | 3–30 | 2.0–21.8 |
| umxhq | framework | 4 | 17 (16–17) | 0.07 | 3587 | 3.57 | 10–18 | 2.8–8.1 |
| umxhq | runtime | 4 | 22 (21–28) | 0.09 | 1915 | 1.25 | 5–8 | 2.7–6.5 |
| umxhq | framework | 8 | 13 (12–14) | 0.06 | 3589 | 6.70 | 4–9 | 5.3–7.1 |
| umxhq | runtime | 8 | 21 (21–27) | 0.09 | 1916 | 1.42 | 1–8 | 4.9–6.4 |

Reading (diagnostic only):
- htdemucs: the runtime is faster at caps 1, 2 and 4 (median) and about 10 % slower at 8; its peak RSS is about 0.8 to 1.2 GiB higher.
- umxhq: the runtime is faster at 1 thread and needs about half the memory, but hardly gains from more threads (CPU/wall 1.4 at cap 8): the numpy steps outside the graph, the float64 Wiener filter among them, are single-threaded. Which of them dominates was not profiled.
- The high maxima (htdemucs framework at 4, umxhq framework at 2) coincide with a loaded host.

## 5. Limits

- 5 songs, one host, one run per song in the spot check; the CI treats frames as independent.
- Timings: one song, 3 repetitions, shared desktop host with other jobs running; not RC-SIM, no SP-K8 or SP-K9 statement. The RC-SIM host lock was held per run, which excludes concurrent measured runs only.
- Wall time of a run covers process start, decode, model load, separation and encoding. The thread cap applies to the model runtime; numpy steps outside the graph are single-threaded, FFmpeg is uncapped.
- The ported numpy steps reproduce only the pinned configurations (htdemucs: `shifts=0`, overlap 0.25; umxhq: vocals target plus residual, one iteration).
- Exported weights inherit the terms of the source weights ([third-party.md](../../legal/third-party.md)).
- Synthetic parity check and runtime-memory comparison (§2) were interactive runs without a stored record.
