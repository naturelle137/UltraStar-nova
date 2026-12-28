// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Test-automation control interface (DR-IF10 (b)): JSON lines, one command per line. The same
//! `Command` type is produced by normal UI input, so scripted runs use the user flow.
//! Transport is stdin of the process, only when started with the explicit flag
//! `--usn-control`; there is no network listener.

use crate::collections::Cmd as ListCmd;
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

/// The grouping a `group` command asks for.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum GroupBy {
    None,
    By(usn_browse::Group),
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
    /// Group the song list (WP-M5-04): by artist, genre, language or decade, or not at all.
    /// `None` takes the next grouping in the cycle. In a grouped list `Page` jumps between groups.
    Group(Option<GroupBy>),
    Search(Search),
    /// Filter the song list by artist, genre, edition, tag, language and decade; an empty filter shows all.
    Filter(Filter),
    /// The player's moods of a song (#865); none: back to the automatic ones.
    Mood { song: String, moods: Option<Vec<String>> },
    /// Song list: the next player sings (turns).
    NextSinger,
    /// Song list: back to the player setup.
    Players,
    /// Scan the song folder again while the list stays on screen.
    Rescan,
    /// Song list: focus a random song within the filter and search that was not sung lately.
    Surprise,
    /// Song list: export the focused prepared song as a classic `.txt` beside its audio file (ML-A7).
    Export,
    /// Song list: the key picker (Tonart) of the focused song; with a key (-6..=6) it is set too.
    Key(Option<i8>),
    Start,
    /// Sing session (ML-C4): pause, continue at the same song time, start again from 0.
    Pause,
    Resume,
    Restart,
    Abort,
    Quit,
    /// Folder injection: a song folder path.
    Folder(String),
    /// Answer of the one-time online-lyrics question (PFS-53): `Some(on)` saves it, `None` closes the
    /// question without an answer (it is asked again at the next folder choice).
    LyricsAnswer(Option<bool>),
    Setting { key: String, value: String },
    /// Calibration screen: start (or repeat) a run, accept its proposal, leave without changing.
    Calibrate,
    Accept,
    Cancel,
    /// Collections and singing-evening lists (ML-C8): answered on every screen.
    List(ListCmd),
    /// Song list: sing the singing evening from entry `pos` (0-based), else from its first
    /// playable entry (WP-M5-03). On the result screen of an evening song, `select` on the item
    /// `evening-next` sings the next one.
    EveningStart(Option<i64>),
    /// Show only the members of a collection in the song list; no id shows all songs again.
    ShowCollection(Option<String>),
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
        "group" => Command::Group(match v.get("by").and_then(Value::as_str) {
            None => None,
            Some("none") => Some(GroupBy::None),
            Some(id) => Some(GroupBy::By(usn_browse::Group::parse(id).ok_or(ParseError::Unknown)?)),
        }),
        "rescan" => Command::Rescan,
        "surprise" => Command::Surprise,
        "export" => Command::Export,
        "key" => Command::Key(match v.get("value") {
            None => None,
            Some(n) => Some(n.as_i64().and_then(|n| i8::try_from(n).ok()).ok_or(ParseError::Unknown)?),
        }),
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
                artist: strings("artist"),
                genre: strings("genre"),
                edition: strings("edition"),
                tag: strings("tag"),
                language: strings("language"),
                mood: strings("mood"),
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
        "mood" => Command::Mood {
            song: field(&v, "song")?,
            moods: match v.get("moods") {
                None | Some(Value::Null) => None,
                Some(m) => Some(m.as_array().ok_or(ParseError::Unknown)?.iter().map(|x| x.as_str().map(String::from).ok_or(ParseError::Unknown)).collect::<Result<_, _>>()?),
            },
        },
        "setting" => Command::Setting { key: field(&v, "key")?, value: field(&v, "value")? },
        "calibrate" => Command::Calibrate,
        "accept" => Command::Accept,
        "cancel" => Command::Cancel,
        "state" => Command::State,
        "evening-start" => Command::EveningStart(v.get("pos").and_then(Value::as_i64)),
        "show-collection" => Command::ShowCollection(v.get("list").and_then(Value::as_str).map(String::from)),
        c if c == "lists" || c.starts_with("list-") || c.starts_with("catalogue-") => Command::List(list_command(c, &v)?),
        _ => return Err(ParseError::Unknown),
    })
}

