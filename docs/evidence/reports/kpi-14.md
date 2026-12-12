---
id: kpi-14
evidence: ML-E5 (KPI-14 suite run on the CI artefact); ML-C21 L2 and L3 proposed, no L5 credit
wp: WP-M3-11
traces: WP-M3-11, DR-M13, AC-P2 row 8 (install part), KPI-14, ML-C21, TL-K8, SYS-25, ADR-0037, OA-01
date: 2026-12-12
commit: b416451 (main; the artefact of the CI workflow `Artefact`, run twice by `workflow_dispatch`)
---

# KPI-14: clean install and smoke run of the CI artefact

Lyric-free. Raw result: [kpi-14.json](kpi-14.json). Tool: `python -m usn.installsuite --artefact DIR_A DIR_B [--wrapper "podman exec -i CTR"] [--tmp-base DIR]` (class `ArtefactAdapter`). Procedure and thresholds: [metrics.md](../../strategy/metrics.md) KPI-14 (read there). Install guide: [install](../../development/install.md).

## 1. Verdict

| Item | Result |
|---|---|
| Bazzite 45 (dev PC, glibc 2.44) | **pass**, both builds |
| Non-Bazzite: Ubuntu 26.04.1 (glibc 2.43) | **pass**, both builds |
| Non-Bazzite: Ubuntu 24.04.5 (glibc 2.39) | **fail**: the game does not start ([#661](https://github.com/naturelle137/UltraStar-nova/issues/661), [#662](https://github.com/naturelle137/UltraStar-nova/issues/662)) |
| Two builds of one commit | both pass on every host that starts the game |
| Songs and settings through reinstall and uninstall | byte-identical (user song, imported song, planted `settings.json`) on Bazzite and Ubuntu 26.04 |
| KPI-14 as a whole | **pass for distributions with glibc >= 2.43; not met for older ones** until #661 is fixed. AC-P2 row 8 (install part): the verdict is "pass on Bazzite and one non-Bazzite Linux (Ubuntu 26.04)"; the limit is part of the verdict |

## 2. Procedure

- Artefact: runs 48995886668 and 48995894968 of `.github/workflows/artefact.yml` on `main` at b416451 (two builds of one commit; `ubuntu-26.04` runner, 6.5 to 13 min). Downloaded with `gh run download`; checksum checked by `install.sh`.
- Per build and host (one temporary HOME with temporary XDG directories, nothing outside it): plant a user song and a `settings.json` → `install.sh usn-nova.tar.xz` (default prefix `~/.local`) → start headless with the dummy audio driver through `~/.local/bin/usn-nova` (screen `menu`, exit 0, no `ERROR` on stderr) → copy the DS-FIX sync song (synthetic, `tests/fixtures/txt/sync-song`) into the song folder → play it through the control interface (select, start, result screen, no `ERROR`) → install the same tarball again → `install.sh --uninstall`.
- After reinstall and uninstall: songs and `settings.json` byte-identical; after uninstall no file left outside the XDG application folders except the engine log folder (§4); no file created outside the allowed install locations (`~/.local/{opt,bin,share/applications,share/icons}`, the XDG folders).
- Non-Bazzite: rootless `podman` containers `ubuntu:24.04` and `ubuntu:26.04`, every command through `podman exec -i`, with the host libraries named in kpi-14.json (ALSA, PipeWire, X11, GL, Vulkan, fontconfig, Wayland, xkbcommon; the set was not minimised).
- Measured on the host without the RC-SIM wrapper and without a performance claim: this is a functional check; times below are for orientation.

## 3. Results

| | Bazzite 45 | Ubuntu 26.04 |
|---|---|---|
| Install (s, build A / B) | 1.79 / 1.99 | 2.17 / 2.13 |
| Start to quit (s) | 0.59 / 0.62 | 0.35 / 0.34 |
| Play DS-FIX sync song (s wall) | 10.12 / 10.11 | 9.84 / 9.83 |
| Findings | none | none |

Smoke deviation: KPI-14 names "play 10 s"; the DS-FIX sync song is 9.4 s long, so the suite requires the song clock to reach 9.0 s and the result screen (end of the song). Ubuntu 24.04: `install.sh` works (9.0 s); the start fails (§5).

## 4. Footprint (TL-K8 storage, L4 input)

| Item | Value |
|---|---|
| Artefact `usn-nova.tar.xz` | 198.5 MB (DR-EX18 prototype: 248.6 MB) |
| Installed tree | 824.7 MB (`game/` 792 MB, mostly `usn-prep-env` with 3173 of the 3178 differing files; NOTICES 15 MB) |
| After an update | about 1.65 GB: `install.sh` keeps one previous version |
| Left after uninstall | the engine log folder `$XDG_DATA_HOME/godot/app_userdata/UltraStar nova/logs/` (two small log files per start); songs, settings and the `usn` folders by design |

Builds are not bit-identical: the tarball checksums differ (`2c20e4e1...`, `c76bbcb6...`), 3178 of the files differ (3173 in `usn-prep-env`, the four FFmpeg libraries, `usn-nova.pck`). KPI-14 asks only that both pass; the difference is information.

## 5. Defects

| Issue | Finding |
|---|---|
| [#661](https://github.com/naturelle137/UltraStar-nova/issues/661) | The artefact needs glibc 2.43 (`libswscale.so.10`; `libusn_gdext.so` 2.39) because CI builds on `ubuntu-26.04`: no start on Ubuntu 24.04, Debian 12/13, RHEL 9/10. ADR-0037 names "glibc" as dependency without a minimum. |
| [#662](https://github.com/naturelle137/UltraStar-nova/issues/662) | When the extension cannot load, the game prints script errors to stderr only and neither reacts to `quit` nor exits (exit 124 under `timeout`); a player sees an empty window. |
| [#663](https://github.com/naturelle137/UltraStar-nova/issues/663) | `install.sh` fails (`Directory not empty`) when two installs start in the same second; the suite waits for the next second. |

## 6. Level proposals (ML-C21)

| Level | Proposal | Basis |
|---|---|---|
| L2 (reproducible install procedure; SYS-27 review check; smoke run on a non-Bazzite Linux) | proposed for the install and smoke parts; the SYS-27 review check is not assessed here | §1, §3; limit: non-Bazzite smoke passes on glibc >= 2.43 only (#661) |
| L3 (CI produces an installable artefact) | proposed | run 48995886668 and 48995894968: tarball, checksum and `install.sh` as workflow artefact, installed and played from the download |
| L4 footprint input | §4 | |

## 7. Not covered

Steam gaming mode and Gamescope (owner acceptance OA-02); a real microphone and iGPU rendering (the smoke uses the dummy audio driver and no display; DR-EX18 covered both for a local tarball); update over a different build (only the same tarball was installed twice); distributions other than the two Ubuntu releases; installation on the NUC (OA-01).
