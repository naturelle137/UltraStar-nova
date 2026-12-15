# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Song carousel (UID-S3, UID-L2): the covers of the listed page on a comet path; the focused one
# sits large in the middle (drawn by the CoverView above it), its neighbours get smaller and
# dimmer to both sides. Below the path: title, artist and state chips of the focused song. A song
# that cannot be sung carries the struck ring on its cover (shape, not colour alone). Keeps the
# FocusList data (entries, suffixes, blocked, covers, fits) so the list contract stays the same.
# The carousel slides towards a new focus; drawing follows the frame (UID-F4).
class_name CoverCarousel
extends FocusList

const BAND := 480.0  # height of the cover band
const CONTENT_HEIGHT := BAND + 226.0  # down to the state chips under the caption
const FOCUS_SIDE := 440.0
const SLOTS := [[0.0, 440.0, 1.0], [420.0, 270.0, 0.92], [690.0, 220.0, 0.8], [920.0, 186.0, 0.66], [1110.0, 160.0, 0.5]]
const TITLE_MAX := 92
const TITLE_MIN := 40

var rows: Array = []  # the song rows of the page (artist, title, path, ...)
var titles := PackedStringArray()  # main line per entry (title, or the file for plain audio)
var subtitles := PackedStringArray()  # artist line per entry
var chips: Array = []  # per entry: [[text, highlighted], ...]
var _slide := 0.0
var _focus_path := ""


func _init() -> void:
	super._init()
	row_height = 64.0  # the row thumbnails of the list contract; the carousel draws its own sizes


func font() -> Font:
	return Komet.title_font(880)


func set_entries(texts: PackedStringArray, focused: int) -> void:
	var path := ""
	if focused >= 0 and focused < rows.size():
		path = str(rows[focused].get("path", ""))
	if path != _focus_path and is_visible_in_tree() and _focus_path != "":
		var was := -1
		for i in rows.size():
			if str(rows[i].get("path", "")) == _focus_path:
				was = i
		if was >= 0:
			_slide = clampf(_slide + float(focused - was), -3.0, 3.0)
	_focus_path = path
	entries = texts
	focus = focused
	custom_minimum_size = Vector2(min_width, BAND)
	queue_redraw()


func _process(delta: float) -> void:
	if not is_visible_in_tree() or absf(_slide) < 0.001:
		_slide = 0.0
		return
	_slide = lerpf(_slide, 0.0, minf(1.0, delta * 12.0))
	queue_redraw()


# The caption under the large cover takes most of the screen width.
func text_room(_i: int) -> float:
	return maxf(size.x, custom_minimum_size.x) * 0.86


func fitted_font_size(i: int) -> int:
	var text := titles[i] if i < titles.size() else entries[i]
	return Komet.fit_size(font(), text, text_room(i), TITLE_MAX, TITLE_MIN)


func fits(i: int) -> bool:
	var text := titles[i] if i < titles.size() else entries[i]
	return font().get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fitted_font_size(i)).x <= text_room(i)


# Centre and side of the cover at carousel slot `k` (0 = focus; negative left), fractional too.
func slot(k: float) -> Array:
	var a := absf(k)
	var i := mini(int(a), SLOTS.size() - 2)
	var t := a - i
	var lo: Array = SLOTS[i]
	var hi: Array = SLOTS[i + 1]
	var dx: float = lerpf(lo[0], hi[0], t) * signf(k)
	var side: float = lerpf(lo[1], hi[1], t)
	var alpha: float = lerpf(lo[2], hi[2], t)
	var cx := size.x * 0.5 + dx * size.x / 1920.0
	var cy := BAND * 0.52 + (FOCUS_SIDE - side) * 0.12
	return [Vector2(cx, cy), side, alpha]


func focused_rect() -> Rect2:
	var s: Array = slot(_slide)
	return Rect2(s[0] - Vector2(s[1], s[1]) * 0.5, Vector2(s[1], s[1]))


