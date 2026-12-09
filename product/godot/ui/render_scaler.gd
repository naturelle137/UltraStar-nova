# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Render scale of the UI (UID-F5). At 100 % the content draws straight into the window at its
# native resolution (the canvas_items stretch renders the 1920x1080 design space sharp up to
# 2160p). Above 100 % the content renders into a larger offscreen viewport and is resolved down
# (supersampling: smoother lines and glow). Below 100 % it renders smaller and FSR 1.0 brings it
# to the window: EASU upsamples, RCAS sharpens (Fsr1). Input stays with the scene script; only the
# drawing moves. Headless runs always draw at 100 %.
class_name RenderScaler
extends Node

const DOWNSAMPLE := """
shader_type canvas_item;
uniform vec2 in_size;
uniform vec2 out_size;
void fragment() {
	vec2 o = 0.25 / out_size;
	vec3 c = texture(TEXTURE, UV + vec2(-o.x, -o.y)).rgb + texture(TEXTURE, UV + vec2(o.x, -o.y)).rgb
		+ texture(TEXTURE, UV + vec2(-o.x, o.y)).rgb + texture(TEXTURE, UV + vec2(o.x, o.y)).rgb;
	COLOR = vec4(c * 0.25, 1.0);
}
"""

var host: Control  # the scene root: keeps the input, shows the result
var content: Control  # everything that is drawn
var percent := 100
var _low: SubViewport
var _full: SubViewport
var _easu_rect: TextureRect
var _out: TextureRect


func _init(scene_root: Control, drawn: Control) -> void:
	host = scene_root
	content = drawn


func apply(p: int) -> void:
	if DisplayServer.get_name() == "headless":
		p = 100
	percent = p
	if p == 100:
		_teardown()
		return
	_build()
	_resize()


func _ready() -> void:
	host.get_viewport().size_changed.connect(_resize)


func _teardown() -> void:
	if content.get_parent() != host:
		content.get_parent().remove_child(content)
		host.add_child(content)
		host.move_child(content, 0)
	for n in [_out, _full, _low]:
		if n != null:
			n.queue_free()
	_out = null
	_full = null
	_low = null
	_easu_rect = null


func _build() -> void:
	if _low == null:
		_low = SubViewport.new()
		_low.size_2d_override_stretch = true
		_low.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		_low.gui_disable_input = true
		host.add_child(_low)
		_out = TextureRect.new()
		_out.set_anchors_preset(Control.PRESET_FULL_RECT)
		_out.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_out.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		_out.stretch_mode = TextureRect.STRETCH_SCALE
		host.add_child(_out)
		host.move_child(_out, 0)
	if content.get_parent() != _low:
		content.get_parent().remove_child(content)
		_low.add_child(content)
	var upscale := percent < 100
	if upscale and _full == null:
		_full = SubViewport.new()
		_full.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		_full.gui_disable_input = true
		_easu_rect = TextureRect.new()
		_easu_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
		_easu_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		_easu_rect.stretch_mode = TextureRect.STRETCH_SCALE
		_easu_rect.texture = _low.get_texture()
		_easu_rect.material = Fsr1.material(Fsr1.EASU)
		_full.add_child(_easu_rect)
		host.add_child(_full)
	elif not upscale and _full != null:
		_full.queue_free()
		_full = null
		_easu_rect = null
	if upscale:
		_out.texture = _full.get_texture()
		_out.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		_out.material = Fsr1.material(Fsr1.RCAS)
	else:
		_out.texture = _low.get_texture()
		_out.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		_out.material = Fsr1.material(DOWNSAMPLE)


func _resize() -> void:
	if _low == null:
		return
	var window := Vector2(host.get_window().size)
	var logical := host.get_viewport_rect().size
	var low := (window * percent / 100.0).round()
	_low.size = Vector2i(maxi(int(low.x), 16), maxi(int(low.y), 16))
	_low.size_2d_override = Vector2i(logical)
	content.position = Vector2.ZERO
	content.size = logical
	(_out.material as ShaderMaterial).set_shader_parameter("in_size", Vector2(_full.size if _full != null else _low.size))
	(_out.material as ShaderMaterial).set_shader_parameter("out_size", window)
	if _full != null:
		_full.size = Vector2i(window)
		_easu_rect.size = window
		(_easu_rect.material as ShaderMaterial).set_shader_parameter("in_size", Vector2(_low.size))
