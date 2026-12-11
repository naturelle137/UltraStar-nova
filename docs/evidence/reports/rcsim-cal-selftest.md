---
id: rcsim-cal-selftest
evidence: tool self-test (no calibration evidence, no maturity credit)
wp: WP-M3-12
profile: rc-sim/0.2-uncalibrated (f_core 0.5)
tool: usn-rcsim-cal pack at 9c371df (rcsim-cal.tar.gz sha256 df71935baf7361fb9c90156fccac601aef1f55b795d55c91d7673df2b2d73a99, 315 MB; folder 663 MB)
workload: bcal/0.1 (definition sha256 prefix 94dce020c2edf4a4), CPython 3.13.18
host: dev PC (i9-10900K, 20 CPUs), Bazzite, 2026-12-11
---

# RC-SIM-CAL folder self-test

Lyric-free. Run record: `$USN_WORK_DIR/runs/rcsim-cal-self-8442d`.

## 1. Clean container

Archive extracted into an empty directory and `calibrate` run in a `registry.fedoraproject.org/fedora:45` root filesystem under `bwrap --unshare-all --clearenv`: no network, no repository, no `USN_*`, no `uv`, `python3` or `git`. Exit 0, one record in `results/`, transcript hashes equal to §2. `lscpu`, `free -m` and `lsblk` are `unavailable` there (not in that image); they are read on a Bazzite host (§2).

## 2. RC-SIM self-comparison

`usn-rcsim run --lc LC-0 --no-ballast -- <copied folder>/calibrate`: exit 0, affinity CPUs 2-5, quota 200 %, no violation. **Run invalid** (host hygiene: non-scope CPU 31.2 %, limit 10 %; other jobs on the shared host). A first attempt with the same folder before the §3 fix was invalid for the same reason (32.6 %). The timings below are therefore not a `t_SIM`.

| Quantity | Value |
|---|---|
| `inference_wall_s` | 54.04 |
| kernel 1 / 4 threads, s | 2.22 / 4.82 |
| transcript sha256 prefixes (FSS-02/04/05) | 3b749598, cb0e72aa, 1bb2b299 (equal to the counted B-CAL v0.1 runs of 2026-12-06) |
| facts | `lscpu`, `free -m`, iGPU IDs, storage read; `session` = `KDE` |

`usn-rcsim-cal compare R.json R.json`: c = 1.0, kernel ratios 1.0, `same_transcripts: true`, `calibration_evidence: false` ("identical files: c = 1 by construction, no calibration evidence"). `f_core` unchanged.

## 3. Finding: transcripts depend on the visible CPU count

With the frozen workload (`threads` 4) numpy's BLAS still used one thread per visible CPU: affinity 4, 8 and 20 CPUs gave three different transcript sets (e.g. FSS-02 1237, 1411, 1512 characters), so the timed work differed. `calibrate` sets `OPENBLAS_NUM_THREADS=4`; with it, 4 and 20 visible CPUs both give the reference hashes. The N250 has 4 CPUs. `compare` reports `same_transcripts`.

## 4. Not verified

- Start from Steam in gaming mode on a NUC (owner sheet steps 2-3): needs the device.
- Another CPU model may select other numeric kernels and give other transcripts; `same_transcripts: false` then marks c as containing a work difference.
