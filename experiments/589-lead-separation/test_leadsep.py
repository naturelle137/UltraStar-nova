# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Unit tests of leadsep on short synthetic clips (random small network, no weights, no corpus).

Run in the lead-eval venv: python -I -m pytest experiments/589-lead-separation (needs torch).
"""

import sys
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).parent))
import leadsep  # noqa: E402

SMALL = dict(
    depth=2, pool=[1, 2], merged_bands_from=[None, 44], time_window=[None, 4], time_heads=[8, 4],
    band_map=[False, True], detail=[None, ["d"]], mask_rank=4, mask_pool=2, ff_hidden=[16, 16],
    mask_hidden=16, split_hidden=8, num_bands=60,
)  # fmt: skip


def small_model():
    torch.manual_seed(0)
    return leadsep.LeadBackingRoformer(16, dim_head=8, heads=8, **SMALL).eval()


def clip(seconds, rate=leadsep.SR):
    t = torch.arange(int(seconds * rate)) / rate
    left = 0.3 * torch.sin(2 * torch.pi * 220 * t) + 0.1 * torch.sin(2 * torch.pi * 1760 * t)
    return torch.stack([left, 0.2 * torch.sin(2 * torch.pi * 330 * t)]).float()


def test_stems_are_consistent_and_finite():
    audio = clip(1.0)[None]
    with torch.inference_mode():
        stems = small_model().separate(audio)
    assert all(v.shape == audio.shape and torch.isfinite(v).all() for v in stems.values())
    assert torch.allclose(stems["lead"] + stems["backing"], stems["vocals"], atol=1e-5)
    assert torch.allclose(stems["instrumental"] + stems["vocals"], audio, atol=1e-5)


def test_rotary_rotates_pairs_by_position():
    rot = leadsep.Rotary(4)
    x = torch.ones(1, 1, 3, 4)
    y = rot.rotate_queries_or_keys(x)
    assert torch.allclose(y[0, 0, 0], x[0, 0, 0])  # position 0: no rotation
    angle = float(rot.freqs[0])  # first pair, position 1
    assert torch.allclose(y[0, 0, 1, :2], torch.tensor([torch.tensor(angle).cos() - torch.tensor(angle).sin(), torch.tensor(angle).sin() + torch.tensor(angle).cos()]), atol=1e-6)
    assert torch.allclose(y.norm(dim=-1), x.norm(dim=-1), atol=1e-6)


def test_pool_and_band_merge_round_trip():
    x = torch.arange(2 * 5 * 60 * 3, dtype=torch.float32).reshape(2, 5, 60, 3)
    assert leadsep.down(x, 2, 1).shape == (2, 3, 60, 3)  # odd length: last frame repeated
    assert leadsep.merge_bands(x, 44).shape[2] == 44 + 8
    assert leadsep.unmerge_bands(leadsep.merge_bands(x, 44), 44).shape == x.shape


class Identity:
    """Stub network: vocals = the input, so the stitched output must equal the input."""

    def separate(self, audio):
        return {"vocals": audio, "lead": audio, "backing": audio * 0, "instrumental": audio * 0}


@pytest.mark.parametrize("seconds", [0.3, 1.0, 2.5])
def test_windowing_reconstructs_clip_of_any_length(seconds):
    audio = clip(seconds)
    out = leadsep.separate_long(Identity(), audio, chunk=8000)
    assert out["vocals"].shape == audio.shape
    assert torch.allclose(out["vocals"], audio, atol=1e-5)
    assert float(out["backing"].abs().max()) == 0.0
