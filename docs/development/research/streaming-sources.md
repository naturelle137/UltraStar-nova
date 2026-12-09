---
id: streaming-sources
title: Spotify and YouTube as song sources (SR-Z1, SR-Z2; OQ-24)
status: draft
version: 0.1
date: 2026-12-09
depends_on: [strategic-roadmap, maturity-levels, video-playback, ADR-0028, ADR-0032]
traces: [VIS-25, VIS-26, VIS-29, VIS-43, VIS-52, FLD-37, FLD-38, ML-06, ML-C10, SR-Z1, SR-Z2, SR-DP13, SR-I23, OQ-24, R-37]
prefix: STS-
---

# Spotify and YouTube as song sources

## Executive summary (Deutsch)

CEO-Idee vom 2026-12-09: Spotify (inkl. Lossless) und YouTube als Song-Quelle. Das ist bereits Vision (VIS-25/26/29) und Perspektive SR-Z1/SR-Z2; die CEO-Entscheidung OQ-24 ist bis nach ML-P4 vertagt. Ergebnis dieser Recherche: Kein Weg führt das Audio eines Streams legal und ToS-konform in die US-nova-Vorbereitung. Spotify liefert Audio nur DRM-geschützt an die eigenen Apps und Connect-Geräte, und die Developer Policy verbietet das Synchronisieren von Aufnahmen mit Lyrics oder Video, also genau Karaoke. YouTube-Download bricht die YouTube-ToS und gilt nach Hamburger Rechtsprechung als Umgehung einer wirksamen technischen Schutzmaßnahme (§ 95a UrhG); ein Download-Werkzeug im verteilten Produkt wäre ein hohes Rechtsrisiko. Technisch am tragfähigsten ist STS-A („Begleitmodus“): Die Streaming-App spielt in voller Qualität, US nova liest nur die Wiedergabeposition und zeigt Noten aus einer separaten Notendatei an. Dafür braucht es die Rechtsklärung aus OQ-24. Sofort ohne Rechtsfrage nutzbar ist STS-D: Gekaufte DRM-freie Dateien (z. B. FLAC von Bandcamp, Qobuz oder 7digital) laufen schon heute über die Vorbereitung (ADR-0032), in Lossless-Qualität. Es wurde nichts implementiert: Kein Kandidat ist ohne CEO-Entscheidung und ohne großen Aufwand umsetzbar.

## Facts (checked 2026-12-09)

| ID | Fact | Source |
|---|---|---|
| STS-F1 | Spotify Developer Policy (effective 2025-05-15): do not synchronize sound recordings with visual media. Compliance tips list "syncing sound recordings accessed via the Spotify Platform with other recordings, lyrics, or video" as restricted. A karaoke view (lyrics/notes in time with a Spotify track) falls under it [DERIVED]. | https://developer.spotify.com/policy/, https://developer.spotify.com/compliance-tips |
| STS-F2 | Spotify Web API Development Mode since 2026-02 / 2026-03-09: Premium required, at most 5 authorised users per Client ID, reduced endpoint set; since 2026-07 up to 25 Client IDs per developer, quota pooled per developer. Extended quota only for organisations with established use cases (since 2025-05-15). | https://developer.spotify.com/blog/2026-02-06-update-on-developer-access-and-platform-security, https://developer.spotify.com/blog/2026-07-23-web-api-quota-updates, https://developer.spotify.com/documentation/web-api/concepts/quota-modes |
| STS-F3 | Spotify gives third parties playback control and position (Web API player endpoints, Web Playback SDK in a browser with DRM), never decoded audio. Audio-analysis/audio-features endpoints are not available to new apps (Web API change of 2024-11) [HYPOTHESIS: verify at SR-DP13]. | https://developer.spotify.com/documentation/web-api |
| STS-F4 | Spotify Lossless: Premium, up to 24 bit / 44.1 kHz FLAC, in Spotify apps and many named Connect devices; user reports say librespot and some third-party Connect endpoints still get Ogg Vorbis 320 kbit/s (unofficial). | https://newsroom.spotify.com/2025-09-10/lossless-listening-arrives-on-spotify-premium-with-a-richer-more-detailed-listening-experience/, https://community.spotify.com/t5/Desktop-Linux/Lossless-playback-on-third-party-Connect-devices/m-p/7202841 |
| STS-F5 | YouTube: LG Hamburg (310 O 316/21, 2023-03-31) held the "rolling cipher" an effective technical measure and the hoster of youtube-dl liable; OLG Hamburg upheld it (5 U 54/23, 2024-11, date from secondary sources). Downloading also contradicts the YouTube Terms of Service. | https://www.lto.de/recht/hintergruende/h/urheberrecht-youtube-musik-videos-download-haftung-uberspace-youtube-dl, https://heise.de/-10181247 |
| STS-F6 | Product constraint: the game opens no network socket (product/tests `test_headless.py`, platform/network source scans); preparation is a separate local process (ADR-0028, ADR-0032); the Rust audio clock is master. Any online source therefore changes a product invariant and needs an ADR. | product/README.md |

