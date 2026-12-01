// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Locale formatting and message lookup for `de` and `en` (DR-IF15, ML-C22). Prototype rules of
//! tests/conformance/i18n-format: two fractional digits, round half away from zero on the decimal
//! string (no binary floats), thousands grouped by three, de `1.234,56` / en `1,234.56`; percent
//! takes a fraction (`12,50 %` / `12.50%`); duration is whole seconds as `mm:ss`; dates are
//! `DD.MM.YYYY` / `MM/DD/YYYY`; lookup uses `{name}` placeholders with exact argument sets.

pub mod json;

use json::{quote, Json};

#[derive(Clone, Copy, PartialEq)]
pub enum Locale {
    De,
    En,
}

impl Locale {
    pub fn parse(s: &str) -> Result<Locale, String> {
        match s {
            "de" => Ok(Locale::De),
            "en" => Ok(Locale::En),
            _ => Err(format!("unsupported locale {s:?}")),
        }
    }
}

/// Decimal string with two fractional digits, half away from zero, grouped by locale.
/// `shift` moves the decimal point right (2 for percent of a fraction).
pub fn decimal(value: &str, shift: usize, loc: Locale) -> Result<String, String> {
    let (neg, rest) = match value.strip_prefix('-') {
        Some(r) => (true, r),
        None => (false, value.strip_prefix('+').unwrap_or(value)),
    };
    let (int, frac) = rest.split_once('.').unwrap_or((rest, ""));
    let digits = |s: &str| s.bytes().all(|b| b.is_ascii_digit());
    if !digits(int) || !digits(frac) || (int.is_empty() && frac.is_empty()) || int.len() + frac.len() > 4096 {
        return Err(format!("bad decimal {value:?}"));
    }
    // all digits with the point after `int_len` of them
    let mut all: Vec<u8> = int.bytes().chain(frac.bytes()).map(|b| b - b'0').collect();
    let mut int_len = int.len() + shift;
    while all.len() < int_len + 2 {
        all.push(0);
    }
    let round_up = all.get(int_len + 2).is_some_and(|&d| d >= 5);
    all.truncate(int_len + 2);
    if round_up {
        let mut i = all.len();
        loop {
            if i == 0 {
                all.insert(0, 1);
                int_len += 1;
                break;
            }
            i -= 1;
            if all[i] == 9 {
                all[i] = 0;
            } else {
                all[i] += 1;
                break;
            }
        }
    }
    let int_digits: String = all[..int_len].iter().map(|d| (b'0' + d) as char).collect::<String>();
    let int_digits = match int_digits.trim_start_matches('0') {
        "" => "0",
        t => t,
    };
    let (group, point) = if loc == Locale::De { ('.', ',') } else { (',', '.') };
    let mut out = String::new();
    if neg {
        out.push('-');
    }
    for (i, c) in int_digits.chars().enumerate() {
        if i > 0 && (int_digits.len() - i) % 3 == 0 {
            out.push(group);
        }
        out.push(c);
    }
    out.push(point);
    out.extend(all[int_len..].iter().map(|d| (b'0' + d) as char));
    Ok(out)
}

pub fn duration(seconds: u64) -> String {
    format!("{:02}:{:02}", seconds / 60, seconds % 60)
}

pub fn date(iso: &str, loc: Locale) -> Result<String, String> {
    let bad = || format!("bad date {iso:?}");
    let b = iso.as_bytes();
    if b.len() != 10 || b[4] != b'-' || b[7] != b'-' {
        return Err(bad());
    }
    let num = |r: std::ops::Range<usize>| -> Result<u32, String> {
        let s = &iso[r];
        if s.bytes().all(|c| c.is_ascii_digit()) { s.parse().map_err(|_| bad()) } else { Err(bad()) }
    };
    let (y, m, d) = (num(0..4)?, num(5..7)?, num(8..10)?);
    let leap = y % 4 == 0 && (y % 100 != 0 || y % 400 == 0);
    let max = match m {
        1 | 3 | 5 | 7 | 8 | 10 | 12 => 31,
        4 | 6 | 9 | 11 => 30,
        2 if leap => 29,
        2 => 28,
        _ => return Err(bad()),
    };
    if y == 0 || d == 0 || d > max {
        return Err(bad());
    }
    Ok(match loc {
        Locale::De => format!("{d:02}.{m:02}.{y:04}"),
        Locale::En => format!("{m:02}/{d:02}/{y:04}"),
    })
}

