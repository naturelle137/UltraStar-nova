// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Rate limit per peer address: one token bucket per kind of request, and a lock-out of a peer
//! that sends wrong tokens. Time is passed in, so the tests need no sleeping.

use std::collections::{HashMap, VecDeque};
use std::net::IpAddr;
use std::time::{Duration, Instant};

/// Kinds of request with their own budget.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Class {
    /// The page and its script and style.
    Page,
    /// Search as you type.
    Search,
    /// Cover pictures (a result list loads many at once).
    Cover,
    /// A wish: ten a minute after a burst of five.
    Add,
    /// The queue the page polls every few seconds (several tabs and phones behind one address are fine).
    Queue,
}

impl Class {
    const ALL: [Class; 5] = [Class::Page, Class::Search, Class::Cover, Class::Add, Class::Queue];

    /// (burst, refill per second)
    fn budget(self) -> (f64, f64) {
        match self {
            Class::Page => (12.0, 1.0),
            Class::Search => (20.0, 5.0),
            Class::Cover => (80.0, 40.0),
            Class::Add => (5.0, 1.0 / 6.0),
            Class::Queue => (10.0, 1.0),
        }
    }

    fn slot(self) -> usize {
        Self::ALL.iter().position(|c| *c == self).unwrap_or(0)
    }
}

/// Wrong tokens that lock a peer out ...
pub const BAD_TOKENS: usize = 10;
/// ... when they come within this time ...
pub const BAD_WINDOW: Duration = Duration::from_secs(60);
/// ... for this long.
pub const LOCKOUT: Duration = Duration::from_secs(120);
/// Peers kept in memory; more than that drops the idle ones.
const MAX_PEERS: usize = 1024;

struct Peer {
    buckets: [(f64, Instant); 5],
    bad: VecDeque<Instant>,
    locked_until: Option<Instant>,
    last: Instant,
}

impl Peer {
    fn new(now: Instant) -> Peer {
        let mut buckets = [(0.0, now); 5];
        for c in Class::ALL {
            buckets[c.slot()].0 = c.budget().0;
        }
        Peer { buckets, bad: VecDeque::new(), locked_until: None, last: now }
    }
}

#[derive(Default)]
pub struct Limiter {
    peers: HashMap<IpAddr, Peer>,
}

impl Limiter {
    fn peer(&mut self, ip: IpAddr, now: Instant) -> &mut Peer {
        if self.peers.len() >= MAX_PEERS && !self.peers.contains_key(&ip) {
            self.peers.retain(|_, p| now.duration_since(p.last) < Duration::from_secs(60) || p.locked_until.is_some_and(|t| t > now));
            if self.peers.len() >= MAX_PEERS {
                self.peers.clear();
            }
        }
        let p = self.peers.entry(ip).or_insert_with(|| Peer::new(now));
        p.last = now;
        p
    }

    /// May this peer make a request of this kind now? Takes one from its bucket when it may.
    pub fn allow(&mut self, ip: IpAddr, class: Class, now: Instant) -> bool {
        let p = self.peer(ip, now);
        if p.locked_until.is_some_and(|t| t > now) {
            return false;
        }
        let (burst, per_s) = class.budget();
        let (level, at) = &mut p.buckets[class.slot()];
        *level = (*level + now.duration_since(*at).as_secs_f64() * per_s).min(burst);
        *at = now;
        if *level < 1.0 {
            return false;
        }
        *level -= 1.0;
        true
    }

    /// The peer sent a wrong or missing token. Too many of them lock it out.
    pub fn bad_token(&mut self, ip: IpAddr, now: Instant) {
        let p = self.peer(ip, now);
        p.bad.push_back(now);
        while p.bad.front().is_some_and(|t| now.duration_since(*t) > BAD_WINDOW) {
            p.bad.pop_front();
        }
        if p.bad.len() >= BAD_TOKENS {
            p.locked_until = Some(now + LOCKOUT);
            p.bad.clear();
        }
    }

    pub fn locked(&mut self, ip: IpAddr, now: Instant) -> bool {
        self.peer(ip, now).locked_until.is_some_and(|t| t > now)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ip(n: u8) -> IpAddr {
        IpAddr::from([192, 168, 1, n])
    }

    #[test]
    fn a_burst_is_allowed_then_the_bucket_refills_over_time() {
        let (mut l, t0) = (Limiter::default(), Instant::now());
        let burst = (0..100).take_while(|_| l.allow(ip(1), Class::Add, t0)).count();
        assert_eq!(burst, 5);
        assert!(!l.allow(ip(1), Class::Add, t0 + Duration::from_secs(5)), "one wish per six seconds");
        assert!(l.allow(ip(1), Class::Add, t0 + Duration::from_secs(7)));
        assert!(!l.allow(ip(1), Class::Add, t0 + Duration::from_secs(8)));
    }

    #[test]
    fn peers_and_kinds_have_their_own_budget() {
        let (mut l, t0) = (Limiter::default(), Instant::now());
        while l.allow(ip(1), Class::Add, t0) {}
        assert!(l.allow(ip(2), Class::Add, t0), "another phone is not slowed");
        assert!(l.allow(ip(1), Class::Search, t0), "searching is not a wish");
    }

    #[test]
    fn ten_wrong_tokens_lock_the_peer_out_for_every_request_until_the_time_is_over() {
        let (mut l, t0) = (Limiter::default(), Instant::now());
        for i in 0..BAD_TOKENS {
            assert!(l.allow(ip(9), Class::Page, t0 + Duration::from_secs(i as u64 * 10)) || i > 0);
            l.bad_token(ip(9), t0 + Duration::from_millis(i as u64 * 100));
        }
        let t1 = t0 + Duration::from_secs(2);
        assert!(l.locked(ip(9), t1) && !l.allow(ip(9), Class::Search, t1));
        assert!(l.allow(ip(8), Class::Search, t1), "only the guesser");
        assert!(!l.locked(ip(9), t0 + LOCKOUT + Duration::from_secs(2)));
    }

    #[test]
    fn wrong_tokens_spread_over_more_than_the_window_do_not_lock() {
        let (mut l, t0) = (Limiter::default(), Instant::now());
        for i in 0..40u64 {
            l.bad_token(ip(3), t0 + Duration::from_secs(i * 10));
        }
        assert!(!l.locked(ip(3), t0 + Duration::from_secs(400)));
    }

    #[test]
    fn the_peer_table_stays_bounded() {
        let (mut l, t0) = (Limiter::default(), Instant::now());
        for n in 0..(MAX_PEERS as u32 * 3) {
            l.allow(IpAddr::from(n.to_be_bytes()), Class::Page, t0);
        }
        assert!(l.peers.len() <= MAX_PEERS);
    }
}
