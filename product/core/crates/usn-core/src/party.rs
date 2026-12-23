// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Party mode (issue #830, part of #816): an evening as a contest between 2..4 teams or players.
//! Every round is between two entrants and has the evening's round type ([`RoundType`]): a Duell
//! (both sing the same song at once, one microphone channel each), a Staffel (they take turns at
//! the parts of a song), a Medley (a Duell over four excerpts) or Blind (a Duell whose lyrics fade
//! out). The higher score wins the round (#832). After a round the points table is shown, after the last one
//! the podium with the evening's best line and highest note streak. The evening state is plain
//! data that survives a restart (`party.json`, written by the host); it is kept apart from the
//! regular highscores. No user-facing text: only ids and entrant names (DR-IF15).

use crate::players::{AVATARS, COLOURS};
use serde_json::{json, Value};

pub const FILE: &str = "party.json";
pub const VERSION: i64 = 1;
/// Rounds an evening can have, in the order the setup steps through them.
pub const ROUNDS: [usize; 3] = [3, 5, 7];
pub const MIN_ENTRANTS: usize = 2;
pub const MAX_ENTRANTS: usize = 4;
/// Points of a round: the winner gets [`WIN`], a draw gives both [`DRAW`].
pub const WIN: u32 = 2;
pub const DRAW: u32 = 1;
const NAME_MAX: usize = crate::highscore::NAME_MAX;

/// Entrants are single players or teams (a team's members agree who sings a round).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Kind {
    Players,
    Teams,
}

impl Kind {
    pub fn id(self) -> &'static str {
        match self {
            Kind::Players => "players",
            Kind::Teams => "teams",
        }
    }

    fn from_id(id: &str) -> Option<Kind> {
        [Kind::Players, Kind::Teams].into_iter().find(|k| k.id() == id)
    }
}

/// How the two entrants of a round sing (#832).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RoundType {
    /// Both sing the whole song at once.
    Duell,
    /// The song is split into parts; the mic passes at line breaks, each side scores its own parts.
    Staffel,
    /// Four excerpts of 30..45 s of four songs back to back, sung as a Duell.
    Medley,
    /// A Duell whose lyrics fade out after the first line of each part.
    Blind,
}

/// The round types in the order the setup steps through them.
pub const TYPES: [RoundType; 4] = [RoundType::Duell, RoundType::Staffel, RoundType::Medley, RoundType::Blind];

impl RoundType {
    pub fn id(self) -> &'static str {
        match self {
            RoundType::Duell => "duell",
            RoundType::Staffel => "staffel",
            RoundType::Medley => "medley",
            RoundType::Blind => "blind",
        }
    }

    fn from_id(id: &str) -> Option<RoundType> {
        TYPES.into_iter().find(|t| t.id() == id)
    }

    /// Two sides sing on two microphone channels at once (the Staffel passes one microphone).
    pub fn at_once(self) -> bool {
        self != RoundType::Staffel
    }
}

/// Where the song of a round comes from.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Source {
    /// The next playable entry of the singing evening list.
    Evening,
    /// A random playable song of the collection with this id.
    Collection(String),
    /// The players pick the song in the song list.
    Pick,
}

impl Source {
    pub fn id(&self) -> &'static str {
        match self {
            Source::Evening => "evening",
            Source::Collection(_) => "collection",
            Source::Pick => "pick",
        }
    }

    fn to_json(&self) -> Value {
        match self {
            Source::Collection(c) => json!({"kind": "collection", "collection": c}),
            s => json!({"kind": s.id()}),
        }
    }

    fn from_json(v: &Value) -> Option<Source> {
        match v.get("kind")?.as_str()? {
            "evening" => Some(Source::Evening),
            "pick" => Some(Source::Pick),
            "collection" => Some(Source::Collection(v.get("collection")?.as_str()?.to_string())),
            _ => None,
        }
    }
}

/// What the setup screen chooses; stored with the evening.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Config {
    /// Party is the mode of "Wer singt?".
    pub selected: bool,
    pub kind: Kind,
    /// The type of every round of the evening.
    pub round_type: RoundType,
    /// Entrants, `MIN_ENTRANTS..=MAX_ENTRANTS`.
    pub count: usize,
    /// Index into [`ROUNDS`].
    pub rounds: usize,
    pub source: Source,
}

