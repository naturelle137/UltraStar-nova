---
id: src-02
title: Analysis of Vision and Mission
source: docs/sources/2026-11-projektvision-und-strategie.pdf
source_chapter: 2
source_pages: 4-10
source_label: "KAPITEL 02 / DOKUMENTIERTE ARBEITSANALYSE · ABLEITUNGEN UND GRENZEN" (chapter 02 / documented working analysis · derivations and limits)
language: en (translated from de)
status: source  # do not edit; supersede only via ADR
---

# Analysis of Vision and Mission ("Analyse von Vision und Mission")

## Purpose and classification of the working analysis

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-01 | Goal of the working analysis ("Ziel der Arbeitsanalyse"): classify statements by their strategic function, without prioritization, roadmap, Hoshin Kanri matrix or additional project goals. | meta | analysis | p4 |
| ANA-02 | Classification ("Einordnung"): the original analysis reconstructed the project goals from the documented statements because the full wording of vision and mission was not available at that time. | meta | historical | p4 |
| ANA-03 | The analysis is retained as a working analysis; the supplementary review in chapter 4 takes the full vision of chapter 1 into account. | meta | historical | p4 |

## Impact goals – What shall change for people? ("Wirkungsziele – Was soll sich für Menschen verändern?")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-04 | Impact goals describe the intended benefit, not the technical implementation. | definition | analysis | p4 |
| ANA-05 | People shall be able to play karaoke and sing together. [source status: core idea ("Grundidee")] | impact-goal | analysis | p4 |
| ANA-06 | Singing shall be supplemented by a playful scoring system. [source status: explicit] | impact-goal | analysis | p4 |
| ANA-07 | The preparation of new songs shall be considerably simplified. [source status: explicit] | impact-goal | analysis | p4 |
| ANA-08 | The effort for the previously required manual song preparation shall be eliminated as far as possible. [source status: explicit] | impact-goal | analysis | p4 |
| ANA-09 | Ordinary music files shall serve as directly as possible as playable karaoke songs. [source status: explicit vision] | impact-goal | analysis | p4 |
| ANA-10 | Access to a large, individually compiled song selection shall be made easier, without depending on a prefabricated song catalog. [source status: derived from the import of arbitrary songs] | impact-goal | analysis | p4 |
| ANA-11 | A novel karaoke experience shall arise that combines proven gameplay with new technical possibilities. [source status: explicit] | impact-goal | analysis | p4 |
| ANA-12 | The system shall also be usable on comparatively simple hardware. [source status: explicit] | impact-goal | analysis | p4 |
| ANA-13 | The software shall be accessible independently of a paid product offering. [source status: explicit] | impact-goal | analysis | p4 |
| ANA-14 | Delimitation ("Abgrenzung"): statements such as "Karaoke für alle" (karaoke for everyone), "Menschen durch Musik verbinden" (connecting people through music) or "die Karaokekultur revolutionieren" (revolutionizing karaoke culture) would be additional generalizations. | delimitation | analysis | p4 |
| ANA-15 | Such impact goals cannot be reliably extracted from the available material. | delimitation | analysis | p4 |

## Capabilities – What must the product be able to do? ("Fähigkeiten – Was muss das Produkt können?")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-16 | Product capabilities and technical solution approaches are considered separately here. | meta | analysis | p4 |
| ANA-17 | The named AI methods are partly already concretely planned ("vorgesehen"); others form the long-term vision. | meta | analysis | p4 |

