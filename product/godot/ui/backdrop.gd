# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Backdrop of every screen (UID-L1, UID-L2, UID-F3): near-black ground, a blurred image of the
# focused or sung song cover behind a scrim (on the song selection the focused song's preview video
# fades in over it, issue #614), turquoise light pools and a vignette (one shader),
# twinkling four-point sparks and, on the play screen, rounded equaliser blocks driven by the
# microphone level. Effects never drive timing (UID-F4); reduced glow (UID-F2) keeps the ground,
# scrim and cover and drops the light pools' motion, the sparks' halos and the equaliser.
class_name Backdrop
extends Control

const SPARKS := 46
const EQ_COLUMNS := 48
const FADE_S := 0.35
const BLUR_SIDE := 20  # the cover is shrunk to this many pixels and smoothly enlarged again
const VIDEO_BRIGHTNESS := 0.34  # the preview video under the scrim: list, chips and hints stay legible (UID-F3)
const STAGE_BRIGHTNESS := 0.46  # the play video full screen under the scrim: notes and lyrics stay legible (UID-F3)
const STAGE_FRAME_BRIGHTNESS := 0.7  # in its own frame the video needs less dimming
const STAGE_LYRICS_SCRIM := 0.5  # extra darkening from the lane's lower edge down, where the lyrics are
const STAGE_HEADER_SCRIM := 0.4  # darkening of the title and score strip above the lane
const STAGE_FRAME_WIDTH := 0.5  # width of the video's own frame (share of the screen), 16:9
const PRESETS := {  # light pool centre (uv), size, strength; second pool; cover strength; scrim
	"start": [Vector2(0.5, 0.42), Vector2(0.48, 0.5), 0.26, Vector2(0.2, 1.1), Vector2(0.62, 0.38), 0.16, 0.0],
	"menu": [Vector2(0.18, 0.3), Vector2(0.42, 0.6), 0.16, Vector2(0.8, 0.5), Vector2(0.5, 0.7), 0.12, 0.0],
	"songs": [Vector2(0.5, 0.36), Vector2(0.5, 0.42), 0.2, Vector2(0.5, 1.1), Vector2(0.7, 0.3), 0.12, 0.55],
	"play": [Vector2(0.5, 0.4), Vector2(0.6, 0.5), 0.08, Vector2(0.5, 1.05), Vector2(0.7, 0.28), 0.14, 0.42],
	"panel": [Vector2(0.5, 0.3), Vector2(0.55, 0.5), 0.14, Vector2(0.15, 1.1), Vector2(0.6, 0.35), 0.12, 0.3],
}

const SHADER := """
shader_type canvas_item;
render_mode blend_premul_alpha;
uniform vec4 accent : source_color = vec4(0.153, 0.878, 0.855, 1.0);
uniform vec2 a_pos = vec2(0.5, 0.42);
uniform vec2 a_size = vec2(0.48, 0.5);
uniform float a_strength = 0.24;
uniform vec2 b_pos = vec2(0.2, 1.1);
uniform vec2 b_size = vec2(0.62, 0.38);
uniform float b_strength = 0.16;
uniform float vignette = 0.55;
uniform float breathe = 1.0;
void fragment() {
	float t = 1.0 + breathe * 0.08 * sin(TIME * 0.7);
	float a = a_strength * t * pow(clamp(1.0 - length((UV - a_pos) / a_size), 0.0, 1.0), 1.6);
	float b = b_strength * pow(clamp(1.0 - length((UV - b_pos) / b_size), 0.0, 1.0), 1.4);
	vec2 d = (UV - 0.5) * vec2(1.0, 1.25);
	float v = vignette * smoothstep(0.3, 0.95, length(d));
	COLOR = vec4(accent.rgb * (a + b), v);
}
"""

var glow := Komet.Glow.FULL:
	set(v):
		glow = v
		_apply()
var preset := "start"
var eq_level := 0.0  # 0..1, smoothed microphone level for the equaliser (play screen)
var show_eq := false

var _light := ColorRect.new()
var _material := ShaderMaterial.new()
var _sparks := Control.new()
var _cover: Texture2D  # blurred
var _cover_old: Texture2D
var _cover_source: Texture2D
var _fade := 1.0
var _cover_strength := 0.0
var _scrim := 0.0
var _video := ImageTexture.new()
var _video_alpha := 0.0
var _stage := ImageTexture.new()  # the play screen's video (issue #821)
var _stage_alpha := 0.0
var _stage_mode := "full"
var _time := 0.0
var _seeds: Array[Vector3] = []
var _eq := PackedFloat32Array()


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var shader := Shader.new()
	shader.code = SHADER
	_material.shader = shader
	_light.material = _material
	_light.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_light.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_light)
	_sparks.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_sparks.set_anchors_preset(Control.PRESET_FULL_RECT)
	_sparks.draw.connect(_draw_sparks)
	add_child(_sparks)
	var rng := RandomNumberGenerator.new()
	rng.seed = 1729  # the same sky every start
	for i in SPARKS:
		_seeds.append(Vector3(rng.randf(), rng.randf(), rng.randf()))
	_eq.resize(EQ_COLUMNS)
	set_preset("start")