/// Placeholder names in `{name}` order; `{{` and `}}` are literal braces.
fn fields(template: &str) -> Result<Vec<String>, String> {
    let mut out = Vec::new();
    let mut it = template.chars().peekable();
    while let Some(c) = it.next() {
        match c {
            '{' if it.peek() == Some(&'{') => {
                it.next();
            }
            '}' if it.peek() == Some(&'}') => {
                it.next();
            }
            '{' => {
                let mut name = String::new();
                loop {
                    match it.next() {
                        Some('}') => break,
                        Some(c) if c.is_alphanumeric() || c == '_' => name.push(c),
                        _ => return Err(format!("bad placeholder in {template:?}")),
                    }
                }
                if name.is_empty() {
                    return Err("empty placeholder".into());
                }
                out.push(name);
            }
            '}' => return Err(format!("single '}}' in {template:?}")),
            _ => {}
        }
    }
    Ok(out)
}

fn fill(template: &str, args: &[(String, String)]) -> String {
    let mut out = String::new();
    let mut it = template.chars().peekable();
    while let Some(c) = it.next() {
        match c {
            '{' | '}' if it.peek() == Some(&c) => {
                it.next();
                out.push(c);
            }
            '{' => {
                let name: String = it.by_ref().take_while(|&c| c != '}').collect();
                if let Some((_, v)) = args.iter().find(|(k, _)| *k == name) {
                    out.push_str(v);
                }
            }
            _ => out.push(c),
        }
    }
    out
}

fn entry<'a>(cat: Option<&'a Json>, id: &str) -> Result<Option<&'a Json>, String> {
    match cat {
        None => Ok(None),
        Some(Json::Arr(a)) => Ok(a.iter().find(|e| e.get("id") == Some(&Json::Str(id.into())))),
        Some(_) => Err("catalogue must be a list".into()),
    }
}

fn lookup(req: &Json, loc: Locale) -> Result<String, String> {
    let Some(Json::Str(id)) = req.get("id") else { return Err("id required".into()) };
    let cats = req.get("catalogues").ok_or("catalogues required")?;
    let local_key = if loc == Locale::De { "de" } else { "en" };
    let local = entry(cats.get(local_key), id)?;
    let de = entry(cats.get("de"), id)?;
    let Some(e) = local.or(de) else { return Ok("{\"code\":\"missing-id\"}".into()) };
    let code = if local.is_some() { "ok" } else { "fallback" };
    let mut args: Vec<(String, String)> = Vec::new();
    let mut count = None;
    match req.get("args") {
        None => {}
        Some(Json::Obj(o)) => {
            for (k, v) in o {
                let s = match v {
                    Json::Str(s) => s.clone(),
                    Json::Num(n, true) if n.abs() < 9e15 => format!("{}", *n as i64),
                    _ => return Err(format!("argument {k:?} must be a string or integer")),
                };
                if k == "count" {
                    count = Some(s.clone());
                }
                args.push((k.clone(), s));
            }
        }
        Some(_) => return Err("args must be an object".into()),
    }
    let template = match (e.get("text"), e.get("plural")) {
        (Some(Json::Str(t)), _) => t,
        (None, Some(p)) => match p.get(if count.as_deref() == Some("1") { "one" } else { "other" }) {
            Some(Json::Str(t)) => t,
            _ => return Err("plural form missing".into()),
        },
        _ => return Err("entry needs text or plural".into()),
    };
    let names = fields(template)?;
    if names.iter().any(|n| !args.iter().any(|(k, _)| k == n)) {
        return Ok("{\"code\":\"missing-placeholder\"}".into());
    }
    if args.iter().any(|(k, _)| !names.contains(k)) {
        return Ok("{\"code\":\"surplus-placeholder\"}".into());
    }
    Ok(format!("{{\"code\":\"{code}\",\"value\":{}}}", quote(&fill(template, &args))))
}

