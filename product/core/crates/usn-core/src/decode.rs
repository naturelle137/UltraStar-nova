// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Song audio file -> [`Pcm`] at the device rate, whole song, before playback starts (DR-AP03):
//! MP3, FLAC, M4A (AAC-LC), Ogg Vorbis (the lossy stems of the store, #863) and WAV through Symphonia (DR-TE04), resampled by [`Resampler`].
//! Call it off the frame loop: it reads the disk and takes time in proportion to the song.
//!
//! Alignment: encoder delay and padding are cut as FFmpeg (and with it the games the note files
//! were written against) cuts them: MP3 from the LAME tag (Symphonia), M4A from the edit list,
//! else from `iTunSMPB` (read here; Symphonia 0.6 applies neither).
//!
//! Memory: only the result and a small window of the source are held. The result is bounded by
//! [`MAX_SECONDS`]; one second at 48 kHz stereo is 384,000 bytes.
//!
//! Truncation is found when the file states its length (WAV, FLAC, M4A, MP3 with LAME tag); an Ogg file
//! does not, so the writer of the stems checks their length against the song's ([`crate::stems`]).

use crate::wav::{Mix, Pcm};
use std::fs::File;
use std::io::{ErrorKind, Read, Seek, SeekFrom};
use std::path::Path;
use std::sync::Arc;
use symphonia::core::codecs::audio::AudioDecoderOptions;
use symphonia::core::errors::Error;
use symphonia::core::formats::probe::Hint;
use symphonia::core::formats::{FormatOptions, TrackType};
use symphonia::core::io::MediaSourceStream;
use symphonia::core::meta::MetadataOptions;

/// Longest song audio accepted; bounds the memory per song (15 min: 345.6 MB at 48 kHz stereo).
pub const MAX_SECONDS: u64 = 900;
const RATES: std::ops::RangeInclusive<u32> = 8_000..=192_000;
const UNSUPPORTED: &str = "audio-format-unsupported";
const TRUNCATED: &str = "audio-truncated";
/// Reason of a decode that [`load_each_while`] gave up.
pub const STOPPED: &str = "audio.decode-stopped";
const TOO_LONG: &str = "audio-too-long";
const UNREADABLE: &str = "audio-unreadable";
/// Peak of a stem that counts as silent: rounding noise of a 16-bit file.
const SILENT: f32 = 2.0 / 32768.0;

/// Decode `path` and resample it to `rate`. `Err` carries a catalogued code.
pub fn load(path: &Path, rate: u32) -> Result<Pcm, &'static str> {
    load_with_source_rate(path, rate).map(|(pcm, _)| pcm)
}

/// [`load`] that also names the rate of the file before resampling.
pub fn load_with_source_rate(path: &Path, rate: u32) -> Result<(Pcm, u32), &'static str> {
    // A decoder panic on a damaged file must not leave the loader thread without an answer.
    std::panic::catch_unwind(|| decode(path, rate, MAX_SECONDS)).unwrap_or(Err(TRUNCATED))
}

/// The audio of a song (PFS-44): its `instrumental` and `vocals` stems when both can be played
/// (the vocals at `vocals_gain` 0 until the caller sets the player's level), else `audio` as a
/// whole, with the event id that names why. Both stems are decoded at the same time. A silent
/// instrumental (a mono source split without the model) would play nothing at level 0.
pub fn load_song(audio: &Path, stems: [Option<&Path>; 2], rate: u32) -> Result<(Mix, Option<&'static str>), &'static str> {
    let why = match stems {
        [Some(i), Some(v)] if i.is_file() && v.is_file() => {
            let (i, v) = std::thread::scope(|s| {
                let v = s.spawn(|| load(v, rate));
                (load(i, rate), v.join().unwrap_or(Err(TRUNCATED)))
            });
            match (i, v) {
                (Ok(i), Ok(_)) if i.samples.iter().all(|s| s.abs() <= SILENT) => "audio.stems-silent-instrumental",
                (Ok(i), Ok(v)) => return Ok((Mix { base: Arc::new(i), vocals: Some(Arc::new(v)), vocals_gain: 0.0 }, None)),
                _ => "audio.stems-unreadable",
            }
        }
        [i, v] => match (i.is_some_and(Path::is_file), v.is_some_and(Path::is_file)) {
            (false, false) => "audio.stems-none",
            (false, true) => "audio.stems-no-instrumental",
            _ => "audio.stems-no-vocals",
        },
    };
    Ok((Mix::from(Arc::new(load(audio, rate)?)), Some(why)))
}

fn code(e: &Error) -> &'static str {
    match e {
        Error::Unsupported(_) => UNSUPPORTED,
        Error::IoError(e) if e.kind() != ErrorKind::UnexpectedEof => UNREADABLE,
        Error::LimitError(_) => UNSUPPORTED,
        _ => TRUNCATED,
    }
}

