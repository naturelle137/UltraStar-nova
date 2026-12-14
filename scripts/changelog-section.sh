#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Print the CHANGELOG.md section of one version as release notes (ADR-0037).
# Usage: changelog-section.sh <tag|Unreleased> [CHANGELOG.md]
# A tag "vX.Y.Z" selects the heading "## [X.Y.Z]"; "Unreleased" selects "## [Unreleased]" (dry run).
# Fails when the section is missing or empty: a release never goes out without notes.
set -euo pipefail
ref=${1:?usage: changelog-section.sh <tag|Unreleased> [CHANGELOG.md]}
file=${2:-$(dirname "$0")/../CHANGELOG.md}
name=${ref#v}
body=$(awk -v h="## [$name]" '
  index($0, h) == 1 { on = 1; next }
  on && /^## / { exit }
  on { print }
' "$file")
if [ -z "$(printf '%s' "$body" | tr -d '[:space:]')" ]; then
  echo "ERROR: no non-empty section '## [$name]' in $file" >&2
  exit 1
fi
printf '%s\n' "$body" | sed -e :a -e '/^\n*$/{$d;N;ba' -e '}'
