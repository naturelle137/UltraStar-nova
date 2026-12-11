#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# DR-EX18 format A: relocatable tarball. Usage: build-tarball.sh OUT_DIR   (needs a staged tree: stage.sh)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=${1:?usage: build-tarball.sh OUT_DIR}; mkdir -p "$out"
"$here/stage.sh" "$out/usn-nova"
# Reproducible archive: sorted names, fixed owner and time; xz because the Python bundle compresses well.
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime=@0 -C "$out" -cf - usn-nova | xz -T0 -6 >"$out/usn-nova.tar.xz"
ls -l "$out/usn-nova.tar.xz"
