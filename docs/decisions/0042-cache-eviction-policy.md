---
id: ADR-0042
title: "Cache eviction policy for user machines (DR-HW08): last use recorded, byte budget as a setting off by default, oldest prepared results first, queued, preparing, in-use and classic songs protected"
status: accepted
date: 2026-12-15
authority: cto
reversibility: high
traces: [DR-HW08, DR-IF04, DR-SUB07f, TL-K8, SP-K9, SP-F4, RDY-23, RDY-35, ML-C6, ML-C9, ADR-0032, ADR-0034, ADR-0036, ADR-0040, ADR-0041, KPI-07, WP-M5-06]
---

## Context

Prepared songs (ADR-0032) accumulate in the store `<config>/prepared/<key>/` (`song.txt`, `prep.json`, `contour.json`, kept stems) and nothing removes them. DR-HW08 asks for an eviction policy for user machines before ML-P4. The tooling references `usn.cachepolicy` (dry run, issue #159) and `usn.cachereal` (real store, issue #221) are the starting point; they work on the stage cache `<work>/stage-cache/<key>.json` of the pipeline tooling, with a manifest that supplies last use and ownership. The product store differs: an entry is a directory, ownership is the audio file that made it, and last use is not recorded anywhere. The size of a recommended budget is TH-X (TL-K8 storage, M5-C03) and is not decided here.

## Decision

The product takes the order, the protections and the accounting of the reference and records each deviation below (D-1..D-7).

1. **Budget and default.** `library.storage_budget` (config-files.md) is `null` or a byte count. `null` is the default: **nothing is ever evicted, automatically or by action**, so a player who never opens the setting loses nothing. The Settings row steps Off, 1, 2, 5, 10, 20, 50 GB; these are choices, not a recommendation (the recommended value stays TH-X). The control interface accepts any byte count (`setting storage-budget`, `off`).
2. **Accounting.** The budget bounds the sum of the sizes of all store entries, protected ones included (reference C-3). An entry is the directory `<store>/<key>/`; its size is the sum of its regular files (D-1). `queue.json`, `usage.json` and the journal are not counted.
3. **Order.** Entries not protected go in this order, ties by key, until the total fits: (1) `outdated-version` (`prep.json` names another pipeline version, RDY-23), (2) `failed` (damaged entry with a record, RDY-35) and `unreferenced` (its audio file is gone or changed), (3) `lru` (least recently used first) with two refinements (#863, D-8): an entry that holds only the stems of a classic song (`prep.json` schema `usn.prep-stems/0`) goes before a prepared song, and the entries of wanted songs go last (stems before songs within each group): songs on the evening list (guest wishes land there) and the 100 songs played last. An unattainable budget is reported as `missing_bytes`; nothing protected is touched to reach it.
4. **Protected, never evicted.** Entries of songs that are queued or preparing (the queue), in use (loading, sung or its result on show), pinned, or classic (the song folder holds the `.txt` the game wrote from that audio file: the entry is its contour, ADR-0034), and entries whose owner is not known (no usage record; D-3).
5. **Last use** is recorded when a song is started from its entry and when it is prepared, in `<store>/usage.json` (`usn.store-usage/0`: per key `last_use` in epoch seconds, `audio`, `pinned`; and `played`, the time each of the 100 songs played last was played, by the key of its audio file, whether or not the song has an entry yet), written atomically. A library scan adopts entries without a record (earlier versions): `audio` of the song that owns the result, `last_use` the change time of `prep.json`. A damaged or foreign `usage.json` reads as empty; entries are then unknown and protected.
6. **Apply.** The journal `<store>/evict.journal.json` (`usn.store-evict/0`, the keys of the plan) is written and synced first; each entry is renamed to `.evict-<key>` (atomic: a reader sees the entry whole or gone, never half deleted) and then removed; the journal is removed when every entry is gone. The next run (start, plan or apply) first finishes an interrupted one: it removes leftover `.evict-*` directories and the journal's entries that still exist and are not protected now. A failed removal leaves the entry whole and the journal in place.
7. **Safety.** Only a real directory directly inside the real store, named as a store key, is removed; a symlink, a file or a name that escapes the store is refused, never followed. The store holds neither source audio nor song folders; nothing outside it is deleted.
8. **When.** On demand: the Settings action "Free space" shows the songs and bytes the budget removes and asks for confirmation before it removes anything. Automatically: with a budget set, after each finished preparation and after each song whose stems the background separation made, the same plan is applied; the song just made and the one in use are kept (D-6, D-9). The dialog counts the stems entries of the plan and lists each song with its size, marking stems.
9. **After eviction** the song is `not-prepared` without a reason, as if never prepared: its entry directory is gone, the list drops the stored result at once, and choosing it queues a new preparation. A damaged entry stays RDY-35 (`CACHE_CORRUPT`, `CLASSIC`, `RETRY`). The readiness contract (ADR-0041) is unchanged.

### Deviations from the reference tooling

| ID | Reference | Product | Reason |
|---|---|---|---|
| D-1 | Entry is a file `<key>.json` | Entry is a directory; size is the recursive sum of regular files | ADR-0032 store layout, unchanged |
| D-2 | Last use and owner come from a manifest | `usage.json` in the store, filled by the product (choose, prepare, scan adoption) | the product has no manifest; no change to the entry layout or to `prep.json` |
| D-3 | `cachepolicy`: no song is `unreferenced`, evicted early; `cachereal`: unknown ownership protected | Both: no record = unknown = protected; a record whose audio is gone or changed = `unreferenced` | an entry from an earlier version must not be lost before a scan has told whose it is; the record separates the two |
| D-4 | `failed` = song state failed | `failed` = damaged entry (`prep.json` unreadable) with a record | the store holds no failed verdicts (`queue.json` does) |
| D-5 | Deletion = `unlink` | rename to `.evict-<key>`, remove, journal | a half-deleted directory would read as RDY-35 damage |
| D-6 | no auto-eviction | after a finished preparation with a budget set; the entry just made is kept | a budget smaller than one entry must not make a song prepare itself away |
| D-7 | an audio file whose folder is unreachable is a missing song | a missing audio file whose folder is also missing (drive not plugged in) is not `unreferenced`; it keeps its place by use | an unplugged drive must not read as deleted songs |
| D-8 | order: outdated, failed/unreferenced, lru | within lru: unwanted stems, unwanted songs, wanted stems, wanted songs | a stems entry is made again in the background and is the bulk of a large library; the songs the player lined up or sang stay; entries that are neither stems nor wanted order as the reference (parity fixture) |
| D-9 | no auto-eviction | after each stems entry made, with a budget set; a store that had to evict makes stems only for wanted songs until the player changes the budget or frees space | the background pass over a large library must stay within the budget and must not make and drop the same stems in a loop |

The product plan equals the plan of `usn.cachepolicy` for the same entries and budget (same order, reasons, `missing_bytes`): `tests/fixtures/cache-eviction/parity.json` holds the scenarios with the reference's plan, `tools/tests/test_cachepolicy.py` checks the reference against it and `usn-core` `evict.rs` the product.

## Alternatives considered

| Option | Why not |
|---|---|
| A default budget (e.g. 10 GB) | The value is TH-X (TL-K8); a default would delete user data on a machine nobody measured, and a player who never opens the setting would lose songs. Off is reversible by the owner setting TH-X later. |
| Last use in `prep.json` or a file in the entry | Changes the store layout and rewrites the result at every play; a central `usage.json` can be lost without losing a result. |
| Evict only on demand | The setting would be a promise ("budget") that nothing keeps; the automatic run after a preparation is the one moment the store grows. |
| Delete files inside an entry directly | An interrupted run leaves a damaged entry that reads as RDY-35. |
| Evict classic songs' entries too | The entry is the contour that scores the song (ADR-0034); without it the song silently changes its scoring mode. |

## Consequences

- New store files: `usage.json`, `evict.journal.json`; transient `.evict-<key>`. Entry layout and `prep.json` are unchanged (ADR-0032).
- New setting `library.storage_budget` (settings crate, reference `usn.settings`, config-files.md), Settings rows `storage-budget` and `free-space`, dialog with plan and confirmation.
- The recommended budget stays open: TH-X (TL-K8 storage), milestone-05 M5-C03; this ADR sets only the mechanism and the default off.
- Pins have no UI: `pinned` in `usage.json` is honoured and kept, and is the hook for a later feature.
- Revisit trigger: the TH-X value for TL-K8 storage is set (default may then change to a recommended budget); a second store or a shared store between instances appears; kept stems make entries so large that a per-song choice is wanted.
