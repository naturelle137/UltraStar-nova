// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Audio output driving the audio clock. Two drivers: the `null` driver (a real-time thread that
//! advances the clock without a device; for CI and headless runs, no audio is heard) and, with
//! feature `device`, a cpal output stream (the real device). The backend name is part of the
//! state query so a measurement can never silently use the wrong one.

#[cfg(feature = "device")]
use crate::cbtrace::{Kind, Record, Trace};
use crate::clock::AudioClock;
use crate::platform::monotonic_ns;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::thread::JoinHandle;
use std::time::Duration;

pub const RATE: u32 = 48_000;
const NULL_CHUNK: u64 = 480; // 10 ms
const TONE_HZ: f32 = 440.0;
const TONE_GAIN: f32 = 0.1;

/// Deterministic fixture signal (no corpus): a quiet 440 Hz sine.
pub struct Tone {
    phase: f32,
    step: f32,
}

impl Tone {
    pub fn new(rate: u32) -> Self {
        Self { phase: 0.0, step: TONE_HZ / rate as f32 }
    }

    /// Fill interleaved `channels`-channel output.
    pub fn fill(&mut self, out: &mut [f32], channels: usize) {
        for frame in out.chunks_mut(channels.max(1)) {
            let v = (self.phase * std::f32::consts::TAU).sin() * TONE_GAIN;
            self.phase = (self.phase + self.step).fract();
            frame.iter_mut().for_each(|s| *s = v);
        }
    }
}

/// A running driver; dropping it stops the output.
pub struct Driver {
    pub backend: &'static str,
    /// Output device description (empty for the null driver).
    pub device: String,
    stop: Arc<AtomicBool>,
    lost: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
    #[cfg(feature = "device")]
    _stream: Option<cpal::Stream>,
}

impl Driver {
    /// The output device is gone (unplugged): the clock no longer advances.
    pub fn lost(&self) -> bool {
        self.lost.load(Ordering::Relaxed)
    }
}

impl Drop for Driver {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        if let Some(t) = self.thread.take() {
            let _ = t.join();
        }
    }
}

/// Start the null driver: advances `clock` by 10 ms per 10 ms of monotonic time.
pub fn start_null(clock: Arc<AudioClock>) -> Driver {
    let stop = Arc::new(AtomicBool::new(false));
    let flag = Arc::clone(&stop);
    let thread = std::thread::spawn(move || {
        let period = Duration::from_nanos(NULL_CHUNK * 1_000_000_000 / u64::from(clock.rate()));
        let t0 = monotonic_ns();
        let mut n = 0u64;
        while !flag.load(Ordering::Relaxed) {
            n += 1;
            let due = t0 + period.as_nanos() as u64 * n;
            let now = monotonic_ns();
            if due > now {
                std::thread::sleep(Duration::from_nanos(due - now));
            } else if now - due > 2 * period.as_nanos() as u64 {
                clock.report_xrun();
            }
            if clock.paused() {
                clock.hold();
            } else {
                clock.advance(NULL_CHUNK, monotonic_ns());
            }
        }
    });
    Driver {
        backend: "null",
        device: String::new(),
        stop,
        lost: Arc::default(),
        thread: Some(thread),
        #[cfg(feature = "device")]
        _stream: None,
    }
}

/// A sound source the output pulls interleaved samples from: `(out, channels)`.
pub type Fill = Box<dyn FnMut(&mut [f32], usize) + Send>;

