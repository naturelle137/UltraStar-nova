---
id: src-08
title: CEO product-vision refinement of 2026-12-09 (song input from plain files, artifacts, library index, settings, highscores)
source: project owner (CEO) chat order of 2026-12-09, original German wording in §Original
date: 2026-12-09
language: en (condensed from de; §Original is authoritative for wording)
status: source  # do not edit; supersede only via a newer source or ADR
precedence: newest source; prevails over src-00..src-07 where it conflicts (docs/sources/README.md C-21..C-23)
---

# CEO product-vision refinement 2026-12-09

## Song input

| ID | Statement | Kind | Binding |
|---|---|---|---|
| PVR-01 | Goal restated: songs become playable from plain files. | intent | binding |
| PVR-02 | Simplest user level: drop a video file (mp4, avi or a similar video container) into the song folder; that alone is a song. | capability | binding |
| PVR-03 | The game extracts the audio track from the video: live during play if that works in real time, otherwise stored as an audio file at runtime when the song is played for the first time. | capability | binding |
| PVR-04 | The stored audio quality is chosen automatically to match the input: hi-fi capable where the input allows it, without inflating file size needlessly; stereo is preserved where possible. | requirement | binding |
| PVR-05 | A song is also playable with an audio file only, without video. | capability | binding |
| PVR-06 | Everything else follows as in the existing vision (vocal extraction, transcription, …; VIS-14..19). | derived | binding |

## Generated artifacts

| ID | Statement | Kind | Binding |
|---|---|---|---|
| PVR-10 | At runtime the game may create further files, e.g. an UltraStar .txt following the newest format standard (named by the CEO as "probably v1.1.0"), for compatibility. | capability | binding |
| PVR-11 | Vocal extraction and instrumental generation also serve the game itself: the song's vocal volume can be lowered and the players' singing volume raised during play. | capability | binding |
| PVR-12 | Instrumental and vocals are produced in real time at runtime where computationally sensible, otherwise stored as separate audio files. | requirement | binding |
| PVR-13 | Artifacts worth storing: video, audio track, instrumental track, vocal track, UltraStar .txt; if UltraStar 1.x lacks something the game needs, an own "UltraStar nova" text file as a new version of the specification. | capability | binding |

## Covers

| ID | Statement | Kind | Binding |
|---|---|---|---|
| PVR-20 | A way to obtain cover images is still to be found; example: the user stores credentials for usdb.animux.de and matching album covers are fetched from there. | open-direction | open |

## Library index and search

| ID | Statement | Kind | Binding |
|---|---|---|---|
| PVR-30 | Every song in the song folder, new or already played with generated artifacts, is registered in a search index (e.g. a database) with genre and other relevant data, for filtering. | capability | binding |
| PVR-31 | Example: an edition (e.g. a SingStar edition) is stored; filtering by "SingStar Anthems" lists the songs of that edition that are present. | capability | binding |
| PVR-32 | Example: choosing "metal" lists only metal songs. | capability | binding |
| PVR-33 | Example: mood/character terms such as "energetic", "powerful", "rebellious" work across genres. | capability | binding |

## Settings and highscores

| ID | Statement | Kind | Binding |
|---|---|---|---|
| PVR-40 | System settings are persistent and changeable both in the UI and by editing a configuration file; no binary format. | requirement | binding |
| PVR-41 | Highscores are persistent and written/read only by the game; an ordinary user cannot simply manipulate them in a text file. | requirement | binding |
| PVR-42 | The highscore protection need not be strong: with knowledge of the code they may stay readable and manipulable if that simplifies design and implementation. | constraint | binding |

## Offline and external sources

| ID | Statement | Kind | Binding |
|---|---|---|---|
| PVR-50 | External data sources such as usdb.animux.de stay completely optional. | constraint | binding |
| PVR-51 | The game is always playable without external accounts and offline. | constraint | binding |

## Online covers – CEO answer to OQ-31 (same session, 2026-12-09)

| ID | Statement | Kind | Binding |
|---|---|---|---|
| PVR-52 | The game may load covers and info from usdb.animux.de (opt-in, user-stored credentials). | decision | binding |
| PVR-53 | Loading must never hinder the game: no waiting at start (e.g. starting and then waiting 10 min is forbidden); the game is fully usable without covers; cover downloads run in the background without disturbing play. | requirement | binding |
| PVR-54 | A downloader outside the game is conceivable; recorded as an idea for later, not a requirement now. | idea | open |
| PVR-55 | Priority now: get to a playable game first; online covers are not urgent. | priority | binding |
| PVR-56 | The usdb.animux.de credentials are never stored in plaintext. | requirement | binding |

## Development order

