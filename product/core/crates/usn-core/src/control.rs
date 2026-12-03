// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Test-automation control interface (DR-IF10 (b)): JSON lines, one command per line. The same
//! `Command` type is produced by normal UI input, so scripted runs use the user flow.
//! Transport is stdin of the process, only when started with the explicit flag
//! `--usn-control`; there is no network listener.

use serde_json::Value;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Dir {
    Up,
    Down,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Command {
    Navigate(Dir),
    Select,
    /// Page up/down in the song list.
    Page(Dir),
    /// Switch the song list between artist and title order.
    Sort,
    Start,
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
            _ => return Err(ParseError::Unknown),
        },
        "select" => Command::Select,
        "page" => match field(&v, "dir")?.as_str() {
            "up" => Command::Page(Dir::Up),
            "down" => Command::Page(Dir::Down),
            _ => return Err(ParseError::Unknown),
        },
        "sort" => Command::Sort,
        "start" => Command::Start,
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
        assert_eq!(parse(r#"{"cmd":"start"}"#), Ok(Command::Start));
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
        assert_eq!(parse(r#"{"cmd":"navigate","dir":"left"}"#), Err(ParseError::Unknown));
        assert_eq!(parse(r#"{"x":1}"#).unwrap_err().code(), "missing-cmd");
    }
}
