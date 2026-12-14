---
id: wp-m2-34-lead-gate
wp: WP-M2-34
status: final
---

# Prepared songs: notes only where the lead voice sings (#589)

## Kurzfassung

Die Vorbereitung behält eine Note nur noch, wenn beide Spuren (Gesang, Instrumental) für die
Leadstimme sprechen, und ergänzt Gesang, den pYIN nicht erkennt. Auf 30 nie zur Abstimmung
benutzten DS-DEV-Songs sinkt der Notenzeit-Anteil außerhalb des Leadgesangs von 11,8 % auf
8,2 % (−31 %), in Gesangspausen von 14,4 % auf 9,9 %; der Tonhöhen-Treffer steigt von 0,709
auf 0,721. Mit den Wortzeiten der Spracherkennung (Abschnitt W-1) sinkt der Anteil weiter und Manowar live
wird zu 59 % belegt (vorher 51 %). Nicht gelöst: Mitsingende Menge und dichte Band in
Live-Aufnahmen (Boney M. Sopot: 19 % der Pausenzeit weiter mit Noten; Manowar live: 59 %
Abdeckung).

## Wortzeiten als Leadstimmen-Beleg (W-1, #589 Rest)

Die Spracherkennung (#585) liefert Wortzeiten, auch für Songs mit Liedtext (dort nur als Beleg; der Liedtext bleibt der Text, der Beleg-Stempel steht in `stages.pitch.asr`). `usn_prep.lead` nutzt sie
doppelt: Eine Note in einer Strecke ohne Wort (mehr als 3 s Abstand, plus 0,5 s Rand) braucht
einen um 1 dB höheren G-1-Wert; innerhalb der Wortstrecken (Wörter bis 2 s Abstand, 0,5 s Rand)
füllt `fill` mit niedrigeren Pegel- und Prominenzschwellen und ohne Instrumental- und
Seitenbedingung, und die Tonhöhe ist das Salienzmaximum im Register der behaltenen Noten
(±12 / −14 Halbtöne) statt im ganzen Gesangsspur. Ohne Wörter (kein Modell,
Erkennung fehlgeschlagen) bleibt die Kette unverändert. Pipeline `usn-prep/6-lead-words-all`.

Lauf `589-words` (Features, Konturnoten und Wörter je Song gecacht; `before` = Kette des
Vorgängers ohne Wörter, `after` = mit Wörtern; Mittel über Songs, Prozent; Intervall: gepaarte
Differenz, 95 %-Bootstrap über Songs, Prozentpunkte). Die Konstanten wurden auf allen Ziehungen
gesichtet (Wörter lagen für sie vor): keine ist unabhängig.

| Draw | outside before → after | gap | match | cover |
|---|---|---|---|---|
| fresh | 8,2 → 7,3 [−1,6, −0,3] | 9,9 → 7,5 | 72,3 → 72,1 [−0,7, +0,3] | 83,4 → 83,8 |
| confirm | 5,6 → 5,0 [−1,5, −0,1] | 6,3 → 4,4 | 72,4 → 71,8 [−1,7, +0,2] | 83,1 → 82,7 |
| tune | 6,3 → 5,7 [−1,1, −0,1] | 6,8 → 5,4 | 70,0 → 69,3 [−1,5, −0,1] | 83,0 → 82,6 |
| named | 12,0 → 10,2 | 9,9 → 7,1 | 72,4 → 73,2 | 83,5 → 85,3 |

| Song | outside | gap | match | cover |
|---|---|---|---|---|
| Hotel California | 11 → 9 | 4 → 2 | 74 → 75 | 84 → 86 |
| MTV Unplugged | 5 → 5 | 2 → 0 | 73 → 74 | 83 → 85 |
| Rivers Of Babylon (live) | 20 → 17 | 25 → 19 | 70 → 71 | 83 → 86 |
| Warriors of the World (live) | 12 → 5 | 4 → 1 | 31 → 33 | 51 → 59 |

Warriors of the World: Abdeckung der Gesangszeit ab 114 s 45 → 60 %, 114–125 s 2 → 67 %
(Notenzeit 114–125 s: Referenz 6,4 s, vorher 1,1 s, jetzt 6,6 s). Stärkere Pegel- und
Seitenbedingungen allein (Wörter nur zum Verwerfen) kosteten 2–3 Punkte Treffer, weil Whisper
Ad-libs und Gesang ohne Textwörter auslässt: verworfen, daher die milde Schwelle.

Ende-zu-Ende: `usn_prep` auf Eagles *Hotel California* (flac, ohne Text, Spleeter-Modell und
Whisper installiert) liefert 555 Noten (Referenz 456) im Bereich −6…18 (Referenz −8…10), keine
Oktavsprünge über 12, Text "My head grew heavy and my sight grew dim" an den Noten.

Offen: Rivers Of Babylon hat 19 % der Pausenzeit mit Noten, Warriors of the World 59 % Abdeckung
(Tonhöhenbeleg der Spleeter-Gesangsspur, 33 % Treffer).

## Protocol

- Served capability: audio-only song preparation, TL-P4/TL-P2, BZ-11/BZ-16. Authority: issue
  [#589](https://github.com/naturelle137/UltraStar-nova/issues/589); GOV-DR16/17. No maturity
  credit, milestone exit or release claim.
- Hypothesis: level and harmonic energy of the two stems separate lead-voice notes from leaked
  instruments and crowd; a salience estimate of the vocal stem finds singing pYIN calls
  unvoiced.
- Metrics (per song against the `.txt` notes, `usn_prep.leadeval`): **outside** = share of
  generated note time further than 0.25 s from every reference note; **gap** = share of the
  reference pauses of 5 s or more covered by notes; **match** = SP-K2 note-time pitch match;
  **cover** = share of sung reference time under any note.
- Decision rule, fixed before the first tuning: outside at least 30 % lower (relative) and
  match at most 0.02 lower.
- Fallback: the unchanged chain (ADR-0013). Timebox: this job.
- Chain measured: worker separation (verified Spleeter ONNX) → `usn.contour` → before: as is;
  after: `usn_prep.lead.select`. Pairing, lyrics and the beat grid are not part of the metric.
- RC-DEV, host, CPU only, owner `with-corpus` wrapper. Per-song output stays under
  `USN_WORK_DIR`.

## Samples

`usn_prep.leadeval.sample`: DS-DEV, single voice, English or German; no held-out song.

| Draw | Songs | Role |
|---|---|---|
| named | 3 | Eagles *Hotel California* (solos), Boney M. *Rivers Of Babylon* (Sopot, live), Udo Lindenberg *MTV Unplugged*; used for tuning |
| tune | 40 | constants chosen on these |
| confirm | 24 | first check; its result changed the design, so no longer independent |
| fresh | 30 | extracted after the first check; no constant or rule chosen on them |
| live | 1 | Manowar *Warriors of the World (live)* (owner finding on #589; in neither split); the fill floor was chosen looking at it and at Boney M. |

## Result

Run `wp-m2-34-lead-gate-02` (features), reported with the fill constants of this commit. Mean over songs;
paired difference with 95 % song-bootstrap interval in points.

| Draw | outside before → after | gap | match | cover |
|---|---|---|---|---|
| fresh | 11.8 → 8.2 [−5.1, −2.2] | 14.4 → 9.9 | 70.9 → 72.3 [+0.2, +2.5] | 81.1 → 83.4 |
| confirm | 8.4 → 5.6 [−4.1, −1.6] | 10.0 → 6.3 | 69.3 → 72.4 [+1.0, +5.6] | 78.2 → 83.1 |
| tune | 10.1 → 6.3 [−4.8, −2.8] | 12.4 → 6.8 | 67.6 → 70.0 [+1.1, +4.0] | 79.4 → 83.0 |
| named | 22.1 → 12.0 | 23.8 → 9.9 | 66.7 → 72.4 | 75.1 → 83.5 |

| Song | outside | gap | match | cover |
|---|---|---|---|---|
| Hotel California | 20 → 11 | 11 → 4 | 75 → 74 | 83 → 84 |
| MTV Unplugged | 9 → 5 | 11 → 2 | 72 → 73 | 81 → 83 |
| Rivers Of Babylon (live) | 38 → 20 | 49 → 25 | 53 → 70 | 62 → 83 |
| Warriors of the World (live) | 42 → 12 | 23 → 4 | 28 → 31 | 44 → 51 |

Decision rule met on every draw (fresh: outside −31 %, match +1.4). **Keep.**

Warriors of the World, note seconds (reference / before / after): 0–114 s 0 / 24 / 3;
115–125 s 6 / 0 / 0; 125–135 s 5 / 2 / 2; 114 s to the end 105 / 94 / 80.

## Iterations and negative results

| Step | Finding | Disposition |
|---|---|---|
| Gate alone (level, harmonic ratio, register, side) | outside −30..−40 %, match −2 to −3 points on confirm | not enough alone; fill added |
| pYIN voicing probability as a threshold | the live recordings have near-zero probability on real singing | rejected (kept only to judge a low phrase) |
| Stereo width of a whole phrase, spectral flatness | no separation of crowd from lead | rejected |
| Salience over the instrumental-subtracted spectrum | lower pitch match than the plain vocal stem | rejected |
| Higher G-1 score in stretches without a word (`QUIET_SCORE_DB` 1 → 3 / 5 dB), run `589-job8695` on the cached features | Rivers Of Babylon gap 19,4 → 18,4 / 13,8 %; match on tune/confirm/fresh −0,5..−2,3 points (5 dB: fresh 72,1 → 71,2, tune 69,3 → 67,7), Warriors cover 58,9 → 58,5 | rejected: the gain is small against a loss of match on ordinary songs; the crowd in Sopot sits at the lead's level |

## Lead/backing separation candidates (licence survey, 2026-12-12)

Licence read from the model cards and the training-data list; the first candidate is measured below.

| Candidate | Weights licence | Training data | Verdict |
|---|---|---|---|
| `musetric/mel-band-roformer-duality-kara2-student` (revision 116 M parameters, `model.safetensors` sha256 `1f2dfa76eb7968bbaa004850b0f4654691da21cf60b4e5df3f9a2784ab765845`, `config.yaml` sha256 `9ffaeac11097e3a4271bd04b557684d54fe77c87838908d0797bbdce8b512c1f`): instrumental, lead and backing in one pass, 44.1 kHz stereo, 11 s windows | Apache-2.0 (model card). Lineage: Mel-Band RoFormer Duality (Apache-2.0) ← MelBandRoformerMergedSYHFTBeta1 (MIT) ← KimberleyJSN/melbandroformer (MIT); split distilled from UVR MDX-Net KARA 2 (MIT) | own training: 6,094 FMA clips and 470 ccMixter a cappellas, CC BY / CC0 / Public Domain Mark only (list `training-data.csv`, sha256 `baab7435e3c168ee87426ac443ff9c7ce8443e443aa0406e7a2c987f6dac11e4`); not MUSDB18. The teachers' training data is not stated | licence admissible (third-party.md item 1: OSI-free); lead SDR 3.65..6.20 dB on 41 ccMixter a cappellas / 18 mixes (author), backing SDR 0.5..1.9 dB: weak; teacher-data risk of the same kind as Spleeter (ADR-0033) not admitted by the CEO (ADR-0033). Measured below: not adopted |
| `musetric/uvr-mdxnet-kara2-onnx` (UVR MDX-Net KARA 2) | MIT (model card; upstream UVR model release) | not documented upstream | second stage on a vocal stem only; a vocal stem from Spleeter is the input, so it keeps the Spleeter limit; not first choice |
| BS-RoFormer karaoke (anvuew) | GPL-3.0 | n/a | weights licence copyleft: excluded |
| Mel-RoFormer Karaoke (aufr33, viperx), MVSEP models | unclear / none stated | not stated | excluded until a licence is stated |

## Lead stem instead of the Spleeter vocal stem (job 9146, 2026-12-13)

Measured: the lead stem of `musetric/mel-band-roformer-duality-kara2-student` replaces the Spleeter vocals (stem for contour, gate features and speech-to-text; rest = mix minus lead). Code: `experiments/589-lead-separation/leadsep.py` (vendored network, tests `test_leadsep.py` on synthetic clips); run: `USN_LEADSEP_PYTHON=<venv python with torch> USN_LEADSEP_MODEL=<model dir> ... python -m usn_prep.leadeval <run> --one <id>`, run `589-leadsep` (host, CPU, `with-corpus`; about 8 min of separation per 4 min song, not an RC-SIM measurement). Gate constants unchanged (chosen on the Spleeter stem). Column "after" (with words), Spleeter → lead stem, in percent:

| Song | outside | gap | match | cover |
|---|---|---|---|---|
| Manowar *Warriors of the World* (live) | 4.6 → 21.6 | 1.1 → 15.3 | 32.7 → 41.2 | 58.9 → 72.8 |
| Boney M. *Rivers Of Babylon* (Sopot, live) | 16.8 → 14.3 | 19.4 → 12.1 | 71.4 → 74.6 | 85.6 → 88.9 |
| Eagles *Hotel California* | 8.9 → 4.3 | 1.8 → 0.0 | 74.6 → 80.2 | 85.7 → 89.1 |
| Udo Lindenberg *MTV Unplugged* | 4.8 → 4.3 | 0.0 → 0.0 | 73.8 → 74.3 | 84.6 → 86.5 |
| Sido feat. Adel Tawil *Der Himmel soll warten* (MTV Unplugged) | 5.7 → 5.8 | 12.6 → 13.0 | 80.2 → 82.4 | 86.6 → 88.2 |

Verdict: **not adopted** (rule: both live songs must improve). Sopot and the studio songs improve in match and cover (Sopot also in outside and gap); Warriors of the World gains coverage and pitch match but its false notes in the crowd rise from 5 % to 22 % of the note time and 15 % of its pause time carries notes. The lead stem keeps the crowd's chant in a stadium (the model separates lead from backing by KARA 2's idea of backing, backing SDR 0.5..1.9 dB), so the voice-over-instrument conditions of the gate no longer remove it. Five songs, no held-out set, constants not retuned: not a result for DS-DEV as a whole. The CEO did not admit the model (ADR-0033); retuning the gate on a lead stem is open only for a future model with disclosed training data.

## Admitted methods only, second look (job 9303, 2026-12-14)

No model beyond ADR-0033 and no kara2 (not admitted, ADR-0033). Scratch script on the cached features, contour notes and words of run `589-words` (reproduces the W-1 table exactly: Warriors 4.6 / 1.1 / 32.7 / 58.9, Sopot 16.8 / 19.4 / 71.4 / 85.6 for outside / gap / match / cover, percent).

| Variant (words, all other constants as above) | Sopot gap | Sopot match | Warriors outside / cover | tune match | fresh match | fresh gap |
|---|---|---|---|---|---|---|
| shipped (`QUIET_SCORE_DB` 1) | 19.4 | 71.4 | 4.6 / 58.9 | 69.3 | 72.1 | 7.5 |
| notes in a stretch without a word always dropped | 11.9 | 66.4 | 3.6 / 58.3 | 60.0 | 66.4 | 5.1 |

Dropping every note without a word removes two fifths of Sopot's pause notes but costs 5..9 points of match and 6..11 points of cover on ordinary songs (Whisper skips ad-libs and held vowels), and does not change Warriors: rejected, constant unchanged. With the 3/5 dB steps of the table above the word condition is exhausted as a lever.

Warriors of the World and Sopot against their hand-made charts, notes as the product writes them (after `usn_prep.clean`; semitones, `p10..p90` of the note pitch; hand-made = `.txt` of DS-DEV):

| Song | notes | range | p10..p90 | jumps > 12 st within 1 s |
|---|---|---|---|---|
| Warriors, hand-made | 427 | 60..91 | 69..83 | 0 |
| Warriors, prepared | 426 | 54..78 | 58..72 | 0 |
| Sopot, hand-made | 288 | 67..84 | 72..79 | 0 |
| Sopot, prepared | 398 | 47..71 | 58..67 | 0 |

The prepared charts have the right note count (Warriors) or 38 % more notes (Sopot), no octave jumps, a 24-semitone range (C-3) and sit about one octave below the hand-made charts; scoring ignores the octave (ADR-0034), the octave-folded match is the metric. Before `clean` the Warriors notes have 78 and the Sopot notes 34 jumps over an octave. Where Warriors' pitch is wrong, it is wrong by the salience and pYIN picking the guitar and crowd (mean fold error: 28 % of the matched time an octave off, the remaining 40 % neither within one semitone nor an octave): the pitch evidence of the Spleeter vocal stem, as stated before. The play screen itself was not compared with a hand-made chart in this job (no Godot run; the earlier play-screen shots stay under `USN_WORK_DIR`, lyrics are not committed).

Result: no change to the chain. Acceptance of #589 (Warriors 59 % cover / 33 % match, Sopot 19 % pause time with notes) is **not met** with admitted methods; the remaining lever, a stronger lead/backing separation, is not admitted (ADR-0033). Known limit: on live recordings with a singing crowd, and in instrument solos the Spleeter vocal stem keeps, song preparation still writes notes outside the lead voice. Re-checked only when a lead/backing model with disclosed training data exists.

## Limits and open work

- The `.txt` is the reference for "lead sings": ad-libs the author left out count as outside.
- Boney M.: a fifth of the pause time still has notes (crowd and band in the vocal stem,
  close to the lead in level and pitch).
- Warriors of the World: the salience estimate matches the reference pitch on only 43 % of the
  sung note time, so the pitch evidence of the Spleeter vocal stem is the limit. Next levers:
  a lead/backing or stronger separation model (none admitted: Demucs weights are eval-only,
  ADR-0023; the lead stem of the candidate above raises the match to 41 % but adds crowd notes). Word timing (W-1) is in use for every song, with lyrics too.
- Mono sources and the fallback separation have no side signal and a weak instrumental; the
  song list marks the latter "simple separation" and a mono source (identical channels, also
  with Spleeter) "mono source, check the notes" (`stages.separate.mono_source` in `prep.json`;
  issue item 3). The gate itself is unchanged for mono: G-4 has no effect, the other
  conditions run as measured.
- Runtime of the speech-to-text stage for a song with lyrics (W-1 evidence only): Eagles *Hotel
  California* (391 s, FLAC, `.lrc` beside it), `usn-prep` worker, `--threads 2`, `usn-rcsim run
  --lc LC-0` (4 cores, 200 % quota): the stage took 46 s and 46 s of 191..200 s total (two runs;
  separation 24 s, pitch 120 s, memory peak 3.8 GB). Both runs **invalid** (host hygiene: non-scope
  CPU 18.6..19.0 %, limit 10 %), so indicative only, no `t_SIM`.
- Play screen, real product (debug build, Xvfb 1440x900, `prepare_probe.gd --usn-sing-shot-s=… --usn-stop-after-shots`, plain FLAC in an empty library, installed Spleeter and Whisper models, no `.txt`): Hotel California (studio, 391 s) has an empty highway at 302 s (instrumental solo, text of the next line) and notes on a narrow band with their text at 150 s. Warriors of the World (live) has an empty highway at 60 s (crowd only) and 10 notes on a normal range with text at 122 s, where the chain before W-1 had none. The shots show song text (lyrics), so they are kept under `USN_WORK_DIR` (`589-play`), not in the repo (docs/legal/third-party.md). Not a hand-made-chart comparison on the play screen; range, octave jumps and text of Hotel California are in the end-to-end paragraph above.
- Runtime of a full preparation without a lyrics file (speech recognition as the lyrics source): Eagles *Hotel California* (391 s, FLAC, no text file), `product/tests/measure_prepare.py` (`usn-rcsim run --lc LC-0`, profile `rc-sim/0.2-uncalibrated`, 4 cores, 200 % quota; prep launcher into the checkout's locked environment, release library of an earlier build because this host has no Rust toolchain; host quiet, load 0.8 at start). **Valid** (hygiene: non-scope CPU 8.2 % of 10 %, no violations, 2980 samples): `t_SIM` 384 s wall for 391 s of audio (0.98 x real time), stages start at decode 0 s, separation 1.6 s, pitch 48.5 s, lyrics 264.3 s, assemble 382.6 s (separation 47 s, pitch 216 s, speech recognition 118 s), memory peak 3.7 GB worker, 0.62 GB game, scope peak 4.1 GB. One run, uncalibrated profile: a first valid value of SP-K8, no NUC claim and no repeat statistics. The earlier three runs were invalid (host hygiene 18.2..19.0 % non-scope CPU) and count nothing.
- Constants rest on one owner's corpus; no held-out acceptance, SP-K6 or valid NUC runtime claim.
- Remainder of #589: Warriors of the World covers 59 % of the sung time (limit: pitch evidence of the Spleeter vocal stem), Rivers Of Babylon keeps notes on 19 % of its pause time (crowd at the lead's level). Both need a stronger lead/backing separation than the admitted models; the one candidate measured (section above) fixes neither fully and is not admitted.

## Reproduction

```sh
/var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus env OPENBLAS_NUM_THREADS=1 \
  uv run --project product/prep python -m usn_prep.leadeval <run> --workers 4
```

Features per song are cached in the run, so a changed constant is reported again in minutes.
