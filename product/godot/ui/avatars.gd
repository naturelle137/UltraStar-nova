# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: CC-BY-SA-4.0
# The player avatars: eight original motifs in the Komet style of the brand kit (UID-L2, UID-L5),
# drawn in code and licensed like the brand kit (assets/brand/README.md). A dark disc with a glowing
# ring in the player colour carries the motif in the lighter tone. Ids match the Rust core.
class_name Avatars

const IDS := ["comet", "planet", "rocket", "moon", "note", "robot", "cat", "ghost"]


static func paint(on: CanvasItem, id: String, c: Vector2, radius: float, color: Color, light: Color,
		glow := Komet.Glow.FULL) -> void:
	Komet.box(on, Rect2(c - Vector2(radius, radius), Vector2(radius, radius) * 2.0), color, radius,
		maxf(2.0, radius * 0.08), glow, Komet.FILL, radius * 0.4)
	var s := radius * 0.62
	var w := maxf(2.0, radius * 0.1)
	var at := func(x: float, y: float) -> Vector2: return c + Vector2(x, y) * s
	var poly := func(points: Array, fill: Color) -> void:
		on.draw_colored_polygon(PackedVector2Array(points.map(func(p: Array) -> Vector2: return at.call(p[0], p[1]))), fill)
	match id:
		"comet":
			for k in 3:
				var o := (k - 1) * 0.32
				on.draw_line(at.call(-0.95 + absf(o), 0.55 + o), at.call(0.1 + o * 0.4, -0.15 + o * 0.6), color, w, true)
			Komet.spark(on, at.call(0.3, -0.3), s * 0.75, light, Color.WHITE, Komet.Glow.REDUCED)
		"planet":
			on.draw_circle(c, s * 0.55, light, true, -1.0, true)
			on.draw_set_transform(c, -0.4, Vector2(1.0, 0.35))
			on.draw_arc(Vector2.ZERO, s * 1.05, 0.0, TAU, 48, color, w * 1.6, true)
			on.draw_set_transform(Vector2.ZERO)
		"rocket":
			poly.call([[0.0, -1.0], [0.38, -0.45], [0.38, 0.45], [-0.38, 0.45], [-0.38, -0.45]], light)
			poly.call([[-0.38, 0.05], [-0.72, 0.65], [-0.38, 0.5]], color)
			poly.call([[0.38, 0.05], [0.72, 0.65], [0.38, 0.5]], color)
			poly.call([[-0.24, 0.55], [0.24, 0.55], [0.0, 1.0]], color)
			on.draw_circle(at.call(0.0, -0.3), s * 0.17, Komet.GLYPH_INK, true, -1.0, true)
		"moon":
			var pts := []
			for i in 21:  # outer half circle, then the inner edge back
				var a := PI * 0.5 + PI * i / 20.0
				pts.append([cos(a) * 0.85 + 0.2, sin(a) * 0.85])
			for i in range(19, 0, -1):
				var a := PI * 0.5 + PI * i / 20.0
				pts.append([cos(a) * 0.4 + 0.2, sin(a) * 0.85])
			poly.call(pts, light)
			Komet.spark(on, at.call(0.5, -0.35), s * 0.35, color, Color.WHITE, Komet.Glow.REDUCED)
		"note":
			on.draw_circle(at.call(-0.4, 0.55), s * 0.28, light, true, -1.0, true)
			on.draw_circle(at.call(0.5, 0.35), s * 0.28, light, true, -1.0, true)
			on.draw_line(at.call(-0.16, 0.55), at.call(-0.16, -0.55), light, w, true)
			on.draw_line(at.call(0.74, 0.35), at.call(0.74, -0.75), light, w, true)
			on.draw_line(at.call(-0.16, -0.55), at.call(0.74, -0.75), color, w * 2.0, true)
		"robot":
			on.draw_line(at.call(0.0, -0.5), at.call(0.0, -0.85), color, w, true)
			on.draw_circle(at.call(0.0, -0.9), w, color, true, -1.0, true)
			Komet.box(on, Rect2(at.call(-0.75, -0.5), Vector2(1.5, 1.25) * s), light, s * 0.25, 0.0,
				Komet.Glow.REDUCED, light, 0.0)
			for x in [-0.33, 0.33]:
				on.draw_circle(at.call(x, -0.05), s * 0.18, Komet.GLYPH_INK, true, -1.0, true)
			on.draw_line(at.call(-0.35, 0.42), at.call(0.35, 0.42), Komet.GLYPH_INK, w, true)
		"cat":
			poly.call([[-0.75, -0.9], [-0.15, -0.4], [-0.7, -0.05]], light)
			poly.call([[0.75, -0.9], [0.15, -0.4], [0.7, -0.05]], light)
			on.draw_circle(at.call(0.0, 0.15), s * 0.72, light, true, -1.0, true)
			for x in [-0.3, 0.3]:
				on.draw_circle(at.call(x, 0.0), s * 0.12, Komet.GLYPH_INK, true, -1.0, true)
			poly.call([[-0.12, 0.28], [0.12, 0.28], [0.0, 0.43]], Komet.GLYPH_INK)
		"ghost":
			var pts := []
			for i in 17:
				var a := PI + PI * i / 16.0
				pts.append([cos(a) * 0.72, sin(a) * 0.72 - 0.15])
			pts.append_array([[0.72, 0.85], [0.36, 0.6], [0.0, 0.85], [-0.36, 0.6], [-0.72, 0.85]])
			poly.call(pts, light)
			for x in [-0.27, 0.27]:
				on.draw_circle(at.call(x, -0.2), s * 0.14, Komet.GLYPH_INK, true, -1.0, true)
