// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Choice of the microphone and the output device (DR-SUB01, DR-IF06): where the device list
//! comes from, what the player chose, and the fallback to the default when the chosen device is
//! missing or cannot be opened. No user-facing text: device names come from the audio system.

use crate::capture::{lane_masks, ChannelMap, UNSPLIT};
use serde_json::{json, Value};
use std::path::PathBuf;

/// The value that clears a choice: follow the system default.
pub const DEFAULT: &str = "default";

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Kind {
    Input,
    Output,
}

impl Kind {
    pub const ALL: [Kind; 2] = [Kind::Input, Kind::Output];

    pub fn id(self) -> &'static str {
        match self {
            Kind::Input => "input",
            Kind::Output => "output",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Device {
    /// Stable across restarts and replugging; the persisted key.
    pub id: String,
    pub name: String,
}

/// A listed device; `default` and `wav` are set by injected lists only (the audio system has
/// its own default).
#[derive(Debug, Clone, PartialEq)]
pub struct Entry {
    pub device: Device,
    pub default: bool,
    /// Injected input: the WAV this microphone hears; none is silence.
    pub wav: Option<PathBuf>,
    /// Channels of an input (2 or more: each side is a microphone of its own).
    pub channels: u16,
    /// Injected input: how much faster (ppm) than the song clock its sample clock runs.
    pub ppm: f64,
}

/// A singer's microphone as chosen: a device (none: the system default) and its channel
/// (0 = the whole device, 1 = left, 2 = right).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SingerMic {
    pub device: Option<Device>,
    pub channel: u8,
}

/// One capture stream to open for a song and the singers it feeds, in ring order.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MicPlan {
    pub pick: Pick,
    pub map: ChannelMap,
    pub singers: Vec<usize>,
}

/// The channel map that hears only `channel` as player 1.
pub fn channel_map(channel: u8) -> ChannelMap {
    match channel {
        1 => [1, 0],
        2 => [0, 1],
        _ => UNSPLIT,
    }
}

/// The channel of `player` in a map that splits the channels.
fn mapped_channel(map: ChannelMap, player: u8) -> u8 {
    match map.map(|p| p == player) {
        [true, false] => 1,
        [false, true] => 2,
        _ => 0,
    }
}

/// The map splits a stereo device between the two singers.
pub fn map_splits(map: ChannelMap) -> bool {
    lane_masks(map, 2).is_some()
}

/// Where devices come from.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub enum Source {
    /// No device is listed or opened (`--usn-audio=null`, builds without the feature `device`).
    #[default]
    None,
    /// A JSON file standing in for the audio system (`--usn-devices`, tests): read again on every
    /// enumeration, so removing an entry unplugs it. Nothing real is opened.
    Injected(PathBuf),
    /// The devices of the audio system.
    System,
}

/// Which device to open.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Pick {
    Default,
    Id(String),
    /// The first whose name or id contains this (flag or environment variable).
    NamePart(String),
}

impl Pick {
    pub fn matches(&self, d: &Device) -> bool {
        match self {
            Pick::Default => false,
            Pick::Id(id) => d.id == *id,
            Pick::NamePart(p) => d.name.contains(p.as_str()) || d.id.contains(p.as_str()),
        }
    }

    /// Key of this choice, e.g. for the calibration offset of a microphone.
    pub fn label(&self) -> &str {
        match self {
            Pick::Default => DEFAULT,
            Pick::Id(s) | Pick::NamePart(s) => s,
        }
    }
}

/// `{"inputs":[{"id","name","default"?,"wav"?}],"outputs":[...]}`; anything unreadable is an
/// empty list, entries without id or name are skipped.
fn parse_list(text: &str) -> [Vec<Entry>; 2] {
    let v: Value = serde_json::from_str(text).unwrap_or(Value::Null);
    ["inputs", "outputs"].map(|key| {
        let entries = v[key].as_array().map(Vec::as_slice).unwrap_or_default();
        entries
            .iter()
            .filter_map(|e| {
                Some(Entry {
                    device: Device { id: e["id"].as_str()?.into(), name: e["name"].as_str()?.into() },
                    default: e["default"].as_bool().unwrap_or(false),
                    wav: e["wav"].as_str().map(PathBuf::from),
                    channels: e["channels"].as_u64().unwrap_or(1).clamp(1, 32) as u16,
                    ppm: e["ppm"].as_f64().filter(|p| p.abs() <= 10_000.0).unwrap_or(0.0),
                })
            })
            .collect()
    })
}

