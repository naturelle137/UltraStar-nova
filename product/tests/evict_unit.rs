// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2

    use super::*;
    use std::os::unix::fs::symlink;

    fn entry(key: &str, size: u64, last_use: f64, owner: Option<Owner>) -> Entry {
        Entry { key: key.into(), size, last_use, outdated: false, owner, pinned: false, stems: false, wanted: false }
    }

    /// A store of synthetic entries `<key>/prep.json` + `song.txt` of `size` bytes.
    struct Env(PathBuf);

    impl Env {
        fn new(name: &str) -> Env {
            let d = std::env::temp_dir().join(format!("usn-evict-{}-{name}", std::process::id()));
            let _ = std::fs::remove_dir_all(&d);
            std::fs::create_dir_all(d.join("store")).unwrap();
            Env(d)
        }

        fn store(&self) -> PathBuf {
            self.0.join("store")
        }

        fn add(&self, key: &str, size: usize, pipeline: &str, last_use: f64) {
            let dir = self.store().join(key);
            std::fs::create_dir_all(&dir).unwrap();
            std::fs::write(dir.join("prep.json"), json!({"pipeline": pipeline}).to_string()).unwrap();
            let pad = size.saturating_sub(std::fs::metadata(dir.join("prep.json")).unwrap().len() as usize);
            std::fs::write(dir.join("song.txt"), vec![b'x'; pad]).unwrap();
            // the audio file of the entry: a file that exists, whose key differs, is a changed song
            let audio = self.0.join(format!("{key}.wav"));
            std::fs::write(&audio, b"x").unwrap();
            touch_at(&self.store(), key, Some(&audio), last_use);
        }

        fn keys(&self) -> Vec<String> {
            let mut v: Vec<String> = std::fs::read_dir(self.store()).unwrap().map(|e| e.unwrap().file_name().into_string().unwrap()).filter(|n| is_key(n)).collect();
            v.sort();
            v
        }
    }

    impl Drop for Env {
        fn drop(&mut self) {
            let _ = std::fs::remove_dir_all(&self.0);
        }
    }

    fn ctx(owners: &[(&str, Owner)]) -> Context {
        Context { owners: owners.iter().map(|(k, o)| ((*k).to_string(), *o)).collect(), ..Context::default() }
    }

    const A: &str = "000000000000000a";
    const B: &str = "000000000000000b";
    const C: &str = "000000000000000c";
    const D: &str = "000000000000000d";

    #[test]
    fn the_least_recently_used_go_first_and_eviction_stops_at_the_budget() {
        let e = [entry("b", 10, 5.0, Some(Owner::Ready)), entry("a", 10, 5.0, Some(Owner::Ready)), entry("c", 10, 1.0, Some(Owner::Ready))];
        let p = plan(&e, 15);
        assert_eq!(p.evict.iter().map(|i| (i.key.as_str(), i.reason)).collect::<Vec<_>>(), [("c", LRU), ("a", LRU)]);
        assert_eq!((p.total_bytes, p.after_bytes, p.attainable, p.missing_bytes), (30, 10, true, 0));
        assert!(plan(&e, 30).evict.is_empty());
    }

    #[test]
    fn outdated_then_failed_and_unreferenced_come_before_use_order() {
        let mut old = entry("o", 1, 9.0, Some(Owner::Ready));
        old.outdated = true;
        let e = [entry("r", 1, 0.0, Some(Owner::Ready)), entry("u", 1, 8.0, None), entry("f", 1, 7.0, Some(Owner::Failed)), old];
        let p = plan(&e, 0);
        assert_eq!(p.evict.iter().map(|i| (i.key.as_str(), i.reason)).collect::<Vec<_>>(), [("o", OUTDATED), ("f", FAILED), ("u", UNREFERENCED), ("r", LRU)]);
    }

    #[test]
    fn protected_entries_stay_and_an_unattainable_budget_is_reported() {
        let mut pinned = entry("p", 10, 0.0, Some(Owner::Ready));
        pinned.pinned = true;
        let e = [pinned, entry("q", 10, 0.0, Some(Owner::Queued)), entry("g", 10, 0.0, Some(Owner::Preparing)), entry("c", 10, 0.0, Some(Owner::Classic)), entry("x", 10, 3.0, Some(Owner::Ready))];
        let p = plan(&e, 0);
        assert_eq!(p.evict.iter().map(|i| i.key.as_str()).collect::<Vec<_>>(), ["x"]);
        assert_eq!((p.after_bytes, p.attainable, p.missing_bytes), (40, false, 40));
    }

    #[test]
    fn an_entry_is_the_directory_with_its_size_and_an_owner_from_its_audio() {
        let env = Env::new("scan");
        env.add(A, 100, prepare::PIPELINE, 10.0);
        env.add(B, 50, "usn-prep/0-old", 20.0);
        // a file and a symlink named like a key are no entries
        std::fs::write(env.store().join(C), b"file").unwrap();
        symlink(env.0.join("store"), env.store().join(D)).unwrap();
        // one without a record: whose it is is not known
        std::fs::create_dir_all(env.store().join("00000000000000e0")).unwrap();
        let es = entries(&env.store(), &ctx(&[]));
        let by: Vec<_> = es.iter().map(|e| (e.key.as_str(), e.size, e.outdated, e.owner)).collect();
        // the audio files exist with another key: their songs are gone (changed or replaced)
        assert_eq!(by, [(A, 100, false, None), (B, 50, true, None), ("00000000000000e0", 0, false, Some(Owner::Unknown))]);
        // a damaged one with a record is failed
        let audio = env.0.join("e0.wav");
        std::fs::write(&audio, b"x").unwrap();
        touch_at(&env.store(), "00000000000000e0", Some(&audio), 1.0);
        assert_eq!(entries(&env.store(), &ctx(&[]))[2].owner, Some(Owner::Failed));
        // a source whose folder is not there is not a gone song
        let usage = Usage::load(&env.store());
        assert_eq!(usage.get(A).unwrap().last_use, 10.0);
        touch_at(&env.store(), A, Some(&env.0.join("unplugged/x.wav")), 11.0);
        assert_eq!(entries(&env.store(), &ctx(&[]))[0].owner, Some(Owner::Ready));
    }

    #[test]
    fn apply_removes_the_planned_entries_oldest_first_and_keeps_the_rest() {
        let env = Env::new("apply");
        for (k, t) in [(A, 3.0), (B, 1.0), (C, 2.0)] {
            env.add(k, 100, prepare::PIPELINE, t);
        }
        let c = ctx(&[(A, Owner::Ready), (B, Owner::Ready), (C, Owner::Ready)]);
        let (plan, applied) = apply_store(&env.store(), &c, 200);
        assert_eq!(plan.evict.iter().map(|i| i.key.as_str()).collect::<Vec<_>>(), [B]);
        assert_eq!(applied, [Applied { key: B.into(), status: "deleted" }]);
        assert_eq!(env.keys(), [A, C]);
        assert!(!pending(&env.store()) && Usage::load(&env.store()).get(B).is_none());
        assert!(std::fs::read_dir(env.store()).unwrap().all(|e| !e.unwrap().file_name().to_string_lossy().starts_with(GONE)));
    }

    #[test]
    fn queued_preparing_and_classic_songs_are_never_removed() {
        let env = Env::new("protect");
        for k in [A, B, C, D] {
            env.add(k, 100, "usn-prep/0-old", 1.0);
        }
        let c = ctx(&[(A, Owner::Queued), (B, Owner::Preparing), (C, Owner::Classic)]);
        let (plan, applied) = apply_store(&env.store(), &c, 0);
        assert_eq!((plan.attainable, plan.missing_bytes), (false, 300));
        assert_eq!(applied, [Applied { key: D.into(), status: "deleted" }]);
        assert_eq!(env.keys(), [A, B, C]);
    }

    #[test]
    fn an_interrupted_apply_is_finished_by_the_next_run() {
        let env = Env::new("resume");
        for k in [A, B, C] {
            env.add(k, 100, prepare::PIPELINE, 1.0);
        }
        // the crash: the journal names A and B; A is gone, B is half removed (renamed), C is whole
        assert!(write_journal(&env.store(), &[A.into(), B.into()]));
        std::fs::remove_dir_all(env.store().join(A)).unwrap();
        std::fs::rename(env.store().join(B), env.store().join(format!("{GONE}{B}"))).unwrap();
        assert!(pending(&env.store()));
        let c = ctx(&[(A, Owner::Ready), (C, Owner::Ready)]);
        let (plan, applied) = apply_store(&env.store(), &c, u64::MAX);
        assert!(plan.evict.is_empty());
        assert_eq!(applied.iter().map(|a| (a.key.as_str(), a.status)).collect::<Vec<_>>(), [(A, "vanished"), (B, "vanished")]);
        assert_eq!(env.keys(), [C]);
        assert!(!pending(&env.store()) && !env.store().join(format!("{GONE}{B}")).exists());
    }

    #[test]
    fn the_resumed_run_keeps_a_song_that_became_protected_meanwhile() {
        let env = Env::new("resume-protected");
        env.add(A, 100, prepare::PIPELINE, 1.0);
        assert!(write_journal(&env.store(), &[A.into()]));
        let applied = resume(&env.store(), &ctx(&[(A, Owner::Queued)]));
        assert!(applied.is_empty());
        assert_eq!(env.keys(), [A]);
    }

    #[test]
    fn a_failed_removal_keeps_the_entry_whole_and_the_journal() {
        use std::os::unix::fs::PermissionsExt;
        let env = Env::new("failed");
        env.add(A, 100, prepare::PIPELINE, 1.0);
        let c = ctx(&[(A, Owner::Ready)]);
        // the store cannot be written: the rename fails (not for root: then the case is skipped)
        std::fs::set_permissions(env.store(), std::fs::Permissions::from_mode(0o500)).unwrap();
        let writable = std::fs::File::create(env.store().join("probe")).is_ok();
        let (_, applied) = apply_store(&env.store(), &c, 0);
        std::fs::set_permissions(env.store(), std::fs::Permissions::from_mode(0o700)).unwrap();
        if !writable {
            assert_eq!(applied, [Applied { key: A.into(), status: "failed" }]);
            assert_eq!(env.keys(), [A]);
        }
    }

    #[test]
    fn a_symlink_and_an_escaping_name_are_refused_never_followed() {
        let env = Env::new("escape");
        let outside = env.0.join("songs");
        std::fs::create_dir_all(&outside).unwrap();
        std::fs::write(outside.join("keep.wav"), b"audio").unwrap();
        symlink(&outside, env.store().join(A)).unwrap();
        assert_eq!(remove(&env.store(), A), "refused");
        assert_eq!(remove(&env.store(), "../songs"), "refused");
        assert_eq!(remove(&env.store(), ""), "refused");
        assert_eq!(remove(&env.store(), B), "vanished");
        assert!(outside.join("keep.wav").is_file());
        // a symlink inside an entry is removed as a link, its target stays
        env.add(C, 10, prepare::PIPELINE, 1.0);
        symlink(outside.join("keep.wav"), env.store().join(C).join("stem.flac")).unwrap();
        assert_eq!(remove(&env.store(), C), "deleted");
        assert!(outside.join("keep.wav").is_file());
        // the store itself is a symlink: entries are still directories inside its real path
        let link = env.0.join("store-link");
        symlink(env.store(), &link).unwrap();
        env.add(D, 10, prepare::PIPELINE, 1.0);
        assert_eq!(remove(&link, D), "deleted");
    }

    #[test]
    fn the_usage_record_survives_a_damaged_file_and_never_creates_the_store() {
        let env = Env::new("usage");
        touch(&env.0.join("nostore"), A, None);
        assert!(!env.0.join("nostore").exists());
        std::fs::write(env.store().join(USAGE), "{").unwrap();
        assert_eq!(Usage::load(&env.store()), Usage::default());
        touch_at(&env.store(), A, None, 5.0);
        touch_at(&env.store(), "../x", None, 5.0);
        assert_eq!(Usage::load(&env.store()).get(A).unwrap().last_use, 5.0);
        assert_eq!(key_of(&env.store(), &env.store().join(A).join("song.txt")).as_deref(), Some(A));
        assert_eq!(key_of(&env.store(), &env.0.join("song.txt")), None);
    }

    /// The reference scenarios (`usn.cachepolicy.plan`, same manifest format) give the same plan.
    #[test]
    fn the_plan_equals_the_plan_of_the_reference_tooling() {
        let fixture: Value = serde_json::from_str(include_str!("../../tests/fixtures/cache-eviction/parity.json")).unwrap();
        for case in fixture["cases"].as_array().unwrap() {
            let current = case["current_stage_version"].as_str().unwrap();
            let entries: Vec<Entry> = case["entries"]
                .as_array()
                .unwrap()
                .iter()
                .map(|e| Entry {
                    key: e["key"].as_str().unwrap().into(),
                    size: e["size"].as_u64().unwrap(),
                    last_use: e["last_use"].as_f64().unwrap(),
                    outdated: e["stage_version"].as_str().unwrap() != current,
                    owner: e["song"].as_str().and(e["song_state"].as_str()).map(Owner::from_state),
                    pinned: e["pinned"].as_bool().unwrap(),
                    stems: false,
                    wanted: false,
                })
                .collect();
            let p = plan(&entries, case["budget"].as_u64().unwrap());
            let want = &case["expected"];
            assert_eq!(p.json()["evict"], want["evict"], "{}", case["name"]);
            for k in ["total_bytes", "after_bytes", "attainable", "missing_bytes"] {
                assert_eq!(p.json()[k], want[k], "{} {k}", case["name"]);
            }
        }
    }

