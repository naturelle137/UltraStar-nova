---
id: free-songs-shortlist
title: Freely licensed vocal songs, multitrack and singing-dataset findings (WP-M1-29; OQ-16)
status: draft
version: 0.1
date: 2026-11-30
depends_on: [technology-candidates, development-roadmap, metrics, ADR-0006, ADR-0023]
traces: [DR-N09, DR-N31, DR-DS01, DR-DS02, DR-DS03, DR-DX06, OQ-16, R-13, R-14, DS-REC-I]
prefix: FSS-
---

# Free vocal songs and dataset findings

Admission follows docs/legal/third-party.md (register scope c) before any use beyond reading metadata; FSS-02, 04, 05, 06 have register rows and are pinned in tools/fixtures/free-songs.yaml. Media are never committed; they are fetched by URL + SHA-256 into a cache at test time (DR-DX06). All rows [PROPOSAL] except where a primary source is named. Checked 2026-11-30.

Method. Wikimedia Commons file metadata via the MediaWiki API (licence, author, description, SHA-1); each file downloaded into a fresh directory outside the repository (untrusted data, never executed), SHA-1 compared with the Commons value (all 7 matched), SHA-256 computed; ccMixter metadata via its public query API. Lyric texts and audio were not copied into the repository.

## FSS-01 Songs with SHA-256 (DR-DS02; >= 5 required)

Columns: lead vocal as credited on the source page; accompaniment presence was not auditioned (no listening step in this job): confirm at admission. Lyrics: only credited, text not retrieved: B-CAL v0 needs audio only, DS-FIX with lyrics needs a lyrics check at admission.

| ID | Title (author; vocal) | Licence (source page) | URL (file page) | Size B / duration | SHA-256 |
|---|---|---|---|---|---|
| FSS-01 | The Winter Sky, English version (OST of Enderal, SureAI; music and lyrics Nicolas Lietzau, Frank Bartholomai; vocals Lara Trautmann) | CC BY 3.0 | https://commons.wikimedia.org/wiki/File:Enderal_OST_-_The_Winter_Sky_(feat._Lara_Trautmann).flac | 33 176 629 / 329.8 s (FLAC 24 bit 48 kHz) | 33af1a5a0b26c13c9db9cdfe718cf287a439771917deae15e1e58d6586bae92a |
| FSS-02 | Aaja Yo Andhyarole, female version (lyrics Suman Pokhrel; music Bednidhi Poudel; vocal Samjhana Rai) | CC BY-SA 4.0 | https://commons.wikimedia.org/wiki/File:Aaja_Yo_Andhyarole_Female.ogg | 3 237 331 / 278.6 s | 5cf7301baa2a8d3e313955def8a74f822cdb3feddf6aa9f8cfe014863b1259ca |
| FSS-03 | Aaja Yo Andhyarole, male version (same song; music and vocal Bednidhi Poudel) | CC BY 3.0 | https://commons.wikimedia.org/wiki/File:Aaja_Yo_Andhyarole_Male.ogg | 3 216 353 / 278.6 s | eb1c860b1de6eb5a4544783bb1012a69179a22770e493a403ce7e941e1370ca8 |
| FSS-04 | Dubera Yo Sansaar Talaaumaa (lyrics Suman Pokhrel; music and vocal Bednidhi Poudel) | CC BY-SA 4.0 | https://commons.wikimedia.org/wiki/File:Dubera_Yo_Sansaar_Talaaumaa.ogg | 3 313 789 / 293.7 s | 563d3ac650f3b49d72d039f1cb2bf8c348ad0457f3f16705e1d864722bee6ff2 |
| FSS-05 | Pagliyera Pokhiun Jhain (lyrics Suman Pokhrel; music and vocal Bednidhi Poudel) | CC BY-SA 4.0 | https://commons.wikimedia.org/wiki/File:Pagliyera_Pokhiun_Jhain.ogg | 3 404 025 / 279.1 s | 424c36d386987c10107f9c2163e2b11ba87f92702c8133285da365e848758d49 |
| FSS-06 | Raatabhari Royen Ma Ta (lyrics Suman Pokhrel; music Ramkumar Rajdhami; vocal Manoj Magar) | CC BY-SA 4.0 | https://commons.wikimedia.org/wiki/File:Raatabhari_Royen_Ma_Ta.ogg | 4 752 898 / 362.5 s | 47b6b6b301cbc8f360dbec4f7442a136db8f82f114ed2f9aac8392f3b9a8f9f0 |
| FSS-07 | Satte Hola Unisanga (lyrics Suman Pokhrel; music Bednidhi Poudel; vocal Sheela Rai) | CC BY-SA 3.0 | https://commons.wikimedia.org/wiki/File:Satte_Hola_Unisanga.ogg | 4 109 510 / 337.7 s | eecce44b21ae7f9c86c9f6c93a64c1de80a23fcc77b114f1dbf8becab927a02c |

