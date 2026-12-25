// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The microphones of the game (#903): up to two capture streams feeding the two singers (one
//! stereo device split into its channels, or a device each), their pitch pipelines and input
//! delays, unplugging and replugging, the level bars of the settings and "Sing into your
//! microphone". Each stream keeps its own timeline on the capture clock, so two devices stay in
//! time with each other however their sample clocks differ.

use super::*;
use usn_core::assign::{Heard, Listener};
use usn_core::capture::{lane_masks, LevelGate, UNSPLIT};
use usn_core::devices::MicPlan;

/// Longest a plugged-out microphone of the audio system is looked for (ns); injected lists are
/// read at [`UNPLUG_CHECK_NS`].
const REPLUG_CHECK_NS: u64 = 1_000_000_000;
/// Level of the scoring gate while listening for a voice (sensitivity step 5, -30 dBFS).
const LISTEN_STEP: u8 = 5;

pub(super) enum Input {
    /// A WAV as the microphone; `second` hears the second singer (else the same as the first).
    Replay { first: Replay, second: Option<Replay>, split: bool },
    #[cfg(feature = "device")]
    Device { input: usn_core::capture::Input, tail: [u64; 2], stamp_tail: u64, stamps: Vec<usn_core::capture::Stamp>, stamps_lost: u64 },
}

impl Input {
    /// Both singers can be told apart on this stream.
    fn split(&self) -> bool {
        match self {
            Input::Replay { split, .. } => *split,
            #[cfg(feature = "device")]
            Input::Device { input, .. } => input.split,
        }
    }

    fn rate(&self) -> u32 {
        match self {
            Input::Replay { first, .. } => first.rate,
            #[cfg(feature = "device")]
            Input::Device { input, .. } => input.shared.rate,
        }
    }

    fn describe(&self) -> String {
        match self {
            Input::Replay { first, .. } => format!("WAV {} Hz", first.rate),
            #[cfg(feature = "device")]
            Input::Device { input, .. } => {
                let split = if input.split { " split" } else { "" };
                format!("{:?} {} Hz {} ch {}{split}", input.device, input.shared.rate, input.channels, input.format)
            }
        }
    }
}

/// One capture stream and the singers it feeds.
pub(super) struct Mic {
    /// None: unplugged or not openable; it is looked for again.
    pub input: Option<Input>,
    pub plan: MicPlan,
    /// The injected device this stream reads (unplug watch).
    pub injected: Option<String>,
    /// The singers' frames belong to a replaced stream and have to switch over to this one.
    pub takeover: bool,
    xruns_logged: u64,
    /// Paused time of the audio clock already left out of this stream.
    #[cfg(feature = "device")]
    paused_ns: u64,
}

impl Mic {
    fn new(plan: MicPlan, input: Option<Input>, injected: Option<String>, takeover: bool) -> Self {
        Self {
            input,
            plan,
            injected,
            takeover,
            xruns_logged: 0,
            #[cfg(feature = "device")]
            paused_ns: 0,
        }
    }

    fn lost(&self) -> bool {
        #[cfg(feature = "device")]
        if let Some(Input::Device { input, .. }) = &self.input {
            return input.shared.lost();
        }
        false
    }
}

/// The running capture: its streams and the pitch pipeline of each singer (created once the song
/// time of the stream's first sample is known).
pub(super) struct Capture {
    pub mics: Vec<Mic>,
    pub live: [Option<Live>; 2],
    /// Level gates (microphone sensitivity) of the scoring path.
    gates: [LevelGate; 2],
    /// RMS of each singer's newest samples after the gate (level bars).
    pub levels: [f32; 2],
}

impl Capture {
    /// A device stream that will report itself settled; a replayed file never will.
    pub fn settles(&self) -> bool {
        #[cfg(feature = "device")]
        if self.mics.iter().any(|m| matches!(m.input, Some(Input::Device { .. }))) {
            return true;
        }
        false
    }

    /// Every device stream is past its opening.
    fn settled(&self) -> bool {
        #[cfg(feature = "device")]
        {
            let mut any = false;
            for m in &self.mics {
                if let Some(Input::Device { input, .. }) = &m.input {
                    if !input.shared.settled() {
                        return false;
                    }
                    any = true;
                }
            }
            return any;
        }
        #[allow(unreachable_code)]
        false
    }

    /// The stream that feeds `singer`.
    pub fn mic_of(&self, singer: usize) -> Option<&Mic> {
        self.mics.iter().find(|m| m.plan.singers.contains(&singer))
    }
}

/// One listening device of "Sing into your microphone".
struct Candidate {
    id: String,
    stereo: bool,
    input: Input,
    live: [Option<Live>; 2],
    gates: [LevelGate; 2],
    levels: [f32; 2],
}

/// "Sing into your microphone": every input listens, the voice decides.
pub(super) struct Listening {
    candidates: Vec<Candidate>,
    listener: Listener,
    started_ns: u64,
    last_ns: u64,
}