fn stem(key: &str, size: u64, last_use: f64, wanted: bool) -> Entry {
    Entry { stems: true, wanted, ..entry(key, size, last_use, Some(Owner::Ready)) }
}

#[test]
fn stems_go_before_prepared_songs_and_wanted_songs_go_last() {
    let song = |k, t, wanted| Entry { wanted, ..entry(k, 10, t, Some(Owner::Ready)) };
    // oldest first within a tier: the tiers are unwanted stems, unwanted songs, wanted stems, wanted songs
    let e = [song("a", 1.0, true), stem("b", 10, 2.0, true), song("c", 3.0, false), stem("d", 10, 4.0, false), stem("e", 10, 0.5, true), song("f", 0.1, false)];
    let p = plan(&e, 0);
    assert_eq!(p.evict.iter().map(|i| i.key.as_str()).collect::<Vec<_>>(), ["d", "f", "c", "e", "b", "a"]);
    assert_eq!(p.stems(), (3, 30));
    // eviction stops as soon as the budget holds: the wanted ones stay
    assert_eq!(plan(&e, 40).evict.iter().map(|i| i.key.as_str()).collect::<Vec<_>>(), ["d", "f"]);
    // the entries tell their kind in the dialog and the reference fields stay as they were
    assert_eq!(p.json()["stems"], json!({"count": 3, "bytes": 30}));
    assert_eq!(p.json()["evict"][0], json!({"key": "d", "size": 10, "reason": "lru"}));
}