/// Devices of equal name (two identical microphones) get a running number.
fn number_twins(list: &mut [Entry]) {
    let names: Vec<String> = list.iter().map(|e| e.device.name.clone()).collect();
    for (i, e) in list.iter_mut().enumerate() {
        if names.iter().filter(|n| **n == names[i]).count() > 1 {
            let k = names[..=i].iter().filter(|n| **n == names[i]).count();
            e.device.name = format!("{} ({k})", names[i]);
        }
    }
}

#[derive(Debug, Clone, Default)]
struct Slot {
    list: Vec<Entry>,
    chosen: Option<Device>,
    /// Name part forced by an environment variable: it wins over the choice.
    forced: Option<String>,
    /// A start option decides the device; the choice cannot be changed in this run.
    fixed: bool,
    /// The chosen device is listed but could not be opened.
    failed: bool,
    /// Not even the default could be opened.
    unavailable: bool,
}

/// Device lists and choices of both directions.
#[derive(Debug, Clone, Default)]
pub struct Devices {
    pub source: Source,
    slots: [Slot; 2],
    /// The second singer's own device; none: the second singer shares the first one's (split
    /// channels) or has no microphone.
    second: Option<Device>,
    /// Channel of each singer's device when the two have separate devices (or singer 1 alone).
    channels: [u8; 2],
}

impl Devices {
    pub fn new(source: Source) -> Self {
        Self { source, ..Self::default() }
    }

    fn slot(&self, kind: Kind) -> &Slot {
        &self.slots[kind as usize]
    }

    fn slot_mut(&mut self, kind: Kind) -> &mut Slot {
        &mut self.slots[kind as usize]
    }

    /// The stored choice.
    pub fn restore(&mut self, kind: Kind, chosen: Option<Device>) {
        self.slot_mut(kind).chosen = chosen;
    }

    /// A start option (`fixed`) or an environment variable (`forced` name part) decides.
    pub fn override_with(&mut self, kind: Kind, fixed: bool, forced: Option<String>) {
        let s = self.slot_mut(kind);
        s.forced = forced.filter(|f| !f.is_empty());
        s.fixed = fixed || s.forced.is_some();
    }

    /// Enumerate again.
    pub fn refresh(&mut self) {
        let lists = match &self.source {
            Source::None => Default::default(),
            Source::Injected(p) => parse_list(&std::fs::read_to_string(p).unwrap_or_default()),
            Source::System => system_lists(),
        };
        for (slot, mut list) in self.slots.iter_mut().zip(lists) {
            number_twins(&mut list);
            slot.list = list;
            // a replugged device gets a new attempt
            if !slot.chosen.as_ref().is_some_and(|c| slot.list.iter().any(|e| e.device.id == c.id)) {
                slot.failed = false;
            }
        }
    }

    pub fn available(&self, kind: Kind) -> impl Iterator<Item = &Device> {
        self.slot(kind).list.iter().map(|e| &e.device)
    }

    /// The listed inputs with what is known about them.
    pub fn inputs(&self) -> impl Iterator<Item = &Entry> {
        self.slot(Kind::Input).list.iter()
    }

    pub fn chosen(&self, kind: Kind) -> Option<&Device> {
        self.slot(kind).chosen.as_ref()
    }

    pub fn fixed(&self, kind: Kind) -> bool {
        self.slot(kind).fixed
    }

    /// The chosen device that is replaced by the default: missing or not openable.
    pub fn fallback(&self, kind: Kind) -> Option<&Device> {
        let s = self.slot(kind);
        // with a device per singer a missing one is named for its singer, not replaced
        if kind == Kind::Input && self.separate() {
            return None;
        }
        let c = s.chosen.as_ref().filter(|_| !s.fixed && self.source != Source::None)?;
        (s.failed || !s.list.iter().any(|e| e.device.id == c.id)).then_some(c)
    }