/// Pull `fill` in real time without a device (null driver of the song preview): 10 ms of stereo
/// per 10 ms of monotonic time. No clock: the song's audio clock is never touched.
pub fn start_fill_null(mut fill: Fill) -> Driver {
    let stop = Arc::new(AtomicBool::new(false));
    let flag = Arc::clone(&stop);
    let thread = std::thread::spawn(move || {
        let period = NULL_CHUNK * 1_000_000_000 / u64::from(RATE);
        let mut buf = vec![0.0f32; NULL_CHUNK as usize * 2];
        let t0 = monotonic_ns();
        let mut n = 0u64;
        while !flag.load(Ordering::Relaxed) {
            n += 1;
            let due = t0 + period * n;
            let now = monotonic_ns();
            if due > now {
                std::thread::sleep(Duration::from_nanos(due - now));
            }
            fill(&mut buf, 2);
        }
    });
    Driver {
        backend: "null",
        device: String::new(),
        stop,
        lost: Arc::default(),
        thread: Some(thread),
        #[cfg(feature = "device")]
        _stream: None,
    }
}

/// Open the output `pick` names (else the default) in f32 at [`RATE`]: device, its description,
/// its configuration and channel count.
#[cfg(feature = "device")]
fn open_output(pick: &crate::devices::Pick) -> Result<(cpal::Device, String, cpal::SupportedStreamConfig, usize), String> {
    use cpal::traits::{DeviceTrait, HostTrait};
    let host = cpal::default_host();
    let all = || Ok(host.output_devices().map_err(|e| e.to_string())?.collect());
    let dev = crate::devices::system::open(pick, all, host.default_output_device(), "output")?;
    let device = dev.description().map(|x| x.to_string()).unwrap_or_default();
    let cfg = dev.default_output_config().map_err(|e| e.to_string())?;
    if cfg.sample_format() != cpal::SampleFormat::F32 {
        return Err(format!("unsupported sample format {:?}", cfg.sample_format()));
    }
    if cfg.sample_rate() != RATE {
        return Err(format!("device rate {} != clock rate {RATE}", cfg.sample_rate()));
    }
    let channels = usize::from(cfg.channels());
    Ok((dev, device, cfg, channels))
}

/// Pull `fill` from an output device (feature `device`; song preview). Lost devices are
/// reported by [`Driver::lost`]; nothing else is counted.
#[cfg(feature = "device")]
pub fn start_fill_device(mut fill: Fill, pick: &crate::devices::Pick) -> Result<Driver, String> {
    use cpal::traits::{DeviceTrait, StreamTrait};
    let (dev, device, cfg, channels) = open_output(pick)?;
    let lost = Arc::new(AtomicBool::new(false));
    let gone = Arc::clone(&lost);
    let mut config = cfg.config();
    config.buffer_size = wanted_buffer(cfg.buffer_size());
    let stream = dev
        .build_output_stream(
            config,
            move |out: &mut [f32], _| fill(out, channels),
            move |e: cpal::Error| {
                if fault(&e) == Fault::Lost {
                    gone.store(true, Ordering::Relaxed);
                }
            },
            None,
        )
        .map_err(|e| e.to_string())?;
    stream.play().map_err(|e| e.to_string())?;
    Ok(Driver { backend: "cpal", device, stop: Arc::default(), lost, thread: None, _stream: Some(stream) })
}

/// Output devices of the audio system (feature `device`).
#[cfg(feature = "device")]
pub fn output_devices() -> Vec<crate::devices::Device> {
    use cpal::traits::HostTrait;
    let Ok(all) = cpal::default_host().output_devices() else { return Vec::new() };
    all.filter_map(|d| crate::devices::system::listable(&d)).collect()
}

/// Frames per callback requested from the audio server. The server default quantum (256 frames,
/// 5.3 ms) leaves so little slack that a small amount of other host load slips a buffer (#470);
/// 1024 frames (21 ms) gives each wakeup four times the scheduling margin. Clamped into the
/// supported range; the server default when the range is unknown.
// 256 frames (5.3 ms): short path for the player voice (#760); the NUC margin is not measured yet.
#[cfg(any(feature = "device", test))]
const WANTED_BUFFER: u32 = 256;

