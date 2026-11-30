---
id: stack-comparison
title: Stack slice comparison and runtime SBOM check for DR-AD01 (part 1, no decision)
status: draft
version: 0.1
date: 2026-11-30
depends_on: [stack-shortlist, dr-ex02-slice-a, dr-ex02-slice-b, development-roadmap, ADR-0001, ADR-0027]
traces: [WP-M1-37, DR-N10, DR-AD01, DR-TE01..DR-TE05, DR-TE13, DR-TC01..DR-TC10, DR-EX02, DR-EX03, OQ-25, R-26, ADR-0001, ADR-0027]
---

# Stack slice comparison and runtime SBOM check (WP-M1-37 part 1)

Scope: evidence for the DR-AD01 ADR (WP-M1-37 part 2, cto). Not a decision: no ADR, no register row marked decided, no change to #24 acceptance, no dependency admitted (docs/legal/third-party.md rows stay spike-only). Inputs: [dr-ex02-slice-a](../../evidence/reports/dr-ex02-slice-a.md) (SA), [dr-ex02-slice-b](../../evidence/reports/dr-ex02-slice-b.md) (SB), [stack-shortlist](stack-shortlist.md) (SH), development-roadmap.md DR-TC01..TC10, DR-TE01..05, DR-TE13. Markers: [SOURCE] cited report/doc; [DERIVED] computed here; [PROPOSAL] assumption of this note; [OPEN] unresolved. Rule: invalid RC-SIM runs are never evidence; both slices' RC-SIM runs are invalid (host hygiene) and are used for nothing below.

## Zusammenfassung (DE)

- Beide Slices bestehen die Gates TC01 (Lizenz) und TC09 (Gamescope/Controller) und sind auf dem Host lauffähig. Beide beobachten Xruns nur über Fallback (Lücken-/Diskontinuitätserkennung), keine Bibliothek meldet Callback-Stalls zuverlässig (DR-EX03-Fallback gilt, beide).
- Gewichtete Desk-Bewertung (DR-TC05 dreifach, übrige einfach, Skala 1–3): B (Godot) 22,0 von 24, A (Rust + Bevy) 18,5. Der Vorsprung von 3,5 hängt fast ganz an DR-TC05 (Wartbarkeit), und genau dieses Kriterium haben die Slices nicht gemessen (nur Desk-Schätzung aus SH). Kippt B bei TC05 um zwei Stufen (H→L), gewinnt A; eine Stufe reicht nicht.
- Runtime-SBOM: kein Slice enthält eine unzulässige Lizenz (kein GPL-2.0-only, CDDL, NC/ND, proprietär). A: 539 Registry-Crates (538 per Manifest geprüft, `mach2 0.4.3` nicht im lokalen Cache); B: 102 Komponenten im Godot-Binary-Notice. Offene Punkte: einige permissive Lizenzen (Unicode-3.0, FTL, HarfBuzz, glslang, X11, IJG) stehen nicht namentlich in der Checkliste, Punkt 2; Systembibliotheken nicht geprüft.
- OQ-25: Die Antwort des Owners verschiebt vor allem die TC05-Gewichtung bzw. den Kandidatenkreis; je nach Antwort bleibt B vorn, A rückt vor oder es braucht einen neuen Slice (Tabelle §5).
- Unsicherheiten: Ratings sind Schreibtischwerte; Controller nur synthetisch; kein gültiger RC-SIM-Lauf; Harness-Aufrufbarkeit (TC07) und Paketierung ungemessen.

## 1. Gate results [SOURCE SA §1, SB §1]

