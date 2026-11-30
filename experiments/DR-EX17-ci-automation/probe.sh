#!/usr/bin/env bash
# SPDX-License-Identifier: EUPL-1.2
set -u
printf 'Kernel: '; uname -sr
printf 'Gamescope: '; gamescope --version 2>&1 || true
printf 'DRM devices:\n'; ls -l /dev/dri 2>&1 || true
printf 'uinput open for writing: '
python3 -c 'import os; f = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK); os.close(f); print("yes")' 2>&1 || true
printf 'Headless Gamescope attempt:\n'
timeout 20s gamescope --backend headless -- /bin/true 2>&1
printf 'Gamescope exit: %s\n' "$?"