    /// What to open now: environment variable, else the usable choice, else the default.
    pub fn pick(&self, kind: Kind) -> Pick {
        let s = self.slot(kind);
        match (&s.forced, &s.chosen) {
            (Some(f), _) => Pick::NamePart(f.clone()),
            (None, Some(c)) if !s.fixed && self.fallback(kind).is_none() => Pick::Id(c.id.clone()),
            _ => Pick::Default,
        }
    }

    /// The injected device `pick` stands for.
    pub fn injected(&self, kind: Kind, pick: &Pick) -> Option<&Entry> {
        self.slot(kind).list.iter().find(|e| if *pick == Pick::Default { e.default } else { pick.matches(&e.device) })
    }

    /// The chosen device could not be opened: use the default until it is chosen or plugged again.
    pub fn open_failed(&mut self, kind: Kind) {
        self.slot_mut(kind).failed = true;
    }

    /// Whether the last attempt to open any device of this kind failed.
    pub fn set_unavailable(&mut self, kind: Kind, unavailable: bool) {
        self.slot_mut(kind).unavailable = unavailable;
    }

    /// Choose by id ([`DEFAULT`] clears the choice) from a fresh enumeration.
    pub fn choose(&mut self, kind: Kind, id: &str) -> Result<(), &'static str> {
        if self.fixed(kind) {
            return Err("device-fixed");
        }
        self.refresh();
        let chosen = match id {
            DEFAULT => None,
            _ => Some(self.available(kind).find(|d| d.id == id).ok_or("unknown-device")?.clone()),
        };
        let s = self.slot_mut(kind);
        (s.chosen, s.failed, s.unavailable) = (chosen, false, false);
        Ok(())
    }

    pub fn second(&self) -> Option<&Device> {
        self.second.as_ref()
    }

    pub fn singer_channels(&self) -> [u8; 2] {
        self.channels
    }

    /// The stored second device and channels.
    pub fn restore_second(&mut self, second: Option<Device>, channels: [u8; 2]) {
        self.second = second;
        self.channels = channels.map(|c| if c <= 2 { c } else { 0 });
    }

    /// The listed device that "follow the default" stands for.
    fn default_entry(&self) -> Option<&Entry> {
        self.slot(Kind::Input).list.iter().find(|e| e.default)
    }

    /// `d` is the device "follow the default" records from.
    pub fn is_default_input(&self, d: &Device) -> bool {
        self.default_entry().is_some_and(|e| e.device.id == d.id)
    }

    fn entry(&self, id: &str) -> Option<&Entry> {
        self.slot(Kind::Input).list.iter().find(|e| e.device.id == id)
    }

    /// The device id a choice stands for; none when it is the default and no list says which.
    fn effective<'a>(&'a self, d: &'a Option<Device>) -> Option<&'a str> {
        match d {
            Some(d) => Some(&d.id),
            None => self.default_entry().map(|e| e.device.id.as_str()),
        }
    }

    fn same(&self, a: &Option<Device>, b: &Option<Device>) -> bool {
        a == b || self.effective(a).is_some_and(|x| self.effective(b) == Some(x))
    }

    /// The two singers have a device each.
    pub fn separate(&self) -> bool {
        self.second.is_some() && !self.same(&self.slot(Kind::Input).chosen, &self.second)
    }

    /// The microphone of each singer under the channel map `map` (`audio.mic_left`/`mic_right`).
    pub fn singers(&self, map: ChannelMap) -> [Option<SingerMic>; 2] {
        let first = self.slot(Kind::Input).chosen.clone();
        let mic = |device: &Option<Device>, channel| Some(SingerMic { device: device.clone(), channel });
        if self.separate() {
            [mic(&first, self.channels[0]), mic(&self.second, self.channels[1])]
        } else if map_splits(map) {
            [mic(&first, mapped_channel(map, 1)), mic(&first, mapped_channel(map, 2))]
        } else {
            [mic(&first, self.channels[0]), None]
        }
    }

    /// Two singers have a microphone.
    pub fn two_singers(&self, map: ChannelMap) -> bool {
        self.singers(map)[1].is_some()
    }

    /// Give `singer` (0 or 1) the microphone `mic` (none: singer 2 has none). The other singer
    /// keeps theirs; on the same device they get the other channel, and without one they lose it
    /// (singer 1 then follows the default). Returns the new channel map.
    pub fn assign(&mut self, singer: usize, mic: Option<SingerMic>, map: ChannelMap) -> ChannelMap {
        let was = self.singers(map);
        let was_shared = !self.separate() && map_splits(map);
        let [mut a, mut b] = was.clone();
        if singer == 0 {
            a = mic;
        } else {
            b = mic;
        }
        let mut a = a.unwrap_or(SingerMic { device: None, channel: 0 });
        if let Some(other) = b.clone() {
            if self.same(&a.device, &other.device) {
                let new = if singer == 0 { &a } else { &other };
                if new.channel == 0 {
                    // one whole device for both is no assignment: the other singer gives way
                    match singer {
                        0 => b = None,
                        _ => a = SingerMic { device: None, channel: 0 },
                    }
                } else {
                    let free = 3 - new.channel;
                    if singer == 0 {
                        b = Some(SingerMic { device: a.device.clone(), channel: free });
                    } else {
                        a = SingerMic { device: other.device.clone(), channel: free };
                        b = Some(other);
                    }
                }
            } else if singer == 1 && was_shared {
                a.channel = 0; // alone on the device again: all of it
            }
        } else if singer == 1 && was_shared {
            a.channel = 0;
        }
        match b {
            Some(b) if self.same(&a.device, &b.device) && a.channel > 0 && b.channel > 0 => {
                (self.second, self.channels) = (None, [0, 0]);
                self.set_first(a.device);
                if a.channel == 1 { [1, 2] } else { [2, 1] }
            }
            Some(b) if !self.same(&a.device, &b.device) => {
                // a fixed device for singer 1: neither "default" nor another default later may
                // hand them singer 2's, and its unplugging is noticed
                let first = a.device.or_else(|| {
                    let free = |e: &&Entry| Some(&e.device.id) != b.device.as_ref().map(|d| &d.id);
                    let e = self.default_entry().or_else(|| self.slot(Kind::Input).list.iter().find(free));
                    e.map(|e| e.device.clone())
                });
                // no list says which the default is and there is no other: it is singer 2's
                if first.is_some() {
                    (self.second, self.channels) = (b.device, [a.channel, b.channel]);
                } else {
                    (self.second, self.channels) = (None, [a.channel, 0]);
                }
                self.set_first(first);
                UNSPLIT
            }
            _ => {
                (self.second, self.channels) = (None, [a.channel, 0]);
                self.set_first(a.device);
                UNSPLIT
            }
        }
    }

    fn set_first(&mut self, d: Option<Device>) {
        let s = self.slot_mut(Kind::Input);
        if s.chosen != d {
            (s.chosen, s.failed, s.unavailable) = (d, false, false);
        }
    }

    /// The microphones `singer` can take, in the order the settings row steps through them.
    fn choices(&self, singer: usize, map: ChannelMap) -> Vec<Option<SingerMic>> {
        let other = self.singers(map)[1 - singer].clone();
        // next to a second device singer 1 has a fixed one: "default" would only pin it again
        let first = (!self.separate()).then_some(Some(SingerMic { device: None, channel: 0 }));
        let mut out: Vec<_> = if singer == 0 { first.into_iter().collect() } else { vec![None] };
        for e in &self.slot(Kind::Input).list {
            let stereo = if e.channels >= 2 { &[0, 1, 2][..] } else { &[0][..] };
            out.extend(stereo.iter().map(|&channel| Some(SingerMic { device: Some(e.device.clone()), channel })));
        }
        // a whole device the other singer is on is not free
        out.retain(|c| match (c, &other) {
            (Some(c), Some(o)) if c.channel == 0 => !self.same(&c.device, &o.device),
            _ => true,
        });
        out
    }

    /// Settings row of a singer: the next (or former) free microphone. Returns the new map.
    pub fn step_singer(&mut self, singer: usize, back: bool, map: ChannelMap) -> Result<ChannelMap, &'static str> {
        if self.fixed(Kind::Input) {
            return Err("device-fixed");
        }
        self.refresh();
        if self.slot(Kind::Input).list.is_empty() && self.chosen(Kind::Input).is_none() && self.second.is_none() {
            return Err("no-devices");
        }
        let choices = self.choices(singer, map);
        let now = self.singers(map)[singer].clone();
        let key = |c: &Option<SingerMic>| c.as_ref().map(|c| (c.device.as_ref().map(|d| d.id.clone()), c.channel));
        let at = choices.iter().position(|c| key(c) == key(&now));
        let n = choices.len();
        // from a missing device the first step goes back to the start of the row
        let next = match (at, back) {
            (Some(i), false) => (i + 1) % n,
            (Some(i), true) => (i + n - 1) % n,
            (None, _) => 0,
        };
        Ok(self.assign(singer, choices[next].clone(), map))
    }

    /// The capture streams a song opens under `map`: one, or one per singer with two devices.
    pub fn plan(&self, map: ChannelMap) -> Vec<MicPlan> {
        let [a, b] = self.singers(map);
        if self.separate() {
            [a, b]
                .into_iter()
                .enumerate()
                .filter_map(|(singer, m)| {
                    let m = m?;
                    let pick = match self.effective(&m.device) {
                        Some(id) => Pick::Id(id.to_string()),
                        None => Pick::Default,
                    };
                    Some(MicPlan { pick, map: channel_map(m.channel), singers: vec![singer] })
                })
                .collect()
        } else if map_splits(map) {
            vec![MicPlan { pick: self.pick(Kind::Input), map, singers: vec![0, 1] }]
        } else {
            vec![MicPlan { pick: self.pick(Kind::Input), map: channel_map(self.channels[0]), singers: vec![0] }]
        }
    }

    /// Name of the device a plan entry stands for, and whether it is plugged in now.
    pub fn present(&self, pick: &Pick) -> bool {
        match pick {
            Pick::Id(id) => self.entry(id).is_some(),
            _ => true,
        }
    }

    /// Settings entry: step from the default through the listed devices and back.
    pub fn cycle(&mut self, kind: Kind) -> Result<(), &'static str> {
        self.step(kind, false)
    }

    /// Like [`Devices::cycle`], the other way round.
    pub fn cycle_back(&mut self, kind: Kind) -> Result<(), &'static str> {
        self.step(kind, true)
    }

    fn step(&mut self, kind: Kind, back: bool) -> Result<(), &'static str> {
        if self.fixed(kind) {
            return Err("device-fixed");
        }
        self.refresh();
        let ids: Vec<&str> = self.available(kind).map(|d| d.id.as_str()).collect();
        let at = self.chosen(kind).and_then(|c| ids.iter().position(|i| *i == c.id));
        let next = match (self.chosen(kind), back) {
            (None, false) => ids.first().ok_or("no-devices")?,
            (None, true) => ids.last().ok_or("no-devices")?,
            (Some(_), false) => at.and_then(|at| ids.get(at + 1)).unwrap_or(&DEFAULT),
            (Some(_), true) => at.and_then(|at| at.checked_sub(1)).map_or(&DEFAULT, |i| &ids[i]),
        }
        .to_string();
        self.choose(kind, &next)
    }

    /// State query and settings view.
    pub fn to_json(&self) -> Value {
        let one = |kind| {
            let s = self.slot(kind);
            json!({
                "chosen": s.chosen.as_ref().map(|d| &d.id),
                "chosen_name": s.chosen.as_ref().map(|d| s.list.iter().find(|e| e.device.id == d.id).map_or(&d.name, |e| &e.device.name)),
                "active": match self.pick(kind) { Pick::Default => None, p => Some(p.label().to_string()) },
                "fixed": s.fixed,
                "fallback": self.fallback(kind).is_some(),
                "unavailable": s.unavailable,
                "available": s.list.iter().map(|e| json!({"id": e.device.id, "name": e.device.name})).collect::<Vec<_>>(),
            })
        };
        let second = self.second.as_ref().map(|d| json!({"id": d.id, "name": self.entry(&d.id).map_or(&d.name, |e| &e.device.name)}));
        let source = match self.source {
            Source::None => "none",
            Source::Injected(_) => "injected",
            Source::System => "system",
        };
        json!({"source": source, "input": one(Kind::Input), "output": one(Kind::Output), "second": second, "singer_channels": self.channels})
    }
}

