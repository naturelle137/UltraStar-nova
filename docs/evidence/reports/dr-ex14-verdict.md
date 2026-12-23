---
id: dr-ex14-verdict
evidence: ML-E4 (AC-P4 rows 5 and 6 inputs: the full preparation pipeline at MD2 standalone in RC-SIM LC-0 and alongside play in LC-2/MD2, shipped chain) — coverage-limited, no verdict
wp: WP-M5-11
traces: DR-EX14, DR-M22, DR-AD11, AC-P4, SP-K8, SP-K9, TL-K5, TL-K7, TL-K8, LC-0, LC-2, ADR-0018, ADR-0021, ADR-0040, ADR-0045, lc2-md2-baseline, dr-ex14-priority, lc2-md2-tlk5-749
date: 2026-12-21
commit: release build of e1700f8e (rules commit; harness `usn-lc0run` of 1822783e)
---

# DR-EX14 verdict on the shipped chain: coverage report (not decided)

Rules: [experiments/DR-EX14-verdict/README.md](../../../experiments/DR-EX14-verdict/README.md), committed before the first counted chunk. Aggregates only: [dr-ex14-verdict.json](dr-ex14-verdict.json) (`compare.py`). Profile `rc-sim/0.2-uncalibrated` (calibration status: uncalibrated), one host, shared. No `TH-X` value is set (OQ-10 stays with the CEO), no threshold is edited, no level is credited.

## 1. Result

**Row 5 (standalone, LC-0): not decided. Row 6 (alongside play, LC-2/MD2): not decided.** The shared host was not quiet: other jobs held the non-scope CPU load above the RC-SIM limit of 10 % for most of the window, so most chunks were invalid or could not start (`host not quiet`). The README rule gives no verdict short of full coverage (10 counted LC-0 chunks covering the 30 gate songs; 30 songs with an eligible LC-2/MD2 chunk).

| Row | Coverage | Counted so far | Verdict |
|---|---|---|---|
| 5 | 10 chunk indices (3 songs each) | 1 counted chunk (songs `018d13ad`, `0563b2a8`, `0727de9f`) of 5 completed; chunk index 1 had 2 invalid tries (host load 13.9 and 26.8 %) | not decided |
| 6 | 30 songs | none started | not decided |

## 2. Figures of the one counted chunk (row 5, indicative only; 3 of 30 songs)

| Check | Figure |
|---|---|
| SP-K8 (RTF, shipped worker, standalone) | 0.64, 0.67, 0.78 (p90 reads as the maximum for n < 20): far below the F limit of 15, not a verdict on 3 songs |
| SP-K9 / TL-K8 RAM | scope `memory.peak` 3.13 GiB (26 % of 12 GiB), 0 OOM kills |
| Failures | none: all 3 songs prepared |

## 3. Coverage and failures

- LC-0: 5 completed chunks, all songs prepared in each (no preparation failure); 4 of them invalid by host hygiene (mean non-scope load 13.9 .. 37.1 %; peaks above 90 %). Each retry that waited for a quiet host stalled for tens of minutes.
- LC-2/MD2: not started; the LC-0 stage did not finish within the job, so no TL-K5 or TL-K7 exposure was gathered here. The latest TL-K5 figure on the same chain (0 events in 1.83 h, 30 valid chunks) is in [lc2-md2-tlk5-749 §9.4](lc2-md2-tlk5-749.md); it is not re-used as the verdict of row 6 because the README fixes a fresh run.
- A reboot of the host interrupted the campaign once; the driver was restarted (resumable).
- Second window (2026-12-23, job 10115): the host was not quiet for about 1.5 h (other jobs' load average 5 .. 33 on 20 CPUs, no 10 s sample window below the 10 % limit long enough for a chunk); the driver started 5 chunks and every one of them was cut short by the hygiene check, so none counts. The counted chunk above is unchanged. The campaign was not extended; no try was burnt beyond those.
- Harness drift (finding, not fixed here): on current main (`ecb683db`, after Party mode, wishes, and the stems-in-background change) `usn-lc0run` stops 22 s into every chunk with `navigate refused: no-focus` (`open_songs` drives the song list by two `navigate down` that the product refuses now). The harness runs on the build of `d8be5cbf` (the commit of the rules); a verdict on current main needs the harness adapted to the current song-list navigation first.

## 4. Limits

One host, uncalibrated profile, shared with other jobs; the build stamp reads `-dirty` (the release bundle step modifies tracked files in the frozen checkout, product sources unchanged); the NUC is not measured. Remaining (one job per row, quiet host of >= 7 h in total): complete both rows by `experiments/DR-EX14-verdict/run.sh lc0|lc2|lc2-r2` on a quiet host, then rerun `compare.py` and replace this report with the verdict.
