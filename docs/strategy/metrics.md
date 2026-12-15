---
id: metrics
title: Metrics – KPI definitions, measurement procedures, reference conditions, thresholds, validation methods, milestone acceptance
status: approved
version: 0.17
date: 2026-12-15
depends_on: [src-00, src-02, src-03, src-05, src-06, hoshin-top-level, hoshin-song-processing, maturity-levels, ADR-0006, ADR-0009, ADR-0011, ADR-0012, ADR-0013, ADR-0014, ADR-0015, ADR-0016, ADR-0017, ADR-0018, ADR-0040]
traces: [CEO-12, CEO-16, CEO-52, CEO-60, CEO-61, BZ-11, BZ-12, BZ-14, BZ-16, BZ-17, BZ-18, BZ-19, BZ-27, BZ-28, HKS-19, HKS-26, ANA-52, ANA-56, ANA-57, ANA-114, PRV-23, FLD-67, FLD-93, FLD-97, SYS-16, SYS-22, SYS-32]
prefix: KPI- (new metrics KPI-nn; rules KPI-Gnn). Also RC- (reference conditions), LC- (load conditions), AT- (audio test conditions), DS- (data sets), VM- (validation methods), OA- (owner acceptance items), AC- (milestone acceptance checklists), TH- (threshold classes)
---

# Metrics

SSOT for definition, measurement procedure, data set, reference condition and thresholds of every TL-K* (hoshin-top-level §4), SP-K* (hoshin-song-processing §8) and KPI-* (this document). The matrices fix KPI identity only. Level semantics: maturity-levels.md (ML-04, §2, §5). Threshold values in this document are never binding product requirements unless class TH-B-SRC (currently empty, KPI-G10).

## 0. Frame

| ID | Statement | Marker |
|---|---|---|
| KPI-G01 | This document is the SSOT for KPI definitions, procedures and thresholds. Other documents reference KPI IDs; they do not restate values. | [DERIVED ADR-0014] |
| KPI-G02 | Every KPI used by a maturity level has an F threshold (gates L2 and L4) and a Q threshold (gates L5), or the procedure to set them. Q is at least as strict as F. | [SOURCE CEO-12]; [DERIVED ML-04] |
| KPI-G03 | F (proof of technical feasibility) and Q (proof of sufficient product quality) are separate fields in every KPI block (§6). A KPI with only diagnostic use states `F: n/a` / `Q: n/a` with the reason. | [SOURCE CEO-12]; [DERIVED ML-04] |
| KPI-G04 | Product-level KPIs decide; method KPIs (SP-K1..K5) are diagnostics whose thresholds are derived from product KPIs where possible (VM-08). | [SOURCE ADR-0013, FLD-97] |
| KPI-G05 | Reference conditions (§2) and data sets (§3) are part of every threshold. A value measured under another RC/LC/DS does not count against that threshold. | [DERIVED SYS-32, ADR-0009, ML-07] |

## 1. Threshold model

### 1.1 Threshold classes (CEO-12)

| ID | Class | Meaning | Who sets / changes (§11) | Marker on values |
|---|---|---|---|---|
| TH-B-SRC | Binding requirement (product) | Value fixed by a source or a CEO decision. | CEO only | [SOURCE ...] |
| TH-B-QA | Binding requirement (internal quality rule) | Deterministic oracle check: all cases pass (e.g. functional tests, i18n checks). Not a product-performance promise. | agent (ADR-0016) | [DECISION ADR-0016] |
| TH-A | Aspired target | Direction or ideal value with basis in vision or common practice; may be missed without blocking F; a Q miss needs CEO acceptance. | Q: CEO; F: agent | [PROPOSAL] |
| TH-H | Provisional hypothesis | Order-of-magnitude value with a stated basis (literature, common practice, scenario). Replaced when its VM procedure produces a value. | agent (F); CEO confirms if Q of a release milestone | [HYPOTHESIS] |
| TH-X | To be determined experimentally | Value comes from a named procedure (VM-*), run and recorded before the evidence judged against it (ML-R5). | agent runs; CEO confirms if Q of a release milestone | [PROPOSAL] procedure |

### 1.2 Acceptance and statistics rules

| ID | Rule | Marker |
|---|---|---|
| KPI-G06 | Judgement form. (1) Means, medians, shares: F thresholds and TH-H/TH-A Q values are judged on the point estimate, 95 % CI reported. CEO-set Q values (TL-K1, SP-K7, SP-K6, SP-K1, and any further Q value the CEO sets) are judged on the one-sided 95 % confidence bound (lower bound for higher-is-better). (2) Max, every-case, count and percentile forms are judged on the observed value; zero-event criteria state their exposure (rule of three gives the implied bound). (3) Exceptions to "F on the point estimate": relative and non-inferiority criteria (KPI-G07; TL-K1 F, SP-K1 F, SP-K7 F, KPI-13) are judged on their confidence bound. (4) TH-B-QA checks: every case passes (KPI-G13). | [DECISION ADR-0016] |
| KPI-G07 | Non-inferiority and relative comparisons (RC-SIM vs RC-DEV, auto vs classic, progressive vs prepared, candidate vs baseline): paired by song or performance. Pass iff the lower 95 % bound of (candidate − reference) is ≥ −margin (higher-is-better), at F and at Q. | [DECISION ADR-0016] |
| KPI-G08 | Unit of analysis = song (or performance for SP-K6, TL-K6). Per-song values first, then macro aggregation over songs. CI: Wilson interval for shares, song-level bootstrap otherwise (2000 resamples, fixed seed recorded). Note- or frame-pooled (micro) values are diagnostic only. | [DECISION ADR-0016] |
| KPI-G09 | Percentile thresholds use the empirical percentile over all song × repetition samples; with fewer than 20 samples the maximum replaces p90/p95. | [DECISION ADR-0016] |
| KPI-G10 | Class TH-B-SRC is currently empty: no source or CEO decision fixes a numeric KPI value (ANA-52, ANA-114, PRV-23). Audio latency, frametimes, error rates, reliability metrics and separation quality are explicitly unspecified and must not be added tacitly (ANA-56, ANA-57); KPIs for them below are measurement instruments with TH-H/TH-X thresholds. Promotion to TH-B-SRC: CEO only (OQ-19). | [SOURCE ANA-52, ANA-56, ANA-57, ANA-114, PRV-23] |
| KPI-G11 | Anchoring preference: relative criteria (vs classic baseline, vs trivial baseline, vs human take-to-take variability, vs RC-DEV value) before absolute numbers. Absolute numbers only as TH-H with stated basis, or TH-A. | [DERIVED CEO-12] |
| KPI-G12 | Reported per evaluation: n, point estimate, 95 % CI, per-stratum breakdown where DS has strata, residual-bias note (R-07), stamps per KPI-G42. | [DERIVED ML-E2, ML-E3] |
| KPI-G13 | TH-B-QA checks are not versioned KPIs. They are VM-01 suites (§6.4) whose threshold is "suite green on main" (all cases pass), at F and Q. Suite IDs keep the former KPI IDs (KPI-03, KPI-06..09, KPI-12, KPI-14..16) as aliases, so references resolve. B-QA checks outside CI (TL-K8/SP-K9 no-OOM, KPI-11 (a), KPI-05 preservation, KPI-10 F) follow the same all-pass rule. | [DECISION ADR-0016] basis CEO-55 |

## 2. Reference conditions

### 2.1 Catalogue

| ID | Condition | Use | Not valid for | Marker |
|---|---|---|---|---|
| RC-DEV | Development PC unrestricted: i9-10900K 10C/20T, 32 GB, RX 6900 XT, Bazzite-DX (SYS-02..05). | L1 and L2 credit of all KPIs (L2 thresholds per KPI block); ML-P1, ML-P3 exits. | L4/L5 credit (reference-platform claims). | [SOURCE SYS-02..05]; [DERIVED ML-05, SYS-32] |
| RC-DEV dGPU rule | Accuracy KPIs may be computed with dGPU acceleration only if the model variant, weights, precision and parameters are executable on the reference platform and give equivalent results (spot check on 5 songs: per-song KPI difference within CI). dGPU-only variants are never credited (SYS-16). | — | — | [SOURCE SYS-16]; rule [DECISION ADR-0018] |
| RC-SIM | NUC simulation profile on the dev PC (§2.2). Version stamp `rc-sim/<x.y>-calibrated` or `rc-sim/<x.y>-uncalibrated`. | L4, L5, every time/resource/real-time KPI, ML-P2/P4/P5/P6 exits. | Non-simulatable checks (OA-*). | [SOURCE ADR-0009, CEO-60]; parameters [DECISION ADR-0018] |
| RC-SIM-STRESS | RC-SIM with f_core × 0.8 (product CPU share 160 %). | Only when triggered: while RC-SIM is uncalibrated, a real-time KPI (TL-K5, SP-K10, TL-K2) passes with < 20 % margin to its threshold, or any event is observed in a TL-K5 zero-event run. Then report; F must hold. | Credit on its own. | [DECISION ADR-0018] |
| RC-SIM-iGPU | RC-SIM with GPU compute on the iGPU allowed. | Only when a runtime ADR (ML-C20) names iGPU acceleration; always reported next to the CPU-only RC-SIM result. | Sole basis of L4/L5 while the iGPU generation differs from the NUC's (§2.2). | [DECISION ADR-0018] |
| RC-NUC | Real reference NUC, Bazzite gaming mode (Gamescope), owner-operated. | OA-* items at release gates (ML-R7); optional calibration RC-SIM-CAL. | Any agent-run measurement; never blocks L1–L4, ML-T*, ML-P1, ML-P3. | [SOURCE ADR-0009, CEO-61] |

### 2.2 RC-SIM parameters, version 0.2 (uncalibrated)

Mechanisms verified on the dev PC on 2026-11-29: the user systemd instance delegates the cgroup controllers `cpu io memory pids` but not `cpuset`. `CPUQuota`, `MemoryMax` and `MemorySwapMax` are enforced in `systemd-run --user --scope`; `AllowedCPUs` is not enforced; `scaling_max_freq` is root-only. UHD 630 is enumerated at PCI 00:02.0 (`/dev/dri/renderD128`, vendor 0x8086), next to the RX 6900 XT (`renderD129`). PipeWire defaults: 48 kHz, quantum 1024. [DERIVED observation]

