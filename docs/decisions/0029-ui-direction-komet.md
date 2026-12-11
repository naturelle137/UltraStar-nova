---
id: ADR-0029
title: "UI direction Komet: neon look from the brand kit, adjustable view, Hi-Fi as a later theme"
status: accepted
date: 2026-12-01
authority: CEO
reversibility: medium
traces: [CEO-16, CEO-33, ADR-0007, ADR-0015, ML-C1, ML-C22, SR-R1, SR-R2, SR-R2a, SR-Z9, SR-Z10]
---

## Context
The owner compared three mockup directions (dark neon "Komet", colourful "Konfetti", light "Hi-Fi"), each with one to four singers. Product code must start from one agreed look. ADR-0015 fixes which release contains which number of singers.

## Decision
Komet is the product look and the default theme: near-black background, turquoise brand neon, comet, wave and spark motifs of the brand kit. Singing along is in the foreground: note tracks and lyrics stay readable over a running music video. With several singers every player colour gets the same neon treatment as the solo view (glowing outline, lit fill, white-hot trail and marker in the glow of that colour). The view is adjustable by the player (video placement, track layout) within what a release delivers. Hi-Fi elements (spectrum, VU meters, knobs, LED notes) become a separate, non-default theme in the Komet style in a later release (SR-Z10). Specification: docs/development/ui-direction.md.

## Alternatives considered
| Option | Why not |
|---|---|
| Konfetti (colourful pop) | Not chosen by the owner. |
| Hi-Fi as default | Wanted as an additional theme only, not as default and not early. |
| Muted or flat player colours | Breaks the neon look as soon as a second singer joins. |

## Consequences
- The brand accent rule (turquoise only) applies to brand and UI chrome; player colours are an additional in-game set (ui-direction.md UID-C*).
- UI work references UID- rows. The look is original: no names, art, sounds, screens or layouts of existing karaoke games are reproduced.
- Glow fits the frame budget on the RC-SIM iGPU at full glow and native scale (GPU p99 6.8 ms of 16.7 ms, 0.19 % late frames at 1080p60 against a profile floor of up to 0.27 %; [frame-cost-rcsim](../evidence/reports/frame-cost-rcsim.md)); the reference iGPU is unmeasured (R-19); UID-F2 defines the fallback. Revisit when TL-K5/frame-time evidence shows the look does not fit the budget.