fn decode(path: &Path, rate: u32, max_s: u64) -> Result<(Pcm, u32), &'static str> {
    let mut samples = Vec::new();
    let (src, channels) = decode_with(path, rate, max_s, &|| true, &mut |out| samples.extend_from_slice(out))?;
    samples.shrink_to_fit();
    Ok((Pcm { rate, channels, samples }, src))
}

/// [`load`] that hands the output on piece by piece (interleaved, in order, never empty) instead
/// of keeping it; returns the rate of the file and its channel count.
pub fn load_each(path: &Path, rate: u32, emit: &mut dyn FnMut(&[f32])) -> Result<(u32, usize), &'static str> {
    load_each_while(path, rate, &|| true, emit)
}

/// [`load_each`] that gives up with [`STOPPED`] as soon as `keep_going` turns false (looked at once
/// per packet): background work ends when a song starts.
pub fn load_each_while(path: &Path, rate: u32, keep_going: &dyn Fn() -> bool, emit: &mut dyn FnMut(&[f32])) -> Result<(u32, usize), &'static str> {
    std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| decode_with(path, rate, MAX_SECONDS, keep_going, emit))).unwrap_or(Err(TRUNCATED))
}

/// What [`probe`] reports of a decodable file.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Probe {
    pub channels: usize,
    pub source_rate: u32,
    /// Frames at the requested rate.
    pub frames: u64,
}

/// Decode `path` to the end like [`load`] and report its shape, keeping no samples: for a check
/// during play, a whole song held in memory is a burst of page faults the audio thread feels.
pub fn probe(path: &Path, rate: u32) -> Result<Probe, &'static str> {
    let mut samples = 0u64;
    let (source_rate, channels) = load_each(path, rate, &mut |out| samples += out.len() as u64)?;
    Ok(Probe { channels, source_rate, frames: samples / channels.max(1) as u64 })
}

fn drain(r: &mut Resampler, emit: &mut dyn FnMut(&[f32]), emitted: &mut u64) {
    let out = r.take();
    if !out.is_empty() {
        *emitted += out.len() as u64;
        emit(&out);
    }
}

/// Decode `path`, resample it to `rate` and hand the interleaved output to `emit` piece by piece
/// (every piece non-empty, in order). Returns the rate of the file and its channel count.
fn decode_with(path: &Path, rate: u32, max_s: u64, keep_going: &dyn Fn() -> bool, emit: &mut dyn FnMut(&[f32])) -> Result<(u32, usize), &'static str> {
    let mut file = File::open(path).map_err(|_| UNREADABLE)?;
    if !file.metadata().is_ok_and(|m| m.is_file()) {
        return Err(UNREADABLE);
    }
    let mut magic = [0u8; 12];
    let n = file.read(&mut magic).map_err(|_| UNREADABLE)?;
    let mp4 = n >= 8 && &magic[4..8] == b"ftyp";
    let gap = if mp4 { mp4_gap(&mut file) } else { None };
    file.seek(SeekFrom::Start(0)).map_err(|_| UNREADABLE)?;

    let mut hint = Hint::new();
    if let Some(ext) = path.extension().and_then(|e| e.to_str()) {
        hint.with_extension(ext);
    }
    let mss = MediaSourceStream::new(Box::new(file), Default::default());
    // A file that starts like a supported container but cannot be opened is damaged (an M4A cut
    // before its index, for one); anything else is a format the product does not read.
    let known = mp4
        || (magic.starts_with(b"RIFF") && &magic[8..] == b"WAVE")
        || magic.starts_with(b"fLaC")
        || magic.starts_with(b"OggS")
        || magic.starts_with(b"ID3")
        || (magic[0] == 0xff && magic[1] & 0xe0 == 0xe0 && magic[1] & 0x06 != 0); // MPEG audio sync
    let mut format = symphonia::default::get_probe()
        .probe(&hint, mss, FormatOptions::default(), MetadataOptions::default())
        .map_err(|_| if known { TRUNCATED } else { UNSUPPORTED })?;
    let track = format.default_track(TrackType::Audio).ok_or(UNSUPPORTED)?;
    let (id, declared, delay) = (track.id, track.num_frames, track.delay);
    let params = track.codec_params.as_ref().and_then(|p| p.audio()).ok_or(UNSUPPORTED)?;
    // Trim only where the file states an encoder delay: without a LAME tag the MP3 reader
    // estimates the length from the bit rate, and trimming to an estimate would cut the song.
    let mut opts = AudioDecoderOptions::default();
    opts.gapless = delay.is_some();
    let mut decoder = symphonia::default::get_codecs().make_audio_decoder(params, &opts).map_err(|e| code(&e))?;
    // An MP3 length without a LAME tag may be such an estimate: no truncation verdict from it.
    let mp3 = decoder.codec_info().short_name == "mp3";
    let declared = declared.filter(|_| !mp3 || delay.is_some());

    let mut sink: Option<Sink> = None;
    let (mut chunk, mut decoded, mut emitted) = (Vec::<f32>::new(), 0u64, 0u64);

    let mut lead = 0u64; // frames of bad packets before the first good one
    loop {
        if !keep_going() {
            return Err(STOPPED);
        }
        let packet = match format.next_packet() {
            Ok(Some(p)) => p,
            Ok(None) => break,
            Err(Error::IoError(e)) if e.kind() == ErrorKind::UnexpectedEof => break, // judged below
            Err(e) => return Err(code(&e)),
        };
        if packet.track_id != id {
            continue;
        }
        match decoder.decode(&packet) {
            Ok(buf) => {
                let (src, ch) = (buf.spec().rate(), buf.spec().channels().count());
                chunk.resize(buf.samples_interleaved(), 0.0);
                buf.copy_to_slice_interleaved(&mut chunk);
                if chunk.is_empty() {
                    continue;
                }
                let s = match &mut sink {
                    Some(s) => s,
                    None => {
                        if !RATES.contains(&src) || !(1..=2).contains(&ch) {
                            return Err(UNSUPPORTED);
                        }
                        if declared.is_some_and(|d| d > max_s * u64::from(src)) {
                            return Err(TOO_LONG);
                        }
                        let s = sink.insert(Sink::new(src, rate, ch, gap, max_s));
                        s.silence(lead.min(u64::from(src)))?;
                        drain(&mut s.resampler, emit, &mut emitted);
                        s
                    }
                };
                if src != s.resampler.src || ch != s.resampler.channels {
                    return Err(UNSUPPORTED);
                }
                decoded += (chunk.len() / ch) as u64;
                s.push(&chunk)?;
                drain(&mut s.resampler, emit, &mut emitted);
            }
            // A bad packet becomes silence of its length, so everything after it stays in place.
            Err(Error::DecodeError(_)) => {
                match &mut sink {
                    Some(s) => {
                        s.silence(packet.dur.get().min(u64::from(s.resampler.src)))?;
                        drain(&mut s.resampler, emit, &mut emitted);
                    }
                    None => lead = lead.saturating_add(packet.dur.get()),
                }
            }
            Err(e) => return Err(code(&e)),
        }
    }
    let s = sink.ok_or(TRUNCATED)?;
    // Half a second of slack: encoders and taggers round the stated length.
    if declared.is_some_and(|d| d.saturating_sub(decoded) > u64::from(s.resampler.src) / 2) {
        return Err(TRUNCATED);
    }
    let (channels, src) = (s.resampler.channels, s.resampler.src);
    let rest = s.resampler.finish();
    if !rest.is_empty() {
        emitted += rest.len() as u64;
        emit(&rest);
    }
    if emitted == 0 {
        return Err(TRUNCATED);
    }
    Ok((src, channels))
}

