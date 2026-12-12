// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The user's USDB account from the game's side (#612, PFS-51): a thin caller of the worker CLI
//! `usn-prep usdb-account set USER|status|forget`. The password travels on the worker's standard
//! input only; this module keeps, logs and stores nothing of it. The worker owns the secret store.

use std::io::Write;
use std::process::{Command, Stdio};

/// What the worker reports about the account.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Status {
    /// In the OS secret store, for this user name.
    Stored(String),
    /// Only in the environment of this session (`USN_USDB_USER`), for this user name.
    Session(String),
    /// Nothing stored; the USDB step is skipped.
    NotStored,
    /// No Secret Service on this system; the USDB step is skipped unless given per session.
    NoSecretService,
    /// The worker could not be run.
    Unavailable,
}

impl Status {
    /// Stable id for the presentation.
    pub fn id(&self) -> &'static str {
        match self {
            Self::Stored(_) => "stored",
            Self::Session(_) => "session",
            Self::NotStored => "not-stored",
            Self::NoSecretService => "no-secret-service",
            Self::Unavailable => "unavailable",
        }
    }

    /// The user name, where there is an account.
    pub fn user(&self) -> &str {
        match self {
            Self::Stored(u) | Self::Session(u) => u,
            _ => "",
        }
    }
}

/// Parse the one line `status` prints.
pub fn parse_status(line: &str) -> Status {
    let line = line.trim();
    match line.split_once(": ") {
        Some(("store", u)) => Status::Stored(u.into()),
        Some(("session", u)) => Status::Session(u.into()),
        _ if line == "no secret service" => Status::NoSecretService,
        _ if line == "no account" => Status::NotStored,
        _ => Status::Unavailable,
    }
}

fn run(cmd: &[String], args: &[&str], stdin: Option<&str>) -> Option<(bool, String)> {
    let mut child = Command::new(cmd.first()?)
        .args(&cmd[1..])
        .arg("usdb-account")
        .args(args)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .ok()?;
    let mut pipe = child.stdin.take()?;
    if let Some(text) = stdin {
        let _ = writeln!(pipe, "{text}");
    }
    drop(pipe);
    let out = child.wait_with_output().ok()?;
    Some((out.status.success(), String::from_utf8_lossy(&out.stdout).into_owned()))
}

/// `cmd` is the worker command without its arguments (launcher or `USN_PREP_CMD`).
pub fn status(cmd: &[String]) -> Status {
    run(cmd, &["status"], None).filter(|(ok, _)| *ok).map_or(Status::Unavailable, |(_, out)| parse_status(&out))
}

/// Store or replace the account; false when the worker or the secret store refused.
pub fn set(cmd: &[String], user: &str, password: &str) -> bool {
    !user.is_empty() && !password.is_empty() && run(cmd, &["set", user], Some(password)).is_some_and(|(ok, _)| ok)
}

/// Remove the stored account; false when the worker or the secret store refused.
pub fn forget(cmd: &[String]) -> bool {
    run(cmd, &["forget"], None).is_some_and(|(ok, _)| ok)
}

#[cfg(all(test, unix))]
mod tests {
    use super::*;

    /// A stand-in worker: keeps "user\npassword" in `$STORE`, like the real one behind the secret store.
    fn worker(name: &str) -> (Vec<String>, std::path::PathBuf) {
        use std::os::unix::fs::PermissionsExt;
        let dir = std::env::temp_dir().join(format!("usn-usdbaccount-{}-{name}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        let store = dir.join("store");
        let script = dir.join("usn-prep");
        std::fs::write(
            &script,
            format!(
                r#"#!/bin/sh
[ "$1" = usdb-account ] || exit 3
case "$2" in
  set) {{ echo "$3"; cat; }} > '{s}' ;;
  status) if [ -f '{s}' ]; then echo "store: $(head -n1 '{s}')"; else echo "no account"; fi ;;
  forget) rm -f '{s}' ;;
  *) exit 2 ;;
esac
"#,
                s = store.display()
            ),
        )
        .unwrap();
        std::fs::set_permissions(&script, std::fs::Permissions::from_mode(0o755)).unwrap();
        (vec![script.to_string_lossy().into_owned()], store)
    }

    #[test]
    fn status_lines_are_read_into_states() {
        assert_eq!(parse_status("store: me\n"), Status::Stored("me".into()));
        assert_eq!(parse_status("session: me"), Status::Session("me".into()));
        assert_eq!(parse_status("no account\n"), Status::NotStored);
        assert_eq!(parse_status("no secret service\n"), Status::NoSecretService);
        assert_eq!(parse_status("garbage"), Status::Unavailable);
    }

    #[test]
    fn set_replace_and_forget_go_through_the_worker_with_the_password_on_stdin() {
        let (cmd, store) = worker("flow");
        assert_eq!(status(&cmd), Status::NotStored);
        assert!(set(&cmd, "me", "hunter2"));
        assert_eq!(status(&cmd), Status::Stored("me".into()));
        assert_eq!(std::fs::read_to_string(&store).unwrap(), "me\nhunter2\n");
        assert!(set(&cmd, "other", "pw2"), "replace");
        assert_eq!(status(&cmd), Status::Stored("other".into()));
        assert!(forget(&cmd));
        assert_eq!(status(&cmd), Status::NotStored);
    }

    #[test]
    fn empty_input_and_a_missing_worker_are_reported() {
        let (cmd, store) = worker("empty");
        assert!(!set(&cmd, "", "pw") && !set(&cmd, "me", ""));
        assert!(!store.exists());
        let gone = vec!["/nonexistent/usn-prep".to_string()];
        assert_eq!(status(&gone), Status::Unavailable);
        assert!(!set(&gone, "me", "pw") && !forget(&gone));
        assert_eq!(status(&[]), Status::Unavailable);
    }
}