| Parameter | Value v0.2 | Rootless mechanism | Basis | Marker |
|---|---|---|---|---|
| Reference model | ASUS NUC RNUC14MLK2500002 with Intel N250 (NUC 14 Essential class): 4 cores / 4 threads (E-cores), up to 3.8 GHz, 6 W TDP, integrated Intel graphics. | — | Exact SKU not found in published listings (search 2026-11-29); nearest published SKU RNUC14MNK2500002 = NUC 14 Essential, N250, 4C/4T. CPU fixed by the CEO (ADR-0018). | CPU [DECISION ADR-0018] |
| CPU set | 4 logical CPUs on distinct physical cores, no SMT sibling: CPUs 2–5 (siblings 12–15 kept free of measured or harness load). | `taskset -c 2-5` as the scope's command prefix | 4C/4T (N250); topology `lscpu -e` (cores 0–9, siblings 10–19). | count [DECISION ADR-0018]; mechanism [DERIVED] |
| CPU throughput | Product CPU share `4 × f_core × 100 %`; f_core = 0.5 → 200 %. Set by the ballast (next row); runs without ballast use `CPUQuota` at the same value with `CPUQuotaPeriodSec=10ms`. | ballast; without it `-p CPUQuota=200% -p CPUQuotaPeriodSec=10ms` | f_core = per-core throughput ratio NUC/dev. Basis: an E-core at its sustained clock under a 6 W TDP vs a Comet Lake core at about 4.8 GHz all-core; Intel describes this E-core class as roughly Skylake-class IPC. Ratio estimated at about 0.6 and rounded down to be conservative. | [HYPOTHESIS] until RC-SIM-CAL |
| Ballast | One spinner per CPU 2–5 that, from the start of every 10 ms period (common clock grid), uses `1 − f_core` = 5 ms of CPU time and then sleeps; every product thread therefore runs at f_core whatever the thread count. A quota alone does not slow a single thread until the group quota is exhausted, so a ballast run has no `CPUQuota`. The spinners sit in a sibling cgroup of the product inside the delegated scope (`cpu.weight` 10000 against 25) with a 0.1 ms EEVDF slice; their CPU time is part of the scope's `cpu.stat` and recorded separately. The run is invalid if they got less than 90 % of that share (0.45 of the product CPUs). B-CAL v0 runs without ballast (§2.3). | `-p Delegate=yes`, child cgroups, `sched_setattr` (rootless, Linux ≥ 6.12); `[ballast]` in rcsim-v0.2.toml | cgroup v2 cpu.weight; EEVDF; evidence [rc-sim-v0.2-gang-ballast](../evidence/reports/rc-sim-v0.2-gang-ballast.md) | mechanism [DECISION ADR-0018]; fidelity [HYPOTHESIS] (R-19) |
| Optional clock cap | Per-CPU `scaling_max_freq` on CPUs 2–5 via a one-time owner sudo rule; non-blocking (OQ-21). If granted, it complements or replaces the ballast; the profile version changes. | sudo rule (owner) | ADR-0009 "clock cap" | [PROPOSAL]; [OPEN] OQ-21 |
| CPU clock cap | Not applied. | Ballast or quota approximation (ADR-0009 "clock cap or quota"). | root-only | [DERIVED] |
| RAM | `MemoryMax=12G`, `MemorySwapMax=0` for the whole product process tree (game + preparation workers). | `-p MemoryMax=12G -p MemorySwapMax=0` | 16 GB (SYS-09) minus about 4 GiB reserve for the Bazzite gaming-mode stack (OS, Gamescope, Steam client). Reserve measured in RC-SIM-CAL step 1. | reserve [HYPOTHESIS]; 16 GB [SOURCE SYS-09] |
| GPU (rendering) | iGPU UHD 630 only; dGPU hidden from the product. | Mesa device selection of the Intel render node (env var per graphics API; variables recorded by DR-EX01 (DR-N07a), fixed by DR-AD01). Enumeration test in KPI-11 (a): "absent" = absent from Vulkan enumeration in scope (`MESA_VK_DEVICE_SELECT=<vendor>:<device>!`); the dGPU render node stays visible rootless. | SYS-10, SYS-16; ADR-0018 | [DERIVED] |
| GPU (compute) | CPU-only by default; RC-SIM-iGPU variant per §2.1. | Runtime device restriction (DR-AD06). | UHD 630 (Gen9.5) is not the NUC's iGPU generation, so iGPU numbers are indicative only. | [HYPOTHESIS] |
| Display / UI | Nested Gamescope window 1920×1080 at 60 Hz for runtime load conditions. | `gamescope -W 1920 -H 1080 -r 60 -- <game>` inside the scope | SYS-12, SYS-21, ML-F3 | [PROPOSAL] |
| Audio | Dev-PC PipeWire, 48 kHz; product-chosen quantum recorded (AT-01). | — | — | [DERIVED observation] |
| Storage I/O | Not limited. | — | NUC storage type unknown; revisit after RC-SIM-CAL. | [PROPOSAL] |
| Scope membership | Every measured process runs on the host inside the scope for the whole run; membership sampled via /proc/<pid>/cgroup (KPI-11 (a)). | host execution, PID check | Container-exec (distrobox) and sandbox launchers (Flatpak) place processes outside the scope (observed 2026-11-29; R-25). | [DECISION ADR-0021] |
| Harness placement | Harness and loggers outside the scope on CPUs 6–9. | `taskset -c 6-9` | Avoid perturbing measured workload. | [PROPOSAL] |
| Host hygiene | No job exclusivity: agent work on the dev PC continues. Non-scope CPU use is sampled during the run (per-process accounting; RC-DEV: host CPU minus the run's own scope, 5 s samples; mean and 5 s peak recorded per run). A run is **busy** if non-scope use averages > 10 % of the host's 20 CPUs, or (RC-SIM) > 10 % on CPUs 2–5 or their siblings 12–15 (no cpuset, so host processes can use CPUs 2–5; R-19). (a) TL-K5 and TL-K6 (RC-DEV and RC-SIM): foreign load can only add events or score spread, so a busy run counts fully: its exposure, events and replays add like those of any other run, and these runs need no quiet host. A result that misses F only through a busy run (a TL-K5 event inside a 5 s sample above 10 %; a TL-K6 replay of a busy run that widens a range above F) may be re-measured only when the verdict depends on it: the affected pass is repeated in a run that is not busy, and the repeat replaces it whatever its result. (b) All other runs: a busy run is invalid and is repeated. B-CAL runs (`usn-rcsim bcal`, KPI-11 (b)) use 3 % for both figures: load within 10 % slowed B-CAL v0 by about 10 % (ADR-0018). Long exposures (TL-K5 Q, SP-K10 Q) may be split across runs; exposures and counts add. Long runs are scheduled overnight. | /proc sampling by the harness | Reproducibility (KPI-11) without locking the dev PC; (a): a pass under extra load is the harsher condition, and real-load validity comes from L4 (RC-SIM) and L5 | limits [PROPOSAL]; (a) [DERIVED] |

Whole-profile invocation (reference form; harness wraps it):
`systemd-run --user --scope -p Delegate=yes -p MemoryMax=12G -p MemorySwapMax=0 <wrapper>`. The wrapper splits the scope into the cgroups `ctl` (itself), `product` and `ballast`, starts one ballast spinner per CPU 2–5 in `ballast`, runs `taskset -c 2-5 <product command>` in `product`, and stops the ballast at exit. Without ballast the scope gets `-p CPUQuota=200% -p CPUQuotaPeriodSec=10ms` instead of the delegation. [DECISION ADR-0018]

### 2.3 RC-SIM calibration (RC-SIM-CAL; optional, non-blocking)

| Step | Content | Marker |
|---|---|---|
| 1 | Owner runs a provided script on the real NUC (once, at a time of the owner's choice or bundled with the first release gate, OA-19). It records `lscpu`, `free -m` idle in gaming mode, iGPU device ID, storage capacity and type. This sets the RAM reserve and checks the N250 spec. | [SOURCE ADR-0009]; steps [PROPOSAL] |
| 2 | The same script runs benchmark B-CAL. v0 (until ML-C16 ≥ L1): stand-in workload = CPU-only inference of an ML-T1 strand candidate model on 3 freely licensed DS-FIX songs, plus a single-thread reference kernel and a multi-thread CPU micro-benchmark. v0 runs without the ballast (definition `bcal-v0.1`, ADR-0018): quota, affinity and memory limits only. v1 (from ML-C16 ≥ L1): the product's preparation pipeline on the same songs plus the micro-benchmarks. The agent runs the same B-CAL version in RC-SIM. | [PROPOSAL] |
| 3 | Calibration factor c = t_NUC / t_SIM on the B-CAL workload (v1 preferred, v0 until then). If abs(c − 1) > 0.1, then f_core_new = f_core / c and the version becomes `rc-sim/1.0-calibrated`; otherwise only the stamp becomes calibrated. | [PROPOSAL] |
| 4 | A profile version change does not drop credits immediately. L4/L5 credits evidenced under an older profile are re-evidenced at the next milestone exit (KPI-G44). | [DECISION ADR-0016] |

### 2.4 Load conditions

| ID | Load condition | Composition | Used by | Marker |
|---|---|---|---|---|
| LC-0 | Standalone preparation | Product preparation of one song or a queue; game UI idle at song list; no playback. | MD1/MD2 preparation KPIs (SP-K8, SP-K9 standalone), ML L4@MD2 | [DERIVED maturity-levels §2.1 L4] |
| LC-U | Library UI load | Game UI running; library operations (import, rescan, search, navigation); no playback. | KPI-03, KPI-04, KPI-06 | [PROPOSAL] |
| LC-1 | Runtime | Full-song playback with lyrics/notes display at 1080p60 (RC-SIM display), microphone capture (AT-02 or AT-03), live pitch detection, scoring active. | ML-C1/C2/C3/C18 L4, ML-P2 exit | [DERIVED maturity-levels §2.1 L4] |
| LC-2/MD2 | BZ-19 with background preparation | LC-1 plus background preparation of a queue of ≥ 2 other songs running in the same scope at product default priority. | ML-P4 exit, L5[P4] | [SOURCE BZ-19]; composition [DERIVED ML-P4] |
| LC-2/MD3 | BZ-19 progressive | LC-1 on a first-loaded song whose data is generated progressively during play. | ML-C16 L2@MD3 spike (ML-F12), L4/L5@MD3, ML-P5 | [SOURCE BZ-19] |
| LC-2/MD4 | BZ-19 streaming | LC-1 with streaming generation of all data, no whole-song pre-pass. | ML-P6 | [SOURCE BZ-19, BZ-15] |

### 2.5 Audio test conditions

| ID | Condition | Content | Marker |
|---|---|---|---|
| AT-01 | Format | 48 kHz (PipeWire default on dev PC), mono capture; product buffer/quantum recorded in every report. | [DERIVED observation] |
| AT-02 | Digital injection (virtual loopback) | A PipeWire virtual source plays a WAV (DS-SYN, DS-REC-R, DS-REC-I) as the product's microphone input; the output is captured from the sink monitor. Deterministic input. Measures the software path; excludes converters and device latency. Default for automated runs. | [PROPOSAL] |
| AT-03 | Electrical loopback | Cable from the dev-PC audio output to the input of the audio interface the product uses. Measures device round-trip latency, device-level dropouts and latency-compensation validity. Needs a one-time owner setup (OQ-18, asked only per GOV-HQ4); until then KPIs fall back to AT-02 plus backend-reported device latency, marked as such. | [PROPOSAL]; [OPEN] OQ-18 |
| AT-04 | Acoustic, real device | Owner's microphone and speakers at RC-NUC; OA items only; microphone model recorded (AT-05). | [SOURCE ADR-0009, SYS-22] |
| AT-05 | Reference microphone | The microphone the owner uses for karaoke; recorded in the OA record; not needed for automated runs. | [PROPOSAL] |

## 3. Data sets

| ID | Data set | Content and construction | Location | Marker |
|---|---|---|---|---|
| DS-FIX | CI fixtures | Synthetic songs (generated tones and synthetic voice from generated note sequences; generated .txt incl. variants and defects). Plus freely licensed songs whose licence passes the third-party checklist (no NC/ND). Includes the DS-FIX sync song (click markers at known song times) and B-CAL songs. | repo | [SOURCE ADR-0006]; content [PROPOSAL] |
| DS-CUR | Curated reference subset | Built from the corpus by the result-independent screening of SP-C3 (ADR-0012). Stratified by language, decade, genre, tempo class, vocal style, voice register, solo/duet. | USN_CORPUS_DIR (manifest lyric-free in repo) | [SOURCE ADR-0012] |
| DS-DEV / DS-HO | Dev / held-out split of DS-CUR | Random split with fixed seed, balanced over the class shares of every KPI-G16 stratum (vocal style as solo/duet and rap share separately), frozen as `split/vN` (song-ID hashes, committed lyric-free). Size: n_HO = max(100, round(0.3 × n_CUR)), capped at round(0.5 × n_CUR); rest = DS-DEV. With n_HO = 100 a share has a worst-case 95 % CI half-width of about ±0.10. | idem | [SOURCE ADR-0012]; sizes [PROPOSAL] |
| DS-GATE-C | Frozen gate song list (non-ground-truth corpus KPIs) | 30 corpus songs (classic .txt + audio), stratified by duration, decade, tempo class; frozen as `gate-c/vN`; needs no curation (ML-D02 c). Used for TL-K2/K5/K6/K7 on classic songs and KPI-02 sample checks. | idem | [DERIVED ML-D02]; size [HYPOTHESIS] |
| DS-RSS | Representative song stock (BZ-11) | RSS-0 and RSS-U, see §3.1. | idem / owner library | [DECISION ADR-0017] |
| DS-SYN | Synthetic performances | Rendered from a song's classic .txt: perfect performance (harmonic tone with light vibrato at reference pitch, transposed into a chosen voice register, exact timing). Graded error families: share of notes detuned by 300 cents (30 %, 60 %, 100 %); timing shift by +1, +2, +4 UltraStar beats; silence. Also pure tone sequences with exact f0/onsets for TL-K3.S/K4.S. | generated locally; fixtures in repo | [PROPOSAL] |
| DS-REC-R | Repeatable vocal recordings | ≥ 10 sung recordings (agent-made or synthetic voice) on ≥ 5 DS-GATE-C songs; fixed WAVs replayed via AT-02/AT-03. Sung reference f0 and onsets come from a frozen offline reference tracker that is distinct from the live method under test (screening-tool rule analogous to ADR-0012), with high-confidence frames only, spot-checked. | USN_WORK_DIR | [DERIVED ML-D07]; content [PROPOSAL] |
| DS-REC-I | Independent vocal performances | Licence-admissible singing dataset (eval-only, DR-DS03) or, if none fits, takes by the owner per VM-07 (condition GOV-HQ4; volunteers may add). Target size: ≥ 20 solo songs from DS-HO, ≥ 2 takes per singer-song, ≥ 1 singer (prefer ≥ 3, mixed registers), ≥ 4 deliberately poor takes. | USN_WORK_DIR, never committed | [DERIVED OQ-16, ML-D16]; protocol [PROPOSAL] |
| DS-LIB-SCALE | Synthetic large libraries | Generated metadata (artist/title/genre/language/year incl. diacritics, duplicates) with tiny audio stubs and valid synthetic .txt; sizes 500 and 5,000 entries; 10,000 only when triggered (owner collection > 5,000 songs, or KPI-04 at 5,000 within 2 × of its Q limit). Scale basis: VIS-24 "thousands of songs". | generated locally (generator in repo) | [DERIVED VIS-24]; sizes [PROPOSAL] |
| DS-LIB-FAULT | Fault-injection library | Catalogue: missing audio, missing/extra referenced files, duplicate songs, invalid encodings (non-UTF-8 .txt), malformed headers/notes, unreadable files, symlink loops, non-ASCII/long paths, zero-length audio, files added/removed/modified between scans. Each entry has an oracle verdict. | repo (synthetic) | [PROPOSAL] |
| DS-MT | Licence-admissible multitrack set | Stems + mixes for objective separation metrics (SP-K1 diagnostic); eval-only, recorded in the third-party register (checklist item 4). Optional; R-14. | outside repo unless licence allows | [SOURCE docs/legal/third-party.md]; [PROPOSAL] |
| DS-LISTEN | Listening sample | 20 excerpts of 30 s (chorus with lead vocal), stratified from DS-HO (gate) or DS-DEV (threshold setting). | USN_WORK_DIR | [PROPOSAL] |
| DS-Q | Search query set | Generated from library metadata per class: exact title, exact artist, prefix ≥ 3 chars, case/diacritics-insensitive, multi-word; fuzzy/typo class separate. Each query has an oracle result set. | generated (generator in repo) | [PROPOSAL] |

### 3.1 Representative song stock (BZ-11)

| ID | Element | Content | Marker |
|---|---|---|---|
| KPI-G15 | RSS-0 (corpus proxy; from ML-P3) | RSS-0 = DS-HO with audio as the only song input. The classic .txt is withheld from the pipeline and used only as ground truth. Lyrics variants per OQ-13: V0 audio file only (recognition needed), V1 audio with lyrics tags already embedded in the corpus audio file (not constructed or edited; reported only for songs that carry such a tag, n stated), V2 audio plus plain lyrics text derived from the .txt (timing stripped). Headline variant: CEO via OQ-13; all three are reported. | [DECISION ADR-0017]; variants [OPEN] OQ-13 |
| KPI-G16 | Strata | Language (#LANGUAGE header or automatic detection), decade (#YEAR or audio tag; "unknown" stratum), genre (first #GENRE entry mapped by keyword to pop, rock, hip-hop, electronic, soul, folk-country, schlager, other; empty = "unknown"), tempo class (#BPM folded into 70–180 by halving/doubling; audio beat tracking where #BPM is missing or implausible: < 90, 90–120, 120–150, > 150), vocal style (solo/duet; rap/freestyle share ≥ 10 % of notes), voice register (median MIDI pitch of normal/golden notes as notated: low < 67, high ≥ 67; octave notation is the author's, so this is not the singer's voice type). Proportional allocation from DS-CUR. Headline = unweighted share over RSS-0 (corpus-composition weighting). Strata with n < 10 are merged into "other" for reporting and for split balancing. | [DECISION ADR-0017]; class boundaries [PROPOSAL] |
| KPI-G17 | Known bias of RSS-0 | The corpus contains songs someone authored UltraStar files for. It skews toward popular, singable and probably German/English songs, so it represents "songs people want to sing", not arbitrary music libraries. This is recorded with every TL-K1 report (R-07 residual-bias note). | [DERIVED CEO-05] |
| KPI-G18 | RSS-U (user-library stock; only when triggered: an owner music collection beyond the corpus is available and the cto schedules it, at the earliest at ML-P4) | Enumerate MP3/WAV/FLAC files (ANA-18). Exclude by rule: duration < 60 s or > 15 min, spoken-word genres, files tagged instrumental. Stratified random sample, n ≥ 50, seeded, by genre tag, decade and language where known. No ground truth: playability is judged by readiness verdict plus owner spot check of ≥ 15 songs (OA-15). Only aggregated, lyric-free results are committed; file lists stay local. | [DECISION ADR-0017]; sizes [PROPOSAL] |
| KPI-G19 | Domain-shift check (only when triggered, with RSS-U) | When both exist, TL-K1(RSS-U) − TL-K1(RSS-0) is reported with CI. A shift outside CI triggers a cto review of the RSS-0 strata. | [PROPOSAL] |

### 3.2 Manual-intervention counting rule (BZ-11; closes the SP-A4.3 counting point)

| ID | Rule | Marker |
|---|---|---|
| KPI-G20 | A song counts toward TL-K1 only if the only per-song user actions are: place the file in the song folder, select it, start it. A single generic UI confirmation that the product's normal flow requires for every song (e.g. "prepare now" without per-song input) also counts as allowed. | [DECISION ADR-0017] basis BZ-09, BZ-11 |
| KPI-G21 | Manual (song excluded from the share): supplying a .txt or instrumental (SP-F2); editing notes, lyrics or timing; per-song offset/GAP/tempo adjustment (SP-A4.3); external-editor round trip (SP-F8); re-running preparation with changed per-song parameters; choosing a fallback that requires input; any agent intervention during evaluation. | [DECISION ADR-0017] |
| KPI-G22 | Not manual: global settings applied to all songs (audio device, latency calibration, UI language, difficulty). Lyrics input counts per OQ-13 (variants V0..V2, KPI-G15). | [DECISION ADR-0017]; lyrics [OPEN] OQ-13 |

## 4. Operational readings of the BZ success criteria (ADR-0017)

| BZ | Source wording | Operational reading | KPI | Marker |
|---|---|---|---|---|
| BZ-11 | Share of a representative song stock playable without manual interventions | Share of DS-RSS whose readiness verdict is playable or playable-reduced, that is actually playable per the oracle, with no manual intervention (KPI-G20..G22). | TL-K1 (+ SP-K7) | [SOURCE BZ-11]; reading [DECISION ADR-0017] |
| BZ-12, BZ-28 | Time from song selection to first singable line, also first-loaded | System-attributable wait from the confirming selection input until the first singable line is due with its data ready. The song's own intro is subtracted, because the intro is music, not waiting. The literal BZ-28 interval is always reported as TL-K2.raw. Measured per cache state and processing mode. | TL-K2 | [SOURCE BZ-12, BZ-28]; reading [DECISION ADR-0017] |
| BZ-16 | Timing and pitch deviation vs reference data | Two readings, both measured. G = generated song data vs reference data (auto-prepared songs; F3 side). S = sung input as detected by the game vs a known reference (all songs incl. classic; runtime side; measured under BZ-19). | TL-K3.G, TL-K4.G; TL-K3.S, TL-K4.S | [SOURCE BZ-16]; reading [DECISION ADR-0017] |
| BZ-17 | Audio dropouts | Playback underruns and capture overruns reported by the audio backend, plus audible discontinuities detected in the captured output. | TL-K5 | [SOURCE BZ-17]; reading [DECISION ADR-0017] |
| BZ-18 | Score deviation on repeated playback of the same vocal recording | Spread of scores over repeated replays of one fixed recording. Two injection paths: digital (TL-K6.D) and electrical loopback (TL-K6.L). Acoustic replay only in OA. | TL-K6 | [SOURCE BZ-18]; reading [DECISION ADR-0017] |
| BZ-19 | Simultaneous model processing, playback, recording | LC-2 (§2.4). Before ML-P4 no model processing runs during play, so ML-P2 uses LC-1 (BZ-19 partial, ML-P2 "BZ advanced"). | all BZ2 KPIs | [SOURCE BZ-19]; [DERIVED ML-P2] |
| BZ-14 | Synchronous instrumental, display and scoring over the whole song | Audio↔display offset and audio↔scoring drift over the whole song. | TL-K7 | [SOURCE BZ-14]; [DERIVED TL-K7] |

## 5. KPI index

Classes: B-SRC / B-QA / A / H / X per §1.1. B-QA rows marked "suite" are VM-01 suites (§6.4, KPI-G13). "CEO" = the Q value needs CEO confirmation (KPI-G31). Level use per maturity-levels.md §5.

| ID | Name | Unit | Used by (ML) | F class | Q class | CEO |
|---|---|---|---|---|---|---|
| TL-K1 | Auto-playable share | share | ML-C15 L4/L5, ML-P3 (measured), ML-P4 | H (NI margin) | X | yes |
| TL-K2 | Time to first singable line | s | ML-C4 L2/L4/L5, ML-C16 L5, ML-P2/P4/P5/P6 | H | H (P, MD3), A (MD4) | yes |
| TL-K3.G | Timing deviation, generated data | per SP-K3 | ML-C15 L5, ML-P3 report | → SP-K3 | → SP-K3 | no |
| TL-K3.S | Timing deviation, sung input | ms | ML-C2 L4/L5 (L2 reported), ML-C3 L5 | H | H | yes |
| TL-K4.G | Pitch deviation, generated data | per SP-K2 | ML-C15 L5, ML-P3 report | → SP-K2 | → SP-K2 | no |
| TL-K4.S | Pitch deviation, sung input | share | ML-C2 L2/L4/L5, ML-C3 L5 | H | H | yes |
| TL-K5 | Audio dropouts | events/h | ML-C1, ML-C9 L4, ML-C16, ML-C18, all release exits | H | A | yes |
| TL-K6 | Scoring reproducibility | % of max score | ML-C3 L2/L4/L5, ML-P1/P2/P4 | H | H → X refinement | yes |
| TL-K7 | Synchronicity offset and drift | ms | ML-C1 L2/L4/L5, ML-P1/P2/P4 | H | H | yes |
| TL-K8 | Resource fit | bytes, share | ML-C4/C5/C6 L4, ML-C21 L4, all release exits | B-QA (no OOM) + H | H (RAM), X (storage) | yes |
| SP-K1 | Accompaniment quality | dB proxy, ACR | ML-C11 L1/L2/L5 | X (relative) | X (listening) | yes |
| SP-K2 | Pitch accuracy (generated) | share | ML-C11/C12 L2/L4/L5 | X (VM-08) | X (VM-08) | no |
| SP-K3 | Note timing accuracy (generated) | ms | ML-C11/C12 L2/L4/L5 | X (VM-08) | X (VM-08) | no |
| SP-K4 | Lyrics alignment accuracy | share | ML-C11/C13 L2/L4/L5 | H | H | no |
| SP-K5 | Lyrics recognition accuracy | WER/CER | ML-C14 | X (downstream) | X (owner) | no |
| SP-K6 | Scoring fit | % of max score, ρ | ML-C12 L5, ML-C15 L2/L5, ML-P3/P4 | X (anchored) | X (anchored) | yes |
| SP-K7 | Readiness calibration | share | ML-C9 L2/L5, ML-C15 L2/L4/L5 | X (relative) | X | yes |
| SP-K8 | Processing time | RTF | ML-C11..C16 L4@MD2, ML-C16 L2 | H | X | yes |
| SP-K9 | Resource demand of preparation | bytes, share | ML-C11..C16 L4, ML-C20 L4 | B-QA + H | H | no |
| SP-K10 | Live headroom | RTF, events | ML-C11..C16 @MD3/MD4, ML-P5/P6 | H | H + A | yes |
| KPI-01 | Audio latency | ms | ML-C2 L4/L5, ML-C18 L4/L5 (L1/L2 reported) | H | H | yes |
| KPI-02 | Classic parse/playable share | share | ML-C5 L2/L5 | H | A | yes |
| KPI-03 | Library import robustness (VM-01 suite, §6.4) | suite | ML-C6 L2/L4/L5 | B-QA | B-QA | no |
| KPI-04 | Library responsiveness at scale | ms, s | ML-C6/C7/C8 L2/L4/L5 | H | H, X (import) | yes |
| KPI-05 | Metadata coverage | share | ML-C8 L2/L5 | B-QA (preservation) | X | yes |
| KPI-06 | Search correctness (VM-01 suite, §6.4) | suite | ML-C7 L2 | B-QA | B-QA | no |
| KPI-07 | Readiness-state correctness (VM-01 suite, §6.4) | suite | ML-C9 L2, ML-C15 L3 | B-QA | B-QA | no |
| KPI-08 | Controller operability coverage (VM-01 suite, §6.4) | suite | ML-C17 L2/L3, ML-C7 L3 | B-QA | B-QA | no |
| KPI-09 | i18n completeness (VM-01 suite, §6.4) | suite | ML-C22 L2/L3/L5 | B-QA | B-QA | no |
| KPI-10 | Scoring validity | pass/fail | ML-C3 L2 | B-QA | B-QA + OA | no |
| KPI-11 | Simulation profile fidelity and reproducibility | pass, CV | ML-C19 L2/L3/L4 | B-QA + H | n/a | no |
| KPI-12 | Evaluation harness validity (VM-01 suite, §6.4) | suite | ML-C23 L2/L3 | B-QA | B-QA | no |
| KPI-13 | Progressive vs prepared non-inferiority | Δ | ML-P5, ML-C16 L5@MD3 | H | H | yes |
| KPI-14 | Install and build reproducibility (VM-01 suite, §6.4) | suite | ML-C21 L2/L3/L5 | B-QA | B-QA | no |
| KPI-15 | Game-flow completeness (VM-01 suite, §6.4) | suite | ML-C4 L2/L3 | B-QA | B-QA | no |
| KPI-16 | Song-data export validity (VM-01 suite, §6.4) | suite | ML-C15 L1/L2 | B-QA | B-QA | no |

## 6. KPI definitions

Block schema: `id, version, name, measures, unit, procedure, data, conditions, aggregation, F, Q, tolerance, responsible, evidence, used_by, marker`. F/Q entries: `value, class, basis, marker`. Roles per hoshin-top-level §5. "Produce" = role that runs the measurement.

### 6.1 Top-level KPIs (TL-K)

```yaml
id: TL-K1
version: 2
name: Auto-playable share
measures: Share of the representative song stock that becomes actually playable without manual intervention (BZ-11).
unit: share [0..1]; Wilson 95% CI; reported per lyrics variant V0/V1/V2 and per stratum; split into full (verdict playable) and reduced (verdict playable-reduced); an auto song scored in contour mode (ADR-0040) is reduced by definition (flag SCORING_CONTOUR), so the full share needs note scoring.
procedure:
  - Input DS-RSS (RSS-0: DS-HO audio only, .txt withheld; RSS-U per KPI-G18). Lyrics input per variant (KPI-G15).
  - Drive the product through its normal flow via the test-automation interface (development-roadmap.md DR-IF10); no per-song parameters (KPI-G20..G22). Mode and conditions per `conditions`.
  - Record the readiness verdict per song (playable / playable-reduced / fallback / failed; SP-A4.5).
  - Actually-playable oracle AP for RSS-0 songs. AP holds iff (a) SP-K6.S perfect-performance score ratio >= theta_a (for a song scored in contour mode: SP-K6.S:c, same theta_a), and (b) for variants with lyrics, the SP-K4 line-level share (line starts within ±0.5 s) >= theta_b, and (c) no blocking defect (accompaniment present and decodable, data covers the whole song).
  - For RSS-U songs, AP = the owner spot-check verdict (OA-15).
  - TL-K1 = count(verdict in {playable, playable-reduced} AND AP AND no manual intervention) / n. The headline counts both verdicts (KPI-G31 default); the full share and the reduced share are reported separately, never merged into one number. A song corrected through the classic .txt path (ML-A7) is a manual intervention and is not counted.
data: DS-RSS
conditions: ML-P3 = RC-DEV @MD1. ML-C15 L4@MD2 = RC-SIM, preparation under LC-0. L5[P4] = RC-SIM, preparation under LC-2/MD2.
aggregation: song-level binary; share over songs (KPI-G08).
oracle_thresholds:
  theta_a, theta_b:
    class: X
    procedure: >
      VM-10 oracle calibration. The owner labels >= 20 auto-prepared DS-DEV songs as playable or not
      (OQ-20). Thresholds maximise agreement (Youden index) on DS-DEV and are frozen before any
      held-out run.
    provisional: theta_a = 0.90, theta_b = 0.80
    provisional_basis: >
      theta_a = the VM-08 F margin for SP-K6.S (median ratio >= 0.90), applied per song.
      theta_b: >= 80% of line starts visible in time (weak basis). Used only until calibration.
    marker: "[HYPOTHESIS] provisional; procedure [PROPOSAL]"
F:
  value: >
    Paired non-inferiority vs the ML-P3 RC-DEV held-out value of the same method version
    (margin 0.05 absolute), and SP-K7 F holds.
  class: H
  basis: >
    L4 = the L2/L3 quality is retained inside the budget (ML §2.1). The 0.05 margin is about half the
    worst-case CI half-width at n_HO = 100.
  marker: "[HYPOTHESIS]"
Q:
  value: >
    TH-X. The cto proposes a value from the ML-P3 and ML-P4 held-out distributions, per-stratum results
    and OA-15. The CEO decides (OQ-10). Direction per VIS-14 ("nearly any song"); no number exists.
  class: X
  marker: "[PROPOSAL] procedure; [OPEN] value OQ-10"
tolerance: KPI-G06 (Q judged on the lower 95% bound).
responsible: produce qa; diagnose researcher; Q proposal cto; Q decision CEO.
evidence: ML-E3 (+ ML-E4 in profile); ML-E6 (OA-15) at ML-P4.
used_by: ["ML-C15 L4@MD2", "ML-C15 L5[P4]", "ML-P3 (measured)", "ML-P4"]
marker: "[SOURCE BZ-11]; reading [DECISION ADR-0017]"
```

```yaml
id: TL-K2
version: 1
name: Time to first singable line
measures: System-attributable wait between confirming a song and its first singable line (BZ-12, BZ-28).
unit: seconds; median and p90 over song x repetition (KPI-G09).
events (product event log, monotonic clock, ms resolution):
  t_sel: first input that commits to the song in the song list (UI event log). Mandatory intermediate screens after it (confirmation, player setup) count as waiting.
  t_play: first song audio frame rendered to the output device (backend timestamp; validated by loopback onset at AT-02/AT-03 within 10 ms).
  d_intro: song time of the first note of the first singable line, from the song data played.
  t_line1: wall-clock time when the playback position reaches d_intro, provided that line 1 (notes, syllables, accompaniment) was on screen before its first note. If it was not, t_line1 is the moment it appears; the achieved preview time is reported.
definition:
  TL-K2: t_line1 - t_sel - d_intro   # stalls before line 1 included; intro used as lead time does not count as waiting
  TL-K2.raw: t_line1 - t_sel         # literal BZ-28, always reported
variants:
  TL-K2.P: >
    Prepared. Classic song, or auto song with complete cached artefacts (MD2). Game running with the
    library loaded. Song files evicted from the page cache via posix_fadvise(POSIX_FADV_DONTNEED), no
    root needed (headline). P-warm (played within the last 60 s) reported as a diagnostic.
  TL-K2.F@MD1, TL-K2.F@MD2: >
    First-loaded: no artefacts for the song (cache entry deleted), library entry present. MD2 is
    measured with background preparation at 0% progress. Reported only (ML-P3, ML-P4 "first-loaded
    songs wait for preparation, reported").
  TL-K2.F@MD3, TL-K2.F@MD4: First-loaded with progressive / streaming mode.
procedure:
  - >
    >= 20 songs (DS-GATE-C for classic; DS-HO for auto), stratified by duration and intro length,
    3 repetitions each. Selection is driven by the test-automation interface; the product is
    restarted between repetitions only for the cold variant.
  - Conditions per `F`/`Q`.
  - Time-to-list after placing a file in the song folder is not part of TL-K2 (KPI-04.LIST).
F:
  TL-K2.P: {value: "median <= 10 s", conditions: "L2 RC-DEV; L4 RC-SIM LC-1", class: H, basis: "10 s attention limit of response-time guidance (Miller 1968; Nielsen 1993)", marker: "[HYPOTHESIS]"}
  TL-K2.F@MD3: {value: "median <= 10 s", conditions: "RC-SIM LC-2/MD3", class: H, basis: idem, marker: "[HYPOTHESIS]"}
  TL-K2.F@MD1/MD2: {value: n/a, reason: "reported only (ML-P3, ML-P4)"}
  TL-K2.F@MD4: {value: n/a, reason: "ML-F13 decides feasibility first"}
Q:
  TL-K2.P: {value: "p90 <= 5 s", conditions: "RC-SIM, milestone LC (LC-1 at P2, LC-2/MD2 at P4)", class: H, basis: "A prepared song must start at least as fast as the lead-time hypothesis for unprepared songs (BZ-27); otherwise preparation brings no start benefit. Confirmed by OA-04.", marker: "[HYPOTHESIS]; CEO confirms (OQ-10)"}
  TL-K2.F@MD3: {value: "p90 <= 5 s", conditions: "RC-SIM LC-2/MD3", class: H, basis: "BZ-27 lead-time working hypothesis (~5 s)", marker: "[SOURCE BZ-27] hypothesis; CEO confirms"}
  TL-K2.F@MD4: {value: "p90 <= TL-K2.P Q", class: A, basis: "VIS-31 one click; ML-MD4 buffering-scale delay", marker: "[PROPOSAL]"}
tolerance: Timestamp resolution 1 ms; loopback validation of t_play within 10 ms, else the run is invalid. Percentile rule KPI-G09.
responsible: produce qa; event-log instrumentation engineer.
evidence: ML-E2 (L2), ML-E4 (L4/L5), ML-E6 OA-04/OA-18.
used_by: [ML-C4 L2/L4/L5, ML-C16 L5@MD3/MD4, ML-P2, ML-P4, ML-P5, ML-P6]
marker: "[SOURCE BZ-12, BZ-28]; reading [DECISION ADR-0017]"
```

```yaml
id: TL-K3
version: 1
name: Timing deviation vs reference (umbrella; two readings per ADR-0017)
sub:
  TL-K3.G:
    measures: >
      Note and line timing of auto-prepared song data as consumed by the game (after ST4 integration and
      quantisation) vs curated reference .txt.
    procedure: SP-K3 procedure applied to the integrated song data, plus the SP-K4 line-level part for lyrics display.
    data: DS-HO (gate), DS-DEV (L2)
    F: "= SP-K3 F (and SP-K4 F line-level)"
    Q: "= SP-K3 Q (and SP-K4 Q line-level)"
    marker: "[DERIVED BZ-16, ADR-0017]"
  TL-K3.S:
    measures: Onset timing of sung input as detected by the game, mapped to song time after the product's latency compensation, vs known true onsets.
    unit: ms; median signed error (bias), median abs, p95 abs.
    procedure:
      - Inputs DS-SYN tone sequences (exact onsets) and DS-REC-R recordings (reference onsets per DS-REC-R rule) on >= 5 songs.
      - Inject via AT-02; for compensation validity also via AT-03 when available (OQ-18).
      - Read detected note onsets from the scoring engine's event log; e = detected - true (song time).
    conditions: L2 measured and reported (RC-DEV LC-1); F from L4 (ML-C2 L4 'accuracy and latency', RC-SIM LC-1); Q at L5 under the milestone LC.
    F: {value: "p95 |e| <= 100 ms", class: H, basis: "≈ 2 UltraStar beats at #BPM 300 (one beat = 15/#BPM s; tempo-dependent); twice the common 50 ms onset tolerance (mir_eval/MIREX)", marker: "[HYPOTHESIS]"}
    Q: {value: "p95 |e| <= 50 ms and |median e| <= 25 ms", class: H, basis: "≈ 1 beat at #BPM 300 (tempo-dependent); mir_eval/MIREX onset tolerance 50 ms; bias ≈ half a beat at #BPM 300", marker: "[HYPOTHESIS]; CEO confirms"}
    marker: "[SOURCE BZ-16]; reading [DECISION ADR-0017]"
tolerance: KPI-G06; timestamp resolution 1 ms.
responsible: produce qa; scoring/event log engineer.
evidence: ML-E2, ML-E4, ML-E3.
used_by: [TL-K3.S -> ML-C2 L4/L5 (L2 reported), ML-C3 L5, ML-C18 L4/L5 (residual of KPI-01); TL-K3.G -> ML-C15 L5, ML-P3 report]
```

```yaml
id: TL-K4
version: 2
name: Pitch deviation vs reference (umbrella; two readings per ADR-0017)
sub:
  TL-K4.G:
    measures: Note pitch of auto-prepared song data as consumed by the game vs curated reference .txt.
    procedure: SP-K2 procedure applied to the integrated song data.
    F: "= SP-K2 F"
    Q: "= SP-K2 Q"
    marker: "[DERIVED BZ-16, ADR-0017]"
  TL-K4.S:
    measures: Accuracy of the game's live pitch detection of sung input.
    unit: >
      Raw pitch accuracy RPA = share of reference-voiced frames with |error| <= 50 cents (octave errors
      count as errors). Octave-folded RPA, voicing recall and voicing false-alarm rate are reported.
    procedure:
      - Inputs DS-SYN pure tone sequences (exact f0, incl. vibrato) and DS-REC-R sung recordings (reference f0 per DS-REC-R rule).
      - "DS-REC-R: a reference frame counts as voiced only if the injected take sounds at its time (RMS over 10 ms centred on it >= -50 dBFS); other tracker frames are dropped. The tracker window smears note edges into silence (ds-rec-r-v1.md F2)."
      - Inject via AT-02.
      - Compare the product's per-frame pitch output (log) with the reference at matched frames.
    conditions: L2 RC-DEV LC-1 (with playback running from L4 on); L4 RC-SIM LC-1; L5 milestone LC.
    F: {value: "RPA >= 0.90 (sung) and >= 0.98 (synthetic)", class: H, basis: "Clean monophonic f0 tracking is a mature task. The 50-cent tolerance is the mir_eval/MIREX default. Classic scoring tolerance is about ±1 semitone at medium difficulty [HYPOTHESIS: UltraStar Deluxe convention, verify], so 50-cent errors do not change hits.", marker: "[HYPOTHESIS]"}
    Q: {value: "RPA >= 0.95 (sung) and >= 0.99 (synthetic); voicing false-alarm <= 0.05", class: H, basis: idem, marker: "[HYPOTHESIS]; CEO confirms"}
    marker: "[SOURCE BZ-16]; reading [DECISION ADR-0017]"
tolerance: KPI-G06.
responsible: produce qa; pitch method researcher (ML-F2).
evidence: ML-E2, ML-E4.
used_by: [TL-K4.S -> ML-C2 L2/L4/L5, ML-C3 L5; TL-K4.G -> ML-C15 L5, ML-P3 report]
```

```yaml
id: TL-K5
version: 2
name: Audio dropouts
measures: Playback underruns and capture overruns plus audible discontinuities under load (BZ-17, BZ-19).
unit: events per hour of playback; song pass = 0 events.
procedure:
  - >
    Sources (union, de-duplicated: events within 100 ms merged): (1) audio-backend xrun/error counters
    of the product's playback and capture streams; (2) gaps or discontinuities detected in the captured
    output (sink monitor at AT-02, cable at AT-03) by aligning it with the rendered reference: digital
    silence >= 1 ms inside non-silent material, or sample discontinuity; (3) capture buffer timestamp
    discontinuities.
  - Run DS-GATE-C songs (classic) or gate auto songs repeatedly until the exposure in `F`/`Q` is reached.
  - Busy runs count (§2.2 host hygiene (a)).
conditions: L2 RC-DEV LC-1; L4 RC-SIM LC-1 (runtime capabilities) or LC-2 (MD3/MD4, ML-C9 background scheduling); L5 milestone LC; RC-SIM-STRESS only when triggered (§2.1).
aggregation: Poisson rate over total exposure.
F: {value: "<= 1 event per hour, exposure >= 2 h", class: H, basis: "Feasibility = rare, not structural. Structural problems produce many events per song.", marker: "[HYPOTHESIS]"}
Q: {value: "0 events over >= 10 h exposure under the milestone LC (rule of three: 95% upper bound <= 0.3/h)", class: A, basis: "Any audible dropout is a defect in music playback; zero is the natural target (BZ-17). The 10 h exposure is TH-H.", marker: "[PROPOSAL]; exposure [HYPOTHESIS]; CEO confirms"}
tolerance: Exact Poisson CI; rule of three for zero counts (KPI-G06).
responsible: produce qa; audio engineer.
evidence: ML-E2 (L2), ML-E4 (L4/L5); OA-07 (real device).
used_by: [ML-C1 L2/L4/L5, ML-C9 L4, ML-C16 L4/L5@MD3/MD4, ML-C18 L2/L4/L5, ML-P2, ML-P4, ML-P5, ML-P6]
marker: "[SOURCE BZ-17, BZ-19]; reading [DECISION ADR-0017]"
```

```yaml
id: TL-K6
version: 2
name: Scoring reproducibility
measures: Score spread over repeated replays of the same fixed vocal recording (BZ-18).
unit: score in % of the scoring model's maximum (max score 10,000 in classic UltraStar [HYPOTHESIS, verify]); range (max - min) and SD per recording.
sub:
  TL-K6.D: digital injection AT-02 (isolates scoring plus real-time scheduling effects).
  TL-K6.L: electrical loopback AT-03 (adds the real device path; OQ-18). Headline at gates when available, else TL-K6.D marked as such.
procedure:
  - DS-REC-R (>= 10 recordings on >= 5 songs); for each recording 10 replays against classic song data (L2:classic) or auto data (auto scope); same difficulty and settings.
  - Per recording, range and SD; KPI = max range over recordings (headline) and median SD.
  - Busy runs count (§2.2 host hygiene (a)).
conditions: L2 RC-DEV LC-1; L4 RC-SIM LC-1; L5 milestone LC (LC-2/MD2 at P4).
F: {value: "range <= 2% of max score for every recording", class: H, basis: "Below the score differences that change a result between players. A 2% spread is well under a rank tier of classic scoring (tier width about 10% [HYPOTHESIS, verify]).", marker: "[HYPOTHESIS]"}
Q:
  value: "range <= 1% of max score for every recording (TL-K6.L or .D); TL-K6.D aspired 0 (identical scores)"
  class: H (TL-K6.D zero = A)
  refinement: >
    VM-09. When sigma_take (human take-to-take SD on classic data, from DS-REC-I) exists, Q becomes
    median SD <= 0.25 x sigma_take in addition: machine noise is then negligible against human
    variability. The cto records the refined value before the next L5 evidence (ML-R5).
  marker: "[HYPOTHESIS]; refinement [PROPOSAL]; CEO confirms"
tolerance: KPI-G09 (max replaces percentile).
baseline: >
  ML-C3 L2:classic report (ADR-0015 c) = TL-K6 + KPI-10 (+ sigma_take when available). It is the SP-K6
  reference (R-13).
responsible: produce qa; scoring engineer.
evidence: ML-E2, ML-E4; OA-09.
used_by: [ML-C3 L2/L4/L5, ML-P1, ML-P2, ML-P4]
marker: "[SOURCE BZ-18, BZ-19]; reading [DECISION ADR-0017]"
```

```yaml
id: TL-K7
version: 1
name: Synchronicity offset and drift
measures: Offset between audio output and display events, and drift of audio vs the scoring timeline, over the whole song (BZ-14, BZ-20).
unit: ms (signed; + = audio ahead of picture); drift slope ms/min.
procedure:
  - >
    Inputs: the DS-FIX sync song (click markers at known song times, notes and lines at the same times)
    and >= 5 DS-GATE-C songs. For corpus songs the markers are note starts from the .txt; the audio
    output is detected via the loopback onset of an injected marker.
  - >
    Audio timeline: capture the output (AT-02 monitor or AT-03) and detect marker onsets. Display
    timeline: renderer presentation timestamps of note/line start events (present/vblank time logged by
    the product). Scoring timeline: injected input events at known song times, as mapped by the scoring
    engine.
  - Offset per event; drift = linear-regression slope of offset over song time; max |offset| over all events of the song.
conditions: L2 RC-DEV LC-1; L4 RC-SIM LC-1; L5 milestone LC.
F: {value: "audio↔display offset within the ITU-R BT.1359 acceptability window (+90 / -185 ms) for every event of every song; audio↔scoring drift <= 25 ms accumulated over a song", class: H, basis: "ITU-R BT.1359 audio-video sync thresholds; 25 ms ≈ half an UltraStar beat at #BPM 300 (tempo-dependent)", marker: "[HYPOTHESIS]"}
Q: {value: "audio↔display offset: early side (-125 ms) zero events; late side (+45 ms) a rate rule: an event beyond +45 ms is tolerated only if isolated (both neighbouring events of the song within +45 ms); a song fails on any non-isolated late event or any event below -125 ms; Q passes when, over all measured DS-GATE-C songs, the one-sided 95 % exact binomial (Clopper-Pearson) upper bound of the rate of events beyond +45 ms is <= 0.5 % of all events. Audio↔scoring drift <= 10 ms accumulated", class: H, basis: "ITU-R BT.1359 detectability; a single long frame in draw/present after the audio clock was read is a late picture the product cannot compensate (#648); scoring drift well below the TL-K3.S Q bias", marker: "[HYPOTHESIS]; late-side rate rule per CEO decision E41 (#655); CEO confirms"}
tolerance: Timestamp resolution 1 ms; presentation-timestamp uncertainty of one frame (16.7 ms at 60 Hz) stated in the report.
responsible: produce qa; rendering/audio engineer.
evidence: ML-E2, ML-E4; OA-08.
used_by: [ML-C1 L2/L4/L5, ML-P1, ML-P2, ML-P4]
marker: "[DERIVED BZ-14, BZ-20]; thresholds per above"
```

```yaml
id: TL-K8
version: 1
name: Resource fit (whole product)
measures: Peak RAM, CPU, iGPU and storage of the whole product in RC-SIM under the milestone LC vs the reference budget (BZ-19, SYS-15).
unit: memory.peak bytes and share of MemoryMax; CPU usage and throttled-time share (cgroup cpu.stat; product CPU = scope usage minus ballast, per-process accounting); iGPU engine busy share (DRM fdinfo of the product's processes, rootless); storage = install footprint + artefacts per song and per audio minute (bytes, and ratio to source audio size).
procedure:
  - Read the scope cgroup files (memory.peak, memory.events oom_kill, cpu.stat) at the end of each run. Sample DRM fdinfo at 10 Hz.
  - Measure artefact bytes under USN_WORK_DIR per song.
conditions: RC-SIM; LC per milestone (LC-1 at P2; LC-2/MD2 at P4; LC-2/MD3 at P5).
F:
  RAM: {value: "no OOM kill (memory.events oom_kill = 0) and memory.peak <= MemoryMax", class: B-QA, basis: "An OOM kill is a functional failure", marker: "[DECISION ADR-0016]"}
  CPU, iGPU: {value: n/a, reason: "Diagnostic. CPU saturation shows up as TL-K5 / SP-K10 / TL-K2 failures."}
  storage: {value: "reported", class: n/a}
Q:
  RAM: {value: "memory.peak <= 0.85 x MemoryMax", class: H, basis: "Headroom for simulation-vs-device differences and the Steam overlay / OS variance (R-19)", marker: "[HYPOTHESIS]"}
  storage: {value: "TH-X: artefact size per song accepted by the CEO once the NUC storage capacity is known (RC-SIM-CAL step 1); reported as a ratio to source audio size", class: X, marker: "[PROPOSAL] procedure"}
tolerance: Single-run peak; take the maximum over gate runs.
responsible: produce qa.
evidence: ML-E4.
used_by: [ML-C1/C4/C5/C6 L4, ML-C21 L4, ML-P2, ML-P4, ML-P5, ML-P6; budget for ADR-0013 stop rule (KPI-G32)]
marker: "[DERIVED BZ-19, SYS-15, HKS-26]"
```

### 6.2 Song-preparation KPIs (SP-K)

Common rules for SP-K2..K5 [PROPOSAL]:
- Ground truth: curated .txt converted to absolute times (SP-C2).
- Note matching: the global offset (generated minus reference) is estimated first, independently of any matching: peak of the histogram of all pairwise onset differences (10 ms bins, triangular kernel with weights 11 − |k| for |k| ≤ 10 bins; ties: smaller |offset|, then earlier). Generated and reference notes are then matched one-to-one by maximum time overlap after removing that offset. Deviations of matched pairs are measured on the unshifted times. Time-coverage shares (SP-K2 match) use no matching.
- Pitch is compared octave-folded (karaoke scoring is octave-agnostic; .txt octaves vary), with octave errors also reported.
- Scores are reported raw and after best global offset (diagnostic; separates GAP errors).
- Per-song distributions and outlier review per SP-C8.

VM-10 notes on the SP-K2..K4 values (cto):
- The VM-08 margins are not additive: errors that each sit at their single-error candidate level give a joint median SP-K6.S ratio far below the margin ([vm-08-sensitivity-v1](../evidence/reports/vm-08-sensitivity-v1.md) V8-1). Meeting SP-K2 and SP-K3 does not show that the margin holds; the end-to-end SP-K6.S stays the binding product check. This note sets no SP-K6.S threshold.
- The spread between strata (V8-6) is reported; it is not a separate limit.
- SP-K2 and SP-K3 values are derived under scoring rules v1 ([vm-08-sensitivity-v2](../evidence/reports/vm-08-sensitivity-v2.md)). The timing candidates are a ceiling for data error, not a budget on top of singer error (V8b-8); SP-K3 (ii) above the 50 ms onset tolerance does not guard onset accuracy alone, (i) is the tighter check (V8b-R2).
- Revisit the values when the scoring rules change again or the VM-09 ceiling lands.

```yaml
id: SP-K1
version: 3
name: Accompaniment quality
measures: Whether the generated accompaniment can be sung over (lead vocal suppressed, artefacts not disturbing).
unit: (a) level-adjusted vocal leakage index VLI-L in dB and accompaniment level change ΔL in dB; (b) listening ratings, 5-point ACR scale (ITU-T P.800 labels) plus a binary "suitable to sing along"; (c) SDR/SI-SDR in dB on DS-MT (diagnostic).
procedure:
  - >
    (a) VLI per song: median over reference-note frames (curated .txt; 40 ms frames every 50 ms, first 4
    harmonics of the reference pitch) of the harmonic salience at the reference pitch in the accompaniment,
    minus the same in the original mix (dB; more negative = better). ΔL per song: 10·log10 of the energy of
    the accompaniment divided by the energy of the mix, over all samples outside every reference note ± 0.1 s
    (mono downmixes; dB; 0 = accompaniment level kept). VLI-L = VLI − ΔL. A gain on the whole accompaniment
    moves VLI and ΔL equally and leaves VLI-L unchanged, so muting or attenuating the mix no longer scores
    as low leakage. Songs without off-note samples or with zero energy have no ΔL: excluded from (a) and
    counted. Reference-free with respect to stems; uses .txt notes only.
  - (b) Listening test VM-05 on DS-LISTEN.
  - (c) Objective separation metrics on DS-MT if admitted (R-14); diagnostic, never a threshold.
  - Downstream fitness of the vocal stem is judged by SP-K2..K4 (ML-C11 L2).
data: DS-DEV (L2), DS-HO / DS-LISTEN (L5)
F:
  value: >
    (1) VLI-L of the candidate is better than VLI-L of the classical vocal-reduction baseline `centre`
    (SP-A1.3 centre cancellation, `usn.vocalcut`; mean over songs, paired by song, KPI-G07 with margin 0);
    (2) the median over songs of ΔL of the candidate is >= -3 dB (the accompaniment keeps its level);
    (3) downstream SP-K2..K4 with this stem meet F.
  class: X (relative anchor) for (1); H for the -3 dB of (2)
  basis: >
    A separation method must beat the trivial signal-processing baseline without buying low leakage by
    removing the accompaniment, and must feed transcription and alignment. Version 3 answers OQ-28 on the
    DS-DEV sample of [st1-l1](../evidence/reports/st1-l1.md) recomputed in
    [oq28-30-kpi-versions](../evidence/reports/oq28-30-kpi-versions.md) §2: on raw VLI the classical
    methods win by muting (ΔL mean -11.8/-13.6 dB for `centre`/`mask`), with VLI-L every pretrained
    candidate beats both on 55 of 60 songs. Baseline method (cto, VM-10, rule 1 of the DR-EX07 README
    applied to VLI-L: the stricter anchor is the lower mean): `centre` (-5.05 dB against -4.58 dB for
    `mask`; the paired difference is unresolved, CI includes 0, so the choice is a tie-break by the
    pre-registered rule). The -3 dB lies between the pretrained candidates (median ΔL -0.3 to -0.5 dB; at
    most 1 of 60 songs below -3 dB) and the classical methods (median -8 to -10 dB); any limit from 2 to
    6 dB gives the same verdicts on that sample. Hypothesis until DS-LISTEN shows what level loss is audible.
  marker: "[DERIVED st1-l1 recomputation]; -3 dB [HYPOTHESIS]"
Q:
  value: >
    TH-X via VM-05. After the first listening session on DS-DEV (threshold setting), the CEO sets the
    required share of excerpts rated "suitable" and the minimum mean ACR (OQ-10). No provisional number:
    no basis.
  class: X
  marker: "[PROPOSAL] procedure; [OPEN] value OQ-10, OQ-20"
tolerance: Paired bootstrap (F); Wilson lower bound on the "suitable" share (Q).
responsible: produce researcher (a, c), qa (b organisation); rating CEO.
evidence: ML-E2 (L1/L2), ML-E3 + ML-E6 (OA-13) at L5.
used_by: [ML-C11 L1/L2/L5, ML-P4]
marker: "[PROPOSAL]; listening at gate [DERIVED SP-K1 measurement idea]"
```

```yaml
id: SP-K2
version: 3
name: Pitch accuracy of generated notes
measures: Agreement of generated note pitches with reference notes, as used for pitch scoring.
unit: >
  Note-time pitch match = share of reference voiced-note time covered by a generated note whose pitch
  class is within ±1 semitone (octave-folded). Diagnostics: exact (0 semitone) match, octave-error share,
  global transposition estimate.
procedure: Common rules above; per song, then macro over songs.
data: DS-DEV (L2), DS-HO (L4/L5)
F:
  value: ">= 0.90"
  class: X
  basis: >
    VM-08 candidate at the SP-K6.S F margin (0.898 [0.896, 0.899];
    [vm-08-sensitivity-v1](../evidence/reports/vm-08-sensitivity-v1.md) §1: DS-DEV, all songs, 5 ms hop,
    scoring rules v0). Set by the cto (VM-10).
  marker: "[DERIVED VM-08]; margin [HYPOTHESIS]; procedure [PROPOSAL]"
Q:
  value: ">= 0.95; capped by the ground-truth ceiling (VM-09)"
  class: X
  basis: VM-08 candidate at the SP-K6.S Q margin (0.948 [0.947, 0.949]), same report and conditions. Set by the cto (VM-10).
  marker: "[DERIVED VM-08]; margin [HYPOTHESIS]; procedure [PROPOSAL]"
tolerance: KPI-G06, KPI-G08.
responsible: produce researcher; harness qa.
evidence: ML-E2 (L1/L2), ML-E3 (L4/L5).
used_by: [ML-C11 L1/L2 (downstream), ML-C12 L1/L2/L4/L5, TL-K4.G]
marker: "[PROPOSAL]"
```

```yaml
id: SP-K3
version: 4
name: Note timing accuracy of generated notes
measures: Onset/offset timing and tempo grid of generated notes vs reference.
unit: >
  (i) median |onset deviation| of matched notes (ms); (ii) |global offset| (GAP error, ms) =
  median signed onset deviation; (iii) onset F-measure with 50 ms tolerance, pitch-agnostic (mir_eval
  transcription convention, diagnostic); (iv) tempo ratio error (diagnostic).
procedure: >
  Common rules above. F and Q judge the median over songs of the per-song (i) and, separately, of the
  per-song (ii). A song without a matched note ranks above every limit [PROPOSAL]. (i) and (ii) cover
  matched notes only; note coverage is judged by SP-K2, never by SP-K3 alone: ML-C12 L2 needs SP-K2 F and
  SP-K3 F on the same notes (OQ-29, [oq28-30-kpi-versions](../evidence/reports/oq28-30-kpi-versions.md) §3).
  Onset recall is reported with (iii) and is no limit.
data: DS-DEV (L2), DS-HO (L4/L5)
F:
  value: "median over songs: (i) <= 44 ms and (ii) <= 60 ms"
  class: X
  basis: >
    VM-08 candidates at the SP-K6.S F margin ([vm-08-sensitivity-v2](../evidence/reports/vm-08-sensitivity-v2.md)
    §2: DS-DEV, all songs, 5 ms hop, scoring rules v1): (i) 43.5 ms; (ii) 69.1 ms, both signs. (ii) sits on a
    cliff inside one 20 ms grid step (V8b-3), so the limit is the last grid level with ratio 1.000 (60 ms,
    V8b-R1). The report's x axis is the macro mean over songs. Set by the cto (VM-10).
  marker: "[DERIVED VM-08]; margin [HYPOTHESIS]"
Q:
  value: "median over songs: (i) <= 32 ms and (ii) <= 60 ms; capped by the ground-truth ceiling (VM-09)"
  class: X
  basis: "VM-08 candidates at the SP-K6.S Q margin, same report and conditions: (i) 32.0 ms; (ii) 64.6 ms, both signs, limited to the last grid level with ratio 1.000 (60 ms, V8b-3, V8b-R1). Set by the cto (VM-10)."
  marker: "[DERIVED VM-08]; margin [HYPOTHESIS]"
tolerance: KPI-G06 (point estimate, CI reported).
responsible: produce researcher; harness qa.
evidence: ML-E2, ML-E3.
used_by: [ML-C11 L2 (downstream), ML-C12 L1/L2/L4/L5, TL-K3.G]
marker: "[PROPOSAL]"
```

```yaml
id: SP-K4
version: 3
name: Lyrics alignment accuracy (ST3-A)
measures: Timing of aligned known lyrics vs reference syllable/word timing, for display.
unit: >
  Syllable share = share of reference text syllables whose aligned onset is within ±0.3 s of the reference
  onset. A text syllable is a reference note whose lyric text contains at least one letter or digit
  (Unicode L or N); continuation notes (`~`) and notes without letters or digits are not counted, neither
  in numerator nor in denominator, and are reported as a count. Line share = share of line starts within
  ±0.5 s (unchanged, over all notes). Per language.
procedure: Lyrics text from the .txt with timing stripped (V2 simulation) aligned on the selected stem; compare with .txt timing.
data: DS-DEV (L2), DS-HO (L4/L5); languages by corpus share.
F: {value: "syllable share >= 0.80 for each prioritised language", class: H, basis: "Display purpose. Version 3 counts text syllables only (OQ-30): continuation notes carry no text, text-based aligners place them by rule (hit share 0.51 en / 0.58 de against 0.86 / 0.94), and user-supplied plain lyrics (SP-F6) contain none; recomputed on st3a-l1 in oq28-30-kpi-versions §4: en 0.851 against 0.831, de 0.928 against 0.923, values and class unchanged. ±0.3 s is the order of magnitude used in lyrics-to-audio alignment evaluations [HYPOTHESIS: verify]. Share placeholder. VM-08 cannot derive a value: scoring rules v0 do not read lyric text (vm-08-sensitivity-v1 §5).", marker: "[HYPOTHESIS]; provisional, confirmed by the cto (VM-10)"}
Q: {value: "syllable share >= 0.90 and line share >= 0.95 for each prioritised language; optional owner display-sync rating (OA-08)", class: H, basis: idem, marker: "[HYPOTHESIS]; provisional, confirmed by the cto (VM-10)"}
tolerance: KPI-G06 per language; languages with n < 10 songs reported, not judged.
responsible: produce researcher.
evidence: ML-E2, ML-E3.
used_by: [ML-C11 L2 (downstream), ML-C13 L1/L2/L4/L5, TL-K1 oracle (b), TL-K3.G]
marker: "[PROPOSAL]"
```

```yaml
id: SP-K5
version: 1
name: Lyrics recognition accuracy (ST3-R)
measures: Recognised lyric text vs reference lyrics.
unit: WER and CER per language; normalisation = lower case, punctuation and hyphen/syllable separators removed, whitespace collapsed, numerals as written in the .txt.
procedure: Recognition on the selected stem; compare with .txt lyrics text.
data: DS-DEV (L2), DS-HO (L4/L5)
F:
  value: SP-K4 F holds when alignment uses the recognised text instead of the true text (downstream anchor); WER/CER reported.
  class: X (relative anchor)
  marker: "[PROPOSAL]"
Q:
  value: TH-X; owner readability rating on 10 recognised songs per prioritised language (VM-05 format, attribute "readable and singable"); CEO sets the share (OQ-10). Only if OQ-13 makes recognition necessary.
  class: X
  marker: "[PROPOSAL]; [OPEN] OQ-13, OQ-10"
responsible: produce researcher.
evidence: ML-E2, ML-E3.
used_by: [ML-C14 L1/L2/L4/L5]
marker: "[PROPOSAL]"
```

```yaml
id: SP-K6
version: 2
name: Scoring fit
measures: Whether performances score comparably on auto-prepared vs classic song data (FLD-97 product anchor).
sub:
  SP-K6.S:
    measures: >
      Perfect-performance score ratio R = score(auto data) / score(classic data) for a DS-SYN perfect
      performance rendered from the classic .txt. Independent of the auto data, so not circular.
      Diagnostic from ML-T2 on. Input to the TL-K1 oracle and to VM-08.
    unit: ratio per song; median and 10th percentile.
  SP-K6.S:c:
    measures: >
      The ratio of SP-K6.S in contour scoring mode (ML-A4, ADR-0040): score of the DS-SYN perfect performance
      rendered from the classic .txt, scored against the contour of the generated data under contour scoring,
      over the score of the same performance against the classic data. Oracle (a) of TL-K1 for songs scored
      in contour mode; diagnostic otherwise.
    unit: ratio per song; median and 10th percentile.
  SP-K6.R:
    measures: >
      For independent recorded performances (DS-REC-I), per performance delta = score_auto - score_classic
      in % of max score. Bias = mean delta, dispersion = SD(delta), rank agreement = Spearman rho between
      auto and classic scores.
    unit: "% of max score; rho"
procedure:
  - Scores from the product scoring module (ML-C3), same settings for both data versions. The auto score is taken in the mode the product uses for auto songs (contour scoring, ADR-0040) and, as the confirm-or-revert trigger of that decision, also with note scoring on the generated notes; both are reported.
  - Replaying the separated original vocal is allowed only against classic data or as a sanity lower bound (circular against auto data).
data: DS-HO songs with DS-REC-I recordings (gate); DS-DEV for development.
anchor: >
  sigma_take = SD of score differences between two takes of the same singer and song on classic data
  (VM-09, from DS-REC-I); rho_take = Spearman rho between take 1 and take 2 scores.
F:
  value: "SP-K6.R: SD(delta) <= 2 x sigma_take and |mean delta| <= 1 x sigma_take"
  class: X (anchored); multipliers H
  basis: Auto-vs-classic disagreement must stay within the order of human take-to-take variability.
  marker: "[PROPOSAL]; multipliers [HYPOTHESIS]"
Q:
  value: "SP-K6.R: SD(delta) <= 1 x sigma_take, |mean delta| <= 0.5 x sigma_take, rho >= rho_take (95% bounds per KPI-G06)"
  class: X (anchored); multipliers H
  marker: "[PROPOSAL]; multipliers [HYPOTHESIS]; CEO confirms"
tolerance: Bootstrap over performances; the small n (>= 40) gives wide CIs, which are reported.
responsible: produce qa; scoring engineer; performances researcher (dataset), else CEO (OQ-16, GOV-HQ4).
evidence: ML-E2 (ML-C15 L2), ML-E3 (L5); OA-14.
used_by: [ML-C12 L2 (revocation) / L5, ML-C15 L2/L5, ML-P3, ML-P4, KPI-13]
marker: "[PROPOSAL]"
```

```yaml
id: SP-K7
version: 1
name: Auto-playable share and readiness calibration
measures: Whether the readiness verdict is trustworthy. Songs flagged playable are actually playable; failures are flagged, not hidden.
unit: >
  verdict shares; false-ready rate FR = P(not AP | verdict playable or playable-reduced);
  missed-ready rate MR = P(verdict fallback or failed | AP); base rate B = P(not AP).
procedure: TL-K1 procedure (same runs); AP oracle per TL-K1.
data: DS-DEV (L2), DS-HO (L4/L5), RSS-U (owner spot check) at P4.
F:
  value: "upper 95% bound of FR < B (the flags carry information); FR and MR reported"
  class: X (relative anchor)
  basis: A readiness verdict is feasible only if it is better than no verdict.
  marker: "[PROPOSAL]"
Q:
  value: "TH-X: the CEO sets the maximum FR from the ML-P3 distribution and OA-15 (OQ-10)"
  class: X
  marker: "[PROPOSAL]; [OPEN] OQ-10"
tolerance: Wilson bounds.
responsible: produce qa.
evidence: ML-E2, ML-E3; OA-15.
used_by: [ML-C9 L2:auto/L5, ML-C15 L2/L4/L5, TL-K1]
marker: "[PROPOSAL]"
```

```yaml
id: SP-K8
version: 1
name: Processing time
measures: Preparation time per song and per audio minute.
unit: real-time factor RTF = wall-clock processing time / audio duration; per song p50/p90; per mode.
procedure:
  - Wall-clock time from preparation start to readiness verdict.
  - Standalone (LC-0) and alongside play (LC-2/MD2).
  - Reported on RC-DEV as a diagnostic.
data: DS-DEV sample >= 20 songs (L2), DS-HO or gate sample >= 20 songs (L4/L5).
F:
  value: "MD1/MD2: p90 RTF <= 15. L2 on RC-DEV or RC-SIM, same threshold (RC-SIM preferred, as it predicts L4). L4 on RC-SIM under LC-0 and LC-2/MD2 ('alongside play')."
  class: H
  basis: >
    Scenario: a newly added typical 4-minute song is ready within one singing session (about 1 h).
  marker: "[HYPOTHESIS]"
Q:
  value: "TH-X: the CEO sets the acceptable background preparation time (OQ-10) from SP-K8 distributions and OA-17"
  class: X
  marker: "[PROPOSAL]; [OPEN] OQ-10"
tolerance: KPI-G09.
responsible: produce qa; optimisation engineer/researcher.
evidence: ML-E2, ML-E4.
used_by: [ML-C16 L2, ML-C11..C16 L4@MD2, ML-P4; ADR-0013 budget (KPI-G32)]
marker: "[PROPOSAL]"
```

```yaml
id: SP-K9
version: 1
name: Resource demand of preparation
measures: RAM, CPU, iGPU and storage of the preparation part, standalone and alongside the game.
unit: as TL-K8. Preparation workers are measured in a sub-scope if the architecture allows; otherwise whole-product numbers apply.
procedure: TL-K8 instruments in LC-0 and LC-2/MD2.
F: {value: "LC-0: no OOM and memory.peak <= MemoryMax. LC-2: whole product no OOM and TL-K5 F holds.", class: B-QA (OOM) + H (TL-K5 coupling), marker: "[DECISION ADR-0016]"}
Q: {value: "as TL-K8 Q (whole product <= 0.85 x MemoryMax) under the milestone LC", class: H, marker: "[HYPOTHESIS]"}
responsible: produce qa.
evidence: ML-E4.
used_by: [ML-C11..C16 L4, ML-C20 L4, ADR-0013 budget (KPI-G32)]
marker: "[PROPOSAL]"
```

```yaml
id: SP-K10
version: 1
name: Live headroom (ST5)
measures: Whether progressive or streaming processing stays ahead of playback under BZ-19.
unit: >
  chunk RTF (processing time per chunk / chunk duration) p99; achieved lead time (min and median over
  the song of processed-ahead song time); data underruns (playback reaches unprocessed data) count;
  processing-attributable dropouts (TL-K5 events coinciding with processing peaks).
procedure: LC-2/MD3 or MD4 on >= 20 first-loaded gate songs; event log of chunk completion vs playback position.
F: {value: "0 data underruns over the gate run and chunk RTF p99 <= 0.8", class: H, basis: "20% real-time headroom is common engineering practice", marker: "[HYPOTHESIS]"}
Q: {value: "0 data underruns over >= 10 h exposure, TL-K5 Q holds, TL-K2.F@MD3 Q holds", class: A (zero) + H, marker: "[PROPOSAL]; CEO confirms"}
tolerance: Rule of three for zero counts.
responsible: produce qa; researcher (ML-F12/F13).
evidence: ML-E4.
used_by: [ML-C16 L2@MD3 (exception), ML-C11..C16 L4/L5@MD3/MD4, ML-P5, ML-P6]
marker: "[PROPOSAL]"
```

### 6.3 New KPIs (gaps and level checks)

```yaml
id: KPI-01
version: 1
name: Audio latency
measures: Device round-trip latency and live pitch-feedback latency. The scoring-relevant residual after compensation is TL-K3.S.
sub:
  KPI-01.RTL: Round-trip latency output -> input in ms (AT-03; AT-02 gives the software path only) and its SD over 10 sessions (stability for compensation).
  KPI-01.FB: Latency from the onset of an injected tone (AT-02) to the matching pitch-indicator update (render presentation timestamp), in ms; median and p95.
procedure: Click and tone stimuli; 10 sessions x 20 stimuli; product restarted between sessions.
conditions: L1/L2 measured and reported (RC-DEV LC-1); F from L4 (ML-C2 L4, ML-C18 L4; RC-SIM LC-1); Q at L5 under the milestone LC.
status_note: >
  Not a project requirement (ANA-56/57). This is a measurement instrument with TH-H thresholds. A
  binding latency requirement needs a CEO decision (OQ-19).
F:
  KPI-01.RTL: {value: "measured and stable: SD <= 5 ms", class: H, basis: "Compensation needs a stable offset; 5 ms is 1/10 of the TL-K3.S Q tolerance", marker: "[HYPOTHESIS]"}
  KPI-01.FB: {value: "p95 <= 250 ms", class: H, basis: "Feedback slower than a typical simple visual reaction time (about 200-250 ms) is perceived as lagging", marker: "[HYPOTHESIS]"}
Q:
  KPI-01.RTL: {value: "no own threshold; real-device feel judged in OA-05/OA-06; residual = TL-K3.S Q", class: n/a}
  KPI-01.FB: {value: "p95 <= 100 ms; gates L5 as a TH-H value; a miss can be accepted by the CEO (KPI-G31). OQ-19 concerns only whether a latency value becomes a binding product requirement.", class: H, basis: "0.1 s 'instantaneous' response limit (Miller 1968; Nielsen 1993)", marker: "[HYPOTHESIS]; CEO confirms"}
responsible: produce qa; audio engineer.
evidence: ML-E2, ML-E4; OA-05, OA-06.
used_by: [ML-C2 L4/L5 (L2 reported), ML-C18 L4/L5 (L1/L2 reported)]
marker: "[PROPOSAL] basis FLD-67, FLD-93, SYS-22; requirement status [OPEN] OQ-19"
```

```yaml
id: KPI-02
version: 1
name: Classic parse/playable share
measures: Share of corpus classic songs that the product parses, validates and can play; variant catalogue.
unit: share of all corpus songs (not only DS-CUR); failures by reason (format version, encoding, missing media, unsupported tags, duets).
procedure: >
  Import the full corpus. A song is playable iff the .txt parses without fatal error, audio decodes over
  the declared duration, notes are valid, and a 10 s automated playback smoke run of the first line
  succeeds. Every failure carries a catalogued reason.
data: full corpus (ML-D02 c); DS-FIX variant fixtures in CI.
F: {value: ">= 0.95, all failures catalogued", class: H, basis: "All corpus songs are playable in UltraStar Deluxe (CEO-05), so most failures are product gaps; 0.95 leaves room for variant work on <= about 25 songs", marker: "[HYPOTHESIS]"}
Q: {value: "1.00 minus variants declared unsupported by ADR (CEO informed)", class: A, basis: "Anchor: a classic player plays 100% (CEO-05)", marker: "[PROPOSAL]; CEO confirms"}
responsible: produce engineer/qa.
evidence: ML-E2 (L2), ML-E3/ML-E4 (L4/L5).
used_by: [ML-C5 L2/L4/L5, ML-F4, ML-P1, ML-P2]
marker: "[PROPOSAL] basis CEO-05, ML-04"
```

```yaml
id: KPI-04
version: 1
name: Library responsiveness at collection scale
sub:
  KPI-04.LIST: Time from a file appearing in the song folder (running game) to its entry in the library (s).
  KPI-04.IMP: Initial import throughput (songs/min) and total time at DS-LIB-SCALE sizes and for the corpus.
  KPI-04.SRCH: Keystroke/controller input to updated result list, p95 (ms).
  KPI-04.NAV: List navigation input to visible change, p95 (ms).
  KPI-04.BG: KPI-04.SRCH and KPI-04.NAV while an import runs.
procedure: Scripted UI automation on DS-LIB-SCALE (500 / 5,000; 10,000 only when triggered) and the corpus; input-to-presentation timestamps from the product log.
conditions: L2 RC-DEV LC-U; L4/L5 RC-SIM LC-U.
F:
  SRCH, NAV, BG: {value: "p95 <= 1.0 s at 5,000 entries", class: H, basis: "1 s flow limit (Miller 1968; Nielsen 1993)", marker: "[HYPOTHESIS]"}
  IMP, LIST: {value: "completes without failure; reported", class: n/a}
Q:
  SRCH, NAV, BG: {value: "p95 <= 0.1 s at 5,000 entries; <= 1.0 s at 10,000 (only when triggered)", class: H, basis: "0.1 s instantaneous limit; VIS-24 'thousands of songs'", marker: "[HYPOTHESIS]; CEO confirms"}
  IMP, LIST: {value: "TH-X: owner states acceptable import time for the own collection in OA-16; LIST p90 <= 10 s (attention limit) provisional", class: X / H, marker: "[PROPOSAL]; [HYPOTHESIS]"}
responsible: produce qa; engineer.
evidence: ML-E2, ML-E4.
used_by: [ML-C6 L2/L4/L5, ML-C7 L2/L4/L5, ML-C8 L4/L5]
marker: "[PROPOSAL] basis VIS-24, FLD-35, ML-04"
```

```yaml
id: KPI-05
version: 1
name: Metadata coverage
measures: Availability of artist, title, language, decade, genre per song, from source tags (.txt headers, audio tags) or derived (e.g. language detection).
unit: share per field (source-available, surfaced, derived).
procedure: Corpus import; compare surfaced metadata with source tags (preservation) and count derived values; derived language checked against #LANGUAGE where present (accuracy reported).
F: {value: "100% preservation: every field present in source tags is surfaced; coverage measured", class: B-QA, marker: "[DECISION ADR-0016]"}
Q: {value: "TH-X: per-field coverage needed for the organisation UX accepted in OA-16; the CEO confirms the values", class: X, marker: "[PROPOSAL]; [OPEN] OQ-10"}
responsible: produce engineer/qa.
evidence: ML-E2; OA-16.
used_by: [ML-C8 L2/L5]
marker: "[PROPOSAL] basis FLD-33, VIS-24, ML-04"
```

```yaml
id: KPI-10
version: 1
name: Scoring validity (graded-error monotonicity)
measures: Whether scores decrease with performance error (score-ordering sanity, ML-C3 L2).
procedure: >
  >= 10 songs; DS-SYN error families (detune share, timing shift, silence) scored against classic data.
  Within each family the score must decrease strictly with severity; ties are allowed only where the
  scoring tolerance implies equality (documented). Silence scores <= 1% of max.
F: {value: "100% of families monotone on every song", class: B-QA, marker: "[DECISION ADR-0016]"}
Q: {value: "as F; plus DS-REC-I deliberately poor takes score below the same singer's normal takes for >= 90% of pairs; plus OA-09", class: B-QA + H, marker: "[DECISION ADR-0016]; 90% [HYPOTHESIS]"}
responsible: produce qa; scoring engineer.
evidence: ML-E2, ML-E5.
used_by: [ML-C3 L2/L5, ML-F5]
marker: "[PROPOSAL] basis ANA-29, ANA-47"
```

```yaml
id: KPI-11
version: 5
name: Simulation profile fidelity and reproducibility
measures: (a) limits effective; (b) run-to-run noise; (c) calibration status; (d) single-thread fidelity and ballast effect; (e) quota-period sensitivity of TL-K5.
procedure: >
  (a) Inside RC-SIM: an allocation test is OOM-killed at MemoryMax; product CPU time (scope minus
  ballast) / wall time is <= 4 x f_core x 100% +5%; affinity = CPUs 2-5; dGPU absent from device enumeration; iGPU present; every
  process of the measured tree (product, workers, ballast) is in the scope cgroup for the whole run
  (sampled /proc/<pid>/cgroup); any PID outside -> run invalid.
  (b) B-CAL (v0 until ML-C16 >= L1, then v1; §2.3), 5 runs in the ballast mode of its definition
  (v0: without ballast), each valid under the B-CAL host-hygiene limit (§2.2): coefficient of variation.
  (c) Profile version and calibration stamp recorded.
  (d) Single-thread reference kernel: time in RC-SIM with and without ballast vs RC-DEV; ratio compared with 1/f_core.
  (e) Only once ML-C18 >= L1: TL-K5 at throttle period (ballast period; CPUQuotaPeriodSec without
  ballast) 5 ms and 20 ms vs 10 ms; difference reported.
F: {value: "(a) all checks pass; (b) CV <= 5%; (d) with ballast, single-thread slowdown within [0.8, 1.25] x 1/f_core", class: "B-QA (a); H (b, d)", basis: "Noise must stay below the effect sizes acted on; single-thread speed must follow the assumed per-core ratio", marker: "[DECISION ADR-0016]; [HYPOTHESIS]"}
Q: {value: n/a, reason: "enabler (ML-C19 L5 n/a)"}
responsible: produce qa.
evidence: ML-E4.
used_by: [ML-C19 L1/L2/L3/L4, ML-F1]
marker: "[SOURCE ADR-0009]; checks [PROPOSAL]"
```

```yaml
id: KPI-13
version: 1
name: Progressive vs prepared non-inferiority
measures: Quality of songs prepared progressively (MD3) vs background-prepared (MD2), same songs (ML-P5).
procedure: >
  >= 30 gate songs prepared both ways. Paired comparison of SP-K7 verdict/AP (share), SP-K6.S ratio and,
  where DS-REC-I covers the songs, SP-K6.R.
F: {value: "SP-K6.S: paired NI with margin 0.05 (ratio); AP share NI with margin 0.05", class: H, marker: "[HYPOTHESIS]"}
Q: {value: "as F plus SP-K6.R mean delta NI with margin 0.5 x sigma_take", class: H, marker: "[HYPOTHESIS]; CEO confirms"}
tolerance: KPI-G07.
responsible: produce qa.
evidence: ML-E3.
used_by: [ML-P5, ML-C16 L5@MD3]
marker: "[PROPOSAL]; closes the ML-P5 'allowed deviation' placeholder"
```

### 6.4 VM-01 suites (TH-B-QA; KPI-G13)

Threshold for every suite at F and Q: suite green on main (all cases pass). The "Q addition" column lists the owner-acceptance item a release gate adds. Suites are maintained with the code (catalogues grow with OA and incident findings) and are not versioned as KPIs. [DECISION ADR-0016]

| Suite ID (alias) | Suite | Content / oracle | Data / RC | Q addition | Used by (ML) |
|---|---|---|---|---|---|
| KPI-03 | Library import robustness and rescan correctness | DS-LIB-FAULT cases reach the oracle verdict (valid / invalid + reason); add/remove/modify/rename + rescan sequences reach the oracle library state; corpus duplicate and missing-file detection matches a manifest; 0 crashes. | DS-LIB-FAULT (CI); corpus (local; RC-DEV at L2, RC-SIM LC-U at L4) | catalogue extended by OA findings | ML-C6 L2/L4/L5 |
| KPI-06 | Search correctness | Oracle result in the top 10 for every DS-Q query of the deterministic classes (exact, prefix, case/diacritics, multi-word). Fuzzy/typo class reported; its Q is TH-X via OA-04. | DS-Q on DS-LIB-SCALE 5,000 and corpus | fuzzy class TH-X | ML-C7 L2 |
| KPI-07 | Readiness-state correctness under failure injection | Scenarios: decode failure, stage crash, timeout, worker OOM, missing lyrics, low confidence, cancellation, restart during preparation, cache corruption. Each ends in the specified state with the specified fallback offer, with no crash. | VM-12 scenario set | scenarios from OA-15 | ML-C9 L2, ML-C15 L3, ML-F15 |
| KPI-08 | Controller operability coverage | Every catalogued UI flow is completable by controller-only scripted input in a nested Gamescope session (ML-F3). | CI / nested Gamescope | OA-03 | ML-C17 L2/L3/L5, ML-C7 L3 |
| KPI-09 | i18n completeness | 0 hard-coded user-facing strings; catalogue complete for the scope's locale (ADR-0002). | CI | OA-10 (de), OA-11 (en) | ML-C22 L2/L3/L5 |
| KPI-12 | Evaluation harness validity | Known-answer tests of every metric implementation; .txt → annotation → .txt round trip lossless on DS-FIX; split frozen and hashed; held-out ledger present; residual-bias template filled. | CI + local | n/a (enabler) | ML-C23 L2/L3, ML-T1 |
| KPI-14 | Install and build reproducibility | Clean install from the CI artefact on Bazzite and one non-Bazzite Linux (SYS-25) plus a smoke run (launch, import DS-FIX, play 10 s); two builds of the same commit both pass. | CI / local | OA-01 | ML-C21 L2/L3/L5 |
| KPI-15 | Game-flow completeness | Every flow state (select → sing → result → next; pause/abort; error paths) reaches the song list or exit without restart. | CI | OA-03 | ML-C4 L2/L3 |
| KPI-16 | Song-data export validity | Exported classic .txt of auto-prepared songs parses with the ML-C5 parser; re-import yields the same notes, syllables and timing within beat quantisation. | CI / local | — | ML-C15 L1/L2, ML-T2 |

## 7. Test and validation methods

| ID | Method | Content | Data / RC | Output | Marker |
|---|---|---|---|---|---|
| VM-01 | CI regression | VM-01 suites (§6.4: KPI-03, 06..09, 12, 14..16), KPI-10 F, and metric known-answer tests on DS-FIX. No corpus in CI. Numerical metric regressions on fixtures with recorded tolerances. Gate `ci-ok`. | DS-FIX, CI | ML-E5 | [SOURCE ADR-0006, ADR-0010] |
| VM-02 | Local corpus evaluation run | Harness run on DS-DEV or DS-HO under the stated RC. Per-song outputs under USN_WORK_DIR; an aggregated, lyric-free report is committed (location: docs/evidence/reports/, ADR-0022) with the stamps of KPI-G42. | DS-DEV/HO/GATE-C | ML-E2, ML-E3 | [SOURCE ADR-0006, ADR-0012] |
| VM-03 | Profile benchmark | Automated run in RC-SIM (§2.2) under an LC (§2.4); cgroup and DRM readouts; host-hygiene check; RC-SIM-STRESS only when triggered (§2.1). Long exposures may be split across runs and scheduled overnight. | RC-SIM | ML-E4 | [SOURCE ADR-0009] |
| VM-04 | Audio loopback measurement | AT-02 always, AT-03 when available. Stimuli: clicks, tones, DS-REC-R. For TL-K5, TL-K6, TL-K7, KPI-01, TL-K3.S, TL-K4.S. | RC-DEV / RC-SIM | ML-E2, ML-E4 | [PROPOSAL] |
| VM-05 | Listening test | Owner rates DS-LISTEN excerpts (20 × 30 s) blind to candidate, randomised order. Attributes: residual lead vocal, artefacts (5-point ACR, ITU-T P.800 labels), "suitable to sing along" (yes/no). Two hidden anchors: original mix (low anchor) and, if DS-MT is admitted, a true instrumental (high anchor). Anchor ratings validate the session; low anchor rated ≥ 3 for "residual vocal" invalidates it. About 15 min. Headphones recommended. Any playback device. Not a NUC check (CEO-61 unaffected). | DS-LISTEN | ML-E6 (at gate) or ML-E2 (threshold setting) | [PROPOSAL] basis SP-K1 |
| VM-06 | Owner acceptance protocol | OA checklist (§8) on RC-NUC at release gates, bundled per gate (ML-R7). The agent prepares the gate package (build, install guide, checklist file, songs). The owner fills pass/fail, ratings and notes; findings become issues. Target owner effort about 1–2 h per gate. | RC-NUC | ML-E6 | [SOURCE ADR-0009, CEO-61]; effort [PROPOSAL] |
| VM-07 | Recorded performance protocol (DS-REC-I; takes by the owner or volunteers, only if no dataset fits, GOV-HQ4) | Consent recorded per singer (scope: local evaluation only). Recording: 48 kHz mono WAV, dry, singer hears the original song on closed headphones (no bleed), start aligned to song time via a count-in click from the recording tool. ≥ 2 takes per singer-song plus ≥ 4 deliberately poor takes. Storage under USN_WORK_DIR, never committed, never used for training. Effort about 3 h for 40 takes. | DS-REC-I | data set | [SOURCE ADR-0006]; [DERIVED OQ-16]; protocol [PROPOSAL] |
| VM-08 | Degradation sensitivity (threshold derivation) | On DS-DEV classic .txt, inject controlled errors (pitch errors on x % of notes; onset jitter σ; global offset; syllable shift). Score DS-SYN perfect performances (and DS-REC-R) against degraded vs clean data → SP-K6.S as a function of SP-K2/SP-K3/SP-K4 values. F/Q of SP-K2..K4 = the method-KPI level at which SP-K6.S stays within the F / Q margin (SP-K6.S median ratio ≥ 0.90 F / ≥ 0.95 Q [HYPOTHESIS], replaced by the sigma_take-anchored margins once VM-09 has run). Runs once ML-C3 has a scoring module (ML-C3 L1). Results are recorded in this document before ML-T2 evidence is judged (ML-R5). If ML-C3 L1 is not available at the ML-T1 exit, provisional values per AC-T1 row 4 apply; a later VM-08 run may replace them before ML-T2 evidence is judged (ML-R5; ADR-0016). | DS-DEV, RC-DEV | threshold values | [PROPOSAL] basis FLD-97, HKS-19 |
| VM-09 | Baseline and ceiling measurement | (a) Classic baseline: TL-K6, KPI-10, sigma_take, rho_take on classic data (ADR-0015 c). (b) Only when triggered (a proposed Q of SP-K2..K4 lies above every observed candidate value, or ground-truth noise is suspected in outlier review). Ground-truth ceiling: SP-K2/K3/K4 between two independent community .txt versions of the same recording (duplicates found by audio hash/duration). Q thresholds of SP-K2..K4 must not exceed the ceiling. Skipped with a note if fewer than 5 duplicate pairs exist. | DS-REC-R/I, corpus duplicates | anchors | [PROPOSAL] |
| VM-10 | TH-X threshold setting | Generic procedure: (1) the cto names the KPI, procedure and data (dev data or owner judgement, never held-out results of the evaluated method); (2) run; (3) the cto writes the value into the KPI block (version bump, change log) before the judged evidence (ML-R5); (4) Q of a release milestone → CEO confirmation (KPI-G31). Includes oracle calibration for TL-K1 (owner labels ≥ 20 DS-DEV songs, OQ-20). | dev data, owner | KPI value | [DECISION ADR-0016] |
| VM-11 | Statistical rules | KPI-G06..G09; sample sizes per §3 (n_HO, DS-GATE-C 30, ≥ 20 songs for time KPIs, 10 replays, ≥ 10 h exposure for zero-event Q). Selection among K candidates on DS-DEV only; held-out confirms the chosen one. Held-out discipline KPI-G40/G41. | — | — | [DECISION ADR-0016] |
| VM-12 | Failure injection | Scenario catalogues for KPI-03 and KPI-07; extended by OA and incident findings. | DS-LIB-FAULT, scenario set | ML-E5 | [PROPOSAL] |

## 8. Owner acceptance checklist (RC-NUC, ML-E6)

Scale: pass/fail items; rated items use the 5-point ACR scale (1 bad … 5 excellent). An item passes if it is rated ≥ 3. Any fail creates a finding with severity; the gate passes when every required item for that gate passes or the CEO records an accepted deviation (KPI-G31). Required per gate: ● required · ○ optional · blank n/a. [PROPOSAL] basis ML-E6, ADR-0009

| ID | Item | Type | Covers | P2 | P4 | P5 | P6 |
|---|---|---|---|---|---|---|---|
| OA-01 | Install per documented procedure on the NUC | pass/fail | ML-C21 L5, KPI-14 | ● | ● | ○ | ○ |
| OA-02 | Launch from Bazzite gaming mode; full-screen; no desktop dialog | pass/fail | ML-C17 L5 | ● | ● | ○ | ○ |
| OA-03 | All flows (import, search, select, sing, result, settings, exit) by controller only | pass/fail | ML-C17, KPI-08, KPI-15 | ● | ● | ○ | ○ |
| OA-04 | Find and start a named song by controller; start feels prompt (time noted) | rated | ML-C7 L5, ML-C4 L5, TL-K2.P | ● | ● | ○ | ○ |
| OA-05 | Microphone works; device selection; live pitch display follows the voice without perceptible lag | rated | ML-C2 L5, KPI-01.FB | ● | ● | ○ | ○ |
| OA-06 | Latency calibration completes; afterwards sung notes register on time | rated | ML-C18 L5, KPI-01, TL-K3.S | ● | ● | ○ | ○ |
| OA-07 | No audible dropouts/glitches over ≥ 3 full songs (count noted) | pass/fail | TL-K5 (real device) | ● | ● | ● | ● |
| OA-08 | Lyrics/notes visually in time with the music | rated | ML-C1 L5, TL-K7, SP-K4 | ● | ● | ○ | ○ |
| OA-09 | Scoring perceived fair on classic songs; 2 deliberately bad takes score lower | rated | ML-C3 L5:classic, TL-K6, KPI-10 | ● | ● | | |
| OA-10 | German UI complete, no untranslated or hard-coded strings | pass/fail | ML-C22 L5:de, KPI-09 | ● | ● | ○ | ○ |
| OA-11 | English UI complete | pass/fail | ML-C22 L5:en | | ● | ○ | ○ |
| OA-12 | Highscores/personal bests persist across restart | pass/fail | ML-C4 L5:full | ● | ● | | |
| OA-13 | Listening sample of auto accompaniment (VM-05; any playback device incl. dev PC, not a NUC check) | rated | ML-C11 L5, SP-K1 | | ● | ○ | ○ |
| OA-14 | Scoring perceived fair on auto-prepared songs | rated | ML-C3 L5:auto, ML-C15 L5, SP-K6 | | ● | ○ | ○ |
| OA-15 | Readiness/fallback UX understandable; spot check of ≥ 15 auto songs marked playable/not (RSS-U or gate songs) | rated + labels | ML-C9 L5, ML-C15 L5, SP-K7, TL-K1 | | ● | ○ | ○ |
| OA-16 | Organisation/collections usable on the own collection; acceptable import time noted | rated | ML-C8 L5, KPI-04, KPI-05 | | ● | | |
| OA-17 | Background preparation does not disturb play | rated | ML-C16 L5[P4], SP-K8 | | ● | | |
| OA-18 | Start experience of a first-loaded song | rated | ML-C16 L5@MD3/MD4, TL-K2.F | | | ● | ● |
| OA-19 | Optional: calibration script RC-SIM-CAL (+ smoke check, R-18) | run | ML-C19 L4, KPI-G33 | ○ | ○ | ○ | ○ |

## 9. Milestone acceptance checklists

Thresholds by class F/Q per §6; "→" = data set; all corpus gate measurements per ML-07. A checklist passes when every row passes and the ML required levels (maturity-levels.md §7) are credited (ML-R9). Thresholds of rows marked TH-X must be recorded (VM-10) before the evidence (ML-R5). [PROPOSAL] basis maturity-levels.md §7

### AC-T1 (ML-T1 evidence baseline)

| # | Check | KPI / threshold | RC / LC / DS | Evidence |
|---|---|---|---|---|
| 1 | Harness valid; split frozen; ledger exists; residual-bias note | KPI-12 suite green | RC-DEV → DS-CUR, DS-FIX | ML-E2, ML-E5 |
| 2 | Profile operational and reproducible; version stamped; assumptions listed (ADR-0018) | KPI-11 F: (a), (b) with B-CAL v0, (d); (e) follows once ML-C18 ≥ L1 | RC-SIM | ML-E4 |
| 3 | First values per strand, no threshold | SP-K1 (VLI, a), SP-K2, SP-K3, SP-K4 measured | RC-DEV → DS-DEV | ML-E1 + ML-E2 |
| 4 | ML-T2 F thresholds recorded: SP-K1 baseline method fixed; VM-08 run or provisional SP-K2..K4 values confirmed by the cto | VM-10 | — | change log |
| 5 | Classic parse coverage and variant catalogue before the DS-CUR screening (ML-F4, ML-D29) | KPI-02 measured (no threshold at ML-T1) | RC-DEV → full corpus | ML-E2 |

### AC-T2 (ML-T2 offline feasibility)

| # | Check | KPI / threshold | RC / DS | Evidence |
|---|---|---|---|---|
| 1 | Separation beats the classical baseline; stem drives downstream | SP-K1 F; SP-K2..K4 F with this stem | RC-DEV → DS-DEV | ML-E2 |
| 2 | Transcription proxies | SP-K2 F, SP-K3 F (SP-K6.S reported) | RC-DEV → DS-DEV | ML-E2 |
| 3 | Alignment per prioritised language | SP-K4 F | RC-DEV → DS-DEV | ML-E2 |
| 4 | Recognition measured (L1) | SP-K5 reported | RC-DEV → DS-DEV | ML-E2 |
| 5 | Assembly and export | KPI-16 suite green; ML-C15 L1 spot-check demo | RC-DEV | ML-E1 |
| 6 | Licence admission; selection ADR per strand | third-party checklist | — | ML-E7 |

### AC-P1 (ML-P1 classic play loop, dev PC)

| # | Check | KPI / threshold | RC / LC / DS | Evidence |
|---|---|---|---|---|
| 1 | Classic corpus coverage | KPI-02 F | RC-DEV → full corpus | ML-E2 |
| 2 | Sync over whole songs; no dropouts | TL-K7 F; TL-K5 F | RC-DEV LC-1 → DS-GATE-C | ML-E2 |
| 3 | Live pitch input accuracy; latency and sung-input timing | TL-K4.S F (ML-C2 L2); TL-K3.S and KPI-01 measured, reported (their F applies from L4 / ML-P2) | RC-DEV LC-1 → DS-SYN, DS-REC-R | ML-E2 |
| 4 | Scoring baseline (ADR-0015 c) | TL-K6 F (.D; .L if OQ-18); KPI-10 F; baseline report | RC-DEV LC-1 → DS-REC-R | ML-E2 |
| 5 | Flow, start time, library | KPI-15, KPI-03 suites green; TL-K2.P F | RC-DEV | ML-E5, ML-E2 |
| 6 | German UI | KPI-09 suite green (de) | CI | ML-E5 |
| 7 | User-flow demo and CI end-to-end test | — | RC-DEV, CI → DS-FIX | ML-E1, ML-E5 |

### AC-P2 (ML-P2 classic play, reference platform; MVP candidate)

| # | Check | KPI / threshold | RC / LC / DS | Evidence |
|---|---|---|---|---|
| 1 | Playback/sync | TL-K5 Q (≥ 10 h), TL-K7 Q | RC-SIM LC-1 → DS-GATE-C | ML-E4 |
| 2 | Live input | TL-K4.S Q, TL-K3.S Q, KPI-01.FB Q | RC-SIM LC-1 | ML-E4 |
| 3 | Scoring reproducibility | TL-K6 Q | RC-SIM LC-1 → DS-REC-R | ML-E4 |
| 4 | Start time (prepared) | TL-K2.P Q | RC-SIM LC-1 → DS-GATE-C | ML-E4 |
| 5 | Resources | TL-K8 F (RAM B-QA) and Q (RAM) | RC-SIM LC-1 | ML-E4 |
| 6 | Classic import at corpus scale within budget (ML-C5 L4, ML-C6 L4) | KPI-02 F, KPI-03 suite green, KPI-04.IMP completes; TL-K8 F | RC-SIM LC-U → corpus | ML-E4 |
| 7 | Search at scale (ML-C7 L5) | KPI-04.SRCH/NAV Q; KPI-06 suite green | RC-SIM LC-U → DS-LIB-SCALE 5,000 | ML-E4 |
| 8 | Controller, i18n de, install | KPI-08, KPI-09 (de), KPI-14, KPI-15 suites green | CI, nested Gamescope | ML-E5 |
| 9 | Owner acceptance | OA items marked P2 ● | RC-NUC | ML-E6 |
| 10 | RC-SIM-STRESS sensitivity, only when triggered (§2.1) | TL-K5, TL-K2.P F hold | RC-SIM-STRESS LC-1 | ML-E4 |

### AC-P3 (ML-P3 auto-prepared offline play, dev PC)

| # | Check | KPI / threshold | RC / DS | Evidence |
|---|---|---|---|---|
| 1 | Auto-playable share measured; readiness calibrated | TL-K1 measured (V0..V2) with full and reduced share separate (contour-scored songs are reduced, ADR-0040); SP-K7 F | RC-DEV @MD1 → DS-HO (RSS-0) | ML-E3 |
| 2 | Scoring fit (needs OQ-16) | SP-K6.R F (sigma_take anchor from VM-09) in the scoring mode the product uses for auto songs (contour, ADR-0040); the note-level SP-K6.R is reported and confirms or reverts that mode | RC-DEV → DS-HO + DS-REC-I | ML-E3 |
| 3 | Strand KPIs on held-out | SP-K2, SP-K3, SP-K4 F; SP-K5 F iff OQ-13 | RC-DEV → DS-HO | ML-E3 |
| 4 | Generated-data deviation reported | TL-K3.G, TL-K4.G | idem | ML-E3 |
| 5 | Readiness/failure handling | KPI-07 suite green | CI | ML-E5 |
| 6 | Oracle thresholds fixed before the held-out run: calibrated via VM-10 (owner labels, OQ-20) or, if OQ-20 is unanswered, the provisional values frozen, with a note in the report (OQ-20 is non-blocking) | TL-K1 theta_a/theta_b | DS-DEV | change log |
| 7 | User-flow demo; CI test with freely licensed fixture audio | — | RC-DEV, CI | ML-E1, ML-E5 |

### AC-P4 (ML-P4 auto-prepared play, reference platform; first-regular-release candidate)

| # | Check | KPI / threshold | RC / LC / DS | Evidence |
|---|---|---|---|---|
| 1 | All AC-P2 rows re-evidenced under LC-2/MD2 (ML-R6), all scopes | as AC-P2 | RC-SIM LC-2/MD2 | ML-E4 |
| 2 | Auto-playable share and calibration | TL-K1 Q; SP-K7 Q | RC-SIM LC-2/MD2 → DS-HO; RSS-U via OA-15 | ML-E3 + ML-E4 |
| 3 | Accompaniment quality | SP-K1 Q (VM-05) | DS-LISTEN (DS-HO) | ML-E6 |
| 4 | Scoring fit and reproducibility on auto songs | SP-K6.R Q; TL-K6 Q (auto scope) | RC-SIM LC-2/MD2 | ML-E3, ML-E4 |
| 5 | Preparation time and resources | SP-K8 F and Q; SP-K9 Q; TL-K8 Q | RC-SIM LC-0 and LC-2/MD2 | ML-E4 |
| 6 | Strand budget fit (L4@MD2) | SP-K2..K4 F on held-out in RC-SIM; TL-K1 F (NI vs ML-P3) | RC-SIM LC-0 → DS-HO | ML-E3 + ML-E4 |
| 7 | Organisation; metadata; English | KPI-05 Q; KPI-04 Q; KPI-09 suite green (en) | RC-SIM LC-U | ML-E4, ML-E5 |
| 8 | Owner acceptance | OA items marked P4 ● | RC-NUC | ML-E6 |

### AC-V3 (ML-V3 first regular release, alternative: ML-P2 + English + organisation)

| # | Check | KPI / threshold | RC / LC / DS | Evidence |
|---|---|---|---|---|
| 1 | All AC-P2 rows sustained (ML-P2 levels current, ML-R1/R3) | as AC-P2 | RC-SIM LC-1 / LC-U | ML-E4, ML-E5 |
| 2 | English UI (ML-C22 L5:en) | KPI-09 suite green (en) | CI | ML-E5 |
| 3 | Organisation and collections (ML-C8 L5) | KPI-05 Q; KPI-04 Q | RC-SIM LC-U → DS-LIB-SCALE 5,000 | ML-E4 |
| 4 | Owner acceptance | OA items marked P2 ● plus OA-11, OA-16 | RC-NUC | ML-E6 |

### AC-P5 (ML-P5 progressive start)

| # | Check | KPI / threshold | RC / LC / DS | Evidence |
|---|---|---|---|---|
| 1 | Lead-time spike positive (ML-F12) | SP-K10 F | RC-SIM LC-2/MD3 | ML-E4 |
| 2 | Headroom and start time | SP-K10 Q; TL-K2.F@MD3 Q; TL-K5 Q | RC-SIM LC-2/MD3 → gate songs | ML-E4 |
| 3 | Quality vs background-prepared | KPI-13 Q | RC-SIM → DS-HO | ML-E3 |
| 4 | Strand L4@MD3 | strand KPIs F under LC-2/MD3 | RC-SIM | ML-E3 + ML-E4 |
| 5 | Owner acceptance | OA items marked P5 ● | RC-NUC | ML-E6 |

### AC-P6 (ML-P6 full live)

| # | Check | KPI / threshold | RC / LC / DS | Evidence |
|---|---|---|---|---|
| 1 | Full-live checkpoint positive (ML-F13) | SP-K10 F at MD4 | RC-SIM LC-2/MD4 | ML-E4 |
| 2 | As AC-P5 rows 2–4 at MD4; TL-K2.F@MD4 Q (TH-A) | per §6 | RC-SIM LC-2/MD4 | ML-E3, ML-E4 |
| 3 | Owner acceptance | OA items marked P6 ● | RC-NUC | ML-E6 |

## 10. Pointers required by ADR-0011 and ADR-0013

| ID | Rule | Marker |
|---|---|---|
| KPI-G30 | ADR-0011 condition (2), "candidate within the per-KPI margin": a candidate is within margin iff its held-out point estimate misses the F threshold by no more than 0.1 × abs(T − B). T = threshold; B = trivial-baseline value of the KPI (the classical method SP-A1.3/A2.3/A3-baseline result on the same songs, or chance level). The CI of the estimate is reported in the plan job; if the CI half-width exceeds the margin, the cto records that the margin decision is statistically uncertain. Rationale: adaptation is plausible only if the candidate already covers ≥ 90 % of the way from trivial baseline to threshold. The cto records T, B, estimate and CI. | rule [DECISION ADR-0016]; 0.1 [HYPOTHESIS] |
| KPI-G31 | CEO-confirmed values and readings: every Q threshold marked "CEO" in §5; TL-K1 Q; whether the playable-reduced verdict counts in the TL-K1 headline (default: counts, full share reported separately); the BZ-28 reading (TL-K2 headline excludes the song intro, ADR-0017); any TH-B-SRC promotion (OQ-19); the lyrics headline variant (OQ-13); accepted deviations at release gates. The cto bundles them as one compact decision request per gate (CEO-16). | [DERIVED CEO-16, OQ-10, SP-91, ML-91] |
| KPI-G32 | ADR-0013 stop rule "resource demand exceeds the metrics.md budget": the budget is the RC-SIM limits (MemoryMax, CPUQuota) plus SP-K8 F (RTF) and SP-K10 F for live modes. A candidate exceeding them with no identified reduction path is stopped. | [DERIVED ADR-0013] |
| KPI-G33 | Strategic or irreversible redirects based on RC-SIM evidence require RC-SIM-CAL done or an explicit CEO decision. This covers adopting ML-A5 as a permanent end state, the ML-A6 performance-class split, and dropping ML-P5/P6 for feasibility reasons. Temporary deferrals by the cto remain allowed. | [DECISION ADR-0018] basis CEO-16, R-20 |

## 11. Metric governance

| ID | Rule | Marker |
|---|---|---|
| KPI-G40 | Held-out discipline: no tuning, threshold setting, screening or model selection on DS-HO (ADR-0012). Every DS-HO run is logged in the held-out ledger (committed, lyric-free: date, KPI, method version, purpose, metrics.md version). | [SOURCE ADR-0012]; ledger [DECISION ADR-0016] |
| KPI-G41 | Held-out cap: at most 2 held-out evaluations per strand or capability per milestone. A 3rd needs a cto note (reason, changes since the last run) and reviewer approval. Beyond that, the cto creates a new frozen split `split/vN+1` (ML-R3). | [DECISION ADR-0016] |
| KPI-G42 | Every evidence report stamps: metrics.md version, KPI block versions, split version, gate list version, RC version incl. calibration status, LC, product commit, method/model versions, seeds. | [DECISION ADR-0016] |
| KPI-G43 | Versioning: each KPI block has `version` (integer; bump on any change of procedure, data, unit or threshold). metrics.md minor version bumps on additions/refinements and major on changed F/Q semantics of a credited KPI. Change log in §12. | [DECISION ADR-0016] |
| KPI-G44 | Effect on credits: a threshold change or split change triggers ML-R3. A profile version change (RC-SIM calibration) requires re-evidence of affected L4/L5 credits at the next milestone exit; until then credits stand, flagged. | [DERIVED ML-R3]; profile rule [DECISION ADR-0016] |

Change authority (consistent with CEO-16, TL-11/TL-12, SP-91, ML-91) [DECISION ADR-0016]:

| Change | Decides | Check | Record |
|---|---|---|---|
| Add a KPI; refine a procedure without changing its threshold semantics | cto | reviewer | block version, change log |
| Set a TH-X value for an F threshold via its VM | cto | reviewer verifies VM-10 order (before evidence) | idem |
| Tighten any threshold; add a diagnostic | cto | reviewer | idem |
| Loosen an F threshold | cto with recorded rationale (catchball TL-12/SP-91), never after seeing the judged held-out result of the same evaluation (ML-R5) | reviewer | idem |
| Set or change a Q threshold marked CEO; loosen any Q threshold; accept a Q miss at a gate | CEO (cto proposes; KPI-G31) | — | idem + CEO decision record |
| Promote a value to TH-B-SRC (e.g. latency, OQ-19) | CEO | — | ADR (authority CEO) |
| Change RC-SIM parameters | cto (calibration result applies by RC-SIM-CAL step 3) | reviewer | ADR-0018 (edited in place) |
| New frozen split / gate list version | cto | reviewer | ledger, ML-R3 |

## 12. Registers, change log, maintenance

| Item | Reference |
|---|---|
| Narrowed | OQ-10 (list of CEO-confirmed values: §5 column CEO, KPI-G31), OQ-16 (protocol VM-07) |
| New open questions | OQ-18 (electrical loopback setup), OQ-19 (binding status of latency), OQ-20 (owner judgement tasks on the dev PC; non-blocking), OQ-21 (optional owner sudo rule for a per-CPU clock cap) |
| New risks | R-19 (profile fidelity), R-20 (reference NUC far below assumption), R-21 (statistical power / held-out overuse) |
| Decisions | ADR-0016 (metric governance and acceptance statistics), ADR-0017 (operational readings of BZ criteria), ADR-0018 (RC-SIM profile v0.1) |

| ID | Rule | Marker |
|---|---|---|
| KPI-G90 | Update this document when a VM produces a threshold value, RC-SIM changes, a KPI is added, a CEO confirmation arrives, or catchball adjusts a threshold. Owner: cto (qa maintains procedures). | [PROPOSAL] basis TL-11, SP-90, ML-90 |

Change log

| metrics.md version | Date | Change |
|---|---|---|
| 0.1 | 2026-11-29 | Initial version (Task 3), including independent-review fixes (judgement forms, VM-01 suites, RC-SIM ballast and hygiene, B-CAL v0, held-out cap, triggered items). |
| 0.2 | 2026-11-29 | Task 4 consistency fixes: AC-V3 checklist (ML-V3); AC-T1 row 5 (ML-F4 before screening, ML-D29); VM-08 fallback clarification (provisional values at ML-T1 exit, replaceable before ML-T2 judging). No threshold changed. |
| 0.3 | 2026-11-30 | Task 5 review: editorial pointer replacements (VM-02 report location, TL-K1 test-automation interface, §2.2 GPU rendering/compute pointers), no semantic change. KPI-11 version 2: procedure (a) adds a scope-membership check (every measured PID in the scope cgroup, else the run is invalid); §2.2 row "Scope membership" (ADR-0021, R-25). No threshold changed. |
| 0.4 | 2026-11-30 | Editorial/consistency (final cross-cutting review): front-matter date aligned with the 0.3 change-log row; no threshold change. |
| 0.5 | 2026-11-30 | Editorial: references to answered open questions replaced or removed; no threshold change. |
| 0.6 | 2026-11-30 | Reference CPU N250 (ADR-0018); KPI-G33 guard: RC-SIM-CAL or explicit CEO decision; DS-REC-I from a dataset, owner recordings only if none fits (GOV-HQ4); DS-REC-R without owner recordings; no threshold change. |
| 0.7 | 2026-12-03 | KPI-G16: genre classes and register boundary fixed, small strata merged also for split balancing; DS-DEV/DS-HO balanced over all KPI-G16 strata (#371); no threshold change. |
| 0.8 | 2026-12-04 | KPI-11 version 3: B-CAL v0 runs without the RC-SIM ballast, which made its time irreproducible (§2.3, ADR-0018, #416); no threshold changed. |
| 0.9 | 2026-12-04 | KPI-11 version 4: B-CAL runs of (b) are valid only with non-scope CPU use ≤ 3 % (other runs: 10 %), profile `rc-sim/0.1.2-uncalibrated`; chosen after the runs of #420, which cannot count under it; no threshold changed. |
| 0.10 | 2026-12-05 | SP-K2 version 2 and SP-K3 version 2: note matching removes a separately estimated global offset before the overlap matching (§6.2 common rules); overlap matching on raw times read large offsets as small (#425). SP-K2 match share unchanged (its matching-based diagnostics change); no threshold changed. |
| 0.11 | 2026-12-05 | VM-10 values for ML-T2 (cto), basis VM-08 (vm-08-sensitivity-v1): SP-K2 version 3: F ≥ 0.90, Q ≥ 0.95, class X. SP-K3 version 3: judged as median over songs instead of a share of songs; F (i) ≤ 36 ms and (ii) ≤ 25 ms, Q (i) ≤ 22 ms and (ii) ≤ 23 ms, class X; TL-K3.G and TL-K4.G follow by reference. SP-K4 version 2: values unchanged, confirmed as provisional (class H). SP-K1 version 2: baseline method `mask`. §6.2 VM-10 notes. No other threshold changed. |
| 0.12 | 2026-12-05 | RC-SIM profile `rc-sim/0.2-uncalibrated`: phase-locked CPU-time ballast replaces quota plus demand ballast, which starved multi-threaded loads (§2.2, ADR-0018, #429); KPI-11 version 5: (a) and (e) worded for a profile without quota in ballast runs; no threshold changed. |
| 0.13 | 2026-12-06 | SP-K1 version 3: (a) level-adjusted VLI-L = VLI minus the off-note accompaniment level change ΔL, F adds ΔL median >= -3 dB, baseline method `centre` (OQ-28). SP-K3 version 3 kept: note coverage is judged by SP-K2 on the same notes (OQ-29). SP-K4 version 3: syllable share over text syllables only; F/Q values unchanged (OQ-30). Recomputed from existing evidence ([oq28-30-kpi-versions](../evidence/reports/oq28-30-kpi-versions.md)); no threshold changed except the SP-K1 F form. |
| 0.14 | 2026-12-09 | Host hygiene (§2.2): a run above the non-scope limit is busy; for TL-K5 and TL-K6 (version 2 each) busy runs count fully (exposure, events, replays), and a miss caused only by a foreign CPU burst may be re-measured when it decides the verdict; other runs stay invalid when busy. Decided by the cto after the busy runs of WP-M2-31 and WP-M2-40 were seen (they hold 2 stream-start events and 0 events); applied to both. No threshold changed; B-CAL 3 % and RC-SIM calibration unchanged. |
| 0.15 | 2026-12-11 | TL-K4 version 2: TL-K4.S drops DS-REC-R reference frames over silence (-50 dBFS). Decided in agent authority (refinement, #620) after the version 1 TL-K4.S sung Q miss was seen; version 1 values are reported next to version 2. No threshold changed; no TL-K4.S level was credited. |
| 0.16 | 2026-12-15 | SR-DP03 partial redirect ML-A4 (ADR-0040): TL-K1 version 2 (contour-scored auto songs are playable-reduced; oracle (a) uses SP-K6.S:c; full and reduced share separate; corrected songs not counted); SP-K6 version 2 (sub-metric SP-K6.S:c, auto score taken in the product's mode, note-level result reported as trigger); AC-P3 rows 1 and 2 reworded accordingly. No threshold changed; theta_a stays provisional 0.90. |
| 0.17 | 2026-12-15 | VM-10 values under scoring rules v1 (cto), basis [vm-08-sensitivity-v2](../evidence/reports/vm-08-sensitivity-v2.md): SP-K3 version 4: F (i) ≤ 44 ms and (ii) ≤ 60 ms, Q (i) ≤ 32 ms and (ii) ≤ 60 ms; (ii) at the last grid level with ratio 1.000, not the interpolated cliff (V8b-R1). SP-K2 F/Q unchanged (V8b-1), SP-K4 unchanged and provisional (V8b-6). §6.2 VM-10 notes: rules-v1 revisit discharged. No other threshold changed. |
