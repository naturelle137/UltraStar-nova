# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Result screen score card (UID-S4, Komet): the cover and title of the sung song, the points large
# in the singer's glow and the parts of the score as tiles (note points, line bonus, pitch hits).
# Presentation only: the score comes from the Rust core; every label is a catalogue id (DR-IF15).
extends Control

const KEY_POINTS := "RESULT_POINTS"
const DIFFICULTY_KEYS := {"easy": "DIFFICULTY_EASY", "normal": "DIFFICULTY_NORMAL", "hard": "DIFFICULTY_HARD"}
const KEY_NOTES := "RESULT_NOTES"
const KEY_LINES := "RESULT_LINES"
const KEY_PITCH := "RESULT_PITCH"
const KEY_MODE := "RESULT_MODE_CONTOUR"
const MODE_MIN_FONT := 14
const TEXT_MIN_FONT := 22  # px, the minimum of the Settings probe (KPI-09)
const MODE_BAND := 40.0  # the reduced-mode label under the tiles (ADR-0034): 32 px and a gap

const DUET_ROW := 68.0  # a duet has one row per singer: the second makes the card this much taller
var score := {}
var title := ""
var artist := ""
var cover: Texture2D
var glow := Komet.Glow.FULL
var singer := {}  # {label, colour, avatar}; empty without a player (Open Mic)
var partner := {}  # the second singer of a duet; empty without one
var partner_score := {}  # the duet partner's score; empty without one
var _shown := 0.0  # counts the points up when the screen opens


func show_state(s: Dictionary, song_title: String, song_artist: String, t: Texture2D, level: int, who := {}, who2 := {}, s2 := {}) -> void:
	if s != score:
		_shown = 0.0
	score = s
	title = song_title
	artist = song_artist
	cover = t
	glow = level
	singer = who
	partner = who2 if not s2.is_empty() else {}
	partner_score = s2 if not who2.is_empty() else {}
	queue_redraw()


func _process(delta: float) -> void:
	if not is_visible_in_tree() or score.is_empty():
		return
	var target := float(score.get("points", 0))
	if _shown < target:
		_shown = minf(target, _shown + maxf(target, 1.0) * delta / 1.2)
		queue_redraw()


# Font size of the reduced-mode label: the largest that fits its chip, never below MODE_MIN_FONT.
func mode_font_size() -> int:
	var mr: Rect2 = card_layout().mode
	return Komet.fit_size(Komet.text_font(700), tr(KEY_MODE), mr.size.x - 40.0, 22, MODE_MIN_FONT)


# A song the product prepared from plain audio is scored by its pitch contour: a reduced mode the
# player is told about, and its score is not ranked against note scores (ADR-0034).
func contour() -> bool:
	return str(score.get("mode", "notes")) == "contour"


func duet() -> bool:
	return not singer.is_empty() and not partner.is_empty()


# Where the caption, the large score (line boxes of the fonts) and the tiles go: stacked, so the
# score never covers its caption (#580). `points_y` is the baseline of the score.
func card_layout() -> Dictionary:
	var side := minf(220.0, size.y * 0.32)
	var cr := Rect2(44, 44, side, side)
	var x := cr.end.x + 36.0
	var room := size.x - x - 44.0
	# Title (up to three lines) and artist (up to two) shrink to TEXT_MIN_FONT and wrap; the caption
	# and everything below move down by what they need beyond one line each (KPI-09).
	var tf := Komet.title_font(850)
	var af := Komet.text_font(700)
	var tfit := Komet.fit_lines(tf, title, room, 64, TEXT_MIN_FONT, 3)
	var afit := Komet.fit_lines(af, artist, room, 34, TEXT_MIN_FONT, 2)
	var ts: int = tfit["size"]
	var asz: int = afit["size"]
	var title_y := []
	var y := 44.0 + 64.0
	for i in tfit["lines"].size():
		title_y.append(y)
		y += tf.get_height(ts)
	var last: float = title_y.back() if not title_y.is_empty() else 44.0 + 64.0
	y = maxf(44.0 + 112.0, last + tf.get_descent(ts) + af.get_ascent(asz) + 6.0)
	var artist_y := []
	for i in afit["lines"].size():
		artist_y.append(y)
		y += af.get_height(asz)
	last = artist_y.back() if not artist_y.is_empty() else 44.0 + 112.0
	var cf := Komet.text_font(700)
	var cap_y := maxf(44.0 + 160.0, last + af.get_descent(asz) + cf.get_ascent(30) + 10.0)
	var caption := Rect2(x, cap_y - cf.get_ascent(30), room, cf.get_ascent(30) + cf.get_descent(30))
	var pf := Komet.title_font(900)
	var points_y := caption.end.y + pf.get_ascent(132)
	var points := Rect2(x - 6.0, points_y - pf.get_ascent(132), room, pf.get_ascent(132) + pf.get_descent(132))
	var ty := maxf(cr.end.y + 56.0, points.end.y + 12.0)
	var band := MODE_BAND if contour() else 0.0
	var below := 44.0 if singer.is_empty() else 126.0 + (DUET_ROW if duet() else 0.0)
	var th := minf(150.0, size.y - ty - band - below)  # the singers follow
	return {"cover": cr, "caption": caption, "points": points, "points_y": points_y, "title": tfit, "title_y": title_y,
		"artist": afit, "artist_y": artist_y,
		"tiles": Rect2(44, ty, size.x - 88.0, th), "mode": Rect2(44, ty + th + 8.0, size.x - 88.0, MODE_BAND - 8.0),
		"singer": Rect2(44, ty + th + 22.0 + band, size.x - 88.0, 60.0)}


