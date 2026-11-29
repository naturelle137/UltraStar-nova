---
id: src-04
title: Strategic development fields
source: docs/sources/2026-11-projektvision-und-strategie.pdf
source_chapter: 4
source_pages: 12-18
source_label: "KAPITEL 04 / EMPFOHLENE STRATEGISCHE GLIEDERUNG"
language: en (translated from de)
status: source  # do not edit; supersede only via ADR
---

## Starting point and result of the review ("Ausgangspunkt und Ergebnis der Prüfung")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| FLD-01 | The review is based on vision and mission, the previous working analysis ("Arbeitsanalyse") and the target systems ("Zielsysteme"). | provenance | analysis | p12 |
| FLD-02 | The working analysis covers automatic song preparation, the game system and technical accessibility well. | rationale | analysis | p12 |
| FLD-03 | Music access, song library and spontaneous song selection are underrepresented in the working analysis. | rationale | analysis | p12 |
| FLD-04 | Explicitly named capabilities such as lyrics recognition, videos and lawfully usable online sources are missing from the working analysis. | rationale | analysis | p12 |
| FLD-05 | Recommendation: four strategic development fields with a content-based rather than purely technical separation logic. | recommendation | recommendation | p12 |
| FLD-06 | The previous analysis had three overarching goal complexes ("Zielkomplexe"), but no conclusively defined four fields. | provenance | historical | p12 |
| FLD-07 | F1 = field 01 "Karaoke- und Spielerlebnis" = Karaoke and player experience. Guiding question: What do the players experience? | field | recommendation | p12 |
| FLD-08 | F2 = field 02 "Musikzugang und Songbibliothek" = Music access and song library. Guiding question: How does music become findable and usable? | field | recommendation | p12 |
| FLD-09 | F3 = field 03 "Automatische Songaufbereitung" = Automatic song preparation. Guiding question: How does music become technically playable? | field | recommendation | p12 |
| FLD-10 | F4 = field 04 "Technische Zugänglichkeit" = Technical accessibility. Guiding question: Where and under which conditions does the game work? | field | recommendation | p12 |
| FLD-11 | Overarching guardrails ("Übergreifende Leitplanken") spanning all four fields: freedom and open source; local processing; lawful music use; technology openness; evolutionary development; resource realism. | field-scope | recommendation | p12 |
| FLD-12 | The four fields denote different development subjects. | rationale | recommendation | p12 |
| FLD-13 | The four fields do not form four isolated sub-projects. | delimitation | recommendation | p12 |
| FLD-14 | The four fields do not form four equal-ranking end goals. | delimitation | recommendation | p12 |

## Content design – Field 1 – Karaoke and player experience ("Inhaltliche Ausgestaltung – Feld 1 – Karaoke- und Spielerlebnis")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| FLD-15 | F1 strategic subject: the actual karaoke game and the experience of its users. | field-scope | recommendation | p12 |
| FLD-16 | F1 includes: shared singing and musical competition. | field-scope | recommendation | p12 |
| FLD-17 | F1 includes: pitch and timing scoring, points and highscores. | field-scope | recommendation | p12 |
| FLD-18 | F1 includes: personal bests and competition with others. | field-scope | recommendation | p12 |
| FLD-19 | F1 includes: proven game concepts and possible new scoring methods. | field-scope | recommendation | p12 |
| FLD-20 | F1 includes: new game modes and forms of musical interaction. | field-scope | recommendation | p12 |
| FLD-21 | F1 includes: presentation of the song, lyrics display and game-related user guidance. | field-scope | recommendation | p12 |
| FLD-22 | F1 includes: the intended spontaneous, uncomplicated gameplay flow. | field-scope | recommendation | p12 |
| FLD-23 | The last two F1 items (song presentation/lyrics display/user guidance; spontaneous gameplay flow) are functional assignments from the vision, not already specified UX or rendering concepts. | not-specified | not-specified | p12 |
| FLD-24 | F1 delimitation: F1 is responsible for how the game handles information about music, lyrics and vocal performance. | delimitation | recommendation | p12 |
| FLD-25 | F1 delimitation: F1 is not primarily responsible for the AI methods by which this information is obtained. | delimitation | recommendation | p12 |
| FLD-26 | Example: how well a vocal performance is scored belongs to F1. | delimitation | recommendation | p13 |
| FLD-27 | Example: how the reference melody is extracted from the original song belongs to F3. | delimitation | recommendation | p13 |
| FLD-28 | F1 is an independent strategic field because a technically perfectly analysed song does not yet make a good karaoke game. | rationale | recommendation | p13 |