### Song processing ("Songverarbeitung")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-18 | Use existing audio files as song source, in particular MP3, WAV and FLAC. [source status: planned] | capability | analysis | p5 |
| ANA-19 | Separate vocals and instrumental accompaniment using local models. [source status: planned] | capability | analysis | p5 |
| ANA-20 | Generate instrumental versions of a song and optionally store them separately. [source status: planned] | capability | analysis | p5 |
| ANA-21 | Obtain timing and pitch information from the extracted vocals. [source status: planned] | capability | analysis | p5 |
| ANA-22 | From this information generate a playable song description, initially also in the UltraStar format. [source status: planned] | capability | analysis | p5 |
| ANA-23 | Generate the instrumental accompaniment during playback with a short lead time ("mit kurzem Vorlauf"). [source status: targeted real-time capability] | capability | analysis | p5 |
| ANA-24 | Generate the required scoring and song information during ongoing playback. [source status: long-term vision] | capability | analysis | p5 |
| ANA-25 | Make new songs immediately playable without a prior manual editing process. [source status: overarching vision ("Übergeordnete Vision")] | capability | analysis | p5 |
| ANA-26 | The stored and the live-generated instrumental version are alternative processing paths, not cumulative mandatory functions. (emphasized in source) | delimitation | analysis | p5 |
| ANA-27 | Likewise, the precomputed and the live-generated song description describe different points in time of processing. | delimitation | analysis | p5 |

### Game system ("Spielsystem")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-28 | Enable karaoke with a point-based scoring system. [source status: core requirement] | capability | analysis | p5 |
| ANA-29 | Score the singing performance by musical features, in particular pitch and timing. [source status: derived from the planned UltraStar-like system] | capability | analysis | p5 |
| ANA-30 | Be able to adopt proven concepts of existing karaoke games. [source status: explicitly permitted] | capability | analysis | p5 |
| ANA-31 | Be able to try out new approaches to scoring and gameplay. [source status: explicitly as a possibility] | capability | analysis | p5 |
| ANA-32 | Categorize songs within the software. [source status: named, design open] | capability | analysis | p5 |
| ANA-33 | Not yet specified by this: the concrete scoring formula, multiplayer modes, microphone architecture, user guidance ("Benutzerführung"). | not-specified | not-specified | p5 |

### Technical foundations ("Technische Grundlagen")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-34 | Run AI-supported audio processing locally. [source status: planned] | capability | analysis | p5 |
| ANA-35 | Be able to technically decouple the preparation and the playback of a song. [source status: derived from offline/real-time variants] | capability | analysis | p5 |
| ANA-36 | Develop a new software architecture instead of merely continuing existing UltraStar implementations. [source status: explicit] | capability | analysis | p6 |
| ANA-37 | Be able to reuse proven concepts and, where appropriate, components from earlier UltraStar versions. [source status: explicitly permitted] | capability | analysis | p6 |
| ANA-38 | Allow an own or alternative song format if the UltraStar format does not meet the requirements. [source status: explicit openness] | capability | analysis | p6 |
| ANA-39 | Support different target platforms. [source status: explicit] | capability | analysis | p6 |
| ANA-40 | The technical decoupling of preparation and playback is an obvious consequence, but not yet a binding architecture decision. | delimitation | analysis | p6 |

## Quality requirements – How well must the system work? ("Qualitätsansprüche – Wie gut muss das System funktionieren?")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-41 | This category comprises both explicit quality requirements and properties that are directly necessary for the formulated functional goal. | definition | analysis | p6 |
| ANA-42 | Temporal accuracy ("Zeitliche Genauigkeit"): detected notes and vocal events must be synchronized with the song sufficiently precisely. | quality | analysis | p6 |
| ANA-43 | Pitch accuracy ("Tonhöhengenauigkeit"): the pitches determined from the reference vocals must be usable for scoring. | quality | analysis | p6 |
| ANA-44 | Real-time capability ("Echtzeitfähigkeit"): the targeted live methods must deliver results in time during playback. | quality | analysis | p6 |
| ANA-45 | Resource efficiency ("Ressourceneffizienz"): the application shall be able to function on comparatively weak hardware. | quality | analysis | p6 |
| ANA-46 | Low preparation effort ("Geringer Vorbereitungsaufwand"): automatic song processing shall largely replace manual work. | quality | analysis | p6 |
| ANA-47 | Playability ("Spielbarkeit"): automatically generated song information must enable meaningful scoring. | quality | analysis | p6 |
| ANA-48 | Platform independence ("Plattformunabhängigkeit"): the architecture shall in principle allow the planned target platforms. | quality | analysis | p6 |
| ANA-49 | Extensibility ("Erweiterbarkeit"): the architecture shall not unnecessarily block later capabilities and technological further development. | quality | analysis | p6 |
| ANA-50 | Storage efficiency ("Speichereffizienz"): a separate large instrumental file shall be dispensable in case of successful real-time separation. | quality | analysis | p6 |
| ANA-51 | Restriction: temporal accuracy, pitch accuracy and playability are functionally necessary quality requirements. | rationale | analysis | p6 |
| ANA-52 | Restriction: concrete tolerances were not defined. | not-specified | not-specified | p6 |
| ANA-53 | Restriction: platform independence follows from the platform strategy. | rationale | analysis | p6 |
| ANA-54 | Restriction: extensibility follows from the intention of a new development with a long-term development vision. | rationale | analysis | p6 |
| ANA-55 | Restriction: storage efficiency is an explicitly named advantage of real-time separation, but not yet a general optimization goal for all data. | delimitation | analysis | p6 |
| ANA-56 | Not specified so far ("Nicht spezifiziert"), for example: audio latency, frametimes, error rates, reliability metrics, accessibility ("Barrierefreiheit"), a defined quality level of vocal separation. | not-specified | not-specified | p7 |
| ANA-57 | These unspecified items must not be tacitly added as existing project requirements. | constraint | analysis | p7 |