func _draw() -> void:
	if score.is_empty():
		return
	var w := size.x
	var panel := Rect2(0, 0, w, size.y)
	var own: Color = Komet.ACCENT if singer.is_empty() else Komet.player(str(singer["colour"]))[0]
	Komet.box(self, panel, Color(Komet.ACCENT, 0.9), 40.0, 3.0, glow, Komet.PANEL, 26.0)
	var at := card_layout()
	var cr: Rect2 = at.cover
	CoverView.paint(self, cr, cover)
	var tf := Komet.title_font(850)
	var x: float = at.caption.position.x
	var room: float = at.caption.size.x
	for i in at.title.lines.size():
		Komet.shadow_text(self, tf, Vector2(x, at.title_y[i]), at.title.lines[i], at.title.size, Komet.TEXT_FOCUS, HORIZONTAL_ALIGNMENT_LEFT, room)
	for i in at.artist.lines.size():
		Komet.draw(self, Komet.text_font(700), Vector2(x, at.artist_y[i]), at.artist.lines[i], HORIZONTAL_ALIGNMENT_LEFT, room, at.artist.size,
			Komet.ACCENT_SOFT)
	var cf := Komet.text_font(700)
	Komet.draw(self, cf, Vector2(x, at.caption.position.y + cf.get_ascent(30)), tr(KEY_POINTS) + " · " + _difficulty(score.get("difficulty", "normal")), HORIZONTAL_ALIGNMENT_LEFT, room, 30, Komet.TEXT_DIM)
	var pts := Fmt.integer(int(round(_shown)))
	Komet.glow_text(self, Komet.title_font(900), Vector2(at.points.position.x, at.points_y), pts, 132,
		Komet.TEXT_FOCUS if singer.is_empty() else own, own, glow)
	var tiles := [[KEY_NOTES, Fmt.integer(int(score.get("note_points", 0)))], [KEY_LINES, Fmt.integer(int(score.get("line_bonus", 0)))],
		[KEY_PITCH, Fmt.percent(int(score.get("pitch_percent", 0)))]]
	var ty: float = at.tiles.position.y
	var gap := 22.0
	var tw := (w - 88.0 - gap * 2.0) / 3.0
	var th: float = at.tiles.size.y
	for i in tiles.size():
		var r := Rect2(44.0 + i * (tw + gap), ty, tw, th)
		Komet.box(self, r, Color(Komet.ACCENT, 0.35), 26.0, 2.0, Komet.Glow.REDUCED, Color(Komet.FILL, 0.8))
		var lf := Komet.text_font(700)
		var compact := th < 130.0  # the reduced-mode label takes room from the tiles: tighter inside
		Komet.draw(self, lf, Vector2(r.position.x + 24, r.position.y + (36 if compact else 44)), tr(tiles[i][0]), HORIZONTAL_ALIGNMENT_LEFT,
			r.size.x - 48, Komet.fit_size(lf, tr(tiles[i][0]), r.size.x - 48, 26 if compact else 28, 16), Komet.TEXT_DIM)
		Komet.glow_text(self, tf, Vector2(r.position.x + 24, r.end.y - (20 if compact else 28)), tiles[i][1],
			maxi(1, int(minf(64.0, th * (0.40 if compact else 0.45)))), Komet.ACCENT_LIGHT, Komet.ACCENT, glow)
	if contour():
		var mr: Rect2 = at.mode
		Komet.box(self, mr, Color(Komet.ACCENT, 0.5), mr.size.y * 0.5, 2.0, Komet.Glow.REDUCED, Color(Komet.FILL, 0.8))
		var mf := Komet.text_font(700)
		var room_m := mr.size.x - 40.0
		Komet.draw(self, mf, Vector2(mr.position.x + 20, mr.position.y + mr.size.y * 0.5 + 8.0), tr(KEY_MODE), HORIZONTAL_ALIGNMENT_CENTER,
			room_m, mode_font_size(), Komet.ACCENT_LIGHT)
	if duet():  # both singers with their points, one row each: half a row has no room for the name (#893)
		var row: Rect2 = at.singer
		for who in [[singer, score], [partner, partner_score]]:
			Komet.singer(self, who[0], row, glow,
				(tr("PLAY_SCORE") % Fmt.integer(int(who[1].get("points", 0)))) + " · " + _difficulty(who[1].get("difficulty", "normal")))
			row.position.y += DUET_ROW
	elif not singer.is_empty():
		Komet.singer(self, singer, at.singer, glow, _difficulty(score.get("difficulty", "normal")))

func _difficulty(id) -> String:
	return tr(DIFFICULTY_KEYS.get(str(id), "DIFFICULTY_NORMAL"))
