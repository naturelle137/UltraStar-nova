// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-wishd`: the LAN helper of the song wishes (issue #833). Started by the game with its
//! standard input and output connected; it ends when the game closes its standard input (the
//! game ended, or the setting was turned off), and with it the port.
//!
//! Standard input, one JSON object per line:
//!   `{"catalogue":[{"id","artist","title","cover"}, ...]}`  the songs guests may wish (replaces the former list)
//! Standard output, one JSON object per line:
//!   `{"ready":{"url","port"}}` once the page is served, or `{"error":CODE}` and exit 1
//!   `{"wish":{"song","name"}}` a guest wants this song
//! Options: `--bind IP` (default: the address of the local network, private ranges only),
//! `--port N` (default 8765; when taken, any free port; `0` = any).

use std::io::{BufRead, Write};
use std::net::{IpAddr, Ipv4Addr, TcpListener, UdpSocket};
use std::sync::mpsc::channel;
use std::sync::Arc;
use usn_wish::service::{Service, Song};

const DEFAULT_PORT: u16 = 8765;
/// A catalogue line larger than this is dropped.
const MAX_LINE: usize = 32 << 20;

fn say(v: serde_json::Value) {
    let mut out = std::io::stdout().lock();
    let _ = writeln!(out, "{v}");
    let _ = out.flush();
}

fn fail(code: &str) -> ! {
    say(serde_json::json!({"error": code}));
    std::process::exit(1)
}

/// The address of this machine on its local network: the one the system would use towards an
/// outside address (nothing is sent). Only private and link-local IPv4 ranges count: a helper that
/// would face the internet does not start.
fn lan_ip() -> Option<IpAddr> {
    let s = UdpSocket::bind("0.0.0.0:0").ok()?;
    s.connect("192.0.2.1:9").ok()?;
    match s.local_addr().ok()?.ip() {
        IpAddr::V4(ip) if ip.is_private() || ip.is_link_local() => Some(IpAddr::V4(ip)),
        _ => None,
    }
}

fn parse_catalogue(line: &str) -> Option<Vec<Song>> {
    let v: serde_json::Value = serde_json::from_str(line).ok()?;
    let songs = v.get("catalogue")?.as_array()?;
    Some(
        songs
            .iter()
            .filter_map(|s| {
                let text = |k: &str| s.get(k).and_then(|v| v.as_str()).map(String::from);
                Some(Song { id: text("id")?, artist: text("artist").unwrap_or_default(), title: text("title").unwrap_or_default(), cover: text("cover").filter(|c| !c.is_empty()).map(Into::into) })
            })
            .collect(),
    )
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let opt = |name: &str| args.iter().position(|a| a == name).and_then(|i| args.get(i + 1)).cloned();
    let bind: IpAddr = match opt("--bind") {
        Some(b) => b.parse().unwrap_or_else(|_| fail("bad-bind")),
        None => lan_ip().unwrap_or_else(|| fail("no-lan")),
    };
    let wanted: u16 = opt("--port").map_or(DEFAULT_PORT, |p| p.parse().unwrap_or_else(|_| fail("bad-port")));
    // one address, never the wildcard: the port is not open on any other interface
    if bind.is_unspecified() || bind == IpAddr::V4(Ipv4Addr::BROADCAST) {
        fail("bad-bind");
    }
    let listener = TcpListener::bind((bind, wanted)).or_else(|_| TcpListener::bind((bind, 0))).unwrap_or_else(|_| fail("bind-failed"));
    let port = listener.local_addr().map(|a| a.port()).unwrap_or_else(|_| fail("bind-failed"));
    let token = usn_wish::token::generate().unwrap_or_else(|_| fail("no-random"));
    let (tx, wishes) = channel();
    let svc = Arc::new(Service::new(token.clone(), tx));
    let url = format!("http://{bind}:{port}/?k={token}");
    std::thread::spawn({
        let svc = svc.clone();
        move || usn_wish::net::serve(listener, svc)
    });
    // the game closes our input when it ends or the setting goes off: then the port goes with us
    std::thread::spawn({
        let svc = svc.clone();
        move || {
            let mut input = std::io::BufReader::new(std::io::stdin().lock());
            loop {
                let mut line = String::new();
                match std::io::Read::take(&mut input, MAX_LINE as u64).read_line(&mut line) {
                    Ok(0) | Err(_) => std::process::exit(0),
                    Ok(_) => {
                        if let Some(songs) = parse_catalogue(&line) {
                            svc.set_catalogue(songs);
                        }
                    }
                }
            }
        }
    });
    say(serde_json::json!({"ready": {"url": url, "port": port}}));
    for w in wishes {
        say(serde_json::json!({"wish": {"song": w.song, "name": w.name}}));
    }
}
