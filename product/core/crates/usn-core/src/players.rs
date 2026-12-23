// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Player setup before the song selection (UID-S5): mode (Players or Open Mic), 1..4 players with
//! name, colour and avatar, whose turn it is, and the cursor of the setup screen. With two or more
//! players two sing at once (a duet: one microphone channel or device lane each); more than two
//! take turns pair by pair. Usable with the directions, confirm and cancel only.
//! No user-facing text: only ids and player names; the fallback name comes from the host.

use crate::control::Dir;
use crate::highscore::Wheel;
use crate::party::{self, Kind, RoundType, Source};
use serde_json::{json, Value};

pub const MAX_PLAYERS: usize = 4;
/// UID-C1..C4; the shape of a player is bound to the colour.
pub const COLOURS: [&str; MAX_PLAYERS] = ["turquoise", "red", "yellow", "violet"];
pub const AVATARS: [&str; 8] = ["comet", "planet", "rocket", "moon", "note", "robot", "cat", "ghost"];
const FIELDS: [&str; 4] = ["name", "colour", "avatar", "difficulty"];
pub const DIFFICULTIES: [&str; 3] = ["easy", "normal", "hard"];

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Player {
    pub name: String,
    /// Index into [`COLOURS`].
    pub colour: usize,
    /// Index into [`AVATARS`].
    pub avatar: usize,
}

/// What is persisted (`players.json`). The profiles beyond `count` are kept for the run, so
/// lowering the count and raising it again loses nothing; their colours stay a permutation.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Roster {
    pub open_mic: bool,
    pub count: usize,
    pub profiles: [Player; MAX_PLAYERS],
}

impl Default for Roster {
    fn default() -> Self {
        Self { open_mic: false, count: 1, profiles: std::array::from_fn(|i| Player { name: String::new(), colour: i, avatar: i }) }
    }
}

impl Roster {
    /// The stored players; none when the count or a value is invalid or a colour is shared.
    pub fn new(open_mic: bool, players: Vec<Player>) -> Option<Roster> {
        let count = players.len();
        let valid = |p: &Player| p.colour < COLOURS.len() && p.avatar < AVATARS.len() && p.name.chars().count() <= crate::highscore::NAME_MAX;
        let unique = players.iter().enumerate().all(|(i, p)| players[..i].iter().all(|q| q.colour != p.colour));
        if !(1..=MAX_PLAYERS).contains(&count) || !players.iter().all(valid) || !unique {
            return None;
        }
        let mut free: Vec<usize> = (0..COLOURS.len()).filter(|c| players.iter().all(|p| p.colour != *c)).collect();
        let mut r = Roster { open_mic, count, ..Roster::default() };
        for (i, slot) in r.profiles.iter_mut().enumerate() {
            match players.get(i) {
                Some(p) => *slot = p.clone(),
                None => slot.colour = free.remove(0),
            }
        }
        Some(r)
    }

