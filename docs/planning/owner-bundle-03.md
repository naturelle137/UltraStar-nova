---
id: owner-bundle-03
status: draft
traces: [milestone-03, GOV-OB1, GOV-T2, GOV-ES6, GOV-HQ4, KPI-G31, SR-DP06, SR-DP02]
---

# Owner bundle OB-03 (M3)

Items of strategic-roadmap.md §6.1 whose sync point is the ML-P2 gate (GOV-OB1 (b)). Not sent: nothing blocks agent work; the cto decides when to send. Ask the owner in plain German. The gate decision itself is a separate bundle (GOV-OB1 (c), milestone-03.md M3-C01), §5. Distribution channel (OQ-26) has an accepted default (OB-01.5) and is not asked again. Not asked (GOV-HQ4): loopback cable (OQ-18), listening or labels (OQ-20).

## 1. OB-03.1 – Quality targets before the long measurements

- Decision needed: confirm the Q values marked CEO in metrics.md §5 that AC-P2 uses (dropouts, synchronicity, pitch and timing accuracy, start time, search response, feedback delay).
- Decision class: CEO (KPI-G31).
- Impact: WP-M3-02..07 judge against them; a later tightening needs a new measurement.
- Alternatives: (a) keep the values. (b) change named values.
- Recommendation: (a).
- Accepted default: measure against the values in metrics.md; confirmation happens in the gate bundle.
- Reversibility: easy.
- Deadline / delay / effort: before the gate bundle; no delay. Effort: minutes.
- Affected: OQ-10, AC-P2, M3-C01.

## 2. OB-03.2 – Latency as a product requirement

- Decision needed: should an audio-latency value become binding (OQ-19)?
- Decision class: CEO.
- Impact: classification of KPI-01 and TL-K3.S at the gate.
- Alternatives: (a) measured and judged by feel in the owner test. (b) binding value.
- Recommendation: (a).
- Accepted default: (a).
- Reversibility: easy.
- Deadline / delay / effort: ML-P2 gate; no delay. Effort: minutes.
- Affected: OQ-19, OA-05, OA-06.

## 3. OB-03.3 – Owner session on the NUC (early notice)

- Decision needed: none now. The release needs one session of about 1–2 h on the NUC with the usual karaoke microphone (VM-06). Optional before that: one calibration command (OA-19, WP-M3-12), which also gives the NUC storage size.
- Decision class: CEO task (GOV-HQ4).
- Impact: without the session there is no release; all other work continues. Without calibration RC-SIM stays uncalibrated (R-19, R-20).
- Alternatives: (a) session at the gate, calibration with it. (b) calibration earlier.
- Recommendation: (a).
- Accepted default: (a).
- Reversibility: easy.
- Deadline / delay / effort: at the gate; delays the release only. Effort: 1–2 h.
- Affected: AC-P2 row 9, DR-DEP17, OA-19.

## 4. OB-03.4 – AAC patents before a public build (early notice)

- Decision needed: before any public download, accept the unscreened AAC patent exposure, drop M4A/AAC playback, or have it checked (R-36).
- Decision class: GOV-DR4 (legal).
- Impact: public release only; the owner install is not affected.
- Alternatives: (a) decide when a public channel is wanted. (b) drop AAC now (7 corpus songs stop playing).
- Recommendation: (a).
- Accepted default: (a); no public release channel.
- Reversibility: easy.
- Deadline / delay / effort: before a public build; no delay. Effort: minutes.
- Affected: R-36, DR-REL-R2, DR-REL-R3, OQ-26.

## 5. Gate-Entscheidung ML-P2 (GOV-OB1 (c), GOV-RG2 Schritt 2)

Das ist das eine Gate-Bündel (WP-M3-16). Der cto sendet es als Entscheidungs-Issue plus Eskalation; die Empfehlung ist „keine Veröffentlichung; andere Arbeit weiterführen". Stand der Messungen: Commit des jeweiligen Berichts. RC-SIM ist unkalibriert (R-19, R-20): kein Anspruch über die Referenzmaschine hinaus. Der Gate-Stand wird beim Versand gegen die Berichte geprüft (WP-M3-17, M3-R5).

### 5.1 Stand der Prüfpunkte (AC-P2, metrics.md)