func set_preset(p: String) -> void:
	if p == preset and _material.get_shader_parameter("a_pos") != null:
		return
	preset = p
	var v: Array = PRESETS.get(p, PRESETS["panel"])
	_material.set_shader_parameter("a_pos", v[0])
	_material.set_shader_parameter("a_size", v[1])
	_material.set_shader_parameter("a_strength", v[2])
	_material.set_shader_parameter("b_pos", v[3])
	_material.set_shader_parameter("b_size", v[4])
	_material.set_shader_parameter("b_strength", v[5])
	_scrim = v[6]
	_apply()
	queue_redraw()


# The song cover to show blurred behind the screen; null shows none. Fades between covers.
func set_cover(t: Texture2D) -> void:
	if t == _cover_source:
		return
	_cover_source = t
	_cover_old = _cover if _fade > 0.5 else _cover_old
	_cover = _blurred(t) if t != null else null
	_fade = 0.0
	queue_redraw()


# A new frame of the preview video (RGB8); the texture is reused while the size stays.
func set_video_frame(img: Image) -> void:
	if _video.get_width() == img.get_width() and _video.get_height() == img.get_height():
		_video.update(img)
	else:
		_video.set_image(img)
	queue_redraw()


# Opacity of the preview video over the cover; 0 shows the cover only.
func set_video_alpha(a: float) -> void:
	if is_equal_approx(a, _video_alpha):
		return
	_video_alpha = a
	queue_redraw()


# A new frame of the play screen's video (RGB8); the texture is reused while the size stays.
func set_stage_frame(img: Image) -> void:
	if _stage.get_width() == img.get_width() and _stage.get_height() == img.get_height():
		_stage.update(img)
	else:
		_stage.set_image(img)
	queue_redraw()


# Opacity and placement ("full" behind everything, "frame" in its own frame) of the play video.
func set_stage(a: float, mode: String) -> void:
	if is_equal_approx(a, _stage_alpha) and mode == _stage_mode:
		return
	_stage_alpha = a
	_stage_mode = mode
	queue_redraw()


func _blurred(t: Texture2D) -> Texture2D:
	var img := t.get_image()
	if img == null or img.is_empty():
		return null
	img = img.duplicate()
	if img.is_compressed():
		img.decompress()
	img.convert(Image.FORMAT_RGB8)
	img.resize(BLUR_SIDE, BLUR_SIDE, Image.INTERPOLATE_LANCZOS)
	img.resize(BLUR_SIDE * 6, BLUR_SIDE * 6, Image.INTERPOLATE_CUBIC)
	return ImageTexture.create_from_image(img)


func _apply() -> void:
	if _material.shader == null:
		return
	_material.set_shader_parameter("breathe", 1.0 if glow == Komet.Glow.FULL else 0.0)
	_material.set_shader_parameter("vignette", 0.6 if _cover_strength > 0.0 or _scrim > 0.0 else 0.5)


func _process(delta: float) -> void:
	if not is_visible_in_tree():
		return
	_time += delta
	if _fade < 1.0:
		_fade = minf(1.0, _fade + delta / FADE_S)
		queue_redraw()
	if show_eq and glow == Komet.Glow.FULL:
		for i in EQ_COLUMNS:
			var wave := 0.5 + 0.5 * sin(_time * (1.3 + 0.07 * (i % 7)) + i * 0.9)
			var target := clampf(eq_level * (0.35 + 0.65 * wave) * (0.6 + 0.4 * sin(i * 0.37)), 0.0, 1.0)
			_eq[i] = lerpf(_eq[i], target, 0.18)
		queue_redraw()
	_sparks.queue_redraw()


func _draw() -> void:
	var r := Rect2(Vector2.ZERO, size)
	draw_rect(r, Komet.BACKGROUND)
	if _scrim > 0.0:
		_paint_cover(r, _cover_old, (1.0 - _fade) * _scrim)
		_paint_cover(r, _cover, _fade * _scrim)
		if _video_alpha > 0.01 and _video.get_width() > 0:
			_paint_cover(r, _video, _video_alpha, VIDEO_BRIGHTNESS)
	if preset == "play" and _stage_alpha > 0.01 and _stage.get_width() > 0:
		_draw_stage(r)
	if show_eq and glow == Komet.Glow.FULL:
		_draw_eq()


