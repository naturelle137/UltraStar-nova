// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The socket loop: HTTP/1.1 subset, one request per connection. Requests are bounded (header
//! size, body size, time), connections are bounded, nothing is kept alive.

use crate::service::{parse_query, Request, Response, Service};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

pub const MAX_HEADER: usize = 8 * 1024;
pub const MAX_BODY: usize = 1024;
/// Time a client has for its whole request.
pub const REQUEST_TIME: Duration = Duration::from_secs(5);
/// Connections served at the same time; more are closed unanswered.
pub const MAX_CONNECTIONS: usize = 16;

/// Policy the browser enforces on the page: its own script and style, pictures and requests from
/// the same origin only.
const CSP: &str = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'";

pub fn serve(listener: TcpListener, svc: Arc<Service>) {
    let active = Arc::new(AtomicUsize::new(0));
    for conn in listener.incoming() {
        let Ok(conn) = conn else { continue };
        if active.fetch_add(1, Ordering::SeqCst) >= MAX_CONNECTIONS {
            active.fetch_sub(1, Ordering::SeqCst);
            continue;
        }
        let (svc, active) = (svc.clone(), active.clone());
        let spawned = std::thread::Builder::new().name("wish-conn".into()).spawn({
            let active = active.clone();
            move || {
                let _ = handle(conn, &svc);
                active.fetch_sub(1, Ordering::SeqCst);
            }
        });
        if spawned.is_err() {
            active.fetch_sub(1, Ordering::SeqCst);
        }
    }
}