| Zeile | Prüfpunkt | Urteil | Bericht |
|---|---|---|---|
| 1 | Wiedergabe und Gleichlauf: TL-K7 Q | bestanden: alle 30 Gate-Lieder; die Befunde #648 und #668 sind behoben und geschlossen | [ac-p2-sync](../evidence/reports/ac-p2-sync.md) §3 |
| 1 | Wiedergabe: TL-K5 Q (0 Aussetzer in mindestens 10 h) | **verfehlt**, Abweichungsantrag in 5.2 | [ac-p2-sync](../evidence/reports/ac-p2-sync.md) §4 |
| 2 | Live-Eingabe (TL-K4.S, TL-K3.S, KPI-01.FB) | bestanden | [ac-p2-input-scoring](../evidence/reports/ac-p2-input-scoring.md) |
| 3 | Reproduzierbare Wertung (TL-K6) | bestanden (0,00 % Abweichung; nach Fix #625) | [ac-p2-input-scoring](../evidence/reports/ac-p2-input-scoring.md) |
| 4 | Startzeit (TL-K2.P) | bestanden: p90 1,7 s bei Grenze 5 s | [ac-p2-start](../evidence/reports/ac-p2-start.md) |
| 5 | Ressourcen (TL-K8) | bestanden: Spitze 1,6 GiB bei Grenze 10,2 GiB | [ac-p2-resources](../evidence/reports/ac-p2-resources.md) |
| 6 | Import im Korpusmaßstab | bestanden: 522 von 525 Liedern, die 3 übrigen mit Grund gemeldet | [ac-p2-import](../evidence/reports/ac-p2-import.md) |
| 7 | Suche im Maßstab (5 000 Lieder) | bestanden: p95 28 ms bei Grenze 100 ms | [ac-p2-search](../evidence/reports/ac-p2-search.md) |
| 8 | Controller, Installation | Controller (KPI-08): bestanden, 17 von 17 Abläufen. Installation (KPI-14): bestanden auf Bazzite und Ubuntu 26.04; Ubuntu 24.04 lief nicht an, Fix #661 ist gemergt und wird im RC-Abschluss neu gemessen (WP-M3-17) | [kpi-08-gamescope](../evidence/reports/kpi-08-gamescope.md), [kpi-14](../evidence/reports/kpi-14.md) |
| 9 | Abnahme durch dich am NUC | offen: das ist deine Sitzung, siehe 5.5 | [Abnahme-Paket](../gate/ml-p2/README.md) |
| 10 | Belastungstest RC-SIM-STRESS | gelaufen für TL-K5 und TL-K2.P: nach dem Fix #682 0 Aussetzer bei 72 Starts unter Last; Startzeit p90 1,7 s | [ac-p2-sync](../evidence/reports/ac-p2-sync.md) §4.1, §4.2 |

### 5.2 Abweichungsantrag: Aussetzer-Messung TL-K5 (KPI-G31)

- Entscheidung: Die Vorgabe „0 Aussetzer in mindestens 10 Stunden Dauerbetrieb" ist nicht nachgewiesen. Soll das Gate trotzdem mit dem gemessenen Stand weitergehen?
- Entscheidungsklasse: CEO (KPI-G31).
- Gemessen: vor den Fehlerbehebungen 42 Aussetzer in 6,3 Stunden; seit der letzten Behebung (#682) 0 Aussetzer in 1,3 Stunden (insgesamt 3,2 Stunden nach den Behebungen #678 und #682). Die 10 Stunden sind nicht erreicht.
- Ursache: Beim Start eines Liedes ging unter Rechnerlast der erste Audiopuffer verloren (#647, #671). Beide Fehler sind behoben und geschlossen. Eine Wirkung der Lasten auf die Messung ist nicht ausgeschlossen.
- Folge: Die Spielbarkeit ist nicht betroffen, wenn die Behebung hält; im schlechten Fall hörst du beim Liedstart ein kurzes Knacken. Das fängst du in deiner Sitzung (OA-05, OA-06) ohnehin ab.
- Alternativen: (a) Abweichung annehmen, die restlichen Stunden laufen als Agentenarbeit nebenher, vor einer Veröffentlichung wird neu geurteilt. (b) Nicht annehmen: die Messung läuft bis 10 Stunden ohne Ereignis durch, das Gate bleibt bis dahin zu.
- Empfehlung: (a). Es kostet dich nichts, und es gibt keine Veröffentlichung, die darauf wartet.
- Zugesagter Standard bei Schweigen: (a) als „defaulted" vermerkt (GOV-ES6); du kannst es später umstoßen.
- Umkehrbarkeit: leicht.
- Aufwand für dich: Minuten.
- Betrifft: AC-P2 Zeile 1, TL-K5, M3-RP2.

### 5.3 Zu bestätigen: Qualitätswerte (OB-03.1, OQ-10)

- Entscheidung: Bestätige die mit „CEO" markierten Q-Werte aus metrics.md §5, nach denen die Zeilen 1 bis 8 oben beurteilt wurden: Aussetzer (TL-K5), Gleichlauf (TL-K7), Tonhöhe und Einsatzzeit beim Singen (TL-K4.S, TL-K3.S), Wertung (TL-K6), Startzeit (TL-K2), Ressourcen (TL-K8), Rückmeldezeit (KPI-01.FB), Suchzeit (KPI-04). Die Werte stehen dort; sie wurden nicht angepasst, um ein Urteil zu ändern.
- Entscheidungsklasse: CEO (KPI-G31).
- Alternativen: (a) Werte behalten. (b) Einzelne Werte ändern; das braucht eine Neumessung der betroffenen Zeile.
- Empfehlung: (a).
- Zugesagter Standard: (a).
- Umkehrbarkeit: leicht.
- Aufwand: Minuten.
- Betrifft: OQ-10, AC-P2, M3-C01.

### 5.4 Latenz als Pflichtwert (OB-03.2, OQ-19) und Desktop-Modus (ML-A9)

- Latenz: Entscheidung ist, ob ein Latenzwert verbindlich wird. Stand: Die Latenz am Gerät ist nicht gemessen (kein Loopback-Kabel, OQ-18); gemessen ist nur der Softwarepfad (42,7 ms, stabil). Alternativen: (a) gemessen und nach Gefühl in deiner Sitzung beurteilt (OA-05, OA-06). (b) verbindlicher Wert. Empfehlung und Standard: (a). Umkehrbarkeit: leicht; Aufwand: Minuten.
- Desktop-Modus (ML-A9): nicht ausgelöst. Controller-Bedienung im verschachtelten Gamescope besteht (Zeile 8). Ob der Start aus dem Gaming-Modus des NUC klappt, prüfst du in der Sitzung (OA-02, OA-03). Fällt das durch, läuft das Spiel zunächst im Desktop-Modus (ML-A9), und Gamescope folgt später; das entscheidest du dann im nächsten Bündel (M3-RP3).
- OQ-26 (Vertriebsweg): wird nicht gefragt. Es gibt keinen öffentlichen Kanal; der Standard (nur vom CI gebautes Artefakt zur eigenen Installation, OB-01.5) bleibt. Eine öffentliche Version brauchte zuvor die AAC-Entscheidung (OB-03.4).

### 5.5 Empfehlung und deine Sitzung (VM-06)

- Entscheidung: Keine Veröffentlichung jetzt; andere Arbeit weiterführen (GOV-RG2). Zeile 9 wartet auf deine Sitzung am NUC.
- Alternativen: (a) keine Veröffentlichung, Sitzung später, wenn du Zeit hast. (b) Sitzung jetzt mit dem Abnahme-Paket.
- Empfehlung: (a). Das Paket ([README](../gate/ml-p2/README.md), [Bogen](../gate/ml-p2/checklist.md)) ist fertig; ein späterer Termin ändert daran nichts, außer dass die Aussetzer-Messung (5.2) weiterläuft.
- Aufwand für dich: etwa 1 bis 2 Stunden am NUC mit deinem Controller und Karaoke-Mikrofon (VM-06); optional ein Kalibrierbefehl (OA-19). Keine technische Aufgabe außerhalb des Pakets.
- Deadline: keine; es verzögert nur eine Veröffentlichung.
- Betrifft: AC-P2 Zeile 9, SR-DP06, ML-E6, DR-M14.
