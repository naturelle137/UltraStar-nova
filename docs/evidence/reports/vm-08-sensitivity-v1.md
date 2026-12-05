---
id: vm-08-sensitivity-v1
evidence: ML-E2 (DS-DEV, RC-DEV offline); basis for VM-10
wp: WP-M1-40 (#26)
traces: VM-08, VM-10, DR-EX06, DR-N12, SP-K2, SP-K3, SP-K4, SP-K6.S, AC-T1 row 4, DR-DEP13
date: 2026-12-05
---

# VM-08 degradation sensitivity: candidate SP-K2..SP-K4 F values

Aggregates only; no song text, ids or audio. This report proposes values. It sets none and edits no threshold (VM-10: cto).

## 1. Result

Candidate = method-KPI level at which the median SP-K6.S ratio reaches the VM-08 margin (metrics.md VM-08, `[HYPOTHESIS]` margins). 95 % CI: song-level bootstrap. n = 279 songs.

| KPI quantity | Candidate F `[PROPOSAL]` | Candidate Q `[PROPOSAL]` | Same at the 20 ms hop (F / Q) |
|---|---|---|---|
| SP-K2 pitch match share, minimum | **0.90** (0.898 [0.896, 0.899]) | **0.95** (0.948 [0.947, 0.949]) | 0.898 / 0.948 |
| SP-K3 (i) median \|onset deviation\|, maximum | **36 ms** (36.5 [34.7, 38.2]) | **22 ms** (22.1 [21.3, 22.9]) | 33.5 / 17.6 ms |
| SP-K3 (ii) \|GAP error\|, maximum, stricter sign (data early) | **25 ms** (25.3 [24.5, 26.9]) | **23 ms** (22.6 [22.2, 24.6]) | 17.1 / 12.5 ms |
| SP-K3 (ii), other sign (data late) | 30 ms (30.1 [29.0, 31.8]) | 28 ms (27.5 [27.0, 28.5]) | 36.3 / 31.6 ms |
| SP-K4 syllable share | **not derivable** (§5) | **not derivable** | same |

| ID | Finding for the VM-10 decision | Marker |
|---|---|---|
| V8-1 | The margins are not additive. With pitch, late offset and jitter injected together, each at its single-error candidate level, the median ratio is 0.751 [0.739, 0.761] at the F levels and 0.867 [0.849, 0.877] at the Q levels (20 ms hop: 0.771 / 0.889). A song set that meets every candidate only just can miss the SP-K6.S margin by a wide distance. VM-08 as written derives each KPI alone; splitting the margin between the KPIs is a cto decision. | `[DERIVED]` |
| V8-2 | The provisional SP-K3 F limits are far looser than the margin: at a 100 ms offset the median ratio is 0.57 to 0.65; median onset deviation reaches the F margin near 36 ms. | `[DERIVED]` |
| V8-3 | The timing candidates are below the resolution of the reference: median beat length on DS-DEV is 54 ms (p10 40, p90 67 ms). With one scoring tick per beat (rules v0) an offset costs nothing until tick centres leave their note, about half a beat. The timing candidates therefore follow tempo and rules v0, and community `.txt` timing may not support limits this tight. The ground-truth ceiling (VM-09 (b)) is not measured. | `[DERIVED]`; ceiling effect `[HYPOTHESIS]` |
| V8-4 | The provisional SP-K2 F value gives a median ratio of 0.80, below the F margin. The score ratio follows the SP-K2 share almost one to one. | `[DERIVED]` |
| V8-5 | SP-K3 under-reads large offsets: 140 of 279 songs shifted by 200 ms pass the provisional per-song F form (§6, [#425](https://github.com/naturelle137/UltraStar-nova/issues/425)). Resolve before judged SP-K3 evidence. | `[DERIVED]` |
| V8-6 | Strata (§4.5, classes with n ≥ 10 without `other`, 5 ms hop): SP-K2 candidates hardly move (F 0.893 to 0.901, Q 0.944 to 0.950). SP-K3 candidates do: (i) F 30.8 (rap) to 39.9 ms (genre unknown), Q 18.7 to 23.7 ms; (ii) early F 21.1 (tempo t3) to 28.6 ms (t1), Q 18.2 to 26.8 ms; late F 25.3 to 34.3 ms, Q 22.6 to 32.2 ms. A single SP-K3 limit at the all-song value is looser than the margin of the strictest stratum. Point values without CI. | `[DERIVED]` |

| ID | Recommendation to the cto | Marker |
|---|---|---|
| V8-R1 | SP-K2: take the candidates; they are stable over hop, error placement and strata (V8-6). | `[PROPOSAL]` |
| V8-R2 | SP-K4: keep the provisional value as cto-confirmed (AC-T1 row 4 fallback). | `[PROPOSAL]` |
| V8-R3 | SP-K3: do not adopt the single-error candidates unchecked. Decide with V8-1, V8-3, V8-6 (all-song value or strictest stratum) and #425 in view. The 5 ms values are preferred over the 20 ms values (§3.2); this preference was formed after seeing the 20 ms offset asymmetry, so both are listed. | `[PROPOSAL]` |

## 2. Method

| Item | Value |
|---|---|
| Data | DS-DEV of `split/v2`, all 279 songs scored (KPI-G40, M1-R5: DS-HO never read). `.txt` hash checked against the frozen manifest; corpus through the read-only wrapper (M1-R1) |
| Performance | DS-SYN perfect performance of the clean first voice (`usn.fixtures.synth` truth, no audio rendered) as a pitch track |
| Score ratio | SP-K6.S: score(degraded data) / score(clean data), `usn.scoring` rules v0; median over songs (p10 in the JSON) |
| Pitch error | +3 semitones on a share of the pitched notes; own seeded placement per song |
| Onset jitter | Gaussian onset shift, clamped to 25 % of the adjacent note durations and to the free gap (`usn.degrade` P-2) `[PROPOSAL]` |
| Global offset | all notes later, and separately all earlier |
| Syllable shift | lyric texts rotated by k notes |
| x axis | method KPI measured by `usn.metrics` between clean and degraded data, macro mean over songs |
| Crossing | first level step below the margin, linear interpolation `[PROPOSAL]`; all curves monotone in the median |
| Seeds | injection 1 (headline), 2 and 3 (check); bootstrap 1, 2000 resamples |
| Level grids | `grid` in the JSON `[PROPOSAL]` |
| DS-REC-R | not part of this run: the set does not exist yet (M2) |
| Stop rule (WP) | KPI-10 F re-run on commit `093aa52`: pass (`usn-conformance kpi10`, 10 of 10 songs); not triggered |

## 3. Stamps, recomputation, limits

### 3.1 Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md / KPI blocks | 0.9; SP-K2 v1, SP-K3 v1, SP-K4 v1, SP-K6 v1 |
| Split / gate list / manifest | `split-v2` / `gate-c-v1` / sha256 `2e906d39…` (full value in the JSON) |
| RC / LC | RC-DEV, offline / n/a (no RC-SIM: pure computation, no performance KPI) |
| Code commit | `ed38389` |
| Methods / models | `usn.scoring-rules/0`, `usn.degrade/0-prototype synthetic`; no models |
| Runs | `job7685-vm08-dev-20ms` ([JSON](vm-08-sensitivity-v1.json)), `job7685-vm08-dev-5ms` ([JSON](vm-08-sensitivity-v1-hop5ms.json)), under `$USN_WORK_DIR/runs/` |

Recompute (GOV-RV2): `USN_WORK_DIR=… uv run --project tools python -m usn.vm08 recompute docs/evidence/reports/vm-08-sensitivity-v1.json` (same for `-hop5ms`); both byte-identical on 2026-12-05. Rerun: `python -m usn.vm08 run` (tools/README.md), about 7 min (20 ms) on 14 processes.

### 3.2 Pitch-track hop

The performance is a frame track and the scorer takes the latest frame at or before each tick centre, so a frame is held for up to one hop. At 20 ms (default of the DS-SYN track renderer) this biases offsets by about half a hop: early and late candidates differ by 19 ms. At 5 ms they differ by 5 ms. Pitch candidates do not depend on the hop.

### 3.3 Residual bias and limits (R-07)

| Limit | Effect |
|---|---|
| DS-DEV keeps only screened songs (ds-cur-v2.md §4) | rap, rock, older songs under-represented; community timing and pitch errors remain; corpus bias KPI-G17 |
| Perfect synthetic singer | exact pitch and timing; a real singer's deviation uses up part of the tolerance, so real ratios can react earlier or later. SP-K6.R is not covered |
| One pitch-error size | errors within ±1 semitone or whole octaves cost nothing in either metric |
| Jitter clamp (P-2) | realised median deviation saturates near 59 ms; no statement above that. Jitter also changes durations |
| First voice only | duets: second voice not evaluated |
| Margins | VM-08 hypothesis values; sigma_take anchoring needs VM-09 |
| Scoring rules v0 | rules v1 (DR-AD04) change the curves; rerun then |

## 4. Curves: median SP-K6.S ratio [95 % CI] and 10th percentile

x = measured KPI mean at the injected level.

### 4.1 Pitch errors (SP-K2)

| % of pitched notes | x: SP-K2 match | median, 20 ms | p10 | median, 5 ms | p10 |
|---|---|---|---|---|---|
| 0 | 1.000 | 1.000 [1.000, 1.000] | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 2 | 0.980 | 0.981 [0.981, 0.982] | 0.971 | 0.981 [0.981, 0.982] | 0.971 |
| 4 | 0.959 | 0.961 [0.960, 0.962] | 0.947 | 0.961 [0.960, 0.962] | 0.947 |
| 6 | 0.940 | 0.942 [0.941, 0.943] | 0.926 | 0.942 [0.941, 0.943] | 0.926 |
| 8 | 0.920 | 0.922 [0.920, 0.924] | 0.902 | 0.922 [0.920, 0.924] | 0.902 |
| 10 | 0.900 | 0.902 [0.900, 0.904] | 0.879 | 0.902 [0.900, 0.904] | 0.879 |
| 12 | 0.880 | 0.882 [0.881, 0.885] | 0.857 | 0.882 [0.881, 0.885] | 0.857 |
| 15 | 0.850 | 0.853 [0.850, 0.855] | 0.829 | 0.853 [0.851, 0.855] | 0.829 |
| 20 | 0.800 | 0.802 [0.800, 0.806] | 0.777 | 0.802 [0.800, 0.806] | 0.777 |
| 30 | 0.700 | 0.701 [0.697, 0.704] | 0.672 | 0.701 [0.697, 0.704] | 0.672 |
| 50 | 0.501 | 0.500 [0.496, 0.504] | 0.470 | 0.500 [0.496, 0.504] | 0.470 |

### 4.2 Onset jitter (SP-K3 (i))

| sigma ms | x: (i) ms | median, 20 ms | p10 | median, 5 ms | p10 |
|---|---|---|---|---|---|
| 0 | 0.0 | 1.000 [1.000, 1.000] | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 10 | 6.7 | 0.990 [0.988, 0.992] | 0.971 | 0.999 [0.999, 0.999] | 0.995 |
| 20 | 13.4 | 0.964 [0.962, 0.966] | 0.943 | 0.980 [0.978, 0.982] | 0.966 |
| 30 | 19.5 | 0.944 [0.941, 0.947] | 0.919 | 0.959 [0.956, 0.961] | 0.938 |
| 40 | 24.8 | 0.927 [0.924, 0.930] | 0.897 | 0.940 [0.939, 0.943] | 0.913 |
| 50 | 29.3 | 0.914 [0.911, 0.918] | 0.877 | 0.927 [0.924, 0.929] | 0.892 |
| 60 | 32.7 | 0.903 [0.899, 0.908] | 0.862 | 0.914 [0.910, 0.918] | 0.873 |
| 80 | 38.1 | 0.884 [0.878, 0.891] | 0.835 | 0.894 [0.887, 0.899] | 0.844 |
| 100 | 42.3 | 0.867 [0.862, 0.876] | 0.815 | 0.876 [0.870, 0.883] | 0.821 |
| 150 | 49.2 | 0.840 [0.831, 0.849] | 0.775 | 0.845 [0.838, 0.854] | 0.781 |
| 200 | 53.9 | 0.821 [0.812, 0.829] | 0.750 | 0.825 [0.816, 0.833] | 0.757 |
| 300 | 59.2 | 0.794 [0.782, 0.800] | 0.718 | 0.797 [0.783, 0.805] | 0.721 |

### 4.3 Global offset, data early (SP-K3 (ii))

| offset ms | x: (ii) ms | median, 20 ms | p10 | median, 5 ms | p10 |
|---|---|---|---|---|---|
| 0 | 0.0 | 1.000 [1.000, 1.000] | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 5 | 5.0 | 1.000 [1.000, 1.000] | 0.959 | 1.000 [1.000, 1.000] | 1.000 |
| 10 | 10.0 | 0.976 [0.965, 0.986] | 0.909 | 1.000 [1.000, 1.000] | 1.000 |
| 15 | 15.0 | 0.924 [0.916, 0.931] | 0.856 | 1.000 [1.000, 1.000] | 1.000 |
| 20 | 20.0 | 0.867 [0.858, 0.875] | 0.792 | 1.000 [1.000, 1.000] | 0.840 |
| 25 | 25.0 | 0.822 [0.816, 0.831] | 0.734 | 0.905 [0.888, 0.946] | 0.772 |
| 30 | 30.0 | 0.795 [0.781, 0.806] | 0.673 | 0.817 [0.806, 0.827] | 0.706 |
| 40 | 40.0 | 0.774 [0.764, 0.789] | 0.648 | 0.775 [0.764, 0.791] | 0.655 |
| 50 | 50.0 | 0.761 [0.752, 0.769] | 0.624 | 0.775 [0.764, 0.791] | 0.648 |
| 60 | 60.0 | 0.732 [0.717, 0.747] | 0.585 | 0.759 [0.751, 0.769] | 0.605 |
| 80 | 80.0 | 0.655 [0.641, 0.671] | 0.493 | 0.692 [0.673, 0.705] | 0.531 |
| 100 | 98.2 | 0.569 [0.553, 0.587] | 0.359 | 0.604 [0.579, 0.621] | 0.374 |
| 150 | 108.7 | 0.477 [0.462, 0.504] | 0.305 | 0.494 [0.470, 0.515] | 0.318 |
| 200 | 68.9 | 0.424 [0.411, 0.442] | 0.263 | 0.428 [0.416, 0.448] | 0.266 |

### 4.4 Global offset, data late (SP-K3 (ii))

| offset ms | x: (ii) ms | median, 20 ms | p10 | median, 5 ms | p10 |
|---|---|---|---|---|---|
| 0 | 0.0 | 1.000 [1.000, 1.000] | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 5 | 5.0 | 1.000 [1.000, 1.000] | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 10 | 10.0 | 1.000 [1.000, 1.000] | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 15 | 15.0 | 1.000 [1.000, 1.000] | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 20 | 20.0 | 1.000 [1.000, 1.000] | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 25 | 25.0 | 1.000 [1.000, 1.000] | 0.957 | 1.000 [1.000, 1.000] | 0.838 |
| 30 | 30.0 | 0.968 [0.959, 0.980] | 0.907 | 0.902 [0.874, 0.928] | 0.771 |
| 40 | 40.0 | 0.860 [0.852, 0.868] | 0.789 | 0.775 [0.766, 0.792] | 0.659 |
| 50 | 50.0 | 0.789 [0.775, 0.800] | 0.667 | 0.775 [0.764, 0.791] | 0.655 |
| 60 | 60.0 | 0.774 [0.763, 0.789] | 0.648 | 0.771 [0.761, 0.784] | 0.636 |
| 80 | 80.0 | 0.729 [0.714, 0.746] | 0.585 | 0.703 [0.690, 0.722] | 0.548 |
| 100 | 98.2 | 0.654 [0.635, 0.669] | 0.493 | 0.625 [0.599, 0.648] | 0.407 |
| 150 | 108.7 | 0.516 [0.501, 0.540] | 0.334 | 0.503 [0.479, 0.524] | 0.329 |
| 200 | 68.9 | 0.435 [0.423, 0.456] | 0.277 | 0.428 [0.416, 0.445] | 0.269 |

### 4.5 Strata (5 ms hop; F / Q candidates, point values; all KPI-G16 dimensions)

Classes with n < 10 are merged into `other` (KPI-G16): decade: `1950` 1, `1960` 6; genre: `electronic` 7, `folk-country` 2, `hip-hop` 2, `soul` 8; language: `english__italian` 2, `english__korean__romaniz` 1, `french` 1, `italian` 2, `italian__english` 1, `spanish` 2, `swedish` 1; vocal: `duet` 4. `genre other` also holds the songs whose genre maps to the KPI-G16 class `other`. A merged class that stays below 10 is listed and marked; it supports no statement. `vocal other` is the duets (first voice only). The 20 ms hop values are under `strata` in the [JSON](vm-08-sensitivity-v1.json).

| Stratum | n | SP-K2 | (i) ms | (ii) early ms | (ii) late ms |
|---|---|---|---|---|---|
| decade 1970 | 28 | 0.898 / 0.949 | 39.7 / 23.7 | 27.6 / 26.0 | 33.9 / 31.3 |
| decade 1980 | 55 | 0.898 / 0.947 | 37.9 / 22.9 | 27.2 / 25.6 | 33.2 / 30.5 |
| decade 1990 | 52 | 0.897 / 0.946 | 38.9 / 22.9 | 23.8 / 21.6 | 28.5 / 26.0 |
| decade 2000 | 53 | 0.897 / 0.948 | 36.8 / 22.5 | 24.0 / 20.7 | 28.8 / 25.1 |
| decade 2010 | 68 | 0.901 / 0.950 | 32.0 / 20.5 | 26.2 / 23.6 | 29.1 / 27.0 |
| decade 2020 | 16 | 0.895 / 0.948 | 31.4 / 18.7 | 27.4 / 26.1 | 33.5 / 31.6 |
| decade other (n < 10) | 7 | 0.908 / 0.951 | 49.9 / 27.3 | 29.2 / 27.1 | 35.6 / 32.8 |
| genre pop | 94 | 0.900 / 0.949 | 33.7 / 20.7 | 26.8 / 25.1 | 32.2 / 29.1 |
| genre rock | 36 | 0.893 / 0.944 | 38.8 / 22.6 | 24.0 / 21.2 | 28.9 / 25.8 |
| genre schlager | 12 | 0.893 / 0.946 | 37.4 / 22.6 | 24.2 / 22.1 | 28.5 / 26.8 |
| genre unknown | 104 | 0.897 / 0.948 | 39.9 / 23.5 | 25.0 / 22.5 | 29.5 / 27.2 |
| genre other | 33 | 0.899 / 0.950 | 36.0 / 22.4 | 26.3 / 23.6 | 31.1 / 28.0 |
| language english | 217 | 0.898 / 0.948 | 36.8 / 22.2 | 25.3 / 22.6 | 30.3 / 27.6 |
| language german | 52 | 0.900 / 0.948 | 35.0 / 21.7 | 25.0 / 22.5 | 29.1 / 27.0 |
| language other | 10 | 0.900 / 0.949 | 39.1 / 22.0 | 28.1 / 26.3 | 34.2 / 31.8 |
| rap rap | 22 | 0.898 / 0.949 | 30.8 / 20.0 | 23.2 / 21.6 | 28.2 / 26.6 |
| rap sung | 257 | 0.898 / 0.948 | 37.1 / 22.3 | 25.6 / 22.8 | 30.2 / 27.6 |
| register high | 144 | 0.898 / 0.948 | 38.0 / 22.8 | 25.1 / 22.5 | 29.4 / 27.2 |
| register low | 135 | 0.898 / 0.948 | 34.1 / 21.5 | 26.3 / 23.6 | 30.5 / 27.7 |
| tempo t1 | 100 | 0.898 / 0.948 | 35.4 / 21.6 | 28.6 / 26.8 | 34.3 / 32.2 |
| tempo t2 | 107 | 0.897 / 0.948 | 35.8 / 22.6 | 26.5 / 25.2 | 32.5 / 29.7 |
| tempo t3 | 72 | 0.898 / 0.948 | 39.4 / 22.1 | 21.1 / 18.2 | 25.3 / 22.6 |
| vocal solo | 275 | 0.898 / 0.948 | 36.4 / 22.1 | 25.3 / 22.6 | 30.1 / 27.5 |
| vocal other (n < 10) | 4 | 0.896 / 0.948 | 37.8 / 23.4 | 27.0 / 25.7 | 33.7 / 31.3 |

### 4.6 Song-share view

SP-K3 states its values as "in a share of songs". VM-08 defines only the median, so this view informs the share and derives nothing. Injection level that 80 % (F margin) / 90 % (Q margin) of songs tolerate, each song judged on its own ratio, 20 ms hop: pitch errors 9.0 / 3.7 % of notes; jitter sigma 44 / 17 ms; offset early 13.2 / 5.9 ms; offset late 32.4 / 25.6 ms. 5 ms hop: pitch 9.0 / 3.7 %; jitter 53 / 26 ms; early 19.4 / 16.5 ms; late 24.0 / 21.5 ms.

## 5. SP-K4

| Level (shift in notes) | SP-K4 syllable share | median SP-K6.S ratio | p10 |
|---|---|---|---|
| 0 | 1.000 | 1.000 | 1.000 |
| 1 | 0.494 | 1.000 | 1.000 |
| 2 | 0.027 | 1.000 | 1.000 |
| 3 | 0.000 | 1.000 | 1.000 |

Scoring rules v0 do not read lyric text, so SP-K6.S is constant while SP-K4 falls from 1 to 0 (all 279 songs). No level of SP-K4 leaves either margin: VM-08 cannot derive an SP-K4 value. SP-K4 serves display (metrics.md SP-K4 basis), which this procedure does not measure. A lyric alignment error that also moves note onsets is covered by SP-K3, not SP-K4.

## 6. SP-K3 under-reads large offsets

Per-song provisional F form (metrics.md SP-K3) on data moved by a known global offset:

| Injected offset | Songs passing | Median SP-K6.S ratio of the passing songs, 20 ms (late / early) |
|---|---|---|
| 150 ms | 56 of 279 | 0.43 / 0.39 |
| 200 ms | 140 of 279 | 0.39 / 0.38 |

Cause: notes are matched by maximum time overlap, so beyond the note spacing a moved note matches a neighbour of its reference note. The candidates in §1 lie far below this region and are not affected. Defect: [#425](https://github.com/naturelle137/UltraStar-nova/issues/425).