/// Cuts the encoder delay and padding of an M4A from the decoded stream and feeds the resampler.
struct Sink {
    skip: u64,
    keep: u64,
    max_frames: u64,
    taken: u64,
    resampler: Resampler,
}

impl Sink {
    fn new(src: u32, dst: u32, channels: usize, gap: Option<Gap>, max_s: u64) -> Self {
        let at = |v: u64, scale: u32| (u128::from(v) * u128::from(src) / u128::from(scale.max(1))) as u64;
        let (skip, keep) = match gap {
            Some(g) => (at(g.skip, g.skip_scale), g.keep.map_or(u64::MAX, |(v, scale)| at(v, scale))),
            None => (0, u64::MAX),
        };
        Self { skip, keep, max_frames: max_s * u64::from(src), taken: 0, resampler: Resampler::new(src, dst, channels) }
    }

    fn silence(&mut self, frames: u64) -> Result<(), &'static str> {
        self.push(&vec![0.0; frames as usize * self.resampler.channels])
    }

    fn push(&mut self, interleaved: &[f32]) -> Result<(), &'static str> {
        let ch = self.resampler.channels;
        let frames = (interleaved.len() / ch) as u64;
        let from = self.skip.min(frames);
        self.skip -= from;
        let n = (frames - from).min(self.keep);
        self.keep -= n;
        self.taken += n;
        if self.taken > self.max_frames {
            return Err(TOO_LONG);
        }
        self.resampler.push(&interleaved[from as usize * ch..(from + n) as usize * ch]);
        Ok(())
    }
}

/// Dot product of equally long slices in eight independent sums, which the compiler runs as vector
/// operations (the order of the sums is fixed, so the result never depends on how the input was cut).
fn dot(w: &[f32], x: &[f32]) -> f32 {
    let (wc, xc) = (w.chunks_exact(8), x.chunks_exact(8));
    let tail: f32 = wc.remainder().iter().zip(xc.remainder()).map(|(a, b)| a * b).sum();
    let mut acc = [0.0f32; 8];
    for (a, b) in wc.zip(xc) {
        for i in 0..8 {
            acc[i] += a[i] * b[i];
        }
    }
    acc.iter().sum::<f32>() + tail
}

