// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! fluent-rs catalogues (en, de) embedded at build time; German plurals via CLDR rules.
use fluent_bundle::{concurrent::FluentBundle, FluentArgs, FluentResource, FluentValue};
use unic_langid::LanguageIdentifier;

pub struct Catalog {
    bundles: Vec<(String, FluentBundle<FluentResource>)>,
    pub current: usize,
}

fn bundle(tag: &str, src: &str) -> (String, FluentBundle<FluentResource>) {
    let id: LanguageIdentifier = tag.parse().unwrap();
    let mut b = FluentBundle::new_concurrent(vec![id]);
    b.set_use_isolating(false);
    b.add_resource(FluentResource::try_new(src.to_string()).expect("ftl")).expect("add");
    (tag.to_string(), b)
}

impl Catalog {
    pub fn new(locale: &str) -> Self {
        let bundles = vec![
            bundle("en", include_str!("../i18n/en.ftl")),
            bundle("de", include_str!("../i18n/de.ftl")),
        ];
        let current = bundles.iter().position(|b| b.0 == locale).unwrap_or(0);
        Self { bundles, current }
    }
    pub fn locale(&self) -> &str {
        &self.bundles[self.current].0
    }
    pub fn toggle(&mut self) {
        self.current = (self.current + 1) % self.bundles.len();
    }
    pub fn t(&self, id: &str, args: &[(&str, FluentValue<'_>)]) -> String {
        let b = &self.bundles[self.current].1;
        let Some(msg) = b.get_message(id).and_then(|m| m.value()) else { return format!("?{id}") };
        let mut fa = FluentArgs::new();
        for (k, v) in args {
            fa.set(*k, v.clone());
        }
        b.format_pattern(msg, Some(&fa), &mut vec![]).to_string()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn german_and_english_plurals() {
        let mut c = Catalog::new("en");
        assert_eq!(c.t("hud-notes", &[("n", 1.into())]), "1 note ahead");
        assert_eq!(c.t("hud-notes", &[("n", 3.into())]), "3 notes ahead");
        c.toggle();
        assert_eq!(c.locale(), "de");
        assert_eq!(c.t("hud-notes", &[("n", 1.into())]), "1 Note voraus");
        assert_eq!(c.t("hud-notes", &[("n", 3.into())]), "3 Noten voraus");
    }
}
