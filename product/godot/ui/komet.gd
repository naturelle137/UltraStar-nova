# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Komet look (ADR-0029): colours of UID-L1, neon recipe of UID-L3. No imported art or fonts;
# the engine font stays until UID-L4 fonts are admitted.
class_name Komet

const BACKGROUND := Color("#070F14")  # UID-L1 near-black
const ACCENT := Color("#27E0DA")  # UID-L1 brand turquoise, the only accent of menus
const ACCENT_LIGHT := Color("#A6F5F1")  # lighter tone of the same hue (UID-L3), lit parts
const SINGER_LIGHT := Color("#9DFFF9")
const GOLD := Color("#FFD933")
const FREESTYLE := Color("#9999A6")
const RAP := Color("#BF80FF")
const RAP_GOLD := Color("#FFB34D")
const FILL := Color("#0A2A2E")  # dark fill of a lit element (UID-L3)
const TEXT := Color("#D6EEEE")
const TEXT_FOCUS := Color("#FFFFFF")

enum Glow { FULL, REDUCED }  # UID-F2


static func glow_from_name(glow_name: String) -> int:
	return Glow.REDUCED if glow_name == "reduced" else Glow.FULL


# Box of a message that needs attention: dark fill, accent outline and glow (UID-L3).
static func notice_box() -> StyleBoxFlat:
	var b := StyleBoxFlat.new()
	b.bg_color = FILL
	b.border_color = ACCENT
	b.set_border_width_all(2)
	b.shadow_color = Color(ACCENT, 0.35)
	b.shadow_size = 8
	b.set_content_margin_all(8)
	return b


static func build_theme() -> Theme:
	var t := Theme.new()
	t.set_color("font_color", "Label", TEXT)
	return t
