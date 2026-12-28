# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Measurement only (`--usn-frame-log=PATH`, usn.framecost, usn.lc2run): while a song plays, one
# record per drawn frame: the time since the frame before it, the time the core's tick took on the
# frame thread (`UsnApp.tick`, set by the scene script) and the render time of every viewport (the
# window, and the offscreen ones of the render scaler). Frames of the song list go to `songs`, each
# with its wall-clock time (`epoch_unix_s` + `t_ms`), so a harness can tell what ran beside them.
# Written as JSON when the game quits.
class_name FrameLog
extends Node

var tick_us := 0  # of the running frame
var _app: UsnApp
var _scaler: RenderScaler
var _path: String
var _last_us := 0
var _interval := PackedFloat64Array()  # ms
var _gpu := PackedFloat64Array()  # ms, sum over the viewports
var _cpu := PackedFloat64Array()  # ms, sum over the viewports
var _tick := PackedFloat64Array()  # ms
var _songs_last_us := 0
var _songs_epoch := 0  # whole Unix seconds; JSON would round full timestamps
var _songs := {"t_ms": [], "interval_ms": [], "gpu_ms": [], "cpu_ms": [], "tick_ms": []}
var _measured := {}  # viewport RID -> true once its render time is measured


func _init(app: UsnApp, scaler: RenderScaler, path: String) -> void:
	_app = app
	_scaler = scaler
	_path = path


func _ready() -> void:
	RenderingServer.frame_post_draw.connect(_frame)


func _frame() -> void:
	var now := Time.get_ticks_usec()
	var gpu := 0.0
	var cpu := 0.0
	for rid in _viewports():
		if not _measured.has(rid):
			RenderingServer.viewport_set_measure_render_time(rid, true)
			_measured[rid] = true
		gpu += RenderingServer.viewport_get_measured_render_time_gpu(rid)
		cpu += RenderingServer.viewport_get_measured_render_time_cpu(rid)
	if _app.playing() and _last_us > 0:
		_interval.append((now - _last_us) / 1000.0)
		_gpu.append(gpu)
		_cpu.append(cpu)
		_tick.append(tick_us / 1000.0)
	_last_us = now if _app.playing() else 0
	var listed := _app.screen() == "songs"
	if listed and _songs_last_us > 0:
		if _songs_epoch == 0:
			_songs_epoch = int(Time.get_unix_time_from_system())
		_songs["t_ms"].append(roundi((Time.get_unix_time_from_system() - _songs_epoch) * 1000.0))
		_songs["interval_ms"].append((now - _songs_last_us) / 1000.0)
		_songs["gpu_ms"].append(gpu)
		_songs["cpu_ms"].append(cpu)
		_songs["tick_ms"].append(tick_us / 1000.0)
	_songs_last_us = now if listed else 0


func _viewports() -> Array[RID]:
	var out: Array[RID] = [get_viewport().get_viewport_rid()]
	for v in [_scaler.low_viewport(), _scaler.full_viewport()]:
		if v != null:
			out.append(v.get_viewport_rid())
	return out


func _exit_tree() -> void:
	var f := FileAccess.open(_path, FileAccess.WRITE)
	if f == null:
		push_error("usn: cannot write the frame log")
		return
	var size := get_window().size
	f.store_string(JSON.stringify({
		"schema": "usn.framelog/0", "adapter": RenderingServer.get_video_adapter_name(),
		"width": size.x, "height": size.y, "refresh_hz": DisplayServer.screen_get_refresh_rate(),
		"render_scale": _scaler.percent, "interval_ms": _interval, "gpu_ms": _gpu, "cpu_ms": _cpu,
		"tick_ms": _tick, "songs": _songs.merged({"epoch_unix_s": _songs_epoch}),
	}))