/// Streaming rational resampler: windowed-sinc polyphase filter (Blackman window, 16 zero
/// crossings per side, cut-off at 0.95 of the lower Nyquist). Output frame `n` is the source at
/// time `n / dst`: no delay is added.
pub struct Resampler {
    src: u32,
    channels: usize,
    /// Source step per output frame in `1 / up` source frames.
    down: u64,
    up: u64,
    /// Taps per side.
    half: usize,
    /// `up` phases of `2 * half` taps; empty when the rates are equal.
    table: Vec<f32>,
    /// Source window per channel (contiguous, so the filter taps run as vector operations); its first
    /// frame is source frame `base`.
    window: Vec<Vec<f32>>,
    base: i64,
    received: u64,
    next: u64,
    out: Vec<f32>,
}

impl Resampler {
    pub fn new(src: u32, dst: u32, channels: usize) -> Self {
        let (mut a, mut b) = (src, dst);
        while b != 0 {
            (a, b) = (b, a % b);
        }
        let (up, down) = (u64::from(dst / a), u64::from(src / a));
        let cut = 0.95 * (f64::from(dst) / f64::from(src)).min(1.0);
        let half = if up == down { 0 } else { (16.0 / cut).ceil() as usize };
        let mut table = Vec::with_capacity(if half == 0 { 0 } else { up as usize * 2 * half });
        for phase in 0..up {
            if half == 0 {
                break;
            }
            let frac = phase as f64 / up as f64;
            let start = table.len();
            let mut sum = 0.0;
            for k in 0..2 * half {
                // distance of source frame `i - half + 1 + k` from the output time `i + frac`
                let x = k as f64 + 1.0 - half as f64 - frac;
                let px = std::f64::consts::PI * cut * x;
                let sinc = if px.abs() < 1e-12 { 1.0 } else { px.sin() / px };
                let w = std::f64::consts::PI * x / half as f64;
                let v = sinc * (0.42 + 0.5 * w.cos() + 0.08 * (2.0 * w).cos());
                sum += v;
                table.push(v as f32);
            }
            table[start..].iter_mut().for_each(|v| *v /= sum as f32); // unit gain at DC
        }
        let window = vec![vec![0.0; half]; channels];
        Self { src, channels, down, up, half, table, window, base: -(half as i64), received: 0, next: 0, out: Vec::new() }
    }

    pub fn push(&mut self, interleaved: &[f32]) {
        self.received += (interleaved.len() / self.channels) as u64;
        if self.half == 0 {
            self.out.extend_from_slice(interleaved);
            return;
        }
        for frame in interleaved.chunks_exact(self.channels) {
            for (w, s) in self.window.iter_mut().zip(frame) {
                w.push(*s);
            }
        }
        self.emit(u64::MAX);
    }

    fn emit(&mut self, end: u64) {
        let taps = 2 * self.half;
        let available = self.base + self.window[0].len() as i64;
        while self.next < end {
            let at = self.next * self.down;
            let (i, phase) = ((at / self.up) as i64, (at % self.up) as usize);
            let first = i - self.half as i64 + 1;
            if first + taps as i64 > available {
                break;
            }
            let from = (first - self.base) as usize;
            let weights = &self.table[phase * taps..(phase + 1) * taps];
            for w in &self.window {
                self.out.push(dot(weights, &w[from..from + taps]));
            }
            self.next += 1;
        }
        let needed = (self.next * self.down / self.up) as i64 - self.half as i64 + 1;
        let drop = (needed.min(available) - self.base).max(0);
        self.window.iter_mut().for_each(|w| {
            w.drain(..drop as usize);
        });
        self.base += drop;
    }

    /// The output produced so far and not taken yet (streaming use; [`Resampler::finish`] then
    /// returns the rest).
    pub fn take(&mut self) -> Vec<f32> {
        std::mem::take(&mut self.out)
    }

    /// The whole output: `ceil(received * dst / src)` frames.
    pub fn finish(mut self) -> Vec<f32> {
        if self.half != 0 {
            let end = (self.received * self.up).div_ceil(self.down);
            self.window.iter_mut().for_each(|w| w.resize(w.len() + self.half + 1, 0.0));
            self.emit(end);
        }
        self.out.shrink_to_fit();
        self.out
    }
}

/// Encoder delay (and, if stated, the length to keep) of an M4A, each with its time scale.
#[derive(Debug, Clone, Copy, PartialEq)]
struct Gap {
    skip: u64,
    skip_scale: u32,
    keep: Option<(u64, u32)>,
}

fn be(b: &[u8], i: usize, n: usize) -> Option<u64> {
    Some(b.get(i..i.checked_add(n)?)?.iter().fold(0, |v, x| v << 8 | u64::from(*x)))
}

/// The boxes directly inside `b`: (type, body).
fn boxes(b: &[u8]) -> impl Iterator<Item = (&[u8], &[u8])> {
    let mut i = 0usize;
    std::iter::from_fn(move || {
        let (mut size, kind) = (be(b, i, 4)?, b.get(i + 4..i + 8)?);
        let mut head = 8;
        if size == 1 {
            (size, head) = (be(b, i + 8, 8)?, 16);
        } else if size == 0 {
            size = (b.len() - i) as u64;
        }
        let end = i.checked_add(usize::try_from(size).ok()?)?;
        let body = b.get(i + head..end)?;
        i = end;
        Some((kind, body))
    })
}