## Constraints – Within which limits does the project take place? ("Randbedingungen – Innerhalb welcher Grenzen findet das Projekt statt?")

### Project and resources ("Projekt und Ressourcen")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-58 | Private project. | constraint | analysis | p7 |
| ANA-59 | Initially development by a single person. | constraint | analysis | p7 |
| ANA-60 | AI support in software development. | constraint | analysis | p7 |
| ANA-61 | Limited own programming experience, respectively self-assessment as a mediocre programmer ("mittelmäßiger Programmierer"). | constraint | analysis | p7 |
| ANA-62 | Extensive new development including architecture. | constraint | analysis | p7 |
| ANA-63 | No commercial paid product as project goal. | constraint | analysis | p7 |
| ANA-64 | Open-source software. | constraint | analysis | p7 |
| ANA-65 | Free-of-charge provision. | constraint | analysis | p7 |
| ANA-66 | Free software as the explicitly desired character of the project. | constraint | analysis | p7 |

### Platforms and hardware ("Plattformen und Hardware")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-67 | Platform priorities ("Plattformprioritäten") are a priority order, no quantitative weighting ("Prioritätsreihenfolge, keine quantitative Gewichtung"). | definition | analysis | p7 |
| ANA-68 | Platform priority 1: Linux – highest priority ("Höchste Priorität"). | platform | analysis | p7 |
| ANA-69 | Platform priority 2: Windows – later priority ("Spätere Priorität"). | platform | analysis | p7 |
| ANA-70 | Platform priority 3: macOS – later priority ("Spätere Priorität"). | platform | analysis | p7 |
| ANA-71 | Platform priority 4: Mobile – later priority ("Spätere Priorität"). | platform | analysis | p7 |
| ANA-72 | Platform priority 5: Raspberry Pi – lowest/subordinate ("Nachrangig"). | platform | analysis | p7 |
| ANA-73 | The start systems concretized later ("später konkretisierten Startsysteme") are additional implementation constraints. | meta | analysis | p7 |
| ANA-74 | Start system, function "Entwicklungsrechner" (development computer): Linux/Bazzite-dx, Intel i9-10900K, 32 GB RAM, Radeon RX 6900 XT. | reference-system | analysis | p7 |
| ANA-75 | Start system, function "Erstes Optimierungsziel" (first optimization target): ASUS NUC RNUC14MLK2500002, 16 GB RAM, Bazzite with Steam Deck interface ("Steam-Deck-Oberfläche"). | reference-system | analysis | p7 |
| ANA-76 | Start system, function "Langfristiges Hardwareziel" (long-term hardware goal): simple mini PCs. | reference-system | analysis | p7 |
| ANA-77 | Long-term hardware goal: perspectively from 8 GB RAM, as far as technologically feasible ("perspektivisch ab 8 GB RAM, soweit technologisch machbar"). | reference-system | analysis | p7 |
| ANA-78 | The RAM figure of 8 GB is a targeted target range, not an already proven technical minimum. | delimitation | analysis | p7 |

