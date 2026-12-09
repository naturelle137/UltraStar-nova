# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Cover images of the visible songs (UID-S3): read, decoded and scaled on worker threads, turned
# into textures on the main thread. Anything that cannot be read or decoded stays without a
# texture, so the views draw the placeholder; a failed file is not tried again until clear().
class_name CoverCache
extends RefCounted

const MAX_BYTES := 16 << 20  # as usn-library offers covers
const MAX_SIDE := 512  # the large cover (440 design px) stays sharp up to 1440p, near-sharp at 2160p
const KEEP := 48  # textures kept, least recently wanted leave first
const TASKS := 2  # decodes in flight

var _textures := {}  # path -> Texture2D, null when it failed; oldest wanted first
var _tasks := {}  # path -> worker task id
var _images := {}  # path -> Image or null, written by the workers
var _mutex := Mutex.new()


# Once per frame with the covers on screen, the most urgent first.
func update(wanted: PackedStringArray) -> void:
	for path in _tasks.keys():
		if not WorkerThreadPool.is_task_completed(_tasks[path]):
			continue
		var image: Image = _take(path)
		_textures[path] = ImageTexture.create_from_image(image) if image != null else null
	for path in wanted:
		if _textures.has(path):
			var t = _textures[path]
			_textures.erase(path)
			_textures[path] = t
		elif not _tasks.has(path) and _tasks.size() < TASKS:
			_tasks[path] = WorkerThreadPool.add_task(_load.bind(path))
	for path in _textures.keys():
		if _textures.size() <= KEEP:
			break
		if not wanted.has(path):
			_textures.erase(path)


func texture(path: String) -> Texture2D:
	return _textures.get(path)


# True once the file was tried, with or without success.
func settled(path: String) -> bool:
	return _textures.has(path)


func size() -> int:
	return _textures.size()


# Wait for the running decodes and forget everything.
func clear() -> void:
	for path in _tasks.keys():
		_take(path)
	_textures.clear()


func _take(path: String) -> Image:
	WorkerThreadPool.wait_for_task_completion(_tasks[path])
	_tasks.erase(path)
	_mutex.lock()
	var image: Image = _images.get(path)
	_images.erase(path)
	_mutex.unlock()
	return image


func _load(path: String) -> void:
	var image := decode(path)
	_mutex.lock()
	_images[path] = image
	_mutex.unlock()


# PNG, JPEG, WebP or BMP by content (file names often lie); null for everything else.
static func decode(path: String) -> Image:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() > MAX_BYTES:
		return null
	var data := file.get_buffer(file.get_length())
	if data.size() < 12:
		return null
	var image := Image.new()
	var error := ERR_FILE_UNRECOGNIZED
	if data.slice(0, 4).hex_encode() == "89504e47":  # PNG
		error = image.load_png_from_buffer(data)
	elif data.slice(0, 3).hex_encode() == "ffd8ff":  # JPEG
		error = image.load_jpg_from_buffer(data)
	elif data.slice(0, 4).hex_encode() == "52494646" and data.slice(8, 12).hex_encode() == "57454250":  # RIFF, WEBP
		error = image.load_webp_from_buffer(data)
	elif data.slice(0, 2).hex_encode() == "424d":  # BM
		error = image.load_bmp_from_buffer(data)
	if error != OK or image.is_empty():
		return null
	var scale := float(MAX_SIDE) / maxi(image.get_width(), image.get_height())
	if scale < 1.0:
		image.resize(maxi(roundi(image.get_width() * scale), 1), maxi(roundi(image.get_height() * scale), 1), Image.INTERPOLATE_LANCZOS)
	image.generate_mipmaps()
	return image
