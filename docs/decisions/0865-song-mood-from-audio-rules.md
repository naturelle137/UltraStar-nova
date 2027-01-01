---
id: ADR-0865
title: "Mood of a song (OQ-32): fitted weights over the Whisper base embedding, audio features, genre and words; no dedicated tagging model"
status: accepted
date: 2027-01-01
authority: agent
reversibility: high
traces: [OQ-32, PFS-49, PFS-48, PVR-33, KPI-04, ADR-0032, ADR-0033]
---

## Context

PVR-33 (binding CEO verdict) asks for mood search across genres. Song files carry no usable mood tags. Issue #865 sets five moods, one or two per song, detected in the background, and a target of ≥ 70 % agreement with a human label on a blind sample of 60 owner-corpus songs; #914 adds at most 1.6 moods per song and an order of methods: existing signals, then the Whisper encoder, a dedicated tagging model only with a permissive licence and itemised training data (ADR-0023, GOV-DR4).

## Decision

Score each mood by a weighted sum (`usn_library::mood`, class-weighted ridge regression fitted on 210 labelled songs) over:

- the encoder embedding of Whisper base (ADR-0033; no decoding, no lyrics recognised): mean over time and over three 30 s windows;
- audio features (loudness, dynamics, brightness, high-frequency share, onset rate, spectral flux, major/minor estimate, tempo from a person's `#BPM` else measured, pulse);
- genre families of the song's own or derived genre;
- counts of the chart's words (small German and English word lists, share of different words, number of words).

The best mood is shown, the second only when it scores close. Without the Whisper base model a second set of weights does without the embedding. `usn-prep mood-features` measures; the product runs one analysis at a time at the lowest CPU priority, never while a song loads, plays or is being prepared, caches the measured values (not the moods, so weights change without a new analysis), measures a song again once the model is installed, and lets the player override any song (CFG-865). Whisper base joins the product's model manifest.

## Evidence

Labels: one mood per song, given from knowledge of the recording by the delivering agent (not by listening, not by the owner), before the scored method saw the song; kept in `USN_WORK_DIR`. Agreement: the label is among the one or two derived moods.

Blind sample: 60 songs disjoint from the 210 tuning songs, labels frozen (SHA-256 `d6fbf0e7…`) before any method was built, scored once through the product.

| On the blind sample | Agreement | Primary mood = label | Moods per song |
|---|---|---|---|
| **Shipped weights** | **41/60 = 68.3 %** | 25/60 | 1.53 |
| Rules of #865 (audio features only) | 37/60 = 61.7 % | 22/60 | 1.98 |
| Best constant pair of the tuning songs (happy, calm) | 37/60 = 61.7 % | 21/60 | 2.00 |

| Shipped weights, per mood | energetic | calm | romantic | rebellious | happy |
|---|---|---|---|---|---|
| Found / songs | 7/10 | 10/16 | 5/9 | 4/4 | 15/21 |
| Songs of the 60 the filter lists | 21 | 21 | 12 | 9 | 29 |

**The 70 % target is missed by one song** (#914 holds it). The sample is small: ± 12 points (95 %) around 68 %, so the lead over the constant pair is not certain, and the scores of the same #865 rules on two samples (50 % and 62 %) show the spread between samples.

Methods on the tuning songs (cross-validated, about 1.55 moods per song). The figures choose between many settings, so they lean high:

| Arm | Agreement |
|---|---|
| Audio features, genre and words | 57 % |
| + Whisper base embedding (shipped) | 66 % |
| + Whisper medium embedding, one window | 65 % |
| + LAION CLAP `clap-htsat-unfused` embedding (evaluation only) | 66 % |

Across 295 analysed songs of the owner corpus (525 classic songs): 1.41 moods per song; the filters list happy 135, calm 93, energetic 82, romantic 72, rebellious 33.

Cost: one song takes about 7 CPU-seconds and the worker peaks at 0.6 GB, so 525 songs are about one CPU-hour in the background. Measured in RC-SIM LC-0 on the shared host (76 % foreign load): 10 songs in 272 s, about 25 s per song, 3.7 h for 525 songs (upper bound; the run is invalid by host hygiene only). KPI-04.LIST is unchanged: 10 songs added one at a time to the running 525-song library are listed with median 4.0 s with the pass on and off, p90 4.7 s and 4.1 s (same run conditions).

## Alternatives considered

| Option | Why not |
|---|---|
| Whisper medium encoder (already loaded by song preparation) | no better in tuning; about 2.6 GB of memory and several times the time |
| Dedicated audio tagging model | no gain measured; see below |
| Genre → mood map | repeats the genre filter and gives no mood across genres |
| `#TAGS` and user tags only | the owner library has no mood tags |

Dedicated tagging model, left open: `laion/clap-htsat-unfused` states Apache-2.0 for the weights; its card does not name the training data of the checkpoint; LAION-Audio-630K is not itemised per clip with licences and its download terms say research only (read 2027-01-01). It gains nothing measurable over the shipped arm, so no admission is requested. `laion/larger_clap_music` did not tell noise, a sine and clicks apart in the published conversion. The Essentia/MTG tagging models are CC BY-NC-SA 4.0 (eval-only, ADR-0023). A candidate is worth a look only with a permissive licence for code and weights and itemised training data.

## Consequences

The facet ships below its target, with a manual override. Players who have installed the preparation models before get Whisper base with the next build or `usn-prep install-models`; songs are then measured again without a click. Revisit with #914: labels by listening (ideally the owner's), more tuning songs, a new blind sample.