/// A level bar (0..1) for an RMS value: -50 dBFS is empty, 0 dBFS full.
fn bar(rms: f32) -> f64 {
    if rms <= 0.0 {
        return 0.0;
    }
    ((20.0 * f64::from(rms).log10() + 50.0) / 50.0).clamp(0.0, 1.0)
}

impl UsnApp {
    /// Input delay of `singer` in seconds.
    fn delay_s(&self, singer: usize) -> f64 {
        if singer == 0 { self.mic_latency_s } else { self.mic2_latency_s }
    }


    /// Key of the microphone of `singer`: its calibration offset is stored under it.
    fn mic_label(&self, singer: usize) -> Option<String> {
        Some(match self.mic.as_ref()? {
            MicConfig::Wav(_) => "replay".into(),
            MicConfig::Device(None) => "default".into(),
            MicConfig::Device(Some(n)) => n.clone(),
            MicConfig::Chosen => {
                let plans = self.app.devices.plan(self.app.mic_channels);
                plans.iter().find(|p| p.singers.contains(&singer)).unwrap_or(plans.first()?).pick.label().into()
            }
        })
    }

    /// Follow a change of the singers' microphones: each one's stored calibration offset applies
    /// (`--usn-mic-latency-ms` wins).
    pub(super) fn use_mic_keys(&mut self) {
        let keys = [self.mic_label(0), self.mic_label(1)];
        if self.mic_keys != keys {
            if !self.latency_flag {
                let stored = |k: &Option<String>| k.as_deref().and_then(|k| self.prefs.as_ref()?.offset_ms(k)).unwrap_or(0.0) / 1000.0;
                (self.mic_latency_s, self.mic2_latency_s) = (stored(&keys[0]), stored(&keys[1]));
            }
            self.mic_keys = keys;
        }
        self.show_delays();
    }

    /// The app shows each singer's delay; on the calibration screen the measured singer's one.
    pub(super) fn show_delays(&mut self) {
        let shown = if self.app.screen == Screen::Calibration { usize::from(self.app.calib_singer) } else { 0 };
        self.app.offset_ms = self.delay_s(shown) * 1000.0;
        self.app.offset2_ms = self.mic2_latency_s * 1000.0;
    }

    /// The accepted calibration offset of the measured singer's microphone.
    pub(super) fn set_delay(&mut self, ms: f64) {
        let singer = usize::from(self.app.calib_singer);
        let label = self.mic_keys[singer].clone();
        if singer == 0 {
            self.mic_latency_s = ms / 1000.0;
        } else {
            self.mic2_latency_s = ms / 1000.0;
        }
        // one device for both: one delay
        if self.mic_keys[0] == self.mic_keys[1] {
            (self.mic_latency_s, self.mic2_latency_s) = (ms / 1000.0, ms / 1000.0);
        }
        if let (Some(p), Some(label)) = (self.prefs.as_mut(), label) {
            p.set_offset_ms(&label, ms);
        }
    }

    /// Two singers are captured now: a duet song, or the settings showing both level bars.
    fn wants_two(&self) -> bool {
        if self.start_ns.is_some() {
            return self.app.screen == Screen::Settings && self.app.devices.two_singers(self.app.mic_channels);
        }
        self.app.setup.duet() && self.calib.is_none() && self.app.screen != Screen::Calibration && self.song.is_some()
    }

    /// The streams to open now.
    fn mic_plans(&self) -> Vec<MicPlan> {
        let two = self.wants_two();
        let singers = if two { vec![0, 1] } else { vec![0] };
        match self.mic.as_ref() {
            None => Vec::new(),
            Some(MicConfig::Wav(_)) => vec![MicPlan { pick: Pick::Default, map: self.app.mic_channels, singers }],
            Some(MicConfig::Device(name)) => {
                let name = name.clone().or_else(|| std::env::var("USN_MIC_DEVICE").ok()).filter(|n| !n.is_empty());
                vec![MicPlan { pick: name.map_or(Pick::Default, Pick::NamePart), map: self.app.mic_channels, singers }]
            }
            Some(MicConfig::Chosen) => {
                let mut plans = self.app.devices.plan(self.app.mic_channels);
                if self.app.screen == Screen::Calibration {
                    // only the measured microphone, as the first lane
                    let singer = usize::from(self.app.calib_singer);
                    plans.retain(|p| p.singers.contains(&singer));
                    plans.iter_mut().for_each(|p| p.singers = vec![0]);
                } else if !two {
                    plans.retain(|p| p.singers.contains(&0));
                    plans.iter_mut().for_each(|p| p.singers = vec![0]);
                }
                plans
            }
        }
    }