impl Default for Config {
    fn default() -> Self {
        Config { selected: false, kind: Kind::Players, round_type: RoundType::Duell, count: MIN_ENTRANTS, rounds: 0, source: Source::Evening }
    }
}

impl Config {
    pub fn round_count(&self) -> usize {
        ROUNDS[self.rounds]
    }

    fn to_json(&self) -> Value {
        json!({"selected": self.selected, "kind": self.kind.id(), "type": self.round_type.id(), "count": self.count, "rounds": self.round_count(), "source": self.source.to_json()})
    }

    fn from_json(v: &Value) -> Option<Config> {
        let count = usize::try_from(v.get("count")?.as_u64()?).ok().filter(|c| (MIN_ENTRANTS..=MAX_ENTRANTS).contains(c))?;
        let rounds = usize::try_from(v.get("rounds")?.as_u64()?).ok().and_then(|r| ROUNDS.iter().position(|x| *x == r))?;
        Some(Config {
            selected: v.get("selected")?.as_bool()?,
            kind: Kind::from_id(v.get("kind")?.as_str()?)?,
            // an evening stored before the round types is all Duell
            round_type: v.get("type").map_or(Some(RoundType::Duell), |t| RoundType::from_id(t.as_str()?))?,
            count,
            rounds,
            source: Source::from_json(v.get("source")?)?,
        })
    }
}

/// One side of the evening, a snapshot of the setup (editing the setup later changes nothing).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Entrant {
    pub name: String,
    /// Index into [`COLOURS`].
    pub colour: usize,
    /// Index into [`AVATARS`].
    pub avatar: usize,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Phase {
    /// The next Duell is announced.
    Next,
    /// A song is being sung (a restart of the game turns this back into `Next`).
    Singing,
    /// The points table after a round.
    Standings,
    /// The evening is over.
    Podium,
}

impl Phase {
    pub fn id(self) -> &'static str {
        match self {
            Phase::Next => "next",
            Phase::Singing => "singing",
            Phase::Standings => "standings",
            Phase::Podium => "podium",
        }
    }

    fn from_id(id: &str) -> Option<Phase> {
        [Phase::Next, Phase::Singing, Phase::Standings, Phase::Podium].into_iter().find(|p| p.id() == id)
    }
}

/// How one side sang a round.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct Sung {
    pub points: u32,
    /// Best line of the song, whole percent of its weight.
    pub line: u32,
    /// Longest run of notes hit in a row.
    pub streak: u32,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Round {
    /// Entrant indexes of the two channels.
    pub pair: [usize; 2],
    pub song: String,
    pub sung: [Sung; 2],
}

impl Round {
    /// Entrant index of the winner; none on a draw.
    pub fn winner(&self) -> Option<usize> {
        match self.sung[0].points.cmp(&self.sung[1].points) {
            std::cmp::Ordering::Greater => Some(self.pair[0]),
            std::cmp::Ordering::Less => Some(self.pair[1]),
            std::cmp::Ordering::Equal => None,
        }
    }
}

/// The evening in progress.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Run {
    pub kind: Kind,
    pub round_type: RoundType,
    pub entrants: Vec<Entrant>,
    pub rounds: usize,
    pub source: Source,
    /// Seed of the random song choice.
    pub seed: u64,
    pub done: Vec<Round>,
    pub phase: Phase,
    /// Song ids sung so far, those of the round being sung last.
    pub used: Vec<String>,
    /// How many of the last `used` belong to the round being sung (a Medley has up to four).
    pub pushed: usize,
}

/// The pairing of round `n` (0-based) for `entrants` sides: every pair meets in turn.
pub fn pairing(entrants: usize, n: usize) -> [usize; 2] {
    let table: &[[usize; 2]] = match entrants {
        2 => &[[0, 1]],
        3 => &[[0, 1], [0, 2], [1, 2]],
        _ => &[[0, 1], [2, 3], [0, 2], [1, 3], [0, 3], [1, 2]],
    };
    table[n % table.len()]
}

