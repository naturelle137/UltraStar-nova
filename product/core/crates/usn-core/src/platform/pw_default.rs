// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Which node PipeWire records from by default (metadata `default.audio.source`). cpal's default
//! input is a stand-in that names no node, and two singers must not end up on one microphone.

use pipewire as pw;
use pw::metadata::Metadata;
use pw::types::ObjectType;
use std::cell::{Cell, RefCell};
use std::rc::Rc;
use std::time::{Duration, Instant};

/// Longest the server is waited for.
const TIMEOUT: Duration = Duration::from_millis(500);

/// The node name of the default source; none without PipeWire or without a default. The caller
/// keeps a cpal PipeWire host alive, which keeps the library initialised.
pub(crate) fn source() -> Option<String> {
    let mainloop = pw::main_loop::MainLoopRc::new(None).ok()?;
    let context = pw::context::ContextRc::new(&mainloop, None).ok()?;
    let core = context.connect_rc(None).ok()?;
    let registry = core.get_registry_rc().ok()?;
    let found = Rc::new(RefCell::new(None));
    // the sync whose answer says that everything asked for has arrived
    let awaited = Rc::new(Cell::new(core.sync(0).ok()?));
    let done = Rc::new(Cell::new(false));
    let bound = Rc::new(RefCell::new(Vec::new()));
    let _core_listener = core
        .add_listener_local()
        .done({
            let (awaited, done) = (Rc::clone(&awaited), Rc::clone(&done));
            move |id, seq| done.set(done.get() || (id == pw::core::PW_ID_CORE && seq == awaited.get()))
        })
        .register();
    let _registry_listener = registry
        .add_listener_local()
        .global({
            let (registry, core, awaited) = (registry.clone(), core.clone(), Rc::clone(&awaited));
            let (found, bound) = (Rc::clone(&found), Rc::clone(&bound));
            move |global| {
                let default = global.props.is_some_and(|p| p.get("metadata.name") == Some("default"));
                if global.type_ != ObjectType::Metadata || !default {
                    return;
                }
                let Ok(metadata) = registry.bind::<Metadata, _>(global) else { return };
                let found = Rc::clone(&found);
                let listener = metadata
                    .add_listener_local()
                    .property(move |_, key, _, value| {
                        if key == Some("default.audio.source") {
                            *found.borrow_mut() = value.and_then(node_name);
                        }
                        0
                    })
                    .register();
                bound.borrow_mut().push((listener, metadata));
                if let Ok(seq) = core.sync(0) {
                    awaited.set(seq);
                }
            }
        })
        .register();
    let end = Instant::now() + TIMEOUT;
    while !done.get() {
        let left = end.checked_duration_since(Instant::now())?;
        mainloop.loop_().iterate(pw::loop_::Timeout::Finite(left));
    }
    let name = found.borrow_mut().take();
    name
}

/// `{"name":"alsa_input.…"}`
fn node_name(value: &str) -> Option<String> {
    let v: serde_json::Value = serde_json::from_str(value).ok()?;
    v["name"].as_str().map(str::to_string)
}