    /// Open the stream of `plan`. A single chosen microphone that is missing or fails gives way to
    /// the default; with a device per singer it does not, or one would hear the other's.
    fn open_mic(&mut self, plan: &MicPlan) -> Result<(Input, Option<String>), String> {
        let chosen = match self.mic.as_ref().ok_or("no-microphone")? {
            MicConfig::Wav(pcm) => {
                let second = self.mic2.as_ref().filter(|_| plan.singers.len() > 1).map(|p| Replay::new(p));
                return Ok((Input::Replay { first: Replay::new(pcm), second, split: true }, None));
            }
            MicConfig::Device(_) => false,
            MicConfig::Chosen => true,
        };
        if !chosen {
            return self.input_for(plan, &plan.pick);
        }
        let separate = self.app.devices.separate();
        // PipeWire offers its "default input" even when there is no microphone at all
        let none = self.app.devices.source == DeviceSource::System && self.app.devices.available(Kind::Input).next().is_none();
        let opened = if none { Err("no input device".to_string()) } else { self.input_for(plan, &plan.pick) };
        opened.or_else(|e| {
            if separate || !matches!(plan.pick, Pick::Id(_)) {
                return Err(e);
            }
            godot_warn!("usn: chosen microphone failed ({e}); using the default");
            self.app.devices.open_failed(Kind::Input);
            self.input_for(plan, &Pick::Default)
        })
    }

    /// The stream `pick` names with the channels of `plan`, and its id when it is injected.
    fn input_for(&self, plan: &MicPlan, pick: &Pick) -> Result<(Input, Option<String>), String> {
        if matches!(self.app.devices.source, DeviceSource::Injected(_)) {
            let e = self.app.devices.injected(Kind::Input, pick).ok_or_else(|| format!("no input device {:?}", pick.label()))?;
            let pcm = match &e.wav {
                Some(p) => Pcm::parse(&std::fs::read(p).map_err(|_| "audio-unreadable".to_string())?)?,
                None => Pcm { rate: RATE, channels: 1, samples: Vec::new() },
            };
            let channels = pcm.channels.max(2);
            let replay = |mask: u32| Replay::channels(&pcm, mask).drifting(e.ppm);
            let input = match lane_masks(plan.map, channels) {
                Some(m) if plan.singers.len() > 1 => {
                    let split = pcm.channels > 1;
                    Input::Replay { first: replay(if split { m[0] } else { u32::MAX }), second: split.then(|| replay(m[1])), split }
                }
                Some(m) => Input::Replay { first: replay(m[0]), second: None, split: false },
                None => Input::Replay { first: replay(u32::MAX), second: None, split: false },
            };
            return Ok((input, Some(e.device.id.clone())));
        }
        #[cfg(feature = "device")]
        return usn_core::capture::start_device(pick, plan.map)
            .map(|input| (Input::Device { input, tail: [0; 2], stamp_tail: 0, stamps: Vec::new(), stamps_lost: 0 }, None));
        #[cfg(not(feature = "device"))]
        Err("built without feature device".to_string())
    }

    /// Duplex: the capture starts with the output.
    pub(super) fn start_capture(&mut self) {
        self.latest_pitch = None;
        self.performance.clear();
        self.live_score = LiveScore::default();
        self.duet = self.wants_two();
        self.latest_pitch2 = None;
        self.performance2.clear();
        self.live_score2 = LiveScore::default();
        #[cfg(feature = "device")]
        {
            self.stamps_replaced = 0;
        }
        self.diag = Diag::default();
        self.recorder = None;
        self.mic_paused = false;
        self.start_capture_keeping([None, None]);
    }

    /// `live`: the frames of a replaced capture, continued by the new one.
    fn start_capture_keeping(&mut self, live: [Option<Live>; 2]) {
        if self.mic.is_none() {
            return;
        }
        self.app.devices.refresh();
        let plans = self.mic_plans();
        let mut mics = Vec::new();
        let mut failed = None;
        for plan in plans {
            let takeover = plan.singers.iter().any(|&s| live[s].is_some());
            match self.open_mic(&plan) {
                Ok((input, injected)) => {
                    if mics.is_empty() {
                        self.diag.rate = input.rate();
                    }
                    self.diag.sources.push(input.describe());
                    mics.push(Mic::new(plan, Some(input), injected, takeover));
                }
                Err(e) => {
                    self.diag.sources.push(format!("failed to open: {e}"));
                    godot_warn!("usn: microphone start failed: {e}");
                    failed = Some(e);
                    mics.push(Mic::new(plan, None, None, takeover));
                }
            }
        }
        if matches!(self.mic, Some(MicConfig::Chosen)) {
            self.app.devices.set_unavailable(Kind::Input, mics.iter().all(|m| m.input.is_none()));
        }
        self.use_mic_keys();
        if mics.iter().all(|m| m.input.is_none()) {
            // what was sung before the microphone vanished still counts
            let [first, second] = live;
            if let Some(mut l) = first {
                self.keep_frames(&mut l);
            }
            if let Some(mut l) = second {
                self.performance2 = l.finish();
            }
            let _ = failed;
            return;
        }
        // one stream that cannot tell the two apart is one singer's
        if mics.len() == 1 && mics[0].plan.singers.len() > 1 {
            self.duet &= mics[0].input.as_ref().is_some_and(Input::split);
        }
        self.voice_mics(&mics);
        self.capture = Some(Capture { mics, live, gates: Default::default(), levels: [0.0; 2] });
    }