fn handle(mut conn: TcpStream, svc: &Service) -> std::io::Result<()> {
    let peer = conn.peer_addr()?.ip();
    let started = Instant::now();
    conn.set_read_timeout(Some(REQUEST_TIME))?;
    conn.set_write_timeout(Some(REQUEST_TIME))?;
    let response = match read_request(&mut conn, started) {
        Ok(req) => svc.handle(&req, peer, Instant::now()),
        Err(Refused::Closed) => return Ok(()),
        Err(Refused::TooLarge) => Response { status: 413, content_type: "application/json", body: br#"{"error":"too-large"}"#.to_vec() },
        Err(Refused::Bad) => Response { status: 400, content_type: "application/json", body: br#"{"error":"bad-request"}"#.to_vec() },
    };
    write_response(&mut conn, &response)
}

#[derive(Debug, PartialEq, Eq)]
pub enum Refused {
    Closed,
    TooLarge,
    Bad,
}

fn read_request(conn: &mut impl Read, started: Instant) -> Result<Request, Refused> {
    let mut buf = Vec::with_capacity(1024);
    let mut chunk = [0u8; 1024];
    let end = loop {
        if let Some(p) = buf.windows(4).position(|w| w == b"\r\n\r\n") {
            break p;
        }
        if buf.len() > MAX_HEADER {
            return Err(Refused::TooLarge);
        }
        if started.elapsed() > REQUEST_TIME {
            return Err(Refused::Closed);
        }
        match conn.read(&mut chunk) {
            Ok(0) | Err(_) => return Err(Refused::Closed),
            Ok(n) => buf.extend_from_slice(&chunk[..n]),
        }
    };
    let head = std::str::from_utf8(&buf[..end]).map_err(|_| Refused::Bad)?;
    let mut lines = head.split("\r\n");
    let mut first = lines.next().unwrap_or("").split(' ');
    let (method, target, version) = (first.next().unwrap_or(""), first.next().unwrap_or(""), first.next().unwrap_or(""));
    if method.is_empty() || !target.starts_with('/') || !version.starts_with("HTTP/1.") {
        return Err(Refused::Bad);
    }
    let (mut length, mut json_body) = (0usize, false);
    for line in lines {
        let Some((name, value)) = line.split_once(':') else { return Err(Refused::Bad) };
        let value = value.trim();
        match name.to_ascii_lowercase().as_str() {
            "content-length" => length = value.parse().map_err(|_| Refused::Bad)?,
            "content-type" => json_body = value.split(';').next().is_some_and(|t| t.trim().eq_ignore_ascii_case("application/json")),
            "transfer-encoding" => return Err(Refused::Bad),
            _ => {}
        }
    }
    if length > MAX_BODY {
        return Err(Refused::TooLarge);
    }
    let mut body = buf[end + 4..].to_vec();
    while body.len() < length {
        if started.elapsed() > REQUEST_TIME {
            return Err(Refused::Closed);
        }
        match conn.read(&mut chunk) {
            Ok(0) | Err(_) => return Err(Refused::Closed),
            Ok(n) => body.extend_from_slice(&chunk[..n]),
        }
    }
    body.truncate(length);
    let (path, query) = target.split_once('?').unwrap_or((target, ""));
    Ok(Request { method: method.into(), path: path.into(), query: parse_query(query), json_body, body })
}

fn write_response(conn: &mut impl Write, r: &Response) -> std::io::Result<()> {
    let head = format!(
        "HTTP/1.1 {} {}\r\nContent-Type: {}\r\nContent-Length: {}\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nReferrer-Policy: no-referrer\r\nContent-Security-Policy: {CSP}\r\nConnection: close\r\n\r\n",
        r.status,
        r.reason(),
        r.content_type,
        r.body.len()
    );
    conn.write_all(head.as_bytes())?;
    conn.write_all(&r.body)?;
    conn.flush()
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::mpsc::channel;

    fn parse(raw: &[u8]) -> Result<Request, Refused> {
        read_request(&mut &raw[..], Instant::now())
    }

    #[test]
    fn a_request_is_parsed_with_query_and_json_body() {
        let r = parse(b"POST /api/add?k=abc&x=1 HTTP/1.1\r\nHost: h\r\nContent-Type: application/json; charset=utf-8\r\nContent-Length: 7\r\n\r\n{\"i\":1}").unwrap();
        assert_eq!((r.method.as_str(), r.path.as_str(), r.json_body, r.body.as_slice()), ("POST", "/api/add", true, &b"{\"i\":1}"[..]));
        assert_eq!(r.query, vec![("k".to_string(), "abc".to_string()), ("x".to_string(), "1".to_string())]);
        assert!(!parse(b"POST /a HTTP/1.1\r\nContent-Type: text/plain\r\nContent-Length: 0\r\n\r\n").unwrap().json_body);
    }

    #[test]
    fn oversize_malformed_and_chunked_requests_are_refused() {
        assert_eq!(parse(b"GET / HTTP/1.1\r\nX: y\r\n\r\n").map(|r| r.path), Ok("/".to_string()));
        assert_eq!(parse(&[b"GET / HTTP/1.1\r\nX: ".to_vec(), vec![b'a'; MAX_HEADER + 10]].concat()).unwrap_err(), Refused::TooLarge);
        assert_eq!(parse(b"POST /api/add HTTP/1.1\r\nContent-Length: 5000\r\n\r\n").unwrap_err(), Refused::TooLarge);
        assert_eq!(parse(b"POST /api/add HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\n").unwrap_err(), Refused::Bad);
        assert_eq!(parse(b"GET http://evil/ HTTP/1.1\r\n\r\n").unwrap_err(), Refused::Bad);
        assert_eq!(parse(b"GET / SPDY/9\r\n\r\n").unwrap_err(), Refused::Bad);
        assert_eq!(parse(b"GET / HTTP/1.1\r\nbroken header\r\n\r\n").unwrap_err(), Refused::Bad);
        assert_eq!(parse(b"GET / HTTP/1.1\r\n").unwrap_err(), Refused::Closed, "ends before the empty line");
        assert_eq!(parse(b"POST /a HTTP/1.1\r\nContent-Length: 9\r\n\r\nabc").unwrap_err(), Refused::Closed, "body shorter than announced");
    }

    #[test]
    fn a_real_socket_serves_the_page_a_search_and_a_wish_and_closes() {
        let (tx, rx) = channel();
        let svc = Arc::new(Service::new("tok".into(), tx));
        svc.set_catalogue(vec![crate::service::Song { id: "a/b".into(), artist: "ABBA".into(), title: "SOS".into(), cover: None }]);
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let addr = listener.local_addr().unwrap();
        std::thread::spawn({
            let svc = svc.clone();
            move || serve(listener, svc)
        });
        let ask = |raw: String| {
            let mut c = TcpStream::connect(addr).unwrap();
            c.write_all(raw.as_bytes()).unwrap();
            let mut out = String::new();
            c.read_to_string(&mut out).unwrap();
            out
        };
        let page = ask("GET /?k=tok HTTP/1.1\r\nHost: x\r\n\r\n".into());
        assert!(page.starts_with("HTTP/1.1 200 OK") && page.contains("Content-Security-Policy: default-src 'none'") && page.contains("Cache-Control: no-store"), "{page}");
        assert!(ask("GET /?k=bad HTTP/1.1\r\n\r\n".into()).starts_with("HTTP/1.1 403"));
        let found = ask("GET /api/search?k=tok&q=abba HTTP/1.1\r\n\r\n".into());
        assert!(found.contains(r#""t":"SOS""#), "{found}");
        let body = r#"{"i":0,"g":1,"name":"Eva"}"#;
        let sent = ask(format!("POST /api/add?k=tok HTTP/1.1\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\r\n{body}", body.len()));
        assert!(sent.starts_with("HTTP/1.1 200") && sent.ends_with(r#"{"dup":false,"ok":true}"#), "{sent}");
        assert_eq!(rx.recv_timeout(Duration::from_secs(2)).unwrap().name, "Eva");
    }
}