#[test]
fn a_full_background_pass_over_525_songs_stays_within_the_budget_and_keeps_the_wanted_ones() {
    // 525 songs of 11.3 MB of lossy stems (one 6:31 song measured), a 2 GB budget that cannot hold them all
    const BUDGET: u64 = 2_000_000_000;
    let wanted: Vec<String> = (0..20).map(|i| format!("{i:016x}")).collect();
    let mut store: Vec<Entry> = Vec::new();
    for i in 0..525u64 {
        let key = format!("{i:016x}");
        // the pass makes the evening list first, then the rest in list order
        let mut new = stem(&key, 11_300_000, i as f64, wanted.contains(&key));
        new.owner = Some(Owner::Preparing); // the song just made stays
        store.push(new);
        let p = plan(&store, BUDGET);
        store.retain(|e| !p.evict.iter().any(|x| x.key == e.key));
        for e in &mut store {
            e.owner = Some(Owner::Ready);
        }
        assert!(store.iter().map(|e| e.size).sum::<u64>() <= BUDGET, "over the budget after song {i}");
        assert!(p.attainable);
    }
    assert!(wanted.iter().all(|k| store.iter().any(|e| &e.key == k)), "a wanted song lost its stems");
    assert_eq!(store.len(), (BUDGET / 11_300_000) as usize);
    // the same pass under a budget that holds the whole library evicts nothing: 525 songs of 11.3 MB
    let all: Vec<Entry> = (0..525u64).map(|i| stem(&format!("{i:016x}"), 11_300_000, i as f64, false)).collect();
    assert!(plan(&all, 6_000_000_000).evict.is_empty());
}