## Content design – Field 2 – Music access and song library ("Feld 2 – Musikzugang und Songbibliothek")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| FLD-29 | F2 strategic subject: the path from an existing or available music source to the selection of a song in the game. | field-scope | recommendation | p13 |
| FLD-30 | In the vision, F2 is formulated considerably more comprehensively than as simple file management. | rationale | recommendation | p13 |
| FLD-31 | F2 includes: import and use of local music files. | field-scope | recommendation | p13 |
| FLD-32 | F2 includes: the own music collection as karaoke library. | field-scope | recommendation | p13 |
| FLD-33 | F2 includes: organization by artists, genres, languages and decades. | field-scope | recommendation | p13 |
| FLD-34 | F2 includes: freely definable collections. | field-scope | recommendation | p13 |
| FLD-35 | F2 includes: convenient search, also in large music collections. | field-scope | recommendation | p13 |
| FLD-36 | F2 includes: spontaneous song selection and compilation of game (singing) evenings. | field-scope | recommendation | p13 |
| FLD-37 | F2 includes: prospective ("perspektivisch") use of music videos. | field-scope | recommendation | p13 |
| FLD-38 | F2 includes: in the long term, support of lawfully usable online sources. | field-scope | recommendation | p13 |
| FLD-39 | The music source and its availability are to be distinguished from its automatic musical analysis. | delimitation | recommendation | p13 |
| FLD-40 | F2 delimitation: F2 makes music accessible, manageable and selectable. | delimitation | recommendation | p13 |
| FLD-41 | F2 delimitation: F3 generates from it the information and audio accompaniment that the game needs. | delimitation | recommendation | p13 |
| FLD-42 | The F2/F3 separation is sensible because music management, source integration and operating concepts can develop independently, even if automatic preparation initially works only partially. | rationale | recommendation | p13 |
| FLD-43 | It would be artificial to create separate strategic fields each for local files, videos and streaming. | delimitation | recommendation | p13 |
| FLD-44 | Local files, videos and streaming are variants of the same overarching problem. | rationale | recommendation | p13 |

## Content design – Field 3 – Automatic song preparation and musical analysis ("Feld 3 – Automatische Songaufbereitung und musikalische Analyse")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| FLD-45 | F3 strategic subject: the technical transformation of any suitable music source into playable karaoke material. | field-scope | recommendation | p13 |
| FLD-46 | F3 is the central technological innovation area. | field-scope | recommendation | p13 |
| FLD-47 | F3 comprises: vocal separation and generation of the instrumental accompaniment. | field-scope | recommendation | p13 |
| FLD-48 | F3 comprises: recognition of melody and pitches. | field-scope | recommendation | p13 |
| FLD-49 | F3 comprises: recognition of musical time structures and rhythm. | field-scope | recommendation | p13 |
| FLD-50 | F3 comprises: lyrics recognition and temporal alignment. | field-scope | recommendation | p13 |
| FLD-51 | F3 comprises: generation of the required song and scoring information. | field-scope | recommendation | p13 |
| FLD-52 | F3 comprises: automatic processing before playing. | field-scope | recommendation | p13 |
| FLD-53 | F3 comprises: processing during play with a short lead time ("mit kurzem Vorlauf"). | field-scope | recommendation | p13 |
| FLD-54 | F3 comprises: in the long term, the most complete possible immediate analysis. | field-scope | recommendation | p13 |
| FLD-55 | Decisive: offline processing and real-time processing are not two different strategic development fields. | delimitation | recommendation | p13 |
| FLD-56 | Offline and real-time processing both serve the same goal: making music playable without manual song preparation. | rationale | recommendation | p13 |
| FLD-57 | Vocal separation, pitch recognition and lyrics synchronization are also not independent strategic fields. | delimitation | recommendation | p14 |
| FLD-58 | Vocal separation, pitch recognition and lyrics synchronization are tightly coupled technical sub-problems whose results are needed together. | rationale | recommendation | p14 |
| FLD-59 | F3 may later well require several technical Hoshin Kanri matrices or development programmes. | consequence | recommendation | p14 |
| FLD-60 | That (F3 needing several matrices/programmes) does not automatically justify a split at the top strategic level. | consequence | recommendation | p14 |

