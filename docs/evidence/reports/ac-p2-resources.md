---
id: ac-p2-resources
evidence: ML-E4 (TL-K8 resource fit of the game, RC-SIM LC-1); proposes ML-C19 L3
wp: WP-M3-05
traces: AC-P2 row 5, TL-K8, DR-HW02, DR-M10, ML-C19, ML-C21, ML-D02, LC-1, DS-GATE-C
date: 2026-12-11
---

# AC-P2 row 5: resource fit of the game (TL-K8) and the runtime budget share

Numbers and song ids (prefix of the [corpus-v2](../manifests/corpus-v2.jsonl) id) only; no title, artist, lyric or path. Per-run and per-song values: [ac-p2-resources.json](ac-p2-resources.json); raw runs under `$USN_WORK_DIR/runs/job8437-tlk8*/`.

## 1. Verdict

| Row | Threshold | Measured (maximum over runs) | Verdict |
|---|---|---|---|
| TL-K8 F, RAM (B-QA) | no OOM kill, `memory.peak` <= `MemoryMax` (12 GiB) | 0 OOM kills; 1.71 GB (1.59 GiB, 13.3 %) | **pass** |
| TL-K8 Q, RAM | `memory.peak` <= 0.85 x `MemoryMax` (10.2 GiB) | 1.59 GiB | **pass** |
| TL-K8 CPU, iGPU | diagnostic | §3 | reported |
| TL-K8 storage F / Q | F reported; Q TH-X (CEO, once the NUC storage is known) | §5 | reported, no Q verdict |

**AC-P2 row 5: pass** in RC-SIM `rc-sim/0.2-uncalibrated` LC-1. No reference-platform claim (R-19, R-20).

## 2. Stamps and procedure

| Item | Value |
|---|---|
| metrics.md / KPI block | version 0.14 / TL-K8 v1 |
| Profile / LC | `rc-sim/0.2-uncalibrated`, LC-1, ballast on; recorded in every run record |
| Product commit | `e8147a6042e7`, release build (`product/build.sh --release`) |
| Songs | all 30 of `gate-c/v1` ([splits](../splits/gate-c-v1.json)), longest (318 s) included; 7,062 s of audio, 6,632 s played |
| Library | the owner corpus folder, 525 entries, scanned by every run before play (2.3 s to 3.5 s) |
| Harness | [`product/tests/resfit_run.py`](../../../product/tests/resfit_run.py), verdict and ledger by `usn.resfit` |
| Runs | 15 `usn-rcsim run`, 2026-12-10 14:17 UTC to 2026-12-11 04:03 UTC; 11 valid, 4 invalid by host hygiene (§6) |

Per run: one product process (nested `gamescope --backend headless`, 1920 x 1080 at 60 Hz, iGPU UHD 630) inside the scope scans the library, then 2 or 3 gate songs (longest first) are chosen in the list and sung until the product ends them: playback to a private null sink through the real device driver (`cpal`), microphone from a private null sink with a tone changing every 0.5 s (AT-02), live pitch and scoring active (every song scored). `memory.peak`, `oom_kill` and the hygiene verdict are the RC-SIM record of the whole scope. Per song the harness reads the CPU time of the product cgroup (ballast is in a sibling cgroup), the DRM fdinfo engine time of its processes and the scope's memory split at 10 Hz. The only DRM device any of them opened is the iGPU (`0000:00:02.0`).

Corpus access read-only through the owner wrapper (M1-R1), under the RC-SIM host lock, on the host (ADR-0018, ADR-0021).

## 3. Memory, CPU, iGPU

Per song, over the 30 songs of the valid runs. CPU is percent of one CPU, averaged over the song's playback.

| Quantity | min | median | max |
|---|---|---|---|
| Scope `memory.current` during the song | 0.99 GB | 1.22 GB | 1.71 GB |
| of it anonymous / file pages / shared memory (each its own maximum) | 0.61 / 0.38 / 0.35 GB | 0.72 / 0.48 / 0.39 GB | 0.83 / 0.94 / 0.45 GB |
| Product CPU | 26.5 % | 30.6 % | 52.0 % |
| iGPU render engine busy | 38.0 % | 40.4 % | 41.2 % |
| Engine frame rate (diagnostic; frame cost: [frame-cost-rcsim](frame-cost-rcsim.md)) | 56.4 fps | 58.7 fps | 59.5 fps |
| Audio xruns | 0 | 0 | 0 |

The copy and video engines stayed idle. Whole-run product CPU including start and library scan (scope usage minus ballast): 34.2 % to 43.5 %. No run was CPU throttled (ballast runs have no quota).

## 4. Budget ledger (DR-HW02), runtime share