    pub fn players(&self) -> &[Player] {
        &self.profiles[..self.count]
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Row {
    Mode,
    /// Party: teams or players.
    Kind,
    Count,
    /// Party: number of rounds.
    Rounds,
    /// Party: the type of every round.
    Type,
    /// Party: where the songs come from.
    Songs,
    Player(usize),
    /// Party: go on with the evening in progress.
    Resume,
    Continue,
}

/// What a confirm or direction on the setup screen did.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Outcome {
    Moved,
    /// The persisted values changed.
    Changed,
    /// Continue to the song selection (Party: start a new evening).
    Continue,
    /// Party: go on with the evening in progress.
    Resume,
}

#[derive(Debug, Clone)]
pub struct Setup {
    pub roster: Roster,
    /// Index of the player who sings next (or is singing).
    pub turn: usize,
    /// Localized fallback of an empty name, `%d` is the player number (set by the host).
    pub default_name: String,
    /// The microphone channels are split between two players (settings): two can sing at once.
    pub split: bool,
    /// Party mode: what the setup chose.
    pub party: party::Config,
    /// Party: the Duell being sung (entrant indexes of the two channels); both sing at once.
    pub duell: Option<[usize; 2]>,
    /// Party: an evening is in progress and can be resumed.
    pub resumable: bool,
    /// Party: the song sources the setup steps through (the evening list, collections, pick).
    pub sources: Vec<Source>,
    /// Localized fallback of an empty team name, `%d` is the team number (set by the host).
    pub default_team_name: String,
    pub difficulties: [&'static str; MAX_PLAYERS],
    pub difficulty_initialized: bool,
    row: usize,
    field: usize,
    wheel: Option<Wheel>,
}

impl Default for Setup {
    fn default() -> Self {
        let mut s = Setup { roster: Roster::default(), turn: 0, default_name: "P%d".into(), split: false,
            party: party::Config::default(), duell: None, resumable: false, sources: vec![Source::Evening, Source::Pick], default_team_name: "T%d".into(),
            difficulties: ["normal"; MAX_PLAYERS], difficulty_initialized: false,
            row: 0, field: 0, wheel: None };
        s.open();
        s
    }
}

impl Setup {
    fn rows(&self) -> Vec<Row> {
        let mut rows = vec![Row::Mode];
        if self.party.selected {
            rows.extend([Row::Kind, Row::Count, Row::Rounds, Row::Type, Row::Songs]);
            rows.extend((0..self.count()).map(Row::Player));
            if self.resumable {
                rows.push(Row::Resume);
            }
        } else if !self.roster.open_mic {
            rows.push(Row::Count);
            rows.extend((0..self.roster.count).map(Row::Player));
        }
        rows.push(Row::Continue);
        rows
    }

    /// Players or entrants of the mode.
    pub fn count(&self) -> usize {
        if self.party.selected { self.party.count } else { self.roster.count }
    }

    fn at(&self) -> Row {
        self.rows()[self.row]
    }

    /// Take the stored players; the cursor follows the rows of their mode.
    pub fn load(&mut self, roster: Roster) {
        self.roster = roster;
        self.turn = 0;
        self.open();
    }

    /// The screen was entered: one confirm continues.
    pub fn open(&mut self) {
        self.wheel = None;
        self.field = 0;
        self.row = self.rows().len() - 1;
        self.turn %= self.count();
        self.duell = None;
        self.next_turn_if_stale();
    }

    pub fn editing_name(&self) -> bool {
        self.wheel.is_some()
    }

    /// Cancel on an open name wheel closes it without a change.
    pub fn close_wheel(&mut self) -> bool {
        self.wheel.take().is_some()
    }

    pub fn display_name(&self, i: usize) -> String {
        let name = self.roster.profiles[i].name.trim();
        let fallback = if self.party.selected && self.party.kind == Kind::Teams { &self.default_team_name } else { &self.default_name };
        if name.is_empty() { fallback.replace("%d", &(i + 1).to_string()) } else { name.to_string() }
    }

    /// The name of the current singer; none in Open Mic.
    pub fn singer_name(&self) -> Option<String> {
        (!self.roster.open_mic).then(|| self.display_name(self.turn))
    }

    /// Two players sing at once: there are two and the microphone channels are split.
    pub fn duet(&self) -> bool {
        self.duell.is_some() || (!self.roster.open_mic && !self.party.selected && self.roster.count > 1 && self.split)
    }

    /// Index of the second singer of a duet.
    pub fn partner(&self) -> Option<usize> {
        match self.duell {
            Some(d) => Some(d[1]),
            None => self.duet().then(|| (self.turn + 1) % self.roster.count),
        }
    }

    /// The name of the second singer of a duet.
    pub fn partner_name(&self) -> Option<String> {
        self.partner().map(|i| self.display_name(i))
    }

