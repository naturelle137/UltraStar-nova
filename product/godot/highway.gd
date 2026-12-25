# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Play screen (UID-S4): song progress on top, title and score, the note track in a framed neon lane,
# the large current line with syllable fill and the next line below. Notes are tubes in the singer
# colour (UID-L3): dark fill and glowing outline, lit from the colour to its lighter tone while
# sung; the live pitch is the singer's star (UID-C1), white-hot in its glow, with a comet trail of
# the last half second. Presentation only: everything comes from the timeline frame (Rust,
# usn-timeline) at the audio clock (UID-F4); lyrics are song data; score availability is
# translated. Layout follows the control's size.
extends Control

const ROWS := 22  # visible pitch rows (classic row 0 = C4), centred on the song's rows
const TUBE := 1.4  # tube height in rows
const TRAIL_S := 0.5
const OCTAVE_HOLD := 7.0  # semitones off the target before the trace changes its octave (6 = nearest)
const LANE_TOP := 0.135
const LANE_HEIGHT := 0.5
const TITLE_MIN_FONT := 22  # px, the minimum of the Settings probe (KPI-09)
const SING_X := 0.2
const CUE_S := 3.0  # a Staffel hand-over is announced this long before it
const BLIND_FADE := 4.0  # a Blind line's text is gone after a quarter of the line
var glow := Komet.Glow.FULL
var singer := {}:  # {label, colour, avatar} of the player singing; empty: no player (Open Mic)
	set(v):
		if v == singer:
			return
		singer = v
		var look: Array = Komet.player(str(v.get("colour", "turquoise")))
		singers = [{"track": 0, "color": look[0], "light": look[1], "shape": look[2]}]
		if score != null:
			score.add_theme_color_override("font_color", look[0] if not v.is_empty() else Komet.TEXT_FOCUS)
		queue_redraw()
var singers: Array = []
var partner := {}:  # the second singer of a duet (own star, own points); empty: no duet
	set(v):
		if v == partner:
			return
		partner = v
		pitch2 = {}
		_trail2.clear()
		score2.visible = not v.is_empty()
		if not v.is_empty():
			score2.add_theme_color_override("font_color", Komet.player(str(v.get("colour", "red")))[0])
		queue_redraw()
var song_title := ""  # "Title · Artist" of the sung song, empty without one
# An unprepared song sung along (no notes, no score): {lines, source, synced}, empty for a normal song.
# The lane stays as the stage of the lyric line; there is no note track, no pitch star and no points.
var sing_along := {}:
	set(v):
		if v == sing_along:
			return
		sing_along = v
		show_points(-1)
		_layout()
		queue_redraw()

# The party round being sung (#832), {type, parts: [{first_line, start_s, end_s}], segments}: a Staffel
# shows who has the mic and announces the hand-over, a Blind round fades the lyrics out after the first
# line of each part, a Medley counts its excerpts. Empty for every other song.
var party_round := {}:
	set(v):
		if v == party_round:
			return
		party_round = v
		queue_redraw()

var frame := {}
var pitch := {}
var pitch2 := {}  # live pitch of the duet partner
var current := Label.new()
var current_fill := Label.new()
var fill_clip := Control.new()
var next_line := Label.new()
var score := Label.new()
var score2 := Label.new()
var row_mid := 0.0
var _trail: Array = []  # [time_s, y] of the recent pitch marker positions
var _trail2: Array = []  # the same for the duet partner
var _row_mid_anim := 0.0
var _octaves := [0.0, 0.0]  # semitones each live pitch is shifted down for display


func _ready() -> void:
	clip_contents = true
	fill_clip.clip_contents = true
	fill_clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var lyric := Komet.text_font(900)
	current_fill.add_theme_color_override("font_color", Komet.ACCENT)
	current_fill.add_theme_color_override("font_shadow_color", Color(Komet.ACCENT, 0.35))
	current_fill.add_theme_constant_override("shadow_outline_size", 18)
	current_fill.add_theme_constant_override("shadow_offset_y", 0)
	current.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	next_line.add_theme_color_override("font_color", Color("#CFE3E4", 0.82))
	for l in [current, current_fill]:
		l.add_theme_font_override("font", lyric)
	next_line.add_theme_font_override("font", Komet.text_font(800))
	for l in [current, current_fill, next_line]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(current)
	add_child(fill_clip)
	fill_clip.add_child(current_fill)
	add_child(next_line)
	score.text = tr("PLAY_SCORE_UNAVAILABLE")
	score.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	score.add_theme_font_override("font", Komet.title_font(850))
	score.add_theme_color_override("font_color", Komet.TEXT_FOCUS)
	add_child(score)
	score2.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	score2.add_theme_font_override("font", Komet.title_font(850))
	score2.visible = false
	add_child(score2)
	resized.connect(_layout)
	_layout()


