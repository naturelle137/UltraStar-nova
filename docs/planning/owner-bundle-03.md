---
id: owner-bundle-03
status: draft
traces: [milestone-03, GOV-OB1, GOV-T2, GOV-ES6, GOV-HQ4, KPI-G31, SR-DP06, SR-DP02]
---

# Owner bundle OB-03 (M3)

Items of strategic-roadmap.md §6.1 whose sync point is the ML-P2 gate (GOV-OB1 (b)). Not sent: nothing blocks agent work; the cto decides when to send. Ask the owner in plain German. The gate decision itself is a separate bundle (GOV-OB1 (c), milestone-03.md M3-C01), §5. The distribution channel is decided (ADR-0037) and is not asked. Not asked (GOV-HQ4): loopback cable (OQ-18), listening or labels (OQ-20).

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

- Decision needed: none now. The ML-P2 gate needs one session of about 1–2 h on the NUC with the usual karaoke microphone (VM-06). Optional before that: one calibration command (OA-19, WP-M3-12), which also gives the NUC storage size.
- Decision class: CEO task (GOV-HQ4).
- Impact: without the session ML-P2 is not credited; all other work and releases continue. Without calibration RC-SIM stays uncalibrated (R-19, R-20).
- Alternatives: (a) session at the gate, calibration with it. (b) calibration earlier.
- Recommendation: (a).
- Accepted default: (a).
- Reversibility: easy.
- Deadline / delay / effort: at the gate; delays the ML-P2 credit only. Effort: 1–2 h.
- Affected: AC-P2 row 9, DR-DEP17, OA-19.

## 4. OB-03.4 – AAC patents in the public builds

- Decision needed: for the public GitHub releases (builds with AAC are published), accept the unscreened AAC patent exposure, drop M4A/AAC playback, or have it checked (R-36).
- Decision class: GOV-DR4 (legal).
- Impact: every GitHub release is a public download.
- Alternatives: (a) accept the exposure. (b) drop AAC now (7 corpus songs stop playing).
- Recommendation: (a).
- Default while open: AAC stays, the exposure is not accepted; releases continue.
- Reversibility: easy.
- Deadline / delay / effort: none; no delay. Effort: minutes.
- Affected: R-36, DR-REL-R2, DR-REL-R3, SR-R5.

## 5. Gate-Entscheidung ML-P2 (GOV-OB1 (c), GOV-RG2 Schritt 2)

Das ist das eine Gate-Bündel (WP-M3-16). Der cto sendet es als Entscheidungs-Issue plus Eskalation; die Empfehlung ist „Abnahme später; andere Arbeit weiterführen". Veröffentlichungen warten nicht auf diese Abnahme (GOV-RG4). Stand der Messungen: alle Zeilen am Commit 912a376 neu gemessen oder auf dem finalen Produkt bestätigt ([exit-M3](../evidence/reports/exit-M3.md) §2, M3-R5). RC-SIM ist unkalibriert (R-19, R-20): kein Anspruch über die Referenzmaschine hinaus.

### 5.1 Stand der Prüfpunkte (AC-P2, metrics.md)

