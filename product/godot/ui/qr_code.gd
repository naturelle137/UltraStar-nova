# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# The QR code of the song wishes address (#834): dark modules on a light square with the four modules
# of quiet zone a phone camera needs, drawn with whole pixels per module (nearest filter) so the
# edges stay sharp on the TV. Presentation only: the modules come from the Rust core (`UsnApp.wish_qr`,
# one string of 0/1 per row).
class_name QrCode
extends TextureRect

const QUIET := 4  # modules of light border (the QR standard's minimum)
const TARGET := 250.0  # side in pixels the code aims at; the module size is a whole number of pixels

var _rows := PackedStringArray()


func _init() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	stretch_mode = TextureRect.STRETCH_SCALE
	mouse_filter = Control.MOUSE_FILTER_IGNORE


# Show these rows (empty: nothing); the texture is rebuilt only when they changed.
func show_rows(rows: PackedStringArray) -> void:
	if rows == _rows:
		return
	_rows = rows
	if rows.is_empty():
		texture = null
		return
	var n := rows.size()
	var side := n + 2 * QUIET
	var image := Image.create_empty(side, side, false, Image.FORMAT_L8)
	image.fill(Color.WHITE)
	for y in n:
		for x in n:
			if rows[y][x] == "1":
				image.set_pixel(x + QUIET, y + QUIET, Color.BLACK)
	texture = ImageTexture.create_from_image(image)
	var size_px := side * maxi(1, int(TARGET / side))
	custom_minimum_size = Vector2(size_px, size_px)
	# the owner anchors this to a corner and sets the offsets of the far edges: grow towards the near ones
	offset_left = offset_right - size_px
	offset_top = offset_bottom - size_px


# The picture as it is drawn, for tests: size of the image in modules including the quiet zone.
func modules() -> int:
	return _rows.size() + 2 * QUIET if not _rows.is_empty() else 0