| Gate / element | A: Rust + Bevy 0.20.1 | B: Godot 4.7.2 (GDScript) |
|---|---|---|
| TC01 licence | pass; direct deps MIT/Apache-2.0/MPL-2.0; transitive §4 | pass; MIT engine; bundled parts §4 |
| TC09 Gamescope + controller | pass, limited: nested Gamescope 1920x1080@60 on iGPU; synthetic uinput pad drives stick + South; D-pad not mapped by gilrs for the synthetic device (untested); no physical pad | pass: nested `--backend headless`; synthetic pad 6/6 steps incl. D-pad; nested on a visible desktop (`wayland/sdl`) not run; no default `ui_accept` pad binding (must be added with `device = -1`) |
| Host-runnable dev build (ADR-0021, TC07) | pass with conditions: built in `usn-dev`, 94 MB binary runs unmodified on host (glibc 2.43 build, 2.44 host); host-side user toolchain untried | pass: official prebuilt binary (sha512 checked), no toolchain, no root |
| Note highway 1080p60 nested, iGPU | pass: 60.0 fps, p99 16.9-17.3 ms, 0/244 frames >20 ms, 2D sprites, 4 s song | pass: 1197 frames/20 s, p99 16.7 ms, 1 frame >20 ms, minimal highway (9 notes) |
| Duplex audio | pass: cpal/PipeWire, 48 kHz, 0 gap events at quanta 64..1024 | pass: playback + capture one process, 0 capture discards; engine streams fixed at 512 out / 1024 in frames (graph quantum honoured, engine buffers not) |
| Live pitch (simplest classical) | pass (diagnostic): median 6.2-7.6 cents, 97-100 % within 50 cents | pass (diagnostic): NSDF in GDScript worker, 1.2 ms/estimate, 100 % within 50 cents, median 8.7 cents; pitch delay 70-80 ms uncalibrated |
| Xruns observable (DR-EX03) | pass with limitation: app-side gap counter caught the injected 60 ms stall; cpal backend `Xrun` and `pw-top` ERR did not fire | limitation: no engine xrun API; injected 200 ms stall seen only by capture discontinuity; 3 of 9 steady-tone captures had quantum-sized dropouts, cause not separable |
| de/en screen | pass; German/English plurals unit-tested | pass; `.po` runtime switch; plurals, formatting, KPI-09 detection not tested |
| RC-SIM (LC-1-like) | PID-in-scope pass; hygiene invalid | PID-in-scope pass; both runs hygiene invalid |

Both bundles pass both gates; both are therefore "in the race" under their WP decision rules (SA §1, SB §5). [DERIVED]

## 2. Ratings DR-TC02..TC08 and weighting

Scale (SCP-1) [PROPOSAL]: H = 3, M-H = 2.5, M = 2, M-L = 1.5, L = 1. Weights (SCP-2) [PROPOSAL]: DR-TC05 = 3 ("weight high", DR-TC05 defines no number), DR-TC03/04/06/07/08 = 1. DR-TC02 is a gate only at the ADR and indicative in slices; not rated because both RC-SIM runs are invalid. DR-TC10 (inference acceleration) is not applicable to the stack. Reserve bundle R (C++ + SDL3) has no slice; shown for reference, not ranked (DR-EX02: third slice only after a gate failure).

Source column: "SH" = desk rating from stack-shortlist.md §3; "slice" = what the slice reports add. No cell is a measurement of the criterion itself except where stated.

| Criterion (weight) | A | B | R (ref, SH) | Basis and slice evidence |
|---|---|---|---|---|
| DR-TC03 portability (1) | H 3 | H 3 | H | SH desk. Slices ran Linux only: not measured |
| DR-TC04 i18n (1) | M 2 | H 3 | M | SH desk. Slice A tested fluent plurals (SA §1); slice B tested only msgid switch, plurals/formatting untested (SB §1): B's H is documentation-based |
| DR-TC05 solo-maintainability (3) | M 2 | H 3 | M-L | SH desk only. Slices give indirect hints (B: no toolchain; B: pad binding quirk; A: container build + distro `-devel` packages; Bevy 0.x API churn) but no maintainability measurement; GDScript test tooling (GUT/gdUnit) not assessed |
| DR-TC06 community/longevity (1) | H 3 | H 3 | H | SH desk (stars/releases as of 2026-11-30) |
| DR-TC07 integration fit (1) | M-H 2.5 | M 2 | H | A: duplex to 64-frame quantum, gap detection works, backend xruns unvalidated, harness callability not measured (SA §3). B: xruns only via capture discontinuity, input path 70-80 ms uncalibrated, unattributed dropouts, GDScript adequate for one estimator, native extension if multi-voice (SB §2, §4). Consistent with SH |
| DR-TC08 footprint (1) | M 2 | M 2 | H | A: 94 MB binary, peak RSS about 141 MB. B: peak RSS 182 MB, binary 146 MB editor build (not an export template). Different workloads; diagnostic only (TL-K8) |
| Weighted sum (max 24) [DERIVED] | 18.5 | 22.0 | not ranked | A = 3 + 2 + 3x2 + 3 + 2.5 + 2; B = 3 + 3 + 3x3 + 3 + 2 + 2 |
| Equal weights (max 18) [DERIVED] | 14.5 | 16.0 | | |

Under the WP decision rule (best weighted rating among bundles passing all gates), the desk ratings put B ahead of A by 3.5. This is a statement about the inputs, not a decision (DR-AD01 belongs to the cto). [DERIVED]

### 2.1 Sensitivity to single ratings and weights [DERIVED, computed over the table above]

