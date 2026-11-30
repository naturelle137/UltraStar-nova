// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Duplex audio via cpal's native PipeWire host (output: decoded song; input: AT-02 virtual source),
//! xrun observability (ErrorKind::Xrun, callback-gap and discontinuity counters), live pitch thread.
use crate::pitch;
use cpal::traits::{DeviceTrait, HostTrait, StreamTrait};
use cpal::{BufferSize, ErrorKind, HostId, StreamConfig};
use std::sync::atomic::{AtomicU32, AtomicU64, Ordering::Relaxed};
use std::sync::{mpsc, Arc, Mutex};
use std::time::Instant;

pub const SR: u32 = 48_000;

#[derive(Default)]
pub struct Shared {
    pub go: std::sync::atomic::AtomicBool,
    pub played_frames: AtomicU64,
    pub f0_bits: AtomicU32, // 0 = unvoiced
    pub out_cb: AtomicU64,
    pub stalled: std::sync::atomic::AtomicBool,
    pub in_cb: AtomicU64,
    pub in_samples: AtomicU64,
    pub go_in_samples: AtomicU64, // capture sample count when play started
    pub xrun_events: AtomicU64,      // ErrorKind::Xrun from the backend
    pub other_errors: AtomicU64,
    pub out_gap_events: AtomicU64,   // inter-callback gap > 2x nominal period
    pub in_gap_events: AtomicU64,
    pub out_max_gap_us: AtomicU64,
    pub in_max_gap_us: AtomicU64,
    pub out_frames_per_cb_max: AtomicU64,
    pub in_frames_per_cb_max: AtomicU64,
    pub out_latency_us_last: AtomicU64, // playback - callback instant (backend-reported)
    pub in_latency_us_last: AtomicU64,  // callback - capture instant
    pub first_out_ns: AtomicU64,        // since `t0`, first output callback
    pub first_voiced_ns: AtomicU64,
    pub msgs: Mutex<Vec<String>>,
    pub frames: Mutex<Vec<(f64, f32)>>, // (capture time s since first in cb, f0 or 0)
}

pub struct Audio {
    pub shared: Arc<Shared>,
    pub info: Vec<String>,
    _out: cpal::Stream,
    _inp: cpal::Stream,
}

pub fn decode_wav(path: &str) -> Vec<f32> {
    use symphonia::core::{audio::sample::Sample, codecs::audio::AudioDecoderOptions,
        formats::{probe::Hint, FormatOptions, TrackType}, io::MediaSourceStream, meta::MetadataOptions};
    let f = std::fs::File::open(path).expect("song");
    let mss = MediaSourceStream::new(Box::new(f), Default::default());
    let mut format = symphonia::default::get_probe()
        .probe(&Hint::new(), mss, FormatOptions::default(), MetadataOptions::default())
        .expect("probe");
    let track = format.default_track(TrackType::Audio).unwrap();
    let id = track.id;
    let mut dec = symphonia::default::get_codecs()
        .make_audio_decoder(track.codec_params.as_ref().unwrap().audio().unwrap(), &AudioDecoderOptions::default())
        .expect("decoder");
    let (mut out, mut tmp) = (Vec::new(), Vec::<f32>::new());
    while let Some(pkt) = format.next_packet().expect("packet") {
        if pkt.track_id != id {
            continue;
        }
        let buf = dec.decode(&pkt).expect("decode");
        let ch = buf.spec().channels().count();
        tmp.resize(buf.samples_interleaved(), f32::MID);
        buf.copy_to_slice_interleaved(&mut tmp);
        out.extend(tmp.chunks(ch).map(|c| c.iter().sum::<f32>() / ch as f32));
    }
    out
}

fn err_cb(s: Arc<Shared>) -> impl FnMut(cpal::Error) + Send + 'static {
    move |e| {
        if e.kind() == ErrorKind::Xrun {
            s.xrun_events.fetch_add(1, Relaxed);
        } else {
            s.other_errors.fetch_add(1, Relaxed);
        }
        s.msgs.lock().unwrap().push(format!("{:?}: {e}", e.kind()));
    }
}

fn dev_name(d: &cpal::Device) -> String {
    d.description().map(|x| x.to_string()).unwrap_or_else(|_| "?".into())
}