/// Lists and the catalogue the store keeps. Arguments the command cannot use are not parse
/// errors: the store refuses them with its reason (`no-such-list`, `bad-position`, ...).
fn list_command(cmd: &str, v: &Value) -> Result<ListCmd, ParseError> {
    let text = |k: &str| v.get(k).and_then(Value::as_str).map(String::from);
    let int = |k: &str| v.get(k).and_then(Value::as_i64);
    let list = text("list");
    let name = text("name").unwrap_or_default();
    let song = text("song").unwrap_or_else(|| "\u{0}".into());
    Ok(match cmd {
        "lists" => ListCmd::Lists,
        "list-create" => ListCmd::Create { kind: text("kind"), name },
        "list-rename" => ListCmd::Rename { list, name },
        "list-delete" => ListCmd::Delete { list },
        "list-add" => ListCmd::Add { list, song, pos: int("pos"), has_pos: !matches!(v.get("pos"), None | Some(Value::Null)) },
        "list-remove" => ListCmd::Remove { list, song },
        "list-remove-at" => ListCmd::RemoveAt { list, pos: int("pos") },
        "list-reorder" => ListCmd::Reorder { list, src: int("src"), dst: int("dst") },
        "list-members" => ListCmd::Members { list },
        "catalogue-filter" => ListCmd::Filter(v.get("facets").cloned().unwrap_or(Value::Null)),
        "catalogue-group" => ListCmd::Group(text("by").unwrap_or_default()),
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
            parse(r#"{"cmd":"group","by":"decade"}"#),
            Ok(Command::Group(Some(GroupBy::By(usn_browse::Group::Decade))))
        );
        assert_eq!(parse(r#"{"cmd":"group"}"#), Ok(Command::Group(None)));
        assert_eq!(parse(r#"{"cmd":"group","by":"none"}"#), Ok(Command::Group(Some(GroupBy::None))));
        assert_eq!(parse(r#"{"cmd":"group","by":"mood"}"#), Err(ParseError::Unknown));
        assert_eq!(
            parse(r#"{"cmd":"filter","artist":["ABBA"],"genre":["Pop","Rock"],"decade":[1980]}"#),
            Ok(Command::Filter(Filter { artist: vec!["ABBA".into()], genre: vec!["Pop".into(), "Rock".into()], decade: vec![1980], ..Filter::default() }))
        );
        assert_eq!(parse(r#"{"cmd":"filter"}"#), Ok(Command::Filter(Filter::default())));
        assert_eq!(parse(r#"{"cmd":"search","op":"erase"}"#), Ok(Command::Search(Search::Erase)));
        assert_eq!(parse(r#"{"cmd":"search","op":"keyboard"}"#), Ok(Command::Search(Search::Keyboard)));
        assert_eq!(parse(r#"{"cmd":"search"}"#), Err(ParseError::Missing("query")));
        assert_eq!(parse(r#"{"cmd":"rescan"}"#), Ok(Command::Rescan));
        assert_eq!(parse(r#"{"cmd":"export"}"#), Ok(Command::Export));
        assert_eq!(parse(r#"{"cmd":"key"}"#), Ok(Command::Key(None)));
        assert_eq!(parse(r#"{"cmd":"key","value":-3}"#), Ok(Command::Key(Some(-3))));
        assert!(parse(r#"{"cmd":"key","value":"x"}"#).is_err() && parse(r#"{"cmd":"key","value":300}"#).is_err());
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
    fn parses_the_list_commands() {
        use ListCmd as L;
        assert_eq!(parse(r#"{"cmd":"lists"}"#), Ok(Command::List(L::Lists)));
        assert_eq!(
            parse(r#"{"cmd":"list-create","kind":"evening","name":"Fri"}"#),
            Ok(Command::List(L::Create { kind: Some("evening".into()), name: "Fri".into() }))
        );
        assert_eq!(
            parse(r#"{"cmd":"list-add","list":"L0001","song":"a/b","pos":2}"#),
            Ok(Command::List(L::Add { list: Some("L0001".into()), song: "a/b".into(), pos: Some(2), has_pos: true }))
        );
        // a position that is not an integer is present but unusable: the store says `bad-position`
        assert_eq!(
            parse(r#"{"cmd":"list-add","list":"L0001","song":"a","pos":"x"}"#),
            Ok(Command::List(L::Add { list: Some("L0001".into()), song: "a".into(), pos: None, has_pos: true }))
        );
        assert_eq!(parse(r#"{"cmd":"list-reorder","list":"L1","src":0,"dst":3}"#), Ok(Command::List(L::Reorder { list: Some("L1".into()), src: Some(0), dst: Some(3) })));
        assert_eq!(parse(r#"{"cmd":"list-members"}"#), Ok(Command::List(L::Members { list: None })));
        assert_eq!(parse(r#"{"cmd":"catalogue-group","by":"artist"}"#), Ok(Command::List(L::Group("artist".into()))));
        assert_eq!(parse(r#"{"cmd":"list-dance"}"#), Err(ParseError::Unknown));
        assert_eq!(parse(r#"{"cmd":"show-collection","list":"L0002"}"#), Ok(Command::ShowCollection(Some("L0002".into()))));
        assert_eq!(parse(r#"{"cmd":"show-collection"}"#), Ok(Command::ShowCollection(None)));
        assert_eq!(parse(r#"{"cmd":"evening-start"}"#), Ok(Command::EveningStart(None)));
        assert_eq!(parse(r#"{"cmd":"evening-start","pos":2}"#), Ok(Command::EveningStart(Some(2))));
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