/// One request document in, one response document out. `Err` means a malformed request.
pub fn respond(request: &str) -> Result<String, String> {
    let req = json::parse(request)?;
    let (Some(Json::Str(op)), Some(Json::Str(l))) = (req.get("op"), req.get("locale")) else {
        return Err("op and locale required".into());
    };
    let loc = Locale::parse(l)?;
    let ok = |v: String| format!("{{\"code\":\"ok\",\"value\":{}}}", quote(&v));
    match op.as_str() {
        "decimal" | "percent" => {
            let Some(Json::Str(v)) = req.get("value") else { return Err("value must be a decimal string".into()) };
            let pct = op == "percent";
            let mut s = decimal(v, if pct { 2 } else { 0 }, loc)?;
            if pct {
                s.push_str(if loc == Locale::De { " %" } else { "%" });
            }
            Ok(ok(s))
        }
        "duration" => match req.get("value") {
            Some(Json::Num(n, true)) if *n >= 0.0 && *n < 9e15 => Ok(ok(duration(*n as u64))),
            _ => Err("value must be a nonnegative integer".into()),
        },
        "date" => match req.get("value") {
            Some(Json::Str(v)) => Ok(ok(date(v, loc)?)),
            _ => Err("value must be an ISO date string".into()),
        },
        "lookup" => lookup(&req, loc),
        _ => Err(format!("unknown op {op:?}")),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rounds_on_the_decimal_string() {
        let d = |v, s| decimal(v, s, Locale::En).unwrap();
        assert_eq!(d("0.005", 0), "0.01");
        assert_eq!(d("1.005", 0), "1.01");
        assert_eq!(d("999.995", 0), "1,000.00");
        assert_eq!(d("-0.001", 0), "-0.00");
        assert_eq!(d("0.1", 0), "0.10");
        assert_eq!(d(".5", 0), "0.50");
        assert_eq!(d("0.12345", 2), "12.35");
        assert_eq!(d("1", 2), "100.00");
        assert_eq!(decimal("1234567.891", 0, Locale::De).unwrap(), "1.234.567,89");
    }

    #[test]
    fn bad_values_are_errors() {
        for v in ["", "-", ".", "1e3", "1,5", "a", "1.2.3", "--1", " 1"] {
            assert!(decimal(v, 0, Locale::De).is_err(), "{v:?}");
        }
        for v in ["2026-02-29", "2026-13-01", "2026-00-10", "0000-01-01", "26-03-05", "2026-3-05", "２０２６-03-05", ""] {
            assert!(date(v, Locale::De).is_err(), "{v:?}");
        }
        assert_eq!(date("2024-02-29", Locale::En).unwrap(), "02/29/2024");
    }

    #[test]
    fn malformed_requests_do_not_panic() {
        for bad in [
            "", "{", "[]", "{\"op\":\"decimal\"}", "{\"op\":\"decimal\",\"locale\":\"fr\",\"value\":\"1\"}",
            "{\"op\":\"decimal\",\"locale\":\"de\",\"value\":1}", "{\"op\":\"duration\",\"locale\":\"de\",\"value\":-1}",
            "{\"op\":\"duration\",\"locale\":\"de\",\"value\":1.5}", "{\"op\":\"lookup\",\"locale\":\"de\"}",
            "{\"op\":\"lookup\",\"locale\":\"de\",\"id\":\"a\",\"catalogues\":{\"de\":[{\"id\":\"a\",\"text\":\"{\"}]}}",
            "{\"op\":\"lookup\",\"locale\":\"de\",\"id\":\"a\",\"args\":[],\"catalogues\":{\"de\":[{\"id\":\"a\",\"text\":\"x\"}]}}",
            "{\"op\":\"x\",\"locale\":\"de\"}",
        ] {
            assert!(respond(bad).is_err(), "{bad:?}");
        }
        assert!(respond(&"[".repeat(100_000)).is_err());
    }

    #[test]
    fn braces_escape_and_missing_wins() {
        let r = |args: &str| {
            respond(&format!(
                "{{\"op\":\"lookup\",\"locale\":\"en\",\"id\":\"a\",\"args\":{args},\"catalogues\":{{\"de\":[{{\"id\":\"a\",\"text\":\"{{{{x}}}} {{n}}\"}}]}}}}"
            ))
            .unwrap()
        };
        assert_eq!(r("{\"n\":\"1\"}"), "{\"code\":\"fallback\",\"value\":\"{x} 1\"}");
        assert_eq!(r("{\"z\":\"1\"}"), "{\"code\":\"missing-placeholder\"}");
    }
}
