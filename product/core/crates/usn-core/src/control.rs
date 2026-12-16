// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Test-automation control interface (DR-IF10 (b)): JSON lines, one command per line. The same
//! `Command` type is produced by normal UI input, so scripted runs use the user flow.
//! Transport is stdin of the process, only when started with the explicit flag
//! `--usn-control`; there is no network listener.

use serde_json::Value;
use usn_library::filter::Filter;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Dir {
    Up,
    Down,
    Left,
    Right,
}

/// Search of the song list.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Search {
    /// Replace the query.
    Query(String),
    Type(char),
    Erase,
    /// Open or close the on-screen keyboard.
    Keyboard,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Command {
    Navigate(Dir),
    Select,
    Voice(String),
    /// Page up/down in the song list.
    Page(Dir),
    /// Switch the song list to the next order (artist, title, recently added; best match
    /// while searching).
    Sort,
    Search(Search),
    /// Filter the song list by genre, edition, tag, language and decade; an empty filter shows all.
    Filter(Filter),
    /// Song list: the next player sings (turns).
    NextSinger,
    /// Song list: back to the player setup.
    Players,
    /// Scan the song folder again while the list stays on screen.
    Rescan,
    /// Song list: export the focused prepared song as a classic `.txt` beside its audio file (ML-A7).
    Export,
    Start,
    /// Sing session (ML-C4): pause, continue at the same song time, start again from 0.
    Pause,
    Resume,
    Restart,
    Abort,
    Quit,
    /// Folder injection: a song folder path.
    Folder(String),
    Setting { key: String, value: String },
    /// Calibration screen: start (or repeat) a run, accept its proposal, leave without changing.
    Calibrate,
    Accept,
    Cancel,
    /// State query.
    State,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ParseError {
    Json,
    Unknown,
    Missing(&'static str),
}

impl ParseError {
    pub fn code(&self) -> String {
        match self {
            ParseError::Json => "bad-json".into(),
            ParseError::Unknown => "unknown-command".into(),
            ParseError::Missing(f) => format!("missing-{f}"),
        }
    }
}

fn field(v: &Value, name: &'static str) -> Result<String, ParseError> {
    v.get(name).and_then(Value::as_str).map(String::from).ok_or(ParseError::Missing(name))
}

pub fn parse(line: &str) -> Result<Command, ParseError> {
    let v: Value = serde_json::from_str(line).map_err(|_| ParseError::Json)?;
    Ok(match field(&v, "cmd")?.as_str() {
        "navigate" => match field(&v, "dir")?.as_str() {
            "up" => Command::Navigate(Dir::Up),
            "down" => Command::Navigate(Dir::Down),
            "left" => Command::Navigate(Dir::Left),
            "right" => Command::Navigate(Dir::Right),
            _ => return Err(ParseError::Unknown),
        },
        "select" => Command::Select,
        "voice" => Command::Voice(field(&v, "voice")?),
        "page" => match field(&v, "dir")?.as_str() {
            "up" => Command::Page(Dir::Up),
            "down" => Command::Page(Dir::Down),
            _ => return Err(ParseError::Unknown),
        },
        "sort" => Command::Sort,
        "rescan" => Command::Rescan,
        "export" => Command::Export,
        "next-singer" => Command::NextSinger,
        "players" => Command::Players,
        "search" => Command::Search(match v.get("op").and_then(Value::as_str) {
            None => Search::Query(field(&v, "query")?),
            Some("type") => Search::Type(field(&v, "char")?.chars().next().ok_or(ParseError::Missing("char"))?),
            Some("erase") => Search::Erase,
            Some("keyboard") => Search::Keyboard,
            Some(_) => return Err(ParseError::Unknown),
        }),
        "filter" => {
            let strings = |k: &str| -> Vec<String> {
                v.get(k).and_then(Value::as_array).map_or(Vec::new(), |a| a.iter().filter_map(Value::as_str).map(String::from).collect())
            };
            let decade = v.get("decade").and_then(Value::as_array).map_or(Vec::new(), |a| {
                a.iter().filter_map(Value::as_i64).filter_map(|d| i32::try_from(d).ok()).collect()
            });
            Command::Filter(Filter {
                genre: strings("genre"),
                edition: strings("edition"),
                tag: strings("tag"),
                language: strings("language"),
                decade,
            })
        }
        "start" => Command::Start,
        "pause" => Command::Pause,
        "resume" => Command::Resume,
        "restart" => Command::Restart,
        "abort" => Command::Abort,
        "quit" => Command::Quit,
        "folder" => Command::Folder(field(&v, "path")?),
        "setting" => Command::Setting { key: field(&v, "key")?, value: field(&v, "value")? },
        "calibrate" => Command::Calibrate,
        "accept" => Command::Accept,
        "cancel" => Command::Cancel,
        "state" => Command::State,
        _ => return Err(ParseError::Unknown),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_every_command() {
        assert_eq!(parse(r#"{"cmd":"navigate","dir":"down"}"#), Ok(Command::Navigate(Dir::Down)));
        assert_eq!(parse(r#"{"cmd":"navigate","dir":"up"}"#), Ok(Command::Navigate(Dir::Up)));
        assert_eq!(parse(r#"{"cmd":"select"}"#), Ok(Command::Select));
        assert_eq!(parse(r#"{"cmd":"page","dir":"up"}"#), Ok(Command::Page(Dir::Up)));
        assert_eq!(parse(r#"{"cmd":"sort"}"#), Ok(Command::Sort));
        assert_eq!(parse(r#"{"cmd":"search","query":"ab"}"#), Ok(Command::Search(Search::Query("ab".into()))));
        assert_eq!(parse(r#"{"cmd":"search","op":"type","char":"x"}"#), Ok(Command::Search(Search::Type('x'))));
        assert_eq!(
            parse(r#"{"cmd":"filter","genre":["Pop","Rock"],"decade":[1980]}"#),
            Ok(Command::Filter(Filter { genre: vec!["Pop".into(), "Rock".into()], decade: vec![1980], ..Filter::default() }))
        );
        assert_eq!(parse(r#"{"cmd":"filter"}"#), Ok(Command::Filter(Filter::default())));
        assert_eq!(parse(r#"{"cmd":"search","op":"erase"}"#), Ok(Command::Search(Search::Erase)));
        assert_eq!(parse(r#"{"cmd":"search","op":"keyboard"}"#), Ok(Command::Search(Search::Keyboard)));
        assert_eq!(parse(r#"{"cmd":"search"}"#), Err(ParseError::Missing("query")));
        assert_eq!(parse(r#"{"cmd":"rescan"}"#), Ok(Command::Rescan));
        assert_eq!(parse(r#"{"cmd":"export"}"#), Ok(Command::Export));
        assert_eq!(parse(r#"{"cmd":"next-singer"}"#), Ok(Command::NextSinger));
        assert_eq!(parse(r#"{"cmd":"players"}"#), Ok(Command::Players));
        assert_eq!(parse(r#"{"cmd":"start"}"#), Ok(Command::Start));
        assert_eq!(parse(r#"{"cmd":"pause"}"#), Ok(Command::Pause));
        assert_eq!(parse(r#"{"cmd":"resume"}"#), Ok(Command::Resume));
        assert_eq!(parse(r#"{"cmd":"restart"}"#), Ok(Command::Restart));
        assert_eq!(parse(r#"{"cmd":"abort"}"#), Ok(Command::Abort));
        assert_eq!(parse(r#"{"cmd":"quit"}"#), Ok(Command::Quit));
        assert_eq!(parse(r#"{"cmd":"folder","path":"/x"}"#), Ok(Command::Folder("/x".into())));
        assert_eq!(
            parse(r#"{"cmd":"setting","key":"locale","value":"en"}"#),
            Ok(Command::Setting { key: "locale".into(), value: "en".into() })
        );
        assert_eq!(parse(r#"{"cmd":"calibrate"}"#), Ok(Command::Calibrate));
        assert_eq!(parse(r#"{"cmd":"accept"}"#), Ok(Command::Accept));
        assert_eq!(parse(r#"{"cmd":"cancel"}"#), Ok(Command::Cancel));
        assert_eq!(parse(r#"{"cmd":"state"}"#), Ok(Command::State));
    }

    #[test]
    fn rejects_malformed_input_with_codes() {
        assert_eq!(parse("nope"), Err(ParseError::Json));
        assert_eq!(parse(r#"{"cmd":"dance"}"#), Err(ParseError::Unknown));
        assert_eq!(parse(r#"{"cmd":"navigate"}"#), Err(ParseError::Missing("dir")));
        assert_eq!(parse(r#"{"cmd":"navigate","dir":"back"}"#), Err(ParseError::Unknown));
        assert_eq!(parse(r#"{"x":1}"#).unwrap_err().code(), "missing-cmd");
    }
}
