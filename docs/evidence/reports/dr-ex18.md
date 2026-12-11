---
id: dr-ex18-report
status: draft
traces: [WP-M3-09, DR-EX18, DR-AD10, DR-TE13, DR-IF17, KPI-14, KPI-11, TL-K8, ML-C21, R-25, SYS-25]
---

# DR-EX18: packaging formats

Lyric-free. Date 2026-12-11, dev PC (Bazzite 45, Kinoite). Prototype scripts: [experiments/DR-EX18-packaging](../../../experiments/DR-EX18-packaging/README.md). Decision: [ADR-0037](../../decisions/0037-packaging-format.md). No KPI or maturity credit is claimed: KPI-14 (clean install from a CI artefact, smoke run with DS-FIX, two builds) belongs to WP-M3-10.

## Outcome

Of three formats, two reach the product in the RC-SIM scope; **Flatpak leaves it** (R-25), so the stop rule of DR-EX18 drops it as a measured format. The relocatable tarball passes every check; the AppImage payload could not be completed to a self-mounting file. Decision: tarball.

| Check | A relocatable tarball | B AppImage-class | C Flatpak bundle |
|---|---|---|---|
| Artefact | `usn-nova.tar.xz` 248.6 MB | `payload.squashfs` (zstd) 316.7 MB; runtime ELF not added | `usn-nova.flatpak` 253.0 MB |
| Installed size | 957 MB (Godot 140 MB, worker bundle 809 MB) | 957 MB AppDir; mounted, no extraction | 967.8 MB plus runtime Platform 25.08 (installed on Bazzite) |
| Install on Bazzite (no root) | `install-tarball.sh`: user-level, `current` link, previous version kept, `.desktop` validated (`desktop-file-validate` 0) | not testable without runtime; `AppRun` of the AppDir starts the game headless | `flatpak --user install --bundle` ok |
| Launch in Gamescope (headless, iGPU) | pass (host and container) | `AppRun` only | pass: OpenGL on Intel UHD Graphics 630 (CML GT2) |
| Non-Bazzite | pass: clean Ubuntu 24.04 userland (skopeo + bwrap), no missing libraries, iGPU through host DRI nodes, worker bundle starts | not tested | not tested (Flatpak is distribution-independent, but out by the scope result) |
| Microphone, PipeWire | capture opened on the default input without error, event `audio.input-replaced`, audio on a PipeWire sink: host and container | n/a | pass with `--filesystem=xdg-run/pipewire-0` and `--socket=pulseaudio` |
| iGPU | `DRI_PRIME` selects Intel UHD 630 on the host and in the container (needs `/sys` and `/dev/dri` in the container; without `/sys` Mesa fell back to llvmpipe) | n/a | Intel UHD 630 |
| All PIDs in the RC-SIM scope | **yes**: `usn-rcsim run --lc LC-1`, `violations: []`, `valid_except_hygiene: true` (host, container) | not run | **no**: game, `bwrap` and `xdg-dbus-proxy` run in `app.slice/app-flatpak-io.github.naturelle137.UltraStarNova-*.scope`, not in the wrapping scope; same with `flatpak build` |
| Worker bundle | inside the tree (`usn-prep --help` runs in Ubuntu) | same | same |

## Runs

| Run | Launcher | Result |
|---|---|---|
| `rcsim-20261211T184805Z-1388862` (LC-1) | tarball extracted on the host, headless Gamescope, null sink, default microphone, 8 s product measurement | exit 3: `violations: []`, hygiene failed (host non-scope CPU 13.29 %, limit 10 %; other jobs and the gate ran); product: audio on the PipeWire sink, 0 xruns, `valid`, 196.7 MB peak RSS, frame interval p50 17.6 ms |
| `rcsim-20261211T194723Z-1605744` (LC-1) | tarball in the Ubuntu 24.04 container | exit 3: `violations: []`, hygiene failed (host non-scope CPU 26.93 %); 3 xruns on the loaded host, `valid`, 214.4 MB peak RSS |
| Flatpak, `systemd-run --user --scope` around Gamescope | `flatpak run` | processes in `app-flatpak-*.scope`; game ran 14 s, OpenGL on the iGPU, `audio.input-replaced` |

The two RC-SIM runs prove scope membership and function, not performance: their host hygiene check failed because other jobs and this job's gate were running, so they are not valid performance evidence (DR-IF12; the checks that make a run invalid for membership, `violations`, are empty). Run records are in `USN_WORK_DIR/runs/`.

## Findings
- Tarball dependencies on the host: glibc, `libpipewire-0.3`, `libasound`, X11 or Wayland client libraries and Mesa (`libgl1-mesa-dri`; without it OpenGL falls back to llvmpipe, a visible slow path). Bazzite has all; Ubuntu needs them installed (a normal desktop has them).
- The 809 MB worker bundle dominates the footprint (Python 808 MB, notices 0.5 MB); the Godot binary used is the editor build (140 MB). WP-M3-10 should use an export template and prune the Python tree (TL-K8).
- An AppImage needs `libfuse2` (not in a default Ubuntu 24.04); its runtime is a third-party binary an agent job does not download unpinned, so format B stays unmeasured. The squashfs of the same tree is 27 % larger than the xz tarball.
- Flatpak puts the game in its own transient scope on both launch paths; no workaround that keeps the owner's normal launcher was found.
- Not verified: Steam's non-Steam entry on the real gaming mode (Bazzite), a second build of the same commit (KPI-14), reproducibility of the xz archive. Headless Gamescope stands in for gaming mode; the owner acceptance OA-02 closes the gap.