### Content and technical limits ("Inhalte und technische Grenzen")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-79 | Players obtain their music files themselves, preferably by legal means ("vorzugsweise auf legalem Weg"). | constraint | analysis | p8 |
| ANA-80 | The provision of the software does not include an own copyright-protected song catalog. | constraint | analysis | p8 |
| ANA-81 | The application shall enable local AI processing. | constraint | analysis | p8 |
| ANA-82 | For real-time methods, a short lead time ("Vorlauf") of approximately five seconds was named as an idea. | constraint | hypothesis | p8 |
| ANA-83 | The UltraStar song format is a starting point, but not mandatorily prescribed. | constraint | analysis | p8 |
| ANA-84 | The project name "UltraStar nova" is a provisional working title. | constraint | analysis | p8 |
| ANA-85 | The five seconds are initially a technical target notion ("Zielvorstellung"), not a binding performance promise. | delimitation | hypothesis | p8 |

## Basic principles – Which guardrails shape decisions? ("Grundprinzipien – Welche Leitplanken prägen Entscheidungen?")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-86 | Basic principles stand between strategic orientation and concrete requirements; they are not individual features. | definition | analysis | p8 |
| ANA-87 | Freedom and openness ("Freiheit und Offenheit"): the product shall be free of charge, open source and free. | principle | analysis | p8 |
| ANA-88 | Local processing ("Lokale Verarbeitung"): AI processing shall be executable on the user's system. | principle | analysis | p8 |
| ANA-89 | Automation instead of manual preparation ("Automatisierung statt manueller Vorbereitung"): manual song preparation shall be replaced by automatic methods as far as possible. | principle | analysis | p8 |
| ANA-90 | Retain the proven, allow the new ("Bewährtes erhalten, Neues zulassen"): existing karaoke concepts may be adopted but need not remain unchanged. | principle | analysis | p8 |
| ANA-91 | Technology openness ("Technologieoffenheit"): the UltraStar format and existing software architectures shall not unnecessarily restrict the choice of solution. | principle | analysis | p8 |
| ANA-92 | Pragmatic technical feasibility ("Pragmatische technische Machbarkeit"): particularly demanding goals such as full live analysis are pursued as vision, without presupposing their feasibility. | principle | analysis | p8 |
| ANA-93 | "Linux-first, aber nicht Linux-only" (Linux-first, but not Linux-only): Linux gets precedence; other platforms remain part of the long-term orientation. | principle | analysis | p8 |
| ANA-94 | Independent product development ("Eigenständige Produktentwicklung"): the endeavour can produce both an evolutionary further development of proven concepts and a fundamentally new system. | principle | analysis | p8 |
| ANA-95 | Separation of software and music rights ("Trennung von Software und Musikrechten"): the freedom of the application is not equated with rights to third-party musical works. | principle | analysis | p8 |
| ANA-96 | Pragmatic technical feasibility describes the recognizable approach derived from the gradation between offline processing and long-term real-time vision, not an additional product goal. | delimitation | analysis | p8 |