## Content design – Field 4 – Technical accessibility and operability ("Feld 4 – Technische Zugänglichkeit und Betriebsfähigkeit")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| FLD-61 | F4 strategic subject: making the karaoke system actually usable on the intended platforms and hardware classes. | field-scope | recommendation | p14 |
| FLD-62 | F4 includes: Linux-first, with later support for Windows, macOS, mobile and Raspberry Pi according to the project priorities. | field-scope | recommendation | p14 |
| FLD-63 | F4 includes: functioning on affordable, compact hardware. | field-scope | recommendation | p14 |
| FLD-64 | F4 includes: local AI execution and suitable hardware acceleration. | field-scope | recommendation | p14 |
| FLD-65 | F4 includes: resource and memory efficiency ("Speichereffizienz"). | field-scope | recommendation | p14 |
| FLD-66 | F4 includes: execution under Linux, including Gamescope on the first reference system. | field-scope | recommendation | p14 |
| FLD-67 | F4 includes: audio input and output and the latency required for the player experience. | field-scope | recommendation | p14 |
| FLD-68 | F4 includes: an architecture that permits different hardware capabilities and operating modes. | field-scope | recommendation | p14 |
| FLD-69 | F4 includes: technical portability and further developability. | field-scope | recommendation | p14 |
| FLD-70 | In F4 a distinction must be made between product requirement and means of implementation. | delimitation | recommendation | p14 |
| FLD-71 | An architecture, a toolchain or a specific AI runtime are not the strategic purpose of F4. | delimitation | recommendation | p14 |
| FLD-72 | Architecture, toolchain and AI runtime are means to achieve platform capability, resource efficiency and reliable operation. | rationale | recommendation | p14 |
| FLD-73 | The two documented computers have different roles: the powerful development computer serves, among other things, experiments. | field-scope | recommendation | p14 |
| FLD-74 | The weaker NUC is the first relevant optimization and practical test system. | field-scope | recommendation | p14 |

## Overlaps and dependencies ("Überschneidungen und Abhängigkeiten")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| FLD-75 | A complete separation of the four fields is neither possible nor desirable. | rationale | recommendation | p14 |
| FLD-76 | In particular, the central product vision runs through all four fields. | rationale | recommendation | p14 |
| FLD-77 | Central impact chain ("Zentrale Wirkungskette"), step 1: F2 Music access – find and select a song and provide it as source. | interface | recommendation | p15 |
| FLD-78 | Central impact chain, step 2: F3 Song preparation – unlock accompaniment, melody, lyrics and timing. | interface | recommendation | p15 |
| FLD-79 | Central impact chain, step 3: F1 Player experience – singing, scoring, playing together. | interface | recommendation | p15 |
| FLD-80 | Central impact chain, end: intended user effect ("Angestrebte Nutzerwirkung"): "Ein Song. Ein Mikrofon. Los geht's." = "One song. One microphone. Let's go." | consequence | recommendation | p15 |
| FLD-81 | Central impact chain: F4 Technical accessibility enables and limits the implementation of all three fields (F1, F2, F3) on the target systems. | interface | recommendation | p15 |
| FLD-82 | The impact chain is a logical impact structure, not a mandatory temporal development order. | meta | recommendation | p15 |
| FLD-83 | The most important interfaces should remain recognizable already at the strategic level. | recommendation | recommendation | p15 |
| FLD-84 | Interface F1 ↔ F3; shared topic: vocal scoring ("Gesangsbewertung"). | interface | recommendation | p15 |
| FLD-85 | Strategic clarification (F1 ↔ F3): Which reference data and what accuracy does a playable scoring system need? | open-question | open | p15 |
| FLD-86 | Interface F2 ↔ F3; shared topic: song processing ("Songverarbeitung"). | interface | recommendation | p15 |
| FLD-87 | Strategic clarification (F2 ↔ F3): When is a source ready to play, and what happens if analysis data are missing? | open-question | open | p15 |
| FLD-88 | Interface F1 ↔ F2; shared topic: song selection ("Songauswahl"). | interface | recommendation | p15 |
| FLD-89 | Strategic clarification (F1 ↔ F2): How does an extensive collection turn into a spontaneous, simple gameplay flow? | open-question | open | p15 |
| FLD-90 | Interface F3 ↔ F4; shared topic: AI inference ("KI-Inferenz"). | interface | recommendation | p15 |
| FLD-91 | Strategic clarification (F3 ↔ F4): Which analysis methods are possible offline or live on which hardware class? | open-question | open | p15 |
| FLD-92 | Interface F1 ↔ F4; shared topic: playback and input ("Wiedergabe und Eingabe"). | interface | recommendation | p15 |
| FLD-93 | Strategic clarification (F1 ↔ F4): Which temporal and technical properties are required for a good game feel? | open-question | open | p15 |
| FLD-94 | Interface F2 ↔ F4; shared topic: sources and formats ("Quellen und Formate"). | interface | recommendation | p15 |
| FLD-95 | Strategic clarification (F2 ↔ F4): Which media and access paths can be supported on which platforms? | open-question | open | p15 |
| FLD-96 | The interface between F1 and F3 is especially important. | interface | recommendation | p15 |
| FLD-97 | Musical analysis must not be optimized exclusively for isolated AI metrics; decisive is whether the result is usable for the concrete karaoke scoring and display. | interface | recommendation | p15 |
| FLD-98 | Conversely, game development must not tacitly presuppose reference data that automatic analysis may not be able to deliver reliably. | interface | recommendation | p15 |

