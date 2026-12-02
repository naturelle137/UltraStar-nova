// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! App state machine shared by UI input and the control interface (DR-IF10 (b)). It holds no
//! user-facing text: screens and menu items are ids that the presentation layer maps through
//! the translation catalogues (DR-IF15).

use crate::control::{Command, Dir};
use crate::score::Score;
use crate::songlist::{Chosen, SongList};
use std::time::Duration;

pub const LOCALES: [&str; 2] = ["de", "en"];
pub const FIXTURE_SONG: &str = "tone-440";

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Screen {
    Menu,
    Settings,
    Songs,
    Play,
    Result,
}

impl Screen {
    pub fn id(self) -> &'static str {
        match self {
            Screen::Menu => "menu",
            Screen::Settings => "settings",
            Screen::Songs => "songs",
            Screen::Play => "play",
            Screen::Result => "result",
        }
    }

    pub fn items(self) -> &'static [&'static str] {
        match self {
            Screen::Menu => &["play", "settings", "songs", "quit"],
            Screen::Settings => &["locale", "folder", "back"],
            Screen::Result => &["back"],
            Screen::Songs | Screen::Play => &[],
        }
    }
}

/// Side effects the host (gdext/Godot) performs after a command.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Effect {
    ScreenChanged(Screen),
    /// A song was selected (event `t_sel`).
    SongSelected { song: &'static str, rep: u64 },
    /// A song of the song list was chosen (event `t_sel`); the host loads it off the frame loop
    /// and reports back through `song_loaded` / `load_failed`.
    SongPicked { id: String, rep: u64 },
    /// The song sung from the list ends or is aborted: the host drops it.
    SongLeft,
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

#[derive(Debug)]
pub struct App {
    pub screen: Screen,
    pub focus: usize,
    pub locale: &'static str,
    pub folder: Option<String>,
    pub playing: bool,
    pub rep: u64,
    pub songs: SongList,
    pub chosen: Option<Chosen>,
    /// A chosen song is being loaded by the host.
    pub loading: bool,
    /// The play screen shows the song chosen in the list; abort and song end return to it.
    pub from_list: bool,
    /// Code why the chosen song could not be loaded (the view shows its catalogue text).
    pub load_error: Option<String>,
    /// Score of the song just sung (result screen).
    pub score: Option<Score>,
    /// Delay before a library scan starts (test hook for slow disks).
    pub scan_delay: Duration,
}

impl Default for App {
    fn default() -> Self {
        Self {
            screen: Screen::Menu,
            focus: 0,
            locale: LOCALES[0],
            folder: None,
            playing: false,
            rep: 0,
            songs: SongList::default(),
            chosen: None,
            loading: false,
            from_list: false,
            load_error: None,
            score: None,
            scan_delay: Duration::ZERO,
        }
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

    /// Back from the play screen to the song list, focus kept.
    fn leave_song(&mut self, fx: &mut Vec<Effect>) {
        self.from_list = false;
        fx.push(Effect::SongLeft);
        self.goto(Screen::Songs, fx);
    }

    /// The song reached its end: stop the audio; a song from the list returns to the list,
    /// otherwise the play screen stays.
    pub fn song_ended(&mut self) -> Vec<Effect> {
        let mut fx = Vec::new();
        self.stop(&mut fx);
        if self.from_list {
            self.leave_song(&mut fx);
        }
        fx
    }

    /// The host finished loading the chosen song: play it.
    pub fn song_loaded(&mut self) -> Vec<Effect> {
        let mut fx = Vec::new();
        if !self.loading {
            return fx;
        }
        self.loading = false;
        self.from_list = true;
        self.goto(Screen::Play, &mut fx);
        self.playing = true;
        fx.push(Effect::StartAudio);
        fx
    }

    /// The host could not load the chosen song: stay on the list and keep the code.
    pub fn load_failed(&mut self, code: &str) {
        if self.loading {
            self.loading = false;
            self.chosen = None;
            self.load_error = Some(code.to_string());
        }
    }

    /// The sung song is scored: show the result.
    pub fn show_result(&mut self, score: Score) -> Vec<Effect> {
        let mut fx = Vec::new();
        self.score = Some(score);
        self.goto(Screen::Result, &mut fx);
        fx
    }

    /// Per-frame poll of the library scan; the readiness state id when the scan finished.
    pub fn poll_songs(&mut self) -> Option<&'static str> {
        self.songs.poll()
    }

    fn songs_command(&mut self, cmd: &Command, fx: &mut Vec<Effect>) -> Option<Reply> {
        let moved = match cmd {
            Command::Navigate(Dir::Down) => self.songs.down(),
            Command::Navigate(Dir::Up) => self.songs.up(),
            Command::Page(Dir::Down) => self.songs.page_down(),
            Command::Page(Dir::Up) => self.songs.page_up(),
            Command::Sort => self.songs.toggle_sort(),
            Command::Select => {
                if self.loading {
                    return Some(Reply::Err("song-loading"));
                }
                return Some(match self.songs.choose() {
                    Ok(c) => {
                        self.rep += 1;
                        self.loading = true;
                        self.load_error = None;
                        fx.push(Effect::SongPicked { id: c.id.clone(), rep: self.rep });
                        self.chosen = Some(c);
                        Reply::Ok
                    }
                    Err(code) => Reply::Err(code),
                });
            }
            _ => return None,
        };
        Some(if moved { Reply::Ok } else { Reply::Err("no-focus") })
    }

    pub fn dispatch(&mut self, cmd: Command) -> (Reply, Vec<Effect>) {
        let mut fx = Vec::new();
        let items = self.screen.items();
        if self.screen == Screen::Songs {
            if let Some(reply) = self.songs_command(&cmd, &mut fx) {
                return (reply, fx);
            }
        }
        let reply = match cmd {
            Command::State => Reply::State,
            Command::Page(_) | Command::Sort => Reply::Err("not-on-songs-screen"),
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
                (Screen::Menu, Some("songs")) => {
                    self.songs.start(self.folder.as_deref(), self.scan_delay);
                    self.goto(Screen::Songs, &mut fx);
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
                (Screen::Settings | Screen::Result, Some("back")) => {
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
                    self.score = None;
                    fx.push(Effect::StartAudio);
                    Reply::Ok
                }
            }
            Command::Abort => {
                self.stop(&mut fx);
                self.loading = false;
                if self.from_list {
                    self.leave_song(&mut fx);
                    return (Reply::Ok, fx);
                }
                self.songs.cancel();
                self.load_error = None;
                if self.screen == Screen::Menu {
                    Reply::Ok
                } else {
                    self.goto(Screen::Menu, &mut fx);
                    Reply::Ok
                }
            }
            Command::Quit => {
                self.stop(&mut fx);
                self.loading = false;
                self.songs.cancel();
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
    fn result_screen_follows_the_song_and_leads_back_to_the_menu() {
        let mut a = App::default();
        run(&mut a, &[Command::Select, Command::Start]);
        let score = Score { points: 1, pitch_percent: 2, timing_percent: 3, notes: 4 };
        assert_eq!(a.song_ended(), vec![Effect::StopAudio]);
        assert_eq!(a.show_result(score.clone()), vec![Effect::ScreenChanged(Screen::Result)]);
        assert_eq!((a.screen, a.score.clone()), (Screen::Result, Some(score)));
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::ScreenChanged(Screen::Menu)]);
    }

    #[test]
    fn navigation_wraps() {
        let mut a = App::default();
        run(&mut a, &[Command::Navigate(Dir::Up)]);
        assert_eq!(a.focus, 3);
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
    fn song_list_screen_chooses_valid_songs_and_abort_returns_to_menu() {
        let dir = std::env::temp_dir().join(format!("usn-app-songs-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let d = dir.join("s1");
        std::fs::create_dir_all(&d).unwrap();
        std::fs::write(d.join("a.txt"), "#TITLE:T\n#ARTIST:A\n#MP3:a.wav\n#BPM:120\n#GAP:0\n: 0 4 0 la\nE\n").unwrap();
        std::fs::write(d.join("a.wav"), [0u8; 8]).unwrap();
        let mut a = App::with_prefs("en", dir.to_str());
        let fx = run(&mut a, &[Command::Navigate(Dir::Up), Command::Navigate(Dir::Up), Command::Select]);
        assert_eq!(fx, vec![Effect::ScreenChanged(Screen::Songs)]);
        assert_eq!(a.dispatch(Command::Select).0, Reply::Err("nothing-to-select")); // still scanning
        while a.poll_songs().is_none() {
            std::thread::sleep(Duration::from_millis(5));
        }
        let (r, fx) = a.dispatch(Command::Select);
        assert_eq!(r, Reply::Ok);
        let id = crate::songlist::song_id("s1");
        assert_eq!(fx, vec![Effect::SongPicked { id: id.clone(), rep: 1 }]);
        assert_eq!(a.chosen.as_ref().map(|c| c.id.as_str()), Some(id.as_str()));
        assert_eq!(a.dispatch(Command::Select).0, Reply::Err("song-loading"));
        // the host reports a failed load: the list stays, the code is kept for the view
        a.load_failed("audio-unreadable");
        assert_eq!((a.screen, a.load_error.as_deref(), a.chosen.is_none()), (Screen::Songs, Some("audio-unreadable"), true));
        assert_eq!(a.dispatch(Command::Select).0, Reply::Ok);
        assert!(a.load_error.is_none());
        // loaded: the play screen starts the song; abort and song end return to the list
        assert_eq!(a.song_loaded(), vec![Effect::ScreenChanged(Screen::Play), Effect::StartAudio]);
        assert!(a.playing && a.from_list);
        let back = vec![Effect::StopAudio, Effect::SongLeft, Effect::ScreenChanged(Screen::Songs)];
        assert_eq!(run(&mut a, &[Command::Abort]), back);
        assert!(!a.playing && a.songs.status() == &crate::songlist::Status::Ready);
        a.dispatch(Command::Select);
        a.song_loaded();
        assert_eq!(a.song_ended(), back);
        assert_eq!(a.dispatch(Command::Page(Dir::Down)).0, Reply::Ok);
        assert_eq!(run(&mut a, &[Command::Abort]), vec![Effect::ScreenChanged(Screen::Menu)]);
        assert_eq!(a.dispatch(Command::Sort).0, Reply::Err("not-on-songs-screen"));
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn quit_stops_audio_and_folder_is_stored() {
        let mut a = App::default();
        run(&mut a, &[Command::Folder("/songs".into()), Command::Select, Command::Start]);
        assert_eq!(a.folder.as_deref(), Some("/songs"));
        assert_eq!(run(&mut a, &[Command::Quit]), vec![Effect::StopAudio, Effect::Quit]);
    }
}