Result: 6 distinct songs (FSS-02/03 are one song), 7 files, all with SHA-256. Acceptance (>= 5 songs; >= 3 suitable for B-CAL v0): met on licence and hash; suitability of accompaniment is an admission check.

Attribution (CC BY / BY-SA): title, author as in the table, licence name + version, link to the file page, indication of changes. SA items: derivatives (e.g. stems) under the same licence; no derivative leaves the cache.

Licence points for the register row:
- CC BY 3.0 and CC BY-SA 3.0 (FSS-01, FSS-03, FSS-07) are not named in third-party.md item 2 (lists 4.0); GOV-DR4 check against the FSF list or prefer the 4.0 items. Until decided, B-CAL v0 uses FSS-02, 04, 05, 06 only.
- Licence evidence is the Commons file page and its SHA-1; the licensors were not contacted. FSS-01: the uploader asserts CC BY 3.0 for a game soundtrack; the licensor's own statement was not read. Nepali items credit archive.org items as source (https://archive.org/details/AajaYoAndhyarole_female and siblings), not re-read.
- Rejected after reading: "Singin' in the Rain.mp3" (Commons, CC BY 4.0 vocal performance): the performer's licence does not cover the 1929 composition, and its status in the EU was not established. AI-generated songs on Commons (Suno/AI labelled) were skipped: licence value unclear.

## FSS-02b ccMixter candidates without SHA-256 (download blocked)

ccMixter metadata (public query API) lists these uploads; the content URLs answered HTTP 403 with a 10-byte body to this client on 2026-11-30 for every file (robots.txt disallows only /Media/ etc.). The block was not circumvented; no SHA-256 exists. Hashes given are ccMixter's own file SHA-1 (base32) from the API, interim integrity data only.

| ID | Upload (author) | Licence | Page | Lyrics on page | ccMixter SHA-1 (base32) |
|---|---|---|---|---|---|
| FSS-C1 | Sehnsucht nach den Sternen (Chomolungmas_Kleid; lyrics H. Pfeifer, T. Grüttmüller; German; full song + karaoke version + stanza snippets) | CC0 | https://ccmixter.org/files/Chomolungmas_Kleid/31717 | credited, text on separate page not read | full WXWLIIWY7J74FEN6QVQ7DPGDA2WLCVA6; karaoke TOEBIDTWSGMUPDHAO5YKDC3NQG7DSDOO |
| FSS-C2 | Numbers (mindmapthat; female vocal, guitalele, bass; vocal stem in zip) | CC BY 3.0 | https://ccmixter.org/files/mindmapthat/61233 | yes, in description | not captured |
| FSS-C3 | Springtime For Trump And Theresa May (andrewwainwright; rough, a cappella file available) | CC0 | https://ccmixter.org/files/andrewwainwright/55599 | yes, in description | not captured |
| FSS-C4 | Scintillating Love (JeffSpeed68; vocals "Asiansaints") | CC0 | https://ccmixter.org/files/JeffSpeed68/55278 | no | mp3 54SDSSADXK6TMIZ3YHPDPCY6NZV2NBGV |
| FSS-C5 | Homesick Nights (Briareus; female vocal) | CC0 | https://ccmixter.org/files/Briareus/60465 | no | mp3 2AL2CWQIDXEO6D3LPFG735BAEN3JAKHX |
| FSS-C6 | Missing Person (JeffSpeed68; female vocal, swing ballad) | CC0 | https://ccmixter.org/files/JeffSpeed68/55917 | no | mp3 OGNA3UWZNENJBTRUGVPGMEAHS7XTAPQM |