func _big() -> int:
	return int(clampf(size.y * 0.088, 18.0, 100.0))


func _small() -> int:
	return int(clampf(size.y * 0.042, 12.0, 46.0))


# Without line times (Open Mic) the line says when the text comes instead of a placeholder lyric.
func _no_text() -> bool:
	return not sing_along.is_empty() and int(sing_along.get("lines", 0)) == 0


func show_frame(f: Dictionary) -> void:
	frame = f
	var line = f.get("line")
	var nxt = f.get("next_line")
	if _no_text():
		line = null
		nxt = null
	current.text = str(line["text"]).replace("~", "") if line else (tr("SING_ALONG_NO_TEXT") if _no_text() else String())
	_fit(current, _big())
	current_fill.text = current.text
	next_line.text = str(nxt["text"]).replace("~", "") if nxt else (tr("SING_ALONG_AFTER") if _no_text() else String())
	_fit(next_line, _small())
	current_fill.add_theme_font_size_override("font_size", current.get_theme_font_size("font_size"))
	var syllable = f.get("syllable")
	var font := current.get_theme_font("font")
	var font_size := current.get_theme_font_size("font_size")
	var total := font.get_string_size(current.text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
	var filled := font.get_string_size(str(f.get("sung_prefix", "")).replace("~", ""), HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
	if syllable:
		var prefix: String = str(syllable.get("prefix", "")).replace("~", "")
		filled = font.get_string_size(prefix, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
		filled += font.get_string_size(str(syllable["text"]).replace("~", ""), HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x * float(f.get("sung_fraction", 0.0))
	fill_clip.size.x = clampf((size.x - total) / 2.0 + filled, 0.0, size.x) if line else 0.0
	_blind(f)
	queue_redraw()


# Blind: the text of a line stays only while it is the first line of a part; the next line is shown
# only when it starts a part (it is what the singers get to read before the text goes).
func _blind(f: Dictionary) -> void:
	var seen := 1.0
	var upcoming := 1.0
	if party_round.get("type") == "blind":
		var line = f.get("line")
		var nxt = f.get("next_line")
		if line and not _part_starts(int(line["index"])):
			seen = clampf(1.0 - float(f.get("line_progress", 0.0)) * BLIND_FADE, 0.0, 1.0)
		if nxt and not _part_starts(int(nxt["index"])):
			upcoming = 0.0
	current.modulate.a = seen
	fill_clip.modulate.a = seen
	next_line.modulate.a = upcoming


func _part_starts(line_index: int) -> bool:
	for p in party_round.get("parts", []):
		if int(p["first_line"]) == line_index:
			return true
	return false


func _part_at(t: float) -> int:
	var at := 0
	var parts: Array = party_round.get("parts", [])
	for i in parts.size():
		if t >= float(parts[i]["start_s"]):
			at = i
	return at


# The strip between the lane and the lyrics: Staffel: who has the microphone, and for the last
# CUE_S seconds before a part ends who takes it next, counting down; Blind: its name; Medley: the
# excerpt number.
func _draw_round_banner(lane: Rect2) -> void:
	var type := str(party_round.get("type", ""))
	if type == "":
		return
	var t := float(frame.get("time_s", 0.0))
	var colour: Color = Komet.ACCENT
	var text := ""
	var cue := false
	if type == "staffel":
		var parts: Array = party_round.get("parts", [])
		var p := _part_at(t)
		var who: Dictionary = singer if p % 2 == 0 else partner
		var other: Dictionary = partner if p % 2 == 0 else singer
		colour = Komet.player(str(who.get("colour", "turquoise")))[0]
		text = tr("PARTY_STAFFEL_NOW") % str(who.get("label", ""))
		if p + 1 < parts.size():
			var left := float(parts[p + 1]["start_s"]) - t
			if left >= 0.0 and left <= CUE_S:
				colour = Komet.player(str(other.get("colour", "red")))[0]
				text = tr("PARTY_STAFFEL_NEXT") % [str(other.get("label", "")), ceili(left)]
				cue = true
	elif type == "blind":
		text = tr("PARTY_BLIND_BANNER")
	elif type == "medley":
		var segments: Array = party_round.get("segments", [])
		var at := 0
		for i in segments.size():
			if t >= float(segments[i][0]):
				at = i
		text = tr("PARTY_MEDLEY_BANNER") % [at + 1, segments.size()]
	if text == "":
		return
	var h := size.y
	var r := Rect2(size.x * 0.25, lane.end.y + h * 0.004, size.x * 0.5, h * 0.044)
	var pulse := 0.75 + 0.25 * sin(Time.get_ticks_msec() / 90.0) if cue else 1.0
	Komet.box(self, r, Color(colour, pulse), r.size.y * 0.5, 3.0, glow, Color(Komet.FILL, 0.92), 14.0)
	var font := Komet.title_font(820)
	var fs := Komet.fit_size(font, text, r.size.x - 40.0, int(r.size.y * 0.62), 12)
	Komet.draw(self, font, Vector2(r.position.x, r.get_center().y + fs * 0.36), text, HORIZONTAL_ALIGNMENT_CENTER, r.size.x, fs,
		Color.WHITE if cue else Komet.TEXT_FOCUS)


# Live pitch (DR-IF07 frame from the Rust core): drawn on the sing line, folded by whole octaves
# to the target note (under the sing line, else the next), as scoring judges it: voices sing in
# their own octave. The octave is held up to OCTAVE_HOLD off the target, so it does not flip.
func show_pitch(p: Dictionary) -> void:
	pitch = p
	queue_redraw()


func show_pitch2(p: Dictionary) -> void:
	pitch2 = p
	queue_redraw()


func clear() -> void:
	_blind({})
	frame = {}
	pitch = {}
	pitch2 = {}
	_trail.clear()
	_trail2.clear()
	_octaves = [0.0, 0.0]
	current.text = String()
	current_fill.text = String()
	next_line.text = String()
	queue_redraw()


# Points earned so far (live score); negative = not known.
func show_points(points: int) -> void:
	if not sing_along.is_empty():
		score.text = tr("PLAY_NO_SCORE")
		return
	score.text = tr("PLAY_SCORE") % Fmt.integer(points) if points >= 0 else tr("PLAY_SCORE_UNAVAILABLE")


# Points of the duet partner so far; shown under the first singer's points.
func show_points2(points: int) -> void:
	score2.text = tr("PLAY_SCORE") % Fmt.integer(points) if points >= 0 else tr("PLAY_SCORE_UNAVAILABLE")


func _layout() -> void:
	var h := size.y
	var big := _big()
	var small := _small()
	score.add_theme_font_size_override("font_size", int(clampf(h * 0.062, 16.0, 70.0)))
	score.position = Vector2(size.x * 0.5, h * 0.03)
	score.size = Vector2(size.x * 0.5 - size.x * 0.031, h * 0.08)
	score2.add_theme_font_size_override("font_size", int(clampf(h * 0.04, 12.0, 46.0)))
	score2.position = Vector2(size.x * 0.5, h * 0.09)
	score2.size = Vector2(size.x * 0.5 - size.x * 0.031, h * 0.05)
	for l in [current, current_fill]:
		l.add_theme_font_size_override("font_size", big)
		l.position = Vector2.ZERO
		l.size = Vector2(size.x, big * 1.45)
	var lyrics_top := h * (LANE_TOP + LANE_HEIGHT) + h * 0.05
	if not sing_along.is_empty():  # the lyric line sits in the middle of the empty lane
		lyrics_top = h * (LANE_TOP + LANE_HEIGHT * 0.5) - big * 0.9
	current.position = Vector2(0, lyrics_top)
	fill_clip.position = current.position
	fill_clip.size = Vector2(fill_clip.size.x, big * 1.45)
	next_line.add_theme_font_size_override("font_size", small)
	next_line.position = Vector2(0, lyrics_top + big * 1.4)
	next_line.size = Vector2(size.x, small * 1.5)


func _fit(label: Label, maximum: int) -> void:
	var font := label.get_theme_font("font")
	var n := maximum
	while n > 12 and font.get_string_size(label.text, HORIZONTAL_ALIGNMENT_LEFT, -1, n).x > size.x * 0.92:
		n -= 1
	label.add_theme_font_size_override("font_size", n)


func _lane() -> Rect2:
	var m := size.x * 0.031
	return Rect2(m, size.y * LANE_TOP, size.x - 2.0 * m, size.y * LANE_HEIGHT)


func _singer() -> Dictionary:
	var found: Dictionary = singers[0] if not singers.is_empty() else {"track": 0, "color": Komet.ACCENT, "light": Komet.SINGER_LIGHT, "shape": "star"}
	for candidate in singers:
		if candidate.get("track") == frame.get("voice", 0):
			found = candidate
	return found


func _draw() -> void:
	var w := size.x
	var h := size.y
	var mark := _singer()
	var col: Color = mark["color"]
	# progress over the full width
	var bar := maxf(6.0, h * 0.009)
	draw_rect(Rect2(0, 0, w, bar), Color(1, 1, 1, 0.13))
	if not frame.is_empty():
		var duration := float(frame.get("song_duration_s", 0.0))
		var progress := clampf(float(frame.get("time_s", 0.0)) / duration, 0.0, 1.0) if duration > 0.0 else 0.0
		if glow == Komet.Glow.FULL:
			draw_rect(Rect2(0, 0, w * progress, bar * 2.6), Color(Komet.ACCENT, 0.18))
		draw_rect(Rect2(0, 0, w * progress, bar), Komet.ACCENT)
	if song_title != "":
		# A long "Title · Artist" shrinks to the minimum size and wraps upward onto a second line.
		var tf := Komet.text_font(700)
		var big := int(clampf(h * 0.028, 12.0, 30.0))
		var fit := Komet.fit_lines(tf, song_title, w * 0.5, big, mini(big, TITLE_MIN_FONT), 2)
		var fs: int = fit["size"]
		var lh := tf.get_height(fs)
		var lines: PackedStringArray = fit["lines"]
		var y: float = h * 0.075 - (lines.size() - 1) * lh  # the last line keeps the baseline above the singer badge
		for line in lines:
			Komet.shadow_text(self, tf, Vector2(w * 0.031, y), line, fs, Color("#C9F5F3"), HORIZONTAL_ALIGNMENT_LEFT, w * 0.5)
			y += lh
	var lane := _lane()
	Komet.box(self, lane, Color(col, 0.95), minf(34.0, lane.size.y * 0.08), 3.0, glow, Color(0.016, 0.055, 0.078, 0.62), 26.0)
	if not sing_along.is_empty():
		return  # no notes, no pitch, no singer badge: the lyric lines are the whole song
	var row_h := lane.size.y / ROWS
	for k in range(2, ROWS, 3):
		var y := lane.position.y + k * row_h
		draw_line(Vector2(lane.position.x + 18.0, y), Vector2(lane.end.x - 18.0, y), Color(col, 0.07), 1.5)
	var sing_x := lane.position.x + lane.size.x * SING_X
	draw_line(Vector2(sing_x, lane.position.y + 14.0), Vector2(sing_x, lane.end.y - 14.0), Color(1, 1, 1, 0.22), 2.0)
	var shape: String = mark.get("shape", "star")
	if singer.is_empty():
		Komet.player_shape(self, shape, Vector2(lane.position.x + 36.0, lane.position.y + 34.0), 17.0, col, mark["light"])
	else:  # who is singing, between the title and the lane
		var badge := clampf(h * 0.044, 20.0, 60.0)
		Komet.singer(self, singer, Rect2(w * 0.031, h * 0.083, w * 0.4, badge), glow)
	_draw_round_banner(lane)
	if frame.is_empty():
		return
	var notes: Array = frame.get("notes", [])
	if not notes.is_empty():
		var lo := int(notes[0]["row"])
		var hi := lo
		for n in notes:
			lo = mini(lo, int(n["row"]))
			hi = maxi(hi, int(n["row"]))
		row_mid = (lo + hi) / 2.0
	_row_mid_anim = row_mid if absf(_row_mid_anim - row_mid) > 8.0 else lerpf(_row_mid_anim, row_mid, 0.08)
	var span := lane.end.x - 12.0 - sing_x
	draw_set_transform(Vector2.ZERO)
	for n in notes:
		var x0 := sing_x + float(n["x"]) * span
		var x1 := x0 + float(n["width"]) * span
		var sung_part := x0 < sing_x
		x0 = maxf(x0, sing_x)  # a note being sung is cut at the sing line
		x1 = minf(x1, lane.end.x - 10.0)
		if x1 <= x0:
			continue
		var y := _row_y(lane, row_h, float(n["row"])) - row_h * TUBE * 0.5
		var kind: String = n["kind"]
		var c := col
		var light: Color = mark["light"]
		if kind == "golden":
			c = Komet.GOLD
			light = Color("#FFF2A0")
		elif kind == "freestyle":
			c = Komet.FREESTYLE
			light = Color("#D0D0DA")
		elif kind == "rap":
			c = Komet.RAP
			light = Color("#DCC0FF")
		elif kind == "rap-golden":
			c = Komet.RAP_GOLD
			light = Color("#FFD9A0")
		var r := Rect2(x0, y, maxf(x1 - x0, row_h * TUBE), row_h * TUBE)
		_tube(r, c, light, bool(n["active"]) or sung_part, kind == "freestyle")
		if kind == "golden" or kind == "rap-golden":
			Komet.spark(self, Vector2(r.end.x - r.size.y * 0.5, r.get_center().y), r.size.y * 0.55, c, Color.WHITE, glow)
	if not partner.is_empty():  # the partner's star first: the first singer's stays on top
		var look: Array = Komet.player(str(partner.get("colour", "red")))
		_draw_pitch(sing_x, lane, row_h, notes, look[0], look[1], look[2], pitch2, _trail2, 1)
	_draw_pitch(sing_x, lane, row_h, notes, col, mark["light"], shape, pitch, _trail, 0)


# Centre line of a note row, kept inside the lane; notes and live pitch share it.
func _row_y(lane: Rect2, row_h: float, row: float) -> float:
	var inset := 8.0 + row_h * TUBE * 0.5
	return clampf(lane.get_center().y - (row - _row_mid_anim) * row_h, lane.position.y + inset, lane.end.y - inset)


# A note tube (UID-L3): dark fill and outline in the colour with its glow; lit from the colour to
# the lighter tone with a white-hot core while it is sung.
func _tube(r: Rect2, c: Color, light: Color, lit: bool, dashed: bool) -> void:
	var radius := r.size.y * 0.5
	if lit:
		Komet.box(self, r, c, radius, 2.5, glow, c, 18.0)
		var inner := r.grow(-r.size.y * 0.2)
		if inner.size.x > 2.0:
			Komet.box(self, inner, light, inner.size.y * 0.5, 0.0, Komet.Glow.REDUCED, light, 0.0)
			draw_line(Vector2(inner.position.x + inner.size.y * 0.5, inner.get_center().y),
				Vector2(inner.end.x - inner.size.y * 0.5, inner.get_center().y), Color(1, 1, 1, 0.9), maxf(2.0, r.size.y * 0.12), true)
	else:
		Komet.box(self, r, Color(c, 0.6 if dashed else 1.0), radius, 2.5, glow, Color(c.darkened(0.82), 0.85), 14.0)


# Row of the note under the sing line, else of the next one.
func _target_row(notes: Array) -> float:
	var target: Dictionary = notes[0]
	for n in notes:
		if float(n["x"]) < float(target["x"]):
			target = n
	# visible notes have not ended, so one that started (x <= 0) is under the sing line
	return float(target["row"])


func _draw_pitch(sing_x: float, lane: Rect2, row_h: float, notes: Array, col: Color, light: Color, shape: String,
		p: Dictionary, trail: Array, who: int) -> void:
	var t := float(frame.get("time_s", 0.0))
	while not trail.is_empty() and (t - trail[0][0] > TRAIL_S or trail[0][0] > t):
		trail.pop_front()
	var voiced: bool = not p.is_empty() and p.get("voiced", false) and p.get("midi") != null
	if voiced:
		var row := float(p["midi"]) - 60.0
		if not notes.is_empty():
			var off := row - _target_row(notes)
			if absf(off - _octaves[who]) > OCTAVE_HOLD:
				_octaves[who] = 12.0 * roundf(off / 12.0)
			row -= _octaves[who]
		var y := _row_y(lane, row_h, row)
		if trail.is_empty() or trail[-1][0] < t:
			trail.append([t, y])
	elif not trail.is_empty() and t - trail[-1][0] > 0.12:
		trail.clear()
	if trail.size() >= 2 and glow == Komet.Glow.FULL:
		var span := lane.size.x * 0.12
		for i in range(1, trail.size()):
			var a: Array = trail[i - 1]
			var b: Array = trail[i]
			var fa: float = 1.0 - (t - float(a[0])) / TRAIL_S
			var p0 := Vector2(sing_x - (t - a[0]) / TRAIL_S * span, a[1])
			var p1 := Vector2(sing_x - (t - b[0]) / TRAIL_S * span, b[1])
			draw_line(p0, p1, Color(col, 0.18 * fa), row_h * 1.1 * fa + 2.0, true)
			draw_line(p0, p1, Color(light, 0.8 * fa), 2.0 + 3.0 * fa, true)
	if not voiced or trail.is_empty():
		return
	var radius := row_h * (0.75 + 0.5 * float(p.get("confidence", 0.0)))
	var center := Vector2(sing_x, trail[-1][1])
	Komet.halo(self, center, radius * 2.6, col, glow)
	Komet.player_shape(self, shape, center, maxf(radius, 6.0), col, Color.WHITE)