## Which topics should not become their own strategic development fields? ("Welche Themen sollten keine eigenen strategischen Entwicklungsfelder werden?")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| FLD-99 | The originally named categories technology ("Technik"), feeling, technology ("Technologie"), toolchain, UX, ethics, developer experience and culture are relevant. | rationale | recommendation | p16 |
| FLD-100 | These categories lie on different logical levels. | rationale | recommendation | p16 |
| FLD-101 | Not a field – "Technik / Technologie": too general as a strategic field; technical capabilities are distributed across several fields. | delimitation | recommendation | p16 |
| FLD-102 | Not a field – "Toolchain und DX": development enabler and means of implementation, especially in view of the solo project. | delimitation | recommendation | p16 |
| FLD-103 | Not a field – UX: cross-cutting discipline with particular significance in F1 and F2. | delimitation | recommendation | p16 |
| FLD-104 | Not a field – Feeling: qualitative target notion of the player experience, not a delimitable development subject. | delimitation | recommendation | p16 |
| FLD-105 | Not a field – "Ethik und Rechte" (ethics and rights): guardrails for all fields, especially music sources, AI and openness. | delimitation | recommendation | p16 |
| FLD-106 | Not a field – "Karaokekultur" (karaoke culture): content reference point of the vision, but so far not an independently formulated development goal. | delimitation | recommendation | p16 |
| FLD-107 | Not a field – software architecture: overarching technical enablement, not an end in itself. | delimitation | recommendation | p16 |
| FLD-108 | Not a field – open source and free software: binding project character and cross-cutting principle, not merely a single feature. | delimitation | recommendation | p16 |
| FLD-109 | Two aspects deserve special attention: open source and culture. | meta | recommendation | p16 |
| FLD-110 | Open source: the freedom of the software is a fundamental component of the mission. | rationale | recommendation | p16 |
| FLD-111 | Open source: assigning it only to F4 ("Technische Zugänglichkeit") would restrict its scope too strongly. | delimitation | recommendation | p16 |
| FLD-112 | Open source: licenses, dependencies, AI models, data and development processes must take this guardrail into account. | consequence | recommendation | p16 |
| FLD-113 | Open source: it does not follow from this that all organizational individual measures are already fixed. | not-specified | not-specified | p16 |
| FLD-114 | Culture: vision and mission refer to classic karaoke, shared music and playful competition. | rationale | recommendation | p16 |
| FLD-115 | Culture: from this there currently results no explicit goal to preserve historical karaoke forms, to research cultural differences or to build an own community culture. | not-specified | not-specified | p16 |
| FLD-116 | Culture: such undertakings would be additional strategic decisions and must not be automatically read into vision/mission. | delimitation | recommendation | p16 |

## Review of the four-field structure ("Prüfung der Vier-Felder-Struktur")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| FLD-117 | Whether four fields are sensible should not depend solely on the number of contained requirements. | rationale | recommendation | p16 |
| FLD-118 | Decisive is whether the fields each have an independent strategic subject and whether different goals, measures and success evidence can be derived. | rationale | recommendation | p16 |
| FLD-119 | Criterion "independent development subject": all four fields fulfil this. | rationale | recommendation | p16 |
| FLD-120 | Criterion "derivable from vision and mission": yes, without inventing additional impact goals. | rationale | recommendation | p16 |
| FLD-121 | Criterion "different success criteria possible": yes; e.g. playability, source access, analysis quality and operation on target hardware. | rationale | recommendation | p16 |
| FLD-122 | Criterion "content overlaps manageable": yes, provided interfaces are explicitly taken into account. | rationale | recommendation | p17 |
| FLD-123 | Criterion "comparable strategic abstraction level": predominantly, with F4 as the more strongly enabling field. | rationale | recommendation | p17 |
| FLD-124 | Criterion "suitable for separate Hoshin Kanri considerations": in principle yes, but not necessarily a complete matrix each. | rationale | recommendation | p17 |

