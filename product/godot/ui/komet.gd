# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Komet look (ADR-0029): colours of UID-L1, neon recipe of UID-L3, typefaces of UID-L4 (Exo 2
# italic for titles and numbers, Nunito for text; OFL-1.1, docs/legal/third-party.md) and the
# drawing primitives every view shares: neon boxes, glowing text and lines, the four-point spark,
# controller glyphs and line icons. All art is drawn in code; sizes are in the 1920x1080 design
# space (UID-F5), the window stretch renders them at the native resolution.
class_name Komet

const BACKGROUND := Color("#070F14")  # UID-L1 near-black
const ACCENT := Color("#27E0DA")  # UID-L1 brand turquoise, the only accent of menus
const ACCENT_LIGHT := Color("#A6F5F1")  # lighter tone of the same hue (UID-L3), lit parts
const ACCENT_SOFT := Color("#8FFAF5")  # secondary text in the accent hue
const SINGER_LIGHT := Color("#9DFFF9")
# Player colours with their lighter tone and the shape bound to each (UID-C1..C4).
const PLAYERS := {
	"turquoise": [Color("#27E0DA"), SINGER_LIGHT, "star"], "red": [Color("#FF3D5A"), Color("#FF6B7F"), "circle"],
	"yellow": [Color("#FFE61A"), Color("#FFF27A"), "diamond"], "violet": [Color("#B86BFF"), Color("#D3A6FF"), "triangle"],
}
const GOLD := Color("#FFD933")
const FREESTYLE := Color("#9999A6")
const RAP := Color("#BF80FF")
const RAP_GOLD := Color("#FFB34D")
const EDGE := Color(0.153, 0.878, 0.855, 0.6)  # accent outline of a glass panel
const FILL := Color("#0A2A2E")  # dark fill of a lit element (UID-L3)
const PANEL := Color(0.039, 0.125, 0.149, 0.86)  # glass panel over the backdrop
const TEXT := Color("#D6EEEE")
const TEXT_DIM := Color("#B7D8DA")
const TEXT_MUTED := Color("#7FA6A8")
const TEXT_FOCUS := Color("#FFFFFF")
const GLYPH_INK := Color("#07303A")

const TITLE_FONT := "res://fonts/Exo2-Italic-Variable.ttf"
const TEXT_FONT := "res://fonts/Nunito-Variable.ttf"

enum Glow { FULL, REDUCED }  # UID-F2

static var _fonts := {}
static var _boxes := {}
static var _halo: GradientTexture2D


static func glow_from_name(glow_name: String) -> int:
	return Glow.REDUCED if glow_name == "reduced" else Glow.FULL


# Exo 2 italic at a weight (100..900): titles, menu entries, numbers.
static func title_font(weight := 800) -> Font:
	return _font(TITLE_FONT, weight)


# Nunito at a weight (200..1000): lyrics and running text.
static func text_font(weight := 700) -> Font:
	return _font(TEXT_FONT, weight)


static func _font(path: String, weight: int) -> Font:
	var key := "%s:%d" % [path, weight]
	if _fonts.has(key):
		return _fonts[key]
	var base := load(path) as FontFile
	if base == null:
		return ThemeDB.fallback_font
	base.hinting = TextServer.HINTING_LIGHT
	base.subpixel_positioning = TextServer.SUBPIXEL_POSITIONING_AUTO
	var v := FontVariation.new()
	v.base_font = base
	v.variation_opentype = {TextServerManager.get_primary_interface().name_to_tag("wght"): weight}
	_fonts[key] = v
	return v


# Box of a message that needs attention: dark fill, accent outline and glow (UID-L3).
static func notice_box() -> StyleBoxFlat:
	var b := StyleBoxFlat.new()
	b.bg_color = Color(FILL, 0.94)
	b.border_color = ACCENT
	b.set_border_width_all(3)
	b.set_corner_radius_all(22)
	b.shadow_color = Color(ACCENT, 0.35)
	b.shadow_size = 18
	b.content_margin_left = 28
	b.content_margin_right = 28
	b.content_margin_top = 14
	b.content_margin_bottom = 14
	b.anti_aliasing = true
	return b


