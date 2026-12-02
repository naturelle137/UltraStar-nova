// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Minimal JSON reader for the events object `{"cues_s": [...], "responses_s": [...]}`.
//! Unknown keys are skipped; anything malformed is an error, never a panic.

const MAX_DEPTH: usize = 64;

struct P<'a> {
    s: &'a [u8],
    i: usize,
}

type R<T> = Result<T, String>;

impl P<'_> {
    fn ws(&mut self) {
        while matches!(self.s.get(self.i), Some(b' ' | b'\t' | b'\n' | b'\r')) {
            self.i += 1;
        }
    }
    fn eat(&mut self, c: u8) -> R<()> {
        self.ws();
        if self.s.get(self.i) == Some(&c) {
            self.i += 1;
            Ok(())
        } else {
            Err(format!("expected '{}' at byte {}", c as char, self.i))
        }
    }
    fn peek(&mut self) -> Option<u8> {
        self.ws();
        self.s.get(self.i).copied()
    }
    fn string(&mut self) -> R<String> {
        self.eat(b'"')?;
        let mut out = Vec::new();
        loop {
            let c = *self.s.get(self.i).ok_or("unterminated string")?;
            self.i += 1;
            match c {
                b'"' => return String::from_utf8(out).map_err(|e| e.to_string()),
                b'\\' => {
                    let e = *self.s.get(self.i).ok_or("unterminated escape")?;
                    self.i += 1;
                    match e {
                        b'"' | b'\\' | b'/' => out.push(e),
                        b'n' => out.push(b'\n'),
                        b't' => out.push(b'\t'),
                        b'r' => out.push(b'\r'),
                        b'b' => out.push(8),
                        b'f' => out.push(12),
                        b'u' => {
                            // keys we need are ASCII; keep a placeholder, skip the 4 hex digits
                            self.i += 4;
                            out.push(b'?');
                        }
                        _ => return Err("bad escape".into()),
                    }
                }
                0..=0x1f => return Err("control character in string".into()),
                _ => out.push(c),
            }
        }
    }
    fn number(&mut self) -> R<f64> {
        let st = self.i;
        while matches!(self.s.get(self.i), Some(b'0'..=b'9' | b'-' | b'+' | b'.' | b'e' | b'E')) {
            self.i += 1;
        }
        let t = std::str::from_utf8(&self.s[st..self.i]).map_err(|e| e.to_string())?;
        let ok = {
            let u = t.strip_prefix('-').unwrap_or(t);
            u.as_bytes().first().is_some_and(u8::is_ascii_digit)
                && !(u.len() > 1 && u.starts_with('0') && u.as_bytes()[1].is_ascii_digit())
        };
        if !ok {
            return Err(format!("bad number at byte {st}"));
        }
        t.parse::<f64>().map_err(|_| format!("bad number at byte {st}"))
    }
    /// Skip any value; array of numbers is returned by `numbers`.
    fn skip(&mut self, depth: usize) -> R<()> {
        if depth > MAX_DEPTH {
            return Err("nesting too deep".into());
        }
        match self.peek().ok_or("unexpected end")? {
            b'{' => {
                self.i += 1;
                if self.peek() == Some(b'}') {
                    self.i += 1;
                    return Ok(());
                }
                loop {
                    self.string()?;
                    self.eat(b':')?;
                    self.skip(depth + 1)?;
                    match self.peek() {
                        Some(b',') => self.i += 1,
                        _ => return self.eat(b'}'),
                    }
                }
            }
            b'[' => {
                self.i += 1;
                if self.peek() == Some(b']') {
                    self.i += 1;
                    return Ok(());
                }
                loop {
                    self.skip(depth + 1)?;
                    match self.peek() {
                        Some(b',') => self.i += 1,
                        _ => return self.eat(b']'),
                    }
                }
            }
            b'"' => self.string().map(drop),
            b't' => self.lit(b"true"),
            b'f' => self.lit(b"false"),
            b'n' => self.lit(b"null"),
            _ => self.number().map(drop),
        }
    }
    fn lit(&mut self, w: &[u8]) -> R<()> {
        if self.s[self.i..].starts_with(w) {
            self.i += w.len();
            Ok(())
        } else {
            Err(format!("bad literal at byte {}", self.i))
        }
    }
    fn numbers(&mut self) -> R<Vec<f64>> {
        self.eat(b'[')?;
        let mut v = Vec::new();
        if self.peek() == Some(b']') {
            self.i += 1;
            return Ok(v);
        }
        loop {
            self.ws();
            v.push(self.number()?);
            match self.peek() {
                Some(b',') => self.i += 1,
                _ => {
                    self.eat(b']')?;
                    return Ok(v);
                }
            }
        }
    }
}

/// Parses the events object into `(cues_s, responses_s)`; both keys are required.
pub fn parse_events(data: &[u8]) -> Result<(Vec<f64>, Vec<f64>), String> {
    let mut p = P { s: data, i: 0 };
    p.eat(b'{')?;
    let (mut cues, mut resp) = (None, None);
    if p.peek() == Some(b'}') {
        p.i += 1;
    } else {
        loop {
            let key = p.string()?;
            p.eat(b':')?;
            match key.as_str() {
                "cues_s" => cues = Some(p.numbers()?),
                "responses_s" => resp = Some(p.numbers()?),
                _ => p.skip(0)?,
            }
            match p.peek() {
                Some(b',') => p.i += 1,
                _ => {
                    p.eat(b'}')?;
                    break;
                }
            }
        }
    }
    if p.peek().is_some() {
        return Err("trailing data".into());
    }
    Ok((cues.ok_or("missing cues_s")?, resp.ok_or("missing responses_s")?))
}