    /// There is somebody else to choose: more players than sing at once.
    pub fn takes_turns(&self) -> bool {
        !self.roster.open_mic && !self.party.selected && self.roster.count > if self.duet() { 2 } else { 1 }
    }

    /// Two in a duet are player 1 and 2 (a turn left over from a larger round is reset).
    pub fn next_turn_if_stale(&mut self) {
        if self.duell.is_none() && self.duet() && !self.takes_turns() {
            self.turn = 0;
        }
    }

    /// The next singer, or the next pair in a duet; two in a duet are always player 1 and 2.
    pub fn next_turn(&mut self) {
        if self.party.selected {
            return;
        }
        let step = if self.duet() { 2 } else { 1 };
        if self.takes_turns() {
            self.turn = (self.turn + step) % self.roster.count;
        } else if self.duet() {
            self.turn = 0;
        }
    }

    pub fn navigate(&mut self, d: Dir) -> Outcome {
        let forward = matches!(d, Dir::Down | Dir::Right);
        if let Some(w) = self.wheel.as_mut() {
            w.turn(forward);
            return Outcome::Moved;
        }
        let n = self.rows().len();
        match d {
            Dir::Up => self.row = (self.row + n - 1) % n,
            Dir::Down => self.row = (self.row + 1) % n,
            Dir::Left | Dir::Right => match self.at() {
                Row::Mode => return self.toggle_mode(!forward),
                Row::Count => {
                    let c = self.count();
                    let min = if self.party.selected { party::MIN_ENTRANTS } else { 1 };
                    return self.set_count(if forward { (c + 1).min(MAX_PLAYERS) } else { (c - 1).max(min) });
                }
                Row::Kind => return self.toggle_kind(),
                Row::Rounds => return self.step_rounds(forward),
                Row::Type => return self.step_type(forward),
                Row::Songs => return self.step_source(forward),
                Row::Player(_) => self.field = (self.field + if forward { 1 } else { self.fields() - 1 }) % self.fields(),
                Row::Resume | Row::Continue => {}
            },
        }
        Outcome::Moved
    }

    pub fn confirm(&mut self) -> Result<Outcome, &'static str> {
        let row = self.at();
        if let Some(w) = self.wheel.as_mut() {
            let Row::Player(i) = row else { return Err("no-name-entry") };
            if !w.confirm()? {
                return Ok(Outcome::Moved);
            }
            self.roster.profiles[i].name = w.name.trim().to_string();
            self.wheel = None;
            return Ok(Outcome::Changed);
        }
        Ok(match row {
            Row::Mode => self.toggle_mode(false),
            Row::Count if self.party.selected => self.set_count(if self.party.count >= MAX_PLAYERS { party::MIN_ENTRANTS } else { self.party.count + 1 }),
            Row::Count => self.set_count(self.roster.count % MAX_PLAYERS + 1),
            Row::Kind => self.toggle_kind(),
            Row::Rounds => self.step_rounds(true),
            Row::Type => self.step_type(true),
            Row::Songs => self.step_source(true),
            Row::Resume => Outcome::Resume,
            Row::Player(i) => match FIELDS[self.field] {
                "name" => {
                    self.wheel = Some(Wheel::new(&self.roster.profiles[i].name));
                    Outcome::Moved
                }
                "colour" => {
                    self.next_colour(i);
                    Outcome::Changed
                }
                "difficulty" => {
                    let current = DIFFICULTIES.iter().position(|d| *d == self.difficulties[i]).unwrap_or(1);
                    self.difficulties[i] = DIFFICULTIES[(current + 1) % DIFFICULTIES.len()];
                    Outcome::Moved
                }
                _ => {
                    let p = &mut self.roster.profiles[i];
                    p.avatar = (p.avatar + 1) % AVATARS.len();
                    Outcome::Changed
                }
            },
            Row::Continue => Outcome::Continue,
        })
    }