fn child<'a>(b: &'a [u8], kind: &[u8]) -> Option<&'a [u8]> {
    boxes(b).find(|(k, _)| *k == kind).map(|(_, body)| body)
}

/// Time scale of an `mvhd` or `mdhd` body.
fn scale(b: &[u8]) -> Option<u32> {
    let at = if *b.first()? == 1 { 20 } else { 12 };
    be(b, at, 4).map(|v| v as u32).filter(|v| *v > 0)
}

/// Gap of the first audio track in a `moov` body: its edit list, else `iTunSMPB`.
fn moov_gap(moov: &[u8]) -> Option<Gap> {
    let movie = scale(child(moov, b"mvhd")?)?;
    let trak = boxes(moov).filter(|(k, _)| *k == b"trak").map(|(_, t)| t).find(|t| {
        child(t, b"mdia").and_then(|m| child(m, b"hdlr")).and_then(|h| h.get(8..12)) == Some(b"soun")
    })?;
    let media = scale(child(child(trak, b"mdia")?, b"mdhd")?)?;
    let edit = child(trak, b"edts").and_then(|e| child(e, b"elst")).and_then(|e| {
        let wide = if *e.first()? == 1 { 8 } else { 4 };
        (0..be(e, 4, 4)? as usize).map_while(|n| {
            let at = 8 + n * (2 * wide + 4);
            Some((be(e, at, wide)?, be(e, at + wide, wide)?))
        })
        // an empty edit has media time -1 (all bits set)
        .find(|(_, time)| *time >> (8 * wide - 1) == 0)
    });
    if let Some((duration, time)) = edit {
        return Some(Gap { skip: time, skip_scale: media, keep: (duration > 0).then_some((duration, movie)) });
    }
    // iTunSMPB: " 00000000 <delay> <padding> <length> ..." in hex, in frames of the media scale.
    let at = moov.windows(8).position(|w| w == b"iTunSMPB")?;
    let rest = &moov[at + 8..];
    let data = rest.windows(4).position(|w| w == b"data")?;
    let size = be(rest, data.checked_sub(4)?, 4)? as usize;
    let text = std::str::from_utf8(rest.get(data + 12..data - 4 + size)?).ok()?;
    let mut f = text.split_whitespace().skip(1).map(|v| u64::from_str_radix(v, 16).ok());
    let (skip, _padding, length) = (f.next()??, f.next()??, f.next()??);
    (skip < 16_384).then_some(Gap { skip, skip_scale: media, keep: (length > 0).then_some((length, media)) })
}