#[cfg(feature = "device")]
fn system_lists() -> [Vec<Entry>; 2] {
    let entry = |(device, channels, default)| Entry { device, default, wav: None, channels, ppm: 0.0 };
    let outputs = crate::audio::output_devices().into_iter().map(|d| (d, 2, false));
    [crate::capture::input_devices_detailed().into_iter().map(entry).collect(), outputs.map(entry).collect()]
}

#[cfg(not(feature = "device"))]
fn system_lists() -> [Vec<Entry>; 2] {
    Default::default()
}

/// Shared by input and output enumeration (feature `device`).
#[cfg(feature = "device")]
pub(crate) mod system {
    use super::{Device, Pick};
    use cpal::traits::DeviceTrait;

    pub fn describe(d: &cpal::Device) -> Device {
        Device {
            id: d.id().map(|x| x.to_string()).unwrap_or_default(),
            name: d.description().map(|x| x.name().to_string()).unwrap_or_default(),
        }
    }

    /// What a player can choose among the PipeWire nodes: no streams of other programs and no
    /// "follow the default" stand-ins (the default is its own entry of the settings). The node
    /// role is only visible in the debug form of the pinned cpal (=0.18.2).
    pub fn listable(d: &cpal::Device) -> Option<Device> {
        let node = format!("{d:?}");
        let d = describe(d);
        let stand_in = ["input_default", "output_default", "sink_default"].iter().any(|s| d.id.ends_with(s));
        (!d.id.is_empty() && !stand_in && !node.contains("role: Stream")).then_some(d)
    }

