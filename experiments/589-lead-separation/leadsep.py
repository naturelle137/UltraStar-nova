# SPDX-FileCopyrightText: 2025 Vladlen Popelenkov
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: MIT
"""#589 lead/backing separation, evaluation only: instrumental, lead and backing vocals.

Inference code of LeadBackingRoformer (musetric/lab 6daf2f3, MIT; NOTICE) for the weights
musetric/mel-band-roformer-duality-kara2-student (Apache-2.0). Not part of the product.

    python -I leadsep.py MODEL_DIR input.wav OUT_DIR [threads]

MODEL_DIR holds config.yaml and model.safetensors (sha256 as in docs/evidence/reports/wp-m2-34-lead-gate.md).
Writes vocals.wav, lead.wav, backing.wav, instrumental.wav (16 bit PCM, 44.1 kHz stereo) to OUT_DIR.
Needs torch, einops, librosa, safetensors, pyyaml, soundfile (venv under USN_WORK_DIR/venvs/lead-eval).
"""

import sys
from pathlib import Path

import torch
import torch.nn.functional as F
from einops import pack, rearrange, reduce, repeat, unpack
from librosa import filters
from torch import nn

SR = 44100


class RMSNorm(nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.scale = dim**0.5
        self.gamma = nn.Parameter(torch.ones(dim))

    def forward(self, x):
        return F.normalize(x, dim=-1) * self.scale * self.gamma


class FeedForward(nn.Module):
    def __init__(self, dim, mult=4):
        super().__init__()
        self.net = nn.Sequential(
            RMSNorm(dim), nn.Linear(dim, int(dim * mult)), nn.GELU(), nn.Identity(),
            nn.Linear(int(dim * mult), dim),
        )  # fmt: skip

    def forward(self, x):
        return self.net(x)


class Rotary(nn.Module):
    """Rotary position embedding on `dim_head` features, positions n * scale or given."""

    def __init__(self, dim_head, scale=1, positions=None, theta=10000):
        super().__init__()
        self.scale = scale
        self.register_buffer(
            "freqs", 1.0 / (theta ** (torch.arange(0, dim_head, 2)[: dim_head // 2].float() / dim_head))
        )
        placed = None if positions is None else torch.tensor(positions, dtype=torch.float32)
        self.register_buffer("positions", placed, persistent=False)

    def rotate_queries_or_keys(self, t):
        pos = (
            torch.arange(t.shape[-2], device=t.device, dtype=torch.float32) * self.scale
            if self.positions is None
            else self.positions.to(t.device)
        )
        angle = torch.einsum("n,f->nf", pos, self.freqs).repeat_interleave(2, dim=-1)
        pair = rearrange(t, "... (d r) -> ... d r", r=2)
        rotated = rearrange(torch.stack([-pair[..., 1], pair[..., 0]], -1), "... d r -> ... (d r)")
        return t * angle.cos() + rotated * angle.sin()


class LocalAttend(nn.Module):
    def __init__(self, window):
        super().__init__()
        self.window = window

    def forward(self, q, k, v):
        i = torch.arange(q.shape[-2], device=q.device)
        band = (i[:, None] - i[None, :]).abs() <= self.window
        return F.scaled_dot_product_attention(q, k, v, attn_mask=band)


class Attend(nn.Module):
    def forward(self, q, k, v):
        return F.scaled_dot_product_attention(q, k, v)


class Attention(nn.Module):
    def __init__(self, dim, heads=8, dim_head=64):
        super().__init__()
        self.heads = heads
        self.rotary_embed = None
        self.attend = Attend()
        self.norm = RMSNorm(dim)
        self.to_qkv = nn.Linear(dim, heads * dim_head * 3, bias=False)
        self.to_gates = nn.Linear(dim, heads)
        self.to_out = nn.Sequential(nn.Linear(heads * dim_head, dim, bias=False), nn.Identity())

    def forward(self, x):
        x = self.norm(x)
        q, k, v = rearrange(self.to_qkv(x), "b n (qkv h d) -> qkv b h n d", qkv=3, h=self.heads)
        q, k = self.rotary_embed.rotate_queries_or_keys(q), self.rotary_embed.rotate_queries_or_keys(k)
        out = self.attend(q, k, v)
        out = out * rearrange(self.to_gates(x), "b n h -> b h n 1").sigmoid()
        return self.to_out(rearrange(out, "b h n d -> b n (h d)"))


class Transformer(nn.Module):
    def __init__(self, *, dim, depth, dim_head, heads):
        super().__init__()
        self.layers = nn.ModuleList(
            nn.ModuleList([Attention(dim, heads, dim_head), FeedForward(dim)]) for _ in range(depth)
        )
        self.norm = RMSNorm(dim)

    def forward(self, x):
        for attn, ff in self.layers:
            x = attn(x) + x
            x = ff(x) + x
        return self.norm(x)


class BandSplit(nn.Module):
    def __init__(self, dim, dim_inputs):
        super().__init__()
        self.dim_inputs = dim_inputs
        self.to_features = nn.ModuleList(
            nn.Sequential(RMSNorm(n), nn.Linear(n, dim)) for n in dim_inputs
        )

    def forward(self, x):
        parts = x.split(self.dim_inputs, dim=-1)
        return torch.stack([f(p) for p, f in zip(parts, self.to_features, strict=True)], dim=-2)


def down(x, p, axis):
    if p == 1:
        return x
    n = x.shape[axis]
    pad = (-n) % p
    if pad:
        x = torch.cat([x] + [x.narrow(axis, n - 1, 1)] * pad, axis)
    shape = list(x.shape)
    shape[axis : axis + 1] = [shape[axis] // p, p]
    return x.reshape(shape).mean(axis + 1)


def up(y, p, axis, n):
    return y if p == 1 else y.repeat_interleave(p, dim=axis).narrow(axis, 0, n)


def merge_bands(x, first):
    high = x[:, :, first:]
    high = high.reshape(*high.shape[:2], high.shape[2] // 2, 2, high.shape[3]).mean(3)
    return torch.cat([x[:, :, :first], high], 2)


def unmerge_bands(y, first):
    return torch.cat([y[:, :, :first], y[:, :, first:].repeat_interleave(2, dim=2)], 2)


class BandMap(nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.linear = nn.Linear(dim, dim)

    def forward(self, x):
        return x + self.linear(x)


class LeadBackingRoformer(nn.Module):
    """Mel-band RoFormer with pooled layers; masks for vocals (over the mix) and backing (over the vocals)."""

    def __init__(
        self, dim, *, depth, pool, merged_bands_from, time_window, time_heads, band_map, detail,
        mask_rank, mask_pool, ff_hidden, mask_hidden, split_hidden, stereo=True,
        time_transformer_depth=1, freq_transformer_depth=1, num_bands=60, dim_head=64, heads=8,
        stft_n_fft=2048, stft_hop_length=441, stft_win_length=2048, sample_rate=SR, **_unused,
    ):  # fmt: skip
        super().__init__()
        self.channels = 2 if stereo else 1
        self.pool, self.merged_bands_from, self.detail_kinds = pool, merged_bands_from, detail
        self.mask_pool = mask_pool
        self.stft_kwargs = dict(n_fft=stft_n_fft, hop_length=stft_hop_length, win_length=stft_win_length)
        self.layers = nn.ModuleList()
        for i in range(depth):
            time_t = Transformer(dim=dim, depth=time_transformer_depth, dim_head=dim_head, heads=heads)
            band_t = Transformer(dim=dim, depth=freq_transformer_depth, dim_head=dim_head, heads=heads)
            for layer in time_t.layers:
                if time_heads[i] != heads:
                    layer[0] = Attention(dim, time_heads[i], dim_head)
                    layer[0].to_out[0] = nn.Linear(time_heads[i] * dim_head, dim)  # with bias, as the weights
                layer[0].rotary_embed = Rotary(dim_head, scale=pool[i])
                if time_window[i]:
                    layer[0].attend = LocalAttend(max(1, time_window[i] // pool[i]))
                layer[1] = FeedForward(dim, ff_hidden[i] / dim)
            if band_map[i]:
                self.layers.append(nn.ModuleList([time_t, BandMap(dim)]))
                continue
            positions = self._band_positions(merged_bands_from[i], num_bands)
            for layer in band_t.layers:
                layer[0].rotary_embed = Rotary(dim_head, positions=positions)
                layer[1] = FeedForward(dim, ff_hidden[i] / dim)
            self.layers.append(nn.ModuleList([time_t, band_t]))

        freqs = stft_n_fft // 2 + 1
        bank = torch.from_numpy(filters.mel(sr=sample_rate, n_fft=stft_n_fft, n_mels=num_bands))
        bank[0][0] = 1.0
        bank[-1, -1] = 1.0
        per_band = bank > 0
        assert per_band.any(dim=0).all()
        freq_indices = repeat(torch.arange(freqs), "f -> b f", b=num_bands)[per_band]
        if stereo:
            freq_indices = rearrange(repeat(freq_indices, "f -> f s", s=2) * 2 + torch.arange(2), "f s -> (f s)")
        self.register_buffer("freq_indices", freq_indices, persistent=False)
        self.register_buffer("num_bands_per_freq", reduce(per_band, "b f -> f", "sum"), persistent=False)
        dim_inputs = tuple(2 * f * self.channels for f in reduce(per_band, "b f -> b", "sum").tolist())
        self.band_split = BandSplit(dim, dim_inputs)

        self.detail_paths = nn.ParameterDict()
        for i, kinds in enumerate(detail):
            if kinds:
                self.detail_paths[f"w{i}"] = nn.Parameter(torch.zeros(len(kinds) * dim, dim))
                self.detail_paths[f"b{i}"] = nn.Parameter(torch.zeros(dim))

        # one mask estimator: per band MLP (linear, tanh, low rank, tanh, linear) then GLU
        self.mask_estimators = nn.ModuleList([nn.Module()])
        self.mask_estimators[0].to_freqs = nn.ModuleList(
            nn.Sequential(
                nn.Sequential(
                    nn.Linear(dim, mask_hidden), nn.Tanh(),
                    nn.Sequential(nn.Linear(mask_hidden, mask_rank), nn.Linear(mask_rank, mask_hidden, bias=False)),
                    nn.Tanh(), nn.Linear(mask_hidden, n * 2),
                ),
                nn.GLU(dim=-1),
            )
            for n in dim_inputs
        )  # fmt: skip
        self.split_estimator = nn.ModuleList(
            nn.Sequential(nn.Linear(dim, split_hidden), nn.Tanh(), nn.Linear(split_hidden, n * 2))
            for n in dim_inputs
        )

    @staticmethod
    def _band_positions(first, num_bands):
        if first is None:
            return None
        return list(range(first)) + [first + 2 * j + 0.5 for j in range((num_bands - first) // 2)]

    def _pair(self, i, x):
        time_t, band_t = self.layers[i]
        x = rearrange(x, "b t f d -> b f t d")
        x, ps = pack([x], "* t d")
        (x,) = unpack(time_t(x), ps, "* t d")
        x = rearrange(x, "b f t d -> b t f d")
        x, ps = pack([x], "* f d")
        (x,) = unpack(band_t(x), ps, "* f d")
        return x

    def _detail(self, i, x, coarse):
        parts = {"x": x, "c": coarse, "d": None if coarse is None else x - coarse}
        features = torch.cat([parts[kind] for kind in self.detail_kinds[i]], -1)
        return features @ self.detail_paths[f"w{i}"] + self.detail_paths[f"b{i}"]

    def trunk(self, stft_repr):
        x = stft_repr[:, self.freq_indices]
        x = self.band_split(rearrange(x, "b f t c -> b t (f c)"))
        for i, (k, first) in enumerate(zip(self.pool, self.merged_bands_from, strict=True)):
            with_detail = bool(self.detail_kinds[i])
            if k == 1 and first is None:
                y = self._pair(i, x)
                x = y + self._detail(i, x, None) if with_detail else y
                continue
            frames = x.shape[1]
            lo = down(x, k, 1)
            if first is not None:
                lo = merge_bands(lo, first)
            change = self._pair(i, lo) - lo
            coarse = None
            if with_detail:
                coarse = up(unmerge_bands(lo, first) if first is not None else lo, k, 1, frames)
            if first is not None:
                change = unmerge_bands(change, first)
            y = x + up(change, k, 1, frames)
            x = y + self._detail(i, x, coarse) if with_detail else y
        return x

    def net_forward(self, stft_repr):
        x = self.trunk(stft_repr)
        frames = x.shape[1]
        bands = down(x, self.mask_pool, 1).unbind(dim=-2)
        estimator = self.mask_estimators[0]
        vocals, backing = [], []
        for band, mlp, split in zip(bands, estimator.to_freqs, self.split_estimator, strict=True):
            body, glu = mlp[0], mlp[1]
            vocals.append(glu(body(band)))
            backing.append(glu(split(band)))
        masks = torch.stack([torch.cat(vocals, -1), torch.cat(backing, -1)], dim=1)
        masks = up(masks, self.mask_pool, 2, frames)
        return rearrange(masks, "b n t (f c) -> b n f t c", c=2)

    def average_masks(self, masks, mix):
        batch, stems = masks.shape[:2]
        masks = torch.view_as_complex(masks).type(mix.dtype)
        index = repeat(self.freq_indices, "f -> b n f t", b=batch, n=stems, t=mix.shape[-1])
        summed = torch.zeros_like(repeat(mix, "b 1 ... -> b n ...", n=stems)).scatter_add_(2, index, masks)
        denom = repeat(self.num_bands_per_freq, "f -> (f r) 1", r=self.channels)
        return summed / denom.clamp(min=1e-8)

    def separate(self, audio):
        """audio float32 [batch, channels, samples] -> dict of vocals, backing, lead, instrumental."""
        window = torch.hann_window(self.stft_kwargs["win_length"])
        flat, ps = pack([audio], "* t")
        spec = torch.stft(flat, **self.stft_kwargs, window=window, return_complex=True)
        (spec,) = unpack(torch.view_as_real(spec), ps, "* f t c")
        stft_repr = rearrange(spec, "b s f t c -> b (f s) t c")
        masks = self.net_forward(stft_repr)
        mix = torch.view_as_complex(rearrange(stft_repr, "b f t c -> b 1 f t c"))
        averaged = self.average_masks(masks.float(), mix)
        vocals = mix * averaged[:, 0:1]
        backing = vocals * averaged[:, 1:2]
        both = torch.cat([vocals, backing], dim=1)
        batch, stems = both.shape[:2]
        both = rearrange(both, "b n (f s) t -> (b n s) f t", s=self.channels)
        wave = torch.istft(both, **self.stft_kwargs, window=window, length=audio.shape[-1])
        wave = rearrange(wave, "(b n s) t -> b n s t", b=batch, s=self.channels, n=stems)
        v, b = wave[:, 0], wave[:, 1]
        return {"vocals": v, "backing": b, "lead": v - b, "instrumental": audio - v}


def load(model_dir):
    """Model with the weights of MODEL_DIR (safetensors: no pickle)."""
    import yaml
    from safetensors.torch import load_file

    cfg = yaml.safe_load((Path(model_dir) / "config.yaml").read_text())
    model = LeadBackingRoformer(**cfg["model"]).eval()
    model.load_state_dict(load_file(str(Path(model_dir) / "model.safetensors")))
    return model, int(cfg["audio"]["chunk_size"])


def separate_long(model, audio, chunk, step=None):
    """Windows of `chunk` samples, half overlapping, triangular cross-fade; audio [2, samples]."""
    step = step or chunk // 2
    n = audio.shape[-1]
    pad = max(0, chunk - n) + (-(max(n, chunk) - chunk)) % step
    x = F.pad(audio, (0, pad))
    fade = torch.minimum(torch.arange(1, chunk + 1), torch.arange(chunk, 0, -1)).float()
    fade = fade.clamp(min=chunk * 0.02) / fade.max()
    acc, weight = {}, torch.zeros(x.shape[-1])
    with torch.inference_mode():
        for start in range(0, x.shape[-1] - chunk + 1, step):
            part = model.separate(x[None, :, start : start + chunk])
            w = fade.clone()
            if start == 0:
                w[: chunk // 2] = 1.0
            if start + chunk >= x.shape[-1]:
                w[chunk // 2 :] = 1.0
            for key, value in part.items():
                acc.setdefault(key, torch.zeros(2, x.shape[-1]))[:, start : start + chunk] += value[0] * w
            weight[start : start + chunk] += w
    return {key: (value / weight.clamp(min=1e-8))[:, :n] for key, value in acc.items()}


def main(argv):
    import soundfile

    if len(argv) not in (3, 4):
        raise SystemExit(__doc__)
    model_dir, source, out = argv[0], Path(argv[1]), Path(argv[2])
    torch.set_num_threads(int(argv[3]) if len(argv) == 4 else 4)
    data, rate = soundfile.read(source, dtype="float32", always_2d=True)
    if rate != SR or data.shape[1] != 2:
        raise SystemExit(f"{source}: need 44.1 kHz stereo, got {rate} Hz, {data.shape[1]} channels")
    model, chunk = load(model_dir)
    stems = separate_long(model, torch.from_numpy(data.T.copy()), chunk)
    out.mkdir(parents=True, exist_ok=True)
    for name, value in stems.items():
        soundfile.write(out / f"{name}.wav", value.T.numpy(), SR, subtype="PCM_16")


if __name__ == "__main__":
    main(sys.argv[1:])
