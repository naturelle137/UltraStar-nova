# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import pytest

from usn import fixtures


@pytest.fixture(scope="session")
def ds_fix_audio(tmp_path_factory):
    """DS-FIX audio set (seed 1) generated on demand into pytest tmp; never committed."""
    out = tmp_path_factory.mktemp("ds-fix-audio")
    hashes = fixtures.write_audio_set(out, fixtures.DEFAULT_SEED)
    return out, hashes
