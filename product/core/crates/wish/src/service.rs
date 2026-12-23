// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The routes of the helper as a function of a request. Every route needs the token of the
//! evening (`?k=`). Read access is the page, the search and the covers of the catalogue the game
//! handed over; the only write is a wish, which leaves the process as a line for the game and
//! touches no file.

use crate::limit::{Class, Limiter};
use crate::token;
use serde_json::{json, Value};
use std::collections::HashMap;
use std::path::PathBuf;
use std::sync::mpsc::Sender;
use std::sync::Mutex;
use std::time::{Duration, Instant};

const PAGE: &str = include_str!("../page/index.html");
const SCRIPT: &str = include_str!("../page/p.js");
const STYLE: &str = include_str!("../page/p.css");

/// Results of a search.
pub const RESULTS: usize = 30;
/// Longest name of a guest, in characters.
pub const NAME_CHARS: usize = 24;
/// Longest search text, in bytes.
pub const QUERY_BYTES: usize = 100;
/// A cover larger than this is not served (the page shows its placeholder).
pub const COVER_BYTES: u64 = 3 << 20;
/// Wishes of one run of the helper; the evening list is not a place for hundreds of them.
pub const MAX_WISHES: usize = 300;
/// The same song wished again within this time is one wish.
pub const SAME_SONG: Duration = Duration::from_secs(120);

/// A song the game offers to the guests.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Song {
    /// The song's id in the game (what the evening list stores).
    pub id: String,
    pub artist: String,
    pub title: String,
    pub cover: Option<PathBuf>,
}

/// A wish on its way to the game.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Wish {
    pub song: String,
    pub name: String,
}

#[derive(Debug, Clone, Default)]
pub struct Request {
    pub method: String,
    pub path: String,
    pub query: Vec<(String, String)>,
    pub json_body: bool,
    pub body: Vec<u8>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Response {
    pub status: u16,
    pub content_type: &'static str,
    pub body: Vec<u8>,
}

impl Response {
    fn json(status: u16, v: Value) -> Response {
        Response { status, content_type: "application/json", body: v.to_string().into_bytes() }
    }
    fn error(status: u16, code: &str) -> Response {
        Response::json(status, json!({"error": code}))
    }
    fn text(status: u16, content_type: &'static str, body: String) -> Response {
        Response { status, content_type, body: body.into_bytes() }
    }
    pub fn reason(&self) -> &'static str {
        match self.status {
            200 => "OK",
            204 => "No Content",
            400 => "Bad Request",
            403 => "Forbidden",
            404 => "Not Found",
            405 => "Method Not Allowed",
            409 => "Conflict",
            413 => "Payload Too Large",
            429 => "Too Many Requests",
            503 => "Service Unavailable",
            _ => "Error",
        }
    }
}

struct State {
    generation: u64,
    songs: Vec<Song>,
    /// Lower-case "artist title" per song.
    keys: Vec<String>,
    limiter: Limiter,
    wished: HashMap<String, Instant>,
    wishes: usize,
    /// What is sung now and next, as the game sent it (`{"now": entry|null, "next": [entry]}`).
    queue: Value,
}

pub struct Service {
    token: String,
    state: Mutex<State>,
    sink: Mutex<Sender<Wish>>,
}

/// What a route decided under the lock; the file read of a cover happens after it.
enum Route {
    Done(Response),
    Cover(PathBuf),
}

impl Service {
    pub fn new(token: String, sink: Sender<Wish>) -> Service {
        let state = State { generation: 0, songs: Vec::new(), keys: Vec::new(), limiter: Limiter::default(), wished: HashMap::new(), wishes: 0, queue: empty_queue() };
        Service { token, state: Mutex::new(state), sink: Mutex::new(sink) }
    }

    /// The game's songs replace the catalogue; searches and wishes of the former one are stale.
    pub fn set_catalogue(&self, songs: Vec<Song>) {
        let mut s = self.lock();
        s.keys = songs.iter().map(|x| format!("{} {}", x.artist, x.title).to_lowercase()).collect();
        s.songs = songs;
        s.generation += 1;
    }