func _draw() -> void:
	_path()
	if entries.is_empty() or focus < 0:
		return
	# far covers first, the neighbours of the focus last
	var order := range(entries.size())
	order.sort_custom(func(a, b): return absf(a - focus + _slide) > absf(b - focus + _slide))
	for i in order:
		var k: float = i - focus + _slide
		if absf(k) < 0.5 or absf(k) > 4.2:
			continue  # the focus is the CoverView above
		var s: Array = slot(k)
		var side: float = s[1]
		var r := Rect2(s[0] - Vector2(side, side) * 0.5, Vector2(side, side))
		Komet.box(self, r.grow(2.0), Color(0, 0, 0, 0.0), side * CoverView.RADIUS, 0.0, glow, Color(0, 0, 0, 0.35), 28.0)
		CoverView.paint(self, r, covers[i] if i < covers.size() else null, s[2])
		draw_polygon(CoverView.rounded(r, side * CoverView.RADIUS)[0], PackedColorArray([Color(Komet.BACKGROUND, 0.3 * (1.0 - s[2]))]))
		if is_blocked(i):
			_blocked_mark(r.end - Vector2(MARK_R + 14.0, MARK_R + 14.0))
	_caption()


# The comet path: an arc through the lower part of the covers, brightest under the focus.
func _path() -> void:
	var pts := PackedVector2Array()
	var cy := BAND * 0.62
	for k in 65:
		var x := -40.0 + (size.x + 80.0) * k / 64.0
		var u := (x - size.x * 0.5) / (size.x * 0.5)
		pts.append(Vector2(x, cy + u * u * 70.0 - 70.0 + 20.0))
	if glow == Komet.Glow.FULL:
		draw_polyline(pts, Color(Komet.ACCENT, 0.08), 18.0, true)
	draw_polyline(pts, Color(Komet.ACCENT, 0.5), 3.0, true)


func _caption() -> void:
	var i := focus
	var y := BAND + 70.0
	var title := titles[i] if i < titles.size() else entries[i]
	var fs := fitted_font_size(i)
	if not fits(i):  # a very long file name ends in an ellipsis, not at the screen edge
		while title.length() > 8 and font().get_string_size(title + "…", HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x > text_room(i):
			title = title.left(-1)
		title += "…"
	Komet.shadow_text(self, font(), Vector2(0, y + fs * 0.28), title, fs, Komet.TEXT_FOCUS, HORIZONTAL_ALIGNMENT_CENTER, size.x)
	y += fs * 0.28 + 50.0
	var sub := subtitles[i] if i < subtitles.size() else ""
	if sub != "":
		var sf := Komet.text_font(700)
		var ss := Komet.fit_size(sf, sub, text_room(i), 40, 22)
		Komet.shadow_text(self, sf, Vector2(0, y), sub, ss, Komet.ACCENT_SOFT, HORIZONTAL_ALIGNMENT_CENTER, size.x)
		y += 26.0
	var list: Array = chips[i] if i < chips.size() else []
	if list.is_empty():
		return
	var cf := Komet.text_font(800)
	var widths := []
	var total := 0.0
	for c in list:
		var w := minf(cf.get_string_size(c[0], HORIZONTAL_ALIGNMENT_LEFT, -1, 26).x + 48.0, size.x * 0.8)
		widths.append(w)
		total += w + 16.0
	var x := (size.x - total + 16.0) * 0.5
	for j in list.size():
		var r := Rect2(x, y + 8.0, widths[j], 46.0)
		var hi: bool = list[j][1]
		Komet.pill(self, r, Komet.ACCENT if hi else Color(1, 1, 1, 0.14), glow, Komet.ACCENT if hi else Color.TRANSPARENT)
		Komet.draw(self, cf, Vector2(r.position.x, r.position.y + 32.0), list[j][0], HORIZONTAL_ALIGNMENT_CENTER, r.size.x, 26,
			Color("#04282C") if hi else Komet.TEXT_FOCUS)
		x += widths[j] + 16.0