/// The buffer asked for: `USN_AUDIO_BUFFER` (64..=2048 frames, #798: 128 for the latency check on
/// the target system) else [`WANTED_BUFFER`]; a value outside the range is reported and ignored.
#[cfg(any(feature = "device", test))]
fn buffer_frames(setting: Option<&str>) -> u32 {
    let Some(text) = setting.filter(|t| !t.is_empty()) else { return WANTED_BUFFER };
    match text.parse() {
        Ok(frames @ 64..=2048) => frames,
        _ => {
            eprintln!("usn: USN_AUDIO_BUFFER={text} is not 64..=2048, using {WANTED_BUFFER}");
            WANTED_BUFFER
        }
    }
}

#[cfg(feature = "device")]
pub(crate) fn wanted_buffer(range: &cpal::SupportedBufferSize) -> cpal::BufferSize {
    match *range {
        cpal::SupportedBufferSize::Range { min, max } if min <= max => {
            cpal::BufferSize::Fixed(buffer_frames(std::env::var("USN_AUDIO_BUFFER").ok().as_deref()).clamp(min, max))
        }
        _ => cpal::BufferSize::Default,
    }
}

/// Silence the output stream runs before the song's first frame (40 ms), so the song starts on a
/// stream the audio graph already pulls: the first buffer of a stream that has just been linked
/// can be dropped by the graph under host load (#671), which would cut the song's first 5 ms.
#[cfg(feature = "device")]
const LEAD_FRAMES: u64 = RATE as u64 / 25;

/// Count down the silent lead-in of [`LEAD_FRAMES`]; true while the buffer of `frames` is part of it.
#[cfg(feature = "device")]
fn in_lead(left: &mut u64, frames: u64) -> bool {
    let silent = *left > 0;
    *left = left.saturating_sub(frames);
    silent
}

/// Longest the silent start waits for the capture stream, past [`LEAD_FRAMES`] included: 500 ms,
/// so a microphone that never settles cannot hold the song back.
#[cfg(feature = "device")]
const INPUT_WAIT_FRAMES: u64 = RATE as u64 / 2;

/// True while the buffer of `frames` still waits for the capture stream; `left` counts the bound
/// down and is used up once the wait is over, so a running song is never held again.
#[cfg(feature = "device")]
fn holds_for_input(pending: bool, left: &mut u64, frames: u64) -> bool {
    let hold = pending && *left > 0;
    *left = if hold { left.saturating_sub(frames) } else { 0 };
    hold
}

/// What a stream error of the audio system means for the product.
#[cfg(feature = "device")]
#[derive(Debug, PartialEq)]
pub(crate) enum Fault {
    /// The device is gone.
    Lost,
    /// Audio was disturbed: counted as an xrun.
    Xrun,
    /// No realtime scheduling (no rtkit): audio runs on, nothing was lost, so no xrun.
    NoRealtime,
}

#[cfg(feature = "device")]
pub(crate) fn fault(e: &cpal::Error) -> Fault {
    match e.kind() {
        cpal::ErrorKind::DeviceNotAvailable | cpal::ErrorKind::StreamInvalidated => Fault::Lost,
        cpal::ErrorKind::RealtimeDenied => {
            eprintln!("usn: {e}");
            Fault::NoRealtime
        }
        _ => Fault::Xrun,
    }
}

/// Start an output device (feature `device`). Plays the in-memory `song` (decoded before start,
/// the callback does no I/O) or the fixture tone without one, from the position of `clock`: a
/// clock that already ran continues the song on another device.
#[cfg(feature = "device")]
pub fn start_device(
    clock: Arc<AudioClock>,
    song: Option<crate::wav::Mix>,
    pick: &crate::devices::Pick,
) -> Result<Driver, String> {
    start_device_voice(clock, song, pick, Vec::new())
}

