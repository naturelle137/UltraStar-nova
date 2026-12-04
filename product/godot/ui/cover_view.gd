# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# A song cover in the Komet look (UID-S3, UID-L2, UID-L3): the image inside a thin accent frame,
# or a neutral placeholder (four-point spark with a comet tail) when there is none. As a control
# it shows the large cover of the focused song. Drawn in code, no imported art.
class_name CoverView
extends Control

var texture: Texture2D
var glow := Komet.Glow.FULL


func _init() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS


func show_cover(t: Texture2D, level: int) -> void:
	if t == texture and level == glow:
		return
	texture = t
	glow = level
	queue_redraw()


func _draw() -> void:
	var r := Rect2(Vector2.ZERO, size)
	if glow == Komet.Glow.FULL:
		for k in range(1, 8):
			draw_rect(r.grow(k * 2.0), Color(Komet.ACCENT, 0.45 / k), false, 2.0)
	paint(self, r, texture)
	draw_rect(r, Komet.ACCENT, false, 3.0)


# Draw `t` centred in the square `r`, keeping its aspect; the placeholder when `t` is null.
static func paint(on: CanvasItem, r: Rect2, t: Texture2D) -> void:
	on.draw_rect(r, Komet.FILL, true)
	if t != null:
		var s := t.get_size()
		var fit := s * minf(r.size.x / s.x, r.size.y / s.y)
		on.draw_texture_rect(t, Rect2(r.position + (r.size - fit) * 0.5, fit), false)
	else:
		var head := r.position + r.size * Vector2(0.62, 0.38)
		on.draw_line(r.position + r.size * Vector2(0.2, 0.8), head, Color(Komet.ACCENT, 0.5), maxf(r.size.x * 0.05, 1.5), true)
		var pts := PackedVector2Array()
		for k in 8:
			var a := k * PI / 4.0 - PI / 2.0
			pts.append(head + Vector2(cos(a), sin(a)) * r.size.x * (0.24 if k % 2 == 0 else 0.06))
		on.draw_colored_polygon(pts, Color(Komet.ACCENT_LIGHT, 0.75))
	on.draw_rect(r, Color(Komet.ACCENT, 0.4), false, 1.0)
