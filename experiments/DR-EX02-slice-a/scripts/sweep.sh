#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# DR-EX03 quantum sweep (RC-DEV) + xrun-injection known-answer run. Host only (ADR-0021).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
for q in 64 128 256 512 1024; do "$here/run.sh" "q$q" "$q"; done
STALL=60 "$here/run.sh" "stall-q128" 128
"$here/run.sh" "novsync" 256 novsync
