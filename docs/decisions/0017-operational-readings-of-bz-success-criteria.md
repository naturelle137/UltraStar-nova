---
id: ADR-0017
title: Operational readings of the BZ success criteria (BZ-11, BZ-12/28, BZ-16, BZ-17, BZ-18, BZ-19)
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [BZ-09, BZ-11, BZ-12, BZ-14, BZ-16, BZ-17, BZ-18, BZ-19, BZ-27, BZ-28, OQ-13, SP-A4.3, SP-C10, CEO-05, TL-K1, TL-K2, TL-K3, TL-K4, TL-K5, TL-K6, KPI-G15..G22]
---

## Context
The BZ success criteria name what to measure but not how. Points to fix:
- BZ-11 "representative song stock" and "manual intervention" (SP-C10, SP-A4.3).
- BZ-12/BZ-28 start/stop events.
- BZ-16 "deviation vs reference data": generated data and/or sung input.
- BZ-17 dropout definition.
- BZ-18 replay path.

The corpus consists of songs with community UltraStar files (CEO-05); user libraries are arbitrary music. The accepted OQ-13 default reports all variants without a headline claim and excludes external lyrics services.

## Decision
- BZ-11 → TL-K1. The representative stock is RSS-0 (held-out corpus songs, audio as the only input, .txt as ground truth; stratified; bias recorded) and, from ML-P4, RSS-U (seeded stratified sample of the owner's music collection; owner spot check).
  - Manual intervention = any per-song action beyond place/select/start (KPI-G20..G22). Global settings do not count.
  - Lyrics variants V0/V1/V2 are all reported; no headline variant is claimed.
  - "Playable" = verdict playable or playable-reduced, and passing an actually-playable oracle calibrated on dev songs.
- BZ-12/BZ-28 → TL-K2 = t_line1 − t_sel − d_intro, with t_sel = the first input that commits to the song in the song list (mandatory intermediate screens count as waiting): the system-attributable wait, with the song's intro excluded. The literal interval is reported as TL-K2.raw. Measured per cache state (prepared, cold page cache; first-loaded) and per processing mode.
- BZ-16 → both readings, as separate KPIs: G (generated song data vs reference: TL-K3.G, TL-K4.G) and S (sung input as detected vs known reference: TL-K3.S, TL-K4.S).
- BZ-17 → backend xruns plus discontinuities in the captured output.
- BZ-18 → replay of a fixed recording via digital injection (TL-K6.D) and electrical loopback (TL-K6.L); acoustic replay only in owner acceptance.
- BZ-19 → load condition LC-2.

## Alternatives considered
| Option | Why not |
|---|---|
| Whole corpus as representative stock | Corpus songs are needed as tuning data (dev) and the corpus is biased toward karaoke-suitable songs; the held-out discipline of ADR-0012 must hold. |
| Literal BZ-28 interval as headline | Dominated by song intro length (song property); not comparable across songs and modes. Kept as TL-K2.raw. |
| BZ-16 only as generated data vs reference | Leaves BZ2's runtime side (does the game hear the singer correctly under load) without a KPI, although ML-C2 and ML-P2 rely on it. |
| BZ-16 only as sung input vs reference | Leaves auto-prepared data quality (BZ1/F3) to method KPIs only. |

## Consequences
metrics.md §3.1, §3.2, §4 and §6.1 implement this. hoshin-top-level §4 and hoshin-song-processing SP-A4.3/SP-C10 point to it. The accepted OQ-13 default leaves the lyrics headline variant unspecified. The CEO confirms (KPI-G31, OQ-10) two readings: that the TL-K2 headline excludes the intro, and that playable-reduced songs count in the TL-K1 headline (default: count; the full share is reported separately). Revisit when RSS-U data shows a domain shift vs RSS-0 (KPI-G19).
