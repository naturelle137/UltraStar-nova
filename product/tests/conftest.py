# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Product tests: songs with their own .txt get no stems made in the background (their audio is
test tones; the background separation is covered by the usn-core `stems` tests and by the tests that
set `USN_SEPARATE_BACKGROUND=on` with a stub worker)."""

import os

os.environ.setdefault("USN_SEPARATE_BACKGROUND", "off")
