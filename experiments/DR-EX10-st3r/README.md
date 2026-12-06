<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX10 L1: ST3-R lyrics recognition on L1 stems (WP-M2-22)

Disposable spike (ADR-0022): not imported by product or tools. Results: [docs/evidence/reports/st3r-l1.md](../../docs/evidence/reports/st3r-l1.md).

| Field | Content |
|---|---|
| served capability | TL-P4 + BZ-11 (ML-C14) |
| hypothesis | DR-EX10 L1 part: at least one admissible-conditional ASR candidate produces text from a vocal stem with measurable SP-K5 within the RC-SIM memory limit |
| metric | SP-K5 (WER, CER) per language; peak RAM in RC-SIM (indicative) |
| decision rule | no threshold at L1; reading rules below (written and committed before any song was scored) |
| timebox | 1 research job (size S); at most one extension by the cto (ADR-0013) |
| stop | ADR-0013 stop criteria; model RAM exceeds the RC-SIM memory limit with no smaller variant |
| fallback | ML-A3 (user-supplied or embedded lyrics) |

## Sample (DS-DEV only, split v2, single-voice songs)

- Group `draw`: the English and German songs of the WP-M1-47 sample, on its Spleeter vocal stems.
- Group `de-ext`: every other German DS-DEV song with a Spleeter stem of WP-M1-50 (same pinned method), because the draw holds few German songs. German is reported for `draw` alone and for `draw` + `de-ext`.
- Other languages are not measured (the draw has fewer than 10 songs of any of them).
- Order: `draw` first, then `de-ext`, id (content hash) order inside each, method after method.

## Candidates (f3-shortlist F3S-06)

| Method | Content | Sample |
|---|---|---|
| `fw-tiny`, `fw-base`, `fw-small` | rank 1: faster-whisper (CTranslate2), int8 | both groups |
| `fw-base-vad`, `fw-small-vad` | the same with the built-in Silero voice-activity filter | both groups |
| `vosk-small` | rank 3 (unverified): small English and German models | both groups |
| `wcpp-tiny`, `wcpp-base`, `wcpp-small` | rank 2: whisper.cpp (pywhispercpp), ggml f16 | `draw` (same weights as rank 1; compute time) |

Fixed settings (no tuning on the sample): CPU, 4 threads, language given from the song manifest (no language detection measured), Whisper beam 5, no conditioning on previous text, library defaults for the temperature fallback and all thresholds, word timestamps on; faster-whisper seed 0; Vosk defaults.

## Reading rules

1. A candidate *runs end to end* when it returns a hypothesis (possibly empty) for every song of its sample; failed songs are reported.
2. SP-K5 per language: `usn.metrics.sp_k5`, macro mean over songs with a 95 % bootstrap interval. Reference: the syllables of all `.txt` notes joined per line. Empty hypotheses count (WER 1).
3. Lowest mean WER among the admissible-conditional candidates (ranks 1 and 2) is named per language as the candidate for a later level, with paired differences. Nothing is adopted; no SP-K5 F or Q judgement.
4. ML-C14 L1 is proposed only if at least one candidate satisfies rule 1 and SP-K5 is reported for English and German.
5. Hallucination on non-vocal passages: a passage is a stretch of at least 7 s without a `.txt` note, shrunk by 1 s next to notes (intro and outro included). Counted: recognised words whose midpoint lies in a passage, and among them the *quiet* ones, where the vocal stem stays 30 dB below its 95th-percentile frame level over the whole word. A `.txt` need not annotate every sung sound and the stem leaks, so the first count is an upper bound; the quiet count is text on near silence.
6. Resources: RC-SIM LC-0, one recognition process per song on an existing stem; whisper methods on 3 English songs, Vosk on 3 English and 3 German songs (duration Q1 / median / Q3 of the `draw` songs of the language). At most 3 attempts per cell; a cell without a valid run is reported as not obtained.

## Deviations (after the rules were committed; no method constant changed)

- The bulk run reached the 2 h limit of a background command after `fw-tiny` and 31 songs of `fw-base`; it was resumed (`run`, resumable by song, same arguments) and completed all methods. RC-SIM cells without a valid run are reported as not obtained. Counts and limits: the report.
- `report` aggregates with `usn.metrics.macro` (instead of a local interval helper).

## Contents

| Path | Purpose |
|---|---|
| `st3r.py` | harness: `run`, `rcsim`, `report`, `selftest` |
| `asr.py` | recognition worker (ASR environment) |
| `models.yaml`, `yaml_lite.py` | model manifest (DR-DX07), verified before every run |
| `requirements-asr.txt` | pinned ASR environment (not part of `tools/uv.lock`) |

## Reproduce (host, not usn-dev; ADR-0021)

```
# model files per models.yaml below $USN_MODEL_DIR/<dir>/ (the Vosk archives are unpacked next to themselves)
V=<dir outside the repo>
uv venv --python 3.11 $V && VIRTUAL_ENV=$V uv pip install -r requirements-asr.txt
# from the repository root, through the owner's read-only corpus wrapper; needs the runs st1-l1-dev60 and st3a-l1:
R="with-corpus uv run --project tools python experiments/DR-EX10-st3r/st3r.py"
$R selftest
$R run st3r-l1 --venv $V            # resumable; holds the RC-SIM host lock per batch of songs
$R rcsim st3r-rcsim --venv $V       # RC-SIM LC-0, waits for a quiet host
$R report st3r-l1 st3r-rcsim
```

Recognised words and per-song rows stay under `$USN_WORK_DIR/runs/`; nothing per-song is committed (M1-R1).