static func build_theme() -> Theme:
	var t := Theme.new()
	t.default_font = text_font(700)
	t.default_font_size = 30
	t.set_color("font_color", "Label", TEXT)
	t.set_color("font_shadow_color", "Label", Color(0, 0, 0, 0.55))
	t.set_constant("shadow_offset_x", "Label", 0)
	t.set_constant("shadow_offset_y", "Label", 3)
	t.set_constant("shadow_outline_size", "Label", 8)
	return t


# A rounded neon box (UID-L3): dark fill, outline in `color` and, with full glow, an outer glow in
# the same colour. `fill` may be transparent. Style boxes are cached per look.
static func box(on: CanvasItem, r: Rect2, color: Color, radius := 24.0, width := 3.0, glow := Glow.FULL,
		fill := FILL, glow_size := 22.0) -> void:
	var key := "%s|%s|%d|%d|%d|%d" % [color.to_html(), fill.to_html(), int(radius), int(width * 10.0), glow, int(glow_size)]
	var b: StyleBoxFlat = _boxes.get(key)
	if b == null:
		b = StyleBoxFlat.new()
		b.bg_color = fill
		b.border_color = color
		b.set_border_width_all(int(ceilf(width)))
		b.set_corner_radius_all(int(radius))
		b.corner_detail = 12
		b.anti_aliasing = true
		if glow == Glow.FULL and glow_size > 0.0:
			b.shadow_color = Color(color, 0.42 * color.a)
			b.shadow_size = int(glow_size)
		_boxes[key] = b
	on.draw_style_box(b, r)


# A filled rounded pill without outline (chips, bars).
static func pill(on: CanvasItem, r: Rect2, fill: Color, glow := Glow.REDUCED, glow_color := Color.TRANSPARENT) -> void:
	box(on, r, glow_color if glow == Glow.FULL and glow_color.a > 0.0 else Color(fill, 0.0), r.size.y * 0.5, 0.0, glow, fill, 16.0)


# Text with a soft outer glow in `glow_color` (UID-L3); `align` within `width` like draw_string.
static func glow_text(on: CanvasItem, font: Font, pos: Vector2, text: String, font_size: int, color: Color,
		glow_color := Color.TRANSPARENT, glow := Glow.FULL, align := HORIZONTAL_ALIGNMENT_LEFT, width := -1.0) -> void:
	if glow == Glow.FULL and glow_color.a > 0.0:
		var steps := [[0.46, 0.06], [0.30, 0.10], [0.16, 0.18]]
		for s in steps:
			var size := maxi(2, int(font_size * s[0]))
			on.draw_string_outline(font, pos, text, align, width, font_size, size, Color(glow_color, glow_color.a * s[1]))
	draw(on, font, pos, text, align, width, font_size, color)


# Text with a dark drop shadow so it reads over any backdrop (UID-F3).
static func shadow_text(on: CanvasItem, font: Font, pos: Vector2, text: String, font_size: int, color: Color,
		align := HORIZONTAL_ALIGNMENT_LEFT, width := -1.0) -> void:
	on.draw_string_outline(font, pos + Vector2(0, font_size * 0.05), text, align, width, font_size,
		maxi(2, int(font_size * 0.22)), Color(0, 0, 0, 0.35))
	draw(on, font, pos, text, align, width, font_size, color)


# Every text of the custom-drawn screens goes through here. `audit` is null in the game; a fit probe
# (product/tests/screens_probe.gd) sets it to an Array and gets one record per drawn text: its size,
# the width it needs, whether `width` cuts it off and whether it leaves the window (KPI-09).
static var audit = null


static func draw(on: CanvasItem, font: Font, pos: Vector2, text: String, align := HORIZONTAL_ALIGNMENT_LEFT, width := -1.0,
		font_size := 16, color := Color.WHITE) -> void:
	if audit != null and not text.is_empty():
		_record(on, font, pos, text, align, width, font_size)
	on.draw_string(font, pos, text, align, width, font_size, color)