| Resource | Limit | Runtime share (ML-P2, LC-1) | Headroom | Left for preparation |
|---|---|---|---|---|
| Memory (`MemoryMax`) | 12 GiB (12.88 GB) | 1.71 GB (highest scope peak) | 1.93 GB (15 %, TL-K8 Q) | 9.24 GB (8.61 GiB) |
| CPU (share of the 4 reference CPUs) | 200 % | 52 % (highest per-song average) | none defined | 148 % |

The CPU figure is a per-song average, not a short-time peak; whether preparation can use the rest without disturbing play is judged under LC-2 (ML-P4), not here. Re-measured at each release milestone (DR-HW02).

## 5. Storage footprint

Apparent file sizes of the release build as it exists before packaging (WP-M3-09/10), at commit `7ad39ee`.

| Part | Bytes |
|---|---|
| Godot engine binary (the editor binary; an export template is smaller, so this overstates) | 146,414,384 |
| Game core library (`libusn_gdext.so`) | 7,104,768 |
| Game project (scripts, fonts, translations, imported assets) | 2,033,321 |
| Bundled preparation environment (`usn-prep` and `usn-prep-env`: CPython, locked packages, notices) | 808,731,003 |
| **Total** | **964,283,476** |

Not in the bundle: the preparation model weights, which `build.sh` installs into the data directory (Spleeter 2stems 78.6 MB, Whisper small 486 MB). The system `ffmpeg`, GPU drivers and audio server are host software.

Library index, preferences, logs and product state written by one run over the 525-entry library: 1.33 MB. Playing a classic song prepares nothing, so TL-K8's artefact bytes per song do not arise under LC-1; they belong to the preparation load conditions (SP-K9, TL-K8 under LC-2).

## 6. Deviations and limits

| ID | Item | Effect |
|---|---|---|
| D1 | `gamescope --backend headless`: frames are composited on the iGPU, no physical display | Memory of a display swapchain on the reference screen is not covered |
| D2 | AT-02 input is a tone sequence, not a voice | Same capture, pitch and scoring path; CPU of the pitch tracker on real voice may differ |
| D3 | 2 or 3 songs per product process, so no long session | Slow growth over an evening is not covered |
| D4 | 4 runs invalid (non-scope host CPU 10.8 % to 26.9 % against the 10 % limit); their songs were measured again. Scope peaks of the invalid runs: 1.17 GB to 1.30 GB | none on the verdict |
| D5 | Every run but the first hid `/dev/input`, so virtual gamepads of other jobs could not drive the product | none; pad input is not part of LC-1 |
| D6 | `memory.peak` charges file pages to the scope only when no other process cached them first | The peak depends on the host's page cache; even the sum of the three highest split values (2.22 GB) is far below Q |
| D7 | The product ends a song at its last note or `#END`, so a song's played time is up to 54 s shorter than its audio | none |
| D8 | Later commits on `main` change the measured path (play screen and FSR shaders #616, song preview #618, model installation #619) | The verdict is for `e8147a6` (M3-R5); spot check in §7; the release-candidate check (M3-C02) decides on re-measurement |

## 7. Spot check on current `main`

One further valid run of the same harness at `7ad39ee` (current `main` merged), 3 longest gate songs, library of 525 entries: `memory.peak` 1.49 GB (11.6 % of `MemoryMax`), 0 OOM kills, product CPU per song 29.8 % to 42.4 %, iGPU render busy 37.7 % to 38.4 %. Peak and CPU are inside the ranges of §3 and §4; the render share is up to 0.3 points below the lowest of §3. It is a spot check, not the gate set.

## 8. Credits proposed

**ML-C19 L3** ("automated measurement jobs stamp profile version on every ML-E4"): this run is an unattended, resumable job, and every one of its records carries the profile version, written by `usn-rcsim`, through which the RC-SIM measuring jobs run. L2 is current ([reproducibility](rc-sim-v0.1-reproducibility.md), [profile 0.2](rc-sim-v0.2-gang-ballast.md)). Proposal only: the level table changes with the credit decision (GOV-V2). ML-C21 L4 also needs the footprint of the packaged artefact against a storage budget; not proposed.

## 9. Recompute (GOV-RV2)

```
# host; W = owner corpus wrapper; after product/build.sh --release
W bwrap --dev-bind / / --tmpfs /tmp/.X11-unix --tmpfs /dev/input --die-with-parent -- \
  uv run --project tools --locked python -I product/tests/resfit_run.py run --run-id NEW_ID --per-chunk 3
#   exits 3 while songs are left; run again to resume
W uv run --project tools --locked python -I product/tests/resfit_run.py report --run-id NEW_ID
```
