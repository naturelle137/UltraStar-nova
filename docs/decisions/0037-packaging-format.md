---
id: ADR-0037
title: Packaging format DR-AD10: relocatable tarball, user-level install, no public channel
status: accepted
date: 2026-12-11
authority: agent
reversibility: medium
traces: [DR-AD10, DR-EX18, DR-TE13, DR-IF17, KPI-14, KPI-11, TL-K8, ML-C21, R-25, SYS-25, OQ-26, WP-M3-09]
---

## Context
DR-AD10 is due before ML-C21 L3. DR-EX18 packaged the ADR-0028 product with the ADR-0032 worker bundle in three formats and ran each on the dev PC (Bazzite, Gamescope headless, iGPU Intel UHD 630) and, for the tarball, in a clean Ubuntu 24.04 userland. Evidence: [dr-ex18](../evidence/reports/dr-ex18.md). Serves TL-P5 / BZ-17; hypothesis DR-EX18.

## Decision
[DECISION] The product ships as a relocatable tarball (`usn-nova.tar.xz`): Godot runtime, project, gdext library and the worker bundle (`bundle-prep.sh`), started by a launcher that finds everything relative to itself.
- Install path: user level, no root and no package manager: `~/.local/opt/ultrastar-nova/<stamp>/` with the link `current`, launcher link `~/.local/bin/usn-nova`, desktop entry `~/.local/share/applications/io.github.naturelle137.UltraStarNova.desktop`.
- Update path: extract the next artefact beside the old one, switch `current`, keep one previous version; user data stays in the XDG directories. No self-updater.
- Gaming-mode launch entry: the desktop entry is listed by Steam's "Add a Non-Steam Game"; Steam starts the launcher in Gamescope.
- Channel: owner-installed CI artefact only; no public channel or store (OQ-26 default).
- Runtime dependencies of the host: glibc 2.39 or newer (the artefact is built on Ubuntu 24.04; `product/glibc-check.sh` enforces it in `package.sh`), PipeWire or ALSA client libraries, X11/Wayland and Mesa libraries (present on Bazzite and any desktop distribution).

## Alternatives considered
| Option | Why not |
|---|---|
| Flatpak bundle | Its processes run in a transient `app-flatpak-*` scope outside the RC-SIM scope, with `flatpak run` and with `flatpak build` alike; no workaround found, so it cannot be measured (R-25, DR-EX18 stop rule) |
| AppImage | Cannot be measured as a format here: the type-2 runtime is a third-party binary that is not obtained without a pinned hash; the payload is the same tree (payload 317 MB zstd against 249 MB xz). Needs libfuse2, absent from a default Ubuntu 24.04 |
| Distribution packages (rpm, deb) | Not on an immutable Bazzite host without layering; several targets for one owner install |

## Consequences
- Roadmap DR-AD10 and DR-SUB13 point here; WP-M3-10 builds the artefact and install guide per this ADR, with the export template, notices and SBOM (WP-M3-14).
- Not covered: real Steam gaming mode on the NUC (owner acceptance OA-02), reproducibility of two builds (KPI-14, WP-M3-10), an AppImage runtime.
- Revisit when a public channel is decided (OQ-26): Flathub would need the Flatpak path and a scope workaround.