## Cross-cutting relationships ("Übergreifende Zusammenhänge")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-97 | Several statements belong to different categories but must not be double-counted as independent goals in later strategy development. | principle | analysis | p8 |
| ANA-98 | "Zusammenhang A – Automatische Songverarbeitung" (relationship A – automatic song processing), box impact goals: make songs usable without elaborate manual preparation. | cluster | analysis | p9 |
| ANA-99 | Relationship A, box "Lokale Analyse" (local analysis): preparation and processing before playing. | cluster | analysis | p9 |
| ANA-100 | Relationship A, box "Live-Analyse" (live analysis): processing during playing. | cluster | analysis | p9 |
| ANA-101 | Relationship A, box quality requirements: accuracy, playability, real-time capability and low preparation effort. | cluster | analysis | p9 |
| ANA-102 | "Zusammenhang B – Neuartiges Karaokeerlebnis" (relationship B – novel karaoke experience), box impact goals: shared karaoke with playful scoring and room for development. | cluster | analysis | p9 |
| ANA-103 | Relationship B, box capabilities: scoring system, adopted or new gameplay concepts and song categorization. | cluster | analysis | p9 |
| ANA-104 | Relationship B, box basic principles: proven concepts without compulsion to innovate or protection of the status quo ("ohne Innovationszwang oder Bestandsschutz"). | cluster | analysis | p9 |
| ANA-105 | "Zusammenhang C – Technische Zugänglichkeit und Freiheit" (relationship C – technical accessibility and freedom), box impact goals: use on simple hardware and freely accessible software. | cluster | analysis | p9 |
| ANA-106 | Relationship C, box quality requirements: resource efficiency and platform capability. | cluster | analysis | p9 |
| ANA-107 | Relationship C, box constraints: free-of-charge, free open-source software. | cluster | analysis | p9 |
| ANA-108 | Relationship C, box basic principles: openness, local processing and platform priorities. | cluster | analysis | p9 |
| ANA-109 | These relationships are initially content clusters ("inhaltliche Cluster"), not a decision on the later division into Hoshin Kanri matrices. | delimitation | analysis | p9 |

## What does not yet follow from vision and mission ("Was aus Vision und Mission noch nicht folgt")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-110 | The extraction in particular does not yet permit the following determinations (ANA-111..ANA-118). | meta | analysis | p10 |
| ANA-111 | No mandatory programming language, GUI library, game engine or AI runtime. | not-specified | not-specified | p10 |
| ANA-112 | No binding commitment to a specific model for vocal separation or pitch detection. | not-specified | not-specified | p10 |
| ANA-113 | No decision whether all operating modes ("Betriebsarten") must use the same song description. | not-specified | not-specified | p10 |
| ANA-114 | No binding maximum latency and no minimum value for analysis accuracy. | not-specified | not-specified | p10 |
| ANA-115 | No final commitment to the UltraStar file format. | not-specified | not-specified | p10 |
| ANA-116 | No concrete release date or mandatory feature scope of a first version. | not-specified | not-specified | p10 |
| ANA-117 | No obligation for online functions, multiplayer over networks, cloud services or social functions. | not-specified | not-specified | p10 |
| ANA-118 | No license decision between the various free open-source licenses. | not-specified | not-specified | p10 |
| ANA-119 | These points may become relevant later but must not be treated as already decided project goals in strategy derivation. | constraint | analysis | p10 |

## Condensed result ("Verdichtetes Ergebnis")

| ID | Statement | Kind | Binding | Ref |
|---|---|---|---|---|
| ANA-120 | Classified statements of the original analysis: 9 impact goals, 19 capabilities, 9 quality, 15 constraints, 9 principles. | meta | historical | p10 |
| ANA-121 | Total 61 classified statements, including explicit requirements, optional capabilities and marked derivations. | meta | historical | p10 |
| ANA-122 | The counts are a working count of the original analysis, not a number of independent project goals. | delimitation | historical | p10 |
| ANA-123 | Three overarching goal complexes ("Zielkomplexe") are recognizable from the previous project definition; complex 1 "Das Karaokeerlebnis" (the karaoke experience): create an independent, playful karaoke product that retains or further develops proven scoring concepts. | cluster | analysis | p10 |
| ANA-124 | Goal complex 2 "Die Automatisierung" (automation): automate the technical preparation of songs as completely as possible and, long-term, perform it at runtime. | cluster | analysis | p10 |
| ANA-125 | Goal complex 3 "Die Zugänglichkeit" (accessibility): develop a free, free-of-charge, open-source application that can be operated locally and on as broad, also simple, hardware as possible. | cluster | analysis | p10 |
| ANA-126 | Added to the three goal complexes are the realization conditions of an initially solo-developed, AI-supported private project. | constraint | analysis | p10 |
| ANA-127 | Key insight for the next strategy level ("Wesentliche Erkenntnis"): the three goal complexes are connected but not congruent ("nicht deckungsgleich"). | rationale | analysis | p10 |
| ANA-128 | In particular, AI-based song preparation is a means to achieve the desired karaoke experience and at the same time an independent technological development subject. | rationale | analysis | p10 |
| ANA-129 | This distinction is important for the later strategic decomposition so that technical solutions are not confused with actual impact goals. | rationale | analysis | p10 |
| ANA-130 | The classification is a first working structure; the supplements documented in chapter 4 must be considered for its further use. | constraint | analysis | p10 |
| ANA-131 | A final, complete renewed extraction was not decided ("nicht beschlossen"). | meta | not-specified | p10 |

