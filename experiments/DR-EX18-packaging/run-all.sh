#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# DR-EX18: the RC-SIM smoke of the tarball on the host and inside the clean Ubuntu container, one after the other.
# Usage: run-all.sh OUT_DIR TARBALL ROOTFS     (host-installed tree = the tarball extracted under OUT_DIR/host)
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=${1:?usage: run-all.sh OUT_DIR TARBALL ROOTFS}; tarball=$2; rootfs=$3
mkdir -p "$out/host"; tar -C "$out/host" -xf "$tarball"
"$here/smoke.sh" "$out/tarball-host" "$out/host/usn-nova/usn-nova"
"$here/smoke.sh" "$out/tarball-ubuntu" "$here/container-launch.sh" "$rootfs"
