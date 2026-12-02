"""Seed group 2: Music, Gaming, Entertainment, Arts and Culture."""

DOMAINS_GROUP_2 = {
    "Music": {
        "_aliases": ["Arts/Music"],
        "_description": "Musical genres, performance, production, theory, and music history.",
        "children": {
            "Music Theory and Composition": {
                "_id_slug": "music-theory",
                "_aliases": ["MusicTheory", "Arts/Music/MusicTheory", "Songwriting"],
                "children": {
                    "Harmony and Counterpoint": {"_aliases": ["ChordProgressions"]},
                    "Rhythm and Ear Training": {"_aliases": ["EarTraining"]},
                    "Orchestration and Arranging": {"_aliases": ["Arranging"]},
                },
            },
            "Music Production": {
                "_id_slug": "production",
                "_aliases": ["Production", "Arts/Music/Production", "AudioEngineering"],
                "children": {
                    "Mixing and Mastering": {"_aliases": ["SoundMixing"]},
                    "Beatmaking and Sampling": {"_aliases": ["DAW", "Synthesizers"]},
                    "Sound Design": {"_aliases": ["SoundDesign"]},
                },
            },
            "Instruments": {
                "_aliases": ["Arts/Music/Instruments"],
                "children": {
                    "Guitar and Bass": {"_aliases": ["Guitar", "BassGuitar"]},
                    "Piano and Keyboards": {"_aliases": ["Piano"]},
                    "Drums and Percussion": {"_aliases": ["Drums"]},
                    "Strings and Winds": {"_aliases": ["Violin", "Saxophone"]},
                    "Vocals and Singing": {"_aliases": ["VocalCoaching"]},
                },
            },
            "Music History and Criticism": {
                "_id_slug": "music-history",
                "_aliases": ["MusicHistory", "Arts/Music/MusicHistory"],
                "children": {
                    "Album Reviews": {"_aliases": ["MusicCriticism"]},
                    "Artist Retrospectives": {"_aliases": ["BandHistory"]},
                },
            },
            "Pop, Rock and Indie": {
                "_id_slug": "pop-and-rock",
                "children": {
                    "Pop Music": {"_aliases": ["KPop", "SynthPop"]},
                    "Rock and Metal": {"_aliases": ["AlternativeRock", "HeavyMetal"]},
                    "Indie and Folk": {"_aliases": ["IndieMusic"]},
                },
            },
            "Hip-Hop, Electronic and Jazz": {
                "_id_slug": "hip-hop-and-electronic",
                "children": {
                    "Hip-Hop and R&B": {"_aliases": ["Rap", "RnB"]},
                    "Electronic and EDM": {"_aliases": ["HouseMusic", "Techno", "AmbientMusic"]},
                    "Jazz, Blues and Classical": {"_aliases": ["Jazz", "ClassicalMusic", "LoFi"]},
                },
            },
        },
    },
    "Gaming": {
        "_aliases": ["Entertainment/Gaming", "VideoGames"],
        "_description": "Video games, esports, tabletop gaming, walkthroughs, and game creation.",
        "children": {
            "Esports and Competitive": {
                "_id_slug": "esports",
                "_aliases": ["Esports", "Entertainment/Gaming/Esports"],
                "children": {
                    "MOBA and Strategy Tournaments": {"_aliases": ["ProGaming"]},
                    "Competitive Shooters": {"_aliases": ["FPSEsports"]},
                    "Fighting Game Community": {"_aliases": ["FGC"]},
                },
            },
            "Game Reviews and Critique": {
                "_id_slug": "game-review",
                "_aliases": ["GameReview", "Entertainment/Gaming/GameReview"],
                "children": {
                    "Video Game Essays": {"_aliases": ["GameCritique"]},
                    "Retro Gaming": {"_aliases": ["RetroGames", "GamePreservation"]},
                    "Gaming News": {"_aliases": ["GameReleases"]},
                },
            },
            "Game Development": {
                "_id_slug": "game-development",
                "_aliases": ["GameDevelopment", "Entertainment/Gaming/GameDevelopment", "GameDev"],
                "children": {
                    "Game Engines": {"_aliases": ["Unity", "UnrealEngine", "Godot"]},
                    "Game Design and Level Design": {"_aliases": ["GameDesign"]},
                    "Indie Game Devlogs": {"_aliases": ["Devlogs"]},
                },
            },
            "Gameplay and Walkthroughs": {
                "_id_slug": "gameplay-walkthrough",
                "_aliases": ["GameplayWalkthrough", "Entertainment/Gaming/GameplayWalkthrough", "LetsPlay"],
                "children": {
                    "Speedrunning": {"_aliases": ["Speedruns"]},
                    "Full Playthroughs": {"_aliases": ["Walkthroughs"]},
                    "Challenge Runs and Mods": {"_aliases": ["GameMods"]},
                },
            },
            "Action, RPG and Adventure": {
                "_id_slug": "action-and-rpg",
                "children": {
                    "Role-Playing Games": {"_aliases": ["RPG", "JRPG", "Soulsborne"]},
                    "Action and Open World": {"_aliases": ["OpenWorldGames"]},
                    "Horror and Survival Games": {"_aliases": ["SurvivalHorror"]},
                },
            },
            "Simulation, Strategy and Tabletop": {
                "_id_slug": "strategy-and-tabletop",
                "children": {
                    "Strategy and 4X Games": {"_aliases": ["RTS", "GrandStrategy"]},
                    "Sandbox and Simulation": {"_aliases": ["Minecraft", "SimGames"]},
                    "Tabletop and Board Games": {"_aliases": ["BoardGames", "DnD", "TCG"]},
                },
            },
        },
    },
    "Entertainment": {
        "_description": "Film, television, comedy, pop culture, podcasts, and online media.",
        "children": {
            "Film and Cinema": {
                "_id_slug": "film",
                "_aliases": ["Film", "Arts/Film", "Movies"],
                "children": {
                    "Cinematography": {"_aliases": ["Arts/Film/Cinematography", "Filmmaking"]},
                    "Film Reviews and Analysis": {"_id_slug": "film-review", "_aliases": ["FilmReview", "Arts/Film/FilmReview", "MovieReviews"]},
                    "Documentaries": {"_id_slug": "documentary", "_aliases": ["Documentary", "Arts/Film/Documentary"]},
                    "Animation and VFX": {"_aliases": ["VisualEffects", "CGI"]},
                },
            },
            "Television and Streaming": {
                "_id_slug": "tv-and-streaming",
                "_aliases": ["Television", "TVShows"],
                "children": {
                    "TV Recaps and Theories": {"_aliases": ["SeriesAnalysis"]},
                    "Anime and Manga": {"_aliases": ["Anime", "Manga"]},
                    "Reality TV and Game Shows": {"_aliases": ["RealityTV"]},
                },
            },
            "Comedy and Humor": {
                "_id_slug": "humor",
                "_aliases": ["Humor", "Entertainment/Humor", "Comedy"],
                "children": {
                    "Stand-Up Comedy": {"_aliases": ["StandUp"]},
                    "Sketches and Improv": {"_aliases": ["SketchComedy", "Parody"]},
                    "Satire and Memes": {"_aliases": ["InternetHumor"]},
                },
            },
            "Pop Culture and Celebrity": {
                "_id_slug": "pop-culture",
                "_aliases": ["PopCulture", "Entertainment/PopCulture", "Celebrity"],
                "children": {
                    "Celebrity News and Drama": {"_aliases": ["EntertainmentNews"]},
                    "Internet Culture and Lore": {"_aliases": ["CreatorDrama", "MediaCommentary"]},
                    "Comics and Fandom": {"_aliases": ["Superheroes", "SciFiFandom"]},
                },
            },
            "Podcasts and Talk Shows": {
                "_id_slug": "podcast",
                "_aliases": ["Podcast", "Entertainment/Podcast", "Podcasts"],
                "children": {
                    "Long-Form Interviews": {"_aliases": ["TalkShows"]},
                    "Storytelling Podcasts": {"_aliases": ["TrueCrimePodcast"]},
                    "Culture and Comedy Podcasts": {"_aliases": ["ChatPodcasts"]},
                },
            },
            "Live Formats and Shorts": {
                "_id_slug": "formats-and-streams",
                "_aliases": ["Other"],
                "children": {
                    "Shortform Video": {"_id_slug": "shortform", "_aliases": ["Shortform", "Other/Shortform"]},
                    "Live Streams": {"_id_slug": "livestream", "_aliases": ["LiveStream", "Other/LiveStream"]},
                    "Uncategorized Media": {"_id_slug": "uncategorized", "_aliases": ["Uncategorized", "Other/Uncategorized", "Miscellaneous", "Other/Miscellaneous"]},
                },
            },
        },
    },
    "Arts and Culture": {
        "_id_slug": "arts-and-culture",
        "_aliases": ["Arts"],
        "_description": "Visual arts, design, photography, literature, history, philosophy, and religion.",
        "children": {
            "Visual Arts": {
                "_aliases": ["VisualArts", "Arts/VisualArts"],
                "children": {
                    "Painting and Drawing": {"_id_slug": "painting", "_aliases": ["Painting", "Arts/VisualArts/Painting", "Illustration"]},
                    "Sculpture": {"_aliases": ["Arts/VisualArts/Sculpture", "Ceramics"]},
                    "Digital Art": {"_aliases": ["DigitalArt", "Arts/VisualArts/DigitalArt", "3DArt", "ConceptArt"]},
                },
            },
            "Design": {
                "_aliases": ["Arts/Design"],
                "children": {
                    "Graphic Design": {"_aliases": ["GraphicDesign", "Arts/Design/GraphicDesign", "Typography"]},
                    "UX and Product Design": {"_id_slug": "ux-design", "_aliases": ["UXDesign", "Arts/Design/UXDesign", "UIDesign"]},
                    "Architecture": {"_aliases": ["Arts/Design/Architecture", "UrbanDesign"]},
                    "Industrial Design": {"_aliases": ["ProductDesign"]},
                },
            },
            "Photography": {
                "_aliases": ["Arts/Photography"],
                "children": {
                    "Camera Gear and Lenses": {"_aliases": ["CameraReviews"]},
                    "Photo Editing and Color": {"_aliases": ["Lightroom", "PhotoRetouching"]},
                    "Street and Landscape Photography": {"_aliases": ["StreetPhotography"]},
                },
            },
            "Literature and Books": {
                "_id_slug": "literature",
                "_aliases": ["Literature", "Arts/Literature", "Books"],
                "children": {
                    "Book Reviews and BookTube": {"_aliases": ["BookReviews"]},
                    "Creative Writing": {"_aliases": ["Worldbuilding", "Poetry"]},
                    "Literary Analysis": {"_aliases": ["Classics"]},
                },
            },
            "Performing Arts": {
                "_aliases": ["PerformingArts", "Arts/PerformingArts"],
                "children": {
                    "Theatre and Musicals": {"_id_slug": "theatre", "_aliases": ["Theatre", "Arts/PerformingArts/Theatre", "Broadway"]},
                    "Dance and Choreography": {"_id_slug": "dance", "_aliases": ["Dance", "Arts/PerformingArts/Dance"]},
                },
            },
            "History": {
                "_aliases": ["Arts/History"],
                "children": {
                    "Ancient History": {"_aliases": ["AncientHistory", "Arts/History/AncientHistory", "Archaeology"]},
                    "Modern History": {"_aliases": ["ModernHistory", "Arts/History/ModernHistory", "MilitaryHistory"]},
                    "Art History": {"_aliases": ["ArtHistory", "Arts/History/ArtHistory"]},
                },
            },
            "Philosophy and Religion": {
                "_id_slug": "philosophy",
                "_aliases": ["Philosophy", "Education/Philosophy"],
                "children": {
                    "Ethics and Moral Philosophy": {"_aliases": ["Stoicism", "Existentialism"]},
                    "Epistemology and Logic": {"_aliases": ["CriticalThinking"]},
                    "Religion and Theology": {"_aliases": ["ComparativeReligion", "Spirituality", "Mythology"]},
                },
            },
        },
    },
}