- Margin B - A = 3.5. Lowering one B rating by one step: TC03/04/06/07/08 -1 gives 2.5; TC05 -1 gives 0.5; B stays ahead. Only B TC05 H→L (two steps) flips the ranking (-2.5). Raising one A rating by one step: TC04/TC08 gives 2.5; TC05 M→H gives 0.5; A never overtakes with a single one-step change.
- DR-TC05 weight: B leads by 0.5 + w (w = TC05 weight): 0.5 at w = 0, 1.5 at 1, 3.5 at 3, 5.5 at 5. B never trails on weights alone.
- Combined weak spot: if B's TC04 is downgraded to M (slice B did not test plurals, SCP-3) the lead is -0.5 at w = 0, 0.5 at w = 1, 2.5 at w = 3. A overtakes only if TC05 is weighted at zero and TC04 is downgraded.
- Reading: the ranking is robust against every single non-TC05 rating and against the weight, but it rests on one unmeasured cell (B TC05 = H vs A TC05 = M). A TC05 evidence step (for instance agent task trials per bundle, or an owner statement under OQ-25) is the cheapest way to harden or break it. [PROPOSAL]
- The hard-to-rate B risk is the audio path: weak xrun observability with unexplained dropouts. It is already priced in TC07 (M) but is the criterion most likely to move if a native sidecar becomes necessary (SB §5): a sidecar would raise TC05 complexity for B and bring B's toolchain story closer to A's.

## 3. Decision-relevant open conditions from the slices [SOURCE SA §1/§3, SB §2/§4/§5]

| ID | Condition | Bundle | State |
|---|---|---|---|
| SCP-3 | Plurals, number/date formatting, KPI-09 hard-coded string detection | B | not tested |
| SCP-4 | Backend-reported xruns validated for callback stalls | A | not validated (gap counter used) |
| SCP-5 | Physical controller; D-pad on A | A, B | not tested |
| SCP-6 | Host-side user toolchain for a Rust build | A | not tried (sandbox blocked `curl | sh` rustup) |
| SCP-7 | Nested Gamescope on a visible desktop (`wayland/sdl`) | B | not run |
| SCP-8 | Harness callability of codec/scoring core (TC07) | A, B | not measured |
| SCP-9 | Hygiene-valid RC-SIM LC-1 repeat on a quiet host (frames, CPU) | A, B | not available: both runs invalid |
| SCP-10 | Playback/capture clock drift; KPI-01.FB latency (AT-03) | A, B | not measured |
| SCP-11 | Gamescope device selection: `--prefer-vk-device` needed for B; `WGPU_ADAPTER_NAME` needed for A (iGPU) | A, B | recorded, harness workaround known |

## 4. Transitive runtime dependency notice/SBOM check (ADR-0027 (a))

Policy checked [SOURCE]: shipped product is AGPL-3.0-or-later as a whole (ADR-0001); admissible licences per docs/legal/third-party.md checklist item 2; GPL-2.0-only, CDDL, Ms-PL, EPL (without GPL secondary), proprietary, NC/ND are not admissible; "not listed" licences need an FSF-list check (still unclear: GOV-DR4). Transitive runtime dependencies are covered by generated notices/SBOM (ADR-0027 (a)); no per-package register row.

### 4.1 Slice A (Rust): Cargo.lock

Command (run from the repository root; no `cargo`, `cargo-license`, `cargo-deny` or `cargo-about` exists on the host, so the declared `license` fields of the vendored manifests in the local cargo registry source cache were read directly):

```
python3 -I - <<'EOF'
import tomllib, os, collections
lock = tomllib.load(open('experiments/DR-EX02-slice-a/Cargo.lock', 'rb'))
src = os.path.expanduser('~/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f')
c = collections.Counter(); miss = []
for p in lock['package']:
    if 'source' not in p: continue
    f = f"{src}/{p['name']}-{p['version']}/Cargo.toml"
    if not os.path.exists(f): miss.append(p['name'] + ' ' + p['version']); continue
    c[tomllib.load(open(f, 'rb'))['package'].get('license', '?')] += 1
print(sum(c.values()), miss); [print(v, k) for k, v in c.most_common()]
EOF
```

Output summary (2026-11-30): 540 lock packages = 1 workspace crate + 539 registry crates; 538 manifests read, `mach2 0.4.3` not in the local cache (macOS-only target dependency; the other `mach2 0.6.0` reads `BSD-2-Clause OR MIT OR Apache-2.0`; 0.4.3 licence [OPEN], verify at DR-AD01). Every package has a declared SPDX expression; none has `license-file` only or an empty field. Distribution of expressions (counts of crates): MIT OR Apache-2.0 and spelling variants 345, MIT 93, Unicode-3.0 22 (ICU4X crates), Apache-2.0 11, Zlib-containing 24, MPL-2.0 6, Unlicense-containing 7, BSD-2/3-Clause variants 11, ISC 3, MIT-0 3, BSL-1.0 2, remainder combinations of the above.

