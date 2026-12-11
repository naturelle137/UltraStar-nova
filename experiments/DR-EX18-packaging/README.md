# DR-EX18: packaging formats

| Field | Definition |
|---|---|
| Served capability | TL-P5 / BZ-17 (install and start on the reference platform), ML-C21. |
| Hypothesis | DR-EX18: one packaging format installs and launches on Bazzite (desktop and Gamescope) and on one non-Bazzite Linux, with microphone access and iGPU rendering, and keeps every process in the RC-SIM scope. |
| Metric | No SP-K metric. Per format: pass/fail of install, launch, microphone, iGPU, PID-in-scope (KPI-11 (a)), footprint in bytes. |
| Decision rule | Format that cannot reach the PipeWire microphone, or whose processes leave the RC-SIM scope with no verified workaround, is dropped as a measured format. Of the rest, the one with complete evidence and the fewest runtime dependencies wins; fallback relocatable tarball (DR-AD10). |
| Timebox | 2 jobs. |
| Stop | ADR-0013: both remaining formats fail the rule. |
| Fallback | Relocatable tarball. |

Formats: A relocatable tarball, B AppImage-class (AppDir and squashfs payload), C Flatpak bundle. Result: [dr-ex18 report](../../docs/evidence/reports/dr-ex18.md), decision [ADR-0037](../../docs/decisions/0037-packaging-format.md).

| Script | Purpose |
|---|---|
| `stage.sh DEST` | the relocatable tree all formats wrap (needs `product/build.sh --release`) |
| `build-tarball.sh`, `build-appimage.sh`, `build-flatpak.sh OUT` | one format each |
| `install-tarball.sh TARBALL [PREFIX]` | user-level install and update, `.desktop` entry |
| `container-rootfs.sh`, `container-launch.sh` | clean Ubuntu 24.04 userland with skopeo and bwrap (no podman) |
| `smoke.sh OUT LAUNCHER...` | launcher inside `usn-rcsim run --lc LC-1`, headless Gamescope on the iGPU, audio on a null sink, default microphone, 8 s product measurement run |
| `run-all.sh` | smoke of the tarball on the host and in the container |

Run on the host (not in distrobox) with `USN_WORK_DIR` set; the RC-SIM run waits for the host lock. No permissions are changed; the Flatpak was installed at user level for the test and removed.
