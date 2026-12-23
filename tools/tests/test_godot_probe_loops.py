# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Godot UI probes never loop `while` on UI state without a time bound (#849).

A probe that navigates `while` a UI condition is false hangs the CI job when a change makes the
condition impossible. Navigation uses a bounded `for _i in n` and asserts the condition afterwards;
a waiting `while` carries a `Time.get_ticks_*` deadline in its own condition.
"""

import re
from pathlib import Path

PROBES = Path(__file__).resolve().parents[2] / "product" / "tests"
WHILE = re.compile(r"^\s*while\s+(?P<cond>.*):")


def unbounded(text: str) -> list[tuple[int, str]]:
    bad = []
    for n, line in enumerate(text.splitlines(), 1):
        m = WHILE.match(line)
        if m and "Time.get_ticks" not in m["cond"]:
            bad.append((n, line.strip()))
    return bad


def test_probes_have_no_unbounded_while():
    files = sorted(PROBES.glob("*.gd"))
    assert files, "no probes found"
    found = [f"{f.name}:{n}: {t}" for f in files for n, t in unbounded(f.read_text())]
    assert not found, (
        "unbounded `while` in Godot probes (use `for _i in n` + assert):\n" + "\n".join(found)
    )


def test_detector_flags_the_hang_pattern():
    assert unbounded("\twhile main.app.screen() != x:\n\t\tpass\n") == [
        (1, "while main.app.screen() != x:")
    ]
    assert unbounded("\twhile a and Time.get_ticks_msec() < deadline:\n") == []
