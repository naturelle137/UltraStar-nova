# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Evaluation candidate for the usn-eval tests: value derived from the song id, no corpus access."""

NAME = "fixture-candidate"
VERSION = "1.0"
MODELS = ["fixture-model@0.1"]


def evaluate(song, ctx):
    h = int(song["id"][:4], 16)
    if ctx["kpi"] == "TL-K1":  # binary share
        return float(h % 3 != 0)
    return (h % 1000) / 1000