## Why not three fields? ("Warum nicht drei Felder?")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| FLD-125 | Three fields would suggest subordinating music access and song library either to the player experience (F1) or to song preparation (F3). | rationale | recommendation | p17 |
| FLD-126 | This would remove an explicitly formulated element of the vision from the top strategy level: the own music collection is to become a directly usable karaoke library, independent of how the musical analysis is technically done. | rationale | recommendation | p17 |

## Why not five or six fields? ("Warum nicht fünf oder sechs Felder?")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| FLD-127 | An additional separation, e.g. into AI, real-time processing, audio engine, platforms and architecture, would structure the strategy strongly along technical components. | rationale | recommendation | p17 |
| FLD-128 | The danger would be that the strategic goals become self-contained ("verselbstständigen"): a powerful AI pipeline or a particularly flexible architecture might then be a successful sub-project without a correspondingly good or accessible karaoke game resulting. | rationale | recommendation | p17 |
| FLD-129 | More detail is sensible on the tactical or technical level, but not necessarily as additional strategic development fields. | recommendation | recommendation | p17 |

## Consequence for Hoshin Kanri ("Konsequenz für Hoshin Kanri")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| FLD-130 | Strategic development fields and Hoshin Kanri matrices need not be congruent. | matrix-structure | recommendation | p17 |
| FLD-131 | The fields answer which related strategic subjects are developed. | matrix-structure | recommendation | p17 |
| FLD-132 | The later Hoshin Kanri matrices answer which concrete breakthrough goals are pursued, with which measures, responsibilities and success criteria. | matrix-structure | recommendation | p17 |
| FLD-133 | It is sensible to use the four fields initially as a structure for strategy development, but not yet to fix that exactly four X-matrices result from them. | recommendation | recommendation | p17 |
| FLD-134 | A breakthrough goal such as the immediate playability of any suitable music file could, for example, require measures in all four fields. | matrix-structure | recommendation | p17 |
| FLD-135 | It would be wrong to define such a goal artificially four times independently. | rationale | recommendation | p17 |
| FLD-136 | Likewise, the demanding field of automatic song preparation (F3) may later need several separate tactical development strands, e.g. for vocal separation, musical transcription and real-time capability. | consequence | recommendation | p17 |

## Final recommendation ("Abschließende Empfehlung")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| FLD-137 | The four fields form the recommended provisional ("vorläufige") strategic structure. | recommendation | recommendation | p17 |
| FLD-138 | F1 Karaoke and player experience – the product and its playful benefit. | field | recommendation | p17 |
| FLD-139 | F2 Music access and song library – the music sources, their organization and immediate usability. | field | recommendation | p17 |
| FLD-140 | F3 Automatic song preparation – the musical analysis and technical enablement of the karaoke game. | field | recommendation | p17 |
| FLD-141 | F4 Technical accessibility – operability on the intended platforms and hardware classes. | field | recommendation | p18 |
| FLD-142 | Above the fields lie vision, mission and their binding basic principles. | matrix-structure | recommendation | p18 |
| FLD-143 | Below the fields later arise strategic breakthrough goals, tactical programmes and concrete development measures. | matrix-structure | recommendation | p18 |
| FLD-144 | An important asymmetry should consciously be preserved: F1 and F2 primarily describe the user value; F3 and F4 predominantly describe its technical enablement. | rationale | recommendation | p18 |
| FLD-145 | The fields are thus not all equally end purposes; this is not a structural error but corresponds to the actual logic of the project. | rationale | recommendation | p18 |
| FLD-146 | The four-field structure is assessed as robust ("belastbar") for the next stage. | recommendation | recommendation | p18 |
| FLD-147 | Further goals should not simply be distributed evenly across four matrices, but assigned according to their effect, their dependencies and their actual strategic character. | recommendation | recommendation | p18 |
| FLD-148 | This preserves the central statement of the vision: not developing a collection of isolated technologies, but a free karaoke game in which the path from a music source to singing together becomes as immediate as possible. | rationale | recommendation | p18 |