/// A step of a xorshift generator; the song choice must repeat for the same seed.
fn next_random(mut x: u64) -> u64 {
    x ^= x << 13;
    x ^= x >> 7;
    x ^ (x << 17)
}

impl Run {
    pub fn new(config: &Config, entrants: Vec<Entrant>, seed: u64) -> Run {
        Run { kind: config.kind, round_type: config.round_type, entrants, rounds: config.round_count(), source: config.source.clone(), seed, done: Vec::new(), phase: Phase::Next, used: Vec::new(), pushed: 0 }
    }

    /// 0-based number of the round announced or sung.
    pub fn round(&self) -> usize {
        self.done.len()
    }

    /// The Duell of the round announced or sung.
    pub fn pair(&self) -> [usize; 2] {
        pairing(self.entrants.len(), self.round())
    }

    /// A song of `candidates` for the round: the first one not sung yet (evening list) or a random
    /// one of those (collection); when all were sung, the round decides.
    pub fn choose_song(&self, candidates: &[String]) -> Option<String> {
        let fresh: Vec<&String> = candidates.iter().filter(|c| !self.used.contains(c)).collect();
        let pool: Vec<&String> = if fresh.is_empty() { candidates.iter().collect() } else { fresh.clone() };
        if pool.is_empty() {
            return None;
        }
        let at = match self.source {
            Source::Collection(_) => {
                let r = next_random(next_random(self.seed.max(1) ^ (self.round() as u64 + 1).wrapping_mul(0x9E37_79B9_7F4A_7C15)));
                (r % pool.len() as u64) as usize
            }
            _ if fresh.is_empty() => self.round() % pool.len(),
            _ => 0,
        };
        Some(pool[at].clone())
    }

    /// The songs of a Medley from `candidates`: [`MEDLEY_SONGS`] of them, those not sung yet first (in
    /// list order, or at random from a collection); fewer candidates are used over again.
    pub fn choose_medley(&self, candidates: &[String]) -> Vec<String> {
        let mut pool: Vec<&String> = candidates.iter().filter(|c| !self.used.contains(c)).collect();
        if pool.len() < crate::rounds::MEDLEY_SONGS {
            pool.extend(candidates.iter().filter(|c| !pool.contains(c)).collect::<Vec<_>>());
        }
        let all = pool.clone();
        let mut x = self.seed.max(1) ^ (self.round() as u64 + 1).wrapping_mul(0x9E37_79B9_7F4A_7C15);
        let mut out = Vec::new();
        for _ in 0..crate::rounds::MEDLEY_SONGS {
            if pool.is_empty() {
                pool = all.clone();
            }
            if pool.is_empty() {
                break;
            }
            let at = match self.source {
                Source::Collection(_) => {
                    x = next_random(x);
                    (x % pool.len() as u64) as usize
                }
                _ => 0,
            };
            out.push(pool.remove(at).clone());
        }
        out
    }

    /// The song of the round starts.
    pub fn begin(&mut self, song: &str) {
        self.begin_all(&[song.to_string()]);
    }

    /// The songs of the round (several in a Medley) start.
    pub fn begin_all(&mut self, songs: &[String]) {
        self.used.extend(songs.iter().cloned());
        self.pushed = songs.len();
        self.phase = Phase::Singing;
    }

    /// The Duell was sung: its result goes into the table.
    pub fn finish(&mut self, sung: [Sung; 2]) {
        let song = self.used.get(self.used.len().saturating_sub(self.pushed.max(1))).cloned().unwrap_or_default();
        let pair = self.pair();
        self.done.push(Round { pair, song, sung });
        self.phase = Phase::Standings;
    }

    /// The table was seen: the next Duell, or the podium after the last round.
    pub fn advance(&mut self) {
        if self.phase == Phase::Standings {
            self.phase = if self.done.len() >= self.rounds { Phase::Podium } else { Phase::Next };
        }
    }