    /// The device `pick` names among `all`, or the host default.
    pub fn open(
        pick: &Pick,
        all: impl FnOnce() -> Result<Vec<cpal::Device>, String>,
        default: Option<cpal::Device>,
        what: &str,
    ) -> Result<cpal::Device, String> {
        if *pick == Pick::Default {
            return default.ok_or(format!("no default {what} device"));
        }
        let all = all()?;
        let names: Vec<String> = all.iter().map(|d| { let d = describe(d); format!("{} [{}]", d.name, d.id) }).collect();
        // a name part also matches the full description, as in the device list of the error
        let hit = all.into_iter().find(|d| {
            let full = d.description().map(|x| x.to_string()).unwrap_or_default();
            pick.matches(&describe(d)) || matches!(pick, Pick::NamePart(p) if full.contains(p.as_str()))
        });
        hit.ok_or(format!("no {what} device matching {:?}; available: {}", pick.label(), names.join("; ")))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn scratch(tag: &str, json: &str) -> PathBuf {
        let p = std::env::temp_dir().join(format!("usn-devices-{tag}-{}.json", std::process::id()));
        std::fs::write(&p, json).unwrap();
        p
    }

    const TWO: &str = r#"{"inputs":[{"id":"a","name":"Mic","default":true},{"id":"b","name":"Mic","wav":"/b.wav"}],
        "outputs":[{"id":"o","name":"Speakers","default":true}]}"#;

