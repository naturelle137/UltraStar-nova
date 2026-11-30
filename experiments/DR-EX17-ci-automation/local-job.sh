#!/usr/bin/env bash
# SPDX-License-Identifier: EUPL-1.2
set -uo pipefail
: "${USN_WORK_DIR:?Set USN_WORK_DIR to a persistent directory outside the repo}"
job_dir=$(mktemp -d "$USN_WORK_DIR/dr-ex17.XXXXXXXX") || exit 1
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
{
  printf 'UTC: '; date -u +%FT%TZ
  printf 'Kernel: '; uname -sr
  printf 'Gamescope: '; gamescope --version
  printf 'Fixture: SDL2 joystick, BTN_SOUTH press and release\n'
  timeout 45s python3 "$script_dir/controller.py" "$job_dir/ready"
  status=$?
  if [ "$status" -eq 0 ] && grep -q '^PASS: fixture received BTN_SOUTH$' "$job_dir/fixture-result" 2>/dev/null; then
    printf 'PASS\n'
    status=0
  else
    printf 'FAIL (exit %s; missing verified fixture result)\n' "$status"
    status=1
  fi
} >"$job_dir/run.log" 2>&1
cat "$job_dir/run.log"
printf 'Evidence: %s\n' "$job_dir/run.log"
exit "$status"
