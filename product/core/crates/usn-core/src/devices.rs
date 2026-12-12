// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Choice of the microphone and the output device (DR-SUB01, DR-IF06): where the device list
//! comes from, what the player chose, and the fallback to the default when the chosen device is
//! missing or cannot be opened. No user-facing text: device names come from the audio system.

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
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Entry {
    pub device: Device,
    pub default: bool,
    /// Injected input: the WAV this microphone hears; none is silence.
    pub wav: Option<PathBuf>,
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

    pub fn chosen(&self, kind: Kind) -> Option<&Device> {
        self.slot(kind).chosen.as_ref()
    }

    pub fn fixed(&self, kind: Kind) -> bool {
        self.slot(kind).fixed
    }

    /// The chosen device that is replaced by the default: missing or not openable.
    pub fn fallback(&self, kind: Kind) -> Option<&Device> {
        let s = self.slot(kind);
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
        let source = match self.source {
            Source::None => "none",
            Source::Injected(_) => "injected",
            Source::System => "system",
        };
        json!({"source": source, "input": one(Kind::Input), "output": one(Kind::Output)})
    }
}

#[cfg(feature = "device")]
fn system_lists() -> [Vec<Entry>; 2] {
    let entry = |device| Entry { device, default: false, wav: None };
    [crate::capture::input_devices(), crate::audio::output_devices()].map(|l| l.into_iter().map(entry).collect())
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
    fn without_a_source_nothing_is_listed_or_reported() {
        let mut d = Devices::default();
        d.restore(Kind::Input, Some(Device { id: "x".into(), name: "X".into() }));
        d.refresh();
        assert_eq!(d.available(Kind::Input).count(), 0);
        assert_eq!(d.fallback(Kind::Input), None);
        assert_eq!(parse_list("garbage"), <[Vec<Entry>; 2]>::default());
    }
}
