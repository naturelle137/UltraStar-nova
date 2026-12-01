// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! JSON text of a `Json` tree (compact, ASCII output); the codec crate only reads JSON.

use usn_codec::json::{float, quote, Json};

pub fn to_text(v: &Json) -> String {
    match v {
        Json::Null => "null".into(),
        Json::Bool(b) => b.to_string(),
        Json::Num(n, _) if !n.is_finite() => "null".into(),
        Json::Num(n, true) if n.abs() < 9e15 => format!("{}", *n as i64),
        Json::Num(n, _) => float(*n),
        Json::Str(s) => quote(s),
        Json::Arr(a) => format!("[{}]", a.iter().map(to_text).collect::<Vec<_>>().join(",")),
        Json::Obj(o) => {
            let items: Vec<String> = o.iter().map(|(k, v)| format!("{}:{}", quote(k), to_text(v))).collect();
            format!("{{{}}}", items.join(","))
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use usn_codec::json::parse;

    #[test]
    fn roundtrips() {
        let text = r#"{"a":[1,2.5,-3,null,true,"xä\n"],"b":{"c":0.125}}"#;
        assert_eq!(parse(&to_text(&parse(text).unwrap())).unwrap(), parse(text).unwrap());
    }
}