    /// The player voice (#760) reads the streams of the singers.
    fn voice_mics(&self, mics: &[Mic]) {
        #[cfg(feature = "device")]
        {
            let shared = |singer: usize| {
                mics.iter().find(|m| m.plan.singers.first() == Some(&singer)).and_then(|m| match &m.input {
                    Some(Input::Device { input, .. }) => Some(Arc::clone(&input.shared)),
                    _ => None,
                })
            };
            self.voice_ctl.set_mic(shared(0));
            self.voice_ctl.set_second_mic(shared(1));
        }
        #[cfg(not(feature = "device"))]
        let _ = mics;
    }

    /// A device in use was unplugged: with one microphone continue on the default and show the
    /// notice; with a device per singer pause, and continue once it is back.
    pub(super) fn watch_devices(&mut self) {
        let now = monotonic_ns();
        let mut out_lost = self.driver.as_ref().is_some_and(Driver::lost);
        let mics = self.capture.as_ref().map(|c| c.mics.iter().map(|m| (m.lost(), m.injected.clone(), m.input.is_none())).collect::<Vec<_>>()).unwrap_or_default();
        let two = mics.len() > 1;
        let mut lost: Vec<bool> = mics.iter().map(|m| m.0).collect();
        let watched = self.injected_out.is_some() || mics.iter().any(|m| m.1.is_some() || m.2);
        let mut looked = false;
        if watched && now >= self.unplug_check_ns {
            let injected = matches!(self.app.devices.source, DeviceSource::Injected(_));
            self.unplug_check_ns = now + if injected { UNPLUG_CHECK_NS } else { REPLUG_CHECK_NS };
            self.app.devices.refresh();
            looked = true;
            let gone = |kind, id: &String| !self.app.devices.available(kind).any(|d| d.id == *id);
            for (l, m) in lost.iter_mut().zip(&mics) {
                *l |= m.1.as_ref().is_some_and(|id| gone(Kind::Input, id));
            }
            out_lost |= self.driver.is_some() && self.injected_out.as_ref().is_some_and(|id| gone(Kind::Output, id));
        }
        let mic_lost = lost.iter().any(|l| *l);
        if (mic_lost || out_lost) && self.calib.is_some() {
            // a run across two devices measures nothing
            self.stop_calibration();
            self.app.calibration_finished(Phase::Failed(if mic_lost { "no-microphone" } else { "no-audio" }));
            self.app.devices.refresh();
            return;
        }
        if out_lost {
            if self.replaced_just_now(Kind::Output, now) {
                self.drop_output();
            } else {
                self.replace_output();
            }
        }
        if two {
            self.drop_lost(&lost);
            if looked {
                self.reopen_missing();
            }
        } else if mic_lost {
            if self.replaced_just_now(Kind::Input, now) {
                self.stop_capture(); // what was sung still counts
                self.app.devices.set_unavailable(Kind::Input, true);
            } else {
                self.replace_input();
            }
        }
    }

    /// Two singers' devices: the unplugged one stops, the song pauses; the other is untouched.
    fn drop_lost(&mut self, lost: &[bool]) {
        let Some(c) = self.capture.as_mut() else { return };
        let mut any = false;
        for (m, l) in c.mics.iter_mut().zip(lost) {
            if *l && m.input.take().is_some() {
                m.injected = None;
                any = true;
                if let Some(rec) = self.recorder.as_mut() {
                    rec.flag("mic-replaced");
                }
            }
        }
        if !any {
            return;
        }
        self.emit(Event::Readiness { state: "audio.mic-lost".into() });
        if self.start_ns.is_none() && self.app.playing() {
            let _ = self.apply(Command::Pause);
            self.mic_paused = true;
        }
    }

    /// Plug a missing singer's device back in; a song paused for it goes on.
    fn reopen_missing(&mut self) {
        let Some(c) = self.capture.as_ref() else { return };
        let missing: Vec<(usize, MicPlan)> = c.mics.iter().enumerate().filter(|(_, m)| m.input.is_none() && self.app.devices.present(&m.plan.pick)).map(|(i, m)| (i, m.plan.clone())).collect();
        for (i, plan) in missing {
            let Ok((input, injected)) = self.open_mic(&plan) else { continue };
            let Some(c) = self.capture.as_mut() else { return };
            self.diag.sources.push(input.describe());
            c.mics[i] = Mic::new(plan, Some(input), injected, true);
            self.emit(Event::Readiness { state: "audio.mic-back".into() });
        }
        if let Some(c) = self.capture.take() {
            self.voice_mics(&c.mics);
            let all = c.mics.iter().all(|m| m.input.is_some());
            self.capture = Some(c);
            if all && std::mem::take(&mut self.mic_paused) && self.app.paused() {
                let _ = self.apply(Command::Resume);
            }
        }
    }