    /// The game's evening queue replaces the shown one. Only the fields the page shows are kept:
    /// whatever else a line carries never reaches a guest.
    pub fn set_queue(&self, queue: &Value) {
        self.lock().queue = clean_queue(queue);
    }

    fn lock(&self) -> std::sync::MutexGuard<'_, State> {
        self.state.lock().unwrap_or_else(std::sync::PoisonError::into_inner)
    }

    pub fn handle(&self, req: &Request, peer: std::net::IpAddr, now: Instant) -> Response {
        let class = match req.path.as_str() {
            "/api/search" => Class::Search,
            "/api/cover" => Class::Cover,
            "/api/add" => Class::Add,
            "/api/queue" => Class::Queue,
            _ => Class::Page,
        };
        let route = {
            let mut s = self.lock();
            if !s.limiter.allow(peer, class, now) {
                Route::Done(Response::error(429, "slow-down"))
            } else if req.path == "/favicon.ico" {
                // browsers ask for it without the token; there is none, and it is no wrong token
                Route::Done(Response { status: 204, content_type: "image/x-icon", body: Vec::new() })
            } else if !self.token_ok(req) {
                s.limiter.bad_token(peer, now);
                Route::Done(Response::error(403, "forbidden"))
            } else {
                self.route(&mut s, req, now)
            }
        };
        match route {
            Route::Done(r) => r,
            Route::Cover(path) => read_cover(&path),
        }
    }

    fn token_ok(&self, req: &Request) -> bool {
        let given = req.query.iter().find(|(k, _)| k == "k").map_or("", |(_, v)| v.as_str());
        token::equal(given, &self.token)
    }

    fn route(&self, s: &mut State, req: &Request, now: Instant) -> Route {
        let get = req.method == "GET";
        let done = |r: Response| Route::Done(r);
        let param = |name: &str| req.query.iter().find(|(k, _)| k == name).map(|(_, v)| v.as_str());
        match (req.path.as_str(), get) {
            ("/", true) => done(Response::text(200, "text/html; charset=utf-8", PAGE.replace("@K@", &self.token))),
            ("/p.js", true) => done(Response::text(200, "text/javascript; charset=utf-8", SCRIPT.into())),
            ("/p.css", true) => done(Response::text(200, "text/css; charset=utf-8", STYLE.into())),
            ("/api/search", true) => {
                let q = param("q").unwrap_or("");
                if q.len() > QUERY_BYTES {
                    return done(Response::error(400, "query-too-long"));
                }
                done(Response::json(200, search(s, q)))
            }
            ("/api/queue", true) => done(Response::json(200, s.queue.clone())),
            ("/api/cover", true) => {
                let found = param("g").and_then(|g| g.parse::<u64>().ok()).filter(|g| *g == s.generation).and_then(|_| {
                    let i = param("i")?.parse::<usize>().ok()?;
                    s.songs.get(i)?.cover.clone()
                });
                match found {
                    Some(p) => Route::Cover(p),
                    None => done(Response::error(404, "no-cover")),
                }
            }
            ("/api/add", false) if req.method == "POST" => done(self.add(s, req, now)),
            ("/", false) | ("/p.js", false) | ("/p.css", false) | ("/api/search", false) | ("/api/queue", false) | ("/api/cover", false) | ("/api/add", _) => {
                done(Response::error(405, "method"))
            }
            _ => done(Response::error(404, "not-found")),
        }
    }

    fn add(&self, s: &mut State, req: &Request, now: Instant) -> Response {
        if !req.json_body {
            return Response::error(400, "json-only");
        }
        let Ok(v) = serde_json::from_slice::<Value>(&req.body) else { return Response::error(400, "bad-json") };
        let (Some(i), Some(g)) = (v["i"].as_u64(), v["g"].as_u64()) else { return Response::error(400, "bad-request") };
        if g != s.generation {
            return Response::error(409, "stale");
        }
        let Some(song) = usize::try_from(i).ok().and_then(|i| s.songs.get(i)) else { return Response::error(404, "no-such-song") };
        let song = song.id.clone();
        let name = clean_name(v["name"].as_str().unwrap_or(""));
        s.wished.retain(|_, t| now.duration_since(*t) < SAME_SONG);
        if s.wished.contains_key(&song) {
            return Response::json(200, json!({"ok": true, "dup": true}));
        }
        if s.wishes >= MAX_WISHES {
            return Response::error(429, "full");
        }
        let sent = self.sink.lock().unwrap_or_else(std::sync::PoisonError::into_inner).send(Wish { song: song.clone(), name });
        if sent.is_err() {
            return Response::error(503, "game-gone");
        }
        s.wished.insert(song, now);
        s.wishes += 1;
        Response::json(200, json!({"ok": true, "dup": false}))
    }
}

