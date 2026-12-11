# SPDX-FileCopyrightText: 2021 Advanced Micro Devices, Inc.
# SPDX-License-Identifier: MIT
# AMD FidelityFX Super Resolution 1.0 (FSR 1), ported to Godot canvas shaders: EASU (edge adaptive
# spatial upsampling, 12 taps) and RCAS (robust contrast adaptive sharpening). Port of the
# algorithm in ffx_fsr1.h (https://github.com/GPUOpen-Effects/FidelityFX-FSR, FSR 1.0.2, MIT); taps are
# read with texelFetch instead of gathers, all math in fp32. Ported from HLSL/GLSL and modified,
# 2026-12, UltraStar nova contributors. Licence: docs/legal/third-party.md.
#
# Copyright (c) 2021 Advanced Micro Devices, Inc. All rights reserved.
# Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
# associated documentation files (the "Software"), to deal in the Software without restriction,
# including without limitation the rights to use, copy, modify, merge, publish, distribute,
# sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions: The above copyright notice and this
# permission notice shall be included in all copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT
# NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
# NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
# DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT
# OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
class_name Fsr1

const EASU := """
shader_type canvas_item;
uniform vec2 in_size;

// a macro: the TEXTURE built-in exists in fragment() only, never in a function
#define tap(p) texelFetch(TEXTURE, clamp((p), ivec2(0), ivec2(in_size) - 1), 0).rgb

float luma(vec3 c) { return c.b * 0.5 + (c.r * 0.5 + c.g); }

void set_f(inout vec2 dir, inout float len, float w, float la, float lb, float lc, float ld, float le) {
	float dir_x = ld - lb;
	float len_x = max(abs(ld - lc), abs(lc - lb));
	len_x = clamp(abs(dir_x) / max(len_x, 1e-5), 0.0, 1.0);
	dir.x += dir_x * w;
	len += len_x * len_x * w;
	float dir_y = le - la;
	float len_y = max(abs(le - lc), abs(lc - la));
	len_y = clamp(abs(dir_y) / max(len_y, 1e-5), 0.0, 1.0);
	dir.y += dir_y * w;
	len += len_y * len_y * w;
}

void tap_f(inout vec3 ac, inout float aw, vec2 off, vec2 dir, vec2 len, float lob, float clp, vec3 c) {
	vec2 v = vec2(off.x * dir.x + off.y * dir.y, off.x * (-dir.y) + off.y * dir.x) * len;
	float d2 = min(v.x * v.x + v.y * v.y, clp);
	float wb = (2.0 / 5.0) * d2 - 1.0;
	float wa = lob * d2 - 1.0;
	wb *= wb;
	wa *= wa;
	wb = (25.0 / 16.0) * wb - (25.0 / 16.0 - 1.0);
	float w = wb * wa;
	ac += c * w;
	aw += w;
}

void fragment() {
	vec2 pp = UV * in_size - 0.5;
	vec2 fp = floor(pp);
	pp -= fp;
	ivec2 i = ivec2(fp);
	//    b c
	//  e f g h
	//  i j k l
	//    n o
	vec3 b = tap(i + ivec2(0, -1)); vec3 c = tap(i + ivec2(1, -1));
	vec3 e = tap(i + ivec2(-1, 0)); vec3 f = tap(i); vec3 g = tap(i + ivec2(1, 0)); vec3 h = tap(i + ivec2(2, 0));
	vec3 ii = tap(i + ivec2(-1, 1)); vec3 j = tap(i + ivec2(0, 1)); vec3 k = tap(i + ivec2(1, 1)); vec3 l = tap(i + ivec2(2, 1));
	vec3 n = tap(i + ivec2(0, 2)); vec3 o = tap(i + ivec2(1, 2));
	float bl = luma(b), cl = luma(c), el = luma(e), fl = luma(f), gl = luma(g), hl = luma(h);
	float il = luma(ii), jl = luma(j), kl = luma(k), ll = luma(l), nl = luma(n), ol = luma(o);
	vec2 dir = vec2(0.0);
	float len = 0.0;
	set_f(dir, len, (1.0 - pp.x) * (1.0 - pp.y), bl, el, fl, gl, jl);
	set_f(dir, len, pp.x * (1.0 - pp.y), cl, fl, gl, hl, kl);
	set_f(dir, len, (1.0 - pp.x) * pp.y, fl, il, jl, kl, nl);
	set_f(dir, len, pp.x * pp.y, gl, jl, kl, ll, ol);
	vec2 dir2 = dir * dir;
	float dir_r = dir2.x + dir2.y;
	bool zro = dir_r < 1.0 / 32768.0;
	dir_r = zro ? 1.0 : inversesqrt(dir_r);
	dir.x = zro ? 1.0 : dir.x;
	dir *= dir_r;
	len = len * 0.5;
	len *= len;
	float stretch = (dir.x * dir.x + dir.y * dir.y) / max(abs(dir.x), abs(dir.y));
	vec2 len2 = vec2(1.0 + (stretch - 1.0) * len, 1.0 - 0.5 * len);
	float lob = 0.5 + ((1.0 / 4.0 - 0.04) - 0.5) * len;
	float clp = 1.0 / lob;
	vec3 mn4 = min(min(f, g), min(j, k));
	vec3 mx4 = max(max(f, g), max(j, k));
	vec3 ac = vec3(0.0);
	float aw = 0.0;
	tap_f(ac, aw, vec2(0.0, -1.0) - pp, dir, len2, lob, clp, b);
	tap_f(ac, aw, vec2(1.0, -1.0) - pp, dir, len2, lob, clp, c);
	tap_f(ac, aw, vec2(-1.0, 1.0) - pp, dir, len2, lob, clp, ii);
	tap_f(ac, aw, vec2(0.0, 1.0) - pp, dir, len2, lob, clp, j);
	tap_f(ac, aw, vec2(0.0, 0.0) - pp, dir, len2, lob, clp, f);
	tap_f(ac, aw, vec2(-1.0, 0.0) - pp, dir, len2, lob, clp, e);
	tap_f(ac, aw, vec2(1.0, 1.0) - pp, dir, len2, lob, clp, k);
	tap_f(ac, aw, vec2(2.0, 1.0) - pp, dir, len2, lob, clp, l);
	tap_f(ac, aw, vec2(2.0, 0.0) - pp, dir, len2, lob, clp, h);
	tap_f(ac, aw, vec2(1.0, 0.0) - pp, dir, len2, lob, clp, g);
	tap_f(ac, aw, vec2(1.0, 2.0) - pp, dir, len2, lob, clp, o);
	tap_f(ac, aw, vec2(0.0, 2.0) - pp, dir, len2, lob, clp, n);
	COLOR = vec4(min(mx4, max(mn4, ac / aw)), 1.0);
}
"""