| Finding | Crates | Result |
|---|---|---|
| Strong copyleft only | none | no GPL/AGPL/LGPL-only crate |
| Disjunctions containing a non-admissible or copyleft alternative | `self_cell 1.3.0` (Apache-2.0 OR GPL-2.0-only), `r-efi 6.0.0` (MIT OR Apache-2.0 OR LGPL-2.1-or-later) | pass by electing the permissive alternative; the elected alternative must be recorded in the product notice |
| MPL-2.0 (file-level copyleft) | `symphonia 0.6.1` + `-core`, `-codec-pcm`, `-format-riff`, `-metadata` (5), `audio_thread_priority 0.35.1` | admissible (checklist item 2); keep MPL files and notices intact, no Exhibit B seen at manifest level (headers not inspected) |
| BSL-1.0 | `clipboard-win`, `error-code` (Windows-only dependencies) | admissible |
| Unicode-3.0 | 22 ICU4X-family and `unicode-ident` | permissive, not named in checklist item 2 [OPEN: add to item 2 or check FSF list] |
| Not Linux runtime | lockfile is a cross-target superset (Windows, macOS, Android crates e.g. `clipboard-win`, `mach2`); build-time crates (`bindgen` BSD-3-Clause) included | superset overstates the Linux runtime set; every licence is admissible either way; a Linux-target SBOM needs `cargo tree --target x86_64-unknown-linux-gnu -e normal` at product time |

Licence result for A: pass against ADR-0001/ADR-0027, with notes: (a) the declared manifest field is not checked against each crate's LICENSE text; (b) system libraries loaded at run time (`ldd`: libasound, libpipewire, libudev, libwayland; SA §1) are outside this check and fall under the GPL-3.0/AGPL-3.0 System Libraries exception only when they are platform components [OPEN: state per row at DR-AD01]; (c) the product needs an automated generator (cargo-about or cargo-deny with an allowlist) at DR-AD01/DR-REL-R3, as none is installed here.

### 4.2 Slice B (Godot): official 4.7.2-stable binary

Command (host, no corpus, no network; the binary is the one used by slice B at `~/.local/share/usn-godot/`):

```
cat > p.gd <<'EOF'
extends SceneTree
func _init():
    var out := {"licenses": Engine.get_license_info(), "components": Engine.get_copyright_info()}
    FileAccess.open(OS.get_environment("OUTF"), FileAccess.WRITE).store_string(JSON.stringify(out))
    quit()
EOF
OUTF=out.json Godot_v4.7.2-stable_linux.x86_64 --headless --path <empty dir> --script p.gd
```

`Engine.get_copyright_info()` is the engine's own in-binary notice (the source of the About screen); `get_license_info()` carries the licence texts. Output summary: version `4.7.2-stable (official)`; 102 components with 19 distinct licence texts. Counts of component parts by declared licence: Expat (MIT) 40 (+ 5 combined), BSD-3-clause 16 (+ 2 combined), Apache-2.0 16 (+ 3 combined), Zlib 6, OFL-1.1 5 (fonts: Inter, JetBrains Mono, Noto Sans, Open Sans, Vazirmatn), BSD-2-clause 2, Unlicense/MIT-0 variants 4, CC0-1.0 1, CC-BY-4.0 1 (Godot logo), MPL-2.0 1 (CA certificates), BSL-1.0 1 (Clipper2), and one each of FTL (FreeType), HarfBuzz, Unicode (ICU), glslang, X11 (Mesa Wayland protocols), IJG (with BSD-3-clause, libjpeg-turbo).

| Finding | Components | Result |
|---|---|---|
| Strong copyleft | none | none in the notice |
| Not in checklist item 2 list | FTL (FreeType Project), HarfBuzz, Unicode, glslang, X11, IJG | permissive notice/attribution licences; [OPEN: add to item 2 or check FSF list at DR-AD01]; FTL requires a credit line (documented in the licence text in the binary) |
| Attribution | Godot logo CC-BY-4.0, OFL-1.1 fonts, FTL credit | satisfied by shipping the engine notice; the logo is not needed by the product |
| MPL-2.0 | CA certificates | admissible |
| Project content | slice B GDScript, `.po` catalogues, no addons | own EUPL-1.2 files; no third-party plugin or asset |
| Out of scope | Linux system libraries loaded at run time (PulseAudio/PipeWire layer, X11/Wayland) | not checked [OPEN, same as A] |

