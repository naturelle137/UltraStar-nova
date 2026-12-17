# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Product tests: songs with their own .txt are not separated before they play (their audio is
test tones; the separation before play is covered by the usn-core `stems` tests)."""

import os

os.environ.setdefault("USN_SEPARATE_READY", "off")
