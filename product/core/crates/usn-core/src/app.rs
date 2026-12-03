// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! App state machine shared by UI input and the control interface (DR-IF10 (b)). It holds no
//! user-facing text: screens and menu items are ids that the presentation layer maps through
//! the translation catalogues (DR-IF15).

use crate::control::{Command, Dir};
use crate::highscore::Highscores;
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
    /// A song of the song list was chosen (event `t_sel`); playing it is not part of the list.
    SongPicked { id: String, rep: u64 },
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
    /// Score of the song just sung (result screen).
    pub score: Option<Score>,
    /// Persistent highscores; none without a settings data directory.
    pub highscores: Option<Highscores>,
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
            score: None,
            highscores: None,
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

    /// The name entry of the result screen is open: it takes up, down, confirm and cancel.
    pub fn entering_name(&self) -> bool {
        self.screen == Screen::Result && self.highscores.as_ref().is_some_and(Highscores::entering)
    }

    /// Menu items of the current screen; none while a name is entered.
    pub fn items(&self) -> &'static [&'static str] {
        if self.entering_name() {
            &[]
        } else {
            self.screen.items()
        }
    }

    fn goto(&mut self, s: Screen, fx: &mut Vec<Effect>) {
        if let Some(h) = self.highscores.as_mut() {
            h.leave();
        }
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

    /// The sung song is scored: show the result and, for a top-list score, ask for the name.
    /// `song` is the highscore key of the sung song and voice.
    pub fn show_result(&mut self, score: Score, song: Option<&str>) -> Vec<Effect> {
        let mut fx = Vec::new();
        self.goto(Screen::Result, &mut fx);
        if let (Some(h), Some(song)) = (self.highscores.as_mut(), song) {
            h.offer(song, &score);
        }
        self.score = Some(score);
        fx
    }

    /// Per-frame poll of the library scan; the readiness state id when the scan finished.
    pub fn poll_songs(&mut self) -> Option<&'static str> {
        self.songs.poll()
    }

    fn songs_command(&mut self, cmd: &Command, fx: &mut Vec<Effect>) -> Option<Reply> {
        let moved = match cmd {
            Command::Navigate(d) if self.songs.keyboard_open() => self.songs.keyboard_move(*d),
            Command::Select if self.songs.keyboard_open() => self.songs.keyboard_press(),
            Command::Abort if self.songs.back() => true,
            Command::Search(s) => return Some(if self.songs.search(s) { Reply::Ok } else { Reply::Err("nothing-to-search") }),
            Command::Navigate(Dir::Down) => self.songs.down(),
            Command::Navigate(Dir::Up) => self.songs.up(),
            Command::Navigate(Dir::Left | Dir::Right) => false,
            Command::Page(Dir::Down) => self.songs.page_down(),
            Command::Page(Dir::Up) => self.songs.page_up(),
            Command::Sort => self.songs.toggle_sort(),
            Command::Select => {
                return Some(match self.songs.choose() {
                    Ok(c) => {
                        self.rep += 1;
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

    /// While a name is entered, up/down turn the wheel, confirm applies and cancel skips.
    fn name_command(&mut self, cmd: &Command) -> Option<Reply> {
        if !self.entering_name() {
            return None;
        }
        let h = self.highscores.as_mut()?;
        match cmd {
            Command::Navigate(d) => h.turn(matches!(d, Dir::Down | Dir::Right)),
            Command::Select => return Some(h.confirm().map_or_else(Reply::Err, |()| Reply::Ok)),
            Command::Abort => h.leave(),
            _ => return None,
        }
        Some(Reply::Ok)
    }

    pub fn dispatch(&mut self, cmd: Command) -> (Reply, Vec<Effect>) {
        let mut fx = Vec::new();
        let items = self.screen.items();
        if self.screen == Screen::Songs {
            if let Some(reply) = self.songs_command(&cmd, &mut fx) {
                return (reply, fx);
            }
        }
        if let Some(reply) = self.name_command(&cmd) {
            return (reply, fx);
        }
        let reply = match cmd {
            Command::State => Reply::State,
            Command::Page(_) | Command::Sort | Command::Search(_) => Reply::Err("not-on-songs-screen"),
            Command::Navigate(d) => {
                if items.is_empty() {
                    Reply::Err("no-focus")
                } else {
                    let n = items.len();
                    match d {
                        Dir::Down => self.focus = (self.focus + 1) % n,
                        Dir::Up => self.focus = (self.focus + n - 1) % n,
                        Dir::Left | Dir::Right => return (Reply::Err("no-focus"), fx),
                    }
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
                self.songs.cancel();
                if self.screen == Screen::Menu {
                    Reply::Ok
                } else {
                    self.goto(Screen::Menu, &mut fx);
                    Reply::Ok
                }
            }
            Command::Quit => {
                self.stop(&mut fx);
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
    use crate::control::Search;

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
        assert_eq!(a.show_result(score.clone(), None), vec![Effect::ScreenChanged(Screen::Result)]);
        assert_eq!((a.screen, a.score.clone()), (Screen::Result, Some(score)));
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::ScreenChanged(Screen::Menu)]);
    }

    #[test]
    fn a_top_score_asks_for_a_name_before_the_menu_items() {
        let dir = std::env::temp_dir().join(format!("usn-app-hs-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let song = "a".repeat(64);
        let score = Score { points: 7, pitch_percent: 0, timing_percent: 0, notes: 1 };
        let mut a = App { highscores: Some(Highscores::open(&dir)), ..App::default() };
        a.show_result(score.clone(), Some(&song));
        assert!(a.entering_name() && a.items().is_empty());
        assert_eq!(run(&mut a, &[Command::Select]), vec![]); // appends "A"
        run(&mut a, &[Command::Navigate(Dir::Up), Command::Select]); // "done" is one step back
        assert!(!a.entering_name());
        assert_eq!(a.highscores.as_ref().unwrap().view(&song)["top"][0]["name"], "A");
        // cancel skips the entry and stays on the result; a second cancel leaves
        a.show_result(score, Some(&song));
        assert_eq!(run(&mut a, &[Command::Abort]), vec![]);
        assert_eq!((a.screen, a.entering_name()), (Screen::Result, false));
        assert_eq!(run(&mut a, &[Command::Abort]), vec![Effect::ScreenChanged(Screen::Menu)]);
        std::fs::remove_dir_all(&dir).unwrap();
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
        assert_eq!(a.dispatch(Command::Page(Dir::Down)).0, Reply::Ok);
        // cancel closes the keyboard, then clears the search, then leaves the list
        run(&mut a, &[Command::Search(Search::Keyboard), Command::Select]); // types "a"
        assert!(a.songs.keyboard_open());
        assert_eq!(run(&mut a, &[Command::Abort]), vec![]);
        assert!(!a.songs.keyboard_open() && a.songs.query() == "a");
        assert_eq!(run(&mut a, &[Command::Abort]), vec![]);
        assert_eq!((a.songs.query(), a.screen), ("", Screen::Songs));
        assert_eq!(run(&mut a, &[Command::Abort]), vec![Effect::ScreenChanged(Screen::Menu)]);
        assert_eq!(a.dispatch(Command::Sort).0, Reply::Err("not-on-songs-screen"));
        assert_eq!(a.dispatch(Command::Search(Search::Erase)).0, Reply::Err("not-on-songs-screen"));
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