    fn devices(tag: &str) -> (Devices, PathBuf) {
        let p = scratch(tag, TWO);
        let mut d = Devices::new(Source::Injected(p.clone()));
        d.refresh();
        (d, p)
    }

    #[test]
    fn cycling_walks_default_and_devices() {
        let (mut d, _) = devices("cycle");
        let names: Vec<_> = d.available(Kind::Input).map(|d| d.name.as_str()).collect();
        assert_eq!(names, ["Mic (1)", "Mic (2)"], "twins are numbered");
        for want in [Some("a"), Some("b"), None, Some("a")] {
            d.cycle(Kind::Input).unwrap();
            assert_eq!(d.chosen(Kind::Input).map(|c| c.id.as_str()), want);
        }
        assert_eq!(d.chosen(Kind::Output), None, "directions are independent");
    }

    #[test]
    fn a_missing_or_failing_choice_falls_back_and_comes_back() {
        let (mut d, p) = devices("fall");
        d.choose(Kind::Input, "b").unwrap();
        assert_eq!((d.pick(Kind::Input), d.fallback(Kind::Input)), (Pick::Id("b".into()), None));
        assert_eq!(d.injected(Kind::Input, &d.pick(Kind::Input)).unwrap().wav, Some("/b.wav".into()));
        std::fs::write(&p, r#"{"inputs":[{"id":"a","name":"Mic","default":true}]}"#).unwrap();
        d.refresh();
        assert_eq!(d.pick(Kind::Input), Pick::Default);
        assert_eq!(d.fallback(Kind::Input).unwrap().id, "b");
        assert_eq!(d.injected(Kind::Input, &Pick::Default).unwrap().device.id, "a");
        std::fs::write(&p, TWO).unwrap();
        d.refresh();
        assert_eq!(d.pick(Kind::Input), Pick::Id("b".into()), "replugged");
        d.open_failed(Kind::Input);
        d.refresh();
        assert_eq!(d.pick(Kind::Input), Pick::Default);
        d.choose(Kind::Input, "b").unwrap();
        assert_eq!(d.fallback(Kind::Input), None, "choosing again retries");
        // stepping on from a missing choice returns to the default
        std::fs::write(&p, "{}").unwrap();
        d.cycle(Kind::Input).unwrap();
        assert_eq!(d.chosen(Kind::Input), None);
        assert_eq!(d.cycle(Kind::Input), Err("no-devices"));
        assert_eq!(d.choose(Kind::Input, "zz"), Err("unknown-device"));
    }

    #[test]
    fn start_options_and_the_environment_win_over_the_choice() {
        let (mut d, _) = devices("over");
        d.restore(Kind::Output, Some(Device { id: "gone".into(), name: "Gone".into() }));
        assert!(d.fallback(Kind::Output).is_some());
        d.override_with(Kind::Output, false, Some("Speak".into()));
        assert_eq!((d.pick(Kind::Output), d.fallback(Kind::Output)), (Pick::NamePart("Speak".into()), None));
        assert_eq!(d.cycle(Kind::Output), Err("device-fixed"));
        d.override_with(Kind::Input, true, None);
        assert_eq!((d.pick(Kind::Input), d.choose(Kind::Input, "a")), (Pick::Default, Err("device-fixed")));
        d.override_with(Kind::Input, false, Some(String::new()));
        assert!(!d.fixed(Kind::Input), "an empty variable is unset");
    }

    #[test]
    fn the_capture_plan_follows_the_singers() {
        let p = scratch("plan", r#"{"inputs":[{"id":"a","name":"A","default":true},{"id":"b","name":"B","channels":2}]}"#);
        let mut d = Devices::new(Source::Injected(p));
        d.refresh();
        let plan = |d: &Devices, map| d.plan(map).into_iter().map(|p| (p.pick, p.map, p.singers)).collect::<Vec<_>>();
        assert_eq!(plan(&d, UNSPLIT), [(Pick::Default, UNSPLIT, vec![0])]);
        // old settings with a split stereo microphone: one stream, two singers
        assert_eq!(plan(&d, [2, 1]), [(Pick::Default, [2, 1], vec![0, 1])]);
        d.restore_second(Some(Device { id: "b".into(), name: "B".into() }), [0, 2]);
        assert_eq!(plan(&d, UNSPLIT), [(Pick::Id("a".into()), UNSPLIT, vec![0]), (Pick::Id("b".into()), [0, 1], vec![1])]);
        // the stored second device that is the default itself is no second device
        d.restore_second(Some(Device { id: "a".into(), name: "A".into() }), [0, 0]);
        assert_eq!(plan(&d, UNSPLIT), [(Pick::Default, UNSPLIT, vec![0])]);
    }

    /// Inputs as the audio system lists them: no entry says it is the default.
    fn unmarked(tag: &str, ids: &[&str]) -> Devices {
        let list: Vec<_> = ids.iter().map(|i| json!({"id": i, "name": i})).collect();
        let mut d = Devices::new(Source::Injected(scratch(tag, &json!({"inputs": list}).to_string())));
        d.refresh();
        d
    }

    fn picks(d: &Devices) -> Vec<Pick> {
        d.plan(UNSPLIT).into_iter().map(|p| p.pick).collect()
    }

    #[test]
    fn with_the_default_unknown_singer_one_still_gets_a_device_of_their_own() {
        let mut d = unmarked("unknown", &["a", "b"]);
        d.step_singer(1, false, UNSPLIT).unwrap(); // the row takes "a"
        assert_eq!(picks(&d), [Pick::Id("b".into()), Pick::Id("a".into())]);
        // singer 1's row does not offer "default" any more, so it reaches every free device
        assert!(d.choices(0, UNSPLIT).iter().all(|c| c.as_ref().is_some_and(|c| c.device.is_some())));
        // the only device cannot be two singers' microphone
        let mut d = unmarked("only", &["a"]);
        d.step_singer(1, false, UNSPLIT).unwrap();
        assert_eq!((d.separate(), picks(&d)), (false, vec![Pick::Default]));
    }

    #[test]
    fn singer_one_steps_through_every_free_device_next_to_a_default() {
        let p = scratch("row", r#"{"inputs":[{"id":"a","name":"A"},{"id":"b","name":"B","default":true},{"id":"c","name":"C"}]}"#);
        let mut d = Devices::new(Source::Injected(p));
        d.refresh();
        let c = d.available(Kind::Input).last().cloned().unwrap();
        d.assign(1, Some(SingerMic { device: Some(c), channel: 0 }), UNSPLIT);
        let seen: Vec<_> = (0..3)
            .map(|_| {
                d.step_singer(0, false, UNSPLIT).unwrap();
                d.chosen(Kind::Input).unwrap().id.clone()
            })
            .collect();
        assert_eq!(seen, ["a", "b", "a"]);
    }

    /// The device list of this machine, nothing is opened:
    /// `cargo test -p usn-core --features device -- --ignored real_device_list --nocapture`.
    #[cfg(feature = "device")]
    #[test]
    #[ignore = "needs the audio system and two microphones"]
    fn real_device_list_never_gives_singer_two_the_default_microphone() {
        let mut d = Devices::new(Source::System);
        d.refresh();
        for e in d.inputs() {
            println!("{}{}", if e.default { "* " } else { "  " }, e.device.id);
        }
        let default: Vec<String> = d.inputs().filter(|e| e.default).map(|e| e.device.id.clone()).collect();
        assert_eq!(default.len(), 1, "one listed device is the system default");
        let n = d.available(Kind::Input).count();
        assert!(n >= 2, "needs two microphones");
        for _ in 0..2 * n + 3 {
            d.step_singer(1, false, UNSPLIT).unwrap();
            let p = picks(&d);
            if d.separate() {
                assert_eq!(p[0], Pick::Id(default[0].clone()));
                assert_ne!(p[0], p[1]);
            }
            println!("singer 2 row -> {:?}", p.iter().map(Pick::label).collect::<Vec<_>>());
        }
    }

    #[test]
    fn without_a_source_nothing_is_listed_or_reported() {
        let mut d = Devices::default();
        d.restore(Kind::Input, Some(Device { id: "x".into(), name: "X".into() }));
        d.refresh();
        assert_eq!(d.available(Kind::Input).count(), 0);
        assert_eq!(d.fallback(Kind::Input), None);
        assert_eq!(parse_list("garbage"), <[Vec<Entry>; 2]>::default());
    }
}