| ID | Statement | Kind | Binding |
|---|---|---|---|
| PVR-60 | Development samples: copy a few songs (video and audio files) from the external drive so they can be written locally without changing the data on wd-extern. | task | binding |
| PVR-61 | Document in the project docs what is to be done later; implement now what is already implementable (subagents allowed). | task | binding |

## Original (de, verbatim)

> Ich möchte die Produktvision für us nova noch etwas verfeinern:
> Es ist ja das ziel, songs aus einfachen dateien in us nova spielbar zu machen.
> Falls so noch nicht als vision dokumentiert: Die einfachste ebene aus user sicht wäre, einfach ein mp4, avi oder eine ähnliche video datei abzulegen im song ordner. Us nova extrahiert daraus die sounddatei - wenn das in echtzeit geht live im spiel, ansonsten speichern der audio datei zur laufzeit bei erstem spielen eines songs. Es sollte eine zur eingabedatei passende audioqualität automatisch gewählt werden, die möglichst auch hifi tauglich ist, aber ohne unnötig die dateigrösse aufzublähen, stereo sollte möglichst beibehalten werden.
> Daraus ergibt sich dann alles weitere wie in der bisherigen vision, also stimmenextraktion etc. Zur spiellaufzeit können dann auch weitere dateien wie eine ultrastar textdatei angelegt werden (nach neustem standard, müsste v1.1.0 sein) für kompabilität. Die stimmenextraktion und die erzeugung eines instrumental (entweder immer in echtzeit zur laufzeit oder wenn rechenaufwändig, dann auch mit speicherung von audiodateien für instrumental und vocals als separate dateien) dient auch dazu im spiel später die gesangslautstärke im song reduzieren und die spielergesangslautstärke erhöhen zu können.
> Die artefakte können wie gesagt wenn vom rechenaufwand her sinnvoll immer in echtzeit erstellt werden, speicherung relevanter artefakte wie video, audiospur, instrumental audiospur, vocal audiospur, us textdatei (ggf eine us nova textdatei als neue version der spezifikation wenn der us textdatei nach spec 1.1.0 was fehlt).
> Für coverbilder muss noch eine möglichkeit gefunden werden (z.b. hinterlegen der zugangsdaten für https://usdb.animux.de und dann werden da passende albumcover gezogen).
> Die songs im songordner, egal ob neu oder schonmal gespielt mit generierten artefakten, sollten für einen suchindex inkl genre und anderen wichtigen relevanten daten registriert werden, z.b. in einer db, für filterfunktionen. Z.b. könnte sowas wie eine singstar edition hinterlegt werden und dann kann man nach singstar anthems filtern und bekommt die songs, die dazu vorhanden sind. Oder man wählt metal und bekommt nur metal musik oder begriffe wie energetisch, kraftvoll, rebellisch, die dann auch genreübergreifend funktionieren.
> Des weiteren sollten systemeinstellungen irgendwie persistent sein und sowohl über die ui als auch über bearbeitung einer konfigurationsdatei änderbar sein, also kein binäres format.
> Highscores sollten auch persistent gespeichert werden, aber so, dass man sie möglichst nicht in einer textdatei manipulieren kann, sondern sie nur vom spiel geschrieben und gelesen werden kann. Es muss nicht super sicher sein und mit dem wissen über den code darf es trotzdem auslesbar und manipulierbar sein, wenn es hilft bei design und implementierung, aber eben nicht für den ottonormaluser einfach manipulierbar.
>
> Für die entwicklung: kopiere ein paar songbeispiele (videodateien/audiodsteien) von der externen platte, dass du lokal dann auch schreiben kannst ohne die daten auf wdextern zu verändern.
>
> Songs sollen natürlich auch ohne video nur mit audiodatei spielbar sein.
>
> Externe datenquellen wie usdb animux bleiben natürlich komplett optional, das spiel soll immer auch ohne externe accounts und offline spielbar sein.
>
> Formuliere in die doku, was später gemacht werden sollte. Setze jetzt bereits um, was jetzt schon (ggf mithilfe von subagenten) umsetzbar ist.

Answer to OQ-31 (verbatim):

> bei spiel darf der laden, aber nicht so, dass das spiel dadurch behindert wird. Spiel starten und dann 10min warten müssen ist verboten, das spiel muss auch ohne cover möglich sein, coverdownloads müssen im hintergrund ohne spielstörung laufen. Ein downloader ausserhalb des piels ist denkbar, kann aber erstmal als idee für später aufgenommen werden, ist jetzt keine anforderung. Ich will erstmal zum spiel kommen jetzt.

Follow-up (verbatim):

> Speichere die usdb animux zugangsdaten dabei niemals im klartext!