## Integration options

| ID | Option | How it works | Quality / effort | Legal and policy blockers |
|---|---|---|---|---|
| STS-A | Companion mode (stream plays, US nova follows) | Spotify app/Connect device or a YouTube player plays the song; US nova polls the playback position (Spotify Web API, YouTube IFrame `getCurrentTime`), runs its clock as a slave of that position, shows notes/lyrics from a note file and scores the microphone. Audio never passes through US nova, so Spotify Lossless keeps full quality. Notes: classic `.txt` from a user library matched by artist/title/ISRC, or the user's own prepared song. | Position from the Web API is coarse (network latency, polling); needs offset estimation, e.g. microphone cross-correlation against the prepared song or a tap calibration, plus drift correction. Recordings differ (remaster, radio edit), so `#GAP` mismatches. New external-clock mode in `usn-core` against ADR-0028 (Rust clock master); network access against STS-F6. Large. | Spotify: sync clause STS-F1 (blocking), 5-user dev mode STS-F2 (each household would register its own Client ID). YouTube: embedded player ToS (no overlay/modification of the player). Note files of commercial songs: community `.txt` provenance (R-07, ADR-0006). |
| STS-B | Lyrics-only light mode | Same as STS-A, but synced lyrics only (LRC from a lyrics service), score = singing activity and steadiness without reference notes. | Low value for a scoring game (no pitch target); medium effort. | As STS-A plus lyrics licence of the lyrics service. |
| STS-C | Loopback analysis | During a first listen, capture the system output monitor (PipeWire), run the existing preparation (separate → pitch → assemble) and store only the derived note file, never the audio; later play in STS-A. | Technically the closest to the existing pipeline (ADR-0032 accepts any decoded audio). Medium effort plus STS-A. | Recording a stream breaks Spotify and YouTube ToS; whether a derived note file is lawful private use is unresolved (VIS-43). CEO/legal (GOV-DR4). |
| STS-D | DRM-free purchases (local-first) | User buys a lossless download (Bandcamp, Qobuz, 7digital, HDtracks) and drops it into the song folder; preparation does the rest. | Works today for FLAC/MP3/M4A-AAC/WAV (product/README.md §Song audio); 24 bit / up to 192 kHz FLAC is decoded. Zero product effort. | None beyond existing corpus rules (ADR-0006). |
| STS-E | Downloader integration (yt-dlp, Spotify rippers) | The product or a helper fetches stream audio and hands it to preparation. | Small technical effort. | Excluded as a reversible default: circumvention per STS-F5 (YouTube) and DRM circumvention (Spotify, § 95a UrhG); distributing such a helper in the AGPL product exposes the project (R-37). |
| STS-F | Licensed catalogue | Partnership with a karaoke/stem licensor or a lyrics/sync licence. | Best legal footing; business effort. | Money and external contracts: CEO. |

## Recommendation

STS-R1 [PROPOSAL]: Keep OQ-24's default (defer to SR-DP13, no standing effort). Point users to STS-D now; it already gives lossless sing-along quality.

STS-R2 [PROPOSAL]: No downloader (STS-E) in the product or its tooling; changing this needs a CEO decision under GOV-DR4 (R-37).

STS-R3 [PROPOSAL]: At SR-DP13 evaluate STS-A first (YouTube embedded player and Spotify Connect as two variants), with a written clarification from Spotify developer support on STS-F1 for non-commercial private use, and a legal opinion on STS-C. Without a positive answer STS-A stays YouTube-only or is dropped.

STS-R4 [PROPOSAL]: Architecture must not block STS-A (ML-06): keep the clock behind an interface that a later external-position source could drive; keep preparation input as decoded PCM (already true, ADR-0032). No work is scheduled for this now.

## Not done

The CEO's example video (YouTube, 2026-12-09) was not downloaded or processed: the session's tool policy refused the download, and STS-F5 makes it a legal question rather than a technical one.