    /// Players, then Open Mic, then Party, then Players again (`back` steps the other way).
    fn toggle_mode(&mut self, back: bool) -> Outcome {
        let now = if self.party.selected { 2 } else { usize::from(self.roster.open_mic) };
        let next = (now + if back { 2 } else { 1 }) % 3;
        self.roster.open_mic = next == 1;
        self.party.selected = next == 2;
        self.turn %= self.count();
        self.field %= self.fields();
        Outcome::Changed
    }

    /// Fields of a player row: name, colour, avatar and difficulty, in every mode.
    fn fields(&self) -> usize {
        FIELDS.len()
    }

    fn toggle_kind(&mut self) -> Outcome {
        self.party.kind = if self.party.kind == Kind::Players { Kind::Teams } else { Kind::Players };
        Outcome::Changed
    }

    fn step_rounds(&mut self, forward: bool) -> Outcome {
        let n = party::ROUNDS.len();
        self.party.rounds = (self.party.rounds + if forward { 1 } else { n - 1 }) % n;
        Outcome::Changed
    }

    /// Round types in order; a Medley draws its songs itself, so it leaves "pick in the list" out.
    fn step_type(&mut self, forward: bool) -> Outcome {
        let n = party::TYPES.len();
        let at = party::TYPES.iter().position(|t| *t == self.party.round_type).unwrap_or(0);
        self.party.round_type = party::TYPES[(at + if forward { 1 } else { n - 1 }) % n];
        if self.party.round_type == RoundType::Medley && self.party.source == Source::Pick {
            self.party.source = Source::Evening;
        }
        Outcome::Changed
    }

    fn step_source(&mut self, forward: bool) -> Outcome {
        let medley = self.party.round_type == RoundType::Medley;
        let sources: Vec<&Source> = self.sources.iter().filter(|s| !(medley && **s == Source::Pick)).collect();
        let n = sources.len();
        let at = sources.iter().position(|s| **s == self.party.source).unwrap_or(0);
        self.party.source = sources[(at + if forward { 1 } else { n - 1 }) % n].clone();
        Outcome::Changed
    }

    fn set_count(&mut self, count: usize) -> Outcome {
        if count == self.count() {
            return Outcome::Moved;
        }
        if self.party.selected {
            self.party.count = count;
        } else {
            self.roster.count = count;
        }
        self.turn %= count;
        Outcome::Changed
    }

    /// The next colour; its owner takes the old one, so no two players share a colour.
    fn next_colour(&mut self, i: usize) {
        let old = self.roster.profiles[i].colour;
        let new = (old + 1) % COLOURS.len();
        for p in &mut self.roster.profiles {
            if p.colour == new {
                p.colour = old;
            }
        }
        self.roster.profiles[i].colour = new;
    }

    fn player_json(&self, i: usize) -> Value {
        let p = &self.roster.profiles[i];
        json!({"name": p.name, "label": self.display_name(i), "colour": COLOURS[p.colour], "avatar": AVATARS[p.avatar], "difficulty": self.difficulties[i]})
    }

