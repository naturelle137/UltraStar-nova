# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The KPI-08 controller job (`kpi08.py`, needs uinput and Gamescope, not run in CI) navigates the settings
by topic like the product does. It drifted once: #637 grouped the rows by topic and four flows of the job
failed until it followed (exit-M3). This test keeps its topic table equal to the one the settings tests use,
so a regrouping fails here, in the gate, and not only at the next controller run."""

import test_settings
from kpi08 import SETTINGS_TOPICS


def test_the_controller_job_knows_the_settings_topics():
    assert SETTINGS_TOPICS == test_settings.TOPICS


def test_every_settings_row_the_controller_job_uses_has_a_topic():
    known = {row for _, rows in SETTINGS_TOPICS for row in rows}
    used = {"folder", "locale", "difficulty", "write-files", "song-vocals", "render-scale", "glow", "microphone", "output", "calibration"}
    assert used <= known