Licence result for B: pass against ADR-0001/ADR-0027. The notice list is a superset of the Linux build (it covers all platforms' third-party parts); the engine MIT licence plus the per-component texts are already generated by the binary, so no extra generator is needed for the engine itself. Export-template variants and any GDExtension (native pitch/audio sidecar, SB §5) would add their own dependency set and must be checked then. The existing Godot register row (docs/legal/third-party.md) lists the same licence families; this check found no new licence name.

### 4.3 Comparison of the SBOM outcome

| Aspect | A | B |
|---|---|---|
| Inadmissible licences | none | none |
| Elections needed | 2 crates (permissive alternative) | none |
| Copyleft files to preserve | MPL-2.0 (6 crates) | MPL-2.0 (CA certificates) |
| Notice generator | not installed; cargo-about/cargo-deny needed | in the binary (`Engine.get_copyright_info`) |
| Dependency count at runtime | 539 crates (superset) | 102 components in one prebuilt binary |
| Unverified | `mach2 0.4.3`, system libs, manifest vs LICENSE text | system libs, export-template/GDExtension variants |
| Effect on ranking | none (TC01 is a gate, both pass) | none |

## 5. What changes per plausible OQ-25 answer [DERIVED from SH §4, DR-TC05, GOV-DR10, R-26]

OQ-25 is open; the default applies after 168 h (cto decides by DR-TE01/02 criteria, DR-TC05 high; CEO veto window after the ADR, DR-AD01, GOV-T3). The ranking in §2 is already computed under the default. An answer changes inputs as follows (a preference is a CEO preference, a hard constraint is a gate):

| Plausible answer | Effect on §2 | Further effect |
|---|---|---|
| No preference / default elapsed | none: B leads by 3.5 on desk ratings | cto decides; GOV-T3 veto window follows; R-26 stays the control |
| Prefers an easy-to-follow scripting language ("I can read it with AI help") | raises effective TC05 weight; B's lead grows (5.5 at w = 5) | the unmeasured TC05 cell matters even more; would make the TC05 evidence step (§2.1) the priority |
| Prefers Rust | A's TC05 may rise M→H if the owner reads Rust: A +3 gives B lead 0.5; a hard preference changes the decision rule rather than the cell | A would win if combined with B's TC04 downgrade; no new slice needed |
| Prefers or requires C++ | reserve R (not sliced) | third slice (DR-EX02: allowed only after a gate failure) would need CEO/cto re-plan and extra WP; A and B stay as evidence |
| Prefers or requires C#/.NET or Python | not shortlisted (SH §4): MonoGame/FNA fail TC01; Avalonia licence-admissible but audio story not screened; Python real-time/packaging weak | needs a new candidate screen and slice; gate-failure re-plan RP-02 does not apply (A and B pass), so it is a CEO-ordered extension |
| "No Rust" or "no engine" constraint | A or B drops out | the other bundle stays; one-bundle comparison, ranking moot; note that dropping B removes the zero-toolchain host build |
| Mobile/web target emphasised later | TC03 rates both H; no cell changes | R-26 review at ML-P1 exit; web-tech shells not shortlisted |

Veto cost [PROPOSAL, input for GOV-T3 text]: low now (no product code, walking skeleton WP-M1-52/54/56/57 not started), growing with code size (DR-AD01 reversibility "low after code exists").

## 6. Open uncertainties

- Ratings TC03..TC08 are desk estimates (SH §5); TC05, the heaviest, was not measured by either slice.
- Sensitivity holds for the scale and weights chosen here (SCP-1, SCP-2); another scale could produce a different margin but not a different sign for any single non-TC05 change.
- All performance numbers are diagnostic RC-DEV (ANA-56); no valid RC-SIM run exists for either bundle (SCP-9). Workloads differ (slice A 4 s song, slice B 20 s loop, different pitch pipelines), so SA and SB are not directly comparable on frametime or RSS.
- SBOM: declared SPDX fields only; `mach2 0.4.3`, system libraries, MPL file headers, Unicode-3.0/FTL/HarfBuzz/glslang/X11/IJG admissibility wording and the Linux-only crate set are open (§4).
- No row was added to docs/legal/third-party.md and no ADR was written; the DR-AD01 ADR, register rows for directly used shipped components, the DR-AD01/DR-EX02/EX03 pointer updates and the GOV-T3 notice remain WP-M1-37 part 2.
