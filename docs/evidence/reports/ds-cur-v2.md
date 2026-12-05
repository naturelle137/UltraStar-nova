---
id: ds-cur-v2
evidence: ML-E2 (frozen curated subset and split, residual-bias note)
traces: DS-CUR, DS-DEV, DS-HO, KPI-G16, KPI-G40, SP-C3, ADR-0012, ADR-0017, R-07, ML-R3
date: 2026-12-05
---

# DS-CUR `cur/v2` and `split/v2`

Lyric-free: counts and pass shares only. No threshold-bearing method is judged here; no metric was computed on DS-HO.

## 1. Frozen lists and stamps

| Item | Value | sha256 (pinned in `tools/tests/test_split_v2.py`) |
|---|---|---|
| [cur-v2](../splits/cur-v2.json) | procedure `screen/2` (`screen-v2.toml` sha256 in the file) with reference screen [refscreen-v2](../splits/refscreen-v2.json): 398 of 525 songs kept, 127 excluded | `a659d52dd0cb5de836fdaa3738322c657af9036d60e900a8ac1d6a3a50424b38` |
| [split-v2](../splits/split-v2.json) | procedure `split/2`, seed 20261203 (fixed before the single draw): DS-HO 119, DS-DEV 279 | `983cf2d8ce2e544c52bf8ac450a30ce886ae7c407d529b2ff3673e04decb7f7e` |
| [corpus-v2](../manifests/corpus-v2.jsonl) | redacted manifest with `rap_share` and `median_pitch`; otherwise identical to `corpus-v1` record for record (checked at creation), so the `refscreen-v2` verdicts apply by id | `956f4916dc301720c04213a25413d0fbd074a10e787791d69aab4a3e2acf9ba1` (full manifest: `full_manifest_sha256` in its header) |

Stamps: metrics.md 0.7; RC-DEV; code commits `bd55d1c` (manifest), `6e4aaff` (screening, split, runs of §6); corpus read only through the read-only wrapper. Full manifest: `$USN_WORK_DIR/manifests/corpus-v2.jsonl`.

## 2. The `screen/1` GAP and pitch exclusions

| Group in `screen/1` | Finding | Under `screen/2` |
|---|---|---|
| `#GAP` outside 0..60 s: 20 songs | all above 60 s (60.9..175.4 s), none negative; `#GAP` and last note inside the audio. Reference screen: 16 `ok` (note pitch classes at the declared timing match the audio), 4 `unknown`, 0 `flagged`. The 16 are long intros, not authoring errors; the 4 are unverified | 16 kept; 4 stay excluded (`RC-SCR-REF-UNKNOWN`) |
| Pitch above MIDI 96: 13 songs | notation in a high octave (maxima 97..139). Reference screen: 10 `ok`, 3 `unknown`, 0 `flagged` | 8 kept; 2 stay excluded only as unverified; 3 stay excluded by `screen/2` pitch checks (below) |
| Above the MIDI range (maximum 139, reference `ok`) | not a MIDI pitch (> 127). Measured effect: `SP-K1`, which evaluates at the absolute notated frequency, cannot tell silence from the mix for it (most reference fundamentals above the Nyquist frequency) | excluded (`pitch_max = 127`) |
| Span above 36 semitones, 2 songs | one spans 40 semitones (30 between the 1st and 99th percentile, reference `ok`: few outlier notes); one spans 38, with notes in two separated octave blocks (reference `unknown`). Neither is resolved as error or well-formed | excluded; the limit is unchanged |

Limits: the reference screen cannot resolve GAP errors under 1 s and says nothing about single notes. `SP-K1` takes the notated octave as the sung one: for songs notated high (19 in DS-CUR with a median pitch of MIDI 84 or higher, 12 of them in DS-DEV) it measures above the voice without failing the checks of §6.

## 3. Strata

Kept in DS-CUR / all manifest songs, and DS-HO / DS-CUR after merging classes with n < 10 into `other`.

| Dimension | Class: kept / all | Class: DS-HO / DS-CUR |
|---|---|---|
| language | english 309/407, german 75/97, all others 14/21 | english 92/309, german 23/75, other 4/14 |
| decade | 1950s 1/1, 1960s 9/14, 1970s 40/61, 1980s 79/114, 1990s 74/96, 2000s 75/97, 2010s 97/114, 2020s 23/26, unknown 0/2 | 1970s 12/40, 1980s 24/79, 1990s 22/74, 2000s 22/75, 2010s 29/97, 2020s 7/23, other 3/10 |
| genre | pop 134/158, rock 52/77, schlager 17/21, electronic 10/17, soul 8/11, hip-hop 6/10, folk-country 3/3, other 20/25, unknown 148/203 | pop 40/134, rock 16/52, schlager 5/17, electronic 3/10, other 11/37, unknown 44/148 |
| tempo | t1 143/178, t2 153/213, t3 102/132, unknown 0/2 | t1 43/143, t2 46/153, t3 30/102 |
| solo/duet | solo 392/517, duet 6/8 | solo 117/392, other 2/6 |
| rap share ≥ 10 % | rap 31/47, sung 367/476, unknown 0/2 | rap 9/31, sung 110/367 |
| register | low 193/250, high 205/273, unknown 0/2 | low 58/193, high 61/205 |