/// `in_match`: substring of the capture device description to select (AT-02 virtual source).
pub fn start(song: Vec<f32>, quantum: u32, in_match: Option<&str>, stall_ms: u64) -> Result<Audio, String> {
    let host = cpal::host_from_id(HostId::PipeWire).map_err(|e| format!("PipeWire host: {e}"))?;
    let mut info = vec![format!("host: {}", host.id().name())];
    let out_dev = host.default_output_device().ok_or("no default output")?;
    let in_dev = match in_match {
        Some(m) => host
            .devices().map_err(|e| e.to_string())?
            .find(|d| dev_name(d).contains(m) && d.default_input_config().is_ok())
            .ok_or(format!("no input device matching {m}"))?,
        None => host.default_input_device().ok_or("no default input")?,
    };
    info.push(format!("output: {}", dev_name(&out_dev)));
    info.push(format!("input: {}", dev_name(&in_dev)));
    let bs = if quantum > 0 { BufferSize::Fixed(quantum) } else { BufferSize::Default };
    let out_cfg = StreamConfig { channels: 2, sample_rate: SR, buffer_size: bs };
    let in_cfg = StreamConfig { channels: 1, sample_rate: SR, buffer_size: bs };
    info.push(format!("requested quantum frames: {quantum} (0 = default)"));

    let shared = Arc::new(Shared::default());
    let t0 = Instant::now();

    // Output: song playback; silence after the end.
    let s = shared.clone();
    let mut pos = 0usize;
    let mut last = Instant::now();
    let out = out_dev
        .build_output_stream(
            out_cfg,
            move |data: &mut [f32], cbinfo: &cpal::OutputCallbackInfo| {
                let now = Instant::now();
                let n = (data.len() / 2) as u64;
                if s.out_cb.fetch_add(1, Relaxed) == 0 {
                    s.first_out_ns.store(t0.elapsed().as_nanos() as u64, Relaxed);
                } else {
                    let gap = now.duration_since(last).as_micros() as u64;
                    let nominal = n * 1_000_000 / SR as u64;
                    s.out_max_gap_us.fetch_max(gap, Relaxed);
                    if gap > 2 * nominal + 2_000 {
                        s.out_gap_events.fetch_add(1, Relaxed);
                    }
                }
                last = now;
                s.out_frames_per_cb_max.fetch_max(n, Relaxed);
                let ts = cbinfo.timestamp();
                { let d = ts.playback.duration_since(ts.callback);
                    s.out_latency_us_last.store(d.as_micros() as u64, Relaxed);
                }
                if stall_ms > 0 && s.played_frames.load(Relaxed) > SR as u64 && !s.stalled.swap(true, Relaxed) {
                    // known-answer xrun injection (DR-EX03 observability check): block the RT callback once
                    std::thread::sleep(std::time::Duration::from_millis(stall_ms));
                }
                if !s.go.load(Relaxed) {
                    data.fill(0.0);
                    return;
                }
                for fr in data.chunks_mut(2) {
                    let v = song.get(pos).copied().unwrap_or(0.0);
                    pos += 1;
                    fr[0] = v * 0.5;
                    fr[1] = v * 0.5;
                }
                s.played_frames.fetch_add(n, Relaxed);
            },
            err_cb(shared.clone()),
            None,
        )
        .map_err(|e| format!("build output: {e}"))?;

    // Input: capture -> pitch thread.
    let (tx, rx) = mpsc::channel::<Vec<f32>>();
    let s = shared.clone();
    let mut last_in = Instant::now();
    let mut first_in: Option<Instant> = None;
    let inp = in_dev
        .build_input_stream(
            in_cfg,
            move |data: &[f32], cbinfo: &cpal::InputCallbackInfo| {
                let now = Instant::now();
                first_in.get_or_insert(now);
                let n = data.len() as u64;
                if s.in_cb.fetch_add(1, Relaxed) > 0 {
                    let gap = now.duration_since(last_in).as_micros() as u64;
                    let nominal = n * 1_000_000 / SR as u64;
                    s.in_max_gap_us.fetch_max(gap, Relaxed);
                    if gap > 2 * nominal + 2_000 {
                        s.in_gap_events.fetch_add(1, Relaxed);
                    }
                }
                last_in = now;
                s.in_samples.fetch_add(n, Relaxed);
                s.in_frames_per_cb_max.fetch_max(n, Relaxed);
                let ts = cbinfo.timestamp();
                { let d = ts.callback.duration_since(ts.capture);
                    s.in_latency_us_last.store(d.as_micros() as u64, Relaxed);
                }
                let _ = tx.send(data.to_vec()); // allocation in the callback: spike shortcut (TD at product time)
            },
            err_cb(shared.clone()),
            None,
        )
        .map_err(|e| format!("build input: {e}"))?;

    let s = shared.clone();
    std::thread::spawn(move || {
        let mut buf: Vec<f32> = Vec::new();
        let mut hop_idx = 0u64;
        while let Ok(chunk) = rx.recv() {
            buf.extend(chunk);
            while buf.len() >= pitch::WINDOW {
                let f0 = pitch::estimate(&buf[..pitch::WINDOW], SR as f32).unwrap_or(0.0);
                s.f0_bits.store(f0.to_bits(), Relaxed);
                let t = (hop_idx * pitch::HOP as u64) as f64 / SR as f64;
                if f0 > 0.0 {
                    let _ = s.first_voiced_ns.compare_exchange(0, t0.elapsed().as_nanos() as u64, Relaxed, Relaxed);
                }
                s.frames.lock().unwrap().push((t, f0));
                buf.drain(..pitch::HOP);
                hop_idx += 1;
            }
        }
    });

    out.play().map_err(|e| e.to_string())?;
    inp.play().map_err(|e| e.to_string())?;
    Ok(Audio { shared, info, _out: out, _inp: inp })
}