    pub(super) fn replace_input(&mut self) {
        self.emit(Event::Readiness { state: "audio.input-replaced".into() });
        if self.start_ns.is_some() {
            self.stop_capture();
            return self.start_idle_capture();
        }
        // the capture log covers one capture: stamps of the replaced one count as lost (never clean)
        #[cfg(feature = "device")]
        if let Some(Input::Device { stamps, stamps_lost, .. }) = self.capture.as_ref().and_then(|c| c.mics.first()).and_then(|m| m.input.as_ref()) {
            self.stamps_replaced += (stamps.len() as u64 + stamps_lost).max(1);
        }
        if let Some(rec) = self.recorder.as_mut() {
            rec.flag("mic-replaced");
        }
        let live = self.capture.take().map_or([None, None], |c| c.live);
        self.start_capture_keeping(live);
    }

    /// Render thread: feed the captured samples of a calibration run to the onset detector.
    pub(super) fn pump_calibration(&mut self, song_s: f64) {
        let (Some(run), Some(c)) = (self.calib.as_mut(), self.capture.as_mut()) else { return };
        match c.mics.first_mut().and_then(|m| m.input.as_mut()) {
            Some(Input::Replay { first: r, .. }) => {
                let o = run.onsets.get_or_insert_with(|| Onsets::new(r.rate, 0.0));
                o.push(r.due(song_s));
            }
            #[cfg(feature = "device")]
            Some(Input::Device { input, tail, .. }) => {
                if run.onsets.is_none() {
                    if let (Some(co), Some(oo)) = (input.shared.origin_ns(), self.clock.origin_ns()) {
                        run.onsets = Some(Onsets::new(input.shared.rate, (co as f64 - oo as f64) / 1e9));
                    }
                }
                if let Some(o) = run.onsets.as_mut() {
                    let mut buf = Vec::new();
                    o.skip(input.shared.ring.drain(&mut tail[0], &mut buf));
                    o.push(&buf);
                }
            }
            None => {}
        }
    }