    /// The round was left before its end: it will be announced again.
    pub fn abandon(&mut self) {
        if self.phase == Phase::Singing {
            self.used.truncate(self.used.len().saturating_sub(self.pushed.max(1)));
            self.pushed = 0;
            self.phase = Phase::Next;
        }
    }

    /// Entrants with points, wins, total score and rank, best first. Order: points, then the sum
    /// of the scores, then the entry order; a tie in both shares the rank.
    pub fn standings(&self) -> Vec<Value> {
        let n = self.entrants.len();
        let mut rows: Vec<(usize, u32, u32, u32)> = (0..n).map(|i| (i, 0, 0, 0)).collect();
        for r in &self.done {
            for side in 0..2 {
                let row = &mut rows[r.pair[side]];
                row.3 += r.sung[side].points;
                match r.winner() {
                    Some(w) if w == r.pair[side] => (row.1, row.2) = (row.1 + WIN, row.2 + 1),
                    Some(_) => {}
                    None => row.1 += DRAW,
                }
            }
        }
        rows.sort_by(|a, b| b.1.cmp(&a.1).then(b.3.cmp(&a.3)).then(a.0.cmp(&b.0)));
        let mut rank = 0;
        let mut out = Vec::new();
        for (k, row) in rows.iter().enumerate() {
            if k == 0 || (rows[k - 1].1, rows[k - 1].3) != (row.1, row.3) {
                rank = k + 1;
            }
            let e = &self.entrants[row.0];
            out.push(json!({"index": row.0, "name": e.name, "colour": COLOURS[e.colour], "avatar": AVATARS[e.avatar],
                "points": row.1, "wins": row.2, "total": row.3, "rank": rank}));
        }
        out
    }

    /// The best line (percent) and the longest streak of the evening: entrant index, round number
    /// (1-based) and value; the first one reaching it keeps it.
    fn best(&self, value: impl Fn(&Sung) -> u32) -> Value {
        let mut best: Option<(usize, usize, u32)> = None;
        for (n, r) in self.done.iter().enumerate() {
            for side in 0..2 {
                let v = value(&r.sung[side]);
                if v > 0 && best.is_none_or(|b| v > b.2) {
                    best = Some((r.pair[side], n + 1, v));
                }
            }
        }
        best.map_or(Value::Null, |(i, round, v)| {
            let e = &self.entrants[i];
            json!({"index": i, "name": e.name, "colour": COLOURS[e.colour], "avatar": AVATARS[e.avatar], "round": round, "value": v})
        })
    }

    fn entrant_json(&self, i: usize) -> Value {
        let e = &self.entrants[i];
        json!({"index": i, "name": e.name, "colour": COLOURS[e.colour], "avatar": AVATARS[e.avatar]})
    }

    /// The evening for the views and the state query.
    pub fn view(&self) -> Value {
        let last = self.done.last().map(|r| {
            json!({"round": self.done.len(), "song": r.song, "winner": r.winner().map(|i| self.entrant_json(i)),
                "sides": (0..2).map(|s| {
                    let mut e = self.entrant_json(r.pair[s]);
                    e["points"] = json!(r.sung[s].points);
                    e["line"] = json!(r.sung[s].line);
                    e["streak"] = json!(r.sung[s].streak);
                    e
                }).collect::<Vec<_>>()})
        });
        let over = self.phase == Phase::Podium;
        json!({
            "phase": self.phase.id(),
            "kind": self.kind.id(),
            "type": self.round_type.id(),
            "source": self.source.id(),
            "round": if over || self.phase == Phase::Standings { self.done.len() } else { self.round() + 1 },
            "rounds": self.rounds,
            "pair": (!over).then(|| self.pair().map(|i| self.entrant_json(i))),
            "standings": self.standings(),
            "last": last,
            "best_line": self.best(|s| s.line),
            "best_streak": self.best(|s| s.streak),
        })
    }