const RCAS := """
shader_type canvas_item;
uniform vec2 in_size;
uniform float sharpness = 0.2;  // stops: 0 is the sharpest

// a macro: the TEXTURE built-in exists in fragment() only, never in a function
#define tap(p) texelFetch(TEXTURE, clamp((p), ivec2(0), ivec2(in_size) - 1), 0).rgb

void fragment() {
	ivec2 p = ivec2(floor(UV * in_size));
	//   b
	// d e f
	//   h
	vec3 b = tap(p + ivec2(0, -1));
	vec3 d = tap(p + ivec2(-1, 0));
	vec3 e = tap(p);
	vec3 f = tap(p + ivec2(1, 0));
	vec3 h = tap(p + ivec2(0, 1));
	vec3 mn4 = min(min(b, d), min(f, h));
	vec3 mx4 = max(max(b, d), max(f, h));
	vec3 hit_min = min(mn4, e) / max(4.0 * mx4, vec3(1e-5));
	vec3 hit_max = (1.0 - max(mx4, e)) / min(4.0 * mn4 - 4.0, vec3(-1e-5));
	vec3 lobe_rgb = max(-hit_min, hit_max);
	float lobe = max(-0.1875, min(max(lobe_rgb.r, max(lobe_rgb.g, lobe_rgb.b)), 0.0)) * exp2(-sharpness);
	float rcp_l = 1.0 / (4.0 * lobe + 1.0);
	COLOR = vec4((lobe * (b + d + h + f) + e) * rcp_l, 1.0);
}
"""

static func material(code: String) -> ShaderMaterial:
	var s := Shader.new()
	s.code = code
	var m := ShaderMaterial.new()
	m.shader = s
	return m
