---
id: asr-offline-wer
status: evidence
evidence: ML-E2 (DS-DEV, the 7 plain songs, offline recognition; RC-SIM scopes invalid on a busy host, timings indicative); no maturity, exit or release credit
traces: PFS-53, SP-K4, SP-K8, ADR-0033, ADR-0032, issue 825
---

# Offline recognition: prompt with title and artist, and the model size

Question (issue 825): are the recognised words of a song prepared without network better when Whisper is prompted with artist and title, and does a larger model fit the SP-K8 budget? Data: the 7 plain DS-DEV songs (`dev-songs/reference/*`; lookup off, no tag, no `.lrc`), per-song stems and words only under `USN_WORK_DIR/asr-eval/`. Harness: `python -m usn_prep.asreval` (prepare, recognise, report); this report holds numbers only.

## 1. Method

- Input as the worker makes it: Spleeter 2stems vocal stem, 16 kHz mono; lead-gated notes (`usn_prep.lead`, `clean`); language detection and decoding of `usn_prep.asr` (beam 5, no VAD, seed 0, int8, 4 threads). Chart = the hand-made `.txt` of the song.
- WER = (substitutions + deletions + insertions) / chart words, words lower-cased, punctuation and `~` removed. **All lines**: every chart word against every recognised word (2194 chart words). **Lead lines**: the chart lines a lead-gate note overlaps against the recognised words within `pair.WORD_REACH_S` of such a note, the words the player sees (2172 chart words).
- Prompt variants, all on Whisper small and on medium: `prompt` = `initial_prompt` "Artist - Title"; `hotwords` = the title; `both`. Brackets of video titles ("(Official Video)") are dropped from the hint (`asr.hints`).
- One run per variant and song (seed 0; the temperature fallback samples, so a re-run with a changed input is a new draw, see §3).

## 2. WER, all lines

| Variant | Hit The Ground Running | Pompeii | Memories | Ich hab' geträumt von dir | Cum On Feel The Noize | Wonderful Life | Denkmal | Total |
|---|---|---|---|---|---|---|---|---|
| small, plain (before) | 0.234 | 0.433 | 0.386 | 0.304 | 0.312 | 0.254 | 0.761 | **0.381** |
| small, `prompt` | 0.409 | 0.435 | 0.361 | 0.348 | 0.297 | 0.302 | 0.761 | 0.411 |
| small, `hotwords` | 0.215 | 0.483 | 0.653 | 0.323 | 0.352 | 0.243 | 0.725 | 0.443 |
| small, `both` | 0.175 | 0.478 | 0.653 | 0.272 | 0.316 | 0.243 | 0.721 | 0.423 |
| medium, plain (after) | 0.168 | 0.361 | 0.287 | 0.244 | 0.250 | 0.095 | 0.611 | **0.293** |
| medium, `both` | 0.277 | 0.391 | 0.274 | 0.237 | 0.281 | 0.107 | 0.619 | 0.314 |
| large-v3, plain | 0.201 | 0.330 | 0.423 | 0.269 | 0.223 | 0.065 | 0.526 | 0.309 |

Lead lines, total: small plain 0.377, medium plain **0.284**, large-v3 plain 0.300; per song (small plain → medium plain): 0.234 → 0.168, 0.401 → 0.326, 0.386 → 0.287, 0.304 → 0.235, 0.323 → 0.248, 0.254 → 0.089, 0.761 → 0.611.

## 3. Results

1. **Prompting does not pay.** On small, every prompt variant raises the total (0.381 → 0.411 / 0.443 / 0.423) and `prompt` and `hotwords` each make a song worse by more than 0.05 (Hit The Ground Running +0.175, Memories +0.267). On medium, `both` raises the total (0.293 → 0.314) and Hit The Ground Running by 0.109. The ship rule of the issue (total drops, no song worse by more than 0.05) fails for every prompt variant, so **no prompt ships**: `asr.transcribe` prompts only when asked (`use`), the worker does not ask. Hot words also loop: with `hotwords` the title phrase was recognised 87 times in Memories (20 in the chart) from one 222-word segment. The prompt reaches only the first 30 s window (`condition_on_previous_text=False`); the changes between runs are mostly a different decoding path, which is the size of the noise of this measure (single songs move by 0.1 to 0.27).
2. **A near-miss repair of the title was tried and dropped.** Replacing recognised stretches whose letters resemble the title (ratio >= 0.75, up to one word more or less) by the title raised the total (small 0.381 → 0.397, medium 0.293 → 0.316): it rewrote ordinary lyrics next to the title (Wonderful Life: title phrase 12 times against 6 in the chart).
3. **Whisper medium** lowers the WER on every song: total 0.381 → 0.293 (all lines), 0.377 → 0.284 (lead lines); every song improves, the smallest gain is 0.060. Language detection is the same on all variants (5 en, 2 de).
4. **Title line.** Occurrences of the title phrase (recognised / in the chart; the charts of Pompeii and Cum On Feel The Noize spell the title otherwise than they sing it, 0 in the chart): small plain 8/16, 0/0, 15/20, 9/12, 0/0, 5/6, 4/5; medium plain 14/16, 0/0, 20/20, 12/12, 0/0, 6/6, 5/5. Medium recognises the title line where the chart has it, without any prompt.
5. **large-v3** (3.1 GB, int8) is not better in total (0.309 against 0.293), worse than medium on 3 songs (Memories 0.423 against 0.287) and better on 4, 1.6 times slower; not taken.

## 4. Resources (SP-K8, indicative)

Budget: SP-K8 F, p90 RTF <= 15 (metrics.md), RC-SIM `MemoryMax` 12 G. Recognition alone, 4 threads, same stems, seconds of recognition per second of audio (`asr_rtf` of the report, host load 8..40 from other jobs, no scope): small 0.22..0.30, medium 0.73..0.94, large-v3 1.47. The RC-SIM LC-0 scopes of the medium runs (6 songs) and the small runs were **invalid** (host hygiene: other processes used 11..63 % of the host, limit 10 %; re-runs stayed invalid) and count nothing; for the order of magnitude: medium 108..433 s wall for songs of 3..5 min, scope peak memory 2.3..3.7 GB (small 1.4..1.8 GB). The whole preparation of an earlier valid LC-0 run (small, 391 s song) took RTF 0.98 with 118 s of recognition; recognition 3 times slower puts the chain at about 2, a factor 7 below the limit; memory stays far below 12 G. The worker timeout (max(10 min, 15 x song length)) is unchanged. Medium therefore fits; no valid SP-K8 value is claimed.

## 5. Decision

Whisper **medium** replaces small as the recognition model (`models.toml`, `songlist.rs` `WORDS_MODEL`); no title or artist prompt ships. The install source for the weights is `Systran/faster-whisper-medium` revision `08e178d48790749d25932bbc082711ddcfdfbc4f` (1.53 GB, was 0.49 GB); installs without the medium files fall back as before (`model_missing`).

Limits: 7 songs, one run per variant (seed 0), charts include lines the lead gate does not keep; German songs are 2 of 7 (Denkmal stays at 0.611). WER is not an acceptance of the product (SP-K4 stays L2-open); the lead-line figure is the one a player meets.