# The play video: full screen (cropped to keep its aspect) with a scrim that darkens the video and,
# stronger, the strip under the lane where the lyrics stand; or in a rounded frame of its own.
func _draw_stage(r: Rect2) -> void:
	if _stage_mode == "frame":
		var w := r.size.x * STAGE_FRAME_WIDTH
		var box := Rect2(Vector2((r.size.x - w) * 0.5, r.size.y * 0.135), Vector2(w, w * 9.0 / 16.0))
		var s := _stage.get_size()
		var k := maxf(box.size.x / s.x, box.size.y / s.y)
		var fit := s * k
		var at := box.position + (box.size - fit) * 0.5
		var vis := box.intersection(Rect2(at, fit))
		var src := Rect2((vis.position - at) / k, vis.size / k)
		draw_texture_rect_region(_stage, vis, src, Color(STAGE_FRAME_BRIGHTNESS, STAGE_FRAME_BRIGHTNESS, STAGE_FRAME_BRIGHTNESS, _stage_alpha))
		draw_rect(box, Color(Komet.ACCENT, 0.55 * _stage_alpha), false, 2.0)
		return
	_paint_cover(r, _stage, _stage_alpha, STAGE_BRIGHTNESS)
	_band(r, r.size.y * 0.6, r.size.y * 0.72, r.size.y, STAGE_LYRICS_SCRIM * _stage_alpha, false)
	_band(r, 0.0, 0.0, r.size.y * 0.14, STAGE_HEADER_SCRIM * _stage_alpha, true)


# A black band that fades in from `from_y` to full strength at `full_y` (or, `fade_out`, is full at
# `from_y` and gone at `to_y`), so the scrim has no visible edge.
func _band(r: Rect2, from_y: float, full_y: float, to_y: float, a: float, fade_out: bool) -> void:
	var clear := Color(0, 0, 0, 0)
	var dark := Color(0, 0, 0, a)
	if fade_out:
		draw_polygon(PackedVector2Array([Vector2(0, from_y), Vector2(r.size.x, from_y), Vector2(r.size.x, to_y), Vector2(0, to_y)]), PackedColorArray([dark, dark, clear, clear]))
	else:
		draw_polygon(PackedVector2Array([Vector2(0, from_y), Vector2(r.size.x, from_y), Vector2(r.size.x, full_y), Vector2(0, full_y)]), PackedColorArray([clear, clear, dark, dark]))
		draw_rect(Rect2(0, full_y, r.size.x, to_y - full_y), dark)


# The blurred cover (or the video) fills the screen (cropped to keep its aspect), dimmed.
func _paint_cover(r: Rect2, t: Texture2D, strength: float, brightness := 0.5) -> void:
	if t == null or strength <= 0.01:
		return
	var s := t.get_size()
	var k := maxf(r.size.x / s.x, r.size.y / s.y)
	var fit := s * k
	draw_texture_rect(t, Rect2(r.position + (r.size - fit) * 0.5, fit), false, Color(brightness, brightness, brightness, strength))


func _draw_eq() -> void:
	var w := size.x / EQ_COLUMNS
	var block := w * 0.62
	var rows := 9
	for i in EQ_COLUMNS:
		var lit := int(round(_eq[i] * rows))
		for j in lit:
			var y := size.y - (j + 1) * block * 1.18
			var c := Color(Komet.ACCENT, 0.10 + 0.05 * (rows - j) / rows)
			draw_rect(Rect2(i * w + (w - block) * 0.5, y, block, block), c)


func _draw_sparks() -> void:
	var full := glow == Komet.Glow.FULL
	for i in _seeds.size():
		var s := _seeds[i]
		var p := Vector2(s.x * size.x, fmod(s.y + _time * 0.004 * (0.3 + s.z), 1.0) * size.y)
		var twinkle := 0.5 + 0.5 * sin(_time * (0.8 + s.z * 1.6) + s.x * 40.0) if full else 0.7
		var radius := (2.0 + s.z * 5.0) * (0.75 + 0.35 * twinkle)
		var c := Color(Komet.ACCENT_LIGHT, 0.12 + 0.4 * twinkle * s.z)
		if s.z > 0.82:
			Komet.spark(_sparks, p, radius * 1.6, Color(Komet.ACCENT, c.a), Color(1, 1, 1, c.a), glow if full else Komet.Glow.REDUCED)
		else:
			_sparks.draw_circle(p, radius * 0.3, c)