    /// Render thread: move captured samples through the pitch detector. Frames are stamped in
    /// song time; onsets and capture xruns go to the event log, all frames to the pitch log.
    pub(super) fn pump_capture(&mut self, song_s: f64) {
        if self.calib.is_some() {
            return self.pump_calibration(song_s);
        }
        let lat = [0, 1].map(|s| {
            // sound heard late (Bluetooth codec delay, #767) is sung late: the manual output offset
            // shifts scoring time like it shifts the display
            self.delay_s(s) + f64::from(self.app.output_offset_ms) / 1000.0
        });
        let Some(c) = self.capture.as_mut() else { return };
        let duet = self.duet;
        // the song as the speakers play it now: what of it reaches the microphone scores nothing
        let vocals_gain = f32::from(self.app.song_vocals) / 100.0 * usn_core::voice::mix_at(self.voice_ctl.step()).0;
        let song = self.song.as_ref().filter(|_| self.start_ns.is_none()).map(|l| Mix { vocals_gain, ..l.audio.clone() });
        let judged = |mut live: Live| {
            if let Some(mix) = song.as_ref() {
                live.against(Some(usn_core::bleed::Judge::new(mix.clone())));
            }
            live
        };
        // two singers: the automatic gate would let in the other one's voice, so it stays at step 5
        let level_step = match self.app.mic_sensitivity {
            usn_core::capture::SENSITIVITY_AUTO if duet => LISTEN_STEP,
            step => step,
        };
        for g in &mut c.gates {
            g.set_level(level_step);
        }
        let mut new: [Vec<Frame>; 2] = Default::default();
        let mut xruns = 0;
        let mut level = 0.0;
        let start = self.start_ns.is_some();
        let Capture { mics, live, gates, levels } = c;
        for (index, mic) in mics.iter_mut().enumerate() {
            // recorder, capture log and diagnostics follow the first singer's stream
            let first_stream = index == 0;
            let Some(input) = mic.input.as_mut() else {
                for &s in &mic.plan.singers {
                    levels[s] = 0.0;
                }
                continue;
            };
            // the singers of this stream that are captured now
            let singers: Vec<usize> = mic.plan.singers.iter().copied().filter(|&s| s == 0 || duet).collect();
            match input {
                Input::Replay { first: r, second, .. } => {
                    let rate = r.rate;
                    if mic.takeover && song_s < f64::MAX {
                        mic.takeover = false;
                        // the new microphone hears from now on
                        r.due(song_s);
                        if let Some(r2) = second.as_mut() {
                            r2.due(song_s);
                        }
                        for &s in &singers {
                            match live[s].as_mut() {
                                Some(l) => {
                                    if l.switch(rate, song_s, lat[s]).is_err() {
                                        godot_warn!("usn: microphone rate unsupported");
                                    }
                                }
                                None => live[s] = Live::new(rate, song_s, lat[s]).ok().map(judged),
                            }
                        }
                    }
                    for &s in &singers {
                        if live[s].is_none() {
                            live[s] = Live::new(rate, 0.0, lat[s]).ok().map(judged);
                            if first_stream && s == 0 && self.record_wav.is_some() && !start {
                                self.recorder = Some(usn_core::record::Recorder::new(rate, 0.0));
                            }
                        }
                    }
                    let due = r.due(song_s).to_vec();
                    let due2 = second.as_mut().map(|r2| r2.due(song_s).to_vec());
                    for (lane, &s) in singers.iter().enumerate() {
                        let samples = due2.as_ref().filter(|_| s == 1 && lane > 0).unwrap_or(&due);
                        let Some(l) = live[s].as_mut() else { continue };
                        let mut gated = samples.clone();
                        l.hear(samples, vocals_gain);
                        gates[s].apply(rate, &mut gated);
                        levels[s] = rms(&gated); // a file that has ended is silence
                        new[s].extend_from_slice(l.push(&gated));
                    }
                    if first_stream {
                        level = rms(&due);
                        self.diag.samples += due.len() as u64;
                        if let Some(rec) = self.recorder.as_mut() {
                            rec.push(&due);
                        }
                    }
                }
                #[cfg(feature = "device")]
                Input::Device { input, tail, stamp_tail, stamps, stamps_lost } => {
                    let rate = input.shared.rate;
                    if first_stream && self.capture_log.is_some() && !start {
                        *stamps_lost += input.shared.stamps.drain(stamp_tail, stamps);
                    }
                    if mic.takeover {
                        let (Some(co), Some(oo)) = (input.shared.origin_ns(), self.clock.origin_ns()) else {
                            continue; // no samples yet
                        };
                        let paused = self.clock.paused_ns();
                        let origin = (co as f64 - oo as f64 - paused as f64) / 1e9;
                        let stalled_at = (!start && self.clock.stalled()).then_some(song_s);
                        for &s in &singers {
                            if live[s].as_mut().is_some_and(|l| l.take_over(rate, origin, lat[s], stalled_at).is_err()) {
                                godot_warn!("usn: microphone rate unsupported");
                            }
                        }
                        (mic.takeover, mic.paused_ns) = (false, paused);
                    }
                    for &s in &singers {
                        if live[s].is_some() {
                            continue;
                        }
                        let oo = if start { Some(0) } else { self.clock.origin_ns() };
                        if let (Some(co), Some(oo)) = (input.shared.origin_ns(), oo) {
                            // a stream opened after a pause starts behind the song time it stood
                            let paused = if start { 0 } else { self.clock.paused_ns() };
                            let origin = if start { 0.0 } else { (co as f64 - oo as f64 - paused as f64) / 1e9 };
                            mic.paused_ns = paused;
                            live[s] = Live::new(rate, origin, lat[s]).ok().map(judged);
                            if first_stream && s == 0 && self.record_wav.is_some() && !start {
                                self.recorder = Some(usn_core::record::Recorder::new(rate, origin));
                            }
                        }
                    }
                    let paused = self.clock.paused_ns();
                    for (lane, &s) in mic.plan.singers.iter().enumerate() {
                        if !(s == 0 || duet) {
                            continue;
                        }
                        let Some(l) = live[s].as_mut() else { continue };
                        let recorded = first_stream && lane == 0;
                        let mut buf = Vec::new();
                        let lost = input.shared.lane(lane).drain(&mut tail[lane], &mut buf);
                        if lost > 0 {
                            if recorded {
                                if let Some(rec) = self.recorder.as_mut() {
                                    rec.flag("overrun");
                                }
                                input.shared.report_xrun();
                                self.diag.lost += lost;
                            }
                            new[s].extend_from_slice(l.gap(lost));
                        }
                        if recorded {
                            level = rms(&buf);
                            self.diag.samples += buf.len() as u64;
                        }
                        if !start && self.clock.stalled() {
                            l.discard(buf.len() as u64);
                            if recorded {
                                if let Some(rec) = self.recorder.as_mut() {
                                    rec.flag("stalled");
                                }
                                self.diag.discarded += buf.len() as u64;
                            }
                            levels[s] = 0.0;
                            continue;
                        }
                        if !start && paused > mic.paused_ns {
                            if recorded {
                                if let Some(rec) = self.recorder.as_mut() {
                                    rec.flag("paused");
                                }
                            }
                            new[s].extend_from_slice(l.resume((paused - mic.paused_ns) as f64 / 1e9));
                        }
                        if recorded {
                            if let Some(rec) = self.recorder.as_mut() {
                                rec.push(&buf);
                            }
                        }
                        l.hear(&buf, vocals_gain);
                        gates[s].apply(rate, &mut buf);
                        if !buf.is_empty() {
                            levels[s] = rms(&buf);
                        }
                        new[s].extend_from_slice(l.push(&buf));
                    }
                    if !start && !self.clock.stalled() {
                        mic.paused_ns = mic.paused_ns.max(paused);
                    }
                    let seen = input.shared.xruns();
                    xruns += seen.saturating_sub(mic.xruns_logged);
                    mic.xruns_logged = seen;
                }
            }
        }
        // shown pitch: what is already known to be speaker sound is not drawn either
        let shown = |live: Option<&Live>, f: &Frame| match live.is_some_and(|l| l.is_bleed(f)) {
            true => Frame { voiced: false, f0_hz: None, onset: false, ..*f },
            false => *f,
        };
        let latest = new[0].last().map(|f| shown(live[0].as_ref(), f));
        let latest2 = new[1].last().map(|f| shown(live[1].as_ref(), f));
        self.diag.xruns += xruns;
        self.diag.peak = self.diag.peak.max(level);
        let settled = c.settled();
        self.flush_t_play();
        for _ in 0..xruns {
            self.log.emit(monotonic_ms(), &Event::Xrun { source: Source::Capture });
        }
        // after the xruns of its opening are logged, so that they stay before `t_play`
        if settled && self.clock.awaits_input() {
            self.clock.input_ready();
        }
        for f in &new[0] {
            if f.onset {
                self.log.emit(monotonic_ms(), &Event::OnsetDetected { pos_ms: (f.t_s * 1000.0).round().max(0.0) as u64 });
            }
        }
        self.level = level;
        if let Some(f) = latest {
            self.latest_pitch = Some(f);
        }
        if let Some(f) = latest2 {
            self.latest_pitch2 = Some(f);
        }
        if start && new[0].iter().any(|f| f.voiced) {
            let fx = self.app.voiced();
            self.run_effects(fx);
        }
    }