/// Entries of the queue the page lists after "Jetzt dran".
pub const QUEUE_NEXT: usize = 20;

fn empty_queue() -> Value {
    json!({"now": null, "next": []})
}

/// One entry as a guest sees it: names and whether the song is ready to sing (`ready`: false for
/// a song that is not prepared yet or whose file is gone).
fn clean_entry(v: &Value) -> Option<Value> {
    let text = |k: &str| v.get(k).and_then(Value::as_str).unwrap_or("").chars().filter(|c| !c.is_control()).take(120).collect::<String>();
    let (artist, title) = (text("artist"), text("title"));
    if artist.is_empty() && title.is_empty() {
        return None;
    }
    Some(json!({"a": artist, "t": title, "ready": v.get("ready").and_then(Value::as_bool).unwrap_or(false)}))
}

fn clean_queue(q: &Value) -> Value {
    let now = q.get("now").and_then(clean_entry);
    let next: Vec<Value> = q.get("next").and_then(Value::as_array).map(|a| a.iter().filter_map(clean_entry).take(QUEUE_NEXT).collect()).unwrap_or_default();
    let total = q.get("total").and_then(Value::as_u64).unwrap_or(next.len() as u64);
    json!({"now": now, "next": next, "total": total})
}

fn search(s: &State, q: &str) -> Value {
    let q = q.to_lowercase();
    let terms: Vec<&str> = q.split_whitespace().take(8).collect();
    let hits: Vec<usize> = if terms.is_empty() {
        Vec::new()
    } else {
        s.keys.iter().enumerate().filter(|(_, k)| terms.iter().all(|t| k.contains(t))).map(|(i, _)| i).collect()
    };
    let songs: Vec<Value> = hits
        .iter()
        .take(RESULTS)
        .map(|i| {
            let x = &s.songs[*i];
            json!({"i": i, "a": x.artist, "t": x.title, "c": x.cover.is_some()})
        })
        .collect();
    json!({"g": s.generation, "total": hits.len(), "songs": songs, "ready": !s.songs.is_empty()})
}

/// A name as the TV shows it: no control characters, single spaces, at most [`NAME_CHARS`].
pub fn clean_name(raw: &str) -> String {
    let words: Vec<&str> = raw.split_whitespace().collect();
    let joined: String = words.join(" ").chars().filter(|c| !c.is_control()).collect();
    joined.chars().take(NAME_CHARS).collect::<String>().trim().to_string()
}

fn read_cover(path: &std::path::Path) -> Response {
    use std::io::Read;
    let kind = match path.extension().and_then(|e| e.to_str()).map(str::to_ascii_lowercase).as_deref() {
        Some("jpg" | "jpeg") => "image/jpeg",
        Some("png") => "image/png",
        Some("webp") => "image/webp",
        Some("bmp") => "image/bmp",
        // the embedded pictures the game extracts are `.img` files: the content says what they are
        _ => "",
    };
    let Ok(file) = std::fs::File::open(path) else { return Response::error(404, "no-cover") };
    let mut data = Vec::new();
    if file.take(COVER_BYTES + 1).read_to_end(&mut data).is_err() || data.is_empty() || data.len() as u64 > COVER_BYTES {
        return Response::error(404, "no-cover");
    }
    let kind = if !kind.is_empty() {
        kind
    } else if data.starts_with(&[0xff, 0xd8, 0xff]) {
        "image/jpeg"
    } else if data.starts_with(b"\x89PNG\r\n\x1a\n") {
        "image/png"
    } else if data.starts_with(b"RIFF") && data.get(8..12) == Some(b"WEBP") {
        "image/webp"
    } else {
        return Response::error(404, "no-cover");
    };
    Response { status: 200, content_type: kind, body: data }
}

