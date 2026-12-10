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
auf 0,721. Nicht gelöst: Mitsingende Menge und dichte Band in Live-Aufnahmen (Boney M. Sopot:
25 % der Pausenzeit weiter mit Noten; Manowar live: Leadgesang nur zu 51 % mit Noten belegt).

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

## Limits and open work

- The `.txt` is the reference for "lead sings": ad-libs the author left out count as outside.
- Boney M.: a quarter of the pause time still has notes (crowd and band in the vocal stem,
  close to the lead in level and pitch).
- Warriors of the World: the salience estimate matches the reference pitch on only 43 % of the
  sung note time, so the pitch evidence of the Spleeter vocal stem is the limit. Next levers:
  a lead/backing or stronger separation model (none admitted: Demucs weights are eval-only,
  ADR-0023), or word timing as evidence of where the lead sings (#585).
- Mono sources and the fallback separation have no side signal and a weak instrumental; the
  song list already marks the latter "simple separation".
- Constants rest on one owner's corpus; no held-out acceptance, SP-K6 or NUC runtime claim.

## Reproduction

```sh
/var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus env OPENBLAS_NUM_THREADS=1 \
  uv run --project product/prep python -m usn_prep.leadeval <run> --workers 4
```

Features per song are cached in the run, so a changed constant is reported again in minutes.