/// [`start_device`] with the player voices (#760, one per singing player) mixed into the song output.
#[cfg(feature = "device")]
pub fn start_device_voice(
    clock: Arc<AudioClock>,
    song: Option<crate::wav::Mix>,
    pick: &crate::devices::Pick,
    mut voices: Vec<crate::voice::Voice>,
) -> Result<Driver, String> {
    use cpal::traits::{DeviceTrait, StreamTrait};
    let mut song = song;
    let base_vocals = song.as_ref().map_or(0.0, |m| m.vocals_gain);
    let (dev, device, cfg, channels) = open_output(pick)?;
    let rate = cfg.sample_rate();
    let clock_rate = clock.rate();
    if rate != clock_rate {
        return Err(format!("device rate {rate} != clock rate {clock_rate}"));
    }
    if song.as_ref().is_some_and(|m| m.base.rate != rate || m.vocals.as_ref().is_some_and(|v| v.rate != rate)) {
        return Err(format!("song audio rate != device rate {rate}"));
    }
    let mut tone = Tone::new(rate);
    let mut pos = clock.read(monotonic_ns()).frames; // source frame, owned by the callback
    let mut last: Option<(u64, u64)> = None; // (callback ns, frames)
    let mut lead = LEAD_FRAMES;
    let mut input_wait = INPUT_WAIT_FRAMES;
    let c = Arc::clone(&clock);
    let cx = Arc::clone(&clock);
    let lost = Arc::new(AtomicBool::new(false));
    let gone = Arc::clone(&lost);
    let mut config = cfg.config();
    config.buffer_size = wanted_buffer(cfg.buffer_size());
    crate::platform::tolerate_realtime_budget();
    if let Some(mix) = &song {
        mix.warm(pos, crate::wav::Mix::WARM_FRAMES);
    }
    let trace = Trace::from_env();
    let (tr, tr_err) = (trace.clone(), trace.clone());
    let opening = monotonic_ns();
    let stream = dev
        .build_output_stream(
            config,
            move |out: &mut [f32], info: &cpal::OutputCallbackInfo| {
                let now = monotonic_ns();
                let cycle = crate::clock::cycle_ns(info.timestamp().callback.as_nanos(), now);
                let frames = (out.len() / channels) as u64;
                // both count down side by side: the wait is at least the lead-in
                let early = in_lead(&mut lead, frames);
                let silent = holds_for_input(c.awaits_input(), &mut input_wait, frames) || early;
                let done = |kind| {
                    if let Some(t) = &tr {
                        t.push(Record::now(kind, now, frames as u32, silent));
                    }
                };
                if silent || c.paused() {
                    // silence; neither the source position nor the clock moves
                    out.fill(0.0);
                    last = Some((now, frames));
                    c.hold();
                    done(Kind::Callback);
                    return;
                }
                // output latency (callback -> audible) for the display offset (#762)
                let p = info.timestamp().playback.duration_since(info.timestamp().callback);
                crate::voice::OUTPUT_LATENCY_NS.store(p.as_nanos() as u64, std::sync::atomic::Ordering::Relaxed);
                if let (Some(mix), Some(v)) = (song.as_mut(), voices.first()) {
                    mix.vocals_gain = base_vocals * v.orig_gain();
                }
                match &song {
                    Some(mix) => mix.fill(pos, out, channels),
                    None => tone.fill(out, channels),
                }
                for v in &mut voices {
                    v.process(pos as f64 / f64::from(rate), out, channels);
                }
                pos += frames;
                // A callback gap of more than 2.5x the previous buffer is counted as a stall.
                if let Some((t, f)) = last {
                    if now - t > f * 1_000_000_000 * 5 / (2 * u64::from(rate)) {
                        c.report_xrun();
                        done(Kind::Gap);
                    }
                }
                last = Some((now, frames));
                c.advance(frames, cycle);
                done(Kind::Callback);
            },
            move |e: cpal::Error| match fault(&e) {
                Fault::Lost => gone.store(true, Ordering::Relaxed),
                Fault::Xrun => {
                    cx.report_xrun();
                    if let Some(t) = &tr_err {
                        t.push(Record::now(Kind::Server, monotonic_ns(), 0, false));
                    }
                }
                Fault::NoRealtime => {}
            },
            None,
        )
        .map_err(|e| e.to_string())?;
    stream.play().map_err(|e| e.to_string())?;
    if let Some(t) = &trace {
        t.push(Record::now(Kind::Open, opening, 0, false));
    }
    Ok(Driver { backend: "cpal", device, stop: Arc::default(), lost, thread: None, _stream: Some(stream) })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tone_is_deterministic_and_bounded() {
        let (mut a, mut b) = (Tone::new(RATE), Tone::new(RATE));
        let (mut x, mut y) = (vec![0.0f32; 960], vec![0.0f32; 960]);
        a.fill(&mut x, 2);
        b.fill(&mut y, 2);
        assert_eq!(x, y);
        assert!(x.iter().all(|s| s.abs() <= TONE_GAIN + 1e-6));
        assert_eq!(x[0], x[1]); // channels carry the same sample
    }

    #[test]
    fn the_buffer_setting_takes_frames_in_range_only() {
        assert_eq!(buffer_frames(None), WANTED_BUFFER);
        assert_eq!(buffer_frames(Some("")), WANTED_BUFFER);
        assert_eq!(buffer_frames(Some("128")), 128);
        for bad in ["63", "4096", "-128", "128 frames"] {
            assert_eq!(buffer_frames(Some(bad)), WANTED_BUFFER, "{bad}");
        }
    }

    #[cfg(feature = "device")]
    #[test]
    fn refused_realtime_is_not_an_xrun_or_a_lost_device() {
        let f = |k: cpal::ErrorKind| fault(&k.into());
        assert_eq!(f(cpal::ErrorKind::RealtimeDenied), Fault::NoRealtime);
        assert_eq!(f(cpal::ErrorKind::Xrun), Fault::Xrun);
        assert_eq!(f(cpal::ErrorKind::DeviceNotAvailable), Fault::Lost);
        assert_eq!(f(cpal::ErrorKind::StreamInvalidated), Fault::Lost);
    }

    #[cfg(feature = "device")]
    #[test]
    fn lead_in_covers_the_first_buffers_only() {
        let mut left = 1_920;
        let silent: Vec<bool> = (0..5).map(|_| in_lead(&mut left, 1_024)).collect();
        assert_eq!(silent, [true, true, false, false, false]);
        let mut none = 0;
        assert!(!in_lead(&mut none, 256));
    }

    #[cfg(feature = "device")]
    #[test]
    fn the_start_waits_for_the_capture_stream_but_not_for_ever() {
        // settled after three buffers: held for three, never again afterwards
        let mut left = INPUT_WAIT_FRAMES;
        let held: Vec<bool> = [true, true, true, false, true].iter().map(|p| holds_for_input(*p, &mut left, 256)).collect();
        assert_eq!(held, [true, true, true, false, false]);
        // never settles: bounded
        let mut left = INPUT_WAIT_FRAMES;
        let buffers = (0..1000).take_while(|_| holds_for_input(true, &mut left, 256)).count() as u64;
        assert_eq!(buffers, INPUT_WAIT_FRAMES.div_ceil(256));
        // nothing to wait for
        let mut left = INPUT_WAIT_FRAMES;
        assert!(!holds_for_input(false, &mut left, 256));
    }

    #[test]
    fn null_driver_advances_clock_in_real_time() {
        let clock = Arc::new(AudioClock::new(RATE));
        let d = start_null(Arc::clone(&clock));
        std::thread::sleep(Duration::from_millis(300));
        drop(d);
        let f = clock.read(monotonic_ns()).frames;
        // ~300 ms = 14400 frames; generous bounds, this is a smoke test not a timing claim
        assert!((9_600..=19_200).contains(&f), "frames {f}");
    }
}