static func _record(on: CanvasItem, font: Font, pos: Vector2, text: String, align: int, width: float, font_size: int) -> void:
	var need := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
	var shown := need if width <= 0.0 else minf(need, width)
	var left := pos.x
	if width > 0.0 and align == HORIZONTAL_ALIGNMENT_CENTER:
		left += (width - shown) * 0.5
	elif width > 0.0 and align == HORIZONTAL_ALIGNMENT_RIGHT:
		left += width - shown
	var a: Vector2 = on.get_global_transform() * Vector2(left, pos.y - font_size)
	var b: Vector2 = on.get_global_transform() * Vector2(left + shown, pos.y + font_size * 0.3)
	var win := on.get_viewport_rect().size if on.is_inside_tree() else Vector2(1e9, 1e9)
	audit.append({"owner": str(on.name), "text": text, "size": font_size, "need": need, "room": width,
		"clipped": width > 0.0 and need > width + 0.5,
		"outside": a.x < -0.5 or a.y < -0.5 or b.x > win.x + 0.5 or b.y > win.y + 0.5})


# Largest size <= `maximum` at which `text` fits `width`; never below `minimum`.
static func fit_size(font: Font, text: String, width: float, maximum: int, minimum := 12) -> int:
	var s := maximum
	while s > minimum and font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, s).x > width:
		s -= 2 if s > 40 else 1
	return maxi(s, minimum)


# Wrap `text` into at most `max_lines` lines of `width`: the fewest lines, each at the largest size
# <= `maximum` (never below `minimum`) at which the text fits. Returns {"size", "lines"}; a text that
# does not fit even then keeps its rest on the last line, which the fit probe reports as clipped.
static func fit_lines(font: Font, text: String, width: float, maximum: int, minimum: int, max_lines := 2) -> Dictionary:
	for n in range(1, max_lines + 1):
		var s := maximum
		while true:
			var lines := wrap_words(font, text, width, s)
			if lines.size() <= n:
				return {"size": s, "lines": lines}
			if s <= minimum:
				break
			s = maxi(minimum, s - (2 if s > 40 else 1))
	var all := wrap_words(font, text, width, minimum)
	var kept := all.slice(0, max_lines - 1)
	kept.append(" ".join(all.slice(max_lines - 1)))
	return {"size": minimum, "lines": kept}