The register boundary (MIDI 67) is the median of the per-song median pitches over all parsed manifest songs; it was set from that distribution alone.

## 4. Residual bias (R-07)

The `residual_bias_note_template` frozen in `cur-v2` wrongly says that no audio-based check ran and that non-WAV songs skip the duration checks ([#369](https://github.com/naturelle137/UltraStar-nova/issues/369)). The note that applies:

| Aspect | Observation |
|---|---|
| Kept share | 398 / 525 = 76 % |
| Exclusions by code (a song can carry several) | `RC-SCR-REF-UNKNOWN` 120, `-REF-FLAGGED` 3, `-PARSE-FATAL` 2, `-PITCH-RANGE` 3, `-DURATION-LONGER` 1 |
| Dominant effect | the audio-based reference screen: songs whose mix it cannot read are absent (selection towards mixes with an audible melody) |
| Under-represented (kept share ≤ 72 %) | rap songs 31/47; rock 52/77; hip-hop 6/10; electronic 10/17; 1960s..1980s 128/189; tempo t2 154/213 |
| Genre | no `#GENRE` on 203 of 525 songs; the keyword mapping is coarse and uses the first entry only |
| Register | notated octave, not the singer's voice type |
| Pitch notation | `SP-K1` values of songs notated above the sung octave are not valid measurements of vocal leakage (§2) |
| Small strata | duets (6 in DS-CUR) and every language except English and German are too few to judge |
| KPI-G16 fallbacks | language detection, decade from audio tags and tempo from beat tracking are not applied to the split; no DS-CUR song is `unknown` in language, decade or tempo |
| Remaining ground-truth risk | community timing and pitch errors that pass the screens |
| Representativeness | corpus bias per KPI-G17 applies |

## 5. Held-out discipline across the split change

| Item | Value |
|---|---|
| Held-out evaluations on `split/v1` | none |
| `split/v1` DS-HO (112) in `split/v2` | 29 DS-HO, 83 DS-DEV |
| `split/v1` DS-DEV (262) in `split/v2` | 78 DS-HO, 184 DS-DEV |
| 24 songs new in DS-CUR | 12 DS-HO, 12 DS-DEV |
| Rule | new runs use the latest split only (`usn-eval` refuses an older one). Training excludes the DS-HO of every frozen split (SP-C5) |
| `gate-c/v1` overlap (30 songs) | 22 DS-DEV, 7 DS-HO, 1 outside DS-CUR. Work on gate-list songs must not tune anything on those 7 (KPI-G40) |

## 6. Re-evidence of ML-C23 on the current split and KPI versions (ML-R3)

Machine-readable report: [harness-self-consistency-v2.json](harness-self-consistency-v2.json) (KPI-G42 stamps: metrics.md 0.11; SP-K1 v2, SP-K2 v3, SP-K3 v3, SP-K4 v2; `split/v2`; commit `1780631`; RC-DEV; methods, procedure and checks as in [harness-self-consistency-v1](harness-self-consistency-v1.md) §3..§5). Run 2026-12-05 (WP-M1-61), needed because SP-K2/SP-K3 note matching changed after the split change (#425). Seeds 20261203; host `ffmpeg` decodes `SP-K1` excerpts to memory. Runs under `$USN_WORK_DIR/runs/`: `job7724-selfcheck-v2-sp-k1`..`-sp-k4`, `job7724-roundtrip-v2`.

| Element | Result on `split/v2` DS-DEV |
|---|---|
| Round trip `.txt` → annotation → `.txt` (model equal, text stable, re-parse equal) | 279 / 279 each |
| Metric sanity `SP-K1` (a), `SP-K2`, `SP-K3`, `SP-K4` | 279 / 279 each (Wilson 95 % CI 0.986..1.000) |
| Known-answer tests; split frozen, hashed and re-derived; ledger | `scripts/check.sh` (`test_split_v2.py`, `test_evidence_baseline.py`) |
| Residual-bias note | §4 |
| Curated subset, frozen dev/held-out split (ADR-0012) | §1 |

ML-C23 is at L2 on `cur/v2` and `split/v2`.

## 7. Recompute (GOV-RV2)

```
uv run --project tools usn-report recompute docs/evidence/reports/harness-self-consistency-v2.json
uv run --project tools usn-report check docs/evidence/reports/harness-self-consistency-v2.json
# from scratch (new run ids), M = $USN_WORK_DIR/manifests/corpus-v2.jsonl:
uv run --project tools python -m usn.selfcheck roundtrip --split-version v2 --run-id ID --manifest M
uv run --project tools usn-eval run --kpi SP-K1 --split dev --split-version v2 --candidate usn.selfcheck --form share --seed 20261203 --run-id ID --manifest M   # likewise SP-K2..SP-K4
```
