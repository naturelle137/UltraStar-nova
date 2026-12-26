// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! "Sing into your microphone" (#903): which of the listening microphones hears the voice that was
//! asked for. Every channel of every input is a candidate; the host feeds what each one heard per
//! render frame (level after the level gate, so room sound and crosstalk count as nothing, and
//! whether a pitch was found). A voice is taken when the same microphone has been the loudest and
//! voiced for [`NEEDED_S`]; two channels of one device that hear about the same are one whole
//! microphone.

/// How long a voice must be heard by one microphone.
pub const NEEDED_S: f64 = 1.0;
/// Time constant of the level smoothing.
const SMOOTH_S: f64 = 0.15;
/// Two channels within 6 dB of each other hear the same.
const SAME: f32 = 0.5;

/// What one channel of a device heard since the last call.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Heard {
    /// Index of the device.
    pub device: usize,
    /// 0 for a mono device, 1 left, 2 right.
    pub channel: u8,
    /// RMS after the level gate; 0 below it.
    pub level: f32,
    pub voiced: bool,
}

/// A microphone a singer can take: the device and its channel (0 = the whole device).
pub type Source = (usize, u8);

#[derive(Debug, Default)]
pub struct Listener {
    /// Smoothed level and time since the last voiced frame, per channel.
    state: Vec<((usize, u8), f32, f64)>,
    run: Option<(Source, f64)>,
    taken: Vec<Source>,
}

impl Listener {
    /// The voice of `source` is assigned: it is not offered again.
    pub fn take(&mut self, source: Source) {
        self.taken.push(source);
        self.run = None;
    }

    fn is_taken(&self, (device, channel): Source) -> bool {
        self.taken.iter().any(|&(d, c)| d == device && (c == channel || c == 0 || channel == 0))
    }

    /// One render frame of `dt` seconds; the microphone that now has the voice, once.
    pub fn feed(&mut self, dt: f64, heard: &[Heard]) -> Option<Source> {
        let k = (dt / SMOOTH_S).min(1.0) as f32;
        for h in heard {
            let key = (h.device, h.channel);
            let i = self.state.iter().position(|s| s.0 == key).unwrap_or_else(|| {
                self.state.push((key, 0.0, f64::MAX));
                self.state.len() - 1
            });
            let s = &mut self.state[i];
            s.1 += (h.level - s.1) * k;
            s.2 = if h.voiced { 0.0 } else { s.2 + dt };
        }
        let &(key, level, unvoiced) = self.state.iter().max_by(|a, b| a.1.total_cmp(&b.1))?;
        // silent or not a voice: the run waits a moment, then starts over
        if level <= 0.0 || unvoiced > 0.3 {
            self.run = None;
            return None;
        }
        let (device, channel) = key;
        let both = channel != 0 && self.state.iter().any(|s| s.0 == (device, 3 - channel) && s.1 >= level * SAME);
        let source = if both && !self.is_taken((device, 3 - channel)) { (device, 0) } else { (device, channel) };
        if self.is_taken(source) {
            self.run = None;
            return None;
        }
        // the loudest of two equal channels flips: the run belongs to the source, not the channel
        let t = match self.run {
            Some((s, t)) if s == source => t + dt,
            _ => dt,
        };
        self.run = Some((source, t));
        (t >= NEEDED_S).then_some(source)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const DT: f64 = 1.0 / 60.0;

    fn heard(device: usize, channel: u8, level: f32) -> Heard {
        Heard { device, channel, level, voiced: level > 0.0 }
    }

    fn run(l: &mut Listener, secs: f64, h: &[Heard]) -> Option<Source> {
        (0..(secs / DT) as usize + 1).find_map(|_| l.feed(DT, h))
    }

    #[test]
    fn the_loudest_voice_wins_and_a_taken_microphone_is_not_taken_twice() {
        let mut l = Listener::default();
        let first = [heard(0, 0, 0.02), heard(1, 0, 0.2)];
        assert_eq!(run(&mut l, 0.8, &first), None, "not long enough");
        assert_eq!(run(&mut l, 0.5, &first), Some((1, 0)));
        l.take((1, 0));
        assert_eq!(run(&mut l, 3.0, &first), None, "singer 1 keeps singing");
        assert_eq!(run(&mut l, 3.0, &[heard(0, 0, 0.2), heard(1, 0, 0.0)]), Some((0, 0)));
    }

    #[test]
    fn one_channel_of_a_stereo_device_or_the_whole_of_it() {
        let mut l = Listener::default();
        assert_eq!(run(&mut l, 2.0, &[heard(0, 1, 0.2), heard(0, 2, 0.01)]), Some((0, 1)));
        l.take((0, 1));
        assert_eq!(run(&mut l, 2.0, &[heard(0, 1, 0.01), heard(0, 2, 0.2)]), Some((0, 2)));
        let mut l = Listener::default();
        assert_eq!(run(&mut l, 2.0, &[heard(0, 1, 0.2), heard(0, 2, 0.19)]), Some((0, 0)), "a mono signal on two channels");
    }

    #[test]
    fn noise_and_silence_assign_nothing() {
        let mut l = Listener::default();
        let noise = Heard { device: 0, channel: 0, level: 0.3, voiced: false };
        assert_eq!(run(&mut l, 3.0, &[noise]), None);
        assert_eq!(run(&mut l, 3.0, &[heard(0, 0, 0.0)]), None);
    }
}