# Greedy word wrap of `text` at `font_size` into lines no wider than `width` (a single longer word
# stays whole on its line).
static func wrap_words(font: Font, text: String, width: float, font_size: int) -> PackedStringArray:
	var lines := PackedStringArray()
	var line := ""
	for word in text.split(" ", false):
		var probe := word if line.is_empty() else line + " " + word
		if line.is_empty() or font.get_string_size(probe, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x <= width:
			line = probe
		else:
			lines.append(line)
			line = word
	if not line.is_empty():
		lines.append(line)
	return lines


# Polyline with the neon recipe: wide faint glow, outline colour, white-hot lit core (UID-L3).
static func neon_line(on: CanvasItem, pts: PackedVector2Array, color: Color, light: Color, width := 5.0,
		glow := Glow.FULL) -> void:
	if pts.size() < 2:
		return
	if glow == Glow.FULL:
		on.draw_polyline(pts, Color(color, 0.07), width * 7.0, true)
		on.draw_polyline(pts, Color(color, 0.16), width * 3.6, true)
	on.draw_polyline(pts, color, width * 1.5, true)
	on.draw_polyline(pts, light, width * 0.6, true)


# Soft round glow (a halo): a radial gradient texture, white in the middle, tinted by `color`.
static func halo(on: CanvasItem, c: Vector2, radius: float, color: Color, glow := Glow.FULL) -> void:
	if glow != Glow.FULL:
		return
	if _halo == null:
		var g := Gradient.new()
		g.set_color(0, Color(1, 1, 1, 0.42))
		g.set_color(1, Color(1, 1, 1, 0.0))
		g.add_point(0.35, Color(1, 1, 1, 0.16))
		g.add_point(0.7, Color(1, 1, 1, 0.04))
		var t := GradientTexture2D.new()
		t.gradient = g
		t.fill = GradientTexture2D.FILL_RADIAL
		t.fill_from = Vector2(0.5, 0.5)
		t.fill_to = Vector2(1.0, 0.5)
		t.width = 256
		t.height = 256
		_halo = t
	on.draw_texture_rect(_halo, Rect2(c - Vector2(radius, radius), Vector2(radius, radius) * 2.0), false, color)


# Four-point spark of the brand kit (UID-L2), white-hot inside its glow.
static func spark(on: CanvasItem, c: Vector2, radius: float, color := ACCENT, light := Color.WHITE,
		glow := Glow.FULL, angle := 0.0) -> void:
	if glow == Glow.FULL:
		halo(on, c, radius * 1.4, color)
	var pts := PackedVector2Array()
	for k in 8:
		var a := k * PI / 4.0 - PI / 2.0 + angle
		var rad := radius if k % 2 == 0 else radius * 0.2
		pts.append(c + Vector2(cos(a), sin(a)) * rad)
	on.draw_colored_polygon(pts, color)
	var inner := PackedVector2Array()
	for p in pts:
		inner.append(c + (p - c) * 0.6)
	on.draw_colored_polygon(inner, light)


# Controller or key glyph: a light disc (or pill for longer labels) with the label in ink.
static func glyph(on: CanvasItem, center_left: Vector2, label: String, height: float) -> float:
	var font := title_font(800)
	var fs := int(height * 0.5)
	var tw := font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	var w := maxf(height, tw + height * 0.6)
	var r := Rect2(center_left.x, center_left.y - height * 0.5, w, height)
	pill(on, r, Color.WHITE)
	draw(on, font, Vector2(r.position.x, r.position.y + height * 0.5 + fs * 0.36), label,
		HORIZONTAL_ALIGNMENT_CENTER, w, fs, GLYPH_INK)
	return w


# Line icons of the menus (drawn in code): mic, songs, gear, power, tone, trophy, search, back.
static func icon(on: CanvasItem, kind: String, c: Vector2, s: float, color: Color, width := -1.0) -> void:
	var w := width if width > 0.0 else maxf(2.0, s * 0.11)
	match kind:
		"mic":
			var head := Rect2(c.x - s * 0.2, c.y - s * 0.5, s * 0.4, s * 0.62)
			var b := StyleBoxFlat.new()
			b.bg_color = color
			b.set_corner_radius_all(int(s * 0.2))
			b.anti_aliasing = true
			on.draw_style_box(b, head)
			on.draw_arc(c + Vector2(0, -s * 0.06), s * 0.34, 0.15, PI - 0.15, 16, color, w, true)
			on.draw_line(c + Vector2(0, s * 0.28), c + Vector2(0, s * 0.48), color, w, true)
			on.draw_line(c + Vector2(-s * 0.2, s * 0.48), c + Vector2(s * 0.2, s * 0.48), color, w, true)
		"songs":
			on.draw_arc(c, s * 0.46, 0.0, TAU, 40, color, w, true)
			on.draw_arc(c, s * 0.14, 0.0, TAU, 20, color, w, true)
			on.draw_arc(c, s * 0.3, -1.2, -0.3, 10, color, w * 0.7, true)
		"gear":
			on.draw_arc(c, s * 0.18, 0.0, TAU, 20, color, w, true)
			for k in 8:
				var a := k * TAU / 8.0
				var d := Vector2(cos(a), sin(a))
				on.draw_line(c + d * s * 0.3, c + d * s * 0.48, color, w, true)
		"power":
			on.draw_arc(c, s * 0.4, -PI * 0.5 + 0.7, PI * 1.5 - 0.7, 30, color, w, true)
			on.draw_line(c + Vector2(0, -s * 0.5), c + Vector2(0, -s * 0.05), color, w, true)
		"tone":
			var pts := PackedVector2Array()
			for i in 25:
				var x := -0.48 + i / 24.0 * 0.96
				pts.append(c + Vector2(x * s, -sin(x * 13.0) * s * 0.28 * cos(x * PI)))
			on.draw_polyline(pts, color, w, true)
		"trophy":
			on.draw_arc(c + Vector2(0, -s * 0.18), s * 0.28, 0.0, PI, 16, color, w, true)
			on.draw_line(c + Vector2(-s * 0.28, -s * 0.18), c + Vector2(-s * 0.28, -s * 0.42), color, w, true)
			on.draw_line(c + Vector2(s * 0.28, -s * 0.18), c + Vector2(s * 0.28, -s * 0.42), color, w, true)
			on.draw_line(c + Vector2(-s * 0.28, -s * 0.42), c + Vector2(s * 0.28, -s * 0.42), color, w, true)
			on.draw_line(c + Vector2(0, s * 0.1), c + Vector2(0, s * 0.34), color, w, true)
			on.draw_line(c + Vector2(-s * 0.2, s * 0.4), c + Vector2(s * 0.2, s * 0.4), color, w, true)
		"search":
			on.draw_arc(c + Vector2(-s * 0.08, -s * 0.08), s * 0.3, 0.0, TAU, 24, color, w, true)
			on.draw_line(c + Vector2(s * 0.14, s * 0.14), c + Vector2(s * 0.44, s * 0.44), color, w * 1.2, true)
		"back":
			on.draw_line(c + Vector2(s * 0.4, 0), c + Vector2(-s * 0.4, 0), color, w, true)
			on.draw_line(c + Vector2(-s * 0.4, 0), c + Vector2(-s * 0.1, -s * 0.3), color, w, true)
			on.draw_line(c + Vector2(-s * 0.4, 0), c + Vector2(-s * 0.1, s * 0.3), color, w, true)
		"display":
			var r := Rect2(c.x - s * 0.46, c.y - s * 0.34, s * 0.92, s * 0.58)
			on.draw_rect(r, color, false, w)
			on.draw_line(c + Vector2(-s * 0.2, s * 0.44), c + Vector2(s * 0.2, s * 0.44), color, w, true)
		"glow":
			spark(on, c, s * 0.48, color, Color.WHITE, Glow.REDUCED)
		"folder":
			var pts := PackedVector2Array([c + Vector2(-s * 0.46, -s * 0.3), c + Vector2(-s * 0.12, -s * 0.3),
				c + Vector2(0, -s * 0.18), c + Vector2(s * 0.46, -s * 0.18), c + Vector2(s * 0.46, s * 0.34),
				c + Vector2(-s * 0.46, s * 0.34), c + Vector2(-s * 0.46, -s * 0.3)])
			on.draw_polyline(pts, color, w, true)
		"speaker":
			var pts := PackedVector2Array([c + Vector2(-s * 0.44, -s * 0.14), c + Vector2(-s * 0.2, -s * 0.14),
				c + Vector2(s * 0.08, -s * 0.4), c + Vector2(s * 0.08, s * 0.4), c + Vector2(-s * 0.2, s * 0.14),
				c + Vector2(-s * 0.44, s * 0.14), c + Vector2(-s * 0.44, -s * 0.14)])
			on.draw_polyline(pts, color, w, true)
			on.draw_arc(c + Vector2(s * 0.08, 0), s * 0.3, -0.8, 0.8, 10, color, w, true)
		"language":
			on.draw_arc(c, s * 0.44, 0.0, TAU, 32, color, w, true)
			on.draw_line(c + Vector2(-s * 0.44, 0), c + Vector2(s * 0.44, 0), color, w * 0.8, true)
			var pts := PackedVector2Array()
			for i in 17:
				var a := -PI * 0.5 + i / 16.0 * PI
				pts.append(c + Vector2(cos(a) * s * 0.18, sin(a) * s * 0.44))
			on.draw_polyline(pts, color, w * 0.8, true)
		"timer":
			on.draw_arc(c, s * 0.42, 0.0, TAU, 32, color, w, true)
			on.draw_line(c, c + Vector2(0, -s * 0.26), color, w, true)
			on.draw_line(c, c + Vector2(s * 0.2, s * 0.08), color, w, true)
		_:
			spark(on, c, s * 0.4, color, Color.WHITE, Glow.REDUCED)


# Colour, lighter tone and shape of a player colour id; unknown ids are the first player's.
static func player(colour: String) -> Array:
	return PLAYERS.get(colour, PLAYERS["turquoise"])


# The shape of a player (UID section 2: colour is never the only mark), with a lit core.
static func player_shape(on: CanvasItem, shape: String, c: Vector2, radius: float, color: Color, core: Color) -> void:
	var pts := PackedVector2Array()
	match shape:
		"circle":
			for k in 24:
				pts.append(c + Vector2.from_angle(k * TAU / 24.0) * radius * 0.82)
		"diamond":
			for k in 4:
				pts.append(c + Vector2.from_angle(k * PI / 2.0 - PI / 2.0) * radius * Vector2(0.82, 1.0))
		"triangle":
			for k in 3:
				pts.append(c + Vector2.from_angle(k * TAU / 3.0 - PI / 2.0) * radius * 1.05)
		_:
			for k in 10:
				pts.append(c + Vector2.from_angle(k * PI / 5.0 - PI / 2.0) * radius * (1.0 if k % 2 == 0 else 0.45))
	on.draw_colored_polygon(pts, color)
	var inner := PackedVector2Array()
	for p in pts:
		inner.append(c + (p - c) * (0.55 if shape == "star" else 0.4))
	on.draw_colored_polygon(inner, core)


# A singer's mark in one line: avatar, shape and name in the player colour. `singer` is the
# core's {label, colour, avatar}; `r` is the room, left aligned; returns the width used.
static func singer(on: CanvasItem, s: Dictionary, r: Rect2, glow := Glow.FULL, caption := "") -> float:
	var c := player(str(s["colour"]))
	var h := r.size.y
	Avatars.paint(on, str(s["avatar"]), Vector2(r.position.x + h * 0.5, r.get_center().y), h * 0.5, c[0], c[1], glow)
	var x := r.position.x + h + 18.0
	var base := r.get_center().y + h * 0.17
	if caption != "":
		var cf := text_font(700)
		var cs := int(h * 0.42)
		shadow_text(on, cf, Vector2(x, base), caption, cs, TEXT_DIM)
		x += cf.get_string_size(caption, HORIZONTAL_ALIGNMENT_LEFT, -1, cs).x + 16.0
	player_shape(on, c[2], Vector2(x + h * 0.24, r.get_center().y), h * 0.27, c[0], c[1])
	x += h * 0.48 + 14.0
	var f := title_font(850)
	var fs := fit_size(f, str(s["label"]), r.end.x - x, int(h * 0.6), 16)
	glow_text(on, f, Vector2(x, base), str(s["label"]), fs, c[0], c[0], glow, HORIZONTAL_ALIGNMENT_LEFT, r.end.x - x)
	return x + f.get_string_size(str(s["label"]), HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x - r.position.x


# The character wheel of every name entry: `texts` are the shown positions, the middle one chosen.
const WHEEL_SLOT := Vector2(84, 66)
const WHEEL_MIN_FONT := 22  # the minimum of the Settings probe; a longer word is cut by its slot and fails the fit probe


static func wheel(on: CanvasItem, texts: PackedStringArray, center_x: float, y: float, glow := Glow.FULL) -> void:
	var num := title_font(850)
	var x := center_x - (texts.size() * (WHEEL_SLOT.x + 10.0) - 10.0) * 0.5
	for i in texts.size():
		var r := Rect2(Vector2(x + i * (WHEEL_SLOT.x + 10.0), y), WHEEL_SLOT)
		var chosen := i == texts.size() / 2
		if chosen:
			box(on, r, ACCENT, 18.0, 3.0, glow, Color(FILL, 0.95), 18.0)
		else:
			box(on, r, Color(ACCENT, 0.25), 18.0, 1.5, Glow.REDUCED, Color(FILL, 0.6))
		var s := fit_size(num, texts[i], WHEEL_SLOT.x - 10.0, 40 if chosen else 30, WHEEL_MIN_FONT)
		draw(on, num, Vector2(r.position.x, r.position.y + WHEEL_SLOT.y * 0.5 + s * 0.36), texts[i],
			HORIZONTAL_ALIGNMENT_CENTER, WHEEL_SLOT.x, s, TEXT_FOCUS if chosen else TEXT)