Remixes on ccMixter may contain samples of other uploads; the sample lineage was not machine-checked (the sources query returned no rows). A browser-side download by the owner or an alternative mirror is needed to obtain SHA-256; FSS-C1 is the most valuable (CC0, lyrics, karaoke pair, German). Until then FSS-C1..C6 are not usable.

## FSS-03 DS-MT multitrack findings (DR-DS01; optional, R-14)

| Dataset | Terms (primary) | Class | Note |
|---|---|---|---|
| MUSDB18 / MUSDB18-HQ | Zenodo 1117372: licence "other-NC" | eval-only (ADR-0023) | 150 tracks (record description); stems for SP-K1 |
| MoisesDB | moises-ai/moises-db README: cc-by-nc-sa-4.0 (the Zenodo record 10265363 carries only the paper, CC BY 4.0) | eval-only | 240 tracks, 45 artists (paper abstract) |
| MedleyDB 2.0 | Zenodo 1715175: restricted access; terms not read | unverified | the small "MedleyDB Sample" record 1438309 is CC BY-SA 4.0 (Zenodo licence field) |
| ccMixter a cappella/stem uploads | per upload, CC BY / BY-SA / CC0 | admissible per item, register row | FSS-C1, FSS-C2, FSS-C3 offer vocal-only or karaoke counterparts: a small admissible DS-MT surrogate once hashed |

## FSS-04 Singing datasets and OQ-16 (DR-DS03, DS-REC-I)

Requirement (metrics.md DS-REC-I, VM-07): independent vocal performances of songs that (a) have classic song data (DS-HO / UltraStar .txt), (b) have an original mix to auto-prepare, with (c) >= 2 takes per singer-song, >= 1 singer (prefer >= 3), >= 4 deliberately poor takes, >= 20 solo songs.

| Dataset | Terms found | (a) classic data | (b) original mix | (c) takes per singer-song | Verdict |
|---|---|---|---|---|---|
| vocadito (Zenodo 5578807) | CC BY 4.0 | no | no (solo vocals only) | 1 (40 excerpts, 7 languages) | no fit |
| VocalSet (Zenodo 1492453) | CC BY 4.0 | no | no (a cappella) | technique exercises, 20 singers | no fit |
| SingStyle111 (paper record Zenodo 10265401) | data terms not verified: the Zenodo record is the CC BY 4.0 paper | no | no (dry vocal tracks) | 80 of 111 songs have >= 2 styles by the same singer (styles, not repeat takes) | no fit; terms open |
| NUS-48E (Zenodo 19595152) | record says CC BY 4.0; creator "None", no description; provenance unverified | not checked | no mix known | not checked | unverified |
| MIR-1K (Zenodo 3532216) | restricted access, no licence field | no | accompaniment clips only | 1000 clips for separation | eval-only if reachable; no fit |
| Choral Singing Dataset (Zenodo 2649950), ESMUC Choir Dataset (5848990) | CC BY-NC 4.0 | no | no | choir parts | eval-only; no fit (not solo) |
| DALI (Zenodo 3576083) | restricted access | lyric/note annotations, not UltraStar data | audio via external links | 1 | no fit |
| MUSDB18 / MoisesDB / MedleyDB | see FSS-03 | no | yes (full mix + vocal stem) | 1 studio take | no fit as independent takes |

Finding (explicit negative, OQ-16): no checked dataset combines classic song data, an original mix and >= 2 takes per singer-song; vocal-only sets cannot be auto-prepared, mix-bearing sets hold one studio take per song. This is the trigger for the GOV-HQ4 condition: the owner records the VM-07 takes (about 3 h for 40 takes), volunteers may add; singing datasets (vocadito, VocalSet) stay usable as supplements for live-pitch checks only (R-35). The owner package per VM-07 (DR-N31: song list, steps, recording tool, consent text): [gate/ds-rec-i](../../gate/ds-rec-i/README.md), tool `usn-dsreci` (WP-M4-01).

Limits of the finding: the owner's corpus (USN_CORPUS_DIR) was not read, so title overlap with any dataset was not tested; the search is bounded by the timebox and did not cover DAMP/Smule, OpenSinger, M4Singer, Opencpop or the Children's Song Dataset (no primary source read).
