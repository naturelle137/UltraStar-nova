---
id: ADR-0865
title: "Mood of a song (OQ-32): rules over cheap audio features now, an admitted tagging model later"
status: accepted
date: 2026-12-30
authority: agent
reversibility: high
traces: [OQ-32, PFS-49, PFS-48, PVR-33, KPI-04, ADR-0032]
---

## Context

PVR-33 (binding CEO verdict) asks for mood search across genres. Song files carry no usable mood tags. Issue #865 sets five moods, one or two per song, detected in the background, and a target of ≥ 70 % agreement with a human label on a blind sample of 60 owner-corpus songs. An audio tagging model would need admission (weights, licence, RC-SIM cost).

## Decision

Derive moods by rules from cheap audio features; do not admit a model now. `usn-prep mood-features` (numpy only) measures loudness, dynamics, brightness, high-frequency share, onset rate, spectral flux, major/minor estimate and tempo from the PCM the product decodes; `usn_library::mood` weighs them (tempo: a person's `#BPM`, else the measured one) and gives the best mood, plus the second when it scores close. The product runs one analysis at a time at the lowest CPU priority, never while a song loads, plays or is being prepared, caches the features (not the moods, so rules change without a new analysis) and lets the player override any song (CFG-865). The rule weights are fitted on 150 labelled songs.

## Evidence

Labels: one mood per song, given from knowledge of the recording by the delivering agent (not by listening, not by the owner), before the rules saw the song; kept in `USN_WORK_DIR`. Agreement: the label is among the one or two derived moods.

| Sample (60 songs, unseen by the rules scored on it) | Agreement | Primary mood = label |
|---|---|---|
| Rules fitted on 90 songs | 28/60 = 46.7 % | 19/60 |
| Shipped rules (fitted on 150 songs, including that sample) | 30/60 = 50.0 % | 18/60 |

Shipped rules, per label (found / songs): happy 12/17, energetic 7/11, calm 6/11, romantic 4/15, rebellious 1/6. One song of this sample cannot be sung (`classic-invalid`) and counts as a miss. Cross-validation over the first 150 songs reaches about 65 %; the best constant pair of moods, chosen in hindsight, would score 32/60 on the second sample.

**The 70 % target is not met** (#914 holds it). These features do not separate romantic or rebellious songs; more rule tuning is not expected to close the gap.

Cost: the pass over the 525 classic songs of the owner corpus takes about 37 min (RC-SIM LC-0 on a shared host, load 40 to 75; extrapolated from 406 songs in 29 min). 523 songs are valid and got features. KPI-04.LIST is unchanged: 10 songs added one at a time to the running 525-song library are listed with p90 5.8 s while the pass runs and 5.2 s with it off (median 4.0 s in both; one outlier per arm, 17.9 s and 38.1 s).

## Alternatives considered

| Option | Why not |
|---|---|
| Admit an audio tagging model now | needs a licence-clean candidate, admission (ADR-0033) and RC-SIM cost; the follow-up of this decision (#914) |
| Genre → mood map | repeats the genre filter and gives no mood across genres |
| `#TAGS` and user tags only | the owner library has no mood tags |
| Lyrics-based classification | prepared songs often lack reliable words; needs a language model |

## Consequences

The facet ships with limited accuracy and a manual override. Revisit with #914: better moods (existing signals first, a model last), scored on a new blind sample.
