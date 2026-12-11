// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Safe wrapper of the C layer `csrc/usn_video.c`.

use std::ffi::{c_char, c_int, CString};
use std::path::Path;

#[repr(C)]
struct Raw {
    _private: [u8; 0],
}

extern "C" {
    fn usn_video_open(path: *const c_char, max_w: c_int, max_h: c_int, threads: c_int, out: *mut *mut Raw) -> c_int;
    fn usn_video_info(v: *const Raw, w: *mut c_int, h: *mut c_int, duration: *mut f64, fps: *mut f64);
    fn usn_video_seek(v: *mut Raw, t: f64) -> c_int;
    fn usn_video_next(v: *mut Raw, pts: *mut f64) -> c_int;
    fn usn_video_convert(v: *mut Raw, rgb: *mut u8, stride: c_int) -> c_int;
    fn usn_video_close(v: *mut Raw);
}

/// An open video stream of one file, decoded on the thread that owns it.
pub struct Decoder {
    raw: *mut Raw,
    pub width: u32,
    pub height: u32,
    pub fps: f64,
}

// The handle is used by one thread at a time (moved into the worker).
unsafe impl Send for Decoder {}

/// What [`Decoder::next`] found.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Next {
    /// A frame at this stream time (s); `None` when it carries no timestamp.
    Frame(Option<f64>),
    End,
}

impl Decoder {
    /// Open the best video stream of `path`, frames scaled to fit `max_w` x `max_h`.
    pub fn open(path: &Path, max_w: u32, max_h: u32, threads: u32) -> Result<Decoder, String> {
        let c = CString::new(path.as_os_str().as_encoded_bytes()).map_err(|_| "video-path".to_string())?;
        let mut raw = std::ptr::null_mut();
        // SAFETY: valid C string and out pointer; the C side owns nothing of ours.
        let r = unsafe { usn_video_open(c.as_ptr(), max_w as c_int, max_h as c_int, threads as c_int, &mut raw) };
        if r != 0 || raw.is_null() {
            return Err(format!("video-open ({r})"));
        }
        let (mut w, mut h, mut duration, mut fps) = (0, 0, 0.0, 0.0);
        // SAFETY: raw is a live handle.
        unsafe { usn_video_info(raw, &mut w, &mut h, &mut duration, &mut fps) };
        Ok(Decoder {
            raw,
            width: w as u32,
            height: h as u32,
            fps: if fps.is_finite() && fps > 0.0 { fps } else { 25.0 },
        })
    }

    /// Seek to the keyframe at or before `t` (s).
    pub fn seek(&mut self, t: f64) -> Result<(), String> {
        // SAFETY: live handle.
        let r = unsafe { usn_video_seek(self.raw, t.max(0.0)) };
        if r < 0 {
            return Err(format!("video-seek ({r})"));
        }
        Ok(())
    }

    /// Decode the next frame (kept inside until the next call).
    pub fn next(&mut self) -> Result<Next, String> {
        let mut pts = 0.0;
        // SAFETY: live handle, valid out pointer.
        match unsafe { usn_video_next(self.raw, &mut pts) } {
            1 => Ok(Next::Frame((pts >= 0.0).then_some(pts))),
            0 => Ok(Next::End),
            r => Err(format!("video-decode ({r})")),
        }
    }

    /// The last decoded frame as RGB24, `width * height * 3` bytes.
    pub fn convert(&mut self, rgb: &mut Vec<u8>) -> Result<(), String> {
        let stride = self.width as usize * 3;
        rgb.resize(stride * self.height as usize, 0);
        // SAFETY: the buffer holds height rows of stride bytes.
        if unsafe { usn_video_convert(self.raw, rgb.as_mut_ptr(), stride as c_int) } != 0 {
            return Err("video-convert".into());
        }
        Ok(())
    }
}

impl Drop for Decoder {
    fn drop(&mut self) {
        // SAFETY: closed exactly once.
        unsafe { usn_video_close(self.raw) };
    }
}
