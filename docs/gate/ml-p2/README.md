---
id: gate-ml-p2
title: Abnahme-Paket ML-P2 – was drin ist und wie die Sitzung abläuft
status: draft
date: 2026-12-12
traces: [WP-M3-15, VM-06, ML-E6, GOV-RG2, DR-REL-R1, OA-01..OA-10, OA-12, OA-19]
prefix: GPK-
---

<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Abnahme-Paket ML-P2

Du brauchst: den NUC mit Bazzite, deinen Controller, dein Karaoke-Mikrofon und etwa 1 bis 2 Stunden. Alles Technische ist vorbereitet; du installierst, startest, singst und füllst den Bogen aus.

## Was im Paket ist

| Datei / Ordner | Inhalt |
|---|---|
| `PACKAGE.txt` | Name des Artefakts, Commit, Prüfsumme des Spiels. Schreibe die Zeile „Commit" in den Bogen. |
| `SHA256SUMS` | Prüfsummen aller Dateien des Pakets |
| `game/` | das Spiel: `usn-nova.tar.xz`, `usn-nova.tar.xz.sha256`, `install.sh` (gebaut von der Automatik auf GitHub, nicht auf deinem Rechner) |
| `songs/` | Lieder zum Ausprobieren (siehe unten) |
| `LIZENZEN-LIEDER.md` | Urheber und Lizenzen dieser Lieder |
| `CHECKLIST.md` | der Abnahme-Bogen, ein Abschnitt je Punkt |
| `INSTALL.md` | ausführliche Installationsanleitung (englisch), falls etwas anders läuft als hier |

## Ablauf

1. **Entpacken und prüfen** (5 Minuten, im Desktop-Modus, Terminal öffnen):
   ```sh
   tar -xf gate-package-*.tar
   cd gate-package-*/
   sha256sum -c SHA256SUMS
   ```
   Jede Zeile muss `OK` zeigen. Sonst abbrechen und Bescheid geben.
2. **Installieren** (OA-01):
   ```sh
   cd game
   chmod +x install.sh
   ./install.sh usn-nova.tar.xz
   ```
   Es ist kein Passwort und kein Administrator nötig. Das Spiel liegt danach unter `~/.local/opt/ultrastar-nova/`.
3. **Im Spielmodus eintragen** (OA-02): Steam → Spiele → „Ein Nicht-Steam-Spiel zu meiner Bibliothek hinzufügen …", „UltraStar nova" anhaken, hinzufügen. Dann „Zum Spielmodus zurückkehren". Das Spiel steht unter „Nicht-Steam" und startet im Vollbild. Wird der Eintrag nicht angezeigt, Steam einmal neu starten.
4. **Songordner wählen**: Beim ersten Start fragt das Spiel nach dem Songordner. Wähle den Ordner `songs/` aus diesem Paket (am besten vorher an einen festen Ort kopieren, zum Beispiel `~/Musik/UltraStar`). Danach ab hier nur noch mit dem Controller (OA-03).
5. **Bogen ausfüllen**: Kopiere `CHECKLIST.md` nach `CHECKLIST-ausgefuellt.md` und gehe die Punkte der Reihe nach durch. Reihenfolge und Zeitbedarf:

   | Punkte | Was | ca. Minuten |
   |---|---|---|
   | OA-01, OA-02 | Installieren, im Spielmodus starten | 15 |
   | OA-03, OA-04 | Menüs per Controller, Lied suchen und starten | 15 |
   | OA-05, OA-06 | Mikrofon, Verzögerung messen | 15 |
   | OA-08, OA-09, OA-10 | Text im Takt, Wertung fair (mit zwei schlechten Runden), deutsche Oberfläche | 20 |
   | OA-07, OA-12 | drei ganze Lieder ohne Aussetzer, Bestenliste nach Neustart | 25 |
   | OA-19 (freiwillig) | Kalibrier-Befehl | 10 |

   Man kann die Punkte bei den Liedern zusammenfassen: Die drei ganzen Lieder von OA-07 dürfen zugleich OA-08 und OA-09 dienen.
6. **Zurückgeben**: Schicke `CHECKLIST-ausgefuellt.md` (und, falls vorhanden, Fotos oder Notizen) auf dem Weg zurück, auf dem du das Paket bekommen hast. Aus jeder Zeile „nicht bestanden" wird eine Aufgabe für die Entwicklung; du musst nichts weiter tun.

## Die Lieder

- **Testlied 1, 2, 3** (synthetisch): drei klassische Lieder mit Textdatei, je etwa 70 Sekunden, vom Testgenerator erzeugt. Die Melodie läuft als einfacher Ton mit, der Text besteht aus erfundenen Silben („la lu na …"), die Töne liegen zwischen C4 und A4. Sie genügen für alle Punkte des Bogens; für den Eindruck bei OA-07 bis OA-09 sind eigene Lieder besser.
- **Vier frei lizenzierte Lieder** (`FSS-02`, `04`, `05`, `06`; Urheber und Lizenz in `LIZENZEN-LIEDER.md`): reine Audiodateien ohne Textdatei. In dieser Version erscheinen sie in der Liste als „nicht vorbereitet" und lassen sich noch nicht singen, weil dem Spiel die Modelle zur Vorbereitung fehlen. Das ist **nicht** Teil dieser Abnahme; keine Zeile im Bogen hängt davon ab.
- **Eigene Lieder**: Lege ein klassisches UltraStar-Lied (Ordner mit `.txt` und Audiodatei) in den Songordner und lies die Liste im Spiel neu ein („Select" am Controller). Nur Lieder, die du selbst besitzt; sie bleiben auf deinem Gerät und gehen nicht ins Paket zurück.

## Wenn etwas hakt

Nicht lange suchen: Schreibe in „Notizen" des Punktes, was du gesehen hast, und mache mit dem nächsten weiter. Steht im Spiel eine Meldung, schreibe sie ab oder fotografiere den Bildschirm.