    pub fn to_json(&self) -> Value {
        json!({
            "kind": self.kind.id(),
            "type": self.round_type.id(),
            "entrants": self.entrants.iter().map(|e| json!({"name": e.name, "colour": COLOURS[e.colour], "avatar": AVATARS[e.avatar]})).collect::<Vec<_>>(),
            "rounds": self.rounds,
            "source": self.source.to_json(),
            "seed": self.seed.to_string(),
            "phase": self.phase.id(),
            "used": self.used,
            "pushed": self.pushed,
            "done": self.done.iter().map(|r| json!({"pair": r.pair, "song": r.song,
                "sung": r.sung.iter().map(|s| json!({"points": s.points, "line": s.line, "streak": s.streak})).collect::<Vec<_>>()})).collect::<Vec<_>>(),
        })
    }

    /// A stored evening; none when anything is invalid. A song that was being sung is announced again.
    pub fn from_json(v: &Value) -> Option<Run> {
        let entrants: Vec<Entrant> = v
            .get("entrants")?
            .as_array()?
            .iter()
            .map(|e| {
                let name = e.get("name")?.as_str()?.to_string();
                let colour = COLOURS.iter().position(|c| Some(*c) == e.get("colour").and_then(Value::as_str))?;
                let avatar = AVATARS.iter().position(|a| Some(*a) == e.get("avatar").and_then(Value::as_str))?;
                (name.chars().count() <= NAME_MAX).then_some(Entrant { name, colour, avatar })
            })
            .collect::<Option<_>>()?;
        let n = entrants.len();
        let rounds = usize::try_from(v.get("rounds")?.as_u64()?).ok().filter(|r| ROUNDS.contains(r))?;
        let strs = |k: &str| v.get(k)?.as_array()?.iter().map(|s| s.as_str().map(String::from)).collect::<Option<Vec<_>>>();
        let side = |s: &Value| {
            let f = |k: &str| u32::try_from(s.get(k)?.as_u64()?).ok();
            Some(Sung { points: f("points")?, line: f("line")?, streak: f("streak")? })
        };
        let done: Vec<Round> = v
            .get("done")?
            .as_array()?
            .iter()
            .map(|r| {
                let p = r.get("pair")?.as_array()?;
                let pair = [usize::try_from(p.first()?.as_u64()?).ok().filter(|i| *i < n)?, usize::try_from(p.get(1)?.as_u64()?).ok().filter(|i| *i < n)?];
                let s = r.get("sung")?.as_array()?;
                Some(Round { pair, song: r.get("song")?.as_str()?.to_string(), sung: [side(s.first()?)?, side(s.get(1)?)?] })
            })
            .collect::<Option<_>>()?;
        let mut run = Run {
            kind: Kind::from_id(v.get("kind")?.as_str()?)?,
            round_type: v.get("type").map_or(Some(RoundType::Duell), |t| RoundType::from_id(t.as_str()?))?,
            entrants,
            rounds,
            source: Source::from_json(v.get("source")?)?,
            seed: v.get("seed")?.as_str()?.parse().ok()?,
            done,
            phase: Phase::from_id(v.get("phase")?.as_str()?)?,
            used: strs("used")?,
            pushed: v.get("pushed").map_or(Some(1), |p| usize::try_from(p.as_u64()?).ok())?,
        };
        if !(MIN_ENTRANTS..=MAX_ENTRANTS).contains(&n) || run.done.len() > rounds {
            return None;
        }
        run.abandon();
        let finished = run.done.len() >= rounds;
        match run.phase {
            Phase::Podium if !finished => return None,
            Phase::Next if finished => run.phase = Phase::Podium,
            Phase::Standings if run.done.is_empty() => return None,
            _ => {}
        }
        Some(run)
    }
}

/// The content of `party.json`.
pub fn store(config: &Config, run: Option<&Run>) -> String {
    json!({"version": VERSION, "config": config.to_json(), "run": run.map(Run::to_json)}).to_string()
}

