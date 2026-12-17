---
id: gate-ds-rec-i
title: Aufnahmen für DS-REC-I – Schritte, Aufwand, Einwilligung
status: draft
date: 2026-12-14
traces: [WP-M4-01, DR-N31, VM-07, OQ-16, DS-REC-I, GOV-HQ4, GOV-OB4, SP-K6, ML-C15]
prefix: DRI-
---

<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Aufnahmen für DS-REC-I

Kein frei nutzbarer Gesangsdatensatz passt (OQ-16). Deshalb brauchen wir deine Aufnahmen: Du singst 20 Songs je zweimal und vier Takes absichtlich schlecht. Damit messen wir, ob die Punktevergabe bei selbst erstellten Songs so fair ist wie bei Handarbeit.

**Aufwand:** etwa 3 h für 40 Takes (20 Songs × 2) plus 4 schlechte Takes. Du kannst jederzeit mit `q` pausieren und später weitermachen; fertige Takes bleiben erhalten.

**Du brauchst:** den Entwicklungsrechner, ein Mikrofon als Standard-Eingang, **geschlossene** Kopfhörer als Standard-Ausgang (offene Kopfhörer oder Lautsprecher lassen den Song ins Mikrofon, solche Takes werden abgelehnt) und einen ruhigen Raum.

## Einwilligung (Umfang: nur lokale Auswertung)

> Ich willige ein, dass meine Gesangsaufnahmen für das Projekt UltraStar nova ausschließlich zur lokalen Auswertung (Messung der Notenvergabe) auf dem Entwicklungsrechner verwendet werden. Die Aufnahmen werden nicht veröffentlicht, nicht weitergegeben, nicht in das Repository übernommen und nicht zum Training von Modellen genutzt. Ich kann die Einwilligung jederzeit widerrufen; die Aufnahmen werden dann gelöscht.

Du bestätigst das einmal am Anfang mit `ja`; die Bestätigung wird mit Datum und Prüfsumme des Textes gespeichert. Mitsänger*innen erhalten eine eigene Kennung (S2, S3, …) und stimmen selbst zu; es werden keine Namen gespeichert.

## Schritte

Alle Befehle laufen über den Wrapper, der die Datenordner setzt (`/var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus`).

1. **Songliste erzeugen** (einmal):
   `with-corpus uv run --project tools usn-dsreci songs --languages german,english,italian`
   (`--languages`: nur Sprachen, in denen du singst.)
   Die Liste `songs.txt` (mindestens 20 Solo-Songs, gemischte Stimmlagen und Sprachen, DS-HO ja/nein) liegt in `$USN_WORK_DIR/ds-rec-i/`. Du kennst die Songs oder hörst sie vorher kurz an. Alle Texte in Absätzen zum Lesen oder Ausdrucken: `with-corpus uv run --project tools usn-dsreci lyrics` schreibt `texte.txt` in denselben Ordner. Während der Aufnahme zeigt das Tool den Text des jeweiligen Songs vor jedem Take an; die Zeitangabe [m:ss] vor jedem Absatz ist die Songzeit.
2. **Pegel prüfen:** Kopfhörer aufsetzen, Mikrofon so einstellen, dass lautes Singen nicht übersteuert (Takes mit Übersteuerung werden sofort verworfen).
3. **Aufnehmen im Spiel** (empfohlen: Text und Notenbahnen sind zu sehen):
   `with-corpus uv run --project tools usn-dsreci session --gui --singer S1`
   Pro Take: Enter drücken, das Spiel öffnet sich mit dem Song (Text und Notenbahnen aus der klassischen `.txt`, das Original auf den Kopfhörern), nach etwa drei Sekunden startet der Song, du singst mit. Am Ende des Songs schließt sich das Spiel von selbst und das Tool prüft den Take sofort; es sagt, wenn du ihn wiederholen musst. Die Punkteanzeige im Spiel ist für den Take ohne Bedeutung. Das Spiel schreibt das trockene Mikrofonsignal mit; nicht pausieren, den Song nicht abbrechen und das Mikrofon nicht wechseln (solche Takes werden verworfen). Anderes Mikrofon: `--mic NAME`, mehr Vorlauf: `--lead SEKUNDEN`. Am Ende kommen vier Takes, die du **absichtlich schlecht** singst (falsche Töne, schief, zu früh oder zu spät).
   Ohne Fenster (nur Terminal): `usn-dsreci session --singer S1` statt `--gui`; pro Take Enter drücken, vier Klicks abwarten, zum Original singen. Das Terminal zeigt vor jedem Song dessen Text (Absätze mit Songzeit [m:ss]); alle Texte zum Lesen oder Ausdrucken: `usn-dsreci lyrics` schreibt `texte.txt`. Beide Wege schreiben in dieselbe Take-Liste und lassen sich mischen.
   Verworfene Takes (beide Wege) bleiben zum Anhören in `takes/S1/verworfen/`. Ein Verdacht auf Mitschwingen des Songs verwirft den Take nicht, er wird nur markiert und später genauer geprüft (die Prüfung schlägt auch bei sauberem, tonsicherem Singen an).
4. **Prüfen:** `with-corpus uv run --project tools usn-dsreci validate`
   Ergebnis `"ok": true` heißt: Format, Pegel, Einwilligung, Anzahl und kein Mitschwingen des Songs sind in Ordnung.

Songs mit DS-HO „ja“ sind Prüfmaterial: Ihre Takes dienen nur der Messung (SP-K6) und nie dem Abstimmen von Verfahren; das ist im Held-out-Ledger (`docs/evidence/ledger/held-out.jsonl`) festgehalten.

## Wo die Dateien bleiben

Alles liegt unter `$USN_WORK_DIR/ds-rec-i/` auf diesem Rechner: Takes (48 kHz, mono, trocken), `takes.json` (Einwilligung, Prüfsummen), Songliste, `game-cfg/` (private Spiel-Einstellungen für die Aufnahme; deine eigenen Highscores und Einstellungen bleiben unberührt). Nichts kommt ins Repository, nichts wird verschickt, nichts wird zum Training verwendet. Widerruf: Ordner `takes/<Kennung>/` löschen und dem Projekt Bescheid geben.