/// Find `moov` among the top-level boxes and read its gap. `None`: nothing to cut.
fn mp4_gap(file: &mut File) -> Option<Gap> {
    const MAX_MOOV: u64 = 32 << 20;
    let len = file.metadata().ok()?.len();
    let mut at = 0u64;
    while at + 8 <= len {
        let mut head = [0u8; 16];
        file.seek(SeekFrom::Start(at)).ok()?;
        file.read_exact(&mut head[..8]).ok()?;
        let (mut size, mut n) = (be(&head, 0, 4)?, 8u64);
        if size == 1 {
            file.read_exact(&mut head[8..]).ok()?;
            (size, n) = (be(&head, 8, 8)?, 16);
        } else if size == 0 {
            size = len - at;
        }
        if size < n {
            return None;
        }
        if &head[4..8] == b"moov" {
            if size > MAX_MOOV || at.checked_add(size)? > len {
                return None;
            }
            let mut body = vec![0; (size - n) as usize];
            file.seek(SeekFrom::Start(at + n)).ok()?;
            file.read_exact(&mut body).ok()?;
            return moov_gap(&body);
        }
        at = at.checked_add(size)?;
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::PathBuf;
    use std::process::Command;

    const OUT: u32 = 48_000;
    /// One device buffer of the null driver (10 ms), the duration tolerance.
    const BUFFER: u64 = 480;
    /// Start alignment tolerance: 1 ms.
    const ALIGN: i64 = 48;
    const SECONDS: u64 = 3;
    const CLICK_S: f64 = 1.0;

    /// (file extension, FFmpeg encoder arguments)
    const FORMATS: &[(&str, &[&str])] = &[
        ("mp3", &["-c:a", "libmp3lame", "-b:a", "192k"]),
        ("vbr.mp3", &["-c:a", "libmp3lame", "-q:a", "4"]),
        ("flac", &["-c:a", "flac"]),
        ("m4a", &["-c:a", "aac", "-b:a", "192k"]),
        ("ogg", &["-c:a", "libvorbis", "-q:a", "4"]),
        ("wav", &["-c:a", "pcm_s16le"]),
        ("24.wav", &["-c:a", "pcm_s24le"]),
        ("float.wav", &["-c:a", "pcm_f32le"]),
    ];

    fn dir(tag: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("usn-decode-{}-{tag}", std::process::id()));
        std::fs::create_dir_all(&d).unwrap();
        d
    }

    /// A quiet tone with one short click at `CLICK_S`, encoded by FFmpeg at test time (no media
    /// in the repository).
    fn fixture(dir: &Path, name: &str, rate: u32, channels: u16, seconds: u64, args: &[&str]) -> PathBuf {
        let frames = u64::from(rate) * seconds;
        let click = (CLICK_S * f64::from(rate)) as u64;
        let samples: Vec<i16> = (0..frames)
            .flat_map(|n| {
                let tone = (n as f64 / f64::from(rate) * 330.0 * std::f64::consts::TAU).sin() * 600.0;
                let v = if (click..click + u64::from(rate) / 2000).contains(&n) { 30_000 } else { tone as i16 };
                std::iter::repeat_n(v, usize::from(channels))
            })
            .collect();
        let src = dir.join(format!("{name}.src.wav"));
        std::fs::write(&src, crate::wav::encode(rate, channels, &samples)).unwrap();
        let out = dir.join(name);
        let status = Command::new("ffmpeg")
            .args(["-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i"])
            .arg(&src)
            .args(args)
            .arg(&out)
            .status()
            .expect("ffmpeg is required for the audio fixtures");
        assert!(status.success(), "ffmpeg failed for {name}");
        out
    }

    fn click_frame(p: &Pcm) -> i64 {
        let peak = p.samples.chunks(p.channels).enumerate().max_by(|a, b| a.1[0].abs().total_cmp(&b.1[0].abs()));
        let (at, v) = peak.unwrap();
        assert!(v[0].abs() > 0.3, "click lost: {}", v[0]);
        at as i64
    }

    #[test]
    fn every_format_and_rate_keeps_duration_and_start_alignment() {
        let d = dir("formats");
        for (ext, args) in FORMATS {
            for rate in [22_050, 44_100, 48_000, 96_000] {
                if ext.ends_with("mp3") && rate > 48_000 || *ext == "m4a" && rate > 96_000 {
                    continue; // not a rate of the format
                }
                let name = format!("{rate}.{ext}");
                let p = load(&fixture(&d, &name, rate, 2, SECONDS, args), OUT).unwrap_or_else(|e| panic!("{name}: {e}"));
                assert_eq!((p.rate, p.channels), (OUT, 2), "{name}");
                let want = SECONDS * u64::from(OUT);
                assert!(p.frames().abs_diff(want) <= BUFFER, "{name}: {} frames, want {want}", p.frames());
                // the click starts at CLICK_S and lasts 0.5 ms: its peak lies inside it
                let off = click_frame(&p) - (CLICK_S * f64::from(OUT)) as i64;
                assert!(off.abs() <= ALIGN, "{name}: click off by {off} frames");
            }
        }
        std::fs::remove_dir_all(d).unwrap();
    }

    /// An ID3v2.3 tag holding one embedded cover of `n` bytes, filled with false MPEG sync words.
    fn cover_tag(n: usize) -> Vec<u8> {
        let head = b"\0image/jpeg\0\x03\0"; // text encoding, MIME type, front cover, no description
        let body: Vec<u8> = head.iter().copied().chain([0xff, 0xfb, 0x90, 0x00].into_iter().cycle().take(n)).collect();
        let size = body.len() as u32 + 10; // tag size: the frame header and body
        let syncsafe = [21, 14, 7, 0].map(|s| (size >> s) as u8 & 0x7f);
        [&b"ID3\x03\0\0"[..], &syncsafe, b"APIC", &(body.len() as u32).to_be_bytes(), &[0, 0], &body].concat()
    }

    #[test]
    fn mp3_with_a_large_embedded_cover_keeps_duration_and_start_alignment() {
        let d = dir("cover");
        let args = ["-c:a", "libmp3lame", "-b:a", "192k", "-id3v2_version", "0"];
        let p = fixture(&d, "c.mp3", 44_100, 2, SECONDS, &args);
        let audio = std::fs::read(&p).unwrap();
        for n in [3 << 20, 24 << 20] {
            std::fs::write(&p, [cover_tag(n), audio.clone()].concat()).unwrap();
            let pcm = load(&p, OUT).unwrap_or_else(|e| panic!("{n} byte cover: {e}"));
            assert!(pcm.frames().abs_diff(SECONDS * u64::from(OUT)) <= BUFFER, "{n}: {} frames", pcm.frames());
            let off = click_frame(&pcm) - (CLICK_S * f64::from(OUT)) as i64;
            assert!(off.abs() <= ALIGN, "{n}: click off by {off} frames");
        }
        // cut inside the cover: damaged, not another format
        std::fs::write(&p, &cover_tag(3 << 20)[..2 << 20]).unwrap();
        assert_eq!(load(&p, OUT).map(|p| p.frames()), Err(TRUNCATED));
        std::fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn a_kept_stem_of_the_worker_decodes_stereo_at_its_rate() {
        // the worker keeps a stem as stereo FLAC at the source rate (PFS-43), here 44.1 kHz
        let d = dir("stem");
        let p = fixture(&d, "stem.flac", 44_100, 2, 2, &["-c:a", "flac"]);
        let pcm = load(&p, 44_100).unwrap();
        assert_eq!((pcm.channels, pcm.frames()), (2, 2 * 44_100));
        assert!(pcm.samples.iter().any(|s| s.abs() > 0.2));
        std::fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn probe_reports_what_load_keeps_without_keeping_it() {
        let d = dir("probe");
        for (name, rate, ch, args) in [("a.flac", 44_100, 2, &["-c:a", "flac"][..]), ("b.flac", 48_000, 1, &["-c:a", "flac"][..])] {
            let p = fixture(&d, name, rate, ch, 2, args);
            let (pcm, src) = load_with_source_rate(&p, OUT).unwrap();
            let got = probe(&p, OUT).unwrap();
            assert_eq!((got.channels, got.source_rate, got.frames), (pcm.channels, src, pcm.frames() as u64));
        }
        assert_eq!(probe(&d.join("missing.flac"), OUT), Err(UNREADABLE));
        std::fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn a_song_plays_from_both_stems_else_from_its_audio_with_a_named_fallback() {
        let d = dir("mix");
        let flac = ["-c:a", "flac"];
        let song = fixture(&d, "song.flac", OUT, 2, 3, &flac);
        let inst = fixture(&d, "inst.flac", OUT, 2, 2, &flac);
        let voc = fixture(&d, "voc.flac", OUT, 2, 1, &flac);
        let silent = d.join("silent.flac");
        let status = Command::new("ffmpeg")
            .args(["-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "2"])
            .args(flac)
            .arg(&silent)
            .status()
            .unwrap();
        assert!(status.success());
        let (broken, gone) = (d.join("broken.flac"), d.join("gone.flac"));
        std::fs::write(&broken, b"fLaC not really").unwrap();
        let secs = |m: &Mix| m.base.frames() / u64::from(OUT);
        let (m, why) = load_song(&song, [Some(&inst), Some(&voc)], OUT).unwrap();
        assert_eq!((secs(&m), m.vocals.as_ref().map(|v| v.frames()), why), (2, Some(u64::from(OUT)), None));
        for (stems, want) in [
            ([None, None], "audio.stems-none"),
            ([Some(&gone), Some(&gone)], "audio.stems-none"),
            ([None, Some(&voc)], "audio.stems-no-instrumental"),
            ([Some(&inst), None], "audio.stems-no-vocals"),
            ([Some(&inst), Some(&gone)], "audio.stems-no-vocals"),
            ([Some(&inst), Some(&broken)], "audio.stems-unreadable"),
            ([Some(&silent), Some(&voc)], "audio.stems-silent-instrumental"),
        ] {
            let (m, why) = load_song(&song, stems.map(|p| p.map(|p| p.as_path())), OUT).unwrap();
            assert_eq!((secs(&m), m.vocals.is_none(), why), (3, true, Some(want)), "{stems:?}");
        }
        assert_eq!(load_song(&gone, [None, None], OUT).map(|_| ()), Err(UNREADABLE));
        std::fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn mono_stays_mono_and_the_content_decides_not_the_extension() {
        let d = dir("mono");
        let p = fixture(&d, "mono.flac", 44_100, 1, 2, &["-c:a", "flac"]);
        let renamed = d.join("mono.mp3");
        std::fs::rename(p, &renamed).unwrap();
        let p = load(&renamed, OUT).unwrap();
        assert_eq!((p.channels, p.frames()), (1, 2 * u64::from(OUT)));
        std::fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn truncated_unsupported_and_missing_files_give_catalogued_codes() {
        let d = dir("bad");
        for (ext, args) in [
            ("mp3", &["-c:a", "libmp3lame"][..]),
            ("flac", &["-c:a", "flac"]),
            ("m4a", &["-c:a", "aac"]),
            ("fast.m4a", &["-c:a", "aac", "-movflags", "+faststart"]),
            ("wav", &["-c:a", "pcm_s16le"]),
        ] {
            let p = fixture(&d, &format!("t.{ext}"), 44_100, 2, 4, args);
            let whole = std::fs::read(&p).unwrap();
            std::fs::write(&p, &whole[..whole.len() / 2]).unwrap();
            assert_eq!(load(&p, OUT).map(|p| p.frames()), Err(TRUNCATED), "{ext}");
            for n in [0, 3, 12, 44, 200, 2000] {
                std::fs::write(&p, &whole[..n.min(whole.len())]).unwrap();
                let e = load(&p, OUT).map(|p| p.frames()).expect_err(ext);
                assert!([TRUNCATED, UNSUPPORTED].contains(&e), "{ext} cut to {n}: {e}");
            }
        }
        let text = d.join("notes.mp3");
        std::fs::write(&text, "not audio at all\n".repeat(200)).unwrap();
        assert_eq!(load(&text, OUT).unwrap_err(), UNSUPPORTED);
        let opus = fixture(&d, "t.opus", 48_000, 2, 1, &["-c:a", "libopus"]);
        assert_eq!(load(&opus, OUT).unwrap_err(), UNSUPPORTED);
        let surround = fixture(&d, "six.flac", 44_100, 6, 1, &["-c:a", "flac"]);
        assert_eq!(load(&surround, OUT).unwrap_err(), UNSUPPORTED);
        assert_eq!(load(&d.join("absent.mp3"), OUT).unwrap_err(), UNREADABLE);
        assert_eq!(load(&d, OUT).unwrap_err(), UNREADABLE);
        std::fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn a_song_longer_than_the_bound_is_refused() {
        let d = dir("long");
        for (name, args) in [("l.flac", &["-c:a", "flac"][..]), ("l.mp3", &["-c:a", "libmp3lame", "-write_xing", "0"])] {
            let p = fixture(&d, name, 8_000, 1, 3, args);
            assert_eq!(decode(&p, OUT, 2).unwrap_err(), TOO_LONG, "{name}");
            assert!(decode(&p, OUT, 4).is_ok(), "{name}");
        }
        std::fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn mp3_without_a_length_tag_plays_whole() {
        let d = dir("untagged");
        let p = fixture(&d, "v.mp3", 44_100, 2, 6, &["-c:a", "libmp3lame", "-q:a", "6", "-write_xing", "0"]);
        // untrimmed: encoder delay and padding stay, nothing of the song is cut
        let frames = load(&p, OUT).unwrap().frames();
        assert!((6 * u64::from(OUT)..6 * u64::from(OUT) + 4_000).contains(&frames), "{frames}");
        std::fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn m4a_without_an_edit_list_uses_itunsmpb() {
        let boxed = |kind: &[u8], body: &[u8]| [&(body.len() as u32 + 8).to_be_bytes()[..], kind, body].concat();
        let head = |scale: u32| [&[0u8; 12][..], &scale.to_be_bytes(), &[0; 8]].concat();
        let hdlr = [&[0u8; 8][..], b"soun", &[0; 12]].concat();
        let mdia = [boxed(b"mdhd", &head(44_100)), boxed(b"hdlr", &hdlr)].concat();
        let trak = boxed(b"mdia", &mdia);
        let text = b" 00000000 00000840 000001CA 00000000000ACDF6 00000000";
        let tag = [boxed(b"name", b"\0\0\0\0iTunSMPB"), boxed(b"data", &[&[0, 0, 0, 1, 0, 0, 0, 0][..], text].concat())].concat();
        let base = [boxed(b"mvhd", &head(1000)), boxed(b"trak", &trak)].concat();
        let moov = [base.clone(), boxed(b"udta", &boxed(b"----", &tag))].concat();
        assert_eq!(moov_gap(&moov), Some(Gap { skip: 2112, skip_scale: 44_100, keep: Some((0xACDF6, 44_100)) }));
        assert_eq!(moov_gap(&base), None);
        // the edit list wins; an empty edit before it is passed over
        let entry = |d: u32, t: i32| [&d.to_be_bytes()[..], &t.to_be_bytes(), &[0, 1, 0, 0]].concat();
        let elst = [&[0u8; 4][..], &2u32.to_be_bytes(), &entry(10, -1), &entry(5000, 1024)].concat();
        let trak = [boxed(b"edts", &boxed(b"elst", &elst)), trak].concat();
        let moov = [boxed(b"mvhd", &head(1000)), boxed(b"trak", &trak), boxed(b"udta", &boxed(b"----", &tag))].concat();
        assert_eq!(moov_gap(&moov), Some(Gap { skip: 1024, skip_scale: 44_100, keep: Some((5000, 1000)) }));
        for n in 0..moov.len() {
            let _ = moov_gap(&moov[..n]);
        }
    }

    #[test]
    fn resampler_keeps_length_level_and_time_and_ignores_the_chunking() {
        for (src, dst) in [(44_100u32, 48_000u32), (96_000, 48_000), (8_000, 48_000), (47_999, 48_000), (48_000, 48_000)] {
            let sine = |rate: u32, n: u64| (n as f64 / f64::from(rate) * 440.0 * std::f64::consts::TAU).sin() as f32 * 0.5;
            let input: Vec<f32> = (0..u64::from(src)).map(|n| sine(src, n)).collect();
            let run = |step: usize| {
                let mut r = Resampler::new(src, dst, 1);
                input.chunks(step).for_each(|c| r.push(c));
                r.finish()
            };
            let out = run(1152);
            assert_eq!(out.len(), dst as usize, "{src}");
            assert_eq!(out, run(7), "{src}: chunking");
            let err = (200..out.len() - 200).map(|n| (out[n] - sine(dst, n as u64)).abs()).fold(0.0f32, f32::max);
            assert!(err < 0.002, "{src}: error {err}");
        }
    }
}
