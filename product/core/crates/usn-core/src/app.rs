// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! App state machine shared by UI input and the control interface (DR-IF10 (b)). It holds no
//! user-facing text: screens and menu items are ids that the presentation layer maps through
//! the translation catalogues (DR-IF15).

use crate::control::{Command, Dir};

pub const LOCALES: [&str; 2] = ["de", "en"];
pub const FIXTURE_SONG: &str = "tone-440";

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Screen {
    Menu,
    Settings,
    Play,
}

impl Screen {
    pub fn id(self) -> &'static str {
        match self {
            Screen::Menu => "menu",
            Screen::Settings => "settings",
            Screen::Play => "play",
        }
    }

    pub fn items(self) -> &'static [&'static str] {
        match self {
            Screen::Menu => &["play", "settings", "quit"],
            Screen::Settings => &["locale", "folder", "back"],
            Screen::Play => &[],
        }
    }
}

/// Side effects the host (gdext/Godot) performs after a command.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Effect {
    ScreenChanged(Screen),
    /// A song was selected (event `t_sel`).
    SongSelected { song: &'static str, rep: u64 },
    StartAudio,
    StopAudio,
    SetLocale(&'static str),
    /// The folder changed to this valid path (persisted by the host).
    SetFolder(String),
    /// The scene should let the user choose a song folder.
    PickFolder,
    Quit,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Reply {
    Ok,
    Err(&'static str),
    State,
}

#[derive(Debug, Clone)]
pub struct App {
    pub screen: Screen,
    pub focus: usize,
    pub locale: &'static str,
    pub folder: Option<String>,
    pub playing: bool,
    pub rep: u64,
}

impl Default for App {
    fn default() -> Self {
        Self { screen: Screen::Menu, focus: 0, locale: LOCALES[0], folder: None, playing: false, rep: 0 }
    }
}

impl App {
    /// App with the stored preferences applied; unknown locales fall back to the default.
    pub fn with_prefs(locale: &str, folder: Option<&str>) -> Self {
        let locale = LOCALES.iter().find(|l| **l == locale).copied().unwrap_or(LOCALES[0]);
        Self { locale, folder: folder.map(String::from), ..Self::default() }
    }

    fn goto(&mut self, s: Screen, fx: &mut Vec<Effect>) {
        self.screen = s;
        self.focus = 0;
        fx.push(Effect::ScreenChanged(s));
    }

    fn stop(&mut self, fx: &mut Vec<Effect>) {
        if self.playing {
            self.playing = false;
            fx.push(Effect::StopAudio);
        }
    }

    /// The song reached its end: stop the audio, stay on the play screen.
    pub fn song_ended(&mut self) -> Vec<Effect> {
        let mut fx = Vec::new();
        self.stop(&mut fx);
        fx
    }

    pub fn dispatch(&mut self, cmd: Command) -> (Reply, Vec<Effect>) {
        let mut fx = Vec::new();
        let items = self.screen.items();
        let reply = match cmd {
            Command::State => Reply::State,
            Command::Navigate(d) => {
                if items.is_empty() {
                    Reply::Err("no-focus")
                } else {
                    let n = items.len();
                    self.focus = match d {
                        Dir::Down => (self.focus + 1) % n,
                        Dir::Up => (self.focus + n - 1) % n,
                    };
                    Reply::Ok
                }
            }
            Command::Select => match (self.screen, items.get(self.focus).copied()) {
                (Screen::Menu, Some("play")) => {
                    self.rep += 1;
                    fx.push(Effect::SongSelected { song: FIXTURE_SONG, rep: self.rep });
                    self.goto(Screen::Play, &mut fx);
                    Reply::Ok
                }
                (Screen::Menu, Some("settings")) => {
                    self.goto(Screen::Settings, &mut fx);
                    Reply::Ok
                }
                (Screen::Menu, Some("quit")) => {
                    fx.push(Effect::Quit);
                    Reply::Ok
                }
                (Screen::Settings, Some("locale")) => {
                    let next = if self.locale == LOCALES[0] { LOCALES[1] } else { LOCALES[0] };
                    self.locale = next;
                    fx.push(Effect::SetLocale(next));
                    Reply::Ok
                }
                (Screen::Settings, Some("folder")) => {
                    fx.push(Effect::PickFolder);
                    Reply::Ok
                }
                (Screen::Settings, Some("back")) => {
                    self.goto(Screen::Menu, &mut fx);
                    Reply::Ok
                }
                _ => Reply::Err("nothing-to-select"),
            },
            Command::Start => {
                if self.screen != Screen::Play {
                    Reply::Err("not-on-play-screen")
                } else if self.playing {
                    Reply::Err("already-playing")
                } else {
                    self.playing = true;
                    fx.push(Effect::StartAudio);
                    Reply::Ok
                }
            }
            Command::Abort => {
                self.stop(&mut fx);
                if self.screen == Screen::Menu {
                    Reply::Ok
                } else {
                    self.goto(Screen::Menu, &mut fx);
                    Reply::Ok
                }
            }
            Command::Quit => {
                self.stop(&mut fx);
                fx.push(Effect::Quit);
                Reply::Ok
            }
            Command::Folder(p) if !crate::prefs::valid_folder(&p) => Reply::Err("invalid-folder"),
            Command::Folder(p) => {
                self.folder = Some(p.clone());
                fx.push(Effect::SetFolder(p));
                Reply::Ok
            }
            Command::Setting { key, value } => match (key.as_str(), LOCALES.iter().find(|l| **l == value)) {
                ("locale", Some(l)) => {
                    self.locale = l;
                    fx.push(Effect::SetLocale(l));
                    Reply::Ok
                }
                ("locale", None) => Reply::Err("unsupported-locale"),
                _ => Reply::Err("unknown-setting"),
            },
        };
        (reply, fx)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(app: &mut App, cmds: &[Command]) -> Vec<Effect> {
        cmds.iter().flat_map(|c| app.dispatch(c.clone()).1).collect()
    }

    #[test]
    fn user_flow_menu_to_play_and_back() {
        let mut a = App::default();
        let fx = run(&mut a, &[Command::Select, Command::Start]);
        assert_eq!(
            fx,
            vec![
                Effect::SongSelected { song: FIXTURE_SONG, rep: 1 },
                Effect::ScreenChanged(Screen::Play),
                Effect::StartAudio
            ]
        );
        assert!(a.playing);
        let fx = run(&mut a, &[Command::Abort]);
        assert_eq!(fx, vec![Effect::StopAudio, Effect::ScreenChanged(Screen::Menu)]);
        assert!(!a.playing);
        assert_eq!(a.screen, Screen::Menu);
    }

    #[test]
    fn navigation_wraps() {
        let mut a = App::default();
        run(&mut a, &[Command::Navigate(Dir::Up)]);
        assert_eq!(a.focus, 2);
        run(&mut a, &[Command::Navigate(Dir::Down)]);
        assert_eq!(a.focus, 0);
    }

    #[test]
    fn locale_switch_by_ui_and_by_setting() {
        let mut a = App::default();
        let fx = run(
            &mut a,
            &[Command::Navigate(Dir::Down), Command::Select, Command::Select],
        );
        assert_eq!(fx, vec![Effect::ScreenChanged(Screen::Settings), Effect::SetLocale("en")]);
        assert_eq!(a.locale, "en");
        let (r, fx) = a.dispatch(Command::Setting { key: "locale".into(), value: "de".into() });
        assert_eq!((r, fx), (Reply::Ok, vec![Effect::SetLocale("de")]));
        let (r, _) = a.dispatch(Command::Setting { key: "locale".into(), value: "xx".into() });
        assert_eq!(r, Reply::Err("unsupported-locale"));
    }

    #[test]
    fn invalid_commands_leave_state_unchanged() {
        let mut a = App::default();
        assert_eq!(a.dispatch(Command::Start).0, Reply::Err("not-on-play-screen"));
        assert_eq!(a.dispatch(Command::Setting { key: "x".into(), value: "y".into() }).0, Reply::Err("unknown-setting"));
        run(&mut a, &[Command::Select]);
        assert_eq!(a.dispatch(Command::Navigate(Dir::Down)).0, Reply::Err("no-focus"));
        run(&mut a, &[Command::Start]);
        assert_eq!(a.dispatch(Command::Start).0, Reply::Err("already-playing"));
    }

    #[test]
    fn folder_change_is_an_effect_and_invalid_paths_are_rejected() {
        let mut a = App::with_prefs("en", Some("/old"));
        assert_eq!((a.locale, a.folder.as_deref()), ("en", Some("/old")));
        assert_eq!(App::with_prefs("xx", None).locale, "de");
        let (r, fx) = a.dispatch(Command::Folder("/new".into()));
        assert_eq!((r, fx), (Reply::Ok, vec![Effect::SetFolder("/new".into())]));
        let (r, fx) = a.dispatch(Command::Folder("rel".into()));
        assert_eq!((r, fx), (Reply::Err("invalid-folder"), vec![]));
        assert_eq!(a.folder.as_deref(), Some("/new"));
        let fx = run(&mut a, &[Command::Navigate(Dir::Down), Command::Select, Command::Navigate(Dir::Down), Command::Select]);
        assert_eq!(fx, vec![Effect::ScreenChanged(Screen::Settings), Effect::PickFolder]);
    }

    #[test]
    fn quit_stops_audio_and_folder_is_stored() {
        let mut a = App::default();
        run(&mut a, &[Command::Folder("/songs".into()), Command::Select, Command::Start]);
        assert_eq!(a.folder.as_deref(), Some("/songs"));
        assert_eq!(run(&mut a, &[Command::Quit]), vec![Effect::StopAudio, Effect::Quit]);
    }
}