    /// State of the setup, the turn order and the screen cursor for the view and the state query.
    pub fn view(&self) -> Value {
        let (row, index) = match self.at() {
            Row::Mode => ("mode", 0),
            Row::Kind => ("kind", 0),
            Row::Count => ("count", 0),
            Row::Rounds => ("rounds", 0),
            Row::Type => ("type", 0),
            Row::Songs => ("songs", 0),
            Row::Player(i) => ("player", i),
            Row::Resume => ("resume", 0),
            Row::Continue => ("continue", 0),
        };
        json!({
            "mode": if self.party.selected { "party" } else if self.roster.open_mic { "open-mic" } else { "players" },
            "party": {"split": self.split, "kind": self.party.kind.id(), "rounds": self.party.round_count(), "type": self.party.round_type.id(), "source": self.party.source.id(),
                "collection": match &self.party.source { Source::Collection(c) => Some(c.as_str()), _ => None }, "resumable": self.resumable},
            "players": (0..self.count()).map(|i| self.player_json(i)).collect::<Vec<_>>(),
            "turn": self.turn,
            "singer": (!self.roster.open_mic).then(|| self.player_json(self.turn)),
            "partner": self.partner().map(|i| self.player_json(i)),
            "takes_turns": self.takes_turns(),
            "row": row,
            "index": index,
            "field": FIELDS[self.field],
            "wheel": self.wheel.as_ref().map(Wheel::view),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn go(s: &mut Setup, d: Dir, times: usize) {
        for _ in 0..times {
            s.navigate(d);
        }
    }

    #[test]
    fn each_player_can_choose_a_separate_difficulty() {
        let mut s = Setup::default();
        s.difficulties = ["hard"; MAX_PLAYERS];
        s.roster.count = 2;
        s.open();
        s.navigate(Dir::Up);
        for _ in 0..3 { s.navigate(Dir::Right); }
        assert_eq!(s.view()["field"], "difficulty");
        s.confirm().unwrap();
        assert_eq!(s.difficulties[..2], ["hard", "easy"]);
        assert_eq!(s.view()["players"][1]["difficulty"], "easy");
    }

    #[test]
    fn the_party_rows_show_and_change_the_difficulty_of_each_entrant() {
        let mut s = Setup::default();
        s.party.selected = true;
        s.open();
        while s.view()["row"] != "player" { s.navigate(Dir::Down); }
        for _ in 0..3 { s.navigate(Dir::Right); }
        assert_eq!(s.view()["field"], "difficulty");
        assert_eq!((s.view()["players"][0]["difficulty"].clone(), s.confirm()), (json!("normal"), Ok(Outcome::Moved)));
        assert_eq!(s.view()["players"][0]["difficulty"], "hard");
        go(&mut s, Dir::Down, 1);
        assert_eq!((s.view()["field"].clone(), s.view()["players"][1]["difficulty"].clone()), (json!("difficulty"), json!("normal")));
        s.confirm().unwrap();
        s.confirm().unwrap();
        s.confirm().unwrap();
        assert_eq!(s.difficulties[..2], ["hard", "normal"], "each entrant has a value of its own");
        s.navigate(Dir::Right);
        assert_eq!(s.view()["field"], "name", "the fields wrap around: name, colour, avatar, difficulty");
    }

    #[test]
    fn one_confirm_continues_with_the_saved_setup() {
        let mut s = Setup::default();
        assert_eq!(s.confirm(), Ok(Outcome::Continue));
    }

    #[test]
    fn loading_open_mic_keeps_the_cursor_on_a_row() {
        let mut s = Setup::default();
        s.load(Roster { open_mic: true, ..Roster::default() });
        assert_eq!(s.view()["row"], "continue");
    }

    #[test]
    fn colours_stay_unique_and_the_count_stays_in_range() {
        let mut s = Setup::default();
        go(&mut s, Dir::Down, 2); // continue wraps to mode, then count
        assert_eq!(s.view()["row"], "count");
        go(&mut s, Dir::Left, 2);
        assert_eq!(s.roster.count, 1);
        go(&mut s, Dir::Right, 9);
        assert_eq!(s.roster.count, 4);
        go(&mut s, Dir::Down, 1);
        go(&mut s, Dir::Right, 1);
        assert_eq!((s.view()["row"].clone(), s.view()["field"].clone()), (json!("player"), json!("colour")));
        for _ in 0..7 {
            s.confirm().unwrap();
            let mut used: Vec<_> = s.roster.profiles.iter().map(|p| p.colour).collect();
            used.sort_unstable();
            assert_eq!(used, [0, 1, 2, 3]);
        }
    }

    #[test]
    fn the_name_wheel_edits_and_cancel_keeps_the_name() {
        let mut s = Setup::default();
        go(&mut s, Dir::Up, 1);
        assert_eq!(s.confirm(), Ok(Outcome::Moved)); // opens the wheel on "A"
        assert_eq!(s.confirm(), Ok(Outcome::Moved));
        go(&mut s, Dir::Left, 1); // "done"
        assert_eq!(s.confirm(), Ok(Outcome::Changed));
        assert_eq!((s.roster.profiles[0].name.as_str(), s.editing_name()), ("A", false));
        s.confirm().unwrap();
        s.confirm().unwrap();
        assert!(s.close_wheel());
        assert_eq!(s.roster.profiles[0].name, "A");
    }

    #[test]
    fn two_sing_at_once_pairs_take_turns_and_open_mic_has_none() {
        let mut s = Setup { default_name: "Spieler %d".into(), ..Setup::default() };
        s.next_turn();
        assert_eq!((s.turn, s.singer_name().as_deref(), s.partner()), (0, Some("Spieler 1"), None));
        s.roster.count = 2;
        // an unsplit microphone: two take turns
        assert_eq!((s.duet(), s.takes_turns()), (false, true));
        s.next_turn();
        assert_eq!(s.turn, 1);
        s.split = true;
        assert_eq!((s.duet(), s.takes_turns(), s.partner_name().as_deref()), (true, false, Some("Spieler 1")));
        s.next_turn();
        assert_eq!((s.turn, s.partner_name().as_deref()), (0, Some("Spieler 2")));
        s.roster.count = 3;
        s.next_turn();
        assert_eq!((s.turn, s.partner()), (2, Some(0)));
        s.next_turn();
        assert_eq!((s.turn, s.partner()), (1, Some(2)));
        s.roster.open_mic = true;
        assert_eq!((s.takes_turns(), s.singer_name(), s.partner()), (false, None, None));
    }

    #[test]
    fn the_mode_steps_through_players_open_mic_and_party_and_party_has_its_own_rows() {
        let mut s = Setup::default();
        go(&mut s, Dir::Down, 1); // continue wraps to the mode row
        assert_eq!(s.view()["mode"], "players");
        go(&mut s, Dir::Right, 2);
        assert_eq!((s.view()["mode"].clone(), s.party.selected, s.roster.open_mic), (json!("party"), true, false));
        go(&mut s, Dir::Right, 1);
        assert_eq!((s.view()["mode"].clone(), s.party.selected), (json!("players"), false));
        go(&mut s, Dir::Left, 1);
        assert_eq!(s.view()["mode"], "party");
        // rows: mode, kind, count, rounds, type, songs, two entrants, continue
        let rows: Vec<_> = (0..9).map(|_| { let r = s.view()["row"].clone(); s.navigate(Dir::Down); r }).collect();
        assert_eq!(rows, ["mode", "kind", "count", "rounds", "type", "songs", "player", "player", "continue"].map(|r| json!(r)));
        assert_eq!(s.view()["players"].as_array().unwrap().len(), 2, "an evening has 2..4 entrants");
        s.resumable = true;
        assert!(s.view()["party"]["resumable"].as_bool().unwrap());
        go(&mut s, Dir::Up, 2); // from the mode row: continue, then resume
        assert_eq!((s.view()["row"].clone(), s.confirm()), (json!("resume"), Ok(Outcome::Resume)));
    }

    #[test]
    fn party_kind_count_rounds_and_songs_are_stepped_within_their_range() {
        let mut s = Setup::default();
        s.party.selected = true;
        s.sources = vec![Source::Evening, Source::Collection("L0001".into()), Source::Pick];
        s.open();
        go(&mut s, Dir::Down, 2); // kind
        assert_eq!(s.confirm(), Ok(Outcome::Changed));
        assert_eq!((s.party.kind, s.display_name(0)), (Kind::Teams, "T1".to_string()));
        go(&mut s, Dir::Down, 1); // count: 2 .. 4, the left end stays at 2
        go(&mut s, Dir::Left, 3);
        assert_eq!(s.party.count, 2);
        go(&mut s, Dir::Right, 9);
        assert_eq!((s.party.count, s.roster.count), (4, 1), "the players of the other mode keep their count");
        go(&mut s, Dir::Down, 1); // rounds 3 -> 5 -> 7 -> 3
        go(&mut s, Dir::Right, 2);
        assert_eq!(s.party.round_count(), 7);
        go(&mut s, Dir::Right, 1);
        assert_eq!(s.party.round_count(), 3);
        go(&mut s, Dir::Down, 1); // type: Duell -> Staffel -> Medley -> Blind -> Duell, and back
        assert_eq!(s.view()["party"]["type"], "duell");
        go(&mut s, Dir::Right, 3);
        assert_eq!(s.view()["party"]["type"], "blind");
        go(&mut s, Dir::Right, 1);
        assert_eq!(s.party.round_type, RoundType::Duell);
        go(&mut s, Dir::Left, 1);
        assert_eq!(s.party.round_type, RoundType::Blind);
        go(&mut s, Dir::Left, 1);
        assert_eq!(s.party.round_type, RoundType::Medley);
        s.party.round_type = RoundType::Duell;
        go(&mut s, Dir::Down, 1); // songs: evening -> collection -> pick -> evening, and back
        go(&mut s, Dir::Right, 1);
        assert_eq!(s.party.source, Source::Collection("L0001".into()));
        go(&mut s, Dir::Right, 2);
        assert_eq!(s.party.source, Source::Evening);
        go(&mut s, Dir::Left, 1);
        assert_eq!(s.party.source, Source::Pick);
    }

    #[test]
    fn a_duell_makes_two_sing_at_once_whatever_the_microphone_and_ends_with_the_round() {
        let mut s = Setup::default();
        s.party.selected = true;
        s.party.count = 4;
        assert_eq!((s.duet(), s.takes_turns()), (false, false));
        s.duell = Some([2, 3]);
        s.turn = 2;
        assert_eq!((s.duet(), s.partner(), s.singer_name().as_deref(), s.partner_name().as_deref()), (true, Some(3), Some("P3"), Some("P4")));
        s.next_turn();
        assert_eq!(s.turn, 2, "the party passes no turn");
        s.open();
        assert_eq!((s.duell, s.duet()), (None, false));
    }

    #[test]
    fn stored_rosters_with_a_bad_count_or_shared_colour_are_rejected() {
        let p = |colour| Player { name: String::new(), colour, avatar: 0 };
        assert!(Roster::new(false, vec![]).is_none());
        assert!(Roster::new(false, (0..5).map(|i| p(i % 4)).collect()).is_none());
        assert!(Roster::new(false, vec![p(1), p(1)]).is_none());
        let r = Roster::new(true, vec![p(2)]).unwrap();
        assert_eq!(r.profiles.map(|p| p.colour), [2, 0, 1, 3]);
    }
}

#[cfg(test)]
mod type_tests {
    use super::*;

    #[test]
    fn a_medley_draws_its_songs_itself_and_leaves_pick_out() {
        let mut s = Setup::default();
        s.party.selected = true;
        s.sources = vec![Source::Evening, Source::Collection("L1".into()), Source::Pick];
        s.party.source = Source::Pick;
        s.step_type(true); // Staffel keeps pick
        assert_eq!((s.party.round_type, s.party.source.clone()), (RoundType::Staffel, Source::Pick));
        s.step_type(true);
        assert_eq!((s.party.round_type, s.party.source.clone()), (RoundType::Medley, Source::Evening));
        s.step_source(false);
        assert_eq!(s.party.source, Source::Collection("L1".into()), "stepping back from the first source skips pick");
        s.step_source(true);
        assert_eq!(s.party.source, Source::Evening, "and so does stepping forward from the last collection");
    }
}