    /// Stop the capture and write the frame log (`--usn-pitch-log`).
    pub(super) fn stop_capture(&mut self) {
        if self.start_ns.take().is_some() {
            self.capture = None; // the start screen's capture writes no frame log
            self.level = 0.0;
            return;
        }
        // replay mode logs the whole WAV, so the log does not depend on when the song stopped
        let replay = self.capture.as_ref().is_some_and(|c| c.mics.iter().all(|m| matches!(m.input, Some(Input::Replay { .. }) | None)));
        let song_s = if replay { f64::MAX } else { self.song_s() };
        self.pump_capture(song_s);
        let Some(c) = self.capture.take() else { return };
        self.write_take();
        #[cfg(feature = "device")]
        if let (Some(path), Some(Input::Device { input, stamps, stamps_lost, .. })) = (self.capture_log.as_ref(), c.mics.first().and_then(|m| m.input.as_ref())) {
            let text = usn_core::capture::capture_log(input.shared.rate, stamps, *stamps_lost + self.stamps_replaced);
            if let Err(e) = std::fs::write(path, text) {
                godot_error!("usn: cannot write capture log {}: {e}", path.display());
            }
        }
        let [first, second] = c.live;
        if let Some(mut l) = first {
            self.keep_frames(&mut l);
        }
        if let Some(mut l) = second {
            self.performance2 = l.finish();
        }
    }

    /// Per frame: the settings' audio topic shows live level bars, "Sing into your microphone"
    /// listens on every input.
    pub(super) fn sync_mics(&mut self) {
        if self.app.mic_assign.is_some() {
            if self.listening.is_none() {
                self.stop_monitor();
                self.listening = Some(self.open_listening());
            }
            return self.pump_listening();
        }
        self.listening = None;
        let audio = self.app.screen == Screen::Settings && usn_core::app::SETTINGS_TOPICS[self.app.topic].0 == "audio";
        if !(audio && self.mic.is_some() && self.calib.is_none()) {
            return self.stop_monitor();
        }
        // opened again when the assignment or what is plugged in changes
        let sig = format!("{:?}", self.app.devices.plan(self.app.mic_channels).iter().map(|p| (p, self.app.devices.present(&p.pick))).collect::<Vec<_>>());
        if self.monitor.as_ref() != Some(&sig) {
            self.stop_monitor();
            self.start_idle_capture();
            self.monitor = Some(sig);
        }
    }

    fn stop_monitor(&mut self) {
        if self.monitor.take().is_some() && self.app.screen == Screen::Settings && self.start_ns.is_some() {
            self.stop_capture();
        }
    }

