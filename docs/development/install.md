---
id: install
title: Install, update and remove the game; start it from Bazzite gaming mode
status: approved
date: 2026-12-12
traces: [WP-M3-10, WP-M3-15, DR-IF17, DR-REL-R1, KPI-14, ML-C21, OA-01, OA-02, ADR-0037]
prefix: INS-
---

<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Install guide

Format and paths: [ADR-0037](../decisions/0037-packaging-format.md). No root, no package manager: the artefact comes from a GitHub release (tag `v*`), a CI run started by hand, or `product/package.sh`.

## Get the artefact

[INS-1] Three files: `usn-nova.tar.xz`, `usn-nova.tar.xz.sha256`, `install.sh`, together in one folder.
- From a release: a pushed tag `v*` makes the workflow "Artefact" (`.github/workflows/artefact.yml`) publish a GitHub release with the three files as assets and the `CHANGELOG.md` section as notes; download them from the release page into one folder.
- From CI by hand: run the workflow "Artefact" (workflow_dispatch), open the run, download the artefact `usn-nova-<ref>` (`<ref>` is the branch, e.g. `main`; a zip with the three files, retention 30 days), unzip it. With the input `draft` set, the run also creates a draft release `dry-run-<run id>` and deletes it again (dry run of the release job).
- Owner session: the gate package (`scripts/gate-package.sh --run RUN_ID`, [gate/ml-p2](../gate/ml-p2/README.md)) carries the three files in `game/`; the steps of this guide apply unchanged.
- From a checkout: `product/package.sh OUT_DIR` writes the tarball and checksum; `product/install.sh` is the script.

## Install and update

[INS-2] In the folder of the three files:

```sh
chmod +x install.sh
./install.sh usn-nova.tar.xz
```

The script checks the checksum, extracts to a uniquely named version directory under `~/.local/opt/ultrastar-nova/`, switches the link `current`, keeps exactly one previous version and sets (concurrent install and uninstall operations on the same prefix wait for each other):

| What | Where |
|---|---|
| Launcher | `~/.local/bin/usn-nova` (link) |
| Desktop entry | `~/.local/share/applications/io.github.naturelle137.UltraStarNova.desktop` (`Exec=~/.local/opt/ultrastar-nova/current/usn-nova`, absolute in the file) |
| Icon | `~/.local/share/icons/hicolor/256x256/apps/io.github.naturelle137.UltraStarNova.png` |

An update is the same command with the new tarball. The desktop entry points at `current`, so the Steam shortcut of [INS-4] keeps working. A broken archive or a wrong checksum stops before anything is replaced. A second argument sets another prefix instead of `~/.local`: `./install.sh usn-nova.tar.xz /some/dir` (absolute path).

Host needs: glibc 2.39 or newer (Ubuntu 24.04, Debian 13, Fedora 40; `install.sh` refuses an older host), PipeWire or ALSA client libraries, X11 or Wayland and Mesa libraries; Bazzite and every desktop distribution have them.

## Start

[INS-3] Desktop: application menu "UltraStar nova", or `~/.local/bin/usn-nova` in a terminal. Songs and settings: [config-files](config-files.md); the first start asks for the song folder.

## Gaming mode (Bazzite)

[INS-4] Once, in desktop mode:
1. Steam → Games → "Add a Non-Steam Game to My Library…".
2. Tick "UltraStar nova" in the list (it is read from the desktop entry), "Add Selected Programs".
3. Switch to gaming mode (Return to Gaming Mode): the game is in the library under "Non-Steam"; Steam starts it in Gamescope and it takes the whole screen. A controller is enough for every flow.

If the list does not show the entry, start Steam anew; as a fallback add `~/.local/bin/usn-nova` with "Browse…". Verification on the real device is the owner acceptance OA-02 (not part of CI).

## Remove

[INS-5]
```sh
./install.sh --uninstall
```

removes the game, the launcher link, the desktop entry and the icon. Songs, settings, highscores and prepared songs stay in `~/.config/usn`, `~/.local/share/usn` and `~/.local/state/usn`; delete them by hand for a clean slate. The empty `~/.local/opt/.ultrastar-nova.lock` remains to serialize concurrent operations. The Steam shortcut is removed in Steam.
