# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn-version: print one-line JSON with tool and Python version."""

import json
import platform
from importlib.metadata import version


def main() -> int:
    print(
        json.dumps({"tool": "usn", "version": version("usn"), "python": platform.python_version()})
    )
    return 0
