// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Runs tests/conformance/i18n-format/cases.json against the library contract.

use std::fs;
use std::path::PathBuf;

use usn_i18n::json::{self, Json};

#[test]
fn every_case_matches_expectation() {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../../tests/conformance/i18n-format/cases.json");
    let Json::Arr(cases) = json::parse(&fs::read_to_string(path).unwrap()).unwrap() else { panic!() };
    assert!(cases.len() >= 26, "suite not found");
    for case in cases {
        fn ser(j: &Json) -> String {
            match j {
                Json::Null => "null".into(),
                Json::Bool(b) => b.to_string(),
                Json::Num(n, _) => format!("{n}"),
                Json::Str(s) => json::quote(s),
                Json::Arr(a) => format!("[{}]", a.iter().map(ser).collect::<Vec<_>>().join(",")),
                Json::Obj(o) => format!("{{{}}}", o.iter().map(|(k, v)| format!("{}:{}", json::quote(k), ser(v))).collect::<Vec<_>>().join(",")),
            }
        }
        let got = json::parse(&usn_i18n::respond(&ser(case.get("input").unwrap())).unwrap()).unwrap();
        assert_eq!(&got, case.get("expected").unwrap(), "{:?}", case.get("id"));
    }
}
