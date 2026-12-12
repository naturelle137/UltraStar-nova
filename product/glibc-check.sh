#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Highest GLIBC symbol version the ELF files of a tree need (ADR-0037 baseline: glibc 2.39, Ubuntu 24.04).
# Usage: glibc-check.sh DIR [MAX]   prints the highest version; with MAX exits 1 if any file needs more.
set -euo pipefail
dir=${1:?usage: glibc-check.sh DIR [MAX]}
max=${2:-}
command -v objdump >/dev/null 2>&1 || { echo "glibc-check.sh: objdump not found (binutils)" >&2; exit 2; }
top=0.0
while IFS= read -r -d '' f; do
  [ "$(head -c4 "$f" 2>/dev/null)" = $'\x7fELF' ] || continue
  v=$(objdump -T "$f" 2>/dev/null | grep -o 'GLIBC_[0-9][0-9.]*' | sed 's/GLIBC_//' | sort -V | tail -1 || true)
  [ -n "$v" ] || continue
  if [ -n "$max" ] && [ "$(printf '%s\n%s\n' "$v" "$max" | sort -V | tail -1)" != "$max" ]; then
    echo "glibc-check.sh: $f needs GLIBC_$v, baseline is $max" >&2; fail=1
  fi
  top=$(printf '%s\n%s\n' "$top" "$v" | sort -V | tail -1)
done < <(find "$dir" -type f -print0)
echo "$top"
[ -z "${fail:-}" ]