/// What `party.json` holds; none when it is damaged (the caller keeps the defaults).
pub fn load(text: &str) -> Option<(Config, Option<Run>)> {
    let v: Value = serde_json::from_str(text).ok()?;
    (v.get("version")?.as_i64()? == VERSION).then_some(())?;
    let config = Config::from_json(v.get("config")?)?;
    let run = match v.get("run")? {
        Value::Null => None,
        r => Some(Run::from_json(r)?),
    };
    Some((config, run))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn entrants(n: usize) -> Vec<Entrant> {
        (0..n).map(|i| Entrant { name: format!("E{i}"), colour: i, avatar: i }).collect()
    }

    fn sung(points: u32) -> Sung {
        Sung { points, line: points / 100, streak: points / 1000 }
    }

    #[test]
    fn every_pair_meets_before_one_meets_again() {
        for n in 2..=4 {
            let pairs: Vec<_> = (0..[1, 3, 6][n - 2]).map(|r| pairing(n, r)).collect();
            let mut seen = pairs.clone();
            seen.sort_unstable();
            seen.dedup();
            assert_eq!(seen.len(), pairs.len(), "{n}");
            assert!(pairs.iter().all(|p| p[0] < p[1] && p[1] < n));
            assert_eq!(pairing(n, pairs.len()), pairs[0]);
        }
    }

    #[test]
    fn the_higher_score_wins_a_round_and_a_draw_shares_the_point() {
        let mut run = Run::new(&Config { count: 3, ..Config::default() }, entrants(3), 7);
        run.begin("a");
        run.finish([sung(5000), sung(4000)]); // E0 beats E1
        run.advance();
        run.begin("b");
        run.finish([sung(3000), sung(3000)]); // E0 and E2 draw
        run.advance();
        run.begin("c");
        run.finish([sung(0), sung(100)]); // E2 beats E1: E1 sang nothing
        let s = run.standings();
        let row = |k: usize| (s[k]["index"].as_u64().unwrap(), s[k]["points"].as_u64().unwrap(), s[k]["rank"].as_u64().unwrap());
        assert_eq!((row(0), row(1), row(2)), ((0, 3, 1), (2, 3, 2), (1, 0, 3)));
        assert_eq!(run.phase, Phase::Standings);
        run.advance();
        assert_eq!(run.phase, Phase::Podium);
    }

    #[test]
    fn a_silent_channel_loses_and_two_silent_ones_draw() {
        let r = |a, b| Round { pair: [0, 1], song: String::new(), sung: [sung(a), sung(b)] };
        assert_eq!((r(0, 10).winner(), r(10, 0).winner(), r(0, 0).winner()), (Some(1), Some(0), None));
    }

    #[test]
    fn the_evening_keeps_the_best_line_and_the_longest_streak() {
        let mut run = Run::new(&Config::default(), entrants(2), 1);
        run.begin("a");
        run.finish([Sung { points: 10, line: 60, streak: 4 }, Sung { points: 9, line: 80, streak: 3 }]);
        run.advance();
        run.begin("b");
        run.finish([Sung { points: 10, line: 80, streak: 9 }, Sung { points: 9, line: 70, streak: 9 }]);
        let v = run.view();
        assert_eq!((v["best_line"]["index"].clone(), v["best_line"]["round"].clone(), v["best_line"]["value"].clone()), (json!(1), json!(1), json!(80)));
        assert_eq!((v["best_streak"]["index"].clone(), v["best_streak"]["value"].clone()), (json!(0), json!(9)));
    }

    #[test]
    fn songs_come_in_list_order_or_at_random_and_repeat_only_when_all_were_sung() {
        let songs: Vec<String> = ["a", "b", "c"].map(String::from).to_vec();
        let mut run = Run::new(&Config::default(), entrants(2), 42);
        for want in ["a", "b", "c"] {
            let s = run.choose_song(&songs).unwrap();
            assert_eq!(s, want);
            run.begin(&s);
            run.finish([sung(1), sung(0)]);
            run.advance();
        }
        assert!(songs.contains(&run.choose_song(&songs).unwrap()));
        let mut random = Run::new(&Config { source: Source::Collection("c".into()), ..Config::default() }, entrants(2), 42);
        let first = random.choose_song(&songs).unwrap();
        assert_eq!(random.choose_song(&songs), Some(first.clone()), "the same seed and round choose the same song");
        random.begin(&first);
        random.finish([sung(1), sung(0)]);
        assert_ne!(random.choose_song(&songs), Some(first), "a song is not sung twice while others are left");
        assert_eq!(run.choose_song(&[]), None);
    }

    #[test]
    fn the_evening_survives_a_restart_and_a_song_in_progress_is_announced_again() {
        let config = Config { selected: true, kind: Kind::Teams, round_type: RoundType::Medley, count: 3, rounds: 1, source: Source::Collection("x".into()) };
        let mut run = Run::new(&config, entrants(3), u64::MAX - 3);
        run.begin("a");
        run.finish([sung(7), sung(5)]);
        run.advance();
        run.begin("b");
        assert_eq!(run.phase, Phase::Singing);
        let (c, r) = load(&store(&config, Some(&run))).unwrap();
        let r = r.unwrap();
        assert_eq!((c, r.phase, r.round(), r.used.clone(), r.seed), (config.clone(), Phase::Next, 1, vec!["a".to_string()], u64::MAX - 3));
        assert_eq!(load(&store(&config, None)), Some((config, None)));
    }

    #[test]
    fn a_medley_takes_four_songs_not_sung_yet_and_gives_them_back_when_left() {
        let songs: Vec<String> = (0..9).map(|i| format!("s{i}")).collect();
        let mut run = Run::new(&Config { round_type: RoundType::Medley, ..Config::default() }, entrants(2), 5);
        let first = run.choose_medley(&songs);
        assert_eq!(first, ["s0", "s1", "s2", "s3"]);
        run.begin_all(&first);
        assert_eq!(run.used.len(), 4);
        run.abandon();
        assert!(run.used.is_empty() && run.phase == Phase::Next);
        run.begin_all(&first);
        run.finish([sung(2), sung(1)]);
        assert_eq!(run.done[0].song, "s0", "the round names its first song");
        run.advance();
        assert_eq!(run.choose_medley(&songs), ["s4", "s5", "s6", "s7"]);
        // fewer songs than a Medley takes are used over again
        let two: Vec<String> = ["a", "b"].map(String::from).to_vec();
        assert_eq!(run.choose_medley(&two), ["a", "b", "a", "b"]);
        assert!(run.choose_medley(&[]).is_empty());
        // at random from a collection: four different songs, the same for the same seed and round
        let random = Run::new(&Config { source: Source::Collection("c".into()), ..Config::default() }, entrants(2), 9);
        let picked = random.choose_medley(&songs);
        let mut unique = picked.clone();
        unique.sort();
        unique.dedup();
        assert_eq!((picked.len(), unique.len(), random.choose_medley(&songs)), (4, 4, picked));
    }

    #[test]
    fn the_round_type_is_stored_and_an_evening_without_one_is_all_duell() {
        let config = Config { round_type: RoundType::Blind, ..Config::default() };
        let run = Run::new(&config, entrants(2), 1);
        let text = store(&config, Some(&run));
        let (c, r) = load(&text).unwrap();
        assert_eq!((c.round_type, r.as_ref().unwrap().round_type, r.unwrap().view()["type"].clone()), (RoundType::Blind, RoundType::Blind, json!("blind")));
        let old = text.replace("\"type\":\"blind\",", "").replace(",\"type\":\"blind\"", "");
        assert!(!old.contains("blind"));
        let (c, r) = load(&old).unwrap();
        assert_eq!((c.round_type, r.unwrap().round_type), (RoundType::Duell, RoundType::Duell));
        assert_eq!(load(&text.replace("blind", "relay")), None);
        assert!(RoundType::Duell.at_once() && !RoundType::Staffel.at_once());
    }

    #[test]
    fn a_damaged_evening_is_not_loaded() {
        let config = Config::default();
        let mut run = Run::new(&config, entrants(2), 1);
        run.begin("a");
        run.finish([sung(1), sung(2)]);
        let good = store(&config, Some(&run));
        assert!(load(&good).is_some());
        for bad in ["{", "{}", &good.replace("\"version\":1", "\"version\":2"), &good.replace("\"rounds\":3", "\"rounds\":4"),
            &good.replace("\"pair\":[0,1]", "\"pair\":[0,5]"), &good.replace("\"turquoise\"", "\"pink\"")] {
            assert_eq!(load(bad), None, "{bad}");
        }
    }
}