#[test]
fn the_entries_of_evening_and_recently_played_songs_are_kept_by_the_store() {
    let env = Env::new("wanted");
    let stems_entry = |key: &str, last_use: f64| {
        env.add(key, 100, prepare::PIPELINE, last_use);
        let rec = json!({"pipeline": prepare::PIPELINE, "schema": crate::stems::SCHEMA}).to_string();
        std::fs::write(env.store().join(key).join("prep.json"), &rec).unwrap();
        std::fs::write(env.store().join(key).join("song.txt"), vec![b'x'; 100 - rec.len()]).unwrap();
    };
    let e = "000000000000000e";
    for (k, t) in [(A, 1.0), (B, 2.0), (C, 3.0), (D, 4.0), (e, 5.0)] {
        stems_entry(k, t);
    }
    // A is on the evening list, B was played; C, D and E were not
    played_at(&env.store(), B, 100.0);
    let c = Context { owners: [A, B, C, D, e].iter().map(|k| ((*k).to_string(), Owner::Ready)).collect(), wanted: [A.to_string()].into() };
    let es = entries(&env.store(), &c);
    assert_eq!(es.iter().map(|x| (x.key.as_str(), x.stems, x.wanted)).collect::<Vec<_>>(), [(A, true, true), (B, true, true), (C, true, false), (D, true, false), (e, true, false)]);
    let (plan, applied) = apply_store(&env.store(), &c, 200);
    // the oldest of the others go first although A is the oldest of all; the dialog sees stems
    assert_eq!(plan.evict.iter().map(|i| i.key.as_str()).collect::<Vec<_>>(), [C, D, e]);
    assert_eq!(plan.stems(), (3, 300));
    assert!(applied.iter().all(|a| a.status == "deleted"));
    assert_eq!(env.keys(), [A, B]);
    assert_eq!(stems_bytes(&env.store()), 200);
    // the record of what was played keeps the latest only and survives a reload
    for i in 0..(RECENT_PLAYED + 20) {
        played_at(&env.store(), &format!("{i:016x}"), 200.0 + i as f64);
    }
    let usage = Usage::load(&env.store());
    let recent = usage.recently_played();
    assert_eq!(recent.len(), RECENT_PLAYED);
    assert!(recent.contains(format!("{:016x}", RECENT_PLAYED + 19).as_str()) && !recent.contains(B));
}
