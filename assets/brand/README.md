# UltraStar nova – Neon Brand Kit v0.3

The project's logo and icon set ("Original Preview Edition", November 2026).

## Design concept

The open star stands for stage and performance, and the microphone for karaoke. The equalizer and waveform point to music and singing. The tail and the light reflex tie these motifs to the name *nova*. In the dark versions, the silver wordmark is tilted and the *nova* lettering glows turquoise.

| Colour | Value | Use |
|---|---|---|
| Neon turquoise | `#27E0DA` | Only coloured accent (dark backgrounds); in-game player colours: [UI direction](../../docs/development/ui-direction.md) |
| Light turquoise | `#007F7C` | Accent on light backgrounds |
| Silver | gradient | Wordmark |
| Dark | `#070F14` | Dark background |
| Light | `#F7F9FA` | Light background |

These colour values are recommended UI references. They do not fully specify the original colours, which vary from pixel to pixel. The dark versions may look three-dimensional (glow, reflexes). Light versions use darker tones. High-contrast (`hc`) versions are monochrome silhouettes without the neon effect.

## Files and usage

| Prefix | Usage |
|---|---|
| `logo-horizontal-*` | Website, splash screen, main menu |
| `logo-horizontal-compact-dark` | Narrow horizontal spaces |
| `logo-stacked-*` | Compact areas |
| `logo-symbol-*` | Small UI areas, avatar, logo without name |
| `logo-wordmark-*` | Space-saving text-based uses |
| `app-icon-*-<px>` | Launchers, mobile tiles. The dark or light tile is part of the icon; the area outside it is transparent |
| `icon-transparent-*-<px>` | Free-standing symbol without a tile |
| `favicon-*.ico` | Browsers and Windows |
| `original-preview.png` | Unchanged reference board (1448 × 1086), not a cut-out logo |
| `logo-horizontal-light-preview-original` | Light version cut directly from the preview |

Each motif comes in the themes `dark`, `light`, `hc-dark` and `hc-light`. Icon sizes run from 16 to 1024 px: 180 px for Apple Touch, 192/512 px for PWA (not certified as maskable). At small sizes the high-contrast versions work better.

## Technical limits

- The cut-outs come from a 1448 × 1086 px raster template, and the main logo is about 1200 px wide.
- Larger icon sizes are interpolated, so they carry no extra detail.
- Transparency and edge colours were estimated from the background, so small deviations are unavoidable.
- The light and high-contrast versions are derived from the dark geometry.
- There is no vector (SVG) version yet.

## Licence and trademark

The brand kit is licensed under [CC BY-SA 4.0](../../LICENSE-CC-BY-SA-4.0); see [docs/legal/licensing.md](../../docs/legal/licensing.md).

The project uses the name "UltraStar nova" on the assumption that this is permitted. The name and any visual similarity to existing marks have **not** been legally cleared, and the licence grants no trademark rights.