/// Percent-decode a query component (`+` is a space).
pub fn decode(s: &str) -> String {
    let b = s.as_bytes();
    let mut out = Vec::with_capacity(b.len());
    let mut i = 0;
    while i < b.len() {
        match b[i] {
            b'+' => out.push(b' '),
            b'%' if i + 2 < b.len() && b[i + 1].is_ascii_hexdigit() && b[i + 2].is_ascii_hexdigit() => {
                out.push(u8::from_str_radix(&s[i + 1..i + 3], 16).unwrap_or(b'?'));
                i += 2;
            }
            c => out.push(c),
        }
        i += 1;
    }
    String::from_utf8_lossy(&out).into_owned()
}

pub fn parse_query(q: &str) -> Vec<(String, String)> {
    q.split('&').filter(|p| !p.is_empty()).map(|p| p.split_once('=').map_or((decode(p), String::new()), |(k, v)| (decode(k), decode(v)))).collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::net::IpAddr;
    use std::sync::mpsc::{channel, Receiver};

    const TOKEN: &str = "abcdefghjkmn";

    fn song(id: &str, artist: &str, title: &str) -> Song {
        Song { id: id.into(), artist: artist.into(), title: title.into(), cover: None }
    }

    fn service() -> (Service, Receiver<Wish>) {
        let (tx, rx) = channel();
        let svc = Service::new(TOKEN.into(), tx);
        svc.set_catalogue(vec![song("a/one", "ABBA", "Dancing Queen"), song("b/two", "Queen", "Bohemian Rhapsody"), song("c/three", "Nena", "99 Luftballons")]);
        (svc, rx)
    }

    fn get(svc: &Service, target: &str, ip: u8, now: Instant) -> Response {
        let (path, q) = target.split_once('?').unwrap_or((target, ""));
        let req = Request { method: "GET".into(), path: path.into(), query: parse_query(q), ..Request::default() };
        svc.handle(&req, IpAddr::from([192, 168, 1, ip]), now)
    }

    fn post(svc: &Service, target: &str, body: &str, ip: u8, now: Instant) -> Response {
        let (path, q) = target.split_once('?').unwrap_or((target, ""));
        let req = Request { method: "POST".into(), path: path.into(), query: parse_query(q), json_body: true, body: body.as_bytes().to_vec() };
        svc.handle(&req, IpAddr::from([192, 168, 1, ip]), now)
    }

    fn body(r: &Response) -> Value {
        serde_json::from_slice(&r.body).unwrap_or(Value::Null)
    }

    #[test]
    fn every_route_refuses_a_missing_or_wrong_token() {
        let (svc, rx) = service();
        let t = Instant::now();
        for target in ["/", "/p.js", "/p.css", "/api/search?q=abba", "/api/cover?i=0&g=1", "/api/search?q=abba&k=wrong", "/api/search?q=abba&k=abcdefghjkmnx"] {
            assert_eq!(get(&svc, target, 5, t).status, 403, "{target}");
        }
        assert_eq!(post(&svc, "/api/add", r#"{"i":0,"g":1}"#, 5, t).status, 403);
        assert!(rx.try_recv().is_err(), "nothing reached the game");
    }

    #[test]
    fn the_icon_a_browser_asks_for_is_empty_and_no_wrong_token() {
        let (svc, _rx) = service();
        let t = Instant::now();
        for _ in 0..crate::limit::BAD_TOKENS + 1 {
            assert_eq!(get(&svc, "/favicon.ico", 5, t).status, 204);
        }
        assert_eq!(get(&svc, &format!("/?k={TOKEN}"), 5, t).status, 200, "never locked out by it");
    }

    #[test]
    fn the_page_carries_the_token_and_nothing_loads_from_elsewhere() {
        let (svc, _rx) = service();
        let page = get(&svc, &format!("/?k={TOKEN}"), 5, Instant::now());
        let html = String::from_utf8(page.body).unwrap();
        assert_eq!(page.status, 200);
        assert!(html.contains(&format!("/p.js?k={TOKEN}")) && !html.contains("@K@"));
        for forbidden in ["http://", "https://", "//cdn", "<link rel=\"stylesheet\" href=\"http"] {
            assert!(!html.contains(forbidden) && !SCRIPT.contains(forbidden) && !STYLE.contains(forbidden), "{forbidden}: no outside address");
        }
    }

    #[test]
    fn search_matches_every_word_in_artist_or_title_ignoring_case() {
        let (svc, _rx) = service();
        let t = Instant::now();
        let hits = |q: &str| body(&get(&svc, &format!("/api/search?k={TOKEN}&q={q}"), 5, t));
        assert_eq!(hits("queen")["total"], 2, "artist and title");
        assert_eq!(hits("dancing+QUEEN")["songs"][0]["t"], "Dancing Queen");
        assert_eq!(hits("dancing+queen")["total"], 1);
        assert_eq!(hits("99")["songs"][0]["a"], "Nena");
        assert_eq!(hits("zzz")["total"], 0);
        assert_eq!(hits("")["songs"], json!([]), "nothing typed, nothing listed");
        assert_eq!(hits("m%C3%BCller")["total"], 0);
        let long = "x".repeat(QUERY_BYTES + 1);
        assert_eq!(get(&svc, &format!("/api/search?k={TOKEN}&q={long}"), 5, t).status, 400);
    }

    #[test]
    fn search_lists_at_most_thirty_but_counts_all() {
        let (tx, _rx) = channel();
        let svc = Service::new(TOKEN.into(), tx);
        svc.set_catalogue((0..100).map(|i| song(&format!("s{i}"), "Band", &format!("Song {i}"))).collect());
        let v = body(&get(&svc, &format!("/api/search?k={TOKEN}&q=band"), 5, Instant::now()));
        assert_eq!((v["songs"].as_array().unwrap().len(), v["total"].as_u64()), (RESULTS, Some(100)));
    }

    #[test]
    fn a_wish_reaches_the_game_once_with_the_clean_name() {
        let (svc, rx) = service();
        let t = Instant::now();
        let g = body(&get(&svc, &format!("/api/search?k={TOKEN}&q=nena"), 5, t))["g"].as_u64().unwrap();
        let r = post(&svc, &format!("/api/add?k={TOKEN}"), &format!(r#"{{"i":2,"g":{g},"name":"  An\u0007na   Lena \n"}}"#), 5, t);
        assert_eq!((r.status, body(&r)), (200, json!({"ok": true, "dup": false})));
        assert_eq!(rx.try_recv().unwrap(), Wish { song: "c/three".into(), name: "Anna Lena".into() });
        // the same song again within two minutes is one wish
        let r = post(&svc, &format!("/api/add?k={TOKEN}"), &format!(r#"{{"i":2,"g":{g},"name":"Bo"}}"#), 6, t + Duration::from_secs(30));
        assert_eq!(body(&r), json!({"ok": true, "dup": true}));
        assert!(rx.try_recv().is_err());
        let r = post(&svc, &format!("/api/add?k={TOKEN}"), &format!(r#"{{"i":2,"g":{g},"name":"Bo"}}"#), 6, t + SAME_SONG + Duration::from_secs(1));
        assert_eq!(body(&r), json!({"ok": true, "dup": false}));
        assert_eq!(rx.try_recv().unwrap().name, "Bo");
    }

    #[test]
    fn a_wish_that_is_malformed_stale_or_unknown_changes_nothing() {
        let (svc, rx) = service();
        let t = Instant::now();
        let url = format!("/api/add?k={TOKEN}");
        assert_eq!(post(&svc, &url, "{", 5, t).status, 400);
        assert_eq!(post(&svc, &url, r#"{"i":"x","g":1}"#, 5, t).status, 400);
        assert_eq!(post(&svc, &url, r#"{"i":0,"g":99}"#, 5, t).status, 409, "a catalogue that changed since the search");
        assert_eq!(post(&svc, &url, r#"{"i":3,"g":1}"#, 5, t).status, 404);
        assert_eq!(post(&svc, &url, r#"{"i":-1,"g":1}"#, 5, t).status, 400);
        let form = Request { method: "POST".into(), path: "/api/add".into(), query: parse_query(&format!("k={TOKEN}")), json_body: false, body: br#"{"i":0,"g":1}"#.to_vec() };
        assert_eq!(svc.handle(&form, IpAddr::from([192, 168, 1, 11]), t).status, 400, "only JSON: a plain HTML form cannot post a wish");
        assert!(rx.try_recv().is_err());
        svc.set_catalogue(vec![song("z", "Z", "Z")]);
        assert_eq!(post(&svc, &url, r#"{"i":0,"g":1}"#, 12, t).status, 409);
    }

    #[test]
    fn nothing_but_a_wish_writes_and_the_methods_are_fixed() {
        let (svc, _rx) = service();
        let t = Instant::now();
        let put = Request { method: "PUT".into(), path: "/api/add".into(), query: parse_query(&format!("k={TOKEN}")), ..Request::default() };
        assert_eq!(svc.handle(&put, IpAddr::from([192, 168, 1, 5]), t).status, 405);
        assert_eq!(post(&svc, &format!("/api/search?k={TOKEN}&q=a"), "", 5, t).status, 405);
        assert_eq!(get(&svc, &format!("/api/add?k={TOKEN}"), 5, t).status, 405);
        assert_eq!(get(&svc, &format!("/etc/passwd?k={TOKEN}"), 5, t).status, 404);
        assert_eq!(get(&svc, &format!("/../../etc/passwd?k={TOKEN}"), 5, t).status, 404);
    }

    #[test]
    fn too_many_wishes_in_a_row_from_one_phone_are_slowed_and_wrong_tokens_lock_it_out() {
        let (svc, _rx) = service();
        let t = Instant::now();
        let url = format!("/api/add?k={TOKEN}");
        let statuses: Vec<u16> = (0..8).map(|_| post(&svc, &url, r#"{"i":0,"g":1}"#, 7, t).status).collect();
        assert_eq!(&statuses[..5], &[200; 5]);
        assert_eq!(&statuses[5..], &[429; 3]);
        assert_eq!(post(&svc, &url, r#"{"i":0,"g":1}"#, 8, t).status, 200, "another phone is not slowed");
        for _ in 0..crate::limit::BAD_TOKENS {
            get(&svc, "/?k=nope", 9, t);
        }
        assert_eq!(get(&svc, &format!("/?k={TOKEN}"), 9, t).status, 429, "even the right token is refused during the lock-out");
        assert_eq!(get(&svc, &format!("/?k={TOKEN}"), 8, t).status, 200);
    }

    #[test]
    fn a_cover_is_served_by_catalogue_position_only() {
        let dir = std::env::temp_dir().join(format!("usn-wish-cover-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let (jpg, big, secret) = (dir.join("c.jpg"), dir.join("big.png"), dir.join("secret.txt"));
        std::fs::write(&jpg, [0xff, 0xd8, 0xff, 0xe0, 1, 2, 3]).unwrap();
        std::fs::write(&big, vec![7u8; COVER_BYTES as usize + 1]).unwrap();
        std::fs::write(&secret, "not a picture").unwrap();
        let (tx, _rx) = channel();
        let svc = Service::new(TOKEN.into(), tx);
        let with = |p: &std::path::Path| Song { cover: Some(p.to_path_buf()), ..song("x", "A", "B") };
        svc.set_catalogue(vec![with(&jpg), with(&big), with(&secret), song("none", "N", "N")]);
        let t = Instant::now();
        let r = get(&svc, &format!("/api/cover?k={TOKEN}&i=0&g=1"), 5, t);
        assert_eq!((r.status, r.content_type, r.body.len()), (200, "image/jpeg", 7));
        assert_eq!(get(&svc, &format!("/api/cover?k={TOKEN}&i=1&g=1"), 5, t).status, 404, "too large");
        assert_eq!(get(&svc, &format!("/api/cover?k={TOKEN}&i=2&g=1"), 5, t).status, 404, "no file is served that is not a picture by name or content");
        assert_eq!(get(&svc, &format!("/api/cover?k={TOKEN}&i=3&g=1"), 5, t).status, 404);
        assert_eq!(get(&svc, &format!("/api/cover?k={TOKEN}&i=0&g=2"), 5, t).status, 404, "stale");
        assert_eq!(get(&svc, &format!("/api/cover?k={TOKEN}&i=../../etc/passwd&g=1"), 5, t).status, 404);
        std::fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn the_queue_needs_the_token_and_shows_only_names_and_readiness() {
        let (svc, _rx) = service();
        let t = Instant::now();
        let url = format!("/api/queue?k={TOKEN}");
        assert_eq!(get(&svc, "/api/queue", 5, t).status, 403);
        assert_eq!(body(&get(&svc, &url, 5, t)), json!({"now": null, "next": []}), "nothing sung before the game says so");
        svc.set_queue(&json!({
            "now": {"artist": "ABBA", "title": "Dancing Queen", "ready": true, "path": "/home/x/secret", "id": "a/one"},
            "next": [{"artist": "Nena", "title": "99 Luftballons\u{7}", "ready": false}, {"artist": "", "title": ""}, {"artist": "Queen", "title": "Bohemian Rhapsody"}],
            "total": 3
        }));
        let v = body(&get(&svc, &url, 5, t));
        assert_eq!(v["now"], json!({"a": "ABBA", "t": "Dancing Queen", "ready": true}));
        assert_eq!(v["next"], json!([{"a": "Nena", "t": "99 Luftballons", "ready": false}, {"a": "Queen", "t": "Bohemian Rhapsody", "ready": false}]));
        assert_eq!(v["total"], 3);
        svc.set_queue(&json!({"next": (0..50).map(|i| json!({"artist": "A", "title": format!("T{i}"), "ready": true})).collect::<Vec<_>>()}));
        assert_eq!(body(&get(&svc, &url, 5, t))["next"].as_array().map(Vec::len), Some(QUEUE_NEXT));
        assert_eq!(post(&svc, &url, "", 5, t).status, 405);
    }

    #[test]
    fn a_page_polling_the_queue_every_three_seconds_is_never_slowed() {
        let (svc, _rx) = service();
        let t = Instant::now();
        let url = format!("/api/queue?k={TOKEN}");
        for i in 0..200 {
            assert_eq!(get(&svc, &url, 5, t + Duration::from_secs(3 * i)).status, 200);
        }
    }

    #[test]
    fn names_are_cleaned_and_cut() {
        assert_eq!(clean_name("  Anna \t Lena "), "Anna Lena");
        assert_eq!(clean_name(&"ä".repeat(40)).chars().count(), NAME_CHARS);
        assert_eq!(clean_name("\u{0}\u{1b}[31m"), "[31m");
        assert_eq!(clean_name(""), "");
    }

    #[test]
    fn query_text_decodes() {
        assert_eq!(parse_query("q=a%20b+c&k=x&e=&bad=%zz%2"), vec![("q".into(), "a b c".into()), ("k".into(), "x".into()), ("e".into(), "".into()), ("bad".into(), "%zz%2".into())]);
    }
}