    fn open_listening(&mut self) -> Listening {
        self.app.devices.refresh();
        let ids: Vec<(String, bool)> = self.app.devices.inputs().map(|e| (e.device.id.clone(), e.channels >= 2)).collect();
        let mut candidates = Vec::new();
        for (id, stereo) in ids {
            let (map, singers) = if stereo { ([1, 2], vec![0, 1]) } else { (UNSPLIT, vec![0]) };
            let plan = MicPlan { pick: Pick::Id(id.clone()), map, singers };
            match self.input_for(&plan, &plan.pick) {
                Ok((input, _)) => {
                    let mut gates: [LevelGate; 2] = Default::default();
                    gates.iter_mut().for_each(|g| g.set_level(LISTEN_STEP));
                    let stereo = stereo && input.split();
                    candidates.push(Candidate { id, stereo, input, live: [None, None], gates, levels: [0.0; 2] });
                }
                Err(e) => godot_warn!("usn: microphone cannot listen: {e}"),
            }
        }
        let now = monotonic_ns();
        Listening { candidates, listener: Listener::default(), started_ns: now, last_ns: now }
    }

    fn pump_listening(&mut self) {
        let Some(l) = self.listening.as_mut() else { return };
        let now = monotonic_ns();
        let (t_s, dt) = ((now - l.started_ns) as f64 / 1e9, (now - l.last_ns) as f64 / 1e9);
        l.last_ns = now;
        let mut heard = Vec::new();
        for (device, c) in l.candidates.iter_mut().enumerate() {
            let lanes = if c.stereo { 2 } else { 1 };
            let rate = c.input.rate();
            let mut samples: [Vec<f32>; 2] = Default::default();
            // a device that delivers nothing this frame keeps its level; a file that ended is silent
            let file = matches!(c.input, Input::Replay { .. });
            match &mut c.input {
                Input::Replay { first, second, .. } => {
                    samples[0] = first.due(t_s).to_vec();
                    samples[1] = second.as_mut().map(|r| r.due(t_s).to_vec()).unwrap_or_default();
                }
                #[cfg(feature = "device")]
                Input::Device { input, tail, .. } => {
                    for (lane, buf) in samples.iter_mut().enumerate().take(lanes) {
                        input.shared.lane(lane).drain(&mut tail[lane], buf);
                    }
                }
            }
            for (lane, mut buf) in samples.into_iter().enumerate().take(lanes) {
                if c.live[lane].is_none() {
                    c.live[lane] = Live::new(rate, 0.0, 0.0).ok();
                }
                let Some(live) = c.live[lane].as_mut() else { continue };
                c.gates[lane].apply(rate, &mut buf);
                if file || !buf.is_empty() {
                    c.levels[lane] = rms(&buf);
                }
                let voiced = live.push(&buf).iter().any(|f| f.voiced);
                let channel = if c.stereo { lane as u8 + 1 } else { 0 };
                heard.push(Heard { device, channel, level: c.levels[lane], voiced });
            }
        }
        let Some((device, channel)) = l.listener.feed(dt, &heard) else { return };
        l.listener.take((device, channel));
        let id = l.candidates[device].id.clone();
        let fx = self.app.mic_heard(&id, channel);
        self.run_effects(fx);
    }

    /// One entry per singer: name, microphone, live level (0..1) and whether it is there.
    pub(super) fn mic_bars(&self) -> Value {
        let singers = self.app.devices.singers(self.app.mic_channels);
        let listed = |id: &str| self.app.devices.available(Kind::Input).find(|d| d.id == id);
        let list: Vec<Value> = singers
            .iter()
            .enumerate()
            .filter_map(|(i, m)| m.as_ref().map(|m| (i, m)))
            .map(|(i, m)| {
                let device = m.device.as_ref().map(|d| listed(&d.id).map_or(d.name.clone(), |d| d.name.clone()));
                let gone = m.device.as_ref().is_some_and(|d| listed(&d.id).is_none() && self.app.devices.source != DeviceSource::None);
                let mut level = 0.0;
                let mut open = true;
                if let Some(l) = &self.listening {
                    let id = m.device.as_ref().map(|d| d.id.as_str());
                    if let Some(c) = l.candidates.iter().find(|c| Some(c.id.as_str()) == id) {
                        level = bar(if c.stereo && m.channel == 0 { c.levels[0].max(c.levels[1]) } else { c.levels[usize::from(m.channel == 2 && c.stereo)] });
                    }
                } else if let Some(c) = &self.capture {
                    level = bar(c.levels[i]);
                    open = c.mic_of(i).is_none_or(|m| m.input.is_some());
                }
                // a single missing choice is replaced by the default; a singer's own device is not
                let present = open && !(gone && self.app.devices.separate());
                json!({"singer": i, "name": self.app.setup.display_name(i), "device": device, "channel": m.channel, "level": level, "present": present})
            })
            .collect();
        Value::Array(list)
    }
}