| Zeile | Prüfpunkt | Urteil | Bericht |
|---|---|---|---|
| 1 | Wiedergabe und Gleichlauf: TL-K7 Q | bestanden: alle 30 Gate-Lieder; die Befunde #648 und #668 sind behoben und geschlossen | [ac-p2-sync](../evidence/reports/ac-p2-sync.md) §3 |
| 1 | Wiedergabe: TL-K5 Q (0 Aussetzer in mindestens 10 h) | bestanden: 0 Aussetzer in 10,047 h auf dem finalen Produkt (AT-02) | [ac-p2-sync](../evidence/reports/ac-p2-sync.md) §4.3 |
| 2 | Live-Eingabe (TL-K4.S, TL-K3.S, KPI-01.FB) | bestanden; Rückmeldezeit p95 52 ms bei Grenze 100 ms | [exit-M3](../evidence/reports/exit-M3.md) §2, [ac-p2-input-scoring](../evidence/reports/ac-p2-input-scoring.md) |
| 3 | Reproduzierbare Wertung (TL-K6) | bestanden (0,00 % Abweichung) | [exit-M3](../evidence/reports/exit-M3.md) §2, [ac-p2-input-scoring](../evidence/reports/ac-p2-input-scoring.md) |
| 4 | Startzeit (TL-K2.P) | bestanden: p90 1,8 s bei Grenze 5 s | [exit-M3](../evidence/reports/exit-M3.md) §2, [ac-p2-start](../evidence/reports/ac-p2-start.md) |
| 5 | Ressourcen (TL-K8) | bestanden: Spitze 1,5 GiB bei Grenze 10,2 GiB | [exit-M3](../evidence/reports/exit-M3.md) §2, [ac-p2-resources](../evidence/reports/ac-p2-resources.md) |
| 6 | Import im Korpusmaßstab | bestanden: 522 von 525 Liedern, die 3 übrigen mit Grund gemeldet | [exit-M3](../evidence/reports/exit-M3.md) §2, [ac-p2-import](../evidence/reports/ac-p2-import.md) |
| 7 | Suche im Maßstab (5 000 Lieder) | bestanden: p95 24 ms bei Grenze 100 ms | [exit-M3](../evidence/reports/exit-M3.md) §2, [ac-p2-search](../evidence/reports/ac-p2-search.md) |
| 8 | Controller, Installation | Controller (KPI-08): bestanden, 17 von 17 Abläufen (nach Reparatur des Prüfskripts, das seit der Umgruppierung der Einstellungen veraltet war; das Spiel war nicht betroffen). Installation (KPI-14): bestanden auf Bazzite, Ubuntu 24.04 (der frühere Fehler #661 ist behoben) und Ubuntu 26.04 | [exit-M3](../evidence/reports/exit-M3.md) §2, §6, [kpi-14](../evidence/reports/kpi-14.md) |
| 9 | Abnahme durch dich am NUC | offen: das ist deine Sitzung, siehe 5.5 | [Abnahme-Paket](../gate/ml-p2/README.md) |
| 10 | Belastungstest RC-SIM-STRESS | gelaufen für TL-K5 und TL-K2.P: nach dem Fix #682 0 Aussetzer bei 72 Starts unter Last; Startzeit unter Last p90 2,1 s bei Grenze 5 s | [exit-M3](../evidence/reports/exit-M3.md) §2, [ac-p2-sync](../evidence/reports/ac-p2-sync.md) §4.1, §4.2 |

### 5.2 Aussetzer-Messung TL-K5

- Die Vorgabe ist auf dem finalen Produkt im Softwarepfad AT-02 erfüllt: 0 Aussetzer in 10,047 Stunden. Die Messung am Gerät steht noch aus (OQ-18); RC-SIM ist unkalibriert (R-19, R-20). Details: [ac-p2-sync](../evidence/reports/ac-p2-sync.md) §4.3.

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
- Vertriebsweg: GitHub Releases ist entschieden (ADR-0037). Die AAC-Frage (OB-03.4) ist offen und hält keine Veröffentlichung auf.

### 5.5 Empfehlung und deine Sitzung (VM-06)

- Entscheidung: ML-P2 bleibt offen; andere Arbeit und Veröffentlichungen laufen weiter (GOV-RG2). Zeile 9 wartet auf deine Sitzung am NUC.
- Alternativen: (a) Sitzung später, wenn du Zeit hast. (b) Sitzung jetzt mit dem Abnahme-Paket.
- Empfehlung: (a). Das Paket ([README](../gate/ml-p2/README.md), [Bogen](../gate/ml-p2/checklist.md)) ist fertig; ein späterer Termin ändert daran nichts, vorbehaltlich der Prüfung des aktuellen Gate-Stands.
- Aufwand für dich: etwa 1 bis 2 Stunden am NUC mit deinem Controller und Karaoke-Mikrofon (VM-06); optional ein Kalibrierbefehl (OA-19). Keine technische Aufgabe außerhalb des Pakets.
- Deadline: keine; es verzögert nur die Gutschrift von ML-P2.
- Betrifft: AC-P2 Zeile 9, SR-DP06, ML-E6, DR-M14.
