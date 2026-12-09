# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# A song cover in the Komet look (UID-S3, UID-L2, UID-L3): the image with rounded corners (cropped
# to a square), or a placeholder (four-point spark with a comet tail on a dark gradient) when there
# is none. As a control it shows the large cover of the focused song inside a light frame with the
# turquoise glow. Drawn in code, no imported art.
class_name CoverView
extends Control

const RADIUS := 0.075  # corner radius as share of the side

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
	var radius := size.x * RADIUS
	Komet.box(self, r.grow(7.0), Color("#D8FFFD"), radius + 7.0, 7.0, glow, Color("#D8FFFD"), 48.0)
	paint(self, r, texture, 1.0)


# Rounded rectangle outline as polygon points (and their uvs in 0..1).
static func rounded(r: Rect2, radius: float, steps := 6) -> Array:
	var pts := PackedVector2Array()
	var uvs := PackedVector2Array()
	var corners := [Vector2(r.end.x - radius, r.position.y + radius), Vector2(r.end.x - radius, r.end.y - radius),
		Vector2(r.position.x + radius, r.end.y - radius), Vector2(r.position.x + radius, r.position.y + radius)]
	for k in 4:
		for j in steps + 1:
			var a := -PI * 0.5 + (k + float(j) / steps) * PI * 0.5
			var p: Vector2 = corners[k] + Vector2(cos(a), sin(a)) * radius
			pts.append(p)
			uvs.append((p - r.position) / r.size)
	return [pts, uvs]


# Draw `t` into the square `r` with rounded corners, cropped to fill; the placeholder when null.
static func paint(on: CanvasItem, r: Rect2, t: Texture2D, alpha := 1.0) -> void:
	var shape := rounded(r, r.size.x * RADIUS)
	var pts: PackedVector2Array = shape[0]
	var uvs: PackedVector2Array = shape[1]
	if t != null:
		var s := t.get_size()
		var side := minf(s.x, s.y)
		var origin := (s - Vector2(side, side)) * 0.5 / s
		var span := Vector2(side, side) / s
		var mapped := PackedVector2Array()
		for uv in uvs:
			mapped.append(origin + uv * span)
		on.draw_colored_polygon(pts, Color(1, 1, 1, alpha), mapped, t)
		_edge(on, pts, alpha)
		return
	var cols := PackedColorArray()
	for uv in uvs:
		cols.append(Color(Komet.FILL.lerp(Color("#123C44"), uv.y + uv.x * 0.3), alpha))
	on.draw_polygon(pts, cols)
	_edge(on, pts, alpha)
	var tail_from := r.position + r.size * Vector2(0.18, 0.82)
	var head := r.position + r.size * Vector2(0.64, 0.36)
	on.draw_line(tail_from, head, Color(Komet.ACCENT, 0.45 * alpha), maxf(r.size.x * 0.035, 1.5), true)
	Komet.spark(on, head, r.size.x * 0.2, Color(Komet.ACCENT, alpha), Color(1, 1, 1, alpha), Komet.Glow.REDUCED)


# An antialiased rim hides the stair steps of the polygon edge.
static func _edge(on: CanvasItem, pts: PackedVector2Array, alpha: float) -> void:
	var ring := pts.duplicate()
	ring.append(pts[0])
	on.draw_polyline(ring, Color(0, 0, 0, 0.45 * alpha), 1.6, true)
