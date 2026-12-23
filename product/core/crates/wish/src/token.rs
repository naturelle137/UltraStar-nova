// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The token of one evening: short enough to type from the TV, long enough that guessing it fails
//! against the rate limit (`limit`).

use std::io::Read;

/// Lower-case letters and digits without the look-alikes `i l o 0 1`.
const ALPHABET: &[u8; 31] = b"abcdefghjkmnpqrstuvwxyz23456789";
pub const LENGTH: usize = 12;

/// A new token from the operating system's random source. Fails when it cannot be read; there is
/// no fallback to a weaker source.
pub fn generate() -> std::io::Result<String> {
    let mut random = std::fs::File::open("/dev/urandom")?;
    let mut token = String::with_capacity(LENGTH);
    let mut buf = [0u8; 64];
    while token.len() < LENGTH {
        random.read_exact(&mut buf)?;
        // 248 = 8 * 31: a byte above it is dropped, so every letter is equally likely
        token.extend(buf.iter().filter(|b| **b < 248).map(|b| ALPHABET[(*b % 31) as usize] as char).take(LENGTH - token.len()));
    }
    Ok(token)
}

/// Equality in time that does not depend on where the texts differ.
pub fn equal(a: &str, b: &str) -> bool {
    let (a, b) = (a.as_bytes(), b.as_bytes());
    let mut diff = a.len() ^ b.len();
    for i in 0..a.len().max(b.len()) {
        diff |= usize::from(a.get(i).copied().unwrap_or(0) ^ b.get(i).copied().unwrap_or(0));
    }
    diff == 0
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_token_has_the_length_and_alphabet_and_is_new_every_time() {
        let a = generate().unwrap();
        let b = generate().unwrap();
        assert_eq!(a.len(), LENGTH);
        assert!(a.bytes().all(|c| ALPHABET.contains(&c)), "{a}");
        assert_ne!(a, b, "two evenings never share a token");
    }

    #[test]
    fn equality_is_exact() {
        assert!(equal("abc", "abc"));
        assert!(!equal("abc", "abd"));
        assert!(!equal("abc", "ab"));
        assert!(!equal("", "a"));
        assert!(equal("", ""));
    }
}