## Relations

| From | Relation | To | Note |
|---|---|---|---|
| ANA-03 | supplemented-by | FLD-04 | ch4 adds music access, lyrics, videos, online sources; analysis retained (p4, p23) |
| ANA-03 | supplemented-by | PRV-19 | |
| ANA-130 | supplemented-by | FLD-04 | ch4 adds music access, lyrics, videos, online sources; analysis retained (p4, p23) |
| ANA-20 | alternative-to | ANA-23 | alternative processing paths, not cumulative mandatory functions (ANA-26) |
| ANA-22 | different-time-than | ANA-24 | precomputed vs live song description = different processing points in time (ANA-27) |
| ANA-35 | derived-from | ANA-20 | offline variant |
| ANA-35 | derived-from | ANA-22 | offline variant |
| ANA-35 | derived-from | ANA-23 | real-time variant |
| ANA-35 | derived-from | ANA-24 | real-time variant |
| ANA-40 | qualifies | ANA-35 | obvious consequence, not a binding architecture decision |
| ANA-33 | qualifies | ANA-28 | scoring formula etc. not specified |
| ANA-52 | qualifies | ANA-42 | no tolerances defined |
| ANA-52 | qualifies | ANA-43 | no tolerances defined |
| ANA-52 | qualifies | ANA-47 | no tolerances defined |
| ANA-48 | derived-from | ANA-67 | per ANA-53: platform independence follows from platform strategy |
| ANA-48 | derived-from | ANA-68 | per ANA-53: platform independence follows from platform strategy |
| ANA-48 | derived-from | ANA-69 | per ANA-53: platform independence follows from platform strategy |
| ANA-48 | derived-from | ANA-70 | per ANA-53: platform independence follows from platform strategy |
| ANA-48 | derived-from | ANA-71 | per ANA-53: platform independence follows from platform strategy |
| ANA-48 | derived-from | ANA-72 | per ANA-53: platform independence follows from platform strategy |
| ANA-49 | derived-from | ANA-62 | via ANA-54 (new development with long-term vision) |
| ANA-50 | depends-on | ANA-23 | only with successful real-time separation |
| ANA-55 | qualifies | ANA-50 | not a general optimization goal for all data |
| ANA-82 | parameterizes | ANA-23 | "kurzer Vorlauf" ~5 s, as idea |
| ANA-85 | qualifies | ANA-82 | target notion, not performance promise |
| ANA-78 | qualifies | ANA-77 | 8 GB = target range, not proven minimum |
| ANA-96 | qualifies | ANA-92 | approach, not additional product goal |
| ANA-57 | governs | ANA-56 | must not be tacitly added |
| ANA-119 | governs | ANA-111 | not to be treated as decided project goals |
| ANA-119 | governs | ANA-112 | not to be treated as decided project goals |
| ANA-119 | governs | ANA-113 | not to be treated as decided project goals |
| ANA-119 | governs | ANA-114 | not to be treated as decided project goals |
| ANA-119 | governs | ANA-115 | not to be treated as decided project goals |
| ANA-119 | governs | ANA-116 | not to be treated as decided project goals |
| ANA-119 | governs | ANA-117 | not to be treated as decided project goals |
| ANA-119 | governs | ANA-118 | not to be treated as decided project goals |
| ANA-97 | governs | ANA-98 | do not double-count as independent goals |
| ANA-97 | governs | ANA-99 | do not double-count as independent goals |
| ANA-97 | governs | ANA-100 | do not double-count as independent goals |
| ANA-97 | governs | ANA-101 | do not double-count as independent goals |
| ANA-97 | governs | ANA-102 | do not double-count as independent goals |
| ANA-97 | governs | ANA-103 | do not double-count as independent goals |
| ANA-97 | governs | ANA-104 | do not double-count as independent goals |
| ANA-97 | governs | ANA-105 | do not double-count as independent goals |
| ANA-97 | governs | ANA-106 | do not double-count as independent goals |
| ANA-97 | governs | ANA-107 | do not double-count as independent goals |
| ANA-97 | governs | ANA-108 | do not double-count as independent goals |
| ANA-98 | leads-to | ANA-99 | diagram arrow (A): impact goal -> local analysis |
| ANA-98 | leads-to | ANA-100 | diagram arrow (A): impact goal -> live analysis |
| ANA-99 | parallel-to | ANA-100 | side-by-side boxes in diagram A |
| ANA-99 | leads-to | ANA-101 | diagram arrow (A) -> quality requirements |
| ANA-100 | leads-to | ANA-101 | diagram arrow (A) -> quality requirements |
| ANA-102 | leads-to | ANA-103 | diagram arrow (B) |
| ANA-103 | leads-to | ANA-104 | diagram arrow (B) |
| ANA-105 | leads-to | ANA-106 | diagram arrow (C) |
| ANA-105 | leads-to | ANA-107 | diagram arrow (C) |
| ANA-106 | parallel-to | ANA-107 | side-by-side boxes in diagram C |
| ANA-106 | leads-to | ANA-108 | diagram arrow (C) |
| ANA-107 | leads-to | ANA-108 | diagram arrow (C) |
| ANA-109 | qualifies | ANA-98 | content cluster, not Hoshin Kanri matrix decision |
| ANA-109 | qualifies | ANA-102 | content cluster, not Hoshin Kanri matrix decision |
| ANA-109 | qualifies | ANA-105 | content cluster, not Hoshin Kanri matrix decision |
| ANA-122 | qualifies | ANA-120 | working count, not independent goals |
| ANA-127 | relates | ANA-123 | goal complexes connected, not congruent |
| ANA-127 | relates | ANA-124 | goal complexes connected, not congruent |
| ANA-127 | relates | ANA-125 | goal complexes connected, not congruent |
| ANA-124 | means-to | ANA-123 | per ANA-128; AI song preparation is also an independent technological development subject |
| ANA-74 | restates | SYS-02 |  |
| ANA-74 | restates | SYS-03 |  |
| ANA-74 | restates | SYS-05 |  |
| ANA-74 | restates | SYS-04 | ch2 omits 16 GB VRAM |
| ANA-75 | restates | SYS-08 | via model number RNUC14MLK2500002 |
| ANA-75 | restates | SYS-09 |  |
| ANA-75 | restates | SYS-11 |  |
| ANA-75 | restates | SYS-12 | ch2 omits "Gamescope" |
| ANA-79 | subordinate-to | VIS-43 | ch1 binding orientation; ch2 wording "preferably legally" is weaker |
| ANA-80 | consistent-with | VIS-42 | |
| ANA-82 | restated-by | BZ-27 | |
| ANA-85 | restated-by | BZ-27 | |

## Translation notes

- "Wirkungsziele" → "impact goals"; "Verankerung" (table column) → anchoring, rendered as "[source status: ...]".
- "Vorgesehen" → "planned"; "Explizit zugelassen" → "explicitly permitted"; "Explizite Offenheit" → "explicit openness".
- "Randbedingungen" → "constraints"; "Grundprinzipien" → "basic principles"; "Zusammenhang" → "relationship".
- "Bestandsschutz" → "protection of the status quo" (grandfathering of existing concepts).
- "vorzugsweise auf legalem Weg" → "preferably by legal means" (literal; weaker than "in compliance with the rights").