## Relations

| From | Relation | To | Note |
|---|---|---|---|
| FLD-77 | feeds (impact chain) | FLD-78 | F2 → F3 |
| FLD-78 | feeds (impact chain) | FLD-79 | F3 → F1 |
| FLD-79 | produces (impact chain) | FLD-80 | F1 → user effect |
| FLD-82 | qualifies | FLD-77 | logical structure, no mandatory temporal order |
| FLD-82 | qualifies | FLD-78 | logical structure, no mandatory temporal order |
| FLD-82 | qualifies | FLD-79 | logical structure, no mandatory temporal order |
| FLD-82 | qualifies | FLD-80 | logical structure, no mandatory temporal order |
| FLD-82 | qualifies | FLD-81 | logical structure, no mandatory temporal order |
| FLD-81 | enables and limits | FLD-07 | F4 → F1 on target systems |
| FLD-81 | enables and limits | FLD-08 | F4 → F2 on target systems |
| FLD-81 | enables and limits | FLD-09 | F4 → F3 on target systems |
| FLD-84 | interface between | FLD-07 |  |
| FLD-84 | interface between | FLD-09 |  |
| FLD-85 | clarification question of | FLD-84 |  |
| FLD-86 | interface between | FLD-08 |  |
| FLD-86 | interface between | FLD-09 |  |
| FLD-87 | clarification question of | FLD-86 |  |
| FLD-88 | interface between | FLD-07 |  |
| FLD-88 | interface between | FLD-08 |  |
| FLD-89 | clarification question of | FLD-88 |  |
| FLD-90 | interface between | FLD-09 |  |
| FLD-90 | interface between | FLD-10 |  |
| FLD-91 | clarification question of | FLD-90 |  |
| FLD-92 | interface between | FLD-07 |  |
| FLD-92 | interface between | FLD-10 |  |
| FLD-93 | clarification question of | FLD-92 |  |
| FLD-94 | interface between | FLD-08 |  |
| FLD-94 | interface between | FLD-10 |  |
| FLD-95 | clarification question of | FLD-94 |  |
| FLD-96 | emphasizes | FLD-84 |  |
| FLD-97 | elaborates | FLD-84 | F3 side: analysis must serve karaoke scoring/display |
| FLD-98 | elaborates | FLD-84 | F1 side: no tacit assumption of unreliable reference data |
| FLD-26 | assigned to | FLD-07 | scoring quality |
| FLD-27 | assigned to | FLD-09 | reference melody extraction |
| FLD-41 | delimits | FLD-40 | F2 provides source; F3 derives information and accompaniment |
| FLD-144 | groups | FLD-07 | user value |
| FLD-144 | groups | FLD-08 | user value |
| FLD-144 | groups | FLD-09 | technical enablement |
| FLD-144 | groups | FLD-10 | technical enablement |
| FLD-130 | not congruent with | FLD-132 | fields ≠ matrices |
| FLD-133 | consequence of | FLD-130 | number of X-matrices not fixed by number of fields |
| FLD-59 | may lead to | FLD-136 | F3 may need several matrices/programmes or tactical strands |
| FLD-60 | qualifies | FLD-59 | no automatic top-level split |
| FLD-11 | constrains | FLD-07 | overarching guardrails |
| FLD-11 | constrains | FLD-08 | overarching guardrails |
| FLD-11 | constrains | FLD-09 | overarching guardrails |
| FLD-11 | constrains | FLD-10 | overarching guardrails |
| FLD-111 | refines | FLD-108 | open source spans all fields, not only F4 |
| FLD-138 | restates | FLD-07 | final wording of F1 |
| FLD-139 | restates | FLD-08 | final wording of F2 |
| FLD-140 | restates | FLD-09 | final wording of F3 |
| FLD-141 | restates | FLD-10 | final wording of F4 |

## Translation notes

- Field names vary in source: F3 heading p13 adds "und musikalische Analyse"; F4 heading p14 adds "und Betriebsfähigkeit" (operability); impact chain uses short forms "Musikzugang", "Songaufbereitung", "Spielerlebnis". All denote the same fields F2/F3/F1.
- "Speichereffizienz" (p14): "Speicher" can mean memory (RAM) or storage; source does not disambiguate.
- "Technik" and "Technologie" (p16) both translate as "technology"; source lists them as separate original categories but merges them in one table row.
- "Erfolgsnachweise" translated as "success evidence"; "Erfolgskriterien" as "success criteria".
